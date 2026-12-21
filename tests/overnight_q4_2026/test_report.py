"""Exercise Stage 5 only against the temporary Stage 3 study."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from bs4 import BeautifulSoup
import pandas as pd
import pytest

from overnight_q4_2026.pipeline import run_analysis
from overnight_q4_2026.report import build_report, date_count
from overnight_q4_2026.storage import StorageBudgetExceeded, directory_size
from tests.overnight_q4_2026.test_analytics import synthetic_study


@pytest.fixture(scope="module")
def study(tmp_path_factory):
    base = tmp_path_factory.mktemp("overnight_report")
    data, report = base / "data", base / "report"
    (data / "tables").mkdir(parents=True)
    synthetic_study(data)
    path = data / "tables" / "dispatch_price.parquet"
    f = pd.read_parquet(path)
    stamp = f.SETTLEMENTDATE
    mask = f.REGIONID.eq("VIC1") & stamp.between("2026-10-03 22:05", "2026-10-04 06:00")
    f.loc[mask, "RRP"] = 65
    f.loc[mask & stamp.eq("2026-10-03 22:05"), "RRP"] = 3000
    f.loc[f.REGIONID.eq("QLD1") & stamp.eq("2026-10-01 22:15"), "RRP"] = 72
    f.to_parquet(path, index=False)
    path = data / "tables" / "dudetail_summary.parquet"
    details = pd.read_parquet(path)
    details["FUEL_SOURCE"] = details.FUEL_SOURCE.astype(object)
    details.loc[details.DUID.eq("VIC1"), "FUEL_SOURCE"] = None
    details.to_parquet(path, index=False)
    path = data / "tables" / "dispatch_load.parquet"
    load = pd.read_parquet(path)
    load.loc[load.DUID.eq("VIC1"), "TOTALCLEARED"] = 30
    load.to_parquet(path, index=False)
    run_analysis(data)
    (data / "provenance_manifest.json").write_text(
        json.dumps({"fixture": {"sha256": "f" * 64}})
    )
    result = build_report(data, report)
    return data, report, result


def test_manifest_and_budget(study):
    data, root, manifest = study
    assert json.loads((root / "report_manifest.json").read_text()) == manifest
    paths = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert paths == set(manifest["files"]) | {"report_manifest.json"}
    assert {
        "REPORT.md",
        "index.html",
        "evidence/night_ledger.csv",
        "evidence/cross_region_regimes.csv",
        "evidence/regime_separation.csv",
        "evidence/price_setter_validation.json",
    } <= paths
    for kind in ["timeline", "offer_curve"]:
        paths = list((root / "evidence" / "deep_dives").glob("*/" + kind + ".csv"))
        assert len(paths) == 6
        for path in paths:
            assert (
                path.read_bytes()
                == (
                    data / "analytics" / path.relative_to(root / "evidence")
                ).read_bytes()
            )
    for name, entry in manifest["files"].items():
        content = (root / name).read_bytes()
        assert entry == dict(sha256=sha256(content).hexdigest(), bytes=len(content))
    assert manifest["total_bytes"] == directory_size(data) + directory_size(root)
    assert manifest["total_mb"] == manifest["total_bytes"] / 1e6 < 3000
    assert manifest["external_assets"] == []
    assert manifest["timestamp_utc"].endswith("+00:00")
    with pytest.raises(StorageBudgetExceeded):
        build_report(data, root.parent / "small", limit=directory_size(data) + 100)
    assert not (root.parent / "small").exists()


def test_date_wording():
    assert date_count(1) == "1 date"
    assert date_count(19) == "19 dates"
    assert date_count(0) == "0 dates"


def test_editorial_lint(study):
    _, root, _ = study
    md = root / "REPORT.md"
    text = md.read_text(encoding="utf-8")
    assert "1 October to 19 December 2026" in text
    assert "3 have partial" in text and "72" in text
    assert "On 1 of 24 regional nights" in text
    assert "On 3 dates all three regions cleared Low" in text
    assert (
        "Units with unresolved fuel accounted for 20% of overnight generation" in text
    )
    assert "Demand vs regional median (MW)" in text
    assert "Coal below regional median" in text
    assert "Top regional wind quartile" in text
    assert "largest five-minute move was +12.00 $/MWh at 22:15" in text
    for kind, count in (("MECHANISM", 2), ("CONTEXT", 1), ("TAKEAWAY", 1)):
        marker = f"\n> [!{kind}]\n> "
        assert text.count(marker) == count
        text = text.replace(marker, "\n> ")
    assert all(
        s not in text
        for s in (
            "!",
            "—",
            "Q4",
            ".csv",
            ".json",
            ".parquet",
            "RRP",
            "DISPATCHLOAD",
            "@TOTAL@",
        )
    )
    script = (
        Path(__file__).resolve().parents[2]
        / ".agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py"
    )
    result = subprocess.run(
        [sys.executable, str(script), str(md), "--strict-emdash", "--json"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    lint = json.loads(result.stdout)
    assert lint["status"] == "passed" and not lint["warnings"]
    assert not lint["errors"] and lint["total_emdash"] == 0


def test_offline_html(study):
    _, root, manifest = study
    html = (root / "index.html").read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    assert [
        box.span.text
        for box in soup.select("aside.callout")
        if box.p.get_text(strip=True)
    ] == ["Mechanism", "Mechanism", "Context", "Takeaway"]
    assert not soup.select("script[src],link[href],img[src]")
    ids = [x["id"] for x in soup.select("[id]")]
    assert len(ids) == len(set(ids))
    anchors = [a["href"] for a in soup.select("a[href]")]
    assert all(a[1:] in ids for a in anchors if a.startswith("#"))
    assert len(soup.select("nav a")) == 11
    downloads = {a for a in anchors if a.startswith("evidence/")}
    assert downloads == {p for p in manifest["files"] if p.startswith("evidence/")}
    assert all((root / a).is_file() for a in downloads)
    assert "Plotly.newPlot" in html and "plotly.js v" in html.lower()
    charts = [
        json.loads(s.string)
        for s in soup.select('figure script[type="application/json"]')
    ]
    assert len(charts) == 24
    assert all(
        c["layout"]["paper_bgcolor"] == c["layout"]["plot_bgcolor"] == "#ffffff"
        for c in charts
    )
    assert len(charts[-4]["data"]) == 5 and len(charts[-4]["data"][0]["x"]) == 108
    assert len(soup.select("#ledger tbody tr")) == 24
    assert len(soup.select('#ledger tr[data-tags="Neutral Spike-masked"]')) == 1


def test_offline_layout_and_filters(study):
    playwright = pytest.importorskip("playwright.sync_api")
    _, root, _ = study
    with playwright.sync_playwright() as engine:
        if not Path(engine.chromium.executable_path).exists():
            pytest.skip("Chromium is unavailable")
        browser = engine.chromium.launch()
        for width in (1366, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, offline=True
            )
            errors, remote = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "request",
                lambda request: (
                    remote.append(request.url)
                    if request.url.startswith("http")
                    else None
                ),
            )
            page.goto((root / "index.html").as_uri())
            assert not errors and not remote
            assert page.locator(".chart.js-plotly-plot").count() == 24
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.evaluate(
                """[...document.querySelectorAll('figure')].every(f =>
                f.querySelector('.keys').getBoundingClientRect().bottom <=
                f.querySelector('.chart').getBoundingClientRect().top &&
                f.querySelector('.main-svg').getBoundingClientRect().width <= f.clientWidth+1)"""
            )
            page.select_option("#region", "VIC1")
            page.select_option("#regime", "Spike-masked")
            assert page.locator("#ledger tbody tr:visible").count() == 1
            page.select_option("#region", "QLD1")
            assert page.locator("#ledger tbody tr:visible").count() == 0
            page.select_option("#regime", "Low")
            assert page.locator("#ledger tbody tr:visible").count() == 3
            page.select_option("#regime", "Sub85")
            assert page.locator("#ledger tbody tr:visible").count() == 3
            page.select_option("#regime", "Near-low")
            assert page.locator("#ledger tbody tr:visible").count() == 0
            page.close()
        browser.close()


def test_december_triads_and_soft_evidence(tmp_path):
    data, root = tmp_path / "data", tmp_path / "report"
    (data / "tables").mkdir(parents=True)
    synthetic_study(data, complete_cases=True)
    result = run_analysis(data)
    assert result["partial_tail"] == 0
    assert result["sub_85_summary"]["near_low"] == 2
    assert len(result["sub_85_spotlights"]) == 6
    manifest = build_report(data, root)
    page = BeautifulSoup(
        (root / "index.html").read_text(encoding="utf-8"), "html.parser"
    )
    assert (
        page.select_one("#sub-85 h2").text
        == "Sub-$85/MWh soft overnights and December case studies"
    )
    assert len(page.select("#sub-85 figure")) == 14
    assert len(page.select('#ledger [data-tags~="Near-low"]')) == 2
    assert len(page.select('#ledger [data-tags~="Sub85"]')) == 12
    assert page.select_one('#regime option[value="Sub85"]').text == "Sub-$85 (< $85)"
    assert (
        page.select_one('#regime option[value="Near-low"]').text == "Near-low ($80–$85)"
    )
    soft = pd.read_csv(root / "evidence/sub_85_nights.csv")
    assert len(soft) == 12 and soft.sub_85_flag.all()
    near = soft[soft.near_low_flag]
    assert (
        near.regime.eq("Neutral").all() and near.primary_driver.ne("Unclassified").all()
    )
    for day in ("20261208", "20261219"):
        for region in ("NSW1", "QLD1", "VIC1"):
            folder = f"evidence/sub_85_spotlights/{region}_{day}"
            timeline = pd.read_csv(
                root / folder / "timeline.csv", parse_dates=["SETTLEMENTDATE"]
            )
            assert pd.DatetimeIndex(timeline.SETTLEMENTDATE).equals(
                pd.date_range(
                    pd.Timestamp(day) + pd.Timedelta(hours=21, minutes=5),
                    periods=108,
                    freq="5min",
                )
            )
            assert timeline.unit_bid.all()
            curve = pd.read_csv(root / folder / "offer_curve.csv")
            assert (
                not curve.empty
                and curve[["actual_rrn", "reference_rrn"]].notna().all().all()
            )
            for name in ("timeline", "offer_curve"):
                path = f"{folder}/{name}.csv"
                assert (
                    sha256((root / path).read_bytes()).hexdigest()
                    == manifest["files"][path]["sha256"]
                )
                assert page.select_one(f'a[href="{path}"]')
