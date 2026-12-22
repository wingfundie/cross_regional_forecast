"""Build the Wave 4 quarterly bid-stack report from the sealed Wave 1A and 3 tables.

Run python -B scripts/build_v25_lean_gains_report.py from the project checkout.
--check performs read-only reconciliation. --draft renders without publishing a manifest.
No bidstack or nemic imports, training, campaign runs, servers or online assets.
"""

from __future__ import annotations

import argparse
import base64
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import gzip
from hashlib import sha256
from html import escape
from io import BytesIO
import itertools
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "execution/bidstack_v25_lean"
OLD = ROOT / "execution/bidstack_v1"
OUT = ROOT / "reports/bidstack_v25_lean"
FIG = OUT / "figures"
QA = OUT / "qa"
MAN = OUT / "report_manifest.json"
ORIGINAL = QA / "wave3_report_manifest.json"
BASE = "NEM_BidStack_v25_Lean_Gains_Report"
MD, HTML, EX = OUT / (BASE + ".md"), OUT / (BASE + ".html"), OUT / "executive_gains_visual.html"
LINT = ROOT / ".agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py"
PLOT_NAMES = [
    "bdu_target_migration",
    "gains_waterfall_and_q3",
    "model_family_head_to_head",
    "tight_day_boundary_tradeoff",
    "calibration_coverage_ladder",
    "2027q1_scenario_shapley",
]
PNGS = [FIG / f"fig{i}_{name}.png" for i, name in enumerate(PLOT_NAMES, 1)]
# Pin the input inventory, including both read-only v1 comparators, before any output.
SEALED = "a1f24d25f6be4cbc107db8d1287e6c8f369c1cd6c31323f7e52656505e61856e"
WAVE3 = "af6d65bcb13abab2febcc43ca753c529cfa0e795c9eda4ff905e6e215b92a2e2"
SOURCES = {
    "audit": ("target_migration_audit.json", "Directional loss factors and paired target audit"),
    "migration": ("target_migration_by_region_quarter.csv", "Changes by region, quarter and price"),
    "campaign": ("v25_lean_campaign_summary.json", "Protocol, calendar and campaign record"),
    "verify": ("v25_lean_verification.json", "Verification, solver counters and storage"),
    "bundle": ("bundle_manifest.json", "Fit dates, routes and bundle digests"),
    "gates": ("promotion_decisions_v25.json", "Regional eligibility decisions"),
    "water": ("ablation_waterfall.csv", "Matched sequence of changes"),
    "fleet": ("fleet_scaling_ablation.csv", "Quarterly capacity comparisons"),
    "bridge": ("target_refit_bridge.csv", "Fixed predictions and target refits"),
    "roll": ("rolling_scores_v25.csv", "Regional rolling scores"),
    "steps": ("b1_steps_ablation.csv", "Seven B1 specifications by window"),
    "family": ("model_family_summary.csv", "Family scores and donor diversity"),
    "residual": ("c1_residual_ablation.csv", "Structural and residual pairs"),
    "events": ("event_precision_recall.csv", "Raw probability thresholds"),
    "interval": ("uncertainty_calibration_summary.csv", "Raw and marginal intervals"),
    "regional": ("uncertainty_by_region.csv", "Regional uncertainty scores"),
    "pilot": ("convergence_pilot.csv", "Path convergence pilot"),
    "q3": ("q3_2026_v25_eval.json", "Boundary seal and evaluation method"),
    "scores": ("q3_2026_v25_eval.csv", "Boundary scores by label basis"),
    "parts": ("q3_2026_capacity_share.csv", "Capacity and share by fuel and entry status"),
    "forward": ("forward_2027q1_v25_summary.json", "Scenario inputs and outcomes"),
    "daily": ("forward_2027q1_daily_trajectory.csv", "Daily paths and outage dates"),
    "region": ("forward_2027q1_regional.csv", "Regional scenario comparisons"),
    "shap": ("forward_2027q1_shapley.csv", "Exact Shapley contributions"),
    "subsets": ("forward_2027q1_subsets.csv", "All scenario subsets"),
    "levers": ("forward_2027q1_levers.csv", "Assumption effects and unsupported inputs"),
    "old": ("rolling_scores.csv", "Frozen v1 rolling results"),
    "phase": ("phase4_backtest_summary.json", "Frozen v1 backtest and boundary reference"),
}
PATHS = {k: (OLD if k in ("old", "phase") else E) / name for k, (name, _) in SOURCES.items()}
MODELS = ["B1_legacy", "B1_v25", "C1_structural", "C1_residual", "B2_hybrid", "B2_hybrid_B3"]
SHORT = ["B1 legacy", "B1 v25", "C1 structural", "C1 residual", "B2 hybrid", "B2 + B3"]
KEYS = ["evening", "tightest", "solar", "q_neg50", "q_neg15", "q_0", "lgc", "crps"]
METRICS = ["Evening", "Tightest HH", "Solar", "−$50", "−$15", "$0", "LGC peg", "CRPS"]
LEG, COR = "v1_legacy", "v2_corrected"
B0, B1 = MODELS[:2]
LEVELS = ["blocks", "entity_evening_hh"]
LEVEL_NAMES = ["Blocks", "Evening HH"]
MODES = [("A", 90), ("A", 1), ("B", 90), ("B", 1)]
STAGES = [
    "published",
    "legacy_refit",
    "labels_only",
    "corrected_refit",
    "dated_daily",
    "coherent_dated",
    "b1_step_7",
]
STAGE_NAMES = [
    "Frozen v1",
    "Same-code refit",
    "Labels only",
    "Corrected refit",
    "Dated fleet",
    "Coherent paths",
    "B1 v25",
]
STEP_NAMES = ["Legacy", "Cumulative median", "Seasonal mean", "Trailing 90 days", "Hurdle", "Joint", "B1 v25"]
PILLARS = {
    "outages_fleet": "Outage / fleet",
    "weather_demand": "Weather / demand",
    "fuel_lgc": "Fuel / LGC",
    "nos_limits": "NOS limits",
    "hydro_portfolio_priors": "Hydro / portfolio",
}
YES = "#007c70"
INK = "#122f48"
BLUE = "#356aa0"
AMBER = "#ac5b22"
RED = "#b4473c"
GRAY = "#52697b"
LIGHT = "#deE7ec"
PURPLE = "#7761a4"
CHECKS = {}


def require(ok, label):
    if not ok:
        raise ValueError(f"Reconciliation failed: {label}")


def rel(path):
    return path.relative_to(ROOT).as_posix()


def hashfile(p):
    return sha256(p.read_bytes()).hexdigest()


def info(p):
    return {"bytes": p.stat().st_size, "sha256": hashfile(p)}


def snapshot(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def safe_json(x):
    return json.dumps(
        x, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=lambda y: y.item()
    ).replace("<", r"\u003c")


def read_json(p):
    return json.loads(p.read_text("utf-8"))


def write(path, data):
    require(path in (MAN, HTML, EX, MD, *PNGS) or path.parent == QA, "output path")
    require(path.resolve().is_relative_to(OUT.resolve()) and not path.is_symlink(), "output boundary")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def frame(df, **conditions):
    mask = np.ones(len(df), dtype=bool)
    for k, v in conditions.items():
        mask &= df[k].isna().values if v is None else (df[k].values == v)
    return df.loc[mask]


def one(df, **conditions):
    a = frame(df, **conditions)
    require(len(a) == 1, f"expected one record for {conditions}, saw {len(a)}")
    return a.iloc[0]


def compare(actual, expected, label, tol=1e-9):
    """Zero relative tolerance. Only re-aggregations can incur floating-point error."""
    a = np.asarray(actual, dtype=float)
    b = np.asarray(expected, dtype=float)
    require(a.shape == b.shape, f"{label} dimensions {a.shape} / {b.shape}")
    if not np.allclose(a, b, atol=tol, rtol=0, equal_nan=True):
        raise ValueError(f"{label}: {np.nanmax(np.abs(a-b))} exceeds {tol} or missing-value mismatch")
    stats = CHECKS.setdefault(label, dict(values=0, max_abs_error=0, absolute_tolerance=tol))
    mask = np.isfinite(a) & np.isfinite(b)
    stats["values"] += int(mask.sum())
    stats["max_abs_error"] = max(stats["max_abs_error"], float(np.max(np.abs(a[mask] - b[mask]), initial=0)))


def cross_table(df, rows, keys, label):
    """Compare numerical and categorical columns on aligned keys, including missing values."""
    ref = pd.DataFrame(rows)
    require(set(ref) <= set(df), label + " fields " + str(set(ref) - set(df)))
    a = df.set_index(keys).sort_index()
    b = ref.set_index(keys).sort_index()
    require(a.index.is_unique and a.index.equals(b.index), label + " keys")
    for k in b.columns:
        if pd.api.types.is_numeric_dtype(b[k]):
            compare(a[k], b[k], label)
        else:
            require(a[k].fillna("").tolist() == b[k].fillna("").tolist(), label + " " + k)


def label(mode, lead):
    return f"{mode} · T−{lead}"


def fmt(x, n=2, sign=False):
    if pd.isna(x):
        return "n/a"
    value = Decimal(str(x)).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP)
    value = abs(value) if value == 0 else value
    return format(value, ("+" if sign else "") + f",.{n}f").replace("-", "−")


def pct(x, n=2):
    return fmt(Decimal(str(x)) * 100, n) + "%" if not pd.isna(x) else "n/a"


def sci(x, n=5):
    return f"{x:.{n}e}"


def gain(first, last):
    return (first - last) / first


def span(d):
    return date.fromisoformat(d[:10]).strftime("%d %b %Y").lstrip("0")


def load():
    inputs = {rel(path): info(path) for path in PATHS.values()}
    require(snapshot({k: v["sha256"] for k, v in inputs.items()}) == SEALED, "sealed evidence digest")
    backup = ORIGINAL if ORIGINAL.is_file() else MAN
    require(hashfile(backup) == WAVE3, "original Wave 3 manifest")
    original = read_json(backup)
    if MAN.exists() and hashfile(MAN) != WAVE3:
        require(
            read_json(MAN).get("wave4", {}).get("original_manifest_sha256") == WAVE3,
            "unrecognised manifest, refusing to replace it",
        )
    for k, value in original["outputs"].items():
        require(hashfile(ROOT / k) == value, k)
    d = SimpleNamespace(inputs=inputs, original=original, original_bytes=backup.read_bytes())
    for key, path in PATHS.items():
        setattr(
            d,
            key,
            read_json(path)
            if path.suffix == ".json"
            else pd.read_csv(path, low_memory=False, float_precision="round_trip"),
        )
    d.regions = d.campaign["regions"]
    d.protocol = d.campaign["protocol"]
    d.leads = d.campaign["leads"]
    d.windows = d.protocol["windows"]
    d.quarters = d.campaign["quarters"]
    folds = [x for x in d.campaign["outer_folds"] if not x["diagnostic"]]
    rolling_start = min(date.fromisoformat(x["test_start"][:10]) for x in folds)
    rolling_end = max(date.fromisoformat(x["test_end"][:10]) for x in folds) - timedelta(days=1)
    d.rolling_span = f"{rolling_start:%B %Y} to {rolling_end:%B %Y}"
    d.period = "full_" + str(d.audit["stage_a"]["month_count"]) + "_months"
    d.years = [d.period] + [k for k in d.audit["blocks"]["migration"] if k != d.period]
    d.quarter_cells = len(d.regions) * len(d.quarters)
    d.primary = d.roll[d.roll.primary & d.roll.basis.eq(COR)]
    d.fam = d.family[d.family.basis == COR].set_index(["mode", "lead", "model"]).sort_index()
    d.w = d.water.set_index(["mode", "lead", "step"])
    d.step = d.steps[["step", "model"]].drop_duplicates().sort_values("step").model.tolist()
    d.splits = {
        lead_days: [
            d.campaign["chronological_splits"][f"{q}_{lead_days}"]["initial_training_days"]
            for q in d.quarters
        ]
        for lead_days in d.leads
    }
    d.required = int(d.protocol["split"].split()[0])
    d.pairs = [
        (m, lead_days, model)
        for m, lead_days in MODES
        for model in MODELS
        if lead_days == 1 or model != "C1_residual"
    ]
    d.outage = d.forward["assumptions"]["stress"]["outages"]["windows"][0]
    d.start = date.fromisoformat(d.outage["start_nem"])
    d.recovery = date.fromisoformat(d.outage["end_exclusive_nem"])
    d.end = d.recovery - timedelta(days=1)
    d.days_off = (d.recovery - d.start).days
    d.stress = d.forward["assumptions"]["stress"]["fuel"]
    d.flips = d.audit["tight_days"]["protocols"]["legacy_t_minus_1"]["flips"]
    d.flip = d.flips[0]
    d.scores_key = d.scores.set_index(["basis", "region"])
    d.qregions = d.scores.region.unique().tolist()
    d.split = (
        frame(d.parts, status="ALL", fuel="ALL").groupby(["basis", "region", "model"]).mean(numeric_only=True)
    )
    d.reg = d.region.set_index(["scenario", "region"])
    d.delta = (
        d.reg.loc["stress", :][["mean_mw", "tight_days"]]
        - d.reg.loc["reference", :][["mean_mw", "tight_days"]]
    )
    d.sh = frame(d.shap, price=300).set_index(["metric", "region", "pillar"])
    d.mig = d.migration.set_index(["period", "knot", "level", "region"]).sort_index()
    d.sc = pd.DataFrame(d.campaign["fleet_scaling"]).set_index(["basis", "law", "lead"])
    d.pil = frame(d.pilot, basis=COR).sort_values(["law", "paths"])
    d.pil = d.pil[d.pil.law != "enumerated"]
    d.lambdas = d.protocol["oof"]["intensities"]
    d.regunc = frame(
        d.regional, basis=COR, model=B1, law="coherent", paths=d.gates["paths"], fleet="dated"
    ).set_index(["lead", "intensity", "region"])
    d.cal = {weight: d.w.loc["B", 1, f"B1_v25_marginal_{weight:.1f}"] for weight in d.lambdas}
    d.capacity = re.findall(r"(\w+) (\d+)/(\d+)", d.forward["checks"]["unknown_activity"])
    return d


def check_targets(d):
    a = d.audit
    reg, stage = a["registration"], a["stage_a"]
    monthly = list(reg["by_month"].values())
    require(len(monthly) == stage["month_count"] == len(stage["months"]), "calendar months")
    require(
        sum(s["registration_slices"] for s in monthly) == reg["bdu_registration_slices"]
        and sum(s["unequal_slices"] for s in monthly) == reg["affected_slices"]
        and len(set().union(*(s["affected_duids"] for s in monthly))) == reg["affected_duids"]
        and sum(reg["june_registered_mw_by_duid"].values())
        == reg["june_registered_mw"]
        == sum(reg["june_registered_mw_by_region"].values()),
        "BDU exposures",
    )
    actual = a["native_bdu"]["actual_changed_gen_duid_ids"]
    require(
        len(set(actual)) == a["native_bdu"]["actual_changed_gen_duids"]
        and set(actual) <= set(reg["affected_duid_ids"]),
        "GEN changes",
    )
    require(
        stage["missing_intervals"]
        == len(set(stage["missing_interval_starts_nem"]))
        == sum(x["gap_count"] for x in stage["by_month"].values())
        and stage["spillover_rows"] == 0
        and stage["source_native_intervals"] - stage["excluded_end_slots"] == stage["target_native_intervals"]
        and stage["all_legacy_tables_replayed_exactly"],
        "gaps, edge and legacy replay",
    )
    ex = reg["qpsfb2_example"]
    for k, factor in ((LEG, "tlf"), (COR, "secondary_tlf")):
        compare(
            ex["illustrative_submitted_gen_aud_per_mwh"] / (ex["dlf"] * ex[factor]),
            ex[k + "_rrn"],
            "Loss factor example",
            1e-12,
        )
    for level, key in zip(LEVELS, ["blocks", "evening_hh"]):
        x = a[level]
        require(
            x["rows"] == d.campaign["paired_grid"][key]["rows"] == x["non_bdu_rows"] + x["battery_rows"]
            and not any(
                x[k] for k in ("duplicate_keys", "corrected_only", "legacy_only", "non_bdu_max_abs_mw")
            )
            and all(f["max_abs_mw"] == 0 for f in x["non_bdu_by_fuel"].values()),
            "paired non-BDU cells",
        )
    cols = [
        "signed_sum_mw",
        "absolute_sum_mw",
        "signed_mean_mw",
        "absolute_mean_mw",
        "max_abs_mw",
        "changed_cells",
    ]
    rows = []
    for r in d.migration.itertuples():
        z = a[r.level]["migration"][r.period][r.region]
        rows.append([z["matched_battery_cells"]] + [z["knots"][str(r.knot)][k] for k in cols])
    require(d.mig.index.is_unique, "migration keys")
    compare(d.migration[["matched_battery_cells"] + cols], rows, "All target audit rows", 1e-10)
    sums = ["signed_sum_mw", "absolute_sum_mw", "changed_cells", "matched_battery_cells"]
    for keys, g in d.migration.groupby(["level", "period", "knot"]):
        require(set(g.region) == set(d.regions + ["ALL"]), str(keys))
        compare(g[g.region != "ALL"][sums].sum(), g[g.region == "ALL"][sums].iloc[0], "Regional sums")
    for _, g in d.migration.groupby(["level", "region", "knot"]):
        compare(
            g[g.period.str.fullmatch(r"FY\d+Q\d")][sums].sum(),
            g[g.period == d.period][sums].iloc[0],
            "Quarterly sums",
        )
    changes = a["tight_days"]["protocols"]["legacy_t_minus_1"]["FY26Q2-Q4"]
    require(
        changes["flipped"] == len(d.flips) == changes[COR] - changes[LEG]
        and d.flip[COR + "_min_mw"] < 0 <= d.flip[LEG + "_min_mw"],
        "legacy T-1 flip",
    )
    require(
        len(d.capacity) == 3
        and int(d.capacity[0][1])
        == d.forward["checks"]["cold_start_excluded_registered_mw"]["QLD1__KIDSPHES"]
        and int(d.capacity[-1][1]) == a["fleet"]["capbes1_registered_mw"]
        and d.forward["checks"]["capbes1_registration_count"] == 1,
        "registration and support",
    )


def check_rolling(d):
    c, p = d.campaign, d.protocol
    require(
        d.w.index.is_unique
        and d.fam.index.is_unique
        and len(d.roll) == c["counts"]["all_scored_rows"]
        and len(d.roll[d.roll.primary]) == c["counts"]["regional_primary_rows"]
        and len(d.steps) == c["counts"]["b1_window_rows"],
        "score populations",
    )
    # The historical comparator differs in both code and tight-day protocol.
    old = d.old.groupby(["mode", "lead", "model"]).mean(numeric_only=True).sort_index()
    frozen = pd.DataFrame(d.phase["aggregate"]).set_index(["mode", "lead", "model"]).sort_index()
    require(old.index.equals(frozen.index), "published reduction keys")
    compare(old[frozen.columns], frozen, "v1 rounded archive means", 5.1e-11)
    for m, lead_days in MODES:
        r = d.w.loc[m, lead_days, "published"]
        cols = ["evening", "tightest", "solar", "lgc", "crps", "coverage80"]
        compare(r[cols], old.loc[m, lead_days, "B1"][cols], "Frozen v1 scores")
        require(r.cells == d.quarter_cells, "published population")
    keys = ["mode", "lead", "model"]
    cols = KEYS + ["loss_mw", "boundary", "b4_mse", "width80", "coverage80", "hourly_mae"]
    grouped = d.primary.groupby(keys)
    require(
        grouped.size().eq(d.quarter_cells).all() and grouped.size().index.equals(d.fam.sort_index().index),
        "primary 15-cell support",
    )
    compare(grouped[cols].mean().sort_index(), d.fam[cols].sort_index(), "Recomputed family means", 1e-8)
    compare((d.primary.evening + d.primary.tightest) / 2, d.primary.loss_mw, "Primary loss", 1e-11)
    compare(d.primary[["q_neg50", "q_neg15", "q_0"]].mean(axis=1), d.primary.solar, "Solar knots")
    cross_table(frame(d.family, basis=COR), c["corrected_primary"], keys, "Campaign family summary")
    require(
        set(d.primary.quarter) == set(c["quarters"])
        and set(d.primary.region) == set(c["regions"])
        and not d.primary.duplicated(keys + ["region", "quarter"]).any(),
        "identical delivery cells",
    )
    for m, lead_days, model in d.pairs:
        s = d.fam.loc[m, lead_days, model]
        step = "b1_step_1" if model == B0 else "b1_step_7" if model == B1 else model
        compare(s[cols], d.w.loc[m, lead_days, step][cols], "Family and waterfall")
    # Fixed predictions, switched labels and paired refit.
    b = d.bridge
    for col in [
        "loss_mw",
        "evening",
        "tightest",
        "solar",
        "lgc",
        "crps",
        "coverage80",
        "b4_mse",
        "full_count_bias",
    ]:
        for first, last, delta in [
            ("legacy", "labels_only", "labels"),
            ("labels_only", "corrected", "refit"),
            ("legacy", "corrected", "total"),
        ]:
            compare(
                b[last + "_" + col] - b[first + "_" + col],
                b["delta_" + delta + "_" + col],
                "All target and refit bridges",
                1e-8,
            )
    fields = ["evening", "tightest", "loss_mw", "crps", "coverage80", "b4_mse"]
    for m, lead_days in MODES:
        filt = dict(
            mode=m,
            lead=lead_days,
            model=B0,
            law="daily" if m == "B" else "conditional",
            fleet="stale" if m == "B" else "realised",
            paths=p["laws"]["daily" if m == "B" else "conditional"],
        )
        a = frame(b, **filt)
        require(len(a) == d.quarter_cells, "paired refit population")
        for kind, step in zip(["legacy", "labels_only", "corrected"], STAGES[1:4]):
            compare(
                a[[kind + "_" + k for k in fields]].mean(),
                d.w.loc[m, lead_days, step][fields],
                "Target-only and refit stages",
                1e-8,
            )
        for idx, route in enumerate(d.step, 1):
            x = frame(d.steps, basis=COR, mode=m, lead=lead_days, model=route)
            require(
                len(x) == d.quarter_cells * len(d.windows) and set(x.window) == set(d.windows),
                "seven-step support",
            )
            compare(
                x[fields].mean(),
                d.w.loc[m, lead_days, f"b1_step_{idx}"][fields],
                "B1 window records and waterfall",
                1e-8,
            )
        r = frame(d.residual, mode=m, lead=lead_days, basis=COR)
        compare(
            r.structural_mw.mean(), d.fam.loc[m, lead_days, "C1_structural"].loss_mw, "Structural controls"
        )
        if lead_days == 1:
            compare(
                r.with_residual_mw.mean(), d.fam.loc[m, lead_days, "C1_residual"].loss_mw, "Residual score"
            )
            compare(r.with_residual_mw - r.structural_mw, r.delta_mw, "Residual pairs")
        else:
            require(r.status.eq("abstain").all() and r.with_residual_mw.isna().all(), "no T-90 residual")
    for (basis, law, lead), row in d.sc.iterrows():
        g = frame(d.fleet, basis=basis, law=law, lead=lead)
        require(
            len(g) == len(d.quarters)
            and g.n.sum() == row.n
            and row.each_quarter_improved
            and (g.stale_mse > g.dated_mse).all(),
            "all fleet comparisons",
        )
        compare(g.stale_mse - g.dated_mse, g.mse_reduction, "Quarterly fleet MSE changes", 1e-8)
        compare(
            [g.stale_mse.mean(), g.dated_mse.mean()],
            [row.stale_mse, row.dated_mse],
            "Fleet MSE summaries",
            1e-8,
        )
        compare(gain(g.stale_mse.mean(), g.dated_mse.mean()), row.reduction_fraction, "Fleet gains", 1e-13)
        if basis == COR:
            stages = (
                ["corrected_refit", "dated_daily"] if law == "daily" else ["coherent_stale", "coherent_dated"]
            )
            compare(
                [d.w.loc["B", lead, s].b4_mse for s in stages],
                [row.stale_mse, row.dated_mse],
                "Fleet and waterfall",
                1e-8,
            )
    for lead in d.leads:
        x = frame(d.primary, model="B2_hybrid", mode="B", lead=lead)
        compare(x.unique_donors.mean(), d.fam.loc["B", lead, "B2_hybrid"].unique_donors, "B2 donor counts")
        require(x.fallback_count.eq(0).all(), "B2 donor fallback")
    require(
        c["gate_decisions"] == d.gates["decisions"]
        and len(c["gate_decisions"]) == len(d.leads) * len(d.regions)
        and all(
            r["fallback"] and r["route"] == B1 and not r["accepted"] and not r["promoted"]
            for r in c["gate_decisions"]
        ),
        "fallback and gates",
    )
    for decision in c["gate_decisions"]:
        passed = []
        for name in d.gates["rules"]["competitors"]:
            x = next(
                z
                for z in d.gates["all_candidates"][name]["decisions"]
                if z["region"] == decision["region"] and z["lead"] == decision["lead"]
            )
            require(not x["accepted"] and not x["promoted"], "no eligible route")
            if x["point_eligible"]:
                passed.append(name)
                require(not x["event_eligible"] and not x["coverage_in_range"], "point-only passes")
        require(passed == decision["point_winners"], "point-only eligibility")
    require(
        not d.primary.lp_dispatch_enabled.any() and d.primary.margin_mode.eq("algebraic").all(),
        "algebraic primary protocol",
    )


def check_selection(d):
    """Replay point, event and coverage decisions for each eligible challenger and both B1 controls."""

    def in_range(value):
        return 0.72 <= value <= 0.88

    grouped = {
        key: rows.set_index("quarter").loc[d.quarters]
        for key, rows in frame(d.primary, mode="B").groupby(["lead", "region", "model"])
    }
    for name in d.gates["rules"]["competitors"]:
        group = d.gates["all_candidates"][name]
        members = group["decisions"]
        pooled = np.mean([z["raw_coverage80"] for z in members])
        compare(pooled, group["raw_pooled_coverage80"], "Pooled qualification coverage")
        for row in members:
            key = row["lead"], row["region"]
            actual = grouped[(*key, name)]
            lead_coverage = np.mean([z["raw_coverage80"] for z in members if z["lead"] == key[0]])
            compare(
                [actual.coverage80.mean(), lead_coverage, actual.loss_mw.mean()],
                [row["raw_coverage80"], row["lead_coverage80"], row["mean_loss_mw"]],
                "Regional qualification scores",
            )
            require(
                in_range(lead_coverage) == row["lead_coverage_in_range"]
                and in_range(actual.coverage80.mean()) == row["coverage_in_range"],
                "coverage flag",
            )
            require(set(row["comparisons"]) == {B0, B1}, "both controls")
            points, events = [], []
            for control, item in row["comparisons"].items():
                base = grouped[(*key, control)]
                metrics = list(item["candidate_mean"])
                for role, source in (("candidate", actual), ("control", base)):
                    compare(
                        source[metrics].mean(),
                        [item[role + "_mean"][k] for k in metrics],
                        "Challenger and control errors",
                    )
                compare(
                    actual.loss_mw - base.loss_mw,
                    [item["quarter_delta"][q] for q in d.quarters],
                    "Matched challenger minus control",
                )
                guards = {k: item["candidate_mean"][k] <= 1.02 * item["control_mean"][k] for k in metrics}
                guards.update(
                    improvement=bool(actual.loss_mw.mean() < 0.99 * base.loss_mw.mean()),
                    upper=item["bootstrap"]["upper"] < 0,
                )
                require(
                    item["guards"] == guards and all(guards.values()) == item["point_eligible"],
                    "point thresholds",
                )
                points.append(all(guards.values()))
                require(set(item["event_checks"]) == set(d.windows[:2]), "selection event windows")
                for window in d.windows[:2]:
                    a, b = (item[side + "_events"][window] for side in ("candidate", "control"))
                    passed = (
                        a["qualified_support"]
                        and a["false_alarms"] <= b["false_alarms"]
                        and a["brier"] <= b["brier"]
                        and a["recall"] >= b["recall"]
                        and a["precision"] is not None
                        and b["precision"] is not None
                        and a["precision"] >= b["precision"]
                    )
                    require(passed == item["event_checks"][window], "event check")
                    events.append(passed)
            eligible = all(points) and all(events) and in_range(actual.coverage80.mean()) and in_range(pooled)
            require(
                all(points) == row["point_eligible"]
                and all(events) == row["event_eligible"]
                and eligible == row["accepted"]
                and (eligible and in_range(lead_coverage)) == row["research_eligible"],
                "route rule replay",
            )


def check_risk(d):
    d.event = {}
    d.hist = {}
    for m, lead_days in MODES:
        before = d.audit["tight_days"]["protocols"][f"legacy_t_minus_{lead_days}"]["FY26Q2-Q4"]
        bias = frame(d.old, mode=m, lead=lead_days, model="B1").bias.sum()
        compare(
            bias, d.w.loc[m, lead_days, "published"].full_count_bias, "Frozen expected-minus-observed counts"
        )
        d.hist[m, lead_days] = (before[LEG], before[LEG] + bias)
    for m, lead_days, model in d.pairs:
        primary = frame(d.primary, mode=m, lead=lead_days, model=model)
        for window, prefix in zip(d.windows, ["boundary", "evening", "full"]):
            z = d.fam.loc[m, lead_days, model]
            count_keys = ["observed", "hits", "misses", "false_alarms", "expected"]
            r = {k: z[prefix + "_" + k] for k in count_keys + ["recall", "precision", "brier"]}
            compare(
                primary[[prefix + "_" + k for k in count_keys]].sum(),
                [r[k] for k in count_keys],
                "Pooled event counts",
            )
            compare(
                [r["hits"] / r["observed"], r["hits"] / (r["hits"] + r["false_alarms"])],
                [r["recall"], r["precision"]],
                "Pooled recall and precision",
                1e-13,
            )
            # Each regional curve records unique observed probabilities. The first
            # attainable threshold >= 0.5 implements the fixed inclusive alarm.
            curve = frame(d.events, mode=m, lead=lead_days, model=model, window=window)
            require(set(curve.region) == set(d.regions), "event regions")
            for reg, scores in primary.groupby("region"):
                choices = curve[(curve.region == reg) & (curve.threshold >= d.protocol["alarm"])]
                out = scores[[prefix + "_" + k for k in count_keys[:4]]].sum()
                if len(choices):
                    alarm = choices.loc[choices.threshold.idxmin()]
                    compare(out, alarm[count_keys[:4]], "Regional threshold reconstruction", 0)
                else:
                    require(out.iloc[1] == 0 and out.iloc[3] == 0, "no attainable alarm")
            d.event[m, lead_days, model, window] = r
    cols = ["coverage80", "crps", "width80", "calibrated_coverage80", "calibrated_width80"]
    for lead in d.leads:
        x = frame(d.interval, mode="B", lead=lead, basis=COR, training_basis=COR)
        for key in [
            "all_donors",
            "corrected_refit",
            "dated_daily",
            "coherent_dated",
            "coherent_stale",
            "b1_step_7",
            "five_path_v25",
        ] + [f"B1_v25_intensity_{w:.1f}" for w in d.lambdas if w]:
            row = d.w.loc["B", lead, key]
            g = frame(x, **{k: row[k] for k in ("model", "fleet", "law", "paths", "intensity")})
            require(len(g) == d.quarter_cells, "uncertainty cells " + key)
            compare(g[cols].mean(), row[cols], "Uncertainty ladder and waterfall")
            if row.model == B1 and row.law == "coherent":
                if lead == 90 and row.intensity > 0:
                    require(
                        g.status.eq("abstain_innovation").all() and g.coverage80.isna().all(), "abstention"
                    )
                    continue
                for reg in d.regions:
                    compare(
                        frame(g, region=reg)[cols].mean(),
                        d.regunc.loc[lead, row.intensity, reg][cols],
                        "Regional bands and raw paths",
                    )
        require(all((t >= d.required) == (lead == 1) for t in d.splits[lead]), "origin eligibility")
        if lead == 90:
            require(x.calibrated_coverage80.isna().all(), "no T-90 marginal scores")
        else:
            g = frame(x, model=B1, law="coherent", fleet="dated")
            d.narrowed = g[g.calibrated_width80 < g.width80]
            require(
                g.calibrated.all()
                and g.calibration_days.nunique() == 1
                and all(x.calibrated_width80 > x.width80 for x in d.cal.values()),
                "origin-only adjustment, pooled width by intensity",
            )
            d.cal_days = int(g.calibration_days.iloc[0])
    for law, x in d.pil.groupby("law"):
        compare(x.coverage80.diff().iloc[1:] * 100, x.coverage_change_pp.iloc[1:], "Nested path changes")
        compare(x.crps.diff().iloc[1:], x.crps_change_mw.iloc[1:], "Pilot CRPS changes")
        for z in x.iloc[1:].itertuples():
            require(
                bool(z.passes_mc_tolerance)
                == (abs(z.coverage_change_pp) <= 2 and z.max_abs_region_days_change <= 1),
                "convergence checks",
            )


def check_boundary(d):
    q = d.q3
    require(
        q["population"] == "evaluation_only"
        and q["seal"]["forecast_only"]
        and not d.bundle["boundary_data_consumed"]
        and d.verify["evidence"]["boundary_seal_verified"]
        and q["seal"]["train_last"][:10] == d.bundle["train_last"],
        "unseen by fits, sealed forecasts",
    )
    cross_table(d.scores, q["metrics"], ["basis", "region"], "Boundary CSV and JSON")
    require(d.scores_key.index.is_unique and d.scores.unmatched_entities.eq(0).all(), "Q3 entity support")
    for r in d.scores.itertuples():
        compare(
            [r.v1_mae_mw - r.v25_mae_mw, 100 * gain(r.v1_mae_mw, r.v25_mae_mw)],
            [r.reduction_mw, r.reduction_pct],
            "Recomputed Q3 reductions",
            1e-11,
        )
        if r.basis == LEG:
            saved = d.phase["confirmation"]["regions"][r.region]
            require(saved["days"] == r.days and saved["route"] == r.v1_route, "v1 Q3 region")
            compare(saved["mean_mw"], r.v1_mae_mw, "v1 Q3 replay", 1e-12)
        for model in ("v1", "v25"):
            compare(
                np.mean([getattr(r, f"{model}_q_{k}_mae_mw") for k in (0, 100, 300)]),
                getattr(r, model + "_mae_mw"),
                "Q3 MAE from price knots",
                1e-11,
            )
    p = d.parts
    cross_table(
        frame(p, status="ALL"),
        q["attribution"],
        ["basis", "region", "model", "knot", "fuel", "status"],
        "Boundary attribution totals",
    )
    compare(p.forecast_mw - p.observed_mw, p.delta_q_mw, "Q3 signed depth", 1e-10)
    for method in ("symmetric", "capacity_first", "share_first"):
        compare(
            p[method + "_capacity_mw"] + p[method + "_share_mw"],
            p.delta_q_mw,
            "Q3 capacity plus share",
            1e-10,
        )
    for col in ("capacity_mw", "share_mw"):
        compare(
            (p["capacity_first_" + col] + p["share_first_" + col]) / 2,
            p["symmetric_" + col],
            "Q3 symmetric order average",
            1e-10,
        )
    for r in frame(p, status="ALL", fuel="ALL").itertuples():
        base = d.scores_key.loc[r.basis, r.region]
        prefix = ("v1" if r.model == "v1" else "v25") + "_" + r.knot + "_all_"
        fields = ["delta_q_mw", "symmetric_capacity_mw", "symmetric_share_mw"]
        compare(
            [getattr(r, k) for k in fields],
            [base[prefix + k] for k in fields],
            "Q3 aggregate knot components",
            1e-10,
        )
    require(d.verify["evidence"]["boundary_error_mw"] == q["max_identity_error_mw"], "Q3 identity check")


def check_scenario(d):
    f, s, protocol = d.forward, d.forward["shapley"], d.protocol["forward"]
    cross_table(d.daily, f["daily"], ["date_nem", "region"], "Daily CSV and JSON")
    cross_table(d.region, f["regional"], ["region", "scenario"], "Regional CSV and JSON")
    cross_table(d.levers, f["lever_diagnostics"], ["scenario", "lever", "target"], "Lever audit")
    require(
        f["model_digest"] == d.bundle["primary_sha256"]
        and f["n_paths"] == s["n_paths"] == protocol["paths"]
        and f["calendar_mismatches"] == 0,
        "scenario identity",
    )
    gas = frame(d.levers, lever="fuel.gas_by_region_aud_gj")
    require(
        protocol["gas"] == d.stress["gas_by_region_aud_gj"]
        and protocol["lgc"] == d.stress["lgc_aud_mwh"]
        and set(gas[gas.status == "ineffective"].target) == set(protocol["gas"])
        and set(gas[gas.status == "unsupported"].target) == {"TAS1"},
        "fuel assumptions",
    )
    require(
        d.days_off == f["checks"]["er01_outage_days"] == one(d.levers, lever="outages.windows").days
        and d.start.isoformat() == f["checks"]["er01_start"] == protocol["start_nem"]
        and d.recovery.isoformat() == f["checks"]["er01_end_exclusive"] == protocol["end_exclusive_nem"]
        and d.outage["id"] == "ER01"
        and d.outage["remaining_mw"] == 0,
        "dated outage",
    )
    require(
        set(protocol["heat_regions"])
        == set(frame(d.levers, lever="weather.windows").target)
        == set(d.regions) - set(f["checks"]["unchanged_regions"]),
        "isolated heat",
    )
    for reg in d.regions:
        z = frame(d.daily, region=reg).sort_values("date_nem")
        days = pd.to_datetime(z.date_nem).dt.date
        active = (days >= d.start) & (days < d.recovery)
        require(
            len(z) == f["days"]
            and days.is_unique
            and (days.max() - days.min()).days + 1 == len(z)
            and active.sum() == d.days_off
            and z.er01_outage.eq(active).all()
            and z.er01_recovery.eq(days == d.recovery).all()
            and (z.stress_er01_planned_mw.eq(0) == active).all()
            and z.loc[active, "stress_er01_after_forced_mean_mw"].eq(0).all()
            and z.loc[~active, "stress_er01_after_forced_mean_mw"]
            .eq(z.loc[~active, "reference_er01_after_forced_mean_mw"])
            .all(),
            "calendar and forced states " + reg,
        )
        compare(
            z.heat_delta_c,
            active.astype(int) * (protocol["heat_c"] if reg in protocol["heat_regions"] else 0),
            "Dated weather",
            0,
        )
        compare(z.stress_mean_mw - z.reference_mean_mw, z.delta_mw, "Daily delta", 1e-10)
        if reg in f["checks"]["unchanged_regions"]:
            require(z.delta_mw.eq(0).all() and z.delta_tight_probability.eq(0).all(), "no regional spillover")
        for scenario in ("reference", "stress"):
            r = d.reg.loc[scenario, reg]
            compare(
                [z[scenario + "_mean_mw"].mean(), z[scenario + "_tight_probability"].sum()],
                [r.mean_mw, r.tight_days],
                "Daily to quarterly means",
                1e-9,
            )
    require(
        s["subset_count"] == 2 ** len(s["pillars"])
        and set(s["pillars"]) == set(PILLARS)
        and len(d.subsets) == d.verify["evidence"]["subset_values"]
        and len(d.shap) == d.verify["evidence"]["waterfall_effects"],
        "subset identities",
    )
    prices = sorted(d.shap.price.unique())
    for (metric, price, reg), g in d.subsets.groupby(["metric", "price", "region"]):
        x = g.sort_values("mask")
        n = len(s["pillars"])
        require(x["mask"].tolist() == list(range(2**n)), "all masks")
        matrix = s[metric]
        i, j = prices.index(price), d.regions.index(reg)
        vals = x.value.to_numpy()
        compare(vals, [row[i][j] for row in matrix["subsets"]], "All coalition values", 1e-10)
        rows = frame(d.shap, metric=metric, price=price, region=reg).sort_values("step")
        require(list(rows.pillar) == s["pillars"], "Shapley order")
        for k, pillar in enumerate(s["pillars"]):
            flag = 1 << k
            require(x[pillar].eq(x["mask"].map(lambda m: bool(m & flag))).all(), "subset indicator")
            # Exact subset weights: 1 / [n * choose(n-1, |S|)].
            effect = math.fsum(
                (vals[m | flag] - vals[m]) / (n * math.comb(n - 1, m.bit_count()))
                for m in range(len(vals))
                if not m & flag
            )
            compare(effect, rows.effect.iloc[k], "Independent Shapley recomputation", 1e-10)
            compare(effect, matrix["contributions"][pillar][i][j], "Shapley JSON", 1e-10)
        compare(rows.start + rows.effect, rows.end, "Shapley steps", 1e-10)
        compare(
            [rows.reference.iloc[0], rows.stress.iloc[0], rows.effect.sum(), rows.end.iloc[-1]],
            [vals[0], vals[-1], vals[-1] - vals[0], vals[-1]],
            "Shapley additivity",
            1e-10,
        )
        require(
            rows.max_additivity_error.eq(matrix["max_error"]).all()
            and matrix["max_error"] == d.campaign["forward"]["errors"][metric]["max_error"],
            "published additivity error",
        )
        if price == 300:
            field = "mean_mw" if metric == "mean_depth_mw" else "tight_days"
            compare(
                [vals[0], vals[-1]],
                [d.reg.loc[case, reg][field] for case in ("reference", "stress")],
                "Scenario and attribution endpoints",
                1e-9,
            )


def check_governance(d):
    c, v = d.campaign, d.verify
    require(
        c["measured_storage"] == v["measured_storage"]
        and c["test_results"] == v["test_results"]
        and c["solver_calls"] == v["evidence"]["solver_calls"]
        and c["artifact_index_sha256"] == v["artifact_index_sha256"],
        "verification and summary",
    )
    require(
        all(r["research_only"] and not r["promoted"] for r in (c, d.q3, d.forward, d.gates, d.bundle))
        and not any(r["strict_receipts"] for r in (c, d.forward, d.gates, d.bundle)),
        "research status",
    )
    require(
        not d.protocol["include_lp_dispatch"]
        and not any(x["lp_dispatch_enabled"] for x in (c, v, d.q3, d.forward, d.forward["shapley"])),
        "no dispatch requested",
    )
    counters = [
        *c["solver_calls"].values(),
        d.q3["solver_calls"],
        d.forward["solver_calls"],
        v["verification_guard_calls"],
    ]
    require(
        all("Highs.run" in z and "CoupledLP.__init__" in z and not any(z.values()) for z in counters),
        "zero LP calls",
    )
    d.lp = sum(sum(z.values()) for z in counters)
    for rec in v["evidence"]["bundle_digests"]:
        actual = d.bundle["bundles"][str(rec["lead"])]
        require(
            actual == c["bundles"][str(rec["lead"])]
            and actual["sha256"] == rec["sha256"]
            and actual["fit"]["coal_prior_stations"] == []
            and hashfile(ROOT / actual["path"]) == actual["sha256"],
            "saved fit digest and coal priors",
        )
    require(d.bundle["routes"] == d.gates["routes"] == c["research_routes"], "same fallback map")
    for suite in v["test_results"].values():
        require(
            suite["known_crlf_failure_only"]
            and suite["passed"] + suite["failures"] == suite["tests"]
            and len(suite["failed_cases"]) == 1
            and suite["failed_cases"][0]["test"].endswith("::test_offline_workbook"),
            "archived test result",
        )
    wb = v["workbook_diagnostic"]
    require(
        wb["normalized_in_memory_sha256"] == wb["published_sha256"] != wb["raw_sha256"]
        and not wb["written"]
        and v["unchanged_archive"]
        and v["no_new_failures"],
        "line endings",
    )
    raw = (ROOT / wb["path"]).read_bytes()
    require(
        sha256(raw).hexdigest() == wb["raw_sha256"]
        and raw.count(b"\r\n") == wb["crlf_count"]
        and sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == wb["published_sha256"],
        "read-only offline workbook CRLF reproduction",
    )
    require(
        v["evidence"]["data_hashes"][rel(PATHS["old"])] == d.inputs[rel(PATHS["old"])]["sha256"],
        "v1 score digest",
    )
    require(all(not s for s in v["verification_git"]["diff_name_only"].values()), "protected diffs")


def reconcile():
    CHECKS.clear()
    d = load()
    for check in (
        check_targets,
        check_rolling,
        check_selection,
        check_risk,
        check_boundary,
        check_scenario,
        check_governance,
    ):
        check(d)
    print(
        "Reconciled",
        len(d.inputs),
        "sealed sources,",
        sum(x["values"] for x in CHECKS.values()),
        "numerical comparisons in",
        len(CHECKS),
        "groups.",
        flush=True,
    )
    return d


# Publication graphics. The same source rows also feed the offline Plotly and SVG views.
def bridge_values(d, lead):
    return [d.w.loc["B", lead, step].evening for step in STAGES]


def q3_pairs(d, basis=COR):
    return np.array([[d.scores_key.loc[basis, r][k + "_mae_mw"] for r in d.qregions] for k in ("v1", "v25")])


def risk_rows(d, window, key, model):
    return [d.event[m, lead_days, model, window][key] for m, lead_days in MODES]


def ladder(d, lead):
    return [
        d.w.loc["B", lead, step].coverage80 * 100
        for step in ("published", "all_donors", "coherent_dated", "b1_step_7")
    ] + (
        [d.cal[w].coverage80 * 100 for w in d.lambdas[1:]]
        + [d.cal[w].calibrated_coverage80 * 100 for w in d.lambdas]
        if lead == 1
        else [None] * 5
    )


def shap_values(d, reg="NSW1", metric="mean_depth_mw"):
    return [d.sh.loc[metric, reg, p].effect for p in PILLARS]


def daily_rows(d, reg="NSW1"):
    return frame(d.daily, region=reg).sort_values("date_nem").reset_index(drop=True)


def headline(d):
    a = [bridge_values(d, lead_days) for lead_days in d.leads]
    q = [d.scores_key.loc[COR, r].reduction_pct for r in d.qregions]
    bounds = [r.calibrated_coverage80 for r in d.cal.values()]
    return (
        a,
        q,
        (d.w.loc["B", 1, "published"].coverage80, min(bounds), max(bounds)),
        [d.event["B", lead_days, B1, d.windows[0]]["recall"] for lead_days in d.leads],
    )


def draw_figure(n, title, sub, footer, height=8.6):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.lines import Line2D

    fig = Figure(figsize=(14, height), dpi=200, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(
        0.04,
        1 - 0.36 / height,
        "NEM    /    QUARTERLY BID STACK                                         "
        "V25 LEAN     •     RESEARCH ONLY",
        color=YES,
        fontsize=9,
        fontweight="bold",
    )
    fig.text(
        0.96, 1 - 0.36 / height, f"{n:02d}  /  06", ha="right", fontsize=10, color=GRAY, fontweight="bold"
    )
    fig.text(0.04, 1 - 0.78 / height, title, fontsize=21, color=INK, fontfamily="DejaVu Serif")
    fig.text(0.04, 1 - 1.09 / height, sub, fontsize=11, color=GRAY)
    fig.add_artist(Line2D([0.04, 0.96], [0.53 / height] * 2, transform=fig.transFigure, color=LIGHT, lw=0.9))
    fig.text(0.04, 0.24 / height, footer, fontsize=9.2, color=GRAY)
    return fig


def panel(fig, box, title, axis="y", pad=15):
    ax = fig.add_axes(box)
    ax.set_title(title, loc="left", color=INK, fontsize=12.2, fontweight="bold", pad=pad)
    ax.tick_params(axis="both", length=0, pad=6, labelsize=9.3, colors=GRAY)
    ax.set_axisbelow(True)
    for sp in ax.spines.values():
        sp.set_visible(False)
    if axis:
        ax.grid(axis=axis, color="#e8edf1", lw=0.8)
        ax.ticklabel_format(axis=axis, style="plain", useOffset=False)
        getattr(ax, axis + "axis").set_major_formatter("{x:,.0f}")
    return ax


def legend(ax, n=2, y=1.0, x=0, size=9.0):
    return ax.legend(
        loc="lower left",
        bbox_to_anchor=(x, y),
        ncol=n,
        frameon=False,
        borderaxespad=0,
        handlelength=1.25,
        handletextpad=0.5,
        columnspacing=1.3,
        fontsize=size,
        labelcolor=GRAY,
    )


def zero(ax, horizontal=True):
    (ax.axhline if horizontal else ax.axvline)(0, color="#a5b4bb", lw=0.85)


def groups(ax, names, series, decimals=None, suffix="", space=0.8, annotated=True, headroom=0.22):
    x = np.arange(len(names))
    w = space / len(series)
    all_vals = []
    for i, (name, ys, color) in enumerate(series):
        pos = x + (i - (len(series) - 1) / 2) * w
        bars = ax.bar(pos, ys, width=w * 0.9, color=color, label=name)
        all_vals.extend(ys)
        if annotated:
            ax.bar_label(
                bars, labels=[fmt(v, decimals or 0) + suffix for v in ys], padding=3, color=INK, fontsize=8.5
            )
    ax.set_xticks(x, names)
    ymin, ymax = min(0, min(all_vals)), max(all_vals)
    dy = ymax - ymin or 1
    ax.set_ylim(ymin - (dy * headroom if ymin < 0 else 0), ymax + dy * headroom)
    zero(ax)


def chart_bridge(ax, vals, names, digits=1):
    """Levels, with floating bars joining consecutive estimates on a labelled zoomed axis."""
    vals = np.asarray(vals)
    lo, hi = min(vals), max(vals)
    rng = hi - lo or 1
    bottom = math.floor((lo - 0.11 * rng) / 25) * 25
    z = np.r_[vals, vals[-1]]
    for i, y in enumerate(z):
        prev = z[i - 1] if i else bottom
        if i in (0, len(z) - 1):
            ax.bar(i, y - bottom, bottom=bottom, color=INK if i == 0 else YES, width=0.64)
        else:
            ax.bar(i, abs(y - prev), bottom=min(prev, y), color=YES if y <= prev else AMBER, width=0.64)
            ax.hlines(y, i - 0.32, i + 0.32, color=YES if y <= prev else AMBER, lw=1.4)
        if i < len(z) - 1:
            ax.plot([i + 0.32, i + 0.68], [y, y], ls=":", color=GRAY, lw=1)
        val = y if i in (0, len(z) - 1) else y - prev
        ax.text(
            i,
            max(y, prev) + 0.05 * rng,
            fmt(val, digits, 0 < i < len(z) - 1),
            ha="center",
            va="bottom",
            fontsize=9.25,
            color=INK,
            weight="bold" if i in (0, len(z) - 1) else "normal",
        )
    ax.set_xticks(range(len(z)), names)
    ax.set_xlim(-0.55, len(z) - 0.45)
    ax.set_ylim(bottom, hi + 0.22 * rng)


def chart_shap(ax, vals, names):
    cum = np.r_[0.0, np.cumsum(vals)]
    length = len(vals)
    ax.set_xlim(-0.55, length + 0.55)
    dy = max(np.ptp(cum), 1e-6)
    for i, v in enumerate([*vals, cum[-1]]):
        low, high = sorted((cum[i] if i < length else 0, cum[i + 1] if i < length else v))
        col = INK if i == length else YES if v > 0 else AMBER if v < 0 else GRAY
        ax.bar(i, high - low, bottom=low, color=col, width=0.6)
        if i != length:
            ax.hlines(cum[i + 1], i - 0.3, i + 0.3, color=col, lw=1.1)
            ax.hlines(cum[i + 1], i + 0.3, i + 0.7, color=GRAY, ls=":", lw=1.0)
        ax.text(
            i,
            low - dy * 0.09,
            fmt(v, 2, True) if v else "0",
            va="top",
            ha="center",
            fontsize=9,
            color=INK,
            weight="bold" if v else "normal",
        )
    ax.set_xticks(range(length + 1), names + ["Net"])
    ax.set_ylim(cum.min() - 0.27 * dy, cum.max() + 0.08 * dy)
    zero(ax)


def fig1(d):
    stage = d.audit["stage_a"]
    fig = draw_figure(
        1,
        "Directional loss factors move the A$300 offer threshold",
        f"Signed and absolute MW summed across paired cells   ·   {stage['month_count']} months, "
        "August 2024 to June 2026   ·   Corrected less legacy",
        "Source   /   Paired target audit. A sum of MW observations is neither an energy total nor simultaneous available capacity.",
    )
    for j, (level, name) in enumerate(zip(LEVELS, LEVEL_NAMES)):
        ax = panel(
            fig,
            [0.075 + j * 0.473, 0.553, 0.397, 0.208],
            name.replace("HH", "half-hours") + "   /   sum of MW",
            pad=35,
        )
        vals = d.mig.loc[(d.period, 300, level), :].reindex(d.regions)
        groups(
            ax,
            d.regions,
            [("Signed", vals.signed_sum_mw, AMBER), ("Absolute", vals.absolute_sum_mw, BLUE)],
            annotated=False,
            space=0.64,
        )
        for i, (s, a) in enumerate(zip(vals.signed_sum_mw, vals.absolute_sum_mw)):
            for val, shift, va in ((s, -5, "top"), (a, 5, "bottom")):
                if not val and shift < 0:
                    continue
                ax.annotate(
                    fmt(val, 0),
                    xy=(i, val),
                    xytext=(0, shift),
                    textcoords="offset points",
                    ha="center",
                    va=va,
                    fontsize=8.8,
                    color=INK,
                )
        legend(ax, y=1.01)
        if j:
            ax.set_yticks([-75000, -37500, 0, 37500, 75000])
    ax = panel(fig, [0.083, 0.15, 0.526, 0.235], "Evening half-hours   /   signed regional total by quarter")
    periods = sorted(k for k in d.years if re.fullmatch(r"FY\d+Q\d", k))
    vals = [d.mig.loc[p, 300, LEVELS[1], "ALL"].signed_sum_mw for p in periods]
    bars = ax.bar(np.arange(len(vals)), vals, width=0.63, color=[AMBER if v < 0 else BLUE for v in vals])
    ax.set_xticks(
        range(len(vals)), [p[:4] + "\n" + p[4:] + ("*" if i == 0 else "") for i, p in enumerate(periods)]
    )
    ax.bar_label(bars, labels=[fmt(v, 0) for v in vals], padding=4, fontsize=9, color=INK)
    ax.set_ylim(min(vals) * 1.24, max(0, max(vals)) + 0.10 * abs(min(vals)))
    zero(ax)
    fig.text(
        0.083, 0.079, "* The first fiscal quarter begins with August observations.", color=GRAY, fontsize=8.8
    )
    xx = 0.664
    a = d.mig.loc[d.period, 300, LEVELS[1], "ALL"]
    z = d.flip
    for y, main, detail in [
        (0.388, f"{fmt(a.signed_sum_mw,1)} MW", "Net change across evening half-hours"),
        (
            0.271,
            f"{fmt(d.audit['blocks']['non_bdu_max_abs_mw'],1)} MW",
            "Largest change outside bidirectional units",
        ),
        (
            0.154,
            f"{z['region_id']}  /  {span(z['calendar_date'])}",
            "Legacy T−1 screen   " + f"{fmt(z[LEG+'_min_mw'],1)} → {fmt(z[COR+'_min_mw'],3)} MW   ·   tight",
        ),
    ]:
        fig.text(xx, y, main, fontsize=16, fontweight="bold", color=INK)
        fig.text(xx, y - 0.041, detail, color=GRAY, fontsize=9.7)
    return fig


def fig2(d):
    fig = draw_figure(
        2,
        "Dated fleet support accounts for the largest matched step",
        f"Mode B evening MAE in MW   ·   {d.rolling_span}   ·   Calendar Q3 2026 evaluated separately",
        "Source   /   Rolling waterfall and Q3 boundary seal. Signed path-mean components reconcile to bias. They cannot be summed to explain MAE.",
        height=9,
    )
    for i, lead in enumerate(d.leads):
        ax = panel(
            fig, [0.07 + i * 0.481, 0.589, 0.408, 0.214], f"T−{lead}   /   change from previous step, MW"
        )
        chart_bridge(
            ax,
            bridge_values(d, lead),
            ["v1", "Refit\nbridge", "Labels", "New fit", "Dated\nfleet", "50 paths", "B1\nupdate", "v25"],
        )
    fig.text(
        0.07,
        0.49,
        "The first step aligns the code and event screen. The 50-path step changes both sampling and the driver law.",
        fontsize=10,
        color=GRAY,
    )
    ax = panel(fig, [0.079, 0.135, 0.378, 0.237], "Q3 2026   /   submitted B4 MAE, MW", pad=36)
    q = np.concatenate([q3_pairs(d, b) for b in (LEG, COR)], axis=1)
    groups(
        ax,
        [r + "\n" + b for b in ("Legacy", "Corrected") for r in d.qregions],
        [("Frozen route", q[0], BLUE), ("v25", q[1], YES)],
        0,
        space=0.73,
    )
    legend(ax)
    ax = panel(fig, [0.579, 0.135, 0.362, 0.237], "Corrected Q3   /   signed error, MW", "x", pad=36)
    y = np.arange(4)
    parts = [d.split.loc[COR, reg, model] for reg in d.qregions for model in ("v1", "v25_lean")]
    for col, name, color, h in [
        ("symmetric_capacity_mw", "Capacity", AMBER, -0.16),
        ("symmetric_share_mw", "Share", YES, 0.16),
    ]:
        ax.barh(y + h, [p[col] for p in parts], height=0.28, label=name, color=color)
    ax.scatter(
        [p.delta_q_mw for p in parts],
        y,
        marker="D",
        color=INK,
        edgecolor="white",
        s=40,
        zorder=4,
        label="Signed total",
    )
    ax.set_yticks(y, [r + "   " + m for r in d.qregions for m in ("v1", "v25")])
    ax.invert_yaxis()
    zero(ax, False)
    legend(ax, 3)
    return fig


def fig3(d):
    from matplotlib.patches import Rectangle

    fig = draw_figure(
        3,
        "B1 v25 has the lowest mean peak loss in each comparison",
        f"MAE and raw CRPS in MW   ·   Corrected targets   ·   {d.rolling_span}   ·   Lower values are better",
        "Source   /   Paired regional scores. Solar uses 09:00–16:00. Loss averages evening and tie-aware tightest half-hour MAE. CRPS covers all hours.",
        height=11.2,
    )
    ax = fig.add_axes([0.036, 0.108, 0.93, 0.735])
    ax.set_axis_off()
    ax.set_xlim(0, 13.5)
    ax.set_ylim(26, -1.5)
    starts = np.linspace(3.49, 12.92, len(KEYS) + 1)
    ax.text(0.05, -0.88, "Mode / lead", color=GRAY, fontsize=9, weight="bold")
    ax.text(1.26, -0.88, "Model", color=GRAY, fontsize=9, weight="bold")
    for x, k in zip(starts, ["Loss", *METRICS]):
        ax.text(x, -0.88, k, ha="center", fontsize=9.3, color=INK, weight="bold")
    for i, (m, lead_days) in enumerate(MODES):
        cols = ["loss_mw"] + KEYS
        x = d.fam.loc[(m, lead_days), :].reindex(MODELS)[cols]
        y0 = i * 6.58
        ax.text(0.05, y0 + 0.04, label(m, lead_days), va="center", fontsize=10, weight="bold", color=INK)
        for h, (_, row) in enumerate(x.iterrows()):
            y = y0 + h
            ax.text(
                1.26,
                y,
                SHORT[h],
                va="center",
                fontsize=9.6,
                color=YES if h == 1 else INK,
                weight="bold" if h == 1 else "normal",
            )
            for cx, k in zip(starts, cols):
                value = row[k]
                best = value == x[k].min()
                guard = k != "loss_mw" and value > x[k].iloc[0] * 1.02
                fill = (
                    "#d5eee8"
                    if best
                    else "#f9e8d9"
                    if guard
                    else "#f1f5f7"
                    if not pd.isna(value)
                    else "#fafbfc"
                )
                ax.add_patch(Rectangle((cx - 0.565, y - 0.44), 1.13, 0.88, facecolor=fill, linewidth=0))
                ax.text(
                    cx,
                    y,
                    fmt(value, 1) if not pd.isna(value) else "n/a",
                    va="center",
                    ha="center",
                    fontsize=9.7,
                    weight="bold" if best else "normal",
                    color=YES if best else AMBER if guard else GRAY if pd.isna(value) else INK,
                )
        ax.axhline(y0 + 5.78, color=LIGHT, lw=0.85)
    fig.text(0.04, 0.078, "Lowest in group", color=YES, fontsize=10, weight="bold")
    fig.text(0.207, 0.078, "Above 102% of B1 legacy", color=AMBER, fontsize=10, weight="bold")
    fig.text(
        0.468,
        0.078,
        "n/a   Insufficient T−90 history for residuals. Formal gates apply by region.",
        color=GRAY,
        fontsize=9.7,
    )
    return fig


def fig4(d):
    fig = draw_figure(
        4,
        "Fewer false alarms come with more missed tight days",
        f"15:00–21:00 counts and subwindow rates   ·   A$300 margin   ·   {d.rolling_span}",
        "Source   /   v1 uses transfers. Compare only the two local B1 runs. Expected counts sum probabilities. The alarm threshold is 0.5.",
        height=9,
    )
    ticks = [label(*z) for z in MODES]
    full = d.windows[-1]
    old = panel(fig, [0.043, 0.582, 0.215, 0.205], "v1   /   transfer screen", None, pad=36)
    old.set_axis_off()
    for x, title in zip((0, 0.59, 0.985), ("Mode", "Observed", "Expected")):
        old.text(
            x,
            1.09,
            title,
            transform=old.transAxes,
            color=GRAY,
            fontsize=9.0,
            ha="right" if x else "left",
            weight="bold",
        )
    for j, (m, lead_days) in enumerate(MODES):
        for x, s in zip(
            (0, 0.59, 0.985),
            (label(m, lead_days), fmt(d.hist[m, lead_days][0], 0), fmt(d.hist[m, lead_days][1], 1)),
        ):
            old.text(
                x,
                0.87 - j * 0.245,
                s,
                transform=old.transAxes,
                fontsize=10,
                ha="right" if x else "left",
                color=INK,
            )
        old.plot([0, 1], [0.8 - j * 0.245] * 2, transform=old.transAxes, color=LIGHT, lw=0.8)
    for j, (key, title) in enumerate(
        [("expected", "Local screen   /   region-days"), ("false_alarms", "Local screen   /   false alarms")]
    ):
        ax = panel(fig, [[0.31, 0.582, 0.335, 0.205], [0.702, 0.582, 0.259, 0.205]][j], title, pad=36)
        arr = [("Observed", risk_rows(d, full, "observed", B0), INK)] if not j else []
        arr += [
            (name, risk_rows(d, full, key, model), c)
            for model, name, c in [(B0, "B1 legacy", BLUE), (B1, "B1 v25", YES)]
        ]
        groups(ax, ticks, arr, space=0.86)
        legend(ax, 3, size=8.5)
    for j, (key, title) in enumerate([("recall", "Recall"), ("precision", "Precision")]):
        ax = panel(
            fig,
            [0.115 + j * 0.469, 0.138, 0.346, 0.288],
            title + "   /   % of observed days" if not j else title + "   /   % of alarms",
            "x",
            pad=18,
        )
        labs, ys = [], []
        for i, (m, lead_days) in enumerate(MODES):
            for h, w in enumerate(d.windows[:2]):
                y = i * 2.45 + h
                labs.append(f"{m}  T−{lead_days}     " + ("15–16" if h == 0 else "16–21"))
                ys.append(y)
                vals = [d.event[m, lead_days, model, w][key] * 100 for model in (B0, B1)]
                offset = 0.16 if abs(vals[1] - vals[0]) < 3 else 0
                pair_y = [y - offset, y + offset]
                ax.plot(vals, pair_y, lw=2.5, color="#c9d6df")
                if m == "B" and h == 0 and not j:
                    ax.axhspan(y - 0.41, y + 0.41, color="#fff3e8", zorder=0)
                ax.scatter(
                    vals, pair_y, c=[BLUE, YES], s=[42, 46], zorder=3, edgecolors="white", linewidth=0.6
                )
                ax.text(
                    116,
                    y,
                    fmt(vals[1], 2) + "%",
                    fontsize=9,
                    ha="right",
                    va="center",
                    weight="bold",
                    color=AMBER if m == "B" and h == 0 and not j else YES,
                )
        ax.set_yticks(ys, labs)
        ax.set_xticks([0, 20, 40, 60, 80, 100])
        ax.set_xlim(-2, 117)
        ax.set_ylim(ys[-1] + 0.65, -0.6)
    fig.text(
        0.114,
        0.08,
        "Blue   B1 legacy        Green   B1 v25        Right-hand values   B1 v25        Shading   Mode B boundary recall",
        fontsize=9.6,
        color=GRAY,
    )
    return fig


LADDER_NAMES = [
    "v1 · 5 daily",
    "35 donors",
    "50 dated",
    "B1 v25 raw",
    "OOF λ 0.5",
    "OOF λ 1.0",
    "Adj. λ 0",
    "Adj. λ 0.5",
    "Adj. λ 1.0",
]


def fig5(d):
    fig = draw_figure(
        5,
        "More coverage requires wider offer intervals",
        f"Nominal 80% bands across hourly price knots   ·   Mode B   ·   {d.rolling_span}",
        "Source   /   Out-of-fold path tests and marginal calibration. Adjusting only the endpoints leaves raw paths, CRPS and alert probabilities unchanged.",
        height=10.2,
    )
    ax = panel(fig, [0.131, 0.499, 0.352, 0.295], "Coverage ladder   /   %", "x", pad=36)
    vals = ladder(d, 1)
    y = np.arange(len(vals))
    for shift, lead, c in [(-0.215, 90, BLUE), (0.215, 1, YES)]:
        vv = [v for v in ladder(d, lead) if v is not None]
        bars = ax.barh(y[: len(vv)] + shift, vv, height=0.29, label=f"T−{lead}", color=c)
        for rect, v in zip(bars, vv):
            ax.text(
                81.5 if v > 72 else v + 0.9,
                rect.get_y() + rect.get_height() / 2,
                fmt(v, 1),
                ha="left",
                va="center",
                color=c,
                fontsize=8.2,
            )
    ax.set_yticks(y, LADDER_NAMES)
    ax.set_ylim(len(y) - 0.5, -0.65)
    ax.set_xlim(0, 93)
    ax.set_xticks([0, 20, 40, 60, 80])
    ax.axvline(80, ls="--", color=INK, lw=0.9)
    ax.axhline(5.5, lw=1, color=LIGHT)
    ax.text(
        1.3, 4.67, "T−90 abstains from OOF and calibration", ha="left", va="center", fontsize=8.2, color=AMBER
    )
    legend(ax, 2)
    ax = panel(fig, [0.562, 0.499, 0.393, 0.295], "T−1 by region   /   B1 v25, λ 0, %", pad=36)
    groups(
        ax,
        d.regions,
        [
            (name, [d.regunc.loc[1, 0, r][k] * 100 for r in d.regions], color)
            for name, k, color in [("Raw", "coverage80", BLUE), ("Marginal", "calibrated_coverage80", YES)]
        ],
        1,
    )
    ax.axhline(80, color=INK, lw=0.9, ls="--", zorder=0)
    for note in ax.texts:
        note.set_bbox(dict(facecolor="white", edgecolor="none", pad=0.35))
    ax.set_ylim(0, 94)
    legend(ax)
    ax = panel(fig, [0.088, 0.143, 0.391, 0.216], "T−1   /   width against raw CRPS, MW", pad=36)
    for i, (w, row) in enumerate(d.cal.items()):
        y = row.crps
        xs = [row.width80, row.calibrated_width80]
        ax.plot(xs, [y, y], lw=1.7, color=LIGHT)
        for j, (value, name, col) in enumerate(zip(xs, ["Raw width", "Adjusted width"], [BLUE, YES])):
            ax.scatter([value], [y], s=50, color=col, label=name if not i else None, zorder=3)
        hy = 7 if i == 1 else -13 if i == 0 else 7
        ax.text(np.mean(xs), y + hy, f"λ {w:.1f}    /    {fmt(y,2)}", fontsize=9.2, ha="center", color=INK)
    ax.set_ylim(440, 601)
    ax.set_ylabel("CRPS (MW)", color=GRAY, size=9)
    ax.set_xlabel("Mean interval width (MW)", color=GRAY, size=9.4)
    ax.set_xticks([900, 1200, 1500, 1800, 2100, 2400])
    legend(ax)
    ax = panel(fig, [0.562, 0.143, 0.393, 0.216], "T−90 pilot   /   coverage %, April to June 2026", pad=36)
    for name, law, color, dy in [
        ("Legacy daily", "daily", BLUE, -2.35),
        ("B1 v25 coherent", "coherent", YES, 1.18),
    ]:
        g = frame(d.pil, law=law)
        ax.plot(range(len(g)), 100 * g.coverage80, marker="o", color=color, label=name, lw=2)
        for i, r in enumerate(g.itertuples()):
            ax.text(
                i, 100 * r.coverage80 + dy, fmt(r.coverage80 * 100, 1), fontsize=9, color=color, ha="center"
            )
    ax.set_xticks(range(len(g)), g.paths.astype(str))
    ax.set_ylim(15, 44)
    ax.set_xlabel("Nested path count", color=GRAY, size=9.4)
    legend(ax)
    fig.text(
        0.088,
        0.074,
        "T−90 initial days   "
        + " / ".join(map(str, d.splits[90]))
        + f"   ·   {d.required} required          |          The coherent pilot first meets both stability tests at {g.paths.iloc[-1]} paths.",
        fontsize=9.6,
        color=GRAY,
    )
    return fig


def fig6(d):
    fig = draw_figure(
        6,
        "The NSW1 depth reduction is concentrated in February",
        "A$300/MWh resource-limited offers, 15:00–21:00 NEM   ·   January to March 2027   ·   "
        f"{d.forward['n_paths']} paired paths",
        "Source   /   Conditional 2027 Q1 scenario. The local screen omits transfers, storage energy and FCAS. Attribution uses the quarter mean.",
        height=9.1,
    )
    ax = panel(fig, [0.085, 0.55, 0.86, 0.228], "NSW1   /   daily mean depth, MW", pad=36)
    x = daily_rows(d)
    days = pd.to_datetime(x.date_nem)
    ax.axvspan(d.start, d.recovery, color="#fcf0e0")
    ax.plot(days, x.reference_mean_mw, color=BLUE, lw=2, label="Reference")
    ax.plot(days, x.stress_mean_mw, color=YES, lw=1.9, ls=(0, (4, 2)), label="Stress")
    ax.axvline(d.recovery, color=AMBER, lw=1.1, ls=":")
    ax.set_xlim(days.iloc[0], days.iloc[-1])
    ticks = pd.to_datetime(
        [
            "2027-01-01",
            "2027-01-15",
            d.start.isoformat(),
            "2027-02-11",
            d.recovery.isoformat(),
            "2027-03-05",
            "2027-03-19",
            "2027-03-31",
        ]
    )
    ax.set_xticks(ticks, [t.strftime("%d %b").lstrip("0") for t in ticks])
    ymin, ymax = min(x.stress_mean_mw), max(x.reference_mean_mw)
    rng = ymax - ymin
    ax.set_ylim(ymin - 0.09 * rng, ymax + 0.28 * rng)
    ax.text(
        d.start + timedelta(days=1),
        ymax + 0.125 * rng,
        f"{d.outage['id']} out   /   {d.days_off} days",
        fontsize=10,
        color=AMBER,
        weight="bold",
    )
    ax.text(
        d.recovery + timedelta(days=1),
        ymax + 0.125 * rng,
        "22 Feb   /   planned MW restored",
        fontsize=9.4,
        color=INK,
    )
    legend(ax)
    ax = panel(fig, [0.085, 0.156, 0.218, 0.239], "Δ depth   /   MW", "x")
    y = np.arange(len(d.regions))
    for a, field, decimals in [
        (ax, "mean_mw", 2),
        (panel(fig, [0.38, 0.156, 0.165, 0.239], "Δ tight days", "x"), "tight_days", 3),
    ]:
        vals = d.delta.loc[d.regions, field]
        bars = a.barh(y, vals, height=0.45, color=[AMBER if v < 0 else YES for v in vals])
        a.set_yticks(y, d.regions)
        a.invert_yaxis()
        a.bar_label(
            bars,
            labels=[fmt(v, decimals, True) if v else "0" for v in vals],
            fontsize=9.2,
            color=INK,
            padding=4,
        )
        a.set_xlim(-201, 62) if field == "mean_mw" else a.set_xlim(0, 0.605)
        if field == "tight_days":
            a.set_xticks([0, 0.2, 0.4, 0.6], ["0", "0.2", "0.4", "0.6"])
        zero(a, False)
    ax = panel(
        fig,
        [0.608, 0.156, 0.348, 0.239],
        f"NSW1   /   {d.forward['shapley']['subset_count']}-subset Shapley, MW",
    )
    chart_shap(
        ax, shap_values(d), ["Outage\nfleet", "Heat\ndemand", "Fuel\nLGC", "NOS\nlimits", "Hydro\npriors"]
    )
    fig.text(
        0.085,
        0.08,
        "Regional changes compare stress with reference. A tight day has at least one negative local half-hour margin.",
        fontsize=9.7,
        color=GRAY,
    )
    return fig


def check_figure_text(fig, filename):
    """Check the 200 DPI renderer, excluding ticks Matplotlib creates beyond the view limits."""
    from matplotlib.backends.backend_agg import RendererAgg
    from matplotlib.text import Text

    class LabelRenderer(RendererAgg):
        def draw_text(self, gc, x, y, s, prop, angle, ismath=False, mtext=None):
            if mtext is not None:
                visible.add(mtext)
            return super().draw_text(gc, x, y, s, prop, angle, ismath=ismath, mtext=mtext)

    visible = set()
    width, height = fig.canvas.get_width_height()
    renderer = LabelRenderer(width, height, fig.dpi)
    fig.draw(renderer)
    ink = []
    for item in fig.findobj(Text):
        label_text = item.get_text()
        # Multi-line captions are drawn one line at a time without an mtext parent.
        if item not in visible and "\n" not in label_text:
            continue
        if not item.get_visible() or not label_text.strip():
            continue
        box = item.get_window_extent(renderer)
        require(
            0 <= box.x0 <= box.x1 <= width and 0 <= box.y0 <= box.y1 <= height,
            f"{filename}, text outside the canvas: {label_text}",
        )
        for other, bounds in ink:
            overlap_x = min(box.x1, bounds.x1) - max(box.x0, bounds.x0)
            overlap_y = min(box.y1, bounds.y1) - max(box.y0, bounds.y0)
            require(min(overlap_x, overlap_y) <= 0, f"{filename}, overlapping labels: {label_text} / {other}")
        ink.append((label_text, box))
    require(visible and ink, "visible labels in " + filename)
    return dict(
        width=width,
        height=height,
        dpi=int(fig.dpi),
        text_boxes=len(ink),
        clipped_text=0,
        overlapping_text=0,
        white_background=True,
    )


def render_pngs(d):
    import matplotlib as mpl
    from PIL import Image

    mpl.use("Agg")
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.parse_math": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.unicode_minus": True,
        }
    )
    d.png_checks = {}
    for factory, path in zip((fig1, fig2, fig3, fig4, fig5, fig6), PNGS):
        fig = factory(d)
        d.png_checks[rel(path)] = check_figure_text(fig, path.name)
        buf = BytesIO()
        fig.savefig(
            buf, dpi=200, format="png", facecolor="white", metadata={"Software": "NEM bid stack research"}
        )
        page = Image.open(buf)
        require(
            all(abs(v - 200) < 0.05 for v in page.info["dpi"])
            and page.getpixel((0, 0))[:3] == (255, 255, 255),
            "publication DPI and canvas",
        )
        write(path, buf.getvalue())
        fig.clear()
        print("Rendered", path.name, flush=True)


SECTIONS = [
    ("summary", "Executive summary", "Headline gains and their limits"),
    ("migration", "Target migration", "How directional loss factors change the target"),
    ("waterfall", "Matched gains", "From corrected targets to dated fleet and bid allocation"),
    ("families", "Model families", "Where the simpler allocation holds up"),
    ("boundary", "Q3 2026", "The sealed July to September 2026 diagnostic"),
    ("risk", "Tight days", "What the lower alarm count misses"),
    ("calibration", "Coverage", "How the interval gains were obtained"),
    ("scenario", "2027 Q1", "A dated stress test for January to March 2027"),
    ("methods", "Methods and limits", "Selection, verification and limits on use"),
    ("evidence", "Evidence", "Sources and downloadable evidence"),
]
FIG_TITLES = [
    "A$300 depth after directional price conversion",
    "Rolling MAE and the separate Q3 boundary comparison",
    "Model families on matched regional observations",
    "Tight-day counts, false alarms and timing",
    "Coverage, width and path convergence",
    "The ER01 outage and regional attribution",
]


def table(head, rows):
    cols = head.split("|")
    items = [cols, ["---"] + ["---:"] * (len(cols) - 1), *rows]
    require(all(len(r) == len(cols) for r in items), "table shape " + head)
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in items)


def ref(key):
    return f"[{SOURCES[key][1]}]({os.path.relpath(PATHS[key], OUT).replace(os.sep, '/')})"


def evidence(*keys):
    return "Evidence  ·  " + "  ·  ".join(ref(k) for k in keys)


def chart(i):
    return f"![{FIG_TITLES[i-1]}](figures/{PNGS[i-1].name})"


def section(i):
    return f"## {i:02d}  {SECTIONS[i-1][2]}"


def signed(v, n=2):
    return fmt(v, n, True)


def arrow(a, b, n=2):
    return fmt(a, n) + " → " + fmt(b, n)


def aud(value, n=0):
    return "A$" + fmt(value, n)


def intro_text(d):
    a, q, cover, rec = headline(d)
    w, c = d.w, d.campaign
    s = d.fam.loc["B", 90, B1]
    risk = d.event["B", 1, B1, d.windows[0]]
    dates = (span(c["outer_folds"][0]["test_start"]), span(c["fitted_through"]))
    gain_rows = [
        ("Target definition", "Paired A$300 cell sums", "Blocks", "Evening half-hours"),
        (
            "Signed migration",
            "Corrected less legacy, summed MW",
            *(fmt(d.mig.loc[d.period, 300, k, "ALL"].signed_sum_mw, 1) for k in LEVELS),
        ),
        ("Rolling comparison", "All five regions", "T−90", "T−1"),
        ("Target plus refit", "Same-code change in B evening MAE, MW", *(signed(x[3] - x[1]) for x in a)),
        *[
            (
                "Dated fleet",
                f"B4 MSE cut, {d.protocol['laws'][law]} {law} paths",
                *(pct(d.sc.loc[COR, law, lead_days].reduction_fraction) for lead_days in d.leads),
            )
            for law in ("daily", "coherent")
        ],
        *[
            (
                "B1_v25",
                f"Mean peak loss cut, Mode {m}",
                *(
                    pct(gain(d.fam.loc[m, lead_days, B0].loss_mw, d.fam.loc[m, lead_days, B1].loss_mw))
                    for lead_days in d.leads
                ),
            )
            for m in ("A", "B")
        ],
        ("Whole comparison", "B evening MAE, frozen to updated, MW", *(arrow(x[0], x[-1], 1) for x in a)),
        (
            "Raw interval",
            "B coverage, frozen to updated",
            *[
                pct(w.loc["B", lead_days, "published"].coverage80)
                + " → "
                + pct(d.fam.loc["B", lead_days, B1].coverage80)
                for lead_days in d.leads
            ],
        ),
        (
            "Marginal interval",
            "B coverage across innovation weights",
            "Abstained",
            pct(cover[1]) + "–" + pct(cover[2]),
        ),
        ("Boundary diagnostic", "Daily B4 MAE change", *d.qregions),
        *[
            (
                basis,
                "Q3 2026, evaluation only",
                *["−" + fmt(d.scores_key.loc[basis, r].reduction_pct) + "%" for r in d.qregions],
            )
            for basis in (LEG, COR)
        ],
    ]
    return [
        "# NEM quarterly bid stack | Gains from dated fleet and offer allocation",
        "Lean 80/20 research track · v25_lean · National Electricity Market · Fixed NEM time (UTC+10)",
        section(1),
        "An offer stack adds the megawatts that generators bid at or below each price. A forecast can miss because it assigns the wrong capacity to a unit or because it allocates the wrong share below the price threshold. The largest matched reduction in evening error came from estimating capacity unit by unit for each delivery date instead of carrying historical MW forward.",
        "\n".join(
            [
                f"- On the same daily draws, dated capacity reduced Mode B evening mean absolute error (MAE) by {fmt(a[0][3]-a[0][4],1)} MW at T−90 and {fmt(a[1][3]-a[1][4],1)} MW at T−1. The combined target correction and refit reduced MAE by {fmt(a[0][1]-a[0][3])} and {fmt(a[1][1]-a[1][3])} MW on the preceding step.",
                f"- The updated B1 allocation reduced evening MAE by a further {fmt(a[0][5]-a[0][6])} and {fmt(a[1][5]-a[1][6])} MW on identical coherent paths. Its longer-lead solar-trough error increased.",
                f"- The short-lead intervals covered {pct(cover[1])} to {pct(cover[2])} of hourly outcomes after marginal calibration. The nominal target was 80%. The alarm still detected only {fmt(risk['hits'],0)} of {fmt(risk['observed'],0)} events in the opening hour.",
                f"- The previously inspected boundary quarter produced corrected MAE reductions of {fmt(q[0])}% in NSW1 and {fmt(q[1])}% in QLD1. It cannot provide prospective confirmation.",
            ]
        ),
        f"The rolling sample runs from {dates[0]} to {dates[1]}. Each complete route covers {fmt(s.days,0)} region-days and {fmt(s.hourly_knots,0)} hourly price observations across {fmt(s.cells,0)} equally weighted region-quarter cells. T−90 and T−1 denote days before the quarter begins. Mode A uses realised future inputs. Mode B replays historical drivers with retrospective capacity evidence. Both are conditional research comparisons.",
        table("Source of change|Measure|First comparison|Second comparison", gain_rows),
        "These rows have different denominators. Migration counts movements in submitted offers. The fleet comparison uses mean squared error (MSE) in MW². The B1 comparison uses the mean of evening and tightest half-hour MAE. Percentage changes across these measures cannot be added.",
        f"> Research use only. All {len(d.gates['decisions'])} region and lead choices retained the prespecified B1_v25 fallback. No challenger cleared the combined error, event and raw coverage tests.",
        evidence("campaign", "water", "gates", "old", "phase"),
    ]


def migration_text(d):
    audit = d.audit
    a, b = audit["registration"], audit["native_bdu"]
    t = audit["stage_a"]
    ex = a["qpsfb2_example"]
    hh = d.mig.loc[d.period, 300, LEVELS[1], "ALL"]
    protocols = audit["tight_days"]["protocols"]
    z = d.flip
    rows = []
    for r in d.regions + ["ALL"]:
        block, even = [d.mig.loc[d.period, 300, k, r] for k in LEVELS]
        rows.append(
            (
                r,
                fmt(block.signed_sum_mw, 1),
                fmt(block.absolute_sum_mw, 1),
                fmt(even.signed_sum_mw, 1),
                fmt(even.absolute_sum_mw, 1),
                fmt(even.changed_cells, 0),
            )
        )
    return [
        section(2),
        "A bidirectional unit (BDU) can submit offers to generate and bids to consume. The legacy conversion used the primary transmission loss factor for generation. The correction divides a BDU generation price by the distribution loss factor times the secondary transmission factor where available. Load and other generation use the primary factor. The conversion changes which price thresholds include an offer, leaving its MW cap unchanged.",
        f"For {ex['duid']}, an illustrative {aud(ex['illustrative_submitted_gen_aud_per_mwh'])}/MWh generation offer converts to {aud(ex[LEG+'_rrn'],2)} at the regional reference node on the legacy basis and {aud(ex[COR+'_rrn'],2)} on the corrected basis. It leaves the A$300 stack without any change in the unit’s registered capacity.",
        f"Across {t['month_count']} monthly snapshots, {a['affected_duids']} dispatchable unit identifiers (DUIDs) had unequal factors in {fmt(a['affected_slices'],0)} of {fmt(a['bdu_registration_slices'],0)} registration slices. The affected units represented {fmt(a['june_registered_mw'],0)} MW on {span(ex['as_of'])}. Only {b['actual_changed_gen_duids']} DUIDs moved across an observed generation price knot. A registration repeated in two months contributes two slices.",
        chart(1),
        f"At A$300/MWh, evening changes summed to {fmt(hh.signed_sum_mw,1)} MW across matched entity half-hours, with {fmt(hh.absolute_sum_mw,1)} MW of absolute movement. SA1 accounted for {pct(d.mig.loc[d.period,300,LEVELS[1],'SA1'].absolute_sum_mw/hh.absolute_sum_mw)} of the absolute total. The sum adds MW observations across time. It does not measure energy or simultaneous capacity.",
        table(
            "Region|Block signed MW|Block absolute MW|Evening signed MW|Evening absolute MW|Changed HH cells",
            rows,
        ),
        f"The maximum non-BDU difference was {fmt(audit['blocks']['non_bdu_max_abs_mw'],1)} MW for blocks and {fmt(audit['entity_evening_hh']['non_bdu_max_abs_mw'],1)} MW for half-hours. All {fmt(audit['blocks']['rows'],0)} blocks and {fmt(audit['entity_evening_hh']['rows'],0)} evening cells matched. The {t['missing_intervals']}/{len(t['missing_interval_starts_nem'])} native gaps remain missing. The delivery-calendar cut excluded the final {t['excluded_end_slots']} five-minute positions, leaving {t['spillover_rows']} July spillover rows in Stage A.",
        f"On {span(z['calendar_date'])}, the {z['region_id']} minimum under the legacy T−1 transfer screen moved from {fmt(z[LEG+'_min_mw'],1)} to {fmt(z[COR+'_min_mw'],4)} MW. Crossing zero added a tight day. The T−90 version recorded {protocols['legacy_t_minus_90']['FY26Q2-Q4']['flipped']} flips. The later local screen omits transfers, so its counts have a different interpretation.",
        "The corrected load calculation cumulates willingness to pay from higher prices downwards. The paired native test holds that direction fixed to isolate the loss factor. An offer to consume cannot establish cleared charging, battery energy or dispatch.",
        evidence("audit", "migration"),
    ]


def waterfall_text(d):
    x = d.w
    rows, fleets = [], []
    for lead_days in d.leads:
        vals = bridge_values(d, lead_days)
        for i, step in enumerate(STAGES):
            r = x.loc["B", lead_days, step]
            rows.append(
                (
                    f"T−{lead_days}",
                    STAGE_NAMES[i],
                    f"{int(r.paths)} {r.law}",
                    fmt(r.evening),
                    signed(vals[i] - vals[i - 1]) if i else "Base",
                    fmt(r.tightest),
                    fmt(r.b4_mse, 0),
                )
            )
        for law in ("daily", "coherent"):
            r = d.sc.loc[COR, law, lead_days]
            fleets.append(
                (
                    f"T−{lead_days}",
                    f"{int(r.paths)} {law}",
                    fmt(r.n, 0),
                    fmt(r.stale_mse, 1),
                    fmt(r.dated_mse, 1),
                    pct(r.reduction_fraction),
                    "Yes" if r.each_quarter_improved else "No",
                )
            )
    changes = []
    for i, route in enumerate(d.step):
        cells = []
        for m, lead_days in MODES:
            v = d.fam.loc[m, lead_days, route].loss_mw
            diff = v - d.fam.loc[m, lead_days, d.step[i - 1]].loss_mw
            cells.append(fmt(v) + (f" ({signed(diff)})" if i else ""))
        changes.append([f"{i+1} · {STEP_NAMES[i]}", *cells])
    r = d.fam.loc["B", 90, B1]
    first = d.fam.loc["B", 90, B0]
    ss = d.campaign["frozen_reductions"]
    return [
        section(3),
        "The rolling test first reruns the legacy specification under the common code. It then scores the same predictions against corrected labels before fitting on corrected history. The difference from the published result to the same-code refit also includes mapping and screen changes. Only the latter two comparisons isolate the change of target and its refit.",
        f"Each evening score averages absolute errors at A$0, A$100 and A$300/MWh for hourly offers from 16:00 to 21:00. The separate B4 comparison takes the median across paths of each day’s five-hour block and scores it against the submitted block. The paired fleet test changes unit support on identical driver draws. Each of the {len(d.quarters)} outer quarters improves under both sampling laws.",
        chart(2),
        "### Evening error through the Mode B sequence",
        table("Lead|Specification|Paths|Evening MW|Step Δ MW|Tightest MW|B4 MSE MW²", rows),
        f"The switch from {d.protocol['laws']['daily']} daily draws to {d.gates['paths']} coherent paths changes both the ensemble size and the dependence between days. It is a separate step. The frozen tightest-hour convention also differs from the tie-aware refit. The archive reconciles {fmt(ss['metrics'],0)} published measures to within {sci(ss['max_error'],2)}, subject to the legacy source limitation in the methods.",
        "### Fleet scaling on matched B1 draws",
        table("Lead|Sampling|B4 knot observations|Stale MW²|Dated MW²|MSE cut|Every quarter lower", fleets),
        "Rolling Mode B uses the unit’s pre-origin peak offer capped at its registration to estimate supported capacity. A newly registered unit with no operating record does not automatically supply nameplate MW. Mode A keeps observed capacity, so it cannot identify a fleet scaling gain.",
        "### Seven B1 specifications at fixed driver inputs",
        "The control normalises median allocations across price bands. The next specification takes medians of cumulative shares, then differences them back into bands. Subsequent steps use seasonal means, recent observations, a participation hurdle and a joint estimate of participation and allocation by load. The last step distributes block quantities across time subject to available capacity.",
        "Each cell below is the mean of evening and tightest half-hour MAE, in MW. Parentheses give the change from the preceding row. Negative values reduce error. A single conditional path is used in A and the same dated coherent paths in B.",
        table("B1 specification|" + "|".join(label(*k) for k in MODES), changes),
        f"The recent-history step increases loss in both Mode B runs. The participation and joint estimates subsequently recover part of that increase. At T−90 the final time allocation reduces boundary MAE from {fmt(d.fam.loc['B',90,d.step[-2]].boundary)} to {fmt(r.boundary)} MW. Across all seven specifications, mean Mode B peak loss falls by {fmt(first.loss_mw-r.loss_mw)} MW at this lead.",
        evidence("bridge", "fleet", "steps", "water"),
    ]


def family_text(d):
    f = d.fam
    b, r = f.loc["B", 90, B0], f.loc["B", 90, B1]
    recs = [
        d.fam.loc[m, 1, "C1_residual"].loss_mw - d.fam.loc[m, 1, "C1_structural"].loss_mw for m in ("A", "B")
    ]
    scores = []
    for key in d.pairs:
        m, lead_days, route = key
        v = f.loc[key]
        scores.append([label(m, lead_days), route, *[fmt(v[k]) for k in ["loss_mw", *KEYS]]])
    donors = []
    for m, lead_days in MODES:
        row = d.fam.loc[m, lead_days, "B2_hybrid"]
        donors.append(
            [
                label(m, lead_days),
                fmt(row.unique_donors),
                fmt(row.n_eff),
                pct(row.max_share),
                fmt(row.HHI, 4),
                fmt(row.fallback_count, 0),
            ]
        )
    return [
        section(4),
        "The structural C1 model pools information across related units and shifts prices with eligible fuel and hydro assumptions. Its optional residual model uses earlier out-of-fold errors. The B2 hybrid draws a common historical day for dispatchable units. Its B3 variant replaces the coal allocation in the solar block with a seasonal allocation.",
        "Solar-trough error covers submitted offers from 09:00 to 16:00 at −A$50, −A$15 and A$0/MWh. The large-scale generation certificate (LGC) measure scores renewable MW offered near the certificate price. The continuous ranked probability score (CRPS) measures the raw distribution across all hours and price knots. A single conditional path reduces CRPS to absolute error.",
        chart(3),
        f"The Mode B T−90 solar error rises from {fmt(b.solar)} to {fmt(r.solar)} MW with B1_v25. The −A$50 error falls by {fmt(b.q_neg50-r.q_neg50)} MW, while −A$15 and A$0 rise by {fmt(r.q_neg15-b.q_neg15)} and {fmt(r.q_0-b.q_0)} MW. Each solar knot receives its own guardrail because improvements at one price can conceal deterioration at another.",
        f"At T−1, adding C1 residuals changes mean peak loss by {signed(recs[0])} MW in A and {signed(recs[1])} MW in B. The additional correction helps when future fundamentals are observed. It hurts on the historical driver draws. The residual remains an opt-in diagnostic. T−90 abstains for insufficient history.",
        "### Paired model scores in MW",
        table("Run|Model|Loss|Evening|Tightest|Solar|−$50|−$15|$0|LGC|CRPS", scores),
        f"B2_hybrid_B3 records a better T−1 Mode B CRPS than B1_v25, {fmt(f.loc['B',1,'B2_hybrid_B3'].crps)} against {fmt(f.loc['B',1,B1].crps)} MW. Its corresponding peak loss is {fmt(f.loc['B',1,'B2_hybrid_B3'].loss_mw)} against {fmt(f.loc['B',1,B1].loss_mw)} MW. The selection rule evaluates both point and distributional performance alongside events.",
        "### Common B2 donor support",
        table("Run|Unique dates|Effective dates|Largest weight|Concentration (HHI)|Donor fallbacks", donors),
        "Each entry averages quarterly fleet-level audits. The same donor dates support both hybrid variants. Effective dates equal the reciprocal of the sum of squared donor weights within an audit. Zero failed date matches can coexist with entity-level seasonal substitutions. The audit does not count its repeated regional copies as new donors.",
        evidence("family", "roll", "residual", "gates"),
    ]


def boundary_text(d):
    rows, decomp = [], []
    for basis in (LEG, COR):
        for reg in d.qregions:
            r = d.scores_key.loc[basis, reg]
            rows.append(
                (
                    basis,
                    reg,
                    r.v1_route,
                    r.v25_route,
                    fmt(r.v1_mae_mw, 3),
                    fmt(r.v25_mae_mw, 3),
                    fmt(r.v25_mae_mw - r.v1_mae_mw, 3),
                    "−" + fmt(r.reduction_pct) + "%",
                )
            )
            for model in ("v1", "v25_lean"):
                x = d.split.loc[basis, reg, model]
                decomp.append(
                    (
                        basis,
                        reg,
                        model,
                        signed(x.symmetric_capacity_mw),
                        signed(x.symmetric_share_mw),
                        signed(x.delta_q_mw),
                    )
                )
    q = d.q3
    x, y = (d.split.loc[COR, "NSW1", m] for m in ("v1", "v25_lean"))
    return [
        section(5),
        f"The fits, route maps, {int(r.paths)} common donor paths and forecasts were sealed before opening the two outcome panels. The quarter was previously inspected and remained excluded from fitting, route choice, calibration and tuning. This is an evaluation-only check of the June boundary. It cannot establish a genuine T−1 or T−90 forecast.",
        f"Each region supplies {int(r.days)} days and {int(r.evening_hourly_slots)} hourly observations in the 16:00–21:00 block. The calculation sums concurrent entities within each path, takes the path median, then compares the daily block with offers at A$0, A$100 and A$300/MWh. The frozen hourly aggregation order and single-precision regional means reproduce the legacy reference. {q['er_b02']}",
        table("Target|Region|Frozen route|New route|Frozen MW|Updated MW|Δ MAE MW|Δ MAE", rows),
        "### Separating capacity from the offered share",
        "Write depth as capacity A times the share s offered below the threshold. Subscripts f and y denote forecast and observation. The symmetric capacity term is (Af − Ay) × (sf + sy) / 2. The share term is (sf − sy) × (Af + Ay) / 2. Each averages the two possible orders of substitution. A zero-capacity unit receives zero share, with entries and exits retained separately.",
        "The two terms sum to signed forecast minus observed depth. The calculation uses full-precision entity means over paths, days and price knots. Taking a median and an absolute value is nonlinear, so these components cannot be allocated directly to the MAE reduction.",
        table("Target|Region|Fit|Capacity MW|Share MW|Signed error MW", decomp),
        f"In NSW1 the corrected capacity shortfall narrows by {fmt(y.symmetric_capacity_mw-x.symmetric_capacity_mw)} MW. The positive share offset also shrinks, from {signed(x.symmetric_share_mw)} to {signed(y.symmetric_share_mw)} MW. The maximum reported entity identity error across the diagnostic is {sci(q['max_identity_error_mw'],3)} MW. Displayed components can differ by rounding.",
        evidence("q3", "scores", "parts", "phase"),
    ]


def risk_text(d):
    rows, summary, weak = [], [], []
    for m, lead_days in MODES:
        for model in (B0, B1):
            for w in d.windows:
                r = d.event[m, lead_days, model, w]
                rows.append(
                    [
                        label(m, lead_days),
                        model,
                        w.replace("-", "–"),
                        fmt(r["observed"], 0),
                        fmt(r["expected"]),
                        *(fmt(r[k], 0) for k in ["hits", "misses", "false_alarms"]),
                        pct(r["recall"]),
                        pct(r["precision"]),
                        fmt(r["brier"], 4),
                    ]
                )
        b, u = [d.fam.loc[m, lead_days, k] for k in (B0, B1)]
        summary.append(
            [
                label(m, lead_days),
                fmt(d.hist[m, lead_days][0], 0),
                fmt(d.hist[m, lead_days][1], 1),
                fmt(u.full_observed, 0),
                arrow(b.full_expected, u.full_expected),
                arrow(b.full_hits, u.full_hits, 0),
                arrow(b.full_false_alarms, u.full_false_alarms, 0),
            ]
        )
        if m == "B":
            weak.append(
                f"T−{lead_days} caught {int(u.boundary_hits)} of {int(u.boundary_observed)} ({pct(u.boundary_recall)})"
            )
    v = [d.fam.loc["B", lead_days, B1] for lead_days in d.leads]
    overlap = v[0].boundary_observed + v[0].evening_observed - v[0].full_observed
    return [
        section(6),
        f"Each day is tight if local resource-limited offers at A$300/MWh fall below demand in any half-hour of the selected window. Expected counts sum raw path probabilities. An alarm requires probability at least {d.protocol['alarm']}. Recall counts the share of observed events detected. Precision counts the share of alarms that were correct.",
        f"> Weak Mode B recall at 15:00–16:00 is the central risk. {weak[0]}. {weak[1]}. The corresponding 16:00–21:00 recalls were {pct(v[0].evening_recall)} and {pct(v[1].evening_recall)}. A lower false-alarm count therefore offers little reassurance about the opening hour.",
        chart(4),
        "### Full 15:00–21:00 window",
        "The frozen v1 columns use the historical transfer screen. Expected v1 counts equal observed v1 counts plus the published count bias. All arrows compare B1_legacy with B1_v25 on the same corrected local labels. Comparing a transfer-screen count directly with a local count would confound the change of model and the change of event.",
        table(
            "Run|v1 observed|v1 expected|Local observed|Local expected|Local hits|Local false alarms", summary
        ),
        f"The subwindows overlap on {fmt(overlap,0)} observed region-days. Their counts cannot be added. Mode B still overstates the full-window expectation by {fmt(v[0].full_count_bias)} days at T−90 and {fmt(v[1].full_count_bias)} at T−1. Expected totals can exceed observed days even when most opening-hour events are missed at a fixed threshold.",
        "### Counts and rates by window",
        table("Run|Model|NEM window|Observed|Expected|Hits|Missed|False alarms|Recall|Precision|Brier", rows),
        f"Probability accuracy is measured with the mean squared gap between the raw probability and the event indicator (Brier score). Lower is better. The test holds the threshold fixed. It uses neither outer outcomes for tuning nor marginal interval adjustments for event probabilities. The full-window mean absolute count bias per region-quarter is {fmt(v[0].full_mae_days)} days at T−90 and {fmt(v[1].full_mae_days)} at T−1.",
        evidence("events", "steps", "family", "audit", "old"),
    ]


def calibration_text(d):
    def coverage_row(name, row):
        return [
            name,
            pct(row.coverage80),
            fmt(row.width80),
            fmt(row.crps),
            pct(row.calibrated_coverage80),
            fmt(row.calibrated_width80),
        ]

    rows, regional, conv = [], [], []
    for lead_days in d.leads:
        for st, name in [
            ("published", "v1 · 5 daily"),
            ("all_donors", "35 enumerated · stale"),
            ("corrected_refit", "5 daily · stale"),
            ("dated_daily", "5 daily · dated"),
            ("coherent_stale", "50 coherent · stale"),
            ("coherent_dated", "50 coherent · dated"),
            ("b1_step_7", "B1_v25 · λ 0"),
        ]:
            rows.append(coverage_row(f"T−{lead_days} · " + name, d.w.loc["B", lead_days, st]))
        if lead_days == 1:
            for w in d.lambdas[1:]:
                rows.append(coverage_row(f"T−{lead_days} · B1_v25 · λ {w:.1f}", d.cal[w]))
    for reg in d.regions:
        x, y = [d.regunc.loc[lead_days, 0, reg] for lead_days in d.leads]
        regional.append(
            (
                reg,
                pct(x.coverage80),
                pct(y.coverage80),
                pct(y.calibrated_coverage80),
                fmt(y.width80),
                fmt(y.calibrated_width80),
                fmt(y.interval_score80),
                fmt(y.calibrated_interval_score80),
            )
        )
    for v in d.pil.itertuples():
        conv.append(
            (
                v.law,
                v.paths,
                pct(v.coverage80),
                signed(v.coverage_change_pp, 3),
                fmt(v.crps),
                fmt(v.full_expected / len(d.regions), 3),
                fmt(v.max_abs_region_days_change, 3),
                "Base" if pd.isna(v.passes_mc_tolerance) else "Pass" if v.passes_mc_tolerance else "Unstable",
            )
        )
    a, b, c = d.cal.values()
    o = d.w.loc["B", 90, "published"]
    p = frame(d.pil, law="coherent").iloc[-2:]
    low = d.regunc.loc[1, 0, "TAS1"]
    return [
        section(7),
        f"An 80% interval spans the 10th to the 90th percentile of depth for each hour and price knot. The frozen Mode B paths cover {pct(o.coverage80)} at T−90 and {pct(d.w.loc['B',1,'published'].coverage80)} at T−1. Enumerating all {d.protocol['laws']['enumerated']} donor dates removes sampling noise within a day. The enumeration has no coherent ordering across days, so its multi-day count quantiles have no path interpretation.",
        "The coherent law draws consecutive three-to-five-day blocks with matching weekday classes. It changes the dependence structure as well as the path count. The following comparisons retain the stale-fleet controls so that extra dispersion from a different driver law remains distinguishable from changes in capacity.",
        chart(5),
        "### Raw paths and origin-only marginal calibration",
        "The out-of-fold (OOF) method adds historical errors to the allocation shares that are free to vary, while keeping the shares feasible. The free-simplex innovation weight λ sets the scale of that change. A zero weight leaves the path centre unchanged. Each nonzero weight changes the raw distribution and can change CRPS.",
        table("Lead and construction|Raw cover|Width MW|Raw CRPS MW|Adjusted cover|Adjusted width MW", rows),
        f"For T−1, {d.cal_days} later calibration days precede each outer origin. The marginal conformal adjustment uses a scaled error score from the same model, lead, path count, driver law and innovation weight. It adjusts endpoints while preserving the median. Pooled cells supply a fallback when a detailed cell has insufficient dates. The adjustment leaves the underlying paths, CRPS, alarm probabilities and promotion test unchanged.",
        f"With λ at zero, mean width rises from {fmt(a.width80)} to {fmt(a.calibrated_width80)} MW as coverage moves from {pct(a.coverage80)} to {pct(a.calibrated_coverage80)}. With λ at {d.lambdas[-1]:.1f}, adjusted coverage reaches {pct(c.calibrated_coverage80)} at {fmt(c.calibrated_width80)} MW. Raw CRPS deteriorates from {fmt(a.crps)} to {fmt(c.crps)} MW. The mean widening conceals {len(d.narrowed)} region-quarter cells with narrower bands at the highest weight.",
        f"> T−90 abstained from C1 residuals, learned error innovations and marginal calibration. After lead embargoes, the three origins retained {' / '.join(map(str,d.splits[90]))} initial training days against a minimum of {d.required}. T−1 retained {' / '.join(map(str,d.splits[1]))}. An unavailable result is marked n/a and carries no score.",
        "### B1_v25 by region, λ at zero",
        table(
            "Region|T−90 raw|T−1 raw|T−1 adjusted|Raw width MW|Adj. width MW|Raw interval score|Adj. score",
            regional,
        ),
        f"The interval score charges both width and misses beyond the band. TAS1 starts at {pct(low.coverage80)} T−1 coverage and reaches {pct(low.calibrated_coverage80)} after adjustment. Its mean width reaches {fmt(low.calibrated_width80)} MW. These are marginal hourly results. They provide no joint coverage guarantee across hours or regions.",
        "### Path convergence in April to June 2026",
        table("T−90 law|Paths|Coverage|Δ pp|CRPS MW|Tight days per region|Max abs. Δ days|Stability", conv),
        f"The pilot reuses nested prefixes within each sampling law. It permits a coverage move of at most two percentage points and at most one expected tight day in any region. The coherent run moves by up to {fmt(p.iloc[0].max_abs_region_days_change,3)} days from {int(p.iloc[0].from_paths)} to {int(p.iloc[0].paths)} paths, then {fmt(p.iloc[1].max_abs_region_days_change,3)} days at {int(p.iloc[1].paths)}. Even the last run covers only {pct(p.iloc[1].coverage80)}. Stability here measures Monte Carlo variation over one quarter.",
        evidence("interval", "regional", "pilot", "water"),
    ]


def scenario_text(d):
    f, c = d.forward, d.forward["checks"]
    s, gas = f["shapley"], d.stress["gas_by_region_aud_gj"]
    p = d.protocol["forward"]
    regions = []
    for reg in d.regions:
        a, b = [d.reg.loc[scenario, reg] for scenario in ("reference", "stress")]
        z = d.delta.loc[reg]
        regions.append(
            (
                reg,
                fmt(a.mean_mw),
                fmt(b.mean_mw),
                signed(z.mean_mw, 3),
                fmt(a.tight_days, 3),
                fmt(b.tight_days, 3),
                signed(z.tight_days, 3),
            )
        )
    attrs = []
    for key, name in PILLARS.items():
        attrs.append(
            [
                name,
                *[
                    signed(d.sh.loc[metric, "NSW1", key].effect, 4)
                    for metric in ("mean_depth_mw", "tight_days")
                ],
            ]
        )
    nsw = d.delta.loc["NSW1"]
    attrs.append(["Stress less reference", signed(nsw.mean_mw, 4), signed(nsw.tight_days, 4)])
    ns = daily_rows(d)
    on = ns[ns.er01_outage]
    rec = ns[ns.er01_recovery].iloc[0]
    gap = shap_values(d)
    return [
        section(8),
        f"The reference and stress cases use the same {f['n_paths']} weather and forced-outage paths over {f['days']} days. The reference starts from the end-June registered fleet and excludes unsupported cold starts. It is an illustrative seasonal scenario. The output is the daily mean of resource-limited A$300 depth over the twelve simultaneous half-hours from 15:00 to 21:00, with renewable offers capped once at available resource.",
        f"The stress case removes {format_mw(c['recovered_planned_mw'])} of planned ER01 capacity from {span(d.start.isoformat())} through {span(d.end.isoformat())}, inclusive. Across the same {d.days_off} days, temperature increases by +{p['heat_c']}°C in {', '.join(p['heat_regions'])}. VIC1 and TAS1 receive no heat shock. NSW1 mean depth falls by {fmt(-on.delta_mw.mean())} MW during the window. The quarter average includes the unaffected days.",
        f"On {span(d.recovery.isoformat())} the planned schedule returns to {format_mw(c['recovered_planned_mw'])}. All {c['recovery_matching_paths']} paired paths recover the reference forced state. Only {c['recovery_nonzero_forced_state_paths']} have nonzero availability, leaving a mean of {fmt(rec.stress_er01_after_forced_mean_mw,1)} MW after forced outages.",
        chart(6),
        "### Regional depth and expected local tight days",
        table("Region|Reference MW|Stress MW|Δ MW|Reference days|Stress days|Δ days", regions),
        f"QLD1 gas is {aud(gas['QLD1'])}/GJ and the supplied NSW1, VIC1 and SA1 quotes are {aud(gas['NSW1'])}/GJ throughout the quarter. TAS1 retains the scalar proxy. B1 does not reprice thermal bids with gas, so these gas changes have no thermal offer effect. The LGC assumption is {aud(d.stress['lgc_aud_mwh'])}/MWh. Exposed capacity in the input audit does not measure the change in stack depth.",
        f"SA1 gains {fmt(d.delta.loc['SA1'].mean_mw)} MW of average depth while expected tight days rise by {fmt(d.delta.loc['SA1'].tight_days,3)}. The screen compares supply and requirement at each half-hour. Higher average offers can coexist with a larger deficit in the tightest periods. These results do not measure unserved energy or imply a price outcome.",
        "### Exact attribution for NSW1 at A$300/MWh",
        f"The calculation averages each group’s incremental effect over all orders of entry. It uses all {s['subset_count']} subsets of {len(s['pillars'])} groups and {s['distinct_packs']} distinct input packs because the network and hydro or portfolio assumptions do not change. The outage and heat windows coincide by design. Separate subset runs identify the modelled contribution of each.",
        table("Assumption group|Δ mean MW|Δ expected days", attrs),
        f"The NSW1 outage and fleet term is {signed(gap[0],3)} MW. Weather and demand return {signed(gap[1],3)} MW of depth. Together the groups account for {signed(nsw.mean_mw,3)} MW. Maximum additivity errors across the supplied regions and prices were {sci(s['mean_depth_mw']['max_error'])} MW and {sci(s['tight_days']['max_error'])} days.",
        f"The scenario setting was include_lp_dispatch={d.protocol['include_lp_dispatch']}. The calculation used a local algebraic margin and recorded {d.lp} LP or HiGHS calls. The T−90 pilot’s variability at the same path count warrants care with small event differences.",
        evidence("forward", "daily", "region", "shap", "subsets", "levers"),
    ]


def format_mw(value):
    return fmt(value, 0) + " MW"


def methods_text(d):
    v, c = d.verify, d.campaign
    s = v["measured_storage"]
    tests = v["test_results"]
    wb = v["workbook_diagnostic"]
    routes, digests, scores = [], [], []
    for dec in d.gates["decisions"]:
        routes.append(
            (
                dec["region"],
                "T−" + str(dec["lead"]),
                ", ".join(dec["point_winners"]) or "None",
                ", ".join(dec["accepted"]) or "None",
                dec["route"],
                str(dec["promoted"]),
            )
        )
    for r in v["evidence"]["bundle_digests"]:
        digests.append((f"T−{r['lead']}", "Boundary" if r["lead"] == 1 else "Scenario", r["sha256"]))
    for name, label_text in [("bidstack", "Bid stack"), ("repository", "Repository")]:
        run = tests[name]
        scores.append(
            (
                label_text,
                f"{run['passed']}/{run['tests']}",
                run["failures"],
                run["errors"],
                run["failed_cases"][0]["test"].split("::")[-1],
            )
        )
    schedules = []
    for q in d.quarters:
        for lead_days in d.leads:
            z = c["chronological_splits"][q + "_" + str(lead_days)]
            fold = next(o for o in c["outer_folds"] if o["quarter"] == q and o["lead_days"] == lead_days)
            schedules.append(
                [
                    f"{q} · T−{lead_days}",
                    span(fold["origin"]),
                    z["initial_training_days"],
                    *[" to ".join(span(k) for k in z[x]) for x in ["selection", "calibration", "alerts"]],
                ]
            )
    return [
        section(9),
        "### Calendar, target and sampling",
        f"Stage A uses {fmt(d.audit['stage_a']['matched_native_energy_rows_before_clipping'],0)} matched five-minute energy rows before calendar clipping. The first target starts at {d.audit['stage_a']['first_target_start_nem']} and the last at {d.audit['stage_a']['last_target_start_nem']} in fixed NEM time. This bid-stack study labels half-hours by their starts. It keeps the first trading-day edge and native gaps unfilled. The paired comparison holds keys and non-price fields fixed.",
        "The outer tests cover October to December 2025, January to March 2026 and April to June 2026. The earlier diagnostic quarter is excluded. Mode A conditions on realised demand, renewable resource, fuel inputs and capacity ceilings. Mode B uses archived driver draws and a retrospective fleet. Neither has a complete issue, publication and receipt record. There is no receipt-verified Mode C evaluation.",
        f"The tightest score selects the actual minimum A$300 local margin from the twelve half-hours starting at 15:00. All minima tied within 1e−9 MW share the day’s weight. The score at those times averages absolute price-knot errors at A$0, A$100 and A$300. Point scores weight region-quarters equally. Event counts pool individual days. Hourly distribution measures cover {len(d.protocol['knots'])} knots. Rolling draws use seed {c['seeds']['rolling']}, and the final fit and forward simulations use seed {c['seeds']['fit']}.",
        "### Chronological partitions",
        "Training history ends before the applicable origin. The selection, calibration and alert windows follow in order, separated by lead embargoes. A listed window does not establish eligibility when initial history is too short. The event threshold stays fixed.",
        table("Quarter and lead|Outer origin|Initial days|Selection|Calibration|Alert window", schedules),
        "### Why B1_v25 fills every research slot",
        f"The selectable run uses corrected Mode B observations, {d.gates['paths']} coherent paths, dated capacity and zero added error. C1_structural, B2_hybrid and B2_hybrid_B3 must improve on both B1_legacy and B1_v25 on identical rows. Mean peak loss must improve by more than 1% and the paired upper bound must be negative. Each guarded error, including each solar knot and CRPS, may deteriorate by at most 2%.",
        "The event checks apply separately to 15:00–16:00 and 16:00–21:00. Each requires adequate positive and negative examples, no increase in false alarms or Brier score, and no fall in recall or precision. The combined window is a separate diagnostic. Raw 80% coverage must lie within 72–88% at the region, lead and pooled levels. Post-processing cannot satisfy this test. Among qualifying routes, mean peak loss determines the choice.",
        table("Region|Lead|Point checks passed|All checks passed|Fallback|Promoted", routes),
        f"Only the SA1 T−1 hybrids passed the point checks. Both missed the event and raw coverage requirements. B1_v25 is the preassigned fallback and its use conveys no individual gate pass. The {len(d.quarters)} quarters were previously inspected. The smallest one-sided sign-test probability is {d.gates['multiplicity']['minimum_unadjusted_p']} before Holm adjustment. Resampling and leave-one-quarter-out comparisons are descriptive.",
        f"The fits use corrected history through {span(d.bundle['train_last'])} at an origin of {span(d.bundle['origin'])}. Both route maps have promoted={d.bundle['promoted']}. The sealed Q3 outcomes are absent from the fits. The full model SHA-256 digests follow.",
        table("Lead|Research use|Bundle SHA-256", digests),
        "### Limits on interpretation",
        "The local screen subtracts requirement from resource-limited offers in the same region. It omits transfers, state of charge (SoC), storage energy feasibility, economic dispatch and frequency control ancillary services (FCAS). AEMO interconnector limits are dispatch-solution outputs. They do not measure maximum secure physical transfer capability.",
        "The dated fleet uses historical operating support as a research proxy. Asset entry dates, controller changes and unknown activity can alter regional membership. Registration alone supplies no operating evidence. The forward run starts from registered MW with common forced states and excludes unsupported cold starts. CAPBES1 enters once.",
        table("Unit or station|Registered MW|Supported MW", d.capacity),
        "Without a dated coal regime the structural adjustment assigns zero coal prior exposure. The Eraring FY27 assumption disclosed in April 2026 remains quarantined from historical fits. The forward outage is a scenario input. Gas-insensitive B1 routes cannot support an inference about market-wide fuel sensitivity.",
        f"Unresolved v1 dense.py byte drift limits replication to the verified published reductions. The fit code and data dependencies are identified by their recorded hashes. The historical record includes uncommitted work. Its execution and verification checkouts differ, with the reconciliation retained in the verification record. The largest recorded within-block lift discrepancy was {sci(d.roll.max_block_mean_error_mw.max(),2)} MW.",
        "### Verification and storage at the Wave 3 seal",
        table("Archived suite|Passed|Failures|Errors|Sole failing case", scores),
        f"The pre-existing failure is a byte comparison on the frozen offline workbook. Its {wb['crlf_count']} CRLF sequences explain the mismatch. In-memory LF normalisation reproduced the archived digest. The workbook remained unchanged. The campaign’s rolling, selection, boundary, scenario and attribution calls recorded {d.lp} LP or HiGHS invocations. Separate repository regression tests exercise legacy solver code.",
        f"At verification, the two data roots plus the lean execution and report roots occupied {fmt(s['requested_bytes'],0)} bytes ({fmt(s['requested_bytes']/1e6)} MB). Counting both data roots and the entire execution and reports trees gave {fmt(s['broad_bytes'],0)} bytes ({fmt(s['broad_bytes']/1e9)} GB). These decimal figures precede this edition. The report manifest records the new resting inventory against the {fmt(s['ceiling_bytes'],0)}-byte ceiling.",
        evidence("campaign", "gates", "bundle", "verify"),
    ]


def report_markdown(d):
    chunks = []
    for part in (
        intro_text,
        migration_text,
        waterfall_text,
        family_text,
        boundary_text,
        risk_text,
        calibration_text,
        scenario_text,
        methods_text,
    ):
        chunks.extend(part(d))
    chunks.extend(
        [
            section(10),
            f"The source register contains {len(SOURCES)} local evidence files. The paired target audit was prepared on {span(d.audit['created_utc'])} and the campaign verification was sealed on {span(d.verify['verified_at_utc'])}. The register preserves the original CSV and JSON bytes. The HTML edition embeds each file for offline use.",
            table(
                "Source collection|Evidence|Format|Bytes|SHA-256 prefix",
                [
                    [
                        "Frozen v1"
                        if k in ("old", "phase")
                        else "Wave 1A"
                        if k in ("audit", "migration")
                        else "Wave 3",
                        ref(k),
                        path.suffix[1:].upper(),
                        fmt(d.inputs[rel(path)]["bytes"], 0),
                        d.inputs[rel(path)]["sha256"][:12],
                    ]
                    for k, path in PATHS.items()
                ],
            ),
            "The conclusions apply to the archived conditional experiments and the stated scenario only. Further validation requires independently received vintages and new outcomes kept outside model selection.",
        ]
    )
    raw = "\n\n".join(chunks) + "\n"
    require(
        "—" not in raw
        and ";" not in raw
        and "nan%" not in raw.lower()
        and all(
            ("./" not in name or "../../" in name) and (OUT / name).resolve().is_file()
            for name in re.findall(r"\]\(([^)]+)\)", raw)
        ),
        "Markdown prose and links",
    )
    require(raw.count("![") == len(PNGS) and raw.count("\n## ") == len(SECTIONS), "sections and PNGs")
    return raw


def lint():
    result = subprocess.run(
        [sys.executable, "-B", str(LINT), rel(MD), "--strict-emdash", "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    require(result.returncode == 0, "strict prose lint " + result.stdout + result.stderr)
    report = json.loads(result.stdout)
    require(report["status"] == "passed" and not report["warnings"], "strict lint")
    print("Prose lint", report["status"], "with", report["total_emdash"], "em dashes", flush=True)
    return report


# Compact vector-only executive view. One coordinate space per panel keeps text sharp.
class Vector:
    def __init__(self, title, h=190):
        self.parts = [
            f'<svg role="img" aria-label="{escape(title)}" viewBox="0 0 510 {h}" '
            f'xmlns="http://www.w3.org/2000/svg"><title>{escape(title)}</title>'
        ]

    def text(self, x, y, value, size=11, color=GRAY, weight=400, anchor="start"):
        if anchor == "start":
            x = max(x, 2)
        self.parts.append(
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" fill="{color}" '
            f'font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>'
        )

    def rect(self, x, y, w, h, color, r=0):
        self.parts.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{color}"/>'
        )

    def path(self, points, color, width=1, dash=""):
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        self.parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash_attr}/>'
        )

    def finish(self):
        return "".join(self.parts) + "</svg>"


def exec_bridge(d):
    v = Vector("Mode B hourly evening MAE waterfall, in MW")
    xs = np.linspace(90, 482, 8)
    for i, lead in enumerate(d.leads):
        vals = bridge_values(d, lead)
        top, base = 19 + 83 * i, 75 + 83 * i

        def scale(value):
            return base - (value - 600) / (max(vals) - 600) * (base - top)

        v.text(0, top + 18, f"T−{lead}", 13, INK, 700)
        v.text(0, top + 36, "−" + pct(gain(vals[0], vals[-1]), 1), 12, YES, 700)
        v.path([(66, base), (505, base)], LIGHT)
        for h, (x, value) in enumerate(zip(xs, vals + [vals[-1]])):
            total = h in (0, len(vals))
            prev = base if total else scale(vals[h - 1])
            y = scale(value)
            v.rect(
                x - 16,
                min(y, prev),
                32,
                max(1.7, abs(y - prev)),
                (INK if not h else YES) if total else "#489b91",
                1,
            )
            if h < len(vals):
                v.path([(x + 16, y), (xs[h + 1] - 16, y)], "#87a0a8", 1.1, "3 2")
            v.text(
                x,
                min(prev, y) - 5,
                fmt(value, 1) if total else signed(value - vals[h - 1], 1),
                11.6,
                INK if total else YES,
                700 if total else 600,
                "middle",
            )
    for x, name in zip(xs, ["v1", "Refit", "Labels", "Refit v2", "Fleet", "Paths", "B1", "v25"]):
        v.text(x, 175, name, 10.8, GRAY, 500, "middle")
    return v.finish()


def exec_q3(d):
    v = Vector("Sealed Q3 2026 daily block MAE under corrected targets")
    for x, color, name in [(0, BLUE, "Frozen route"), (114, YES, "v25 route")]:
        v.rect(x, 6, 10, 8, color, 1)
        v.text(x + 15, 14, name, 11, GRAY, 600)
    v.text(508, 14, "Change", 11, GRAY, 600, "end")
    max_mw = np.max(q3_pairs(d))
    for i, reg in enumerate(d.qregions):
        row = d.scores_key.loc[COR, reg]
        y = 29 + i * 63
        v.text(0, y + 23, reg, 13, INK, 700)
        for j, (m, color) in enumerate([(row.v1_mae_mw, BLUE), (row.v25_mae_mw, YES)]):
            w = 280 * m / max_mw
            v.rect(55, y + j * 21, w, 14, color, 2)
            v.text(61 + w, y + j * 21 + 11.5, fmt(m, 1), 11.6, INK, 600)
        v.text(508, y + 23, "−" + fmt(row.reduction_pct, 1) + "%", 18, YES, 700, "end")
        v.path([(0, y + 48), (509, y + 48)], LIGHT)
    v.text(0, 159, "Legacy target basis", 11.5, INK, 600)
    for i, reg in enumerate(d.qregions):
        v.text(
            190 + i * 177,
            159,
            reg + "   −" + fmt(d.scores_key.loc[LEG, reg].reduction_pct) + "%",
            11.5,
            GRAY,
            600,
        )
    v.text(0, 179, "Previously inspected quarter. No fitting, selection or tuning.", 11.4, GRAY)
    return v.finish()


def exec_intervals(d):
    v = Vector("T−1 interval coverage by construction and region. T−90 calibration abstained.", 194)
    v.text(0, 12, "T−1  /  construction", 11.5, INK, 700)
    v.text(267, 12, "T−1  /  λ 0", 11.5, INK, 700)
    v.rect(348, 4, 9, 8, BLUE, 1)
    v.text(361, 12, "Raw", 10.7, GRAY, 600)
    v.rect(411, 4, 9, 8, YES, 1)
    v.text(424, 12, "Adjusted", 10.7, GRAY, 600)
    v.path([(247, 0), (247, 161)], LIGHT)
    values = ladder(d, 1)
    names = [
        "v1 · 5 paths",
        "35 donors",
        "50 dated",
        "B1 v25 raw",
        "OOF · 0.5",
        "OOF · 1",
        "Adj. · 0",
        "Adj. · 1",
    ]
    for i, (name, val) in enumerate(zip(names, values[:7] + values[-1:])):
        y = 24 + i * 17.8
        v.text(0, y + 8.6, name, 11.1, GRAY)
        v.rect(81, y, 111, 9, "#eef3f6", 1)
        v.rect(81, y, 111 * val / 80, 9, BLUE if i < 4 else PURPLE if i < 6 else YES, 1)
        v.text(232, y + 8.7, fmt(val, 1) + "%", 10.9, INK, 600, "end")
    for i, reg in enumerate(d.regions):
        row = d.regunc.loc[1, 0, reg]
        y = 23 + 28.2 * i
        v.text(267, y + 13, reg, 11.7, INK, 600)
        for j, (value, col) in enumerate(((row.coverage80, BLUE), (row.calibrated_coverage80, YES))):
            v.rect(311, y + 10 * j, value / 0.8 * 107, 7.3, col, 1)
        v.text(
            508,
            y + 13,
            fmt(row.coverage80 * 100, 1) + " → " + fmt(row.calibrated_coverage80 * 100, 1) + "%",
            11.1,
            INK,
            600,
            "end",
        )
    for x in (192, 418):
        v.path([(x, 21), (x, 159)], "#91a9b7", 1, "2 3")
    v.path([(0, 168), (509, 168)], LIGHT)
    v.text(0, 185, "T−90 abstained", 11.5, AMBER, 700)
    v.text(
        102,
        185,
        " / ".join(map(str, d.splits[90])) + f" initial days, below the {d.required}-day minimum.",
        11.5,
        GRAY,
    )
    return v.finish()


def exec_scenario(d):
    v = Vector("NSW1 daily resource-limited mean offers, ER01 outage and exact Shapley contributions", 194)
    z = daily_rows(d)
    xs = np.linspace(46, 501, len(z))
    lo = 250 * math.floor(z.stress_mean_mw.min() / 250)
    hi = 250 * math.ceil(z.reference_mean_mw.max() / 250)

    def scale(num):
        return 92 - (num - lo) / (hi - lo) * 67

    start = xs[z.er01_outage.idxmax()]
    stop = xs[z.er01_recovery.idxmax()]
    v.rect(start, 19, stop - start, 77, "#fff0df")
    for y in (lo, (lo + hi) / 2, hi):
        v.path([(46, scale(y)), (501, scale(y))], LIGHT, 0.9)
        v.text(40, scale(y) + 3.7, fmt(y, 0), 10.8, GRAY, 400, "end")
    v.path(zip(xs, scale(z.reference_mean_mw)), BLUE, 2.2)
    v.path(zip(xs, scale(z.stress_mean_mw)), YES, 2, "4 3")
    v.path([(stop, 18), (stop, 96)], AMBER, 1, "2 2")
    for x, text, color in [(0, "Reference", BLUE), (90, "Stress", YES)]:
        v.path([(x + 1, 8), (x + 14, 8)], color, 2.4, "4 2" if color == YES else "")
        v.text(x + 19, 12, text, 10.8, color, 600)
    v.text((start + stop) / 2, 12, f"ER01 · {d.days_off} days", 11.2, AMBER, 700, "middle")
    v.text(508, 12, f"{d.recovery.day} {d.recovery:%b}   /   capacity returns", 11.1, INK, 600, "end")
    ticks = [
        (xs[0], date.fromisoformat(str(z.date_nem.iloc[0])[:10]), "start"),
        (start, d.start, "middle"),
        (stop, d.recovery, "middle"),
        (xs[-1], date.fromisoformat(str(z.date_nem.iloc[-1])[:10]), "end"),
    ]
    for x, t, anchor in ticks:
        v.text(x, 108, f"{t.day} {t:%b}", 10.5, GRAY, 400, anchor)
    v.path([(0, 117), (509, 117)], LIGHT)
    sh = shap_values(d)
    net = sum(sh)
    v.text(0, 136, "Exact Shapley", 12, INK, 700)
    v.text(0, 154, f"{d.forward['shapley']['subset_count']} subsets  ·  MW", 11.4, GRAY)
    v.text(0, 177, "Quarter mean", 11.4, GRAY)
    for x, label_text, amount, prev in [
        (204, "Outage / fleet", sh[0], 0),
        (334, "Heat / demand", sh[1], sh[0]),
        (459, "Net", net, 0),
    ]:

        def sy(n):
            return 128 + 25 * n / sh[0]

        y1, y2 = sy(prev), sy(prev + amount)
        v.rect(x - 30, min(y1, y2), 60, abs(y1 - y2), INK if x == 459 else AMBER if amount < 0 else YES, 1)
        if x < 459:
            v.path([(x + 30, y2), (x + (100 if x == 204 else 95), y2)], "#90a2ad", 1, "3 2")
        v.text(x, 169, signed(amount, 3), 12.1, INK, 700, "middle")
        v.text(x, 185, label_text, 10.8, GRAY, 400, "middle")
    return v.finish()


EXEC_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f1f5f7;color:#122f48;font:14px Arial,sans-serif;
font-variant-numeric:tabular-nums;text-rendering:geometricPrecision}main{width:min(1120px,calc(100% - 36px));margin:0 auto;padding:24px 0 12px}
header,.byline,footer,.topline{display:flex;align-items:center;justify-content:space-between;gap:10px}
header{align-items:end;margin:0 0 13px}h1,h2,p{margin:0}h1{font:normal 31px/1.12 Georgia,serif;
letter-spacing:-.65px}header p{margin:0 0 5px;color:#00766d;font:bold 10.5px Arial;letter-spacing:1.7px}
aside{color:#456071;text-align:right;font:12px/1.55 Arial}aside b{color:#173852}
.kpis,.grid{display:grid;gap:10px}.kpis{grid-template-columns:1fr 1fr 1.04fr 1.29fr .57fr;margin-bottom:11px}
article,section{min-width:0;background:white;border:1px solid #d6e0e5;border-radius:7px}
article{padding:11px 13px 10px;border-top:3px solid #2e668c}
article:nth-child(n+3){border-top-color:#007c70}
article b{display:block;font-size:11.6px;line-height:1.2;color:#475f70}
article strong{display:block;white-space:nowrap;font-size:21.6px;letter-spacing:-.7px;margin:6px 0 4px}
article strong i{font-weight:400;color:#71899b;font-style:normal}article small{font-size:11px;color:#52697b}
article:nth-last-child(-n+3) strong{color:#00766d}article:nth-child(4) strong{font-size:20.8px}
.grid{grid-template-columns:1fr 1fr}section{padding:15px 17px 13px}
h2{font-size:16px;font-weight:700;letter-spacing:-.3px}h2 span{font:700 11px Arial;color:#00766d;margin-right:9px}
section p{font:12px/1.35 Arial;color:#52697b;margin:4px 0 8px}svg{width:100%;display:block;font-family:Arial,sans-serif}
footer{justify-content:center;padding:12px 0 0;font-size:12.1px;color:#425c70;line-height:1.45;text-align:center}
@media(max-width:1080px){.kpis{grid-template-columns:repeat(3,1fr)}.grid{grid-template-columns:1fr}
main{width:min(780px,96%)}header{align-items:start;flex-wrap:wrap}aside{text-align:left}article strong{font-size:20px}}
@media(max-width:745px){main{width:calc(100% - 20px)}h1{font-size:26px}.kpis{grid-template-columns:1fr 1fr;gap:6px}
article{padding:9px 7px}article:nth-child(4){grid-column:1/-1;grid-row:3}article strong{font-size:clamp(14px,4.2vw,20px)}
article b{font-size:10.6px}article small{font-size:10.5px}section{padding:12px 8px}h2{font-size:15px}footer{font-size:11px}}
@media print{body{background:white}main{width:1100px;padding:0}section,article{break-inside:avoid}}
"""


def executive(d):
    a, q, cover, rec = headline(d)
    metrics = [
        (
            f"T−{lead_days} · Mode B evening MAE",
            fmt(x[0], 1) + " <i>→</i> " + fmt(x[-1], 1) + " MW",
            "Frozen v1 to B1 v25",
        )
        for lead_days, x in zip(d.leads, a)
    ]
    metrics.extend(
        [
            (
                "Q3 2026 · NSW1 / QLD1",
                "−" + fmt(q[0], 1) + "% / −" + fmt(q[1], 1) + "%",
                "Corrected daily B4 MAE",
            ),
            (
                "T−1 · 80% interval coverage",
                pct(cover[0], 1) + " <i>→</i> " + pct(cover[1], 1) + "–" + pct(cover[2], 1),
                "Frozen to marginal bands",
            ),
            ("LP calls", str(d.lp), "Campaign"),
        ]
    )
    cards = "".join(
        f"<article><b>{a}</b><strong>{b}</strong><small>{c}</small></article>" for a, b, c in metrics
    )
    plots = [
        (
            "Mode B evening MAE",
            "MW · Changes from each prior step · The vertical scale starts at 600 MW.",
            exec_bridge,
        ),
        ("Q3 2026 boundary check", "Daily B4 MAE in MW · Corrected targets · Evaluation only", exec_q3),
        (
            "Coverage at the 80% target",
            "T−1 hourly offer intervals · Dotted guides mark 80% coverage",
            exec_intervals,
        ),
        (
            "NSW1 evening depth in 2027 Q1",
            f"Daily MW at A$300/MWh · ER01 offline {d.start.day}–{d.end.day} {d.end:%B} · 15:00–21:00 NEM",
            exec_scenario,
        ),
    ]
    blocks = "".join(
        f"<section><h2><span>{i:02d}</span>{t}</h2><p>{s}</p>{fn(d)}</section>"
        for i, (t, s, fn) in enumerate(plots, 1)
    )
    footer = (
        f"Research-only · Zero LP dispatch · promoted={d.bundle['promoted']} · "
        f"Weak Mode B 15–16h recall ({pct(rec[0],1)}–{pct(rec[1],1)}) · AEMO limits are dispatch outputs"
    )
    return f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>NEM quarterly bid stack | Executive gains</title><style>{EXEC_STYLE}</style></head>
<body><main><header><div><p>NEM &nbsp; / &nbsp; QUARTERLY BID STACK &nbsp; / &nbsp; V25 LEAN</p>
<h1>Where evening offer errors fell</h1></div>
<aside><b>Rolling test &nbsp; {d.rolling_span}</b><br>Five regions &nbsp; · &nbsp; Conditional research &nbsp; · &nbsp; NEM time</aside></header>
<div class="kpis">{cards}</div><div class="grid">{blocks}</div><footer>{footer}</footer></main></body></html>"""


# Browser datasets are made from exactly the same frames as the printed exhibits.
# Each Cartesian product is small, so the browser never estimates a missing cell.
def clean_values(values):
    return [None if pd.isna(v) else v for v in values]


def spec(title, kind, categories, series, unit="MW", **options):
    traces = [dict(name=n, values=clean_values(vals), color=c) for n, vals, c in series]
    require(all(len(t["values"]) == len(categories) for t in traces), title + " trace dimensions")
    return dict(title=title, kind=kind, categories=list(categories), series=traces, unit=unit, **options)


def interactive_data(d):
    sections = []

    def add(controls, factory):
        axes = [list(x.values()) for x in controls.values()]
        records = {}
        for ids in itertools.product(*(range(len(xs)) for xs in axes)):
            note, graphs = factory(*(axes[i][j] for i, j in enumerate(ids)))
            records["/".join(map(str, ids))] = dict(note=note, graphs=graphs)
        sections.append(dict(controls={k: list(v.keys()) for k, v in controls.items()}, records=records))

    leads = {f"T−{lead_days}": lead_days for lead_days in d.leads}
    modes = {"B · Historical drivers": "B", "A · Realised inputs": "A"}
    regions = {r: r for r in d.regions}
    qs = sorted(x for x in d.years if re.fullmatch(r"FY\d+Q\d", x))
    periods = {
        f"All {d.audit['stage_a']['month_count']} months": d.period,
        "Rolling quarters": "FY26Q2-Q4",
        **{q + (" · partial" if i == 0 else ""): q for i, q in enumerate(qs)},
    }

    def migration(period):
        g = []
        for k, name in zip(LEVELS, ["Block offers", "Evening half-hours"]):
            df = d.mig.loc[(period, 300, k), :].reindex(d.regions)
            g.append(
                spec(
                    name + " · summed MW",
                    "bars",
                    d.regions,
                    [("Signed", df.signed_sum_mw, AMBER), ("Absolute", df.absolute_sum_mw, BLUE)],
                )
            )
        g.append(
            spec(
                "Full calendar · net evening change by fiscal quarter",
                "bars",
                qs,
                [("All regions", [d.mig.loc[q, 300, LEVELS[1], "ALL"].signed_sum_mw for q in qs], INK)],
                wide=True,
                highlight=period if period in qs else "",
                neutral=True,
            )
        )
        x = d.mig.loc[period, 300, LEVELS[1], "ALL"]
        return (
            f"{signed(x.signed_sum_mw,1)} MW net across evening observations. "
            f"{fmt(x.absolute_sum_mw,1)} MW in absolute moves. The first quarter starts in August. "
            f"Across the full sample the non-BDU difference peaked at {fmt(d.audit['blocks']['non_bdu_max_abs_mw'],1)} MW. "
            f"The prior T−1 screen added a tight day in {d.flip['region_id']} on {span(d.flip['calendar_date'])}.",
            g,
        )

    add({"Paired sample": periods}, migration)

    def gains(lead, basis):
        a = bridge_values(d, lead)
        name = "Legacy" if basis == LEG else "Corrected"
        g = [
            spec(
                f"T−{lead} · rolling evening MAE, MW",
                "waterfall",
                ["Frozen", "Refit", "Labels", "New fit", "Fleet", "Paths", "B1", "Final"],
                [("Evening MAE", [a[0], *np.diff(a), a[-1]], YES)],
                wide=True,
                levels=[*a, a[-1]],
            )
        ]
        q = q3_pairs(d, basis)
        g.append(
            spec(
                name + " Q3 · daily block MAE, MW",
                "bars",
                d.qregions,
                [("Frozen", q[0], BLUE), ("v25", q[1], YES)],
            )
        )
        coords = [(r, m) for r in d.qregions for m in ("v1", "v25_lean")]
        g.append(
            spec(
                name + " Q3 · signed components, MW",
                "components",
                [r + "<br>" + m.split("_")[0] for r, m in coords],
                [
                    (n, [d.split.loc[basis, r, m][k] for r, m in coords], col)
                    for n, k, col in [
                        ("Capacity", "symmetric_capacity_mw", AMBER),
                        ("Share", "symmetric_share_mw", YES),
                        ("Total", "delta_q_mw", INK),
                    ]
                ],
            )
        )
        return (
            f"T−{lead} moves from {fmt(a[0])} to {fmt(a[-1])} MW. Each floating bar starts at the previous level. "
            f"Q3 uses the sealed short-lead map on both target bases, independent of the rolling lead.",
            g,
        )

    add({"Rolling lead": leads, "Q3 labels": {"Corrected": COR, "Legacy": LEG}}, gains)

    def families(m, lead_days, reg):
        pool = "All regions" if reg is None else reg
        x = frame(d.primary, mode=m, lead=lead_days, **({"region": reg} if reg else {}))
        data = x.groupby("model")[KEYS + ["loss_mw"]].mean().reindex(MODELS)
        g = []
        for title, colnames in [
            (
                "Peak and solar loss · MW",
                [("Evening", "evening", BLUE), ("Tightest", "tightest", YES), ("Solar", "solar", AMBER)],
            ),
            (
                "Solar guardrails · MW",
                [("−$50", "q_neg50", BLUE), ("−$15", "q_neg15", PURPLE), ("$0", "q_0", YES)],
            ),
            (
                "Certificate peg and raw distribution · MW",
                [("LGC peg", "lgc", AMBER), ("CRPS", "crps", BLUE), ("Peak loss", "loss_mw", YES)],
            ),
        ]:
            g.append(
                spec(title, "dots", SHORT, [(n, data[k], col) for n, k, col in colnames], wide=len(g) == 2)
            )
        note = (
            f"{pool} · {label(m,lead_days)}. B1 mean peak loss changes from {fmt(data.loc[B0,'loss_mw'])} "
            f"to {fmt(data.loc[B1,'loss_mw'])} MW on matched rows."
        )
        note += " C1 residual abstained at T−90." if lead_days == 90 else " C1 residual is diagnostic only."
        return note, g

    add({"Mode": modes, "Lead": leads, "Region": {"All regions": None, **regions}}, families)

    def risk(m, lead_days):
        names = ["15–16 h", "16–21 h", "15–21 h"]
        runs = [(B0, "B1 legacy", BLUE), (B1, "B1 v25", YES)]

        def seq(model, metric, factor=1):
            return [d.event[m, lead_days, model, w][metric] * factor for w in d.windows]

        g = [
            spec(
                "Expected and observed region-days",
                "bars",
                names,
                [("Observed", seq(B0, "observed"), INK)] + [(n, seq(k, "expected"), c) for k, n, c in runs],
                unit="days",
            )
        ]
        for title, key in [
            ("False alarms", "false_alarms"),
            ("Recall", "recall"),
            ("Precision", "precision"),
        ]:
            rate = key != "false_alarms"
            g.append(
                spec(
                    title + (" · %" if rate else " · region-days"),
                    "bars",
                    names,
                    [(n, seq(k, key, 100 if rate else 1), c) for k, n, c in runs],
                    unit="%" if rate else "days",
                )
            )
        a, b = d.hist[m, lead_days]
        return (
            f"Local B1 v25 caught {fmt(seq(B1,'hits')[0],0)} of {fmt(seq(B1,'observed')[0],0)} opening-hour events "
            f"({pct(seq(B1,'recall')[0])}). The frozen v1 transfer screen separately recorded "
            f"{fmt(a,0)} observed and {fmt(b,1)} expected region-days.",
            g,
        )

    add({"Mode": modes, "Lead": leads}, risk)

    def calibration(w):
        g = [
            spec(
                "Hourly coverage · 80% target, %",
                "horizontal",
                LADDER_NAMES,
                [(f"T−{lead_days}", ladder(d, lead_days), c) for lead_days, c in [(90, BLUE), (1, YES)]],
                unit="%",
                target=80,
            )
        ]
        g.append(
            spec(
                f"T−1 · regional coverage at λ {w:.1f}, %",
                "bars",
                d.regions,
                [
                    (n, [d.regunc.loc[1, w, r][k] * 100 for r in d.regions], c)
                    for n, k, c in [("Raw", "coverage80", BLUE), ("Marginal", "calibrated_coverage80", YES)]
                ],
                unit="%",
                target=80,
            )
        )
        g.append(
            spec(
                "T−1 · width and raw CRPS, MW",
                "width",
                [f"λ {v:.1f}" for v in d.lambdas],
                [
                    (n, [r[k] for r in d.cal.values()], c)
                    for n, k, c in [
                        ("Raw width", "width80", BLUE),
                        ("Adjusted width", "calibrated_width80", YES),
                    ]
                ],
                vertical=[r.crps for r in d.cal.values()],
                selected=d.lambdas.index(w),
            )
        )
        g.append(
            spec(
                "T−90 · nested paths and coverage, %",
                "lines",
                list(map(str, sorted(d.pil.paths.unique()))),
                [
                    (name, frame(d.pil, law=law).coverage80 * 100, color)
                    for name, law, color in [
                        ("Legacy daily", "daily", BLUE),
                        ("B1 v25 coherent", "coherent", YES),
                    ]
                ],
                unit="%",
            )
        )
        x = d.cal[w]
        return (
            f"T−1 width at λ {w:.1f} moves from {fmt(x.width80)} to {fmt(x.calibrated_width80)} MW. "
            f"T−90 abstains from OOF and calibration. Its {' / '.join(map(str,d.splits[90]))} initial days "
            f"fall below the {d.required}-day minimum.",
            g,
        )

    add({"Regional T−1 innovation": {f"λ = {w:.1f}": w for w in d.lambdas}}, calibration)

    def scenario(reg, metric):
        z = daily_rows(d, reg)
        depth = metric == "mean_depth_mw"
        unit = "MW" if depth else "days"
        col = "mean_mw" if depth else "tight_days"
        effects = shap_values(d, reg, metric)
        g = [
            spec(
                f"{reg} · daily evening depth at A$300/MWh",
                "time",
                z.date_nem,
                [("Reference", z.reference_mean_mw, BLUE), ("Stress", z.stress_mean_mw, YES)],
                wide=True,
                start=d.start.isoformat(),
                stop=d.recovery.isoformat(),
                outage=d.outage["id"],
            )
        ]
        g.append(
            spec(
                "Regional changes · " + unit,
                "bars",
                d.regions,
                [("Stress less reference", d.delta.loc[d.regions, col], YES)],
                signed=True,
            )
        )
        g.append(
            spec(
                f"{reg} · exact Shapley, {unit}",
                "shap",
                ["Outage<br>fleet", "Heat<br>demand", "Fuel<br>LGC", "NOS", "Hydro<br>priors", "Net"],
                [("Contribution", [*effects, sum(effects)], BLUE)],
                unit=unit,
            )
        )
        return (
            f"{reg} · {signed(d.delta.loc[reg,'mean_mw'],3)} MW and {signed(d.delta.loc[reg,'tight_days'],3)} "
            f"expected local tight days. The shaded window marks ER01 and the simultaneous heat input. "
            f"Planned capacity returns on {span(d.recovery.isoformat())}.",
            g,
        )

    add(
        {"Region": regions, "Attribution": {"Depth in MW": "mean_depth_mw", "Tight days": "tight_days"}},
        scenario,
    )
    return sections


REPORT_STYLE = """
:root{--ink:#132f47;--teal:#00736b;--muted:#516979;--rule:#d8e4e8;--paper:#fff;--soft:#f1f6f7;
--warm:#9a511d;font-family:Arial,Helvetica,sans-serif;font-variant-numeric:tabular-nums;
color:var(--ink);line-height:1.55;background:white;scroll-padding-top:22px}
*{box-sizing:border-box}body{margin:0}a{color:var(--teal);text-underline-offset:3px}
a:focus-visible,select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid #b86920;outline-offset:3px}
a:hover{text-decoration-thickness:2px}button,a,select,summary{touch-action:manipulation}
.wrap{max-width:1250px;width:calc(100% - 80px);margin:auto;min-width:0}.mast{border-bottom:1px solid var(--rule)}
.mast .wrap{min-height:58px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.brand,.scope,.chapter,.tag,.drop label,.toc-title,.fig-num{font-size:11px;text-transform:uppercase;
font-weight:700;letter-spacing:1.35px;color:var(--teal)}
.brand{display:flex;align-items:center;gap:12px}.brand:before{content:"";background:linear-gradient(90deg,
#00766c 0 25%,white 25% 36%,#296695 36% 62%,white 62% 73%,#142f48 73%);width:22px;height:18px;display:inline-block}
.mobile-scope{display:none}.scope{font-size:10px;color:var(--muted)}.hero{padding:37px 0 31px;border-bottom:1px solid var(--rule)}
.herohead{display:flex;justify-content:space-between;gap:28px;align-items:end}
h1,h2,h3,p,ul,figure,blockquote,h4{margin:0}h1,h2{font-family:Georgia,"Times New Roman",serif;font-weight:400}
h1{font-size:clamp(40px,4.15vw,61px);line-height:1.07;letter-spacing:-1.5px;margin:10px 0 0;max-width:910px}
h1 em{font-style:normal;color:#08776b}.lede{font:18px/1.53 Georgia,serif;max-width:850px;color:#405966;margin:17px 0 24px}
.download-all,.figfile{display:inline-flex;align-items:center;justify-content:center;gap:7px;color:white;
font-size:13px;line-height:1.3;font-weight:600;text-decoration:none;border-radius:5px;padding:12px 15px;
background:var(--teal);white-space:nowrap;border:1px solid var(--teal)}
.download-all:hover{background:#075e56}.download-all svg,.figfile svg{height:15px;width:15px}
.headline{display:grid;grid-template-columns:1fr 1fr 1.08fr 1.2fr;gap:0;border:1px solid var(--rule);border-radius:7px}
.kpi{padding:15px 19px 14px;border-left:1px solid var(--rule);min-width:0}
.kpi:first-child{border:0}.kpi strong{display:block;font:600 clamp(20px,1.9vw,28px)/1.25 Arial,sans-serif;
margin:5px 0 4px;letter-spacing:-.8px;color:var(--ink)}
.kpi strong span{color:var(--teal)}.kpi small,.kpi b{display:block;font-size:12px;color:var(--muted)}.kpi b{font-size:12.5px}
.columns{display:grid;grid-template-columns:188px minmax(0,1fr);gap:55px;align-items:start}
nav{position:sticky;top:20px;padding:31px 0 10px}
nav ol{list-style:none;margin:13px 0 21px;padding:0}
nav a{display:flex;gap:13px;align-items:center;padding:8px;color:var(--muted);font-size:13.4px;
line-height:1.45;font-weight:600;text-decoration:none;border-left:2px solid transparent}
nav a small{font:11px/1 Arial;color:#688193}nav a.active,nav a:hover{background:#eef7f5;color:var(--teal);
border-color:var(--teal)}nav .top{border-top:1px solid var(--rule);padding:11px 8px;font-weight:400}
main,section,.plot-grid,.graphic,.chart,.drop,.plot,.readout,figure{min-width:0}
section{padding:38px 0;border-bottom:1px solid var(--rule)}
section:last-child{border-bottom:0}h2{font-size:clamp(30px,3vw,40px);line-height:1.16;letter-spacing:-.7px;margin:6px 0 20px}
h3{font-size:21px;letter-spacing:-.4px;line-height:1.25;margin:29px 0 12px}
section>p,section>ul,blockquote{font-size:16px;line-height:1.67;color:#283f51;max-width:825px;margin:14px 0}
section>ul{padding-left:20px}section>ul li{padding-left:6px;margin:8px 0}section>ul li::marker{color:var(--teal)}
blockquote{border-left:3px solid var(--teal);background:#eff7f5;padding:15px 21px;max-width:none;color:#13453e}
#risk blockquote{border-color:#be722e;color:#70401f;background:#fff6ec}
section>p.refs{font-size:13px;color:var(--muted);line-height:1.86;margin:20px 0 0;max-width:none}
.tab{margin:20px 0 23px;max-width:100%;border:1px solid var(--rule);border-radius:6px}
table{width:100%;border-collapse:collapse;line-height:1.42;font-size:13.2px}
th,td{padding:9px 10px;vertical-align:middle;border-bottom:1px solid #e4ebed;text-align:right}
th{font-weight:700;color:#284459;background:#eef4f6;font-size:12.3px}
th:first-child,td:first-child{text-align:left}tr:last-child td{border-bottom:0}
tbody tr:nth-child(even){background:#f9fbfc}tbody tr:hover{background:#edf6f5}
.tab.dense table{font-size:12.4px}.tab.dense th,.tab.dense td{padding:8px 5px}
.tab.digest td:last-child{font:12.2px Consolas,monospace;overflow-wrap:anywhere;word-break:break-all}
#summary td:nth-child(2),#evidence td:nth-child(2),#families .dense td:nth-child(2){text-align:left}
#summary .rule td{color:#11685e;background:#e8f4f1;font-weight:700}
#evidence .tab td:nth-child(5){font:12px Consolas,monospace}
#evidence tr td:nth-child(2) a{text-decoration:none;border-bottom:1px solid #a8cfcb}
#evidence tr td:nth-child(2) a:hover{border-color:var(--teal)}.mobile-index{display:none}
figure{margin:26px 0;border:1px solid #cbdbe0;border-radius:8px;padding:20px 18px 12px;background:#fff}
figcaption{display:flex;gap:20px;align-items:center;justify-content:space-between;margin:0 0 12px}
figcaption strong{font:600 20px/1.27 Arial;letter-spacing:-.35px;display:block;margin-top:3px}
.figfile{color:var(--teal);background:white;font-size:12px;border-color:#a5c9c5;padding:8px 10px}
.figfile:hover{background:#edf6f3}.filters{display:flex;gap:13px;flex-wrap:wrap;align-items:end;padding:9px 0}
.drop{display:grid;gap:4px}.drop label{font-size:10px;letter-spacing:.85px;color:var(--muted)}
select{min-height:36px;padding:6px 30px 6px 10px;line-height:1.4;color:#173953;font-weight:600;
border:1px solid #b9cbd2;border-radius:4px;background:white;font-size:13px;max-width:100%}
.readout{background:#f2f7f8;line-height:1.52;font-size:13.4px;color:#334f61;padding:11px 14px;margin:7px 0 18px;border-radius:4px}
.plot-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 16px}
#figure-5 .graphic:nth-child(2) .plot{height:414px}
.graphic{border-top:1px solid var(--rule);padding-top:12px}.graphic.wide{grid-column:1/-1}
h4{font-size:14.4px;line-height:1.4;color:var(--ink);padding-left:3px}
.plot{width:100%;height:300px}.plot[data-kind=horizontal]{height:414px}.plot[data-kind=dots]{height:352px}
.plot[data-kind=time]{height:340px}.plot[data-kind=waterfall]{height:287px}
.interact{font-size:11.7px;color:var(--muted);margin:6px 0 2px;padding:10px 0 1px;border-top:1px solid var(--rule)}
.notice{padding:14px;text-align:center;background:#f3f7f5;color:var(--teal);font-size:14px}
.offline{padding:23px 0 30px;border-top:1px solid var(--rule);color:var(--muted);font-size:12px}
.offline a{float:right}.load-error{color:#9c3f32;font-weight:bold}
@media(max-width:1150px){.wrap{width:calc(100% - 52px)}.columns{grid-template-columns:165px minmax(0,1fr);gap:28px}
.kpi{padding:12px}.kpi b,.kpi small{font-size:11px}nav a{font-size:12.5px;gap:9px}
.tab.dense table,.tab.dense th{font-size:11.4px}th,td{padding:8px 6px}
.plot-grid{gap:12px}.tab{overflow-wrap:anywhere}figure{padding:16px 12px}}
@media(max-width:1030px){.columns{display:block}nav{position:static;padding:19px 0 0}
nav ol{display:grid;grid-template-columns:repeat(5,1fr);gap:3px;margin:9px 0}
nav li{min-width:0}nav a{background:#f4f8f9;padding:7px;min-height:100%}nav .top{display:none}
.herohead{align-items:start;flex-wrap:wrap;gap:14px}.hero{padding:23px 0}.kpi strong{font-size:19px}
h1{font-size:42px}.lede{font-size:17px}.kpi b{font-size:11.4px}}
@media(max-width:830px){.headline{grid-template-columns:repeat(2,minmax(0,1fr))}
.kpi:nth-child(3){border-left:0}.kpi:nth-child(n+3){border-top:1px solid var(--rule)}
.plot-grid{grid-template-columns:minmax(0,1fr)}nav ol{grid-template-columns:repeat(3,1fr)}
.hero p{margin:13px 0}.tab.dense td,.tab.dense th{padding:7px 4px;font-size:10.5px}}
@media(max-width:740px){
:root{scroll-padding-top:9px}.wrap{width:calc(100% - 32px)}
.mast .wrap{min-height:51px;gap:9px}.scope,.market-name{display:none}.mobile-scope{display:inline}.brand{font-size:10.4px;letter-spacing:1px}
h1{font-size:36px;line-height:1.07;letter-spacing:-.93px}h2{font-size:29px}h3{font-size:19px}
.hero{padding:21px 0}.herohead{gap:12px}.lede{font-size:16px;line-height:1.45}.tag,.chapter{font-size:10px}
.download-all{font-size:12px;padding:9px 12px}.kpi{padding:10px 9px}.kpi strong{font-size:clamp(15px,4.12vw,20px);letter-spacing:-.5px}
.kpi b,.kpi small{font-size:10.5px;line-height:1.41}.kpi small{color:#4e6b7c}
nav ol{grid-template-columns:1fr 1fr}nav a{font-size:12px;gap:7px;padding:7px 5px}
section{padding:26px 0}section>p,section>ul,blockquote{font-size:15.4px;line-height:1.61}
blockquote{padding:12px 14px}section>ul{padding-left:14px}.tab{border:0}
table,tbody{display:block}thead{position:absolute;width:1px;height:1px;clip-path:inset(100%)}
tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid var(--rule);margin:8px 0;
border-radius:5px;overflow-wrap:anywhere}td,.tab.dense td,.tab.digest td:last-child,#evidence tr td:nth-child(5){
display:flex;flex-direction:column;align-items:flex-start;background:white;padding:7px 9px;min-width:0;
font:600 13px/1.35 Arial;text-align:left;border:0;border-bottom:1px solid #eff3f5}
td::before{content:attr(data-label);font:400 10.7px/1.34 Arial;color:#52697b;margin-bottom:3px}
td:first-child,.tab.dense td:first-child{color:#124b50;background:#eef6f5}
.tab.digest td:last-child,#evidence tr td:nth-child(2){grid-column:1/-1}
.tab.digest td:last-child{display:block;font-family:Consolas,monospace;font-size:11.5px}
.tab.digest td:last-child:before{display:block}td a{overflow-wrap:anywhere}
.mobile-index{display:block;color:var(--muted);font-size:12.4px}.more{display:none}.expanded .more{display:grid}
button.expand{display:block;background:#edf6f4;color:#09655d;border:1px solid #c3dcd9;
font-weight:600;width:100%;padding:11px 7px;border-radius:5px;cursor:pointer}
figure{margin:23px 0;padding:13px 9px 9px}figcaption{gap:9px;align-items:start}
figcaption strong{font-size:17px}.figfile{padding:7px;font-size:11px}.figfile svg{width:12px;height:12px}
.filters{gap:8px}.drop{flex:1 1 125px}.drop label{font-size:9.6px}
#figure-3 .drop:first-child,#figure-4 .drop:first-child{flex-basis:180px}select{font-size:13px;width:100%;
padding-right:12px;min-height:40px}.readout{font-size:12.8px;padding:9px 10px}
.plot{height:298px}#figure-5 .graphic:nth-child(2) .plot{height:292px}.plot[data-kind=horizontal]{height:395px}.plot[data-kind=dots]{height:339px}
.plot[data-kind=time]{height:309px}.plot[data-kind=waterfall]{height:310px}
h4{font-size:13.5px}.interact{font-size:11px}.offline a{float:none;display:block;margin-top:5px}
}
@media(min-width:741px){button.expand{display:none}}
@media print{.mast,nav,.filters,.figfile,.download-all,.interact,.offline,.modebar{display:none!important}
.columns,.wrap{display:block;width:100%}.hero{padding:10px 0}figure,table,tr,blockquote{break-inside:avoid}
h2,h3,h4{break-after:avoid}.tab.dense table{font-size:9pt}section{padding:18px 0}}
"""


REPORT_JS = r"""
"use strict";
const parse=id=>JSON.parse(document.getElementById(id).textContent);
const money='#122f48', teal='#007c70', amber='#ac5b22', grid='#e4ebef', muted='#52697b';
const figures=parse('datasets'), entries=parse('evidence-index');
const decode=id=>Uint8Array.from(atob(document.getElementById(id).textContent.trim()),c=>c.charCodeAt(0));
const inflate=(blob,kind)=>new Response(blob.stream().pipeThrough(new DecompressionStream(kind)));
const statusEl=document.getElementById('notice');
function problem(e){
  statusEl.hidden=false;statusEl.className="notice load-error";
  statusEl.textContent="Could not load the offline view. "+String(e);
  window.reportProblem=String(e);console.error(e);
}
let zip=null;
function archive(){
  if(!zip)zip=new Blob([decode('evidence-bytes')],{type:'application/zip'});
  return zip;
}
async function getBlob(key){
  if(key==='all')return archive();
  if(key.startsWith('png-'))return new Blob([decode(key)],{type:'image/png'});
  const item=entries[key], part=archive().slice(item.offset,item.offset+item.length);
  const raw=await inflate(part,'deflate-raw').arrayBuffer();
  if(raw.byteLength!==item.bytes)throw Error('Incomplete embedded file '+key);
  return new Blob([raw],{type:item.type});
}
function exportBlob(blob,name){
  const link=document.createElement('a'), url=URL.createObjectURL(blob);
  link.href=url;link.download=name;link.style.display='none';document.body.append(link);
  link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),20000);
}
document.addEventListener('click',async e=>{
  const link=e.target.closest('[data-file]');
  if(!link)return;
  e.preventDefault();
  try{exportBlob(await getBlob(link.dataset.file),link.download)}catch(error){problem(error)}
});
document.querySelectorAll('button.expand').forEach(b=>b.addEventListener('click',()=>{
  const on=b.parentElement.classList.toggle('expanded');
  b.textContent=on?'Show fewer rows':b.dataset.show;b.setAttribute('aria-expanded',String(on));
}));
const sections=[...document.querySelectorAll('main section')];
function selectNav(){
  const active=sections.filter(x=>x.getBoundingClientRect().top<135).at(-1)||sections[0];
  for(const item of document.querySelectorAll('nav li a')){
    item.classList.toggle('active',item.hash==='#'+active.id);
    if(item.classList.contains('active'))item.setAttribute('aria-current','location');
    else item.removeAttribute('aria-current');
  }
}
selectNav();window.addEventListener('scroll',selectNav,{passive:true});
const options={displaylogo:false,responsive:true,scrollZoom:false,showLink:false,displayModeBar:'hover',
  doubleClick:'reset',modeBarButtonsToRemove:['sendDataToCloud','select2d','lasso2d','autoScale2d','toImage'],
  toImageButtonOptions:{format:'png',scale:2}};
function tracesAndLayout(g,plotWidth){
  const compact=plotWidth<390;
  const time=g.kind==='time',horizontal=g.kind==='horizontal',dot=g.kind==='dots';
  const sideways=horizontal||dot, width=g.kind==='width', shaped=g.kind==='shap', bridge=g.kind==='waterfall';
  const categories=g.categories, colors=['#356aa0',teal,amber,'#7761a4'];
  const axis={showgrid:true,gridcolor:grid,zeroline:true,zerolinecolor:'#bdced5',fixedrange:false,
    tickfont:{color:muted,size:compact?10:11},automargin:false,tickformat:',.3~f',nticks:6};
  const cat={type:'category',categoryorder:'array',categoryarray:categories,automargin:false,showgrid:false,
    tickfont:{color:muted,size:compact?10:11},zeroline:false,showline:false,tickangle:0};
  const layout={paper_bgcolor:'#fff',plot_bgcolor:'#fff',autosize:true,
    font:{family:'Arial, sans-serif',size:12,color:money},showlegend:true,hovermode:'closest',
    hoverlabel:{bgcolor:money,bordercolor:money,font:{size:12,color:'white'},namelength:-1},
    margin:{l:sideways?94:width?57:55,r:compact?17:23,b:sideways?32:compact?50:42,t:plotWidth<500?64:43,pad:3},
    bargap:.24,bargroupgap:.08,barmode:'group',dragmode:'zoom',
    legend:{orientation:'h',x:0,y:1.02,yanchor:'bottom',xanchor:'left',traceorder:'normal',
      font:{size:compact?10:11,color:muted},itemclick:'toggle',itemdoubleclick:'toggleothers'},
    xaxis:sideways||width?{...axis}:{...cat},yaxis:sideways?{...cat,autorange:'reversed'}:{...axis},
    shapes:[],annotations:[],transition:{duration:0}};
  if(compact&&dot)layout.legend.x=-.18;
  if(plotWidth<318)layout.margin.t=86;
  if(!sideways&&categories.length>5&&compact&&!time&&!width){
    layout.xaxis.tickangle=shaped?0:-35;
  }
  if(g.kind==='bars'||g.kind==='components')layout.yaxis.rangemode='tozero';
  if(g.unit==='%'){
    const a=horizontal?layout.xaxis:layout.yaxis;
    a.range=g.kind==='lines'?[14,46]:[0,100];a.ticksuffix='%';a.tickformat='d';
  }
  if(g.target){
    layout.shapes.push(horizontal?{type:'line',x0:g.target,x1:g.target,yref:'paper',y0:0,y1:1,line:{color:money,width:1,dash:'dot'}}:
       {type:'line',y0:g.target,y1:g.target,xref:'paper',x0:0,x1:1,line:{color:money,width:1,dash:'dot'}});
  }
  if(dot&&g.series.every(s=>s.values[3]===null)){
    layout.annotations.push({xref:'paper',yref:'y',x:.5,y:categories[3],text:'Abstained',showarrow:false,
                            font:{size:11,color:muted},bgcolor:'#ffffff'});
  }
  if(width){
    layout.xaxis.title={text:'Interval width · MW',font:{size:11,color:muted}};
    layout.yaxis.title={text:'CRPS · MW',font:{size:11,color:muted}};
    layout.margin.b=50;
    layout.yaxis.range=[Math.min(...g.vertical)-20,Math.max(...g.vertical)+25];
    layout.shapes=categories.map((k,i)=>({type:'line',x0:g.series[0].values[i],x1:g.series[1].values[i],
      y0:g.vertical[i],y1:g.vertical[i],line:{width:i===g.selected?3:1.2,color:i===g.selected?'#6e8499':'#c7d7dd'},layer:'below'}));
  }
  if(bridge){
    const low=Math.min(...g.levels),high=Math.max(...g.levels),diff=high-low;
    layout.yaxis.range=[Math.floor((low-diff*.13)/25)*25,high+diff*.24];
  }
  if(shaped||bridge){
    const vals=g.series[0].values;
    if(shaped){
      const totals=[0];for(const v of vals.slice(0,-1))totals.push(totals.at(-1)+v);
      const span=Math.max(...totals)-Math.min(...totals)||1;
      layout.yaxis.range=[Math.min(...totals)-.17*span,Math.max(...totals)+.17*span];
    }
    if(shaped&&vals.every(v=>v===0)){
      layout.yaxis.range=[-1,1];
      layout.annotations.push({xref:'paper',yref:'paper',x:.5,y:.75,showarrow:false,text:'No change in this region',font:{size:12,color:muted}});
    }
    const changeText=vals.map((v,i)=>Number(v).toLocaleString('en-AU',{maximumFractionDigits:bridge?1:3,
      minimumFractionDigits:bridge?1:0,signDisplay:bridge&&(i===0||i===vals.length-1)?'auto':'exceptZero'}));
    return [[{type:'waterfall',x:categories,y:vals,measure:categories.map((_,i)=>
      i===categories.length-1?'total':(bridge&&i===0?'absolute':'relative')),
      increasing:{marker:{color:bridge?amber:teal}},decreasing:{marker:{color:bridge?teal:amber}},
      totals:{marker:{color:money}},connector:{line:{color:'#879cab',width:1,dash:'dot'}},
      name:g.series[0].name,showlegend:true,
      text:compact?undefined:changeText,textposition:'outside',textfont:{size:11,color:money},cliponaxis:false,
      customdata:vals,hovertemplate:'%{x}<br>%{customdata:,.4f} '+g.unit+'<extra></extra>'}],layout];
  }
  if(time){
    layout.xaxis={type:'date',tickformat:'%d %b',tickfont:axis.tickfont,automargin:false,
      tickvals:compact?[categories[0],g.start,g.stop,categories.at(-1)]:
           [categories[0],categories[14],g.start,g.stop,categories[64],categories.at(-1)],showgrid:false};
    layout.yaxis.tickformat=',.0f';layout.margin.l=56;layout.margin.r=24;
    layout.shapes=[{type:'rect',yref:'paper',x0:g.start,x1:g.stop,y0:0,y1:1,fillcolor:'#fff0df',line:{width:0},layer:'below'},
       {type:'line',yref:'paper',x0:g.stop,x1:g.stop,y0:0,y1:1,line:{color:amber,width:1.4,dash:'dot'}}];
    const nums=g.series.flatMap(s=>s.values), hi=Math.max(...nums),lo=Math.min(...nums),diff=hi-lo||1;
    layout.yaxis.range=[lo-diff*.08,hi+diff*.22];
    layout.annotations=[{x:g.start,xanchor:'left',xshift:4,yref:'paper',y:.99,text:g.outage+' out',font:{size:11,color:amber},showarrow:false},
      {x:g.stop,xanchor:'left',xshift:4,yref:'paper',y:.99,text:compact?'Return':'Planned recovery',font:{size:11,color:money},showarrow:false}];
    layout.hovermode='x unified';
  }
  const suffix=g.unit==='%'?'%':' '+g.unit, xnum=sideways?'x':'y', xcat=sideways?'y':'x';
  const traces=g.series.map((s,i)=>{
    const marker={color:s.color};
    const base={name:s.name,marker,showlegend:true,
      hovertemplate:'%{'+xcat+'}<br><b>%{'+xnum+':,.3f}'+suffix+'</b><extra>'+s.name+'</extra>'};
    if(width)return {...base,type:'scatter',mode:'markers',x:s.values,y:g.vertical,customdata:categories,
      marker:{color:s.color,size:categories.map((_,k)=>k===g.selected?13:9),symbol:i?'diamond':'circle'},
      hovertemplate:'%{customdata}<br>Width %{x:,.2f} MW<br>CRPS %{y:,.2f} MW<extra>'+s.name+'</extra>'};
    if(dot)return {...base,type:'scatter',mode:'markers',x:s.values,y:categories,
      marker:{color:s.color,size:10,symbol:['circle','diamond','square-open'][i],line:{width:i===2?2:.6,color:i===2?s.color:'#fff'}}};
    if(time||g.kind==='lines')return {...base,type:'scatter',mode:time?'lines':'lines+markers',
      marker:{size:7,color:s.color},x:categories,y:s.values,line:{color:s.color,width:2.2,dash:time&&i?'dash':'solid'},
      hovertemplate:time?s.name+' · %{y:,.1f} MW<extra></extra>':'%{x} paths<br>%{y:.3f}%<extra>'+s.name+'</extra>'};
    if(g.kind==='components'&&i===2)return {...base,type:'scatter',mode:'markers',x:categories,y:s.values,
      marker:{color:s.color,symbol:'diamond',size:10,line:{width:1,color:'white'}}};
    if(g.signed)marker.color=s.values.map(v=>v<0?amber:teal);
    if(g.highlight)marker.color=categories.map(q=>q===g.highlight?teal:money);
    const bar={...base,type:'bar',orientation:horizontal?'h':'v',x:horizontal?s.values:categories,y:horizontal?categories:s.values};
    if(g.kind==='bars'&&!compact&&g.series.length<3&&!g.signed&&!g.target){
      const wideValues=s.values.some(v=>Math.abs(v)>=10000);
      bar.text=s.values.map(v=>v===null||v===0?'':v.toLocaleString('en-AU',{maximumFractionDigits:wideValues?0:1})+(g.unit==='%'?'%':''));
      if(wideValues&&g.series.length===2)bar.text=undefined;
      bar.textposition='outside';bar.textfont={size:11};bar.cliponaxis=false;
      if(g.unit==='%'){
        bar.textposition=s.values.map(v=>v>=86?'inside':'outside');
        bar.insidetextfont={color:'#fff',size:11};
        bar.insidetextanchor='end';
      }else{
        const vals=g.series.flatMap(s=>s.values).filter(v=>v!==null);
        const max=Math.max(...vals), min=Math.min(...vals);
        const pad=.16*(Math.max(0,max)-Math.min(0,min))||1;
        layout.yaxis.range=[min<0?min-pad:0,max>0?max+pad:pad];
      }
    }
    if(horizontal){
      bar.text=s.values.map(v=>v===null?'':v.toFixed(1)+'%');
      bar.textposition='outside';bar.textfont={size:10,color:s.color};bar.constraintext='none';bar.cliponaxis=false;
      layout.shapes[0].layer='below';
      layout.shapes[0].y0=.56;
    }
    if(g.target&&!horizontal){
      layout.shapes[0].layer='below';
      bar.text=s.values.map(v=>v.toFixed(1)+'%');bar.textposition='inside';
      bar.textfont={size:11,color:'white'};bar.constraintext='none';bar.insidetextanchor='middle';
      if(compact){bar.text=undefined}
    }
    return bar;
  });
  return [traces,layout];
}
async function paint(fig){
  const spec=figures[Number(fig.dataset.index)];
  const key=[...fig.querySelectorAll('select')].map(s=>s.selectedIndex).join('/');
  const screen=spec.records[key];const graphs=[...fig.querySelectorAll('.graphic > div.plot')];
  fig.dataset.ready='no';fig.setAttribute('aria-busy','true');
  fig.querySelector('.readout').textContent=screen.note;
  await Promise.all(graphs.map(async(p,i)=>{
    const g=screen.graphs[i];p.dataset.kind=g.kind;
    p.previousElementSibling.textContent=g.title;p.setAttribute('aria-label',g.title);
    const [traces,layout]=tracesAndLayout(g,p.clientWidth);
    await Plotly.react(p,traces,layout,options);
    p.dataset.state=key;
  }));
  fig.dataset.state=key;fig.dataset.ready='yes';fig.setAttribute('aria-busy','false');
}
function refresh(fig){
  fig._pending=(fig._pending||Promise.resolve()).then(()=>paint(fig)).catch(problem);
  return fig._pending;
}
async function start(){
  const js=await inflate(new Blob([decode('plot-runtime')]),'gzip').text();
  const node=document.createElement('script');node.textContent=js;document.head.append(node);
  if(!window.Plotly)throw Error('The local Plotly library did not initialise.');
  const widgets=[...document.querySelectorAll('figure')];
  for(const fig of widgets){
    fig.addEventListener('change',()=>refresh(fig));await refresh(fig);
  }
  statusEl.hidden=true;
  window.reportReady=true;selectNav();
  let timer,lastWidth=innerWidth;
  addEventListener('resize',()=>{
    if(innerWidth===lastWidth)return;
    lastWidth=innerWidth;clearTimeout(timer);
    timer=setTimeout(()=>widgets.forEach(refresh),150);
  });
}
start().catch(problem);
"""


DOWNLOAD_ICON = (
    '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" '
    'aria-hidden="true"><path d="M8 1v9m-4-4 4 4 4-4M2 11v3h12v-3"/></svg>'
)
ZIP_NAME = "NEM_v25_lean_evidence.zip"


def evidence_archive(d):
    """Store one ZIP. Individual buttons inflate only the selected member offline."""
    import struct
    from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

    output, directory = BytesIO(), {}
    with ZipFile(output, mode="w", compression=ZIP_DEFLATED, compresslevel=7) as z:
        for path in PATHS.values():
            rec = ZipInfo(rel(path), date_time=(1980, 1, 1, 0, 0, 0))
            rec.compress_type = ZIP_DEFLATED
            rec.create_system = 3
            rec.external_attr = 0o100644 << 16
            z.writestr(rec, path.read_bytes())
    blob = output.getvalue()
    with ZipFile(BytesIO(blob)) as z:
        require(z.testzip() is None and len(z.infolist()) == len(PATHS), "offline ZIP")
        for k, p in PATHS.items():
            item = z.getinfo(rel(p))
            n, ext = struct.unpack_from("<HH", blob, item.header_offset + 26)
            expected = d.inputs[rel(p)]
            require(sha256(z.read(item)).hexdigest() == expected["sha256"], "offline member " + k)
            directory[k] = dict(
                offset=item.header_offset + 30 + n + ext,
                length=item.compress_size,
                type="text/csv" if p.suffix == ".csv" else "application/json",
                name=p.name,
                **expected,
            )
    d.archive = dict(bytes=len(blob), sha256=sha256(blob).hexdigest(), members=len(directory))
    return blob, directory


def html_table(node, idx):
    heads = [h.get_text(strip=True) for h in node.select("thead th")]
    for tag in node.select("th,td"):
        tag.attrs.pop("style", None)
    for th in node.select("th"):
        th["scope"] = "col"
    rows = node.select("tbody tr")
    for n, r in enumerate(rows):
        values = r.select("td")
        if values[0].get_text() in ("Target definition", "Rolling comparison", "Boundary diagnostic"):
            r["class"] = ["rule"]
        for head, td in zip(heads, values):
            td["data-label"] = head
        if n >= 4 and len(rows) > 6:
            r["class"] = r.get("class", []) + ["more"]
    typ = " dense" if len(heads) >= 8 else " digest" if "Bundle SHA-256" in heads else ""
    button = (
        (
            f'<button class="expand" aria-expanded="false" aria-controls="tbl-{idx}" '
            f'data-show="Show all {len(rows)} rows">Show all {len(rows)} rows</button>'
        )
        if len(rows) > 6
        else ""
    )
    node["id"] = f"tbl-{idx}"
    return f'<div class="tab{typ}">' + str(node) + button + "</div>"


def plot_frame(i, spec_data):
    title = FIG_TITLES[i]
    ctrls = []
    for j, (label_text, opts) in enumerate(spec_data["controls"].items()):
        ident = f"select-{i+1}-{j+1}"
        options = "".join(f'<option value="{k}">{escape(v)}</option>' for k, v in enumerate(opts))
        ctrls.append(
            f'<div class="drop"><label for="{ident}">{escape(label_text)}</label>'
            f'<select id="{ident}">{options}</select></div>'
        )
    initial = next(iter(spec_data["records"].values()))
    panels = "".join(
        '<div class="graphic'
        + (" wide" if g.get("wide") else "")
        + '"><h4>'
        + escape(g["title"])
        + f'</h4><div class="plot" role="group" data-kind="{g["kind"]}"></div></div>'
        for g in initial["graphs"]
    )
    return f"""<figure id="figure-{i+1}" data-index="{i}" aria-busy="true">
<figcaption><div><span class="fig-num">Figure {i+1:02d}</span><strong>{escape(title)}</strong></div>
<a data-file="png-{i+1}" download="{PNGS[i].name}" href="#figure-{i+1}" class="figfile">{DOWNLOAD_ICON}PNG</a></figcaption>
<div class="filters">{''.join(ctrls)}</div><div class="readout" aria-live="polite">{escape(initial['note'])}</div>
<div class="plot-grid">{panels}</div>
<div class="interact">Hover or tap for values. Drag to zoom, use the toolbar to pan, and select a legend item to toggle a series. Double-click to reset.</div></figure>"""


def render_report(d, raw):
    import markdown
    from bs4 import BeautifulSoup
    from plotly.offline import get_plotlyjs
    import plotly

    specs = interactive_data(d)
    d.interactive = specs
    blob, directory = evidence_archive(d)
    # The unused geographic default is removed just as in build_bidstack_research_report.py.
    local = get_plotlyjs()
    runtime = local.replace("https://cdn.plot.ly/", "data:,")
    d.runtime = {
        "source": "plotly.offline.get_plotlyjs",
        "package": plotly.__version__,
        "original_sha256": sha256(local.encode()).hexdigest(),
        "bytes": len(runtime.encode()),
        "sha256": sha256(runtime.encode()).hexdigest(),
    }
    segments = re.split(r"(?m)^## \d\d  .+\n", raw)[1:]
    require(len(segments) == len(SECTIONS), "HTML section conversion")
    parts = []
    linkmap = {str(path.resolve()): k for k, path in PATHS.items()}
    t = 0
    for i, (part, (anchor, caption, title)) in enumerate(zip(segments, SECTIONS), 1):
        dom = BeautifulSoup(markdown.markdown(part, extensions=["tables"]), "html.parser")
        # Convert the evidence links to same-document blob downloads before serialisation.
        for link in dom.select("a[href]"):
            k = linkmap[str((OUT / link["href"]).resolve())]
            link["href"] = "#evidence"
            link["data-file"] = k
            link["download"] = PATHS[k].name
            link["title"] = f"Save {PATHS[k].name} · {directory[k]['bytes']:,} bytes"
        for p in dom.find_all("p"):
            if p.get_text().startswith("Evidence "):
                p["class"] = "refs"
        for img in dom.select("img"):
            n = PNGS.index(OUT / img["src"])
            img.parent.replace_with(BeautifulSoup(plot_frame(n, specs[n]), "html.parser"))
        for grid_node in dom.select("table"):
            t += 1
            grid_node.replace_with(BeautifulSoup(html_table(grid_node, t), "html.parser"))
        top = f'<div class="chapter">{i:02d} &nbsp; / &nbsp; {escape(caption)}</div><h2>{escape(title)}</h2>'
        parts.append(f'<section id="{anchor}">{top}{dom}</section>')
    nav = "".join(
        f'<li><a href="#{key}"><small>{i:02d}</small>{escape(name)}</a></li>'
        for i, (key, name, _) in enumerate(SECTIONS, 1)
    )
    a, q, cover, rec = headline(d)
    cards = [
        *[
            (
                f"T−{lead_days} · Evening MAE",
                fmt(x[0], 1) + " → <span>" + fmt(x[-1], 1) + "</span>",
                "Mode B · MW",
            )
            for lead_days, x in zip(d.leads, a)
        ],
        ("Q3 2026 · Daily B4 MAE", f"−{fmt(q[0],1)}% / −{fmt(q[1],1)}%", "NSW1 / QLD1 · Corrected"),
        (
            "T−1 · 80% coverage",
            f"{pct(cover[1],1)}–{pct(cover[2],1)}",
            f"Marginal · Frozen {pct(cover[0],1)}",
        ),
    ]
    metrics = "".join(
        f'<div class="kpi"><b>{k}</b><strong>{v}</strong><small>{sub}</small></div>' for k, v, sub in cards
    )
    payloads = {
        "plot-runtime": gzip.compress(runtime.encode(), compresslevel=8, mtime=0),
        "evidence-bytes": blob,
        **{f"png-{i}": p.read_bytes() for i, p in enumerate(PNGS, 1)},
    }
    assets = "".join(
        f'<script type="application/octet-stream" id="{key}">{base64.b64encode(val).decode()}</script>'
        for key, val in payloads.items()
    )
    panel = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; base-uri 'none'; form-action 'none'">
<title>NEM quarterly bid stack | Lean 80/20 gains report</title>
<style>{REPORT_STYLE}</style></head><body id="top">
<header class="mast"><div class="wrap"><div class="brand">NEM &nbsp; / &nbsp; Quarterly bid stack</div>
<div class="scope">Lean 80/20 &nbsp; · &nbsp; v25_lean &nbsp; / &nbsp; Research only</div></div></header>
<div class="wrap hero"><div class="herohead"><div><div class="tag">{d.rolling_span} &nbsp; / &nbsp; <span class="market-name">National Electricity Market</span><span class="mobile-scope">Research only</span></div>
<h1>Gains from dated fleet<br>and <em>offer allocation</em></h1></div>
<a class="download-all" data-file="all" download="{ZIP_NAME}" href="#evidence">{DOWNLOAD_ICON}All evidence · ZIP · {fmt(len(blob)/1e6,1)} MB</a></div>
<p class="lede">Dated capacity accounts for the largest matched decline in evening error. The updated allocation reduces false alarms, while Mode B catches only {pct(rec[0],1)} to {pct(rec[1],1)} of opening-hour events.</p>
<div class="headline">{metrics}</div></div>
<div class="notice" id="notice" role="status">Preparing the six offline charts…</div>
<div class="wrap columns"><nav aria-label="Contents"><div class="toc-title">Contents</div>
<ol>{nav}</ol><a class="top" href="#top">↑ &nbsp; Back to top</a></nav><main>{''.join(parts)}</main></div>
<footer class="wrap offline">v25_lean &nbsp; / &nbsp; Fixed NEM time (UTC+10) &nbsp; · &nbsp; Research only &nbsp; · &nbsp; {len(PATHS)} embedded sources
<a href="#top">Back to top ↑</a></footer>
<script type="application/json" id="datasets">{safe_json(specs)}</script>
<script type="application/json" id="evidence-index">{safe_json(directory)}</script>
{assets}<script>{REPORT_JS}</script></body></html>"""
    require(
        not re.search(
            r"<(?:script|iframe|link|img|video|audio|source)\b[^>]*\s(?:src|href)\s*=|"
            r"@import\b|cdn\.plot\.ly|https?://",
            panel,
            re.I,
        ),
        "self-contained HTML",
    )
    require("—" not in panel and 'src="' not in panel, "HTML dependencies")
    return panel


# Offline regression checks, run directly against file: URLs at both viewport sizes.
LAYOUT_CHECK = r"""() => {
 const w=document.documentElement.clientWidth;
 const over=[...document.querySelectorAll('table, .tab, figure, div.plot, .kpi, .graphic, .drop, .filters, main, section, article, .readout, .hero, header, footer')]
   .filter(x=>x.scrollWidth-x.clientWidth>1).map(x=>[x.tagName,x.id,x.className,x.scrollWidth-x.clientWidth]);
 const ids=[...document.querySelectorAll('[id]')].map(x=>x.id);
 const links=[...document.querySelectorAll('a[href]')];
 const broken=links.filter(x=>!x.hash||!x.getAttribute('href').startsWith('#')||!document.getElementById(x.hash.slice(1)));
 const outside=[...document.querySelectorAll('a,select,table,figure,article,h1,h2,h3,p,footer,.headline,div.plot,section')].filter(x=>{
    const b=x.getBoundingClientRect();return b.width>0&&(b.left<-.9||b.right>w+.9)});
 return {overflow_px:document.documentElement.scrollWidth-w,width:w,height:innerHeight,
  content_height:document.documentElement.scrollHeight,overflowing_elements:over,outside_viewport:outside.length,
  unresolved_anchors:broken.map(x=>x.getAttribute('href')),download_links:links.filter(x=>x.hasAttribute('download')).length,
  duplicate_ids:ids.filter((x,i)=>x&&ids.indexOf(x)!==i),plots:document.querySelectorAll('.js-plotly-plot').length,
  controls:document.querySelectorAll('select').length,figures:document.querySelectorAll('figure').length};
}"""

LIVE_STATE = r"""fig=>{
  const ps=[...fig.querySelectorAll('.graphic > div.plot')];
  return {key:fig.dataset.state,note:fig.querySelector('.readout').textContent,
    overflow:document.documentElement.scrollWidth-document.documentElement.clientWidth,
    plots:ps.map(p=>{
      const rect=p.getBoundingClientRect();
      const text=[...p.querySelectorAll('.main-svg .xtick text,.main-svg .ytick text,.main-svg .legendtext,.main-svg .annotation-text,.main-svg .bartext,.main-svg .waterfalltext')];
      const clipped=text.filter(t=>{const b=t.getBoundingClientRect();return b.width>0&&
        (b.left<rect.left-1||b.right>rect.right+1||b.top<rect.top-1||b.bottom>rect.bottom+1)});
      const seen=(t)=>t.getBoundingClientRect().width>0&&getComputedStyle(t).opacity!=='0';
      const clusters=['.xtick text','.ytick text','.legendtext','.bartext','.waterfalltext','.annotation-text'];
      const overlaps=[];
      const toolbar=p.querySelector('.modebar').getBoundingClientRect();
      const legend=p.querySelector('.main-svg .legend')?.getBoundingClientRect();
      if(legend&&Math.min(toolbar.right,legend.right)>Math.max(toolbar.left,legend.left)
               &&Math.min(toolbar.bottom,legend.bottom)>Math.max(toolbar.top,legend.top))
        overlaps.push(['toolbar','legend']);
      for(const t of p.querySelectorAll('.main-svg .bartext,.main-svg .waterfalltext')){
        const b=t.getBoundingClientRect();
        if(legend && seen(t) && Math.min(b.right,legend.right)>Math.max(b.left,legend.left)
                && Math.min(b.bottom,legend.bottom)>Math.max(b.top,legend.top))
            overlaps.push([t.textContent,'legend']);
      }
      for(const group of clusters){
        const items=[...p.querySelectorAll('.main-svg '+group)].filter(seen);
        for(let i=0;i<items.length;i++){
          const a=items[i].getBoundingClientRect();
          for(let j=i+1;j<items.length;j++){
            const b=items[j].getBoundingClientRect();
            if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1.25&&
               Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1.25&&
               !items[i].getAttribute('transform')?.includes('rotate')&&
               !items[j].getAttribute('transform')?.includes('rotate'))overlaps.push([items[i].textContent,items[j].textContent]);
          }
        }
      }
      return {title:p.previousElementSibling.textContent,key:p.dataset.state,kind:p.dataset.kind,
        clipped:clipped.map(t=>t.textContent),overlaps,
        drawn:p.querySelectorAll('.main-svg .xy .trace').length,canZoom:!p._fullLayout.xaxis.fixedrange&&!p._fullLayout.yaxis.fixedrange,
        controls:[...p.querySelectorAll('.modebar-btn')].map(x=>x.dataset.title),
        series:p.data.map(t=>({name:t.name,x:t.x,y:t.y}))};
    })};
}"""

EXEC_GEOMETRY = r"""() => {
 const charts=[...document.querySelectorAll('section svg')],clipped=[],overlap=[];
 for(const svg of charts){
  const b=svg.getBoundingClientRect(), texts=[...svg.querySelectorAll('text')], bounds=svg.viewBox.baseVal;
  const shapes=[...svg.querySelectorAll('polyline,rect,text')];
  for(const shape of shapes){
    const r=shape.getBBox();
    if(r.x<bounds.x-.9||r.x+r.width>bounds.width+.9||r.y<bounds.y-1||r.y+r.height>bounds.height+1)
      clipped.push([svg.ariaLabel,shape.tagName,shape.textContent,r.x,r.y,r.width,r.height]);
  }
  for(let i=0;i<texts.length;i++)for(let j=i+1;j<texts.length;j++){
    const a=texts[i].getBoundingClientRect(),d=texts[j].getBoundingClientRect();
    if(Math.min(a.right,d.right)-Math.max(a.left,d.left)>1 && Math.min(a.bottom,d.bottom)-Math.max(a.top,d.top)>1)
      overlap.push([texts[i].textContent,texts[j].textContent]);
  }
 }
 return {panels:charts.length,metrics:document.querySelectorAll('article').length,
   daily_points:[...charts[3].querySelectorAll('polyline')].filter(x=>x.points.length>2).map(x=>x.points.length),
   panel_width:document.querySelector('main').getBoundingClientRect().width,
   scripts:document.scripts.length,clipped,overlap,footer_bottom:document.querySelector('footer').getBoundingClientRect().bottom};
}"""


def check_live_state(fig, expected, key, viewport, number):
    result = fig.evaluate(LIVE_STATE)
    where = f"{viewport}, figure {number}, state {key}"
    require(
        result["key"] == key
        and result["note"] == expected["note"]
        and result["overflow"] == 0
        and len(result["plots"]) == len(expected["graphs"]),
        "filter state " + where,
    )
    for plot, graph in zip(result["plots"], expected["graphs"]):
        detail = where + " / " + graph["title"]
        require(
            plot["title"] == graph["title"]
            and plot["kind"] == graph["kind"]
            and plot["key"] == key
            and len(plot["series"]) == len(graph["series"])
            and plot["canZoom"]
            and plot["drawn"] > 0,
            "chart structure " + detail,
        )
        require("Pan" in plot["controls"] and "Zoom" in plot["controls"], "chart controls " + detail)
        require(
            not plot["clipped"] and not plot["overlaps"],
            f"geometry {detail}: clipped {plot['clipped']}, overlaps {plot['overlaps']}",
        )
        flip = graph["kind"] in ("dots", "horizontal", "width")
        for trace, saved in zip(plot["series"], graph["series"]):
            numbers = trace["x" if flip else "y"]
            categories = trace["y" if flip else "x"]
            require(
                trace["name"] == saved["name"]
                and len(numbers) == len(saved["values"])
                and all(
                    a == b if a is None or b is None else abs(a - b) <= 1e-10
                    for a, b in zip(numbers, saved["values"])
                ),
                "plotted numbers " + detail,
            )
            if graph["kind"] == "width":
                require(
                    np.allclose(categories, graph["vertical"], rtol=0, atol=1e-10), "plotted CRPS " + detail
                )
            else:
                require(categories == graph["categories"], "plot labels " + detail)
    return sum(len(x["values"]) for g in expected["graphs"] for x in g["series"])


def filter_qa(page, data, viewport):
    """Use the native selects in every Cartesian state. Assert visible traces after every change."""
    results = []
    wait = """([id,key])=>{const f=document.getElementById(id);
          return window.reportProblem||(f.dataset.ready==='yes'&&f.dataset.state===key)}"""
    for number, section_data in enumerate(data, 1):
        ident = f"figure-{number}"
        widget = page.locator("#" + ident)
        controls = widget.locator("select")
        records = section_data["records"]
        positions = [0] * controls.count()
        require(len(positions) == len(section_data["controls"]), "control count")
        values = {
            k: controls.nth(i).locator("option").all_text_contents()
            for i, k in enumerate(section_data["controls"])
        }
        require(values == section_data["controls"], "all dropdown labels")
        visits = []
        plotted = 0

        def verify():
            nonlocal plotted
            k = "/".join(map(str, positions))
            page.wait_for_function(wait, arg=[ident, k])
            plotted += check_live_state(widget, records[k], k, viewport, number)
            visits.append(k)

        verify()
        for key in [*records, next(iter(records))]:
            ids = list(map(int, key.split("/")))
            for i, j in enumerate(ids):
                if positions[i] == j:
                    continue
                controls.nth(i).select_option(index=j)
                positions[i] = j
                verify()
        require(set(visits) == set(records), "every filter combination")
        results.append(
            dict(
                figure=number,
                controls=values,
                verified_states=sorted(set(visits)),
                combinations=len(set(visits)),
                changes=len(visits) - 1,
                plotted_values=plotted,
                trace_and_label_checks=True,
                no_text_clipping=True,
                no_label_collisions=True,
                no_toolbar_legend_overlap=True,
            )
        )
        print(viewport, ident, len(set(visits)), "states checked", flush=True)
    return results


def verify_navigation(page, mobile):
    items = page.locator("nav li a")
    require(items.count() == len(SECTIONS), "TOC entries")
    anchors = []
    for i, (anchor, _, _) in enumerate(SECTIONS):
        link = items.nth(i)
        require(link.get_attribute("href") == "#" + anchor, "TOC href")
        link.click()
        page.wait_for_function(
            "id=>location.hash==='#'+id&&document.getElementById(id).getBoundingClientRect().top<innerHeight",
            arg=anchor,
        )
        anchors.append(anchor)
    buttons = page.locator("button.expand")
    if mobile:
        for i in range(buttons.count()):
            btn = buttons.nth(i)
            btn.click()
            require(
                btn.get_attribute("aria-expanded") == "true"
                and btn.evaluate(
                    "b=>[...b.parentElement.querySelectorAll('tbody tr')].every(r=>r.getBoundingClientRect().height>0)"
                ),
                "mobile table full view",
            )
        require(
            page.evaluate("()=>document.documentElement.scrollWidth===innerWidth"),
            "expanded mobile tables fit",
        )
    page.locator("footer a").click()
    page.wait_for_function("()=>location.hash==='#top'&&scrollY===0")
    return dict(toc=anchors, back_to_top=True, tables_expanded=buttons.count() if mobile else 0)


def verify_downloads(page, d):
    expected = {
        "all": (ZIP_NAME, d.archive),
        **{k: (p.name, d.inputs[rel(p)]) for k, p in PATHS.items()},
        **{f"png-{i}": (p.name, info(p)) for i, p in enumerate(PNGS, 1)},
    }
    hooks = page.locator("a[download]").evaluate_all("els=>els.map(x=>[x.dataset.file,x.download])")
    require(
        set(k for k, _ in hooks) == set(expected) and all(expected[k][0] == v for k, v in hooks),
        "download coverage and file names",
    )
    counts = {}
    for key, (name, metadata) in expected.items():
        link = page.locator(f'a[data-file="{key}"]').last
        with page.expect_download(timeout=45000) as event:
            link.click()
        dl = event.value
        require(dl.suggested_filename == name and dl.failure() is None, "download " + name)
        dest = Path(dl.path())
        require(
            dest.stat().st_size == metadata["bytes"] and hashfile(dest) == metadata["sha256"],
            "download integrity " + name,
        )
        counts[name] = metadata["sha256"]
        dl.delete()
    return dict(verified_files=len(counts), download_links=len(hooks), sha256=counts)


def interact(page, number, mobile):
    """Exercise hover, zoom, pan, reset and the visible legend on a live plot in every exhibit."""
    selector = f"#figure-{number} .graphic:nth-child({[1,2,1,2,1,1][number-1]}) > div.plot"
    p = page.locator(selector)
    p.evaluate("el=>el.scrollIntoView({block:'center'})")
    ready = "s=>document.querySelector(s)"
    page.wait_for_function(ready, arg=selector)

    # Exercise Chromium's pointer and touch paths, including the actual toolbar buttons.
    def button(title):
        target = p.locator(f'.modebar-btn[data-title="{title}"]')
        if mobile:
            target.tap()
        else:
            target.click()

    if mobile:
        button("Zoom")
    if number == 6:
        hover = p.evaluate("""el=>{const b=el.querySelector('.nsewdrag').getBoundingClientRect();
             return [b.x+b.width*.42,b.y+b.height*.38]}""")
    else:
        hover = p.evaluate("""el=>{
           const shape=el.querySelector('.barlayer .point path,.scatterlayer .point');
           const b=shape.getBoundingClientRect();
           return [b.x+b.width/2,b.y+b.height/2]
        }""")
    if mobile:
        page.touchscreen.tap(*hover)
    else:
        page.mouse.move(*hover)
    page.wait_for_function(
        "s=>document.querySelector(s).querySelector('.hoverlayer .hovertext,.hoverlayer .legend')",
        arg=selector,
        timeout=7000,
    )
    region = p.locator(".nsewdrag").bounding_box()

    def drag(x0, y0, x1, y1):
        def position(x, y):
            return (region["x"] + x * region["width"], region["y"] + y * region["height"])

        if mobile:
            # Playwright supports taps directly. Use CDP for continuous touch gestures.
            session = page.context.new_cdp_session(page)
            try:
                for i in range(11):
                    x, y = position(x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * i / 10)
                    session.send(
                        "Input.dispatchTouchEvent",
                        dict(type="touchMove" if i else "touchStart", touchPoints=[dict(x=x, y=y)]),
                    )
                session.send("Input.dispatchTouchEvent", dict(type="touchEnd", touchPoints=[]))
            finally:
                session.detach()
        else:
            page.mouse.move(*position(x0, y0))
            page.mouse.down()
            page.mouse.move(*position(x1, y1), steps=6)
            page.mouse.up()

    def x_range():
        return p.evaluate("el=>el._fullLayout.xaxis.range.slice()")

    orig = x_range()
    drag(0.13, 0.16, 0.77, 0.79)
    zoom = x_range()
    require(zoom != orig, f"zoom {number}")
    button("Pan")
    page.wait_for_function(
        "s=>document.querySelector(s)._fullLayout.dragmode==='pan'", arg=selector, timeout=6000
    )
    drag(0.46, 0.4, 0.52, 0.56)
    moved = x_range()
    require(moved != zoom, f"pan {number}")
    button("Reset axes")
    button("Zoom")
    require(x_range() == orig, f"reset {number}")
    toggle = p.locator(".legendtoggle").first
    for hidden in [True, False]:
        if mobile:
            toggle.tap()
        else:
            toggle.click()
        page.wait_for_function(
            """([s,hidden])=>(document.querySelector(s).data[0].visible==='legendonly')===hidden""",
            arg=[selector, hidden],
            timeout=7000,
        )
    p.evaluate("el=>Plotly.Fx.unhover(el)")
    return dict(
        figure=number,
        hover=True,
        zoom=True,
        pan=True,
        reset=True,
        legend_hide_and_restore=True,
        method="Touchscreen taps, touch drags, toolbar and legend"
        if mobile
        else "Pointer, toolbar and legend",
    )


def browser_qa(d):
    from playwright.sync_api import sync_playwright
    from PIL import Image

    sizes = [("desktop", 1366, 900, HTML), ("mobile", 390, 844, HTML), ("executive_visual", 1200, 820, EX)]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, timeout=90000)
        summary = dict(browser="Chromium", version=browser.version, offline=True, runs={})
        try:
            for name, width, height, target in sizes:
                mobile = name == "mobile"
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    offline=True,
                    is_mobile=mobile,
                    has_touch=mobile,
                    device_scale_factor=1,
                    accept_downloads=True,
                    locale="en-AU",
                    timezone_id="Australia/Brisbane",
                )
                errors, external, failed, warnings, requests = [], [], [], [], []
                page = context.new_page()
                page.set_default_timeout(60000)

                def request(req):
                    requests.append(req.url[:300])
                    if req.url != target.as_uri() and not req.url.startswith(("blob:", "data:")):
                        external.append(req.url[:300])

                page.on("request", request)
                page.on("requestfailed", lambda req: failed.append([req.url[:300], req.failure]))
                page.on("pageerror", lambda err: errors.append(str(err)[:600]))
                page.on(
                    "console",
                    lambda msg: (errors if msg.type == "error" else warnings).append(msg.text[:500])
                    if msg.type in ("error", "warning")
                    else None,
                )
                page.goto(target.as_uri(), wait_until="load", timeout=120000)
                if target == HTML:
                    page.wait_for_function("()=>window.reportReady||window.reportProblem", timeout=120000)
                    require(
                        not page.evaluate("()=>window.reportProblem||null"),
                        "Plotly initialisation " + str(errors),
                    )
                page.evaluate("()=>document.fonts.ready.then(()=>true)")
                layout = page.evaluate(LAYOUT_CHECK)
                print(name, "layout", layout, flush=True)
                require(
                    layout["width"] == width
                    and layout["height"] == height
                    and layout["overflow_px"] == 0
                    and not layout["outside_viewport"]
                    and not layout["overflowing_elements"]
                    and not layout["unresolved_anchors"]
                    and not layout["duplicate_ids"],
                    "browser layout " + name,
                )
                report = dict(viewport=[width, height], layout=layout, captures=[])

                def save_capture(loc, suffix=""):
                    path = QA / (name + suffix + ".png")
                    shot = loc.screenshot(animations="disabled", timeout=90000)
                    if not suffix:
                        require(Image.open(BytesIO(shot)).size == (width, height), "viewport capture")
                    write(path, shot)
                    report["captures"].append(rel(path))

                save_capture(page)
                if target == HTML:
                    for n in range(1, len(d.interactive) + 1):
                        save_capture(page.locator(f"#figure-{n}"), f"_figure_{n}")
                    report["plotly_version"] = page.evaluate("()=>Plotly.version")
                    report["navigation"] = verify_navigation(page, mobile)
                    report["filters"] = filter_qa(page, d.interactive, name)
                    report["combinations"] = sum(x["combinations"] for x in report["filters"])
                    report["control_changes"] = sum(x["changes"] for x in report["filters"])
                    report["actions"] = [interact(page, n, mobile) for n in range(1, len(d.interactive) + 1)]
                    report["downloads"] = verify_downloads(page, d)
                    after = page.evaluate(LAYOUT_CHECK)
                    require(
                        not any(
                            after[k]
                            for k in (
                                "overflow_px",
                                "outside_viewport",
                                "overflowing_elements",
                                "unresolved_anchors",
                                "duplicate_ids",
                            )
                        ),
                        "layout after controls",
                    )
                    if mobile:
                        for btn in page.locator("button.expand").all():
                            btn.click()
                            require(btn.get_attribute("aria-expanded") == "false", "collapse table")
                else:
                    geom = page.evaluate(EXEC_GEOMETRY)
                    report["geometry"] = geom
                    require(
                        not geom["clipped"]
                        and not geom["overlap"]
                        and geom["panels"] == 4
                        and geom["metrics"] == 5
                        and 1080 <= geom["panel_width"] <= 1160
                        and geom["scripts"] == 0
                        and geom["daily_points"] == [d.forward["days"]] * 2
                        and geom["footer_bottom"] <= height
                        and layout["content_height"] <= height,
                        "executive bounds " + str(geom),
                    )
                report.update(
                    console_errors=len(errors),
                    external_requests=len(external),
                    failed_requests=len(failed),
                    document_requests=len(requests),
                    warnings=warnings,
                )
                require(
                    not errors and not external and not failed and requests == [target.as_uri()],
                    f"offline {name} console={errors}, external={external}, failed={failed}, requests={requests[:3]}",
                )
                context.close()
                summary["runs"][name] = report
                print("Verified", name, flush=True)
        finally:
            browser.close()
    write(QA / "chromium_qa.json", json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def disk_usage(path):
    total = 0
    with os.scandir(path) as entries:
        for item in entries:
            require(
                not item.is_symlink() and not getattr(item.stat(), "st_file_attributes", 0) & 0x400,
                "redirected storage " + item.path,
            )
            total += disk_usage(item.path) if item.is_dir() else item.stat().st_size
    return total


def storage():
    roots = [
        "data/bidstack_v1",
        "data/bidstack_v25_lean",
        rel(E),
        rel(OUT),
        rel(OLD),
        "reports/bidstack_v1",
        "execution",
        "reports",
    ]
    sizes = {x: disk_usage(ROOT / x) for x in roots}
    data = sum(sizes[x] for x in roots[:2])
    return dict(
        bytes=sizes,
        data_bytes=data,
        requested_bytes=sum(sizes[x] for x in roots[:4]),
        all_bidstack_bytes=sum(sizes[x] for x in roots[:6]),
        broad_bytes=data + sizes["execution"] + sizes["reports"],
    )


def protected():
    """Record exact bytes and timestamps of all protected trees, including untracked source files."""
    names = [
        "bidstack",
        "nemic",
        "tests",
        "data/bidstack_v1",
        "execution/bidstack_v1",
        "reports/bidstack_v1",
        "data/bidstack_v25_lean",
        "execution/bidstack_v25_lean",
        "configs/bidstack/v2_4_locked.json",
        rel(OUT / "WAVE_3_RESULTS.md"),
        rel(OUT / "v25_lean_campaign_results.html"),
        rel(OUT / "2027_q1_v25_lean_forward_workbench.html"),
    ]
    inventory = {}
    for name in names:
        h = sha256()
        p = ROOT / name
        paths = (
            [p]
            if p.is_file()
            else sorted(x for x in p.rglob("*") if x.is_file() and "__pycache__" not in x.parts)
        )
        for f in paths:
            h.update(
                rel(f).encode()
                + b"\0"
                + str(f.stat().st_mtime_ns).encode()
                + b"\0"
                + sha256(f.read_bytes()).digest()
            )
        inventory[name] = [len(paths), h.hexdigest()]

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf8").strip()

    diffs = {path: git("diff", "--name-only", "HEAD", "--", path) for path in ("bidstack/layer25/", "nemic/")}
    state = git("status", "--porcelain", "--", *diffs)
    require(not any(diffs.values()) and not state, "protected diff")
    return dict(inventory=inventory, diffs=diffs, status=state, head=git("rev-parse", "HEAD"))


def test_record(d):
    from xml.etree import ElementTree

    xml = QA / "repository_pytest.xml"
    if not xml.is_file():
        return {
            "source": "archived Wave 3 verification only",
            "historical": d.verify["test_results"]["repository"]["summary"],
        }
    dom = ElementTree.parse(xml)
    suite = dom.find("testsuite")
    counts = {k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")}
    counts["passed"] = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    failed = [
        node.attrib["classname"] + "::" + node.attrib["name"]
        for node in dom.iter("testcase")
        if node.find("failure") is not None or node.find("error") is not None
    ]
    known = [x["test"] for x in d.verify["test_results"]["repository"]["failed_cases"]]
    cases = [x for x in dom.iter("testcase") if x.attrib["classname"].startswith("tests.bidstack.")]
    bidstack_counts = dict(
        tests=len(cases),
        passed=sum(
            not any(x.find(tag) is not None for tag in ("failure", "error", "skipped")) for x in cases
        ),
    )
    return dict(
        command="python -m pytest -q",
        counts=counts,
        bidstack_subset=bidstack_counts,
        failed_cases=failed,
        preexisting_only=set(failed) <= set(known),
        log=rel(QA / "repository_pytest.log"),
        xml=rel(xml),
        source="Additional guarded regression in Wave 4",
    )


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode(
        "utf8"
    )


def manifest(d, qa, prose, before):
    """Extend the old registry, preserving its original bytes beside the QA evidence.

    A manifest cannot contain its own file hash. Its exact byte size is counted to a
    fixed point. The enclosing digest is printed after writing and validating it.
    """
    require(not (QA / "t").exists(), "active test scratch is not resting storage")
    if not ORIGINAL.exists():
        write(ORIGINAL, d.original_bytes)
    require(hashfile(ORIGINAL) == WAVE3, "preserved Wave 3 manifest")
    guard = protected()
    require(before == guard, "protected repository inputs changed during build")
    require(
        d.inputs == {rel(path): info(path) for path in PATHS.values()}, "input bytes changed during build"
    )
    outputs = [MD, HTML, EX, *PNGS, *sorted(x for x in QA.iterdir() if x.is_file())]
    records = {rel(p): info(p) for p in outputs}
    qa_items = {rel(p): records[rel(p)] for p in outputs if p.parent == QA}
    runs = qa["runs"]
    qa_summary = {
        k: dict(
            viewport=v["viewport"],
            overflow_px=v["layout"]["overflow_px"],
            figures=v["layout"]["figures"],
            plots=v["layout"]["plots"],
            controls=v["layout"]["controls"],
            control_changes=v.get("control_changes", 0),
            combinations=v.get("combinations", 0),
            downloads=v.get("downloads", {}).get("verified_files", 0),
            toc_links=len(v.get("navigation", {}).get("toc", [])),
            external_requests=v["external_requests"],
            failed_requests=v["failed_requests"],
            console_errors=v["console_errors"],
            warnings=len(v["warnings"]),
        )
        for k, v in runs.items()
    }
    qa_summary["executive_visual"].update(runs["executive_visual"]["geometry"])
    verified = dict(
        reconciliation=dict(
            status="passed",
            sealed_sha256=SEALED,
            source_count=len(d.inputs),
            numerical_comparisons=sum(x["values"] for x in CHECKS.values()),
            groups=CHECKS,
            relative_tolerance=0,
            exact_input_bytes=True,
            method="Exact inventory hash, exact categorical keys, absolute tolerances on floating-point reductions.",
        ),
        chromium=dict(
            version=qa["version"], offline=True, pages=qa_summary, details=rel(QA / "chromium_qa.json")
        ),
        external_requests=sum(z["external_requests"] for z in runs.values()),
        failed_requests=sum(z["failed_requests"] for z in runs.values()),
        console_errors=sum(z["console_errors"] for z in runs.values()),
        anchors_downloads_validated=all(
            len(runs[view]["navigation"]["toc"]) == len(SECTIONS)
            and runs[view]["downloads"]["verified_files"] == len(PATHS) + len(PNGS) + 1
            for view in ("desktop", "mobile")
        ),
        publication_figures=d.png_checks,
        strict_prose_lint=prose,
        original_campaign_pytest={key: val["summary"] for key, val in d.verify["test_results"].items()},
        guarded_regression=test_record(d),
        offline_workbook_crlf_reproduced_in_memory=True,
        model_calls=0,
        lp_dispatch_calls=d.lp,
        no_retraining=True,
        layer25_and_nemic_diff_empty=True,
        protected_before_equals_after=True,
        protected=guard,
        inventory_method="Sorted file path, mtime_ns and SHA-256, excluding __pycache__.",
        storage_at_campaign_seal=d.verify["measured_storage"],
        wave3_scope_note="The new report files and extended report manifest change the live size and manifest "
        "relative to Wave 3. Its byte-identical original manifest is retained under qa. "
        "No original campaign evidence or frozen outputs were re-signed.",
    )
    require(verified["anchors_downloads_validated"], "download and navigation summary")
    manifest = dict(d.original)
    manifest["inputs"] = dict(d.original["inputs"], **{k: r["sha256"] for k, r in d.inputs.items()})
    manifest["outputs"] = dict(d.original["outputs"], **{k: r["sha256"] for k, r in records.items()})
    manifest.update(
        promoted=False,
        source_evidence=d.inputs,
        generated_files=records,
        verification=verified,
        wave4=dict(
            original_manifest_sha256=WAVE3,
            original_manifest_copy=rel(ORIGINAL),
            generator={rel(Path(__file__).resolve()): info(Path(__file__).resolve())},
            archive=d.archive,
            runtime=d.runtime,
            report=rel(HTML),
            markdown=rel(MD),
            executive=rel(EX),
            qa_bytes=sum(x["bytes"] for x in qa_items.values()),
            qa_inventory_sha256=snapshot(qa_items),
            sha256_method="SHA-256 of raw bytes. QA inventory = SHA-256 of Python json.dumps of "
            "the QA path/bytes/hash map with sort_keys=True. Manifest digest is external.",
        ),
    )
    for kind in ("inputs", "outputs"):
        for name, expected in manifest[kind].items():
            require(hashfile(ROOT / name) == expected, "manifest " + name)
    base = storage()
    prior = MAN.stat().st_size
    length = 0
    for _ in range(12):
        delta = length - prior
        calculated = {**base, "bytes": dict(base["bytes"])}
        for key in ("requested_bytes", "broad_bytes", "all_bidstack_bytes"):
            calculated[key] += delta
        for key in ("reports", rel(OUT)):
            calculated["bytes"][key] += delta
        require(
            calculated["broad_bytes"] < d.protocol["storage_stop_bytes"] < d.protocol["hard_cap_bytes"],
            "resting budget",
        )
        manifest["storage"] = dict(
            **calculated, ceiling_bytes=d.protocol["hard_cap_bytes"], manifest_bytes=length
        )
        content = dump(manifest)
        if len(content) == length:
            break
        length = len(content)
    else:
        raise ValueError("Manifest length failed to converge")
    write(MAN, content)
    require(read_json(MAN) == manifest and len(content) == MAN.stat().st_size, "manifest round trip")
    require(storage() == calculated, "final resting bytes")
    for path in outputs:
        require(info(path) == records[rel(path)], "sealed output " + path.name)
    print("Resting storage", json.dumps(calculated, sort_keys=True))
    print("QA inventory", manifest["wave4"]["qa_bytes"], manifest["wave4"]["qa_inventory_sha256"])
    for path in [Path(__file__).resolve(), *outputs, MAN]:
        print(rel(path), path.stat().st_size, hashfile(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--check", action="store_true", help="Reconcile sealed sources only. No writes.")
    choice.add_argument(
        "--draft", action="store_true", help="Render and lint without browser QA or manifest changes."
    )
    args = parser.parse_args()
    d = reconcile()
    if args.check:
        return
    before = protected()
    totals = storage()
    require(
        totals["broad_bytes"] + 100_000_000 < d.protocol["storage_stop_bytes"],
        "space for report and captures",
    )
    render_pngs(d)
    raw = report_markdown(d)
    write(MD, raw)
    prose = lint()
    write(EX, executive(d))
    write(HTML, render_report(d, raw))
    if not args.draft:
        qa = browser_qa(d)
        manifest(d, qa, prose, before)


if __name__ == "__main__":
    main()
