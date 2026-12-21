"""Verify the exact publication, including workbook cells and offline interactions."""
from __future__ import annotations
import argparse
import base64
import csv
from datetime import date
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
import zipfile

from bs4 import BeautifulSoup
import pandas as pd

from .catalog import PROVENANCE, codefiles, members
from .common import (ROOT, REPORT, DATA, EVIDENCE, HERE, STATE, LIMIT, START, END, SPLIT,
                     code_hash, dates, dump, read, sha, utc)
from .outputs import csv as frame
from .runner import own
from .storage import WORKBOOK, measure
from .workbook import workbook_data

MANIFEST=REPORT/"manifest.json"
RESULT=REPORT/"validation.json"
QA=DATA/"qa"
NOTE=REPORT/"report.md"
PAGE=REPORT/"index.html"


def require(test, reason, *details):
    if not test:
        raise ValueError(reason, *details)


def certify_zip():
    expected=members()
    with zipfile.ZipFile(REPORT/"evidence.zip") as z:
        sums=json.loads(z.read("SHA256SUMS.json"))
        require(len(set(z.namelist()))==len(z.namelist()),"duplicate archive paths")
        require(set(z.namelist())==set(sums)|{"SHA256SUMS.json"},"unchecked entry")
        require(set(sums)==set(expected),"archive membership",set(sums)^set(expected))
        for key,p in expected.items():
            require(sha(z.read(key))==sums[key]==sha(p),"archive content",key)
    records=frame("catalog")
    require(set(records.table)=={p.name for p in EVIDENCE.iterdir() if p.name!="catalog.csv"},"catalogue")
    for t in records.itertuples():
        require(t.sha256==sums["evidence/"+t.table],"catalogue hash",t.table)
    return dict(files=len(sums),tables=len(records),catalogued_rows=int(records.rows.sum()))


def col(j):
    return (col((j-1)//26) if j>26 else "")+chr(65+(j-1)%26)


def spreadsheet():
    # Independently read the persisted XML. The expected source is regenerated
    # directly from evidence on each check, without the builder's scratch JSON.
    payload=workbook_data()
    totals=0
    def check_value(cells,addr,v,sheet):
        nonlocal totals
        totals+=1
        cell=cells.get(addr)
        stored=cell.findtext("{*}v") if cell is not None else None
        if stored is not None and cell.get("t")=="s":
            stored=strings[int(stored)]
        if v is None:
            ok=stored in (None,"")
        elif isinstance(v,(float,int)):
            ok=stored is not None and math.isclose(float(stored),v,abs_tol=1e-9,rel_tol=1e-10)
        else:
            ok=stored==str(v)
        require(ok,"spreadsheet value",sheet,addr,v,stored)
    with zipfile.ZipFile(WORKBOOK) as z:
        require(z.testzip() is None,"spreadsheet CRC")
        def root(k):
            return ET.fromstring(z.read("xl/"+k+".xml"))
        strings=["".join(node.itertext()) for node in root("sharedStrings")]
        sheets=[a.get("name") for a in root("workbook").findall(".//{*}sheet")]
        require(sheets==["Summary"]+[d["name"] for d in payload["tabs"]],"sheet order",sheets)
        def cells(k):
            a=root(f"worksheets/sheet{k}")
            require(not a.findall(".//{*}c[@t='e']"),"spreadsheet error cell",k)
            return {el.get("r"):el for el in a.findall(".//{*}c")}
        top=cells(1)
        register=pd.read_csv(REPORT/"duid_groups.csv")
        for j,code in enumerate(["S1","S2","S3","S4","S5","S0",None],7):
            subset=register[register.strategy.eq(code)] if code else register
            if code:
                check_value(top,"B"+str(j),code,"Summary")
            for letter,v in zip("DEFGH",[len(subset),int(subset.mw.sum()),float(subset.mw.sum()/register.mw.sum()),
                                           int(subset.confidence.eq("stable").sum()),float(subset.mwh.sum())]):
                addr=letter+str(j)
                require(top[addr].find("{*}f") is not None,"missing summary formula",addr)
                check_value(top,addr,v,"Summary")
        nlinks=0
        for k,tab in enumerate(payload["tabs"],1):
            name=tab["name"]
            values=cells(k+1)
            rowcount=len(tab["rows"])
            table=root(f"tables/table{k}")
            extent=f"A1:{col(len(tab['columns']))}{rowcount+1}"
            require(table.get("ref")==extent and table.find("{*}autoFilter") is not None,"filter range",name)
            for j,field in enumerate(tab["columns"],1):
                check_value(values,col(j)+"1",field["title"],name)
                for i,row in enumerate(tab["rows"],2):
                    v=row[j-1]
                    if field["kind"]=="date" and v is not None:
                        v=(date.fromisoformat(v[:10])-date(1899,12,30)).days
                    check_value(values,col(j)+str(i),v,name)
            for c in values.values():
                formula=c.findtext("{*}f")
                if formula:
                    require(name=="DUIDs" and formula.startswith("HYPERLINK("),"unexpected data formula")
                    require(any(url in formula for _,url in payload["citations"]),"workbook source")
                    nlinks+=1
        require(nlinks==len(payload["citations"]),"missing workbook links")
    return dict(sheets=sheets,filters=len(sheets)-1,summary_formulas=35,source_links=nlinks,
                checked_cells=totals,sha256=sha(WORKBOOK))


def decoded(url):
    head,payload=url.split(",",1)
    require(head.startswith("data:") and head.endswith(";base64"),"data URI",head[:80])
    return base64.b64decode(payload,validate=True)


def reading_copies():
    tree=BeautifulSoup(PAGE.read_text("utf-8"),"html.parser")
    ids=[tag["id"] for tag in tree.select("[id]")]
    require(len(ids)==len(set(ids)),"duplicate HTML IDs")
    for x in tree.select("script[src],link[href],iframe,object,embed,audio,video,source,[srcset]"):
        if x.name=="link" and x.get("href")=="data:," and "icon" in x.get("rel",[]):
            continue
        raise ValueError("external component",x.name)
    for css in tree.select("style"):
        require(not re.search(r"""@import|url\(\s*['"]?(?:https?:|//)""",css.get_text(),re.I),"external style")
    supplied={p.name:p for p in [*EVIDENCE.glob("*.csv"),WORKBOOK,REPORT/"duid_groups.csv",REPORT/"evidence.zip"]}
    downloads=set()
    internal=0
    sources=set()
    for a in tree.select("a[href]"):
        ref=a["href"]
        if a.has_attr("download"):
            key=a["download"]
            require(key in supplied and key not in downloads,"embedded filename",key)
            require(sha(decoded(ref))==sha(supplied[key]),"embedded file hash",key)
            downloads.add(key)
        elif ref.startswith("#"):
            require(unquote(ref[1:]) in ids,"missing anchor",ref)
            internal+=1
        else:
            require(ref.startswith("https://"),"unknown link",ref[:100])
            sources.add(ref)
    require({WORKBOOK.name,"duid_groups.csv","evidence.zip"}<=downloads,"core downloads")
    pngs={sha(f) for f in (REPORT/"charts").glob("*.png")}
    images=tree.find_all("img")
    require(len(images)==len(pngs) and all(i.get("alt") for i in images),"chart metadata")
    require(pngs=={sha(decoded(i["src"])) for i in images},"chart content")
    dataset=json.loads(tree.select_one("#study-data").string)
    reg=pd.read_csv(REPORT/"duid_groups.csv")
    require(len(dataset["records"])==len(reg) and set(reg.duid)=={v["duid"] for v in dataset["records"]},"unit display")
    require(dict(zip(reg.duid,reg.strategy))=={v["duid"]:v["strategy"] for v in dataset["records"]},"unit labels")
    for key,series in dataset["shapes"].items():
        for uid,y in series.items():
            require(len(y)==5 and all(len(v)==48 for v in y),"daily traces",key,uid)
    md=NOTE.read_text("utf-8")
    links=re.findall(r"\]\(([^)\n]+)\)",md)
    check_sources=set()
    for ref in links:
        u=urlsplit(ref)
        if u.scheme=="https":
            check_sources.add(ref)
        else:
            file=(REPORT/unquote(u.path)).resolve()
            require(file.is_file() and file.is_relative_to(ROOT),"missing paper link",ref)
            if u.fragment:
                require(file==PAGE and u.fragment in ids,"invalid cross-link",ref)
    require(check_sources==sources,"source register",check_sources^sources)
    require(all(uid in md for uid in reg.duid),"incomplete Markdown register")
    require(not re.search(r"\b(?:NaN|nan|Infinity|undefined)\b",md),"invalid values in report")
    return dict(sections=len(tree.find_all("section")),figures=len(images),embedded_downloads=len(downloads),
        anchors=internal,sources=len(sources),markdown_links=len(links),profiles=sum(map(len,dataset["shapes"].values())))


def offline(width,height,browser):
    QA.mkdir(parents=True,exist_ok=True)
    errors=[]
    outside=[]
    ctx=browser.new_context(viewport={"width":width,"height":height},offline=True,accept_downloads=True)
    page=ctx.new_page()
    page.set_default_timeout(30000)
    page.on("pageerror",lambda e:errors.append(str(e)[:300]))
    page.on("request",lambda r:outside.append(r.url[:160]) if r.url.startswith(("http:","https:")) else None)
    page.goto(PAGE.as_uri(),wait_until="load",timeout=120000)
    page.add_style_tag(content="html, * {scroll-behavior:auto !important}")
    require(not errors,"load errors",errors)
    page.wait_for_function("window.reportReady===true")
    loaded=page.evaluate("""async () => {
       await Promise.all(Array.from(document.images, img=>{img.loading="eager";return img.decode()}));
       await document.fonts.ready;
       return Array.from(document.images,i=>i.naturalWidth);
    }""")
    require(all(n>=1000 for n in loaded) and len(loaded)==len(list((REPORT/"charts").glob("*.png"))),"decoded figures",loaded)
    def visible_width():
        return page.evaluate("document.documentElement.scrollWidth")
    def shot(name,sel=None):
        if sel:
            page.locator(sel).first.evaluate("node=>{node.scrollIntoView({block:'start',behavior:'instant'});window.scrollBy(0,-16)}")
        page.screenshot(path=QA/(name+".png"),animations="disabled")
    def count():
        return page.locator("#explorer-body tr").count()
    def text(sel):
        return page.locator(sel).inner_text()
    def profile():
        return page.evaluate("""() => {
          const p=document.getElementById('unit-plot');
          return !(p.hidden) && p.data?.length===5 && p.data.every(t=>t.y.length===48)
                  && !!p.querySelector('svg.main-svg');
        }""")
    require(visible_width()<=width,"horizontal spill",width,visible_width())
    require(count()==75 and "MRNBESS1" in text("#unit-title") and profile(),"initial view",width)
    desktop=width>1100
    phone=width<500
    if desktop or phone:
        shot("hero" if desktop else "mobile")
        shot("register" if desktop else "mobile_register","#units")
    page.locator("#filter-group").select_option("S2")
    require(count()==11 and "2,244 MW" in text("#view-count"),"group filter",text("#view-count"))
    page.locator("#filter-region").select_option("NSW1")
    require(count()==4,"regional filter",count())
    mw=page.locator("#explorer-head th").nth(4).locator("button")
    mw.click()
    mw.click()
    read_mw=[float(x) for x in page.locator("#explorer-body td:nth-child(5)").all_text_contents()]
    require(read_mw==sorted(read_mw,reverse=True),"sort",read_mw)
    page.locator("#filter-key").fill("wtahb1")
    require(count()==1 and text("#unit-title").startswith("WTAHB1"),"search",text("#unit-title"))
    require("Measured export" in text("#unit-measured"),"measured output")
    page.locator("#explorer-body .identifier").click()
    for key,expected in [("discovery","30 September"),("retest","1 October"),("latest","22 September")]:
        page.locator("#trace-window").select_option(key)
        require(expected in text("#chart-window") and profile(),"trace window",key,text("#chart-window"))
    if desktop or phone:
        shot("unit" if desktop else "mobile_unit","#unit-detail")
        shot("profile" if desktop else "mobile_profile","#unit-detail label")
    with page.expect_download() as event:
        page.locator("#filter-export").click()
    d=event.value
    with d.path().open(encoding="utf-8-sig",newline="") as f:
        selection=list(csv.DictReader(f))
    require(len(selection)==1 and selection[0]["duid"]=="WTAHB1" and selection[0]["strategy"]=="S2"
            and len(selection[0])==len(frame("register_fields")),"selection download")
    page.locator("#filter-key").fill("unknown-unit-id")
    require(count()==0 and page.locator("#empty-list").is_visible() and
            page.locator("#filter-export").is_disabled() and not page.locator("#unit-detail").is_visible(),"empty view")
    page.locator("#filter-clear").click()
    page.locator("#filter-group").select_option("S0")
    require(count()==16 and "evidence gate" in text("#unit-advice"),"low support")
    page.locator("#filter-clear").click()
    page.locator("#filter-confidence").select_option("stable")
    require(count()==48,"stability filter")
    family=page.locator("#explorer-body tr:first-child td:nth-child(4)").inner_text()
    page.locator("#filter-family").select_option(family)
    require(count()>0 and set(page.locator("#explorer-body tr td:nth-child(4)").all_text_contents())=={family},"family filter")
    page.locator("[data-jump='ORABESS1']").click()
    require(count()==1 and text("#unit-title").startswith("ORABESS1"),"case jump")
    page.locator("#filter-clear").click()
    require(count()==75,"reset")
    if desktop:
        for path in [REPORT/"duid_groups.csv",REPORT/"evidence.zip",WORKBOOK]:
            with page.expect_download(timeout=60000) as event:
                page.locator("#file-"+path.stem).click()
            d=event.value
            require(d.suggested_filename==path.name and sha(d.path())==sha(path),"browser download",path.name)
        shot("offers","#patterns figure")
        shot("revisions","#rebids figure" if page.locator("#rebids figure").count() else "#rebids")
        shot("policy","#policy figure")
        shot("methods","#method")
        shot("measurements","#measured")
        shot("power","#cases figure:last-of-type")
        shot("earlier","#advance figure")
    if phone:
        shot("mobile_offers","#patterns figure")
        mag=page.locator("#patterns figure .magnify").first
        wrap=page.locator("#patterns figure .chart-scroll").first
        require(wrap.evaluate("e=>e.scrollWidth<=e.clientWidth+1"),"fitted chart")
        mag.click()
        require(wrap.evaluate("e=>e.scrollWidth>e.clientWidth*2"),"magnified figure")
        wrap.evaluate("e=>e.scrollLeft=250")
        shot("mobile_zoom","#patterns figure")
        mag.click()
        require(wrap.evaluate("e=>e.scrollWidth<=e.clientWidth+1 && !e.scrollLeft"),"reset zoom")
        require(page.locator("#unit-detail .chart-scroll").evaluate("e=>e.scrollWidth<=e.clientWidth+1"),"phone trace")
        shot("mobile_policy","#policy")
        shot("mobile_methods","#method")
        shot("mobile_measured","#measured")
        shot("mobile_earlier","#advance figure")
    page.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    widths=page.evaluate("""() => ({
      spill:document.documentElement.scrollWidth,
      localScrolls:Array.from(document.querySelectorAll('.table-wrap,.chart-scroll')).filter(e=>e.scrollWidth>e.clientWidth+1).length,
      inaccessible:Array.from(document.querySelectorAll('.table-wrap,.chart-scroll')).filter(e=>
        e.scrollWidth>e.clientWidth+1 && !['auto','scroll'].includes(getComputedStyle(e).overflowX)).length,
      bad:Array.from(document.querySelectorAll('main p,main h1,main h2,main h3,main .metric,main .finding,main summary,button.action'))
        .filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+3).map(e=>e.innerText.slice(0,45)),
      height:document.documentElement.scrollHeight
    })""")
    ctx.close()
    require(widths["spill"]<=width and widths["inaccessible"]==0 and not widths["bad"],"expanded layout",width,widths)
    require(not outside and not errors,"offline page",outside,errors)
    return dict(viewport=[width,height],width=widths["spill"],height=widths["height"],charts=len(loaded),
                local_scrolls=widths["localScrolls"],errors=errors,external_requests=outside,
                csv_fields=len(selection[0]),s2_units=11,profiles=3,full_downloads=3 if desktop else 0)


def browser_check():
    from playwright.sync_api import sync_playwright
    configs=[(1440,960),(390,844),(820,1040)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            screens=[]
            for width,height in configs:
                result=offline(width,height,browser)
                print("Offline",result,flush=True)
                screens.append(result)
            return dict(chromium=browser.version,screens=screens)
        finally:
            browser.close()



def check_advances(register):
    history=read(PROVENANCE/"response_test.json")
    require(history["code"]==code_hash("respond","inventory","energy","replay","uncertainty"),
            "earlier sale method")
    for k,digest in history["output"].items():
        require(sha(EVIDENCE/(k+".csv"))==digest,"sale evidence",k)
    p=frame("response_panel")
    changes=frame("response_changes")
    m=frame("response_limits")
    ids=["duid","day"]
    require(p.groupby("duid").day.nunique().eq(81).all() and len(p)==81*55
            and not p.duplicated(ids).any(),"sale cohort")
    require(not changes.duplicated(["duid","end"]).any() and
            (changes.processing<=changes.cut).all() and
            (pd.to_datetime(changes.end)-pd.to_datetime(changes.cut)).eq(pd.Timedelta(minutes=35)).all(),
            "sale timing")
    require((changes.edited_mwh-changes.planned_mwh-changes.delta_mwh).abs().max()<.00001
            and (changes.delta_mwh*changes.gen_lf*changes.RRP/changes.mw-changes.gain).abs().max()<.0001
            and changes.loc[changes.delta_mwh.gt(0),"p5"].gt(300).all(),"sale value identity")
    pd.testing.assert_frame_equal(changes,m[changes.columns])
    legs=changes.groupby(ids).agg(cash=("gain","sum"),net=("delta_mwh","sum"))
    x=p.set_index(ids).join(legs,validate="1:1")
    require(x.changed.eq(x.cash.notna()).all() and legs.net.abs().max()<.00001 and
            (x.cash.fillna(0)-x.gain).abs().max()<.0001 and x.depth.max()<=.20001,
            "per-unit conservation")
    u=p.groupby("duid").gain.mean()
    on_register=register.set_index("duid").test_advance_gain.dropna()
    require(set(u.index)==set(on_register.index) and (on_register-u).abs().max()<.00001,
            "sale register")
    r=frame("response_stress")
    for v in r[r["sample"].eq("all")].itertuples():
        allowed=(m.groupby(ids)[v.screen].all() if v.screen!="all"
                 else m.groupby(ids).size().gt(0))
        delta=x.gain.where(allowed.reindex(x.index,fill_value=False),0)
        require(v.retained==int(allowed.sum()) and math.isclose(v.gain,delta.mean(),abs_tol=.00001)
                and math.isclose(v.weighted,(delta*x.mw).sum()/x.mw.sum(),abs_tol=.00001),"sale stress",v.screen)
    trials=frame("response_tests")
    require(trials.loc[trials["sample"].eq("all"),"observations"].sum()==history["observations"],
            "number of timing trials")
    return dict(advance_trials=history["observations"],edited_unit_days=len(legs),changed_deliveries=len(m))


def check_s2_supply(register,ref):
    """Rebuild each reported interval and omission from the signed, date-paired CSV."""
    import numpy as np

    panel=frame("s2_changes")
    cases=frame("s2_sensitivity")
    members=register[register.strategy.eq("S2")].sort_values(["mw","duid"],ascending=[False,True])
    names=members.duid.tolist()
    order=pd.date_range(end=END,periods=21).strftime("%Y-%m-%d")
    expected=pd.MultiIndex.from_product([order,range(145,205)],names=["day","period"])
    require(panel.set_index(["day","period"]).index.equals(expected),"paired S2 dates and slots")
    matrix=panel[names].to_numpy(float).reshape(21,60,len(names))
    totals=matrix.sum(axis=2)
    np.testing.assert_allclose(totals.ravel(),panel.group_net_mw,atol=.0001,rtol=1.e-6)
    group=ref[ref.level.eq("group total") & ref.strategy.eq("S2")].sort_values("period")
    require(panel.interval_end.tolist()==group.interval_end.tolist()*21,"S2 interval ends")
    singles=ref[ref.level.eq("unit") & ref.strategy.eq("S2")]
    expected_mean=singles.pivot(index="period",columns="duid",values="net_mean")
    np.testing.assert_allclose(matrix.mean(axis=0),expected_mean[names],atol=.0001,rtol=1.e-6)
    masks=["none",*names," ".join(names[:2])]
    require(set(cases.omitted)==set(masks),"S2 omissions")
    for label in masks:
        a=cases[cases.omitted.eq(label)].sort_values("period")
        require(a.period.tolist()==list(range(145,205)) and a.days.eq(21).all()
                and a.interval_end.tolist()==group.interval_end.tolist(),"S2 sensitivity slots",label)
        removed=[] if label=="none" else label.split()
        kept=members[~members.duid.isin(removed)]
        require(a.units.eq(len(kept)).all() and a.mw.eq(kept.mw.sum()).all(),"S2 rating",label)
        remaining=totals-matrix[:,:,[names.index(d) for d in removed]].sum(axis=2)
        tests=dict(net_mean=remaining.mean(axis=0),net_sd=remaining.std(axis=0,ddof=1),
                   net_low=remaining.min(axis=0),net_high=remaining.max(axis=0))
        for p in [10,50,90]:tests["net_p"+str(p)]=np.percentile(remaining,p,axis=0)
        for k,values in tests.items():
            np.testing.assert_allclose(a[k],values,atol=.0001,rtol=1.e-6)
            if not removed and k in group:
                np.testing.assert_allclose(group[k],values,atol=.0005,rtol=1.e-6)
    return dict(unit_slots=matrix.size,slot_totals=len(panel),sensitivity_rows=len(cases))

def data_checks():
    s=read(EVIDENCE/"reconciliation.json")
    expected=[str(d) for d in dates()]
    daily=frame("daily_reconciliation")
    require(daily.day.tolist()==expected and s["dates"]==len(expected) and s["raw_dates_vetted"],"daily ledger")
    require(daily.pairs.sum()==s["messages"] and daily.intraday.sum()==s["intra"],"message reconciliation")
    require(s["prices"]==len(expected)*288*5 and s["unit_bars"]==s["unit_days"]*288,"five-minute totals")
    for key in ["mismatched_bands","power_diff","duplicates","price_differences"]:
        require(s[key]==0,"independent check",key)
    inputs=frame("sources")
    runs=frame("extension_runs")
    archives=frame("extension_archives")
    h=r"[0-9a-f]{64}"
    require(len(inputs)==s["raw_sources"] and inputs.sha256.str.fullmatch(h).all(),"raw digests")
    require(runs.sha256.notna().all() and runs.sha256.str.fullmatch(h).all() and
            runs.run.is_unique and runs.source.notna().all(),"forecast digests")
    require(archives.projection.str.fullmatch(h).all() and archives.selected_runs.sum()==len(runs),"forecast days")
    require(archives.url.isna().equals(archives.sha256.isna()) and
            archives.sha256.dropna().str.fullmatch(h).all(),"forecast containers")
    register=pd.read_csv(REPORT/"duid_groups.csv")
    dictionary=frame("register_fields")
    require(register.duid.is_unique and len(register)==s["registration_rows"],"register cohort")
    require(set(register.columns)==set(dictionary.field) and dictionary.field.is_unique and
            dictionary.definition.notna().all(),"incomplete field dictionary")
    supported=register[register.strategy.ne("S0")]
    groups=frame("group_guide")
    for field,cut in [("strategy",str(END)),("sep_strategy",str(SPLIT.replace(day=1)-pd.Timedelta(days=1)))]:
        for r in groups[groups.as_at.eq(cut)].itertuples():
            sub=register[register[field].eq(r.strategy)]
            require(len(sub)==r.units and set(sub.duid)==set(r.duids.split()),"group membership",cut,r.strategy)
            if field=="strategy":
                require(sub.mw.sum()==r.mw and math.isclose(sub.mwh.sum(),r.mwh,rel_tol=1e-6),"rating",r.strategy)
    frozen=read(PROVENANCE/"frozen.json")
    forward=read(PROVENANCE/"forward.json")
    require(forward["source"]==frozen["output"],"forward labels")
    for key,digest in forward["outputs"].items():
        require(sha(EVIDENCE/(key+".csv"))==digest,"forward output",key)
    require(frozen["protocol"]==sha(HERE/"protocol.json") and frozen["last_day"]<str(SPLIT) and
            frozen["code"]==code_hash("profiles","features","strategy","freeze"),"discovery cut")
    if (DATA/"discovery_fixed.parquet").is_file():
        require(frozen["output"]==sha(DATA/"discovery_fixed.parquet"),"discovery result")
    audit=frame("release_audit")
    by_unit=frame("release_units")
    by_group=frame("release_summary")
    bins=frame("release_distribution")
    require(audit.day.astype(str).str.replace("-","").tolist()==[d.replace("-","") for d in expected],"path history")
    for v in by_group.itertuples():
        this=by_unit[by_unit["sample"].eq(v.sample)&by_unit.strategy.eq(v.strategy)]
        dist=bins[bins["sample"].eq(v.sample)&bins.strategy.eq(v.strategy)]
        for key in ["matched","released","through","excluded","clean_released","reversed","reopened","later_update"]:
            require(this[key].sum()==getattr(v,key),"path totals",v.sample,v.strategy,key)
        for key in ["prior_volume","final_volume","cap_observations","raised","removed"]:
            require(math.isclose(this[key].sum(),getattr(v,key),abs_tol=.0005,rel_tol=2e-7),"path volume",v.sample,v.strategy,key)
        if v.cap_observations>0:
            require(math.isclose(v.final_share-v.prior_share,v.share_change,abs_tol=2e-7) and
                    math.isclose((v.raised-v.removed)/v.cap_observations,v.share_change,abs_tol=2e-7),
                    "matched directional quantities",v.sample,v.strategy)
        require(len(dist)==60 and dist.releases.sum()==v.clean_released,"distribution",v.strategy,v.sample)
        require(v.through+v.excluded==v.matched and v.clean_released<=v.released,"release counts")
    ref=frame("supply_reference")
    singles=ref[ref.level.eq("unit")]
    require(set(singles.duid)==set(supported.duid) and not singles.duplicated(["duid","period"]).any()
            and len(singles)==60*len(supported) and ref.days.eq(21).all(),"supply coverage")
    for level,keys in [("group total",["strategy","period"]),("regional total",["region","period"]),
                       ("regional group",["region","strategy","period"])]:
        # Only expectations are additive. Quantiles must be taken on each day's sum.
        actual=ref[ref.level.eq(level)].set_index(keys).sort_index()
        fields=["mw","matched","releases","prior_mean","applied_mean","net_mean"]
        expect=singles.groupby(keys)[fields].sum().sort_index()
        pd.testing.assert_frame_equal(actual[fields],expect,check_dtype=False,atol=.00005,rtol=1e-7)
    s2_supply=check_s2_supply(register,ref)
    policy=frame("policy_full")
    tests=policy[policy["sample"].eq("all")]
    units=frame("policy_units")
    require(len(tests)==18 and tests.dates.eq(len(dates(SPLIT,END))).all() and
            tests.observations.eq(tests.dates*tests.units).all(),"balanced deferral runs")
    for v in tests[tests.plan.eq("T30")].itertuples():
        sample=units[units.window.eq(v.window)]
        require(sample.days.eq(v.dates).all() and len(sample)==v.units and
                math.isclose(sample.gain.mean(),v.gain,abs_tol=.00001),"per-unit policy",v.window)
    warning=frame("warning_full")
    require((warning.hits+warning.false_alerts).eq(warning.alerts).all()
            and (warning.hits+warning.misses).eq(warning.actual).all(),"warning confusion matrices")
    telemetry=frame("telemetry_intervals")
    published=frame("telemetry_sources")
    trace=frame("telemetry_october")
    history=read(PROVENANCE/"telemetry_results.json")
    require(history["code"]==code_hash("telemetry","scan_sources","measured","replay") and
            history["event_observations"]==sha(EVIDENCE/"event_observations.csv"),"measurement dependencies")
    for k,digest in history["outputs"].items():
        require(sha(EVIDENCE/(k+".csv"))==digest,"telemetry check",k)
    identity=["day","end","duid","region","frozen"]
    raw=frame("event_observations").sort_values(identity)
    pd.testing.assert_frame_equal(raw[identity].reset_index(drop=True),telemetry.sort_values(identity)[identity].reset_index(drop=True))
    require(not telemetry.duplicated(["duid","end"]).any() and published.sha256.str.fullmatch(h).all()
            and len(telemetry)==published.expected_pairs.sum(),"measurement universe")
    ok=telemetry[telemetry.observed]
    missing=telemetry[~telemetry.observed]
    require(ok.good.eq(75).all() and ok.scans.eq(75).all() and ok.meter_participant.eq(ok.participant).all()
            and missing[["observed_gen","mean_power","observed_cash"]].isna().all(axis=None),"measurement quality")
    require(len(ok)==history["complete"] and ok.eligible.sum()==register.fpp_complete.sum()
            and len(ok)==register.fpp_all_complete.sum(),"measurement register")
    require(telemetry[telemetry.status.eq("no published interval")].shape[0]==frame("telemetry_gaps").units.sum(),"market interruption")
    require((ok.mean_power-(ok.gross_export-ok.gross_import)*12).abs().max()<.00005,
            "four-second integration")
    require(len(trace)==900 and trace.observed.all() and trace.quality.eq(1).all(),"October sample")
    series=trace.groupby(["duid","end"]).power.mean()
    require((series-ok.set_index(["duid","end"]).mean_power.reindex(series.index)).abs().max()<.00005,"October trace")
    from .trailing import check_vintages
    check_vintages(raw,frame("strategy_history"))
    contrasts=frame("trailing_tests")
    contributions=frame("trailing_cells")
    match=["sample","metric","match","group","reference"]
    require(not contributions.duplicated(match+["day","region"]).any(),"duplicate weekly comparison")
    require((contributions["rolling"]-contributions.frozen-contributions.change).abs().max()<.00001,
            "common date comparison")
    by_date=contributions.groupby(match)
    observed=by_date[["frozen","rolling","change"]].mean()
    observed["strata"]=by_date.strata.sum()
    observed["dates"]=by_date.day.nunique()
    observed["region_days"]=by_date.size()
    reported=contrasts.set_index(match).sort_index()[observed.columns]
    pd.testing.assert_frame_equal(observed,reported,check_dtype=False,atol=.00001,rtol=.000001)
    require(contrasts.rolling_lo.notna().eq(contrasts.dates.ge(8)).all(),"minimum bootstrap sample")
    return dict(days=len(expected),units=len(register),supported=len(supported),supported_mw=int(supported.mw.sum()),
        fields=len(dictionary),discovery_cut=frozen["last_day"],source_records=len(inputs),forecast_runs=len(runs),
        forecast_zip_files=int(archives.url.notna().sum()),unit_intervals=s["unit_bars"],submissions=s["messages"],
        offer_tracking_comparisons=s["effective_checks"],revision_paths=int(audit.rows.sum()),
        schedule_trials=int(tests.observations.sum()),supply_cells=len(ref),s2_supply=s2_supply,
        measurement_files=len(published),four_second_scans=int(published.retained_scans.sum()),
        complete_intervals=len(ok),measurement_candidates=len(telemetry),
        trailing_tests=len(contrasts),trailing_region_days=len(contributions),**check_advances(register))



def delivered():
    files=[p for p in REPORT.rglob("*") if p.is_file() and p!=MANIFEST]
    files.extend([*codefiles(),ROOT/"tests/test_battery_rebids.py",WORKBOOK])
    return {p.relative_to(ROOT).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(files)}


def versions():
    packages=["numpy","pandas","scipy","pyarrow","polars","requests","scikit-learn","threadpoolctl",
              "numba","psutil","igraph","matplotlib","plotly","beautifulsoup4","playwright","pytest"]
    local={d.name.lower():d.version for d in metadata.distributions(path=[str(DATA/"deps")])}
    deps={}
    for key in packages:
        try:
            deps[key]=local[key] if key in local else metadata.version(key)
        except metadata.PackageNotFoundError:
            deps[key]="unavailable on render host"
    home=Path(os.environ.get("BATTERY_NODE_HOME",Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node"))
    deps["@oai/artifact-tool"]=read(home/"node_modules/@oai/artifact-tool/package.json",{}).get("version","unavailable on render host")
    return dict(python=platform.python_version(),platform=platform.system(),packages=deps)


def check_manifest():
    saved=read(MANIFEST)
    require(saved and saved["status"]=="validated","manifest missing or incomplete")
    observed=delivered()
    recorded=saved["files"]
    require(set(recorded)==set(observed),"file list",sorted(set(recorded)^set(observed)))
    for k,v in recorded.items():
        require(v==observed[k],"changed file",k)
    require(saved["protocol"]==sha(HERE/"protocol.json"),"study protocol")
    return len(recorded)


def run(check=False):
    with own("validate"):
        measure(23_000_000,"validate",verify=True)
        if check:
            print("Manifest entries checked",check_manifest(),flush=True)
        results={}
        for key,task in [("evidence",certify_zip),("reconciliation",data_checks),
                         ("workbook",spreadsheet),("report",reading_copies)]:
            results[key]=task()
            print(key,results[key],flush=True)
        if check:
            prior=read(RESULT)
            for key,info in results.items():
                require(info==prior[key],"changed check",key)
            require(len(prior["browser"]["screens"])>=3,"missing browser checks")
            print("Archive, reading copies, historical reconciliation and workbook intact.")
            return
        results["browser"]=browser_check()
        results["status"]="passed"
        results["utc"]=utc()
        dump(RESULT,results)
        files=delivered()
        frozen=read(PROVENANCE/"frozen.json")
        manifest=dict(study="NEM battery rebidding",status="validated",version=read(HERE/"protocol.json")["version"],
             generated_utc=utc(),period=[str(START),str(END)],interval_convention="5 minutes ending in fixed NEM time (UTC+10)",
             last_interval_end="2026-12-21T04:00:00+10:00",group_snapshot="2026-12-20",test_begin=str(SPLIT),
             protocol=sha(HERE/"protocol.json"),early_assignment=frozen,
             purpose="Retrospective research. No verified issue-time receipt log, price response, net profit or live order routing.",
             dependencies=versions(),test_results=RESULT.relative_to(ROOT).as_posix(),
             rebuild="python -m nemic.experiments.battery_rebids report",
             verify="python -m nemic.experiments.battery_rebids verify",
             audit="python -m nemic.experiments.battery_rebids audit",
             source_indices=["evidence/sources.csv","evidence/extension_archives.csv","evidence/extension_runs.csv",
                             "evidence/telemetry_sources.csv","evidence/telemetry_outage.json"],
             hash_algorithm="sha256",base="repository root",excludes="The manifest itself and all private caches",
             accounting="Stored file bytes in the study cache, outputs and code plus the complete local files read in place. Transfer volume and RAM excluded.",
             storage=measure(stage="before manifest",verify=True),files=files)
        dump(MANIFEST,manifest)
        count=check_manifest()
        metric=measure(stage="validated",verify=True)
        print("Verified",count,"manifest entries,",metric["bytes"],"bytes in scope and",metric["headroom"],"bytes free at observed high water.")
        require(metric["bytes"]<=LIMIT,"storage budget")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Verify the existing build without replacing it")
    run(parser.parse_args().check)

