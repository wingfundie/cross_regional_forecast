"""Optional offline smoke test for the rendered brief using headless Playwright."""

from __future__ import annotations
from .storage import DEFAULT, ROOT, hash_file, save
from .jobs import stage


def run():
    from playwright.sync_api import sync_playwright

    web = ROOT / "reports/btm_battery_v3/index.html"
    dest = DEFAULT / "qa" / hash_file(web)
    dest.mkdir(parents=True, exist_ok=True)
    outputs = {}
    with stage(DEFAULT, "report_layout") as status, sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for label, w, h in (("desktop", 1440, 980), ("mobile", 390, 844)):
                context = browser.new_context(
                    viewport=dict(width=w, height=h),
                    device_scale_factor=1,
                    accept_downloads=True,
                    offline=True,
                    reduced_motion="reduce",
                )
                page = context.new_page()
                errors = []
                external = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "request",
                    lambda req: (
                        external.append(req.url[:150])
                        if req.url.startswith(("http:", "https:"))
                        else None
                    ),
                )
                page.on(
                    "console",
                    lambda msg: (
                        errors.append(msg.text[:200]) if msg.type == "error" else None
                    ),
                )
                page.goto(web.as_uri(), wait_until="load", timeout=90000)
                page.wait_for_function(
                    """document.querySelectorAll('.js-plotly-plot[data-adapted=true]').length===5
                    && document.querySelectorAll('.js-plotly-plot .main-svg').length>=5""",
                    timeout=45000,
                )
                result = page.evaluate(
                    """() => ({
                  heading:document.querySelector('h1').textContent,
                  fullWidth:document.documentElement.scrollWidth,
                  clippedCharts:[...document.querySelectorAll('.chart-scroll')].filter(n=>n.scrollWidth>n.clientWidth+1).length,
                  clippedAxes:[...document.querySelectorAll('.chart-scroll .xtick text,.chart-scroll .xtitle,.chart-scroll .ytitle')].filter(n=>{
                    const a=n.getBoundingClientRect(), f=n.closest('.chart-scroll').getBoundingClientRect();
                    return a.bottom>f.bottom+1 || a.right>f.right+1 || a.left<f.left-1;
                  }).length,
                  charts:[...document.querySelectorAll('.js-plotly-plot')].map(p=>[p.id,p.data.length,p.clientWidth,p.clientHeight]),
                  tables:document.querySelectorAll('.table-wrap table').length,
                  sections:document.querySelectorAll('main>section').length,
                  navigation:[...document.querySelectorAll('nav a')].every(a=>!!document.querySelector(a.hash)),
                  badTables:[...document.querySelectorAll('.table-wrap')].filter(n=>n.getBoundingClientRect().right>innerWidth+1 || n.tabIndex!==0).length,
                  clippedMetrics:[...document.querySelectorAll('article.metric')].filter(n=>n.scrollWidth>n.clientWidth+1).length
                })"""
                )
                if (
                    result["fullWidth"] > w + 1
                    or result["clippedCharts"]
                    or result["clippedAxes"]
                    or len(result["charts"]) != 5
                    or result["tables"] < 10
                    or result["sections"] != 7
                    or not result["navigation"]
                    or result["badTables"]
                    or result["clippedMetrics"]
                ):
                    raise RuntimeError(f"Layout failure {label} {result}")
                page.screenshot(path=dest / (label + "-top.png"))
                for suffix, selector in (
                    ("chart", "#demand figure"),
                    ("table", "#demand .table-wrap"),
                    ("paths", "#issue figure"),
                    ("leads", "#demand figure:nth-of-type(2)"),
                    ("households", "#households figure"),
                    ("rebound", "#events figure"),
                    ("method", "#method"),
                    ("sources", "#evidence"),
                ):
                    node = page.locator(selector).first
                    node.evaluate(
                        "e=>e.scrollIntoView({block:'start',behavior:'instant'})"
                    )
                    page.screenshot(path=dest / (label + "-" + suffix + ".png"))
                for selector in ("#btm-forecast", "#btm-leads"):
                    panel = page.locator(selector)
                    panel.scroll_into_view_if_needed()
                    before = panel.evaluate("e=>e.data.map(s=>s.visible)")
                    panel.locator(".updatemenu-header").first.click()
                    panel.locator(".updatemenu-dropdown-button").nth(1).click()
                    page.wait_for_function(
                        "([sel,x])=>document.querySelector(sel).data.some((s,i)=>s.visible!==x[i])",
                        arg=[selector, before],
                        timeout=15000,
                    )
                    result["menu_changed"] = True
                if label == "desktop":
                    for link, expected in (
                        ("Download all evidence", "evidence.zip"),
                        ("Download the forecast example", "evidence/latest_issue.csv"),
                    ):
                        with page.expect_download(timeout=20000) as dl:
                            page.get_by_role("link", name=link, exact=True).click()
                        target = dl.value.path()
                        if hash_file(target) != hash_file(web.parent / expected):
                            raise ValueError("Wrong embedded file")
                    result["downloads_verified"] = 2
                if errors or external:
                    raise RuntimeError(f"Offline issue {errors} {external}")
                result.update(
                    external_requests=len(external), browser_errors=len(errors)
                )
                outputs[label] = result
                context.close()
        finally:
            browser.close()
        save(dest / "layout.json", outputs)
        status.update(report_hash=hash_file(web), layouts=list(outputs))
    return dest


if __name__ == "__main__":
    print(run())
