"""Isolated Stage 0B reconstruction of observed compact _D targets.

Run python -m bidstack.ingest.stage_a_v25_rebuild from the repo root.
Each training month streams once. Resume requires matching source, parser,
roster and output digests. Q3 has its own hashed, regional evaluation inputs.
No v1 writer, forecasting routine or promotion entrypoint is called.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import io
import json
import os
import shutil
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import requests

from bidstack.config import (
    CONFIG_DIR, DATA_DIR, EXECUTION_DIR, HARD_DISK_CAP_BYTES, LOCAL_MOUNTS,
    NEM_REGIONS, REPO_ROOT, RRN_PRICE_KNOTS, SAFETY_RESERVE_BYTES,
)
from bidstack.contracts.local_mounts import load_daily_lgc_series
from bidstack.contracts.manifest import sha256_file, utc_now_iso
from bidstack.ingest.compact_d import MW, process_compact_d_month
from bidstack.ingest.dudetail_mlf import CORRECTED, LEGACY, normalize_dudetailsummary
from bidstack.ingest.stage_a_runner import _verify_written_month, stream_stage_a_inputs
from bidstack.ingest.transform import KNOT_COLS

DATA = DATA_DIR.parent / "bidstack_v25_lean"
EXEC = EXECUTION_DIR.parent / "bidstack_v25_lean"
FROZEN = DATA_DIR / "stage_a"
STAGE = DATA / "stage_a"
EVAL = DATA / "q3_2026_eval"
START, END, EVAL_END = map(pd.Timestamp, ("2024-08-01", "2026-07-01", "2026-10-01"))
MONTHS = tuple(pd.date_range(START, END, freq="MS", inclusive="left").strftime("%Y_%m"))
Q3 = ("2026_07", "2026_08", "2026_09")
Q3_REGIONS = ("NSW1", "QLD1")
BASELINE = EXEC / "stage_0b_frozen_before.json"
SUMMARY = EXECUTION_DIR / "stage_a_ingest_summary.json"
SANDBOX = EXECUTION_DIR / "phase0_sandbox_manifest.json"
LOCKED = CONFIG_DIR / "v2_4_locked.json"
ROSTER = CONFIG_DIR / "station_roster.csv"
FROZEN_ROOTS = (DATA_DIR, EXECUTION_DIR, REPO_ROOT / "reports/bidstack_v1", LOCKED)
TABLES = {
    "entity_hourly": "entity_hourly_gen",
    "entity_evening_hh": "entity_evening_hh_gen",
    "vre_lgc_hourly": "vre_lgc_hourly",
    "load_hourly": "load_hourly",
    "flagship_10band_daily": "flagship_10band_daily",
    "flagship_10band_changes": "flagship_10band_changes",
}
KEYS = {
    "entity_hourly": ["hour_start", "region_id", "model_entity"],
    "entity_evening_hh": ["evening_hh_start", "region_id", "model_entity"],
    "vre_lgc_hourly": ["hour_start", "region_id", "model_entity"],
    "load_hourly": ["hour_start", "region_id"],
    "flagship_10band_daily": ["DUID", "SETTLEMENTDATE", "effective_lf"],
    "flagship_10band_changes": ["DUID", "interval_start"],
    "blocks": ["calendar_date", "region_id", "model_entity", "block_id"],
}
RAW_TABLES = ("dudetailsummary", "biddayoffer_d", "bidperoffer_d")


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _info(path):
    return {"bytes": path.stat().st_size, "sha256": sha256_file(path)}


def _inventory():
    return {
        p.relative_to(REPO_ROOT).as_posix(): {**_info(p), "mtime_ns": p.stat().st_mtime_ns}
        for root in FROZEN_ROOTS
        for p in (sorted(root.rglob("*")) if root.is_dir() else [root]) if p.is_file()
    }


def _safe(path):
    """No redirects or hard-linked write destinations, even under an allowed root."""
    path = Path(path).absolute()
    if (not any(path.is_relative_to(root) for root in (DATA, EXEC))
            or path.resolve() != path or (path.is_file() and path.stat().st_nlink != 1)):
        raise ValueError(f"Unsafe Stage 0B destination {path}")
    return path


def _size(root):
    if not root.exists():
        return 0
    total = 0
    with os.scandir(root) as entries:
        for e in entries:
            if e.is_symlink() or getattr(e.stat(), "st_file_attributes", 0) & 0x400:
                raise ValueError(f"Unexpected redirected storage {e.path}")
            total += _size(Path(e.path)) if e.is_dir() else e.stat().st_size
    return total


def _reserve(pending):
    # Include atomic replacement overlap, control files and the locked reserve.
    used = sum(_size(root) for root in (DATA_DIR, DATA, EXECUTION_DIR, EXEC))
    if (pending < 0 or used + pending + SAFETY_RESERVE_BYTES >= HARD_DISK_CAP_BYTES
            or shutil.disk_usage(REPO_ROOT).free <= pending + SAFETY_RESERVE_BYTES):
        raise RuntimeError(f"Stage 0B storage limit: {used} resting + {pending} pending")
    return used


def _write(path, payload):
    path = _safe(path)
    temp = _safe(path.with_name(path.name + ".partial"))
    _reserve(len(payload))
    path.parent.mkdir(exist_ok=True, parents=True)
    with temp.open("wb") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def _json(path, data):
    _write(path, (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def _parquet(path, frame):
    buffer = io.BytesIO()
    frame.to_parquet(buffer, compression="zstd", compression_level=9, index=False)
    _write(path, buffer.getbuffer())
    return {**_info(path), "rows": len(frame)}


@contextmanager
def _writer():
    lock = _safe(EXEC / "stage_0b.lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _bounded_process():
    """Single-process CLI. Bound committed bytes and the Windows working set."""
    limit = 4_500_000_000
    if os.name == "nt":
        import ctypes
        import win32api
        import win32job as job
        handle = job.CreateJobObject(None, f"bidstack-0b-{os.getpid()}")
        kind = job.JobObjectExtendedLimitInformation
        info = job.QueryInformationJobObject(handle, kind)
        info["BasicLimitInformation"].update(
            LimitFlags=job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS | job.JOB_OBJECT_LIMIT_JOB_MEMORY,
            ActiveProcessLimit=1,
        )
        info["JobMemoryLimit"] = limit
        job.SetInformationJobObject(handle, kind, info)
        job.AssignProcessToJobObject(handle, win32api.GetCurrentProcess())
        kernel = ctypes.windll.kernel32
        process = ctypes.c_void_p(-1)
        if not kernel.SetProcessWorkingSetSizeEx(
                process, ctypes.c_size_t(512 * 1024), ctypes.c_size_t(limit), 4):
            raise ctypes.WinError()
        low, high, flags = ctypes.c_size_t(), ctypes.c_size_t(), ctypes.c_ulong()
        if (not kernel.GetProcessWorkingSetSizeEx(
                process, ctypes.byref(low), ctypes.byref(high), ctypes.byref(flags))
                or not flags.value & 4 or not 0 < high.value <= limit):
            raise RuntimeError("Cannot bound Windows working set")

        def telemetry():
            import psutil
            info = job.QueryInformationJobObject(handle, kind)
            rss = psutil.Process().memory_info().peak_wset
            committed = info["PeakJobMemoryUsed"]
            if not 0 < min(rss, committed) <= max(rss, committed) < HARD_DISK_CAP_BYTES:
                raise RuntimeError("Invalid Stage 0B memory telemetry")
            return dict(peak_rss_bytes=rss, peak_committed_bytes=committed,
                        rss_limit_bytes=high.value, job_commit_limit_bytes=info["JobMemoryLimit"])
    else:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

        def telemetry():
            import psutil
            return dict(peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                        address_space_limit_bytes=limit, vms_bytes=psutil.Process().memory_info().vms)
    return telemetry


def _check_frozen():
    current = _inventory()
    if not BASELINE.exists():
        _json(BASELINE, dict(captured_utc=utc_now_iso(), files=current))
    old = _read(BASELINE)["files"]
    differences = [p for p in sorted(current.keys() | old.keys()) if current.get(p) != old.get(p)]
    if differences:
        raise ValueError(f"Frozen v1 files changed: {differences}")
    freeze = _read(EXECUTION_DIR / "stage_a_freeze.json")
    if len(freeze["folds"]) != 16 or len(freeze["inputs"]) != 3:
        raise ValueError("Incomplete frozen baseline")
    for name, digest in freeze["folds"].items():
        if sha256_file(EXECUTION_DIR / "folds" / name) != digest:
            raise ValueError(f"Frozen fold changed: {name}")
    for name, digest in freeze["inputs"].items():
        root = DATA_DIR if name.endswith("parquet") else EXECUTION_DIR
        if sha256_file(root / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    summary = _read(SUMMARY)
    if tuple(summary["months_processed"]) != MONTHS or summary["errors"]:
        raise ValueError("Incomplete frozen Stage A")
    for month in MONTHS:
        meta = FROZEN / "meta" / f"{month}.json"
        if sha256_file(meta) != summary["month_manifest_sha256"][month]:
            raise ValueError(f"Frozen month changed: {month}")
        for path, ref in _read(meta)["outputs"].items():
            if _info(FROZEN / path) != ref:
                raise ValueError(f"Frozen output changed: {path}")
    references = {p.name: sha256_file(p) for p in (
        LOCKED, ROSTER, LOCAL_MOUNTS.lgc_quarterly_csv, LOCAL_MOUNTS.offer_inventory_csv)}
    normalized = hashlib.sha256(LOCKED.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if {**references, LOCKED.name: normalized} != summary["reference_sha256"]:
        raise ValueError("Unexplained Stage A reference drift")
    return dict(file_count=len(old), unchanged=True, inventory_sha256=sha256_file(BASELINE),
                freeze_sha256=freeze["sha256"], reference_sha256=references,
                locked_config_lf_sha256=normalized, folds_verified=16, inputs_verified=3)


def _rel(table, month):
    if table.startswith("flagship_10band_"):
        return f"flagship_10band/{month}_{table.removeprefix('flagship_10band_')}.parquet"
    return f"{table}/{month}.parquet"


def _frozen_path(table, month):
    if month in MONTHS:
        return FROZEN / _rel(table, month)
    if month in Q3:
        return DATA_DIR / "phase0_sandbox_audit" / f"{table}_{month.replace('_', '')}.parquet"
    raise ValueError(f"Invalid calendar month {month}")


def _sorted(frame, keys):
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"Missing or duplicate target key: {keys}")
    return frame.sort_values(keys).reset_index(drop=True)


def _same(left, right, keys):
    pd.testing.assert_frame_equal(_sorted(left, keys), _sorted(right, keys), check_exact=True)


def clip_calendar(frame, time_col, *, evaluation=False):
    """Keep fixed-NEM interval starts in the delivery calendar, never a trading-day spill."""
    t = pd.to_datetime(frame[time_col])
    if t.isna().any() or t.dt.tz is not None:
        raise ValueError("Expected non-null, naive fixed NEM interval starts")
    start, end = (END, EVAL_END) if evaluation else (START, END)
    if (t < start).any():
        raise ValueError("Target precedes its calendar")
    return frame.loc[t < end].copy()


def _clip_runs(changes, cutoff):
    changes = changes[changes.interval_start < cutoff].copy()
    remaining = (cutoff - changes.interval_start) // pd.Timedelta("5min")
    changes["interval_count"] = np.minimum(remaining, changes.interval_count).astype(np.uint16)
    if not changes.interval_count.between(1, 288).all():
        raise ValueError("Invalid clipped native run")
    return changes


def _calendar_tables(result, dud, month):
    evaluation = month in Q3
    cutoff = EVAL_END if evaluation else END
    tables = {table: getattr(result, field) for table, field in TABLES.items()}
    tables.update(dudetail=dud[dud.start_ts < cutoff].copy(), bdu_ladders=result.bdu_ladders,
                  bdu_changes=result.bdu_changes,
                  unit_daily_activity=clip_calendar(result.unit_daily_activity, "calendar_date", evaluation=evaluation))
    if month in (MONTHS[-1], Q3[-1]):
        for name in ("entity_hourly", "load_hourly", "vre_lgc_hourly"):
            tables[name] = clip_calendar(tables[name], "hour_start", evaluation=evaluation)
        changes = _clip_runs(tables["flagship_10band_changes"], cutoff)
        tables["flagship_10band_changes"] = changes
        keys = KEYS["flagship_10band_daily"]
        tables["flagship_10band_daily"] = tables["flagship_10band_daily"].merge(
            changes[keys].drop_duplicates(), on=keys, how="inner", validate="1:1")
        changes = _clip_runs(tables["bdu_changes"], cutoff)
        tables["bdu_changes"] = changes
        counts = changes.groupby("ladder_id").interval_count.sum()
        ladders = tables["bdu_ladders"]
        ladders = ladders[ladders.ladder_id.isin(counts.index)].copy()
        ladders["native_rows"] = ladders.ladder_id.map(counts)
        tables["bdu_ladders"] = ladders
    return tables


def _references(month):
    if month in MONTHS:
        return _read(FROZEN / "meta" / f"{month}.json")
    if month not in Q3:
        raise ValueError(f"Month outside approved reconstruction: {month}")
    ym = month.replace("_", "")
    audit = _read(SANDBOX)["sandbox_months"][ym]
    sources = {}
    for key in RAW_TABLES:
        path = LOCAL_MOUNTS.q3_2026_sandbox_dir / f"{key.upper()}_{ym}.parquet"
        source = _read(path.with_suffix(".json"))
        info = _info(path)
        if (source["partial"] or source["output_sha256"] != info["sha256"]
                or audit["source_sha256"][path.name] != info["sha256"]
                or pq.ParquetFile(path).metadata.num_rows != source["rows"]):
            raise ValueError(f"Q3 extract hash or coverage mismatch: {path}")
        sources[key] = dict(**info, path=path.relative_to(REPO_ROOT).as_posix(),
                            rows=source["rows"], archived_zip=source,
                            receipt_sha256=sha256_file(path.with_suffix(".json")))
    for table in TABLES:
        path = _frozen_path(table, month)
        if sha256_file(path) != audit["output_sha256"][path.name]:
            raise ValueError(f"Q3 comparator hash mismatch: {path}")
    return dict(sources=sources, audit=audit)


def _inputs(month, ref):
    expected = ref["sources"]
    if month in Q3:
        from bidstack.__main__ import _read_local_per
        files = [REPO_ROOT / expected[k]["path"] for k in RAW_TABLES]
        return pd.read_parquet(files[0]), pd.read_parquet(files[1]), _read_local_per(files[2]), expected

    sources = {}
    def verify(name, stats, info):
        actual = dict(**info, url=stats.url, bytes=stats.bytes_read, sha256=stats.sha256,
                      retries=stats.retries, range_resumes=stats.range_resumes, etag=stats.etag,
                      last_modified=stats.last_modified, received_utc=utc_now_iso())
        sources[name] = actual
        _json(EXEC / "source_checks" / f"{month}.json", sources)
        if (any(actual[k] != expected[name][k] for k in ("bytes", "sha256", "url"))
                or not info.get("table_versions") or not info["rows"]):
            raise ValueError(f"NEMWEB archive digest or table mismatch: {month} {name}")
        print(month, name, actual["bytes"], "bytes verified", flush=True)

    with requests.Session() as session:
        raw, day, per, _ = stream_stage_a_inputs(
            day_url=expected["biddayoffer_d"]["url"], per_url=expected["bidperoffer_d"]["url"],
            dud_url=expected["dudetailsummary"]["url"], session=session, on_source=verify,
            loss_factor_basis=CORRECTED)
    return raw, day, per, sources


def _validate_replay(month, result, ref, dud):
    """Reproduce frozen tables on the entire uncut trading-month grid first."""
    keys = dict(result.audit["join"])
    digest = keys.pop("native_key_sha256")
    if keys != ref["audit"]["join"] or keys["unmatched_rows"] or keys["quarantined_multi_ladder_keys"]:
        raise ValueError(f"Legacy four-key join drift for {month}")
    if month in MONTHS:
        _same(dud, pd.read_parquet(_frozen_path("dudetail", month)), ["DUID", "start_ts"])
    checked = {}
    for table, attr in TABLES.items():
        target = pd.read_parquet(_frozen_path(table, month))
        try:
            _same(getattr(result, attr), target, KEYS[table])
        except AssertionError as exc:
            raise ValueError(f"Legacy replay drift for {month} {table}: {str(exc)[:600]}") from exc
        checked[table] = len(target)
    return dict(native_key_sha256=digest, exact=True, rows=checked, matched_rows=keys["matched_rows"])


def _validate_corrected(month, result, ref, replay):
    audit = result.audit
    regions = Q3_REGIONS if month in Q3 else NEM_REGIONS
    join = dict(audit["join"])
    digest = join.pop("native_key_sha256")
    if (digest != replay["native_key_sha256"] or join != ref["audit"]["join"]
            or audit["missing_lf_rows"] or audit["unregistered_gen_rows"]
            or audit["native_intervals"] != ref["audit"]["native_intervals"]
            or set(audit["regions"]) != set(regions)
            or audit["bdu"]["unmatched_side_rows"]
            or any(audit[k]["max_rollup_diff_mw"] > 1e-7 for k in ("rollup_hourly", "rollup_evening_hh"))
            or any(audit[k]["max_rollup_diff_mw"] != 0 for k in (
                "rollup_uint16_roundtrip", "rollup_evening_uint16"))):
        raise ValueError(f"Invalid corrected labels {month}: {audit}")
    for table, attr in TABLES.items():
        old = pd.read_parquet(_frozen_path(table, month))
        new = getattr(result, attr)
        keys = KEYS[table]
        if table.startswith("entity"):
            fixed = [c for c in old if not c.startswith("q_") and c != "tail_gt_300_mw_u16"]
            _same(old[fixed], new[fixed], keys)
            _same(old[old.fuel != "battery"], new[new.fuel != "battery"], keys)
        elif table == "load_hourly":
            fixed = [c for c in old if c not in KNOT_COLS]
            _same(old[fixed], new[fixed], keys)
            values = new[list(KNOT_COLS)].to_numpy(float)
            if (not np.isfinite(values).all() or (np.diff(values, axis=1) > 1e-8).any()
                    or (values[:, 0] > new.offered_mw + 1e-8).any() or (values < 0).any()):
                raise ValueError(f"Invalid consumption curve: {month}")
        else:
            _same(old, new, keys)


def _parser_inputs():
    """Key only the month transform here. Downstream analytics have their own digest."""
    parent = Path(__file__).resolve().parent
    files = [parent / (name + ".py") for name in (
        "http_stream", "stage_a_runner", "compact_d", "dudetail_mlf", "transform")]
    files += [parent.parent / "config.py", parent.parent / "contracts/local_mounts.py",
              parent.parent / "__main__.py", ROSTER, LOCAL_MOUNTS.lgc_quarterly_csv]
    result = {p.relative_to(REPO_ROOT).as_posix(): sha256_file(p) for p in files}
    source = Path(__file__).read_text(encoding="utf-8").split("\n# End of monthly reconstruction")[0]
    result["monthly_reconstruction"] = hashlib.sha256(source.encode()).hexdigest()
    return result


def _month_coverage(meta, root):
    regions = Q3_REGIONS if meta["month"] in Q3 else NEM_REGIONS
    coverage = _verify_written_month(meta, stage_dir=root, regions=regions)
    gaps = [] if root == EVAL else _read(SUMMARY)["coverage"][meta["month"]]["missing_interval_starts_nem"]
    if coverage["missing_interval_starts_nem"] != gaps:
        raise ValueError(f"Native gap drift: {meta['month']}")
    for path, info in meta["outputs"].items():
        if pq.ParquetFile(root / path).metadata.num_rows != info["rows"]:
            raise ValueError(f"Row count drift: {path}")
    return coverage


def rebuild_month(month, telemetry, *, verify_only=False):
    ref = _references(month)
    root = EVAL if month in Q3 else STAGE
    meta_path = root / "meta" / f"{month}.json"
    dependencies = _parser_inputs()
    parser = {basis: _hash([basis, dependencies]) for basis in (LEGACY, CORRECTED)}
    identity = _hash([month, ref, parser, "evaluation_only" if root == EVAL else "stage_a"])
    if meta_path.exists():
        meta = _read(meta_path)
        if meta["identity"] != identity or meta["loss_factor_basis"] != CORRECTED:
            raise ValueError(f"Stale month dependency {month}, rebuild required")
        if _month_coverage(meta, root) != meta["coverage"]:
            raise ValueError(f"Stored month coverage differs: {month}")
        print(month, "verified checkpoint", flush=True)
        return meta
    if verify_only:
        raise FileNotFoundError(meta_path)
    t0 = time.perf_counter()
    _reserve(50_000_000)
    raw, day, per, sources = _inputs(month, ref)
    roster, lgc = pd.read_csv(ROSTER), load_daily_lgc_series()
    options = dict(native_batch_days=3, audit_native_keys=True)
    legacy = normalize_dudetailsummary(raw)
    old = process_compact_d_month(day, per, legacy, roster, lgc, **options)
    replay = _validate_replay(month, old, ref, legacy)
    del old, legacy
    gc.collect()
    print(month, "all legacy tables reproduced", flush=True)
    dud = normalize_dudetailsummary(raw, loss_factor_basis=CORRECTED)
    result = process_compact_d_month(day, per, dud, roster, lgc, loss_factor_basis=CORRECTED, **options)
    _json(EXEC / "source_checks" / f"{month}.json", dict(
        sources=sources, legacy_replay=replay, audit=result.audit, resource_telemetry=telemetry()))
    _validate_corrected(month, result, ref, replay)
    tables = _calendar_tables(result, dud, month)
    excluded = 48 if month in (MONTHS[-1], Q3[-1]) else 0
    meta = dict(month=month, identity=identity, loss_factor_basis=CORRECTED,
                population="evaluation_only" if root == EVAL else "stage_a",
                dependencies=dependencies, parser_sha256=parser, sources=sources, legacy_replay=replay,
                audit=result.audit, excluded_end_slots=excluded,
                target_native_intervals=result.audit["native_intervals"] - excluded,
                ingested_utc=utc_now_iso(), resource_telemetry=telemetry())
    _json(EXEC / "source_checks" / f"{month}.json", meta)
    del day, per, raw
    gc.collect()
    meta["outputs"] = {_rel(name, month): _parquet(root / _rel(name, month), frame)
                       for name, frame in tables.items()}
    meta["coverage"] = _month_coverage(meta, root)
    meta["elapsed_s"] = round(time.perf_counter() - t0, 2)
    meta["resource_telemetry"] = telemetry()
    if _parser_inputs() != dependencies:
        raise RuntimeError("Parser dependencies changed during streaming")
    _json(meta_path, meta)
    print(month, "verified", replay["matched_rows"], "rows", meta["elapsed_s"], "s", flush=True)
    return meta


# End of monthly reconstruction
def _panel(table):
    """Use an explicit Stage A allowlist. Reject contaminated monthly targets."""
    from bidstack.layer2.contracts import CURVE_COLS, ID_COLS

    paths = [STAGE / _rel(table, month) for month in MONTHS]
    x = pd.read_parquet(paths)
    time_col = KEYS[table][0]
    x[time_col] = x[time_col].astype("datetime64[ns]")
    if (not x[time_col].between(START, END, inclusive="left").all()
            or x.duplicated(KEYS[table]).any()):
        raise ValueError(f"Invalid Stage A calendar or duplicate target in {table}")
    x["calendar_date"] = x[time_col].dt.normalize()
    if table.startswith("entity"):
        for c in CURVE_COLS:
            x[c] = x.pop(c + "_u16").astype("float32") * .5
        x = x[[time_col, "intervals", *ID_COLS[1:], *CURVE_COLS]]
    for col in x.select_dtypes(include="object"):
        x[col] = x[col].astype("category")
    return x


def _assert_schema(name, candidate):
    import pyarrow as pa
    expected = pq.read_schema(DATA_DIR / name).remove_metadata()
    schema = pa.Schema.from_pandas(candidate, preserve_index=False).remove_metadata()
    if not schema.equals(expected):
        raise ValueError(f"Schema mismatch for {name}: {schema} vs {expected}")


def _diurnal(hourly, hh):
    from bidstack.analytics.diurnal_library import DiurnalLibrary

    library = DiurnalLibrary().fit(hourly, hh, END)
    profiles = pd.concat(
        [df.reset_index().assign(resolution=kind, level=i)
         for kind, levels in library.tables.items() for i, (_, df) in enumerate(levels)],
        ignore_index=True,
    )
    # pandas datetime components can use int32. The locked Arrow schema uses int64.
    profiles["slot"] = profiles.slot.astype("int64")
    _assert_schema("diurnal_library.parquet", profiles)
    return profiles


def _legacy_analytics():
    """Reconstruct the frozen aggregate values in RAM using the legacy readers."""
    from bidstack.pipeline import build_blocks, drivers, read_panel, timed

    reg = drivers()
    hourly = timed(read_panel("entity_hourly"), "hour_start", reg)
    old_blocks = build_blocks(hourly, read_panel("vre_lgc_hourly"))
    pd.testing.assert_frame_equal(pd.read_parquet(DATA_DIR / "blocks.parquet"), old_blocks, check_exact=True)
    block_rows = len(old_blocks)
    del old_blocks
    hh = timed(read_panel("entity_evening_hh"), "evening_hh_start", reg)
    profiles = _diurnal(hourly, hh)
    pd.testing.assert_frame_equal(pd.read_parquet(DATA_DIR / "diurnal_library.parquet"), profiles,
                                  check_exact=True)
    return dict(exact_numeric_reproduction=True, block_rows=block_rows, diurnal_rows=len(profiles),
                hourly_rows=len(hourly), evening_hh_rows=len(hh))


def _build_analytics():
    from bidstack.pipeline import build_blocks, drivers, timed

    reg = drivers()
    hourly = timed(_panel("entity_hourly"), "hour_start", reg)
    vre = _panel("vre_lgc_hourly")
    blocks = build_blocks(hourly, vre)
    if (blocks.calendar_date.min() != START or blocks.calendar_date.max() != END - pd.Timedelta(days=1)
            or not blocks.calendar_date.between(START, END, inclusive="left").all()):
        raise ValueError("Stage A block cutoff violation")
    _assert_schema("blocks.parquet", blocks)
    old = pd.read_parquet(DATA_DIR / "blocks.parquet")
    paired = compare_targets(old, blocks, "blocks")
    out = {"blocks.parquet": _parquet(DATA / "blocks.parquet", blocks)}
    del old, blocks, vre
    gc.collect()
    print("calendar blocks reproduced and paired", out["blocks.parquet"]["rows"], flush=True)
    hh = timed(_panel("entity_evening_hh"), "evening_hh_start", reg)
    profiles = _diurnal(hourly, hh)
    del hourly, hh
    old = pd.read_parquet(DATA_DIR / "diurnal_library.parquet")
    identifiers = [c for c in profiles if not c.startswith("inc")]
    pd.testing.assert_frame_equal(old[identifiers], profiles[identifiers], check_exact=True)
    unchanged = ~(profiles.model_entity.astype(str).str.endswith("__POOL_battery") |
                  profiles.fuel.eq("battery"))
    pd.testing.assert_frame_equal(old[unchanged], profiles[unchanged], check_exact=True)
    if not np.isfinite(profiles.filter(regex=r"^inc\d+$").to_numpy()).all():
        raise ValueError("Nonfinite incremental profile")
    out["diurnal_library.parquet"] = _parquet(DATA / "diurnal_library.parquet", profiles)
    print("diurnal library verified", len(profiles), flush=True)
    return out, paired


def _quarter(dates):
    period = dates.dt.to_period("Q-JUN")
    return "FY" + (period.dt.qyear % 100).astype(str) + "Q" + period.dt.quarter.astype(str)


def _knot_totals(values):
    """Signed corrected minus legacy and absolute migration on paired cells."""
    return {
        str(k): {
            "signed_sum_mw": float(col.sum()), "absolute_sum_mw": float(np.abs(col).sum()),
            "signed_mean_mw": float(col.mean()) if len(col) else None,
            "absolute_mean_mw": float(np.abs(col).mean()) if len(col) else None,
            "max_abs_mw": float(np.abs(col).max(initial=0.0)),
            "changed_cells": int(np.count_nonzero(col)),
        } for k, col in zip(RRN_PRICE_KNOTS, values.T)
    }


def _migration_groups(dates, regions, delta):
    quarters = _quarter(dates).to_numpy()
    scored = np.isin(quarters, ["FY26Q2", "FY26Q3", "FY26Q4"])
    masks = {"full_23_months": np.ones(len(delta), bool), "FY26Q2-Q4": scored}
    masks.update({q: quarters == q for q in sorted(set(quarters))})
    result = {}
    for period, mask in masks.items():
        result[period] = {}
        for region in (*NEM_REGIONS, "ALL"):
            selected = mask if region == "ALL" else mask & (regions == region)
            values = delta[selected]
            result[period][region] = dict(matched_battery_cells=len(values), knots=_knot_totals(values))
    return result


def compare_targets(old, new, table):
    """Fail both anti-joins and any non-BDU or physical MW change, without relative tolerance."""
    keys = KEYS[table]
    a, b = _sorted(old, keys), _sorted(new, keys)
    if not a[keys].equals(b[keys]):
        diff = a[keys].merge(b[keys], on=keys, how="outer", validate="1:1", indicator=True)
        raise ValueError(f"Unpaired {table} target keys: {diff._merge.value_counts().to_dict()}")
    packed = table != "blocks"
    columns = [c + "_u16" if packed else c for c in KNOT_COLS]
    variable = columns + (["tail_gt_300_mw_u16"] if packed else [])
    fixed = [c for c in a if c not in variable]
    pd.testing.assert_frame_equal(a[fixed], b[fixed], check_exact=True)
    # Upcast BEFORE subtraction. MW sums are across cells, never interpreted as energy.
    delta = b[columns].to_numpy(np.float64) - a[columns].to_numpy(np.float64)
    packing = {}
    if packed:
        delta *= .5
        # Offered, tail and Q300 are independently rounded to half MW. The
        # largest representable residual from three such roundings is 0.5 MW.
        for basis, frame in ((LEGACY, a), (CORRECTED, b)):
            gap = .5 * (frame.q_300_u16.astype(float) + frame.tail_gt_300_mw_u16.astype(float)
                        - frame.offered_mw_u16.astype(float))
            if gap.abs().max() > .5:
                raise ValueError("Tail residual exceeds the locked packing bound")
            packing[basis] = dict(max_abs_mw=float(gap.abs().max()), affected_rows=int(gap.ne(0).sum()))
    battery = a.fuel.eq("battery").to_numpy()
    if not np.isfinite(delta).all() or np.any(delta[~battery] != 0):
        raise ValueError(f"Non-BDU drift or nonfinite target in {table}")
    if np.any(delta[:, KNOT_COLS.index("q_0")] != 0):
        raise ValueError("A positive loss factor cannot move a submitted price across zero")
    unchanged = {
        str(fuel): dict(rows=len(group), max_abs_mw=float(np.abs(delta[group.index]).max(initial=0)))
        for fuel, group in a.loc[~battery].groupby("fuel", observed=True)
    }
    dates = pd.to_datetime(a.loc[battery, keys[0]])
    return dict(
        key=keys, rows=len(a), legacy_only=0, corrected_only=0, duplicate_keys=0,
        key_sha256=hashlib.sha256(pd.util.hash_pandas_object(a[keys], index=False).values.tobytes()).hexdigest(),
        non_bdu_rows=int((~battery).sum()), non_bdu_max_abs_mw=float(np.abs(delta[~battery]).max(initial=0)),
        non_bdu_by_fuel=unchanged,
        unchanged_non_price_fields=fixed, battery_rows=int(battery.sum()), packed_tail_residual=packing,
        aggregation="MW per paired entity cell, v2_corrected minus v1_legacy. Sums are not MWh.",
        migration=_migration_groups(dates, a.loc[battery, "region_id"].to_numpy(), delta[battery]),
    )


def _paired_half_hours():
    panels = [pd.read_parquet([root / _rel("entity_evening_hh", m) for m in MONTHS])
              for root in (FROZEN, STAGE)]
    for x in panels:
        if (not x.evening_hh_start.between(START, END, inclusive="left").all()
                or not x.evening_hh_start.dt.hour.between(15, 20).all()):
            raise ValueError("Invalid evening target calendar")
    return compare_targets(*panels, "entity_evening_hh")


def _legacy_routes(edges, losses):
    """Same path order as frozen e5c719b, independent of newer LP screens."""
    paths = []

    def walk(start, node, seen, path, gain):
        if path:
            paths.append((1 - gain, len(path), start, node, path))
        for j, (a, b) in enumerate(edges):
            if node in (a, b):
                other = b if node == a else a
                if other not in seen:
                    direction = (j + 1) if node == a else -(j + 1)
                    walk(start, other, seen | {other}, path + (direction,), gain * (1 - losses[j]))

    for i in range(5):
        walk(i, i, {i}, (), 1.)
    return sorted(paths)


def legacy_coupled_margin(offer, demand, lower, upper, losses):
    """Frozen identical-price transport at Q300, vectorized over evening slots.

    Uses the legacy greedy augmentation, including refunds for cancelling flow.
    Keep this counterfactual separate from any replacement optimization policy.
    """
    from bidstack.layer1.network_envelopes import EDGES, imports, validate_links
    iso = np.asarray(offer, float) - np.asarray(demand, float)
    if iso.ndim != 2 or iso.shape[1] != 5 or not np.isfinite(iso).all():
        raise ValueError("Expected finite simultaneous five-region supply and demand")
    loss = np.asarray(losses, float)
    lo, hi = [np.broadcast_to(np.asarray(x, float), (len(iso), len(loss))) for x in (lower, upper)]
    validate_links(lo, hi, loss)
    edges = EDGES[:len(loss)]
    flow = np.maximum(lo, np.minimum(hi, 0.))
    margin = iso.copy()
    for j, (a, b) in enumerate(edges):
        f = flow[:, j]
        margin[:, a] -= f + np.maximum(-f, 0) * loss[j]
        margin[:, b] += f - np.maximum(f, 0) * loss[j]
    routes = _legacy_routes(edges, loss)
    while True:
        changed = False
        for _, _, a, b, path in routes:
            rows = np.flatnonzero((margin[:, a] > 1e-7) & (margin[:, b] < -1e-7))
            if not len(rows):
                continue
            send, gain = margin[rows, a], np.ones(len(rows))
            for code in path:
                j = abs(code) - 1
                current = flow[rows, j]
                room = hi[rows, j] - current if code > 0 else current - lo[rows, j]
                reverse = code * current < 0
                eta = np.where(reverse, 1 / (1 - loss[j]), 1 - loss[j])
                capacity = np.where(reverse, np.minimum(room, np.abs(current)) / eta, room)
                send = np.where(room < 1e-7, 0., np.minimum(send, capacity / gain))
                gain *= eta
            send = np.minimum(send, -margin[rows, b] / gain)
            valid = send >= 1e-8
            if not valid.any():
                continue
            changed = True
            rows, send = rows[valid], send[valid]
            margin[rows, a] -= send
            for code in path:
                j = abs(code) - 1
                reverse = code * flow[rows, j] < 0
                send[reverse] /= 1 - loss[j]
                flow[rows, j] += send if code > 0 else -send
                send[~reverse] *= 1 - loss[j]
            margin[rows, b] += send
        if not changed:
            break
    if (np.any(flow < lo - 1e-6) or np.any(flow > hi + 1e-6)
            or not np.allclose(margin, iso + imports(flow, loss), rtol=0, atol=1e-6)):
        raise ValueError("Legacy transport failed flow or nodal balance")
    return np.where(abs(margin) < 1e-7, 0., margin)


def _screen_inputs(root, reg, slots):
    # All supply is reported on the five-minute start grid. Interpret the
    # regional half-hour time as interval END, shifted by pipeline.drivers().
    columns = ["evening_hh_start", "region_id", "model_entity", "fuel", "q_300_u16", "intervals"]
    f = pd.read_parquet([root / _rel("entity_evening_hh", m) for m in MONTHS], columns=columns)
    if (f.duplicated(KEYS["entity_evening_hh"]).any() or not f.intervals.between(5, 6).all()
            or not f.evening_hh_start.isin(slots).all()):
        raise ValueError("Invalid entity half-hour alignment")
    f["q300"] = f.q_300_u16.astype(float) * .5
    for fuel in ("wind", "solar"):
        f[fuel] = f.q300.where(f.fuel == fuel, 0.)
    by_slot = f.groupby(["evening_hh_start", "region_id"])[["q300", "wind", "solar"]].sum()
    grid = pd.MultiIndex.from_product([slots, NEM_REGIONS])
    if len(by_slot) != len(grid):
        raise ValueError("Incomplete simultaneous five-region evening grid")
    offers = by_slot.reindex(grid).to_numpy(float)
    drivers = reg[["demand", "wind_available", "solar_available"]].reindex(grid).to_numpy(float)
    if not np.isfinite(offers).all() or not np.isfinite(drivers).all():
        raise ValueError("Nonfinite evening screen inputs")
    capped = offers[:, 0] - np.maximum(0, offers[:, 1:] - drivers[:, 1:]).sum(axis=1)
    return capped.reshape(-1, 5), drivers[:, 0].reshape(-1, 5)


def _event_panel(days, slots, offers, demand, net, protocol, origin):
    from bidstack.layer1 import network_envelopes as network

    selected = np.isin(slots.normalize(), days)
    if int(selected.sum()) != len(days) * 12:
        raise ValueError("Missing evening HH grid")
    months = net[1].index.get_level_values("month").unique()
    bounds = {}
    for m in days.month.unique():
        nearest = min(months, key=lambda a: min(abs(a - m), 12 - abs(a - m)))
        bounds[m] = network.envelope(net, nearest, True)[:2]
    limits = np.array([bounds[m] for m in slots[selected].month])
    info = pd.MultiIndex.from_product([days, NEM_REGIONS], names=["calendar_date", "region_id"]).to_frame(index=False)
    info["protocol"] = protocol
    info["network_through"] = origin
    for basis, supply in offers.items():
        margin = legacy_coupled_margin(supply[selected], demand[selected],
                                       limits[:, 0], limits[:, 1], net[2]).reshape(-1, 12, 5)
        minimum = margin.min(axis=1)
        info[basis] = minimum.ravel() < 0
        info[basis + "_min_mw"] = minimum.ravel()
        info[basis + "_first_min_slot"] = margin.argmin(axis=1).ravel()
        info[basis + "_tie_count"] = (margin == minimum[:, None, :]).sum(axis=1).ravel()
    info["quarter"] = _quarter(info.calendar_date)
    info["flipped"] = info[LEGACY] != info[CORRECTED]
    return info


def _event_totals(data):
    new = data[CORRECTED] & ~data[LEGACY]
    removed = data[LEGACY] & ~data[CORRECTED]
    return {
        "region_days": len(data), LEGACY: int(data[LEGACY].sum()), CORRECTED: int(data[CORRECTED].sum()),
        "delta": int(new.sum() - removed.sum()), "added": int(new.sum()), "removed": int(removed.sum()),
        "flipped": int(data.flipped.sum()),
        "tied_minimum_days": {k: int((data[k + "_tie_count"] > 1).sum()) for k in (LEGACY, CORRECTED)},
        "matched_key_sha256": hashlib.sha256(
            data[["calendar_date", "region_id"]].to_csv(index=False, lineterminator="\n").encode()).hexdigest(),
    }


def _events():
    """Reproduce all 16 frozen observed event totals before counting paired flips."""
    from bidstack.pipeline import drivers
    from bidstack.layer1 import network_envelopes as network

    days = pd.date_range(START, END, inclusive="left")
    slots = days.repeat(12) + pd.to_timedelta(np.tile(np.arange(900, 1260, 30), len(days)), unit="min")
    reg = drivers()
    a, demand = _screen_inputs(FROZEN, reg, slots)
    b, other = _screen_inputs(STAGE, reg, slots)
    np.testing.assert_array_equal(demand, other)
    offers = {LEGACY: a, CORRECTED: b}
    by_protocol = {}
    for lead in (1, 90):
        folds = []
        for start in pd.date_range("2025-07-01", "2026-04-01", freq="QS"):
            quarter_days = pd.date_range(start, start + pd.DateOffset(months=3), inclusive="left")
            quarter = _quarter(pd.Series([start])).iloc[0]
            origin = start - pd.Timedelta(days=lead)
            net = network.calibrate(origin)
            x = _event_panel(quarter_days, slots, offers, demand, net, f"legacy_t_minus_{lead}", origin)
            actual = x.groupby("region_id")[LEGACY].sum().to_dict()
            for mode in ("A", "B"):
                fold = _read(EXECUTION_DIR / "folds" / f"{quarter}_{lead}_{mode}.json")
                if pd.Timestamp(fold["origin"]) != origin:
                    raise ValueError("Incorrect network calibration cutoff")
                for model, scores in fold["scores"].items():
                    expected = {r: values["events"]["observed"] for r, values in scores.items()}
                    if expected != actual:
                        raise ValueError(f"Observed event drift {quarter} {lead} {mode} {model}: {actual} vs {expected}")
            folds.append(x)
            print("event counts verified", quarter, lead, _event_totals(x)["flipped"], "flips", flush=True)
        by_protocol[f"legacy_t_minus_{lead}"] = pd.concat(folds, ignore_index=True)
    # No historical fold covers the first eleven months. Supply one additional
    # fully retrospective common-envelope sensitivity, never a forecast score.
    by_protocol["retrospective_full_calendar"] = _event_panel(
        days, slots, offers, demand, network.calibrate(END), "retrospective_full_calendar", END)
    evidence = pd.concat(by_protocol.values(), ignore_index=True)
    output = _parquet(DATA / "stage_0b_event_days.parquet", evidence)
    summary = {}
    for name, panel in by_protocol.items():
        scored = panel[panel.calendar_date >= "2025-10-01"]
        if name.startswith("legacy") and (scored[LEGACY].sum() != 31 or len(scored) != 273 * 5):
            raise ValueError("Legacy event identity failed")
        result = dict(all_days=_event_totals(panel), by_quarter={}, by_region={})
        if name.startswith("legacy"):
            result["FY26Q2-Q4"] = _event_totals(scored)
            result["diagnostic_FY26Q1"] = _event_totals(panel[panel.calendar_date < "2025-10-01"])
        for quarter, x in panel.groupby("quarter"):
            result["by_quarter"][quarter] = {"ALL": _event_totals(x)}
            for region, y in x.groupby("region_id"):
                result["by_quarter"][quarter][region] = _event_totals(y)
        for region, x in (scored if name.startswith("legacy") else panel).groupby("region_id"):
            result["by_region"][region] = _event_totals(x)
        changes = panel[panel.flipped][["calendar_date", "region_id", LEGACY, CORRECTED,
                                       LEGACY + "_min_mw", CORRECTED + "_min_mw"]].copy()
        changes["calendar_date"] = changes.calendar_date.dt.strftime("%Y-%m-%d")
        result["flips"] = changes.to_dict("records")
        summary[name] = result
    return {
        "screen": "Q300 after wind and solar caps, minus TOTALDEMAND, with signed lossy legacy flows. "
                  "Minimum of 12 half-hours starting 15:00 to 20:30 NEM, snap abs(M)<1e-7 MW to zero. "
                  "Hourly LOAD willingness is never cleared charging.",
        "legacy_solver_reference": "e5c719b2895050f50d6ebd895cf16df9fe3a9c1d:bidstack/layer25/fast_margin.py",
        "legacy_solver_sha256": "415c51d66becc85ff204a1191b2ea625f0a9922986a46b2cc0a095340bd094bf",
        "scope": "FY26Q2-Q4 are the historical comparison. FY26Q1 is diagnostic. "
                 "The separate full-calendar sensitivity fits the envelope through 2026-07-01 for all days. "
                 "These AEMO dispatch-solution limits are conditional proxies, not secure transfer ratings.",
        "frozen_folds_matched": 16, "protocols": summary,
    }, output


def _registration_audit():
    from bidstack.contracts.roster import dated_fleet

    affected, all_bdu, counts = set(), set(), {}
    by_duid = {}
    for month in MONTHS:
        start = pd.Timestamp(month.replace("_", "-") + "-01")
        end = start + pd.offsets.MonthBegin()
        d = pd.read_parquet(STAGE / _rel("dudetail", month))
        rows = d[d.DISPATCHTYPE.eq("BIDIRECTIONAL") & (d.start_ts < end) & (d.end_ts > start)]
        unequal = rows[rows.secondary_tlf.notna() & rows.secondary_tlf.ne(rows.tlf)]
        all_bdu.update(rows.DUID)
        affected.update(unequal.DUID)
        counts[month] = dict(registration_slices=len(rows), unequal_slices=len(unequal),
                             affected_duids=sorted(unequal.DUID.unique()))
        for duid, n in unequal.DUID.value_counts().items():
            by_duid[duid] = by_duid.get(duid, 0) + int(n)
    june = dated_fleet(END, [END - pd.Timedelta(days=1)], reconciliation=True)
    june = june[june.DUID.isin(affected) & june.dispatch_type.eq("BIDIRECTIONAL")]
    if not june.fuel.eq("battery").all():
        raise ValueError("An affected BDU is outside the battery comparison population")
    as_of = END - pd.Timedelta(days=1)
    qps = d[(d.DUID == "QPSFB2") & (d.start_ts <= as_of) & (as_of < d.end_ts)]
    if len(qps) != 1:
        raise ValueError("Missing or ambiguous June QPSFB2 registration")
    row = qps.iloc[0]
    example = dict(duid=row.DUID, as_of=str(as_of.date()), tlf=float(row.tlf),
                   secondary_tlf=float(row.secondary_tlf), dlf=float(row.dlf),
                   illustrative_submitted_gen_aud_per_mwh=290.,
                   v1_legacy_rrn=290. / float(row.tlf * row.dlf),
                   v2_corrected_rrn=290. / float(row.lf_gen))
    if not example["v1_legacy_rrn"] <= 300 < example["v2_corrected_rrn"]:
        raise ValueError("June QPSFB2 reference price failed to cross Q300")
    return dict(
        definition="Monthly DUDETAILSUMMARY BDU validity overlaps the calendar month. "
                   "A repeated registration in another monthly snapshot counts again. "
                   "June MW is the intersection of all affected DUIDs with the June 30 active roster.",
        bdu_duids=len(all_bdu), bdu_registration_slices=sum(x["registration_slices"] for x in counts.values()),
        affected_duids=len(affected), affected_duid_ids=sorted(affected),
        affected_slices=sum(by_duid.values()), affected_slices_by_duid=by_duid, by_month=counts,
        june_active_duids=len(june), june_registered_mw=float(june.registered_mw.sum()),
        june_registered_mw_by_region=june.groupby("region_id").registered_mw.sum().to_dict(),
        june_registered_mw_by_duid=june.set_index("DUID").registered_mw.to_dict(),
        qpsfb2_example=example,
    )


def _direct_knots(prices, factors, volumes, side):
    """Independent run-level check, without the production prefix/sort algorithm."""
    if side not in ("GEN", "LOAD") or not np.isfinite(volumes).all():
        raise ValueError("Invalid native side or volumes")
    rrn = prices / factors[:, None]
    if not np.isfinite(rrn).all() or (factors <= 0).any():
        raise ValueError("Invalid native price or factor")
    cap, bands = np.maximum(volumes[:, 0], 0), np.maximum(volumes[:, 1:], 0)
    eligible = np.less_equal if side == "GEN" else np.greater_equal
    # At any single price the same set is eligible as in the sorted merit
    # prefix. The maximum applies once to the sum, including equality.
    return np.column_stack([
        np.minimum(cap, np.where(eligible(rrn, k), bands, 0.).sum(axis=1))
        for k in RRN_PRICE_KNOTS
    ])


def _verify_native_rollup(month, start, span, labels, offsets, lengths, delta):
    """Reconstruct each entity delta from run endpoints and check both packed grids."""
    root = EVAL if month in Q3 else STAGE
    entities = pd.Index(sorted(set(labels)))
    ids = entities.get_indexer(labels)
    grid = np.zeros((len(entities), span + 1, len(KNOT_COLS)))
    np.add.at(grid, (ids, offsets), delta)
    np.add.at(grid, (ids, offsets + lengths), -delta)
    grid = grid.cumsum(axis=1)[:, :span]
    checks = {}
    for table, width in (("entity_hourly", 12), ("entity_evening_hh", 6)):
        keys = KEYS[table]
        prices = [k + "_u16" for k in KNOT_COLS]
        columns = [*keys, "fuel", "intervals", *prices]
        frames = []
        for path in (_frozen_path(table, month), root / _rel(table, month)):
            x = pd.read_parquet(path, columns=columns, filters=[("fuel", "=", "battery")])
            x = clip_calendar(x, keys[0], evaluation=root == EVAL)
            frames.append(_sorted(x, keys))
        a, b = frames
        pd.testing.assert_frame_equal(a[[*keys, "intervals"]], b[[*keys, "intervals"]], check_exact=True)
        elapsed = (a[keys[0]] - start) / pd.Timedelta(minutes=5 * width)
        if (elapsed % 1).any() or not elapsed.between(0, span // width, inclusive="left").all():
            raise ValueError(f"Invalid packed delivery interval {table} {month}")
        positions = entities.get_indexer(a.model_entity)
        # A residual pool may contain only a predecessor GEN. Its BDU change is zero.
        rolled = grid.reshape(len(entities), span // width, width, -1).sum(axis=2)
        expected = np.zeros((len(a), len(prices)))
        active = positions >= 0
        expected[active] = rolled[positions[active], elapsed.to_numpy(int)[active]]
        expected /= a.intervals.to_numpy(float)[:, None]
        stored = (b[prices].to_numpy(float) - a[prices].to_numpy(float)) * .5
        error = float(np.max(np.abs(stored - expected), initial=0))
        # Each basis rounded independently to the nearest 0.5 MW. Their
        # difference can have at most 0.25 + 0.25 MW of quantization error.
        if not np.isfinite(error) or error > .5 + 1e-8:
            raise ValueError(f"Native migration does not explain {table} {month}: {error} MW")
        checks[table] = dict(rows=len(a), knots=len(prices), max_abs_delta_residual_mw=error)
    return checks


def _unit_evidence(month):
    """Independently reconstruct bounded runs and count migration before packing."""
    from bidstack.ingest.transform import BAND_COLS, PRICE_COLS
    root = EVAL if month in Q3 else STAGE
    ladders = pd.read_parquet(root / _rel("bdu_ladders", month)).set_index("ladder_id", verify_integrity=True)
    runs = pd.read_parquet(root / _rel("bdu_changes", month))
    code = ladders.index.get_indexer(runs.ladder_id)
    if (code < 0).any() or not runs.interval_count.between(1, 288).all():
        raise ValueError("Unknown BDU ladder or invalid run length")
    lengths = runs.interval_count.to_numpy(np.int64)
    np.testing.assert_array_equal(np.bincount(code, weights=lengths, minlength=len(ladders)), ladders.native_rows)
    month_start = pd.Timestamp(month.replace("_", "-") + "-01 04:00")
    stop = min(month_start + pd.offsets.MonthBegin(), EVAL_END if root == EVAL else END)
    span = int((stop - month_start) / pd.Timedelta("5min"))
    offsets = ((runs.interval_start - month_start) / pd.Timedelta("5min")).to_numpy()
    if (np.any(offsets % 1) or np.any(offsets < 0) or np.any(offsets + lengths > span)
            or np.any(ladders.effective_from.to_numpy()[code] > runs.interval_start.to_numpy())):
        raise ValueError(f"Out-of-grid or spillover run: {month}")
    offsets = offsets.astype(np.int64)
    is_gen = ladders.DIRECTION.eq("GEN").to_numpy()
    if not ladders.DIRECTION.isin(["GEN", "LOAD"]).all():
        raise ValueError("Unexpected BDU direction")
    secondary = ladders.secondary_tlf.fillna(ladders.tlf).to_numpy()
    primary, dlf = ladders.tlf.to_numpy(), ladders.dlf.to_numpy()
    old_lf = np.where(is_gen, primary, secondary) * dlf
    lf = np.where(is_gen, secondary, primary) * dlf
    np.testing.assert_array_equal(ladders.effective_lf, lf)
    units, duids = pd.factorize(ladders.DUID, sort=True)
    # Build a compact lookup, indexed by DUID and native interval, for both
    # sides. No missing or repeated native keys may be hidden in an aggregate.
    indices = {}
    actual = {}
    amounts = {}
    changed = set()
    prices = ladders[list(PRICE_COLS)].to_numpy(float)
    vols = runs[["MAXAVAIL", *BAND_COLS]].to_numpy(float)
    for side, mask in (("GEN", is_gen[code]), ("LOAD", ~is_gen[code])):
        n = lengths[mask]
        rows = np.repeat(np.flatnonzero(mask), n)
        local = np.arange(len(rows)) - np.repeat(n.cumsum() - n, n)
        slots = units[code[rows]] * span + offsets[rows] + local
        if np.bincount(slots).max(initial=0) > 1:
            raise ValueError(f"Duplicate {side} BDU five-minute positions")
        order = slots.argsort()
        indices[side] = slots[order]
        active = np.where(vols[rows[order], 0] > 0, rows[order], -1)
        actual[side] = active
        ids, volumes = code[mask], vols[mask]
        diff = (_direct_knots(prices[ids], lf[ids], volumes, side)
                - _direct_knots(prices[ids], old_lf[ids], volumes, side))
        if np.any(diff[:, KNOT_COLS.index("q_0")] != 0):
            raise ValueError(f"Native {side} zero-price drift in {month}")
        affected = np.any(diff != 0, axis=1)
        if side == "GEN":
            changed.update(ladders.DUID.to_numpy()[ids[affected]])
            packed = _verify_native_rollup(month, month_start, span, ladders.model_entity.to_numpy()[ids],
                                           offsets[mask], n, diff)
        amounts[side] = dict(
            native_rows=int(n.sum()), changed_rows=int(n[affected].sum()),
            knots={str(k): dict(signed_sum_mw=float((col * n).sum()),
                                absolute_sum_mw=float((np.abs(col) * n).sum()),
                                changed_rows=int(n[col != 0].sum()))
                   for k, col in zip(RRN_PRICE_KNOTS, diff.T)})
    if not np.array_equal(indices["GEN"], indices["LOAD"]):
        raise ValueError(f"BDU side coverage mismatch in {month}")
    # The first marginal pair is sufficient after stable price sorting.
    sign = np.where(is_gen[code], 1., -1.)
    p = prices[code] / lf[code, None] * sign[:, None]
    effective = np.where(vols[:, 1:] > 0, p, np.inf).min(axis=1)
    g, l = actual["GEN"], actual["LOAD"]
    spread = effective[g] + effective[l]
    both = (g >= 0) & (l >= 0) & np.isfinite(spread)
    bad = np.flatnonzero(both & (spread < -1e-9))
    examples = [
        dict(duid=duids[int(indices["GEN"][i] // span)],
             interval_start_nem=str(month_start + pd.Timedelta(minutes=5 * int(indices["GEN"][i] % span))),
             gen_min_rrn=float(effective[g[i]]), load_max_rrn=float(-effective[l[i]]))
        for i in bad[:10]
    ]
    return dict(**amounts, changed_gen_duids=sorted(changed), active_both_sides=int(both.sum()),
                independent_gen_rollup=packed,
                crossing_rows=len(bad), tied_rows=int((both & (np.abs(spread) <= 1e-9)).sum()),
                crossing_examples=examples)


def _native_migration(months):
    monthly = {m: _unit_evidence(m) for m in months}
    totals = {}
    for side in ("GEN", "LOAD"):
        totals[side] = {k: sum(d[side][k] for d in monthly.values())
                        for k in ("native_rows", "changed_rows")}
        totals[side]["knots"] = {
            str(k): {metric: sum(d[side]["knots"][str(k)][metric] for d in monthly.values())
                     for metric in ("signed_sum_mw", "absolute_sum_mw", "changed_rows")}
            for k in RRN_PRICE_KNOTS
        }
    changed = sorted({uid for d in monthly.values() for uid in d["changed_gen_duids"]})
    packed = {}
    for table in ("entity_hourly", "entity_evening_hh"):
        checks = [d["independent_gen_rollup"][table] for d in monthly.values()]
        packed[table] = dict(rows=sum(x["rows"] for x in checks), knots=len(KNOT_COLS),
                             max_abs_delta_residual_mw=max(x["max_abs_delta_residual_mw"] for x in checks),
                             max_permitted_paired_quantization_mw=.5)
    return dict(
        scope="Pre-packing five-minute BDU DUID/side cells after calendar clipping. "
              "Only the LF changes in these comparisons. LOAD holds the >= willingness predicate "
              "fixed on both sides, unlike the frozen ascending LOAD file. MW sums are not MWh.",
        **totals, actual_changed_gen_duids=len(changed), actual_changed_gen_duid_ids=changed,
        independent_gen_rollup=packed,
        crossing_rows=sum(d["crossing_rows"] for d in monthly.values()),
        tied_rows=sum(d["tied_rows"] for d in monthly.values()), by_month=monthly,
    )


def _fleet_evidence():
    """Registration exposure, controller transitions and observed support are separate."""
    from bidstack.contracts.roster import dated_fleet, origin_active_fleet_capacity

    rows = pd.read_parquet([STAGE / _rel("unit_daily_activity", m) for m in MONTHS])
    if (not rows.calendar_date.between(START, END, inclusive="left").all()
            or not np.isfinite(rows.peak_offered_mw).all()):
        raise ValueError("Contaminated commissioning history")
    unit_days = rows.groupby(["DUID", "calendar_date"], as_index=False).agg(
        peak_offered_mw=("peak_offered_mw", "max"), native_rows=("native_rows", "sum"))
    if not unit_days.native_rows.between(1, 288).all():
        raise ValueError("Invalid physical native support")
    kidston = {}
    for uid in ("KIDSPHG1", "KIDSPHG2"):
        h = unit_days[unit_days.DUID == uid]
        if h.empty:
            raise ValueError(f"No observed history for {uid}")
        kidston[uid] = dict(first=str(h.calendar_date.min().date()), last=str(h.calendar_date.max().date()),
                              fy26q2_days=int(h.calendar_date.between("2025-10-01", "2025-12-31").sum()),
                              days=len(h), native_rows=int(h.native_rows.sum()),
                              positive_offer_days=int(h.peak_offered_mw.gt(0).sum()),
                              peak_offered_mw=float(h.peak_offered_mw.max()))
    dates = pd.date_range("2025-10-01", "2025-12-31")
    controls = {}
    populations = {}
    for actual in (False, True):
        fleet = dated_fleet("2025-09-30", dates, reconciliation=actual)
        y = fleet[fleet.station == "YABULU"]
        if not y.groupby("delivery_date").registered_mw.sum().reindex(dates).eq(242).all():
            raise ValueError("Yabulu capacity discontinuity")
        label = "reconciliation" if actual else "origin_known"
        controls[label] = y.groupby("participant_id").delivery_date.nunique().to_dict()
        qld = fleet[fleet.region_id.eq("QLD1")]
        populations[label] = set(zip(qld.delivery_date, qld.model_entity))
    # Compare on complete entity/date keys, since merely counting rows would
    # hide a controller change with no change in total registered capacity.
    b4 = pd.read_parquet(DATA / "blocks.parquet",
                         columns=["calendar_date", "region_id", "model_entity", "block_id"])
    b4 = b4[b4.region_id.eq("QLD1") & b4.block_id.eq("B4_evening_peak") & b4.calendar_date.isin(dates)]
    observed = set(zip(b4.calendar_date, b4.model_entity))
    forecast, actual = populations["origin_known"], populations["reconciliation"]
    if observed != actual or len(b4) != len(observed):
        raise ValueError("Dated QLD reconciliation does not reproduce observed FY26Q2 B4 keys")
    masks = dict(origin_nem="2025-09-30", origin_known=len(forecast), reconciliation=len(actual),
                 observed=len(observed), net_change=len(observed) - len(forecast),
                 shared=len(forecast & observed), origin_only=len(forecast - observed),
                 observed_only=len(observed - forecast), reconciliation_anti_joins=0)
    cap = dated_fleet("2024-10-02", pd.date_range("2024-09-11", "2024-10-02"), reconciliation=True)
    cap = cap[cap.physical_unit_id.eq("CAPBES1")]
    if not cap.registered_mw.eq(125).all() or len(cap) != 22:
        raise ValueError("CAPBES1 capacity discontinuity")
    evidence = origin_active_fleet_capacity("2026-06-30", ["2026-06-30"], history=unit_days)
    kid = evidence[evidence.model_entity.eq("QLD1__KIDSPHES")].iloc[0]
    return dict(
        basis="Registration dates and observed calendar days are research proxies. "
              "Missing receipt history prevents a live issue-time claim. "
              "Active capacity uses pre-origin peak offered MW, capped at registration. "
              "No future MW or zero-history nameplate assumption enters the prior.",
        kidston=dict(by_duid=kidston, june_registered_mw=float(kid.registered_mw),
                     june_supported_mw=float(kid.active_mw), unsupported_mw=float(kid.unsupported_mw)),
        qld_fy26q2_b4_entity_days=masks, yabulu_fy26q2_controller_days=controls,
        capbes1_registered_mw=float(cap.registered_mw.max()),
        observed_unit_days=len(unit_days),
    )


def _check_partition(root, m, meta, ref):
    cutoff = EVAL_END if m in Q3 else END
    start = END if m in Q3 else START
    required = {_rel(t, m) for t in (*TABLES, "dudetail", "bdu_ladders", "bdu_changes", "unit_daily_activity")}
    if (meta["population"] != ("evaluation_only" if m in Q3 else "stage_a")
            or meta["loss_factor_basis"] != CORRECTED or set(meta["outputs"]) != required
            or set(meta["sources"]) != set(RAW_TABLES) or not meta["legacy_replay"]["exact"]
            or meta["audit"]["join"]["native_key_sha256"] != meta["legacy_replay"]["native_key_sha256"]
            or meta["parser_sha256"][LEGACY] == meta["parser_sha256"][CORRECTED]):
        raise ValueError(f"Unverified paired partition {m}")
    for table, source in meta["sources"].items():
        if (len(source["sha256"]) != 64 or not source["bytes"] or
                any(source[k] != ref["sources"][table][k] for k in ("bytes", "sha256"))):
            raise ValueError(f"Failed source verification {m} {table}")
    for table, key in (
        ("entity_hourly", "hour_start"), ("entity_evening_hh", "evening_hh_start"),
        ("vre_lgc_hourly", "hour_start"), ("load_hourly", "hour_start"),
        ("unit_daily_activity", "calendar_date"), ("bdu_ladders", "effective_from"),
        ("flagship_10band_daily", "SETTLEMENTDATE"),
        ("bdu_changes", "interval_start"), ("flagship_10band_changes", "interval_start"),
    ):
        cols = [key] + (["interval_count"] if key == "interval_start" else [])
        frame = pd.read_parquet(root / _rel(table, m), columns=cols)
        if not frame[key].between(start, cutoff, inclusive="left").all():
            raise ValueError(f"Spillover rows in {table} {m}")
        if key == "interval_start":
            last_end = frame[key] + pd.to_timedelta(frame.interval_count.astype(int) * 5, unit="min")
            if (last_end > cutoff).any():
                raise ValueError(f"Run spans delivery cutoff in {table} {m}")


def _partition_summary(root, months, metadata):
    gaps = []
    results = {}
    sources = []
    outputs = {}
    rows_by_month = {}
    for m in months:
        meta = metadata[m]
        _check_partition(root, m, meta, _references(m))
        gaps.extend(meta["coverage"]["missing_interval_starts_nem"])
        outputs.update(meta["outputs"])
        sources.extend(meta["sources"].values())
        rows_by_month[m] = {t: meta["outputs"][_rel(t, m)]["rows"] for t in
                            (*TABLES, "dudetail", "bdu_ladders", "bdu_changes", "unit_daily_activity")}
        results[m] = dict(
            meta_sha256=sha256_file(root / "meta" / f"{m}.json"), identity=meta["identity"],
            source_rows=meta["legacy_replay"]["matched_rows"], native_key_sha256=meta["legacy_replay"]["native_key_sha256"],
            gap_count=meta["coverage"]["missing_intervals"],
            observed_intervals=meta["target_native_intervals"], spillover_slots_excluded=meta["excluded_end_slots"],
            raw_crossing_rows=meta["audit"]["bdu"]["crossing_rows"],
            raw_gen_missing_secondary_fallback_rows=meta["audit"]["bdu"]["missing_secondary_gen_rows"],
            raw_bdu_paired_intervals=meta["audit"]["bdu"]["paired_rows"],
            target_rows=rows_by_month[m],
        )
    counts = {t: sum(results[m]["target_rows"][t] for m in months) for t in results[months[0]]["target_rows"]}
    native = sum(r["observed_intervals"] for r in results.values())
    matched = sum(r["source_rows"] for r in results.values())
    if root == STAGE:
        freeze = _read(SUMMARY)
        if (len(months) != 23 or len(gaps) != 14 or len(set(gaps)) != 14 or
                matched != freeze["matched_rows"] or native != (END - START).days * 288 - 48 - 14
                or sum(s["bytes"] for s in sources) != freeze["archive_bytes"]):
            raise ValueError("Failed Stage A archive, gap or row count parity")
    elif tuple(months) != Q3 or gaps or native != (EVAL_END - END).days * 288 - 48:
        raise ValueError("Failed Q3 evaluation coverage")
    return dict(
        population=metadata[months[0]]["population"], months=list(months), month_count=len(months),
        sources_verified=len(sources), matched_native_energy_rows_before_clipping=matched,
        input_bytes=sum(s["bytes"] for s in sources), all_legacy_tables_replayed_exactly=True,
        first_target_start_nem=str(pd.Timestamp(months[0].replace("_", "-") + "-01 04:00")),
        last_target_start_nem=str((END if root == STAGE else EVAL_END) - pd.Timedelta(minutes=5)),
        source_native_intervals=sum(metadata[m]["audit"]["native_intervals"] for m in months),
        target_native_intervals=native, missing_intervals=len(gaps), missing_interval_starts_nem=sorted(gaps),
        excluded_end_slots=sum(r["spillover_slots_excluded"] for r in results.values()), spillover_rows=0,
        target_rows=counts, parquet_bytes=sum(p["bytes"] for p in outputs.values()), by_month=results,
        max_raw_rollup_diff_mw=max(metadata[m]["audit"][k]["max_rollup_diff_mw"] for m in months
                                   for k in ("rollup_hourly", "rollup_evening_hh")),
        max_packed_rollup_diff_mw=max(metadata[m]["audit"][k]["max_rollup_diff_mw"] for m in months
                                      for k in ("rollup_uint16_roundtrip", "rollup_evening_uint16")),
        max_quantization_error_mw=max(metadata[m]["audit"][k]["max_quantization_error_mw"] for m in months
                                      for k in ("rollup_uint16_roundtrip", "rollup_evening_uint16")),
    )


def _eval_manifest(metadata):
    """An explicit map for paired Wave 3 reads. No sandbox target is scored here."""
    months = {}
    for m in Q3:
        meta = metadata[m]
        # Verify the same engineering identities as Stage A. Publish only
        # coverage and integrity checks here, never select against Q3 outcomes.
        check = _unit_evidence(m)
        pairs = {}
        for table in TABLES:
            frozen = _frozen_path(table, m)
            corrected = EVAL / _rel(table, m)
            pairs[table] = {
                LEGACY: dict(path=frozen.relative_to(REPO_ROOT).as_posix(),
                             rows=pq.ParquetFile(frozen).metadata.num_rows, **_info(frozen)),
                CORRECTED: dict(path=corrected.relative_to(REPO_ROOT).as_posix(),
                                **meta["outputs"][_rel(table, m)]),
            }
        months[m] = dict(
            pairs=pairs, native_key_sha256=meta["legacy_replay"]["native_key_sha256"],
            sources=meta["sources"], paired_bdu_intervals_after_cut=check["GEN"]["native_rows"],
            independent_gen_rollup=check["independent_gen_rollup"],
            raw_joint_crossings_after_cut=check["crossing_rows"], raw_joint_ties_after_cut=check["tied_rows"],
        )
    _json(EVAL / "manifest.json", dict(
        population="evaluation_only", regions=list(Q3_REGIONS), months=months,
        first_start_nem="2026-07-01 04:00:00", end_exclusive_nem=str(EVAL_END),
        use="Compare delivery starts strictly before 2026-10-01 on both sides. The frozen September "
            "partition retains the trading-day edge. Truncate any run crossing the cutoff. "
            "Never use these three months in fitting, tuning or model selection.",
    ))


AUDIT = EXEC / "target_migration_audit.json"
MANIFEST = EXEC / "stage_0b_manifest.json"
KNOT_CSV = EXEC / "target_migration_by_region_quarter.csv"


def _migration_csv(blocks, evening):
    rows = []
    for level, data in (("blocks", blocks), ("entity_evening_hh", evening)):
        for period, regions in data["migration"].items():
            for region, result in regions.items():
                for price, metrics in result["knots"].items():
                    rows.append(dict(level=level, period=period, region=region, knot=int(price),
                                     matched_battery_cells=result["matched_battery_cells"], **metrics))
    frame = pd.DataFrame(rows)
    _write(KNOT_CSV, frame.to_csv(index=False, lineterminator="\n").encode())
    return dict(**_info(KNOT_CSV), rows=len(frame))


def _analytics_sources():
    from bidstack.layer1 import network_envelopes as network
    files = [
        LOCAL_MOUNTS.gas_daily_csv, LOCAL_MOUNTS.coal_newc_monthly_csv,
        LOCAL_MOUNTS.hydro_tas_xls, LOCAL_MOUNTS.regional_30min_parquet,
        LOCAL_MOUNTS.interconnectors_5min_parquet, network.CAPACITY, network.LEADING,
        ROSTER, LOCKED, SUMMARY, SANDBOX, LOCAL_MOUNTS.offer_inventory_csv, LOCAL_MOUNTS.lgc_quarterly_csv,
        DATA_DIR / "blocks.parquet", DATA_DIR / "diurnal_library.parquet",
        EXECUTION_DIR / "stage_a_freeze.json", Path(__file__).resolve(),
    ]
    files.extend(REPO_ROOT / "bidstack" / name for name in (
        "contracts/roster.py", "contracts/manifest.py", "analytics/diurnal_library.py",
        "analytics/decomposition.py", "layer1/network_envelopes.py", "layer2/contracts.py", "pipeline.py",
    ))
    return {p.relative_to(REPO_ROOT).as_posix(): _info(p) for p in files}


def _storage():
    roots = (DATA_DIR, DATA)
    counts = {p.name: _size(p) for p in roots}
    counts["total_data_bytes"] = sum(counts.values())
    counts["raw_zip_files"] = sum(p.suffix.lower() == ".zip" for root in roots for p in root.rglob("*"))
    counts["reserve_bytes"] = SAFETY_RESERVE_BYTES
    counts["hard_cap_bytes"] = HARD_DISK_CAP_BYTES
    counts["stage_a_bytes"] = _size(STAGE)
    counts["q3_eval_bytes"] = _size(EVAL)
    counts["measured_utc"] = utc_now_iso()
    if counts["total_data_bytes"] + SAFETY_RESERVE_BYTES >= HARD_DISK_CAP_BYTES or counts["raw_zip_files"]:
        raise RuntimeError("Storage or archive constraint failed")
    return counts


def _publish(metadata, frozen, telemetry):
    import platform
    import polars
    import pyarrow

    sources = _analytics_sources()
    stage = _partition_summary(STAGE, MONTHS, metadata)
    sandbox = _partition_summary(EVAL, Q3, metadata)
    _eval_manifest(metadata)
    print("All target grids and source receipts verified", flush=True)
    registration = _registration_audit()
    native = _native_migration(MONTHS)
    print("Reconstructed native BDU keys", native["GEN"]["native_rows"], flush=True)
    gc.collect()
    legacy_analytics = _legacy_analytics()
    print("All v1 blocks and diurnal profiles reproduced exactly", flush=True)
    gc.collect()
    outputs, blocks = _build_analytics()
    gc.collect()
    fleet = _fleet_evidence()
    evening = _paired_half_hours()
    if evening["battery_rows"] != native["independent_gen_rollup"]["entity_evening_hh"]["rows"]:
        raise ValueError("Native and packed evening populations differ")
    outputs[KNOT_CSV.relative_to(REPO_ROOT).as_posix()] = _migration_csv(blocks, evening)
    gc.collect()
    events, days = _events()
    outputs["stage_0b_event_days.parquet"] = days
    if frozen != _check_frozen() or sources != _analytics_sources():
        raise ValueError("Frozen files or analytics inputs changed during reconstruction")
    by_file = {}
    for m, meta in metadata.items():
        root = EVAL if m in Q3 else STAGE
        meta_file = root / "meta" / f"{m}.json"
        by_file[meta_file.relative_to(REPO_ROOT).as_posix()] = _info(meta_file)
        for name, info in meta["outputs"].items():
            by_file[(root / name).relative_to(REPO_ROOT).as_posix()] = info
        proof = EXEC / "source_checks" / f"{m}.json"
        by_file[proof.relative_to(REPO_ROOT).as_posix()] = _info(proof)
    for rel, info in outputs.items():
        name = rel if rel.startswith("execution/") else (DATA / rel).relative_to(REPO_ROOT).as_posix()
        by_file[name] = info
    by_file[BASELINE.relative_to(REPO_ROOT).as_posix()] = _info(BASELINE)
    by_file[(EVAL / "manifest.json").relative_to(REPO_ROOT).as_posix()] = _info(EVAL / "manifest.json")
    audit = {
        "stage": "v25_lean 0B light", "target_basis": CORRECTED, "comparison_basis": LEGACY,
        "status": "paired observed targets, research only", "created_utc": utc_now_iso(),
        "reference": "https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMS_June2024/Bidding_and_Dispatch.htm",
        "edm_5_3": "https://aemo.com.au/-/media/files/market-it-systems/der-guides/emms/"
                   "emms-technical-specification-data-model-v53-april-2024.pdf?la=en#page=78",
        "semantics": [
            "Fixed NEM UTC+10 interval starts. Calendar [2024-08-01, 2026-07-01). "
            "The first trading day starts at 04:00. No filling of the first four hours or native gaps.",
            "Only prices are converted. BDU GEN uses DLF times secondary TLF when present. "
            "LOAD and non-BDU GEN use DLF times primary TLF. No changes to GEN MW caps or completeness.",
            "Raw month audits include the final four-hour trading-day edge. "
            "All target statistics exclude that edge. BDU exposure and realized movement differ.",
            "The locked LOAD table uses ascending prefixes. Corrected willingness uses descending prices. "
            "These bids do not establish cleared demand, charging feasibility or dispatch.",
            "Q3 NSW1 and QLD1 are hash-verified local evaluation extracts. No fit, model choice, "
            "calibration, block target or event count uses these months.",
            "Published hashes and observed legacy labels were verified. This is not a byte replay of "
            "the entire v1 forecasting service or a promotion. Unavailable receipt history limits as-of claims.",
        ],
        "stage_a": stage, "q3_2026_eval": sandbox, "immutable_v1": frozen,
        "legacy_aggregate_replay": legacy_analytics,
        "registration": registration, "fleet": fleet, "native_bdu": native,
        "blocks": blocks, "entity_evening_hh": evening, "tight_days": events,
        "storage": _storage(), "manifest": MANIFEST.relative_to(REPO_ROOT).as_posix(),
    }
    _json(AUDIT, audit)
    by_file[AUDIT.relative_to(REPO_ROOT).as_posix()] = _info(AUDIT)
    manifest = dict(
        protocol="v25_lean_stage_0b_light", created_utc=utc_now_iso(),
        python=platform.python_version(), implementation=sys.implementation.name,
        pandas=pd.__version__, numpy=np.__version__, packed_mw_columns=MW,
        polars=polars.__version__, pyarrow=pyarrow.__version__,
        frozen=frozen, parser=metadata[MONTHS[0]]["dependencies"],
        parser_sha256=metadata[MONTHS[0]]["parser_sha256"], inputs=sources, outputs=by_file,
        monthly_sources={m: item["sources"] for m, item in metadata.items()},
        telemetry={**{m: item["resource_telemetry"] for m, item in metadata.items()}, "analytics": telemetry()},
        storage=audit["storage"], monthly_receipt_policy="Stage A archive bytes and SHA-256 must match v1. "
                 "Regional Q3 Parquet SHA-256 must match both its receipt and the v1 sandbox manifest.",
    )
    _json(MANIFEST, manifest)
    _write(MANIFEST.with_suffix(".sha256"), f"{sha256_file(MANIFEST)}  {MANIFEST.name}\n".encode())
    return audit


def verify_manifest():
    """Independently re-read every output, dependency and protected v1 byte digest."""
    if MANIFEST.with_suffix(".sha256").read_text().split()[0] != sha256_file(MANIFEST):
        raise ValueError("Stage 0B manifest hash drift")
    manifest = _read(MANIFEST)
    if manifest["inputs"] != _analytics_sources() or manifest["parser"] != _parser_inputs():
        raise ValueError("Stage 0B dependency drift")
    if manifest["frozen"] != _check_frozen():
        raise ValueError("Frozen source drift")
    for rel, expected in manifest["outputs"].items():
        p = _safe(REPO_ROOT / rel)
        if _info(p) != {k: expected[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Published output drift: {p}")
        if p.suffix == ".parquet" and pq.ParquetFile(p).metadata.num_rows != expected["rows"]:
            raise ValueError(f"Published row count drift: {p}")
    if _storage()["raw_zip_files"] or any(DATA.rglob("*.partial")):
        raise ValueError("Unfinished target artifacts")
    result = _read(AUDIT)
    print("Stage 0B integrity verified", len(manifest["outputs"]), "files", flush=True)
    return result


def ingest(months, *, verify_only=False, audit_only=False, publish=False):
    telemetry = _bounded_process()
    with _writer():
        frozen = _check_frozen()
        metadata = {}
        for month in months:
            status = EXEC / "stage_0b_status.json"
            summary = dict(pid=os.getpid(), month=month, started=utc_now_iso())
            _json(status, dict(**summary, state="running"))
            try:
                metadata[month] = rebuild_month(month, telemetry, verify_only=verify_only or audit_only)
            except BaseException as error:
                failure = dict(**summary, state="failed", error=str(error)[:8000])
                _json(status, failure)
                _json(EXEC / "failures" / f"{month}_{os.getpid()}.json", failure)
                raise
            _json(status, dict(**summary, state="verified", resources=telemetry()))
            gc.collect()
        if not publish:
            _check_frozen()
            return
        if set(metadata) != set(MONTHS + Q3):
            raise ValueError("Publication requires every Stage A and Q3 checkpoint")
        try:
            _json(status, dict(state="checking" if verify_only else "aggregating", pid=os.getpid()))
            if not verify_only:
                _publish(metadata, frozen, telemetry)
            audit = verify_manifest()
            _json(status, dict(state="verified", months=len(metadata), timestamp=utc_now_iso(),
                               resources=telemetry(), manifest_sha256=sha256_file(MANIFEST)))
            return audit
        except BaseException as exc:
            _json(status, dict(state="failed", stage="analytics", error=str(exc)[:5000], pid=os.getpid()))
            raise


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--months", nargs="+", choices=MONTHS + Q3, help="Checkpoint selected months only")
    mode = args.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="Verify without rebuilding any labels")
    mode.add_argument("--audit-only", action="store_true", help="Rebuild aggregates from all checked partitions")
    options = args.parse_args()
    if options.months and options.audit_only:
        args.error("--audit-only requires the complete calendar")
    ingest(options.months or MONTHS + Q3, verify_only=options.verify_only,
           audit_only=options.audit_only, publish=not options.months)


if __name__ == "__main__":
    main()
