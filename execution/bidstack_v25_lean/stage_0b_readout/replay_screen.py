"""Cross-check each daily minimum against the pinned solver and trace the flipped bids.

Run from the repository root. Default mode compares existing evidence. After a
new complete Stage 0B reconstruction use --write to regenerate the receipt before
rendering. This check requires local Git history and never restores working files.
"""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.dont_write_bytecode = True
for key in ("POLARS_MAX_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd
from bidstack.ingest import stage_a_v25_rebuild as v
from bidstack.layer1 import network_envelopes as net
from bidstack.pipeline import drivers
from bidstack.ingest.transform import PRICE_COLS, BAND_COLS
from bidstack.contracts.manifest import utc_now_iso

BLOB = "e5c719b2895050f50d6ebd895cf16df9fe3a9c1d:bidstack/layer25/fast_margin.py"
SOLVER_HASH = "415c51d66becc85ff204a1191b2ea625f0a9922986a46b2cc0a095340bd094bf"


def archived_solver():
    source = subprocess.check_output(["git", "--no-pager", "show", BLOB], cwd=REPO)
    if hashlib.sha256(source).hexdigest() != SOLVER_HASH:
        raise ValueError("Pinned v1 solver hash mismatch")
    reference = ModuleType("_v1_reference")
    exec(compile(source, "<pinned_v1_fast_margin>", "exec"), reference.__dict__)
    return reference


def check(reference):
    report = {
        "git_blob": BLOB,
        "solver_sha256": SOLVER_HASH,
        "verified_manifest_sha256": v.sha256_file(v.MANIFEST),
        "protocols": {},
        "flips": [],
        "method": "In-memory pinned v1 solver on simultaneous five-region Q300 inputs, independent of the installed solver. Strict negative minimum after abs(margin)<1e-7 zero snap. DUID changes are unrounded five-minute MW averaged over the observed slot. Packed regional totals round each basis separately.",
    }
    events = pd.read_parquet(v.DATA / "stage_0b_event_days.parquet")
    days = pd.date_range(v.START, v.END, inclusive="left")
    slots = days.repeat(12) + pd.to_timedelta(np.tile(np.arange(900, 1260, 30), len(days)), unit="min")
    r = drivers()
    supplies = {}
    for basis, root in [(v.LEGACY, v.FROZEN), (v.CORRECTED, v.STAGE)]:
        supplies[basis], demand = v._screen_inputs(root, r, slots)
    print("Input stack dimensions", demand.shape, flush=True)
    # Check all saved daily minima and each flip, including the supplementary sensitivity.
    for name, ev in events.groupby("protocol", sort=False):
        report["protocols"][name] = dict(
            region_days=len(ev),
            min_value_error_mw=0.0,
            mismatched_event_labels=0,
            mismatched_min_slot=0,
            mismatched_ties=0,
            distinct_calibrations=0,
        )
        res = report["protocols"][name]
        for cutoff, x in ev.groupby("network_through"):
            res["distinct_calibrations"] += 1
            cal = net.calibrate(cutoff)
            imonths = cal[1].index.get_level_values("month").unique()
            test_days = pd.DatetimeIndex(sorted(set(x.calendar_date)))
            take = slots.normalize().isin(test_days)
            net_months = {
                m: min(imonths, key=lambda k: min(abs(k - m), 12 - abs(k - m)))
                for m in test_days.month.unique()
            }
            bounds = {m: net.envelope(cal, match, True)[:2] for m, match in net_months.items()}
            low, high = np.array([bounds[m] for m in slots[take].month]).transpose(1, 0, 2)
            y = x.set_index(["calendar_date", "region_id"]).reindex(
                pd.MultiIndex.from_product([test_days, v.NEM_REGIONS])
            )
            assert len(y) == len(x) and not y.isna().any().any()
            for basis, mat in supplies.items():
                p = np.repeat(mat[take, None, :], 3, axis=1)
                calc = reference.fast_margin(p, demand[take], low, high, cal[2]).coupled[:, 2]
                calc = np.where(np.abs(calc) < 1e-7, 0.0, calc).reshape(len(test_days), 12, 5)
                minimum = calc.min(axis=1)
                res["min_value_error_mw"] = max(
                    res["min_value_error_mw"], float(np.max(abs(minimum.ravel() - y[basis + "_min_mw"])))
                )
                res["mismatched_event_labels"] += int(np.sum((minimum.ravel() < 0) != y[basis].to_numpy()))
                res["mismatched_min_slot"] += int(
                    np.sum(calc.argmin(axis=1).ravel() != y[basis + "_first_min_slot"].to_numpy())
                )
                res["mismatched_ties"] += int(
                    np.sum(
                        (calc == minimum[:, None, :]).sum(axis=1).ravel()
                        != y[basis + "_tie_count"].to_numpy()
                    )
                )
            print(name, str(cutoff.date()), len(y), "region-days", flush=True)
        assert res["min_value_error_mw"] <= 1.0e-9
        assert not any(
            res[k] for k in ("mismatched_event_labels", "mismatched_min_slot", "mismatched_ties")
        ), res
    for event in events.loc[events.flipped].itertuples(index=False):
        when = event.calendar_date + pd.Timedelta(minutes=900 + 30 * event.v2_corrected_first_min_slot)
        idx = slots.get_loc(when)
        obs = dict(
            day=str(event.calendar_date.date()),
            region=event.region_id,
            protocol=event.protocol,
            minimum_start_nem=str(when),
            legacy_min_mw=float(event.v1_legacy_min_mw),
            corrected_min_mw=float(event.v2_corrected_min_mw),
            stack_delta_mw={
                r: float(t)
                for r, t in zip(v.NEM_REGIONS, supplies[v.CORRECTED][idx] - supplies[v.LEGACY][idx])
            },
            duids=[],
        )
        m = when.strftime("%Y_%m")
        ladders = pd.read_parquet(v.STAGE / v._rel("bdu_ladders", m))
        runs = pd.read_parquet(v.STAGE / v._rel("bdu_changes", m))
        start = (runs.interval_start - when) / pd.Timedelta(minutes=5)
        overlap = (np.minimum(6, start + runs.interval_count) - np.maximum(0, start)).clip(lower=0)
        used = runs.assign(duration=overlap).loc[overlap > 0]
        z = used.merge(ladders[ladders.DIRECTION.eq("GEN")], on="ladder_id", validate="m:1")
        assert z.duration.groupby(z.DUID).sum().eq(6).all()
        prices = z[list(PRICE_COLS)].to_numpy(float)
        volume = z[list(BAND_COLS)].to_numpy(float).clip(0)
        raw = z.MAXAVAIL.to_numpy(float).clip(0)
        legacy = (z.tlf * z.dlf).to_numpy(float)
        new = z.effective_lf.to_numpy(float)

        def eligible(fac):
            return np.minimum(raw, np.where(prices / fac[:, None] <= 300.0, volume, 0.0).sum(axis=1))

        z["delta"] = (eligible(new) - eligible(legacy)) * z.duration / 6.0
        for (uid, reg), g in z[z.delta.ne(0)].groupby(["DUID", "REGIONID"]):
            moves = []
            for i in g.index:
                for j in np.where(
                    ((prices[i] / legacy[i] <= 300) != (prices[i] / new[i] <= 300)) & (volume[i] > 0)
                )[0]:
                    entry = dict(
                        band=int(j + 1),
                        submitted_aud_per_mwh=float(prices[i, j]),
                        legacy_rrn=float(prices[i, j] / legacy[i]),
                        corrected_rrn=float(prices[i, j] / new[i]),
                    )
                    if entry not in moves:
                        moves.append(entry)
            obs["duids"].append(
                dict(duid=uid, region=reg, delta_mw=float(g.delta.sum()), knot_crossings=moves)
            )
        for region, amt in obs["stack_delta_mw"].items():
            predicted = sum(rec["delta_mw"] for rec in obs["duids"] if rec["region"] == region)
            assert abs(predicted - amt) <= 0.5000001, (predicted, amt)
        report["flips"].append(obs)

    return report


def main():
    if not __debug__:
        raise RuntimeError("This audit requires enabled assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Record fresh evidence after a new reconstruction"
    )
    args = parser.parse_args()
    reference = archived_solver()
    telemetry = v._bounded_process()
    path = v.EXEC / "stage_0b_legacy_screen_check.json"
    with v._writer():
        v.verify_manifest()
        report = check(reference)
        if v.sha256_file(v.MANIFEST) != report["verified_manifest_sha256"]:
            raise RuntimeError("Changed Stage 0B manifest")
        v._check_frozen()
        if args.write:
            v._json(path, dict(**report, resources=telemetry(), checked_utc=utc_now_iso()))
        else:
            frozen = v._read(path)
            if report != {k: value for k, value in frozen.items() if k not in ("resources", "checked_utc")}:
                raise ValueError("Archived solver results differ from the receipt")
        print("Archived solver check passed", report["protocols"], flush=True)


if __name__ == "__main__":
    main()
