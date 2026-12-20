"""Descriptive in-quarter separation and transparent signed mechanism scores."""

from itertools import product

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .config import TARGET_REGIONS

FEATURES = [
    "demand_mean_mw",
    "wind_share_demand",
    "early_solar_0435_0600_mw",
    "net_import_mw",
    "forced_inflow_share",
    "trapped_surplus_share",
    "coal_avail_mw",
    "coal_min_gen_share",
    "ramp_limited_share",
    "bdu_net_mw",
    "fcas_enabled_mw",
    "temp_c_mean",
    "humidity_pct_mean",
    "quantity_effect_aud",
    "availability_effect_aud",
    "pure_offer_shift_aud",
    "rebid_entry_share",
]
POOLED_FEATURES = [
    "demand_vs_q4_median_mw",
    "wind_vs_q4_median_mw",
    "coal_avail_vs_q4_median_mw",
    "net_import_vs_q4_median_mw",
    "temp_vs_q4_median_c",
    "stack_shift_effect_aud",
    "pure_offer_shift_aud",
]
DRIVERS = FEATURES + [
    "wind_mean_mw",
    "vre_curtailment_mw",
    "stack_shift_effect_aud",
    "coal_outage_proxy_mw",
    "carryover_demand_mw",
    "demand_min_mw",
    "mw_offered_lt_80_delta",
    "coal_mw_lt_80_delta",
    "rebid_mw_lt_80_delta",
    "forced_inflow_mw",
    "sa_to_vic_mw",
    "tas_to_vic_mw",
    "sa_to_nsw_mw",
    "bdu_load_mean_mw",
    "bdu_gen_mean_mw",
    "wind_100m_mean",
    "sa1_neg_share",
    "fcas_raise_rrp_mean",
    "fcas_lower_rrp_mean",
    "inflow_headroom_mw",
    "outflow_headroom_mw",
]


def tag_drivers(panel):
    """A score of one means one neutral SD, $10/MWh or 10% of intervals."""
    result = []
    for region, f in panel.groupby("region", observed=True):
        f = f.copy()
        valid = f[f.is_complete_price & f.is_complete_unit_bid]
        ref = valid[valid.regime.eq("Neutral")]
        if ref.empty:
            ref = valid

        def z(col):
            sd = ref[col].std()
            if not sd > 1e-8:
                sd = valid[col].std()
            return (
                ((f[col] - ref[col].mean()) / sd).fillna(0)
                if sd > 1e-8
                else pd.Series(0.0, index=f.index)
            )

        def strongest(*scores):
            return pd.concat(scores, axis=1).max(axis=1)

        spill = pd.Series(0.0, index=f.index)
        for col in {
            "VIC1": ["sa_to_vic_mw", "tas_to_vic_mw"],
            "NSW1": ["sa_to_nsw_mw"],
        }.get(region, []):
            spill = strongest(spill, z(col).where(f[col] > 0, 0))
        demand, wind, coal, imports = map(
            z, ["demand_mean_mw", "wind_share_demand", "coal_avail_mw", "net_import_mw"]
        )
        offer = f.pure_offer_shift_aud / 10
        availability = f.availability_effect_aud / 10
        scores = {
            "Low": {
                "Low demand": -demand,
                "Wind / VRE surplus": strongest(wind, z("early_solar_0435_0600_mw")),
                "Offer stack repricing": -offer,
                "High coal availability / min-gen": strongest(
                    coal, z("coal_min_gen_share"), -availability
                ),
                "Forced IC inflow": f.forced_inflow_share * 10,
                "Export-trapped surplus": f.trapped_surplus_share * 10,
                "SA/TAS spillover": spill,
            },
            "High": {
                "High overnight demand / hot night": strongest(
                    demand, z("temp_c_mean")
                ),
                "Low wind / VRE drought": -wind,
                "Offer stack repricing upward": offer,
                "Coal outage / low thermal availability": strongest(
                    -coal, z("coal_outage_proxy_mw"), availability
                ),
                "Import-constrained / IC export draw": strongest(
                    -imports, -z("inflow_headroom_mw")
                ),
            },
        }
        f["primary_driver"] = "Unclassified"
        f["co_drivers"] = ""
        f["primary_score"] = 0.0
        for label, columns in scores.items():
            eligible = f.regime.eq(label)
            if label == "Low":
                eligible |= f.near_low_flag
            values = pd.DataFrame(columns).loc[eligible]
            for i, row in values.iterrows():
                active = row[row >= 0.5].sort_values(ascending=False, kind="stable")
                multi = active.empty or (
                    len(active) > 1 and active.iloc[1] >= 0.9 * active.iloc[0]
                )
                f.loc[i, "primary_driver"] = (
                    "Multi-factor" if multi else active.index[0]
                )
                f.loc[i, "co_drivers"] = " | ".join(active.index[0 if multi else 1 :])
                f.loc[i, "primary_score"] = float(active.max()) if len(active) else 0.0
        result.append(f)
    return pd.concat(result, ignore_index=True)


def condition_table(f, *, reference=None, labels=("Low", "High")):
    d, w, c = f.demand_mean_mw, f.wind_mean_mw, f.coal_avail_mw
    regional = (f if reference is None else reference).groupby("region", observed=True)
    coal_median = regional.coal_avail_mw.median()
    rules = {
        "wind_top_quartile": (w, ">=", regional.wind_mean_mw.quantile(0.75)),
        "wind_bottom_quartile": (w, "<=", regional.wind_mean_mw.quantile(0.25)),
        "demand_bottom_quartile": (d, "<=", regional.demand_mean_mw.quantile(0.25)),
        "demand_top_quartile": (d, ">=", regional.demand_mean_mw.quantile(0.75)),
        "stack_down_10": (f.stack_shift_effect_aud, "<", -10.0),
        "stack_up_10": (f.stack_shift_effect_aud, ">", 10.0),
        "forced_inflow_10pct": (f.forced_inflow_share, ">=", 0.10),
        "trapped_surplus_10pct": (f.trapped_surplus_share, ">=", 0.10),
        "coal_above_median": (c, ">", coal_median),
        "coal_below_median": (c, "<", coal_median),
        "hot_night": (f.temp_c_mean, ">", 22.0),
    }
    rows = []
    for name, (x, op, threshold) in rules.items():
        v = x.dropna()
        cutoff = threshold
        if isinstance(threshold, pd.Series):
            cutoff = f.loc[v.index, "region"].map(threshold).astype(float)
            # Per-region rows retain the numeric cutoffs. No single pooled cutoff applies.
            threshold = threshold.iloc[0] if len(threshold) == 1 else None
        test = {">": v.gt, "<": v.lt, ">=": v.ge, "<=": v.le}[op](cutoff)
        for label in labels:
            target = f.loc[v.index, "regime"].eq(label)
            both = int((test & target).sum())
            base = float(target.mean()) if len(target) else None
            suff = both / test.sum() if test.any() else None
            rows.append(
                dict(
                    condition=name,
                    operator=op,
                    threshold=float(threshold) if pd.notna(threshold) else None,
                    regime=label,
                    n=len(v),
                    n_condition=int(test.sum()),
                    n_regime=int(target.sum()),
                    n_both=both,
                    base_rate=base,
                    necessity=both / target.sum() if target.any() else None,
                    sufficiency=suff,
                    lift=suff / base if suff is not None and base > 0 else None,
                )
            )
    return rows


def classifier(f, label, features=FEATURES):
    y = f.regime.eq(label).astype(int)
    counts = y.value_counts()
    info = dict(n=len(f), positive=int(y.sum()), roc_auc=None, coefficients={})
    x = f[features].replace([np.inf, -np.inf], np.nan).dropna(axis=1, how="all")
    if len(counts) < 2 or counts.min() < 2 or not len(x.columns):
        return info
    k = min(5, int(counts.min()), f.night_date.nunique())
    if k < 2:
        return info
    model = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        LogisticRegression(penalty="l2", max_iter=1000),
    )
    if f.night_date.duplicated().any():
        folds = StratifiedGroupKFold(k, shuffle=True, random_state=42).split(
            x, y, f.night_date
        )
    else:
        folds = StratifiedKFold(k, shuffle=True, random_state=42).split(x, y)
    pred = np.full(len(x), np.nan)
    for train, test in folds:
        if len(test) and y.iloc[train].nunique() == 2:
            pred[test] = model.fit(x.iloc[train], y.iloc[train]).predict_proba(
                x.iloc[test]
            )[:, 1]
    if np.isfinite(pred).all():
        info["roc_auc"] = float(roc_auc_score(y, pred))
    info["folds"] = k
    info["coefficients"] = dict(zip(x.columns, model.fit(x, y)[-1].coef_[0].tolist()))
    return info


def separation(panel):
    rows = []
    complete = panel[
        panel.is_complete_price
        & panel.is_complete_unit_bid
        & panel.region.isin(TARGET_REGIONS)
    ]
    summary = {
        "scope": "Descriptive in-quarter separation only. Complete nights. Pooled comparisons use regional median deviations and regional stack and offer effects. Quartile and median cutoffs are regional. Stratified CV grouped by night when pooled. Standardized full-sample L2 coefficients. Unadjusted two-sided tests vs Neutral. No forecast interpretation."
    }
    for region in (*TARGET_REGIONS, "pooled"):
        f = complete if region == "pooled" else complete[complete.region.eq(region)]
        features = POOLED_FEATURES if region == "pooled" else FEATURES
        # Preserve full-period regional cutoffs and the original Neutral reference
        # for the model. Only the descriptive contrast excludes Near-low controls.
        soft = f.loc[f.sub_85_flag | f.regime.eq("Neutral")].copy()
        soft.loc[soft.sub_85_flag, "regime"] = "Sub85"
        block = summary.setdefault(
            "sub_85_summary",
            {
                "scope": "Sub85 vs Neutral at or above $85/MWh. High excluded. Regional cutoffs use all complete nights. Stack reference unchanged."
            },
        )
        block[region] = dict(
            n_sub_85=int(soft.sub_85_flag.sum()),
            n_near_low=int(soft.near_low_flag.sum()),
            n_neutral=int(soft.regime.eq("Neutral").sum()),
            conditions=condition_table(soft, reference=f, labels=("Sub85",)),
        )
        standard = POOLED_FEATURES if region == "pooled" else DRIVERS
        extra = [
            "quantity_effect_aud",
            "availability_effect_aud",
            "forced_inflow_share",
            "trapped_surplus_share",
            "daily_mw_lt_80_delta",
            "rebid_mw_lt_80_delta",
        ]
        for col in dict.fromkeys([*standard, *POOLED_FEATURES, *extra]):
            for label in (
                ("Low", "Neutral", "High", "Sub85") if col in standard else ("Sub85",)
            ):
                group = soft if label == "Sub85" else f
                neutral = group.loc[group.regime.eq("Neutral"), col].dropna()
                x = group.loc[group.regime.eq(label), col].dropna()
                row = dict(
                    region=region,
                    driver=col,
                    regime=label,
                    n=len(x),
                    n_neutral=len(neutral),
                    neutral_median=neutral.median(),
                    mean=x.mean(),
                    median=x.median(),
                    p10=x.quantile(0.1),
                    p90=x.quantile(0.9),
                    cliffs_delta=np.nan,
                    mann_whitney_u=np.nan,
                    p_value=np.nan,
                )
                if label != "Neutral" and len(x) and len(neutral):
                    u, p = mannwhitneyu(x, neutral, alternative="two-sided")
                    row.update(
                        cliffs_delta=2 * u / (len(x) * len(neutral)) - 1,
                        mann_whitney_u=u,
                        p_value=p,
                    )
                rows.append(row)
        summary[region] = dict(
            conditions=condition_table(f),
            classifiers={
                label: classifier(f, label, features) for label in ("Low", "High")
            },
        )
    return pd.DataFrame(rows), summary


def select_deep_dives(panel, stacks):
    """Exact joint search over each region's best candidate per primary mechanism."""
    picks = []
    for label in ("Low", "High"):
        pools = []
        for region in TARGET_REGIONS:
            f = panel[(panel.region == region) & (panel.regime == label)].copy()
            f = f[f.night_date.map(lambda date: (region, date) in stacks)]
            if f.empty:
                continue
            f["quality"] = f.is_complete_unit_bid.astype(
                int
            ) + f.is_complete_price.astype(int)
            f = f[f.quality.eq(f.quality.max())].copy()
            f["severity"] = f.rrp_mean.rank(
                pct=True, ascending=label == "High"
            ) + 0.1 * f.primary_score.clip(upper=5)
            f = f.sort_values(
                ["severity", "night_date"], ascending=[False, True]
            ).drop_duplicates("primary_driver")
            pools.append(list(f.itertuples()))

        def score(group):
            return (
                len(
                    {
                        r.primary_driver
                        for r in group
                        if r.primary_driver != "Multi-factor"
                    }
                ),
                sum(r.severity for r in group),
            )

        for r in max(product(*pools), key=score):
            picks.append(
                dict(
                    region=r.region,
                    night_date=str(r.night_date.date()),
                    regime=label,
                    primary_driver=r.primary_driver,
                )
            )
    return picks
