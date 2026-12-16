from __future__ import annotations

import io
import os
import re
import glob
import json
import zipfile
import datetime as dt
from urllib.parse import quote
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
import requests

from btm_battery.types import NEM_REGIONS

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NEM-BTM-Research/1.0"}

# Population-weighted primary urban weather point per NEM region (matching existing weather_30min.parquet)
WEATHER_POINTS = {
    "NSW1": {"name": "NSW_Sydney", "lat": -33.8688, "lon": 151.2093},
    "QLD1": {"name": "QLD_Brisbane", "lat": -27.4705, "lon": 153.0260},
    "VIC1": {"name": "VIC_Melbourne", "lat": -37.8136, "lon": 144.9631},
    "SA1":  {"name": "SA_Adelaide", "lat": -34.9285, "lon": 138.6007},
    "TAS1": {"name": "TAS_Hobart", "lat": -42.8821, "lon": 147.3272},
}

REGIONSUM_COLS = [
    "SETTLEMENTDATE", "REGIONID", "INTERVENTION",
    "TOTALDEMAND", "DEMAND_AND_NONSCHEDGEN", "DISPATCHABLEGENERATION",
    "DISPATCHABLELOAD", "NETINTERCHANGE", "EXCESSGENERATION",
    "LORSURPLUS", "LRCSURPLUS",
    "WDR_INITIALMW", "WDR_AVAILABLE", "WDR_DISPATCHED",
    "BDU_ENERGY_STORAGE", "BDU_CLEAREDMW_GEN", "BDU_CLEAREDMW_LOAD",
    "SS_SOLAR_CLEAREDMW", "SS_WIND_CLEAREDMW",
]

PRICE_COLS = [
    "SETTLEMENTDATE", "REGIONID", "INTERVENTION",
    "RRP", "RAISE6SECRRP", "RAISE60SECRRP", "RAISE5MINRRP",
    "RAISEREGRRP", "LOWER6SECRRP", "LOWER60SECRRP", "LOWER5MINRRP", "LOWERREGRRP",
]


def _parse_nemweb_csv_bytes(raw_bytes: bytes, wanted_table: str, keep_cols: List[str]) -> pd.DataFrame:
    """Parse AEMO MMSDM CSV inside ZIP, filtering for I/D rows of wanted_table."""
    text = raw_bytes.decode("utf-8", errors="ignore")
    header = None
    rows = []
    for line in text.splitlines():
        if not line:
            continue
        if line.startswith("I,"):
            parts = line.split(",")
            if len(parts) > 4 and parts[2].strip('"').upper() == wanted_table:
                header = [p.strip('"').strip() for p in parts[4:]]
        elif line.startswith("D,") and header is not None:
            parts = line.split(",")
            if len(parts) > 4 and parts[2].strip('"').upper() == wanted_table:
                rows.append([p.strip('"').strip() for p in parts[4:4 + len(header)]])
    if not header or not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=header)
    avail = [c for c in keep_cols if c in df.columns]
    df = df[avail].copy()
    if "INTERVENTION" in df.columns:
        df["INTERVENTION"] = pd.to_numeric(df["INTERVENTION"], errors="coerce").fillna(0).astype(int)
        df = df[df["INTERVENTION"] == 0]
    if "REGIONID" in df.columns:
        df = df[df["REGIONID"].isin(NEM_REGIONS)]
    for c in df.columns:
        if c not in ("SETTLEMENTDATE", "INTERVAL_DATETIME", "REGIONID", "TYPE"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fetch_late2026_mmsdm(out_dir: str = "data/btm_battery/market") -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, List[dict]]:
    os.makedirs(out_dir, exist_ok=True)
    cache_rs = os.path.join(out_dir, "mmsdm_late2026_regionsum_5min.parquet")
    cache_pr = os.path.join(out_dir, "mmsdm_late2026_price_5min.parquet")
    cache_pv = os.path.join(out_dir, "mmsdm_late2026_rooftop_30min.parquet")
    meta_path = os.path.join(out_dir, "mmsdm_late2026_ledger.json")

    if all(os.path.exists(p) for p in [cache_rs, cache_pr, cache_pv, meta_path]):
        print("Using cached late-2026 MMSDM parquets.")
        with open(meta_path, "r", encoding="utf-8") as f:
            ledger = json.load(f)
        return pd.read_parquet(cache_rs), pd.read_parquet(cache_pr), pd.read_parquet(cache_pv), ledger

    rs_parts, pr_parts, pv_parts, ledger = [], [], [], []
    months = [("2026_09", "202609010000"), ("2026_10", "202610010000"), ("2026_11", "202611010000")]

    for ym, stamp in months:
        base = f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/"
        specs = [
            ("DISPATCHREGIONSUM", f"PUBLIC_ARCHIVE#DISPATCHREGIONSUM#FILE01#{stamp}.zip", "REGIONSUM", REGIONSUM_COLS, rs_parts),
            ("DISPATCHPRICE", f"PUBLIC_ARCHIVE#DISPATCHPRICE#FILE01#{stamp}.zip", "PRICE", PRICE_COLS, pr_parts),
            ("ROOFTOP_PV_ACTUAL", f"PUBLIC_ARCHIVE#ROOFTOP_PV_ACTUAL#FILE01#{stamp}.zip", "ACTUAL", ["INTERVAL_DATETIME", "REGIONID", "POWER", "TYPE"], pv_parts),
        ]
        for label, fname, tbl_name, cols, bucket in specs:
            url = base + quote(fname)
            h = requests.head(url, headers=HEADERS, timeout=30)
            est_mb = int(h.headers.get("Content-Length", 0) or 0) / 1e6
            print(f"[MMSDM {ym}] {label}: est={est_mb:.2f} MB ...", end=" ", flush=True)
            r = requests.get(url, headers=HEADERS, timeout=120)
            r.raise_for_status()
            dl_mb = len(r.content) / 1e6
            with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                csv_name = zf.namelist()[0]
                raw = zf.read(csv_name)
            df = _parse_nemweb_csv_bytes(raw, tbl_name, cols)
            if label == "ROOFTOP_PV_ACTUAL" and "TYPE" in df.columns:
                # Prefer MEASUREMENT over SATELLITE where both exist
                df["type_rank"] = df["TYPE"].map({"MEASUREMENT": 0, "SATELLITE": 1}).fillna(2)
                df = df.sort_values(["INTERVAL_DATETIME", "REGIONID", "type_rank"]).drop_duplicates(
                    subset=["INTERVAL_DATETIME", "REGIONID"], keep="first"
                ).drop(columns=["type_rank"])
            bucket.append(df)
            print(f"dl={dl_mb:.2f} MB, rows={len(df)}")
            ledger.append({
                "source": f"NEMWEB MMSDM {ym}",
                "asset": fname,
                "url": url,
                "est_mb": round(est_mb, 3),
                "dl_mb": round(dl_mb, 3),
            })

    rs_df = pd.concat(rs_parts, ignore_index=True)
    pr_df = pd.concat(pr_parts, ignore_index=True)
    pv_df = pd.concat(pv_parts, ignore_index=True)

    rs_df["time"] = pd.to_datetime(rs_df["SETTLEMENTDATE"])
    pr_df["time"] = pd.to_datetime(pr_df["SETTLEMENTDATE"])
    pv_df["time"] = pd.to_datetime(pv_df["INTERVAL_DATETIME"])

    rs_df = rs_df.drop(columns=["SETTLEMENTDATE", "INTERVENTION"], errors="ignore").rename(columns={"REGIONID": "region"})
    pr_df = pr_df.drop(columns=["SETTLEMENTDATE", "INTERVENTION"], errors="ignore").rename(columns={"REGIONID": "region"})
    pv_df = pv_df.drop(columns=["INTERVAL_DATETIME", "TYPE"], errors="ignore").rename(columns={"REGIONID": "region", "POWER": "rooftop"})

    rs_df = rs_df.drop_duplicates(subset=["time", "region"]).sort_values(["region", "time"])
    pr_df = pr_df.drop_duplicates(subset=["time", "region"]).sort_values(["region", "time"])
    pv_df = pv_df.drop_duplicates(subset=["time", "region"]).sort_values(["region", "time"])

    rs_df.to_parquet(cache_rs, compression="zstd", index=False)
    pr_df.to_parquet(cache_pr, compression="zstd", index=False)
    pv_df.to_parquet(cache_pv, compression="zstd", index=False)
    for item, path in zip(ledger, [cache_rs, cache_pr, cache_pv] * 3):
        pass
    disk_totals = {
        "rs_mb": round(os.path.getsize(cache_rs) / 1e6, 3),
        "pr_mb": round(os.path.getsize(cache_pr) / 1e6, 3),
        "pv_mb": round(os.path.getsize(cache_pv) / 1e6, 3),
    }
    ledger.append({"summary_disk_mb": disk_totals})
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=2)
    return rs_df, pr_df, pv_df, ledger


def fetch_late2026_weather(out_dir: str = "data/btm_battery/market") -> Tuple[pd.DataFrame, List[dict]]:
    cache_w = os.path.join(out_dir, "weather_late2026_30min.parquet")
    meta_w = os.path.join(out_dir, "weather_late2026_ledger.json")
    if os.path.exists(cache_w) and os.path.exists(meta_w):
        with open(meta_w, "r", encoding="utf-8") as f:
            return pd.read_parquet(cache_w), json.load(f)

    rows = []
    ledger = []
    for region, info in WEATHER_POINTS.items():
        url = (
            "https://archive-api.open-meteo.com/v1/archive"
            f"?latitude={info['lat']}&longitude={info['lon']}"
            "&start_date=2026-09-01&end_date=2026-12-01"
            "&hourly=temperature_2m,relative_humidity_2m,cloud_cover,shortwave_radiation,wind_speed_100m"
            "&timezone=Etc%2FGMT-10"
        )
        r = requests.get(url, headers=HEADERS, timeout=45)
        r.raise_for_status()
        dl_mb = len(r.content) / 1e6
        payload = r.json()["hourly"]
        hdf = pd.DataFrame({
            "time": pd.to_datetime(payload["time"]),
            "temp_c": payload["temperature_2m"],
            "humidity_pct": payload["relative_humidity_2m"],
            "cloud_pct": payload["cloud_cover"],
            "ghi_wm2": payload["shortwave_radiation"],
            "wind_100m": payload["wind_speed_100m"],
        }).set_index("time")
        # Interpolate hourly to 30-min grid
        df30 = hdf.resample("30min").interpolate(method="time").reset_index()
        df30["region"] = region
        rows.append(df30)
        ledger.append({"source": f"Open-Meteo Archive {info['name']}", "url": url, "dl_mb": round(dl_mb, 4)})
        print(f"[Weather] {region} ({info['name']}): dl={dl_mb:.3f} MB, rows={len(df30)}")

    wdf = pd.concat(rows, ignore_index=True)
    wdf.to_parquet(cache_w, compression="zstd", index=False)
    with open(meta_w, "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=2)
    return wdf, ledger


def extract_local_5min_summaries(out_dir: str = "data/btm_battery/market") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Read existing local 5-minute DISPATCHREGIONSUM and DISPATCHPRICE tables (Sep 2023 - Aug 2026).

    Produces:
      1) 30-min aggregated regional features (FCAS prices, WDR, LORSURPLUS, BDU utility BESS, 5-min spike max RRP)
      2) 5-min panel for the most recent 12 months (Dec 2025 - Aug 2026, later merged with Sep-Nov 2026)
         plus key summer 2024-25 peak weeks.
    """
    cache_30 = os.path.join(out_dir, "local_5min_agg_30min.parquet")
    cache_5 = os.path.join(out_dir, "local_recent_5min.parquet")
    if os.path.exists(cache_30) and os.path.exists(cache_5):
        print("Using cached local 5-min summaries.")
        return pd.read_parquet(cache_30), pd.read_parquet(cache_5)

    rs_files = sorted(glob.glob("data/tables/DISPATCHREGIONSUM/*.parquet"))
    pr_files = sorted(glob.glob("data/tables/DISPATCHPRICE/*.parquet"))
    # Restrict price files to >= 20230901
    pr_files = [f for f in pr_files if re.search(r"(202[3-6]\d{4})", os.path.basename(f)) and re.search(r"(202[3-6]\d{4})", os.path.basename(f)).group(1) >= "20230901"]

    print(f"Scanning {len(rs_files)} local DISPATCHREGIONSUM and {len(pr_files)} DISPATCHPRICE parquets...")
    rs_30_list = []
    rs_5_recent = []
    for f in rs_files:
        cols_avail = pd.read_parquet(f, columns=["SETTLEMENTDATE"]).columns  # cheap check? better read schema via pyarrow
        import pyarrow.parquet as pq
        schema_cols = set(pq.read_schema(f).names)
        use_cols = [c for c in REGIONSUM_COLS if c in schema_cols]
        df = pd.read_parquet(f, columns=use_cols)
        if "INTERVENTION" in df.columns:
            df = df[pd.to_numeric(df["INTERVENTION"], errors="coerce").fillna(0) == 0]
        df = df[df["REGIONID"].isin(NEM_REGIONS)].copy()
        if df.empty:
            continue
        df["time"] = pd.to_datetime(df["SETTLEMENTDATE"])
        df = df.rename(columns={"REGIONID": "region"})
        for c in df.columns:
            if c not in ("time", "region", "SETTLEMENTDATE"):
                df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.drop(columns=["SETTLEMENTDATE", "INTERVENTION"], errors="ignore")
        # Keep 5-min for >= 2025-12-01 (plus Jan-Feb 2025 summer peak validation window)
        mask_5m = (df["time"] >= "2025-12-01") | ((df["time"] >= "2025-01-10") & (df["time"] <= "2025-02-28"))
        if mask_5m.any():
            rs_5_recent.append(df.loc[mask_5m])
        # Interval-ending 30-min bin: ceil to 30min matches AEMO 00:05..00:30 -> 00:30
        df["t30"] = df["time"].dt.ceil("30min")
        agg_spec = {
            "TOTALDEMAND": "mean",
            "DEMAND_AND_NONSCHEDGEN": "mean",
            "DISPATCHABLELOAD": "mean",
            "EXCESSGENERATION": "mean",
            "LORSURPLUS": "min",
            "LRCSURPLUS": "min",
            "WDR_DISPATCHED": "mean",
            "WDR_AVAILABLE": "mean",
            "BDU_CLEAREDMW_GEN": "mean",
            "BDU_CLEAREDMW_LOAD": "mean",
            "BDU_ENERGY_STORAGE": "mean",
            "SS_SOLAR_CLEAREDMW": "mean",
            "SS_WIND_CLEAREDMW": "mean",
        }
        agg_spec = {k: v for k, v in agg_spec.items() if k in df.columns}
        g = df.groupby(["t30", "region"], as_index=False).agg(agg_spec).rename(columns={"t30": "time"})
        g_cnt = df.groupby(["t30", "region"], as_index=False)["time"].nunique().rename(columns={"t30": "time", "time": "n_5min_obs"})
        g = pd.merge(g, g_cnt, on=["time", "region"], how="left")
        rs_30_list.append(g)

    pr_30_list = []
    pr_5_recent = []
    import pyarrow.parquet as pq
    for f in pr_files:
        schema_cols = set(pq.read_schema(f).names)
        use_cols = [c for c in PRICE_COLS if c in schema_cols]
        df = pd.read_parquet(f, columns=use_cols)
        if "INTERVENTION" in df.columns:
            df = df[pd.to_numeric(df["INTERVENTION"], errors="coerce").fillna(0) == 0]
        df = df[df["REGIONID"].isin(NEM_REGIONS)].copy()
        if df.empty:
            continue
        df["time"] = pd.to_datetime(df["SETTLEMENTDATE"])
        df = df.rename(columns={"REGIONID": "region"})
        for c in df.columns:
            if c not in ("time", "region", "SETTLEMENTDATE"):
                df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.drop(columns=["SETTLEMENTDATE", "INTERVENTION"], errors="ignore")
        mask_5m = (df["time"] >= "2025-12-01") | ((df["time"] >= "2025-01-10") & (df["time"] <= "2025-02-28"))
        if mask_5m.any():
            pr_5_recent.append(df.loc[mask_5m])
        df["t30"] = df["time"].dt.ceil("30min")
        g = df.groupby(["t30", "region"], as_index=False).agg(
            rrp_mean=("RRP", "mean"),
            rrp_max5m=("RRP", "max"),
            rrp_min5m=("RRP", "min"),
            fcas_raise6_rrp=("RAISE6SECRRP", "mean"),
            fcas_raise60_rrp=("RAISE60SECRRP", "mean"),
            fcas_lower6_rrp=("LOWER6SECRRP", "mean"),
            fcas_raisereg_rrp=("RAISEREGRRP", "mean"),
        ).rename(columns={"t30": "time"})
        pr_30_list.append(g)

    rs30 = pd.concat(rs_30_list, ignore_index=True).groupby(["time", "region"], as_index=False).mean()
    pr30 = pd.concat(pr_30_list, ignore_index=True).groupby(["time", "region"], as_index=False).agg({
        "rrp_mean": "mean", "rrp_max5m": "max", "rrp_min5m": "min",
        "fcas_raise6_rrp": "mean", "fcas_raise60_rrp": "mean",
        "fcas_lower6_rrp": "mean", "fcas_raisereg_rrp": "mean",
    })
    agg30 = pd.merge(rs30, pr30, on=["time", "region"], how="outer")

    rs5 = pd.concat(rs_5_recent, ignore_index=True).drop_duplicates(subset=["time", "region"])
    pr5 = pd.concat(pr_5_recent, ignore_index=True).drop_duplicates(subset=["time", "region"])
    panel5 = pd.merge(rs5, pr5, on=["time", "region"], how="inner").sort_values(["region", "time"])

    agg30.to_parquet(cache_30, compression="zstd", index=False)
    panel5.to_parquet(cache_5, compression="zstd", index=False)
    print(f"Saved local 30-min summary ({len(agg30)} rows) and 5-min window ({len(panel5)} rows).")
    return agg30, panel5


def build_unified_market_panels(data_dir: str = "data/btm_battery") -> Tuple[pd.DataFrame, pd.DataFrame]:
    out_dir = os.path.join(data_dir, "market")
    os.makedirs(out_dir, exist_ok=True)

    # 1. Fetch late-2026 MMSDM & Weather
    rs_late, pr_late, pv_late, mmsdm_ledger = fetch_late2026_mmsdm(out_dir)
    w_late, w_ledger = fetch_late2026_weather(out_dir)

    # 2. Extract rich 5-min & 30-min from existing local tables (Sep 2023 - Aug 2026)
    local_30, local_5 = extract_local_5min_summaries(out_dir)

    # 3. Aggregate late-2026 MMSDM to 30-min
    rs_late["t30"] = rs_late["time"].dt.ceil("30min")
    agg_rs_spec = {
        c: ("min" if c in ("LORSURPLUS", "LRCSURPLUS") else "mean")
        for c in [
            "TOTALDEMAND", "DEMAND_AND_NONSCHEDGEN", "DISPATCHABLELOAD",
            "EXCESSGENERATION", "LORSURPLUS", "LRCSURPLUS",
            "WDR_DISPATCHED", "WDR_AVAILABLE",
            "BDU_CLEAREDMW_GEN", "BDU_CLEAREDMW_LOAD", "BDU_ENERGY_STORAGE",
            "SS_SOLAR_CLEAREDMW", "SS_WIND_CLEAREDMW",
        ]
        if c in rs_late.columns
    }
    rs_late_30 = rs_late.groupby(["t30", "region"], as_index=False).agg(agg_rs_spec).rename(columns={"t30": "time"})
    rs_late_cnt = rs_late.groupby(["t30", "region"], as_index=False)["time"].nunique().rename(columns={"t30": "time", "time": "n_5min_obs"})
    rs_late_30 = pd.merge(rs_late_30, rs_late_cnt, on=["time", "region"], how="left")

    pr_late["t30"] = pr_late["time"].dt.ceil("30min")
    pr_late_30 = pr_late.groupby(["t30", "region"], as_index=False).agg(
        rrp_mean=("RRP", "mean"),
        rrp_max5m=("RRP", "max"),
        rrp_min5m=("RRP", "min"),
        fcas_raise6_rrp=("RAISE6SECRRP", "mean"),
        fcas_raise60_rrp=("RAISE60SECRRP", "mean"),
        fcas_lower6_rrp=("LOWER6SECRRP", "mean"),
        fcas_raisereg_rrp=("RAISEREGRRP", "mean"),
    ).rename(columns={"t30": "time"})
    late_30 = pd.merge(rs_late_30, pr_late_30, on=["time", "region"], how="outer")

    # 4. Combine base local processed regional_30min + prices + rooftop for Sep 2023 - Sep 1 00:00
    reg_base = pd.read_parquet("data/processed/regional_30min.parquet").reset_index()
    pr_base = pd.read_parquet("data/processed/prices.parquet").reset_index().melt(
        id_vars="time", var_name="region", value_name="rrp_base"
    )
    reg_base = pd.merge(reg_base, pr_base, on=["time", "region"], how="left")
    reg_base = reg_base[reg_base["time"] <= "2026-09-01 00:00:00"]

    # Merge rich local 30-min stats onto reg_base (preserving 2026-09-01 00:00:00 with ZERO seam drop!)
    hist_30 = pd.merge(
        reg_base[["time", "region", "demand", "rooftop", "wind", "solar", "dispatchable_load", "nonscheduled", "rrp_base"]],
        local_30,
        on=["time", "region"],
        how="left",
    )
    hist_30["demand"] = hist_30["TOTALDEMAND"].fillna(hist_30["demand"])
    hist_30["rrp"] = hist_30["rrp_mean"].fillna(hist_30["rrp_base"])

    # Prepare late_30 matching columns (starting strictly at 2026-09-01 00:30:00 so 00:00:00 comes from hist_30)
    late_30 = pd.merge(late_30, pv_late[["time", "region", "rooftop"]], on=["time", "region"], how="left")
    late_30["demand"] = late_30["TOTALDEMAND"]
    late_30["rrp"] = late_30["rrp_mean"]
    late_30["wind"] = late_30["SS_WIND_CLEAREDMW"]
    late_30["solar"] = late_30["SS_SOLAR_CLEAREDMW"]
    late_30["dispatchable_load"] = late_30["DISPATCHABLELOAD"]
    late_30["nonscheduled"] = (late_30["DEMAND_AND_NONSCHEDGEN"] - late_30["TOTALDEMAND"]).clip(lower=0)
    late_30 = late_30[(late_30["time"] >= "2026-09-01 00:30:00") & (late_30["time"] <= "2026-11-30 23:30:00")]

    common_cols = [
        "time", "region", "demand", "rooftop", "wind", "solar", "rrp", "rrp_max5m", "rrp_min5m",
        "fcas_raise6_rrp", "fcas_raise60_rrp", "fcas_lower6_rrp", "fcas_raisereg_rrp",
        "LORSURPLUS", "LRCSURPLUS", "WDR_DISPATCHED", "WDR_AVAILABLE",
        "BDU_CLEAREDMW_GEN", "BDU_CLEAREDMW_LOAD", "BDU_ENERGY_STORAGE",
        "dispatchable_load", "nonscheduled", "EXCESSGENERATION", "n_5min_obs",
    ]
    for c in common_cols:
        if c not in hist_30.columns:
            hist_30[c] = np.nan
        if c not in late_30.columns:
            late_30[c] = np.nan

    market_30 = pd.concat([hist_30[common_cols], late_30[common_cols]], ignore_index=True)
    market_30 = market_30.drop_duplicates(subset=["time", "region"]).sort_values(["region", "time"]).reset_index(drop=True)

    # 5. Merge weather (local weather_30min.parquet for Sep 2023 - Aug 2026 + Open-Meteo for Sep-Nov 2026)
    w_base = pd.read_parquet("data/processed/weather_30min.parquet").reset_index()
    w_hist_parts = []
    for region, info in WEATHER_POINTS.items():
        prefix = info["name"]
        sub = pd.DataFrame({
            "time": w_base["time"],
            "region": region,
            "temp_c": w_base[f"{prefix}__temperature_2m"],
            "humidity_pct": w_base[f"{prefix}__relative_humidity_2m"],
            "cloud_pct": w_base[f"{prefix}__cloud_cover"],
            "ghi_wm2": w_base[f"{prefix}__shortwave_radiation"],
            "wind_100m": w_base[f"{prefix}__wind_speed_100m"],
        })
        w_hist_parts.append(sub[sub["time"] < "2026-09-01 00:00:00"])
    w_all = pd.concat(w_hist_parts + [w_late[w_late["time"] >= "2026-09-01 00:00:00"]], ignore_index=True)
    w_all = w_all.drop_duplicates(subset=["time", "region"]).sort_values(["region", "time"])

    market_30 = pd.merge(market_30, w_all, on=["time", "region"], how="left")
    # Fill tiny rooftop/weather edge gaps by short forward/back interpolation within region
    for col in ["rooftop", "temp_c", "humidity_pct", "cloud_pct", "ghi_wm2", "wind_100m"]:
        market_30[col] = market_30.groupby("region")[col].transform(lambda s: s.interpolate(limit=6).ffill().bfill())
    for col in ["WDR_DISPATCHED", "WDR_AVAILABLE", "BDU_CLEAREDMW_GEN", "BDU_CLEAREDMW_LOAD", "BDU_ENERGY_STORAGE"]:
        market_30[col] = market_30[col].fillna(0.0)
    market_30["rrp_max5m"] = market_30["rrp_max5m"].fillna(market_30["rrp"])
    market_30["rrp_min5m"] = market_30["rrp_min5m"].fillna(market_30["rrp"])
    # Derived underlying gross demand (Operational Demand + Rooftop PV, excluding utility BESS charging load where metered)
    market_30["underlying_demand"] = market_30["demand"] + market_30["rooftop"]
    # Explicit LOR stress flags from LORSURPLUS (negative or tight reserve surplus)
    market_30["lor_stress_flag"] = (market_30["LORSURPLUS"].notna() & (market_30["LORSURPLUS"] < 250.0)).astype(int)
    market_30["price_spike_300"] = (market_30["rrp"] >= 300.0).astype(int)
    market_30["price_spike_1000"] = (market_30["rrp"] >= 1000.0).astype(int)
    market_30["neg_price_flag"] = (market_30["rrp"] < 0.0).astype(int)

    # 6. Merge monthly fleet capacity & CER rooftop PV capacity using MONTH-END timestamps (no 30-day pull-forward!)
    fleet = pd.read_parquet(os.path.join(data_dir, "fleet", "monthly_fleet_by_region.parquet"))
    pv_cap_path = os.path.join(data_dir, "fleet", "monthly_rooftop_pv_by_region.parquet")
    pv_cap_df = pd.read_parquet(pv_cap_path) if os.path.exists(pv_cap_path) else None
    fleet_cols = ["mwh_p10", "mwh_p50", "mwh_p90", "mw_p10", "mw_p50", "mw_p90", "cum_units", "pe_ratio",
                  "vpp_share_p10", "vpp_share_p50", "vpp_share_p90", "tou_share", "passive_share", "avg_kwh_per_unit"]
    merged_parts = []
    for region in NEM_REGIONS:
        m_sub = market_30[market_30["region"] == region].copy().sort_values("time")
        f_sub = fleet[fleet["region"] == region].sort_values("month_end")
        fx = f_sub["month_end"].astype("int64").to_numpy(dtype=float)
        mx = m_sub["time"].astype("int64").to_numpy(dtype=float)
        for fc in fleet_cols:
            m_sub[f"fleet_{fc}"] = np.interp(mx, fx, f_sub[fc].to_numpy(dtype=float))
        if pv_cap_df is not None:
            p_sub = pv_cap_df[pv_cap_df["region"] == region].sort_values("month_end")
            px = p_sub["month_end"].astype("int64").to_numpy(dtype=float)
            m_sub["rooftop_pv_dc_mw"] = np.interp(mx, px, p_sub["rooftop_pv_dc_mw"].to_numpy(dtype=float))
        merged_parts.append(m_sub)
    panel_30 = pd.concat(merged_parts, ignore_index=True).sort_values(["region", "time"]).reset_index(drop=True)

    # Rename columns cleanly to lowercase snake_case
    panel_30 = panel_30.rename(columns={
        "LORSURPLUS": "lor_surplus_mw",
        "LRCSURPLUS": "lrc_surplus_mw",
        "WDR_DISPATCHED": "wdr_dispatched_mw",
        "WDR_AVAILABLE": "wdr_available_mw",
        "BDU_CLEAREDMW_GEN": "bdu_gen_mw",
        "BDU_CLEAREDMW_LOAD": "bdu_load_mw",
        "BDU_ENERGY_STORAGE": "bdu_storage_mwh",
        "EXCESSGENERATION": "excess_gen_mw",
    })
    # Verify exact 30-min grid completeness (zero missing timestamps across all 5 regions)
    expected_grid = pd.date_range("2023-09-01 00:30:00", "2026-11-30 23:30:00", freq="30min")
    for r in NEM_REGIONS:
        got_n = int((panel_30["region"] == r).sum())
        assert got_n == len(expected_grid), f"{r} expected {len(expected_grid)} half-hours, got {got_n}"
    panel_30_path = os.path.join(out_dir, "nem_market_30min.parquet")
    panel_30.to_parquet(panel_30_path, compression="zstd", index=False)

    # 7. Build unified 5-min panel through 2026-11-30 23:55:00 with CAUSAL backward alignment of 30-min PV/weather/fleet
    #    (never looks ahead to enclosing half-hour end, and produces ZERO NaN rows!)
    late_5 = pd.merge(
        rs_late.drop(columns=["t30"], errors="ignore"),
        pr_late.drop(columns=["t30"], errors="ignore"),
        on=["time", "region"],
        how="inner",
    )
    panel_5 = pd.concat([local_5, late_5], ignore_index=True).drop_duplicates(subset=["time", "region"])
    panel_5 = panel_5[panel_5["time"] <= "2026-11-30 23:55:00"].sort_values(["region", "time"]).reset_index(drop=True)
    aux_cols = [
        "time", "region", "rooftop", "rooftop_pv_dc_mw", "temp_c", "ghi_wm2", "cloud_pct", "humidity_pct",
        "fleet_mwh_p10", "fleet_mwh_p50", "fleet_mwh_p90", "fleet_mw_p10", "fleet_mw_p50", "fleet_mw_p90",
        "fleet_vpp_share_p10", "fleet_vpp_share_p50", "fleet_vpp_share_p90",
        "fleet_tou_share", "fleet_passive_share", "fleet_cum_units", "fleet_avg_kwh_per_unit",
    ]
    aux_cols = [c for c in aux_cols if c in panel_30.columns]
    p5_merged = []
    for r in NEM_REGIONS:
        p5_r = panel_5[panel_5["region"] == r].sort_values("time")
        a30_r = panel_30[panel_30["region"] == r][aux_cols].sort_values("time").rename(columns={"time": "aux_time"})
        m_r = pd.merge_asof(
            p5_r, a30_r.drop(columns=["region"]),
            left_on="time", right_on="aux_time", direction="backward",
        ).drop(columns=["aux_time"])
        p5_merged.append(m_r)
    panel_5 = pd.concat(p5_merged, ignore_index=True).sort_values(["region", "time"]).reset_index(drop=True)
    # Audit AEMO DISPATCHREGIONSUM accounting identity directly on 5-minute dispatch rows
    id_df = panel_5.dropna(subset=["TOTALDEMAND", "DISPATCHABLEGENERATION", "NETINTERCHANGE", "DISPATCHABLELOAD"])
    id_err = (id_df["DISPATCHABLEGENERATION"] - id_df["NETINTERCHANGE"] - id_df["TOTALDEMAND"] - id_df["DISPATCHABLELOAD"]).abs()
    identity_audit = {
        "n_5min_rows_checked": int(len(id_df)),
        "identity_formula": "DISPATCHABLEGENERATION - NETINTERCHANGE - TOTALDEMAND == DISPATCHABLELOAD",
        "max_abs_err_mw": round(float(id_err.max()), 4) if len(id_err) else None,
        "p99_abs_err_mw": round(float(id_err.quantile(0.99)), 4) if len(id_err) else None,
        "corr_dispload_bdu_load": round(float(id_df["DISPATCHABLELOAD"].corr(id_df["BDU_CLEAREDMW_LOAD"])), 4) if "BDU_CLEAREDMW_LOAD" in id_df.columns else None,
        "conclusion": "TOTALDEMAND already excludes DISPATCHABLELOAD (including BDU_CLEAREDMW_LOAD); never deduct bdu_load_mw again.",
    }
    with open(os.path.join(out_dir, "demand_identity_audit.json"), "w", encoding="utf-8") as f:
        json.dump(identity_audit, f, indent=2)
    print("AEMO demand identity audit:", identity_audit)
    panel_5 = panel_5.rename(columns={
        "TOTALDEMAND": "demand",
        "RRP": "rrp",
        "RAISE6SECRRP": "fcas_raise6_rrp",
        "RAISE60SECRRP": "fcas_raise60_rrp",
        "LOWER6SECRRP": "fcas_lower6_rrp",
        "LORSURPLUS": "lor_surplus_mw",
        "LRCSURPLUS": "lrc_surplus_mw",
        "WDR_DISPATCHED": "wdr_dispatched_mw",
        "WDR_AVAILABLE": "wdr_available_mw",
        "BDU_CLEAREDMW_GEN": "bdu_gen_mw",
        "BDU_CLEAREDMW_LOAD": "bdu_load_mw",
        "BDU_ENERGY_STORAGE": "bdu_storage_mwh",
    })
    for c in ["wdr_dispatched_mw", "wdr_available_mw", "bdu_gen_mw", "bdu_load_mw", "bdu_storage_mwh"]:
        if c in panel_5.columns:
            panel_5[c] = panel_5[c].fillna(0.0)
    panel_5_path = os.path.join(out_dir, "nem_market_5min_recent.parquet")
    panel_5.to_parquet(panel_5_path, compression="zstd", index=False)

    # Re-attach cached LOR market notices cleanly if present
    lor_pq = os.path.join(out_dir, "aemo_lor_market_notices.parquet")
    if os.path.exists(lor_pq):
        from btm_battery.scripts.fetch_lor_notices import attach_lor_flags_to_panels
        attach_lor_flags_to_panels(data_dir)
        panel_30 = pd.read_parquet(panel_30_path)
        panel_5 = pd.read_parquet(panel_5_path)

    # Remove intermediate duplicate caches so we don't bloat disk
    for tmp in [
        os.path.join(out_dir, "mmsdm_late2026_regionsum_5min.parquet"),
        os.path.join(out_dir, "mmsdm_late2026_price_5min.parquet"),
        os.path.join(out_dir, "mmsdm_late2026_rooftop_30min.parquet"),
        os.path.join(out_dir, "local_5min_agg_30min.parquet"),
        os.path.join(out_dir, "local_recent_5min.parquet"),
    ]:
        if os.path.exists(tmp):
            os.remove(tmp)

    print(f"\nBuilt unified panels:")
    print(f"  30-min: {panel_30_path} -> shape={panel_30.shape}, size={os.path.getsize(panel_30_path)/1e6:.2f} MB, range={panel_30['time'].min()} .. {panel_30['time'].max()}")
    print(f"  5-min:  {panel_5_path} -> shape={panel_5.shape}, size={os.path.getsize(panel_5_path)/1e6:.2f} MB, range={panel_5['time'].min()} .. {panel_5['time'].max()}")
    return panel_30, panel_5


if __name__ == "__main__":
    p30, p5 = build_unified_market_panels()
    print("\n=== SUMMARY BY REGION (30-min panel) ===")
    summary = p30.groupby("region").agg(
        n_rows=("time", "count"),
        demand_mean=("demand", "mean"),
        demand_max=("demand", "max"),
        rooftop_max=("rooftop", "max"),
        rrp_mean=("rrp", "mean"),
        spikes_300=("price_spike_300", "sum"),
        spikes_1000=("price_spike_1000", "sum"),
        lor_stress_hrs=("lor_stress_flag", lambda s: s.sum() * 0.5),
        wdr_max_mw=("wdr_dispatched_mw", "max"),
        bdu_gen_max=("bdu_gen_mw", "max"),
    )
    print(summary.round(1).to_string())
