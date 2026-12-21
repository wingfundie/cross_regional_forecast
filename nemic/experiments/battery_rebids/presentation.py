"""Generate both reading copies from one research narrative and one set of evidence."""
from __future__ import annotations
from base64 import b64encode
from html import escape as h
from pathlib import Path
import json
import os
import re

import pandas as pd
from .common import HERE, REPORT, EVIDENCE
from .outputs import csv
from .storage import WORKBOOK,measure
from .theme.report_theme import hero, metric, finding, figure_html, style_plotly, render_page

THEME=HERE/"theme"
MMS="https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/"
EMMS="https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/"
NEM="https://nemweb.com.au/"
SOURCES=[
 ("Proposal supplied for review","Modeling and Segmenting NEM Battery Bidding Groups","https://share.gemini.google/5UYRUGaSx3ET"),
 ("AEMO","Energy and FCAS bid validation and band ordering",EMMS+"Bid_convexity_and_monotonically_increasing_validation.htm"),
 ("AEMO","Rebid explanations and the 12:30 cut-off",EMMS+"RebidExplanation.htm"),
 ("Australian Energy Regulator","Rebidding and technical parameters guidelines, October 2024",
 "https://www.aer.gov.au/system/files/2024-10/AER%20-%20Rebidding%20and%20Technical%20Parameters%20Guidelines%20-%20updated%20October%202024_0.pdf#page=13"),
 ("AEMO","Data model 5.3, initial energy, target MW and bidirectional units",
 "https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85"),
 ("AEMO","Tracking the offer used in dispatch",MMS+"MMS_129.htm"),
 ("AEMO","Connection point and loss factor definitions",MMS+"MMS_159.htm"),
 ("AEMO","Reading constraint equations, factors and marginal values",
 "https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq"),
 ("AEMO","Frequency control ancillary services in the dispatch engine",
 "https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30"),
 ("Australian Energy Regulator","Price responsive offers in 2026, including 12 October",
 "https://www.aer.gov.au/system/files/2026-12/AER%20price%20responsive%20report%202026.pdf#page=9"),
 ("NEMPulse","Public market data API and attribution terms","https://nempulse.com.au/api"),
 ("NEMPulse","Documented battery performance fields","https://nempulse.com.au/openapi.json"),
 ("Eschenbaum","Shared Bidding Algorithms and Competition, historical affiliations in Table B12",
 "https://arxiv.org/pdf/2607.13002#page=55"),
 ("AEMO, NEMWEB","Current release directories, offers, dispatch and price forecasts",NEM+"Reports/CURRENT/"),
 ("AEMO, NEMWEB","Archive release directories",NEM+"Reports/ARCHIVE/"),
 ("AEMO, NEMWEB","Monthly market data and standing data for 2026",NEM+"Data_Archive/Wholesale_Electricity/MMSDM/2026/"),
 ("Creative Commons","Attribution 4.0 International","https://creativecommons.org/licenses/by/4.0/"),
 ("AEMO","Four-second FPP measurements and quality flags, electricity data model 5.5",
 "https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM55_Apr2025/EMMS_DMv5.5_Apr25.pdf#page=60"),
 ("AEMO, NEMWEB","Next-day frequency performance data, including unit MW",NEM+"Reports/CURRENT/FPPDAILY/"),
 ("AEMO, NEMWEB","Archived next-day frequency performance files",NEM+"Reports/ARCHIVE/FPPDAILY/"),
 ("AEMO","Market notice 146658, interruption to the FPP system on 25 November",
 NEM+"Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146658"),
 ("AEMO","Market notice 146659, restoration of FPP processing",
 NEM+"Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146659"),
]
TITLE="Battery rebidding in the NEM"
SUBTITLE="When supply arrives"
def number(x,n=0):
    return "n.a." if pd.isna(x) else f"{x:,.{n}f}".replace("-","−")
def pct(x,n=1):
    return "n.a." if pd.isna(x) else number(x*100,n)+"%"
def signed(x,n=1):
    if pd.isna(x):return "n.a."
    if abs(x)<.5*10**(-n):return f"{0:,.{n}f}"
    return f"{x:+,.{n}f}".replace("-","−")
def band(a,b,k=100,n=1):
    return "n.a." if pd.isna(a) or pd.isna(b) else f"{signed(a*k,n)} to {signed(b*k,n)}"
def uri(path):
    media={".png":"image/png",".csv":"text/csv;charset=utf-8",".zip":"application/zip",".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[path.suffix]
    return "data:"+media+";base64,"+b64encode(path.read_bytes()).decode("ascii")
def mdlink(path,title):
    link=os.path.relpath(path,REPORT).replace("\\","/").replace(" ","%20")
    return f"[{title}]({link})"
def plain(s):
    return " ".join(str(s).split())
def inline(s):
    return re.sub(r"\*\*(.*?)\*\*",r"<strong>\1</strong>",h(str(s)))

class Book:
    def __init__(self):
        self.body=[]
        self.md=[]
        self.nav=[]
        self.fig=0
        self.downloads=set()
        self.section_id=None
        self.cited=set()
    def add(self,ht="",md=""):
        if ht:self.body.append(ht)
        if md:self.md.append(md)
    def lead(self,dek,tags,stats,scope,findings):
        self.add(hero("NATIONAL ELECTRICITY MARKET  /  BATTERY RESEARCH",TITLE,SUBTITLE,dek,tags),
                 f"# {TITLE}\n\n## {SUBTITLE}\n\n{dek}\n\n"+" · ".join(tags))
        self.add("<!--TOC-->")
        self.add('<div class="metrics">'+''.join(metric(*s) for s in stats)+'</div>',
                 '\n'.join(f"- **{a}**  {b} · {c}" for a,b,c in stats))
        self.callout(scope,True)
        self.add('<div class="findings">'+''.join(finding(i,*s) for i,s in enumerate(findings,1))+'</div>',
                 '\n\n'.join(f"### {a}\n\n{b}" for a,b in findings))
    def section(self,key,label,title):
        if self.section_id:self.add("</section>")
        self.nav.append((key,label))
        self.section_id=key
        self.add(f'<section id="{key}"><div class="section-kicker"><a class="back" href="#top">Back to top ↑</a>{len(self.nav):02d} / {h(label.upper())}</div><h2>{h(title)}</h2>',
                 f"## {title}")
    def sub(self,title):
        self.add(f"<h3>{h(title)}</h3>","### "+title)
    def p(self,text,*refs,small=False):
        s=plain(text)
        self.cited.update(refs)
        links=''.join(f' <sup><a href="#src{k}" title="{h(SOURCES[k-1][1])}">[{k}]</a></sup>' for k in refs)
        mk=''.join(f" [{SOURCES[k-1][1]}]({SOURCES[k-1][2]})" for k in refs)
        cls=' class="note"' if small else ""
        self.add(f"<p{cls}>{inline(s)}{links}</p>",s+mk)
    def callout(self,text,warn=False):
        s=plain(text)
        self.add('<div class="callout'+(' scope-note' if warn else '')+'">'+inline(s)+'</div>',"> "+s)
    def table(self,headers,records,*,words=(),names=(),detail="",caption=""):
        if isinstance(headers,str):headers=headers.split("|")
        def cells(row,tag):
            if len(row)!=len(headers):raise ValueError((row,headers))
            out=[]
            for i,x in enumerate(row):
                cls=' class="words names"' if i in names else (' class="words"' if i in words else '')
                if tag=="th":cls+=' scope="col"'
                out.append(f'<{tag}{cls}>{inline(x)}</{tag}>')
            return "<tr>"+''.join(out)+"</tr>"
        def bar(row):
            return "| "+" | ".join(plain(x).replace("|",r"\|") for x in row)+" |"
        records=list(records)
        if not records:raise ValueError(("empty table",headers))
        table=('<div class="table-wrap" tabindex="0" role="region" aria-label="'+h(caption or detail or " · ".join(headers[:3]))+'">'
               +'<table><thead>'+cells(headers,"th")+'</thead><tbody>'+''.join(cells(r,"td") for r in records)+'</tbody></table></div>')
        if detail:table=f"<details><summary>{h(detail)}</summary>{table}</details>"
        self.add(table,("### "+detail+"\n\n" if detail else "")+"\n".join([bar(headers),bar(["---"]*len(headers)),*map(bar,records)]))
    def link(self,path,label):
        if path.name in self.downloads:
            return f'<a href="#file-{path.stem}">{h(label)}</a>'
        self.downloads.add(path.name)
        return f'<a id="file-{path.stem}" href="{uri(path)}" download="{h(path.name)}">{h(label)} ↓</a>'
    def resources(self,files,main=False):
        cls="download-row" if main else "evidence-line"
        rows=[(path if isinstance(path,Path) else EVIDENCE/(path+".csv"),title) for path,title in files]
        sep=" " if main else " &nbsp;·&nbsp; "
        self.add(f'<div class="{cls}">'+sep.join(self.link(*r) for r in rows)+'</div>',
                 " · ".join(mdlink(*r) for r in rows))
    def figure(self,name,source,title,note):
        self.fig+=1
        caption=f"Figure {self.fig}  ·  "+title
        item=REPORT/"charts"/(name+".png")
        chart=f'<img src="{uri(item)}" alt="{h(title+". "+note)}" loading="lazy">'
        data=EVIDENCE/(source+".csv")
        if data.name in self.downloads:raise ValueError(("duplicate figure source",data))
        self.downloads.add(data.name)
        ht=figure_html(chart,caption,note,uri(data)).replace(' download>',f' download="{data.name}" id="file-{data.stem}">')
        ht=ht.replace('<div class="chart-scroll">',f'<div class="chart-scroll" tabindex="0" role="region" aria-label="{h(title)}">')
        self.add(ht,f"![{caption}](charts/{name}.png)\n\n{note} "+mdlink(data,"Figure data"))
    def explorer(self):
        self.add((THEME/"inspector.html").read_text("utf-8"),
                 "The [offline explorer](index.html#units) shows bids, available MW, discharge, storage quality and the evidence behind each DUID. The tables below list the same memberships.")
    def bibliography(self):
        listing=[];rows=[]
        for i,(a,title,url) in enumerate(SOURCES,1):
            listing.append(f'<li id="src{i}">{h(a)} · <a href="{h(url)}" rel="noopener noreferrer">{h(title)}</a></li>')
            rows.append(f"{i}. {a} · [{title}]({url})")
        self.add('<ol class="sources">'+''.join(listing)+'</ol>',"\n".join(rows))
    def save(self):
        from plotly.graph_objects import Figure
        keys=set(range(1,len(SOURCES)+1))
        if self.cited!=keys: raise ValueError(("unused citations",keys-self.cited))
        self.add("</section>")
        self.add('<footer>Independent historical research  ·  All amounts in Australian dollars  ·  Fixed NEM time (UTC+10)  ·  <a href="#top">Return to top ↑</a></footer>')
        layout=json.loads(style_plotly(Figure(),"",323).to_json())["layout"]
        layout.pop("template",None)
        f=pd.read_csv(REPORT/"duid_groups.csv")
        records=json.loads(f.to_json(orient="records",double_precision=9))
        shapes={k:{} for k in ("discovery","retest","latest")}
        cols=["available","t30","applied","bid_50","discharge"]
        for (key,unit),g in csv("duid_half_hours").groupby(["sample","duid"]):
            z=g.sort_values("slot")
            if z.slot.tolist()!=list(range(48)):raise ValueError(("missing clock",unit,key))
            shapes[key][unit]=json.loads(z[cols].T.to_json(orient="values",double_precision=6))
        q=dict(records=records,shapes=shapes,layout=layout)
        payload=json.dumps(q,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
        self.add('<script type="application/json" id="study-data">'+payload+'</script><script>'+
                 (THEME/"explorer.js").read_text("utf-8")+'</script>')
        nav='<nav aria-label="Report sections">'+''.join(f'<a href="#{k}">{h(title)}</a>' for k,title in self.nav)+'</nav>'
        content="\n".join(self.body).replace("<!--TOC-->",nav).replace("<header>",'<header id="top">',1)
        page=render_page(TITLE+" | "+SUBTITLE,content,plotly=True,accent="blue")
        page=page.replace("</style>",(THEME/"explorer.css").read_text("utf-8")+"</style>",1)
        for name,txt in [("index.html",page),("report.md","\n\n".join(self.md)+"\n")]:
            tmp=REPORT/("."+name+".tmp")
            tmp.write_text(txt,encoding="utf-8")
            measure(stage="temporary "+name+" present")
            tmp.replace(REPORT/name)
            print(name,(REPORT/name).stat().st_size)
        print("Exhibits",self.fig,"Sections",len(self.nav),"Embedded downloads",len(self.downloads))
