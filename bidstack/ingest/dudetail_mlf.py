"""Dated static loss factor (TLF x DLF and SECONDARY_TLF) ingestion from DUDETAILSUMMARY."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED_DUDETAIL_COLS = (
    "DUID",
    "REGIONID",
    "START_DATE",
    "END_DATE",
    "DISPATCHTYPE",
    "TRANSMISSIONLOSSFACTOR",
    "DISTRIBUTIONLOSSFACTOR",
)


def normalize_dudetailsummary(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize raw AEMO DUDETAILSUMMARY rows into dated loss-factor intervals."""
    missing = [c for c in REQUIRED_DUDETAIL_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"DUDETAILSUMMARY missing required columns: {missing}")

    out = df.copy()
    out["DUID"] = out["DUID"].astype(str).str.strip()
    out["REGIONID"] = out["REGIONID"].astype(str).str.strip()
    out["start_ts"] = pd.to_datetime(out["START_DATE"], errors="coerce")
    # AEMO uses 2999/12/31 00:00:00 as open-ended sentinel, which exceeds pandas ns max (2262)
    end_str = out["END_DATE"].astype(str).str.strip()
    end_str = end_str.where(~end_str.str.startswith("2999"), "2200/01/01 00:00:00")
    out["end_ts"] = pd.to_datetime(end_str, errors="coerce").fillna(pd.Timestamp("2200-01-01"))

    tlf = pd.to_numeric(out["TRANSMISSIONLOSSFACTOR"], errors="coerce")
    dlf = pd.to_numeric(out["DISTRIBUTIONLOSSFACTOR"], errors="coerce").fillna(1.0)
    if "SECONDARY_TLF" in out.columns:
        sec_tlf = pd.to_numeric(out["SECONDARY_TLF"], errors="coerce")
    else:
        sec_tlf = pd.Series(np.nan, index=out.index, dtype="float64")

    # Guard against corrupt zero/negative loss factors
    tlf = tlf.where(tlf > 0.0, np.nan)
    dlf = dlf.where(dlf > 0.0, np.nan)
    sec_tlf_eff = sec_tlf.fillna(tlf)
    sec_tlf_eff = sec_tlf_eff.where(sec_tlf_eff > 0.0, np.nan)

    out["tlf"] = tlf.astype("float64")
    out["dlf"] = dlf.astype("float64")
    out["secondary_tlf"] = sec_tlf.astype("float64")
    out["lf_gen"] = (tlf * dlf).astype("float64")
    out["lf_load"] = (sec_tlf_eff * dlf).astype("float64")

    keep = [
        "DUID",
        "REGIONID",
        "start_ts",
        "end_ts",
        "DISPATCHTYPE",
        "tlf",
        "dlf",
        "secondary_tlf",
        "lf_gen",
        "lf_load",
    ]
    for opt in ("STARTTYPE", "SCHEDULE_TYPE", "STATIONID"):
        if opt in out.columns:
            keep.append(opt)

    out = (
        out[keep]
        .dropna(subset=["DUID", "start_ts"])
        .sort_values(["DUID", "start_ts", "end_ts"])
        .drop_duplicates(subset=["DUID", "start_ts"], keep="last")
        .reset_index(drop=True)
    )
    return out


def load_dudetailsummary_parquet(path: Path) -> pd.DataFrame:
    return normalize_dudetailsummary(pd.read_parquet(path))


def attach_loss_factors(
    offers_df: pd.DataFrame,
    dudetail_df: pd.DataFrame,
    *,
    time_col: str = "interval_start",
    direction_col: str = "DIRECTION",
) -> pd.DataFrame:
    """Attach exact dated (lf_gen, lf_load, effective_lf) per (DUID, interval_start).

    Uses merge_asof backward on `start_ts <= interval_start` within each DUID, then verifies
    `interval_start < end_ts` so expired records are never silently matched.
    """
    if offers_df.empty:
        out = offers_df.copy()
        for c in ("tlf", "dlf", "lf_gen", "lf_load", "effective_lf"):
            out[c] = np.nan
        return out

    left = offers_df.copy()
    left["_orig_idx"] = np.arange(len(left))
    left[time_col] = pd.to_datetime(left[time_col])

    right = dudetail_df[["DUID", "REGIONID", "DISPATCHTYPE", "start_ts", "end_ts", "tlf", "dlf", "lf_gen", "lf_load"]].copy()
    right["start_ts"] = pd.to_datetime(right["start_ts"])
    right["end_ts"] = pd.to_datetime(right["end_ts"])

    # Cast timestamps to common precision (datetime64[ns]) before merge_asof
    left[time_col] = left[time_col].astype("datetime64[ns]")
    right["start_ts"] = right["start_ts"].astype("datetime64[ns]")
    right["end_ts"] = right["end_ts"].astype("datetime64[ns]")

    left_sorted = left.sort_values([time_col, "DUID"])
    right_sorted = right.sort_values(["start_ts", "DUID"])

    merged = pd.merge_asof(
        left_sorted,
        right_sorted,
        left_on=time_col,
        right_on="start_ts",
        by="DUID",
        direction="backward",
        allow_exact_matches=True,
    )

    expired = merged["end_ts"].notna() & (merged[time_col] >= merged["end_ts"])
    if expired.any():
        merged.loc[expired, ["REGIONID", "DISPATCHTYPE", "tlf", "dlf", "lf_gen", "lf_load"]] = np.nan

    is_load = merged[direction_col].astype(str).str.upper() == "LOAD"
    merged["effective_lf"] = np.where(is_load, merged["lf_load"], merged["lf_gen"])

    merged = (
        merged.sort_values("_orig_idx")
        .drop(columns=["_orig_idx", "start_ts", "end_ts"])
        .reset_index(drop=True)
    )
    return merged
