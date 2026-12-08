"""Stage dispatch: MMSDM DISPATCHLOAD -> DUID x hour availability and cleared MW."""
import argparse
import hashlib
import json
import re
import time
import zipfile
from datetime import datetime, timezone

import pandas as pd

from nemic.attribution.common import DATA, MONTHS, reserve, write_json
from nemic.common import session

OUT = DATA / "dispatch"
SCRATCH = DATA / "scratch"
COLS = ["SETTLEMENTDATE", "RUNNO", "DUID", "INTERVENTION", "AVAILABILITY", "TOTALCLEARED"]
CHUNK = 2_000_000


def base_url(month):
    y, m = month.year, f"{month.month:02d}"
    return f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{y}/MMSDM_{y}_{m}/MMSDM_Historical_Data_SQLLoader/DATA/"


def archive_urls(month, s):
    base = base_url(month)
    listing = s.get(base, timeout=60)
    listing.raise_for_status()
    stamp = f"{month.year}{month.month:02d}010000"
    names = sorted({n for n in re.findall(r'href="[^"]*?/([^/"]+\.zip)"', listing.text, re.I)
                    if re.fullmatch(rf"PUBLIC_(DVD_DISPATCHLOAD_|ARCHIVE(#|%23)DISPATCHLOAD(#|%23)FILE\d+(#|%23)){stamp}\.zip",
                                    n, re.I)})
    if not names:
        raise RuntimeError(f"No DISPATCHLOAD archive listed at {base}")
    return [base + n.replace("#", "%23") for n in names]


def download(url, s):
    with s.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        size = int(r.headers.get("Content-Length", 0))
        reserve(size or 1_500_000_000)
        SCRATCH.mkdir(parents=True, exist_ok=True)
        path = SCRATCH / url.rsplit("/", 1)[-1].replace("%23", "_")
        h, n = hashlib.sha256(), 0
        with open(path, "wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block); h.update(block); n += len(block)
    return path, n, h.hexdigest()


def read_rows(path):
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.upper().endswith(".CSV"))
        with z.open(member) as f:
            reader = pd.read_csv(f, skiprows=1, usecols=lambda c: c in COLS or c == "I", dtype=str,
                                 chunksize=CHUNK, low_memory=False)
            for chunk in reader:
                chunk = chunk[(chunk["I"] == "D") & (chunk.INTERVENTION.astype(float) == 0)]
                yield pd.DataFrame({
                    "SETTLEMENTDATE": pd.to_datetime(chunk.SETTLEMENTDATE, format="%Y/%m/%d %H:%M:%S"),
                    "RUNNO": chunk.RUNNO.astype("int16"), "DUID": chunk.DUID,
                    "AVAILABILITY": chunk.AVAILABILITY.astype("float32"),
                    "TOTALCLEARED": chunk.TOTALCLEARED.astype("float32")})


def aggregate(frames):
    df = pd.concat(frames, ignore_index=True)
    rows_in = len(df)
    df = df.sort_values("RUNNO").drop_duplicates(["SETTLEMENTDATE", "DUID"], keep="last")
    df["hour_start"] = (df.SETTLEMENTDATE - pd.Timedelta(minutes=5)).dt.floor("h")
    out = (df.groupby(["DUID", "hour_start"], observed=True)
             .agg(availability_mw=("AVAILABILITY", "mean"), cleared_mw=("TOTALCLEARED", "mean"),
                  intervals=("TOTALCLEARED", "size"))
             .reset_index())
    out["intervals"] = out.intervals.astype("int8")
    out["DUID"] = out.DUID.astype("category")
    return out, rows_in


def run_month(month, s):
    meta_path, pq_path = OUT / f"{month}.json", OUT / f"{month}.parquet"
    if meta_path.exists() and pq_path.exists():
        meta = json.loads(meta_path.read_text())
        if meta.get("raw_deleted") and meta.get("rows_out"):
            print(f"{month}: complete, skipped"); return meta
    t0 = time.time()
    sources, frames = [], []
    for url in archive_urls(month, s):
        path, n, digest = download(url, s)
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        frames.extend(read_rows(path))
        path.unlink()
        sources.append({"url": url, "bytes": n, "sha256": digest, "retrieved_at": retrieved})
    out, rows_in = aggregate(frames)
    del frames
    hours = pd.date_range(month.start_time, month.end_time.floor("h"), freq="h")
    present = pd.DatetimeIndex(out.hour_start.unique())
    missing = [str(h) for h in hours.difference(present)]
    over = int((out.intervals > 12).sum())
    if over:
        raise RuntimeError(f"{month}: {over} DUID-hours have more than 12 intervals")
    outside = int((~out.hour_start.isin(hours)).sum())
    out = out[out.hour_start.isin(hours)]
    OUT.mkdir(parents=True, exist_ok=True)
    reserve(len(out) * 8)
    out.to_parquet(pq_path, compression="zstd", index=False)
    meta = {"month": str(month), "sources": sources,
            "url": sources[0]["url"], "bytes": sum(x["bytes"] for x in sources), "sha256": sources[0]["sha256"],
            "rows_in": rows_in, "rows_out": len(out), "duids": int(out.DUID.nunique()),
            "retrieved_at": sources[0]["retrieved_at"], "raw_deleted": True,
            "hours_expected": len(hours), "hours_missing": missing, "rows_outside_month_dropped": outside,
            "partial_hours": int((out.intervals < 12).sum()), "parquet_bytes": pq_path.stat().st_size,
            "wall_seconds": round(time.time() - t0, 1)}
    write_json(meta_path, meta)
    print(f"{month}: rows_in={rows_in:,} rows_out={len(out):,} missing_hours={len(missing)} "
          f"{meta['parquet_bytes']/1e6:.1f} MB {meta['wall_seconds']}s")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m nemic.attribution dispatch")
    ap.add_argument("--months", help="comma-separated YYYY-MM subset of common.MONTHS")
    args = ap.parse_args(argv)
    months = [pd.Period(m, "M") for m in args.months.split(",")] if args.months else list(MONTHS)
    s = session()
    for month in months:
        run_month(month, s)
