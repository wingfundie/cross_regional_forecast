"""Build Stage A research editions, evidence, figures and a verification manifest.

Run python scripts/build_bidstack_research_report.py for frozen editions with Chromium QA.
Use --figures-only to redraw verified evidence without replaying the two forecasts.
Use --html-only to skip QA, or --refresh-evidence to regenerate evidence and PNGs.
Publishing requires Markdown, beautifulsoup4 and Plotly. QA uses Playwright Chromium.
No training, network calls, updates to source data or writes to model caches.
"""

from __future__ import annotations

import argparse
from base64 import b64decode, b64encode
from html import escape
import re
import runpy
from collections import Counter
import hashlib
import json
from math import comb
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.text import Text
from matplotlib.ticker import StrMethodFormatter
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
D = ROOT / "data/bidstack_v1"
E = ROOT / "execution/bidstack_v1"
C = ROOT / "configs/bidstack"
OUT = ROOT / "reports/bidstack_v1/research_report"
EV, FIG = OUT / "evidence", OUT / "figures"
CER = ROOT / "reports/congestion_attribution_v1/evidence/context/lgc_quarterly.csv"
REGIONS = ["NSW1", "QLD1", "VIC1", "SA1", "TAS1"]
OTHER = "Non-gentailer gas"
PORTS = ["AGL", "Origin", "EnergyAustralia", "Alinta", "Snowy Hydro", OTHER]
PLANTS = dict(
    BAYSW="Bayswater",
    LOYYANGA="Loy Yang A",
    ERARING="Eraring",
    DDPS1="Darling Downs",
    MP="Mt Piper",
    TALLAWAR="Tallawarra",
    LOYYB="Loy Yang B",
    BRAEMARA="Braemar 1",
    SNOWY1="Tumut 3",
    COLONGRA="Colongra",
)
CURVE = ["q_0", "q_100", "q_300", "offered_mw"]
BANDS = ["le_0_mw", "gt_0_le_100_mw", "gt_100_le_300_mw", "gt_300_mw"]


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def digest(p, expected=None):
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    if expected and actual != expected:
        raise ValueError(f"Hash mismatch for {p}")
    return actual


def records(df):
    return df.astype(object).where(df.notna(), None).to_dict("records")


def roster():
    r = pd.read_csv(C / "station_roster.csv")
    r = r.loc[r.active_in_stage_a].copy()
    r["portfolio"] = np.where(
        r.cohort_tier.eq("flagship"),
        r.portfolio_resolved.replace({"Other": OTHER}),
        np.where(r.is_vre_pool, "Wind and solar", "Other pools"),
    )
    return r


def fleet_summary(r, expected):
    # The inventory counts every DUID active at any point, once at its last identity.
    units = r.sort_values("valid_to").drop_duplicates("DUID", keep="last")
    group = units.groupby(["region_id", "cohort_tier", "portfolio"])
    result = group.agg(
        stations=("station", "nunique"),
        duids=("DUID", "size"),
        entities=("model_entity", "nunique"),
        registered_mw=("registered_mw", "sum"),
    )
    f = result.xs("flagship", level=1)
    np.testing.assert_equal(
        [
            int(f.stations.sum()),
            int(f.duids.sum()),
            float(f.registered_mw.sum()),
            len(units),
            float(result.registered_mw.sum() - f.registered_mw.sum()),
        ],
        [
            expected[k]
            for k in (
                "flagship_stations",
                "flagship_duids",
                "flagship_mw",
                "active_duids_total",
                "residual_mw",
            )
        ],
    )
    return result.reset_index()


def summarize_profiles(data, scenario):
    rows = []
    for level in ("station", "portfolio"):
        keys = ["portfolio", "region_id", "station"] if level == "station" else ["portfolio"]
        # Sum simultaneously reporting assets before taking time means. A station
        # without a bid row is never assigned a fabricated zero observation.
        hourly = data.groupby(keys + ["hour_start"], observed=True)[CURVE].sum()
        group = hourly.groupby(level=keys, observed=True)
        means = group.mean()
        means["sample_hours"] = group.size()
        means["scope"] = level
        rows.append(means.reset_index())
    x = pd.concat(rows, ignore_index=True)
    x["station_name"] = x.station.map(PLANTS).fillna(x.station)
    x["scenario"] = scenario
    x[BANDS] = np.diff(x[CURVE].to_numpy(), axis=1, prepend=0)
    if x[BANDS].min().min() < -1e-7:
        raise ValueError("Non-monotone offer curve")
    return x[
        [
            "scenario",
            "scope",
            "portfolio",
            "region_id",
            "station",
            "station_name",
            "sample_hours",
            *CURVE,
            *BANDS,
        ]
    ]


def replay_profile(m, label, r):
    from bidstack.layer3.engine import restore, MW

    print("Replaying", label, flush=True)
    fleet = restore(m)
    entities = fleet.draws.entities
    n = m["n_paths"]
    values = np.zeros((len(m["dates"]), 6, len(entities), len(MW)))
    for i in range(n):
        # Unrounded half-hour values used by the risk screen. The public export
        # rounds to 1/1024 MW. Pair consecutive slots before taking hourly means.
        path = fleet.trained.path(i, "evening")
        values += path.reshape(len(path), 6, 2, len(entities), len(MW)).mean(axis=2)
    values /= n
    avg = pd.DataFrame(values.mean(axis=(0, 1)), columns=MW)
    regional = avg.groupby(entities.region_id.to_numpy()).sum().loc[REGIONS]
    check = regional[[f"q_{k}" for k in m["prices"]]].to_numpy().T
    np.testing.assert_allclose(check, m["mean_depth_mw"], rtol=0, atol=1e-6)
    flag = entities.cohort_tier.eq("flagship").to_numpy()
    data = pd.DataFrame(values[:, 1:, flag].reshape(-1, len(MW)), columns=MW)[CURVE]
    data["model_entity"] = np.tile(entities.model_entity[flag], len(m["dates"]) * 5)
    data["hour_start"] = np.repeat(np.arange(len(m["dates"]) * 5), flag.sum())
    data = data.merge(r, validate="many_to_one")
    result = summarize_profiles(data, label)
    result["paths"] = n
    return result, float(np.max(np.abs(check - m["mean_depth_mw"])))


def profiles(h, runs):
    r = (
        roster()
        .query("cohort_tier == 'flagship'")[["model_entity", "station", "portfolio", "region_id"]]
        .drop_duplicates()
    )
    observed = h.loc[
        h.cohort_tier.eq("flagship") & h.hour_start.dt.hour.between(16, 20),
        ["hour_start", "model_entity", *CURVE],
    ].copy()
    observed[CURVE] = observed[CURVE].astype(float)
    observed = observed.merge(r, validate="many_to_one")
    history = summarize_profiles(observed, "observed")
    history["paths"] = 1
    frames, errors = [history], {}
    for label, m in runs.items():
        frame, errors[label] = replay_profile(m, label, r)
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    print(df.groupby(["scenario", "scope"]).size(), errors, flush=True)
    return df, errors


def load_runs(summary):
    from bidstack.layer3.engine import read_manifest

    runs = {}
    for name in ["reference", "stress"]:
        path = ROOT / summary[name + "_manifest"]
        digest(path, summary[name + "_sha256"])
        m = read_manifest(path)
        if (m["regions"], m["n_paths"], m["seed"], m["predictor"]) != (
            REGIONS,
            summary["paths"],
            summary["seed"],
            summary["predictor"],
        ):
            raise ValueError(name)
        runs[name] = m
    return runs


def rolling(summary):
    """Rebuild scores from folds, keeping the partial first quarter out of selection."""
    from bidstack.promotion import choose

    folds, audits, rows = [], [], []
    for name, sha in summary["folds"].items():
        p = E / "folds" / name
        digest(p, sha)
        f = read(p)
        folds.append(f)
        audits.append({k: v for k, v in f.items() if k not in ("scores", "station_evening", "oof")})
        for model, regions in f["scores"].items():
            for region, s in regions.items():
                (overnight,) = [
                    v for v in s["point"] if v["period"] == "overnight" and v["knot"] == "q_75"
                ]
                dist = s["distribution"]
                rows.append(
                    dict(
                        quarter=f["quarter"],
                        lead=f["lead"],
                        mode=f["mode"],
                        region=region,
                        model=model,
                        diagnostic=f["diagnostic"],
                        **{
                            k: s[k]
                            for k in (
                                "evening",
                                "tightest",
                                "solar",
                                "shape",
                                "flat",
                                "lgc",
                                "days",
                                "clean_evening",
                                "excluded_apc_suspension_days",
                            )
                        },
                        overnight_75=overnight["mae_mw"],
                        overnight_n=overnight["n"],
                        **{
                            k: np.mean(dist[k])
                            for k in ("crps", "coverage80", "width80", "p10", "p50", "p90")
                        },
                        **s["events"],
                    )
                )
    # choose() reads and compares rolling_scores when the freeze exists.
    freeze = read(E / "stage_a_freeze.json")
    if any(summary[k] != v for k, v in freeze.items()):
        raise ValueError("Inconsistent freeze")
    routes, _, reference = choose(folds)
    if routes != summary["routes"] or reference != summary["aggregate"]:
        raise ValueError("Route or score mismatch")
    full = pd.DataFrame(rows).rename(columns={"count_bias": "bias"})
    outer = full[~full.diagnostic].drop(columns="diagnostic")
    keys = ["mode", "lead", "model"]
    g = outer.groupby(keys)
    stats = g.mean(numeric_only=True)
    stats["region_quarters"] = g.size()
    if not stats.region_quarters.eq(15).all():
        raise ValueError("Unequal quarter support")
    for col in (
        "hits",
        "observed",
        "expected",
        "misses",
        "false_alarms",
        "days",
        "overnight_n",
        "excluded_apc_suspension_days",
    ):
        stats[col] = g[col].sum()
    np.testing.assert_allclose(
        (stats.expected - stats.observed) / stats.region_quarters, stats.bias, atol=1e-12
    )
    stats["recall"] = stats.hits / stats.observed.replace(0, np.nan)
    stats["precision"] = stats.hits / (stats.hits + stats.false_alarms).replace(0, np.nan)
    stats["shape_lift_mw"] = stats.flat - stats["shape"]
    stats["shape_lift_pct"] = 100 * stats.shape_lift_mw / stats.flat
    stats["evening_skill_vs_p0"] = 1 - stats.evening / stats.xs("P0", level=2).evening
    stats = stats.reset_index()
    for row in reference:
        v = stats.set_index(keys).loc[tuple(row[k] for k in keys)]
        for k in row.keys() - set(keys):
            np.testing.assert_allclose(v[k], row[k], atol=1e-9, rtol=0)
    competition = stats[stats.model.isin(["P0", "B1", "B2", "C1"])].copy()
    ablation = stats[stats.model.str.startswith("B2")].copy()
    ablation[["donor", "repricing"]] = ablation.model.replace({"B2": "B2_shared_tiered"}).str.split(
        "_", expand=True
    )[[1, 2]]
    winners = []
    for (lead, region), v in outer.query("mode=='B'").groupby(["lead", "region"]):
        result = dict(lead=lead, region=region, winner=routes[str(lead)][region])
        for model in ("B1", "B2", "C1", "P0"):
            scores = v[v.model == model]
            result[model + "_evening"] = scores.evening.mean()
            result[model + "_selection_loss"] = (scores.evening + scores.tightest).mean() / 2
        holdout = summary["confirmation"]["regions"].get(region) if lead == 1 else None
        if holdout:
            result.update(
                holdout_days=holdout["days"],
                holdout_mean_mw=holdout["mean_mw"],
                **{"holdout_" + k: val for k, val in holdout["mae"].items()},
            )
        winners.append(result)
    return competition, pd.DataFrame(winners), ablation, audits, full


def annual_profiles(h, phase2, blocks):
    from bidstack.pipeline import diagnostics

    z = h[(h.hour_start.dt.month != 7) & (h.maxavail_mw > 0)].copy()
    z["hour"] = z.hour_start.dt.hour
    z["fy"] = z.calendar_date.dt.to_period("Q-JUN").dt.qyear
    group = z.groupby(["model_entity", "fuel", "hour", "fy"], observed=True)[
        ["q_100", "maxavail_mw"]
    ].sum()
    shape = (group.q_100 / group.maxavail_mw).unstack().dropna()
    shift = (
        (shape[2026] - shape[2025])
        .abs()
        .groupby(level=[0, 1], observed=True)
        .mean()
        .rename("mean_abs_change")
        .reset_index()
    )
    for fuel, val in phase2["profile_mae_share"].items():
        np.testing.assert_allclose(shift.loc[shift.fuel == fuel, "mean_abs_change"].median(), val)
    residual = diagnostics(blocks)
    for lead, v in residual.groupby("lead"):
        np.testing.assert_allclose(
            v.correlation.median(), phase2["residuals"]["correlation"][str(lead)]
        )
    shift["technology"] = shift.fuel.astype(object).replace({"wind": "VRE", "solar": "VRE"})
    tech = shift.groupby("technology").mean_abs_change.agg(["median", "size"]).reset_index()
    summary = (
        residual.groupby("lead")
        .agg(
            entities=("n", "size"),
            pairs=("n", "sum"),
            correlation=("correlation", "median"),
            slope=("slope", "median"),
        )
        .reset_index()
    )
    return pd.concat([tech, summary], ignore_index=True), records(residual), records(shift)


def regime_series(phase2):
    from bidstack.pipeline import read_panel
    from bidstack.analytics.decomposition import case_e

    v = read_panel("vre_lgc_hourly")
    fiscal = case_e(v, ("fiscal_year",))
    for k in ("s_deep", "s_sub_lgc", "s_LGC", "s_zero", "s_pos", "offered_mw"):
        np.testing.assert_allclose(fiscal[k], pd.DataFrame(phase2["case_E"])[k], atol=1e-9, rtol=0)
    quarters = case_e(v, ("quarter",))
    quarters["period"] = quarters.pop("quarter").dt.asfreq("Q-DEC").astype(str)
    lgc = pd.read_csv(CER)
    combined = (
        lgc[["period", "value", "source_url"]]
        .rename(columns={"value": "lgc_aud_per_certificate"})
        .merge(quarters, how="left", on="period", validate="one_to_one")
    )
    fiscal["period"] = ["FY2025 (August to June)", "FY2026"]
    return pd.concat([combined, fiscal], ignore_index=True).drop(
        columns=["sigma_lgc", "fiscal_year"]
    ), records(lgc)


def attribution(summary, runs):
    bridge = summary["shapley"]
    rows = []
    for measure in ("mean_depth_mw", "tight_days"):
        a = bridge[measure]
        subsets = np.array(a["subsets"])
        if len(subsets) != 2 ** len(bridge["pillars"]):
            raise ValueError("Incomplete coalitions")
        for i, name in enumerate(bridge["pillars"]):
            bit = 1 << i
            value = sum(
                (subsets[s | bit] - subsets[s]) / (5 * comb(4, s.bit_count()))
                for s in range(32)
                if not s & bit
            )
            np.testing.assert_allclose(value, a["contributions"][name], atol=1e-12, rtol=0)
        np.testing.assert_allclose(
            sum(map(np.array, a["contributions"].values())), a["delta"], atol=1e-9, rtol=0
        )
        for i, price in enumerate(summary["prices"]):
            for j, region in enumerate(REGIONS):
                row = dict(
                    measure=measure,
                    region=region,
                    price=price,
                    reference=a["reference"][i][j],
                    stress=a["scenario"][i][j],
                    delta=a["delta"][i][j],
                    **{k: v[i][j] for k, v in a["contributions"].items()},
                )
                for label, m in runs.items():
                    if measure == "tight_days":
                        (risk,) = [
                            v
                            for v in m["risk"]
                            if v["mode"] == "coupled"
                            and v["price"] == price
                            and v["region_id"] == region
                        ]
                        observed = risk["mean"]
                    else:
                        observed = m[measure][i][j]
                    np.testing.assert_allclose(observed, row[label], atol=1e-6, rtol=0)
                rows.append(row)
    return pd.DataFrame(rows)


def extract_evidence():
    from bidstack.pipeline import verify_inputs, read_panel
    from bidstack.analytics import decomposition as dec
    import pyarrow.parquet as pq

    verify_inputs()
    source_names = dict(
        phase0="phase0_sandbox_manifest",
        ingest="stage_a_ingest_summary",
        layer1_layer25="layer1_layer25_manifest",
        phase2="phase2_analytics_summary",
        phase4="phase4_backtest_summary",
        phase5="phase5_forward_summary",
        verification="stage_a_verification",
        holdout="q3_2026_confirmation",
    )
    m = {k: read(E / (v + ".json")) for k, v in source_names.items()}
    m["source_sha256"] = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for p in [
            *(E / (v + ".json") for v in source_names.values()),
            *C.glob("*.csv"),
            C / "v2_4_locked.json",
            CER,
        ]
    }
    p2, p4, p5 = m["phase2"], m["phase4"], m["phase5"]
    for base, files in [
        (ROOT, m["verification"]["sha256"]),
        (E / "analytics", p2["files"]),
        (D / "phase0_sandbox_audit", m["holdout"]["inputs"]),
        (ROOT, p2["sha256"]),
    ]:
        for path, sha in files.items():
            digest(base / path.replace(chr(92), "/"), sha)
    if m["holdout"] != p4["confirmation"]:
        raise ValueError("Confirmation changed")
    digest(E / "rolling_scores.csv", p4["inputs"]["rolling_scores.csv"])
    m["config"] = read(C / "v2_4_locked.json")
    for name in ["coal_priors", "corporate_ledger"]:
        m[name] = records(pd.read_csv(C / (name + ".csv")))
    files = [p for p in D.rglob("*") if p.is_file()]
    storage = Counter()
    detail = Counter()
    for p in files:
        parts = p.relative_to(D).parts
        storage[parts[0]] += p.stat().st_size
        if parts[0] == "stage_a":
            detail[parts[1]] += p.stat().st_size
    m["storage"] = dict(
        bytes_by_category=dict(sorted(storage.items())),
        stage_a_bytes_by_category=dict(sorted(detail.items())),
        total_bytes=sum(storage.values()),
        at_export_bytes=p5["storage_bytes"],
    )
    m["parquet_rows"] = {
        k: pq.ParquetFile(D / k).metadata.num_rows
        for k in ["diurnal_library.parquet", "blocks.parquet", "weather_vre_15yr.parquet"]
    }
    if m["parquet_rows"]["diurnal_library.parquet"] != p2["shape_rows"]:
        raise ValueError("Diurnal library mismatch")
    runs = load_runs(p5)
    m["forecast_runs"] = {
        name: {
            k: v
            for k, v in run.items()
            if k not in ("paths", "sampled_dates", "reference", "sources")
        }
        for name, run in runs.items()
    }
    tables = {
        "fleet_cohort_summary": fleet_summary(roster(), m["phase0"]["roster"]),
        "q1_2027_forecast_shapley": attribution(p5, runs),
    }
    (
        tables["phase4_rolling_scorecard"],
        tables["phase4_regional_winners"],
        tables["phase4_ablation_2x3"],
        m["fold_audits"],
        full,
    ) = rolling(p4)
    m["fold_scores"] = records(full[full.model.isin(["P0", "B1", "B2", "C1"])])
    tables["lgc_vre_regime_shift"], m["cer"] = regime_series(p2)
    blocks = pd.read_parquet(D / "blocks.parquet")
    if len(blocks) != p2["block_rows"]:
        raise ValueError("Block count mismatch")
    m["historical_changes"] = {}
    for key, fn in [("A", dec.case_a), ("B", dec.case_b), ("C", dec.case_c)]:
        changes = fn(blocks)
        changes = changes[changes.block_id.str.startswith("B4") & changes.knot.eq("q_100")]
        m["historical_changes"][key] = records(changes)
    h = read_panel("entity_hourly")
    (tables["phase2_diurnal_residuals"], m["entity_residuals"], m["entity_diurnal"]) = (
        annual_profiles(h, p2, blocks)
    )
    m["method"] = dict(
        profiles="16:00 to 21:00 NEM time. Mean hourly MW across reporting hours. Sum concurrent observations within each portfolio before averaging. Forecast means cover all days and paths, using unrounded paired half-hour values. Observations span August 2024 to June 2026. Forecasts span January to March 2027.",
        risk="15:00 to 21:00 NEM time. A tight day has at least one negative coupled margin. Historical dispatch limits are conditional outputs.",
        fleet="Last dated record per active DUID across the inventory. Includes predecessor registrations. Forward runs use the final cross-section.",
        rolling="Equal-weight quarter-region means except event and sample counts, which are sums. Coverage and skill are fractions. Bias is expected minus observed tight days per region-quarter. The overnight diagnostic is MAE at A$75/MWh. Positive shape lift means flat MAE exceeds hourly MAE.",
        diurnal="Median across entities of mean absolute FY25 to FY26 change in hourly Q(100) / available MW, matched August to June. VRE combines wind and solar. Correlation uses lagged 28-day medians of residuals against a trailing 91-day median.",
        vre="CER close by calendar quarter. March and December 2024 use subsequent opening values. Regime shares weight hourly MW by native interval counts. FY25 omits July. The first historical quarter starts in August.",
    )
    EV.mkdir(exist_ok=True, parents=True)
    for name, df in tables.items():
        df.to_csv(EV / (name + ".csv"), index=False)
    print("Fold, aggregate, provenance and attribution checks passed", flush=True)
    tables["flagship_station_profiles"], m["replay_max_abs_error_mw"] = profiles(h, runs)
    tables["flagship_station_profiles"].to_csv(EV / "flagship_station_profiles.csv", index=False)
    m["tables"] = {k: records(df) for k, df in tables.items()}
    m["csv_sha256"] = {k: digest(EV / (k + ".csv")) for k in tables}
    (EV / "master_metrics.json").write_text(
        json.dumps(m, ensure_ascii=False, indent=2, allow_nan=False, default=str) + "\n",
        encoding="utf-8",
    )
    return m


# Figure design. The same text geometry is used for rendering and validation.
INK, MID, GRID = "#142f47", "#496378", "#dce5ea"
TEAL, COPPER, SKY, GOLD = "#007d78", "#b35431", "#508abe", "#db9c39"
COLORS = [INK, TEAL, SKY, COPPER, GOLD, "#74659a", "#8eb9ad", "#ccd6de"]
HISTORY = "August 2024–June 2026"
TEST = "October 2025–June 2026"
NAMES = [
    "flagship_fleet_composition",
    "lgc_collapse_and_vre_regimes",
    "diurnal_flex_and_residual_decay",
    "rolling_backtest_scorecard",
    "variance_split_and_ablation",
    "q1_2027_risk_and_shapley",
    "flagship_gentailer_profiles",
]


def canvas(title, subtitle, source, note, height=7):
    fig = plt.figure(figsize=(13, height), dpi=200, facecolor="white")
    fig.text(0.037, 0.925, title, size=20, weight="bold", color=INK)
    fig.text(0.038, 0.868, subtitle, size=12, color=MID)
    fig.add_artist(
        plt.Line2D([0.038, 0.964], [0.112, 0.112], transform=fig.transFigure, color=GRID, lw=1)
    )
    fig.text(0.038, 0.071, note, color=INK, size=10)
    fig.text(0.038, 0.032, "Source  " + source, color=MID, size=9.4)
    return fig


def panel(fig, rect, title, xgrid=True):
    ax = fig.add_axes(rect)
    ax.set_title(title, loc="left", pad=15, size=13, weight="bold")
    ax.tick_params(length=0, pad=7)
    ax.set_axisbelow(True)
    ax.grid(axis="x" if xgrid else "y", color=GRID, lw=0.8)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    return ax


def legend(fig, labels, colors, x=0.038, y=0.825, ncol=None):
    fig.legend(
        [Patch(color=c) for c in colors],
        labels,
        loc="upper left",
        bbox_to_anchor=(x, y),
        borderaxespad=0,
        ncol=ncol or len(labels),
        handlelength=1.2,
        handleheight=0.85,
        columnspacing=1.65,
        handletextpad=0.5,
        fontsize=10,
        frameon=False,
    )


def save(fig, no):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = []
    for item in fig.findobj(Text):
        if not item.get_visible() or not item.get_text().strip():
            continue
        box = item.get_window_extent(renderer)
        if not fig.bbox.contains(*box.min) or not fig.bbox.contains(*box.max):
            raise ValueError(f"Clipped {no}: {item.get_text()}")
        for label, other in boxes:
            if box.overlaps(other):
                raise ValueError(f"Overlapping text in {no}: {label} / {item.get_text()}")
        boxes.append((item.get_text(), box))
    path = FIG / f"fig{no:02}_{NAMES[no-1]}.png"
    fig.savefig(path, facecolor="white", dpi=200)
    plt.close(fig)
    with Image.open(path) as im:
        pixels = np.asarray(im.convert("RGB"))
        white = (pixels == 255).all(2)
        if not (
            im.width == 2600
            and 1.4 < im.width / im.height < 2.1
            and 0.50 < white.mean() < 0.99
            and white[[0, -1]].all()
            and white[:, [0, -1]].all()
            and abs(im.info["dpi"][0] - 200) < 0.1
        ):
            raise ValueError(path)
        print(path.name, im.size, len(boxes), "text labels checked", flush=True)


def chart_fleet(data):
    fig = canvas(
        "Registered capacity across the five regions",
        "MW · " + HISTORY,
        "AEMO unit registrations and Stage A station roster.",
        "The 52 flagship stations are shown by portfolio. The inventory counts each unit active during the window once.",
    )
    groups = PORTS + ["Wind and solar", "Other pools"]
    chart = (
        data.pivot(index="region_id", columns="portfolio", values="registered_mw")
        .reindex(index=REGIONS, columns=groups)
        .fillna(0)
    )
    legend(fig, groups, COLORS, ncol=4)
    ax = panel(fig, [0.096, 0.20, 0.85, 0.47], "")
    y = np.arange(5)
    left = np.zeros(5)
    for group, color in zip(groups, COLORS):
        ax.barh(y, chart[group], left=left, height=0.63, color=color, edgecolor="white", lw=0.6)
        left += chart[group].to_numpy()
    for i, v in enumerate(left):
        ax.text(v + 300, i, f"{v:,.0f}", va="center", weight="bold")
    ax.set_yticks(y, [r[:-1] for r in REGIONS])
    ax.invert_yaxis()
    ax.set_xlim(0, 31000)
    ax.set_xticks(range(0, 31000, 5000))
    save(fig, 1)


def chart_lgc(data):
    fig = canvas(
        "Certificate prices and renewable bidding patterns",
        "A$ per certificate and share of offered volume · October 2021–June 2026",
        "Clean Energy Regulator quarterly reports and AEMO wind and solar offers across nine pools.",
        "March and December 2024 use the next opening price. Historical peg windows vary with the interpolated certificate price.",
    )
    ax = panel(fig, [0.081, 0.215, 0.37, 0.49], "Quarter-end LGC price", False)
    x = data.dropna(subset=["lgc_aud_per_certificate"])
    price = x.lgc_aud_per_certificate.to_numpy()
    ax.plot(np.arange(len(x)), price, color=TEAL, marker="o", lw=2.4, ms=5)
    ax.set_xticks([0, 4, 8, 12, 16], ["Dec 2021", "2022", "2023", "2024", "2025"])
    ax.set_ylim(0, 75)
    ax.set_xlim(-0.4, 19.15)
    for i in [price.argmax(), price.argmin(), len(price) - 1]:
        ax.annotate(
            f"{price[i]:.2f}",
            (i, price[i]),
            xytext=((-6, 21) if i == 17 else (7, 11)),
            textcoords="offset points",
            ha="center",
            size=10,
            weight="bold",
        )
    ax = panel(fig, [0.585, 0.215, 0.37, 0.49], "Wind and solar offers by regime", False)
    cols = ["s_deep", "s_sub_lgc", "s_LGC", "s_zero", "s_pos"]
    v = data[data.period.str.match(r"^\d") & data.s_LGC.notna()]
    bottom = np.zeros(len(v))
    for k, color in zip(cols, [INK, TEAL, GOLD, SKY, COPPER]):
        ax.bar(range(len(v)), v[k] * 100, bottom=bottom, width=0.77, color=color)
        bottom += v[k].to_numpy() * 100
    ax.set_xticks(range(len(v)), [s[-2:] + "\n" + s[:4] for s in v.period], size=9)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
    legend(
        fig,
        ["Deep", "Below peg", "Pegged", "Near zero", "Positive"],
        [INK, TEAL, GOLD, SKY, COPPER],
        0.46,
        0.838,
    )
    fig.text(0.081, 0.79, "Renewable offers begin in August 2024", size=10, color=MID)
    save(fig, 2)


def chart_diurnal(data):
    fig = canvas(
        "Hourly offer shifts and the persistence of evening errors",
        "Percentage points and correlation · " + HISTORY,
        "AEMO offers and Stage A hourly and daily comparisons at A$100/MWh.",
        "Hourly changes compare August to June in both years. Evening errors use a trailing 91-day median as the benchmark.",
    )
    ax = panel(fig, [0.132, 0.208, 0.332, 0.50], "Median absolute hourly share change")
    v = (
        data.dropna(subset=["technology"])
        .set_index("technology")
        .loc[["black_coal", "brown_coal", "gas", "hydro", "battery", "VRE"]]
    )
    ax.barh(range(6), 100 * v["median"], height=0.56, color=[INK, INK, INK, INK, TEAL, INK])
    ax.set_yticks(
        range(6), ["Black coal", "Brown coal", "Gas", "Hydro", "Battery", "Wind and solar"]
    )
    ax.set_xlim(0, 15.5)
    ax.invert_yaxis()
    for i, val in enumerate(v["median"]):
        ax.text(val * 100 + 0.27, i, f"{val*100:.2f}", va="center")
    ax = panel(fig, [0.588, 0.208, 0.361, 0.50], "Correlation with the prior 28-day median")
    ax.axvline(0, color=MID, lw=1)
    v = data.dropna(subset=["lead"]).sort_values("lead")
    ax.set_xticks(np.arange(-0.1, 0.41, 0.1))
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.1f}"))
    ax.set_xlim(-0.19, 0.43)
    ax.barh([0, 1], v.correlation, height=0.39, color=[TEAL, COPPER])
    ax.set_yticks([0, 1], ["T−1", "T−90"])
    ax.set_ylim(1.6, -0.6)
    for i, val in enumerate(v.correlation):
        ax.text(
            val + 0.014 * np.sign(val),
            i,
            f"{val:+.3f}",
            va="center",
            ha="left" if val > 0 else "right",
            weight="bold",
        )
    save(fig, 3)


def chart_scores(scores, winners):
    fig = canvas(
        "Evening offer errors and regional model selection",
        "Mean absolute error in MW · " + TEST,
        "Stage A rolling backtest, three full quarters and five regions. One conditional path and five archive draws.",
        "Selection also tests the tightest half-hour, quarterly consistency, solar error and probabilistic scores. A lower evening error alone is insufficient.",
    )
    legend(fig, ["P0", "B1", "B2", "C1"], [MID, INK, COPPER, TEAL], 0.113, 0.836)
    ax = panel(fig, [0.128, 0.207, 0.457, 0.493], "Evening peak error")
    for j, (model, color) in enumerate(zip(["P0", "B1", "B2", "C1"], [MID, INK, COPPER, TEAL])):
        v = scores[scores.model == model].sort_values(["mode", "lead"], ascending=[True, False])
        y = np.arange(4) + (j - 1.5) * 0.191
        ax.barh(y, v.evening, color=color, height=0.142)
        for a, b in zip(y, v.evening):
            ax.text(b + 20, a, f"{b:,.1f}", va="center", size=9.3)
    ax.set_yticks(
        range(4),
        ["Conditional\nT−90", "Conditional\nT−1", "Archive proxy\nT−90", "Archive proxy\nT−1"],
    )
    ax.set_xlim(0, 1770)
    ax.set_xticks([0, 500, 1000, 1500])
    ax.set_ylim(3.47, -0.47)
    ax = panel(fig, [0.686, 0.205, 0.274, 0.495], "Selected archive models")
    ax.set_axis_off()
    for j, lead in enumerate([90, 1]):
        x = 0.45 + j * 0.355
        ax.text(x, 0.94, f"T−{lead}", ha="center", weight="bold")
        for i, r in enumerate(REGIONS):
            label = winners[(winners.lead == lead) & (winners.region == r)].winner.item()
            y = 0.80 - i * 0.171
            if j == 0:
                ax.text(0, y, r[:-1], va="center")
            ax.add_patch(
                plt.Rectangle(
                    (x - 0.166, y - 0.073), 0.332, 0.146, color=TEAL if label == "C1" else INK
                )
            )
            ax.text(x, y, label, color="white", weight="bold", ha="center", va="center")
    save(fig, 4)


def chart_variance(variance, ablation):
    fig = canvas(
        "Input uncertainty and the effect of donor selection",
        "Share of squared error and mean absolute error in MW · " + TEST,
        "Stage A paired B1 losses and B2 donor and repricing tests, five regions across three full quarters.",
        "Layer 1 is the increase in squared error over the conditional case, divided by archive error. This comparison does not identify causal effects.",
    )
    ax = panel(fig, [0.091, 0.239, 0.313, 0.44], "B1 squared error split")
    legend(fig, ["Layer 1 uplift", "Layer 2 remainder"], [INK, SKY], 0.08, 0.815)
    for i, lead in enumerate(["90", "1"]):
        val = 100 * variance[lead]["layer1_share"]
        ax.barh(i, val, color=INK, height=0.45)
        ax.barh(i, 100 - val, color=SKY, left=val, height=0.45)
        for pos, num in [(val / 2, val), (50 + val / 2, 100 - val)]:
            ax.text(pos, i, f"{num:.2f}%", va="center", ha="center", weight="bold", color="white")
    ax.set_xlim(0, 100)
    ax.set_ylim(1.5, -0.5)
    ax.set_yticks([0, 1], ["T−90", "T−1"])
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
    ax = panel(fig, [0.46, 0.18, 0.505, 0.50], "B2 errors by donor and repricing rule")
    ax.set_axis_off()
    fig.text(
        0.46, 0.772, "Archive proxy at T−90  ·  Overnight measured at A$75/MWh", size=10, color=MID
    )
    cols = ["Donor", "Repricing", "Evening", "Solar trough", "Overnight"]
    xs = [0, 0.217, 0.54, 0.782, 0.99]
    for i, (x, label) in enumerate(zip(xs, cols)):
        ax.text(x, 0.945, label, size=10, weight="bold", ha="left" if i < 2 else "right")
    values = ablation.query("mode=='B' and lead==90").set_index(["donor", "repricing"])
    for i in range(6):
        donor, rule = ["shared", "independent"][i // 3], ["none", "uniform", "tiered"][i % 3]
        row = values.loc[donor, rule]
        y = 0.815 - i * 0.14
        ax.add_line(plt.Line2D([0, 1], [y + 0.078] * 2, color=GRID, lw=1))
        cells = [
            donor.capitalize() if i % 3 == 0 else "",
            rule.capitalize(),
            *[f"{row[k]:,.2f}" for k in ("evening", "solar", "overnight_75")],
        ]
        for j, (x, v) in enumerate(zip(xs, cells)):
            ax.text(
                x,
                y,
                v,
                size=10,
                ha="left" if j < 2 else "right",
                va="center",
                color=TEAL if i == 2 else INK,
                weight="bold" if i == 2 else "normal",
            )
    save(fig, 5)


def chart_risk(data):
    fig = canvas(
        "Coupled tight days and the change in NSW evening depth",
        "Expected days and MW at A$300/MWh · January–March 2027",
        "Stage A reference and stress scenarios, 200 paired paths and 32 assumption subsets.",
        "A tight day has a negative coupled margin in at least one half-hour from 15:00 to 21:00. The screen uses historical dispatch limits.",
    )
    ax = panel(fig, [0.085, 0.201, 0.355, 0.49], "Expected tight days")
    legend(fig, ["Reference", "Stress"], [INK, COPPER], 0.079, 0.833)
    risk = data.query("price==300 and measure=='tight_days'").set_index("region").loc[REGIONS]
    for shift, label, color in [(-0.18, "reference", INK), (0.18, "stress", COPPER)]:
        y = np.arange(5) + shift
        ax.barh(y, risk[label], height=0.304, color=color)
        for a, b in zip(y, risk[label]):
            ax.text(b + 0.13, a, f"{b:.3f}".rstrip("0").rstrip("."), size=10, va="center")
    ax.set_yticks(range(5), [r[:-1] for r in REGIONS])
    ax.set_ylim(4.56, -0.56)
    ax.set_xlim(0, 9.5)
    ax.set_xticks([0, 2, 4, 6, 8])
    ax = panel(fig, [0.646, 0.201, 0.308, 0.49], "NSW change from reference")
    n = data.query("price==300 and region=='NSW1' and measure=='mean_depth_mw'").iloc[0]
    fig.text(0.646, 0.775, f"{n.reference:,.2f} MW to {n.stress:,.2f} MW", size=11, color=MID)
    keys = ["outages_fleet", "weather_demand", "fuel_lgc", "nos_limits", "hydro_portfolio_priors"]
    names = [
        "Outages and fleet",
        "Weather and demand",
        "Fuel and LGC",
        "Network limits",
        "Hydro and portfolio",
        "Total change",
    ]
    ax.set_yticks(range(6), names, size=10)
    ax.set_xlim(-790, 80)
    ax.set_xticks([-700, -500, -300, -100, 0])
    ax.set_ylim(5.5, -0.5)
    pos = 0
    for i, k in enumerate(keys + ["delta"]):
        if k == "delta":
            pos = 0
        val = n[k]
        ax.barh(i, val, left=pos, height=0.55, color=INK if i == 5 else COPPER)
        pos += val
        if i < 5:
            ax.plot([pos, pos], [i + 0.275, i + 0.725], lw=1, color=MID)
        if val == 0:
            ax.plot(pos, i, "o", color=TEAL, ms=5)
        ax.text(
            pos + 31,
            i,
            f"{val:,.2f}".replace("-", "−"),
            color="white" if val < -300 else INK,
            weight="bold",
            va="center",
            size=10,
        )
    save(fig, 6)


def chart_profiles(data):
    fig = canvas(
        "Evening offers by portfolio and station",
        "Mean MW by price band in A$/MWh · August 2024–June 2026 and January–March 2027",
        "AEMO hourly offers and the Stage A reference scenario, 200 paths. Prices are adjusted to the regional reference node.",
        "Each pair compares the observed period (upper bar) with the summer reference (lower bar) from 16:00 to 21:00 NEM time.",
        8.65,
    )
    legend(
        fig,
        ["At or below 0", "Above 0 to 100", "Above 100 to 300", "Above 300"],
        [INK, TEAL, GOLD, COPPER],
        0.128,
        0.831,
    )
    for rect, level, labels, title, lim in [
        ([0.158, 0.192, 0.322, 0.51], "portfolio", PORTS, "Flagship portfolios", 7000),
        ([0.649, 0.192, 0.318, 0.51], "station", list(PLANTS.values()), "Selected stations", 3000),
    ]:
        ax = panel(fig, rect, title)
        v = data[data.scope == level].set_index(
            ["scenario", "portfolio" if level == "portfolio" else "station_name"]
        )
        for sign, scenario in [(-1, "observed"), (1, "reference")]:
            y = np.arange(len(labels)) + sign * 0.179
            left = np.zeros(len(labels))
            for key, color in zip(BANDS, [INK, TEAL, GOLD, COPPER]):
                a = v.loc[scenario].loc[labels, key].to_numpy(float)
                ax.barh(y, a, left=left, height=0.304, color=color)
                left += a
        ax.set_yticks(range(len(labels)), labels, size=10)
        ax.set_ylim(len(labels) - 0.45, -0.55)
        ax.set_xlim(0, lim)
        ax.set_xticks(np.arange(0, lim + 1, 2000 if lim == 7000 else 1000))
        for i in range(len(labels) - 1):
            ax.axhline(i + 0.5, color=GRID, lw=0.6)
    save(fig, 7)


def build_figures(m):
    FIG.mkdir(exist_ok=True, parents=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.facecolor": "white",
            "text.color": INK,
            "axes.titlecolor": INK,
            "xtick.color": MID,
            "ytick.color": INK,
            "text.parse_math": False,
            **{"axes.spines." + k: False for k in ["top", "bottom", "left", "right"]},
        }
    )
    tables = {name: pd.DataFrame(rows) for name, rows in m["tables"].items()}
    for name, sha in m["csv_sha256"].items():
        digest(EV / (name + ".csv"), sha)
    chart_fleet(tables["fleet_cohort_summary"])
    chart_lgc(tables["lgc_vre_regime_shift"])
    chart_diurnal(tables["phase2_diurnal_residuals"])
    chart_scores(tables["phase4_rolling_scorecard"], tables["phase4_regional_winners"])
    chart_variance(m["phase4"]["variance"], tables["phase4_ablation_2x3"])
    chart_risk(tables["q1_2027_forecast_shapley"])
    chart_profiles(tables["flagship_station_profiles"])


def interactive_evidence(m):
    """Reconcile chart-only detail with the frozen tables without refitting models."""
    from bidstack.analytics.decomposition import case_e
    from bidstack.pipeline import read_panel, verify_inputs
    from bidstack.layer3.engine import Draws, ScenarioInputs, as_pack

    for name in ("configs/bidstack/station_roster.csv", "execution/bidstack_v1/stage_a_ingest_summary.json"):
        digest(ROOT / name, m["source_sha256"][name])
    verify_inputs()
    tables = m["tables"]
    r = roster()
    if records(fleet_summary(r, m["phase0"]["roster"])) != tables["fleet_cohort_summary"]:
        raise ValueError("Fleet inventory changed")
    units = r.sort_values("valid_to").drop_duplicates("DUID", keep="last")
    fleet = {}
    for field in ("cohort_tier", "portfolio", "fuel"):
        subset = units.query("cohort_tier == 'flagship'") if field == "portfolio" else units
        fleet[field] = records(subset.groupby(["region_id", field]).agg(
            stations=("station", "nunique"), duids=("DUID", "size"),
            registered_mw=("registered_mw", "sum")).reset_index())

    shares = ["s_deep", "s_sub_lgc", "s_LGC", "s_zero", "s_pos"]
    pools = case_e(read_panel("vre_lgc_hourly"), ("quarter", "region_id", "fuel"))
    pools["period"] = pools.pop("quarter").dt.asfreq("Q-DEC").astype(str)
    pools["pool"] = pools.region_id.astype(str) + " " + pools.fuel.astype(str).str.title()
    pools = pools.loc[pools.offered_mw > 0].copy()
    if pools.pool.nunique() != m["phase2"]["vre_pools"]:
        raise ValueError("Renewable pool count")
    for row in tables["lgc_vre_regime_shift"]:
        if row["s_LGC"] is None or row["period"].startswith("FY"):
            continue
        q = pools[pools.period == row["period"]]
        np.testing.assert_allclose(np.average(q[shares], weights=q.offered_mw, axis=0),
                                   [row[c] for c in shares], rtol=0, atol=1e-9)

    # Historical ceilings use the same concurrent reporting hours as the CSV.
    keys = ["portfolio", "region_id", "station"]
    names = r.query("cohort_tier == 'flagship'")[["model_entity", *keys]].drop_duplicates()
    h = read_panel("entity_hourly")
    obs = h.loc[h.hour_start.dt.hour.between(16, 20),
                ["model_entity", "hour_start", "offered_mw", "maxavail_mw"]].merge(
                    names, validate="many_to_one")
    profiles = pd.read_csv(EV / "flagship_station_profiles.csv", float_precision="round_trip")
    if records(profiles) != tables["flagship_station_profiles"]:
        raise ValueError("Profile CSV differs from the research record")
    for fields, level in [(keys, "station"), (["portfolio"], "portfolio")]:
        hourly = obs.groupby(fields + ["hour_start"], observed=True)[["offered_mw", "maxavail_mw"]].sum()
        history = hourly.groupby(level=fields, observed=True).mean()
        mask = (profiles.scenario == "observed") & (profiles.scope == level)
        matched = profiles[mask].join(history, on=fields, rsuffix="_check", validate="one_to_one")
        np.testing.assert_allclose(matched.offered_mw, matched.offered_mw_check)
        profiles.loc[mask, "available"] = matched.maxavail_mw

    # Non-VRE flagship stations have one availability ceiling per path-day.
    runs = load_runs(m["phase5"])
    if records(attribution(m["phase5"], runs)) != tables["q1_2027_forecast_shapley"]:
        raise ValueError("Shapley attribution differs from the research record")
    for scenario, run in runs.items():
        pack = as_pack(run["assumption_pack"])
        draws = Draws(pack, run["n_paths"], run["seed"])
        if draws.sources != run["sources"] or draws.sampled != run["sampled_dates"]:
            raise ValueError("Availability inputs changed")
        limits = draws.entities[["model_entity"]].copy()
        limits["available"] = ScenarioInputs(draws, pack).daily_mw.mean(axis=(0, 1))
        limits = limits.merge(names, validate="one_to_one")
        for fields, level in [(keys, "station"), (["portfolio"], "portfolio")]:
            mask = (profiles.scenario == scenario) & (profiles.scope == level)
            profiles.loc[mask, "available"] = profiles[mask].join(
                limits.groupby(fields).available.sum(), on=fields, validate="one_to_one",
                rsuffix="_scenario").available_scenario
    if len(profiles) != 174 or not (profiles.available + 1e-6 >= profiles.offered_mw).all():
        raise ValueError("Station availability or coverage")
    np.testing.assert_allclose(profiles[BANDS].sum(axis=1), profiles.offered_mw)

    folds = pd.DataFrame(m["fold_scores"])
    group = folds.loc[~folds.diagnostic].groupby(["mode", "lead", "region", "model"])
    if not group.size().eq(3).all():
        raise ValueError("Incomplete regional scorecard")
    scores = group[["evening", "tightest", "solar", "crps", "overnight_75"]].mean().reset_index()
    regional = scores[scores["mode"] == "B"].set_index(["lead", "region", "model"])
    for row in tables["phase4_regional_winners"]:
        for model in ("P0", "B1", "B2", "C1"):
            result = regional.loc[(row["lead"], row["region"], model)]
            np.testing.assert_allclose(result.evening, row[model + "_evening"], rtol=0, atol=1e-9)
    return dict(fleet=fleet, pools=records(pools[["period", "pool", *shares]]),
                profiles=records(profiles), scores=records(scores))


LIVE_CHARTS = r"""
(() => {
"use strict";
const extra = JSON.parse(document.getElementById("chart-data").textContent);
const m = JSON.parse(new TextDecoder().decode(Uint8Array.from(
  atob(document.querySelector('[download="master_metrics.json"]').href.split(",")[1]),
  c => c.charCodeAt(0))));
const t = m.tables, regions = ["NSW1","QLD1","VIC1","SA1","TAS1"];
const colors = ["#142f47","#007d78","#508abe","#b35431","#db9c39","#74659a","#8eb9ad","#7d8790"];
const [ink, teal, sky, copper, gold] = colors;
const ports = ["AGL","Alinta","Snowy Hydro","EnergyAustralia","Origin","Non-gentailer gas"];
const label = s => s === "Non-gentailer gas" ? "Non-Gentailer Gas" :
  s.replaceAll("_"," ").replace(/^[a-z]/, c => c.toUpperCase());
const fmt = (x,n=2) => x.toLocaleString("en-AU",{minimumFractionDigits:n, maximumFractionDigits:n});
const config = {responsive:true, displaylogo:false, displayModeBar:true, showTips:false,
  modeBarButtonsToRemove:["select2d","lasso2d","autoScale2d","toImage"]};
const redraw = [];
function chart(id, title, subtitle, controls, render) {
  const frame = document.getElementById(id), gd = frame.querySelector(".plot");
  frame.querySelector(".chart-title").textContent = title;
  const sub = frame.querySelector(".units"), state = {};
  sub.textContent = subtitle;
  function update() {
    const mobile = frame.clientWidth < 670;
    const spec = render(state, mobile);
    const {panels, traces, axes={}, mode="group", height, note} = spec;
    frame.querySelector(".reading").textContent = note;
    sub.textContent = spec.subtitle || subtitle;
    const layout = {
      autosize:true, height:height || (panels && mobile ? 665 : 425),
      hovermode:id==="fig06"?"y":"closest",
      plot_bgcolor:"#ffffff", paper_bgcolor:"#ffffff", barmode:mode, bargap:0.26,
      font:{family:"Arial, sans-serif",color:ink,size:mobile ? 11 : 12},
      margin:{l:15,r:21,t:panels ? 68 : id==="fig07"?62:42,b:30},
      showlegend:true, legend:{orientation:"h",x:0.5,xanchor:"center",y:height>600?-0.025:-0.16,
        yanchor:"top",traceorder:"normal",font:{size:mobile?11:12}},
      hoverlabel:{bgcolor:"#ffffff",bordercolor:teal,font:{color:ink,size:12}},
      annotations:[]
    };
    const axis = {gridcolor:"#e2eaee",zerolinecolor:"#9eb2bf",automargin:true,
                  tickcolor:"transparent",ticks:"outside",ticklen:4,nticks:mobile?5:6};
    (panels || [""]).forEach((name,i) => {
      const second = i === 1, suffix = second ? "2" : "";
      const xd = !panels || mobile ? [0,1] : second ? [0.59,1] : [0,0.43];
      const yd = panels && mobile ? (second ? [0,0.405] : [0.595,1]) : [0,1];
      for (const dim of ["x","y"]) {
        const key = dim+"axis"+suffix;
        layout[key] = {...axis,domain:dim==="x"?xd:yd,anchor:(dim==="x"?"y":"x")+suffix,...axes[key]};
      }
      if (name) layout.annotations.push({xref:"paper",yref:"paper",x:(xd[0]+xd[1])/2,
        y:yd[1],yshift:10,xanchor:"center",yanchor:"bottom",showarrow:false,
        text:"<b>"+name+"</b>",font:{size:mobile?12:13}});
    });
    const revision = JSON.stringify(state);
    gd.removeAttribute("data-ready");
    return Plotly.react(gd,traces,layout,config).then(() => {gd.dataset.ready = revision;});
  }
  for (const [key,caption,options,select] of controls) {
    const group = document.createElement(select ? "label" : "div");
    group.className = "choice";
    if (!select) group.setAttribute("role","group");
    group.setAttribute("aria-label",caption);
    const legend = document.createElement("span");
    legend.textContent = caption;
    group.append(legend);
    const entries = Array.isArray(options) ? options.map(v=>[v,label(v)]) : Object.entries(options);
    state[key] = entries[0][0];
    if (select) {
      const menu = document.createElement("select");
      menu.name = key;
      menu.setAttribute("aria-label",caption);
      for (const [value,text] of entries) menu.add(new Option(text.replaceAll("__"," · "),value));
      menu.onchange = () => {state[key]=menu.value; update();};
      group.append(menu);
    } else {
      for (const [value,text] of entries) {
        const b = document.createElement("button");
        b.type = "button"; b.name = key; b.value = value; b.textContent = text;
        b.setAttribute("aria-pressed",value===state[key]);
        b.onclick = () => {
          state[key]=value;
          group.querySelectorAll("button").forEach(el=>el.setAttribute("aria-pressed",el===b));
          update();
        };
        group.append(b);
      }
    }
    frame.querySelector(".controls").append(group);
  }
  let lastWidth = frame.clientWidth;
  redraw.push(() => {
    if (lastWidth !== frame.clientWidth) {
      lastWidth = frame.clientWidth;
      update();
    } else Plotly.Plots.resize(gd);
  });
  update();
}
const second = {xaxis:"x2",yaxis:"y2"};
const category = {type:"category",showgrid:false,tickmode:"linear",tickangle:0};
const reverse = {...category,autorange:"reversed"};
const percent = {ticksuffix:"%",range:[0,100],dtick:25};
const bars = (name,x,y,color,tips,opts={}) => ({
  type:"bar",name,x,y,marker:{color},hovertext:tips,hovertemplate:"%{hovertext}<extra></extra>",...opts
});
const modes = ["mode","Information",{B:"Mode B (Archive proxy)",A:"Mode A (Conditional)"}];
const leads = ["lead","Lead",{"T-90":"T-90","T-1":"T-1"}];
const matched = (data,s) => data.filter(r=>r.mode===s.mode && "T-"+r.lead===s.lead);
const history = "August 2024–June 2026", test = "October 2025–June 2026";
if (document.getElementById("fig01")) {
  chart("fig01","Registered capacity across five regions","MW · "+history,[
    ["field","Group by",{cohort_tier:"By Region",portfolio:"By Gentailer Portfolio",fuel:"By Fuel Class"}]
  ], s => {
    const rows = extra.fleet[s.field];
    const groups = s.field==="portfolio" ? ports : [...new Set(rows.map(r=>r[s.field]))].sort();
    const totals = regions.map(region=>extra.fleet.cohort_tier.filter(r=>r.region_id===region)
      .reduce((sum,r)=>sum+r.registered_mw,0));
    return {mode:"stack",axes:{yaxis:reverse,xaxis:{rangemode:"tozero",tickformat:",d"}},
      traces:groups.map((key,i)=>{
        const name = key==="residual"?"Residual pools":label(key);
        const cells = regions.map(region=>rows.find(r=>r.region_id===region && r[s.field]===key));
        return bars(name,cells.map(r=>r?.registered_mw??0),regions,colors[i],cells.map((r,j)=>r?
          "<b>"+regions[j]+" · "+name+"</b><br>"+r.stations+" stations · "+r.duids+" DUIDs<br>"+
          fmt(r.registered_mw,0)+" MW · "+fmt(100*r.registered_mw/totals[j])+"% of region":""),
          {orientation:"h"});
      }),
      note:(s.field==="portfolio"?"Flagship stations only. ":"")+
        "Regional shares use all registered MW. Each active DUID counts once at its last recorded identity."};
  });
}
chart("fig02","Certificate prices and renewable offers","A$/LGC and % · October 2021–June 2026",[
  ["pool","Wind and solar",["All 9 Active VRE Pools",...[...new Set(extra.pools.map(r=>r.pool))].sort()],true]
], (s,mobile)=>{
  const prices = t.lgc_vre_regime_shift.filter(r=>r.lgc_aud_per_certificate!==null);
  const rows = s.pool.startsWith("All") ? prices.filter(r=>r.s_LGC!==null) : extra.pools.filter(r=>r.pool===s.pool);
  const periods = prices.map(r=>r.period);
  const names = ["Deep Floor","Sub-LGC","LGC-Pegged","Zero Floor","Positive"];
  return {panels:["CER quarter-end spot price","Share of renewable offers"],mode:"stack",
    axes:{xaxis:{...category,tickmode:"array",tickvals:periods.filter((v,i)=>i%4===0),
                  ticktext:["Dec 21","Dec 22","Dec 23","Dec 24","Dec 25"]},
          yaxis:{rangemode:"tozero",tickprefix:"$"},yaxis2:percent,
          xaxis2:{...category,tickmode:"array",tickvals:rows.map(r=>r.period),
            ticktext:rows.map(r=>r.period.slice(4)+"<br>"+r.period.slice(2,4))}},
    traces:[{name:"LGC spot",type:"scatter",mode:"lines+markers",line:{color:teal,width:2.6},
      marker:{size:6},x:periods,y:prices.map(r=>r.lgc_aud_per_certificate),
      hovertemplate:"%{x}<br>A$%{y:.2f} per LGC<extra></extra>"},
      ...["s_deep","s_sub_lgc","s_LGC","s_zero","s_pos"].map((key,i)=>
        bars(names[i],rows.map(r=>r.period),rows.map(r=>100*r[key]),[ink,sky,gold,"#8eb9ad",copper][i],
          rows.map(r=>"<b>"+s.pool+"</b><br>"+r.period+" · "+names[i]+"<br>"+fmt(100*r[key],3)+"% of offered volume"),second))],
    note:"Offers begin in August 2024. March and December 2024 use the next opening certificate price."};
});
if (document.getElementById("fig03")) {
  const metrics = t.phase2_diurnal_residuals;
  const tech = metrics.filter(r=>r.technology).sort((a,b)=>b.median-a.median);
  chart("fig03","Hourly flexibility and 28-day persistence","Percentage points and r · "+history,[
    ["entity","Evening residuals",["Median across 48 entities",
      ...[...new Set(m.entity_residuals.map(r=>r.model_entity))].sort()],true]
  ],s=>{
    const data = s.entity.startsWith("Median")?metrics.filter(r=>r.lead):
      m.entity_residuals.filter(r=>r.model_entity===s.entity);
    return {panels:["Median hourly share change","28-day residual correlation"],
      axes:{xaxis:{rangemode:"tozero"},yaxis:reverse,yaxis2:{...reverse,showticklabels:false},
            xaxis2:{rangemode:"tozero",tickformat:".2f"}},
      traces:[bars("Hourly change",tech.map(r=>r.median*100),tech.map(r=>label(r.technology)),ink,
        tech.map(r=>"<b>"+label(r.technology)+"</b><br>"+fmt(100*r.median,3)+" percentage points<br>"+
          r.size+" entities"),{orientation:"h"}),
        ...data.map(r=>bars("T-"+r.lead,[r.correlation],["T-"+r.lead],r.lead===1?teal:copper,
          ["<b>"+s.entity.replaceAll("__"," · ")+"</b><br>T-"+r.lead+" · r "+fmt(r.correlation,4)+"<br>Slope "+fmt(r.slope,4)+
           " · "+fmt(r.n??r.pairs,0)+" pairs"],{...second,orientation:"h",text:[fmt(r.correlation,3)],
            textposition:"auto",width:0.55}))],
      note:"Hourly shares compare August to June at A$100/MWh. The residual is measured against a trailing 91-day median."};
  });
}
const scoreTip = r => "Evening "+fmt(r.evening)+" MW<br>Tightest half-hour "+fmt(r.tightest)+
  " MW<br>Solar trough "+fmt(r.solar)+" MW<br>Overnight at A$75 "+fmt(r.overnight_75)+
  " MW<br>CRPS "+fmt(r.crps)+" MW";
chart("fig04","Evening error and regional selection","MAE in MW · "+test,[
  modes,leads,["scope","View",{all:"Pooled",region:"Regional Breakdown"}]
],s=>{
  const regional = s.scope==="region", chosen = s.mode==="B";
  const rows = matched(regional?extra.scores:t.phase4_rolling_scorecard,s);
  const winner = region=>t.phase4_regional_winners.find(r=>r.region===region && "T-"+r.lead===s.lead).winner;
  const categories = regional?regions:["Evening","Tightest<br>half-hour","Solar<br>trough"];
  return {axes:{xaxis:{...category,tickmode:"array",tickvals:categories,
      ticktext:categories.map(v=>regional && chosen?v+"<br><b>"+winner(v)+"</b>":v)},
      yaxis:{tickformat:",d"}},
    traces:["P0","B1","B2","C1"].map((model,i)=>{
      const data = rows.filter(r=>r.model===model);
      const points = regional?regions.map(v=>data.find(r=>r.region===v)):Array(3).fill(data[0]);
      return bars(model,categories,points.map((r,j)=>regional?r.evening:r[["evening","tightest","solar"][j]]),
        ["#7d909f",ink,copper,teal][i],points.map(r=>{
          const test = regional && chosen && m.phase4.selection.find(a=>a.region===r.region &&
            a.candidate===model && a.lead===r.lead);
          return "<b>"+(r.region??"Pooled")+" · "+model+" · "+s.lead+"</b><br>"+scoreTip(r)+
            "<br>Combined loss "+fmt((r.evening+r.tightest)/2)+" MW"+
            (test?"<br>95% upper bound "+fmt(test.bootstrap.upper)+" MW":"")+
            (regional && chosen?"<br>Selected model "+winner(r.region):"");
        }));
    }),
    note:chosen?"Selected archive models at "+s.lead+" · "+regions.map(v=>v+" "+winner(v)).join(" · "):
      "Mode A uses realised conditions. Regional selection applies only to the Mode B archive proxy."};
});
if (document.getElementById("fig05")) {
  chart("fig05","Squared error and the B2 donor tests","Share and MAE in MW · "+test,[
    modes,leads,["metric","B2 diagnostic",{evening:"Evening",solar:"Solar Trough",overnight_75:"$75 overnight"}]
  ],s=>{
    const rows = matched(t.phase4_ablation_2x3,s);
    const rules = ["none","uniform","tiered"];
    const leads = ["90","1"];
    const share = (k,i)=>100*Math.abs(m.phase4.variance[k].layer1_share-i);
    return {panels:["B1 squared error split","B2 error by repricing rule"],mode:"stack",
      axes:{xaxis:category,yaxis:percent,xaxis2:category,yaxis2:{tickformat:",d"}},
      traces:[...["Layer 1","Layer 2"].map((name,i)=>bars(name,leads.map(k=>"T-"+k),
        leads.map(k=>share(k,i)),[ink,sky][i],leads.map(k=>{
          const v=m.phase4.variance[k];
          return "<b>"+name+" · T-"+k+"</b><br>"+fmt(share(k,i))+"% of archive MSE<br>Mode A "+
            fmt(v.mode_a_mse)+" MW²<br>Mode B "+fmt(v.mode_b_mse)+" MW²<br>"+fmt(v.n,0)+" matched observations";
        }),{text:leads.map(k=>fmt(share(k,i))+"%"),textposition:"inside",insidetextanchor:"middle"})),
        ...["shared","independent"].map((donor,i)=>{
          const cells = rules.map(key=>rows.find(r=>r.repricing===key && r.donor===donor));
          return bars(label(donor),rules.map(label),cells.map(r=>r[s.metric]),[teal,copper][i],
            cells.map(r=>"<b>"+label(donor)+" · "+label(r.repricing)+"</b><br>"+scoreTip(r)),
            {...second,offsetgroup:donor});
        })],
      note:"Layer 1 is the increase in squared error from Mode A to Mode B as a share of Mode B loss. Controls apply to the six B2 tests."};
  });
}
chart("fig06","Coupled tight days and the NSW stress test","Days and MW at A$300/MWh · January–March 2027",[
  ["measure","NSW Shapley waterfall",{mean_depth_mw:"Evening depth",tight_days:"Tight days"}]
],(s,mobile)=>{
  const depth = s.measure==="mean_depth_mw", unit=depth?" MW":" days";
  const row = t.q1_2027_forecast_shapley.find(r=>r.price===300 && r.region==="NSW1" && r.measure===s.measure);
  const keys=["outages_fleet","weather_demand","fuel_lgc","nos_limits","hydro_portfolio_priors","delta"];
  const names=["Outages and fleet","Weather and demand","Fuel and LGC","Network limits","Hydro and portfolio","Total change"];
  const amounts=keys.map(k=>fmt(row[k],depth?2:3));
  return {panels:["Expected tight days","NSW change in "+(depth?"MW":"days")],
    axes:{xaxis:{range:[0,11]},yaxis:reverse,yaxis2:reverse,
      xaxis2:{range:depth?[-980,70]:[-0.04,1.18],nticks:4}},
    traces:[...["reference","stress"].map((key,i)=>{
      const data = regions.map(v=>m.forecast_runs[key].risk.find(r=>r.mode==="coupled" && r.price===300 && r.region_id===v));
      return bars(label(key),data.map(r=>r.mean),regions,[ink,copper][i],data.map(r=>
        "<b>"+r.region_id+" · "+label(key)+"</b><br>Mean "+fmt(r.mean,3)+" days<br>P10 "+r.p10+
        " · P50 "+r.p50+" · P90 "+Number(r.p90.toFixed(2))+" days<br>Longest spell "+r.longest_spell+" days"),
        {orientation:"h",text:data.map(r=>fmt(r.mean,3)),textfont:{size:10},textposition:"outside",cliponaxis:false});
    }),{...second,type:"waterfall",orientation:"h",name:"NSW change",showlegend:false,
        measure:keys.map(k=>k==="delta"?"total":"relative"),y:names,x:keys.map(k=>k==="delta"?0:row[k]),
        text:amounts,textposition:"outside",textfont:{size:10},cliponaxis:false,
        hovertext:keys.map((k,i)=>"<b>"+names[i]+"</b><br>"+amounts[i]+unit+
          "<br>Reference "+fmt(row.reference,3)+unit+"<br>Stress "+fmt(row.stress,3)+unit),
        hovertemplate:"%{hovertext}<extra></extra>",connector:{line:{color:"#839aaa"}},
        decreasing:{marker:{color:copper}},increasing:{marker:{color:teal}},totals:{marker:{color:ink}}}],
    note:"NSW moves from "+fmt(row.reference,depth?2:3)+" to "+fmt(row.stress,depth?2:3)+unit+
      ". Attribution uses all 32 subsets and 200 paired paths. The risk window runs from 15:00 to 21:00 NEM time."};
});
if (document.getElementById("fig07")) {
  chart("fig07","Evening offers by portfolio and station","",[
    ["portfolio","Portfolio",["All Flagship",...ports],true],
    ["scenario","Scenario",{observed:"Observed",reference:"Q1 2027 Reference",stress:"Q1 2027 Stress"},true],
    ["scope","View Mode",{portfolio:"Portfolio Summary",station:"Individual Stations"},true]
  ],(s,mobile)=>{
    const rows=extra.profiles.filter(r=>r.scenario===s.scenario && r.scope===s.scope &&
      (s.portfolio==="All Flagship" || r.portfolio===s.portfolio)).sort((a,b)=>b.offered_mw-a.offered_mw);
    const bands=["le_0_mw","gt_0_le_100_mw","gt_100_le_300_mw","gt_300_mw"];
    const labels=["≤ $0","$0–$100","$100–$300","> $300"];
    const names=rows.map(r=>r.station_name || label(r.portfolio));
    return {mode:"stack",height:Math.max(360,rows.length*30+200),
      subtitle:"MW by A$/MWh band · "+(s.scenario==="observed"?history:"January–March 2027"),
      axes:{xaxis:{tickformat:",d",side:"top",rangemode:"tozero",nticks:mobile?4:6},
            yaxis:{...reverse,tickmode:"array",tickvals:names,ticktext:names.map(v=>v.replace("Non-Gentailer Gas","Non-Gentailer<br>Gas"))}},
      traces:bands.map((key,i)=>bars(labels[i],rows.map(r=>r[key]),names,[ink,teal,sky,gold][i],
        rows.map((r,j)=>"<b>"+names[j]+(r.region_id?" · "+r.region_id:"")+"</b><br>"+
          (r.station_name?label(r.portfolio)+"<br>":"")+bands.map((k,b)=>labels[b]+"   "+fmt(r[k])+" MW").join("<br>")+
          "<br>Offered "+fmt(r.offered_mw)+" MW<br>Available "+fmt(r.available)+" MW<br>"+
          fmt(r.sample_hours,0)+" hours · "+r.paths+" path"+(r.paths===1?"":"s")),{orientation:"h"})),
      note:"Mean offers from 16:00 to 21:00 NEM time. Portfolio totals sum concurrent station offers before averaging."};
  });
}
let pending;
window.addEventListener("resize",()=>{clearTimeout(pending);pending=setTimeout(()=>redraw.forEach(fn=>fn()),120);});
for (const event of ["beforeprint","afterprint"]) window.addEventListener(event,()=>redraw.forEach(fn=>fn()));
})();
"""


DOWNLOADS = {
    "master_metrics.json": "Full research record · JSON",
    "fleet_cohort_summary.csv": "Fleet and registered capacity",
    "lgc_vre_regime_shift.csv": "Certificates and renewable offers",
    "phase2_diurnal_residuals.csv": "Hourly shifts and persistence",
    "phase4_rolling_scorecard.csv": "Rolling scorecard",
    "phase4_regional_winners.csv": "Regional selection and holdout",
    "phase4_ablation_2x3.csv": "Donor and repricing tests",
    "q1_2027_forecast_shapley.csv": "Summer attribution",
    "flagship_station_profiles.csv": "Station and portfolio profiles",
}
LINTER = ROOT / ".agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py"
STYLE = """
*{box-sizing:border-box}
:root{--ink:#142f47;--teal:#006f69;--rule:#ccdce2;--mid:#456178}
body{margin:0;background:#ffffff;color:var(--ink);font:18px/1.65 Georgia,serif}
a{color:var(--teal);text-underline-offset:.19em}
a:hover{color:#99432b}
a:focus-visible,summary:focus-visible,.scroll:focus-visible{outline:3px solid #bb7739;outline-offset:3px}
.shell{max-width:1240px;margin:auto;padding:0 38px 90px}
header,aside,.downloads,figcaption,table,h2,h3,h1+p,summary{font-family:Arial,sans-serif}
header{display:flex;gap:10px;justify-content:space-between;align-items:center;border-bottom:2px solid var(--ink);
 padding:24px 0 17px;letter-spacing:.13em;text-transform:uppercase;font-size:12px;font-weight:bold}
header span{color:var(--teal)}
.layout{display:grid;grid-template-columns:225px minmax(0,1fr);gap:64px;margin-top:46px}
aside{position:sticky;top:24px;align-self:start;max-height:calc(100vh - 50px);overflow:auto}
nav a{display:block;font-size:14px;line-height:1.42;text-decoration:none;border-top:1px solid var(--rule);
 padding:11px 0;color:var(--ink)}
nav a:hover{color:var(--teal);text-decoration:underline}
nav a:last-child{font-weight:bold;color:var(--teal)}
.label{font:700 11px/1.4 Arial,sans-serif;letter-spacing:.16em;color:var(--teal);text-transform:uppercase;margin-bottom:16px}
main{min-width:0}
h1,h2,h3{line-height:1.16;text-wrap:balance}
h1{font-size:clamp(38px,4.25vw,60px);font-weight:normal;letter-spacing:-.035em;margin:0}
h1+p{font-size:14px;line-height:1.6;color:var(--mid);margin:18px 0 28px}
h2{font-size:31px;letter-spacing:-.025em;margin:55px 0 20px;padding-top:22px;border-top:2px solid var(--ink);scroll-margin-top:12px}
h2:first-of-type{font-size:21px;color:var(--teal);border-top:1px solid var(--rule);margin-top:22px}
h3{font-size:22px;margin:36px 0 14px}
p,li{max-width:76ch;margin:0 0 1em}
ul{padding-left:22px}li{padding-left:6px}li::marker{color:var(--teal)}
h2:first-of-type+ul{margin:0;padding:0;list-style:none}
h2:first-of-type+ul li{border-left:3px solid var(--teal);padding-left:18px;line-height:1.52}
.scroll,pre{overflow-x:auto;max-width:100%;margin:26px 0}
table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.4;font-variant-numeric:tabular-nums}
th,td{padding:10px 8px;border-bottom:1px solid var(--rule);text-align:left}
th{background:#eef5f5;color:#184856;border-top:2px solid var(--teal)}
td[style*="right"]{white-space:nowrap}
figure{margin:32px 0;border:1px solid var(--rule)}
figcaption{font-size:13px;color:var(--mid);border-top:1px solid var(--rule);padding:9px 14px}
summary{cursor:pointer;color:var(--teal);font-weight:bold;font-size:14px}
.chart-title,.units,.controls,.reading{font-family:Arial,sans-serif;padding:0 16px}
.chart-title{font-size:20px;line-height:1.22;font-weight:bold;margin-top:18px;letter-spacing:-.02em}
.units,.reading{font-size:13px;line-height:1.45;color:var(--mid);margin:5px 0 12px}
.controls,.choice{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.controls{border-top:1px solid var(--rule);gap:12px 18px;padding-top:12px;padding-bottom:6px}
.choice span{font-size:12px;font-weight:bold;color:var(--mid);margin-right:2px}
.choice select,.choice button{background:#fff;color:var(--ink);border:1px solid #acc3ca;cursor:pointer;
 border-radius:4px;font:13px Arial,sans-serif;padding:7px 9px;min-height:34px;max-width:100%}
.choice button[aria-pressed=true]{background:var(--teal);border-color:var(--teal);color:#fff}
.choice button:hover,.choice select:hover{border-color:var(--teal)}
.plot{width:100%;min-width:0}
.plot .modebar{margin:4px}
@media(max-width:560px){
 .chart-title,.units,.controls,.reading{padding-inline:10px}.units{font-size:clamp(10px,3vw,12px)}
 .choice{width:100%}.choice span{width:100%}.choice select{width:100%}
 .choice button,.choice select{font-size:12px;padding:7px;min-height:36px}
 .chart-title{font-size:18px}
}
.downloads{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 20px}
.downloads a{font-size:14px;padding:14px 0;border-bottom:1px solid var(--rule);text-decoration:none}
.downloads a:before{content:'↓  ';font-weight:bold}
pre{background:#f2f6f7;font-size:14px;padding:14px}
.mobile{display:none}
@media(max-width:960px){
 .shell{padding:0 22px 52px}.layout{display:block;margin-top:24px}aside{display:none}
 .mobile{display:block;margin:14px 0 26px}.mobile nav{margin-top:12px}
 h1{font-size:40px}body{font-size:17px;line-height:1.6}h2{font-size:26px;margin-top:40px}
 h3{font-size:20px}header{font-size:10px;letter-spacing:.08em}header span{text-align:right}
 .downloads{display:block}.downloads a{display:block}
 table{font-size:13px;min-width:520px}td:first-child{position:sticky;left:0;background:#fff;max-width:134px}
 pre{white-space:pre-wrap;overflow-wrap:anywhere}figure{margin:24px 0}
}
@media print{
 .shell{padding:0}.layout{display:block}aside,.mobile,.downloads,#downloads ~ p,.modebar,#downloads{display:none}
 body{font-size:11pt}h1{font-size:30pt}h2,h3{break-after:avoid}table,figure,tr{break-inside:avoid}
 table{min-width:0;font-size:8pt}td,th{padding:4px}.choice button[aria-pressed=false]{display:none}
 figure{print-color-adjust:exact}.choice button[aria-pressed=true]{color:var(--teal);background:white}
}
"""


def embedded(path):
    mime = {".png": "image/png", ".json": "application/json", ".csv": "text/csv"}
    return f"data:{mime[path.suffix]};base64," + b64encode(path.read_bytes()).decode("ascii")


def compile_page(source, figures, extra):
    from plotly.offline import get_plotlyjs
    from bs4 import BeautifulSoup
    import markdown

    body = BeautifulSoup(markdown.markdown(source.read_text(encoding="utf-8"),
                         extensions=["tables", "toc", "fenced_code"]), "html.parser")
    title = escape(body.h1.get_text())
    edition = "Research note" if source.stem.endswith("Note") else "Research report"
    headings = [(h["id"], h.get_text()) for h in body.select("h2")]
    headings.append(("downloads", "Download evidence"))
    nav = "".join(f'<a href="#{key}">{escape(label)}</a>' for key, label in headings)
    for i, table in enumerate(body.find_all("table"), 1):
        table.wrap(body.new_tag("div", attrs={"class": "scroll", "tabindex": "0",
                   "role": "region", "aria-label": f"Table {i}, scroll for all columns"}))
        for th in table.select("th"):
            th["scope"] = "col"
    for img in body.select("img"):
        path = OUT / img["src"]
        if path not in figures:
            raise ValueError(img["src"])
        key = path.stem[:5]
        caption = {
            "fig01": "AEMO registered capacity by region, flagship portfolio or fuel class",
            "fig06": "Coupled tight days and contributions to the change in NSW evening depth or tight days",
            "fig07": "Flagship offers by price band across observed, reference and stress conditions",
        }.get(key, img["alt"])
        frame = BeautifulSoup(f"""<figure id="{key}">
<div class="chart-title"></div><div class="units"></div>
<div class="controls"></div><div class="plot" role="group" aria-label="{escape(caption)}"></div>
<div class="reading" aria-live="polite"></div><figcaption>{escape(caption)}</figcaption>
</figure>""", "html.parser").figure
        img.parent.replace_with(frame)
    data = extra if edition == "Research report" else {k: extra[k] for k in ("scores", "pools")}
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    # Disable even the unused geographical trace default in the bundled runtime.
    runtime = get_plotlyjs().replace("https://cdn.plot.ly/", "data:,")
    downloads = "".join(
        f'<a download="{name}" href="{embedded(EV / name)}">{label}</a>'
        for name, label in DOWNLOADS.items()
    )
    html = f"""<!doctype html>
<html lang="en-AU"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; connect-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'">
<title>{title} | Stage A</title><style>{STYLE}</style></head>
<body><div class="shell"><header>Virtual Barrels <span>NEM · Stage A / {edition}</span></header>
<div class="layout"><aside><div class="label">In this edition</div><nav>{nav}</nav></aside>
<main><details class="mobile"><summary>Contents and evidence</summary><nav>{nav}</nav></details>
{body}<h2 id="downloads">Download evidence</h2>
<p>All files are embedded in this edition. The full record includes the assumptions, audit results and source hashes.
The eight tables are available in CSV format. Publisher links require an internet connection.</p>
<div class="downloads">{downloads}</div></main></div></div>
<script type="application/json" id="chart-data">{payload}</script>
<script>{runtime}</script>
<script>{LIVE_CHARTS}</script></body></html>"""
    dest = source.with_suffix(".html")
    dest.write_text(html, encoding="utf-8", newline="\n")
    return dest


def check_page(dest, expected):
    from bs4 import BeautifulSoup

    page = BeautifulSoup(dest.read_text(encoding="utf-8"), "html.parser")
    if page.select("[src],img,link,iframe,object,embed,source,[srcset],video,audio") or re.search(
        r"@import|url\s*\(", page.style.string, flags=re.I
    ):
        raise ValueError("Unexpected resource dependency")
    ids = [x["id"] for x in page.select("[id]")]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate anchor")
    anchors, files = 0, []
    for a in page.select("a"):
        href = a["href"]
        if "download" in a.attrs:
            name = a["download"]
            if name not in DOWNLOADS or href != embedded(EV / name):
                raise ValueError(name)
            if b64decode(href.split(",", 1)[1], validate=True) != (EV / name).read_bytes():
                raise ValueError(name)
            files.append(name)
        elif href.startswith("#") and href[1:] in ids:
            anchors += 1
        elif not href.startswith("https://"):
            raise ValueError(href[:100])
    if files != list(DOWNLOADS):
        raise ValueError("Missing evidence")
    charts = page.select("figure:has(.plot)")
    if [c["id"] for c in charts] != [p.stem[:5] for p in expected]:
        raise ValueError("Figure inventory")
    if len(page.select("script")) != 3 or "cdn.plot.ly" in str(page) or "—" in str(page):
        raise ValueError("Unexpected script, CDN or em dash")
    return dict(status="passed", internal_links=anchors, embedded_downloads=len(files),
                external_dependencies=0, verified_charts=len(charts))


def exercise_controls(page, full, captures):
    """Use the published UI and check trace data after each completed redraw."""
    changes = Counter()

    def change(number, field, value):
        key = f"fig{number:02}"
        plot = page.locator(f"#{key} .plot")
        control = page.locator(f'#{key} select[name="{field}"]')
        signature = "g => JSON.stringify(g.data.map(t => [t.name,t.x,t.y]))"
        before = plot.evaluate(signature)
        if control.count():
            control.select_option(value=value)
        else:
            page.locator(f'#{key} button[name="{field}"][value="{value}"]').click()
        page.wait_for_function("""([id,k,v]) => {
          const g = document.querySelector('#'+id+' .plot');
          return g.dataset.ready && JSON.parse(g.dataset.ready)[k]===v &&
                 g.querySelector('.trace path[d]');
        }""", arg=[key, field, value], timeout=5000)
        if plot.evaluate(signature) == before:
            raise ValueError(f"No data change: {key} {field} {value}")
        if page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"):
            raise ValueError(f"Overflow after {key} {field} {value}")
        changes[key] += 1
        if full and page.viewport_size["width"] == 390 and (number, field, value) in (
            (1, "field", "portfolio"), (4, "scope", "region"), (6, "measure", "tight_days"),
            (7, "scenario", "stress")
        ):
            captures.append(key + "_controls.png")
            page.mouse.move(1, 1)
            page.locator("#" + key).screenshot(path=OUT / "qa" / captures[-1])

    if full:
        for group in ("portfolio", "fuel", "cohort_tier"):
            change(1, "field", group)
        change(3, "entity", "NSW1__ERARING")
        change(3, "entity", "Median across 48 entities")
        for key, value in [("metric", "solar"), ("metric", "overnight_75"), ("mode", "A"),
                           ("lead", "T-1"), ("mode", "B"), ("metric", "evening")]:
            change(5, key, value)
        for key, value in [("portfolio", "Origin"), ("scenario", "reference"), ("scope", "station"),
                           ("scenario", "stress"), ("portfolio", "All Flagship")]:
            change(7, key, value)
        if not page.locator("#fig07 .plot").evaluate("""g => g.data.length===4 &&
            g.data.every(t=>t.y.length===52) && g.data[0].hovertext.some(s=>s.includes('Available'))"""):
            raise ValueError("Station view incomplete")
        change(7, "portfolio", "AGL")
        change(7, "scope", "portfolio")
    for pool in page.locator("#fig02 option").evaluate_all("opts=>opts.map(o=>o.value).slice(1)"):
        change(2, "pool", pool)
    change(2, "pool", "All 9 Active VRE Pools")
    for key, value in [("scope", "region"), ("lead", "T-1"), ("mode", "A"),
                       ("lead", "T-90"), ("mode", "B"), ("scope", "all")]:
        change(4, key, value)
    for measure, delta in [("tight_days", 0.845), ("mean_depth_mw", -700.8260952840137)]:
        change(6, "measure", measure)
        wf = page.locator("#fig06 .plot").evaluate("g=>g.data.find(t=>t.type==='waterfall').x")
        np.testing.assert_allclose(sum(wf), delta, atol=1e-9, rtol=0)
    # The entire row responds to hover, even when both means are zero.
    risk = page.locator("#fig06 .plot")
    risk.scroll_into_view_if_needed()
    points = risk.locator(".barlayer .trace").first.locator(".point path")
    for region, point in zip(REGIONS, points.all(), strict=True):
        box = point.bounding_box()
        page.mouse.move(box["x"] + 65, box["y"] + box["height"] / 2)
        page.wait_for_function("""region => {
          const tooltip = document.querySelector('#fig06 .hoverlayer').textContent;
          return tooltip.includes(region) && ['P10','P50','P90'].every(k=>tooltip.split(k).length===3);
        }""", arg=region)
    # Test native Plotly interactions independently of the HTML selectors.
    chart = page.locator("#fig04 .plot")
    chart.scroll_into_view_if_needed()
    chart.locator(".legendtoggle").first.click()
    page.wait_for_function("() => document.querySelector('#fig04 .plot').data[0].visible==='legendonly'")
    chart.locator(".legendtoggle").first.click()
    page.wait_for_function("() => document.querySelector('#fig04 .plot').data[0].visible===true")
    chart.locator(".barlayer .point path").first.hover(force=True)
    page.wait_for_function("() => document.querySelector('#fig04 .hoverlayer').textContent.includes('Evening')")
    chart.locator('[data-val="pan"]').click()
    if chart.evaluate("g=>g._fullLayout.dragmode") != "pan":
        raise ValueError("Pan unavailable")
    chart.locator('[data-val="zoom"]').click()
    chart.locator('[data-val="in"]').click()
    if chart.evaluate("g=>g._fullLayout.xaxis.autorange"):
        raise ValueError("Zoom unavailable")
    chart.locator('[data-val="reset"]').click()
    return dict(sorted(changes.items()))


def browser_checks(pages):
    from playwright.sync_api import sync_playwright

    qa = OUT / "qa"
    qa.mkdir(exist_ok=True)
    results = {}
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        for dest in pages:
            full = dest.stem.endswith("Report")
            expected = 7 if full else 3
            for label, width, height in [("desktop", 1366, 900), ("mobile", 390, 844)]:
                key = dest.stem.split("_")[-1].lower() + "_" + label
                page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
                errors, remote, failed = [], [], []
                page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.on("request", lambda req: remote.append(req.url)
                        if not req.url.startswith(("file:", "data:", "blob:")) else None)
                page.on("requestfailed", lambda req: failed.append(req.url[:200]))
                page.set_default_timeout(6500)
                page.goto(dest.as_uri(), wait_until="load")
                if errors:
                    raise ValueError((key, errors))
                page.wait_for_function("n=>document.querySelectorAll('.js-plotly-plot[data-ready]').length===n",
                                       arg=expected, timeout=10000)
                plots = page.locator(".js-plotly-plot")
                if plots.count() != expected or not plots.evaluate_all("""plots=>plots.every(g=>
                    g.clientWidth>0 && g.clientHeight>0 && g.getBoundingClientRect().right<=innerWidth+1 &&
                    g._fullLayout.paper_bgcolor==='#ffffff' && g._fullLayout.plot_bgcolor==='#ffffff' &&
                    g.querySelectorAll('.trace').length===g.data.length &&
                    [...g.querySelectorAll('.trace')].every(t=>t.querySelector('path[d]') &&
                      t.getBoundingClientRect().width>0 && t.getBoundingClientRect().height>0))"""):
                    raise ValueError(f"{key} trace geometry")
                overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                captures = [key + ".png", key + "_chart.png"]
                page.screenshot(path=qa / captures[0])
                if full:
                    for frame in page.locator("figure").all():
                        captures.append(str(width) + frame.get_attribute("id") + ".png")
                        frame.screenshot(path=qa / captures[-1])
                plots.first.evaluate("g=>g.closest('figure').scrollIntoView({block:'start'})")
                page.screenshot(path=qa / captures[1])
                changes = exercise_controls(page, full, captures)
                if overflow > 1 or errors or remote or failed:
                    raise ValueError((key, overflow, errors, remote, failed))
                results[key] = dict(status="passed", viewport=[width, height],
                                    chromium=browser.version, offline=True, overflow_px=overflow,
                                    rendered_charts=plots.count(), control_changes=changes,
                                    paired_percentile_hovers=REGIONS,
                                    interactions=["hover", "legend", "pan", "zoom", "reset"],
                                    errors=errors, remote_requests=remote, failed_requests=failed,
                                    captures=captures)
                page.close()
                print(key, "passed", flush=True)
        browser.close()
    return results


def publish(m, qa):
    evidence = [EV / name for name in DOWNLOADS]
    if set(m["csv_sha256"]) != {p.stem for p in evidence[1:]}:
        raise ValueError("Unexpected evidence inventory")
    for p in evidence[1:]:
        digest(p, m["csv_sha256"][p.stem])
    figures = {}
    for i, name in enumerate(NAMES, 1):
        path = FIG / f"fig{i:02}_{name}.png"
        with Image.open(path) as im:
            figures[path] = im.size
            im.verify()
    sources = [OUT / f"NEM_Quarterly_Bid_Stack_Research_{edition}.md" for edition in ("Report", "Note")]
    lint = runpy.run_path(str(LINTER))["lint_file"]
    checks = {}
    for path in sources:
        result = lint(path, strict_emdash=True)
        result["file"] = path.name
        if result["errors"] or result["warnings"]:
            raise ValueError(result)
        checks[path.name] = result
    extra = interactive_evidence(m)
    pages = [compile_page(path, figures, extra) for path in sources]
    expected = [list(figures), [list(figures)[i] for i in (1, 3, 5)]]
    offline = {p.name: check_page(p, want) for p, want in zip(pages, expected)}
    layouts = browser_checks(pages) if qa else {"status": "not run"}
    files = [*sources, *pages, *figures, *evidence]
    if qa:
        files.extend(OUT / "qa" / name for test in layouts.values() for name in test["captures"])
    artifacts = {}
    for p in files:
        meta = {"sha256": digest(p), "bytes": p.stat().st_size}
        if p.suffix == ".png":
            with Image.open(p) as im:
                meta.update(width=im.width, height=im.height)
        artifacts[p.relative_to(OUT).as_posix()] = meta
    manifest = dict(scope="Stage A research only", artifacts=artifacts,
                    builder_sha256=digest(Path(__file__)), csv_sha256=m["csv_sha256"],
                    verification=dict(strict_emdash=checks, offline=offline, chromium=layouts,
                                      historical_strict_receipts=m["phase4"]["leakage"]["strict_receipts"]))
    (OUT / "report_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(manifest["verification"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--figures-only", action="store_true")
    mode.add_argument("--html-only", action="store_true")
    mode.add_argument("--refresh-evidence", action="store_true")
    parser.add_argument("--browser-qa", action="store_true")
    args = parser.parse_args()
    if args.figures_only and args.browser_qa:
        parser.error("--browser-qa requires publication")
    m = extract_evidence() if args.refresh_evidence else read(EV / "master_metrics.json")
    if args.figures_only or args.refresh_evidence:
        build_figures(m)
    if not args.figures_only:
        publish(m, args.browser_qa or not args.html_only)


if __name__ == "__main__":
    main()
