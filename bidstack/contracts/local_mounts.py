"""Read-only validated adapters to existing local repository datasets (zero duplication)."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bidstack.config import LOCAL_MOUNTS, SHORT_TO_CANONICAL_REGION, STAGE_A_END_MONTH, STAGE_A_START_MONTH


def audit_local_mounts() -> dict[str, dict[str, Any]]:
    """Verify every required read-only local mount exists without copying any bytes."""
    report: dict[str, dict[str, Any]] = {}
    for name, path_val in asdict(LOCAL_MOUNTS).items():
        path = Path(path_val)
        exists = path.exists()
        info: dict[str, Any] = {"path": str(path), "exists": exists}
        if exists:
            if path.is_file():
                info["kind"] = "file"
                info["size_mb"] = round(path.stat().st_size / 1e6, 3)
            else:
                files = [f for f in path.rglob("*") if f.is_file()]
                info["kind"] = "dir"
                info["file_count"] = len(files)
                info["size_mb"] = round(sum(f.stat().st_size for f in files) / 1e6, 3)
        report[name] = info
    return report


def load_unit_registry(path: Path | None = None) -> pd.DataFrame:
    """Load dated unit_registry.csv with canonical REGIONID and parsed NEM timestamps."""
    src = path or LOCAL_MOUNTS.unit_registry_csv
    df = pd.read_csv(src)
    df["region_id"] = df["region"].map(SHORT_TO_CANONICAL_REGION)
    if df["region_id"].isna().any():
        bad = df.loc[df["region_id"].isna(), "region"].unique().tolist()
        raise ValueError(f"Unmapped region codes in unit_registry.csv: {bad}")
    df["valid_from_ts"] = pd.to_datetime(df["valid_from"])
    df["valid_to_ts"] = pd.to_datetime(df["valid_to"])
    return df


def load_stage_a_offer_inventory(
    start_month: str = STAGE_A_START_MONTH,
    end_month: str = STAGE_A_END_MONTH,
    path: Path | None = None,
) -> pd.DataFrame:
    """Load the audited Stage A compact _D archive manifest rows from offer-archive-inventory.csv."""
    src = path or LOCAL_MOUNTS.offer_inventory_csv
    inv = pd.read_csv(src)
    sub = inv[(inv["month"] >= start_month) & (inv["month"] <= end_month)].copy()
    sub = sub.sort_values(["month", "archive"]).reset_index(drop=True)
    return sub


def load_daily_lgc_series(
    start_date: str = "2021-10-01",
    end_date: str = "2026-12-31",
    path: Path | None = None,
) -> pd.DataFrame:
    """Build a causal daily LGC spot series (A$/MWh) from CER QCMR quarterly closes.

    To avoid lookahead at forecast origins, both `lgc_spot_interp` (smooth piecewise-linear
    between quarter-end observations for historical behavioral decomposition) and
    `lgc_spot_causal` (step-forward last-observed quarter close) are returned explicitly.
    """
    src = path or LOCAL_MOUNTS.lgc_quarterly_csv
    qdf = pd.read_csv(src)
    qdf = qdf[qdf["series"] == "LGC_SPOT"].copy()
    # Map YYYYQn to exact quarter-end date
    q_ends = pd.PeriodIndex(qdf["period"], freq="Q").end_time.normalize()
    qdf["obs_date"] = q_ends
    qdf = qdf.sort_values("obs_date").drop_duplicates("obs_date", keep="last")

    idx = pd.date_range(start_date, end_date, freq="D")
    daily = pd.DataFrame({"calendar_date": idx})
    merged = daily.merge(
        qdf[["obs_date", "value", "period"]],
        left_on="calendar_date",
        right_on="obs_date",
        how="left",
    )
    merged["lgc_spot_causal"] = merged["value"].ffill().bfill()
    merged["lgc_spot_interp"] = merged["value"].interpolate(method="linear").ffill().bfill()
    merged["lgc_spot_causal"] = np.clip(merged["lgc_spot_causal"].astype(float), 0.0, None)
    merged["lgc_spot_interp"] = np.clip(merged["lgc_spot_interp"].astype(float), 0.0, None)
    return merged[["calendar_date", "lgc_spot_interp", "lgc_spot_causal"]]
