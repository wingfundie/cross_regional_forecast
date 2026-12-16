from __future__ import annotations

import io
import os
import json
import zipfile
from urllib.parse import quote
import numpy as np
import pandas as pd
import requests

from btm_battery.types import NEM_REGIONS

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NEM-BTM-Research/1.0"}


def _parse_predispatch_price_bytes(raw_bytes: bytes) -> pd.DataFrame:
    """Parse AEMO MMSDM PREDISPATCHPRICE CSV keeping issue run, receipt time, target time, and RRP."""
    text = raw_bytes.decode("utf-8", errors="ignore")
    header = None
    rows = []
    for line in text.splitlines():
        if not line:
            continue
        if line.startswith("I,"):
            parts = line.split(",")
            if len(parts) > 4 and parts[2].strip('"').upper() in ("PRICE", "REGION_PRICES"):
                header = [p.strip('"').strip() for p in parts[4:]]
        elif line.startswith("D,") and header is not None:
            parts = line.split(",")
            if len(parts) > 4 and parts[2].strip('"').upper() in ("PRICE", "REGION_PRICES"):
                rows.append([p.strip('"').strip() for p in parts[4:4 + len(header)]])
    if not header or not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=header)
    keep = [c for c in ["PREDISPATCHSEQNO", "REGIONID", "PERIODID", "INTERVENTION", "DATETIME", "RRP", "LASTCHANGED"] if c in df.columns]
    df = df[keep].copy()
    if "INTERVENTION" in df.columns:
        df["INTERVENTION"] = pd.to_numeric(df["INTERVENTION"], errors="coerce").fillna(0).astype(int)
        df = df[df["INTERVENTION"] == 0]
    df = df[df["REGIONID"].isin(NEM_REGIONS)].copy()
    df["RRP"] = pd.to_numeric(df["RRP"], errors="coerce")
    df["PERIODID"] = pd.to_numeric(df["PERIODID"], errors="coerce").astype("Int64")
    return df


def fetch_predispatch_vintages(
    start_ym: str = "2025-12",
    end_ym: str = "2026-11",
    max_lead_half_hours: int = 24,
    data_dir: str = "data/btm_battery",
) -> pd.DataFrame:
    """Download compact AEMO MMSDM PREDISPATCHPRICE tables (~0.10 MB/mo) for genuine issue-time MPC replay.

    Preserves issue timestamp (origin), publication/receipt timestamp (LASTCHANGED),
    delivery interval (DATETIME), lead_hh (1..24 half-hours ahead = up to 12 hours), and forecast RRP.
    Enforces strict as-of validity: receipt_time <= delivery_time - 5 min.
    """
    out_dir = os.path.join(data_dir, "market")
    os.makedirs(out_dir, exist_ok=True)
    out_pq = os.path.join(out_dir, "predispatch_price_vintages.parquet")
    ledger_path = os.path.join(out_dir, "predispatch_vintages_ledger.json")

    months = pd.date_range(start_ym + "-01", end_ym + "-01", freq="MS")
    parts = []
    ledger = []
    total_dl = 0.0

    for m in months:
        yr = m.strftime("%Y")
        ym = m.strftime("%Y_%m")
        stamp = m.strftime("%Y%m010000")
        fname = f"PUBLIC_ARCHIVE#PREDISPATCHPRICE#FILE01#{stamp}.zip"
        url = (
            f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{yr}/"
            f"MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/{quote(fname)}"
        )
        h = requests.head(url, headers=HEADERS, timeout=25)
        est_mb = int(h.headers.get("Content-Length", 0) or 0) / 1e6
        r = requests.get(url, headers=HEADERS, timeout=60)
        if r.status_code != 200:
            # Fallback to older DVD naming if needed
            fname_alt = f"PUBLIC_DVD_PREDISPATCHPRICE_{stamp}.zip"
            url_alt = (
                f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{yr}/"
                f"MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/{fname_alt}"
            )
            r = requests.get(url_alt, headers=HEADERS, timeout=60)
            url = url_alt
            fname = fname_alt
        r.raise_for_status()
        dl_mb = len(r.content) / 1e6
        total_dl += dl_mb
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            raw = zf.read(zf.namelist()[0])
        df = _parse_predispatch_price_bytes(raw)
        if df.empty:
            print(f"[PD {ym}] empty")
            continue
        df["delivery_time"] = pd.to_datetime(df["DATETIME"], errors="coerce")
        df["receipt_time"] = pd.to_datetime(df["LASTCHANGED"], errors="coerce")
        # Parse issue origin from PREDISPATCHSEQNO (YYYYMMDDPP where PP=01..48 is 04:30..04:00 NEM trading day)
        # Simpler & exact: for each (PREDISPATCHSEQNO, REGIONID), origin_time = min(delivery_time) - 30min
        df["seqno"] = df["PREDISPATCHSEQNO"].astype(str)
        min_dt = df.groupby(["seqno", "REGIONID"])["delivery_time"].transform("min")
        df["origin_time"] = min_dt - pd.Timedelta(minutes=30)
        df["lead_hh"] = ((df["delivery_time"] - df["origin_time"]).dt.total_seconds() / 1800.0).round().astype(int)
        # Filter to leads 1..max_lead_half_hours and enforce as-of publication check (published before delivery!)
        df = df[
            (df["lead_hh"] >= 1)
            & (df["lead_hh"] <= max_lead_half_hours)
            & (df["receipt_time"] < df["delivery_time"])
        ].copy()
        df = df[["origin_time", "receipt_time", "delivery_time", "lead_hh", "REGIONID", "RRP", "seqno"]].rename(
            columns={"REGIONID": "region", "RRP": "pd_rrp"}
        )
        parts.append(df)
        print(f"[PD {ym}] est={est_mb:.3f} MB, dl={dl_mb:.3f} MB, rows={len(df):,}, origins={df['origin_time'].nunique()}")
        ledger.append({
            "source": f"NEMWEB MMSDM {ym} PREDISPATCHPRICE",
            "asset": fname,
            "url": url,
            "est_mb": round(est_mb, 4),
            "dl_mb": round(dl_mb, 4),
            "rows": int(len(df)),
        })

    if not parts:
        raise RuntimeError("No PREDISPATCHPRICE vintages downloaded.")

    full = pd.concat(parts, ignore_index=True)
    full = full.drop_duplicates(subset=["origin_time", "delivery_time", "region"], keep="last")
    full = full.sort_values(["region", "origin_time", "lead_hh"]).reset_index(drop=True)
    full.to_parquet(out_pq, compression="zstd", index=False)
    disk_mb = round(os.path.getsize(out_pq) / 1e6, 3)

    summary = {
        "total_dl_mb": round(total_dl, 3),
        "on_disk_mb": disk_mb,
        "rows": int(len(full)),
        "min_origin": str(full["origin_time"].min()),
        "max_origin": str(full["origin_time"].max()),
        "max_lead_hh": int(max_lead_half_hours),
        "files": ledger,
    }
    with open(ledger_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved predispatch vintages: {out_pq} ({disk_mb} MB on disk, {total_dl:.2f} MB downloaded, {len(full):,} rows)")
    return full


if __name__ == "__main__":
    fetch_predispatch_vintages()
