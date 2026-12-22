"""Dated static loss factor (TLF x DLF and SECONDARY_TLF) ingestion from DUDETAILSUMMARY."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

LEGACY = "v1_legacy"
CORRECTED = "v2_corrected"


def check_loss_factor_basis(value: str) -> None:
    if value not in (LEGACY, CORRECTED):
        raise ValueError(f"Unknown loss_factor_basis {value!r}")


REQUIRED_DUDETAIL_COLS = (
    "DUID",
    "REGIONID",
    "START_DATE",
    "END_DATE",
    "DISPATCHTYPE",
    "TRANSMISSIONLOSSFACTOR",
    "DISTRIBUTIONLOSSFACTOR",
)


def _positive(values: pd.Series, name: str) -> pd.Series:
    numbers = pd.to_numeric(values, errors="coerce").astype("float64")
    invalid = ~np.isfinite(numbers) | (numbers <= 0)
    if invalid.any():
        raise ValueError(f"Invalid {name} in {int(invalid.sum())} DUDETAILSUMMARY rows")
    return numbers


def _corrected_factors(out: pd.DataFrame) -> None:
    """Apply EMMS BDU MLF rules to uncoerced fields. A bad value is never a fallback."""
    tlf = _positive(out["TRANSMISSIONLOSSFACTOR"], "TRANSMISSIONLOSSFACTOR")
    dlf = _positive(out["DISTRIBUTIONLOSSFACTOR"], "DISTRIBUTIONLOSSFACTOR")
    secondary = out.get("SECONDARY_TLF", pd.Series("", index=out.index, dtype=object))
    # The v2 stream retains the raw text until here. Explicit nulls and blank
    # fields are absent, whereas NaN/Inf tokens and parsed nonfinite numbers fail.
    missing = secondary.map(lambda x: x is None or x is pd.NA or
                            (isinstance(x, str) and not x.strip())).astype(bool)
    sec = _positive(secondary.astype(object).mask(missing, 1.0), "SECONDARY_TLF").mask(missing)
    bdu = out["DISPATCHTYPE"].eq("BIDIRECTIONAL")
    use_secondary = bdu & ~missing
    out["tlf"], out["dlf"], out["secondary_tlf"] = tlf, dlf, sec
    out["lf_gen"] = _positive(dlf * tlf.where(~use_secondary, sec), "lf_gen")
    out["lf_load"] = _positive(dlf * tlf, "lf_load")
    out["lf_gen_source"] = np.where(use_secondary, "SECONDARY_TLF", "TLF")
    out["lf_load_source"] = "TLF"
    out["lf_fallback_reason"] = np.where(bdu & missing, "missing_secondary_tlf", "")
    out["loss_factor_basis"] = CORRECTED


def normalize_dudetailsummary(df: pd.DataFrame, *, loss_factor_basis: str = LEGACY) -> pd.DataFrame:
    """Normalize raw AEMO DUDETAILSUMMARY rows into dated loss-factor intervals."""
    check_loss_factor_basis(loss_factor_basis)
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
    if loss_factor_basis == CORRECTED:
        out["start_ts"] = pd.to_datetime(out["START_DATE"], format="mixed", errors="raise")
        out["end_ts"] = pd.to_datetime(end_str, format="mixed", errors="raise")
        out["DISPATCHTYPE"] = out["DISPATCHTYPE"].astype(str).str.strip().str.upper()
        if (df[["DUID", "REGIONID", "DISPATCHTYPE"]].isna().any().any()
                or out[["DUID", "REGIONID", "DISPATCHTYPE"]].eq("").any().any()
                or not (out.start_ts < out.end_ts).all()):
            raise ValueError("Invalid registration identity or delivery interval")
        _corrected_factors(out)
        keep = ["DUID", "REGIONID", "start_ts", "end_ts", "DISPATCHTYPE",
                "tlf", "dlf", "secondary_tlf", "lf_gen", "lf_load", "lf_gen_source",
                "lf_load_source", "lf_fallback_reason", "loss_factor_basis"]
        keep.extend(c for c in ("STARTTYPE", "SCHEDULE_TYPE", "STATIONID") if c in out)
        out = out[keep].drop_duplicates().sort_values(["DUID", "start_ts", "end_ts"])
        # An equivalent overlapping registration occurs in May 2025 for a
        # demand-response LOAD. Keep the source rows, reject ambiguous factors.
        prev = out.groupby("DUID", sort=False).shift()
        overlap = out.start_ts < prev.end_ts
        if overlap.any():
            attrs = ["REGIONID", "DISPATCHTYPE", "tlf", "dlf", "secondary_tlf"]
            same = out[attrs].eq(prev[attrs]) | (out[attrs].isna() & prev[attrs].isna())
            if (overlap & (~same.all(axis=1) | (out.end_ts < prev.end_ts))).any():
                raise ValueError("Ambiguous overlapping dated loss factors")
        return out.reset_index(drop=True)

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


def load_dudetailsummary_parquet(path: Path, *, loss_factor_basis: str = LEGACY) -> pd.DataFrame:
    return normalize_dudetailsummary(pd.read_parquet(path), loss_factor_basis=loss_factor_basis)


def attach_loss_factors(
    offers_df: pd.DataFrame,
    dudetail_df: pd.DataFrame,
    *,
    time_col: str = "interval_start",
    direction_col: str = "DIRECTION",
    loss_factor_basis: str = LEGACY,
) -> pd.DataFrame:
    """Attach exact dated (lf_gen, lf_load, effective_lf) per (DUID, interval_start).

    Uses merge_asof backward on `start_ts <= interval_start` within each DUID, then verifies
    `interval_start < end_ts` so expired records are never silently matched.
    """
    check_loss_factor_basis(loss_factor_basis)
    corrected = loss_factor_basis == CORRECTED
    if corrected and ("loss_factor_basis" not in dudetail_df or
                      not dudetail_df.loss_factor_basis.eq(CORRECTED).all()):
        raise ValueError("Corrected lookup requires v2_corrected DUDETAILSUMMARY provenance")
    if offers_df.empty:
        out = offers_df.copy()
        for c in ("tlf", "dlf", "lf_gen", "lf_load", "effective_lf"):
            out[c] = np.nan
        return out

    left = offers_df.copy()
    left["_orig_idx"] = np.arange(len(left))
    left[time_col] = pd.to_datetime(left[time_col])

    fields = ["REGIONID", "DISPATCHTYPE", "tlf", "dlf", "lf_gen", "lf_load"]
    if corrected:
        if not left[direction_col].astype(str).str.upper().isin(["GEN", "LOAD"]).all():
            raise ValueError("Invalid energy direction")
        fields.extend(["secondary_tlf", "lf_gen_source", "lf_load_source",
                       "lf_fallback_reason", "loss_factor_basis"])
    right = dudetail_df[["DUID", "start_ts", "end_ts", *fields]].copy()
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
        merged.loc[expired, fields] = np.nan

    is_load = merged[direction_col].astype(str).str.upper() == "LOAD"
    merged["effective_lf"] = np.where(is_load, merged["lf_load"], merged["lf_gen"])
    if corrected:
        merged["lf_source"] = merged.lf_gen_source.where(~is_load, merged.lf_load_source)
        merged.loc[is_load & merged.effective_lf.notna(), "lf_fallback_reason"] = ""
        merged.loc[merged.effective_lf.isna(), "lf_fallback_reason"] = "unmatched_registration"

    merged = (
        merged.sort_values("_orig_idx")
        .drop(columns=["_orig_idx", "start_ts", "end_ts"])
        .reset_index(drop=True)
    )
    return merged
