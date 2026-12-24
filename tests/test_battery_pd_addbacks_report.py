"""Offline integration checks for report generation, validation and publication."""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pytest
from bs4 import BeautifulSoup
from PIL import Image

from battery_pd_addbacks import analytics, cli
from battery_pd_addbacks.charts import CHARTS, build_charts
from battery_pd_addbacks.config import (
    COLUMNS, CONFIG_PATH, EVENING, HORIZON_KEYS, REGIONS, ROOT, AnalysisBundle, Audit, IngestResult, PipelineError,
    Window, load_config,
)
from battery_pd_addbacks.html_report import EVIDENCE, build_payload, render_html
from battery_pd_addbacks.manifest import NAME, PAGE, TEXT, read_manifest, verify_manifest, write_manifest
from battery_pd_addbacks.prose import LINTER, SPIKE, lint_report, render_report


def _synthetic(root: Path, *, measured_only: bool = False) -> AnalysisBundle:
    """Use real aggregations on small deterministic offer and price grids, without archives or network."""
    config = replace(load_config(root=root), assumptions={}, label_days=5, horizon_days=3)
    days = ("2025-03-01", "2025-03-02", "2025-03-03")
    window = Window(days, "2025-02-27", days[-1])
    default = config.default_assumption
    # S4 has no members. South Australia has no measured unit in either fixture.
    fleet = [
        ("EAST1", "NSW1", "measured", "S1"),
        ("WEST1", "QLD1", "measured", "S2"),
        ("LAKE1", "VIC1", "measured", "S5"),
        ("EAST2", "NSW1", "measured", "S3"),
    ]
    if not measured_only:
        fleet += [("HILL1", "QLD1", "provisional", "S2"), ("BAY1", "SA1", "commissioning", "S0")]
    rows, offers = [], []
    periods = range(EVENING[0], EVENING[1] + 1)
    for i, (duid, region, status, label) in enumerate(fleet):
        assumed = status == "commissioning"
        rating = 110 + i * 10
        slots = 0 if assumed else 36 if status == "provisional" else 108
        rows.append(dict(
            duid=duid, name=duid[:-1].title() + " BESS", participant="Test & Co", region=region, mw=rating,
            mwh=np.nan if assumed else 2 * rating, hours=np.nan if assumed else 2.0, status=status,
            label=label, archetype=default.central if assumed else label, label_basis="assumption" if assumed else "rule",
            first_valid_day="" if assumed else days[0], open_slots=slots, open_share=slots / 108, is_default=assumed,
            tier=default.tier if assumed else "", owner_note="", basis=default.basis if assumed else "",
            **{f"assumed_{s}": getattr(default, s) if assumed else label for s in ("low", "central", "high")},
        ))
        for day in days:
            for period in periods:
                cap = rating if status == "measured" or (status == "provisional" and day == days[-1]) else 0
                row = dict(duid=duid, day=day, period=period)
                for j, key in enumerate(HORIZON_KEYS):
                    q = min(cap, 15 + j * (i + 1) + period % 7)
                    row.update({f"{key}_{m}": v for m, v in
                                dict(cap=cap, tot=cap, q100=q / 2, q300=q, q1000=(cap + q) / 2).items()})
                offers.append(row)
    units = pd.DataFrame(rows, columns=COLUMNS["units"])
    horizons = pd.DataFrame(offers)
    prices = pd.DataFrame([
        (region, day, p, 400 if day != days[0] else 200, 500 if region == "NSW1" and day == days[-1] else 100)
        for region in REGIONS for day in days for p in periods
    ], columns=["region", "day", "period", "pd_rrp", "rrp"])
    measured = analytics._measured_offers(window, units, horizons)
    shares = analytics._group_shares(units, measured)
    totals = analytics._scenario_totals(window, units, measured, shares)
    curves = analytics._unit_curves(config, units, measured, shares, horizons)
    audit = Audit(len(measured), 0.0, None, 0, 0, 0, 0, 3, 2, None, ("OUT1",),
                  () if measured_only else ("BAY1",), (), availability_checked=len(measured),
                  availability_unresolved=0 if measured_only else 12, statistics_first="2025-02-27", warmup_first="")
    return AnalysisBundle(
        config, window, audit, fleet=analytics._fleet(units), lookup=analytics._lookup(units, totals, prices),
        half_hours=analytics._half_hours(totals), archetypes=analytics._archetypes(units, shares),
        regional_strategy=analytics._regional_strategy(units, measured), washouts=analytics._washouts(prices),
        units=analytics._with_additions(units, measured, curves), unit_curves=curves,
        sources=pd.DataFrame([["test", "offers", days[0], "", "test.zip", 7, "0" * 64, "package"]],
                             columns=COLUMNS["sources"]),
    )


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    return _synthetic(tmp_path_factory.mktemp("synthetic"))


def _build(bundle, folder):
    with matplotlib.rc_context({"text.parse_math": True, "savefig.transparent": True}):
        charts = build_charts(bundle, folder / "charts")
        assert matplotlib.rcParams["text.parse_math"]  # rendering must restore the caller's style
    evidence = analytics.write_evidence(bundle, folder / "evidence")
    text = render_report(bundle, charts)
    (folder / TEXT).write_text(text, encoding="utf-8")
    lint = lint_report(folder / TEXT)
    assert lint.passed and not lint.errors and not lint.warnings, lint
    page = render_html(bundle, text, charts, evidence)
    (folder / PAGE).write_text(page, encoding="utf-8")
    write_manifest(bundle, folder, lint)
    assert verify_manifest(folder) == []
    return folder


@pytest.fixture(scope="module")
def report(bundle, tmp_path_factory):
    return _build(bundle, tmp_path_factory.mktemp("report"))


def test_charts(report, bundle):
    assert bundle.archetypes.set_index("strategy").at["S4", "units"] == 0
    assert SPIKE not in set(bundle.lookup[bundle.lookup.region == "QLD1"].regime)
    paths = sorted((report / "charts").glob("*.png"))
    assert len(paths) == 6 and {p.stem for p in paths} == set(CHARTS)
    for path in paths:
        with Image.open(path) as image:
            assert image.format == "PNG"
            assert image.getpixel((0, 0)) == (255, 255, 255, 255)
            assert image.getextrema()[3] == (255, 255)
            assert image.getextrema()[0][0] < 100  # nonblank


def _strict_lint(folder):
    cmd = [sys.executable, str(ROOT / LINTER), str(folder / TEXT), "--strict-emdash", "--json"]
    result = json.loads(subprocess.check_output(cmd, text=True))
    assert result["status"] == "passed" and result["total_emdash"] == 0
    assert result["errors"] == result["warnings"] == []


def test_prose(report, bundle):
    _strict_lint(report)
    text = (report / TEXT).read_text(encoding="utf-8")
    for phrase in ("1 March to 3 March 2025", "Rolling labels are descriptive", "offered export capacity",
                   "On 3 of them", "remaining 2 days were unscreened", "OUT1", "excluded from every total",
                   "HILL1", "Provisional", "BAY1", "default bracket", "FCAS-active (S4)",
                   "analyst-supplied assumptions", "zero mismatches", "12 unit-intervals"):
        assert phrase in text
    assert not re.search(r"\b(?:nan|inf)\b|\d{4}-\d\d-\d\d|\x60", text, re.I)
    # Vary the measured lookup independently to catch a stale headline.
    lookup = bundle.lookup.copy()
    lookup.loc[(lookup.region == "NEM") & (lookup.horizon == "D1_1300") &
               (lookup.scenario == "measured"), "add_mean_mw"] = 7654
    changed = render_report(replace(bundle, lookup=lookup), {})
    assert "7,654 MW" in changed and "7,654 MW" not in text


def _check_page(report, bundle):
    page = (report / PAGE).read_text(encoding="utf-8")
    soup = BeautifulSoup(page, "html.parser")
    data = soup.select_one("script#report-data").string
    assert json.loads(data, parse_constant=pytest.fail) == build_payload(bundle)
    assert not soup.select("script[src], link, [srcset], iframe")
    assert not re.search(r"\d(?:vh|vw)\b", soup.style.string, re.I)
    assert re.search(r"\.badge\s*\{[^}]*white-space:\s*nowrap", soup.style.string)
    ids = [e["id"] for e in soup.select("[id]")]
    assert len(ids) == len(set(ids))
    assert {"estimator", "explorer", "evidence", "est-chart", "exp-chart"} <= set(ids)
    for link in soup.select("a[href]:not([download])"):
        assert link["href"].startswith("#") and link["href"][1:] in ids
    images = soup.select("img")
    assert len(images) == 6
    expected = {p.read_bytes() for p in (report / "charts").glob("*.png")}
    assert {base64.b64decode(img["src"].removeprefix("data:image/png;base64,"), validate=True)
            for img in images} == expected
    downloads = soup.select("a[download]")
    assert {link["download"] for link in downloads} == {f"{key}.csv" for key in EVIDENCE}
    for link in downloads:
        assert base64.b64decode(link["href"].removeprefix("data:text/csv;base64,"), validate=True) == (
            report / "evidence" / link["download"]).read_bytes()


def test_offline_page(report, bundle):
    _check_page(report, bundle)
    payload = build_payload(bundle)
    json.dumps(payload, allow_nan=False)
    units = {u["duid"]: u for u in payload["units"]}
    assert units["BAY1"]["mwh"] is None and units["BAY1"]["is_default"] is True
    assert set(units["HILL1"]["curves"]) == {"low", "central", "high", "observed"}
    assert set(units["EAST1"]["curves"]) == {"measured"}
    assert all(len(v) == len(HORIZON_KEYS) for v in units["EAST1"]["curves"]["measured"].values())


def test_script_escaping_and_nonfinite_values(bundle):
    units = bundle.units.copy()
    units.loc[0, "hours"] = np.inf
    config = replace(bundle.config, version="</script><script>bad()</script>")
    changed = replace(bundle, config=config, units=units, fleet=bundle.fleet.astype({"fleet_mw": "Float32"}))
    html = render_html(changed, "# Test", {}, {})
    data = BeautifulSoup(html, "html.parser").select_one("#report-data").string
    assert "</" not in data
    payload = json.loads(data, parse_constant=pytest.fail)
    assert payload["version"] == config.version and payload["units"][0]["hours"] is None
    assert isinstance(payload["fleet"]["rows"][0][-1], float)


def test_manifest_and_cli_verify(report, tmp_path):
    record = read_manifest(report)
    files = record["files"]
    assert len(files) == 2 + len(CHARTS) + len(EVIDENCE)
    repro = record["reproducibility"]
    assert len(repro["config_sha256"]) == 64 and len(repro["code_sha256"]) == 64
    assert repro["effective_config"]["version"] == record["version"]
    assert repro["history_window"]["statistics_first"] == "2025-02-27"
    for name, entry in files.items():
        raw = (report / name).read_bytes()
        assert entry == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    args = [sys.executable, "-m", "battery_pd_addbacks", "verify", "--output"]
    subprocess.run([*args, str(report)], cwd=ROOT, check=True)
    folder = shutil.copytree(report, tmp_path / "damaged")
    (folder / NAME).write_text("{}", encoding="utf-8")
    assert subprocess.run([*args, str(folder)], cwd=ROOT).returncode == 1


def test_each_file_is_checked(report, tmp_path):
    folder = shutil.copytree(report, tmp_path / "modified")
    for name in read_manifest(report)["files"]:
        path = folder / name
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        assert any(name in error and "SHA-256" in error for error in verify_manifest(folder)), name
        path.write_bytes(data)
    (folder / PAGE).write_bytes(b"short")
    assert any("size" in error for error in verify_manifest(folder))


def test_rehashed_invalid_page_and_prose_fail(report, bundle, tmp_path):
    folder = shutil.copytree(report, tmp_path / "invalid")
    page = folder / PAGE
    page.write_text(page.read_text(encoding="utf-8") + """
        <style>p {height: 2vh; width: 3vw; background: url(elsewhere.png)}</style>
        <script src="https://example.org/load.js"></script><a href="#absent">Missing</a>
        <a href="https://example.org/">External</a>
    """, encoding="utf-8")
    lint = lint_report(folder / TEXT)
    with (folder / TEXT).open("a", encoding="utf-8") as stream:
        stream.write("\nA sentence \u2014 with a dash.\n")
    write_manifest(bundle, folder, lint)
    errors = "\n".join(verify_manifest(folder))
    for term in ("2vh", "3vw", "external file", "external URL", "load.js", "#absent", "em-dash"):
        assert term in errors


def test_protection_and_offline_run(bundle, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "report"
    folder.mkdir()
    (folder / PAGE).write_text("old", encoding="utf-8")
    config = tmp_path / "config.json"
    raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw["paths"]["data"] = str(tmp_path / "cache")
    config.write_text(json.dumps(raw), encoding="utf-8")
    args = ["run", "--config", str(config), "--output", str(folder), "--no-ingest", "--as-of", bundle.window.as_of,
            "--window-days", "3", "--workers", "1", "--force-replay"]
    monkeypatch.setattr(cli, "_fetch", lambda *_: pytest.fail("attempted network refresh"))
    assert cli.main(args) == 1
    assert "--overwrite-unversioned" in capsys.readouterr().err
    assert (folder / PAGE).read_text(encoding="utf-8") == "old"

    def build(config, *, as_of, force_replay):
        assert (config.horizon_days, config.workers, as_of, force_replay) == (3, 1, bundle.window.as_of, True)
        return replace(bundle, config=config)

    monkeypatch.setattr(analytics, "build_bundle", build)
    assert cli.main([*args, "--overwrite-unversioned"]) == 0
    assert cli.main(["verify", "--output", str(folder)]) == 0
    assert not list(tmp_path.glob(".report.*"))
    (folder / "notes.txt").write_text("keep", encoding="utf-8")
    assert cli.main(args) == 1
    assert (folder / "notes.txt").is_file()


def test_rollback_and_exclusive_lock(tmp_path, monkeypatch):
    config = load_config(root=tmp_path)
    with cli._owner(config), pytest.raises(PipelineError, match="another run"), cli._owner(config):
        pytest.fail("second owner acquired the lock")
    old, staging = tmp_path / "old", tmp_path / "staging"
    old.mkdir()
    staging.mkdir()
    (old / TEXT).touch()
    move = cli._move

    def interrupted(source, target):
        if source == staging:
            raise PipelineError("interrupted")
        move(source, target)

    monkeypatch.setattr(cli, "_move", interrupted)
    with pytest.raises(PipelineError, match="interrupted"):
        cli._swap(staging, old)
    assert (old / TEXT).exists() and staging.exists()


def test_ingest_and_status_without_network(tmp_path, monkeypatch, capsys):
    ingest = importlib.import_module("battery_pd_addbacks.ingest")
    raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw["paths"] = {name: str(tmp_path / value) for name, value in raw["paths"].items()}
    config = tmp_path / "config.json"
    config.write_text(json.dumps(raw), encoding="utf-8")
    flags = ["--config", str(config)]

    def fake_ingest(cfg, *, through):
        assert cfg.workers == 2 and through == "2025-03-03"
        assert (cfg.paths.data / "owner.lock").exists()
        return IngestResult((through,), through, 1234, ())

    monkeypatch.setattr(ingest, "ingest", fake_ingest)
    assert cli.main(["ingest", *flags, "--workers", "2", "--through", "2025-03-03"]) == 0
    assert "Added 1 trading day" in capsys.readouterr().out
    monkeypatch.setattr(ingest, "available_days", lambda cfg: ("2025-03-01", "2025-03-03"))
    assert cli.main(["status", *flags]) == 0
    assert "Missing: 2025-03-02" in capsys.readouterr().out

    raw["paths"]["report"] = str(Path(raw["paths"]["data"]) / ".." / "battery_rebids_v1" / "old")
    config.write_text(json.dumps(raw), encoding="utf-8")
    assert cli.main(["run", *flags, "--no-ingest", "--overwrite-unversioned"]) == 1
    assert "read-only" in capsys.readouterr().err


def test_all_measured_keeps_six_charts(tmp_path):
    bundle = _synthetic(tmp_path, measured_only=True)
    folder = _build(bundle, tmp_path / "report")
    _check_page(folder, bundle)


def test_reference_20_december(tmp_path):
    """Read the optional audit snapshot as data only. Never import or run a temporary helper script."""
    date = "2026-12-20"
    if base := os.getenv("BATTERY_PD_REFERENCE_BUNDLES"):
        folder = Path(base) / date
    else:
        folder = next(Path(tempfile.gettempdir()).glob(f"claude/*/*/scratchpad/ref/bundles/{date}"), None)
        if folder is None:
            pytest.skip("optional 20 December reference bundle unavailable")
    window = json.loads((folder / "window.json").read_text(encoding="utf-8"))
    window["days"] = tuple(window["days"])
    audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    bundle = AnalysisBundle(load_config(root=tmp_path), Window(**window),
                            Audit(**{k: tuple(v) if isinstance(v, list) else v for k, v in audit.items()}),
                            **{k: pd.read_parquet(folder / f"{k}.parquet") for k in COLUMNS})
    assert bundle.window.as_of == date
    report = _build(bundle, tmp_path / "reference")
    _strict_lint(report)
    _check_page(report, bundle)
    text = (report / TEXT).read_text(encoding="utf-8")
    assert "20 December 2026" in text and "3,382 MW" in text
