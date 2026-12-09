"""Open the actual offline edition in Chromium; keep screenshots and logs with local QA, not Git."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
REPORT=ROOT/'reports/congestion_attribution_v1/report.html'
OUT=ROOT/'data/congestion_attribution_v1/qa/corridors'


def check(browser,width):
    ctx=browser.new_context(viewport={'width':width,'height':900},offline=True,accept_downloads=True)
    page=ctx.new_page();errors=[];network=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
    try:
        page.goto(REPORT.as_uri(),wait_until='load',timeout=90000)
        if not page.get_by_role('heading',level=1).count():raise ValueError('Report title not rendered')
        page.screenshot(path=str(OUT/f'front-{width}.png'),animations='disabled')
        rendered=page.evaluate('''() => ({viewport:innerWidth, document:document.documentElement.scrollWidth, missingImages:[...document.images].filter(i=>i.complete && !i.naturalWidth).map(i=>i.alt), anchors:[...document.querySelectorAll('a[href^="#"]')].map(a=>[a.hash,a.textContent.trim()])})''')
        if rendered['document']>width+1 or rendered['missingImages']:raise ValueError(f'Page width or missing image at {width}: {rendered["document"]}, {rendered["missingImages"]}')
        heads=[]
        detail=page.locator('details.supporting-evidence').first
        control=detail.locator('summary');table=detail.locator('table')
        if table.is_visible():raise ValueError('Supporting data obscure the initial narrative')
        control.click()
        if not table.is_visible() or not table.locator('tbody tr, tr td').count():raise ValueError('Supporting evidence did not open')
        control.click()
        if table.is_visible():raise ValueError('Supporting evidence did not close')
        if width<=760:page.locator('.mobile-contents summary').click()
        for asset in ('QNI','Directlink','Heywood','Murraylink'):
            target='#corridor-'+asset.lower()
            link=page.locator(f'nav.toc a[href="{target}"]:visible').first
            link.click(timeout=10000)
            page.wait_for_function('(s)=>location.hash===s',arg=target)
            el=page.locator('[id="'+target[1:]+'"]');el.scroll_into_view_if_needed();heads.append(el.inner_text()[:140]);page.screenshot(path=str(OUT/f'{asset}-{width}.png'),animations='disabled')
            trace=page.locator('figure').filter(has_text=asset).filter(has_text='analogue observations').first
            if trace.count():
                trace.scroll_into_view_if_needed();trace.screenshot(path=str(OUT/f'{asset}-timeline-{width}.png'),animations='disabled')
                if width==390:
                    zoom=trace.locator('.figure-zoom');zoom.check()
                    frame=trace.locator('.plot-frame')
                    if not frame.evaluate('(el)=>el.scrollWidth>=900 && el.clientWidth<400 && document.documentElement.scrollWidth<=innerWidth'):raise ValueError('Phone zoom spills or fails to enlarge')
                    # The enlarged figure is taller than a phone. Capture the reader's
                    # viewport at the zoom control, not a resized, full-element screenshot.
                    page.screenshot(path=str(OUT/f'{asset}-timeline-detail-{width}.png'),animations='disabled')
                    frame.press('ArrowRight')
                    page.wait_for_function('(id)=>document.getElementById(id).scrollLeft>0',arg=frame.get_attribute('id'),timeout=3000)
                    zoom.uncheck()
        text=page.locator('body').inner_text()
        for label in ('MW','A$/','unknown','coverage'):
            if label.lower() not in text.lower():raise ValueError(f'Missing visible unit or coverage explanation: {label}')
        # The HTML must offer the actual signed traces. Opening the linked, checked-in
        # CSV in this offline session validates that a link is not just a caption.
        paths=[]
        for name in ('corridor_case_trace.csv','corridor_coverage.csv','corridor_discovery_register.csv'):
            matches=page.locator(f'a[href$="{name}"]')
            downloads=page.locator(f'a[download][href$="{name}"]')
            anchor=downloads.first if downloads.count() else matches.first
            href=anchor.get_attribute('href');expected=(REPORT.parent/href).resolve()
            if not expected.is_file():raise ValueError('Missing evidence download: '+name)
            with page.expect_download(timeout=15000) as info:anchor.click()
            download=info.value
            if download.failure() or download.suggested_filename!=name or download.path().stat().st_size!=expected.stat().st_size:raise ValueError('Offline download mismatch: '+name)
            paths.append(name)
        if errors or network:raise ValueError(f'Browser errors: {errors}; external requests: {network}')
        return dict(width=width,document_width=rendered['document'],chapter_targets=heads,offline_downloads=paths,network_requests=len(network),page_errors=errors)
    finally:
        ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium',help='Optional Chrome/Chromium executable. Defaults to Playwright Chromium.');args=parser.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,headless=True)
        try:result=[check(browser,w) for w in (1440,390)]
        finally:browser.close()
    (OUT/'layout.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))


if __name__=='__main__':main()
