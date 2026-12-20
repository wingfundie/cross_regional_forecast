"""Integration evidence for the local Stage A research release."""

from base64 import b64decode
import json
import re
import subprocess
import sys
import numpy as np
import pytest
from bidstack.config import (
    DATA_DIR,
    REPO_ROOT,
    EXECUTION_DIR,
    NEM_REGIONS,
    HARD_DISK_CAP_BYTES,
)
from bidstack.contracts.manifest import sha256_file, dir_size_bytes
from bidstack.pipeline import MONTHS, P2, P4, P5, WORKBOOK
from bidstack.layer3.engine import (
    QuarterlyForecastEngine,
    restore,
    read_manifest,
    replay_run,
)
from bidstack.layer3.shapley import exact_shapley
from bidstack.contracts.assumptions import load_pack
from bidstack.layer3.trained import StageAPredictor
from bidstack.promotion import LOCK
from bidstack.layer2.dense import dense_lift


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def test_cli():
    s = subprocess.check_output(
        [sys.executable, "-m", "bidstack", "--help"], text=True, cwd=REPO_ROOT
    )
    for (
        name
    ) in "audit-mounts roster phase0-sandbox pilot-a ingest-stage-a weather-spine run-phase2 run-phase4 run-forecast export-html serve".split():
        assert name in s


def test_dense_nested_projection():
    rng = np.random.default_rng(53)
    amount = rng.exponential(size=(3, 5, 6, 11))
    q = np.cumsum(amount, axis=-1)
    block = np.concatenate(
        [q, q[..., -1:] + rng.choice([0, 3], size=q[..., -1:].shape)], axis=3
    )
    profile = rng.exponential(size=(2, 6, 36, 11))
    profile[profile < 0.5] = 0
    z = dense_lift(block, profile, np.array([0, 1, 1]))
    assert np.all(np.diff(z, axis=-1) >= -1e-8)
    for j, (a, b) in enumerate(zip([0, 6, 9, 16, 21], [6, 9, 16, 21, 24])):
        np.testing.assert_allclose(z[:, a:b].mean(1), block[:, j], atol=1e-7)
    np.testing.assert_allclose(
        z[:, 24:].reshape(3, 6, 2, 6, 12).mean(2), z[:, 15:21], atol=1e-7
    )


@pytest.mark.skipif(not P2.exists(), reason="Local analytics required")
def test_real_analytics():
    x = read(P2)
    assert x["months"] == MONTHS and len(MONTHS) == 23
    assert x["flagship_stations"] == 52 and x["entities"]["residual"] == 25
    assert x["vre_pools"] == 9 and x["fcas"]["months"] == 23
    assert x["fcas"]["matched"] > 0
    for name, digest in x["files"].items():
        assert sha256_file(EXECUTION_DIR / "analytics" / name) == digest
    for name, digest in x["sha256"].items():
        path = REPO_ROOT / name
        if path.exists():
            assert sha256_file(path) == digest


@pytest.mark.skipif(not P4.exists(), reason="Frozen rolling evidence required")
def test_frozen_selection():
    x = read(P4)
    assert set(x["routes"]) == {"1", "90"}
    assert all(set(a) == set(NEM_REGIONS) for a in x["routes"].values())
    assert x["sha256"] == read(LOCK)["sha256"] == x["confirmation"]["sha256"]
    assert set(x["confirmation"]["regions"]) == {"NSW1", "QLD1"}
    assert x["leakage"]["chronology"] and not x["leakage"]["strict_receipts"]
    assert x["variance"]["90"]["complexity_cap"] == (
        x["variance"]["90"]["layer1_share"] > 0.75
    )
    assert len(x["folds"]) == 16
    for name, digest in x["folds"].items():
        path = EXECUTION_DIR / "folds" / name
        assert sha256_file(path) == digest
        f = read(path)
        assert f["train_last"] < f["origin"]
        assert f["mode"] == "A" or f["latest_driver"] < f["origin"]
        assert len(f["scores"]) == 9
        assert all(
            len(r["point"]) == 10
            for regions in f["scores"].values()
            for r in regions.values()
        )
        assert f["diagnostic"] == (f["quarter"] == "FY26Q1")


def check_bridge(bridge):
    assert bridge["subset_count"] == 32
    for key in ("mean_depth_mw", "tight_days"):
        x = bridge[key]
        assert len(x["subsets"]) == 32
        np.testing.assert_allclose(
            np.sum(list(x["contributions"].values()), axis=0),
            np.subtract(x["scenario"], x["reference"]),
            atol=1e-6,
            rtol=0,
        )


@pytest.mark.skipif(
    not LOCK.exists() or not (DATA_DIR / "models").is_dir(),
    reason="Stage A fit required",
)
def test_trained_replay_and_bridge(tmp_path):
    model = StageAPredictor()
    q = load_pack()
    q.outages.mt_pasa_mw["ER01"] = 0
    engine = QuarterlyForecastEngine(tmp_path)
    path = engine.run(q, n_paths=1, seed=19, run_coupled_lp=False)
    m = read_manifest(path)
    assert m["predictor"] == model.model_id and m["routes"] == model.routes
    assert max(m["lift_audit"].values()) < 1e-6
    assert replay_run(path, predictor=model) == path
    fleet = restore(m, model)
    hh = fleet._path(0, "evening")
    hour = fleet._path(0, "hour")
    np.testing.assert_allclose(
        hh.reshape(90, 6, 2, 77, 12).mean(2), hour[:, 15:21], atol=1e-5
    )
    supply = fleet.evening_supply()
    for i in range(5):
        np.testing.assert_allclose(
            supply[0, :, :, :, i],
            hh[:, :, fleet.draws.reg == i, 6:9].sum(axis=2),
            atol=1e-6,
        )
    check_bridge(exact_shapley(load_pack(), q, n_paths=1, seed=19, predictor=model))


@pytest.mark.skipif(not P5.exists(), reason="Offline Stage A workbook required")
def test_offline_workbook():
    s = read(P5)
    assert sha256_file(WORKBOOK) == s["offline_sha256"]
    html = WORKBOOK.read_text(encoding="utf8")
    assert "@@" not in html and not re.search(
        r"""(?:href|src)=['"](?:https?:)?//|<script[^>]+src=""", html
    )
    data = {
        name: b64decode(payload, validate=True)
        for name, payload in re.findall(
            r'download="([^"]+)" href="data:[^,]+;base64,([^"]+)"', html
        )
    }
    workbook = json.loads(data["workbook.json"])
    m = json.loads(data["manifest.json"])
    assert m["predictor"] == s["predictor"] and m["predictor"].startswith("stage-a:")
    check_bridge(workbook["shapley"])
    assert workbook["shapley"] == s["shapley"]
    entities = workbook["entities"]
    assert len(entities) == 77 and len({e["reporting_bucket"] for e in entities}) == 30
    for name, curves in workbook["curves"].items():
        block = np.array(curves)[:5]
        assert (np.diff(block, axis=-1) >= -1e-7).all()
        regional = np.stack(
            [
                block[:, [e["region_id"] == r for e in entities]].sum(1)
                for r in NEM_REGIONS
            ],
            axis=1,
        )
        np.testing.assert_allclose(regional, m["paths"][name]["mean_blocks"], atol=1e-7)
    assert dir_size_bytes(DATA_DIR) < HARD_DISK_CAP_BYTES


@pytest.mark.skipif(not WORKBOOK.exists(), reason="Offline workbook required")
def test_offline_rendered_release():
    sync = pytest.importorskip("playwright.sync_api")
    from pathlib import Path

    with sync.sync_playwright() as api:
        if not Path(api.chromium.executable_path).exists():
            pytest.skip("Local Chromium unavailable")
        browser = api.chromium.launch(headless=True)
        try:
            for width in (390, 1440):
                page = browser.new_page(
                    offline=True, viewport=dict(width=width, height=900)
                )
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(WORKBOOK.as_uri())
                page.wait_for_selector("#waterfall svg")
                page.wait_for_function(
                    "document.querySelector('#verify').textContent.includes('verified')"
                )
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                assert page.locator("#station option").count() == 52
                page.select_option("#region", "QLD1")
                page.select_option("#measure", "mean_depth_mw")
                assert "QLD1" in page.inner_text("#headline")
                assert not errors
                page.close()
        finally:
            browser.close()
