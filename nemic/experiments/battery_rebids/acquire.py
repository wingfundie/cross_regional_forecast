"""Select sparse archives only. Keep original ZIPs, immutable URLs and hashes."""
from __future__ import annotations

import concurrent.futures as cf
import os
import re
import sys
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote,urljoin

import requests

from nemic.common import session
from .common import ROOT,RAW,STATE,MONTHS,guard,read,sha,dump,utc,dates,LOCK

HOST = "https://nemweb.com.au"
FOLDERS = {"offers":"Next_Day_Offer_Energy_SPARSE","dispatch":"Next_Day_Dispatch",
           "prices":"Public_Prices","bidmove":"Bidmove_Complete","pd":"PredispatchIS_Reports",
           "p5":"P5_Reports"}
STANDING = ("DUDETAIL","DUDETAILSUMMARY","DUALLOC","GENUNITS","STATION",
            "GENCONDATA","SPDCONNECTIONPOINTCONSTRAINT")
TLS = threading.local()
def client():
    if not hasattr(TLS,"s"):
        TLS.s=session()
        TLS.s.headers["User-Agent"]="NEM-Battery-Research/1.0 (bounded public data)"
    return TLS.s

def listing(folder,era="CURRENT",refresh=False):
    u=f"{HOST}/Reports/{era}/{FOLDERS[folder]}/"
    p=RAW/"listings"/(folder+"_"+era+".json")
    if p.exists() and not refresh:
        return read(p)["files"]
    r=client().get(u,timeout=(20,65)); r.raise_for_status()
    links=[urljoin(u,i) for i in re.findall(r'(?i)href="([^"]+\.zip)"',r.text)]
    if not links:raise ValueError(f"No input links for {u}")
    dump(p,dict(source=u,retrieved=utc(),sha256=sha(r.content),files=links))
    return links

def mms(month,table):
    return (f"{HOST}/Data_Archive/Wholesale_Electricity/MMSDM/{month[:4]}/"
            f"MMSDM_{month[:4]}_{month[4:]}/MMSDM_Historical_Data_SQLLoader/DATA/"
            f"PUBLIC_ARCHIVE%23{table}%23FILE01%23{month}010000.zip")

def meta(k):
    return STATE/"sources"/f"{k}.json"

def path(k):
    return ROOT/read(meta(k))["path"]

def record(k,p,u,*,mode,modified=None,extra=None):
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if not names: raise ValueError(k)
    doc=dict(key=k,url=u,path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size,
             source_mode=mode,retrieved_utc=utc() if mode!="local" else None,
             hash_checked_utc=utc(),actual_historical_receipt=None,last_modified=modified,
             members=len(names),first_member=names[0],last_member=names[-1])
    doc.update(extra or {})
    dump(meta(k),doc)
    print(k,mode,doc["bytes"],len(names),flush=True)
    return p

def reuse(k,url):
    m=read(meta(k))
    if m and m["url"]==url:
        p=ROOT/m["path"]
        if p.exists() and p.stat().st_size==m["bytes"] and sha(p)==m["sha256"]:
            return p
        raise ValueError(f"Source changed {k}. Resolve the mismatch before reuse.")
    return None

def fetch(k,url):
    ok=reuse(k,url)
    if ok:return ok
    for d in ["data/raw","data/constraint_qni_2y/raw","rebid_mistress/data/raw"]:
        for name in {url.split("/")[-1],unquote(url.split("/")[-1])}:
            p=ROOT/d/name
            if p.is_file():return record(k,p,url,mode="local")
    p=RAW/"archives"/(k+".zip");p.parent.mkdir(exist_ok=True,parents=True)
    part=p.with_suffix(".part")
    if p.is_file():return record(k,p,url,mode="recovered")
    for attempt in range(5):
        try:
            start=part.stat().st_size if part.exists() else 0
            headers={"Range":f"bytes={start}-"} if start else {}
            with client().get(url,timeout=(35,140),stream=True,headers=headers) as r:
                r.raise_for_status()
                if r.status_code==200:start=0
                if r.status_code==206 and not r.headers.get("Content-Range","").startswith(f"bytes {start}-"):
                    raise ValueError("Invalid byte range")
                n=int(r.headers.get("Content-Length",0))
                guard( max(n,1_048_576)+100_000_000,k)
                with part.open("ab" if start else "wb") as f:
                    for block in r.iter_content(1<<20):
                        with LOCK:
                            if f.tell()//(16<<20)!=(f.tell()+len(block))//(16<<20):
                                guard(80_000_000,k)
                            f.write(block)
                if n and part.stat().st_size!=start+n:raise IOError(f"wrong byte count {k}")
                if not zipfile.is_zipfile(part):raise IOError(f"bad zip {k} {part.stat().st_size}")
                part.replace(p)
                return record(k,p,url,mode="download",modified=r.headers.get("Last-Modified"))
        except (requests.RequestException,IOError) as exc:
            print(k,attempt,str(exc)[:260],flush=True)
            if attempt==4:raise
            time.sleep(2**attempt)

def one(links,pattern):
    found=sorted(u for u in links if re.search(pattern,u,re.I))
    if not found:raise LookupError(pattern)
    return found[-1]

def plan(stage):
    if stage=="static":
        return {t+"_"+m:mms(m,t) for m in reversed(MONTHS) for t in STANDING}
    if stage=="context":
        return {t+"_"+m:mms(m,t) for t in ("DISPATCHPRICE","P5MIN_REGIONSOLUTION") for m in MONTHS}
    if stage=="history":
        jobs={}
        for k in ["offers","dispatch"]:
            ls=listing(k,"ARCHIVE")
            for m in MONTHS[:4]:jobs[k+"_"+m]=one(ls,f"_{m}01[.]zip$")
        return jobs
    if stage=="recent":
        jobs={}
        for k in ["offers","dispatch","prices"]:
            ls=listing(k)
            for d in dates():
                if d.month<11 or (d.month==11 and k=="prices" and d.day<30):continue
                day=d.strftime("%Y%m%d")
                try:jobs[f"{k}_{day}"]=one(ls,f"_{day}(0000)?_")
                except LookupError:print("no current",k,day,flush=True)
        return jobs
    if stage=="checks":
        jobs={}
        for day in ["20261103","20261119","20261201","20261219"]:
            jobs["bidmove_"+day]=one(listing("bidmove"),f"_{day}_")
        return jobs
    raise ValueError(stage)

def run(stages):
    for st in stages:
        jobs=plan(st)
        with cf.ThreadPoolExecutor(3) as pool:
            todo={pool.submit(fetch,k,u):k for k,u in jobs.items()}
            errors=[]
            for f in cf.as_completed(todo):
                try:f.result()
                except Exception as exc: errors.append((todo[f],str(exc)))
        print(st,len(jobs),"jobs;",guard(stage=st),"bytes",errors,flush=True)
        if errors:dump(STATE/f"failures_{st}.json",errors)
    return guard(stage="acquired")

if __name__=="__main__":
    run(sys.argv[1:] or ["static","history","context","recent","checks"])
