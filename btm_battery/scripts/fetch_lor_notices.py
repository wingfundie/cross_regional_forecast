from __future__ import annotations

import io
import os
import re
import json
import zipfile
from urllib.parse import quote
import numpy as np
import pandas as pd
import requests

from btm_battery.types import NEM_REGIONS

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NEM-BTM-Research/1.0"}


def fetch_mmsdm_market_notices(out_dir: str = "data/btm_battery/market") -> pd.DataFrame:
    """Check MMSDM MARKETNOTICEDATA table sizes across 2024-2026 and extract LOR1/LOR2/LOR3 notices."""
    # First inspect 2026_10 listing to see exact table name for Market Notices
    base_probe = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_2026_10/MMSDM_Historical_Data_SQLLoader/DATA/"
    r = requests.get(base_probe, headers=HEADERS, timeout=25)
    r.raise_for_status()
    pat = re.compile(r'(\d+)\s+<A HREF="([^"]+)">([^<]+)</A>', re.I)
    mn_files = [m.groups() for m in pat.finditer(r.text) if "MARKETNOTICE" in m.group(3).upper() or "STPASA_REGIONSOLUTION" in m.group(3).upper()]
    print("MMSDM 2026_10 matching tables:")
    for sz, href, name in mn_files:
        print(f"  {name}: {int(sz)/1e6:.3f} MB")

    # Also inspect Reports/Archive/Market_Notice/
    r_arch = requests.get("https://nemweb.com.au/Reports/Archive/Market_Notice/", headers=HEADERS, timeout=25)
    arch_links = [m.groups() for m in pat.finditer(r_arch.text)]
    print(f"Archive Market_Notice files: {len(arch_links)}, last 5:")
    for sz, href, name in arch_links[-5:]:
        print(f"  {name}: {int(sz)/1e6:.3f} MB")

    # Download MARKETNOTICEDATA from MMSDM for 2023_09..2026_11 (tiny ~0.05-0.15 MB each -> ~3 MB total!)
    months = pd.date_range("2023-09-01", "2026-11-01", freq="MS")
    notices = []
    total_dl = 0.0
    for m in months:
        yr = m.strftime("%Y")
        ym = m.strftime("%Y_%m")
        stamp = m.strftime("%Y%m010000")
        # Older months (<= 2024_07) used PUBLIC_DVD_MARKETNOTICEDATA_..., newer (>= 2024_08) use PUBLIC_ARCHIVE#MARKETNOTICEDATA#FILE01#...
        candidates = [
            f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{yr}/MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/" + quote(f"PUBLIC_ARCHIVE#MARKETNOTICEDATA#FILE01#{stamp}.zip"),
            f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{yr}/MMSDM_{ym}/MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_DVD_MARKETNOTICEDATA_{stamp}.zip",
        ]
        got = False
        for url in candidates:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code == 200:
                total_dl += len(resp.content) / 1e6
                with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                    raw = zf.read(zf.namelist()[0]).decode("utf-8", errors="ignore")
                header = None
                for line in raw.splitlines():
                    if line.startswith("I,"):
                        parts = line.split(",")
                        if len(parts) > 4 and "MARKETNOTICE" in parts[2].upper():
                            header = [p.strip('"').strip() for p in parts[4:]]
                    elif line.startswith("D,") and header is not None:
                        # Use csv reader because REASON contains commas
                        import csv
                        row = next(csv.reader([line]))
                        if len(row) > 4:
                            vals = row[4:4 + len(header)]
                            if len(vals) == len(header):
                                rec = dict(zip(header, vals))
                                txt = (rec.get("REASON", "") + " " + rec.get("TYPEID", "") + " " + rec.get("EXTERNALREFERENCE", "")).upper()
                                if "LOR1" in txt or "LOR2" in txt or "LOR3" in txt or "LACK OF RESERVE" in txt:
                                    notices.append(rec)
                got = True
                break
        if not got:
            print(f"  [skip] {ym}: MARKETNOTICEDATA not found")

    print(f"Downloaded 39 months of MARKETNOTICEDATA: {total_dl:.2f} MB total, found {len(notices)} LOR notices.")
    ndf = pd.DataFrame(notices)
    if not ndf.empty:
        # Parse region and LOR level from notice text
        def parse_region_and_level(row):
            txt = (str(row.get("REASON", "")) + " " + str(row.get("EXTERNALREFERENCE", ""))).upper()
            lvl = 0
            if "LOR3" in txt or "LOR 3" in txt:
                lvl = 3
            elif "LOR2" in txt or "LOR 2" in txt:
                lvl = 2
            elif "LOR1" in txt or "LOR 1" in txt:
                lvl = 1
            elif "LACK OF RESERVE" in txt:
                lvl = 1
            regs = []
            for r_id, pats in [
                ("NSW1", ["NSW", "NEW SOUTH WALES"]),
                ("QLD1", ["QLD", "QUEENSLAND"]),
                ("VIC1", ["VIC", "VICTORIA"]),
                ("SA1", ["SA ", "SA1", "SOUTH AUSTRALIA", " SA,", " SA."]),
                ("TAS1", ["TAS", "TASMANIA"]),
            ]:
                if any(p in txt for p in pats):
                    regs.append(r_id)
            return lvl, ",".join(regs) if regs else "NEM"

        parsed = ndf.apply(parse_region_and_level, axis=1)
        ndf["lor_level"] = [p[0] for p in parsed]
        ndf["regions_mentioned"] = [p[1] for p in parsed]
        ndf["effective_time"] = pd.to_datetime(ndf.get("EFFECTIVEDATE", ndf.get("CREATIONDATE")), errors="coerce")
        ndf["creation_time"] = pd.to_datetime(ndf.get("CREATIONDATE"), errors="coerce")
        ndf = ndf.drop_duplicates(subset=["NOTICEID"]).sort_values("creation_time").reset_index(drop=True)
        out_path = os.path.join(out_dir, "aemo_lor_market_notices.parquet")
        ndf.to_parquet(out_path, compression="zstd", index=False)
        print(f"Saved {len(ndf)} unique LOR notices to {out_path} ({os.path.getsize(out_path)/1e6:.3f} MB)")
        print("LOR level counts:", ndf["lor_level"].value_counts().to_dict())

    with open(os.path.join(out_dir, "lor_notices_ledger.json"), "w", encoding="utf-8") as f:
        json.dump({"dl_mb": round(total_dl, 3), "n_lor_notices": int(len(ndf))}, f, indent=2)
    return ndf


def attach_lor_flags_to_panels(data_dir: str = "data/btm_battery") -> None:
    mkt_dir = os.path.join(data_dir, "market")
    ndf = pd.read_parquet(os.path.join(mkt_dir, "aemo_lor_market_notices.parquet"))
    p30_path = os.path.join(mkt_dir, "nem_market_30min.parquet")
    p5_path = os.path.join(mkt_dir, "nem_market_5min_recent.parquet")

    # Mark active LOR2/LOR3 event windows: notice creation/effective date +/- 4 hours (specifically actual LOR2/LOR3 notices
    # or same-day peak intervals when an Actual/Forecast LOR2/LOR3 notice is active in that region)
    # Distinguish Actual LOR vs Forecast LOR
    txt_col = (ndf["REASON"].astype(str) + " " + ndf["EXTERNALREFERENCE"].astype(str)).str.upper()
    ndf["is_actual"] = txt_col.str.contains("ACTUAL LOR|ACTUAL LACK OF RESERVE", regex=True)
    ndf["is_cancel"] = txt_col.str.contains("CANCELLATION|CANCELLED", regex=True)
    active_lor = ndf[(ndf["lor_level"] >= 2) & (~ndf["is_cancel"]) & (ndf["effective_time"].notna())].copy()
    print(f"Active LOR2/LOR3 notices (non-cancellation): {len(active_lor)} (actual={int(active_lor['is_actual'].sum())})")

    # Build a fast set of (region, date, hour) stressed intervals from LOR2/LOR3 notices
    # For each notice, flag a 4-hour window around effective_time (and evening peak 16:00-21:00 if same-day LOR2/3)
    lor_windows = {r: [] for r in NEM_REGIONS}
    for _, row in active_lor.iterrows():
        t0 = row["effective_time"]
        lvl = int(row["lor_level"])
        regs = [x for x in str(row["regions_mentioned"]).split(",") if x in NEM_REGIONS]
        if not regs:
            continue
        # Window: [t0 - 1h, t0 + 4h]
        for r in regs:
            lor_windows[r].append((t0 - pd.Timedelta(hours=1), t0 + pd.Timedelta(hours=4), lvl, bool(row["is_actual"])))

    for path in [p30_path, p5_path]:
        df = pd.read_parquet(path)
        t_all = pd.to_datetime(df["time"])
        lor_lvl = np.zeros(len(df), dtype=np.int8)
        lor_actual = np.zeros(len(df), dtype=np.int8)
        for r in NEM_REGIONS:
            rmask = (df["region"] == r).to_numpy()
            if not rmask.any() or not lor_windows[r]:
                continue
            rt = t_all.to_numpy()[rmask]
            rlvl = np.zeros(len(rt), dtype=np.int8)
            ract = np.zeros(len(rt), dtype=np.int8)
            for s, e, lvl, is_act in lor_windows[r]:
                m = (rt >= np.datetime64(s)) & (rt <= np.datetime64(e))
                if m.any():
                    rlvl[m] = np.maximum(rlvl[m], lvl)
                    if is_act:
                        ract[m] = 1
            lor_lvl[rmask] = rlvl
            lor_actual[rmask] = ract
        df["lor_level"] = lor_lvl
        df["lor_actual_flag"] = lor_actual
        # Combined stress flag: Active LOR2/LOR3 notice OR extreme scarcity RRP >= 1000 $/MWh
        df["lor_stress_flag"] = ((df["lor_level"] >= 2) | (df["rrp"] >= 1000.0)).astype(np.int8)
        df.to_parquet(path, compression="zstd", index=False)
        print(
            f"Updated {os.path.basename(path)}: LOR2/3 intervals={int((lor_lvl >= 2).sum())}, "
            f"Actual LOR2/3={int(lor_actual.sum())}, combined lor_stress={int(df['lor_stress_flag'].sum())}"
        )


if __name__ == "__main__":
    fetch_mmsdm_market_notices()
    attach_lor_flags_to_panels()
