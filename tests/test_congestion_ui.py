"""Browser behaviour of the conditional research workspace and offline report."""
import json
from pathlib import Path
import re

import pytest

from nemic.congestion.common import CLOCK, FEATURES, GRIDS, LINKS, METRICS, REGIONS
from nemic.congestion.presentation import render_explorer, render_reports


def test_cached_report_is_readable_without_a_web_runtime(tmp_path):
    render_reports(tmp_path, {"day": {"days": 11}, "quarter": {"source_panel": {"complete_days": 5}}, "replay": {}})
    html = (tmp_path / "report.html").read_text("utf-8")
    assert "The conditions behind congestion" in html
    assert not re.search(r'<(?:script|link|img)\b[^>]+(?:src|href)="https?://', html)
    assert "11" in html and "Quarterly market panel" in html
    assert "quarter" in (tmp_path / "report.md").read_text("utf-8")
    assert "/*INLINE_" not in (tmp_path / "index.html").read_text("utf-8")


def test_edit_day_and_carry_selected_shape_to_quarter_in_browser():
    playwright = pytest.importorskip("playwright.sync_api")
    day = "2025-11-25"
    driver_catalog = [{"key": k, "region": k.split(".")[0], "label": k, "unit": METRICS[k.split(".")[1]][1]} for k in FEATURES]
    catalog = {"dates": [day], "clock": CLOCK, "regions": REGIONS, "links": LINKS, "grids": [{"id": k, "label": v} for k, v in GRIDS.items()],
               "drivers": driver_catalog, "quarter": {"drivers": {}, "example_views": {}}, "replay": {"cases": []},
               "unit_controls": [{"id": "unit-mw", "label": "Example output", "unit": "MW", "region": "NSW", "days": 30, "metric":"output"}]}
    paths = {k: [20] * 48 for k in FEATURES}
    profile = {"date": day, "grid": "merchant", "outages": [], "paths": paths, "profiles": {k: {"high": [30] * 48} for k in FEATURES}}
    calculated = []

    def handle(route):
        path = route.request.url.split("test.local")[-1]
        if path == "/":
            route.fulfill(content_type="text/html", body=render_explorer())
            return
        if path == "/api/catalog":
            result = catalog
        elif path.endswith("/inputs"):
            result = profile
        elif path == "/api/day":
            body = route.request.post_data_json
            calculated.append(body)
            result = {"status":"supported", "matched_days":24, "eligible_days":30, "nearest":[], "episodes":3, "differences":[],
                      "paths":[{"date":"2024-11-25", "label":"Historical day","frequency":1, "member_dates":["2024-11-25"], "flows":{"VNI":[2]*48},
                                "prices":{"NSW":[90]*48,"VIC":[50]*48}, "spread":[40]*48}]}
        elif path == "/api/quarter":
            calculated.append(route.request.post_data_json)
            result = {"directions": [],"quarter":"2026Q2","block_days":7,"paths":500,"eligible_days":52}
        else:
            route.abort()
            return
        route.fulfill(content_type="application/json", body=json.dumps(result))

    with playwright.sync_playwright() as session:
        if not Path(session.chromium.executable_path).exists():
            pytest.skip("Chromium is unavailable")
        browser = session.chromium.launch()
        page = browser.new_page(viewport={"width":390,"height":844})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("http://test.local/**", handle)
        page.goto("http://test.local/")
        first = page.locator(".scenario").first
        first.locator(".profile-qni option[value=any]").wait_for(state="attached")
        assert first.locator(".profile-qni option").count() == 1
        assert first.locator(".profile-qni").input_value() == "any"
        qni = "I-NQ_950_TEST+I-QN_1350"
        catalog["qni_states"] = ["unknown", {"id": qni, "label": "Combined test controls"}]
        profile["qni_state"] = "unknown"
        page.reload()
        page.wait_for_function("document.querySelectorAll('.path-status').length === 2 && [...document.querySelectorAll('.path-status')].every(el=>el.textContent.startsWith('Loaded'))")
        assert first.locator(".profile-qni").input_value() == "unknown"
        assert first.locator(".profile-qni option:checked").inner_text() == "Unknown · coverage unavailable"
        card = page.locator(".scenario").last
        card.locator(".path-upload").set_input_files({"name":"operating-day.json", "mimeType":"application/json",
                                                    "buffer":json.dumps({"paths":paths,"qni_state":qni}).encode()})
        page.wait_for_function("document.querySelectorAll('.profile-qni')[1].value.includes('950_TEST')")
        card.get_by_text("Edit regional input paths").click()
        card.get_by_label("NSW.demand (MW)", exact=True).select_option("high")
        card.get_by_text("Condition on generators or electrical groups").click()
        card.get_by_role("button", name="Add a unit or group").click()
        card.locator(".unit-constant").fill("105")
        with page.expect_download() as saved:
            card.get_by_role("button", name="Download complete scenario").click()
        downloaded = json.loads(Path(saved.value.path()).read_text("utf-8"))
        assert downloaded["qni_state"] == qni and downloaded["grid"] == "merchant"
        page.get_by_role("button", name="Compare paths", exact=True).click()
        page.get_by_role("heading", name="Conditional outcomes").wait_for()
        assert all(len(req["paths"]) == 25 for req in calculated)
        assert calculated[0]["paths"]["NSW.demand"] == [20]*48
        assert calculated[1]["paths"]["NSW.demand"] == [30]*48
        assert [(r["link"], r["qni_state"]) for r in calculated] == [("VNI", "unknown"), ("VNI", qni)]
        assert calculated[1]["unit_controls"] == [{"id":"unit-mw", "values":[105]*48}]
        page.get_by_role("button",name="Weight this shape in a quarter").first.click()
        page.locator("#group-frequency").fill("10")
        page.get_by_role("button",name="Value quarter",exact=True).click()
        page.get_by_role("heading",name="2026Q2 · directional SRA value").wait_for()
        assert calculated[-1]["view"]["day_groups"][0]["target_frequency"] == .1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        browser.close()
