"""Stage A research entrypoints. All times are fixed UTC+10 interval starts."""

import json
import numpy as np
import pandas as pd
from bidstack.config import (
    DATA_DIR as D,
    EXECUTION_DIR as E,
    CONFIG_DIR,
    LOCAL_MOUNTS as M,
    REPO_ROOT,
)
from bidstack.contracts.manifest import (
    DiskGuard,
    sha256_file,
    write_json_manifest,
)
from bidstack.contracts.local_mounts import load_daily_lgc_series
from bidstack.layer2.contracts import ID_COLS, CURVE_COLS, block_panel
from bidstack.analytics.diurnal_library import DiurnalLibrary
from bidstack.analytics import decomposition as dec
from bidstack.analytics.signatures import stack_signatures
from bidstack.analytics.fcas_headroom import audit_headroom, audit_coal_priors
from bidstack.validation.leakage_audit import audit_corporate_ledger

STAGE = D / "stage_a"
END = pd.Timestamp("2026-07-01")
MONTHS = pd.date_range("2024-08-01", "2026-06-01", freq="MS").strftime("%Y_%m").tolist()
P2 = E / "phase2_analytics_summary.json"
P4 = E / "phase4_backtest_summary.json"
REPORT = REPO_ROOT / "reports/bidstack_v1"


def verify_inputs():
    summary = json.loads((E / "stage_a_ingest_summary.json").read_text())
    if summary["months_processed"] != MONTHS or summary["errors"]:
        raise ValueError("incomplete Stage A")
    for month in MONTHS:
        path = STAGE / "meta" / (month + ".json")
        if sha256_file(path) != summary["month_manifest_sha256"][month]:
            raise ValueError(path)
        for name, item in json.loads(path.read_text())["outputs"].items():
            if sha256_file(STAGE / name) != item["sha256"]:
                raise ValueError(name)


def read_panel(name, holdout=False):
    files = (
        sorted((D / "phase0_sandbox_audit").glob(name + "_20260[789].parquet"))
        if holdout
        else [STAGE / name / (m + ".parquet") for m in MONTHS]
    )
    x = pd.read_parquet(files)
    t = "evening_hh_start" if "evening" in name else "hour_start"
    x[t] = x[t].astype("datetime64[ns]")
    x["calendar_date"] = x[t].dt.normalize()
    x = x[
        (
            x.calendar_date.between(END, "2026-09-30")
            if holdout
            else (x.calendar_date < END)
        )
    ].copy()
    if x.duplicated(["model_entity", t]).any():
        raise ValueError("duplicate slots")
    if name.startswith("entity"):
        for col in CURVE_COLS:
            x[col] = x.pop(col + "_u16").astype("float32") * 0.5
        x = x[[t, "intervals", *ID_COLS[1:], *CURVE_COLS]]
    for c in x.select_dtypes(include="object"):
        x[c] = x[c].astype("category")
    return x


def drivers():
    z = pd.read_parquet(M.regional_30min_parquet).reset_index()
    z = z[z.time <= END].copy()
    z["time"] -= pd.Timedelta(minutes=30)
    return (
        z.rename(columns={"region": "region_id", "residual_demand": "net_load_mw"})
        .set_index(["time", "region_id"])
        .sort_index()
    )


def timed(x, t, reg):
    s = reg.net_load_mw
    if t == "hour_start":
        s = s.groupby([s.index.get_level_values(0).floor("h"), "region_id"]).mean()
    x["net_load_mw"] = s.reindex(
        pd.MultiIndex.from_frame(x[[t, "region_id"]])
    ).to_numpy()
    if x.net_load_mw.isna().any():
        raise ValueError("missing net load")
    return x


def build_blocks(h, v):
    b = block_panel(h, v)
    for c in b.select_dtypes(include="category"):
        b[c] = b[c].astype(object)
    date = b.calendar_date
    b["net_load_mw"] = (
        h.groupby(["region_id", "calendar_date", "block_id"], observed=True)
        .net_load_mw.mean()
        .reindex(
            pd.MultiIndex.from_frame(b[["region_id", "calendar_date", "block_id"]])
        )
        .to_numpy()
    )
    gas = (
        pd.read_csv(M.gas_daily_csv, parse_dates=["date"])
        .groupby("date")
        .value.median()
    )
    coal = (
        pd.read_csv(M.coal_newc_monthly_csv)
        .query('series == "COAL_AUS_WB"')
        .set_index("period")
        .value
    )
    b["gas_aud_gj"] = date.map(gas)
    b["coal_aud_t"] = date.dt.strftime("%Y-%m").map(coal) / 0.65
    b["lgc_aud_mwh"] = date.map(
        load_daily_lgc_series().set_index("calendar_date").lgc_spot_causal
    )
    s = dec.hydro_storage().set_index("storage_date").storage_minus_psl
    b["storage_minus_psl"] = s.reindex(
        date, method="ffill", tolerance=pd.Timedelta("7d")
    ).to_numpy()
    return b


def diagnostics(b):
    # Yesterday's information set only. Structural shifts remain in the errors.
    evening = b[b.block_id.str.startswith("B4") & b.cohort_tier.eq("flagship")]
    x = evening.pivot(
        index="calendar_date", columns="model_entity", values="q_100"
    ).asfreq("D")
    residual = x - x.shift().rolling(91, min_periods=56).median()
    prev = residual.rolling(28, min_periods=28).median()
    out = []
    for lead in (1, 90):
        history = prev.shift(lead)
        for entity in residual:
            pair = pd.concat([history[entity], residual[entity]], axis=1).dropna()
            a, y = pair.to_numpy().T
            if len(a) > 2 and a.std() > 0 and y.std() > 0:
                out.append(
                    dict(
                        model_entity=entity,
                        lead=lead,
                        n=len(a),
                        correlation=np.corrcoef(a, y)[0, 1],
                        slope=np.polyfit(a, y, 1)[0],
                    )
                )
    return pd.DataFrame(out)


def phase2():
    verify_inputs()
    DiskGuard().reserve(200_000_000)
    out = E / "analytics"
    out.mkdir(exist_ok=True)
    hashes = {}

    def save(name, x):
        path = out / (name + ".csv")
        x.to_csv(path, index=False, float_format="%.8g")
        hashes[path.name] = sha256_file(path)

    reg = drivers()
    h = timed(read_panel("entity_hourly"), "hour_start", reg)
    v = read_panel("vre_lgc_hourly")
    b = build_blocks(h, v)
    b.to_parquet(D / "blocks.parquet", index=False, compression="zstd")
    print("block panel", b.shape, flush=True)
    sig = stack_signatures(b)
    station_map = b[["model_entity", "station", "cohort_tier"]].drop_duplicates()
    station_map["unit"] = station_map.station.where(
        station_map.cohort_tier.eq("flagship"), station_map.model_entity
    )
    save(
        "station_signatures",
        stack_signatures(
            b.merge(
                station_map[["model_entity", "unit"]], on="model_entity", validate="m:1"
            ),
            ["unit"],
        ),
    )
    save("signatures", sig)
    for name, f in [("A", dec.case_a), ("B", dec.case_b), ("C", dec.case_c)]:
        change = f(b)
        if change.empty or not np.allclose(
            change.delta_mw, change.volume_mw + change.repricing_mw, atol=0.001
        ):
            raise ValueError(name)
        save("case_" + name, change)
    weekly = dec.case_d(h)
    save("case_D", weekly)
    save("case_E", dec.case_e(v, ("region_id", "fuel", "fiscal_year")))
    annual = dec.case_e(v, ("fiscal_year",))
    save("case_E_quarterly", dec.case_e(v, ("quarter", "region_id", "fuel")))
    residual = diagnostics(b)
    save("residuals", residual)
    coal = audit_coal_priors()
    save("coal_priors", coal)
    ledger = audit_corporate_ledger()
    # Compare FY profiles on the common August-June calendar.
    z = h[(h.hour_start.dt.month != 7) & (h.maxavail_mw > 0)].copy()
    z["hour"] = z.hour_start.dt.hour
    z["fy"] = z.calendar_date.dt.to_period("Q-JUN").dt.qyear
    prof = z.groupby(["model_entity", "fuel", "hour", "fy"], observed=True)[
        ["q_100", "maxavail_mw"]
    ].sum()
    prof = (prof.q_100 / prof.maxavail_mw).unstack().dropna()
    stability = (
        (prof[2026] - prof[2025])
        .abs()
        .groupby(level=[0, 1], observed=True)
        .mean()
        .rename("mae_share")
        .reset_index()
    )
    save("stability", stability)
    del z
    fcas = None
    paths = sorted((D / "raise").glob("*.parquet"))
    if len(paths) != len(MONTHS):
        from bidstack.ingest.raise_audit import acquire, ROOT

        ROOT.mkdir(exist_ok=True)
        for month in MONTHS:
            acquire(STAGE / "meta" / (month + ".json"))
        paths = sorted(ROOT.glob("*.parquet"))
    if paths:
        raise_sources = {
            p.stem: json.loads(p.with_suffix(".json").read_text()) for p in paths
        }
        if sorted(raise_sources) != MONTHS or any(
            sha256_file(p) != raise_sources[p.stem]["output_hash"] for p in paths
        ):
            raise ValueError("Invalid FCAS source evidence")
        write_json_manifest(E / "raise_sources.json", raise_sources)
        raise_data = pd.read_parquet(paths)
        peak = h[
            h.hour_start.dt.hour.between(16, 20) & h.fuel.isin(["battery", "hydro"])
        ].merge(raise_data, on=["model_entity", "hour_start"], validate="1:1")
        peak["duration_h"] = "pooled"
        threshold = peak.groupby("region_id", observed=True).net_load_mw.transform(
            "quantile", q=0.9
        )
        save(
            "headroom_high_residual_demand",
            audit_headroom(peak[peak.net_load_mw >= threshold]),
        )
        save("headroom", audit_headroom(peak))
        fcas = dict(
            months=len(paths),
            matched=len(peak),
            mean_raise_mw=peak.groupby("fuel", observed=True)
            .raise_fcas_enabled.mean()
            .to_dict(),
        )
    hh = timed(read_panel("entity_evening_hh"), "evening_hh_start", reg)
    lib = DiurnalLibrary().fit(h, hh, END)
    shape = pd.concat(
        [
            df.reset_index().assign(resolution=k, level=i)
            for k, levels in lib.tables.items()
            for i, (_, df) in enumerate(levels)
        ],
        ignore_index=True,
    )
    shape.to_parquet(D / "diurnal_library.parquet", index=False, compression="zstd")
    result = dict(
        months=MONTHS,
        flagship_stations=int(b[b.cohort_tier == "flagship"].station.nunique()),
        entities=b.groupby("cohort_tier").model_entity.nunique().to_dict(),
        block_rows=len(b),
        signature_rows=len(sig),
        vre_pools=v.model_entity.nunique(),
        case_E=json.loads(annual.to_json(orient="records")),
        case_D_weeks=len(weekly),
        storage_q300_corr=weekly.storage_minus_psl.corr(weekly.q_300),
        residuals=residual.groupby("lead")[["correlation", "slope"]].median().to_dict(),
        profile_mae_share=stability.groupby("fuel", observed=True)
        .mae_share.median()
        .to_dict(),
        shape_rows=len(shape),
        thresholds={str(k): v.tolist() for k, v in lib.thresholds.items()},
        fcas=fcas,
        coal_matches=int(coal.matched.sum()),
        corporate_rows=len(ledger),
        scope="FY25 starts August. Case E historical interpolation only, no within-band sigma in compact data. QLD mixed-controller pool excluded from controller contrasts. FCAS maximum concurrent raise per unit, pooled batteries, matched peak hours only.",
        files=hashes,
        sha256={
            str(p.relative_to(REPO_ROOT)): sha256_file(p)
            for p in [
                D / "blocks.parquet",
                D / "diurnal_library.parquet",
                E / "stage_a_ingest_summary.json",
                M.gas_daily_csv,
                M.coal_newc_monthly_csv,
                M.hydro_tas_xls,
                M.lgc_quarterly_csv,
                M.regional_30min_parquet,
                *paths,
            ]
        },
    )
    write_json_manifest(P2, result)
    return result


def phase4():
    from bidstack.validation.campaign import split_first, run_folds

    verify_inputs()
    if not P2.exists():
        phase2()
    for name, digest in json.loads(P2.read_text())["sha256"].items():
        if sha256_file(REPO_ROOT / name) != digest:
            raise ValueError(f"Phase 2 input changed: {name}")
    cache = E / "variance.json"
    previous = json.loads(cache.read_text()) if cache.exists() else {}
    split = (
        previous["result"]
        if previous.get("blocks") == sha256_file(D / "blocks.parquet")
        else split_first()
    )
    from bidstack.promotion import promote, LOCK, ROOT

    if LOCK.exists():
        # Once confirmation has begun this command may only rebuild the report
        # from the exact signed fold outputs. No refit and no new scores.
        lock = json.loads(LOCK.read_text())
        model = ROOT / (lock["sha256"] + ".joblib")
        if sha256_file(model) != lock["sha256"]:
            raise ValueError("frozen bundle hash mismatch")
        folds = []
        for name, digest in lock["folds"].items():
            path = E / "folds" / name
            if sha256_file(path) != digest:
                raise ValueError("frozen evidence mismatch")
            folds.append(json.loads(path.read_text()))
    else:
        folds = run_folds(split)

    return promote(folds, split)


P5 = E / "phase5_forward_summary.json"
WORKBOOK = REPORT / "2027_q1_forward_bidstack_workbench.html"


def forward(args):
    from bidstack.layer3.engine import (
        QuarterlyForecastEngine,
        read_manifest,
        BaselineFleetPredictor,
        as_pack,
    )
    from bidstack.explorer.static_report import export_html

    if args.cmd == "export-html":
        path = (
            args.manifest or REPO_ROOT / json.loads(P5.read_text())["stress_manifest"]
        )
        return str(export_html(path, args.output or WORKBOOK))
    from bidstack.layer3.trained import StageAPredictor

    predictor = (
        BaselineFleetPredictor() if args.illustrative else StageAPredictor(args.lead)
    )
    settings = dict(seed=args.seed, n_paths=args.paths, predictor=predictor)
    if args.cmd == "serve":
        from bidstack.explorer.server import serve

        return serve(port=args.port, assumption_pack=args.pack, **settings)
    reference = as_pack(args.pack)
    engine = QuarterlyForecastEngine()
    path = engine.run(reference, **settings)
    print("Reference", path, flush=True)
    from bidstack.contracts.assumptions import load_pack

    if args.illustrative or reference != load_pack() or args.lead != 90:
        return dict(manifest=str(path))
    stress = reference.model_copy(deep=True)
    stress.outages.mt_pasa_mw["ER01"] = 0.0
    stress.weather.temperature_delta_c = 3.0
    stress.fuel.lgc_aud_mwh = 25.0
    other = engine.run(stress, **settings)
    print("Stress", other, flush=True)
    html = export_html(other, WORKBOOK, predictor=predictor)
    import re, base64

    text = html.read_text(encoding="utf-8")
    if "@@" in text or re.search(r"""(?:src|href)=['"](?:https?:)?//""", text):
        raise ValueError("offline dependency")
    payload = re.search(
        r'download="workbook.json" href="data:[^,]+;base64,([^"]+)"', text
    )
    bridge = json.loads(base64.b64decode(payload[1]))["shapley"]
    a = read_manifest(path)
    np.testing.assert_allclose(
        bridge["mean_depth_mw"]["reference"], a["mean_depth_mw"], atol=1e-6, rtol=0
    )
    summary = dict(
        reference_manifest=path.relative_to(REPO_ROOT).as_posix(),
        stress_manifest=other.relative_to(REPO_ROOT).as_posix(),
        reference_sha256=sha256_file(path),
        stress_sha256=sha256_file(other),
        offline_sha256=sha256_file(html),
        predictor=a["predictor"],
        seed=args.seed,
        paths=args.paths,
        regions=a["regions"],
        prices=a["prices"],
        shapley=bridge,
        storage_bytes=DiskGuard().current_bytes(),
        lift=a["lift_audit"],
    )
    write_json_manifest(P5, summary)
    write_summary(summary)
    return {k: v for k, v in summary.items() if k != "shapley"}


def write_summary(p5):
    a = json.loads(P2.read_text())
    b = json.loads(P4.read_text())
    split = b["variance"]
    bridge = p5["shapley"]
    s = bridge["tight_days"]
    depth = bridge["mean_depth_mw"]
    annual = a["case_E"]
    corr = a["residuals"]["correlation"]
    stability = a["profile_mae_share"]
    check = b["confirmation"]["regions"]
    lines = [
        "# NEM quarterly bid stacks | Stage A",
        "",
        "[Open the offline workbench](2027_q1_forward_bidstack_workbench.html) · [Rolling scores](../../execution/bidstack_v1/rolling_scores.csv) · [Run evidence](../../execution/bidstack_v1/phase5_forward_summary.json)",
        "",
        "## Summer 2027 scenario",
        "",
        f"The workbook opens on a stress case for January through March 2027. It compares {p5['paths']} paired paths with the summer reference, seed {p5['seed']}. Eraring unit ER01 is unavailable for the quarter, temperature rises 3 °C and the LGC assumption rises from A$10 to A$25. Two unchanged pillars contribute zero.",
        "",
        "The table shows mean 15:00–21:00 offer depth at A$300/MWh and expected days with at least one negative coupled half-hour margin. The screen approximates transfer feasibility using historical dispatch limits. It cannot establish secure transfer capability, an energy shortage or a spot price.",
        "",
        "| Region | Reference MW | Stress MW | Reference days | Stress days | Outage Δ days | Weather Δ days | Fuel/LGC Δ days |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in enumerate(p5["regions"]):
        vals = (
            [depth[k][2][i] for k in ("reference", "scenario")]
            + [s[k][2][i] for k in ("reference", "scenario")]
            + [
                s["contributions"][k][2][i]
                for k in ("outages_fleet", "weather_demand", "fuel_lgc")
            ]
        )
        lines.append("| " + r + " | " + " | ".join(f"{v:,.2f}" for v in vals) + " |")
    lines += [
        "",
        f"Across all prices, five regions and 32 subsets, maximum Shapley reconciliation errors were {depth['max_error']:.3g} MW and {s['max_error']:.3g} days. The reference and stress manifests are stored under the hashes `{p5['reference_sha256']}` and `{p5['stress_sha256']}` in `data/bidstack_v1/runs`.",
        "",
        "## Rolling evidence",
        "",
        "The first 14 months form the nominal warm-up. Every training window ends before the quarter-specific origin. FY26 Q1 has only partial prior-year support and is excluded from selection. FY26 Q2–Q4 supply the three full outer quarters. Numbers are equal-weight means across quarter and region.",
        "",
        "| Mode | Lead | Model | Evening MW | Tightest HH MW | Solar MW | LGC MW | 24h MW | Flat MW | CRPS | 80% coverage | Tight-day bias |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in b["aggregate"]:
        if row["model"] not in ["P0", "B1", "B2", "C1"]:
            continue
        values = [
            row[k]
            for k in ("evening", "tightest", "solar", "lgc", "shape", "flat", "crps")
        ]
        lines.append(
            f"| {row['mode']} | T−{row['lead']} | {row['model']} | "
            + " | ".join(f"{v:.1f}" for v in values)
            + f" | {row['coverage80']:.1%} | {row['bias']:+.1f} |"
        )
    lines += [
        "",
        f"Paired B1 evening squared-error uplift was {split['90']['layer1_share']:.2%} at T−90 and {split['1']['layer1_share']:.2%} at T−1. The 75% complexity cap {'applied' if split['90']['complexity_cap'] else 'did not apply'}. This loss difference is a diagnostic, not a causal variance decomposition.",
        "",
        "### Routes selected for research",
        "",
        "| Region | T−90 | T−1 | July–September 2026 sanity check, MW |",
        "|---|---|---|---:|",
    ]
    for r in p5["regions"]:
        value = f"{check[r]['mean_mw']:.1f}" if r in check else "Outside sandbox"
        lines.append(
            f"| {r} | {b['routes']['90'][r]} | {b['routes']['1'][r]} | {value} |"
        )
    lines += [
        "",
        "The frozen short-lead routes were checked once against 92 daily evening blocks in NSW1 and QLD1. Fitting through June makes this a quarter-boundary comparison. It provides no T−90 confirmation.",
        "",
        "**Evidence limits.** The chronological split and exclusion of same-day RRP passed. The strict issue and receipt audit failed for fuel and LGC. Mode A uses realised inputs and a single conditional path, so its interval coverage is degenerate. Mode B replays seasonal archive proxies on five common draws. The ensemble is small and calibration is weak. Neither mode is verified live evidence.",
        "",
        *[t + "\n" for t in b["protocol"][1:]],
        "[Selection and paired bootstrap](../../execution/bidstack_v1/phase4_backtest_summary.json) · [Fold scorecards](../../execution/bidstack_v1/folds/) include the six donor and repricing cells, normalized and tightness-weighted errors, overnight A$75 diagnostic, event counts and quantile checks.",
        "",
        "## Historical offer behaviour",
        "",
        f"August 2024 through June 2026 covers {a['flagship_stations']} flagship stations and 25 residual pools. Yabulu has two controller identities. FY25 lacks July. These are observed offer changes, with no causal hedge interpretation.",
        "",
        "For FY26 Q4 versus Q3, evening Q(100) rose 161.9 MW at Loy Yang A, including +170.4 MW of availability and −8.5 MW of repricing. Eraring fell 37.8 MW despite +89.1 MW of availability. Stanwell/Tarong rose 54.5 MW while Kogan/Callide B fell 72.2 MW. The mixed-controller residual pool is excluded from controller-specific contrasts.",
        "",
        f"Across {a['case_D_weeks']} weekly observations, Hydro Tasmania storage relative to PSL had correlation {a['storage_q300_corr']:.3f} with Q(300). The nine active wind and solar pools moved from {annual[0]['s_LGC']:.2%} to {annual[1]['s_LGC']:.2%} LGC-pegged volume. Below-peg shares excluding deep bids rose from {annual[0]['s_sub_lgc']:.2%} to {annual[1]['s_sub_lgc']:.2%}. The quarterly LGC close fell to A$2.90 in March 2026 and rebounded to A$7 in June. Historical interpolation and changes in the peg window affect these shares.",
        "",
        f"Median absolute FY-to-FY hourly Q(100) share shifts were {100*stability['black_coal']:.1f} percentage points for black coal and {100*stability['battery']:.1f} for pooled batteries. Median station correlations between evening errors against a trailing 91-day median and their lagged 28-day median were {corr['1']:.3f} at T−1 and {corr['90']:.3f} at T−90.",
        "",
        f"Across {a['fcas']['matched']:,} matched peak entity-hours, maximum concurrent Raise enablement per unit summed to a mean {a['fcas']['mean_raise_mw']['battery']:.1f} MW per battery pool and {a['fcas']['mean_raise_mw']['hydro']:.1f} MW per hydro entity. Duration classes cannot be identified from the pooled bid tables. The separate sustained dispatch diagnostic uses a two-hour battery proxy.",
        "",
        "[Analytics tables](../../execution/bidstack_v1/analytics/) · [Input and evidence hashes](../../execution/bidstack_v1/phase2_analytics_summary.json)",
        "",
        "## Reproduction",
        "",
        "From the repository root with the local mounts and compact partitions present, run the following commands. The server binds to loopback. The HTML includes the risk CSV, workbook data and signed run manifest.",
        "",
        "```powershell",
        "python -m bidstack.ingest.raise_audit",
        "python -m bidstack run-phase2",
        "python -m bidstack run-phase4",
        "python -m bidstack run-forecast",
        "python -m bidstack export-html",
        "python -m bidstack serve --port 8070",
        "```",
        "",
        f"Resting data size at export was {p5['storage_bytes']/1e6:.6f} decimal MB under the 5,000 MB cap. Repeated runs verify the frozen evidence and reuse the one-time sandbox result. The example predictor requires explicit `--illustrative`.",
    ]
    (REPORT / "STAGE_A_RESULTS_SUMMARY.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
