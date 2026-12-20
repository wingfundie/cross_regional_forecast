"""Historical comparisons only. No causal hedge inference."""

import numpy as np
import pandas as pd
from bidstack.config import LOCAL_MOUNTS, RRN_PRICE_KNOTS
from bidstack.layer2.contracts import decode_panel, nem_series, Q_COLS, VRE_REGIME_COLS


def volume_repricing(a0, s0, a1, s1):
    a0, s0, a1, s1 = np.broadcast_arrays(
        *[np.asarray(x, float) for x in (a0, s0, a1, s1)]
    )
    return 0.5 * (s1 + s0) * (a1 - a0), 0.5 * (a1 + a0) * (s1 - s0)


def quarterly_changes(panel, by=("model_entity",)):
    """Changes in per-slot MW. Entry/exit from zero is attributed to volume."""
    df = decode_panel(panel)
    df["quarter"] = nem_series(df.calendar_date).dt.to_period("Q-JUN")
    keys = [*by, "block_id"]
    time = next(
        (c for c in ("interval_start", "hour_start", "evening_hh_start") if c in df),
        "calendar_date",
    )
    slots = df.groupby(keys + ["quarter", time], observed=True)[
        ["maxavail_mw", *Q_COLS]
    ].sum(min_count=1)
    q = slots.groupby(level=keys + ["quarter"]).mean().reset_index()
    long = q.melt(
        id_vars=keys + ["quarter", "maxavail_mw"], var_name="knot", value_name="mw"
    )
    prev = long.groupby(keys + ["knot"], observed=True)[
        ["quarter", "maxavail_mw", "mw"]
    ].shift()
    a0, a1 = prev.maxavail_mw, long.maxavail_mw
    s0, s1 = prev.mw / a0.replace(0, np.nan), long.mw / a1.replace(0, np.nan)
    long["volume_mw"], long["repricing_mw"] = volume_repricing(
        a0, s0.fillna(s1).fillna(0), a1, s1.fillna(s0).fillna(0)
    )
    long["delta_mw"] = long.mw - prev.mw
    long["prior_quarter"] = prev.quarter
    return long.dropna(subset=["delta_mw"]).reset_index(drop=True)


def hydro_storage(path=LOCAL_MOUNTS.hydro_tas_xls):
    # Energy Co-ordination and Planning Order 2021 s4, effective first of month.
    # https://www.legislation.tas.gov.au/view/whole/html/inforce/current/sr-2021-068
    psl = np.array(
        [37.7, 33.9, 30.7, 28.2, 26.9, 28.4, 29.7, 32.8, 37.1, 39.5, 40.8, 39.5]
    )
    # OTTER uses the system excluding Gardiner, Margaret and Plimsoll.
    x = pd.read_excel(path, sheet_name="Sheet1", header=None)
    if "Excluding" not in str(x.iloc[4, 21]) or not np.isclose(
        float(x.iloc[7, 21]), 14437, atol=1
    ):
        raise ValueError("unexpected Hydro Tasmania workbook basis")
    dates = pd.to_datetime(x.iloc[9:, 0])
    df = pd.DataFrame(
        dict(
            storage_date=dates,
            storage_pct=100 * pd.to_numeric(x.iloc[9:, 21]) / float(x.iloc[7, 21]),
        )
    )
    df = df[df.storage_date >= "2021-09-01"].dropna().sort_values("storage_date")
    df["psl_pct"] = psl[df.storage_date.dt.month - 1]
    df["storage_minus_psl"] = df.storage_pct - df.psl_pct
    return df.reset_index(drop=True)


def case_d(panel, storage=None):
    df = decode_panel(panel)
    tas = df[(df.region_id == "TAS1") & (df.fuel == "hydro")].copy()
    tas = tas.drop(
        columns=["storage_date", "storage_pct", "psl_pct", "storage_minus_psl"],
        errors="ignore",
    )
    tas["calendar_date"] = nem_series(tas.calendar_date)
    weekly = hydro_storage() if storage is None else storage.copy()
    weekly["storage_date"] = nem_series(weekly.storage_date)
    x = pd.merge_asof(
        tas.sort_values("calendar_date"),
        weekly.sort_values("storage_date"),
        left_on="calendar_date",
        right_on="storage_date",
        tolerance=pd.Timedelta(days=6),
    )
    basis = "interval_rrn"
    for c, q in (("bulk_p50_rrn", 0.5), ("bulk_p75_rrn", 0.75)):
        if c not in x and set(Q_COLS + ["offered_mw"]) <= set(x):
            hit = x[Q_COLS].to_numpy() >= q * x.offered_mw.to_numpy()[:, None]
            x[c] = np.where(
                hit.any(1) & x.offered_mw.gt(0),
                np.asarray(RRN_PRICE_KNOTS)[hit.argmax(1)],
                np.nan,
            )
            basis = "knot_upper_bound"
    cols = [
        "storage_pct",
        "psl_pct",
        "storage_minus_psl",
        "bulk_p50_rrn",
        "bulk_p75_rrn",
        "q_150",
        "q_300",
    ]
    return (
        x.groupby("storage_date")[[c for c in cols if c in x]]
        .mean()
        .reset_index()
        .assign(bulk_basis=basis)
    )


def case_e(panel, by=("region_id", "fuel")):
    """Use capped RRN bands or compact regime MW. Dispersion requires band observations."""
    x = decode_panel(panel)
    dates = nem_series(x.calendar_date)
    x = x[
        x.fuel.isin(["wind", "solar"]) & dates.between("2023-07-01", "2026-06-30")
    ].copy()
    x["quarter"] = nem_series(x.calendar_date).dt.to_period("Q-JUN")
    x["fiscal_year"] = x.quarter.dt.qyear
    cols = list(VRE_REGIME_COLS)
    if "price_rrn" in x:
        p, l = x.price_rrn, x.lgc_aud_mwh
        if (
            (l < 0).any()
            or x[["price_rrn", "lgc_aud_mwh", "band_mw"]].isna().any().any()
            or (x.band_mw < 0).any()
        ):
            raise ValueError("invalid VRE band")
        delta = np.minimum(5, l / 2)
        regime = np.select(
            [p <= -100, p < -l - delta, p <= -l + delta, p <= 5], [0, 1, 2, 3], 4
        )
        for i, c in enumerate(cols):
            x[c] = x.band_mw.where(regime == i, 0)
        x["offset_mw"] = x[cols[2]] * (p + l)
        x["offset2_mw"] = x[cols[2]] * (p + l) ** 2
    else:
        x["offset_mw"] = x["offset2_mw"] = np.nan
    measures = cols + ["offset_mw", "offset2_mw"]
    if "intervals" in x:
        x[measures] = x[measures].mul(x.intervals, axis=0)
    sums = x.groupby(list(by), observed=True)[measures].sum(min_count=1)
    total = sums[cols].sum(axis=1).replace(0, np.nan)
    out = sums[cols].div(total, axis=0)
    out.columns = ["s_deep", "s_sub_lgc", "s_LGC", "s_zero", "s_pos"]
    peg = sums[cols[2]].replace(0, np.nan)
    out["sigma_lgc"] = np.sqrt(
        (sums.offset2_mw / peg - (sums.offset_mw / peg) ** 2).clip(lower=0)
    )
    out["offered_mw"] = total.fillna(0)
    return out.reset_index()


def case_a(panel):
    x = panel[panel.fuel.isin(["black_coal", "brown_coal"])].copy()
    x["comparison"] = np.where(x.portfolio_resolved == "AGL", "AGL", "non-AGL coal")
    return quarterly_changes(x, ["comparison", "model_entity"])


def case_b(panel):
    return quarterly_changes(
        panel[panel.portfolio_resolved == "Origin"], ["fuel", "model_entity"]
    )


def case_c(panel):
    x = panel[
        (panel.region_id == "QLD1")
        & panel.portfolio_resolved.isin(["CS Energy", "Stanwell"])
    ].copy()
    return quarterly_changes(
        x, ["portfolio_resolved", "participant_id", "model_entity"]
    )
