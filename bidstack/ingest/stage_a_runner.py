"""Stage A compact _D streaming ingestor (2024_08..2026_06, 23 months, 3.60 GB total).

Streams AEMO MMSDM ZIPs directly over HTTP via stream-unzip + ResumableRangeStream
with live SHA-256 verification and zero ZIPs written to disk.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import requests

from bidstack.config import CONFIG_DIR, DATA_DIR, EXECUTION_DIR, NEM_REGIONS, DIURNAL_BLOCKS, LOCAL_MOUNTS
from bidstack.contracts.local_mounts import load_daily_lgc_series, load_stage_a_offer_inventory
from bidstack.contracts.manifest import DiskGuard, dir_size_bytes, sha256_file, utc_now_iso, write_json_manifest
from bidstack.ingest.compact_d import process_compact_d_month
from bidstack.ingest.dudetail_mlf import LEGACY, check_loss_factor_basis, normalize_dudetailsummary
from bidstack.ingest.http_stream import iter_csv_lines_from_chunks, stream_zip_members_http
from bidstack.ingest.transform import (
    BAND_COLS, PRICE_COLS, KNOT_COLS, evaluate_block_completeness, unpack_uint16_mw, verify_additive_rollups, verify_monotone_and_ceiling,
)

_TRANSFORM_LOCK = Lock()
STAGE_A_DIR = DATA_DIR / "stage_a"

DAY_KEEP_COLS = (
    "DUID",
    "SETTLEMENTDATE",
    "BIDTYPE",
    "DIRECTION",
    "OFFERDATE",
    "VERSIONNO",
    "MINIMUMLOAD",
    *PRICE_COLS,
)
PER_KEEP_COLS = (
    "DUID",
    "SETTLEMENTDATE",
    "BIDTYPE",
    "DIRECTION",
    "OFFERDATE",
    "VERSIONNO",
    "INTERVAL_DATETIME",
    "MAXAVAIL",
    *BAND_COLS,
)
DUD_KEEP_COLS = (
    "DUID",
    "REGIONID",
    "START_DATE",
    "END_DATE",
    "DISPATCHTYPE",
    "STARTTYPE",
    "SCHEDULE_TYPE",
    "TRANSMISSIONLOSSFACTOR",
    "DISTRIBUTIONLOSSFACTOR",
    "SECONDARY_TLF",
    "STATIONID",
)


def _period_batches(chunks, keep, numeric, filter_col, filter_val, source_info=None):
    """BIDPEROFFER_D has no free-text fields. Split only at full record boundaries."""
    buf = bytearray()
    header = None
    prefix = None
    def emit(data):
        nonlocal header, prefix
        while data:
            if not data.startswith(b"D,"):
                line, _, data = data.partition(b"\n")
                if line.startswith(b"I,"):
                    h = next(csv.reader([line.decode("utf-8")]))
                    header = [x.strip().upper() for x in h]
                    prefix = h[1:4]
                    if source_info is not None:
                        source_info.setdefault("table_versions", []).append(prefix)
                    if not set(keep).issubset(header[4:]):
                        raise ValueError(f"Invalid period header {header}")
                continue
            if header is None:
                raise ValueError("D record before I header")
            delim = re.search(rb"\n(?:I|C),", data)
            end = delim.start()+1 if delim else len(data)
            cols = [0, 1, 2, 3] + [header.index(c) for c in keep]
            batch = pl.read_csv(data[:end], has_header=False, columns=sorted(cols), infer_schema=False,
                                encoding="utf8-lossy", n_threads=4)
            batch.columns = ["_type", "_group", "_table", "_version", *[header[i] for i in sorted(cols)[4:]]]
            if not batch.select(pl.all_horizontal([pl.col(c) == v for c, v in zip(batch.columns[:4],
                    ["D", *prefix])]).fill_null(False).all()).item():
                raise ValueError("Period D record does not match I header")
            batch = batch.filter(pl.col(filter_col) == filter_val).select(keep)
            if len(batch):
                yield batch.with_columns(pl.col(list(numeric)).cast(pl.Float64),
                    pl.col("INTERVAL_DATETIME", "OFFERDATE", "SETTLEMENTDATE").str.to_datetime(
                        format="%Y/%m/%d %H:%M:%S", cache=True),
                    pl.col("DUID", "DIRECTION", "BIDTYPE").cast(pl.Categorical))
            data = data[end:]
    for chunk in chunks:
        buf.extend(chunk)
        if len(buf) >= 24 * 1024**2:
            end = buf.rfind(b"\n") + 1
            if end:
                yield from emit(bytes(buf[:end]))
                del buf[:end]
    yield from emit(bytes(buf))


def parse_mmsdm_csv_stream(url, *, keep_cols, filter_col=None, filter_val=None,
                           numeric_cols=(), session=None, as_polars=False, source_info=None):
    """Read MMSDM sections, validating each D prefix against its I record."""
    members, stats = stream_zip_members_http(url, session=session)
    batches = []
    for name, member_size, chunks in members:
        if not name.lower().endswith(".csv"):
            for _ in chunks:
                pass
            continue
        if source_info is not None:
            source_info.setdefault("members", []).append({"name": name, "uncompressed_bytes": member_size})
        if keep_cols == PER_KEEP_COLS and filter_col == "BIDTYPE":
            batches.extend(_period_batches(chunks, keep_cols, numeric_cols, filter_col, filter_val, source_info))
            continue
        # Daily offers have quoted, sometimes multiline rebid explanations.
        # Use one CSV state machine per member, never one per row.
        indices = None
        rows = []
        for row in csv.reader((line + "\n" for line in iter_csv_lines_from_chunks(chunks)), strict=True):
            if not row or row[0] == "C":
                continue
            if row[0] == "I":
                header = {c.strip().upper(): i for i, c in enumerate(row) if i >= 4}
                prefix = row[1:4]
                if source_info is not None:
                    source_info.setdefault("table_versions", []).append(prefix)
                required = set(keep_cols) - {"SECONDARY_TLF", "MINIMUMLOAD", "VERSIONNO", "STARTTYPE", "STATIONID"}
                if not required.issubset(header) or (filter_col and filter_col not in header):
                    raise ValueError(f"MMSDM I header missing fields {required - header.keys()}")
                indices = [header.get(c) for c in keep_cols]
            elif row[0] == "D":
                if indices is None or row[1:4] != prefix:
                    raise ValueError("MMSDM D record does not match I header")
                if filter_col and row[header[filter_col]].strip().upper() != filter_val:
                    continue
                rows.append([row[i].strip() if i is not None else "" for i in indices])
                if len(rows) == 50000:
                    batches.append(pl.DataFrame(rows, schema=list(keep_cols), orient="row"))
                    rows = []
        if rows:
            batches.append(pl.DataFrame(rows, schema=list(keep_cols), orient="row"))
    if not batches:
        raise ValueError(f"No matching MMSDM data in {url}")
    frame = pl.concat(batches)
    if numeric_cols and frame.schema[numeric_cols[0]] == pl.String:
        frame = frame.with_columns(pl.col(list(numeric_cols)).replace("", None).cast(pl.Float64))
    return (frame if as_polars else frame.to_pandas()), stats


def dudetail_url_for_month(listing_url: str, month_ym: str) -> str:
    ym_compact = month_ym.replace("_", "")
    base = listing_url if listing_url.endswith("/") else listing_url + "/"
    return f"{base}PUBLIC_ARCHIVE%23DUDETAILSUMMARY%23FILE01%23{ym_compact}010000.zip"


def stream_stage_a_inputs(*, day_url, per_url, dud_url, session, loss_factor_basis=LEGACY,
                          on_source=None):
    """Stream a month once, with uncoerced DUDETAIL fields for the paired v2 replay."""
    check_loss_factor_basis(loss_factor_basis)

    def read(name, url, **options):
        info = {} if on_source else None
        frame, stats = parse_mmsdm_csv_stream(url, session=session, source_info=info, **options)
        if on_source:
            on_source(name, stats, {**info, "rows": len(frame)})
        return frame, stats

    factors = ("TRANSMISSIONLOSSFACTOR", "DISTRIBUTIONLOSSFACTOR", "SECONDARY_TLF")
    raw, dud_stats = read("dudetailsummary", dud_url, keep_cols=DUD_KEEP_COLS,
                          numeric_cols=factors if loss_factor_basis == LEGACY else ())
    day, day_stats = read("biddayoffer_d", day_url, keep_cols=DAY_KEEP_COLS,
                          filter_col="BIDTYPE", filter_val="ENERGY", numeric_cols=("MINIMUMLOAD", *PRICE_COLS))
    per, per_stats = read("bidperoffer_d", per_url, keep_cols=PER_KEEP_COLS,
                          filter_col="BIDTYPE", filter_val="ENERGY", numeric_cols=("MAXAVAIL", *BAND_COLS),
                          as_polars=True)
    return raw, day, per, (dud_stats, day_stats, per_stats)


def ingest_stage_a_month(
    month_ym: str,
    *,
    day_url: str,
    per_url: str,
    listing_url: str,
    roster_df: pd.DataFrame,
    lgc_df: pd.DataFrame,
    keep_10band_flagship: bool = True,
    force: bool = False,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    """Stream, join, verify, and persist one compact _D month into data/bidstack_v1/stage_a/."""
    meta_path = STAGE_A_DIR / "meta" / f"{month_ym}.json"
    if meta_path.exists() and not force:
        cached = json.loads(meta_path.read_text(encoding="utf-8"))
        if (cached.get("outputs") and bool(_ten_bytes(cached)) == keep_10band_flagship
                and all((STAGE_A_DIR / k).exists() and sha256_file(STAGE_A_DIR / k) == v["sha256"]
                        for k, v in cached["outputs"].items())):
            return cached

    t0 = time.perf_counter()
    guard = DiskGuard()
    # Reserve conservative transient output space (streaming uses 0 disk for ZIPs)
    guard.reserve(pending_bytes=50_000_000, label=f"stage_a_{month_ym}")

    sess = session or requests.Session()
    dud_url = dudetail_url_for_month(listing_url, month_ym)

    dud_raw, day_df, per_df, (dud_stats, day_stats, per_stats) = stream_stage_a_inputs(
        day_url=day_url, per_url=per_url, dud_url=dud_url, session=sess)
    dud_df = normalize_dudetailsummary(dud_raw)

    print(f"{month_ym} received {len(per_df):,} energy rows in {time.perf_counter()-t0:.1f}s", file=sys.stderr, flush=True)
    # Overlap at most two archive reads, serialize the high-memory transforms.
    with _TRANSFORM_LOCK:
        res = process_compact_d_month(day_df, per_df, dud_df, roster_df, lgc_df,
                                      keep_10band_flagship=keep_10band_flagship)
        del per_df

    for sub in ("entity_hourly", "entity_evening_hh", "vre_lgc_hourly", "load_hourly", "flagship_10band", "dudetail", "meta"):
        (STAGE_A_DIR / sub).mkdir(parents=True, exist_ok=True)

    p_hr = STAGE_A_DIR / "entity_hourly" / f"{month_ym}.parquet"
    p_hh = STAGE_A_DIR / "entity_evening_hh" / f"{month_ym}.parquet"
    p_vre = STAGE_A_DIR / "vre_lgc_hourly" / f"{month_ym}.parquet"
    p_ld = STAGE_A_DIR / "load_hourly" / f"{month_ym}.parquet"
    p_dud = STAGE_A_DIR / "dudetail" / f"{month_ym}.parquet"

    res.entity_hourly_gen.to_parquet(p_hr, compression="zstd", compression_level=9, index=False)
    res.entity_evening_hh_gen.to_parquet(p_hh, compression="zstd", compression_level=9, index=False)
    res.vre_lgc_hourly.to_parquet(p_vre, compression="zstd", compression_level=9, index=False)
    res.load_hourly.to_parquet(p_ld, compression="zstd", compression_level=9, index=False)
    dud_df.to_parquet(p_dud, compression="zstd", compression_level=9, index=False)

    sizes_kb: dict[str, float] = {
        "entity_hourly_kb": round(p_hr.stat().st_size / 1e3, 1),
        "entity_evening_hh_kb": round(p_hh.stat().st_size / 1e3, 1),
        "vre_lgc_hourly_kb": round(p_vre.stat().st_size / 1e3, 1),
        "load_hourly_kb": round(p_ld.stat().st_size / 1e3, 1),
        "dudetail_kb": round(p_dud.stat().st_size / 1e3, 1),
    }

    if keep_10band_flagship:
        p_10d = STAGE_A_DIR / "flagship_10band" / f"{month_ym}_daily.parquet"
        p_10c = STAGE_A_DIR / "flagship_10band" / f"{month_ym}_changes.parquet"
        res.flagship_10band_daily.to_parquet(p_10d, compression="zstd", compression_level=9, index=False)
        res.flagship_10band_changes.to_parquet(p_10c, compression="zstd", compression_level=9, index=False)
        sizes_kb["flagship_10band_daily_kb"] = round(p_10d.stat().st_size / 1e3, 1)
        sizes_kb["flagship_10band_changes_kb"] = round(p_10c.stat().st_size / 1e3, 1)

    paths = sorted(STAGE_A_DIR.glob(f"*/{month_ym}*.parquet"))
    if not keep_10band_flagship:
        paths = [p for p in paths if p.parent.name != "flagship_10band"]
    elapsed_s = round(time.perf_counter() - t0, 2)
    meta = {
        "month": month_ym,
        "ingested_utc": utc_now_iso(),
        "elapsed_s": elapsed_s,
        "sources": {
            "dudetailsummary": {"url": dud_url, "bytes": dud_stats.bytes_read, "sha256": dud_stats.sha256, "retries": dud_stats.retries},
            "biddayoffer_d": {"url": day_url, "bytes": day_stats.bytes_read, "sha256": day_stats.sha256, "retries": day_stats.retries},
            "bidperoffer_d": {"url": per_url, "bytes": per_stats.bytes_read, "sha256": per_stats.sha256, "retries": per_stats.retries, "range_resumes": per_stats.range_resumes},
        },
        "parquet_sizes_kb": sizes_kb,
        "total_month_parquet_mb": sum(p.stat().st_size for p in paths) / 1e6,
        "outputs": {p.relative_to(STAGE_A_DIR).as_posix(): {"bytes": p.stat().st_size,
                    "sha256": sha256_file(p)} for p in paths},
        "audit": res.audit,
    }
    write_json_manifest(meta_path, meta)
    return meta


PILOT = ("2024_08", "2026_06")


def _verify_written_month(meta, *, stage_dir=None, regions=NEM_REGIONS):
    """Recheck the on-disk tables, and locate native gaps independently via run lengths."""
    stage_dir = STAGE_A_DIR if stage_dir is None else stage_dir
    month = meta["month"]
    audit = meta["audit"]
    start = pd.Timestamp(month.replace("_", "-") + "-01 04:00")
    n = start.days_in_month * 288 - meta.get("excluded_end_slots", 0)
    observed = meta.get("target_native_intervals", audit["native_intervals"])
    coverage = {"expected_intervals": n, "observed_intervals": observed,
                "missing_intervals": n - observed}
    for name, info in meta["outputs"].items():
        path = stage_dir / name
        if path.stat().st_size != info["bytes"] or sha256_file(path) != info["sha256"]:
            raise ValueError(f"Invalid output digest for {path}")
    for table, time_col, expected, minimum in (
        ("entity_hourly", "hour_start", 12, 11),
        ("entity_evening_hh", "evening_hh_start", 6, 5),
    ):
        df = pd.read_parquet(stage_dir / table / f"{month}.parquet")
        if df.duplicated(["model_entity", time_col]).any() or set(df.region_id) != set(regions):
            raise ValueError(f"Duplicate entity rows or missing regions for {table} {month}")
        if not df.intervals.between(minimum, expected).all() or not df.partial_flag.eq(df.intervals < expected).all():
            raise ValueError(f"Invalid completeness flags in {table} {month}")
        if expected == 6 and not df[time_col].dt.hour.between(15, 20).all():
            raise ValueError("Off-window evening records")
        cols = [*KNOT_COLS, "offered_mw", "maxavail_mw"]
        packed = df[[c + "_u16" for c in cols]]
        if not packed.dtypes.eq("uint16").all():
            raise ValueError(f"Wrong packing type for {table}")
        df[cols] = unpack_uint16_mw(packed).astype(np.float64)
        verify_monotone_and_ceiling(df, tol=0)
        verify_additive_rollups(df, time_col=time_col, tol_mw=0)
        coverage[table] = dict(rows=len(df), partial_rows=int(df.partial_flag.sum()),
                               periods=int(df[time_col].nunique()))
    if _ten_bytes(meta):
        base = stage_dir / "flagship_10band"
        changes = pd.read_parquet(base / f"{month}_changes.parquet")
        daily = pd.read_parquet(base / f"{month}_daily.parquet")
        # A dated loss factor can change at midnight within one 04:00 trading day.
        keys = ["DUID", "SETTLEMENTDATE", "effective_lf"]
        matched = changes[keys].merge(daily[keys], how="left", validate="m:1", indicator=True)
        if not matched["_merge"].eq("both").all():
            raise ValueError(f"Unmatched flagship changes {month}")
        slots = ((changes.interval_start - start) / pd.Timedelta(minutes=5)).to_numpy()
        lengths = changes.interval_count.to_numpy().astype(np.int32)
        if (slots % 1).any() or (slots < 0).any() or (lengths < 1).any() or (slots + lengths > n).any():
            raise ValueError(f"Malformed run boundaries {month}")
        slots = slots.astype(np.int32)
        same = changes.DUID.eq(changes.DUID.shift()).to_numpy()[1:]
        if (same & (slots[1:] < slots[:-1] + lengths[:-1])).any():
            raise ValueError(f"Overlapping change-encoded offers {month}")
        active = np.cumsum(np.bincount(slots, minlength=n+1) -
                           np.bincount(slots+lengths, minlength=n+1))[:-1]
        if int(np.count_nonzero(active)) != observed:
            raise ValueError(f"Flagship coverage does not reproduce native coverage {month}")
        coverage["missing_interval_starts_nem"] = [
            str(start + pd.Timedelta(minutes=5 * int(k))) for k in np.flatnonzero(active == 0)]
        coverage["reconstructed_flagship_rows"] = int(lengths.sum())
    return coverage


def _calendar_coverage(results):
    """Combine native trading-day grids before checking calendar blocks.

    A month starts at 04:00 NEM. Only the outermost calendar overnights
    are necessarily incomplete when the entire spine is available.
    """
    grids = []
    for ym, meta in results.items():
        c = meta["coverage"]
        if "missing_interval_starts_nem" not in c:
            return None
        begin = pd.Timestamp(ym.replace("_", "-") + "-01 04:00")
        idx = pd.date_range(begin, periods=c["expected_intervals"], freq="5min")
        grids.append(pd.Series(~idx.isin(pd.to_datetime(c["missing_interval_starts_nem"])), index=idx))
    observed = pd.concat(grids, verify_integrity=True).sort_index()
    summary = {}
    for name, first, last, intervals in DIURNAL_BLOCKS:
        part = observed[(observed.index.hour >= first) & (observed.index.hour < last)]
        counts = part.groupby(part.index.normalize()).sum()
        flags = evaluate_block_completeness(counts, intervals)
        summary[name] = dict(expected_intervals=intervals, valid=int(flags.valid.sum()),
                             partial_dates=counts[flags.partial_flag].index.strftime("%Y-%m-%d").tolist(),
                             excluded_dates=counts[~flags.valid].index.strftime("%Y-%m-%d").tolist())
    return summary


def _errors(meta):
    a = meta["audit"]
    j = a["join"]
    errors = []
    if j["quarantined_multi_ladder_keys"] or j["unmatched_rows"] or not j["input_per_rows"]:
        errors.append("non-unique or unmatched join")
    if set(a["regions"]) != set(NEM_REGIONS):
        errors.append("incomplete regions")
    for key in ("unregistered_gen_duids", "missing_lf_duids"):
        if a[key]:
            errors.append(f"{key}={a[key]}")
    for key in ("rollup_uint16_roundtrip", "rollup_evening_uint16"):
        if a[key]["max_rollup_diff_mw"] != 0:
            errors.append(key)
    if meta["total_month_parquet_mb"] >= 5:
        errors.append("monthly size")
    start = pd.Timestamp(meta["month"].replace("_", "-") + "-01 04:00")
    end = start + pd.offsets.MonthBegin()
    if (pd.Timestamp(a["first_interval_start"]) != start or
            pd.Timestamp(a["last_interval_start"]) != end - pd.Timedelta(minutes=5) or
            (meta["month"] in PILOT and a["native_intervals"] != (end - start).days * 288)):
        errors.append("incomplete trading-month grid")
    if set(meta["sources"]) != {"dudetailsummary", "biddayoffer_d", "bidperoffer_d"}:
        errors.append("missing archive source")
    for name, source in meta["sources"].items():
        if not source["bytes"] or len(source["sha256"]) != 64:
            errors.append(f"missing provenance for {name}")
    return errors


def _ten_bytes(meta):
    return sum(v["bytes"] for k, v in meta["outputs"].items() if k.startswith("flagship_10band/"))


def _pilot(results):
    if not set(PILOT).issubset(results):
        return None
    projected = sum(_ten_bytes(results[m]) for m in PILOT) * 23 / 2 / 1e6
    errors = {m: _errors(results[m]) for m in PILOT if _errors(results[m])}
    return {"errors": errors, "passed": not errors, "projected_10band_mb": projected,
            "keep_10band": 0 < projected < 35}


def run_stage_a_ingest(
    *,
    months: list[str] | None = None,
    keep_10band_flagship: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Run Stage A compact _D streaming ingestion for specified months (or all 23 Stage A months)."""
    inv = load_stage_a_offer_inventory()
    roster_df = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    lgc_df = load_daily_lgc_series()

    target_months = sorted(set(months or inv["month"].tolist()))
    results: dict[str, Any] = {}

    def process(ym):
        sub = inv[inv["month"] == ym]
        day_rows = sub[sub["archive"].str.contains("BIDDAYOFFER_D", case=False)]
        per_rows = sub[sub["archive"].str.contains("BIDPEROFFER_D", case=False)]
        if len(day_rows) != 1 or len(per_rows) != 1:
            raise ValueError(f"Expected 1 BIDDAYOFFER_D and 1 BIDPEROFFER_D for {ym}, got {len(day_rows)}/{len(per_rows)}")
        result = ingest_stage_a_month(
            ym,
            day_url=str(day_rows.iloc[0]["archive_url"]),
            per_url=str(per_rows.iloc[0]["archive_url"]),
            listing_url=str(day_rows.iloc[0]["listing"]),
            roster_df=roster_df,
            lgc_df=lgc_df,
            keep_10band_flagship=keep_10band_flagship,
            force=force,
            session=requests.Session(),
        )

        for table, row in (("biddayoffer_d", day_rows), ("bidperoffer_d", per_rows)):
            if result["sources"][table]["bytes"] != int(row.iloc[0]["bytes"]):
                raise ValueError(f"{ym} {table} archive length differs from inventory")
        result["coverage"] = _verify_written_month(result)
        print(ym, _errors(result) or "verified", file=sys.stderr, flush=True)
        return result

    remaining = [m for m in target_months if m not in PILOT]
    for ym in PILOT:
        if ym in target_months or remaining:
            results[ym] = process(ym)
    if remaining:
        pilot = _pilot(results)
        if not pilot["passed"]:
            raise ValueError(f"Pilot gate failed: {pilot['errors']}")
        keep_10band_flagship = keep_10band_flagship and pilot["keep_10band"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for ym, meta in zip(remaining, pool.map(process, remaining)):
                results[ym] = meta
    target_months = sorted(results)
    total_mb = round(sum(r["total_month_parquet_mb"] for r in results.values()), 3)
    summary = {
        "pilot": _pilot(results),
        "reference_sha256": {p.name: sha256_file(p) for p in (
            CONFIG_DIR / "station_roster.csv", CONFIG_DIR / "v2_4_locked.json",
            LOCAL_MOUNTS.lgc_quarterly_csv, LOCAL_MOUNTS.offer_inventory_csv,
        )},
        "archive_count": sum(len(m["sources"]) for m in results.values()),
        "offer_archive_bytes": sum(r["sources"][k]["bytes"] for r in results.values()
                                   for k in ("biddayoffer_d", "bidperoffer_d")),
        "du_detail_bytes": sum(r["sources"]["dudetailsummary"]["bytes"] for r in results.values()),
        "incomplete_trading_months": {m: v["coverage"]["missing_intervals"] for m, v in results.items()
                                      if v["coverage"]["missing_intervals"]},
        "native_gaps": sum(r["coverage"]["missing_intervals"] for r in results.values()),
        "max_raw_rollup_diff_mw": max(v["audit"][k]["max_rollup_diff_mw"] for v in results.values()
                                      for k in ("rollup_hourly", "rollup_evening_hh")),
        "off_roster_activity": {
            "registered_load_only": sorted(set().union(*(set(v["audit"]["load_only_duids"]) for v in results.values()))),
            "demand_response": sorted(set().union(*(set(v["audit"]["demand_response_duids"]) for v in results.values()))),
            "regional_dummy": sorted(set().union(*(set(v["audit"]["dummy_generator_duids"]) for v in results.values()))),
        },
        "coverage": {m: v["coverage"] for m, v in results.items()},
        "unregistered_generators": {m: v["audit"]["unregistered_gen_duids"] for m, v in results.items()
                                   if v["audit"]["unregistered_gen_duids"]},
        "bdu_transitions": {m: v["audit"]["bdu_transitions"] for m, v in results.items()
                            if v["audit"].get("bdu_transitions")},
        "regions": sorted(set.intersection(*(set(v["audit"]["regions"]) for v in results.values()))),
        "calendar_block_coverage": _calendar_coverage(results),
        "source_gaps_policy": "Record native gaps. Keep only hours with 11/12 and evening half-hours with 5/6. Recombine trading-month edges before applying 95% block completeness.",
        "matched_rows": sum(v["audit"]["join"]["matched_rows"] for v in results.values()),
        "max_packed_rollup_diff_mw": max(v["audit"][k]["max_rollup_diff_mw"] for v in results.values()
                                         for k in ("rollup_uint16_roundtrip", "rollup_evening_uint16")),
        "zip_files_on_disk": len(list(STAGE_A_DIR.rglob("*.zip"))),
        "month_manifest_sha256": {m: sha256_file(STAGE_A_DIR / "meta" / f"{m}.json") for m in results},
        "errors": {m: _errors(v) for m, v in results.items() if _errors(v)},
        "stage_a_disk_bytes": dir_size_bytes(STAGE_A_DIR),
        "archive_bytes": sum(x["bytes"] for r in results.values() for x in r["sources"].values()),
        "flagship_10band_bytes": sum(_ten_bytes(v) for v in results.values()),
        "months_processed": target_months,
        "month_count": len(target_months),
        "total_parquet_mb": total_mb,
        "disk_used_mb": round(DiskGuard().current_bytes() / 1e6, 3),
        "per_month_mb": {k: v["total_month_parquet_mb"] for k, v in results.items()},
        "per_month_match_pct": {k: v["audit"]["join"]["match_rate_pct"] for k, v in results.items()},
    }
    write_json_manifest(EXECUTION_DIR / "stage_a_ingest_summary.json", summary)
    if summary["errors"]:
        raise ValueError(f"Stage A validation failed: {summary['errors']}")
    return summary
