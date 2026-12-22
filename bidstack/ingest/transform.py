"""Vectorized 10-knot RRN curve builder, dynamic LGC VRE regimes, uint16 packing & rollups."""

from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

from bidstack.config import (
    BLOCK_COMPLETENESS_MIN_FRAC,
    DIURNAL_BLOCKS,
    EVENING_SCAN_START_MINUTES,
    HALF_HOUR_MIN_INTERVALS,
    HOUR_MIN_INTERVALS,
    MW_QUANT_STEP,
    RRN_PRICE_KNOTS,
    UINT16_MAX_MW,
    UINT16_MAX_RAW,
)
from bidstack.ingest.dudetail_mlf import CORRECTED, LEGACY, check_loss_factor_basis

PRICE_COLS: tuple[str, ...] = tuple(f"PRICEBAND{i}" for i in range(1, 11))
BAND_COLS: tuple[str, ...] = tuple(f"BANDAVAIL{i}" for i in range(1, 11))


def knot_col_name(knot: int) -> str:
    return f"q_neg{abs(knot)}" if knot < 0 else f"q_{knot}"


KNOT_COLS: tuple[str, ...] = tuple(knot_col_name(k) for k in RRN_PRICE_KNOTS)
VRE_REGIME_COLS: tuple[str, ...] = (
    "vre_mw_deep",
    "vre_mw_sub_lgc",
    "vre_mw_lgc_pegged",
    "vre_mw_zero_floor",
    "vre_mw_pos",
)


def pack_uint16_mw(values: np.ndarray | pd.Series) -> np.ndarray:
    """Quantize non-negative MW to uint16 at 0.5 MW resolution (max 32,767.5 MW)."""
    arr = np.asarray(values, dtype=np.float64)
    if np.isnan(arr).any():
        raise ValueError("Cannot pack NaN MW values into uint16")
    if (arr < -1e-6).any():
        raise ValueError(f"Negative MW cannot be packed into uint16: min={arr.min():.4f}")
    if (arr > UINT16_MAX_MW + 1e-6).any():
        raise OverflowError(
            f"MW value exceeds uint16 0.5-MW cap ({UINT16_MAX_MW} MW): max={arr.max():.2f}. "
            "Upcast to int32/float32 before regional rollups."
        )
    scaled = np.rint(np.clip(arr, 0.0, UINT16_MAX_MW) / MW_QUANT_STEP)
    return np.clip(scaled, 0, UINT16_MAX_RAW).astype(np.uint16)


def unpack_uint16_mw(raw: np.ndarray | pd.Series) -> np.ndarray:
    """Upcast packed uint16 0.5-MW values to float32 before aggregation or signed math."""
    return np.asarray(raw, dtype=np.int32).astype(np.float32) * np.float32(MW_QUANT_STEP)


def add_nem_time_columns(
    df: pd.DataFrame,
    *,
    interval_end_col: str = "INTERVAL_DATETIME",
) -> pd.DataFrame:
    """Add canonical UTC+10 interval_start, calendar_date, hour_start, block_id & evening_hh."""
    out = df.copy()
    iend = pd.to_datetime(out[interval_end_col])
    istart = iend - pd.Timedelta(minutes=5)
    out["interval_end"] = iend
    out["interval_start"] = istart
    out["calendar_date"] = istart.dt.normalize()
    out["hour_start"] = istart.dt.floor("h")

    hour = istart.dt.hour.to_numpy()
    minute_of_day = (hour * 60 + istart.dt.minute.to_numpy()).astype(np.int32)

    block_id = np.full(len(out), "", dtype=object)
    for bid, h_start, h_end, _ in DIURNAL_BLOCKS:
        mask = (hour >= h_start) & (hour < h_end)
        block_id[mask] = bid
    out["block_id"] = block_id

    # DST-aware 12 fixed evening half-hours (15:00-21:00 NEM)
    hh_floor_min = (minute_of_day // 30) * 30
    in_evening_scan = np.isin(hh_floor_min, EVENING_SCAN_START_MINUTES)
    hh_start = istart.dt.floor("30min")
    out["evening_hh_start"] = hh_start.where(in_evening_scan, pd.NaT)
    return out


def compute_interval_rrn_curves(
    joined_df: pd.DataFrame,
    *,
    knots: Sequence[int] = RRN_PRICE_KNOTS,
    lf_col: str = "effective_lf",
    include_submitted_diagnostic: bool = False,
    loss_factor_basis: str = LEGACY,
) -> pd.DataFrame:
    """Compute clipped 10-knot RRN cumulative offer curves, O, A, and bulk P50/P75 per 5-min row.

    Enforces 0 <= Q(p_1) <= ... <= Q(p_10) <= offered_mw <= maxavail_mw identically.
    """
    check_loss_factor_basis(loss_factor_basis)
    if loss_factor_basis == CORRECTED and "DIRECTION" in joined_df:
        if not joined_df.DIRECTION.eq("GEN").all():
            raise ValueError("Use compute_interval_load_rrn_curves for consumption offers")
    n = len(joined_df)
    if n == 0:
        cols = ["maxavail_mw", "offered_mw", *KNOT_COLS, "tail_gt_300_mw", "unoffered_mw", "bulk_p50_rrn", "bulk_p75_rrn"]
        return pd.DataFrame(columns=cols)

    prices_sub = joined_df[list(PRICE_COLS)].to_numpy(dtype=np.float64, copy=False)
    bands_mw = np.nan_to_num(joined_df[list(BAND_COLS)].to_numpy(dtype=np.float64, copy=False), nan=0.0)
    bands_mw = np.clip(bands_mw, 0.0, None)
    maxavail = np.clip(np.nan_to_num(joined_df["MAXAVAIL"].to_numpy(dtype=np.float64, copy=False), nan=0.0), 0.0, None)
    lf = joined_df[lf_col].to_numpy(dtype=np.float64, copy=False)
    if loss_factor_basis == CORRECTED and not (np.isfinite(lf).all() and np.isfinite(prices_sub).all()):
        raise ValueError("Nonfinite RRN price or loss factor")

    if np.isnan(lf).any() or (lf <= 0.0).any():
        bad_n = int(np.sum(np.isnan(lf) | (lf <= 0.0)))
        raise ValueError(f"Invalid/missing loss factors in {bad_n} rows before RRN curve evaluation")

    prices_rrn = prices_sub / lf[:, None]

    # Sort each row's 10 bands by RRN price so cumulative band caps and bulk P50/P75 are exact
    order = np.argsort(prices_rrn, axis=1, kind="mergesort")
    row_idx = np.arange(n)[:, None]
    p_sorted = prices_rrn[row_idx, order]
    mw_sorted = bands_mw[row_idx, order]

    # Cap cumulative offered volume at MaxAvail before any price or time aggregation
    cum_mw_raw = np.cumsum(mw_sorted, axis=1)
    cum_mw_capped = np.minimum(cum_mw_raw, maxavail[:, None])
    # Marginal capped MW inside each sorted band (sums identically to offered_mw)
    prev_cum = np.concatenate([np.zeros((n, 1), dtype=np.float64), cum_mw_capped[:, :-1]], axis=1)
    capped_band_mw = np.clip(cum_mw_capped - prev_cum, 0.0, None)
    offered_mw = cum_mw_capped[:, -1]

    res: dict[str, np.ndarray] = {
        "maxavail_mw": maxavail,
        "offered_mw": offered_mw,
    }
    for k in knots:
        qual = p_sorted <= float(k)
        q_k = np.sum(capped_band_mw * qual, axis=1)
        # Clip minor floating drift strictly inside [0, offered_mw]
        res[knot_col_name(k)] = np.clip(q_k, 0.0, offered_mw)

    if 300 in knots:
        res["tail_gt_300_mw"] = np.clip(offered_mw - res[knot_col_name(300)], 0.0, None)
    res["unoffered_mw"] = np.clip(maxavail - offered_mw, 0.0, None)

    # Exact bulk P50 & P75 (first sorted RRN price reaching 50% / 75% of offered_mw; NaN if offered_mw == 0)
    pos = offered_mw > 1e-6
    p50 = np.full(n, np.nan, dtype=np.float64)
    p75 = np.full(n, np.nan, dtype=np.float64)
    if pos.any():
        cum_pos = cum_mw_capped[pos]
        off_pos = offered_mw[pos]
        p_pos = p_sorted[pos]
        idx50 = np.argmax(cum_pos >= (0.50 * off_pos[:, None] - 1e-9), axis=1)
        idx75 = np.argmax(cum_pos >= (0.75 * off_pos[:, None] - 1e-9), axis=1)
        ar = np.arange(cum_pos.shape[0])
        p50[pos] = p_pos[ar, idx50]
        p75[pos] = p_pos[ar, idx75]
    res["bulk_p50_rrn"] = p50
    res["bulk_p75_rrn"] = p75

    if include_submitted_diagnostic:
        p_sub_sorted = prices_sub[row_idx, order]
        for k in (0, 100, 300):
            res[f"q_sub_{k}"] = np.clip(np.sum(capped_band_mw * (p_sub_sorted <= float(k)), axis=1), 0.0, offered_mw)

    return pd.DataFrame(res, index=joined_df.index)


def load_ladder_curves(prices, factors, ladder, volumes, *, knots=RRN_PRICE_KNOTS):
    """Consumption demand in MW, highest willingness first, including price ties.

    Rows in the result are MaxAvail, offered MW and one row per ascending knot.
    A willingness curve is nonincreasing and does not imply cleared charging.
    """
    if (not np.isfinite(factors).all() or (factors <= 0).any()
            or not np.isfinite(prices).all() or not np.isfinite(volumes).all()):
        raise ValueError("Invalid LOAD ladder or effective LF")
    rrn = prices / factors[:, None]
    order = np.argsort(-rrn, axis=1, kind="stable")
    eligible = np.column_stack([(rrn >= price).sum(axis=1) for price in knots])
    result = np.empty((2 + len(knots), len(ladder)), dtype=np.float64)
    for start in range(0, len(ladder), 100_000):
        sl = slice(start, start + 100_000)
        ids, raw = ladder[sl], volumes[sl]
        mw = np.take_along_axis(raw[:, 1:], order[ids], axis=1)
        cumulative = np.zeros((len(ids), 11))
        np.cumsum(np.maximum(mw, 0), axis=1, out=cumulative[:, 1:])
        result[0, sl] = np.maximum(raw[:, 0], 0)
        np.minimum(cumulative, result[0, sl, None], out=cumulative)
        result[1, sl] = cumulative[:, -1]
        result[2:, sl] = np.take_along_axis(cumulative, eligible[ids], axis=1).T
    return result


def compute_interval_load_rrn_curves(
    joined_df: pd.DataFrame, *, knots: Sequence[int] = RRN_PRICE_KNOTS,
    lf_col: str = "effective_lf",
) -> pd.DataFrame:
    """Evaluate LOAD-only bids at the RRN using the attached consumption LF."""
    if "DIRECTION" in joined_df and not joined_df.DIRECTION.eq("LOAD").all():
        raise ValueError("Expected LOAD offers only")
    columns = ["maxavail_mw", "offered_mw", *(knot_col_name(k) for k in knots)]
    if joined_df.empty:
        return pd.DataFrame(columns=columns, index=joined_df.index, dtype=float)
    values = load_ladder_curves(
        joined_df[list(PRICE_COLS)].to_numpy(float), joined_df[lf_col].to_numpy(float),
        np.arange(len(joined_df)), joined_df[["MAXAVAIL", *BAND_COLS]].to_numpy(float),
        knots=knots,
    )
    return pd.DataFrame(values.T, columns=columns, index=joined_df.index)


def compute_vre_lgc_regimes(
    joined_df: pd.DataFrame,
    lgc_price_series: np.ndarray | pd.Series,
    *,
    lf_col: str = "effective_lf",
) -> pd.DataFrame:
    """Partition offered MW into 5 regime-invariant dynamic LGC-relative bands anchored at -L_d.

    Regimes (mutually exclusive & exhaustive over capped offered MW):
      1. deep:       p_rrn <= -100
      2. sub_lgc:    -100 < p_rrn < -L_d - delta_d
      3. lgc_pegged: -L_d - delta_d <= p_rrn <= min(0, -L_d + delta_d)
      4. zero_floor: min(0, -L_d + delta_d) < p_rrn <= 5
      5. pos:        p_rrn > 5
    where delta_d = min(5.0, 0.5 * L_d) when L_d > 0 (and 0.0 when L_d == 0).
    When L_d -> 0, regimes 3 & 4 coalesce continuously at $0/MWh with zero jump.
    """
    n = len(joined_df)
    if n == 0:
        return pd.DataFrame(columns=list(VRE_REGIME_COLS))

    prices_sub = joined_df[list(PRICE_COLS)].to_numpy(dtype=np.float64, copy=False)
    bands_mw = np.clip(
        np.nan_to_num(joined_df[list(BAND_COLS)].to_numpy(dtype=np.float64, copy=False), nan=0.0),
        0.0,
        None,
    )
    maxavail = np.clip(np.nan_to_num(joined_df["MAXAVAIL"].to_numpy(dtype=np.float64, copy=False), nan=0.0), 0.0, None)
    lf = joined_df[lf_col].to_numpy(dtype=np.float64, copy=False)
    prices_rrn = prices_sub / lf[:, None]

    order = np.argsort(prices_rrn, axis=1, kind="mergesort")
    row_idx = np.arange(n)[:, None]
    p_s = prices_rrn[row_idx, order]
    mw_s = bands_mw[row_idx, order]
    cum_capped = np.minimum(np.cumsum(mw_s, axis=1), maxavail[:, None])
    prev = np.concatenate([np.zeros((n, 1), dtype=np.float64), cum_capped[:, :-1]], axis=1)
    cap_mw = np.clip(cum_capped - prev, 0.0, None)

    L = np.clip(np.asarray(lgc_price_series, dtype=np.float64), 0.0, None)
    delta = np.where(L > 0.0, np.minimum(5.0, 0.5 * L), 0.0)
    lo_lgc = np.maximum(-100.0, -L - delta)[:, None]
    hi_lgc = np.minimum(0.0, -L + delta)[:, None]

    m_deep = p_s <= -100.0
    m_sub = (~m_deep) & (p_s < lo_lgc)
    m_lgc = (~m_deep) & (~m_sub) & (p_s <= hi_lgc)
    m_zero = (~m_deep) & (~m_sub) & (~m_lgc) & (p_s <= 5.0)
    m_pos = p_s > 5.0

    return pd.DataFrame(
        {
            "vre_mw_deep": np.sum(cap_mw * m_deep, axis=1),
            "vre_mw_sub_lgc": np.sum(cap_mw * m_sub, axis=1),
            "vre_mw_lgc_pegged": np.sum(cap_mw * m_lgc, axis=1),
            "vre_mw_zero_floor": np.sum(cap_mw * m_zero, axis=1),
            "vre_mw_pos": np.sum(cap_mw * m_pos, axis=1),
        },
        index=joined_df.index,
    )


def project_vre_regimes_to_knots(
    regime_mw: pd.DataFrame,
    lgc_fwd: float,
    *,
    knots: Sequence[int] = RRN_PRICE_KNOTS,
    sigma_lgc: float = 3.0,
) -> pd.DataFrame:
    """Project 5-regime VRE MW onto fixed RRN knots at any forward LGC price L_fwd >= 0.

    The LGC-pegged MW shifts 1-for-1 to -L_fwd (spread cleanly via a truncated triangular
    kernel of half-width sigma_lgc when sigma_lgc > 0, or point-mass when sigma_lgc == 0).
    """
    L = max(0.0, float(lgc_fwd))
    deep = regime_mw["vre_mw_deep"].to_numpy(dtype=np.float64)
    sub_lgc = regime_mw["vre_mw_sub_lgc"].to_numpy(dtype=np.float64)
    lgc_peg = regime_mw["vre_mw_lgc_pegged"].to_numpy(dtype=np.float64)
    zero_fl = regime_mw["vre_mw_zero_floor"].to_numpy(dtype=np.float64)
    pos_mw = regime_mw["vre_mw_pos"].to_numpy(dtype=np.float64)

    def _cdf_uniform(p: float, a: float, b: float) -> float:
        if b <= a:
            return 1.0 if p >= a else 0.0
        if p <= a:
            return 0.0
        if p >= b:
            return 1.0
        return (p - a) / (b - a)

    out: dict[str, np.ndarray] = {}
    center = -L
    delta = min(5.0, 0.5 * L) if L > 0.0 else 0.0
    sub_hi = max(-100.0, center - delta)
    lgc_lo = max(-100.0, center - sigma_lgc)
    lgc_hi = min(0.0, center + sigma_lgc)

    for k in knots:
        kf = float(k)
        c_deep = 1.0 if kf >= -100.0 else 0.0
        c_sub = _cdf_uniform(kf, -100.0, sub_hi)
        c_lgc = _cdf_uniform(kf, lgc_lo, lgc_hi)
        c_zero = 1.0 if kf >= 0.0 else 0.0
        c_pos = 1.0 if kf >= 1000.0 else (0.0 if kf <= 5.0 else 0.0)
        q_k = deep * c_deep + sub_lgc * c_sub + lgc_peg * c_lgc + zero_fl * c_zero + pos_mw * c_pos
        out[knot_col_name(k)] = q_k
    out["offered_mw"] = deep + sub_lgc + lgc_peg + zero_fl + pos_mw
    return pd.DataFrame(out, index=regime_mw.index)


def apply_tiered_completeness(
    df: pd.DataFrame,
    *,
    count_col: str,
    expected_count: int,
    min_count: int,
) -> pd.DataFrame:
    """Apply locked tiered completeness rule: drop < min_count, flag partial < expected_count."""
    out = df[df[count_col] >= min_count].copy()
    out["partial_flag"] = out[count_col] < expected_count
    return out


def verify_monotone_and_ceiling(df: pd.DataFrame, *, tol: float = 0.51) -> None:
    """Assert 0 <= Q(-100) <= ... <= Q(1000) <= offered_mw <= maxavail_mw for every row."""
    if df.empty:
        return
    cols = [*KNOT_COLS, "offered_mw", "maxavail_mw"]
    arr = df[cols].to_numpy(dtype=np.float64)
    if (arr < -tol).any():
        raise AssertionError(f"Negative curve value detected: min={arr.min():.4f}")
    diffs = np.diff(arr, axis=1)
    if (diffs < -tol).any():
        min_d = float(diffs.min())
        raise AssertionError(f"Monotonicity/ceiling violation detected: min step={min_d:.4f} MW")


def verify_additive_rollups(
    entity_df: pd.DataFrame,
    *,
    time_col: str,
    tol_mw: float = 0.5,
) -> dict[str, float]:
    """Verify entity -> reporting_bucket -> region_id rollups in int32/float64 without overflow."""
    value_cols = ["maxavail_mw", "offered_mw", *KNOT_COLS]
    if entity_df.empty:
        return {"max_rollup_diff_mw": 0.0, "max_regional_maxavail_mw": 0.0, "regional_rows": 0}
    entity_df = entity_df.astype(dict.fromkeys(value_cols, "float64"), copy=False)
    # Sum directly to region vs via reporting_bucket -> region
    direct_reg = entity_df.groupby(["region_id", time_col], as_index=False)[value_cols].sum()
    via_bucket = (
        entity_df.groupby(["region_id", "reporting_bucket", time_col], as_index=False)[value_cols]
        .sum()
        .groupby(["region_id", time_col], as_index=False)[value_cols]
        .sum()
    )
    merged = direct_reg.merge(via_bucket, on=["region_id", time_col], suffixes=("_dir", "_bkt"))
    max_diff = 0.0
    for c in value_cols:
        d = float(np.max(np.abs(merged[f"{c}_dir"].to_numpy() - merged[f"{c}_bkt"].to_numpy())))
        max_diff = max(max_diff, d)
    if max_diff > tol_mw:
        raise AssertionError(f"Additive rollup mismatch: max_diff={max_diff:.6f} MW > {tol_mw}")
    max_regional_mw = float(direct_reg["maxavail_mw"].max()) if len(direct_reg) else 0.0
    return {
        "max_rollup_diff_mw": max_diff,
        "max_regional_maxavail_mw": max_regional_mw,
        "regional_rows": int(len(direct_reg)),
    }


def evaluate_block_completeness(interval_counts: pd.Series, expected_intervals: int) -> pd.DataFrame:
    """Return completeness validity and partial_flag for diurnal blocks (>=95% threshold)."""
    min_req = int(np.ceil(expected_intervals * BLOCK_COMPLETENESS_MIN_FRAC))
    valid = interval_counts >= min_req
    partial = valid & (interval_counts < expected_intervals)
    return pd.DataFrame({"valid": valid, "partial_flag": partial, "min_required": min_req})


__all__ = [
    "BAND_COLS",
    "HALF_HOUR_MIN_INTERVALS",
    "HOUR_MIN_INTERVALS",
    "KNOT_COLS",
    "PRICE_COLS",
    "VRE_REGIME_COLS",
    "add_nem_time_columns",
    "apply_tiered_completeness",
    "compute_interval_rrn_curves",
    "compute_interval_load_rrn_curves",
    "compute_vre_lgc_regimes",
    "evaluate_block_completeness",
    "knot_col_name",
    "ladder_curves",
    "load_ladder_curves",
    "pack_uint16_mw",
    "project_vre_regimes_to_knots",
    "unpack_uint16_mw",
    "verify_additive_rollups",
    "verify_monotone_and_ceiling",
]


def ladder_curves(prices, factors, lgc, ladder, volumes):
    """Evaluate native intervals from small, dated ladder arrays.

    Thresholds select a prefix of each stable-sorted ladder. Compute those
    prefix lengths just once per ladder, including the LGC-relative cutoffs.
    volumes is [MaxAvail, band1, ..., band10], in original submitted MW.
    """
    if not np.isfinite(factors).all() or (factors <= 0).any():
        raise ValueError("Invalid effective LF")
    if not np.isfinite(lgc).all() or (lgc < 0).any():
        raise ValueError("Invalid LGC price")
    rrn = prices / factors[:, None]
    order = rrn.argsort(axis=1, kind="stable")
    p = np.take_along_axis(rrn, order, axis=1)
    if not np.isfinite(p).all():
        raise ValueError("Incomplete daily prices")
    counts = [(p <= k).sum(axis=1) for k in RRN_PRICE_KNOTS]
    delta = np.minimum(5., lgc / 2)
    sub = np.maximum(counts[0], (p < (-lgc - delta)[:, None]).sum(axis=1))
    peg = np.maximum(sub, (p <= (-lgc + delta)[:, None]).sum(axis=1))
    cuts = np.column_stack([*counts, sub, peg, (p <= 5).sum(axis=1)]).astype(np.int8)
    # Limit hot temporaries to a fraction of a month.
    out = np.empty((19, len(ladder)), dtype=np.float64)
    for start in range(0, len(ladder), 100_000):
        sl = slice(start, start + 100_000)
        ids = ladder[sl]
        raw = volumes[sl]
        mw = np.take_along_axis(raw[:, 1:], order[ids], axis=1)
        np.maximum(mw, 0, out=mw)
        cum = np.zeros((len(ids), 11))
        np.cumsum(mw, axis=1, out=cum[:, 1:])
        a = np.maximum(raw[:, 0], 0)
        np.minimum(cum, a[:, None], out=cum)
        q = out[:, sl]
        q[0], q[1] = a, cum[:, -1]
        rows = np.arange(len(ids))
        for k in range(10):
            q[2 + k] = cum[rows, cuts[ids, k]]
        q[12], q[13] = q[1] - q[10], q[0] - q[1]
        q[14] = q[2]
        for k in range(3):
            q[15 + k] = cum[rows, cuts[ids, 10 + k]]
        q[18] = q[1] - q[17]
        q[15:18] -= q[14:17].copy()
    return out

