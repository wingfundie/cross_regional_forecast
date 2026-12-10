"""U1: Repaired five-minute directional binding identification, constraint-family
taxonomy, border spell reconstruction, and exact SRA cash reconciliation.

Root causes fixed relative to v1 (`nemic/attribution/corridor_equations.py`):
1. Standing-table union across all 7 standing directories (`nos_binding_v1` + all six
   `constraint_*_2y` directories + `line_outage_risk_v1` supplements) with
   version-consistent sign fallback when an exact `(EFFECTIVEDATE, VERSIONNO)` row is
   missing from a single standing snapshot.
2. Zero cross-direction poisoning: missing factor/version metadata on one equation
   never invalidates the opposite direction or an unrelated active equation.
3. Two-tier auditable binding classification grounded in AEMO's published NEMDE duals:
   - Tier 1 (`tier1_exact_dual`): exact directional dual from `binding_count > 0` or
     standing-verified `EXPORTGENCONID`/`IMPORTGENCONID` with `|MARGINALVALUE| > 1e-9`.
   - Tier 2 (`tier2_named_setter_tight`): AEMO-named directional setter
     (`EXPORTGENCONID`/`IMPORTGENCONID`) absent from the standing snapshot (e.g. MNSP
     ROC/zero envelopes, FCAS `F_*`, or post-snapshot equations) that has
     `|MARGINALVALUE| > 1e-9` AND tight directional headroom (`<= 5.0 MW`).
   - Verified non-binding (`verified_nonbinding`): complete `DISPATCHCONSTRAINT` pricing
     run (`source_rows > 0`), valid headroom, not excluded, not binding, and either the
     named directional setter has `|MARGINALVALUE| <= 1e-9` or the interval is slack
     (`headroom > 50 MW`) without a published setter row.
4. Strict separation of the 35-month pre-coverage historical window (`2021-10` to
   `2024-08`) from the 22-month full physical-state window (`2024-09` to `2026-06`).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from nemic.attribution.v2 import (
    ALL_MONTHS,
    ASSET_TO_BORDER,
    ASSET_TO_IC,
    COVERAGE_MONTHS,
    DATA_V1_CORRIDORS,
    DIR_META,
    PRE_COVERAGE_MONTHS,
    ROOT,
    ROUTE_ORDER,
)


STANDING_DIRS = [
    ROOT / "data" / "nos_binding_v1" / "standing",
    ROOT / "data" / "constraint_qni_2y" / "standing",
    ROOT / "data" / "constraint_vni_2y" / "standing",
    ROOT / "data" / "constraint_vsa_2y" / "standing",
    ROOT / "data" / "constraint_murraylink_2y" / "standing",
    ROOT / "data" / "constraint_directlink_2y" / "standing",
    ROOT / "data" / "constraint_basslink_2y" / "standing",
]


@lru_cache(maxsize=1)
def load_unioned_standing() -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """Return (exact_signed_factor_series, fallback_sign_series, equation_meta_df)."""
    fac_frames: list[pd.DataFrame] = []
    eq_frames: list[pd.DataFrame] = []
    for d in STANDING_DIRS:
        fp = d / "SPDINTERCONNECTORCONSTRAINT.parquet"
        if fp.exists():
            fac_frames.append(
                pd.read_parquet(fp, columns=["INTERCONNECTORID", "GENCONID", "EFFECTIVEDATE", "VERSIONNO", "FACTOR"])
            )
        ep = d / "GENCONDATA.parquet"
        if ep.exists():
            eq_frames.append(
                pd.read_parquet(
                    ep,
                    columns=["GENCONID", "EFFECTIVEDATE", "VERSIONNO", "CONSTRAINTTYPE", "LIMITTYPE", "DESCRIPTION"],
                )
            )
    sup_fac = ROOT / "data" / "line_outage_risk_v1" / "supplement_SPDINTERCONNECTORCONSTRAINT.parquet"
    if sup_fac.exists():
        fac_frames.append(
            pd.read_parquet(sup_fac, columns=["INTERCONNECTORID", "GENCONID", "EFFECTIVEDATE", "VERSIONNO", "FACTOR"])
        )
    sup_eq = ROOT / "data" / "line_outage_risk_v1" / "supplement_GENCONDATA.parquet"
    if sup_eq.exists():
        eq_frames.append(
            pd.read_parquet(
                sup_eq,
                columns=["GENCONID", "EFFECTIVEDATE", "VERSIONNO", "CONSTRAINTTYPE", "LIMITTYPE", "DESCRIPTION"],
            )
        )

    fac = pd.concat(fac_frames, ignore_index=True)
    fac["EFFECTIVEDATE"] = pd.to_datetime(fac["EFFECTIVEDATE"])
    fac["VERSIONNO"] = pd.to_numeric(fac["VERSIONNO"], errors="coerce")
    fac["FACTOR"] = pd.to_numeric(fac["FACTOR"], errors="coerce")
    fac = fac.drop_duplicates(["INTERCONNECTORID", "GENCONID", "EFFECTIVEDATE", "VERSIONNO"])

    eq = pd.concat(eq_frames, ignore_index=True)
    eq["EFFECTIVEDATE"] = pd.to_datetime(eq["EFFECTIVEDATE"])
    eq["VERSIONNO"] = pd.to_numeric(eq["VERSIONNO"], errors="coerce")
    eq = eq.drop_duplicates(["GENCONID", "EFFECTIVEDATE", "VERSIONNO"])
    eq["sense"] = eq["CONSTRAINTTYPE"].map({"<=": 1.0, ">=": -1.0, "LE": 1.0, "GE": -1.0})

    merged = fac.merge(
        eq[["GENCONID", "EFFECTIVEDATE", "VERSIONNO", "sense"]],
        on=["GENCONID", "EFFECTIVEDATE", "VERSIONNO"],
        how="left",
    )
    merged["signed_factor"] = merged["FACTOR"] * merged["sense"]
    valid = merged.dropna(subset=["signed_factor"])

    exact_sf = valid.set_index(["INTERCONNECTORID", "GENCONID", "EFFECTIVEDATE", "VERSIONNO"])["signed_factor"]
    exact_sf = exact_sf[~exact_sf.index.duplicated(keep="last")]
    # Fast string-key dictionary for O(N) lookups across 22 months
    exact_keys = (
        valid["INTERCONNECTORID"].astype(str)
        + "|"
        + valid["GENCONID"].astype(str)
        + "|"
        + valid["EFFECTIVEDATE"].dt.strftime("%Y-%m-%d %H:%M:%S")
        + "|"
        + valid["VERSIONNO"].astype("Int64").astype(str)
    )
    exact_dict = dict(zip(exact_keys, valid["signed_factor"].to_numpy()))

    ic_gc = valid.groupby(["INTERCONNECTORID", "GENCONID"])["signed_factor"].agg(min_sf="min", max_sf="max")
    consistent = ic_gc[(ic_gc["min_sf"] * ic_gc["max_sf"]) > 0]
    fb_keys = [f"{ic}|{gc}" for ic, gc in consistent.index]
    fallback_dict = dict(zip(fb_keys, np.sign(consistent["min_sf"].to_numpy())))

    eq_latest = (
        eq.sort_values(["EFFECTIVEDATE", "VERSIONNO"])
        .drop_duplicates("GENCONID", keep="last")
        .set_index("GENCONID")[["LIMITTYPE", "DESCRIPTION"]]
    )
    return exact_dict, fallback_dict, eq_latest


def classify_constraint_family(setter_series: pd.Series, limittype_series: pd.Series, desc_series: pd.Series) -> pd.Series:
    """Map equation ID + standing LIMITTYPE/DESCRIPTION to a clean physical family.

    Operates on unique setter IDs (~1,500) rather than 2.3M rows for ~10x speedup.
    """
    u_set = pd.Series(setter_series.fillna("").astype(str).unique())
    lt_map = limittype_series.groupby(setter_series.fillna("").astype(str)).first()
    ds_map = desc_series.groupby(setter_series.fillna("").astype(str)).first()
    s = u_set
    lt = u_set.map(lt_map).fillna("").astype(str).str.lower()
    ds = u_set.map(ds_map).fillna("").astype(str).str.lower()

    is_nrm = s.str.startswith("#R") | s.str.contains(r"NRM|NEGRES|DISCR", case=False, regex=True) | ds.str.contains(
        r"negative residu|discretionary|ramping constraint", regex=True
    )
    is_roc_zero = s.str.contains(r"_ROC|_ZERO$|_RAMP|^DEFAULT$|_BID_|_NGZ$", regex=True)
    is_fcas = s.str.startswith("F_") | s.str.contains(r"ROCOF|UFLS|FCSPS", regex=True) | lt.str.contains(
        r"fcas|rocof|frequency", regex=True
    )
    is_volt = s.str.contains(r"\^\^|\^", regex=True) | lt.str.contains("voltage", regex=True) | ds.str.contains(
        "voltage", regex=True
    )
    is_trans = s.str.contains(r"::", regex=True) | lt.str.contains("transient", regex=True) | ds.str.contains(
        "transient", regex=True
    )
    is_osc = s.str.contains(r":", regex=True) & ~is_trans | lt.str.contains("oscillat|stability", regex=True)
    is_therm = s.str.contains(r">>|>", regex=True) | lt.str.contains("thermal", regex=True) | ds.str.contains(
        "overload|thermal", regex=True
    )

    u_out = np.select(
        [is_nrm, is_roc_zero, is_fcas, is_volt, is_trans, is_therm, is_osc],
        [
            "NRM / Discretionary",
            "MNSP Ramp / Bid Envelope",
            "ROCOF / UFLS / FCAS",
            "Voltage Stability",
            "Transient Stability",
            "Thermal",
            "Stability / System Strength",
        ],
        default="Other / Test Limit",
    )
    fam_dict = dict(zip(u_set.tolist(), u_out.tolist()))
    return setter_series.fillna("").astype(str).map(fam_dict)


@lru_cache(maxsize=24)
def repair_month_directional(ym: str) -> pd.DataFrame:
    """Load one month's `directional.parquet` and attach repaired v2 binding columns."""
    exact_dict, fallback_dict, eq_latest = load_unioned_standing()
    df = pd.read_parquet(DATA_V1_CORRIDORS / ym / "directional.parquet")
    df["ym"] = ym
    df["ic_id"] = df["asset"].map(ASSET_TO_IC)
    df["sign"] = df["direction"].map(lambda d: DIR_META[d][2])
    df["border"] = df["asset"].map(ASSET_TO_BORDER)

    # Preserve v1 classification for direct audit comparison
    v1_excl = df[["intervention_period", "admin_period", "violation", "discretionary"]].any(axis=1)
    df["v1_state"] = np.select(
        [v1_excl, df["binding"].eq(1), df["binding"].eq(0)],
        ["excluded", "binding", "non_binding"],
        default="unknown",
    )

    # Standing-table union recovery (O(N) dict lookup: exact version first, then consistent-sign fallback)
    ic_s = df["ic_id"].astype(str)
    set_s = df["setter"].fillna("").astype(str)
    eff_s = df["setter_effective"].dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
    ver_s = df["setter_versionno"].astype("Int64").astype(str)
    k_ex = (ic_s + "|" + set_s + "|" + eff_s + "|" + ver_s).tolist()
    k_fb = (ic_s + "|" + set_s).tolist()
    sf = np.array(
        [exact_dict.get(ke, fallback_dict.get(kf, np.nan)) for ke, kf in zip(k_ex, k_fb)],
        dtype=float,
    )
    setter_standing_ok = df["setter_exact"] | (np.isfinite(sf) & ((df["sign"] * sf) > 0))

    mv = df["setter_marginalvalue"].fillna(0.0).abs()
    vd = df["setter_violationdegree"].fillna(0.0).abs()
    s_str = df["setter"].fillna("")
    is_nrm_setter = s_str.str.startswith("#R") | s_str.str.contains(r"NRM|NEGRES|DISCR", case=False, regex=True)
    # Note: NRM/discretionary clamping is tracked explicitly as a physical state rather than blindly hidden!
    is_hard_excl = df["intervention_period"] | df["admin_period"] | df["violation"] | (df["setter_observed"] & (vd > 1e-9))
    is_nrm_clamp = (~is_hard_excl) & (df["discretionary"] | is_nrm_setter) & (
        df["binding_count"].gt(0) | (df["setter_observed"] & (mv > 1e-9)) | (df["headroom"] <= 5.0)
    )

    # Tier 1: exact directional dual from binding_count > 0 OR standing-verified named setter with |mv| > 1e-9
    t1_bind = (~is_hard_excl) & (~is_nrm_clamp) & (
        df["binding_count"].gt(0) | (df["setter_observed"] & setter_standing_ok & (mv > 1e-9))
    )
    # Tier 2: AEMO-named directional setter (EXPORTGENCONID / IMPORTGENCONID) with |mv| > 1e-9 AND headroom <= 5 MW
    t2_bind = (~is_hard_excl) & (~is_nrm_clamp) & (~t1_bind) & df["setter_observed"] & (mv > 1e-9) & (df["headroom"] <= 5.0)
    t2_slack_mv = (~is_hard_excl) & (~is_nrm_clamp) & (~t1_bind) & df["setter_observed"] & (mv > 1e-9) & (df["headroom"] > 5.0)

    # Verified non-binding: complete pricing run, valid headroom, not binding/excl, and either:
    # (a) named setter observed with zero marginal value, OR
    # (b) no setter published and headroom clearly slack (> 50 MW)
    v2_nonbind = (
        (~is_hard_excl)
        & (~is_nrm_clamp)
        & (~t1_bind)
        & (~t2_bind)
        & df["source_rows"].gt(0)
        & df["headroom"].notna()
        & ((df["setter_observed"] & (mv <= 1e-9)) | ((~df["setter_observed"]) & (df["headroom"] > 50.0)))
    )

    df["v2_tier"] = np.select(
        [is_hard_excl, is_nrm_clamp, t1_bind, t2_bind, v2_nonbind, t2_slack_mv],
        [
            "excluded_intervention_violation",
            "nrm_discretionary_clamp",
            "tier1_exact_dual",
            "tier2_named_setter_tight",
            "verified_nonbinding",
            "ambiguous_slack_dual",
        ],
        default="unknown",
    )
    df["v2_binding"] = np.where(
        is_hard_excl,
        np.nan,
        np.where(t1_bind | t2_bind | is_nrm_clamp, 1.0, np.where(v2_nonbind, 0.0, np.nan)),
    )
    df["v2_binding_ex_nrm"] = np.where(
        is_hard_excl | is_nrm_clamp,
        np.nan,
        np.where(t1_bind | t2_bind, 1.0, np.where(v2_nonbind, 0.0, np.nan)),
    )
    df["v2_unknown"] = df["v2_tier"].isin(["unknown", "ambiguous_slack_dual"])

    # Attach constraint family
    lt = df["setter"].map(eq_latest["LIMITTYPE"])
    ds = df["setter"].map(eq_latest["DESCRIPTION"])
    df["constraint_family"] = np.where(
        df["v2_binding"].eq(1.0),
        classify_constraint_family(df["setter"], lt, ds),
        np.where(df["v2_binding"].eq(0.0), "Unconstrained / Loss-Coupled", "Excluded / Unknown"),
    )

    # Flow-led vs Limit-led onset classification on 30-min pre-onset window (6 x 5-min intervals)
    df = df.sort_values(["asset", "direction", "time"]).reset_index(drop=True)
    grp = df.groupby(["asset", "direction"], sort=False)
    prev_bind = grp["v2_binding"].shift(1)
    df["v2_onset"] = df["v2_binding"].eq(1.0) & prev_bind.eq(0.0)
    flow_30 = grp["flow"].shift(6)
    limit_30 = grp["limit"].shift(6)
    df["flow_delta_30m"] = df["flow"] - flow_30
    df["limit_drop_30m"] = limit_30 - df["limit"]
    # Classify onset mechanism when both deltas are observed
    df["onset_mechanism"] = np.where(
        ~df["v2_onset"],
        "",
        np.where(
            df["limit_drop_30m"].fillna(0) > np.maximum(df["flow_delta_30m"].fillna(0), 25.0),
            "Limit-Led Contraction",
            np.where(
                df["flow_delta_30m"].fillna(0) > np.maximum(df["limit_drop_30m"].fillna(0), 25.0),
                "Flow-Led Surge",
                "Mixed / Marginal Drift",
            ),
        ),
    )
    return df


def run_binding_repair_and_cash_waterfall() -> dict[str, Any]:
    """Execute U1 across all 57 months (22 physical-coverage + 35 pre-coverage)."""
    cov_records: list[dict[str, Any]] = []
    onset_records: list[dict[str, Any]] = []
    fam_cash_records: list[pd.DataFrame] = []
    border_spell_records: list[dict[str, Any]] = []
    quarterly_recon_rows: list[pd.DataFrame] = []
    period_cash_rows: list[pd.DataFrame] = []

    # 1. Pre-coverage months (2021-10 .. 2024-08): pool cash explicitly labelled Pre-Coverage History
    for ym in PRE_COVERAGE_MONTHS:
        pp = pd.read_parquet(DATA_V1_CORRIDORS / ym / "pools.parquet")
        pp["ym"] = ym
        pp["quarter"] = pd.PeriodIndex(pd.to_datetime(pp["time"]) - pd.Timedelta(minutes=5), freq="Q").astype(str)
        pp["era"] = "Pre-Coverage History (Oct 2021-Aug 2024)"
        pp["border_state"] = "Pre-Coverage History (no 5-min dual panel)"
        period_cash_rows.append(
            pp.groupby(["direction", "era", "border_state"], as_index=False)[
                ["positive_cash", "negative_cash", "signed_cash"]
            ].sum()
        )
        quarterly_recon_rows.append(
            pp.groupby(["direction", "quarter"], as_index=False)[
                ["positive_cash", "negative_cash", "signed_cash"]
            ].sum()
        )

    # 2. Full physical-state coverage months (2024-09 .. 2026-06)
    border_assets_map = {
        "NSWQLD": ("QNI", "Directlink"),
        "QLDNSW": ("QNI", "Directlink"),
        "VICNSW": ("VNI",),
        "NSWVIC": ("VNI",),
        "VICSA": ("Heywood", "Murraylink"),
        "SAVIC": ("Heywood", "Murraylink"),
        "TASVIC": ("Basslink",),
        "VICTAS": ("Basslink",),
    }

    spell_panels = []
    for ym in COVERAGE_MONTHS:
        df = repair_month_directional(ym)
        pp = pd.read_parquet(DATA_V1_CORRIDORS / ym / "pools.parquet")
        pp["quarter"] = pd.PeriodIndex(pd.to_datetime(pp["time"]) - pd.Timedelta(minutes=5), freq="Q").astype(str)

        quarterly_recon_rows.append(
            pp.groupby(["direction", "quarter"], as_index=False)[
                ["positive_cash", "negative_cash", "signed_cash"]
            ].sum()
        )

        # Coverage & onset summary per (asset, direction)
        for (asset, direction), g in df.groupby(["asset", "direction"], sort=False):
            n = len(g)
            cov_records.append(
                {
                    "ym": ym,
                    "border": ASSET_TO_BORDER[asset],
                    "asset": asset,
                    "direction": direction,
                    "n_intervals": n,
                    "v1_binding": int((g["v1_state"] == "binding").sum()),
                    "v1_nonbinding": int((g["v1_state"] == "non_binding").sum()),
                    "v1_unknown": int((g["v1_state"] == "unknown").sum()),
                    "v1_excluded": int((g["v1_state"] == "excluded").sum()),
                    "v2_tier1_dual": int((g["v2_tier"] == "tier1_exact_dual").sum()),
                    "v2_tier2_setter": int((g["v2_tier"] == "tier2_named_setter_tight").sum()),
                    "v2_nrm_clamp": int((g["v2_tier"] == "nrm_discretionary_clamp").sum()),
                    "v2_nonbinding": int((g["v2_tier"] == "verified_nonbinding").sum()),
                    "v2_excluded": int((g["v2_tier"] == "excluded_intervention_violation").sum()),
                    "v2_unknown": int(g["v2_unknown"].sum()),
                    "v2_slack_mv_false_pos": int((g["v2_tier"] == "ambiguous_slack_dual").sum()),
                    "mean_flow_mw": float(g["flow"].mean()),
                    "mean_limit_mw": float(g["limit"].mean()),
                    "mean_headroom_mw": float(g["headroom"].mean()),
                    "mean_spread_bind": float(g.loc[g["v2_binding"].eq(1.0), "spread"].mean()),
                    "mean_spread_nonbind": float(g.loc[g["v2_binding"].eq(0.0), "spread"].mean()),
                }
            )
            on = g[g["v2_onset"]]
            onset_records.append(
                {
                    "ym": ym,
                    "border": ASSET_TO_BORDER[asset],
                    "asset": asset,
                    "direction": direction,
                    "n_onsets": int(len(on)),
                    "limit_led": int((on["onset_mechanism"] == "Limit-Led Contraction").sum()),
                    "flow_led": int((on["onset_mechanism"] == "Flow-Led Surge").sum()),
                    "mixed_drift": int((on["onset_mechanism"] == "Mixed / Marginal Drift").sum()),
                    "med_flow_delta_30m": float(on["flow_delta_30m"].median()) if len(on) else np.nan,
                    "med_limit_drop_30m": float(on["limit_drop_30m"].median()) if len(on) else np.nan,
                }
            )

        # Border-level cash attribution & border-spell reconstruction (fixing v1's 0 NSW-QLD / 2 VIC-SA spells!)
        for direction, assets in border_assets_map.items():
            pdir = pp[pp["direction"] == direction].set_index("time").sort_index()
            if pdir.empty:
                continue
            sub = df[(df["direction"] == direction) & (df["asset"].isin(assets))]
            if len(assets) == 1:
                a0 = sub[sub["asset"] == assets[0]].set_index("time").reindex(pdir.index)
                b_state = np.select(
                    [
                        a0["v2_tier"] == "excluded_intervention_violation",
                        a0["v2_tier"] == "nrm_discretionary_clamp",
                        a0["v2_binding"].eq(1.0),
                        a0["v2_binding"].eq(0.0),
                    ],
                    [
                        "Excluded (Intervention / Violation)",
                        "NRM / Discretionary Clamp",
                        "Primary Link Binding",
                        "Unconstrained / Loss-Coupled",
                    ],
                    default="Residual Unknown",
                )
                fam = a0["constraint_family"].fillna("Residual Unknown").to_numpy()
                any_bind = a0["v2_binding"].eq(1.0).to_numpy()
                both_bind = any_bind.copy()
                v1_complete = (a0["v1_state"] != "unknown").to_numpy()
                v2_complete = (~a0["v2_unknown"]).to_numpy()
            else:
                a0 = sub[sub["asset"] == assets[0]].set_index("time").reindex(pdir.index)
                a1 = sub[sub["asset"] == assets[1]].set_index("time").reindex(pdir.index)
                b0 = a0["v2_binding"].eq(1.0)
                b1 = a1["v2_binding"].eq(1.0)
                nrm0 = a0["v2_tier"] == "nrm_discretionary_clamp"
                nrm1 = a1["v2_tier"] == "nrm_discretionary_clamp"
                ex0 = a0["v2_tier"] == "excluded_intervention_violation"
                ex1 = a1["v2_tier"] == "excluded_intervention_violation"
                unk = a0["v2_unknown"] | a1["v2_unknown"]
                b_state = np.select(
                    [
                        ex0 & ex1,
                        (ex0 | ex1 | unk),
                        nrm0 | nrm1,
                        b0 & b1,
                        b0 & (~b1),
                        (~b0) & b1,
                        (~unk) & (~b0) & (~b1),
                    ],
                    [
                        "Excluded (Intervention / Violation)",
                        "Incomplete Border",
                        "NRM / Discretionary Clamp",
                        f"Co-Binding ({assets[0]} + {assets[1]})",
                        f"Primary AC Only ({assets[0]})",
                        f"Parallel MNSP Only ({assets[1]})",
                        "Unconstrained / Loss-Coupled",
                    ],
                    default="Residual Unknown",
                )
                # Primary AC constraint family when AC binds, else MNSP family when MNSP binds
                fam = np.where(
                    b0,
                    a0["constraint_family"].to_numpy(),
                    np.where(b1, a1["constraint_family"].to_numpy(), "Unconstrained / Loss-Coupled"),
                )
                any_bind = (b0 | b1).to_numpy()
                both_bind = (b0 & b1).to_numpy()
                v1_complete = ((a0["v1_state"] != "unknown") & (a1["v1_state"] != "unknown")).to_numpy()
                v2_complete = (~unk).to_numpy()

            tmp = pdir[["positive_cash", "negative_cash", "signed_cash"]].copy()
            tmp["direction"] = direction
            tmp["era"] = "Physical Coverage Window (Sep 2024-Jun 2026)"
            tmp["border_state"] = b_state
            tmp["constraint_family"] = np.where(np.isin(b_state, ["Incomplete Border", "Excluded (Intervention / Violation)", "Residual Unknown"]), b_state, fam)
            period_cash_rows.append(
                tmp.groupby(["direction", "era", "border_state"], as_index=False)[
                    ["positive_cash", "negative_cash", "signed_cash"]
                ].sum()
            )
            fam_cash_records.append(
                tmp.groupby(["direction", "constraint_family"], as_index=False).agg(
                    intervals=("positive_cash", "size"),
                    positive_cash=("positive_cash", "sum"),
                    negative_cash=("negative_cash", "sum"),
                    signed_cash=("signed_cash", "sum"),
                )
            )

            assets_at_time = sub.pivot(index="time", columns="asset", values="v1_state").reindex(pdir.index)
            old_complete = assets_at_time.isin(["binding", "non_binding"]).all(axis=1)
            new_states = sub.pivot(index="time", columns="asset", values="v2_binding").reindex(pdir.index)
            new_complete = new_states.notna().all(axis=1)
            spell_panels.append(pd.DataFrame({
                "direction": direction, "v1": assets_at_time.eq("binding").any(axis=1).where(old_complete),
                "v2": new_states.eq(1).any(axis=1).where(new_complete),
                "cash": pdir.positive_cash, "both": both_bind & new_complete,
            }))

    for direction, g in pd.concat(spell_panels).groupby("direction"):
        g = g.sort_index()
        row = {"direction": direction, "border": DIR_META[direction][3], "n_intervals": len(g),
               "v2_any_bind_intervals": g.v2.eq(True).sum(), "v2_both_bind_intervals": g.both.sum()}
        continuous = g.index.to_series().diff().eq(pd.Timedelta(minutes=5))
        for version in ("v1", "v2"):
            state = g[version]
            active = state.eq(True)
            groups = (active.ne(active.shift()) | ~continuous).cumsum()
            starts = active & state.shift().eq(False) & continuous
            ends = active & state.shift(-1).eq(False) & continuous.shift(-1, fill_value=False)
            complete = active & groups.isin(set(groups[starts]) & set(groups[ends]))
            row[version + "_complete_border_intervals"] = state.notna().sum()
            row[version + "_complete_spells"] = groups[complete].nunique()
            row[version + "_complete_spell_cash"] = g.loc[complete, "cash"].sum()
        border_spell_records.append(row)

    cov_monthly = pd.DataFrame(cov_records)
    cov_summary = (
        cov_monthly.groupby(["border", "asset", "direction"], as_index=False)
        .agg(
            n_intervals=("n_intervals", "sum"),
            v1_binding=("v1_binding", "sum"),
            v1_nonbinding=("v1_nonbinding", "sum"),
            v1_unknown=("v1_unknown", "sum"),
            v1_excluded=("v1_excluded", "sum"),
            v2_tier1_dual=("v2_tier1_dual", "sum"),
            v2_tier2_setter=("v2_tier2_setter", "sum"),
            v2_nrm_clamp=("v2_nrm_clamp", "sum"),
            v2_nonbinding=("v2_nonbinding", "sum"),
            v2_excluded=("v2_excluded", "sum"),
            v2_unknown=("v2_unknown", "sum"),
            v2_slack_mv_false_pos=("v2_slack_mv_false_pos", "sum"),
            mean_flow_mw=("mean_flow_mw", "mean"),
            mean_limit_mw=("mean_limit_mw", "mean"),
            mean_headroom_mw=("mean_headroom_mw", "mean"),
            mean_spread_bind=("mean_spread_bind", "mean"),
            mean_spread_nonbind=("mean_spread_nonbind", "mean"),
        )
    )
    cov_summary["v2_total_binding"] = cov_summary["v2_tier1_dual"] + cov_summary["v2_tier2_setter"] + cov_summary["v2_nrm_clamp"]
    cov_summary["v1_unknown_pct"] = 100.0 * cov_summary["v1_unknown"] / cov_summary["n_intervals"]
    cov_summary["v2_unknown_pct"] = 100.0 * cov_summary["v2_unknown"] / cov_summary["n_intervals"]
    cov_summary["v1_binding_pct"] = 100.0 * cov_summary["v1_binding"] / cov_summary["n_intervals"]
    cov_summary["v2_binding_pct"] = 100.0 * cov_summary["v2_total_binding"] / cov_summary["n_intervals"]
    cov_summary["v2_tier1_pct"] = 100.0 * cov_summary["v2_tier1_dual"] / cov_summary["n_intervals"]
    cov_summary["v2_tier2_pct"] = 100.0 * cov_summary["v2_tier2_setter"] / cov_summary["n_intervals"]
    cov_summary["v2_nrm_pct"] = 100.0 * cov_summary["v2_nrm_clamp"] / cov_summary["n_intervals"]
    cov_summary["v2_nonbinding_pct"] = 100.0 * cov_summary["v2_nonbinding"] / cov_summary["n_intervals"]
    cov_summary["v2_excluded_pct"] = 100.0 * cov_summary["v2_excluded"] / cov_summary["n_intervals"]
    # Order nicely by ROUTE_ORDER
    order_map = {k: i for i, k in enumerate(ROUTE_ORDER)}
    cov_summary["_ord"] = [order_map.get((a, d), 99) for a, d in zip(cov_summary["asset"], cov_summary["direction"])]
    cov_summary = cov_summary.sort_values("_ord").drop(columns="_ord").reset_index(drop=True)

    onset_df = pd.DataFrame(onset_records)
    onset_summary = (
        onset_df.groupby(["border", "asset", "direction"], as_index=False)
        .agg(
            n_onsets=("n_onsets", "sum"),
            limit_led=("limit_led", "sum"),
            flow_led=("flow_led", "sum"),
            mixed_drift=("mixed_drift", "sum"),
            med_flow_delta_30m=("med_flow_delta_30m", "median"),
            med_limit_drop_30m=("med_limit_drop_30m", "median"),
        )
    )
    onset_summary["limit_led_pct"] = 100.0 * onset_summary["limit_led"] / onset_summary["n_onsets"].clip(lower=1)
    onset_summary["flow_led_pct"] = 100.0 * onset_summary["flow_led"] / onset_summary["n_onsets"].clip(lower=1)
    onset_summary["mixed_drift_pct"] = 100.0 * onset_summary["mixed_drift"] / onset_summary["n_onsets"].clip(lower=1)
    onset_summary["_ord"] = [order_map.get((a, d), 99) for a, d in zip(onset_summary["asset"], onset_summary["direction"])]
    onset_summary = onset_summary.sort_values("_ord").drop(columns="_ord").reset_index(drop=True)

    period_cash = (
        pd.concat(period_cash_rows, ignore_index=True)
        .groupby(["direction", "era", "border_state"], as_index=False)[
            ["positive_cash", "negative_cash", "signed_cash"]
        ]
        .sum()
    )
    fam_cash = (
        pd.concat(fam_cash_records, ignore_index=True)
        .groupby(["direction", "constraint_family"], as_index=False)
        .agg(
            intervals=("intervals", "sum"),
            positive_cash=("positive_cash", "sum"),
            negative_cash=("negative_cash", "sum"),
            signed_cash=("signed_cash", "sum"),
        )
    )
    spells_summary = (
        pd.DataFrame(border_spell_records)
        .groupby(["border", "direction"], as_index=False)
        .agg(
            n_intervals=("n_intervals", "sum"),
            v1_complete_border_intervals=("v1_complete_border_intervals", "sum"),
            v2_complete_border_intervals=("v2_complete_border_intervals", "sum"),
            v1_complete_spells=("v1_complete_spells", "sum"),
            v1_complete_spell_cash=("v1_complete_spell_cash", "sum"),
            v2_complete_spells=("v2_complete_spells", "sum"),
            v2_complete_spell_cash=("v2_complete_spell_cash", "sum"),
            v2_any_bind_intervals=("v2_any_bind_intervals", "sum"),
            v2_both_bind_intervals=("v2_both_bind_intervals", "sum"),
        )
    )
    spells_summary["v1_complete_pct"] = 100.0 * spells_summary["v1_complete_border_intervals"] / spells_summary["n_intervals"]
    spells_summary["v2_complete_pct"] = 100.0 * spells_summary["v2_complete_border_intervals"] / spells_summary["n_intervals"]

    # Exact A$0.01 reconciliation check against frozen v1 corridor_pool_reconciliation.csv across all 152 direction-quarters
    q_ours = (
        pd.concat(quarterly_recon_rows, ignore_index=True)
        .groupby(["direction", "quarter"], as_index=False)[["positive_cash", "negative_cash", "signed_cash"]]
        .sum()
    )
    v1_rec = pd.read_csv(ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "corridor_pool_reconciliation.csv")
    recon = v1_rec[["direction", "quarter", "notional", "positive_cash", "negative_cash", "signed_cash"]].merge(
        q_ours, on=["direction", "quarter"], suffixes=("_ref", "_v2"), how="outer"
    )
    recon["pos_diff_aud"] = (recon["positive_cash_v2"] - recon["positive_cash_ref"]).abs()
    recon["neg_diff_aud"] = (recon["negative_cash_v2"] - recon["negative_cash_ref"]).abs()
    recon["signed_diff_aud"] = (recon["signed_cash_v2"] - recon["signed_cash_ref"]).abs()
    max_diff = float(recon[["pos_diff_aud", "neg_diff_aud", "signed_diff_aud"]].max().max())

    return {
        "coverage_monthly": cov_monthly,
        "coverage_summary": cov_summary,
        "onset_summary": onset_summary,
        "period_cash": period_cash,
        "family_cash": fam_cash,
        "spells_summary": spells_summary,
        "quarterly_recon": recon,
        "max_recon_diff_aud": max_diff,
    }
