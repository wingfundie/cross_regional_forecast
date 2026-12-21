"""Weather study invariants and offline report integration.

The large phase cache stays local. Synthetic contract tests also run on clean checkouts.
"""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from nemic.experiments.weather_precip_flex import config, events, fragility_model, nem_bridge, report
from scripts import run_weather_precip_flex as cli

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data/weather_precip_flex/results"
cached = pytest.mark.skipif(not RESULTS.exists(), reason="Local weather study cache absent")


def test_wet_bulb_and_specific_humidity():
    t = np.array([35.0, 35.0, 35.0, 35.0, 18.0, 18.0])
    dew = np.array([4.0, 30.0, 35.0, 39.0, 0.0, 0.0])
    p = np.array([1013.25] * 4 + [1000.0, np.nan])
    tw, q = events.psychrometrics(t, dew, p)
    assert np.all((np.minimum(t, dew) <= tw) & (tw <= t))
    assert t[0] - tw[0] > t[1] - tw[1] > 0
    assert tw[2] == tw[3] == 35
    assert q[0] < q[1] < q[2] == q[3]
    # Magnus vapour pressure at 0 °C is exactly 6.112 hPa. q2 is in g/kg.
    np.testing.assert_allclose(q[4:], 622 * 6.112 / (np.array([1000.0, 1013.25]) - 0.378 * 6.112))
    residual = (
        events.saturation(tw[:2])
        - events.saturation(dew[:2])
        - 0.00066 * (1 + 0.00115 * tw[:2]) * p[:2] * (35 - tw[:2])
    )
    np.testing.assert_allclose(residual, 0, atol=1e-6)


def hours():
    local = pd.date_range("2026-01-31 14:00", periods=24, freq="h", tz="UTC").tz_convert(config.AEST)
    return pd.DataFrame(
        dict(
            site="Sydney",
            valid_date_aest=local.tz_localize(None).normalize(),
            hour_aest=local.hour,
            temperature_2m=np.arange(24, dtype=float),
            precipitation=0.0,
            cloud_cover=0.0,
        )
    )


def reduce_day(x):
    ordered = events.complete_days(x, events.KEY)
    return events.daily(ordered, events.hourly_fields(ordered)).iloc[0]


def test_fixed_aest_onset_and_solar_window():
    x = hours()
    x.loc[[5, 7, 8, 9, 16, 17], "precipitation"] = [4.0, 0.3, 0.3, 0.4, 1.0, 2.0]
    row = reduce_day(x.iloc[::-1])
    assert row.valid_date_aest == pd.Timestamp("2026-02-01")
    assert row.tmax_hour_aest == 20 and row.tmax_c == 20
    assert row.precip_onset_hr == 9
    assert row.precip_peak_mm == pytest.approx(1.7)
    assert row.precip_post_mm == 2
    weights = events.solar_weights(x.iloc[[0]])[0]
    assert weights.sum() == pytest.approx(1) and weights[4] > weights[0] > 0
    assert row.precip_solar_weighted == pytest.approx(0.3 * weights[0] + 0.4 * weights[1] + weights[-1])
    x.loc[6, "precipitation"] = 0.5
    assert reduce_day(x).precip_onset_hr == 6
    assert pd.isna(reduce_day(hours()).precip_onset_hr)


def test_incomplete_and_duplicate_days():
    x = hours()
    assert events.complete_days(x.iloc[1:], events.KEY).empty
    with pytest.raises(ValueError, match="Duplicate"):
        events.complete_days(pd.concat([x, x.iloc[[0]]]), events.KEY)
    x.loc[23, "temperature_2m"] = np.nan
    x.loc[10, "precipitation"] = np.nan
    row = reduce_day(x)
    assert not row.scoreable and pd.isna(row.tmax_c)
    assert row[["precip_peak_mm", "precip_solar_weighted", "precip_onset_hr"]].isna().all()
    assert row.precip_post_mm == 0


@cached
def test_entire_conditional_grid():
    from nemic.experiments.weather_precip_flex import flex_model

    manifest = json.loads((RESULTS / "phase2_flex_models.json").read_text())
    grid = pd.read_csv(RESULTS / "phase2_flex_surface_grid.csv")
    assert len(grid) == manifest["outputs"]["phase2_flex_surface_grid.csv"]["rows"]
    assert (np.diff(grid[["q05", "q10", "q25", "q50"]], axis=1) >= 0).all()
    checks = flex_model.verify_grid(grid)
    assert set(checks) == {"arrival", "precip_peak_mm", "wbd_peak_mean", "delta_cooling_wind_frac"}
    for dim, audit in checks.items():
        assert audit["pairs"] == manifest["grid_checks"][dim]["pairs"] > 0
        assert audit["violations"] == 0
    sample = grid.query("effective_mm==8 and regime=='convective' and heat=='dry'")
    keys = ["target", "state", "role", "model", "estimator", "lead_days"]
    pivot = sample.pivot(index=keys, columns="arrival", values="q50")
    assert (pivot["11:00"] < pivot["17:00"]).all()


@pytest.mark.parametrize("lead", [1, 2, 3, 5])
def test_issue_time_allowlist(lead):
    allowed = fragility_model.ISSUE_TIME_FEATURES[lead]
    fragility_model.check_features(allowed, lead)
    for model in ["ecmwf_ifs025", "gfs_seamless"]:
        for fields in fragility_model.groups(lead, model, False).values():
            fragility_model.check_features(fields, lead)
    forbidden = [
        "d0_tmax_c",
        "era5_precip_peak_mm",
        "metar_rain_wx",
        "delta_era5_c",
        "rerate_3c",
        "bust_era5_3c",
        "p85_c",
        "elev_p85",
        "unknown",
        "precip_timing_bust_3c",
    ]
    for younger in range(lead):
        forbidden.extend(
            [
                f"d{younger}_tmax_c",
                f"drift_d{younger}_to_d{lead}_tmax",
                f"drift_d{lead}_to_d{younger}_tmax",
            ]
        )
    if lead == 5:
        forbidden += ["cape_max", "gfs_cape_max", "ring_precip_peak_max"]
    for name in forbidden:
        assert name not in allowed
        with pytest.raises(AssertionError, match="Unsafe"):
            fragility_model.check_features(["tmax_c", name], lead)
    for name in allowed:
        if name.startswith("drift_"):
            old, current = map(int, re.match(r"drift_d(\d+)_to_d(\d+)_", name).groups())
            assert old > current == lead


def test_half_hour_completeness_and_window_boundaries():
    df = pd.DataFrame(
        dict(
            region="NSW1",
            valid_date_aest=pd.Timestamp("2026-02-01"),
            end_min=np.arange(720, 991, 30),
            TOTALDEMAND=[999, *range(8), 999],
            RRP=[999, *range(8), 999],
            n5_TOTALDEMAND=6,
            n5_RRP=6,
        )
    )

    def peak(x):
        return nem_bridge.peaks(nem_bridge.actuals(x.copy()), (12, 16)).iloc[0]

    assert peak(df).tolist() == [7, 7]
    df.loc[1, "n5_TOTALDEMAND"] = 5
    assert pd.isna(peak(df).actual_mw) and peak(df).peak_rrp == 7
    df.loc[4, "n5_RRP"] = 5
    assert peak(df).isna().all()
    assert peak(df.drop(index=1)).isna().all()


def test_hourly_pair_at_midnight():
    end = pd.Timestamp("2026-02-01", tz=config.AEST)
    x = pd.DataFrame(
        dict(
            region="NSW1",
            valid_time_aest=[end - pd.Timedelta(minutes=30), end],
            TOTALDEMAND=[10.0, 20.0],
        )
    )
    weather = pd.DataFrame(
        dict(
            region="NSW1",
            valid_time_aest=end,
            role=["inland", "coastal"],
            temperature_2m=30.0,
            dew_point_2m=12.0,
            shortwave_radiation=0.0,
        )
    )
    pair = nem_bridge.hourly(x, weather)
    assert pair.mw.item() == 15 and pair.hour.item() == 0
    assert nem_bridge.hourly(x.iloc[:1], weather).empty


def test_forecast_snapshots_never_splice():
    x = pd.DataFrame(
        dict(
            region="NSW1",
            valid_date_aest="2026-02-01",
            end_min=np.arange(1050, 1201, 30),
            report_created_aest="2026-01-31",
            source_member="a",
            source_archive="zip",
            hours_from_creation=24,
            PREDISPATCHSEQNO=1,
            RUNNO=1,
            DEMAND50=np.arange(6),
        )
    )

    def snapshots(z):
        return nem_bridge.snapshots(z, (17, 20), ["DEMAND50"])

    assert snapshots(x).DEMAND50.item() == 5
    x.loc[0, "report_created_aest"] = "2026-01-30"
    assert snapshots(x).empty
    x.loc[1, "source_member"] = "b"
    with pytest.raises(ValueError, match="Mixed reports"):
        snapshots(x)


@cached
def test_weights_and_cloud_arithmetic():
    model = pd.read_csv(RESULTS / "phase4_demand_sensitivity.csv")
    weights = model[["inland_weight", "coastal_weight"]]
    assert ((weights >= 0) & (weights <= 1)).all().all()
    np.testing.assert_allclose(weights.sum(axis=1), 1)
    scenario = pd.read_csv(RESULTS / "phase4_mw_flex_matrix.csv")
    np.testing.assert_allclose(scenario.thermal_mw + scenario.cloud_mw, scenario.net_mw, atol=1e-5)
    assert (scenario[scenario.scenario.eq("dry") | scenario.window.eq("evening")].cloud_mw == 0).all()
    by = ["region", "window", "start_c", "delta_c"]
    pair = scenario.pivot(index=by, columns="scenario", values="thermal_mw")
    np.testing.assert_allclose(pair.dry, pair.storm)
    focus = scenario.query("scenario=='storm' and window=='afternoon' and start_c==32 and end_c==27")
    assert set(focus.region) == {"NSW1", "QLD1", "VIC1"}
    assert (focus.shortwave_delta_w_m2 == -250).all()
    assert (focus.thermal_mw < focus.net_mw).all() and (focus.net_mw < 0).all()


def test_cli_all_stages_in_order(monkeypatch):
    from types import SimpleNamespace

    seen = []

    def stub(name):
        return lambda: seen.append(name)

    modules = ["ingest", "events", "flex_model", "fragility_model", "nem_bridge", "report"]
    monkeypatch.setattr(
        cli,
        "study",
        SimpleNamespace(
            **{
                name: SimpleNamespace(**{("main" if name == "nem_bridge" else "run"): stub(name)})
                for name in modules
            }
        ),
    )
    cli.main(["--stage", "all"])
    assert seen == modules


@cached
def test_cached_cli_offline_manifest(tmp_path):
    # Forbid training/acquisition imports in a fresh interpreter, even on a fully provisioned machine.
    script = ROOT / "scripts/run_weather_precip_flex.py"
    guard = """import sys,runpy
def deny(event,args):
    if event=='socket.connect':
        raise RuntimeError('network attempted')
    if event=='open' and str(args[0]).endswith('.parquet'):
        raise RuntimeError('raw input attempted')
sys.addaudithook(deny)
for name in ('ingest','events','flex_model','fragility_model','nem_bridge'):
    sys.modules['nemic.experiments.weather_precip_flex.'+name]=None
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
    subprocess.run(
        [sys.executable, "-c", guard, str(script), "--stage", "report", "--report-dir", str(tmp_path)],
        check=True,
        cwd=ROOT,
        timeout=90,
    )
    meta = json.loads((tmp_path / "manifest.json").read_text())
    assert meta["research_only"] and not meta["receipt_time_verified"]
    assert meta["offline_checks"]["external_resources"] == 0

    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    assert meta["files_sha256"] == {
        p.relative_to(tmp_path).as_posix(): sha(p)
        for p in tmp_path.rglob("*")
        if p.is_file() and p.name != "manifest.json"
    }
    assert {f for f in meta["source_sha256"] if f.endswith(".json")} == {
        p + ".json" for p in report.PHASES
    }
    for file, digest in meta["source_sha256"].items():
        assert sha(RESULTS / file) == digest
    html = (tmp_path / "index.html").read_text(encoding="utf8")
    md = (tmp_path / "REPORT.md").read_text(encoding="utf8")
    assert report.get_plotlyjs() in html and "Plotly.react(" in html
    assert not re.search(r"""<(?:script|link)\b[^>]*(?:src|href)=["'](?:https?:)?//""", html, re.I)
    assert html.count("<figure>") == html.count("<select ") == 6
    nav = html.split("<nav>")[1].split("</nav>")[0]
    ids = re.findall(r'href="#([^"]+)"', nav)
    assert set(ids) == set(report.NAV)
    assert all(html.count(f'id="{k}"') == 1 for k in ids)
    csvs = list((tmp_path / "evidence").glob("*.csv"))
    assert csvs and sum(p.stat().st_size for p in csvs) < 1_000_000
    assert all(
        "prediction" not in p.name and f"evidence/{p.name}" in md and f"evidence/{p.name}" in html
        for p in csvs
    )
    for target in re.findall(r"\]\(([^)]+)\)", md):
        file, _, fragment = target.partition("#")
        assert (tmp_path / file).exists()
        if fragment:
            assert f'id="{fragment}"' in html


@cached
def test_corrupt_cache_fails_closed(tmp_path):
    c = report.Cache(RESULTS)
    c.root = tmp_path
    (tmp_path / "phase1_coverage.csv").write_text("changed")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        c.read("phase1_coverage")


def test_performance_edition_offline_and_hashed():
    folder = ROOT / "reports/weather_precip_flex"
    meta = json.loads((folder / "performance_manifest.json").read_bytes())
    html = (folder / "performance_report.html").read_text(encoding="utf8")
    assert meta["research_only"] and not meta["receipt_time_verified"]
    assert meta["linter"]["status"] == meta["playwright"]["status"] == "passed"
    assert html.count('class="katex"') == meta["katex_formula_count"] > 25
    assert 'class="katex-error"' not in html and "data:font/woff2;base64," in html
    assert not re.search(r"<(?:script|link)\b[^>]*(?:src|href)=", html, re.I)
    ids = re.findall(r'href="#([^"]+)"', html.split("<nav")[1].split("</nav>")[0])
    assert len(ids) == 5 and all(html.count(f'id="{k}"') == 1 for k in ids)
    assert html.count('<figure class="exhibit"') == meta["exhibit_count"] == 8
    assert meta["chart_count"] == 7
    files = meta["files_sha256"]
    assert {"PERFORMANCE_REPORT.md", "performance_report.html"} <= set(files)
    assert sum((folder / k).stat().st_size for k in files if k.endswith(".csv")) == meta["evidence_bytes"] < 500000
    for name, digest in files.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest


@cached
def test_performance_cached_rebuild(tmp_path):
    from nemic.experiments.weather_precip_flex import performance_report as perf

    cli.main(["--stage", "performance_report", "--report-dir", str(tmp_path)])
    meta = json.loads((tmp_path / perf.MANIFEST).read_bytes())
    assert meta["http_calls"] == 0
    for base, key in [(ROOT, "sources_sha256"), (tmp_path, "files_sha256")]:
        for name, digest in meta[key].items():
            assert report.digest(base / name) == digest
    assert meta["files_sha256"] == json.loads((perf.OUTPUT / perf.MANIFEST).read_bytes())["files_sha256"]
    for view in meta["playwright"]["viewports"].values():
        assert view["exhibits"] == 8 and view["formulas"] == meta["katex_formula_count"]
        assert not any(view[k] for k in ("errors", "raw_math", "broken", "network", "console_errors", "overflow"))


def test_refresh_interval_and_noop(monkeypatch, tmp_path):
    from nemic.experiments.weather_precip_flex import refresh
    from types import SimpleNamespace
    from datetime import date

    last = date(2025, 1, 3)
    assert refresh.window(last, last) is None
    assert refresh.window(last, last - config.DAY) is None
    assert refresh.window(last, last + config.DAY) == (last + config.DAY, last + config.DAY)
    monkeypatch.setattr(config, "HOME", tmp_path)
    monkeypatch.setattr(config, "OUT", tmp_path)
    monkeypatch.setattr(events, "RESULTS", tmp_path)
    manifest = dict(status="complete", outputs={}, requests={}, local_sha256={})
    for name in refresh.TABLES:
        path = tmp_path / (name + ".parquet")
        frame = pd.DataFrame(
            dict(
                valid_time_utc=[pd.Timestamp("2025-01-03T23:00Z")],
                valid_date_aest=[last],
                aao_lag1d=[1.0],
                soi_lag1m=[2.0],
            )
        )
        frame.to_parquet(path)
        manifest["outputs"][path.name] = dict(
            end_utc=str(frame.valid_time_utc.iloc[0]), rows=1, sha256=refresh.i.digest(path)
        )
    refresh.i.save(tmp_path / "ingest_manifest.json", manifest)
    refresh.i.save(
        tmp_path / "phase1_events_and_trends.json",
        dict(panels={"daily_event_panel_2024_2026": dict(last=str(last))}),
    )
    monkeypatch.setattr(refresh.i, "Client", lambda: SimpleNamespace(events=[], sources={}))
    monkeypatch.setattr(refresh.i, "DATA", tmp_path)
    result = refresh.run(last)
    assert result["no_op"] and result["http_calls"] == result["rows_added"] == 0
    assert (tmp_path / "refresh_manifest.json").exists()


def test_refresh_era_lag_and_climate_snapshot(tmp_path):
    from nemic.experiments.weather_precip_flex import refresh
    from datetime import date

    first = date(2026, 1, 1)
    grid = pd.date_range(first, periods=48, freq="h", tz="UTC").repeat(6)
    block = pd.DataFrame(
        dict(valid_time_utc=grid, **{k: np.where(grid.day == 1, 1.0, np.nan) for k in config.ERA})
    )
    assert len(refresh.era_complete(block, first)) == 144
    (tmp_path / "aao").write_text("year,month,day,aao_index_cdas\n2025,12,31,4\n2026,1,1,5\n")
    (tmp_path / "soi").write_text("202512,3.0\n")
    old = pd.DataFrame(
        dict(
            aao_period=[date(2025, 12, 31)], soi_period=["2025-12"], aao=[4.0], soi=[np.nan], soi_lag1m=[2.0]
        )
    )

    class Client:
        def fetch(self, url, params):
            return tmp_path / ("soi" if url == config.SOI else "aao")

    panel = refresh.climate_update(Client(), old, first)
    assert len(panel) == 2 and panel.aao_lag1d.iloc[-1] == 4 and panel.soi_lag1m.iloc[-1] == 3


def fake_weather(url, params, timeout):
    from nemic.experiments.weather_precip_flex import live
    from types import SimpleNamespace

    today = live.now().astimezone(config.AEST).date()
    utc = pd.date_range(today, periods=9 * 24, freq="h", tz="UTC")
    h = utc.tz_convert(config.AEST).hour.to_numpy()
    data = []
    for i in range(len(params["latitude"].split(","))):
        hourly = {"time": utc.strftime("%Y-%m-%dT%H:%M").tolist()}
        for field in params["hourly"].split(","):
            var, _, lead = field.partition("_previous_day")
            value = dict(
                temperature_2m=34 + i / 3 - abs(h - 15) * 0.6 + int(lead or 0),
                precipitation=(h == 12) * 2.0,
                cloud_cover=40.0,
                shortwave_radiation=450.0,
                dew_point_2m=17.0,
                wind_speed_10m=15.0,
                wind_direction_10m=165.0,
                cape=200.0,
            )[var]
            values = np.broadcast_to(value, h.shape).astype(float)
            hourly[field] = values.tolist()
            if url == config.PREVIOUS and lead == "5":
                hourly[field] = [None] * len(utc)
            if url == live.ENSEMBLE:
                hourly[field + "_member01"] = (values + (-4 if var == "temperature_2m" else 0.5)).tolist()
        data.append(dict(location_id=i, utc_offset_seconds=0, hourly=hourly))
    return SimpleNamespace(
        status_code=200,
        headers={},
        raise_for_status=lambda: None,
        json=lambda: data,
        content=json.dumps(data).encode(),
    )


@pytest.fixture
def miniature(tmp_path, monkeypatch):
    from nemic.experiments.weather_precip_flex import live, forward, flex_model as f
    from types import SimpleNamespace

    monkeypatch.setattr(config, "HOME", tmp_path)
    monkeypatch.setattr(live, "session", lambda: SimpleNamespace(get=fake_weather))
    monkeypatch.setattr(live.time, "sleep", lambda _: None)
    monkeypatch.setattr(f, "ROUNDS", 2)
    dates = pd.date_range(live.now().astimezone(config.AEST).date() + config.DAY, periods=7)
    p85 = {s: np.full(366, 30.0) for s in config.CORE}
    payloads, _ = live.fetch(tmp_path / "mock")
    d, h = forward.features(payloads, dates, p85)
    from threadpoolctl import threadpool_limits

    with threadpool_limits(limits=1):
        yield d, h, p85


def test_live_contract_and_older_drift(miniature):
    from nemic.experiments.weather_precip_flex import bundle

    d, _, _ = miniature
    assert d.groupby("lead_days_actual").mapped_model_lead.first().tolist() == [1, 2, 3, 3, 5, 5, 5]
    assert d.loc[d.lead_days_actual.eq(1), "drift_d2_to_d1_tmax"].eq(-2).all()
    assert d.drift_d5_to_d3_tmax.isna().all()
    assert d.precip_onset_hr.eq(12).all() and d.tmax_hour_aest.eq(15).all()
    for (model, lead), block in d.groupby(["model", "lead_days"]):
        cols = bundle.columns(model, lead)
        assert not set(cols).intersection(fragility_model.CLIMATE)
        assert not any(fragility_model.FORBIDDEN.match(k) for k in cols)
        a, _ = fragility_model.design(block, cols, lead)
        b, _ = fragility_model.design(block.assign(era5_tmax_c=1e9, delta_era5_c=2e9), cols, lead)
        np.testing.assert_equal(a, b)


def test_train_save_and_tamper(tmp_path, miniature):
    from nemic.experiments.weather_precip_flex import bundle

    d, _, _ = miniature
    model = config.GFS
    rows = d[(d.model == model) & (d.lead_days_actual == 1)]
    sample = pd.concat(
        [rows.assign(valid_date_aest=day) for day in pd.date_range("2024-01-01", periods=50)],
        ignore_index=True,
    )
    rng = np.random.default_rng(7)
    sample["delta_era5_c"] = rng.normal(size=len(sample))
    for target in fragility_model.TARGETS:
        sample[target] = rng.random(len(sample)) < 0.3
    fit, stats, error = bundle.fit_fragility(sample, model, 1)
    assert stats["early_n"] + stats["hold_n"] < len(sample) and error < 1e-10
    root = tmp_path / "bundle"
    saved = bundle.save_bundle(root, dict(phase2={}, phase3=fit, phase4={}), {})
    assert all(np.isfinite(v).all() for v in bundle.score(saved["phase3"], rows, model, 1).values())
    for name in [*bundle.FILES.values(), bundle.MANIFEST]:
        path = root / name
        original = path.read_bytes()
        path.write_bytes(original + b"x")
        with pytest.raises(ValueError, match="SHA256"):
            bundle.load_bundle(root)
        path.write_bytes(original)


def test_mock_forward_package(miniature, tmp_path):
    from nemic.experiments.weather_precip_flex import bundle, forward, flex_model as f
    from sklearn.linear_model import Ridge

    d, h, p85 = miniature
    phase3 = dict(models={}, p85=p85)
    for (model, lead), block in d.groupby(["model", "lead_days"]):
        fields = bundle.columns(model, lead)
        X, _ = fragility_model.design(block, fields, lead)
        beta = np.zeros(X.shape[1] + 1)
        phase3["models"][f"{model}_D{lead}"] = dict(
            columns=fields,
            **bundle.scale(X),
            coef={t: beta for t in (*fragility_model.TARGETS, *fragility_model.QUANTILES)},
            calibration={t: (1.0, 0.0, False) for t in fragility_model.TARGETS},
        )
    for field in (
        "precip_peak_mm",
        "precip_onset_hr",
        "precip_solar_weighted",
        "cooling_wind_frac",
        "sw_peak_mean",
    ):
        d["stress_" + field] = d[field]
    x = f.features(d, "stress")
    phase2 = {
        name: bundle.fit_surface(x, np.linspace(-2, 1, len(x)), name == "M3")[0] for name in ("M2", "M3")
    }
    phase2["hourly"] = {
        state + "_" + regime: dict(beta_pre=-0.01, gamma_max=0.5, lambda_per_hr=0.6, delta_frontal_c=1.0)
        for state in f.STATES
        for regime in ("convective", "frontal")
    }
    fit = Ridge().fit(np.eye(116), np.arange(116))
    phase4 = {
        region + "_" + window: dict(inland_weight=0.4, model=fit)
        for region in d.region.unique()
        for window in nem_bridge.WINDOWS
    }
    root = tmp_path / "bundle"
    bundle.save_bundle(
        root,
        dict(phase2=phase2, phase3=phase3, phase4=phase4),
        dict(train_date_span=["2020-01-01", "2021-01-01"]),
    )
    out = forward.run(7, root, tmp_path / "runs")
    meta = json.loads((out / "forward_manifest.json").read_text())
    assert meta["http_calls"] == 8 and meta["research_only"]
    assert meta["rows"] == dict(
        summary=84, scenarios=840, hourly_profiles=2184, nem_mw_flex=42, ensemble_context=84
    )
    for name, sha in meta["files_sha256"].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == sha
        assert (out / name).read_bytes() == (out.parent / "latest" / name).read_bytes()
        if name.endswith(".csv"):
            frame = pd.read_csv(out / name)
            assert frame.lead_days_actual.map(forward.LEADS).eq(frame.mapped_model_lead).all()
    ens = pd.read_csv(out / "forward_ensemble_context.csv")
    assert ens.ens_prob_bust_3c.eq(0.5).all()
    np.testing.assert_allclose(ens.ens_corr_rain_tmax, -1)
    html = (out / "forward_briefing.html").read_text(encoding="utf8")
    assert report.get_plotlyjs() in html and (out / "forward_briefing.md").exists()
    assert not re.search(r"<(?:script|link)\b[^>]*(?:src|href)=", html, re.I)
    mw = pd.read_csv(out / "forward_nem_mw_flex.csv")
    np.testing.assert_allclose(mw.q10_storm_pm_delta_mw, mw.q10_dry_pm_delta_mw + mw.pm_solar_offset_mw)
