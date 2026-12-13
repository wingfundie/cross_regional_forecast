"""Verify the embedded replay and its offline interactions in Chromium."""

import argparse
import csv
import json
from math import isclose, fsum
from pathlib import Path

from playwright.sync_api import sync_playwright

from pd_washouts.forward import checks
from pd_washouts.forward.feed import sha


def verify(folder):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    for name, digest in manifest["outputs"].items():
        assert sha(folder / name) == digest, name
    contract = manifest["cap_contract"]
    assert contract["basis"] == "quarter_contribution"
    slots = contract["intervals"]
    assert slots == 288 * contract["days"]

    def expected(price, period):
        return (
            max(0, float(price) - 300) * 6 / slots
            if int(period) <= contract["last_period"]
            else 0.0
        )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        for width in (1440, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, offline=True
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "request",
                lambda request: (
                    errors.append(request.url)
                    if request.url.startswith("http")
                    else None
                ),
            )
            page.goto((folder / "index.html").resolve().as_uri())
            assert not errors, errors
            assert page.locator("#day .cell").count() == 144
            assert page.locator("figure svg").count() >= 6
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            assert page.evaluate(
                "Array.from(document.querySelectorAll('a[href^=\"#\"]')).every(a=>document.getElementById(a.hash.slice(1)))"
            )
            assert page.evaluate(
                """() => {
                const d=JSON.parse(document.getElementById('evidence').textContent);
                return d.rows.length===96 && d.rows.every(x=>x.scenarios.length===3 &&
                  x.scenarios.every(s=>s.native.length===6 && s.native[5][4]===s.B &&
                  s.units.reduce((a,u)=>a+u.B,0)===s.B &&
                  s.units.reduce((a,u)=>a+u.A,0)===s.A &&
                  s.curve.some(v=>v[0]===300 && v[3]===s.B)));
            }"""
            )
            if manifest["coverage"]["opposite"]:
                page.locator("#history summary").first.click()
                page.locator("#history [data-reversal]").first.click()
                assert page.locator("#measure").input_value() == "B"
                assert page.locator("#history figure").count() == 2
            page.select_option("#region", "0")
            page.select_option("#measure", "A")
            page.select_option("#period", "24")
            page.locator('#day .cell[data-j="24"][data-ref="2"]').click()
            assert "QLD at 16:00" in page.inner_text("#prices h2")
            assert page.locator("#reference").input_value() == "2"
            page.locator("#moves [data-unit]").first.click()
            assert page.locator("#ladder tbody tr").count() == 10
            if page.locator("#cohort").count():
                page.select_option("#cohort", "p5Scores")
                assert "P5" in page.inner_text("#skill table")
            for key, total in (
                ("period", 576),
                ("units", manifest["coverage"]["matched"]),
                ("native", 1728),
            ):
                with page.expect_download() as download:
                    page.locator(f'[data-save="{key}"]').click()
                with download.value.path().open(encoding="utf8", newline="") as src:
                    records = list(csv.DictReader(src))
                    assert len(records) == total, (key, len(records))
                    if key == "period":
                        for v in records:
                            for side in ("low", "high"):
                                assert isclose(
                                    float(v[side + "_cap_per_MWh"]),
                                    expected(v[side + "_price"], v["period"]),
                                    abs_tol=1e-10,
                                )
                        for ri, r in enumerate(("QLD1", "NSW1")):
                            rows = [
                                v
                                for v in records
                                if v["region"] == r
                                and v["measure"] == "A"
                                and v["reference"] == manifest["references"][0]
                            ]
                            assert len(rows) == 48
                            total = fsum(expected(v["base"], v["period"]) for v in rows)
                            assert isclose(
                                total,
                                fsum(float(v["base_cap_per_MWh"]) for v in rows),
                                abs_tol=1e-10,
                            )
                            card = (
                                page.locator(".metrics strong")
                                .nth(ri * 2 + 1)
                                .inner_text()
                            )
                            assert card == f"${total:,.4f}", (r, total, card)
                    if key == "native":
                        for v in records:
                            if v["price"]:
                                assert isclose(
                                    float(v["quarter_contribution_per_MWh"]),
                                    expected(v["price"], v["period"]) / 6,
                                    abs_tol=1e-10,
                                )
            assert not errors, errors
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            print("Verified offline controls, all stacks and downloads at", width, "px")
            page.close()
        browser.close()
    total = checks.storage()
    assert total < checks.CAPACITY
    print("Verified hashes and storage", total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
