"""Verify the offline report, evidence checksums and empirical controls from the delivered files."""
from pathlib import Path
import base64
import hashlib
import json
import re
from zipfile import ZipFile

from bs4 import BeautifulSoup
import pandas as pd
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent


def verify_evidence():
    sums = json.loads((OUT / "manifest.json").read_text())
    with ZipFile(OUT / "evidence.zip") as z:
        assert z.testzip() is None and len(z.namelist()) == len(sums)+1
        for name, expected in sums.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == hashlib.sha256((OUT/name).read_bytes()).hexdigest() == expected, name
    inp = pd.read_csv(OUT / "inputs/snapshot_input_routes.csv")
    eq = pd.read_csv(OUT / "inputs/snapshot_equation_coverage.csv")
    ratings = pd.read_csv(OUT / "entered_ratings.csv")
    assert len(eq)==1125 and len(inp)==2206 and len(ratings)==397
    assert set(inp[inp.ems_ids.isin(["LDSH","NORM","EMER"]) & inp.spd_type.eq("E")].spd_id).issubset(set(ratings.spd_id))
    assert ratings.SPD_ID.count()==361 and sum(ratings.ISDYNAMIC==1)==137
    sa = pd.read_csv(OUT / "sa/transition_replays.csv")
    assert len(sa)==52 and (sa.published_rhs-sa.calculated_rhs).abs().max()<.000001
    scenario = pd.read_csv(OUT / "sa/scenario_diagnostics.csv")
    bypass = scenario[scenario.actual_bypass]
    assert (bypass.n.eq(14) & bypass.cap_path_branch_hits.eq(14) & bypass.pv_endpoint_branch_hits.eq(0)).all() and len(bypass)==5
    actual = pd.read_csv(OUT / "offset_control.csv")
    assert len(actual)==36 and actual.error.abs().max()<.000002
    pair = json.loads((OUT / "pair/summary.json").read_text())
    assert pair["usable"]==210239 and pair["five_minute_transitions"]==8086 and pair["diagnostics_binary_match"]==166532
    band = pd.read_csv(OUT / "band_scores.csv")
    assert band[band.state.eq("both")].n.eq(52992).all()
    local = pd.read_csv(OUT / "local_predictions.csv")
    west = pd.read_csv(OUT / "west_site_predictions.csv")
    assert len(local)==192*9*3 and len(west)==192*2*2*3


def verify_render():
    path = OUT / "index.html"
    html = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html,"html.parser")
    assert not re.search(r"[A-Z]+_SECTION",html)
    assert not soup.find_all(["script","iframe","link"])
    assert len(soup.find_all("h1")) == 1 and len(soup.find_all("img")) >= 1
    for a in soup.find_all("a",href=True):
        href = a["href"]
        if href.startswith("data:"):
            assert a.has_attr("download")
            raw = base64.b64decode(href.split(",",1)[1],validate=True)
            assert any(p.read_bytes()==raw for p in OUT.rglob(a["download"]))
        elif href.startswith("#"):
            assert soup.find(id=href[1:]) is not None
        else:
            assert href.startswith("https://")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (390,1366):
            page = browser.new_page(viewport={"width":width,"height":880},offline=True)
            failed = []
            page.on("pageerror",lambda e:failed.append(str(e)))
            page.goto(path.as_uri())
            assert page.locator("img").evaluate_all("imgs => imgs.every(i=>i.complete && i.naturalWidth > 0)")
            assert page.evaluate("document.documentElement.scrollWidth") <= width
            assert not failed
            page.screenshot(path=str(OUT / ("mobile.png" if width==390 else "desktop.png")))
            page.close()
        browser.close()


if __name__ == "__main__":
    verify_evidence()
    verify_render()
    print("Evidence hashes, native controls, embedded downloads and offline desktop/mobile views passed.")
