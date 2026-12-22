"""Research route selection, frozen bundle and one-way prospective confirmation."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import joblib
import numpy as np
import pandas as pd
from bidstack.pipeline import D, E, P2, P4, END, read_panel
from bidstack.contracts.manifest import write_json_manifest, sha256_file, DiskGuard
from bidstack.config import NEM_REGIONS, REPO_ROOT, CONFIG_DIR
from bidstack.validation.campaign import eligible, scenario, models, PRICES, BLOCKS
from bidstack.validation.scorecard import paired_quarter_bootstrap
from bidstack.layer2.contracts import Q_COLS as Q_COLS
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


# v25 is intentionally independent of LOCK, choose(), fit_bundle() and promote().
V25_ROOT = REPO_ROOT / "data" / "bidstack_v25_lean" / "models"
_V25_SCHEMA = "bidstack-v25-lean-v1"
_GUARDS = ("solar", "q_neg50", "q_neg15", "q_0", "lgc", "crps", "evening", "tightest", "boundary")
_EVENT_WINDOWS = ("15:00-16:00", "16:00-21:00")


def guard_v25_path(path):
    """Reject v1 destinations, redirects, hard links and traversal before writing."""
    p = Path(path).absolute()
    resolved = p.resolve()
    forbidden = (D, E, REPO_ROOT / "reports" / "bidstack_v1")
    if (
        any(resolved.is_relative_to(root.resolve()) for root in forbidden)
        or "bidstack_v1" in (part.casefold() for part in p.parts)
        or resolved != p
        or (p.is_file() and p.stat().st_nlink != 1)
    ):
        raise PermissionError(f"frozen v1 or unsafe v25 destination: {p}")
    return resolved


def _v25_sources():
    base = Path(__file__).parent
    files = [
        Path(__file__),
        CONFIG_DIR / "coal_priors.csv",
        CONFIG_DIR / "corporate_ledger.csv",
        CONFIG_DIR / "station_roster.csv",
        base / "config.py",
        base / "layer3/trained.py",
        base / "layer3/engine.py",
        base / "validation/v25_lean_campaign.py",
        base / "contracts/roster.py",
        base / "ingest/transform.py",
        *sorted((base / "layer2").glob("*.py")),
    ]
    return {p.relative_to(REPO_ROOT).as_posix(): sha256_file(p) for p in files}


def save_v25_bundle(
    model, routes="B1_v25", *, root=V25_ROOT, calibrators=None, predictor_options=None
):
    """Atomically save a checksum-addressed, research-only v25 model."""
    from bidstack.layer2.v25_lean import ROUTES, V25Model, V25Predictor
    from bidstack.layer2.error_blocks import STAGE_A_END

    root = guard_v25_path(root)
    if not isinstance(model, V25Model) or model.last >= model.origin or model.last >= STAGE_A_END:
        raise ValueError("eligible v25 Stage A fit required")
    options = dict(predictor_options or {})
    engine = V25Predictor(model, routes, digest="validation", **options)
    selected = set(engine.routes.values())
    if not selected.issubset(ROUTES) or ("C1_residual" in selected and model.residual is None):
        raise ValueError("unknown or unfitted route")
    if options.get("intensity", 0) and selected.difference(model.error_libraries):
        raise ValueError("missing selected error library")
    for key, cal in (calibrators or {}).items():
        if (
            key not in selected
            or cal.origin != model.origin
            or cal.model != key
            or cal.lead_days != model.lead_days
        ):
            raise ValueError("calibrator belongs to another fit")
        if cal.design is not None and (
            cal.design["source_sha256"] != model.audit.get("source_sha256")
            or any(
                cal.design[k] is not None and cal.design[k] != engine.options[k]
                for k in ("intensity", "repricing", "b3_blend")
            )
        ):
            raise ValueError("calibrator belongs to a different ensemble")
    bundle = dict(
        schema=_V25_SCHEMA,
        basis="v2_corrected",
        research_only=True,
        model=model,
        routes=engine.routes,
        options=options,
        calibrators=calibrators or {},
        dependencies=_v25_sources(),
    )
    DiskGuard(root=root.parent if root == V25_ROOT else root).reserve(200_000_000)
    root.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=root, suffix=".tmp", delete=False) as tmp:
        staging = guard_v25_path(tmp.name)
    try:
        joblib.dump(bundle, staging, compress=3)
        digest = sha256_file(staging)
        target = guard_v25_path(root / f"{digest}.joblib")
        if target.exists():
            if sha256_file(target) != digest:
                raise ValueError("refusing to replace a corrupt v25 artifact")
        else:
            staging.replace(target)
        return digest
    finally:
        staging.unlink(missing_ok=True)


def load_v25_bundle(digest, *, root=V25_ROOT):
    """Load a trusted local bundle as a ready-to-run Layer 3 predictor."""
    from bidstack.layer2.v25_lean import V25Predictor

    if (
        not isinstance(digest, str)
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("invalid v25 digest")
    path = guard_v25_path(Path(root) / f"{digest}.joblib")
    if sha256_file(path) != digest:
        raise ValueError("v25 checksum mismatch")
    bundle = joblib.load(path)
    if (
        bundle.get("schema") != _V25_SCHEMA
        or bundle.get("basis") != "v2_corrected"
        or not bundle.get("research_only")
        or bundle.get("dependencies") != _v25_sources()
    ):
        raise ValueError("wrong or stale v25 bundle dependencies")
    predictor = V25Predictor(bundle["model"], bundle["routes"], digest=digest, **bundle["options"])
    predictor.calibrators = bundle["calibrators"]
    return predictor


def fit_v25_bundle(
    data,
    routes="B1_v25",
    *,
    origin="2026-07-01",
    lead_days=90,
    root=V25_ROOT,
    seed=42,
    predictor_options=None,
):
    """Fit on eligible Stage A evidence only. No implicit calibration or residual."""
    from bidstack.validation.v25_lean_campaign import fit_fold

    selected = sorted(set(routes.values())) if isinstance(routes, dict) else [routes]
    model = fit_fold(
        data,
        origin,
        lead_days,
        seed=seed,
        error_routes=selected if (predictor_options or {}).get("intensity") else (),
        include_legacy_residual="C1_residual" in selected,
        repricing=(predictor_options or {}).get("repricing", "tiered"),
        b3_blend=(predictor_options or {}).get("b3_blend", 1.0),
    )
    return save_v25_bundle(model, routes, root=root, predictor_options=predictor_options)


def _v25_events(scores):
    result = {}
    for label in _EVENT_WINDOWS:
        events = [s["events"][label] for s in scores]
        counts = {
            key: int(sum(e[key] for e in events))
            for key in ["hits", "misses", "false_alarms", "observed", "days"]
        }
        h, n, f = counts["hits"], counts["observed"], counts["false_alarms"]
        if n != h + counts["misses"] or n + f > counts["days"] or min(counts.values()) < 0:
            raise ValueError("invalid event counts")
        result[label] = dict(
            **counts,
            recall=h / n if n else None,
            precision=h / (h + f) if h + f else None,
            brier=float(np.mean([e["brier"] for e in events])),
            expected=float(sum(e["expected"] for e in events)),
            qualified_support=n >= 20 and counts["days"] - n >= 20,
        )
    return result


def _v25_comparison(candidate, control, quarters):
    if any(a["n"] != b["n"] or a["days"] != b["days"] for a, b in zip(candidate, control)):
        raise ValueError("unmatched paired support")

    def reduction(scores):
        means = {
            k: float(np.mean([s["raw"][k] if k == "crps" else s[k] for s in scores]))
            for k in _GUARDS
        }
        loss = np.array([(s["evening"] + s["tightest"]) / 2 for s in scores])
        if (
            not np.isfinite(loss).all()
            or (loss < 0).any()
            or not all(np.isfinite(v) and v >= 0 for v in means.values())
        ):
            raise ValueError("invalid paired loss")
        return loss, means

    a, candidate_mean = reduction(candidate)
    b, control_mean = reduction(control)
    paired = paired_quarter_bootstrap(a, b, quarters, seed=0, draws=2000)
    checks = {k: candidate_mean[k] <= 1.02 * control_mean[k] for k in _GUARDS}
    checks.update(improvement=bool(a.mean() < 0.99 * b.mean()), upper=paired["upper"] < 0)
    ea, eb = _v25_events(candidate), _v25_events(control)
    event_checks = {}
    for name in _EVENT_WINDOWS:
        x, y = ea[name], eb[name]
        if x["observed"] != y["observed"] or x["days"] != y["days"]:
            raise ValueError("unmatched actual event labels")
        event_checks[name] = bool(
            x["qualified_support"]
            and x["false_alarms"] <= y["false_alarms"]
            and x["brier"] <= y["brier"]
            and x["recall"] >= y["recall"]
            and x["precision"] is not None
            and y["precision"] is not None
            and x["precision"] >= y["precision"]
        )
    return dict(
        point_eligible=all(checks.values()),
        guards=checks,
        bootstrap=paired,
        candidate_mean=candidate_mean,
        control_mean=control_mean,
        quarter_delta=dict(zip(quarters, (a - b).tolist())),
        relative_improvement=float(1 - a.mean() / b.mean()) if b.mean() else None,
        candidate_events=ea,
        control_events=eb,
        event_checks=event_checks,
    )


def promote_v25(folds, candidate, *, incumbent="B1_v25", baseline="B1_v25", output_path=None):
    """Report research eligibility against both frozen controls, without auto-promotion.

    Each fold must contain the matched candidates on the same plan. Use the
    unadjusted ensemble for CRPS, event and coverage gates throughout.
    """
    target = guard_v25_path(output_path) if output_path is not None else None
    groups = {}
    for f in folds:
        if f["diagnostic"] or f["mode"] != "B":
            continue
        if (
            f["basis"] != "v2_corrected"
            or f["margin_mode"] != "algebraic"
            or f["quarter"] not in ("FY26Q2", "FY26Q3", "FY26Q4")
        ):
            raise ValueError("unsupported target, screen or quarter")
        groups.setdefault(f["lead"], []).append(f)
    if not groups:
        raise ValueError("missing eligible comparison folds")
    decisions = []
    for lead, items in sorted(groups.items()):
        items = sorted(items, key=lambda f: f["quarter"])
        quarters = [f["quarter"] for f in items]
        if quarters != ["FY26Q2", "FY26Q3", "FY26Q4"]:
            raise ValueError("exactly three matched Stage A quarters required")
        for region in NEM_REGIONS:
            reference = incumbent if isinstance(incumbent, str) else incumbent[str(lead)][region]
            scores = [f["scores"][candidate][region] for f in items]
            comparisons = {}
            for name in dict.fromkeys([baseline, reference]):
                controls = [f["scores"][name][region] for f in items]
                comparisons[name] = _v25_comparison(scores, controls, quarters)
            coverage = float(np.mean([s["raw"]["coverage80"] for s in scores]))
            if not 0 <= coverage <= 1:
                raise ValueError("invalid raw coverage")
            calibrated = [s["calibrated"]["coverage80"] for s in scores if s.get("calibrated")]
            point = all(c["point_eligible"] for c in comparisons.values())
            events = all(all(c["event_checks"].values()) for c in comparisons.values())
            decisions.append(
                dict(
                    region=region,
                    lead=int(lead),
                    candidate=candidate,
                    incumbent=reference,
                    baseline=baseline,
                    comparisons=comparisons,
                    point_eligible=point,
                    event_eligible=events,
                    raw_coverage80=coverage,
                    calibrated_coverage80=(
                        float(np.mean(calibrated)) if len(calibrated) == len(scores) else None
                    ),
                    coverage_in_range=0.72 <= coverage <= 0.88,
                )
            )
    pooled = float(np.mean([d["raw_coverage80"] for d in decisions]))
    for decision in decisions:
        decision["accepted"] = (
            decision["point_eligible"]
            and decision["event_eligible"]
            and decision["coverage_in_range"]
            and 0.72 <= pooled <= 0.88
        )
    result = dict(
        decisions=decisions,
        raw_pooled_coverage80=pooled,
        research_only=True,
        promoted=False,
        strict_receipts=False,
    )
    if target is not None:
        guard_v25_path(target.with_suffix(target.suffix + ".tmp"))
        if target.exists():
            raise FileExistsError(target)
        write_json_manifest(target, result)
    return result
