"""Research route selection, frozen bundle and one-way prospective confirmation."""

import json
import joblib
import numpy as np
import pandas as pd
from bidstack.pipeline import D, E, P2, P4, END, read_panel
from bidstack.contracts.manifest import write_json_manifest, sha256_file, DiskGuard
from bidstack.config import NEM_REGIONS
from bidstack.validation.campaign import eligible, scenario, models, PRICES, BLOCKS
from bidstack.validation.scorecard import paired_quarter_bootstrap
from bidstack.layer2.contracts import Q_COLS
from bidstack.analytics.diurnal_library import DiurnalLibrary, W

ROOT = D / "models"
LOCK = E / "stage_a_freeze.json"
CONFIRM = E / "q3_2026_confirmation.json"


def choose(folds):
    rows = []
    for f in folds:
        if f["diagnostic"]:
            continue
        for model, regions in f["scores"].items():
            for r, s in regions.items():
                dist = s["distribution"]
                rows.append(
                    dict(
                        quarter=f["quarter"],
                        lead=f["lead"],
                        mode=f["mode"],
                        region=r,
                        model=model,
                        **{
                            k: s[k]
                            for k in [
                                "evening",
                                "tightest",
                                "solar",
                                "shape",
                                "flat",
                                "lgc",
                            ]
                        },
                        crps=np.mean(dist["crps"]),
                        coverage80=np.mean(dist["coverage80"]),
                        bias=s["events"]["count_bias"],
                    )
                )
    data = pd.DataFrame(rows).sort_values(["quarter","lead","mode","model","region"])
    scores = E / "rolling_scores.csv"
    if LOCK.exists():
        saved=pd.read_csv(scores).sort_values(["quarter","lead","mode","model","region"])
        pd.testing.assert_frame_equal(saved.reset_index(drop=True),data.reset_index(drop=True))
    else:
        data.to_csv(scores, index=False)
    routes = {}
    decisions = []
    for (lead, r), g in data[data["mode"] == "B"].groupby(["lead", "region"]):
        candidates = {m: x.sort_values("quarter") for m, x in g.groupby("model")}
        best = "B1"
        for name in ("B2", "C1"):
            a, b = candidates[name], candidates[best]
            if len(a) != 3 or len(b) != 3 or a.quarter.tolist() != b.quarter.tolist():
                raise ValueError("outer quarters incomplete")

            def loss(s):
                return (s.evening + s.tightest).to_numpy() / 2

            test = paired_quarter_bootstrap(loss(a), loss(b), a.quarter)
            ok = bool(
                test["upper"] < 0
                and loss(a).mean() < 0.99 * loss(b).mean()
                and a.solar.mean() <= b.solar.mean() * 1.02
                and a.crps.mean() <= b.crps.mean() * 1.02
            )
            decisions.append(
                dict(
                    region=r,
                    lead=int(lead),
                    baseline=best,
                    candidate=name,
                    accepted=ok,
                    bootstrap=test,
                )
            )
            if ok:
                best = name
        routes.setdefault(str(lead), {})[r] = best
    aggregate = (
        data.groupby(["mode", "lead", "model"])[
            [
                "evening",
                "tightest",
                "solar",
                "lgc",
                "shape",
                "flat",
                "crps",
                "coverage80",
                "bias",
            ]
        ]
        .mean()
        .reset_index()
    )
    return routes, decisions, json.loads(aggregate.to_json(orient="records"))


def library():
    shape = pd.read_parquet(D / "diurnal_library.parquet")
    lib = DiurnalLibrary()
    lib.cutoff = END
    import ast

    lib.thresholds = {
        ast.literal_eval(k): np.array(v)
        for k, v in json.loads(P2.read_text())["thresholds"].items()
    }
    for (time, level), x in shape.groupby(["resolution", "level"]):
        keys = ["model_entity"] if level < 3 else ["region_id", "fuel"]
        keys += [
            ["season", "net_load_tercile", "local_clock_or_sunset_bin"],
            ["season"],
            [],
        ][level % 3] + ["slot"]
        for c in set(keys) & {
            "season",
            "net_load_tercile",
            "local_clock_or_sunset_bin",
            "slot",
        }:
            x[c] = x[c].astype(int)
        lib.tables.setdefault(time, []).append((keys, x.set_index(keys)[W]))
    return lib


def fit_bundle(routes, cap):
    DiskGuard().reserve(400_000_000)
    ROOT.mkdir(exist_ok=True)
    b = eligible(pd.read_parquet(D / "blocks.parquet"), END)
    fitted = models(b, END, 90, cap)
    del fitted["P0"]
    # Preserve only the donor lookup, matching columns and fitted references.
    m = fitted["B2"]
    m.history = m.history[
        [
            "calendar_date",
            "day_type",
            "region_id",
            "block_id",
            "model_entity",
            *m.features,
        ]
    ]
    from bidstack.validation.campaign import fit_c1

    fitted["C1_short"] = fit_c1(b, END, 1, cap)
    path = ROOT / "bundle.tmp"
    joblib.dump(
        dict(models=fitted, routes=routes, library=library(), origin=END),
        path,
        compress=3,
    )
    digest = sha256_file(path)
    path.replace(ROOT / (digest + ".joblib"))
    return digest


def load_bundle(digest=None):
    freeze = json.loads(LOCK.read_text())
    key = digest or freeze["sha256"]
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise ValueError("invalid bundle ID")
    path = ROOT / (key + ".joblib")
    if sha256_file(path) != key:
        raise ValueError("bundle checksum mismatch")
    return joblib.load(path), key


def confirmation(bundle, digest):
    # Generate predictions before opening the outcomes. Prior Stage A labels stop on June 30.
    t = eligible(pd.read_parquet(D / "blocks.parquet"), END)
    days = pd.date_range("2026-07-01", "2026-09-30")
    x = scenario(t, days)
    regions = ["NSW1", "QLD1"]
    routes = bundle["routes"]["1"]
    pred = {}
    for name in set(routes[r] for r in regions):
        m = bundle["models"]["C1_short" if name == "C1" else name]
        q = m.predict(x, dict(origin=END, seed=42)).df
        pred[name] = (
            q[q.block_id == BLOCKS[3]]
            .groupby(["region_id", "calendar_date", "path_id"])[PRICES]
            .sum()
            .groupby(level=[0, 1])
            .median()
        )
    y = read_panel("entity_hourly", holdout=True)
    y = y[y.block_id == BLOCKS[3]]
    target = (
        y.groupby(["region_id", "calendar_date", "hour_start"], observed=True)[PRICES]
        .sum()
        .groupby(level=[0, 1], observed=True)
        .mean()
    )
    result = {}
    for r in regions:
        a = target.loc[r].reindex(days)
        e = (pred[routes[r]].loc[r].reindex(days) - a).abs()
        if not np.isfinite(e).all().all():
            raise ValueError("missing confirmation target")
        result[r] = dict(
            days=len(days),
            route=routes[r],
            mae=e.mean().to_dict(),
            mean_mw=e.to_numpy().mean(),
        )
    return dict(
        scope="NSW1+QLD1 only, 2026Q3 quarter-boundary archive proxy, short-lead routes, daily evening block. No 90-day claim.",
        regions=result,
        sha256=digest,
        inputs={
            p.name: sha256_file(p)
            for p in (D / "phase0_sandbox_audit").glob("entity_hourly_*.parquet")
        },
    )


def promote(folds, split):
    routes, decisions, aggregate = choose(folds)
    evidence = {p.name: sha256_file(p) for p in sorted((E / "folds").glob("FY*.json"))}
    if len(evidence) != 16:
        raise ValueError("incomplete fold set")
    deps = {
        p.name: sha256_file(p)
        for p in [
            D / "blocks.parquet",
            D / "diurnal_library.parquet",
            E / "rolling_scores.csv",
        ]
    }
    if LOCK.exists():
        frozen = json.loads(LOCK.read_text())
        if (
            frozen["routes"] != routes
            or frozen["folds"] != evidence
            or frozen["inputs"] != deps
        ):
            raise RuntimeError(
                "Confirmation is locked to the original Stage A experiment"
            )
        digest = frozen["sha256"]
    else:
        digest = fit_bundle(routes, split["90"]["complexity_cap"])
        frozen = dict(sha256=digest, routes=routes, inputs=deps, folds=evidence)
        write_json_manifest(LOCK, frozen)
    if not CONFIRM.exists():
        bundle, _ = load_bundle()
        write_json_manifest(CONFIRM, confirmation(bundle, digest))
    check = json.loads(CONFIRM.read_text())
    if check["sha256"] != digest:
        raise ValueError("frozen bundle mismatch")
    summary = dict(
        **frozen,
        variance=split,
        aggregate=aggregate,
        selection=decisions,
        confirmation=check,
        leakage=dict(
            chronology=all(
                f["train_last"] < f["origin"]
                and (f["mode"] == "A" or f["latest_driver"] < f["origin"])
                for f in folds
            ),
            strict_receipts=all(f["audit"]["passed"] for f in folds),
            errors=sorted(set(e for f in folds for e in f["audit"]["errors"])),
        ),
        protocol=[
            "Three equal-weight outer quarters, FY26Q1 excluded diagnostic. Mode A conditional point paths, Mode B five seasonal donor days per delivery day, drawn jointly over the fleet. Archive proxy only.",
            "No future spot. Mode B fuel, LGC and hydro are latest eligible observations. Constant 0.65 AUD/USD. No corporate, MT PASA or MLF predictor vintages. RRN labels use dated loss factors. Interpolated VRE shares censored past the last completed quarter.",
            "B1 split on regional evening block squared errors at 0/100/300. Route selection on Mode B equal mean of hourly evening and tightest HH MAE. Require 1% improvement, negative upper paired 95% quarter bootstrap, solar and CRPS degradation <=2%. B2 shared tiered, other cells diagnostic. P0 comparator only.",
            "Scorecard arrays in fold files follow the labelled knot order. Peak station MAE on observed station-days. Rolling season-slot lift with constant block ceilings. Coupled margin uses pre-origin median directional envelopes, renewable availability and demand. Dispatch limits are conditional outputs. No intertemporal or FCAS correction in this screen.",
            "Repricing uses compact RRN knot proxies. Pooled duration, incomplete signed receipt history, no exact VRE band sigma, conditional point-path coverage and sparse outer quarters limit inference. No verified issue-time performance.",
        ],
    )
    write_json_manifest(P4, summary)
    return dict(
        routes=routes, sha256=digest, confirmation=check, leakage=summary["leakage"]
    )
