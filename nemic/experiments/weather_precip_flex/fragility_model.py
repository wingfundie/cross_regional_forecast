"""Phase 3. Nominal issue-time replay of weather fragility, never live-certified.

Run with python -m nemic.experiments.weather_precip_flex.fragility_model
All splits are by AEST delivery date. Model and lead never share fitted parameters.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import highspy
import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .config import CORE, GFS, OUT, STATIONS
from .events import DATE, LABELS, LEAD, RESULTS, digest

SEED = 31723
DRAWS = 1000
PANELS = {
    "common": "daily_event_panel_2024_2026",
    "long": "daily_long_gfs_panel_2021_2026",
}
FOLDS = {
    "common": [
        ("2025-03-14", "2025-03-22", "2025-08-31"),
        ("2025-08-31", "2025-09-08", "2025-12-31"),
        ("2025-12-31", "2026-01-08", "2026-04-30"),
        ("2026-04-30", "2026-05-08", "2026-08-31"),
        ("2026-08-31", "2026-09-08", "2026-12-15"),
    ],
    "long": [
        (f"{y}-08-24", f"{y}-09-01", f"{y+1}-08-31" if y < 2026 else "2026-12-15")
        for y in range(2022, 2027)
    ],
}
CONDITIONS = ("elev_p85_prior", "elev_hot30")
TARGETS = ("bust_era5_3c", "precip_bust_3c", "precip_timing_bust_3c", "rerate_3c")
QUANTILES = {"q10": 0.10, "q25": 0.25}
B0, B1, B2 = "B0_base_rate", "B1_naive_det_rain", "B2_raw_multimodel"
M1, M2 = "M1_regularized_logit_or_qr", "M2_lgbm_exante"
RAW = "raw_intermodel_min"
OLDER = {1: (3, 2), 2: (5, 3), 3: (5,), 5: ()}
CALENDAR = ("sin_doy", "cos_doy", "state", "role")
TEMP = ("tmax_c", "tmax_hour_aest", "t_peak_mean_c", "tmax_minus_p85_prior")
THERMO = tuple(
    """precip_day_mm precip_peak_mm precip_prepeak_mm precip_post_mm precip_solar_weighted
    precip_onset_hr has_fcst_onset fcst_onset_minus_peak_hr cloud_peak_mean sw_peak_mean
    dewpoint_peak q2_gkg wbd_peak_mean u_mean_ms v_mean_ms cooling_wind_frac""".split()
)
RING = tuple(
    """ring_precip_peak_max ring_precip_peak_mean ring_wet_frac ring_precip_day_max
    ring_cloud_peak_max ring_precip_onset_earliest_hr ring_W_precip_peak ring_S_precip_peak
    ring_E_precip_peak ring_N_precip_peak ring_minus_site_precip_peak""".split()
)
CROSS = tuple(
    """intermodel_tmax_spread intermodel_tmax_min det_minus_other_model_tmax
    tmax_minus_intermodel_min intermodel_precip_peak_max intermodel_onset_spread other_model_wetter_flag""".split()
)
CLIMATE = ("soi_lag1m", "aao_lag1d")
BASELINES = {
    B1: ("precip_peak_mm", "precip_day_mm", "cloud_peak_mean"),
    B2: (
        "intermodel_min_minus_tmax",
        "intermodel_tmax_spread",
        "intermodel_precip_peak_max",
    ),
}


def drift(lead, long=False):
    fields = ("tmax",) if long else ("tmax", "precip_peak", "onset_hr")
    return tuple(
        f"drift_d{old}_to_d{lead}_{field}" for old in OLDER[lead] for field in fields
    )


ISSUE_TIME_FEATURES = {
    lead: frozenset(
        CALENDAR
        + TEMP
        + THERMO
        + CROSS
        + CLIMATE
        + drift(lead)
        + ("site", "intermodel_min_minus_tmax")
        + (RING + ("cape_max", "gfs_cape_max") if lead != 5 else ())
    )
    for lead in OLDER
}
FORBIDDEN = re.compile(r"^(?:d\d+_|era5_|metar_|delta_|rerate_|bust_|p85_c|elev_)")


def check_features(columns, lead):
    for col in columns:
        if col not in ISSUE_TIME_FEATURES[lead] or FORBIDDEN.match(col):
            raise AssertionError(f"Unsafe D{lead} feature {col}")
        if col.startswith("drift_") and col not in drift(lead):
            raise AssertionError(f"Wrong drift vintage {col}")


def groups(lead, model, long):
    if long:
        return {"own": TEMP + CALENDAR + ("site",), "drift": drift(lead, True)}
    cape = lead != 5
    return {
        "own": TEMP
        + CALENDAR
        + THERMO
        + (("cape_max",) if cape and model == GFS else ()),
        "ring": RING if lead != 5 else (),
        "spread": CROSS + (("gfs_cape_max",) if cape and model != GFS else ()),
        "drift": drift(lead),
        "climate": CLIMATE,
    }


def prepare(x, long):
    x[DATE] = pd.to_datetime(x[DATE])
    keys = ["site", DATE, "model", LEAD]
    if x.duplicated(keys).any():
        raise ValueError("Duplicate daily forecast")
    x["issue_date_proxy"] = x[DATE] - pd.to_timedelta(x[LEAD], unit="D")
    # Phase 1 uses years strictly before valid year. Freeze before issue year
    # instead for the first L days of January, via last year's same-day curve.
    by_site = x.drop_duplicates(["site", DATE]).set_index(["site", DATE])
    cross_year = x.issue_date_proxy.dt.year < x[DATE].dt.year
    ix = pd.MultiIndex.from_arrays(
        [x.site[cross_year], x.loc[cross_year, DATE] - pd.DateOffset(years=1)]
    )
    x.loc[cross_year, "p85_prior_c"] = by_site.p85_prior_c.reindex(ix).to_numpy()
    prior = (
        x.tmax_c.ge(x.p85_prior_c)
        .astype("boolean")
        .where(x.p85_prior_c.notna() & x.tmax_c.notna())
    )
    if not prior[~cross_year].equals(x.elev_p85_prior[~cross_year]):
        raise AssertionError("Prior threshold inconsistent")
    changes = int((prior.fillna(False) != x.elev_p85_prior.fillna(False)).sum())
    x["elev_p85_prior"] = prior
    if not x.elev_hot30.fillna(False).eq(x.tmax_c.ge(30)).all():
        raise AssertionError("Non-deterministic threshold")
    x["tmax_minus_p85_prior"] = x.tmax_c - x.p85_prior_c
    angle = 2 * np.pi * x[DATE].dt.dayofyear / 365.25
    x["sin_doy"], x["cos_doy"] = np.sin(angle), np.cos(angle)
    if not long:
        # Shift the already lagged indices back another L days.
        climate = x.drop_duplicates(DATE).set_index(DATE)[list(CLIMATE)]
        x[list(CLIMATE)] = climate.reindex(x.issue_date_proxy).to_numpy()
        gfs = x[x.model == GFS].set_index(["site", DATE, LEAD])
        x["gfs_cape_max"] = gfs.cape_max.reindex(
            pd.MultiIndex.from_frame(x[["site", DATE, LEAD]])
        ).to_numpy()
        x["has_fcst_onset"] = (
            x.precip_onset_hr.notna().astype(float).where(x.precip_06_23.notna())
        )
        x["fcst_onset_minus_peak_hr"] = x.precip_onset_hr - x.tmax_hour_aest
        x["tmax_minus_intermodel_min"] = x.tmax_c - x.intermodel_tmax_min
        x["intermodel_min_minus_tmax"] = -x.tmax_minus_intermodel_min
        wet = x.intermodel_precip_peak_max - x.precip_peak_mm
        x["other_model_wetter_flag"] = wet.gt(0).astype(float).where(wet.notna())
        x["ring_minus_site_precip_peak"] = x.ring_precip_peak_max - x.precip_peak_mm
        for target, labels in zip(TARGETS[1:3], (LABELS[:2], LABELS[:1])):
            x[target] = (x.bust_era5_3c & x.era5_attribution.isin(labels)).where(
                ~x.bust_era5_3c | x.era5_attribution_available
            )
    # Construct drift independently and check the supplied same-model features.
    for lead, older in OLDER.items():
        mask = x[LEAD].eq(lead)
        index = pd.MultiIndex.from_frame(x.loc[mask, keys[:-1]])
        for old in older:
            prev = x[x[LEAD] == old].set_index(keys[:-1]).reindex(index)
            for field, name in (
                ("tmax_c", "tmax"),
                ("precip_peak_mm", "precip_peak"),
                ("precip_onset_hr", "onset_hr"),
            ):
                if field not in x:
                    continue
                diff = x.loc[mask, field].to_numpy() - prev[field].to_numpy()
                col = f"drift_d{old}_to_d{lead}_{name}"
                if not long:
                    np.testing.assert_allclose(x.loc[mask, col], diff, equal_nan=True)
                x.loc[mask, col] = diff
    return x, changes


def design(frame, cols, lead):
    check_features(cols, lead)
    if not frame[LEAD].eq(lead).all():
        raise AssertionError("Mixed lead")
    X = frame.loc[:, list(cols)]
    check_features(X.columns, lead)
    # Fixed geography from configuration, no categories learned from future rows.
    arrays, indices = [], {}
    for c in X:
        start = len(arrays)
        if c in ("site", "state", "role"):
            levels = sorted(
                CORE if c == "site" else {getattr(s, c) for s in CORE.values()}
            )
            arrays.extend(X[c].eq(level).to_numpy(float) for level in levels[1:])
        else:
            arrays.append(X[c].to_numpy(float, na_value=np.nan))
        indices[c] = list(range(start, len(arrays)))
    return np.column_stack(arrays), indices


def scaled(X, n):
    train = X[:n]
    med = np.zeros(X.shape[1])
    ok = np.isfinite(train).any(axis=0)
    med[ok] = np.nanmedian(train[:, ok], axis=0)
    filled = np.where(np.isfinite(X), X, med)
    return StandardScaler().fit(filled[:n]).transform(filled)


def linear(X, y, q):
    return fit_linear(X[:len(y)], y, q, X[len(y):])[0]


def fit_linear(X, y, q, test):
    """Return both the existing linear predictions and their fitted parameters."""
    if q:
        # Dual of mean pinball + .012 * ||beta||_1. Each row multiplier
        # recovers one primal coefficient, with the intercept unpenalized.
        from scipy.sparse import csr_matrix

        n = len(y)
        A = csr_matrix(np.column_stack([np.ones(n), X[:n]]).T)
        bounds = np.r_[0.0, np.full(X.shape[1], n * 0.012)]
        solver = highspy.Highs()
        solver.setOptionValue("output_flag", False)
        solver.setOptionValue("threads", 1)
        solver.addCols(n, y, np.full(n, q - 1), np.full(n, q), 0, [], [], [])
        solver.addRows(len(bounds), -bounds, bounds, A.nnz, A.indptr, A.indices, A.data)
        solver.setMaximize()
        solver.run()
        if solver.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise ArithmeticError("Linear QR failed")
        beta = np.array(solver.getSolution().row_dual)
        return test @ beta[1:] + beta[0], beta
    if np.unique(y).size == 1:
        rate = (y.sum() + 0.5) / (len(y) + 1)
        return np.full(len(test), rate), np.r_[np.log(rate / (1 - rate)), np.zeros(X.shape[1])]
    model = LogisticRegression(C=0.07, max_iter=500, tol=1e-6)
    model.fit(X[: len(y)], y)
    return model.predict_proba(test)[:, 1], np.r_[model.intercept_, model.coef_[0]]


def tree(X, y, q):
    ds = lgb.Dataset(X, label=y, free_raw_data=True)
    params = dict(
        objective="quantile" if q else "binary",
        alpha=q or 0.5,
        learning_rate=0.07,
        num_leaves=7,
        min_data_in_leaf=22,
        lambda_l2=4.0,
        max_bin=31,
        verbosity=-1,
        num_threads=1,
        seed=SEED,
        force_col_wise=True,
    )
    return lgb.train(params, ds, num_boost_round=50)


def calibrate(X, y, early, hold):
    """Platt scaling with ridge towards the identity for rare events."""
    if np.unique(y[early]).size < 2 or np.unique(y[hold]).size < 2:
        return 1.0, 0.0, False
    z = tree(X[early], y[early], None).predict(X[hold], raw_score=True, num_threads=1)
    return platt(z, y[hold])


def platt(z, labels):

    def loss(ab):
        r = ab[0] * z + ab[1]
        return np.sum(np.logaddexp(0, r) - labels * r) + 2 * (
            (ab[0] - 1) ** 2 + ab[1] ** 2
        )

    fit = minimize(loss, [1.0, 0.0], bounds=[(0.05, 4), (-4, 4)])
    if not fit.success:
        raise ArithmeticError(fit.message)
    return float(fit.x[0]), float(fit.x[1]), True


def permute(test, group, indices, rng):
    """One common OOS row permutation for each group or original feature."""
    order = rng.permutation(len(test))
    chunks = {"original": test}
    for name, cols in list(group.items()) + [(c, (c,)) for c in indices]:
        if not cols:
            continue
        idx = [i for c in cols for i in indices[c]]
        a = test.copy()
        a[:, idx] = test[order][:, idx]
        chunks[name] = a
    return list(chunks), np.vstack(list(chunks.values()))


def fit_fold(data, meta, number, fold, audit):
    panel, lead, model = meta["panel"], meta["lead_days"], meta["model"]
    long = panel == "long"
    end, start, stop = map(pd.Timestamp, fold)
    tr = data[DATE] <= end
    te = data[DATE].between(start, stop)
    if (
        start - end != pd.Timedelta(days=8)
        or data.loc[te, "issue_date_proxy"].min() <= end
    ):
        raise AssertionError("Purge failed")
    if not te.any():
        return None, {}
    train = data.loc[tr]
    test = data.loc[te]
    n = len(train)
    cut = train[DATE].drop_duplicates().iloc[int(0.75 * train[DATE].nunique())]
    early = (train[DATE] < cut - pd.Timedelta(days=7)).to_numpy()
    hold = (train[DATE] >= cut).to_numpy()
    states = test.state.to_numpy()
    group = groups(lead, model, long)
    specs = {} if long else dict(BASELINES)
    features = ()
    for stage, cols in group.items():
        if cols:
            features += cols
            specs[stage] = features
    targets = [TARGETS[0], TARGETS[-1]] if long else list(TARGETS)
    info = [
        "model",
        LEAD,
        DATE,
        "issue_date_proxy",
        "site",
        "region",
        "state",
        "role",
        "tmax_c",
        "delta_era5_c",
        "delta_d0_c",
        "metar_station",
        "bust_metar_3c",
        "metar_rain_wx",
        *targets,
    ]
    if not long:
        info += [
            "era5_attribution",
            "intermodel_tmax_min",
            "precip_peak_mm",
            "ring_precip_peak_max",
        ]
    out = {c: test[c].to_numpy() for c in info}
    out.update(panel=panel, condition=meta["condition"], fold=number)
    Y = {}
    for t in targets + list(QUANTILES):
        q = QUANTILES.get(t)
        field = "delta_era5_c" if q else t
        y = Y[t] = train[field].to_numpy(float)
        if q:
            out[t + "__" + B0] = np.quantile(y, q)
            if not long:
                out[t + "__" + RAW] = test.intermodel_min_minus_tmax.to_numpy()
        else:
            rates = train.groupby("state")[field].mean()
            out[t + "__" + B0] = np.array(
                [rates.get(s, y.mean()) for s in states], float
            )
    rng = np.random.default_rng(SEED + number)
    importance = {}
    combined = pd.concat([train, test], ignore_index=True)
    for stage, cols in specs.items():
        X, indices = design(combined, cols, lead)
        Z = scaled(X, n)
        baseline = stage in BASELINES
        # The headline M1/M2 exclude climate because published vintages are unknown.
        final = stage == ("drift" if lead != 5 else ("own" if long else "spread"))
        suffix = "" if final else "__" + stage
        explain = not long and (final or stage == "climate")
        if explain:
            names, batch = permute(
                X[n:],
                {
                    k: v
                    for k, v in group.items()
                    if k != "climate" or stage == "climate"
                },
                indices,
                rng,
            )
        for t, y in Y.items():
            q = QUANTILES.get(t)
            key = t + "__"
            out[key + (stage if baseline else M1 + suffix)] = linear(Z, y, q)
            if baseline:
                continue
            a, b, cal = (1.0, 0.0, False) if q else calibrate(X[:n], y, early, hold)
            if not q:
                audit.append(
                    dict(
                        **meta,
                        fold=number,
                        stage=stage,
                        target=t,
                        n_train=n,
                        events=int(y.sum()),
                        n_test=len(test),
                        cal_start=str(cut.date()),
                        n_fit=int(early.sum()),
                        n_hold=int(hold.sum()),
                        events_hold=int(y[hold].sum()),
                        slope=a,
                        intercept=b,
                        calibrated=cal,
                    )
                )
            matrix = batch if explain else X[n:]
            if np.unique(y).size == 1:
                pred = np.full(len(matrix), y[0] if q else (y.sum() + 0.5) / (n + 1))
            else:
                estimator = tree(X[:n], y, q)
                pred = estimator.predict(matrix, raw_score=True, num_threads=1)
                if not q:
                    pred = expit(a * pred + b)
            out[key + M2 + suffix] = pred[: len(test)]
            if explain:
                importance[(t, stage)] = pd.DataFrame(
                    pred.reshape(-1, len(test)).T, columns=names
                )
    return pd.DataFrame(out), importance


def ranking(y, p):
    """Tie-aware average precision, ROC and fractional budget alerts."""
    order = np.argsort(-p, kind="stable")
    ends = np.r_[np.flatnonzero(np.diff(p[order])), len(y) - 1]
    tp = y[order].cumsum()[ends]
    inc = np.diff(tp, prepend=0)
    size = ends + 1
    prec = tp / size
    positives = tp[-1]
    ap = (prec @ inc) / positives if positives else np.nan
    fp = size - tp
    auc = (
        ((tp - 0.5 * inc) @ np.diff(fp, prepend=0)) / (positives * fp[-1])
        if positives and fp[-1]
        else np.nan
    )
    metrics = dict(
        pr_auc=ap,
        roc_auc=auc,
        precision_at_50_recall=(
            prec[np.searchsorted(tp, 0.5 * positives)] if positives else np.nan
        ),
    )
    for budget in (10, 20):
        k = int(np.ceil(len(y) * budget / 100))
        at = np.searchsorted(size, k)
        previous = size[at - 1] if at else 0
        fraction = (k - previous) / (size[at] - previous)
        hits = tp[at] - inc[at] * (1 - fraction)
        precision = hits / k
        prefix = f"top{budget}_"
        metrics.update(
            {
                prefix + "precision": precision,
                prefix + "alerts": k,
                prefix + "false_alerts": k - hits,
                prefix + "lift": precision / y.mean() if positives else np.nan,
                prefix + "recall": hits / positives if positives else np.nan,
            }
        )
    return metrics


def pinball(y, p, q):
    d = y - p
    return np.maximum(q * d, (q - 1) * d).mean()


def explain_scores(frame, perms, meta, tables):
    for (target, stage), parts in perms.items():
        q = QUANTILES.get(target)
        y = frame["delta_era5_c" if q else target].to_numpy(float)
        predictions = pd.concat(parts, ignore_index=True)

        def score(p):
            return -pinball(y, p, q) if q else ranking(y, p)["pr_auc"]

        ref = score(predictions.original.to_numpy())
        rows = []
        for name in predictions.columns[1:]:
            group = name in ("own", "ring", "spread", "drift", "climate")
            rows.append(
                dict(
                    **meta,
                    target=target,
                    stage=stage,
                    method=M2,
                    n=len(y),
                    name=name,
                    kind="group" if group else "feature",
                    metric="pinball_increase" if q else "pr_auc_drop",
                    importance=ref - score(predictions[name].to_numpy()),
                )
            )
        counts = defaultdict(int)
        for row in sorted(rows, key=lambda r: -r["importance"]):
            kind = row["kind"]
            counts[kind] += 1
            if counts[kind] <= 15:
                tables["feature_importance"].append(dict(**row, rank=counts[kind]))


def resample_weights(days, rng):
    # Non-overlapping seven-day calendar blocks keep contemporaneous sites together.
    _, block = np.unique(
        (days - days.min()).astype("timedelta64[D]").astype(int) // 7,
        return_inverse=True,
    )
    m = block.max() + 1
    draws = rng.multinomial(m, np.full(m, 1 / m), size=DRAWS)
    return draws[:, block].astype(np.int32)


def bootstrap(y, p, w):
    order = np.argsort(-p)
    ends = np.r_[np.flatnonzero(np.diff(p[order])), len(y) - 1]
    counts = w[:, order]
    total = np.cumsum(counts, axis=1, dtype=np.int32)[:, ends]
    tp = np.cumsum(counts * y[order].astype(np.int32), axis=1, dtype=np.int32)[:, ends]
    inc = np.diff(tp, axis=1, prepend=np.int32(0))
    with np.errstate(invalid="ignore", divide="ignore"):
        ap = (inc * (tp / np.maximum(1, total))).sum(axis=1) / tp[:, -1]
    return ap, w @ ((y - p) ** 2)


def intervals(base, ref, candidate):
    with np.errstate(invalid="ignore", divide="ignore"):
        diffs = {
            "delta_pr_auc": candidate[0] - ref[0],
            "delta_bss": (ref[1] - candidate[1]) / base[1],
        }
    stats = {}
    for name, d in diffs.items():
        valid = d[np.isfinite(d)]
        stats[name + "_draws"] = len(valid)
        lo, hi = (
            np.quantile(valid, [0.025, 0.975])
            if len(valid) >= 0.9 * DRAWS
            else (np.nan, np.nan)
        )
        stats[name + "_lo"], stats[name + "_hi"] = lo, hi
    return stats


def reliability(y, p, labels, tables, save):
    bins = np.minimum((p * 10).astype(int), 9)
    n = np.bincount(bins, minlength=10)
    observed = np.bincount(bins, weights=y, minlength=10)
    predicted = np.bincount(bins, weights=p, minlength=10)
    if save:
        for i in range(10):
            tables["reliability_bins"].append(
                dict(
                    **labels,
                    bin_lo=i / 10,
                    bin_hi=(i + 1) / 10,
                    n=int(n[i]),
                    events=int(observed[i]),
                    mean_probability=predicted[i] / n[i] if n[i] else np.nan,
                    observed_rate=observed[i] / n[i] if n[i] else np.nan,
                )
            )
    return np.abs(observed - predicted).sum() / len(y)


def metar_scores(frame, p, labels, tables):
    station = frame.metar_station.to_numpy()
    actual = frame.bust_metar_3c.to_numpy(float, na_value=np.nan)
    rain = frame.metar_rain_wx.to_numpy(float, na_value=np.nan)
    for budget in (10, 20):
        k = int(np.ceil(len(p) * budget / 100))
        threshold = np.sort(p)[-k]
        w = (p > threshold).astype(float)
        w[p == threshold] = (k - w.sum()) / (p == threshold).sum()
        for airport in ["all", *STATIONS]:
            mask = np.isfinite(actual)
            if airport != "all":
                mask &= station == airport
            alerts = w[mask].sum()
            hits = w[mask] @ actual[mask]
            wet = mask & np.isfinite(rain)
            tables["metar_alerts"].append(
                dict(
                    **labels,
                    station=airport,
                    top_pct=budget,
                    verified_n=int(mask.sum()),
                    base_rate=actual[mask].mean() if mask.any() else np.nan,
                    verified_alerts=alerts,
                    hits=hits,
                    hit_rate=hits / alerts if alerts else np.nan,
                    rain_verified_alerts=w[wet].sum(),
                    rain_hits=w[wet] @ rain[wet],
                )
            )


def skill(loss, base):
    return 1 - loss / base if base else np.nan


def ablation(scores, labels, metric, tables):
    for method in (M1, M2):
        prev = None
        for stage in ("own", "ring", "spread", "drift", "climate"):
            key = method + "__" + stage
            if key not in scores:
                continue
            vals = scores[key]
            delta = (
                {"increment_" + m: vals[m] - prev[m] for m in metric}
                if prev is not None
                else {}
            )
            tables["feature_ablation"].append(
                dict(
                    **labels,
                    method=method,
                    stage=stage,
                    **{m: vals[m] for m in metric},
                    **delta,
                )
            )
            prev = vals


def evaluate(frame, meta, tables):
    long = meta["panel"] == "long"
    lead = meta[LEAD]
    last = "drift" if lead != 5 else ("own" if long else "spread")
    rng = np.random.default_rng(SEED)
    for state in ("all", "NSW", "VIC", "QLD"):
        part = frame if state == "all" else frame[frame.state == state]
        for fold, sub in [("all", part), *part.groupby("fold")]:
            pooled = fold == "all"
            w = (
                resample_weights(sub[DATE].to_numpy(), rng)
                if pooled and not long
                else None
            )
            targets = (TARGETS[0], TARGETS[-1]) if long else TARGETS
            for t in (*targets, *QUANTILES):
                q = QUANTILES.get(t)
                y = sub["delta_era5_c" if q else t].to_numpy(float)
                labels = dict(**meta, state=state, fold=fold, target=t)
                preds = {
                    c.split("__", 1)[1]: sub[c].to_numpy(float)
                    for c in sub
                    if c.startswith(t + "__")
                }
                if not all(np.isfinite(p).all() for p in preds.values()):
                    raise ValueError("Missing prediction on matched sample")
                scores = {}
                if q:
                    base = pinball(y, preds[B0], q)
                    raw = np.nan if long else pinball(y, preds[RAW], q)
                else:
                    base = np.mean((y - preds[B0]) ** 2)
                    if w is not None:
                        base_draws = bootstrap(y, preds[B0], w)
                        ref_draws = bootstrap(y, preds[B2], w)
                for method, p in preds.items():
                    tag = dict(**labels, method=method)
                    main = "__" not in method
                    if q:
                        loss = pinball(y, p, q)
                        result = dict(
                            n=len(y),
                            pinball=loss,
                            pinball_skill=skill(loss, base),
                            skill_vs_raw_min=skill(loss, raw),
                            coverage=(y <= p).mean(),
                            mean_delta_forecast=p.mean(),
                            nominal=q,
                        )
                    else:
                        result = ranking(y, p)
                        loss = np.mean((y - p) ** 2)
                        result.update(
                            n=len(y),
                            events=int(y.sum()),
                            rate=y.mean(),
                            mean_probability=p.mean(),
                            brier=loss,
                            bss=skill(loss, base),
                            ece=reliability(y, p, tag, tables, pooled and main),
                        )
                        if main:
                            if w is not None:
                                draws = (
                                    base_draws
                                    if method == B0
                                    else (
                                        ref_draws
                                        if method == B2
                                        else bootstrap(y, p, w)
                                    )
                                )
                                result.update(intervals(base_draws, ref_draws, draws))
                            if pooled and state == "all":
                                metar_scores(sub, p, tag, tables)
                    scores[method] = result
                if not long:
                    for method, result in scores.items():
                        if q:
                            result["delta_pinball_skill"] = (
                                result["pinball_skill"] - scores[B2]["pinball_skill"]
                            )
                        else:
                            result["delta_pr_auc"] = (
                                result["pr_auc"] - scores[B2]["pr_auc"]
                            )
                            result["delta_bss"] = result["bss"] - scores[B2]["bss"]
                dest = tables["quantile_scores" if q else "classification_scores"]
                for method, result in scores.items():
                    if "__" not in method:
                        dest.append(dict(**labels, method=method, **result))
                for method in (M1, M2):
                    scores[method + "__" + last] = scores[method]
                ablation(
                    scores,
                    dict(**labels, n=len(y)),
                    (
                        ["pinball", "pinball_skill", "coverage"]
                        if q
                        else ["pr_auc", "bss", "ece"]
                    ),
                    tables,
                )


def task(args):
    data, meta = args
    with threadpool_limits(limits=1):
        tables = defaultdict(list)
        preds = []
        permutations = defaultdict(list)
        for num, fold in enumerate(FOLDS[meta["panel"]], 1):
            f, shuffles = fit_fold(data, meta, num, fold, tables["calibration"])
            if f is not None:
                preds.append(f)
                for key, v in shuffles.items():
                    permutations[key].append(v)
        frame = pd.concat(preds, ignore_index=True)
        if frame.duplicated(["site", DATE]).any():
            raise AssertionError("Repeated OOS row")
        evaluate(frame, meta, tables)
        explain_scores(frame, permutations, meta, tables)
        compact = frame[[c for c in frame if c.count("__") < 2]].copy()
        return compact, tables


def jobs(manifest):
    reference = json.loads((RESULTS / "phase1_events_and_trends.json").read_text())[
        "panels"
    ]
    for panel, name in PANELS.items():
        path = OUT / (name + ".parquet")
        sha = digest(path)
        if sha != reference[name]["sha256"]:
            raise AssertionError("Source panel hash mismatch")
        data = pd.read_parquet(path)
        x, changes = prepare(data, panel == "long")
        manifest["inputs"][name] = dict(
            sha256=sha,
            rows=len(x),
            first=str(x[DATE].min().date()),
            last=str(x[DATE].max().date()),
            new_year_p85_membership_changes=changes,
        )
        for (model, lead), part in x[x.model.isin([GFS, "ecmwf_ifs025"])].groupby(
            ["model", LEAD]
        ):
            for condition in CONDITIONS:
                sample = part[part[condition]].sort_values([DATE, "site"])
                required = ["delta_era5_c", "rerate_3c", "bust_era5_3c"]
                if panel == "common":
                    required += [*TARGETS[1:3], "intermodel_tmax_min"]
                eligible = sample.dropna(subset=required).copy()
                meta = dict(
                    panel=panel, model=model, lead_days=int(lead), condition=condition
                )
                manifest["samples"].append(
                    dict(
                        **meta,
                        eligible=len(eligible),
                        excluded=len(sample) - len(eligible),
                    )
                )
                yield eligible, meta


METHODS = {
    "scope": "Archive replay in fixed AEST. Previous-day offsets may stitch runs. No measured receipt or publication timestamps, including ERA5 labels and revised SOI/AAO. No operational issue-time certification.",
    "audit": "Exact raw feature allowlists checked before encoding. Same model older drifts rebuilt and verified. No outcome fields passed to X. Input hashes matched to Phase 1.",
    "time": "Nominal issue date = valid date minus lead. Prior site P85 uses only years before issue year. January crossovers use same calendar day curve from previous year. Prior unavailable for initial history. Climate reindexed to issue date before using prior month/day. Missing values never backfilled.",
    "conditioning": "Separate fits for prior-P85 and >=30 C. Common support across all candidates and targets within each condition. Missing sharp attribution excluded. Non-bust is negative even if rain attribution unknown. Long panel excludes precip targets.",
    "targets": "ERA5 Tmax minus own <= -3 C. Precip subset uses first two Phase 1 labels. Timing subset first label only. Rerate uses D0 minus own <= -3 C, including D5. q10/q25 for ERA5 minus own.",
    "benchmark": "B0 training state rate or unconditional training quantile. B1 rain/cloud, B2 minimum minus own, spread and peak precip max. Raw minimum evaluated as delta. B1/B2 use same linear estimators as M1. No climate in headline models.",
    "ladder": "Cumulative stages. Own includes calendar/location and GFS CAPE for GFS D1-3. Ring is GFS, spread includes GFS CAPE for ECMWF D1-3. D5 skips ring and drift. Climate last sensitivity only. Long = own temperature, calendar and site, then older temperature drift where available.",
    "fit": "Separate expanding fits by condition, model, lead. States pooled in fitting, scored separately and together. Seven clear days before each test. Training median fill (zero for all missing) and standard scaling for linear models. L2 logistic C=.07. Linear QR alpha=.012. Native missing values for LightGBM, 50 trees, 7 leaves, rate .07, min leaf 22, L2=4.",
    "calibration": "M2 Platt logit fitted on last quarter of training delivery dates after inner seven-day purge, positive slope ridge toward identity. Refit tree on outer training. Identity fallback if either inner sample single class. Single-class outer training uses Jeffreys smoothed rate. Linear logistic probabilities direct.",
    "alerts": "Average precision with tied scores grouped. ECE ten equal-width bins. Precision at first recall >=50%. Top budget ceil(n*p) fractional ties. Retrospective OOS ranks, not fixed operational thresholds. Undefined metrics blank. METAR all and individual airport hits count observed temperature busts among pooled alerts with station observations. Rain codes are separate proxies, not timing validation.",
    "intervals": "Paired non-overlapping seven-day AEST date block resampling over occupied blocks, all sites together, 1000 percentile draws on pooled folds within each state and overall. Delta candidate minus B2. Suppress below 900 valid draws. Exploratory, no multiplicity adjustment.",
    "importance": "One seeded joint row permutation per outer test fold for each original variable/group, pooled OOS score reduction. Top 15 variables and all groups for M2 with and without climate. Correlated features can mask each other.",
    "replay": "Read predictions with pandas float_precision='round_trip' to preserve exact ties. Filter by panel and condition before aggregation. Cases repeat across leads, models and overlapping conditioning sets.",
}


def run():
    RESULTS.mkdir(exist_ok=True)
    manifest = dict(
        methods=METHODS,
        seed=SEED,
        draws=DRAWS,
        folds=FOLDS,
        inputs={},
        samples=[],
        code_sha256=digest(Path(__file__)),
        csv_sha256={},
        versions=dict(
            highspy=highspy.Highs().version(),
            lightgbm=lgb.__version__,
            sklearn=sklearn.__version__,
            pandas=pd.__version__,
            numpy=np.__version__,
        ),
        issue_time_features={k: sorted(v) for k, v in ISSUE_TIME_FEATURES.items()},
        baselines=BASELINES,
        receipt_time_verified=False,
    )
    tables = defaultdict(list)
    scored = []
    with ProcessPoolExecutor(max_workers=2) as pool:
        for frame, results in pool.map(task, jobs(manifest)):
            print(
                frame.iloc[0][["panel", "model", LEAD, "condition"]].tolist(),
                len(frame),
                flush=True,
            )
            scored.append(frame)
            for key, rows in results.items():
                tables[key].extend(rows)
    manifest["calibration"] = tables.pop("calibration")
    for key, rows in [
        *tables.items(),
        ("oos_predictions", pd.concat(scored, ignore_index=True)),
    ]:
        path = RESULTS / f"phase3_{key}.csv"
        precision = "%.17g" if key == "oos_predictions" else "%.10g"
        pd.DataFrame(rows).to_csv(path, index=False, float_format=precision)
        manifest["csv_sha256"][path.name] = digest(path)
    manifest["leakage_audit_pass"] = True
    path = RESULTS / "phase3_fragility_models.json"
    path.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf8")
    print(path, flush=True)


if __name__ == "__main__":
    run()
