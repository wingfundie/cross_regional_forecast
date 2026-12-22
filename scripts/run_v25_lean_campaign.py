"""Reproducible, isolated Stage A v25_lean research campaign.

Run from the checkout root with python scripts/run_v25_lean_campaign.py all.
Each stage verifies its predecessors. 'rolling' resumes by validated score cell.
'results', 'boundary', 'forward', 'report' and 'verify' can be run separately.
The boundary command first seals forecasts, then opens the regional outcomes.
No CLI options accept target paths, hyperparameters, holdout dates or LP flags.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import gc
from hashlib import sha256
from importlib import metadata
import io
import itertools
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["NUMBA_NUM_THREADS"] = "2"
os.environ["NUMBA_CACHE_DIR"] = str(ROOT / "execution" / "bidstack_v25_lean" / "numba_cache")

import numpy as np
import pandas as pd
import pyarrow as pa

from bidstack import pipeline, promotion
from bidstack.config import LOCAL_MOUNTS, NEM_REGIONS, RRN_PRICE_KNOTS
from bidstack.contracts.manifest import sha256_file, utc_now_iso
from bidstack.ingest import stage_a_v25_rebuild as rebuild
from bidstack.layer2.contracts import ID_COLS, Q_COLS, nem_time, nem_series
from bidstack.layer2.v25_lean import B1_STEPS, ROUTES
from bidstack.layer3 import engine
from bidstack.validation import v25_lean_campaign as v
from bidstack.validation.folds import rolling_folds

pa.set_cpu_count(2)
pa.set_io_thread_count(2)
D, E = v.DATA, v.EXECUTION
R = ROOT / "reports" / "bidstack_v25_lean"
V1, OLD = pipeline.D, pipeline.E
BASES = ("v2_corrected", "v1_legacy")
FOLDS = list(rolling_folds(include_diagnostic=False))
REGIONS = list(NEM_REGIONS)
B4 = engine.BLOCKS[3]
QUARTERS = ("FY26Q2", "FY26Q3", "FY26Q4")
END = pd.Timestamp("2026-07-01")
SEED, FORWARD_SEED = 472, 42
CENTRES = ("B1_v25", "C1_structural", "B2_hybrid", "B2_hybrid_B3")
RESIDUAL = "C1_residual"
RUN_START = time.perf_counter()
PENDING = 450_000_000
LIMIT = 3_500_000_000
HARD = 5_000_000_000
PROTOCOL = dict(
    name="v25_lean_paired_stage_a_r1", tiers=list(BASES),
    research_only=True, strict_receipts=False, historical_confirmation=False,
    mode_A="One conditional point path with observed demand, resource budgets, fuel and block ceilings.",
    mode_B="Retrospective delivery-date fleet and archived coherent demand, availability and VRE draws. Receipts unverified.",
    units="RRN MW, UTC+10, half-hour starts internally. Calendar dates are NEM delivery dates.",
    origins="Inclusive training start 2024-08-01, strictly before quarter start minus lead. No FY26Q1.",
    quarters=list(QUARTERS), regions=REGIONS, leads=[90, 1], routes=list(ROUTES),
    margin="Regional available Q300 less demand, 15:00–21:00 NEM. No transfers, SOC, Raise or LP.",
    windows=list(v.WINDOWS), alarm=0.5, knots=list(RRN_PRICE_KNOTS),
    estimands=dict(evening="16–21 h hourly MAE at 0/100/300", boundary="15–16 h HH MAE at 0/100/300",
                   tightest="Actual minimum across 12 HH, equal day weight, mean over all ties within 1e-9 MW",
                   solar="09–16 h hourly MAE at -50/-15/0", peg="09–16 h submitted VRE peg MW",
                   mse="Median of path-level B4 block offers at 0/100/300, squared against block labels"),
    paired_controls="Same driver schedule and capacity evidence across bases. Rescore v1 estimates on v2 outcomes before refitting.",
    laws=dict(conditional=1, daily=5, enumerated=35, coherent=50,
              pilot="FY26Q4 T-90, deterministic B1 stale daily and dated coherent B1_v25. Nested prefixes 5/50/200/400."),
    scaling="Five daily draws with fleet_scaling_ablation and coherent 50 on identical B1_legacy keys. A unchanged.",
    seed=SEED, forward_seed=FORWARD_SEED, tree_seed=17, bootstrap_seed=0, bootstrap_draws=2000,
    projection=dict(sigma_lgc=3.0, repricing="tiered", b3_blend=1.0, exact_ten_band=False),
    split="180 initial days, then 60 selection, 45 calibration, 30 alerts with lead embargoes. No borrowing.",
    oof=dict(centres=list(CENTRES), intensities=[0, 0.5, 1], residual="opt-in 60-day OOF, diagnostic only",
             calibration="Marginal only. Same origin, model, law, intensity and path count. 1 MW floor, at least 30 days.",
             event_recalibration="Withheld. Fixed threshold and raw probability only."),
    primary="Matched Mode B, dated coherent 50, intensity zero. Equal quarter mean L=(evening+tightest)/2.",
    selection=dict(baseline="B1_legacy", incumbent="B1_v25", primary_challenger="C1_structural",
                   competitors=list(CENTRES[1:]), diagnostic_controls="All ablations including C1_residual are reported separately.",
                   rules="Both controls, all promote_v25 guards, pooled and lead-specific coverage, no event bypass. Min L then declared order. Default B1_v25 is an unqualified research fallback.",
                   confirmation="One-sided quarter sign test including ties as nonwins, Holm by target basis. No live promotion."),
    boundary=dict(origin="2026-07-01", scope="NSW1 and QLD1 only. Previously inspected calendar Q3, permanently excluded.",
                  design="Same five seed-472 v1 donor days per delivery, v1 short routes vs final sealed v25 short routes, supported dated capacity. Daily B4 only.",
                  decomposition="Path-mean error by entity. Zero capacity uses share zero and separate entry/exit totals."),
    forward=dict(quarter="2027Q1", lead=90, paths=200, intensity=0, outage="ER01 0 MW",
                 start_nem="2027-02-01", end_exclusive_nem="2027-02-22", heat_c=3,
                 heat_regions=["NSW1", "QLD1", "SA1"], gas={"QLD1":18, "NSW1":20, "VIC1":20, "SA1":20},
                 lgc=25, attribution="Exact 32 subsets on resource-limited evening depth and algebraic tight days"),
    include_lp_dispatch=False, storage_stop_bytes=LIMIT, hard_cap_bytes=HARD,
)


def ensure(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def rel(path):
    return Path(path).relative_to(ROOT).as_posix()


def encoded(value):
    def default(obj):
        if isinstance(obj, np.generic):
            return obj.item()
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (pd.Timestamp, Path)):
            return str(obj)
        raise TypeError(type(obj))
    return (json.dumps(value, default=default, ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + "\n").encode("utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(value):
    return sha256(encoded(value)).hexdigest()


def sha_frame(frame):
    return sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes()).hexdigest()


def env_info():
    versions = {}
    for p in ("pandas", "numpy", "numba", "llvmlite", "scipy", "scikit-learn", "lightgbm",
              "joblib", "pyarrow", "pydantic", "polars", "psutil", "highspy", "pytest",
              "pywin32", "holidays", "playwright", "duckdb", "tzdata"):
        try:
            versions[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            versions[p] = None
    return dict(python=sys.version, executable=sys.executable, os=platform.platform(),
                cpu=platform.processor(), packages=versions, arrow_cpu_threads=pa.cpu_count(),
                arrow_io_threads=pa.io_thread_count(), threads={k:os.environ.get(k) for k in
                ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMBA_NUM_THREADS")})


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8").strip()


def isolation():
    ensure(rebuild.BASELINE.is_file(), "Frozen inventory missing")
    frozen = rebuild._check_frozen()
    ensure(frozen["file_count"] == 380, "Unknown baseline")
    return dict(**frozen, v1_files=379, locked_configs=1, comparison="SHA-256, byte size, nanosecond mtime, exact inventory")


def git_checks():
    diffs = {p:git("diff", "--name-only", "--", p) for p in ["bidstack/layer25/", "nemic/"]}
    ensure(not any(diffs.values()), "Unexpected protected code changes")
    return dict(head=git("rev-parse", "HEAD"), branch=git("branch", "--show-current"), diff_name_only=diffs)


def storage():
    sizes = {rel(p):rebuild._size(p) for p in (V1, D, ROOT/"execution", ROOT/"reports", E, R, OLD, pipeline.REPORT)}
    core = sizes[rel(V1)] + sizes[rel(D)]
    return dict(bytes=sizes, data_bytes=core,
                requested_bytes=core + sizes[rel(E)] + sizes[rel(R)],
                all_bidstack_bytes=core + sum(sizes[rel(p)] for p in (E, R, OLD, pipeline.REPORT)),
                broad_bytes=core + sizes["execution"] + sizes["reports"],
                stop_before_bytes=LIMIT, ceiling_bytes=HARD)


class Budget:
    """Reserve against the broad count, including unrelated reports, before writes."""
    def __init__(self):
        self.peak = 0
        self.rest = None
        self.since = 0

    def reserve(self, pending, label="artifact", *, fresh=False):
        ensure(pending >= 0, "negative reservation")
        if fresh or self.rest is None or time.monotonic() - self.since > 30:
            self.rest = storage()["broad_bytes"]
            self.since = time.monotonic()
        proposed = self.rest + pending
        self.peak = max(self.peak, proposed)
        ensure(proposed < LIMIT and proposed + PENDING < HARD and
               shutil.disk_usage(ROOT).free > pending + PENDING, f"Storage stop before {label} ({proposed} bytes)")
        self.rest = proposed


budget = Budget()


def safe(path):
    path = promotion.guard_v25_path(path)
    ensure(any(path.is_relative_to(r) for r in (D, E, R)), "Output outside Wave 3 roots")
    return path


def write(path, data, *, locked=False):
    path = safe(path)
    if path.exists() and (locked or path.read_bytes() == data):
        ensure(path.read_bytes() == data, f"Sealed evidence changed {path}")
        return path
    budget.reserve(len(data), path.name)
    old = path.stat().st_size if path.exists() else 0
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = safe(path.with_name(path.name + ".partial"))
    with tmp.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)
    budget.rest -= old
    return path


def put(path, value, *, locked=False):
    return write(path, encoded(value), locked=locked)


def table(path, rows, sep=","):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    return write(path, frame.to_csv(index=False, sep=sep, lineterminator="\n").encode("utf-8"))


def parquet(path, frame):
    buffer = io.BytesIO()
    frame.to_parquet(buffer, index=False, compression="zstd")
    return write(path, buffer.getvalue(), locked=True)


def hashes(paths):
    return {rel(p):sha256_file(p) for p in sorted(set(paths))}


def event(state, stage, **more):
    record = dict(utc=utc_now_iso(), pid=os.getpid(), state=state, stage=stage,
                  elapsed_s=round(time.perf_counter()-RUN_START, 3), **more)
    entry = (json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False)+"\n").encode()
    ledger = safe(E/"campaign_ledger.jsonl")
    budget.reserve(len(entry), "ledger")
    with ledger.open("ab") as stream:
        stream.write(entry)
    put(E/"campaign_status.json", record)
    print(record["utc"], state, stage, json.dumps(more, default=str)[:340], flush=True)


@contextmanager
def writer():
    safe(E/"campaign.lock").parent.mkdir(parents=True, exist_ok=True)
    with (E/"campaign.lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@contextmanager
def no_dispatch():
    """Hard failures for constructors, native HiGHS, wrappers and the network screen."""
    import highspy
    import scipy.optimize
    from bidstack.layer25 import coupled_lp, bess_soc
    guards = {}
    def forbidden(name):
        guards[name] = 0
        def stop(*args, **kwargs):
            guards[name] += 1
            raise RuntimeError(f"Forbidden solver call {name}")
        return stop
    with ExitStack() as stack:
        for obj, attr in [(coupled_lp.CoupledLP, "__init__"), (coupled_lp, "CoupledLP"),
                          (bess_soc, "clear_storage"), (scipy.optimize, "linprog"),
                          (highspy.Highs, "run"), (highspy, "Highs"),
                          (engine.Fleet, "dispatch"), (engine, "fast_margin")]:
            label = obj.__name__ + "." + attr
            stack.enter_context(patch.object(obj, attr, forbidden(label)))
        yield guards
        ensure(not any(guards.values()), "Dispatch isolation failed")


def deny_frozen_writes(name, args):
    if name == "open":
        if not (args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC)):
            return
        paths = args[:1]
    elif name in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.utime", "os.rename", "os.link"):
        paths = args[:2] if name in ("os.rename", "os.link") else args[:1]
    else:
        return
    for path in paths:
        if isinstance(path, (str, bytes, os.PathLike)):
            dest = Path(os.fsdecode(path)).resolve()
            if any(dest.is_relative_to(r) for r in rebuild.FROZEN_ROOTS):
                raise PermissionError(f"Frozen write {dest}")


def deps(git_info):
    manifest = E/"stage_0b_manifest.json"
    ensure(sha256_file(manifest) == manifest.with_suffix(".sha256").read_text().split()[0],
           "Stage 0B index changed")
    code = sorted((ROOT/"bidstack").rglob("*.py"))
    config = sorted(p for p in (ROOT/"configs/bidstack").rglob("*") if p.is_file())
    sources = [manifest, rebuild.BASELINE, OLD/"stage_a_freeze.json", OLD/"rolling_scores.csv",
               V1/"blocks.parquet", D/"blocks.parquet", LOCAL_MOUNTS.regional_30min_parquet]
    for month in pipeline.MONTHS:
        meta = D/"stage_a/meta"/f"{month}.json"
        sources.append(meta)
        for folder in ("entity_hourly", "entity_evening_hh", "vre_lgc_hourly", "unit_daily_activity"):
            p = D/"stage_a"/folder/f"{month}.parquet"
            ensure(sha256_file(p) == read(meta)["outputs"][f"{folder}/{month}.parquet"]["sha256"],
                   f"Stage A input drift {p}")
            sources.append(p)
            if folder != "unit_daily_activity":
                sources.append(V1/"stage_a"/folder/p.name)
    script = Path(__file__).read_bytes().replace(b"\r\n", b"\n").split(b"\n# END OF ROLLING CODE\n")[0]
    return dict(git=git_info, environment=env_info(), code=hashes(code+config),
                rolling_script_sha256=sha256(script).hexdigest(), inputs=hashes(sources),
                protocol_sha256=digest(PROTOCOL))


def checkpoint(path, key, action, telemetry):
    """Resume only a completed, digest-matched atomic result."""
    side = path.with_suffix(".sha256")
    if path.exists() and side.exists():
        ensure(sha256_file(path) == side.read_text().strip(), f"Checkpoint drift {path}")
        cell = read(path)
        ensure(cell["dependency_id"] == key, f"Stale cell {path.name}")
        return cell["value"]
    event("active", path.stem, checkpoint=rel(path), resources=telemetry())
    started = time.perf_counter()
    result = action()
    seconds = round(time.perf_counter()-started, 4)
    put(path, dict(dependency_id=key, runtime_s=seconds, resources=telemetry(), value=result))
    write(side, (sha256_file(path)+"\n").encode())
    event("completed", path.stem, runtime_s=seconds, checkpoint=rel(path), sha256=sha256_file(path), resources=telemetry())
    return result


def legacy_data(regional, dependencies):
    """Exact decoded v1 labels, discarding the June trading-month calendar spill."""
    source = digest({p:h for p,h in dependencies["inputs"].items()
                     if p.startswith("data/bidstack_v1/") or p == rel(LOCAL_MOUNTS.regional_30min_parquet)})
    blocks = pd.read_parquet(V1/"blocks.parquet")
    panels = []
    for table_name, field in (("entity_hourly", "hour_start"),
                              ("entity_evening_hh", "evening_hh_start"), ("vre_lgc_hourly", "hour_start")):
        files = [V1/"stage_a"/table_name/f"{m}.parquet" for m in pipeline.MONTHS]
        x = pd.read_parquet(files, filters=[(field, "<", END)])
        x[field] = nem_series(x[field])
        x["calendar_date"] = x[field].dt.normalize()
        if table_name.startswith("entity"):
            for c in engine.MW:
                x[c] = x.pop(c+"_u16").astype("float32") * 0.5
            x = x[[field, "intervals", *ID_COLS[1:], *engine.MW]]
        ensure(not x.duplicated(["model_entity", field]).any(), "Duplicate legacy slot")
        for c in x.select_dtypes(include="object"):
            x[c] = x[c].astype("category")
        panels.append(x)
    return v.StageAData(blocks, *panels, regional, source)


def compare_inputs(old, new):
    """Prove every non-price field, ceiling and active key agrees before scoring."""
    audit = {}
    for attr, keys in (("blocks", ["calendar_date","model_entity","block_id"]),
                       ("hourly", ["hour_start","model_entity"]),
                       ("evening_hh", ["evening_hh_start","model_entity"]),
                       ("vre_hourly", ["hour_start","model_entity"])):
        a, b = getattr(old, attr), getattr(new, attr)
        ensure(len(a) == len(b) and len(a) > 0, f"Unpaired {attr}")
        for panel in (a,b):
            ensure(panel.calendar_date.between(v.START, END, inclusive="left").all() and
                   not panel.duplicated(keys).any(), f"Calendar or active-key violation {attr}")
        control = sorted(set(a.columns)-set(Q_COLS))
        ensure(set(a.columns) == set(b.columns), f"Schema mismatch {attr}")
        def ordered_hash(frame, cols):
            idx = frame[keys].sort_values(keys).index
            per_field = {c:sha_frame(frame.loc[idx,c]) for c in cols}
            return per_field
        ha, hb = ordered_hash(a,control), ordered_hash(b,control)
        ensure(ha == hb, f"Unpaired drivers or active keys {attr} {[k for k in ha if ha[k] != hb[k]]}")
        audit[attr] = dict(rows=len(a), key_hash=digest({k:ha[k] for k in keys}),
                           common_fields_sha256=digest(ha), common_fields=control,
                           unmatched_old=0, unmatched_new=0)
    return audit


def target_panel(data, days):
    actual = v._observed(data, days)
    group = data.blocks[data.blocks.calendar_date.isin(days) & data.blocks.block_id.eq(B4)]
    index = pd.MultiIndex.from_product([days, REGIONS])
    target = group.groupby(["calendar_date","region_id"], observed=True)[["q_0","q_100","q_300"]].sum().reindex(index)
    ensure(np.isfinite(target.to_numpy()).all(), "Missing block target")
    actual.block = target.to_numpy().reshape(len(days), 5, 3)
    ensure(np.allclose(actual.hours[:,16:21].mean(1)[:,v.PEAK].swapaxes(-2,-1),
                       actual.block, rtol=0, atol=1e-7), "Nonmatching B4 observation")
    return actual


def longest_spell(days):
    return max((sum(1 for _ in grp) for flag,grp in itertools.groupby(days) if flag), default=0)


def scores(actual, panel, days, route, lead, cal=None):
    out = {}
    for j,region in enumerate(REGIONS):
        row = v._score_region(actual, panel, days, j, route, lead, cal)
        blocks = panel.hours[:,:,16:21,:,j].mean(2)[:,:,v.PEAK]
        diff = np.median(blocks, axis=0) - actual.block[:,j]
        row.update(b4_mse=float(np.mean(diff**2)), b4_bias=float(diff.mean()),
                   b4_mae=float(np.mean(abs(diff))), b4_n=int(diff.size))
        raw = panel.hours[:,:,:,:10,j]
        y = actual.hours[:,:,:10,j]
        lo, med, hi = np.quantile(raw, [0.1,0.5,0.9], axis=0)
        error = med-y
        row.update(hourly_mae=float(abs(error).mean()), hourly_rmse=float(np.sqrt((error**2).mean())),
                   signed_hourly_mw=float(error.mean()), nmae=float(abs(error).sum()/y.sum()),
                   mae_by_knot=abs(error).mean((0,1)).tolist(),
                   pinball=[float(np.maximum(q*(y-x), (q-1)*(y-x)).mean()) for q,x in zip((.1,.5,.9),(lo,med,hi))],
                   median_below=float((y<med).mean()), median_ties=float((y==med).mean()),
                   overnight_75=float(abs(error[:,:6,5]).mean()),
                   thermal_50_75_100=abs(error[:,:,4:7]).mean((0,1)).tolist())
        hh_error = abs(np.median(panel.scan[...,j],axis=0) - actual.scan[...,j])[:,:,v.PEAK].mean(-1)
        row["tight_weighted_mae"] = float(np.average(hh_error, weights=1+(actual.margin[...,j]<1000).astype(float)))
        for window,(start,end) in v.WINDOWS.items():
            a = actual.margin[:,start-30:end-30,j].min(1)
            z = panel.margin[:,:,start-30:end-30,j].min(2)
            events = row["events"][window]
            p = np.array(events["probability"])
            y_event = a < 0
            counts = (z<0).sum(1)
            events.update(observed_flags=y_event.astype(int).tolist(),
                          max_observed_spell=longest_spell(y_event), max_alarm_spell=longest_spell(p>=.5),
                          mean_actual_deficit=float(np.maximum(-a,0).mean()),
                          mean_predicted_deficit=float(np.maximum(-z,0).mean()),
                          count_quantiles=np.quantile(counts,[.1,.5,.9]).tolist())
        out[region] = row
    return out


def path_design(data, days, origin, law, n, stem):
    plan = v.path_plan(data.blocks, days, origin, n_paths=n, seed=SEED, law=law)
    ensure(len(plan)==len(days)*n and plan.donor.max()<nem_time(origin), "Donor support mismatch")
    if law=="enumerated":
        ensure(plan.groupby("calendar_date").donor.nunique().eq(35).all(), "Nonexhaustive support")
    if law=="coherent":
        spells = plan.groupby(["path_id","spell_id"])
        ensure(spells.size().between(3,5).all() and
               spells.donor.diff().dropna().eq(v.DAY).all(), "Broken coherent donor spell")
    name = E/"path_plan"/f"{stem}_{law}_{n}.parquet"
    parquet(name, plan)
    return plan


def packed_plan(drivers, days, route):
    """Index repeated deterministic atoms. Every representative is a real path-day.

    The class key covers all non-donor predictor attributes, dated fleet metadata,
    calendar features and lift season. Donor ID fixes demand, resources and capacity.
    Never merge paths for B2 or for a stochastic innovation. Keep the actual path
    plan for scoring, including the contemporaneous regional and multi-day order.
    """
    from copy import copy
    plan = drivers.plan
    n, d = len(plan)//len(days), len(days)
    ensure(np.array_equal(plan.path_id.to_numpy().reshape(n,d),np.broadcast_to(np.arange(n)[:,None],(n,d)))
           and np.array_equal(plan.calendar_date.to_numpy().reshape(n,d),np.tile(days,(n,1))),
           "Noncanonical plan")
    by_day = drivers.fleet.groupby("calendar_date", observed=True)
    donor = plan.donor.to_numpy().reshape(n,d)
    groups = {}
    for j,day in enumerate(days):
        fleet = by_day.get_group(day).sort_values("model_entity").drop(columns="calendar_date")
        sig = (sha_frame(fleet),day.year,day.quarter,day.weekday()<5,day.month%12//3)
        if route == RESIDUAL:
            sig += (day.weekday(),day.month)
        groups.setdefault(sig,[]).append(j)
    positions = [[] for _ in range(d)]
    source_i = np.empty((n,d),dtype=int)
    source_j = np.empty_like(source_i)
    for group in groups.values():
        hits = {}
        for j in group:
            for i in range(n):
                hits.setdefault(donor[i,j],[]).append((i,j))
        for _,pairs in sorted(hits.items(),key=lambda kv:len(kv[1])):
            i,j = min(pairs,key=lambda ij:len(positions[ij[1]]))
            ids = np.array(pairs).T
            source_i[ids[0],ids[1]] = len(positions[j])
            source_j[ids[0],ids[1]] = j
            positions[j].append(i*d+j)
    used = sum(map(len,positions))
    n_full = max(map(len,positions))
    selected = np.broadcast_to(np.arange(d),(n_full,d)).copy()
    for j, rows in enumerate(positions):
        selected[:len(rows),j] = rows
    packed = copy(drivers)
    packed.plan = plan.iloc[selected.ravel()].reset_index(drop=True)
    packed.plan["path_id"] = np.repeat(np.arange(n_full),d)
    ensure(np.array_equal(packed.plan.donor.to_numpy().reshape(n_full,d)[source_i,source_j],donor),
           "Lost donor-day identity")
    return packed,(source_i,source_j),used


_RAW_ENSEMBLE = v._ensemble


def sampled_ensemble(data,model,days,route,drivers,*,detail=None,**kwargs):
    """Return the full path tensor. Check two complete paths without any reuse."""
    use = (drivers is not None and len(drivers.plan)>=len(days)*35 and not kwargs["intensity"]
           and route in (*B1_STEPS,"B1_legacy_cap","C1_parent","C1_fuel","C1_structural",RESIDUAL))
    if not use:
        return _RAW_ENSEMBLE(data,model,days,route,drivers,**kwargs)
    from copy import copy
    packed, ij, used = packed_plan(drivers,days,route)
    n, d = ij[0].shape
    if len(packed.plan) >= len(drivers.plan):
        return _RAW_ENSEMBLE(data,model,days,route,drivers,**kwargs)
    daily = []
    orig_frame = packed.frame
    def observe(*args,**options):
        x = orig_frame(*args,**options)
        extra = x.assign(fallback_mw=x.maxavail_mw.where(x.capacity_fallback,0), count=1)
        daily.append(extra.groupby("calendar_date",observed=True)[
            ["count","registered_mw","active_mw","unsupported_mw","fallback_mw","capacity_fallback"]
        ].sum().reindex(days).to_numpy(float))
        return x
    packed.frame = observe
    ensemble, audit = _RAW_ENSEMBLE(data,model,days,route,packed,**kwargs)
    metrics = np.stack(daily)[ij]
    audit.update(active_rows=int(metrics[...,0].sum()),capacity_fallback_rows=int(metrics[...,5].sum()),
                 distinct_driver_days=used, evaluated_driver_days=len(packed.plan), path_days=n*d,
                 verified_original_paths=[0,n-1])
    if detail is not None:
        detail.clear()
        for i,values in enumerate(metrics.mean(1)/5):
            detail.append(dict(path=i,registered_mw=values[1],supported_mw=values[2],
                               unsupported_mw=values[3],mean_fallback_mw=values[4]))
    full = v._Panel(*(getattr(ensemble,field)[ij] for field in ("hours","scan","peg","margin")))
    original = copy(drivers)
    original.plan = drivers.plan[drivers.plan.path_id.isin([0,n-1])].reset_index(drop=True)
    check,_ = _RAW_ENSEMBLE(data,model,days,route,original,**kwargs)
    if detail is not None:
        del detail[n:]
    for field in ("hours","scan","peg","margin"):
        ensure(np.array_equal(getattr(full,field)[[0,n-1]],getattr(check,field)),
               f"Deterministic replay mismatch {route}, {field}")
    return full,audit



def score_cell(data, model, fold, actual, alt, drivers, route, dated, intensity,
               calibration, basis, pilot, plan, cell_id, telemetry):
    """Stream with Wave 2's ensemble, shared slot kernel and scorer. Only save regional reductions."""
    days = pd.date_range(nem_time(fold.test_start), nem_time(fold.test_end), inclusive="left")
    law = "conditional" if plan is None else plan.law.iat[0]
    n = 1 if plan is None else int(plan.path_id.nunique())
    cal = None
    cal_audit = None
    if calibration:
        with patch.object(v,"_ensemble",sampled_ensemble):
            cal = v.calibrate_fold(data, model, route, n_paths=n, seed=SEED, intensity=intensity)
        ensure((cal is not None) == model.audit["split_qualified"], "Calibration qualification mismatch")
        if cal is not None:
            ensure(cal.design == v._calibration_design(data, route, n, SEED, law, dated,
                                                       intensity, "tiered", 1.0), "Calibration from wrong ensemble")
            cal_audit = dict(design=cal.design, fit_days=cal.fit_days, floor=cal.floor,
                             tables=[dict(keys=keys, rows=tab.rename("q").reset_index().to_dict(orient="records"))
                                     for keys,tab in cal.tables])
    detail = []
    original = v.evaluate_path
    def audited(*args, **kwargs):
        # Observe the actual driver sequence and keyed draws. Never change a model input.
        path = original(*args, **kwargs)
        info = path.audit
        frame = args[1]
        item = dict(path=int(frame.path_id.iloc[0]))
        if "donors" in info:
            item["donor"] = info["donors"].donor_date.dt.strftime("%Y-%m-%d").fillna("").tolist()
        if info.get("error_draws"):
            item["errors"] = info["error_draws"][route]
        if "active_mw" in frame:
            item.update(registered_mw=float(frame.registered_mw.sum()/5/len(days)),
                        supported_mw=float(frame.active_mw.sum()/5/len(days)),
                        unsupported_mw=float(frame.unsupported_mw.sum()/5/len(days)),
                        mean_fallback_mw=float(frame.loc[frame.capacity_fallback,"maxavail_mw"].sum()/5/len(days)))
        detail.append(item)
        if len(detail)%50==0 and n>50:
            event("active", cell_id, paths_complete=len(detail), paths=n, resources=telemetry())
        return path
    with patch.object(v, "evaluate_path", audited):
        panel, audit = sampled_ensemble(data, model, days, route, drivers, seed=SEED,
                                      use_dated_fleet_scaling=dated, intensity=intensity, detail=detail)
    ensure(len(detail)==n and len(panel.hours)==n, "Incomplete path set")
    active_plan = plan
    extracts = {}
    if law=="enumerated":
        prefixes = (5,50,200,400) if pilot else (5,)
        sample = v._resample_enumeration(panel, plan, data.blocks, days, model.origin, SEED, prefixes)
        draws = v.path_plan(data.blocks, days, model.origin, n_paths=max(prefixes), seed=SEED, law="daily")
        for count in prefixes:
            sub = v._subset(sample, count)
            extracts[f"daily_{count}"] = dict(paths=count, law="daily", path_plan_sha256=sha_frame(draws[draws.path_id<count]),
                    scores=scores(actual,sub,days,route,fold.lead_days),
                    target_only=scores(alt,sub,days,route,fold.lead_days) if alt is not None and count==5 else None)
        del sub, sample
    if law=="coherent" and pilot:
        for count in (5,50,200):
            sub = v._subset(panel,count)
            extracts[f"coherent_{count}"] = dict(paths=count, law=law, path_plan_sha256=sha_frame(plan[plan.path_id<count]),
                    scores=scores(actual,sub,days,route,fold.lead_days),
                    target_only=scores(alt,sub,days,route,fold.lead_days) if alt is not None and count==50 else None)
    primary = scores(actual,panel,days,route,fold.lead_days,cal)
    if fold.mode=="A" and route=="B1_v25" and basis=="v2_corrected":
        replay = v.evaluate_fold(data,fold,routes=(route,),model=model,seed=SEED)
        for r,reference in replay["scores"][route].items():
            for k in ("evening","tightest","tightest_first","boundary","solar","lgc","raw"):
                ensure(primary[r][k]==reference[k], f"Shared evaluator disagreement {r}/{k}")
            for w in v.WINDOWS:
                ensure(all(primary[r]["events"][w][k]==val for k,val in reference["events"][w].items()),
                       "Shared risk score disagreement")
        audit["evaluate_fold_replay_verified"] = True
    swap = scores(alt,panel,days,route,fold.lead_days) if alt is not None and not pilot else None
    result = dict(quarter=fold.quarter, mode=fold.mode, lead=fold.lead_days, diagnostic=False,
                  origin=str(model.origin), train_last=str(model.last), source_sha256=data.source_sha256,
                  basis=basis, route=route, law=law, paths=n, seed=SEED, intensity=intensity,
                  use_dated_fleet_scaling=dated if drivers is not None else None,
                  margin_mode="algebraic", lp_dispatch_enabled=False, strict_receipts=False,
                  fit=model.audit, audit=audit, path_detail=detail, calibration=cal_audit,
                  path_plan_sha256=sha_frame(active_plan) if active_plan is not None else None,
                  latest_driver=str(plan.donor.max()) if plan is not None else None,
                  scores=primary, target_only=swap, extracts=extracts)
    ensure(model.last < model.origin and model.last < END, "Date embargo failed")
    return result


def cells_for(fold):
    """Freeze each comparison before accessing any evaluation outcomes."""
    routes = [r for r in ROUTES if r != RESIDUAL or fold.lead_days==1]
    if fold.mode == "A":
        return [("conditional",1,route,False,0.0,False,False) for route in routes]
    pilot = fold.quarter=="FY26Q4" and fold.lead_days==90
    cells = [("enumerated",35,"B1_legacy",False,0.0,False,pilot),
             ("daily",5,"B1_legacy",True,0.0,False,False),
             ("daily",5,"B1_v25",True,0.0,False,False),
             ("coherent",50,"B1_legacy",False,0.0,False,False)]
    for route in routes:
        nested = pilot and route=="B1_v25"
        cells.append(("coherent",400 if nested else 50,route,True,0.0,
                      route in (*CENTRES,RESIDUAL) and not nested, nested))
    if fold.lead_days==1:
        cells.extend(("coherent",50,route,True,lam,True,False) for route in CENTRES for lam in (0.5,1.0))
    return cells


def cell_name(fold, spec):
    law, n, route, dated, intensity, _, _ = spec
    return f"{fold.mode}_{law}_{n}_{route}_{int(dated)}_{int(intensity*10)}"


def chronology(split):
    return dict(qualified=split.qualified, initial_training_days=split.initial_training_days,
                reason=split.reason, **{k:[str(i.date()) for i in getattr(split,k)[[0,-1]]]
                                       for k in ("selection","calibration","alerts")})


def fleet_evidence(data, fold, model, drivers, days, actual):
    direct = v.fleet_scaling_ablation(data,fold,n_paths=5,seed=SEED,law="daily",model=model)
    ensure(direct["n"]==len(days)*15, "Incomplete fleet comparison")
    # Identical inputs and labels except for the capacity formula.
    x = drivers.frame([0],use_dated_fleet_scaling=False)
    y = drivers.frame([0],use_dated_fleet_scaling=True)
    static = x.columns.difference(["maxavail_mw","physical_mw"])
    ensure(x[static].equals(y[static]), "Scaling modified another driver or population")
    direct["unchanged_driver_digest_path0"] = sha_frame(x[static])
    direct["regional_total_mw"] = drivers.fleet.groupby(["calendar_date","region_id"], observed=True)[
        ["registered_mw","active_mw","unsupported_mw","cold_start_units"]].sum().groupby("region_id").mean().to_dict(orient="index")
    return direct


def check_published_scores():
    stored = pd.read_csv(OLD/"rolling_scores.csv")
    keys = ["quarter","lead","mode","region","model"]
    ensure(len(stored)==540 and not stored.duplicated(keys).any(), "Frozen score population drift")
    errors = []
    for (quarter, lead, mode),part in stored.groupby(["quarter","lead","mode"]):
        f = read(OLD/"folds"/f"{quarter}_{lead}_{mode}.json")
        for row in part.to_dict(orient="records"):
            src = f["scores"][row["model"]][row["region"]]
            for k in ["evening","tightest","solar","lgc","shape","flat","bias","crps","coverage80"]:
                value = (np.mean(src["distribution"][k]) if k in ("crps","coverage80")
                         else src["events"]["count_bias"] if k=="bias" else src[k])
                errors.append(abs(row[k]-value))
    ensure(len(errors)==4860 and max(errors)<1e-6, "Published v1 score reduction failed")
    return dict(rows=len(stored), metrics=len(errors), max_error=max(errors), exact_source_replay=False,
                qualification="Published reductions only. Legacy dense.py byte drift remains unresolved.")


def fold_key(fold):
    return f"{fold.quarter}_{fold.lead_days}"


def rolling(dependencies, telemetry, guards):
    key = digest(dependencies)
    root = E/"folds"/key[:16]
    put(E/"protocol.json", PROTOCOL, locked=True)
    put(root/"dependencies.json", dependencies, locked=True)
    put(E/"dependencies.json", dependencies)
    frozen = check_published_scores()
    new = v.load_stage_a()
    old = legacy_data(new.regional, dependencies)
    paired = compare_inputs(old, new)
    put(root/"paired_grid.json", dict(frozen=frozen, paired=paired), locked=True)
    event("completed","matched_grid",rows=len(old.blocks),resources=telemetry())
    data_by_basis = dict(zip(BASES,(new,old)))
    contents = {}
    plans = set()
    scheduled = {}
    for fold in FOLDS:
        if fold.mode!="B":
            continue
        stem = fold_key(fold)
        split = v.inner_split(new.blocks,fold.origin,fold.lead_days)
        scheduled[stem] = dict(quarter=fold.quarter, lead=fold.lead_days, origin=str(nem_time(fold.origin)),
                               start=str(nem_time(fold.test_start)), end_exclusive=str(nem_time(fold.test_end)),
                               split=chronology(split), names=[cell_name(f,s) for f in FOLDS if fold_key(f)==stem for s in cells_for(f)])
    put(root/"design.json", scheduled, locked=True)
    # Start with a short-lead fold to exercise the most demanding inner chronology early.
    for fold in sorted((f for f in FOLDS if f.mode=="B"),key=lambda f:(f.quarter, f.lead_days)):
        stem = fold_key(fold)
        days = pd.date_range(nem_time(fold.test_start), nem_time(fold.test_end), inclusive="left")
        pair = [f for f in FOLDS if fold_key(f)==stem]
        observed = {basis:target_panel(data, days) for basis,data in data_by_basis.items()}
        pilot = fold.quarter=="FY26Q4" and fold.lead_days==90
        designs = [("daily",5),("enumerated",35),("coherent",50)]
        if pilot:
            designs += [("coherent",400),("daily",400)]
        path_plans = {}
        for law, n in designs:
            plan = path_design(new,days,fold.origin,law,n,stem)
            path_plans[law,n] = plan
            plans.add(E/"path_plan"/f"{stem}_{law}_{n}.parquet")
            if n==400:
                small = path_plans[law,50 if law=="coherent" else 5]
                ensure(small.equals(plan.iloc[:len(small)]), "Monte Carlo prefix mismatch")
        for basis in BASES:
            data = data_by_basis[basis]
            directory = root/f"{stem}_{basis}"
            actual = observed[basis]
            alt = observed["v2_corrected"] if basis=="v1_legacy" else None
            files = [directory/f"{s}.json" for s in scheduled[stem]["names"]+["fleet","fit"]]
            contents[f"{stem}_{basis}"] = files
            if all(f.exists() and f.with_suffix(".sha256").exists() for f in files):
                for f in files:
                    ensure(sha256_file(f)==f.with_suffix(".sha256").read_text().strip()
                           and read(f)["dependency_id"]==key, f"Corrupt checkpoint {f.name}")
                continue
            event("active",f"fit_{stem}_{basis}", resources=telemetry())
            started = time.perf_counter()
            model = v.fit_fold(data,fold.origin,fold.lead_days,seed=SEED,
                               error_routes=CENTRES, include_legacy_residual=True)
            ensure(model.audit["residual_enabled"] == (fold.lead_days==1), "Unexpected residual eligibility")
            ensure("ERARING" not in model.priors, "Quarantined coal prior")
            ensure(model.last == nem_time(fold.origin)-v.DAY, "Incomplete training history")
            support = {k:dict(rows=len(lib), sha256=sha_frame(lib), cutoff=str(lib.library_cutoff.max()),
                              min_train_last=str(lib.train_end.min()), max_train_last=str(lib.train_end.max()),
                              latest_label=str(lib.label_available_at.max()), days=lib.calendar_date.nunique())
                       for k,lib in model.error_libraries.items()}
            fit_info = dict(audit=model.audit, error_libraries=support, fit_s=round(time.perf_counter()-started,4))
            previous = checkpoint(directory/"fit.json",key,lambda:fit_info,telemetry)
            ensure(digest(previous["audit"])==digest(model.audit) and digest(previous["error_libraries"])==digest(support),
                   "A repeated origin fit changed")
            if fold.lead_days==90:
                ensure(v.calibrate_fold(data, model, seed=SEED) is None, "T-90 calibration must abstain")
            driver_cache = {}
            def make_drivers(law, n):
                if law=="conditional":
                    return None
                if (law,n) not in driver_cache:
                    plan = path_plans[law,n]
                    if basis=="v1_legacy":
                        check = v.path_plan(data.blocks,days,fold.origin,n_paths=n,seed=SEED,law=law)
                        ensure(plan.equals(check), "Basis changed driver dates")
                    driver_cache[law,n] = v.ModeBDrivers(data.blocks,plan,fold.origin)
                return driver_cache[law,n]
            fleet = checkpoint(directory/"fleet.json",key,
                lambda:fleet_evidence(data, fold, model, make_drivers("daily",5), days, actual),telemetry)
            for f in pair:
                for spec in cells_for(f):
                    law,n,route,dated,intensity,calibration,nested = spec
                    cell = cell_name(f,spec)
                    path = directory/(cell+".json")
                    def run_cell():
                        if intensity and route not in model.error_libraries:
                            return dict(abstention="Insufficient released OOF starts",route=route,
                                        fit=model.audit, mode=f.mode, lead=f.lead_days, quarter=f.quarter,
                                        basis=basis, intensity=intensity)
                        return score_cell(data,model,f,actual,alt,make_drivers(law,n),route,dated,
                                          intensity,calibration,basis,nested,path_plans.get((law,n)),cell,telemetry)
                    result = checkpoint(path,key,run_cell,telemetry)
                    if f.mode=="B" and route=="B1_legacy" and law in ("daily","enumerated"):
                        cell_scores = result["scores"] if dated else result["extracts"]["daily_5"]["scores"]
                        mse = np.mean([x["b4_mse"] for x in cell_scores.values()])
                        ensure(abs(mse-fleet["dated_mse" if dated else "stale_mse"])<1e-5,
                               f"Independent block MSE disagrees {mse} {fleet}")
                    del result
            driver_cache.clear()
            del model
            gc.collect()
            event("completed",f"{stem}_{basis}", resources=telemetry(),storage=storage()["broad_bytes"])
    files = [p for paths in contents.values() for p in paths]
    evidence = hashes(files + list(plans) + [root/"dependencies.json", root/"paired_grid.json",root/"design.json",E/"protocol.json"])
    ensure(not any(guards.values()), "Forbidden execution path")
    output = dict(dependency_id=key, fold_design=scheduled, frozen=frozen, paired_grid=paired,
                  source_sha256={basis:data.source_sha256 for basis,data in data_by_basis.items()},
                  files=evidence, resources=telemetry(), solver_calls=guards, lp_dispatch_enabled=False,
                  cells=len(files)-2*len(contents), plans=len(plans), elapsed_s=round(time.perf_counter()-RUN_START,3))
    ensure(digest(deps(dependencies["git"]))==key, "Rolling dependency drift during execution")
    put(E/"fold_manifest.json", output)
    return output


# END OF ROLLING CODE

def campaign_context():
    """Keep the scoring commit pinned when unrelated work lands in this checkout."""
    observed=git_checks()
    frozen=observed
    changed=[]
    manifest=E/"fold_manifest.json"
    if manifest.exists():
        original=read(E/"dependencies.json")
        frozen=original["git"]
        if observed!=frozen:
            ensure(observed["branch"]==frozen["branch"] and
                   git("merge-base",frozen["head"],observed["head"])==frozen["head"],
                   "Checkout is not a descendant of the scoring commit on the same branch")
            changed=git("diff","--no-renames","--name-only",frozen["head"],observed["head"]).splitlines()
            protected=("bidstack/","tests/bidstack/","configs/bidstack/","nemic/","scripts/report_theme/",
                       "data/bidstack_","execution/bidstack_","reports/bidstack_")
            declared=set(original["inputs"]) | set(original["code"]) | {rel(Path(__file__).resolve())}
            overlap=[p for p in changed if p in declared or p.startswith(protected)]
            ensure(not overlap,f"Campaign or protected paths changed across commits {overlap}")
    dependencies=deps(frozen)
    if manifest.exists():
        ensure(digest(original)==digest(dependencies)==read(manifest)["dependency_id"],
               "Scoring inputs, code, configuration, protocol or environment changed")
    reconciliation=dict(scoring_git=frozen,observed_git=observed,changed_paths=changed,
                        changed_path_count=len(changed),dependency_id=digest(dependencies),
                        explanation=("The shared checkout advanced after scoring. All declared dependencies match "
                                     "the original manifest. No protected or campaign paths changed across commits."
                                     if observed!=frozen else "The scoring and verification commits agree."))
    return dependencies,reconciliation


def run_stage(name):
    start = time.monotonic()
    with writer():
        budget.reserve(200_000_000, name, fresh=True)
        before = isolation()
        try:
            dependencies,context=campaign_context()
            event("active",name,git=dependencies["git"],checkout_git=context["observed_git"],
                  storage=storage()["broad_bytes"])
            telemetry = rebuild._bounded_process()
            with no_dispatch() as guards:
                if name=="rolling":
                    if (E/"fold_manifest.json").exists():
                        # A fresh timestamp or resource sample must not change a
                        # previously sealed input to route selection.
                        saved=checked_manifest(dependencies)
                        event("reused","rolling_manifest",dependency_id=saved["dependency_id"])
                    else:
                        rolling(dependencies,telemetry,guards)
                elif name=="results":
                    results(dependencies,telemetry,guards)
                elif name=="boundary":
                    boundary(dependencies,telemetry,guards)
                elif name=="forward":
                    forward(dependencies,telemetry,guards)
                elif name=="report":
                    report(dependencies)
                else:
                    raise ValueError(name)
            ensure(before==isolation(), "Frozen evidence changed")
            event("completed",name,seconds=round(time.monotonic()-start,4), resources=telemetry(),
                  solver_calls=guards, storage=storage()["broad_bytes"])
        except BaseException:
            event("failed",name,traceback=traceback.format_exc())
            raise


def main():
    options = ("rolling","results","boundary","forward","report","verify")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("all","check",*options), nargs="?", default="all")
    stage = parser.parse_args().stage
    os.chdir(ROOT)
    sys.addaudithook(deny_frozen_writes)
    if stage=="all":
        for name in options:
            subprocess.run([sys.executable,"-u",__file__,name],cwd=ROOT,check=True)
    elif stage=="check":
        print(json.dumps(check_seals(),indent=2))
    elif stage=="verify":
        verify()
    else:
        run_stage(stage)



# ---- Rebuild small, readable evidence tables from the validated checkpoints. ----
BASELINE = "B1_legacy"
POINT = ["evening","tightest","tightest_first","boundary","solar","q_neg50","q_neg15","q_0","lgc",
         "b4_mse","b4_mae","b4_bias","availability_mae","hourly_mae","hourly_rmse",
         "signed_hourly_mw","nmae","tight_weighted_mae","overnight_75"]
BANDS = ["coverage80","width80","below_p10","above_p90","interval_score80"]
COUNT_FIELDS = ["observed","expected","count_bias","hits","misses","false_alarms"]
EVENTS = [*COUNT_FIELDS,"brier","recall","precision","false_positive_rate","threshold",
          "max_observed_spell","max_alarm_spell","mean_actual_deficit","mean_predicted_deficit"]
WINDOW_KEYS = dict(zip(v.WINDOWS,("boundary","evening","full")))
METRICS = ["loss_mw",*POINT,"crps",*BANDS,"full_support_coverage","calibrated_coverage80",
           "calibrated_width80","calibrated_interval_score80","unique_donors","n_eff","max_share","HHI",
           "mean_neighbour_support","fallback_count","seasonal_fallback_rows","capacity_fallback_rows"]


def verify_files(index):
    for name, value in index.items():
        path = ROOT/name
        ensure(path.resolve()==path and path.is_file() and sha256_file(path)==value, f"File identity changed {name}")


def checked_manifest(dependencies):
    manifest = read(E/"fold_manifest.json")
    ensure(manifest["dependency_id"]==digest(dependencies) and manifest["lp_dispatch_enabled"] is False
           and not any(manifest["solver_calls"].values()), "Unverified campaign run")
    verify_files(manifest["files"])
    ensure(manifest["cells"]==sum(len(cells_for(f)) for f in FOLDS)*2, "Missing score cells")
    return manifest


def score_record(cell, region, score, audit, *, target_only=False):
    target = "v2_corrected" if target_only else cell["basis"]
    mode, route = cell["mode"], cell["route"]
    split = cell["fit"]["split_qualified"]
    details = cell["path_detail"]
    donors = audit.get("donors",{})
    calibration = score.get("calibrated")
    row = dict(basis=target, training_basis=cell["basis"], model=route, mode=mode, lead=cell["lead"],
               quarter=cell["quarter"], region=region, origin=cell["origin"], train_last=cell["train_last"],
               law=cell["law"], paths=cell["paths"], intensity=cell["intensity"],
               fleet=("realised" if mode=="A" else "dated" if cell["use_dated_fleet_scaling"] else "stale"),
               target_only=target_only, source="refit", margin_mode="algebraic", lp_dispatch_enabled=False,
               days=score["days"], n=score["n"], b4_n=score["b4_n"], split_qualified=split,
               initial_training_days=cell["fit"]["initial_training_days"], abstention=cell["fit"]["abstention"],
               calibrated=calibration is not None, calibration_days=(calibration or {}).get("fit_days"),
               path_plan_sha256=cell["path_plan_sha256"], source_sha256=cell["source_sha256"],
               latest_driver=cell["latest_driver"], seed=cell["seed"], loss_mw=(score["evening"]+score["tightest"])/2,
               unique_donors=donors.get("unique_dates"), n_eff=donors.get("n_eff"), HHI=donors.get("hhi"),
               max_share=donors.get("max_share"), fallback_count=donors.get("fallback_count"),
               mean_neighbour_support=donors.get("mean_neighbour_support"),
               audit_paths=cell["audit_paths"], audit_level="whole fleet on source ensemble",
               max_block_mean_error_mw=audit["max_block_mean_error_mw"],
               active_rows=audit["active_rows"], error_rows=audit["error_rows"],
               capacity_fallback_rows=audit["capacity_fallback_rows"],
               seasonal_fallback_rows=audit["seasonal_fallback_rows"])
    if mode=="B":
        for k in ("registered_mw","supported_mw","unsupported_mw","mean_fallback_mw"):
            row["fleet_"+k] = float(np.mean([p[k] for p in details]))
    row.update({k:score[k] for k in POINT})
    raw=score["raw"]
    row.update({k:raw[k] for k in BANDS+["full_support_coverage","crps"]})
    row["raw_coverage80"]=raw["coverage80"]
    row["marginal_pooled_rows"]=(calibration or {}).get("pooled_rows")
    row["median_below"]=score["median_below"]
    row["median_ties"]=score["median_ties"]
    for name,loss in zip(("pinball_10","pinball_50","pinball_90"),score["pinball"],strict=True):
        row[name]=loss
    for knot,loss in zip((50,75,100),score["thermal_50_75_100"],strict=True):
        row["thermal_q_"+str(knot)+"_mae"]=loss
    for k in BANDS:
        row["calibrated_"+k] = (calibration or {}).get(k)
    for period in ("evening","solar"):
        row[period+"_coverage80"] = raw[period]["coverage80"]
        row[period+"_width80"] = raw[period]["width80"]
    for knot,coverage,crps,mae in zip(Q_COLS,raw["per_knot_coverage"],raw["crps_by_knot"],score["mae_by_knot"]):
        row[knot+"_coverage80"] = coverage
        row[knot+"_crps"] = crps
        row[knot+"_all_hour_mae"] = mae
    for window, prefix in WINDOW_KEYS.items():
        events = score["events"][window]
        row.update({prefix+"_"+k:events[k] for k in EVENTS})
        for which in ("actual","predicted"):
            for k,val in events[which+"_minima"].items():
                row[f"{prefix}_{which}_{k}"]=val
        for percentile,value in zip((10,50,90),events["count_quantiles"]):
            row[f"{prefix}_count_p{percentile}"]=value
        row[f"{prefix}_count_covered"]=events["count_quantiles"][0]<=events["observed"]<=events["count_quantiles"][2]
    row["primary"] = bool(not target_only and not cell["intensity"] and (
        mode=="A" or (cell["law"]=="coherent" and cell["paths"]==50 and row["fleet"]=="dated")))
    return row


def collect(manifest):
    root = E/"folds"/manifest["dependency_id"][:16]
    rows, fleet, folds, exceptions = [], [], [], []
    census = []
    for basis in BASES:
        for f in FOLDS:
            parent = root/f"{fold_key(f)}_{basis}"
            load = lambda name:read(parent/(name+".json"))["value"]
            if f.mode=="B":
                paired = load("fleet")
                fleet.append({k:v for k,v in paired.items() if not isinstance(v,dict)} | {"basis":basis,"law":"daily","paths":5})
            group = dict(basis=basis, quarter=f.quarter, mode=f.mode, lead=f.lead_days,
                         margin_mode="algebraic", diagnostic=False, scores={})
            plans = set()
            for spec in cells_for(f):
                source=load(cell_name(f,spec))
                if source.get("abstention"):
                    exceptions.append(source)
                    continue
                ensure(source["lp_dispatch_enabled"] is False and source["train_last"]<source["origin"] and
                       (f.mode=="A" or source["latest_driver"]<source["origin"]), "Ineligible cell")
                ensure(source["basis"]==basis and source["source_sha256"]==manifest["source_sha256"][basis]
                       and source["route"]==spec[2], "Misidentified cell")
                source["audit_paths"]=source["paths"]
                for cell in [source,*[{**source,**x} for x in source["extracts"].values()]]:
                    ensure(set(cell["scores"])==set(REGIONS),"Missing regional result")
                    for swap in (False, True):
                        panel=cell["target_only" if swap else "scores"]
                        if panel is None:
                            continue
                        for region, score in panel.items():
                            row=score_record(cell,region,score,cell["audit"],target_only=swap)
                            rows.append(row)
                            if not row["primary"]:
                                continue
                            plans.add(cell["path_plan_sha256"])
                            group["scores"].setdefault(cell["route"],{})[region]=score
                            if basis=="v2_corrected" and cell["route"] in (*CENTRES,RESIDUAL,BASELINE):
                                for window,ev in score["events"].items():
                                    for i,(p,y) in enumerate(zip(ev["probability"],ev["observed_flags"],strict=True)):
                                        census.append(dict(quarter=f.quarter,lead=f.lead_days,mode=f.mode,model=cell["route"],
                                                           region=region,day=str((nem_time(f.test_start)+i*v.DAY).date()),
                                                           window=window,probability=p,observed=y,alarm=p>=0.5))
            ensure(len(plans)==1 and set(group["scores"]) == set(ROUTES)-({RESIDUAL} if f.lead_days==90 else set()),
                   "Mismatched primary plans or candidates")
            group["path_plan_sha256"]=plans.pop()
            folds.append(group)
    frame = pd.DataFrame(rows)
    keys = ["model","mode","lead","quarter","region","law","paths","intensity","fleet"]
    ensure(not frame.duplicated(["basis","training_basis",*keys]).any(), "Duplicate regional scores")
    a,b = [frame.loc[frame.training_basis.eq(basis)&~frame.target_only].set_index(keys).sort_index() for basis in BASES]
    ensure(a.index.equals(b.index) and a[["days","n","b4_n","path_plan_sha256"]].equals(b[["days","n","b4_n","path_plan_sha256"]]),
           "Different comparison populations")
    ensure(np.isfinite(frame[["evening","tightest","boundary","crps","b4_mse"]]).all().all(), "Non-finite scores")
    eligible=frame[(frame["mode"]=="B") & frame.model.isin([*CENTRES,RESIDUAL]) &
                   frame.fleet.eq("dated") & frame.law.eq("coherent") & frame.paths.eq(50) & ~frame.target_only]
    ensure(eligible.calibrated.eq(eligible.lead.eq(1)).all() and eligible.split_qualified.eq(eligible.lead.eq(1)).all()
           and eligible.loc[eligible.calibrated,"calibration_days"].eq(45).all(), "Unexpected calibration or embargo")
    ensure((frame.loc[frame.lead.eq(90),"intensity"]==0).all(),"Unqualified innovation")
    ensure(frame.loc[frame.primary,"n"].eq(frame.loc[frame.primary,"days"]*240).all(), "Wrong hour denominator")
    for k,part in frame.loc[frame.primary].groupby(["mode","quarter","lead","region","basis"]):
        ensure(part[["full_observed","boundary_observed","evening_observed"]].nunique().eq(1).all(),
               f"Realized events vary by model {k}")
    return frame, pd.DataFrame(fleet), folds, pd.DataFrame(census), exceptions


def aggregate(part):
    result = dict(cells=len(part), days=int(part.days.sum()), hourly_knots=int(part.n.sum()))
    for k in [*METRICS,"pinball_10","pinball_50","pinball_90","median_below","median_ties",
              "thermal_q_50_mae","thermal_q_75_mae","thermal_q_100_mae"]:
        if k in part and part[k].notna().all():
            result[k]=float(part[k].mean())
    for k in ("loss_mw","evening","tightest","solar","lgc","crps","coverage80","b4_mse"):
        if k in part and part[k].notna().all():
            result[k+"_weighted"]=float(np.average(part[k],weights=part.days))
    for prefix in WINDOW_KEYS.values():
        field = prefix+"_"
        for k in COUNT_FIELDS:
            result[field+k] = float(part[field+k].sum())
        hits = result[field+"hits"]
        pos = result[field+"observed"]
        alerts = hits+result[field+"false_alarms"]
        result[field+"recall"]=hits/pos if pos else None
        result[field+"precision"]=hits/alerts if alerts else None
        result[field+"bias_per_cell"]=float(part[field+"count_bias"].mean())
        result[field+"mae_days"]=float(part[field+"count_bias"].abs().mean())
        result[field+"brier"]=float(part[field+"brier"].mean())
        result[field+"actual_tied_days"]=int(part[field+"actual_tied_days"].sum())
        result[field+"predicted_tied_days"]=int(part[field+"predicted_tied_days"].sum())
        result[field+"count_coverage"]=float(part[field+"count_covered"].mean())
        result[field+"false_positive_rate"]=result[field+"false_alarms"]/(result["days"]-pos) if pos<result["days"] else None
        for k in ("max_observed_spell","max_alarm_spell","mean_actual_deficit","mean_predicted_deficit"):
            result[field+k]=float(part[field+k].max() if k.startswith("max") else part[field+k].mean())
    return result


def aggregate_rows(frame, keys):
    return [dict(zip(keys,ids),**aggregate(part)) for ids,part in
            frame.groupby(keys,sort=False,dropna=False,observed=True)]


def event_table(frame):
    base_cols = ["basis","training_basis","mode","lead","quarter","region","model","law","paths","fleet",
                 "days","loss_mw","evening","boundary","tightest","tightest_first","availability_mae","b4_mse",
                 "crps","solar","q_neg50","q_neg15","q_0","lgc","coverage80","path_plan_sha256"]
    result=[]
    for window,prefix in WINDOW_KEYS.items():
        fields = [*EVENTS,"actual_tied_days","predicted_tied_days",
                  "actual_false_alarm_signed_mw","actual_first_false_alarm_signed_mw",
                  "predicted_false_alarm_signed_mw","predicted_first_false_alarm_signed_mw",
                  "count_p10","count_p50","count_p90","count_covered"]
        cols=[prefix+"_"+k for k in fields]
        section=frame.loc[frame.primary & frame.model.isin(B1_STEPS),base_cols+cols].copy()
        section.rename(columns=dict(zip(cols,fields)),inplace=True)
        section["window"]=window
        section["step"]=section.model.map({k:i for i,k in enumerate(B1_STEPS,1)})
        result.append(section)
    output = pd.concat(result,ignore_index=True)
    ensure(len(output)==2*12*5*7*3, "Incomplete B1 step table")
    return output.sort_values(["basis","mode","lead","quarter","region","window","step"])


def residual_rows(folds):
    results=[]
    for basis in BASES:
        eligible = [f for f in folds if f["basis"]==basis and f["lead"]==1]
        comparison = v.residual_comparison(eligible).set_index(["quarter","mode","lead","region"])
        for f in folds:
            if f["basis"]!=basis:
                continue
            for r in REGIONS:
                key=(f["quarter"],f["mode"],f["lead"],r)
                row=dict(zip(("quarter","mode","lead","region"),key),basis=basis,
                         status="qualified" if f["lead"]==1 else "abstain",
                         reason="" if f["lead"]==1 else "Fewer than 180 initial days after lead embargoes.")
                if key in comparison.index:
                    row.update(comparison.loc[key].to_dict())
                for model, prefix in [("C1_structural","structural"),(RESIDUAL,"with_residual")]:
                    s=f["scores"].get(model,{}).get(r)
                    if s:
                        row[prefix+"_mw"]=(s["evening"]+s["tightest"])/2
                        row.update({prefix+"_"+k:s[k] for k in POINT})
                        row[prefix+"_crps"]=s["raw"]["crps"]
                results.append(row)
    return results


def promotion_evidence(folds):
    """Predeclared all-gate research eligibility. Never select on a point win alone."""
    results, counts = {}, []
    for route in ROUTES:
        matched = [f for f in folds if f["basis"]=="v2_corrected" and f["mode"]=="B" and route in f["scores"]]
        raw = promotion.promote_v25(matched, route, incumbent="B1_v25", baseline=BASELINE)
        ensure(raw["research_only"] and raw["promoted"] is False,"Unexpected operational eligibility")
        pooled={lead:np.mean([d["raw_coverage80"] for d in raw["decisions"] if d["lead"]==lead])
                for lead in set(f["lead"] for f in matched)}
        for item in raw["decisions"]:
            cmp=item["comparisons"]["B1_v25"]
            diffs=np.asarray([cmp["quarter_delta"][q] for q in QUARTERS],float)
            wins=int((diffs<0).sum())
            item.update(lead_coverage80=float(pooled[item["lead"]]), lead_coverage_in_range=bool(.72<=pooled[item["lead"]]<=.88),
                        losses_mw={q:float(x) for q,x in zip(QUARTERS,diffs)},
                        mean_loss_mw=float((cmp["candidate_mean"]["evening"]+cmp["candidate_mean"]["tightest"])/2),
                        leave_one_out_delta={q:float(np.delete(diffs,i).mean()) for i,q in enumerate(QUARTERS)},
                        exact_resample_95=np.quantile([np.mean(x) for x in itertools.product(diffs,repeat=3)],[.025,.975]).tolist(),
                        quarter_wins=wins, sign_p_one_sided=sum(math.comb(3,k) for k in range(wins,4))/8,
                        qualified=True, selectable=route in CENTRES[1:], promoted=False)
            item["research_eligible"]=bool(item["accepted"] and item["lead_coverage_in_range"])
            item["failed_gates"]=[f"{control}/{k}" for control,c in item["comparisons"].items()
                                  for k,passed in {**c["guards"],**c["event_checks"]}.items() if not passed]
            item["failed_gates"] += [k for k,passed in {
                "raw_region_coverage":item["coverage_in_range"],
                "raw_lead_coverage":item["lead_coverage_in_range"],
                "raw_pooled_coverage":.72<=raw["raw_pooled_coverage80"]<=.88}.items() if not passed]
            if route!="B1_v25":
                counts.append(item)
            else:
                item["holm_p"]=None
        if route==RESIDUAL:
            raw["decisions"] += [dict(candidate=route,region=r,lead=90,qualified=False,selectable=False,
                                     accepted=False, research_eligible=False,promoted=False,
                                     failed_gates=["inner_split"], abstention="No eligible 180-day initial training slice")
                                  for r in REGIONS]
        results[route]=raw
    prev=0.0
    for i,row in enumerate(sorted(counts,key=lambda d:d["sign_p_one_sided"])):
        prev=min(1.0,max(prev,(len(counts)-i)*row["sign_p_one_sided"]))
        row["holm_p"]=prev
    decisions=[item for a in results.values() for item in a["decisions"]]
    chosen, summary = {}, []
    for lead in (1,90):
        chosen[str(lead)]={}
        for region in REGIONS:
            cells=[i for i in decisions if i["lead"]==lead and i["region"]==region]
            passed=[d for d in cells if d["selectable"] and d["research_eligible"]]
            best = min(passed,key=lambda x:(x["mean_loss_mw"],CENTRES.index(x["candidate"]))) if passed else None
            chosen[str(lead)][region]=best["candidate"] if best else "B1_v25"
            summary.append(dict(region=region,lead=lead,route=chosen[str(lead)][region],best_eligible=best["candidate"] if best else None,
                                fallback=not passed, point_winners=[x["candidate"] for x in cells if x.get("point_eligible")],
                                accepted=[x["candidate"] for x in passed],promoted=False))
    return dict(research_only=True,promoted=False,strict_receipts=False,confirmation=False,
                mode="B", basis="v2_corrected", paths=50, law="coherent", intensity=0.0,
                rules=PROTOCOL["selection"], all_candidates=results, decisions=summary, routes=chosen,
                multiplicity=dict(tests=len(counts),method="Holm, one-sided paired quarter sign test against B1_v25, ties are non-wins",
                                  alpha=.05, independent_quarters=0, minimum_unadjusted_p=.125),
                restrictions=["Historical receipt evidence missing","Three previously inspected quarters",
                              "No independent prospective confirmation","Local instantaneous event reference only"])


def frozen_rows():
    published=pd.read_csv(OLD/"rolling_scores.csv")
    published=published[published.model=="B1"].copy()
    published["basis"]=published["training_basis"]="v1_legacy"
    published["source"]="published"
    published["model"]="B1_frozen"
    published["fleet"]=np.where(published["mode"]=="A","realised","stale")
    published["law"]=np.where(published["mode"]=="A","conditional","daily")
    published["paths"]=np.where(published["mode"]=="A",1,5)
    published["margin_mode"]="legacy_coupled"
    published["days"]=published.quarter.map(dict(zip(QUARTERS,[92,90,91])))
    published["n"]=published.days*240
    published["loss_mw"]=(published.evening+published.tightest)/2
    published["hourly_mae"]=published["shape"]
    published["full_count_bias"]=published["bias"]
    published["raw_coverage80"]=published["coverage80"]
    published["primary"]=published["target_only"]=False
    published["source_sha256"]=sha256_file(OLD/"rolling_scores.csv")
    return published


def waterfall(frame,frozen):
    """Explicit parents prevent differences of incomparable cells being presented as gains."""
    rows=[]
    for mode in ("A","B"):
        for lead in (90,1):
            hist=frozen[(frozen["mode"]==mode)&(frozen.lead==lead)]
            baseline=dict(stage="0",step="published",mode=mode,lead=lead,model="B1_frozen",cells=len(hist),
                          basis="v1_legacy",training_basis="v1_legacy",margin_mode="legacy_coupled",
                          law=hist.law.iloc[0],paths=int(hist.paths.iloc[0]),fleet=hist.fleet.iloc[0],
                          full_bias_per_cell=float(hist.bias.mean()),full_count_bias=float(hist.bias.sum()),
                          comparison="Historic only. Changed fit, fleet mapping and local margin definition.")
            for k in ("loss_mw","evening","tightest","solar","lgc","crps","coverage80","hourly_mae"):
                baseline[k]=float(hist[k].mean())
            rows.append(baseline)
            group=frame[(frame["mode"]==mode)&(frame.lead==lead)]
            index={}
            def add(stage,step,model,*,basis="v2_corrected",training=None,law="coherent",n=50,fleet="dated",
                    lam=0.,parent=None,note="Matched population"):
                if mode=="A":
                    law,n,fleet="conditional",1,"realised"
                x=group[(group.basis==basis)&(group.training_basis==(training or basis))&
                        (group.law==law)&(group.paths==n)&(group.model==model)&
                        (group.fleet==fleet)&(group.intensity==lam)]
                item=dict(mode=mode,lead=lead,stage=stage,step=step,model=model,basis=basis,
                          training_basis=training or basis,law=law,paths=n,fleet=fleet,intensity=lam,
                          parent=parent,comparison=note,margin_mode="algebraic",status="scored")
                if x.empty:
                    ensure((lead==90 and (model==RESIDUAL or lam>0)),"Unexpected missing experiment "+str(item))
                    rows.append(item|dict(status="abstain",comparison="Fewer than 180 initial eligible days.",cells=0))
                    return
                ensure(len(x)==15 and x[["quarter","region"]].drop_duplicates().shape[0]==15, f"Unmatched {step}")
                item.update(aggregate(x))
                if parent is not None:
                    prior=index[parent]
                    for key in ("loss_mw","b4_mse","evening","tightest","solar","lgc","crps","coverage80","full_bias_per_cell"):
                        item["delta_"+key]=item[key]-prior[key]
                    for key in ("loss_mw","b4_mse","evening"):
                        item["skill_"+key]=1-item[key]/prior[key] if prior[key] else None
                index[step]=item
                rows.append(item)
            stale=dict(law="daily",n=5,fleet="stale")
            add("0","legacy_refit",BASELINE,basis="v1_legacy",**stale)
            add("1","labels_only",BASELINE,training="v1_legacy",parent="legacy_refit",**stale)
            add("1","corrected_refit",BASELINE,parent="labels_only",**stale)
            if mode=="B":
                add("1","all_donors",BASELINE,law="enumerated",n=35,fleet="stale",parent="corrected_refit",
                    note="Exhaustive support. Changes the law, not the fit.")
                add("2","dated_daily",BASELINE,law="daily",n=5,parent="corrected_refit")
                add("2","coherent_stale",BASELINE,fleet="stale",parent="corrected_refit",note="Hold stale MW and change path law.")
                add("2","coherent_dated",BASELINE,parent="coherent_stale")
            parent="coherent_dated" if mode=="B" else "corrected_refit"
            for i,route in enumerate(B1_STEPS,1):
                add("3",f"b1_step_{i}",route,parent=parent)
                parent=f"b1_step_{i}"
            add("3","legacy_cap","B1_legacy_cap",parent="b1_step_1")
            for route in ("C1_parent","C1_fuel","C1_structural",RESIDUAL,"B2_hybrid","B2_hybrid_B3"):
                add("4",route,route,parent="C1_structural" if route==RESIDUAL else "b1_step_7")
            if mode=="B":
                add("5","five_path_v25","B1_v25",n=5,law="daily",parent="dated_daily")
                for route in CENTRES:
                    for lam in (.5,1.):
                        add("5",f"{route}_intensity_{lam}",route,lam=lam,
                            parent="b1_step_7" if route=="B1_v25" else route)
    return pd.DataFrame(rows)


def uncertainty_rows(frame,frozen):
    columns=["basis","training_basis","mode","lead","quarter","region","model","fleet","law","paths","intensity",
             "days","n","seed","initial_training_days","split_qualified","calibrated","calibration_days","abstention",
             "raw_coverage80",*BANDS,"full_support_coverage","crps","evening_coverage80","solar_coverage80",
             "marginal_pooled_rows","pinball_10","pinball_50","pinball_90","median_below","median_ties",
             *["calibrated_"+k for k in BANDS],"full_observed","full_expected","full_count_bias","full_brier",
             "full_hits","full_misses","full_false_alarms","full_recall","full_precision","error_rows","path_plan_sha256"]
    selected=frame.loc[~frame.target_only & frame.model.isin([*CENTRES,RESIDUAL,BASELINE])].copy()
    base = selected[(selected.lead==90)&(selected["mode"]=="B")&(selected.law=="coherent")&
                    (selected.fleet=="dated")&(selected.paths==50)&selected.model.isin(CENTRES)]
    abstain=base[columns[:16]+["abstention"]].copy()
    abstain["status"]="abstain_innovation"
    actual=selected[columns].copy()
    actual["status"]=np.where(actual.calibrated, "raw_and_marginal",
                              np.where(actual.split_qualified | actual["mode"].eq("A"),"raw","raw_calibration_abstained"))
    legacy=frozen.reindex(columns=columns)
    legacy["status"]="published_only"
    return pd.concat([legacy,actual,abstain.assign(intensity=.5),abstain.assign(intensity=1.)],ignore_index=True)


def paired_gains(frame):
    keys=["mode","lead","quarter","region","model","fleet","law","paths","intensity"]
    scored=["loss_mw","evening","tightest","solar","lgc","crps","coverage80","b4_mse","full_count_bias"]
    def subset(training, target):
        return frame[(frame.training_basis==training)&(frame.basis==target)].set_index(keys)[scored].sort_index()
    before=subset("v1_legacy","v1_legacy")
    swap=subset("v1_legacy","v2_corrected")
    new=subset("v2_corrected","v2_corrected")
    ensure(before.index.equals(new.index) and swap.index.isin(new.index).all(), "Unpaired labels")
    result=pd.concat([before.add_prefix("legacy_"),swap.add_prefix("labels_only_"),new.add_prefix("corrected_"),
                      (swap-before).add_prefix("delta_labels_"),(new-swap).add_prefix("delta_refit_"),
                      (new-before).add_prefix("delta_total_")],axis=1)
    return result.reset_index()


def thresholds(census):
    """Describe the full curve without using it to choose an operating point."""
    keys=["mode","lead","region","model","window"]
    hist=census.groupby([*keys,"probability"])["observed"].agg(["sum","size"]).reset_index()
    hist=hist.sort_values([*keys,"probability"],ascending=[True]*len(keys)+[False])
    groups=hist.groupby(keys,sort=False)
    hist["observed"]=groups["sum"].transform("sum")
    hist["days"]=groups["size"].transform("sum")
    hist["hits"]=groups["sum"].cumsum()
    hist["alarms"]=groups["size"].cumsum()
    hist["false_alarms"]=hist.alarms-hist.hits
    hist["misses"]=hist.observed-hist.hits
    hist["precision"]=hist.hits/hist.alarms
    hist["recall"]=hist.hits/hist.observed.replace(0,np.nan)
    hist["false_positive_rate"]=hist.false_alarms/(hist.days-hist.observed).replace(0,np.nan)
    return hist.drop(columns=["sum","size"]).rename(columns={"probability":"threshold"})


def spread_steps(convergence,overall):
    """Preserve the pilot's smaller population and separate interval-only corrections."""
    rows=[]
    for x in convergence:
        if x["basis"]!="v2_corrected":
            continue
        rows.append(dict(x,mode="B",lead=90,stage="5",step="convergence_"+x["law"]+"_"+str(x["paths"]),
                         quarter="FY26Q4",training_basis=x["basis"],comparison="Single-quarter nested pilot",
                         margin_mode="algebraic",status="scored",intensity=0.0))
    for x in overall:
        if (x["basis"]!="v2_corrected" or x["model"] not in CENTRES or x["law"]!="coherent" or
                x["paths"]!=50 or x["fleet"]!="dated" or x["cells"]!=15):
            continue
        valid="calibrated_coverage80" in x
        rows.append(dict(x,mode="B",stage="5",step=x["model"]+"_marginal_"+str(x["intensity"]),
                         training_basis=x["basis"],margin_mode="algebraic",
                         comparison="Marginal bands only. Raw path scores unchanged." if valid else
                                    "Marginal calibration withheld. Raw scores shown.",
                         status="raw_and_marginal" if valid else "abstain_calibration",
                         change_coverage_pp=100*(x["calibrated_coverage80"]-x["coverage80"]) if valid else None,
                         change_width_mw=(x["calibrated_width80"]-x["width80"]) if valid else None))
    return pd.DataFrame(rows)


def build_scorecard(frame, fleet5, folds, census, exceptions, manifest):
    frozen=frozen_rows()
    gains=paired_gains(frame)
    step_rows=event_table(frame)
    waterfall_rows=waterfall(frame,frozen)
    uncertainty=uncertainty_rows(frame,frozen)
    residual=residual_rows(folds)
    primary=frame[frame.primary]
    coherent = frame[(frame.model==BASELINE)&(frame.law=="coherent")&(frame.paths==50)&~frame.target_only]
    scaling=[]
    for (basis,lead,quarter),part in coherent.groupby(["basis","lead","quarter"]):
        pivot=part.pivot(index="region",columns="fleet",values="b4_mse")
        ensure(len(pivot)==5 and not pivot.isna().any().any(),"Fleet coverage mismatch")
        a,b=pivot.stale.mean(),pivot.dated.mean()
        scaling.append(dict(quarter=quarter,lead=lead,basis=basis,law="coherent",paths=50,route=BASELINE,
                            n=int(part.b4_n.sum()//2),stale_mse=a,dated_mse=b,mse_reduction=a-b,reduction_fraction=1-b/a))
    scaling=pd.concat([fleet5,pd.DataFrame(scaling)],ignore_index=True)
    fleet_summary=[]
    for (basis,lead,law),g in scaling.groupby(["basis","lead","law"]):
        ensure(len(g)==3,"Three quarters required")
        a,b=g.stale_mse.mean(),g.dated_mse.mean()
        aw,bw=(np.average(g[k],weights=g.n) for k in ("stale_mse","dated_mse"))
        fleet_summary.append(dict(basis=basis,lead=lead,law=law,paths=int(g.paths.iloc[0]),n=int(g.n.sum()),
                                  stale_mse=a,dated_mse=b,mse_reduction=a-b,reduction_fraction=1-b/a,
                                  weighted_stale_mse=aw,weighted_dated_mse=bw,weighted_reduction_fraction=1-bw/aw,
                                  five_percent_effect=bool(b<=.95*a), each_quarter_improved=bool((g.mse_reduction>0).all())))
    by_mode=aggregate_rows(primary,["basis","mode","lead","model"])
    by_region=aggregate_rows(primary,["basis","mode","lead","model","region"])
    dist=frame[(frame["mode"]=="B")&(~frame.target_only)&frame.model.isin([BASELINE,*CENTRES,RESIDUAL])]
    overall=aggregate_rows(dist,["basis","lead","model","law","paths","fleet","intensity"])
    coverage=aggregate_rows(dist,["basis","lead","model","law","paths","fleet","intensity","region"])
    pilot=dist[(dist.quarter=="FY26Q4")&(dist.lead==90)&
               (((dist.model==BASELINE)&(dist.fleet=="stale")&dist.law.isin(["daily","enumerated"]))|
                ((dist.model=="B1_v25")&(dist.fleet=="dated")&(dist.law=="coherent")))]
    convergence=aggregate_rows(pilot,["basis","model","law","paths","fleet"])
    for basis in BASES:
        for model in (BASELINE,"B1_v25"):
            items={x["paths"]:x for x in convergence if x["basis"]==basis and x["model"]==model}
            for m,n in ((5,50),(50,200),(200,400)):
                a,b=items[m],items[n]
                b["from_paths"]=m
                b["coverage_change_pp"]=100*(b["coverage80"]-a["coverage80"])
                b["expected_days_change_per_region"]=(b["full_expected"]-a["full_expected"])/5
                b["crps_change_mw"]=b["crps"]-a["crps"]
                split=pilot[(pilot.basis==basis)&(pilot.model==model)].pivot(index="region",columns="paths",values="full_expected")
                b["max_abs_region_days_change"]=float((split[n]-split[m]).abs().max())
                b["passes_mc_tolerance"]=bool(abs(b["coverage_change_pp"])<=2 and b["max_abs_region_days_change"]<=1)
    waterfall_rows=pd.concat([waterfall_rows,spread_steps(convergence,overall)],ignore_index=True)
    combined=pd.concat([frozen,frame],ignore_index=True)
    reliability=census.copy()
    reliability["bin"]=np.minimum(9,(reliability.probability*10).astype(int))
    bins=reliability.groupby(["mode","lead","region","model","window","bin"]).agg(
        mean_probability=("probability","mean"),frequency=("observed","mean"),days=("observed","size")).reset_index()
    evidence={
        "rolling_scores_v25.csv":combined, "ablation_waterfall.csv":waterfall_rows,
        "b1_steps_ablation.csv":step_rows, "c1_residual_ablation.csv":residual,
        "uncertainty_calibration_summary.csv":uncertainty, "fleet_scaling_ablation.csv":scaling,
        "fleet_scaling_summary.csv":fleet_summary,"target_refit_bridge.csv":gains,
        "model_family_summary.csv":by_mode,"model_family_by_region.csv":by_region,
        "uncertainty_by_region.csv":coverage,"uncertainty_by_lead.csv":overall,"convergence_pilot.csv":convergence,
        "event_reliability.csv":bins,"event_precision_recall.csv":thresholds(census),
    }
    files=[table(E/name,rows) for name,rows in evidence.items()]
    files.append(parquet(E/"event_daily.parquet",census))
    promotions=promotion_evidence(folds)
    files.append(put(E/"promotion_decisions_v25.json",promotions))
    decisions=[]
    for route,raw in promotions["all_candidates"].items():
        for item in raw["decisions"]:
            decisions.append(dict(region=item["region"],lead=item["lead"],candidate=route,
                                  point=item.get("point_eligible"),event=item.get("event_eligible"),
                                  pass_coverage=item.get("coverage_in_range"),eligible=item["research_eligible"],
                                  selected=promotions["routes"][str(item["lead"])][item["region"]]==route,
                                  reason=", ".join(item["failed_gates"]), promoted=False))
    files.append(table(E/"decisions.tsv",decisions,sep="\t"))
    files.append(put(E/"gates.json",dict(research_only=True,promoted=False,
                  protocol_sha256=digest(PROTOCOL),decision_sha256=sha256_file(E/"promotion_decisions_v25.json"),
                  coverage_bounds=[.72,.88],minimum_initial_days=180,raw_paths_for_gates=True,
                  qualified_routes=promotions["decisions"],adjusted_tests=promotions["multiplicity"],
                  missing=["Receipt verification","Independent prospective confirmation","Reconciled network event reference"],
                  point_and_event_rules="bidstack.promotion.promote_v25 evaluated against both controls",
                  eligibility_rule="All point, event and raw coverage checks plus lead-level coverage",
                  selected_leads=promotions["routes"],fleet=fleet_summary,convergence=convergence)))
    effect=pd.DataFrame(by_mode)
    corrected=effect[effect.basis=="v2_corrected"]
    summary=dict(cells=len(frame), published_rows=len(frozen), paired_primary_rows=len(primary),
                 modes=sorted(frame["mode"].unique()),leads=sorted(frame.lead.unique()),regions=REGIONS,
                 quarters=QUARTERS, days_per_region=273, exposure_region_days_per_lead_mode=273*5,
                 hourly_knot_labels_per_lead_mode=273*5*24*10,
                 source_population=manifest["paired_grid"], max_block_error_mw=frame.max_block_mean_error_mw.max(),
                 counts_by_basis_mode_lead=primary.groupby(["basis","mode","lead"],as_index=False).size().to_dict("records"),
                 cohort_exceptions=exceptions, fleet=fleet_summary, corrected_primary=corrected.to_dict("records"),
                 convergence=convergence, event_abstentions="T-90 residuals, innovations and calibration are ineligible. No fitted alert maps.",
                 controls="Published historical rows use a different screen. Assess target migration using matched refits and the label-only rescoring.",
                 interval_claim="Corrected bands are marginal only. Raw paths supply CRPS, events and gates.",
                 research_only=True, promoted=False)
    # DataFrame optional metrics become NaN. JSON uses explicit null.
    summary["corrected_primary"]=corrected.astype(object).where(corrected.notna(),None).to_dict("records")
    files.append(put(E/"scorecard.json",summary))
    return promotions,files


def fit_final(promotions,manifest):
    """The bundle identities are sealed before any boundary observations are opened."""
    options=dict(intensity=0.,repricing="tiered",b3_blend=1.,sigma_lgc=3.)
    routes=promotions["routes"]
    identity = digest(dict(inputs=manifest["dependency_id"],selection=sha256_file(E/"promotion_decisions_v25.json"),
                           model=promotion._v25_sources(),options=options,origin=str(END),seed=FORWARD_SEED))
    path=E/"bundle_manifest.json"
    if path.exists():
        saved=read(path)
        ensure(saved["input_sha256"]==identity and saved["routes"]==routes, "Stale sealed research bundle")
        for lead,record in saved["bundles"].items():
            predictor=promotion.load_v25_bundle(record["sha256"])
            ensure(predictor.routes==routes[lead] and predictor.model.last==END-v.DAY and
                   predictor.model.origin==END and predictor.model.lead_days==int(lead),"Unexpected fit cutoff or routes")
        return saved
    ensure(not (E/"boundary_seal.json").exists(), "Do not refit after opening the boundary")
    data=v.load_stage_a()
    ensure(data.source_sha256==manifest["source_sha256"]["v2_corrected"] and
           data.blocks.calendar_date.max()==END-v.DAY, "Training source or cutoff drift")
    bundles={}
    for lead in (90,1):
        event("active",f"fit_final_{lead}",routes=routes[str(lead)])
        budget.reserve(200_000_000,"research bundle",fresh=True)
        stamp=promotion.fit_v25_bundle(data,routes=routes[str(lead)],origin="2026-07-01",
                                       root=promotion.V25_ROOT,seed=42,lead_days=lead,predictor_options=options)
        predictor=promotion.load_v25_bundle(stamp,root=promotion.V25_ROOT)
        ensure(predictor.routes==routes[str(lead)] and predictor.model.last==END-v.DAY and
               predictor.model.origin==END and not predictor.model.error_libraries, "Final model scope mismatch")
        file=promotion.V25_ROOT/(stamp+".joblib")
        bundles[str(lead)]=dict(sha256=stamp,path=rel(file),bytes=file.stat().st_size,
                                routes=predictor.routes,options=predictor.options,fit=predictor.model.audit,
                                model_id=predictor.model_id,role="dated forward" if lead==90 else "boundary diagnostic only")
    record=dict(input_sha256=identity,primary_sha256=bundles["90"]["sha256"],routes=routes,bundles=bundles,
                research_only=True,promoted=False,strict_receipts=False,origin="2026-07-01",
                train_last="2026-06-30",boundary_data_consumed=False,seed=42)
    put(path,record,locked=True)
    return record


def results(dependencies,telemetry,guards):
    manifest=checked_manifest(dependencies)
    if (E/"results_manifest.json").exists():
        sealed=sealed_inputs(dependencies)
        for lead,entry in sealed["bundles"].items():
            predictor=promotion.load_v25_bundle(entry["sha256"])
            ensure(predictor.model.last==END-v.DAY and predictor.model.origin==END and
                   predictor.routes==sealed["routes"][lead] and predictor.model.lead_days==int(lead),
                   "Changed research fit")
        event("reused","route_selection",routes=sealed["routes"])
        return
    collected=collect(manifest)
    promotions,files=build_scorecard(*collected,manifest)
    del collected
    gc.collect()
    bundles=fit_final(promotions,manifest)
    files.extend([E/"fold_manifest.json",E/"bundle_manifest.json",E/"dependencies.json"])
    index=dict(dependency_id=manifest["dependency_id"],artifacts=hashes(files),
               primary=bundles["primary_sha256"],solver_calls=guards,lp_dispatch_enabled=False)
    put(E/"results_manifest.json",index,locked=True)
    event("completed","route_selection",routes=promotions["routes"], resources=telemetry())


def sealed_inputs(dependencies):
    results=read(E/"results_manifest.json")
    ensure(results["dependency_id"]==digest(dependencies), "Stale rolling inputs")
    verify_files(results["artifacts"])
    record=read(E/"bundle_manifest.json")
    ensure(record["train_last"]=="2026-06-30" and record["origin"]=="2026-07-01" and
           not record["boundary_data_consumed"] and record["research_only"], "Unsealed fit")
    return record


# ---- One-way Q3 evaluation. Holdout frames never enter a fit, donor library or gate. ----
BOUNDARY_DAYS = pd.date_range(END, "2026-09-30")
BOUNDARY_REGIONS = ("NSW1","QLD1")
B4_PRICES = ["q_0","q_100","q_300"]
BOUNDARY_FILE = D/"boundary"/"sealed_b4_predictions.parquet"
SEAL = E/"boundary_seal.json"


def boundary_drivers(history,plan):
    """Materialize one frozen June cross-section for the diagnostic only.

    ModeBDrivers disallows this calendar by design. Build the separate, fixed
    diagnostic on the v1 draws, using the same physical-unit denominators. No
    observed delivery capacities, newly observed entrants or post-June inputs.
    """
    from bidstack.contracts.roster import build_dated_registry, origin_active_fleet_capacity
    from bidstack.layer2.v25_lean import eligible_history
    ensure(history.calendar_date.max()==END-v.DAY and plan.donor.max()<END,"Late boundary features")
    train=eligible_history(history,END)
    days=pd.DatetimeIndex(plan.calendar_date.unique()).sort_values()
    registry=build_dated_registry()
    registry.loc[registry.valid_to.eq(END),"end_known_at"]=pd.NaT
    fleet=origin_active_fleet_capacity(END,train.calendar_date.unique().tolist()+days.tolist(),registry)
    fleet.rename(columns={"delivery_date":"calendar_date"},inplace=True)
    for x in (train,fleet):
        x["physical_key"]=v._physical_entity(x.model_entity)
    keys=["calendar_date","physical_key"]
    support=fleet.set_index(keys,verify_integrity=True).active_mw
    denom=support.reindex(pd.MultiIndex.from_frame(train[keys])).to_numpy()
    train["share"]=(train.maxavail_mw/np.where(denom>0,denom,np.nan)).clip(0,1)
    transfer=["physical_key","block_id"]
    shares=train.set_index(["calendar_date",*transfer],verify_integrity=True).share
    fallback=shares.groupby(level=transfer).median()
    delivery=fleet[fleet.calendar_date.isin(days)].copy()
    meta=train.drop_duplicates("model_entity",keep="last").set_index("model_entity")
    for c in ("station","portfolio_resolved"):
        delivery[c]=delivery.model_entity.map(meta[c]).fillna(delivery.model_entity)
    delivery.loc[delivery.physical_key.eq("QLD1__YABULU"),"station"]="YABULU"
    x=plan.merge(delivery,on="calendar_date").merge(pd.DataFrame({"block_id":engine.BLOCKS}),how="cross")
    x=x.sort_values(["path_id","calendar_date","block_id","model_entity"],ignore_index=True)
    idx=pd.MultiIndex.from_frame(x[["donor",*transfer]])
    rate=shares.reindex(idx).reset_index(drop=True)
    x["capacity_fallback"]=rate.isna()
    x["maxavail_mw"]=rate.fillna(fallback.reindex(idx.droplevel(0)).reset_index(drop=True)).fillna(0)*x.active_mw
    net=train.groupby(["calendar_date","block_id","region_id"],observed=True).net_load_mw.mean()
    x["net_load_mw"]=net.reindex(pd.MultiIndex.from_frame(x[["donor","block_id","region_id"]])).to_numpy()
    for c in v.FUELS:
        x[c]=train[c].dropna().iloc[-1]
    ensure(x.maxavail_mw.between(0,x.active_mw).all() and x.net_load_mw.notna().all(),"Invalid boundary inputs")
    return x


def sealed_allocations(predictor,frame):
    """Read fitted point-allocation tables, with no date mutation or model fit.

    The general predict() API explicitly prohibits all Q3 requests. This dedicated
    historical bridge consumes issued scenario rows only and has no learning path.
    Cross-check against normal inference on a disjoint, eligible delivery calendar.
    """
    from bidstack.layer2 import v25_lean as lean
    from bidstack.layer2.benchmarks import prepare, vre_weights
    from bidstack.layer2.contracts import normalize
    from bidstack.layer3.trained import check_curves
    model=predictor.model
    ensure(model.last==END-v.DAY and model.origin==END and model.lead_days==1,
           "Only the sealed boundary model is eligible")
    ensure(set(predictor.routes.values())<=set(CENTRES) and not predictor.options["intensity"]
           and not set(Q_COLS).intersection(frame.columns) and frame.donor.max()<END,
           "A boundary input must be a predeclared point forecast with no label columns")
    x=prepare(frame)
    x["station"]=x.station.fillna(x.model_entity)
    routes=x.region_id.map(predictor.routes)
    ref=model._reference(x)
    weights=np.zeros((len(x),11))
    b2=routes.str.startswith("B2_")
    if b2.any():
        vector=model._b2(x,ref,routes,FORWARD_SEED,predictor.options["repricing"],
                         predictor.options["b3_blend"],{},False)
        weights[b2]=vector[b2]
    for name in routes[~b2].unique():
        mask=routes.eq(name)
        method=model._b1 if name=="B1_v25" else model._c1
        weights[mask]=method(x.loc[mask],ref.loc[mask],name)
    vre=x.fuel.isin(["wind","solar"])
    weights[vre]=lean._base_shares(ref.loc[vre],"B1_seasonal_mean")
    cap=x.maxavail_mw.to_numpy(float)
    offered=cap*weights.sum(1).clip(0,1)
    ref["sigma_lgc"]=predictor.options["sigma_lgc"]
    w=vre_weights(x,ref,normalize(weights))
    values=np.column_stack((np.minimum(w.cumsum(1)[:,:10],1)*offered[:,None],offered,cap))
    out=x[ID_COLS].copy()
    out[list(engine.MW)]=check_curves(values)
    return out


def verify_adapter(predictor,history):
    days=pd.date_range("2026-10-01",periods=10)
    plan=v.path_plan(history,days,END,n_paths=2,seed=SEED,law="daily")
    native=v.ModeBDrivers(history,plan,END).frame()
    replica=boundary_drivers(history,plan[["calendar_date","path_id","donor"]])
    keys=[*ID_COLS,"maxavail_mw","net_load_mw","station","portfolio_resolved",*v.FUELS]
    pd.testing.assert_frame_equal(native[keys],replica[keys],check_exact=True,check_dtype=False)
    actual=predictor.model.predict(native,predictor.routes,seed=FORWARD_SEED,**predictor.options).df
    shadow=sealed_allocations(predictor,replica)
    pd.testing.assert_frame_equal(actual[ID_COLS],shadow[ID_COLS],check_exact=True)
    gap=float(abs(shadow[list(engine.MW)]-actual[list(engine.MW)]).to_numpy().max())
    ensure(gap==0, "Sealed model adapter changed an offer")
    return dict(days=len(days),paths=2,blocks=len(shadow),maximum_offer_gap_mw=gap,
                period="1–10 October 2026, synthetic delivery drivers only, no observed outcomes")


def seal_predictions(record):
    from bidstack.validation import campaign as historic
    if SEAL.exists():
        saved=read(SEAL)
        ensure(saved["results_sha256"]==sha256_file(E/"results_manifest.json") and
               saved["forecast_sha256"]==sha256_file(BOUNDARY_FILE), "Boundary seal invalid")
        return saved
    ensure(not (E/"q3_2026_v25_eval.json").exists(),"Boundary evaluation is permanent")
    legacy,digest_v1=promotion.load_bundle()
    model=promotion.load_v25_bundle(record["bundles"]["1"]["sha256"])
    modern=pd.read_parquet(D/"blocks.parquet")
    parity=verify_adapter(model,modern)
    history=historic.eligible(pd.read_parquet(V1/"blocks.parquet"),END)
    old=historic.scenario(history,BOUNDARY_DAYS)
    plan=old[["path_id","calendar_date","donor"]].drop_duplicates()
    ensure(len(plan)==460 and not plan.duplicated(["path_id","calendar_date"]).any() and
           plan.donor.max()<END and legacy["origin"]==END, "Wrong boundary plan or model")
    plan_path=parquet(E/"path_plan"/"boundary_v1_common.parquet",plan)
    corrected=boundary_drivers(modern,plan)
    keys=["path_id","calendar_date","model_entity","region_id","fuel","block_id"]
    a,b=[x.sort_values(keys).reset_index(drop=True) for x in (old,corrected)]
    pd.testing.assert_frame_equal(a[keys+["donor"]],b[keys+["donor"]],check_exact=True,check_dtype=False)
    columns=["calendar_date","path_id","region_id","model_entity","fuel","maxavail_mw",*B4_PRICES]
    tables=[]
    for r in BOUNDARY_REGIONS:
        route=legacy["routes"]["1"][r]
        baseline=legacy["models"]["C1_short" if route=="C1" else route]
        q=baseline.predict(old,dict(origin=END,seed=42)).df
        tables.append(q.loc[q.block_id.eq(B4)&q.region_id.eq(r),columns].assign(model="v1",route=route))
    for _,part in corrected.groupby("path_id",sort=True):
        q=sealed_allocations(model,part)
        take=q.block_id.eq(B4)&q.region_id.isin(BOUNDARY_REGIONS)
        z=q.loc[take,columns].copy()
        z["model"]="v25_lean"
        z["route"]=z.region_id.map(model.routes)
        tables.append(z)
    panel=pd.concat(tables,ignore_index=True).sort_values(["model","path_id","calendar_date","region_id","model_entity"])
    ensure(panel.groupby(["region_id","calendar_date","model"]).path_id.nunique().eq(5).all() and
           not panel.duplicated(["model","calendar_date","region_id","path_id","model_entity"]).any() and
           np.isfinite(panel[["maxavail_mw",*B4_PRICES]]).all().all(), "Incomplete sealed predictions")
    path=parquet(BOUNDARY_FILE,panel)
    seal=dict(sealed_at_utc=utc_now_iso(),origin="2026-07-01",train_last="2026-06-30",seed=SEED,
              forecast_sha256=sha256_file(path),prediction_file=rel(path),prediction_rows=len(panel),
              route_maps=dict(v1=legacy["routes"]["1"],v25_lean=model.routes),forecast_only=True,
              v1_sha256=digest_v1,v25_sha256=record["bundles"]["1"]["sha256"],parity=parity,
              path_plan_sha256=sha256_file(plan_path),donor_years={str(k):int(v) for k,v in plan.donor.dt.year.value_counts().items()},
              scenario_rows=len(corrected),capacity_fallback_rows=corrected.capacity_fallback.sum(),
              driver_digest=sha_frame(corrected[keys+["donor","maxavail_mw","net_load_mw"]]),
              results_sha256=sha256_file(E/"results_manifest.json"))
    put(SEAL,seal,locked=True)
    event("completed","boundary_forecasts_sealed_before_labels",digest=seal["forecast_sha256"])
    return seal


def boundary_labels(basis,seal):
    """This is the only scoring loader for Q3. Never return data to rolling or promotion."""
    ensure(SEAL.exists() and sha256_file(BOUNDARY_FILE)==seal["forecast_sha256"],"Forecast seal required")
    manifest=rebuild.EVAL/"manifest.json"
    index=read(E/"stage_0b_manifest.json")["outputs"]
    ensure(sha256_file(manifest)==index[rel(manifest)]["sha256"],"Q3 manifest drift")
    source=read(manifest)
    ensure(source["population"]=="evaluation_only" and tuple(source["regions"])==BOUNDARY_REGIONS,
           "Wrong boundary scope")
    paths=[]
    for month in rebuild.Q3:
        pair=source["months"][month]["pairs"]["entity_hourly"][basis]
        path=ROOT/pair["path"]
        ensure(sha256_file(path)==pair["sha256"],"Changed evaluation target")
        paths.append(path)
    x=pd.read_parquet(paths)
    x["hour_start"]=nem_series(x.hour_start)
    x=x[x.hour_start.between(END,"2026-10-01",inclusive="left") & x.block_id.eq(B4)].copy()
    x["calendar_date"]=x.hour_start.dt.normalize()
    keys=["calendar_date","region_id","model_entity","fuel"]
    ensure(set(x.region_id)==set(BOUNDARY_REGIONS) and
           not x.duplicated(["hour_start","model_entity"]).any() and
           x.groupby(keys,observed=True).size().eq(5).all() and
           x.groupby("region_id",observed=True).hour_start.nunique().eq(460).all() and
           x.hour_start.dt.hour.between(16,20).all(), "Incomplete boundary hours")
    for c in ("maxavail_mw",*B4_PRICES):
        x[c]=x[c+"_u16"].astype(float)*.5
    means=x.groupby(keys,observed=True)[["maxavail_mw",*B4_PRICES]].mean().reset_index()
    # Mirror pipeline.read_panel and promotion.confirmation exactly. Float32
    # rounding occurs after summing contemporaneous entities within each hour.
    hourly=x.groupby(["region_id","calendar_date","hour_start"],observed=True)[B4_PRICES].sum()
    ensure(np.array_equal(hourly, hourly.astype("float32")), "Inexact packed regional sum")
    regional=hourly.astype("float32").groupby(level=[0,1],observed=True).mean()
    precise=hourly.groupby(level=[0,1],observed=True).mean()
    ensure(np.array_equal(regional,precise.astype("float32")), "Unexpected v1 reduction order")
    if basis=="v1_legacy":
        original=pipeline.read_panel("entity_hourly",holdout=True)
        original=original.loc[original.block_id.eq(B4)].groupby(
            ["region_id","calendar_date","hour_start"],observed=True)[B4_PRICES].sum().groupby(
                level=[0,1],observed=True).mean()
        for r in BOUNDARY_REGIONS:
            pd.testing.assert_frame_equal(original.loc[r],regional.loc[r],check_exact=True)
    return means,regional,dict(files=hashes(paths+[manifest]),hourly_rows=len(x),days=x.calendar_date.nunique(),
                      partial_hours=int((x.intervals<12).sum()),b4_rows=len(means),
                      max_float32_rounding_mw=float(abs(regional-precise).to_numpy().max()),
                      original_pipeline_verified=basis=="v1_legacy",
                      active_keys=sha_frame(x.sort_values(["hour_start","model_entity"])[["hour_start","region_id","model_entity","intervals"]]))


def split_capacity(frame, knot, basis, model, region):
    """Signed path-mean attribution. It is not an additive explanation of median MAE."""
    a,b=frame.maxavail_mw_f.to_numpy(),frame.maxavail_mw_y.to_numpy()
    q,y=frame[knot+"_f"].to_numpy(),frame[knot+"_y"].to_numpy()
    ensure((q>=0).all() and (y>=0).all() and (q<=a+1e-8).all() and (y<=b+1e-8).all(),
           "Invalid Q3 amount or ceiling")
    s=np.divide(q,a,out=np.zeros_like(q),where=a>0)
    t=np.divide(y,b,out=np.zeros_like(y),where=b>0)
    details=pd.DataFrame(dict(
        fuel=frame.fuel.to_numpy(), status=np.select([(a>0)&(b>0),(a>0)&(b==0),(a==0)&(b>0)],
                         ["both_positive","forecast_only_positive","observed_only_positive"],default="both_zero"),
        forecast_mw=q,observed_mw=y,forecast_capacity_mw=a,observed_capacity_mw=b,
        delta_q_mw=q-y,capacity_first_capacity_mw=(a-b)*t,capacity_first_share_mw=(s-t)*a,
        share_first_capacity_mw=(a-b)*s,share_first_share_mw=(s-t)*b,
        symmetric_capacity_mw=(a-b)*(s+t)/2,symmetric_share_mw=(s-t)*(a+b)/2))
    sums=[]
    for method in ("capacity_first","share_first","symmetric"):
        sums.append(float(abs(details.delta_q_mw-details[method+"_capacity_mw"]-details[method+"_share_mw"]).max()))
    ensure(max(sums)<1e-9,"Capacity and share effects did not reconcile")
    rows=[]
    def append(x,fuel,state):
        total=x.select_dtypes(include="number").sum()/460
        rows.append(dict(basis=basis,model=model,region=region,knot=knot,fuel=fuel,status=state,
                         rows=len(x),denominator_path_days=460,**total.to_dict()))
    append(details,"ALL","ALL")
    for fuel,part in details.groupby("fuel",observed=True):
        append(part,fuel,"ALL")
        for status,z in part.groupby("status",observed=True):
            append(z,fuel,status)
    for state,part in details.groupby("status",observed=True):
        append(part,"ALL",state)
    return rows,max(sums)


def score_boundary(predictions, labels, basis, regional):
    records, daily, splits = [],[],[]
    max_error=0.
    for region in BOUNDARY_REGIONS:
        actual = labels[labels.region_id.eq(region)].copy()
        precise=actual.groupby("calendar_date",observed=True)[B4_PRICES].sum().reindex(BOUNDARY_DAYS)
        y=regional.loc[region].reindex(BOUNDARY_DAYS)
        ensure(np.array_equal(precise.astype("float32"),y),"Regional and entity totals disagree")
        forecasts={}
        for model in ("v1","v25_lean"):
            part=predictions[predictions.region_id.eq(region)&predictions.model.eq(model)]
            keys=["calendar_date","region_id","model_entity","fuel"]
            joined=part.merge(actual,how="outer",on=keys,suffixes=("_f","_y"),indicator=True,validate="m:1")
            ensure(joined._merge.eq("both").all() and len(joined)==5*len(actual) and
                   joined.groupby(keys,observed=True).path_id.nunique().eq(5).all(), "Boundary anti-join failure")
            panel=part.groupby(["calendar_date","path_id"],observed=True)[B4_PRICES].sum()
            forecast=panel.groupby("calendar_date").median().reindex(BOUNDARY_DAYS)
            ensure(np.isfinite(forecast-y).all().all() and len(panel)==460, "Boundary prediction incomplete")
            error=forecast-y
            forecasts[model]=dict(route=part.route.iloc[0],mae_mw=float(abs(error).to_numpy().mean()),
                                  full_precision_mae_mw=float(abs(forecast-precise).to_numpy().mean()),
                                  mae_by_knot_mw=abs(error).mean().to_dict(),signed_by_knot_mw=error.mean().to_dict())
            for k in B4_PRICES:
                pieces,gap=split_capacity(joined,k,basis,model,region)
                max_error=max(max_error,gap)
                splits+=pieces
                ensure(abs(pieces[0]["delta_q_mw"]-(panel[k].mean()-precise[k].mean()))<1e-8,
                       "Path-mean and split disagree")
                for date in BOUNDARY_DAYS:
                    daily.append(dict(basis=basis,region=region,day=str(date.date()),model=model,knot=k,
                                      actual_mw=float(y.loc[date,k]),full_precision_actual_mw=precise.loc[date,k],
                                      median_mw=forecast.loc[date,k],signed_mw=error.loc[date,k],
                                      absolute_mw=abs(error.loc[date,k])))
        before,after=forecasts["v1"],forecasts["v25_lean"]
        reduction=before["mae_mw"]-after["mae_mw"]
        result=dict(basis=basis,region=region,days=92,evening_hourly_slots=460,paths=5,unmatched_entities=0,
                    v1_route=before["route"],v25_route=after["route"],v1_mae_mw=before["mae_mw"],
                    v25_mae_mw=after["mae_mw"],reduction_mw=reduction,reduction_pct=100*reduction/before["mae_mw"],
                    v1_full_precision_mae_mw=before["full_precision_mae_mw"],
                    v25_full_precision_mae_mw=after["full_precision_mae_mw"])
        for key,m in [("v1","v1"),("v25","v25_lean")]:
            for k in B4_PRICES:
                result[key+"_"+k+"_mae_mw"]=forecasts[m]["mae_by_knot_mw"][k]
                result[key+"_"+k+"_bias_mw"]=forecasts[m]["signed_by_knot_mw"][k]
                for piece in splits:
                    if (piece["region"]==region and piece["model"]==m and piece["knot"]==k and
                            piece["fuel"] in ("ALL","battery") and piece["status"]=="ALL"):
                        label=key+"_"+k+"_"+piece["fuel"].lower()+"_"
                        result.update({label+name:value for name,value in piece.items() if name.endswith("_mw")})
        records.append(result)
    return records,daily,splits,max_error


def boundary(dependencies,telemetry,guards):
    bundle=sealed_inputs(dependencies)
    output=E/"q3_2026_v25_eval.json"
    if output.exists():
        prior=read(output)
        ensure(prior["seal_sha256"]==sha256_file(SEAL) and prior["seal"]["results_sha256"]==sha256_file(E/"results_manifest.json"),
               "Boundary result cannot be rebound to other forecasts")
        verify_files(prior["files"])
        return
    seal=seal_predictions(bundle)
    ensure(seal["results_sha256"]==sha256_file(E/"results_manifest.json"), "Unsealed selection")
    gc.collect()
    predictions=pd.read_parquet(BOUNDARY_FILE)
    frozen=read(OLD/"q3_2026_confirmation.json")
    ensure(frozen["sha256"]==seal["v1_sha256"],"Wrong historic bundle")
    rows,daily,splits,errors=[],[],[],[]
    sources={}
    for basis in reversed(BASES):
        labels,regional,sources[basis]=boundary_labels(basis,seal)
        records,by_day,parts,gap=score_boundary(predictions,labels,basis,regional)
        errors.append(gap)
        if basis=="v1_legacy":
            for row in records:
                reference=frozen["regions"][row["region"]]
                mismatch=max([abs(row["v1_mae_mw"]-reference["mean_mw"])]+
                             [abs(row["v1_"+k+"_mae_mw"]-reference["mae"][k]) for k in B4_PRICES])
                row["frozen_max_mae_difference_mw"]=mismatch
                ensure(mismatch<1e-9 and row["v1_route"]==reference["route"],"Frozen Q3 replay mismatch")
        rows+=records
        daily+=by_day
        splits+=parts
    ensure(sources["v1_legacy"]["active_keys"]==sources["v2_corrected"]["active_keys"],"Mismatched Q3 observations")
    files=[table(E/"q3_2026_v25_eval.csv",rows),table(E/"q3_2026_daily.csv",daily),
           table(E/"q3_2026_capacity_share.csv",splits),SEAL,BOUNDARY_FILE,E/"path_plan"/"boundary_v1_common.parquet"]
    result=dict(population="evaluation_only", research_only=True, promoted=False,lp_dispatch_enabled=False,
                solver_calls=guards,scope="Previously inspected quarter boundary. No genuine T-1 or T-90 claim, tuning or confirmation.",
                method="Daily 16:00–21:00 NEM submitted B4 depth. Sum concurrent entities within each path before the path median. Compare with five-hour observed means at 0, 100 and 300 AUD/MWh. Both label sets use the historical float32 regional mean after hourly sums. The companion full-precision columns and capacity/share analysis preserve unrounded entity means.",
                replay_note="A first float64 comparison differed by up to 0.000041 MW per legacy knot. Reproducing the archived pipeline's reduction order reconciles the baseline without changing the forecast seal or fitting any new model.",
                interpretation="Signed path-mean forecast minus observed offers. MAE of the path median is nonlinear. Entry and exit states use a zero share at zero MW and are reported separately.",
                formulas=dict(capacity_first=["(Af-Ay)*sy","(sf-sy)*Af"],share_first=["(Af-Ay)*sf","(sf-sy)*Ay"],
                              symmetric=["(Af-Ay)*(sf+sy)/2","(sf-sy)*(Af+Ay)/2"]),
                er_b02="ERB02 can enter NSW outcomes after 11 August. No historical fit or forecast roster uses this later observation.",
                seal=seal,seal_sha256=sha256_file(SEAL),sources=sources, aligned_against=sha256_file(OLD/"q3_2026_confirmation.json"),
                metrics=rows,attribution=[r for r in splits if r["status"]=="ALL"],max_identity_error_mw=max(errors),
                resources=telemetry(),files=hashes(files))
    put(output,result,locked=True)
    event("completed","boundary_alignment",max_error=result["max_identity_error_mw"],
          reductions=[(row["basis"],row["region"],row["reduction_mw"]) for row in rows])


# ---- Dated forecast. Both the engine and the exact factorial use the same predictor. ----
def packs():
    from bidstack.contracts.assumptions import as_v2, load_pack, parse_pack
    spec=PROTOCOL["forward"]
    ref=as_v2(load_pack().model_copy(update={"quarter":"2027Q1"}))
    data=ref.model_dump()
    window={k:spec[k] for k in ("start_nem","end_exclusive_nem")}
    data["outages"]["windows"]=[dict(window,scope="duid",id="ER01",remaining_mw=0)]
    data["weather"]["windows"]=[dict(window,region=region,temperature_delta_c=spec["heat_c"])
                                for region in spec["heat_regions"]]
    data["fuel"].update(gas_by_region_aud_gj=spec["gas"],lgc_aud_mwh=spec["lgc"])
    stress=parse_pack(data)
    ensure(ref.schema_version==stress.schema_version=="2.0","Expected dated scenario packs")
    return ref,stress


def schedule_check(base,stress,predictor):
    """Inspect raw forced states, local heat response and planned recovery separately."""
    draws=engine.Draws(base,200,42)
    ensure(draws.d==90 and draws.dates[31]=="2027-02-01" and draws.dates[52]=="2027-02-22",
           "Wrong NEM date grid")
    er=np.flatnonzero(draws.units.DUID.eq("ER01").to_numpy())
    ensure(len(er)==1,"Unexpected ER01 membership")
    j=int(er[0])
    a,b=[draws.planned_mw(p)[:,j] for p in (base,stress)]
    active=(np.arange(90)>=31)&(np.arange(90)<52)
    ensure(np.array_equal(a!=b,active) and (b[active]==0).all() and a[52]==b[52]==720,
           "Expected a 21-day 720 MW outage and exact recovery")
    av0=draws.availability(base,by_unit=True)[:,:,j].copy()
    av1=draws.availability(stress,by_unit=True)[:,:,j].copy()
    ensure(np.array_equal(av0[:,~active],av1[:,~active]) and (av1[:,active]==0).all(), "Forced-state leakage")
    x,y=engine.ScenarioInputs(draws,base),engine.ScenarioInputs(draws,stress)
    ensure(np.array_equal(x.requirement[:,~active],y.requirement[:,~active]) and
           np.array_equal(x.daily_mw[:,~active],y.daily_mw[:,~active]), "Direct outage or heat spill")
    heat={}
    for j,region in enumerate(REGIONS):
        delta=y.requirement[...,j]-x.requirement[...,j]
        capacity=y.daily_mw[...,draws.reg==j]-x.daily_mw[...,draws.reg==j]
        if region not in PROTOCOL["forward"]["heat_regions"]:
            ensure(not np.any(delta) and not np.any(capacity),"Non-target heat spill "+region)
        else:
            ensure(np.any(delta[:,active]),"Heat window was ineffective "+region)
        heat[region]=dict(heated=region in PROTOCOL["forward"]["heat_regions"],
                          max_abs_requirement_change_mw=float(abs(delta).max()),
                          max_abs_daily_capacity_change_mw=float(abs(capacity).max()),
                          mean_requirement_change_in_window_mw=float(delta[:,active].mean()),
                          changed_path_slots=int(np.count_nonzero(delta)))
        gas=PROTOCOL["forward"]["gas"].get(region,base.fuel.gas_aud_gj)
        ensure(np.all(y.fuel["gas_aud_gj"][:,j]==gas),"Regional gas collision")
    ensure(np.all(y.fuel["lgc_aud_mwh"]==25),"LGC not resolved")
    roster=draws.units
    ensure(roster.DUID.eq("CAPBES1").sum()==1 and not roster.DUID.eq("CAPBES1G").any(),
           "Double-counted CAPBES1")
    ensure("QLD1__KIDSPHES" in predictor.model.cold_starts, "Unverified operation at KIDSPHES")
    cold = roster[roster.model_entity.isin(predictor.model.cold_starts)].groupby("model_entity").registered_mw.sum()
    return dict(er01_outage_days=int(active.sum()),er01_start="2027-02-01",er01_end_exclusive="2027-02-22",
                planned_reference_mw=a.tolist(),planned_stress_mw=b.tolist(),available_reference_mean_mw=av0.mean(0).tolist(),
                available_stress_mean_mw=av1.mean(0).tolist(),recovered_planned_mw=b[52],
                recovery_matching_paths=int((av1[:,52]==av0[:,52]).sum()),
                recovery_nonzero_forced_state_paths=int(np.count_nonzero(av1[:,52])),
                identical_direct_availability_outside=True, heat=heat, unchanged_regions=["VIC1","TAS1"],
                heat_scope="Requirement and unit availability before any transfers. Global fuel and LGC still act across regions.",
                cold_start_excluded_registered_mw=cold.to_dict(), capbes1_registration_count=1,
                forward_basis="The forward engine uses end-June registered MW and common forced states. The fitted predictor removes unsupported cold-start entities. Rolling B uses historical unit peak support.",
                unknown_activity="No automatic full-capacity inference in rolling B. KIDSPHES 252/0, Yabulu 242/240, CAPBES1 125/100 MW registered/supported at the archive boundary.")


def forward_case(runner,pack,predictor,reference,stage,telemetry):
    """Tap the engine's own unrounded arrays exactly once, before summary reduction."""
    measured={}
    summarize=engine._offer_summary
    base_path=engine.Fleet.path
    def inspect(fleet):
        ensure(not fleet.include_lp_dispatch,"LP requested")
        d=fleet.draws
        raw=np.empty((d.n,d.d,5))
        seen=set()
        def capture(self,path_id,resolution,**opts):
            slots=base_path(self,path_id,resolution,**opts)
            if resolution=="hh" and opts.get("vre_supply_mode")=="submitted":
                ensure(path_id not in seen and slots.shape==(90,48,len(d.reg),12),
                       "Unexpected slot capture")
                for j in range(5):
                    raw[path_id,:,j]=slots[:,30:42,:,8][:,:,d.reg==j].sum(2).mean(1)
                seen.add(path_id)
                if len(seen)%50==0:
                    event("active",stage,paths=len(seen),resources=telemetry())
            return slots
        with patch.object(engine.Fleet,"path",capture):
            supply,offers=summarize(fleet)
        ensure(len(seen)==200 and supply.shape==(200,90,12,3,5),"Missing scenario paths")
        q=supply[:,:,:,2]
        local=q-fleet.x.requirement[:,:,30:42,:]
        minima=local.min(axis=2)
        means=q.mean(axis=2)
        quant=np.quantile(means,[.1,.5,.9],axis=0)
        measured.update(dates=d.dates,mean_mw=means.mean(0).tolist(),
                        mean_submitted_mw=raw.mean(0).tolist(),mean_b4_mw=q[:,:,2:].mean((0,2)).tolist(),
                        p10_mw=quant[0].tolist(),p50_mw=quant[1].tolist(),p90_mw=quant[2].tolist(),
                        tight_probability=(minima<0).mean(0).tolist(),mean_minimum_mw=minima.mean(0).tolist(),
                        mean_evening_requirement_mw=fleet.x.requirement[:,:,30:42,:].mean((0,2)).tolist(),
                        raw_array_sha256=sha256(q.tobytes()).hexdigest(),
                        requirement_sha256=sha256(fleet.x.requirement.tobytes()).hexdigest(),
                        direct_tight_days=(minima<0).sum(1).mean(0).tolist(),
                        path_depth_quantiles_mw=np.quantile(means.mean(1),[.1,.5,.9],axis=0).tolist())
        return supply,offers
    with patch.object(engine,"_offer_summary",inspect):
        file=runner.run_v25(pack,seed=42,n_paths=200,predictor=predictor,
                            include_lp_dispatch=False,reference_manifest=reference)
    ensure(safe(file).is_relative_to(D/"runs") and file.parent.name==sha256_file(file),"Forward destination or hash drift")
    m=engine.read_manifest(file)
    ensure(m["lp_dispatch_enabled"] is False and m["coupled_lp"] is None and m["solver"] is None
           and m["margin_mode"]=="algebraic" and m["predictor"]==predictor.model_id and m["routes"]==predictor.routes and
           m["prices"][2]==300 and m["n_paths"]==200 and m["seed"]==42,"Forward contract mismatch")
    ensure(m["assumption_pack"]["schema_version"]=="2.0" and m["schedule_sha256"]==engine.digest(m["resolved_schedule"]),
           "Incorrect resolved schedule")
    for key,actual in [("mean_depth_mw","mean_mw"),("mean_submitted_depth_mw","mean_submitted_mw")]:
        np.testing.assert_allclose(m[key][2],np.mean(measured[actual],axis=0),rtol=0,atol=1e-8)
    np.testing.assert_allclose(np.asarray(m["depth_quantiles_mw"])[:,2],measured["path_depth_quantiles_mw"],rtol=0,atol=1e-8)
    risk=[x for x in m["risk"] if x["price"]==300]
    ensure([x["region_id"] for x in risk]==REGIONS and all(x["mode"]=="algebraic" for x in risk),
           "Unexpected risk basis")
    np.testing.assert_allclose([x["mean"] for x in risk],measured["direct_tight_days"],rtol=0,atol=1e-12)
    ensure(m["lift_audit"]["max_block_mean_error_mw"]<1e-8,"Unreconciled slot lift")
    return dict(manifest=rel(file),sha256=sha256_file(file),daily=measured,lp_dispatch_enabled=False)


def shapley_evidence(base,case,predictor,telemetry):
    from bidstack.layer3.shapley import exact_shapley
    original=engine.Fleet.evening_supply
    labels=[]
    def count(fleet,*args,**kwargs):
        ensure(not fleet.include_lp_dispatch,"Forbidden Shapley setting")
        labels.append(len(labels)+1)
        event("active","exact_shapley",distinct_coalition=len(labels),resources=telemetry())
        return original(fleet,*args,**kwargs)
    with patch.object(engine.Fleet,"evening_supply",count):
        out=exact_shapley(base,case,seed=42,n_paths=200,predictor=predictor,include_lp_dispatch=False)
    ensure(out["lp_dispatch_enabled"] is False and out["margin_mode"]=="algebraic" and
           out["subset_count"]==32 and len(labels)==8, "Expected all 32 masks with 8 distinct packs")
    out["distinct_packs"]=len(labels)
    for metric in ("mean_depth_mw","tight_days"):
        item=out[metric]
        values=np.asarray(item["subsets"])
        ensure(values.shape==(32,3,5) and np.isfinite(values).all() and item["max_error"]<1e-9,
               "Invalid Shapley cube")
        contributions=np.zeros((5,3,5))
        for order in itertools.permutations(range(5)):
            mask=0
            for pillar in order:
                next_mask=mask|(1<<pillar)
                contributions[pillar]+=values[next_mask]-values[mask]
                mask=next_mask
        contributions/=math.factorial(5)
        official=np.asarray([item["contributions"][k] for k in out["pillars"]])
        err=float(abs(contributions-official).max())
        ensure(err<1e-9 and np.all(official[3:]==0) and np.array_equal(values,values[np.arange(32)%8]),
               "Permutation cross-check failed or unchanged groups moved")
        item["permutation_max_error"]=err
    return out


def forward(dependencies,telemetry,guards):
    record=sealed_inputs(dependencies)
    predictor=promotion.load_v25_bundle(record["primary_sha256"])
    base,stress=packs()
    cases={"reference":base,"stress":stress}
    # run_v25 validates a second time. WeatherWindow's unprovided numeric
    # defaults become floating-point values (1 -> 1.0, 0 -> 0.0) on that pass.
    # Bind the request identity to the original input, and the exported pack
    # and cache verification to the exact serialization used by the engine.
    resolved={k:engine.as_v2(engine.as_pack(pack)).model_dump() for k,pack in cases.items()}
    ensure(all(resolved[k]==pack.model_dump() for k,pack in cases.items()),
           "Validation changed a scenario assumption")
    saved=E/"forward_2027q1_v25_summary.json"
    if saved.exists():
        prior=read(saved)
        ensure(prior["model_digest"]==record["primary_sha256"] and prior["seed"]==42 and prior["n_paths"]==200 and
               prior["lp_dispatch_enabled"] is False and prior["shapley"]["lp_dispatch_enabled"] is False and
               prior["shapley"]["subset_count"]==32 and
               digest(prior["assumptions"])==digest(resolved),
               "Refusing to reuse a forward experiment with different inputs")
        verify_files(prior["files"])
        for item in prior["manifests"].values():
            manifest=engine.read_manifest(ROOT/item["manifest"])
            ensure(manifest["sources"]==engine._sources() and manifest["lp_dispatch_enabled"] is False,
                   "Forward source drift")
        event("reused","dated_scenarios_and_shapley",model_digest=record["primary_sha256"])
        return
    identity=digest(dict(model=predictor.model_id, sources=engine._sources(), design=PROTOCOL["forward"],
                         packs=[x.model_dump() for x in cases.values()], seed=42,
                         protocol=digest(PROTOCOL), collector_version=1))
    folder=E/"forward_cache"/identity[:16]
    engine_dir=safe(D/"runs")
    runner=engine.QuarterlyForecastEngine(output_dir=engine_dir,guard=budget)
    checks=checkpoint(folder/"schedule_checks.json",identity,
                      lambda:schedule_check(base,stress,predictor),telemetry)
    def simulate(stage,pack,reference=None):
        record=checkpoint(folder/(stage+".json"),identity,
                          lambda:forward_case(runner,pack,predictor,reference,stage,telemetry),telemetry)
        path=ROOT/record["manifest"]
        ensure(sha256_file(path)==record["sha256"] and safe(path).is_relative_to(engine_dir),
               f"Unverified forecast {stage}")
        manifest=engine.read_manifest(path)
        ensure(manifest["lp_dispatch_enabled"] is False and manifest["sources"]==engine._sources()
               and manifest["scenario_pack_sha256"]==engine.digest(resolved[stage])==
                   engine.digest(manifest["assumption_pack"]), "Invalid forward cache")
        return record,manifest
    ref,mref=simulate("reference",base)
    case,mcase=simulate("stress",stress,ROOT/ref["manifest"])
    ensure(mcase["reference_manifest_sha256"]==ref["sha256"] and mref["sampled_dates"]==mcase["sampled_dates"]
           and mcase["reference_pack_sha256"]==mref["scenario_pack_sha256"],"Forward pairing failure")
    shap=checkpoint(folder/"shapley_32.json",identity,lambda:shapley_evidence(base,stress,predictor,telemetry),telemetry)
    ensure(shap["lp_dispatch_enabled"] is False and shap["subset_count"]==32,"Incorrect attribution design")
    daily,regional,levers,waterfalls,subsets=[],[],[],[],[]
    for stage,source,m in (("reference",ref,mref),("stress",case,mcase)):
        risk=[r for r in m["risk"] if r["price"]==300]
        index="reference" if stage=="reference" else "scenario"
        np.testing.assert_allclose(m["mean_depth_mw"],shap["mean_depth_mw"][index],rtol=0,atol=1e-9)
        np.testing.assert_allclose([r["mean"] for r in m["risk"]],np.ravel(shap["tight_days"][index]),rtol=0,atol=1e-9)
        for j,region in enumerate(REGIONS):
            regional.append(dict(scenario=stage,region=region,model=predictor.routes[region],
                                 mean_mw=m["mean_depth_mw"][2][j],submitted_mw=m["mean_submitted_depth_mw"][2][j],
                                 p10_mw=m["depth_quantiles_mw"][0][2][j],p50_mw=m["depth_quantiles_mw"][1][2][j],
                                 p90_mw=m["depth_quantiles_mw"][2][2][j],tight_days=risk[j]["mean"],
                                 tight_p10=risk[j]["p10"],tight_p50=risk[j]["p50"],tight_p90=risk[j]["p90"],
                                 worst_deficit_mw=risk[j]["worst_deficit_mw"],longest_spell=risk[j]["longest_spell"],
                                 b4_submitted_mw=m["mean_block_curves"]["submitted"]["mw"][3][8][j],
                                 b4_resource_mw=m["mean_block_curves"]["clip"]["mw"][3][8][j],
                                 solar_neg15_mw=m["mean_solar_trough_depth_mw"][1][j],
                                 peg_mw=m["mean_lgc_pegged_mw"][j],manifest_sha256=source["sha256"]))
        for row in m["lever_diagnostics"]:
            if row["lever"]=="fuel.gas_by_region_aud_gj" and row.get("route","").startswith("B1_"):
                ensure(row["status"]!="applied","B1 gas marked responsive")
            levers.append(dict(scenario=stage,**row))
    for day,date in enumerate(mref["dates"]):
        for j,r in enumerate(REGIONS):
            row=dict(date_nem=date,region=r,er01_outage=31<=day<52,er01_recovery=day==52,
                     heat_delta_c=3 if 31<=day<52 and r in PROTOCOL["forward"]["heat_regions"] else 0)
            for prefix,run in (("reference",ref),("stress",case)):
                row[f"{prefix}_er01_planned_mw"]=checks[f"planned_{prefix}_mw"][day]
                row[f"{prefix}_er01_after_forced_mean_mw"]=checks[f"available_{prefix}_mean_mw"][day]
                for name in ("mean_mw","mean_submitted_mw","mean_b4_mw","p10_mw","p50_mw","p90_mw",
                             "tight_probability","mean_minimum_mw","mean_evening_requirement_mw"):
                    row[f"{prefix}_{name}"]=run["daily"][name][day][j]
            row["delta_mw"]=row["stress_mean_mw"]-row["reference_mean_mw"]
            row["delta_tight_probability"]=row["stress_tight_probability"]-row["reference_tight_probability"]
            daily.append(row)
    for metric in ("mean_depth_mw","tight_days"):
        value=shap[metric]
        ensure(value["max_error"]<1e-9 and value["permutation_max_error"]<1e-9,"Attribution mismatch")
        for q,price in enumerate((100,150,300)):
            for j,region in enumerate(REGIONS):
                current=value["reference"][q][j]
                for pos,pillar in enumerate(shap["pillars"],1):
                    effect=value["contributions"][pillar][q][j]
                    waterfalls.append(dict(metric=metric,price=price,region=region,step=pos,pillar=pillar,
                                           reference=value["reference"][q][j],stress=value["scenario"][q][j],
                                           total_delta=value["delta"][q][j],start=current,effect=effect,end=current+effect,
                                           max_additivity_error=value["max_error"]))
                    current+=effect
                ensure(abs(current-value["scenario"][q][j])<1e-9,"Waterfall mismatch")
                for mask,arr in enumerate(value["subsets"]):
                    subsets.append(dict(metric=metric,price=price,region=region,mask=mask,
                                        **{k:bool(mask&(1<<i)) for i,k in enumerate(shap["pillars"])},value=arr[q][j]))
    ensure(len(daily)==450 and len(waterfalls)==150 and len(subsets)==960,"Incomplete forward evidence")
    if set(predictor.routes.values())=={"B1_v25"}:
        ensure(sum(x["status"]=="ineffective" and x["lever"]=="fuel.gas_by_region_aud_gj" for x in levers)==4,
               "All four submitted B1 gas hubs must be identified as insensitive")
    paths=[table(E/"forward_2027q1_daily_trajectory.csv",daily),table(E/"forward_2027q1_shapley.csv",waterfalls),
           table(E/"forward_2027q1_subsets.csv",subsets),table(E/"forward_2027q1_levers.csv",levers),
           table(E/"forward_2027q1_regional.csv",regional)]
    for stage,payload in resolved.items():
        paths.append(put(E/f"forward_2027q1_{stage}_pack.json",payload,locked=True))
    for run in (ref,case):
        p=ROOT/run["manifest"]
        paths.extend((p,p.with_suffix(".sha256")))
    files=hashes(paths+list(folder.glob("*.json")))
    result=dict(quarter="2027Q1", schema_version="2.0", seed=42,n_paths=200, days=90,
                research_only=True,strict_receipts=False,promoted=False, lp_dispatch_enabled=False,
                solver_calls=guards,margin_mode="algebraic",model_digest=record["primary_sha256"],
                routes=predictor.routes, model_id=predictor.model_id, checks=checks,
                assumptions=resolved, lever_diagnostics=levers,
                request_pack_sha256={k:engine.digest(p.model_dump()) for k,p in cases.items()},
                resolved_pack_sha256={k:engine.digest(payload) for k,payload in resolved.items()},
                serialization="Scenario identity retains the supplied defaults. The engine revalidates numeric defaults as floats. The exported packs use that exact resolved representation.",
                manifests={k:{field:run[field] for field in ("manifest","sha256","lp_dispatch_enabled")}
                           for k,run in (("reference",ref),("stress",case))},
                paths_sha256=digest(mref["sampled_dates"]),calendar_mismatches=sum(mref["calendar_mismatches"]),
                daily=daily,regional=regional,shapley=shap,files=files,resources=telemetry(),
                definition="Mean of 12 simultaneous 15:00–21:00 NEM HH at A$300/MWh. VRE clipped once to available resource. Daily and quarterly path quantiles are separate reductions.",
                risk="Any negative local Q_screen minus requirement over those half-hours. No network assistance, economic dispatch, storage energy or FCAS feasibility.",
                qualifications=["Illustrative common weather and forced-outage draws. No receipt-verified or deployment claim.",
                                "Lever MW are affected capacity or demand exposures. Their sum is not an attributed gain.",
                                "TAS1 retains the reference gas proxy. The dated heat window coincides with the ER01 outage.",
                                "Shapley enumerates all 32 subsets. Two unchanged groups produce eight distinct input packs."])
    put(E/"forward_2027q1_v25_summary.json",result)
    event("completed","dated_scenarios_and_shapley",resource_error=shap["mean_depth_mw"]["max_error"],
          days_error=shap["tight_days"]["max_error"],files=len(files))


# ---- Self-contained read-only workbench. No model or data acquisition during rendering. ----
WORKBOOK = R/"2027_q1_v25_lean_forward_workbench.html"
REPORT_MD = R/"WAVE_3_RESULTS.md"
REPORT_HTML = R/"v25_lean_campaign_results.html"


def fmt(x,places=1,signed=False):
    if x is None or pd.isna(x):
        return "—"
    if abs(x)<.5*10**(-places):
        x=0
    return format(x,("+" if signed else "")+f",.{places}f").replace("-","−")


def pct(x):
    return "—" if x is None or pd.isna(x) else fmt(100*x)+"%"


def html_table(headers, rows, label):
    from html import escape
    def cell(x,tag):
        return "<"+tag+">"+escape(str(x))+"</"+tag+">"
    head="".join(cell(x,"th") for x in headers)
    body="".join("<tr>"+"".join(cell(x,"td") for x in row)+"</tr>" for row in rows)
    return (f'<div class="table-wrap" role="region" aria-label="{escape(label,quote=True)}" tabindex="0">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def embedded_downloads(files):
    from base64 import b64encode
    from html import escape
    chunks=[]
    for label,path in files:
        data=path.read_bytes()
        filename=path.name if path.name!="manifest.json" else label.split()[0].lower()+"_manifest.json"
        mime={".json":"application/json",".csv":"text/csv"}.get(path.suffix,"application/octet-stream")
        chunks.append(f'<a download="{escape(filename)}" data-sha256="{sha256(data).hexdigest()}" '
                      f'href="data:{mime};base64,{b64encode(data).decode()}"><b>{escape(label)} ↓</b>'
                      f'<small>{path.suffix[1:].upper()} · {len(data)/1000:,.1f} kB</small></a>')
    return '<div class="exports">'+"".join(chunks)+"</div>"


REPORT_CSS = """
:root{--ref:#266b9e;--case:#724ab4;--loss:#b15332;--gain:#137771}
main{max-width:1270px}h1{max-width:1110px}.metric strong{font-size:clamp(24px,2.3vw,32px)}
.kicker{color:#237973;font-size:12px;letter-spacing:.1em;text-transform:uppercase;font-weight:750}
.chooser,.controls,.legend,.strip{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.chooser{justify-content:space-between;margin:18px 0}.chooser h2{margin:0}
.controls{gap:6px}.controls label,.legend{font-size:13px;color:#49515f;font-weight:600}
button,select{font:600 14px system-ui;color:#374455;background:white;border:1px solid #c8d1de;border-radius:7px;padding:10px 14px}
button{cursor:pointer}button:hover{background:#e8eef6}button[aria-pressed=true]{background:#294769;color:#fff;border-color:#294769}
button:focus-visible,input:focus-visible{outline:3px solid #4c94df;outline-offset:3px}
.legend{gap:22px;padding:10px 18px 6px}.legend span{display:inline-flex;gap:8px;align-items:center}
i.swatch{display:inline-block;width:22px;height:4px;border-radius:2px}
svg{display:block;width:100%;font-family:inherit;font-variant-numeric:tabular-nums;overflow:visible}
figure{border-top:3px solid #4c94df}figcaption{font-size:14px;color:#394857;background:#fff}
.interactive{padding:4px 12px 10px}.readback{display:grid;grid-template-columns:1.25fr 1fr 1fr 1fr;gap:14px;background:#f4f6fa;border:1px solid #e4e8ef;border-radius:7px;margin:8px 5px;padding:13px 17px}
.readback small,.exports small{display:block;color:#636870;font-size:12px}.readback b{color:#243e5f;font-size:18px;display:block;font-variant-numeric:tabular-nums}
.note{max-width:960px}.strip{margin:5px;justify-content:space-between}.strip input{accent-color:#724ab4;min-width:160px;flex:1}
.caption{font-size:14px;padding:3px 11px;color:var(--muted)}.exports{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:16px 0}
.exports a{display:block;padding:13px 17px;background:white;border:1px solid var(--line);border-radius:8px;font-size:14px}
.exports a:hover{background:#e9f1f9}.tag-note{border-radius:6px;color:#22605c;background:#dff1ee;padding:3px 7px}
.rule{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:20px}.rule p{margin:6px 0}
.negative{color:var(--loss)}.positive{color:var(--gain)}.hero-short{font-size:18px}
.tight td{padding:8px 13px}.tabular{font-variant-numeric:tabular-nums}.numerical{font-family:ui-monospace,monospace;overflow-wrap:anywhere}
#markers{display:flex;gap:18px;flex-wrap:wrap}tfoot td{font-weight:700}
@media(max-width:720px){.rule{grid-template-columns:1fr}.readback{grid-template-columns:1fr 1fr;gap:7px;padding:12px}
.readback b{font-size:16px}.legend{gap:8px 16px}.controls{max-width:100%}button,select{padding:8px 10px;font-size:13px}
.interactive{padding:2px 3px 8px}.strip{gap:6px}.strip input{flex-basis:100%}nav{gap:9px 17px}h1{font-size:clamp(34px,8vw,44px)}
.metric strong{font-size:22px}section{margin-top:31px}.table-wrap{scrollbar-width:thin}}
@media print{.strip,.controls,.exports{display:none}.table-wrap{overflow:visible}td,th{font-size:10px;padding:5px 7px}
*{print-color-adjust:exact}figure{break-inside:avoid}.rule{grid-template-columns:repeat(3,1fr)}}
"""


WORKBENCH_JS = r"""
(function(){
"use strict";
const S=JSON.parse(document.getElementById("evidence").textContent);
const by=id=>document.getElementById(id);
const f=(x,k=1)=>Number(x).toLocaleString("en-AU",{minimumFractionDigits:k,maximumFractionDigits:k});
const sign=(x,k=1)=>(Math.abs(x)<.5*Math.pow(10,-k)?"":(x>0?"+":"−"))+f(Math.abs(x),k);
const date=s=>new Date(s+"T12:00:00Z").toLocaleDateString("en-AU",{day:"numeric",month:"short",timeZone:"UTC"});
const reg=S.regional.filter(r=>r.scenario==="reference").map(r=>r.region);
const colours=["#266b9e","#724ab4"],names=["reference","stress"];
let rows=[],index=31,region="NSW1",measure="depth",kind="mean_depth_mw";
function txt(x,y,s,anchor="start",color="#4e596a",size=12,weight=500){
 return '<text x="'+x+'" y="'+y+'" fill="'+color+'" text-anchor="'+anchor+'" font-size="'+size+'" font-weight="'+weight+'">'+s+'</text>';
}
function line(x,y,u,v,colour="#fff",w=1,d=""){
 return '<line x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'" stroke="'+colour+'" stroke-width="'+w+'" stroke-dasharray="'+d+'"/>';
}
function rect(x,y,w,h,fill,opacity=1){
 return '<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+Math.max(0,h)+'" fill="'+fill+'" opacity="'+opacity+'"/>';
}
function holder(svg,w,h,title,g){
 svg.setAttribute("viewBox","0 0 "+w+" "+h);svg.setAttribute("aria-label",title);
 svg.innerHTML="<title>"+title+"</title>"+g;
}
function current(){
 const d=rows[index],slot=index===52?"Recovery":d.er01_outage?"ER01 offline":"ER01 available as planned";
 let cards=[[date(d.date_nem)+" · "+slot,f(d.stress_er01_planned_mw,0)+" MW planned"]];
 if(measure==="depth") cards.push(["Reference median",f(d.reference_p50_mw)+" MW"],["Stress median",f(d.stress_p50_mw)+" MW"],["Mean change",sign(d.delta_mw)+" MW"]);
 else cards.push(["Reference probability",f(100*d.reference_tight_probability)+"%"],["Stress probability",f(100*d.stress_tight_probability)+"%"],["Change",sign(100*d.delta_tight_probability)+" pp"]);
 by("readback").innerHTML=cards.map(c=>'<div><small>'+c[0]+'</small><b>'+c[1]+'</b></div>').join("");
 by("day").value=String(index); by("day").setAttribute("aria-valuetext",date(d.date_nem));
}
function draw(){
 const svg=by("profile"),w=Math.max(272,Math.round(svg.getBoundingClientRect().width)),mobile=w<600,h=mobile?315:376;
 const l=mobile?49:72,r=w-(mobile?12:25),t=56,b=h-36,dx=(r-l)/90,X=i=>l+(i+.5)*dx;
 const k=measure==="depth"?"p50_mw":"tight_probability";
 const vals=names.flatMap(z=>rows.flatMap(d=>measure==="depth"?[d[z+"_p10_mw"],d[z+"_p90_mw"]]:[d[z+"_"+k]*100]));
 let min=measure==="depth"?Math.min(...vals):0,max=measure==="depth"?Math.max(...vals):100;
 if(measure==="depth"){const step=Math.pow(10,Math.floor(Math.log10(Math.max(1,max-min))))/2;
 min=Math.max(0,Math.floor(min/step)*step);max=Math.ceil(max/step)*step;if(max===min)max+=step;}
 const Y=v=>b-(b-t)*(v-min)/(max-min);
 let s=rect(l,t,r-l,b-t,"#ececf3")+rect(l+31*dx,t,21*dx,b-t,"#f7d8a7",.65);
 for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,y=Y(v);s+=line(l,y,r,y)+txt(l-7,y+4,f(v,0)+(measure==="depth"?"":"%"),"end","#526074",mobile?10:12);}
 for(let i of (mobile?[0,31,52,89]:w<830?[0,14,31,52,73,89]:[0,14,31,41,52,59,73,89])){
  s+=txt(X(i),b+20,date(rows[i].date_nem),i===0?"start":i===89?"end":"middle","#526074",mobile?10:12);
 }
 s+=txt(l,17,measure==="depth"?"MW":"Probability of a tight day","start","#394857",12,700);
 s+=rect(l,31,r-l,5,"#bfd2de")+rect(l+31*dx,31,21*dx,5,"#b85427");
 s+=txt(l+41.5*dx,49,"ER01 · 21 days","middle","#8c471e",mobile?10:12,650);
 for(let ix=0;ix<2;ix++){
  let p=names[ix],c=colours[ix];
  const series=col=>rows.map((d,i)=>X(i)+","+Y(d[p+"_"+col]*(measure==="depth"?1:100)));
  if(measure==="depth")s+='<polygon points="'+[...series("p10_mw"),...series("p90_mw").reverse()].join(" ")+'" fill="'+c+'" opacity=".13"/>';
  s+='<polyline points="'+series(k).join(" ")+'" fill="none" stroke="'+c+'" stroke-width="'+(ix?2.4:2.6)+'" stroke-linejoin="round" stroke-dasharray="'+(ix?"":"6 3")+'"/>';
 }
 for(let i of [31,52])s+=line(l+i*dx,t,l+i*dx,b,"#b8642f",1.4,"4 3");
 s+=line(X(index),t,X(index),b,"#313c50",1.5);
 for(let ix=0;ix<2;ix++){
   let y=Y(rows[index][names[ix]+"_"+k]*(measure==="depth"?1:100));
   s+='<circle cx="'+X(index)+'" cy="'+y+'" r="'+(ix?4:6)+'" fill="'+colours[ix]+'" stroke="white" stroke-width="1.4"/>';
 }
 holder(svg,w,h,region+" · "+(measure==="depth"?"Daily evening median and P10–P90 depth in MW":"Daily probability of an algebraic deficit"),s);
 svg.onclick=e=>{const box=svg.getBoundingClientRect();index=Math.max(0,Math.min(89,Math.floor(((e.clientX-box.left)*w/box.width-l)/dx)));draw();};
 by("profileTitle").textContent=region+(measure==="depth"?" · Daily evening depth at A$300/MWh":" · Daily probability of a shortfall at A$300/MWh");
 by("bandLabel").hidden=measure!=="depth";
 by("profileNote").textContent=measure==="depth"?"Lines show daily medians across 200 paths. Bands span the 10th to 90th percentiles. The mean change in the readout uses paired path means.":"A tight day has at least one negative local half-hour margin. Each of 200 draws contributes 0.5 percentage points.";
 current();
}
function waterfall(){
 const svg=by("water"),w=Math.max(272,Math.round(svg.getBoundingClientRect().width)),mobile=w<600,h=348;
 const j=reg.indexOf(region),val=S.shapley[kind],data=S.shapley.pillars.map(p=>val.contributions[p][2][j]);
 const unit=kind==="tight_days"?"days":"MW",dp=unit==="days"?3:2;
 const labels=["Fuel & LGC","Outages & fleet","Heat & demand","Network","Hydro & priors","Total change"];
 let cumulative=[0]; for(const v of data)cumulative.push(cumulative.at(-1)+v);
 let a=Math.min(...cumulative),z=Math.max(...cumulative);
 if(z-a<1e-8){a=-1;z=1;}
 const l=mobile?100:175,r=w-(mobile?77:140),X=v=>l+(r-l)*(v-a)/(z-a);
 let s=rect(l-6,5,r-l+12,326,"#ececf3")+line(X(0),6,X(0),328,"#8192a4",1.35);
 for(let i=0;i<6;i++){
  const y=33+i*53,b=i===5?0:cumulative[i],e=i===5?val.delta[2][j]:cumulative[i+1],v=e-b;
  const c=i===5?"#294769":v<0?"#b15332":"#137771";
  if(i>0&&i<5)s+=line(X(b),y-39,X(b),y-14,"#858ba0",1,"3 2");
  s+=txt(1,y+4,labels[i],"start","#354353",mobile?11:14,i===5?750:550);
  s+=rect(Math.min(X(b),X(e)),y-13,Math.max(1.5,Math.abs(X(b)-X(e))),26,Math.abs(v)<1e-10?"#9da8b5":c);
  s+=txt(w-4,y+4,sign(v,dp),"end",Math.abs(v)<1e-10?"#6c737d":c,mobile?11:14,650);
 }
 holder(svg,w,h,region+" · Contributions in "+unit,s);
 by("bridgeTitle").textContent=region+" · "+(unit==="MW"?"Mean evening offer depth":"Expected tight days");
 by("bridgeValues").textContent=f(val.reference[2][j],dp)+" → "+f(val.scenario[2][j],dp)+" "+unit+"  ("+sign(val.delta[2][j],dp)+")";
}
function display(){
 region=by("region").value;by("region2").value=region;rows=S.daily.filter(d=>d.region===region);
 draw();waterfall();
}
by("region").onchange=display;
by("region2").onchange=()=>{by("region").value=by("region2").value;display();};
by("day").oninput=()=>{index=Number(by("day").value);draw();};
document.querySelectorAll("[data-jump]").forEach(el=>el.onclick=()=>{index=Number(el.dataset.jump);draw();});
function toggle(group,attribute,change){
 const els=Array.from(document.querySelectorAll(group));
 els.forEach(el=>el.onclick=()=>{els.forEach(x=>x.setAttribute("aria-pressed",x===el?"true":"false"));change(el.dataset[attribute]);});
}
toggle("[data-measure]","measure",m=>{measure=m;draw();});
toggle("[data-bridge]","bridge",k=>{kind=k;waterfall();});
window.addEventListener("resize",()=>{draw();waterfall();});
display();
})();
"""


def render(title, chunks):
    from scripts.report_theme import report_theme as theme
    page = theme.render_page(title, "".join(chunks), plotly=False)
    css = REPORT_CSS + """
.legend [hidden]{display:none!important}.exports a small{margin-top:5px}
td:first-child,th:first-child{text-align:left}td:not(:first-child),th:not(:first-child){white-space:nowrap;text-align:right}
.exposure td:last-child,.exposure th:last-child{text-align:left;white-space:normal;min-width:230px}
h2{max-width:1020px}section p{max-width:1040px}figcaption strong{color:#2b405e}
#bridgeValues{font-variant-numeric:tabular-nums;color:#5a408f}
#attribution .controls{flex-wrap:wrap}.comparison{width:100%;min-width:640px}
#profile{cursor:crosshair}.numerical{font-size:12px}.table-wrap table{font-variant-numeric:tabular-nums}
.compare-narrow{display:none}
@media(max-width:720px){figcaption{flex-wrap:wrap;gap:5px}h3{font-size:17px}.exports{grid-template-columns:1fr}
.strip{display:grid;grid-template-columns:1fr 1fr}.strip input{grid-column:1/-1;grid-row:1;width:100%;margin:9px 0}
.comparison{display:none}.compare-narrow{display:block;padding:10px 16px 16px;font-size:13px;font-variant-numeric:tabular-nums}
.pair-label{display:flex;gap:2px 10px;align-items:baseline;justify-content:space-between;flex-wrap:wrap}
.pair-plot{position:relative;height:16px;margin:5px 0 13px;border-radius:3px;background:repeating-linear-gradient(to right,#ececf3 0, #ececf3 calc(25% - 1px),white calc(25% - 1px),white 25%)}
.pair-plot i,.pair-plot b,.pair-plot em{position:absolute;display:block;top:50%;transform:translate(-50%,-50%);border-radius:100%;width:13px;height:13px;background:var(--ref)}
.pair-plot b{background:var(--case);width:11px;height:11px;border:1px solid white}
.pair-plot em{height:2px;transform:translateY(-50%);border-radius:0;background:#657386}
.pair-scale{display:flex;justify-content:space-between;gap:12px;font-size:11px;color:#556271}}
"""
    return page.replace("</style>", css + "</style>", 1).encode("utf-8")


def forward_downloads(summary):
    paths = [("Daily paths summary","daily_trajectory.csv"),("Regional quantiles","regional.csv"),
             ("Exact attribution","shapley.csv"),("All coalition values","subsets.csv"),
             ("Lever exposure","levers.csv"),("Reference inputs","reference_pack.json"),
             ("Stress inputs","stress_pack.json"),("Full forward evidence","v25_summary.json")]
    return [(label,E/("forward_2027q1_"+name)) for label,name in paths] + [
        (key.title()+" manifest",ROOT/entry["manifest"]) for key,entry in summary["manifests"].items()]


def workbook_html(s):
    from scripts.report_theme import report_theme as theme
    from html import escape
    a,b=[{row["region"]:row for row in s["regional"] if row["scenario"]==k} for k in ("reference","stress")]
    def delta(r,key):
        return b[r][key]-a[r][key]
    fields=s["checks"]
    stress=[r for r in s["lever_diagnostics"] if r["scenario"]=="stress"]
    gas=[r for r in stress if r["lever"]=="fuel.gas_by_region_aud_gj"]
    counted=[r for r in gas if r["status"]=="ineffective"]
    gas_text=(f'{len(counted)} of four quoted regions have no thermal repricing on the selected route. '
              f'Their mean gas capacity exposure is {fmt(sum(r["affected_mw"] for r in counted),0)} MW. '
              'Tasmania keeps the scalar gas proxy.')
    chart_data={k:s[k] for k in ("regional","daily","shapley")}
    jsdata=json.dumps(chart_data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<",r"\u003c")
    focus="NSW1"
    risk_region=max(REGIONS,key=lambda r:abs(delta(r,"tight_days")))
    window=pd.DataFrame(s["daily"]).query("er01_outage").groupby("region")
    out=window.get_group(focus)
    load_delta=window.stress_mean_evening_requirement_mw.mean()-window.reference_mean_evening_requirement_mw.mean()
    depth_delta=window.delta_mw.mean()
    mean_load=load_delta[risk_region]
    mean_offers=depth_delta[risk_region]
    def options(key):
        items="".join(f'<option value="{r}">{r}</option>' for r in REGIONS)
        return f'<label for="{key}">Region</label><select id="{key}">{items}</select>'
    def stats(stage,r):
        return " / ".join(fmt(stage[r][name+"_mw"],0) for name in ("p10","p50","p90"))
    errors=[s["shapley"][k][field] for k in ("mean_depth_mw","tight_days")
            for field in ("max_error","permutation_max_error")]
    price=s["assumptions"]["reference"]["fuel"]
    parts=[
        theme.hero("NEM · Quarterly bid stack / 2027 Q1","Evening offers under","a 21-day Eraring outage",
                   "Compare the reference case with a three-week heat window, an ER01 outage and revised gas and LGC prices. The same 200 weather and forced-outage draws drive both cases.",
                   ["Research only","A$300/MWh","15:00–21:00 NEM","Local margins","Seed 42"]),
        '<nav aria-label="Report sections"><a href="#daily">Daily profile</a><a href="#regions">Five regions</a>'
        '<a href="#attribution">Shapley effects</a><a href="#assumptions">Inputs and support</a>'
        '<a href="#method">Method</a><a href="#download">Download evidence</a></nav>',
        '<div class="metrics">',
        theme.metric("NSW1 · reference",fmt(a[focus]["mean_mw"],0)+" MW","Quarterly mean evening depth"),
        theme.metric("NSW1 · stress",fmt(b[focus]["mean_mw"],0)+" MW",fmt(delta(focus,"mean_mw"),1,True)+" MW over 90 days"),
        theme.metric("NSW1 · outage window",fmt(out.delta_mw.mean(),1,True)+" MW","Mean change from 1 to 21 February"),
        theme.metric(risk_region+" · tight days",fmt(delta(risk_region,"tight_days"),3,True),
                     "Largest absolute change in expected local tight days"),'</div>',
        '<p class="callout scope-note"><strong>Interpretation.</strong> Offer depth counts MW available at or below A$300/MWh after the wind and solar resource cap. A tight day has a negative local margin in at least one evening half-hour. This screen omits transfers, storage energy constraints and raise services. It cannot estimate unserved energy or dispatch prices.</p>',
        f"""<section id="daily"><div class="section-kicker">01 / THE DATED SHOCK</div>
        <div class="chooser"><h2>Follow the outage and recovery</h2><div class="controls">{options("region")}
        <button type="button" data-measure="depth" aria-pressed="true">Offer depth</button>
        <button type="button" data-measure="risk" aria-pressed="false">Tight-day risk</button></div></div>
        <p>The shaded window starts on 1 February. ER01 returns to its 720 MW plan at the start of 22 February. Forced outages can still reduce available capacity on any path. Select a day on the chart or move the slider to see the paired readings.</p>
        <figure><figcaption><strong id="profileTitle">Daily evening offers</strong><span>1 January – 31 March 2027</span></figcaption>
        <div class="legend"><span><i class="swatch" style="background:repeating-linear-gradient(90deg,#266b9e 0 6px,white 6px 8px)"></i>Reference</span>
        <span><i class="swatch" style="background:#724ab4"></i>Dated stress</span>
        <span id="bandLabel"><i class="swatch" style="height:12px;background:#d0cce9"></i>P10–P90</span>
        <span><i class="swatch" style="height:12px;background:#f7d8a7"></i>Outage and heat</span></div>
        <div class="interactive"><svg id="profile" role="img" aria-label="Daily profile"></svg>
        <div class="strip"><button type="button" data-jump="31">1 Feb · outage</button>
        <input type="range" id="day" min="0" max="89" value="31" aria-label="Day in Q1">
        <button type="button" data-jump="52">22 Feb · recovery</button></div>
        <div id="readback" class="readback" aria-live="polite"></div><p class="caption" id="profileNote"></p></div></figure>
        <noscript>Enable local JavaScript for the daily chart. Regional results and embedded downloads remain available below.</noscript></section>""",
        '<section id="regions"><div class="section-kicker">02 / REGIONAL COMPARISON</div><h2>How much depth survives the stress?</h2>',
        '<p>Each path contributes one quarterly mean over 90 days and 12 simultaneous half-hours per evening. The table takes quantiles across those 200 path means. A daily percentile averaged over the quarter answers a different question.</p>',
        html_table(["Region","Reference MW","Stress MW","Change MW","Ref P10 / P50 / P90","Stress P10 / P50 / P90"],
                   [(r,fmt(a[r]["mean_mw"]),fmt(b[r]["mean_mw"]),fmt(delta(r,"mean_mw"),1,True),
                     stats(a,r),stats(b,r)) for r in REGIONS],"Quarterly evening depth in MW"),
        '<h3>Expected tight days out of 90</h3><p>Summing the daily probabilities gives the same expected count as averaging the 200 path counts. A day can be tight in several regions, so regional totals overlap.</p>',
        html_table(["Region","Reference","Stress","Change","Stress P10","Stress P50","Stress P90","Longest stress spell"],
                   [(r,fmt(a[r]["tight_days"],3),fmt(b[r]["tight_days"],3),fmt(delta(r,"tight_days"),3,True),
                     *[fmt(b[r]["tight_"+q]) for q in ("p10","p50","p90")],str(b[r]["longest_spell"])+" days")
                    for r in REGIONS],"Tight days per quarter"),
        f'<p class="callout"><strong>{risk_region} has the largest change in risk.</strong> During the 21-day window, evening depth changed by {fmt(mean_offers,2,True)} MW and the local requirement by {fmt(mean_load,2,True)} MW. The mean margin changed by {fmt(mean_offers-mean_load,2,True)} MW. The daily risk statistic depends on the lowest half-hour, so an evening average cannot determine its value.</p>',
        '<h3>Three weeks of local pressure</h3><p>These changes are 15:00–21:00 averages for the outage and heat period only. Each margin is supply less requirement on the same half-hours.</p>',
        html_table(["Region","Δ depth MW","Δ requirement MW","Δ margin MW","Δ expected tight days"],
                   [(r,fmt(depth_delta[r],2,True),fmt(load_delta[r],2,True),fmt(depth_delta[r]-load_delta[r],2,True),
                     fmt(window.get_group(r).delta_tight_probability.sum(),3,True)) for r in REGIONS],
                   "Average evening changes in the 21-day window"),
        '</section>',
        f"""<section id="attribution"><div class="section-kicker">03 / EXACT SHAPLEY ATTRIBUTION</div>
        <div class="chooser"><h2>Which assumptions move the result?</h2><div class="controls">{options("region2")}
        <button type="button" data-bridge="mean_depth_mw" aria-pressed="true">Depth in MW</button>
        <button type="button" data-bridge="tight_days" aria-pressed="false">Tight days</button></div></div>
        <p>Each bar shows a group's average extra effect across all 120 possible orders. The running sum starts at zero. Brown marks reductions and teal marks increases. Interpret an increase in tight days as higher local risk.</p>
        <figure><figcaption><strong id="bridgeTitle">Evening attribution</strong><strong id="bridgeValues"></strong></figcaption>
        <div class="interactive"><svg id="water" role="img" aria-label="Attribution waterfall"></svg></div>
        <p class="figure-note">All 32 subsets use common paths. Network and hydro priors are unchanged, so eight distinct input packs cover the 32 masks. The largest absolute error across additivity and independent permutation checks is {max(errors):.3g}. The fuel group includes both gas and LGC.</p></figure></section>""",
        '<section id="assumptions"><div class="section-kicker">04 / INPUTS AND SUPPORT</div><h2>What the model actually uses</h2><div class="findings">',
        theme.finding(1,"ER01 returns on 22 February",
                      f'Planned capacity drops from 720 MW to zero for exactly {fields["er01_outage_days"]} days. '
                      f'Available MW match the reference on {fields["recovery_matching_paths"]} of 200 paths on recovery. '
                      f'{fields["recovery_nonzero_forced_state_paths"]} have positive capacity that day.'),
        theme.finding(2,"The heat window is regional",
                      "NSW1, QLD1 and SA1 receive +3°C during the outage. VIC1 and TAS1 have zero change in direct requirement and unit availability before transfers. The price inputs have a separate scope."),
        theme.finding(3,"Gas exposure and response",gas_text),'</div>',
        f'<p>Reference gas is A&#36;{fmt(price["gas_aud_gj"],2)}/GJ. Stress gas runs at A$18/GJ in QLD1 and A$20/GJ in NSW1, VIC1 and SA1 throughout the quarter. The LGC assumption moves from A&#36;{fmt(price["lgc_aud_mwh"],2)} to A$25/MWh across all five regions. B1 routes can use the LGC assumption without repricing thermal offers.</p>',
        '<h3>Where the LGC assumption shows up</h3><p>The price change can redistribute renewable offers among negative price bands while leaving cumulative depth at A$300/MWh nearly unchanged. This comparison uses submitted −A$15/MWh offers during 09:00–16:00 across the whole quarter. It includes all simultaneous scenario changes.</p>',
        html_table(["Region","Reference MW","Stress MW","Δ MW","Ref peg MW","Stress peg MW"],
                   [(r,fmt(a[r]["solar_neg15_mw"]),fmt(b[r]["solar_neg15_mw"]),fmt(delta(r,"solar_neg15_mw"),1,True),
                     fmt(a[r]["peg_mw"]),fmt(b[r]["peg_mw"])) for r in REGIONS],"Submitted solar-period depth"),
        '<h3>Direct effect of the dated heat window</h3>',
        html_table(["Region","Heat","Mean demand change MW","Peak absolute change MW","Affected path half-hours"],
                   [(r,"+3°C" if x["heated"] else "—",fmt(x["mean_requirement_change_in_window_mw"],1,True),
                     fmt(x["max_abs_requirement_change_mw"]),fmt(x["changed_path_slots"],0))
                    for r in REGIONS for x in [fields["heat"][r]]],"Local demand change"),
        '<h3>Stress lever audit</h3><p>MW here measure the capacity or demand to which each input applies. Exposures can overlap. Only the Shapley table attributes a change in depth or tight days.</p><div class="exposure">',
        html_table(["Input","Target","Status","Affected MW","Interpretation"],
                   [(r["lever"],r["target"],r["status"],fmt(r["affected_mw"]),r["reason"]) for r in stress],
                   "Stress exposure diagnostics"),'</div></section>',
        '<section id="method"><div class="section-kicker">05 / METHOD AND LIMITS</div><h2>Reading this experiment</h2><div class="method">',
        '<p><strong>Research fit.</strong> The route map comes from the FY26 Q2–Q4 rolling assessment at T−90. The final model uses observations through 30 June 2026. Calendar Q3 outcomes are quarantined. Historical receipt times and independent prospective confirmation remain unresolved.</p>',
        '<p><strong>Routes.</strong> '+escape(" · ".join(r+" "+s["routes"][r] for r in REGIONS))+'.</p>',
        '<p><strong>Capacity.</strong> The forward engine starts with end-June registered MW and shared forced outages. It excludes cold starts such as KIDSPHES without supported operations. The rolling test uses historical unit support. CAPBES1 appears once. The price and availability assumptions are illustrative.</p>',
        '<p><strong>Risk limitation.</strong> The scenario engine uses a longer weather archive and a different capacity model from rolling Mode B. Low local deficit counts here cannot resolve the missed-event and interval-coverage failures in the historical test.</p>',
        f'<p><strong>Draws.</strong> The forward paths reuse historical weather shapes and forced states under both assumptions. Their percentiles describe that scenario distribution. T−90 lacks sufficient history for marginal conformal adjustment. The engine recorded {fmt(s["calendar_mismatches"],0)} calendar mismatches.</p>',
        '<p><strong>Timing.</strong> Dates use fixed UTC+10. The local margin subtracts the contemporaneous regional requirement from resource-limited supply. Both the forward and attribution runs have LP dispatch disabled.</p>',
        '<p class="note">Model SHA-256<br><span class="numerical">'+escape(s["model_digest"])+'</span></p>',
        '<p class="note">Paired calendar SHA-256<br><span class="numerical">'+escape(s["paths_sha256"])+'</span></p></div></section>',
        '<section id="download"><div class="section-kicker">06 / REPRODUCIBILITY</div><h2>Take the evidence offline</h2>',
        '<p>These downloads are embedded in the file. The manifests contain the source hashes, resolved assumptions and sampled dates. The coalition table includes all three price thresholds.</p>',
        embedded_downloads(forward_downloads(s)),'</section>',
        '<footer>IC Flow Forecasting · v25_lean · Research scenarios only · Fixed NEM time (UTC+10)</footer>',
        '<script type="application/json" id="evidence">'+jsdata+'</script><script>'+WORKBENCH_JS+'</script>']
    return render("2027 Q1 · NEM dated stress workbench",parts)



class Readout:
    """Keep both offline renderings on the same calculations and table rows."""
    def __init__(self,title,accent,dek,metrics):
        from scripts.report_theme import report_theme as theme
        self.title=title+" "+accent
        self.md=["# "+self.title,dek]
        self.nav=[]
        self.hero=theme.hero("IC Flow Forecasting · Bid stack / Wave 3",title,accent,dek,
                             ["Paired rolling test","FY26 Q2–Q4","Fixed UTC+10","Research only"])
        self.body=['<div class="metrics">',*(theme.metric(*m) for m in metrics),'</div>']
        self.section_count=0

    def section(self,key,label,title):
        from html import escape
        self.section_count+=1
        self.nav.append(f'<a href="#{key}">{escape(label)}</a>')
        self.md.append("## "+title)
        if self.section_count>1:
            self.body.append("</section>")
        self.body.append(f'<section id="{key}"><div class="section-kicker">{self.section_count:02d} / {escape(label.upper())}</div><h2>{escape(title)}</h2>')

    def sub(self,title):
        from html import escape
        self.body.append("<h3>"+escape(title)+"</h3>")
        self.md.append("### "+title)

    def paragraph(self,words,style=""):
        from html import escape
        self.md.append(words)
        self.body.append(f'<p class="{style}">'+escape(words)+'</p>')

    def findings(self,items):
        from scripts.report_theme import report_theme as theme
        self.body.append('<div class="findings">')
        for number,(heading,message) in enumerate(items,1):
            self.body.append(theme.finding(number,heading,message))
            self.md.append("**"+heading+"**\n\n"+message)
        self.body.append("</div>")

    def grid(self,headers,rows,label):
        rows=list(rows)
        ensure(len(rows)>0 and all(len(row)==len(headers) for row in rows), "Invalid table "+label)
        self.body.append(html_table(headers,rows,label))
        def line(xs):
            return "| "+" | ".join(str(x).replace("|","/") for x in xs)+" |"
        self.md.append("\n".join([line(headers),line(["---"]*len(headers)),*(line(row) for row in rows)]))

    def compare(self,groups,one,two,caption,unit,limit=None):
        from scripts.report_theme import report_theme as theme
        from html import escape
        groups=list(groups)
        w=975
        h=113+len(groups)*52
        a,b=238,792
        top=max(max(f,g) for _,f,g in groups)
        top=limit or max(100,math.ceil(top/100)*100)
        x=lambda y:a+y*(b-a)/top
        c1,c2="#266b9e","#724ab4"
        def label(px,py,t,anchor="start",c="#4f5c6b"):
            return f'<text x="{px}" y="{py}" fill="{c}" font-size="14" text-anchor="{anchor}">{escape(t)}</text>'
        parts=[f'<svg class="comparison" role="img" aria-label="{escape(caption)}" viewBox="0 0 {w} {h}"><title>{escape(caption)}</title>',
               f'<rect x="{a}" y="48" width="{b-a}" height="{h-91}" fill="#ececf3"/>',
               label(a,27,unit),label(846,27,one,"middle",c1),label(931,27,two,"middle",c2)]
        for v0 in np.linspace(0,top,5):
            parts.extend([f'<path d="M{x(v0)} 48 V{h-43}" stroke="white"/>',label(x(v0),h-18,fmt(v0,0),"middle")])
        for i,(name,u,z) in enumerate(groups):
            y=84+52*i
            parts.extend([label(22,y+5,name),
                          f'<path d="M{x(u)} {y} H{x(z)}" stroke="#657386" stroke-width="3"/>',
                          f'<circle cx="{x(u)}" cy="{y}" r="8" fill="{c1}"/>',
                          f'<circle cx="{x(z)}" cy="{y}" r="6" stroke="white" stroke-width="1.3" fill="{c2}"/>',
                          label(846,y+5,fmt(u),"middle",c1),label(931,y+5,fmt(z),"middle",c2)])
        parts.append('</svg><div class="compare-narrow">')
        for name,u,z in groups:
            p,q=100*u/top,100*z/top
            parts.append(f'<div class="pair-label"><strong>{escape(name)}</strong><span>'
                         f'<b style="color:{c1}">{escape(one)} {fmt(u)}</b> → '
                         f'<b style="color:{c2}">{escape(two)} {fmt(z)}</b></span></div>'
                         f'<div class="pair-plot" aria-hidden="true"><em style="left:{min(p,q)}%;width:{abs(p-q)}%"></em>'
                         f'<i style="left:{p}%"></i><b style="left:{q}%"></b></div>')
        parts.append(f'<div class="pair-scale"><span>0</span><span>{fmt(top/2,0)} {unit}</span>'
                     f'<span>{fmt(top,0)} {unit}</span></div></div>')
        self.body.append(theme.figure_html("".join(parts),caption,
                         "Blue marks "+one+" and purple marks "+two+". Exact values are in the evidence files."))
        self.md.append(caption+"\n\n"+"\n".join("- "+g+f" · {one} {fmt(u)} → {two} {fmt(z)} {unit}" for g,u,z in groups))

    def finish(self,downloads):
        self.md.append("\n".join("- ["+name+"](../../"+rel(p)+")" for name,p in downloads))
        nav='<nav aria-label="Report sections">'+"".join(self.nav)+"</nav>"
        foot='<footer>IC Flow Forecasting · v25_lean · Stage A research evidence</footer>'
        page=render(self.title,[self.hero,nav,*self.body,embedded_downloads(downloads),"</section>",foot])
        return ("\n\n".join(self.md)+"\n").encode("utf-8"),page


def report_downloads():
    names=[("Matched waterfall","ablation_waterfall.csv"),("Seven B1 steps","b1_steps_ablation.csv"),
           ("Family scores","model_family_summary.csv"),("Regional scores","model_family_by_region.csv"),
           ("C1 residual check","c1_residual_ablation.csv"),("Fleet scaling","fleet_scaling_ablation.csv"),
           ("Target and refit bridge","target_refit_bridge.csv"),("Intervals by region","uncertainty_by_region.csv"),
           ("Full interval tests","uncertainty_calibration_summary.csv"),("Path convergence","convergence_pilot.csv"),
           ("Daily event flags","event_daily.parquet"),("Precision and recall","event_precision_recall.csv"),
           ("Reliability bins","event_reliability.csv"),("Region decisions","decisions.tsv"),
           ("All gates","promotion_decisions_v25.json"),("Research fit","bundle_manifest.json"),
           ("Sealed boundary","q3_2026_v25_eval.json"),("Capacity and share","q3_2026_capacity_share.csv"),
           ("Dated scenarios","forward_2027q1_regional.csv"),("Source hashes","dependencies.json"),
           ("Registered protocol","protocol.json"),("Paired folds","fold_manifest.json")]
    return [(label,E/name) for label,name in names]


def research_readout(q3,forward,bundle):
    def rows(name,corrected=True):
        frame=pd.read_csv(E/(name+".csv"))
        if corrected:
            frame=frame.loc[frame.basis.eq("v2_corrected")]
        return frame.to_dict("records")
    waterfall0=rows("ablation_waterfall",False)
    model_rows=rows("model_family_summary")
    families={(r["mode"],r["lead"],r["model"]):r for r in model_rows}
    stages={(r["mode"],r["lead"],r["step"]):r for r in waterfall0}
    pilots=rows("convergence_pilot")
    spread=rows("uncertainty_by_lead")
    regions=rows("uncertainty_by_region")
    fleet=rows("fleet_scaling_summary",False)
    decisions=read(E/"promotion_decisions_v25.json")
    macro=read(E/"scorecard.json")
    fold=read(E/"fold_manifest.json")
    first=[("A",90),("A",1),("B",90),("B",1)]
    def baseline(mode,lead):
        return families[mode,lead,BASELINE]
    def final(mode,lead):
        return families[mode,lead,"B1_v25"]
    def cut(row):
        return pct(1-row["dated_mse"]/row["stale_mse"])
    def mode_id(mode,lead):
        return f"{mode} · T−{lead}"
    def coherent(r):
        return r["law"]=="coherent" and r["paths"]==50 and r["fleet"]=="dated"
    chosen=sum(not d["fallback"] for d in decisions["decisions"])
    selected={r["lead"]:r for r in fleet if r["law"]=="daily" and r["basis"]=="v2_corrected"}
    bands=[r for region in REGIONS for r in regions if r["region"]==region and r["model"]=="B1_v25"
           and coherent(r) and r["lead"]==1 and r["intensity"]==0]
    ensure(len(bands)==5,"Missing marginal cells")
    report=Readout("Quarterly offer depth","and local shortfall risk",
         "The paired test isolates the change in battery loss factors, dated fleet scaling and bid allocation. Three previously inspected quarters support research comparisons. No route qualifies for live use.",
         [("T−90 · fleet MSE cut",cut(selected[90]),"B1, same five daily draws"),
          ("T−1 · fleet MSE cut",cut(selected[1]),"B1, same five daily draws"),
          ("T−1 · B1 raw coverage",pct(final("B",1)["coverage80"]),"50 paths, nominal 80% band"),
          ("Eligible challengers",f"{chosen} / 10","Selected region and lead pairs")])
    sec,para,grid,sub=report.section,report.paragraph,report.grid,report.sub
    para("Mode A conditions on realised future drivers. Mode B draws historical drivers and applies a retrospective fleet. Source receipt times are unverified. All new margins use local algebraic supply less requirement, without network assistance, storage energy feasibility, FCAS or LP dispatch.","callout scope-note")
    b90,b1=final("B",90),final("B",1)
    changes=[stages["B",lead,"legacy_refit"]["evening"]-stages["B",lead,"corrected_refit"]["evening"]
             for lead in (90,1)]
    scaled=[stages["B",lead,"corrected_refit"]["evening"]-stages["B",lead,"dated_daily"]["evening"]
            for lead in (90,1)]
    report.findings([
        ("The fleet explains the larger move",
         f"On five matched daily draws, correcting and refitting cut evening MAE by {fmt(changes[0],2)} MW at T−90 and {fmt(changes[1],2)} MW at T−1. Changing to dated capacity then cut {fmt(scaled[0])} and {fmt(scaled[1])} MW respectively."),
        ("Fewer alarms come at a cost",
         f"At T−90 the 50-path B1 update reduced full-window false alarms from {fmt(baseline('B',90)['full_false_alarms'],0)} to {fmt(b90['full_false_alarms'],0)}. Hits fell from {fmt(baseline('B',90)['full_hits'],0)} to {fmt(b90['full_hits'],0)}. The updated model caught only {fmt(b90['boundary_hits'],0)} of {fmt(b90['boundary_observed'],0)} boundary events."),
        ("Coverage depends on width",
         f"T−1 calibration raised B1 coverage from {pct(b1['coverage80'])} to {pct(b1['calibrated_coverage80'])}. Mean width grew from {fmt(b1['width80'],0)} to {fmt(b1['calibrated_width80'],0)} MW. This adjustment cannot improve the raw-path gate.")])
    sec("paired","Paired design","Separate target migration from the model change")
    para(f'The legacy and corrected panels share {fold["paired_grid"]["blocks"]["rows"]:,} Stage A entity blocks with identical keys and calendars. All comparison arms use identical regional populations.')
    para("FY26 Q2, Q3 and Q4 cover October 2025 through June 2026. Each lead and mode spans 273 days across five regions, or 1,365 region-days and 327,600 hourly price labels per route. Tables give equal weight to each of the 15 region-quarter cells. Event counts pool the underlying days.")
    para("The first row of each comparison reuses the frozen B1 score. The same-code legacy refit starts the attribution. Changing only the labels holds the predictions fixed. Refit then changes the training targets. Mode B retains the stale fleet and five daily draws for both steps.")
    grid(["Mode and lead","Stage","Evening","Tightest","Solar","B4 MSE","CRPS","Coverage"],
         [(mode_id(mode,lead),name,fmt(x["evening"]),fmt(x["tightest"]),fmt(x["solar"]),fmt(x.get("b4_mse"),0),
           fmt(x["crps"]),pct(x["coverage80"]) if mode=="B" else "—")
          for mode,lead in first for step,name in (("published","Frozen B1"),("legacy_refit","Legacy refit"),
            ("labels_only","Labels only"),("corrected_refit","Corrected refit")) for x in [stages[mode,lead,step]]],
         "B1 target migration in MW and MW squared")
    para(f'The published comparator reconciles {fold["frozen"]["metrics"]:,} reductions to within {fold["frozen"]["max_error"]:.3g} MW. It uses the historical transfer screen. The legacy dense source has unresolved byte drift, so this checks published reductions only. Differences against a local-margin refit cannot be assigned to the battery correction.')
    sub("Dated capacity on the same donor paths")
    grid(["Targets","Lead","Law","Stale MW²","Dated MW²","MSE cut","All quarters improved"],
         [(r["basis"],"T−"+str(r["lead"]),r["law"]+" "+str(r["paths"]),fmt(r["stale_mse"],0),
           fmt(r["dated_mse"],0),cut(r),"Yes" if r["each_quarter_improved"] else "No") for r in fleet],
         "MW-squared change from fleet scaling")
    para("For Mode B the scalar capacity test changes the unit support on the same historical driver draws. B4 MSE compares daily 16:00–21:00 offers at A$0, A$100 and A$300/MWh after taking the median over paths. Mode A keeps observed capacity. The proposed first hurdle is a 5% MSE cut at each lead.")
    para("Registration can exceed historical operating support. At the archive boundary the registered and supported pairs are 252 / 0 MW at KIDSPHES, 242 / 240 MW at Yabulu and 125 / 100 MW for a single CAPBES1. The April 2026 Eraring FY27 scenario prior never enters Stage A. Absent dated coal regimes carry zero exposure.","callout")
    sec("families","Models","Which changes reduce offer error?")
    para("The lead-specific research loss is the mean of evening and tightest-half-hour MAE. Evening uses 16:00–21:00 hourly means. Tightest uses the actual minimum local A$300 margin across 12 half-hours from 15:00, weighting tied minima equally within each day. Both score the three peak price knots. The boundary column scores 15:00–16:00 separately. All errors are MW.")
    report.compare([(mode_id(m,l),baseline(m,l)["loss_mw"],final(m,l)["loss_mw"]) for m,l in first],
                   "Legacy","v25","Seven-step B1 change in mean evening and tightest loss","MW")
    sub("Seven B1 steps with driver inputs held fixed")
    grid(["Mode and lead","Step","Loss","Evening","Tightest","Boundary","Solar","LGC","Δ loss"],
         [(mode_id(m,l),route,fmt(x["loss_mw"]),fmt(x["evening"]),fmt(x["tightest"]),fmt(x["boundary"]),
           fmt(x["solar"]),fmt(x["lgc"]),fmt(x["delta_loss_mw"],1,True))
          for m,l in first for i,route in enumerate(B1_STEPS,1) for x in [stages[m,l,"b1_step_"+str(i)]]],
         "Seven cumulative B1 changes")
    para("The first B1 row is the matched control. Each delta compares with the previous step. A negative change reduces loss. Point estimates use one conditional path in A and the median over 50 coherent dated paths in B. The daily paths and the enumerated control appear separately.")
    sub("Model families on the corrected targets")
    family_order=["B1_v25","C1_structural",RESIDUAL,"B2_hybrid","B2_hybrid_B3"]
    core=[(m,l,r,families[m,l,r]) for m,l in first for r in family_order if (m,l,r) in families]
    grid(["Mode and lead","Model","Evening","Tightest","Solar","−$50","−$15","$0","LGC","CRPS"],
         [(mode_id(m,l),r,*[fmt(x[k]) for k in ("evening","tightest","solar","q_neg50","q_neg15","q_0","lgc","crps")])
          for m,l,r,x in core],"Family errors at the three solar knots and on peak offers")
    para("Solar-trough errors use 09:00–16:00 submitted offers at −A$50, −A$15 and A$0/MWh. The LGC column measures pegged VRE MW. CRPS covers every hour at ten price knots and uses the raw ensemble. In A, its single path makes it an absolute error. C1 residuals are a diagnostic using earlier out-of-fold errors only. T−90 lacks eligible initial history, so no residual score exists there.")
    change_a=families["A",1,RESIDUAL]["loss_mw"]-families["A",1,"C1_structural"]["loss_mw"]
    change_b=families["B",1,RESIDUAL]["loss_mw"]-families["B",1,"C1_structural"]["loss_mw"]
    para(f"The C1 residual changed T−1 loss by {fmt(change_a,2,True)} MW in conditional Mode A and {fmt(change_b,2,True)} MW in Mode B. "
         f"At T−90 the final B1 model cut mean Mode B peak loss by {fmt(baseline('B',90)['loss_mw']-b90['loss_mw'],2)} MW while solar error rose by {fmt(b90['solar']-baseline('B',90)['solar'],2)} MW. "
         f"B2 with the B3 override recorded T−1 CRPS of {fmt(families['B',1,'B2_hybrid_B3']['crps'],2)} MW compared with {fmt(b1['crps'],2)} MW for B1_v25. Better distribution scores alone cannot qualify a route.","callout")
    sub("B2 donor concentration")
    grid(["Mode and lead","Model","Unique dates","Effective donors","Largest share","HHI","Fallbacks"],
         [(mode_id(m,l),r,fmt(x["unique_donors"]),fmt(x["n_eff"]),pct(x["max_share"]),fmt(x["HHI"],4),
           fmt(x["fallback_count"])) for m,l,r,x in core if r.startswith("B2")],"Donor support by model and lead")
    para("The donor audit measures the complete fleet per source ensemble. These figures average the three quarterly audits. Effective donors equal the reciprocal of the sum of squared donor weights (HHI). The five regional copies of each audit are never added together.")

    sec("events","Tight days","A lower bias can still miss more days")
    para("Each region-day is positive if any local resource-limited margin in the stated window falls below zero. Expected counts sum raw probabilities. Bias equals expected less observed. Hits, misses and false alarms use a fixed probability threshold of 0.5. A dash denotes an undefined rate. The two windows can identify the same day.")
    grid(["Mode and lead","Model","Window","Observed","Expected","Bias","Hits","Misses","False alarms","Recall","Precision","Tied days"],
         [(mode_id(m,l),r,window,fmt(x[k+"observed"],0),fmt(x[k+"expected"],2),fmt(x[k+"count_bias"],2,True),
           fmt(x[k+"hits"],0),fmt(x[k+"misses"],0),fmt(x[k+"false_alarms"],0),pct(x[k+"recall"]),pct(x[k+"precision"]),
           fmt(x[k+"actual_tied_days"],0))
          for m,l in first for r in [BASELINE,"B1_v25"] for x in [families[m,l,r]]
          for window,k in [("15–16","boundary_"),("16–21","evening_"),("15–21","full_")]],"Local margin event counts")
    sub("Cancellation and probability accuracy")
    grid(["Mode and lead","Model","Bias per cell","Mean absolute bias","Brier","Count coverage","Total misses"],
         [(mode_id(m,l),r,fmt(x["full_bias_per_cell"],2,True),fmt(x["full_mae_days"],2),fmt(x["full_brier"],4),
           pct(x["full_count_coverage"]),fmt(x["full_misses"],0)) for m,l,r,x in core],"Count errors, coverage and Brier score")
    para("The 15:00–21:00 test averages absolute count errors by region-quarter and compares observed counts with raw P10–P90 path counts. The last column totals missed days across all cells. No alert tuning or probability adjustment uses outer outcomes. The threshold curve is diagnostic only. Historical transfer-screen counts and local event counts have different event definitions.")
    sec("spread","Uncertainty","How much spread comes from the paths?")
    para("The legacy law samples five dates from a 35-donor support for each day. Enumeration includes all 35 atoms. Its rank across days is artificial, so its path count quantiles have no multi-day interpretation. The coherent law samples consecutive three-to-five day blocks. It changes the driver law as well as sample size.")
    distilled=[]
    for lead in (90,1):
        frozen=stages["B",lead,"published"]
        distilled.append(("T−"+str(lead),"Frozen B1","5 daily","—",pct(frozen["coverage80"]),"—","—","—",fmt(frozen["crps"])))
        for r in spread:
            if r["lead"]!=lead or r["cells"]!=15:
                continue
            if not (r["model"]==BASELINE or (r["model"]=="B1_v25" and r["law"]=="daily") or
                    (coherent(r) and r["model"] in CENTRES)):
                continue
            distilled.append(("T−"+str(lead),r["model"]+" · "+r["fleet"],str(r["paths"])+" "+r["law"],
                              fmt(r["intensity"]),pct(r["coverage80"]),fmt(r["width80"],0),
                              pct(r.get("calibrated_coverage80")),fmt(r.get("calibrated_width80"),0),fmt(r["crps"])))
    grid(["Lead","Model","Draws","OOF weight","Raw","Width MW","Adjusted","Adj width MW","CRPS"],distilled,
         "Marginal coverage and ensemble diagnostics")
    para("The table evaluates nominal 80% bands for the ten hourly offer knots. Innovations use free-simplex out-of-fold errors. A weight of zero leaves the centre unchanged. For T−1 the eligible initial samples are 284, 376 and 466 days. Marginal conformal corrections use the 45-day calibration split before each outer origin. Corrected intervals do not change paths, CRPS, event probabilities or eligibility.")
    para("T−90 has only 0, 20 and 110 initial days after embargoes. All fall below the 180-day requirement. This lead abstains from residuals, learned error spread and conformal calibration. Missing cells remain unscored.","callout scope-note")
    report.compare([(x["region"],100*x["coverage80"],100*x["calibrated_coverage80"]) for x in bands],
                    "Raw","Adjusted","T−1 marginal coverage by region, B1_v25 with 50 paths and zero innovation","%",limit=100)
    grid(["Region","T−90 raw","T−1 raw","T−1 adjusted","Raw MW","Adjusted MW","Raw score","Adjusted score"],
         [(r["region"],pct(z["coverage80"]),pct(r["coverage80"]),pct(r["calibrated_coverage80"]),
           fmt(r["width80"]),fmt(r["calibrated_width80"]),fmt(r["interval_score80"]),fmt(r["calibrated_interval_score80"]))
          for r in bands for z in regions if z["region"]==r["region"] and z["lead"]==90 and z["model"]=="B1_v25"
          and z["intensity"]==0 and coherent(z)],"Regional B1_v25 coverage and interval score")
    sub("FY26 Q4 T−90 convergence on nested paths")
    pilot_groups=[r for r in pilots if r["law"]!="enumerated"]
    grid(["Model","Law","Paths","Coverage","Δ pp","CRPS","Mean tight days","Max |Δ days|","Tolerance"],
         [(r["model"],r["law"],r["paths"],pct(r["coverage80"]),fmt(r.get("coverage_change_pp"),3,True),
           fmt(r["crps"],2),fmt(r["full_expected"]/5,2),fmt(r.get("max_abs_region_days_change"),2),
           "—" if r["paths"]==5 else ("Pass" if r["passes_mc_tolerance"] else "Unstable"))
          for r in sorted(pilot_groups,key=lambda z:(z["model"],z["paths"]))],"Nested convergence changes")
    para("The comparisons use 5 → 50 → 200 → 400 paths within each law. Stability requires an aggregate coverage change of at most two percentage points and a maximum absolute change of at most one expected tight day in each region. This pilot measures Monte Carlo variability on one quarter. It cannot validate the underlying driver law.")
    by_n={r["paths"]:r for r in pilot_groups if r["model"]=="B1_v25"}
    qld=next(r for r in bands if r["region"]=="QLD1")
    para(f"At T−1, QLD1 coverage increased from {pct(qld['coverage80'])} to {pct(qld['calibrated_coverage80'])}. "
         f"The coherent T−90 pilot moved by as much as {fmt(by_n[200]['max_abs_region_days_change'],3)} expected days between 50 and 200 paths, and {fmt(by_n[400]['max_abs_region_days_change'],3)} days between 200 and 400. "
         f"Even the 400-path coverage of {pct(by_n[400]['coverage80'])} fell well below the 80% target.","callout")
    sec("gates","Eligibility","Region and lead decisions")
    para("Only the 50-path corrected Mode B run with zero added error is selectable. Each challenger must clear both B1 controls on matched rows, the event checks and 72–88% raw coverage at region, lead and pooled levels. C1 structural, B2 hybrid and B2 hybrid with B3 are eligible to compete. Other variants, including C1 residual, are diagnostic. The choice minimizes mean evening and tightest loss among qualifying routes.")
    grid(["Region","Lead","Point passes¹","Cleared all gates","Research route","Fallback"],
         [(d["region"],"T−"+str(d["lead"]),", ".join(r for r in d["point_winners"] if r in CENTRES[1:]) or "None",
           ", ".join(d["accepted"]) or "None",d["route"],"Yes" if d["fallback"] else "No")
          for d in decisions["decisions"]],"Research selection by region and lead")
    para("¹ Point passes show competing routes only. B1_v25 is the prespecified fallback when none qualifies. Using it for a scenario does not imply it passed the gates. Three reused quarters give a minimum one-sided sign-test probability of 0.125 even before Holm adjustment. Sign tests, leave-one-quarter-out effects and resampling summaries are descriptive.")
    points=[x for k,z in decisions["all_candidates"].items() if k in CENTRES[1:] for x in z["decisions"]
            if x.get("point_eligible")]
    if points and not chosen:
        para("Only "+", ".join(x["candidate"]+" in "+x["region"]+" at T−"+str(x["lead"]) for x in points)+
             " passed the point checks. Both the event and raw coverage gates remained unmet. No challenger was selected.","callout scope-note")
    para(f'The research fits use corrected targets through {bundle["train_last"]}, with origin {bundle["origin"]} and seed 42. The T−90 map drives the scenario exercise. The T−1 map drives the boundary diagnostic. No model is promoted. The primary bundle SHA-256 is '+bundle["primary_sha256"]+".","numerical")
    sec("boundary","Q3 check","An evaluation-only check on the June boundary")
    para("Calendar July–September 2026 is a previously inspected diagnostic. The two route maps, final fits, five common donor paths and forecasts were sealed before opening either outcome panel. This comparison cannot be used for tuning or prospective confirmation. It reproduces the frozen reference on the daily B4 definition.")
    para(q3["method"])
    metrics=q3["metrics"]
    report.compare([(r["region"]+(" · legacy" if r["basis"]=="v1_legacy" else " · corrected"),
                     r["v1_mae_mw"],r["v25_mae_mw"]) for r in metrics],
                   "Frozen","v25","Boundary MAE at A$0, A$100 and A$300/MWh","MW")
    grid(["Targets","Region","Frozen MW","v25 MW","Reduction MW","Reduction %","Max replay gap"],
         [(r["basis"],r["region"],fmt(r["v1_mae_mw"],3),fmt(r["v25_mae_mw"],3),fmt(r["reduction_mw"],3,True),
           fmt(r["reduction_pct"],2,True)+"%",f'{r["frozen_max_mae_difference_mw"]:.3g}' if "frozen_max_mae_difference_mw" in r else "—")
          for r in metrics],"Daily median B4 error")
    para("For every entity and path, write offers as capacity A times share s. The symmetric capacity contribution is (Af − Ay)(sf + sy)/2 and the share contribution is (sf − sy)(Af + Ay)/2. These explain the signed mean over paths, days and knots. Median absolute error is nonlinear. The table therefore keeps the signed decomposition separate from MAE reduction.")
    attrib=pd.DataFrame([r for r in q3["attribution"] if r["fuel"]=="ALL" and r["status"]=="ALL"])
    agg=attrib.groupby(["basis","region","model"],as_index=False).mean(numeric_only=True)
    grid(["Targets","Region","Fit","Signed MW","Capacity","Share","Capacity first¹","Share first¹"],
         [(r["basis"],r["region"],r["model"],*[fmt(r[k],2,True) for k in ["delta_q_mw","symmetric_capacity_mw","symmetric_share_mw"]],
           *[fmt(r[k+"_capacity_mw"],1,True)+" / "+fmt(r[k+"_share_mw"],1,True) for k in ["capacity_first","share_first"]])
          for r in agg.to_dict("records")],"Both capacity and share orders and their symmetric average")
    para(f'¹ Each ordered pair gives capacity / share in MW. A zero capacity has zero share. The downloadable evidence separates entrants, exits and fuels. The maximum entity-level reconciliation error is {q3["max_identity_error_mw"]:.3g} MW.')
    sec("outlook","2027 Q1","A conditional quarter under dated stress")
    para("The stress pack places ER01 offline on 1–21 February, with recovery on 22 February, alongside +3°C in NSW1, QLD1 and SA1. Gas is A$18/GJ in QLD1 and A$20/GJ in NSW1, VIC1 and SA1. The LGC price is A$25/MWh. Both cases use 200 common paths. The companion workbench gives daily quantiles, the exact five-group decomposition and the input audit.")
    paired={(r["region"],r["scenario"]):r for r in forward["regional"]}
    grid(["Region","Reference MW","Stress MW","Δ MW","Ref tight days","Stress tight days","Δ days"],
         [(reg,fmt(a["mean_mw"]),fmt(b["mean_mw"]),fmt(b["mean_mw"]-a["mean_mw"],1,True),
           fmt(a["tight_days"],3),fmt(b["tight_days"],3),fmt(b["tight_days"]-a["tight_days"],3,True))
          for reg in REGIONS for a,b in [(paired[reg,"reference"],paired[reg,"stress"])]],
         "A$300 resource-limited evening depth and local deficit days")
    para("Each tight-day flag is a negative local half-hour margin between 15:00 and 21:00. The result cannot measure dispatch, transfer feasibility or unserved energy. B1 routes do not reprice thermal offers. Gas assumptions can be present with zero effect.")
    sec("download","Evidence","Methods, files and reproducibility")
    para(f'All runs use NEM time (UTC+10). Rolling driver paths use seed 472. Forward and frozen-boundary model calls use seed 42. Paired fit and label hashes are recorded in the fold manifest. The largest measured within-block lift discrepancy was {macro["max_block_error_mw"]:.3g} MW.')
    para("Source data come from Stage A monthly bid aggregates and matched regional demand, with the corrected directional loss-factor convention for bidirectional units. Frozen v1 files remain read-only. Ledger, model digests and the environment are recorded with the campaign. No claim is made for issue-time forecast skill.")
    return report.finish(report_downloads())


def report(dependencies):
    """Regenerate the two documents without training models or reopening outcomes."""
    from scripts.report_theme import report_theme as theme
    model=sealed_inputs(dependencies)
    q3=read(E/"q3_2026_v25_eval.json")
    fwd=read(E/"forward_2027q1_v25_summary.json")
    for part in (q3,fwd):
        verify_files(part["files"])
        ensure(part["lp_dispatch_enabled"] is False and not any(part["solver_calls"].values()),"Invalid result")
    ensure(q3["seal"]["v25_sha256"]==model["bundles"]["1"]["sha256"] and
           fwd["model_digest"]==model["primary_sha256"],"Wrong bundle in report")
    md,html=research_readout(q3,fwd,model)
    workbench=workbook_html(fwd)
    write(WORKBOOK,workbench)
    write(REPORT_MD,md)
    write(REPORT_HTML,html)
    inputs=[p for _,p in forward_downloads(fwd)+report_downloads()]+[
        E/"results_manifest.json",E/"scorecard.json",E/"fleet_scaling_summary.csv",E/"uncertainty_by_lead.csv",
        Path(theme.__file__),Path(theme.__file__).with_name("report.css"),Path(__file__).resolve()]
    proof=dict(inputs=hashes(inputs),outputs=hashes([WORKBOOK,REPORT_MD,REPORT_HTML]),
               protocol_sha256=digest(PROTOCOL),bundle_sha256=model["primary_sha256"],
               renderer=theme.VERSION,research_only=True,offline=True,lp_dispatch_enabled=False,
               dependency_id=digest(dependencies),generated_from_saved_evidence=True)
    put(R/"report_manifest.json",proof)



# ---- Independent artifact, rendering, isolation and repository checks. ----
QA_ROOT=E/"verification"
CHECKS=E/"v25_lean_verification.json"
SUMMARY=E/"v25_lean_campaign_summary.json"
ARTIFACTS=E/"wave3_artifacts.json"


def static_qa(path,downloads):
    from base64 import b64decode
    from html.parser import HTMLParser
    import re
    ids,links,assets,embedded=[],[],[],{}
    class Reader(HTMLParser):
        def handle_starttag(self,tag,attrs):
            attr=dict(attrs)
            if "id" in attr:
                ids.append(attr["id"])
            if "src" in attr or (tag=="link" and attr.get("rel")=="stylesheet"):
                assets.append(attr.get("src",attr.get("href")))
            if tag=="a":
                href=attr.get("href","")
                if "download" in attr:
                    key=attr["download"]
                    ensure(key not in embedded and href.startswith("data:"),"Missing or duplicate file")
                    raw=b64decode(href.split(",",1)[1],validate=True)
                    computed=sha256(raw).hexdigest()
                    ensure(computed==attr["data-sha256"],"Damaged embedded data "+key)
                    embedded[key]=computed
                else:
                    links.append(href)
    html=path.read_text(encoding="utf-8")
    scanner=Reader()
    scanner.feed(html)
    scanner.close()
    ensure(not assets and not re.search(r"(@import|url\s*\(\s*['\"]?(?:https?:|//))",html,re.I),
           "Unexpected rendering asset in "+rel(path))
    ensure(len(set(ids))==len(ids) and all(x.startswith("#") and x[1:] in ids for x in links),
           "Anchor problem in "+rel(path))
    expected={(p.name if p.name!="manifest.json" else tag.split()[0].lower()+"_manifest.json"):sha256_file(p)
              for tag,p in downloads}
    ensure(embedded==expected and len(expected)==len(downloads),"Download set mismatch")
    return dict(sha256=sha256_file(path),ids=len(ids),internal_links=len(links),external_assets=assets,
                download_count=len(embedded),embedded_sha256=embedded)


@contextmanager
def local_temporary(path):
    """Confine browser/test helper scratch to a new, owned empty directory."""
    from tempfile import TemporaryDirectory
    path=safe(path)
    path.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=path,prefix="qa_") as location:
        with patch.dict(os.environ,dict(TMP=location,TEMP=location,TMPDIR=location)):
            yield Path(location)


def browser_qa():
    """Exercise the real file URLs offline at desktop and phone widths."""
    from playwright.sync_api import sync_playwright
    runs=[]
    screens=[]
    fwd=read(E/"forward_2027q1_v25_summary.json")
    daily={(x["region"],x["date_nem"]):x for x in fwd["daily"]}
    def capture(p,component,name):
        target=safe(QA_ROOT/name)
        data=p.screenshot(animations="disabled") if component is None else p.locator(component).screenshot(animations="disabled")
        screens.append(write(target,data))
    def no_overlap(p):
        return p.evaluate("""() => {
            const bad=[];
            for(const svg of document.querySelectorAll("svg")){
              const text=Array.from(svg.querySelectorAll("text"));
              for(let i=0;i<text.length;i++) {
                const a=text[i].getBoundingClientRect(),box=svg.getBoundingClientRect();
                if(a.left<box.left-1 || a.right>box.right+1 || a.bottom>box.bottom+1 || a.top<box.top-1)
                    bad.push(["bounds",text[i].textContent]);
                for(let j=0;j<i;j++){
                  const b=text[j].getBoundingClientRect();
                  if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
                     Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)
                      bad.push(["overlap",text[i].textContent,text[j].textContent]);
                }
              }
            }
            return bad;
        }""")
    with local_temporary(QA_ROOT),sync_playwright() as pw:
        settings=dict(headless=True,args=["--disable-background-networking","--disable-sync","--disable-component-update",
                                          "--no-first-run","--disable-default-apps"])
        browser=pw.chromium.launch(**settings)
        version=browser.version
        try:
            for width,height in ((1440,1000),(390,844)):
                for document,label in ((WORKBOOK,"forward"),(REPORT_HTML,"campaign")):
                    events,network=[],[]
                    ctx=browser.new_context(viewport=dict(width=width,height=height),offline=True,accept_downloads=True)
                    page=ctx.new_page()
                    page.on("pageerror",lambda x:events.append(str(x)))
                    page.on("console",lambda x:events.append(x.text) if x.type=="error" else None)
                    page.on("request",lambda x:network.append(x.url[:200]) if x.url.startswith(("http:","https:")) else None)
                    page.goto(document.as_uri(),wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.add_style_tag(content="html{scroll-behavior:auto!important}")
                    page.set_default_timeout(15000)
                    ensure(page.locator("h1").count()==1,"Missing heading")
                    overflow=page.evaluate("document.documentElement.scrollWidth-window.innerWidth")
                    ensure(overflow==0, "Document exceeds viewport "+str((width,label,overflow)))
                    ensure(not no_overlap(page),"Chart label collision "+str(no_overlap(page)))
                    capture(page,None,f"{label}_{width}_top.png")
                    if label=="forward":
                        capture(page,"#daily figure",f"forward_{width}_daily.png")
                        capture(page,"#attribution figure",f"forward_{width}_waterfall.png")
                        ensure(page.locator("#day").input_value()=="31" and
                               "0 MW planned" in page.locator("#readback").inner_text(),"Outage readout")
                        page.locator('[data-jump="52"]').click()
                        ensure(page.locator("#day").input_value()=="52" and
                               "720 MW planned" in page.locator("#readback").inner_text(),"Recovery readout")
                        for j,region in enumerate(REGIONS):
                            page.locator("#region").select_option(region)
                            ensure(page.locator("#region2").input_value()==region,"Region controls diverged")
                            for state,kind in [("risk","tight_days"),("depth","mean_depth_mw")]:
                                page.locator(f'[data-measure="{state}"]').click()
                                page.locator(f'[data-bridge="{kind}"]').click()
                                ensure(page.locator("#bandLabel").is_visible()==(state=="depth"),"Incorrect legend")
                                ensure(region in page.locator("#profileTitle").inner_text() and
                                       region in page.locator("#bridgeTitle").inner_text(),"Region readout drift")
                                ensure(page.locator("#water rect").count()==7,"Unrendered components")
                                def rendered(value,n):
                                    # The Python bridge can transmit +0.0 as JS -0.
                                    return page.evaluate("""([x,n])=>(x===0?0:x).toLocaleString('en-AU',
                                           {minimumFractionDigits:n,maximumFractionDigits:n})""",[value,n])
                                for index,date in ((31,"2027-02-01"),(52,"2027-02-22")):
                                    page.locator(f'[data-jump="{index}"]').click()
                                    expected=daily[region,date]
                                    for field,scenario in enumerate(("reference","stress"),1):
                                        stat=(expected[scenario+"_p50_mw"] if state=="depth" else
                                              100*expected[scenario+"_tight_probability"])
                                        line=page.locator("#readback b").nth(field).inner_text()
                                        ensure(line==rendered(stat,1)+(" MW" if state=="depth" else "%"),
                                               f"Daily readout drift in {scenario} {region} {state} {date}")
                                value=fwd["shapley"][kind]["scenario"][2][j]
                                ensure(rendered(value,3 if state=="risk" else 2) in page.locator("#bridgeValues").inner_text(),
                                       "Incorrect scenario endpoint")
                                ensure(not no_overlap(page),f"Chart text collision {region}/{state}/{width} "+str(no_overlap(page)))
                        page.locator("#region2").select_option("NSW1")
                        page.locator("#day").press("End")
                        ensure(page.locator("#region").input_value()=="NSW1" and
                               page.locator("#day").input_value()=="89","End of quarter unavailable")
                        page.locator('[data-jump="31"]').click()
                        ensure(page.locator("#day").input_value()=="31","Window start unavailable")
                    else:
                        capture(page,"#spread figure",f"campaign_{width}_coverage.png")
                    anchors=page.locator("nav a")
                    for i in range(anchors.count()):
                        link=anchors.nth(i)
                        dest=link.get_attribute("href")
                        link.click()
                        page.wait_for_function("x=>location.hash===x",arg=dest)
                    with page.expect_download() as dl:
                        page.locator("a[download]").first.click()
                    loaded=dl.value
                    actual=sha256_file(loaded.path())
                    ensure(actual==page.locator("a[download]").first.get_attribute("data-sha256"),
                           "Offline download differs from source")
                    ensure(not events and not network,"Browser issue "+repr((events,network)))
                    runs.append(dict(report=rel(document),viewport=[width,height],offline=True,
                                     document_overflow_px=overflow,external_requests=network,errors=events,
                                     checked_links=anchors.count(),download_sha256=actual,svg_label_issues=[],
                                     interactions="All five regions, both charts, two metrics, dates, links and download"
                                                  if label=="forward" else "Navigation, figures and download"))
                    ctx.close()
        finally:
            browser.close()
    return dict(browser="Chromium",version=version,runs=runs,screenshots=hashes(screens))


def check_reports():
    import re
    manifest=read(R/"report_manifest.json")
    for key in ("inputs","outputs"):
        verify_files(manifest[key])
    fwd=read(E/"forward_2027q1_v25_summary.json")
    static={rel(p):static_qa(p,files) for p,files in
            [(WORKBOOK,forward_downloads(fwd)),(REPORT_HTML,report_downloads())]}
    links=re.findall(r"\]\(([^)]+)\)",REPORT_MD.read_text(encoding="utf-8"))
    ensure(len(links)==len(report_downloads()) and all((R/x).resolve().is_file() for x in links),"Broken Markdown link")
    qa=browser_qa()
    result=dict(static=static,browser=qa,markdown_links=len(links),outputs=manifest["outputs"])
    put(QA_ROOT/"report_checks.json",result)
    return result



# Used only for the two unmodified pytest commands. No changes to collection or assertions.
TEST_GUARD = r'''"""Keep repository test scratch separate from frozen evidence."""
import os
import sys
import tempfile
base = os.path.normcase(os.path.abspath(os.environ["WAVE3_REPO"]))
scratch = os.path.normcase(os.path.abspath(os.environ["WAVE3_TEST_ROOT"]))
allowed = [os.path.normcase(os.path.abspath(p)) for p in os.environ["WAVE3_ALLOWED"].split(os.pathsep)]
original_mkdtemp = tempfile.mkdtemp

def owned_mkdtemp(suffix=None,prefix=None,dir=None):
    if dir and os.path.normcase(os.path.abspath(os.fsdecode(dir))) == base:
        dir = scratch
    return original_mkdtemp(suffix=suffix,prefix=prefix,dir=dir)

def guard(event, args):
    if event == "open":
        if not args[2] & (os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_APPEND|os.O_CREAT):
            return
        files = [args[0]]
    elif event in ("os.remove","os.mkdir","os.rmdir","os.utime","os.chmod","os.rename","os.link","os.symlink"):
        files = args[:2] if event in ("os.rename","os.link","os.symlink") else args[:1]
    else:
        return
    for value in files:
        if isinstance(value,(str,bytes,os.PathLike)):
            name = os.path.normcase(os.path.abspath(os.fsdecode(value)))
            if name == base or name.startswith(base + os.sep):
                if not any(name == root or name.startswith(root + os.sep) for root in allowed):
                    if event == "os.mkdir" and os.path.isdir(name):
                        continue
                    raise PermissionError("Repository write outside isolated test scratch " + name)
tempfile.mkdtemp = owned_mkdtemp
sys.addaudithook(guard)
with open(os.path.join(scratch,"active_"+str(os.getpid())),"wb") as mark:
    mark.write(b"isolated")
'''


def known_workbook():
    """Diagnose line endings in memory. Never repair the frozen reference."""
    file=pipeline.WORKBOOK
    data=file.read_bytes()
    source=read(pipeline.P5)
    normalized=data.replace(b"\r\n",b"\n")
    info=dict(path=rel(file),raw_sha256=sha256(data).hexdigest(),crlf_count=data.count(b"\r\n"),
              normalized_in_memory_sha256=sha256(normalized).hexdigest(),published_sha256=source["offline_sha256"],
              baseline_sha256=sha256_file(rebuild.BASELINE),written=False)
    ensure(info["crlf_count"]==209 and info["normalized_in_memory_sha256"]==info["published_sha256"] and
           info["raw_sha256"]!=info["published_sha256"],"Unexpected reference workbook identity")
    return info


def test_summary(path,log,rc,wall_seconds,command,customization,extra):
    import re
    from xml.etree import ElementTree as xml
    suites=xml.parse(path)
    suite=suites.find("testsuite")
    counts={k:int(suite.get(k)) for k in ("tests","errors","failures","skipped")}
    failures=[]
    for case in suites.iter("testcase"):
        for kind in ("failure","error"):
            failure=case.find(kind)
            if failure is not None:
                failures.append(dict(test=case.get("classname")+"::"+case.get("name"),kind=kind,
                                     reason=failure.get("message","")[:550]))
    raw=log.read_bytes()
    encoding="utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig"
    lines=[line.strip() for line in raw.decode(encoding,errors="replace").splitlines()]
    summary=next((line for line in reversed(lines) if re.search(r"[\d.]+s(?: \(.*\))?(?: =+)?$",line)
                  and any(k in line for k in ("passed","failed","error","skipped"))),None)
    ensure(summary is not None, "No pytest summary in "+rel(log))
    tokens={name:int(n) for n,name in re.findall(r"(\d+)\s+(passed|failed|errors?|warnings?|skipped|xfailed|xpassed)\b",summary)}
    warnings=tokens.get("warnings",tokens.get("warning",0))
    n_pass=tokens.get("passed",0)
    ensure(n_pass+counts["skipped"]+counts["errors"]+counts["failures"]==counts["tests"] and
           counts["failures"]==tokens.get("failed",0), "Test case accounting mismatch")
    fixture=known_workbook()
    expected="tests.bidstack.test_end_to_end_integration::test_offline_workbook"
    previous=read(E/"stage_0b_verification.json")["test_results"]
    prior=all(expected in json.dumps(previous[label]) for label in ("bidstack","repository"))
    known=(rc==1 and counts["failures"]==1 and counts["errors"]==0 and len(failures)==1 and
           failures[0]["test"]==expected and prior and
           fixture["raw_sha256"] in "\n".join(lines) and fixture["published_sha256"] in "\n".join(lines))
    ok=known or (rc==0 and not failures)
    return dict(command=command,returncode=rc,**counts,passed=n_pass,warnings=warnings,summary=summary,
                runtime_seconds=float(re.search(r"\bin ([\d.]+)s",summary).group(1)),
                xml_seconds=float(suite.get("time")),wall_seconds=round(wall_seconds,4),
                failed_cases=failures,known_crlf_failure_only=known,no_new_failures=ok,
                baseline_test_verification_sha256=sha256_file(E/"stage_0b_verification.json"),
                harness_sha256=sha256_file(customization),pytest_addopts=extra,artifacts=hashes([path,log]))


@contextmanager
def short_test_root():
    """Deep atomic snapshots have 101-character filenames. Allow for Win32 MAX_PATH."""
    import uuid
    root=safe(E/"r")
    ensure(root.parent==E.resolve() and root.name=="r" and not root.exists(),"Test scratch already occupied")
    root.mkdir(exist_ok=False)
    owner=root/".wave3-owner"
    token=uuid.uuid4().hex
    owner.write_text(token,encoding="ascii")
    try:
        yield root
    finally:
        checked=root.resolve(strict=True)
        ensure(checked==E.resolve()/"r" and checked==root and not root.is_symlink() and
               owner.read_text(encoding="ascii")==token,"Test scratch ownership changed")
        shutil.rmtree(checked)


def live_test_bytes(temp, retries):
    """Retry a whole storage sample if pytest is replacing one of its scratch paths."""
    for attempt in range(10):
        try:
            # Count the four disjoint roots once. The resting inventory also
            # breaks out subdirectories and is checked again after cleanup.
            return sum(rebuild._size(p) for p in (V1,D,ROOT/"execution",ROOT/"reports"))
        except OSError as exc:
            transient=(isinstance(exc,(FileNotFoundError,NotADirectoryError)) or
                       getattr(exc,"winerror",None) in (2,3,5,32,33,267,303))
            if (not transient or attempt==9 or not exc.filename or
                    not Path(exc.filename).absolute().is_relative_to(temp)):
                raise
            retries.append(dict(utc=utc_now_iso(),path=rel(Path(exc.filename).absolute()),
                                winerror=getattr(exc,"winerror",None),attempt=attempt+1))
            time.sleep(min(1.0,0.05*2**attempt))
    raise AssertionError("No storage measurement")


def pytest_suite(name):
    """Legacy regression tests run in a separate process from the zero-LP experiment."""
    budget.reserve(650_000_000,"test scratch",fresh=True)
    ensure(name in ("bidstack","repository","path_recheck"),"Unknown suite")
    harness=write(QA_ROOT/"test_harness"/"sitecustomize.py",TEST_GUARD.encode("utf-8"))
    log=safe(QA_ROOT/f"{name}.log")
    xml=safe(QA_ROOT/f"{name}.xml")
    command=["-m","pytest","-q"]+(["tests/bidstack"] if name=="bidstack" else [])
    if name=="path_recheck":
        command.extend("tests/test_fundamentals_v3.py::"+node for node in (
            "test_completed_artifact_invalidated_and_dependents_reopened",
            "test_claim_exclusive_and_completion_requires_artifact",
            "test_portable_research_fit_and_reload"))
    label="python "+" ".join(command)
    event("active","pytest_"+name,command=label)
    before=isolation()
    with short_test_root() as temp:
        basetemp=temp/"p"
        scratch=temp/"t"
        scratch.mkdir()
        opts="-p no:cacheprovider --basetemp="+rel(basetemp)+" --junitxml="+rel(xml)+" --tb=short"
        pythonpath=os.pathsep.join([str(harness.parent),str(ROOT),*filter(None,os.environ.get("PYTHONPATH","").split(os.pathsep))])
        settings=dict(PYTHONPATH=pythonpath,PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",PYTEST_ADDOPTS=opts,
                      TEMP=str(scratch),TMP=str(scratch),TMPDIR=str(scratch),WAVE3_REPO=str(ROOT),
                      WAVE3_TEST_ROOT=str(scratch),WAVE3_ALLOWED=os.pathsep.join(map(str,(temp,xml,log,E/"numba_cache"))))
        env=dict(os.environ,**settings)
        ensure(not xml.exists() or xml.is_relative_to(QA_ROOT),"Invalid test output")
        if xml.exists():
            xml.unlink()
        begin=time.monotonic()
        retries=[]
        peak=live_test_bytes(temp,retries)
        with log.open("wb") as output:
            child=subprocess.Popen([sys.executable,*command],cwd=ROOT,env=env,stdout=output,
                                   stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
            try:
                while True:
                    try:
                        rc=child.wait(timeout=30)
                        break
                    except subprocess.TimeoutExpired:
                        peak=max(peak,live_test_bytes(temp,retries))
                        ensure(peak+300_000_000<LIMIT, "Stop before nearing storage warning")
                        print(utc_now_iso(),"testing",name,child.pid,round(time.monotonic()-begin,1),"s",flush=True)
            except BaseException:
                if child.poll() is None:
                    child.terminate()
                    child.wait()
                raise
        runtime=time.monotonic()-begin
        ensure((scratch/("active_"+str(child.pid))).is_file() and xml.is_file(),
               "Missing pytest guard or test evidence. Inspect "+rel(log))
        test=test_summary(xml,log,rc,runtime,label,harness,opts)
        peak=max(peak,live_test_bytes(temp,retries))
        ensure(peak+300_000_000<LIMIT, "Stop before nearing storage warning")
        test.update(guard_verified=True,temporary_bytes=rebuild._size(temp),peak_broad_bytes_observed=peak,
                    storage_sample_retries=retries,
                    test_options="Standard assertion and test collection. Bytecode and pytest cache writes disabled.")
    ensure(isolation()==before,"Test touched archive")
    put(QA_ROOT/f"{name}.json",test)
    event("completed","pytest_"+name,summary=test["summary"],wall_seconds=test["wall_seconds"])
    return test



def evidence_checks(dependencies):
    """Recompute independent reductions from saved daily outcomes and signed manifests."""
    manifest=checked_manifest(dependencies)
    model=sealed_inputs(dependencies)
    fit_records=[]
    for lead,record in model["bundles"].items():
        path=ROOT/record["path"]
        ensure(path.is_relative_to(D/"models") and path.stem==record["sha256"]==sha256_file(path),"Corrupt model")
        ensure(record["routes"]==model["routes"][lead],"Route digest drift")
        fit_records.append(dict(lead=int(lead),sha256=record["sha256"],model_id=record["model_id"]))
    decisions=read(E/"promotion_decisions_v25.json")
    ensure(not decisions["promoted"] and decisions["research_only"] and decisions["routes"]==model["routes"] and
           len(decisions["decisions"])==10 and len(decisions["all_candidates"])==len(ROUTES),
           "Research selection mismatch")
    q3=read(E/"q3_2026_v25_eval.json")
    forward=read(E/"forward_2027q1_v25_summary.json")
    results=read(E/"results_manifest.json")
    for stage in (manifest,results,q3,forward):
        ensure(stage["lp_dispatch_enabled"] is False and len(stage["solver_calls"])>=8 and
               not any(stage["solver_calls"].values()),"Nonzero solver counter or insufficient instrumentation")
    for obj in (q3,forward):
        verify_files(obj["files"])
    ensure(q3["seal"]["forecast_sha256"]==sha256_file(BOUNDARY_FILE) and
           q3["seal"]["v25_sha256"]==model["bundles"]["1"]["sha256"] and
           q3["seal"]["results_sha256"]==sha256_file(E/"results_manifest.json") and
           q3["seal_sha256"]==sha256_file(SEAL) and q3["max_identity_error_mw"]<1e-9, "Boundary seal mismatch")
    for dataset in q3["sources"].values():
        verify_files(dataset["files"])
    counts=[]
    frame=pd.read_csv(E/"rolling_scores_v25.csv",float_precision="round_trip",low_memory=False)
    tagged=frame.source.eq("refit")
    primary=frame.loc[tagged & frame.primary.eq(True)]
    ensure(len(frame.loc[~tagged])==60 and len(primary)==sum(2*5*(len(ROUTES)-(f.lead_days==90)) for f in FOLDS),
           "Missing primary scores")
    ensure(frame.loc[tagged,"lp_dispatch_enabled"].astype(str).str.lower().isin({"false","0","0.0"}).all(),
           "LP appeared in scoring table")
    for keys,part in primary.groupby(["basis","mode","lead","region"]):
        basis,mode,lead,region=keys
        ensure(part.quarter.nunique()==3 and part.model.nunique()==len(ROUTES)-(lead==90),"Primary panel mismatch")
        b1=part[part.model.eq("B1_v25")]
        ensure(b1.days.sum()==273 and b1.n.sum()==273*240 and b1.b4_n.sum()==273*3,"Incomplete quarter support")
        counts.append(dict(basis=basis,mode=mode,lead=lead,region=region,regional_score_rows=len(part),
                           eligible_quarters=3,model_count=part.model.nunique(),unique_days=273,
                           hourly_knots_per_model=int(b1.n.sum()),b4_knots_per_model=int(b1.b4_n.sum())))
    ensure(len(counts)==40,"Missing lead or region")
    steps=pd.read_csv(E/"b1_steps_ablation.csv")
    ensure(len(steps)==2520 and steps.groupby(["basis","mode","lead","region","quarter","window"]).step.nunique().eq(7).all(),
           "Incomplete B1 table")
    events=pd.read_parquet(E/"event_daily.parquet")
    event_keys=["quarter","lead","mode","model","region"]
    ensure(not events.duplicated(event_keys+["day","window"]).any() and
           events.alarm.eq(events.probability>=.5).all() and events.probability.between(0,1).all(),
           "Duplicate or malformed event flags")
    pivot=events.pivot(index=event_keys+["day"],columns="window",values="observed")
    ensure((pivot["15:00-21:00"]==pivot[["15:00-16:00","16:00-21:00"]].max(axis=1)).all(),
           "Event windows do not form a union")
    flags=events.assign(hits=events.observed*events.alarm,fp=(1-events.observed)*events.alarm,
                        loss=(events.probability-events.observed)**2)
    ev=flags.groupby(event_keys+["window"]).agg(observed=("observed","sum"),expected=("probability","sum"),
            hits=("hits","sum"),false_alarms=("fp","sum"),brier=("loss","mean")).reset_index()
    check=primary[primary.basis.eq("v2_corrected") & primary.model.isin([BASELINE,*CENTRES,RESIDUAL])]
    for window,k in WINDOW_KEYS.items():
        z=ev[ev.window.eq(window)].merge(check,on=event_keys,validate="1:1")
        ensure(len(z)==len(check),"Event metrics have missing cells")
        for name in ("observed","expected","hits","false_alarms","brier"):
            np.testing.assert_allclose(z[name],z[k+"_"+name],atol=1e-10,rtol=0)
    metrics=pd.read_csv(E/"q3_2026_daily.csv",float_precision="round_trip")
    ensure(len(metrics)==2*2*2*3*92 and not metrics.duplicated(["basis","region","model","knot","day"]).any(),
           "Wrong Q3 population")
    daily_mae=metrics.groupby(["basis","region","model"]).absolute_mw.mean()
    for item in q3["metrics"]:
        for m,k in [("v1","v1_mae_mw"),("v25_lean","v25_mae_mw")]:
            ensure(abs(item[k]-daily_mae[item["basis"],item["region"],m])<1e-9,"Daily MAE reduction drift")
    for row in q3["attribution"]:
        for k in ("capacity_first","share_first","symmetric"):
            ensure(abs(row[k+"_capacity_mw"]+row[k+"_share_mw"]-row["delta_q_mw"])<1e-8,"Attribution drift")
    ensure(forward["model_digest"]==model["primary_sha256"] and
           forward["shapley"]["lp_dispatch_enabled"] is False and forward["shapley"]["subset_count"]==32 and
           forward["checks"]["recovery_matching_paths"]==200,"Invalid simulation evidence")
    trajectory=pd.read_csv(E/"forward_2027q1_daily_trajectory.csv",float_precision="round_trip")
    ensure(len(trajectory)==450 and not trajectory.duplicated(["date_nem","region"]).any(),"Missing days")
    for info in forward["manifests"].values():
        target=ROOT/info["manifest"]
        ensure(target.is_relative_to(D/"runs") and sha256_file(target)==info["sha256"],"Wrong forecast location")
        m=engine.read_manifest(target)
        ensure(m["lp_dispatch_enabled"] is False and m["coupled_lp"] is None and m["solver"] is None and
               m["margin_mode"]=="algebraic" and m["n_paths"]==200 and m["seed"]==42 and
               m["sources"]==engine._sources(),"Unexpected engine inputs")
    for regional in forward["regional"]:
        a=trajectory[trajectory.region.eq(regional["region"])]
        tag=regional["scenario"]+"_"
        dates=a.date_nem.between("2027-02-01","2027-02-22",inclusive="left")
        ensure(len(a)==90 and dates.sum()==21 and a.er01_outage.eq(dates).all() and
               a.stress_er01_planned_mw[dates].eq(0).all() and
               a.stress_er01_planned_mw[~dates].eq(a.reference_er01_planned_mw[~dates]).all() and
               a.stress_er01_planned_mw[a.date_nem=="2027-02-22"].iat[0]==720,
               "Dated outage or recovery drift")
        ensure((a[tag+"p10_mw"]<=a[tag+"p50_mw"]).all() and (a[tag+"p50_mw"]<=a[tag+"p90_mw"]).all(),
               "Crossing quantiles")
        ensure(abs(a[tag+"mean_mw"].mean()-regional["mean_mw"])<1e-8 and
               abs(a[tag+"tight_probability"].sum()-regional["tight_days"])<1e-10,"Daily and quarterly reducers disagree")
    shapley=pd.read_csv(E/"forward_2027q1_shapley.csv",float_precision="round_trip")
    subsets=pd.read_csv(E/"forward_2027q1_subsets.csv",float_precision="round_trip")
    keys=["metric","price","region"]
    ensure(len(subsets)==960 and subsets.groupby(keys)["mask"].nunique().eq(32).all() and len(shapley)==150 and
           shapley.groupby(keys).step.nunique().eq(5).all(),"Missing coalitions or effects")
    direct_error=float(abs(shapley.groupby(keys).effect.sum()-shapley.groupby(keys).total_delta.first()).max())
    ensure(direct_error<1e-9,"CSV attribution error")
    data_hashes=hashes([D/"blocks.parquet",D/"diurnal_library.parquet",V1/"blocks.parquet",
                        V1/"diurnal_library.parquet",E/"stage_0b_manifest.json",OLD/"rolling_scores.csv"])
    return dict(paired_cells=manifest["cells"],regional_primary_rows=len(primary),rows_by_basis_mode_lead_region=counts,
                published_rows=int((~tagged).sum()),all_scored_rows=len(frame),b1_window_rows=len(steps),
                event_daily_rows=len(events),event_metrics_recomputed=len(ev),event_union_verified=True,
                data_hashes=data_hashes,bundle_digests=fit_records,
                boundary_seal_verified=True,boundary_daily_rows=len(metrics),boundary_error_mw=q3["max_identity_error_mw"],
                trajectories=len(trajectory),subset_values=len(subsets),waterfall_effects=len(shapley),
                max_abs_csv_attribution_error=direct_error,lp_dispatch_enabled=False,
                solver_calls={name:r["solver_calls"] for name,r in zip(("rolling","results","boundary","forward"),
                                                                      (manifest,results,q3,forward))})


def stage_history(dependency_id):
    ledger=[json.loads(line) for line in (E/"campaign_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    names=("rolling","results","boundary","forward","report")
    completed={k:next(x for x in reversed(ledger) if x["stage"]==k and x["state"]=="completed") for k in names}
    for item in completed.values():
        ensure(not any(item["solver_calls"].values()),"Failed solver isolation")
    active=[r for r in ledger if dependency_id[:16] in r.get("checkpoint","") and r["state"]=="completed"]
    ensure(active,"No completed score records")
    present={x["pid"] for x in active}
    first=next(x for x in ledger if x["stage"]=="rolling" and x["state"]=="active" and x["pid"] in present)
    max_rss=max(x["resources"]["peak_rss_bytes"] for x in ledger if "resources" in x)
    max_commit=max(x["resources"]["peak_committed_bytes"] for x in ledger if "resources" in x)
    failed_attempts=[dict(stage=r["stage"],pid=r["pid"],utc=r["utc"],elapsed_s=r["elapsed_s"],
                          cause=r["traceback"].strip().splitlines()[-1])
                     for r in ledger if r["state"]=="failed" and r.get("traceback")]
    work={r["stage"]:r["runtime_s"] for r in ledger if r["state"]=="completed" and
          r["stage"] in ("schedule_checks","reference","stress","shapley_32")}
    return dict(first_rolling_started_utc=first["utc"],rolling_worker_pids=sorted(present),
                latest_successful_invocations=completed,peak_rss_bytes=max_rss,peak_committed_bytes=max_commit,
                latest_successful_invocation_seconds=sum(x["seconds"] for x in completed.values()),
                forward_component_seconds=work,failed_attempts=failed_attempts,
                definition="Wall time includes validation and recovery. Component times come from the producing checkpoint, including work verified and reused after a failed check.",
                rolling_checkpoint_compute_seconds=sum(r["runtime_s"] for r in active),
                excluded_superseded_starts=[r["utc"] for r in ledger if r["state"]=="superseded"],
                ledger_sha256=sha256_file(E/"campaign_ledger.jsonl"))


def artifact_index():
    """Include every scored checkpoint, readable table, training bundle and test artifact."""
    rolling=read(E/"fold_manifest.json")
    results=read(E/"results_manifest.json")
    forward=read(E/"forward_2027q1_v25_summary.json")
    q3=read(E/"q3_2026_v25_eval.json")
    render=read(R/"report_manifest.json")
    scoped=set()
    for index in (rolling["files"],results["artifacts"],forward["files"],q3["files"],render["outputs"]):
        scoped.update(ROOT/name for name in index)
    for record in read(E/"bundle_manifest.json")["bundles"].values():
        scoped.add(ROOT/record["path"])
    scoped.update(p for p in QA_ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    scoped.update([E/"results_manifest.json",E/"q3_2026_v25_eval.json",E/"forward_2027q1_v25_summary.json",
                   E/"campaign_ledger.jsonl",E/"campaign_status.json",R/"report_manifest.json"])
    for p in list(scoped):
        side=p.with_suffix(".sha256")
        if side!=p and side.is_file():
            ensure(side.read_text(encoding="utf-8").split()[0]==sha256_file(p),"Sidecar mismatch "+rel(p))
            scoped.add(side)
    ensure(all(p.is_file() and any(p.is_relative_to(root) for root in (D,E,R)) for p in scoped),"Artifact scope violation")
    source_files=[Path(__file__).resolve(),ROOT/"bidstack/layer3/engine.py",
                  ROOT/"tests/bidstack/test_v25_parity_and_scenarios.py"]
    excluded=[rel(p) for p in (E/"folds").iterdir() if p.is_dir() and p.name!=rolling["dependency_id"][:16]]
    x=dict(dependency_id=rolling["dependency_id"],source_hashes=hashes(source_files),
           content_sha256=hashes(scoped),bytes_by_file={rel(p):p.stat().st_size for p in sorted(scoped)},
           count=len(scoped),excluded_fold_caches=sorted(excluded),
           scope="Wave 3 evidence including checksum sidecars. Superseded pilots, compiler caches and prior waves are counted in disk totals but excluded from scored output.",
           self_reference="This index and the two master JSON files use detached SHA-256 sidecars.")
    return x


def signed_write(path,value):
    from_digest=sha256_file(put(path,value))
    write(path.with_suffix(".sha256"),(from_digest+"  "+path.name+"\n").encode("utf-8"))
    return from_digest



def master_summary(dependencies,accounting,tests,stages,artifact_digest):
    model=read(E/"bundle_manifest.json")
    scores=read(E/"scorecard.json")
    decisions=read(E/"promotion_decisions_v25.json")
    q3=read(E/"q3_2026_v25_eval.json")
    fwd=read(E/"forward_2027q1_v25_summary.json")
    fold=read(E/"fold_manifest.json")
    body_keys=["mode","lead","model","cells","loss_mw","evening","tightest","boundary","b4_mse","solar","q_neg50",
               "q_neg15","q_0","lgc","crps","coverage80","width80","calibrated_coverage80","calibrated_width80",
               "unique_donors","n_eff","max_share","HHI","fallback_count"]
    body_keys.extend(p+"_"+field for p in WINDOW_KEYS.values() for field in
                     ("observed","expected","count_bias","hits","misses","false_alarms","recall","precision","brier"))
    outcomes=[{k:x.get(k) for k in body_keys} for x in scores["corrected_primary"]]
    errors={k:{field:fwd["shapley"][k][field] for field in ("max_error","permutation_max_error")}
            for k in ("mean_depth_mw","tight_days")}
    s=storage()
    now=utc_now_iso()
    elapsed=(pd.Timestamp(now)-pd.Timestamp(stages["first_rolling_started_utc"])).total_seconds()
    return dict(name=PROTOCOL["name"],scope="Wave 3 · Lean 80/20 paired quarterly bid stack",as_of_utc=now,
                status="verified_with_preexisting_failure" if any(x["failures"] for x in tests.values()) else "verified",
                git=dependencies["git"],git_commit_sha=dependencies["git"]["head"],script=rel(Path(__file__).resolve()),
                script_sha256=sha256_file(Path(__file__)),execution_dependency_id=digest(dependencies),
                source_inventory=rel(E/"dependencies.json"),source_inventory_sha256=sha256_file(E/"dependencies.json"),
                git_qualification="Uncommitted project work is included. The recorded source hashes define the run beyond Git HEAD.",
                published=False,protocol=PROTOCOL,runtime_seconds=elapsed,stage_runtime=stages,
                environment=dependencies["environment"],seeds=dict(rolling=472,fit=42,forward=42,shapley=42,
                                                                   control_donors=472,tree=17,bootstrap=0),
                input_sha256=dependencies["inputs"],basis_sha256=fold["source_sha256"],
                paired_grid=fold["paired_grid"],frozen_reductions=fold["frozen"],
                counts={k:accounting[k] for k in ("paired_cells","regional_primary_rows","rows_by_basis_mode_lead_region",
                             "published_rows","all_scored_rows","b1_window_rows","event_daily_rows","trajectories")},
                outer_folds=[asdict(f) for f in FOLDS],quarters=list(QUARTERS),
                modes=["A","B"],leads=[90,1],regions=REGIONS,plans=fold["plans"],
                chronological_splits={k:obj["split"] for k,obj in fold["fold_design"].items()},
                corrected_primary=outcomes,fleet_scaling=scores["fleet"],monte_carlo=scores["convergence"],
                gate_decisions=decisions["decisions"],research_routes=decisions["routes"],
                research_only=True,promoted=False,strict_receipts=False,prospective_confirmation=False,
                primary_bundle_sha256=model["primary_sha256"],fitted_through=model["train_last"],
                fit_origin=model["origin"],bundles=model["bundles"],
                q3_2026=dict(scope=q3["scope"],method=q3["method"],metrics=q3["metrics"],seal_sha256=q3["seal_sha256"],
                             alignment_sha256=q3["aligned_against"],attribution_basis=q3["interpretation"],
                             attribution=[x for x in q3["attribution"] if x["fuel"]=="ALL"],
                             max_identity_error_mw=q3["max_identity_error_mw"]),
                forward=dict(n_paths=200,seed=42,definition=fwd["definition"],risk=fwd["risk"],
                             manifests=fwd["manifests"],regional=fwd["regional"],shapley_subsets=32,
                             distinct_packs=fwd["shapley"]["distinct_packs"],errors=errors,
                             er01_days=fwd["checks"]["er01_outage_days"],recovery="2027-02-22",
                             recovered_planned_mw=fwd["checks"]["recovered_planned_mw"],
                             heat=fwd["checks"]["heat"],levers=fwd["lever_diagnostics"]),
                lp_dispatch_enabled=False,solver_calls=accounting["solver_calls"],test_results=tests,
                measured_storage=s,artifact_index=rel(ARTIFACTS),artifact_index_sha256=artifact_digest,
                verification=rel(CHECKS),workbook=rel(WORKBOOK),report_html=rel(REPORT_HTML),report_markdown=rel(REPORT_MD),
                qualifications=[*decisions["restrictions"],"Mode A has future realised drivers. Mode B is retrospective.",
                    "No T-90 residual, innovation or conformal calibration with 0, 20 and 110 initial days.",
                    "T-1 marginal calibrators never adjust event probabilities or earn a raw-path promotion.",
                    "Q3 2026 was previously inspected and is permanently excluded from fit and tuning.",
                    "Exact v1 published score reductions do not establish historical source-byte replay.",
                    "The ER01 outage and heat window coincide by design. Gas prices are constant through Q1.",
                    "AEMO limits are dispatch-solution outputs. The algebraic screen omits transfers, SOC and FCAS."])


def check_seals():
    for path in (CHECKS,SUMMARY,ARTIFACTS):
        ensure(sha256_file(path)==path.with_suffix(".sha256").read_text(encoding="utf-8").split()[0],
               "Detached checksum failed "+rel(path))
    checks,summary,inventory=[read(p) for p in (CHECKS,SUMMARY,ARTIFACTS)]
    verify_files(inventory["content_sha256"])
    verify_files(inventory["source_hashes"])
    current=storage()
    ensure(current==checks["measured_storage"]==summary["measured_storage"] and current["broad_bytes"]<LIMIT,
           "Resting inventory changed after signing")
    dependencies,context=campaign_context()
    ensure(isolation()==checks["frozen"] and dependencies["git"]==checks["git"]==summary["git"] and
           context==checks["git_head_reconciliation"]==summary["git_head_reconciliation"] and
           context["observed_git"]==checks["verification_git"]==summary["verification_git"] and
           summary["artifact_index_sha256"]==checks["artifact_index_sha256"]==sha256_file(ARTIFACTS),
           "Frozen evidence or verification references drifted")
    verify_files(read(R/"report_manifest.json")["inputs"])
    ensure(digest(dependencies)==inventory["dependency_id"]==summary["execution_dependency_id"],
           "Reproduction inputs changed")
    ensure(all(t["no_new_failures"] for t in checks["test_results"].values()),"Unexpected test failure")
    return dict(status=summary["status"],sha256=hashes([ARTIFACTS,SUMMARY,CHECKS]),
                verified_evidence_files=inventory["count"],storage=current,frozen=checks["frozen"])


def verify():
    with writer():
        budget.reserve(200_000_000,"verification",fresh=True)
        before=isolation()
        try:
            dependencies,context=campaign_context()
            git_info=dependencies["git"]
            event("active","verify",git=git_info,checkout_git=context["observed_git"])
            with no_dispatch() as guards:
                checks=evidence_checks(dependencies)
            report_qa=check_reports()
            event("completed","report_checks",sha256=sha256_file(QA_ROOT/"report_checks.json"))
            tests={name:pytest_suite(name) for name in ("bidstack","repository")}
            ensure(isolation()==before and campaign_context()==(dependencies,context),
                   "Inputs or checkout drifted during verification")
            verify_files(read(R/"report_manifest.json")["inputs"])
            put(QA_ROOT/"git_context.json",context)
            passed=all(t["no_new_failures"] for t in tests.values())
            event("completed" if passed else "failed","verify",tests={k:v["summary"] for k,v in tests.items()},
                  seconds=round(time.perf_counter()-RUN_START,4),solver_calls=guards)
            stages=stage_history(digest(dependencies))
            inventory=artifact_index()
            identity=signed_write(ARTIFACTS,inventory)
            verification=dict(verified_at_utc=utc_now_iso(),git=git_info,environment=env_info(),
                              frozen=before,workbook_diagnostic=known_workbook(),test_results=tests,
                              unchanged_archive=before["unchanged"],no_new_failures=passed,
                              script_sha256=sha256_file(Path(__file__)),evidence=checks,report_checks=report_qa,
                              artifact_index_sha256=identity,ledger_sha256=stages["ledger_sha256"],
                              lp_dispatch_enabled=False,verification_guard_calls=guards,
                              solver_policy="All rolling, selection, boundary, scenario and Shapley runs guard LP and dispatch calls. Separate regression suites exercise the repository's legacy LP code in isolated pytest subprocesses.",
                              test_isolation="No assertion, test selection or source edits. Temporary directories, cache and logs are confined to execution/bidstack_v25_lean. Frozen inputs are read-only.",
                              expected_exception="Original v1 workbook SHA-256 differs by 209 CRLFs. In-memory LF normalization reproduces the archived digest.",
                              elapsed_seconds=round(time.perf_counter()-RUN_START,4))
            diagnostic=QA_ROOT/"windows_path_diagnostic"/"repository.json"
            if diagnostic.is_file() and (QA_ROOT/"path_recheck.json").is_file():
                verification["initial_repository_path_error"]=dict(
                    initial=rel(diagnostic),initial_sha256=sha256_file(diagnostic),full_retry=rel(QA_ROOT/"repository.json"),
                    initial_setup_errors=read(diagnostic)["errors"],focused_recheck=read(QA_ROOT/"path_recheck.json"),
                    resolution="An initial 266-character Win32 temporary snapshot path caused three fixture errors. A shorter isolated directory makes the same paths 258 characters. Original tests, fixtures and nemic sources are unchanged.")
            summary=master_summary(dependencies,checks,tests,stages,identity)
            for document in (verification,summary):
                document.update(verification_git=context["observed_git"],git_head_reconciliation=context)
            prior=QA_ROOT/"git_drift_diagnostic"/"outcome.json"
            if prior.exists():
                verify_files(read(prior)["files"])
                verification["earlier_verification_checkout_change"]=dict(path=rel(prior),sha256=sha256_file(prior))
            interrupted=QA_ROOT/"windows_lock_diagnostic"/"outcome.json"
            if interrupted.exists():
                verify_files(read(interrupted)["inventory"])
                verification["interrupted_storage_sample"]=dict(path=rel(interrupted),sha256=sha256_file(interrupted),
                    partial_cases=read(interrupted)["partial_cases"],included_in_test_totals=False,
                    resolution="Retry temporary Windows sharing violations inside owned pytest scratch only. Each retry rescans all four roots. Persistent errors and redirected storage still stop verification.")
            if not passed:
                summary["status"]="test_failure_requires_investigation"
            # The two JSON lengths themselves enter disk usage. Iterate to a byte-level fixed point.
            for _ in range(10):
                sizes=storage()
                ensure(sizes["broad_bytes"]<LIMIT and sizes["requested_bytes"]<HARD,"Disk ceiling exceeded")
                verification["measured_storage"]=summary["measured_storage"]=sizes
                signed_write(CHECKS,verification)
                signed_write(SUMMARY,summary)
                if storage()==sizes:
                    break
            else:
                raise RuntimeError("Resting byte accounting did not converge")
            print(json.dumps(check_seals(),indent=2))
        except BaseException:
            event("failed","verify",traceback=traceback.format_exc())
            raise


if __name__=="__main__":
    main()
