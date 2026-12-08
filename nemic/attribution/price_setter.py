"""Stage setters: NEMDE NemPriceSetter daily archives -> energy price-setting records per interval.

Source: https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/YYYY/NEMDE_YYYY_MM/NEMDE_Market_Data/
NEMDE_Files/NemPriceSetter_YYYYMMDD_xml.zip. Every month from 2021-09 to 2026-06 is an unpacked directory
in that layout (from 2026-07 the archive switches to monthly NEMDE_YYYY_MM.zip, outside the study window).
Each daily zip holds 288 files NEMPriceSetter_YYYYMMDDPPP00.xml, one per dispatch interval of NEMDE trading
day YYYYMMDD, which runs from interval end 04:05 on that day to 04:00 the next day.

Each XML is <SolutionAnalysis> with <PriceSetting> elements carrying:
PeriodID (interval end, ISO with +10:00), RegionID (NSW1...), Market (Energy or an FCAS service),
Price (regional price for that market), Unit (DUID, or an MNSP such as "T-V-MNSP1,VIC1"),
DispatchedMarket (offer the unit is marginal in: ENOF/LDOF/BDOF,GEN/BDOF,LOAD for energy, an FCAS
service code when energy price is set through co-optimisation, or tbslack1/tbslack2 for tie-break slacks),
BandNo, Increase (MW change of the unit per MW of regional demand), RRNBandPrice (band price at the
regional reference node) and BandCost (RRNBandPrice x Increase). BandCost sums to Price across a region's
records in an interval.

Kept: Market == "Energy" only, excluding tie-break slack records (DispatchedMarket tbslack*), whose Unit is
a composite tied-offer key and whose BandCost is ~1e-5. Output columns: interval_end (naive fixed UTC+10),
region (NSW/QLD/SA/TAS/VIC), DUID (Unit verbatim), increase, band_cost, price, dispatched_market.
A month file holds interval ends in (month start, next month start], so it also reads the previous
month's last trading day.
"""
import argparse
import hashlib
import io
import json
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd

from nemic.attribution.common import DATA, MONTHS, REGIONS, reserve, sha, write_json
from nemic.common import session

OUT = DATA / "price_setter"
WORKERS = 4
ATTEMPTS = 5
COLUMNS = ["interval_end", "region", "DUID", "increase", "band_cost", "price", "dispatched_market"]


def day_url(day):
    return (f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/{day:%Y}/NEMDE_{day:%Y_%m}/"
            f"NEMDE_Market_Data/NEMDE_Files/NemPriceSetter_{day:%Y%m%d}_xml.zip")


def trading_days(month):
    return pd.date_range(month.start_time - pd.Timedelta(days=1), month.end_time.normalize(), freq="D")


_local = threading.local()


def fetch(url):
    """Return the zip bytes, or None when NEMWEB has no file for that day."""
    if not hasattr(_local, "s"):
        _local.s = session()
    for attempt in range(ATTEMPTS):
        try:
            r = _local.s.get(url, timeout=120)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except Exception:
            if attempt == ATTEMPTS - 1:
                raise
            time.sleep(2 ** attempt)


def parse_day(content):
    rows = []
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        for name in z.namelist():
            with z.open(name) as stream:
                for _, el in ET.iterparse(stream):
                    if el.tag != "PriceSetting":
                        continue
                    a = el.attrib
                    if a["Market"] == "Energy" and not a["DispatchedMarket"].startswith("tbslack"):
                        rows.append((a["PeriodID"], a["RegionID"], a["Unit"], a["Increase"], a["BandCost"],
                                     a["Price"], a["DispatchedMarket"]))
                    el.clear()
    return rows


def frame(rows):
    df = pd.DataFrame(rows, columns=COLUMNS)
    stamps = pd.to_datetime(df.interval_end, format="ISO8601")
    if str(stamps.dt.tz) != "UTC+10:00":
        raise ValueError(f"unexpected PeriodID offset {stamps.dt.tz}")
    df["interval_end"] = stamps.dt.tz_localize(None)
    df["region"] = pd.Categorical(df.region.str.removesuffix("1"), categories=REGIONS)
    if df.region.isna().any():
        raise ValueError("unknown RegionID")
    for col in ("increase", "band_cost", "price"):
        df[col] = df[col].astype("float64")
    df["dispatched_market"] = df.dispatched_market.astype("category")
    return df


def complete(meta_path, pq_path):
    if not (meta_path.exists() and pq_path.exists()):
        return False
    meta = json.loads(meta_path.read_text())
    return meta.get("parquet_sha256") == sha(pq_path)


def run_month(month):
    meta_path, pq_path = OUT / f"{month}.json", OUT / f"{month}.parquet"
    if complete(meta_path, pq_path):
        print(f"{month}: complete, skipped")
        return json.loads(meta_path.read_text())
    t0 = time.time()
    days = trading_days(month)
    urls = [day_url(d) for d in days]
    sources, rows, missing = [], [], []
    with ThreadPoolExecutor(WORKERS) as pool:
        for day, url, content in zip(days, urls, pool.map(fetch, urls)):
            if content is None:
                missing.append(f"{day:%Y-%m-%d}")
                continue
            sources.append({"day": f"{day:%Y-%m-%d}", "url": url, "bytes": len(content),
                            "sha256": hashlib.sha256(content).hexdigest(),
                            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            rows.extend(parse_day(content))
    df = frame(rows)
    del rows
    lo, hi = month.start_time, (month + 1).start_time
    df = df[(df.interval_end > lo) & (df.interval_end <= hi)]
    df = df.sort_values(["interval_end", "region", "DUID"], kind="stable").reset_index(drop=True)
    expected = pd.date_range(lo + pd.Timedelta(minutes=5), hi, freq="5min")
    covered = df.groupby("region", observed=False).interval_end.nunique()
    OUT.mkdir(parents=True, exist_ok=True)
    reserve(sum(s["bytes"] for s in sources))
    df.to_parquet(pq_path, compression="zstd", index=False)
    meta = {"month": str(month), "sources": sources, "days_missing": missing,
            "rows": len(df), "duids": int(df.DUID.nunique()),
            "intervals_expected": len(expected), "intervals_with_setter": {r: int(n) for r, n in covered.items()},
            "raw_bytes": sum(s["bytes"] for s in sources), "raw_kept": False,
            "parquet_bytes": pq_path.stat().st_size, "parquet_sha256": sha(pq_path),
            "wall_seconds": round(time.time() - t0, 1)}
    write_json(meta_path, meta)
    print(f"{month}: rows={len(df):,} duids={meta['duids']} days={len(sources)} missing_days={len(missing)} "
          f"{meta['parquet_bytes'] / 1e6:.2f} MB {meta['wall_seconds']}s")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m nemic.attribution setters")
    ap.add_argument("--months", help="comma-separated YYYY-MM subset of common.MONTHS")
    args = ap.parse_args(argv)
    months = [pd.Period(m, "M") for m in args.months.split(",")] if args.months else list(MONTHS)
    session()
    for month in months:
        run_month(month)
