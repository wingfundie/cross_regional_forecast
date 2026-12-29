"""Full-quarter paired bridge, deterministic artifacts and offline UI checks."""

from base64 import b64decode
from hashlib import sha256
import gzip
from io import BytesIO
import json
import os
from pathlib import Path
import re
from threading import Thread
from time import perf_counter
from types import SimpleNamespace
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import pytest

from bidstack.config import LOCAL_MOUNTS
from bidstack.contracts.assumptions import load_pack
from bidstack.contracts.manifest import DiskBudgetExceededError, DiskGuard
from bidstack.explorer.server import make_server
from bidstack.explorer.static_report import export_html
from bidstack.layer1 import network_envelopes, weather_sim
from bidstack.layer3 import (
    QuarterlyForecastEngine,
    exact_shapley,
    export_run,
    read_manifest,
    replay_run,
)
from bidstack.layer3.engine import MW, restore, BaselineFleetPredictor
from bidstack.layer3.risk_metrics import daily_minima, path_metrics, summarize_risk


mounted = pytest.mark.skipif(
    not all(
        path.exists()
        for path in (
            weather_sim.OUTPUT,
            network_envelopes.CAPACITY,
            network_envelopes.LEADING,
            LOCAL_MOUNTS.interconnectors_5min_parquet,
        )
    ),
    reason="Local Layer 1 data required",
)


def scenario():
    q = load_pack()
    q.fuel.gas_aud_gj = 18.0
    q.fuel.lgc_aud_mwh = 25.0
    q.weather.temperature_delta_c = 2.0
    q.weather.demand_factor = 1.08
    q.outages.forced_outage_rate = 0.09
    q.network.upper_mw["QNI"] = 30.0
    q.priors.hydro_storage_fraction = 0.12
    return q


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return QuarterlyForecastEngine(tmp_path_factory.mktemp("run")).run(
        scenario(), seed=42, n_paths=3, predictor=BaselineFleetPredictor()
    )


def test_complete_days_and_spells():
    a = np.zeros((3, 7, 12, 3, 5))
    a[0, [0, 1, 2, 4, 5], :, 0, 0] = -19
    a[1, 3, 11, 0, 0] = -3
    a[2, 0, 0, 1, 3] = -2
    m = path_metrics(daily_minima(a))
    assert m["tight_days"][:, 0, 0].tolist() == [5, 1, 0]
    assert m["longest_spell"][:, 0, 0].tolist() == [3, 1, 0]
    rows, choices = summarize_risk(a, a * 0)
    assert rows[0]["mean"] == 2 and rows[0]["p50"] == 1
    assert rows[0]["worst_deficit_mw"] == 19 and rows[15]["mean"] == 0
    assert all(i in range(3) for i in choices.values())
    with pytest.raises(ValueError):
        daily_minima(a[:, :, :11])


@mounted
def test_manifest_replay_and_guard(run, tmp_path):
    raw = run.read_bytes()
    m = read_manifest(run)
    assert m["coupled_lp"]["steps_per_day"] == 17
    assert len(m["sampled_dates"]) == 3 and len(m["dates"]) == 90
    assert len(raw) < 1_000_000
    copy = replay_run(run, output_dir=tmp_path)
    assert copy != run and copy.read_bytes() == raw
    assert (
        sha256(raw).hexdigest()
        == run.parent.name
        == copy.with_suffix(".sha256").read_text()
    )
    copy.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        read_manifest(copy)
    guard = DiskGuard(root=tmp_path, hard_cap_bytes=100, safety_reserve_bytes=0)
    with pytest.raises(DiskBudgetExceededError):
        QuarterlyForecastEngine(tmp_path, guard=guard).run(
            load_pack(),
            seed=42,
            n_paths=1,
            run_coupled_lp=False,
            predictor=BaselineFleetPredictor(),
        )


@mounted
def test_exact_shapley(run):
    # As in Layer 2.5, benchmark warm solvers. Include sampling and 32 full-quarter cases.
    # The identity holds path by path, so 200 paths are needed only for the timing bound.
    timed = os.environ.get("BIDSTACK_RUN_BENCHMARKS") == "1"
    n = 200 if timed else 8
    p, q = load_pack(), scenario()
    start = perf_counter()
    result = exact_shapley(
        p, q, seed=42, n_paths=n, predictor=BaselineFleetPredictor()
    )
    elapsed = perf_counter() - start
    assert result["subset_count"] == 32
    for measure in ("mean_depth_mw", "tight_days"):
        x = result[measure]
        parts = np.array(list(x["contributions"].values()))
        assert parts.shape == (5, 3, 5) and len(x["subsets"]) == 32
        assert np.any(np.abs(parts) > 1e-5)
        error = abs(
            parts.sum(axis=0) - (np.array(x["scenario"]) - x["reference"])
        ).max()
        print(measure, "max error", error)
        assert error < 1e-6
    print("Shapley 32 x", n, elapsed)
    if timed:
        assert elapsed < 15


@mounted
@pytest.mark.parametrize(
    "resolution,steps,fmt",
    [("block", 5, "csv"), ("evening", 12, "parquet"), ("hour", 24, "parquet")],
)
def test_export_hierarchy(run, tmp_path, resolution, steps, fmt):
    files = export_run(run, tmp_path, resolution=resolution, fmt=fmt)
    read = pd.read_csv if fmt == "csv" else pd.read_parquet
    e, b, r = [read(files[k]) for k in ("entity", "bucket", "region")]
    assert [len(frame) for frame in (e, b, r)] == [
        90 * steps * size for size in (77, 30, 5)
    ]
    assert e[e.cohort_tier == "flagship"].model_entity.nunique() == 52
    assert e[e.cohort_tier == "residual"].model_entity.nunique() == 25
    assert np.all(np.diff(e[list(MW)], axis=1) >= 0)
    keys = ["path_id", "calendar_date", "interval_end_nem", "region_id"]
    for low, high, k in [
        (e, b, keys + ["reporting_bucket"]),
        (b, r, keys),
        (e, r, keys),
    ]:
        np.testing.assert_array_equal(
            low.groupby(k)[list(MW)].sum(), high.set_index(k).sort_index()[list(MW)]
        )
    if resolution == "block":
        m = read_manifest(run)
        reference = np.array(m["paths"]["representative"]["mean_blocks"])
        for j, region in enumerate(m["regions"]):
            np.testing.assert_allclose(
                r[r.region_id == region].groupby("block_id")[list(MW)].mean(),
                reference[:, j],
                atol=0.0,
                rtol=0.0,
            )


@mounted
def test_predictor_contract(tmp_path):
    def predict(x, pack):
        df = x.block_frame()
        for col in MW[:-1]:
            df[col] = df.maxavail_mw * 0.5
        return SimpleNamespace(df=df)

    path = QuarterlyForecastEngine(tmp_path).run(
        load_pack(), seed=7, n_paths=1, predictor=predict, run_coupled_lp=False
    )
    with pytest.raises(ValueError, match="predictor"):
        restore(read_manifest(path))
    fleet = restore(read_manifest(path), predict)
    values = fleet._path(0, "evening")
    for i in range(5):
        np.testing.assert_allclose(
            fleet.evening_supply()[0, :, :, 0, i],
            values[:, :, fleet.draws.reg == i, 6].sum(axis=2),
        )


@pytest.fixture(scope="module")
def report(run, tmp_path_factory):
    return export_html(run, tmp_path_factory.mktemp("offline") / "quarter.html")


@mounted
def test_offline_downloads(report, run):
    html = report.read_text(encoding="utf-8")
    assert not re.search(r'(?:src|href)=[\'"](?:https?:)?//', html)
    assert "@@" not in html and not re.search(r"<script[^>]*src=", html)
    assert all(
        v in html
        for v in (
            "AGL",
            "Alinta",
            "Snowy Hydro",
            "EnergyAustralia",
            "Origin",
            "Non-Gentailer Gas",
            "waterfall",
        )
    )
    downloads = {
        name: b64decode(data, validate=True)
        for name, data in re.findall(
            r'download="([^"]+)" href="data:[^,]+;base64,([^"]+)"', html
        )
    }
    assert downloads["manifest.json"] == run.read_bytes()
    risk = pd.read_csv(BytesIO(downloads["risk.csv"]))
    assert (
        set(risk.region_id) == {"NSW1", "QLD1", "SA1", "VIC1", "TAS1"}
        and len(risk) == 30
    )
    d = json.loads(downloads["workbook.json"])
    assert d["shapley"]["subset_count"] == 32 and len(d["entities"]) == 77
    assert len(d["pools"]) == 10 and sum(pool["active"] for pool in d["pools"]) == 9
    assert run.parent.name in html


@mounted
def test_offline_layout(report):
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as api:
        if not Path(api.chromium.executable_path).exists():
            pytest.skip("Chromium unavailable")
        browser = api.chromium.launch(headless=True)
        for width in (1440, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 880}, offline=True
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(report.as_uri())
            assert not errors, errors
            page.wait_for_selector("#waterfall svg")
            page.wait_for_function(
                "document.querySelector('#verify').textContent.includes('verified')"
            )
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert page.locator(".day").count() == 180
            assert page.locator("#station option").count() == 52
            page.select_option("#region", "TAS1")
            page.select_option("#period", "5")
            page.select_option("#path", "p90")
            page.select_option("#owner", "Non-Gentailer Gas")
            page.select_option("#measure", "mean_depth_mw")
            assert "TAS1" in page.inner_text("#headline")
            assert "MW" in page.inner_text("#waterTitle")
            assert not errors, errors
            page.close()
        browser.close()


@mounted
def test_workbench_loopback(tmp_path):
    with make_server(
        port=0,
        n_paths=1,
        engine=QuarterlyForecastEngine(tmp_path),
        predictor=BaselineFleetPredictor(),
        run_coupled_lp=False,
    ) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            first = server.current
            q = load_pack()
            q.outages.mt_pasa_mw["BAYSW"] = 0.0
            body = q.model_dump_json().encode()
            with urlopen(
                Request(
                    url + "/run",
                    data=body,
                    headers={"Content-Type": "application/json"},
                ),
                timeout=90,
            ) as response:
                assert (
                    server.current != first
                    and json.load(response)["run"] == server.current.parent.name
                )
            with urlopen(
                Request(url, headers={"Accept-Encoding": "gzip"}), timeout=90
            ) as response:
                assert b"live=true" in gzip.decompress(response.read())
            with urlopen(
                url
                + "/export?run="
                + server.current.parent.name
                + "&format=parquet&level=entity&resolution=block&path=0",
                timeout=90,
            ) as response:
                data = pd.read_parquet(BytesIO(response.read()))
                assert data.loc[data.station == "BAYSW", "maxavail_mw"].max() == 0
        finally:
            server.shutdown()
            thread.join(timeout=10)
