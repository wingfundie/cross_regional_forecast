"""Generic constraints in DISPATCHIS complement the Next Day Dispatch records.

Archives are checked in memory. Retain only non-zero marginal rows, a compact
release ledger, a price reconciliation and the NSW–VIC case-study flow.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import timedelta
import hashlib,io,os,re,sys,time,zipfile
from urllib.parse import urljoin
import numpy as np
import pandas as pd
import polars as pl
from .common import DATA,ROOT,STATE,START,END,dates,guard,read,dump,sha,utc,code_hash
from .native import csv_bytes,section,store_frame
from .acquire import client,HOST
from .runner import own

ARCH=HOST+"/Reports/ARCHIVE/DispatchIS_Reports/"
CUR=HOST+"/Reports/CURRENT/DispatchIS_Reports/"
FILE="PUBLIC_DISPATCHIS_"
K=["SETTLEMENTDATE","INTERVENTION","CONSTRAINTID","GENCONID_EFFECTIVEDATE","GENCONID_VERSIONNO",
   "MARGINALVALUE","VIOLATIONDEGREE","RHS","LHS"]
LOC=DATA/"generic"
LEDGER=STATE/"generic"

def request(url,limit):
    for attempt in range(5):
        try:
            with client().get(url,timeout=(25,80),stream=True) as r:
                r.raise_for_status()
                if int(r.headers.get("Content-Length",0))>limit:raise ValueError("unexpected size")
                blob=bytearray()
                for b in r.iter_content(262144):
                    blob.extend(b)
                    if len(blob)>limit:raise ValueError("response too large")
                return bytes(blob),r.headers.get("Last-Modified")
        except Exception:
            if attempt==4:raise
            time.sleep(1+attempt*2)

def listings():
    out=[]
    for u in [ARCH,CUR]:
        blob,_=request(u,3_000_000)
        out.append({k.rsplit("/",1)[-1]:urljoin(u,k) for k in re.findall(r'(?i)href="([^"]+?zip)"',blob.decode())})
    return out

def release_label(name):
    x=re.search(r"DISPATCHIS_(\d{12})_",name)
    if not x:raise ValueError(name)
    return x[1]

def blocks(raw,table):
    marker=b"\nI,DISPATCH,"+table+b","
    j=raw.find(marker)
    if j<0:raise ValueError(("missing table",table))
    h=raw.find(b"\n",j+1)
    end=raw.find(b"\nI,",h)
    if end<0:end=raw.find(b"\nC,",h)
    if end<0:raise ValueError("missing end marker")
    return raw[j+1:h+1],raw[h+1:end+1]

def material(headers,body,kind,cols,nums):
    raw=b"C,PUBLIC\n"+headers[kind]+body[kind]+b'C,"END OF REPORT",0\n'
    return section(raw,kind.decode(),cols,nums)

def day_range(d):
    ts=pd.date_range(pd.Timestamp(d)+pd.Timedelta(minutes=5),periods=288,freq="5min")
    x=ts[(ts>pd.Timestamp(START)+pd.Timedelta(hours=4))&(ts<=pd.Timestamp(END)+pd.Timedelta(hours=28))]
    return x

def bundle(d,archive,current):
    key=d.strftime("%Y%m%d")
    expected=day_range(d)
    labels=set(expected.strftime("%Y%m%d%H%M"))
    file=FILE+key+".zip"
    record=dict(day=key,expected=len(expected),first=str(expected[0]),last=str(expected[-1]),actual_historical_receipt=None)
    local=ROOT/"data/raw"/file
    filename=archive.get(file)
    members={}
    if local.exists() or filename:
        if local.exists():
            b=local.read_bytes()
            record.update(mode="local",local_path=local.relative_to(ROOT).as_posix(),retrieved_utc=None)
        else:
            b,modified=request(filename,18_000_000)
            record.update(mode="streamed archive",last_modified=modified,retrieved_utc=utc())
        record.update(url=filename or ARCH+file,sha256=sha(b),bytes=len(b))
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for name in sorted(z.namelist()):
                if not name.lower().endswith(".zip"):continue
                stamp=release_label(name)
                if stamp in labels:members.setdefault(stamp,[]).append((name,z.read(name)))
    else:
        need=sorted((k,u) for k,u in current.items() if release_label(k) in labels)
        def collect(pair):
            k,url=pair
            raw,_=request(url,800_000)
            return k,raw
        with ThreadPoolExecutor(max_workers=3) as pool:
            for k,blob in pool.map(collect,need):members.setdefault(release_label(k),[]).append((k,blob))
        dig=sha(b"".join(k.encode()+sha(b).encode() for v in members.values() for k,b in v))
        record.update(mode="current reports",url=CUR,retrieved_utc=utc(),sha256=dig,bytes=sum(len(b) for v in members.values() for k,b in v))
    if set(members)!=labels:raise ValueError((key,"incomplete five-minute archive",sorted(labels-set(members))[:10]))
    return record,members

def project(d,members,reference):
    fields=[b"CONSTRAINT",b"PRICE"]
    if d.isoformat()=="2026-10-12":fields.append(b"INTERCONNECTORRES")
    headers={};body={k:bytearray() for k in fields}
    index=[]
    for stamp in sorted(members):
        candidates=members[stamp]
        for i,(name,blob) in enumerate(candidates):
            selected=i==len(candidates)-1
            index.append(dict(name=name,label=stamp,sha256=sha(blob),bytes=len(blob),selected=selected))
            if not selected:continue
            raw=csv_bytes(blob)
            for kind in fields:
                header,lines=blocks(raw,kind)
                if headers.setdefault(kind,header)!=header:raise ValueError(("schema shift",kind,name))
                body[kind].extend(lines)
    c=material(headers,body,b"CONSTRAINT",K,K[-4:])
    if c.filter(pl.col("INTERVENTION")=="0")["SETTLEMENTDATE"].n_unique()!=len(members):raise ValueError("missing pricing constraints")
    p=material(headers,body,b"PRICE",["SETTLEMENTDATE","INTERVENTION","REGIONID","RRP"],["RRP"])
    a=p.filter(pl.col("INTERVENTION")=="0").to_pandas()
    join=a.merge(reference,on=["SETTLEMENTDATE","REGIONID"],suffixes=("_is",""),validate="1:1")
    if len(join)!=5*len(members) or len(join)!=len(a):raise ValueError(("price grid",len(a),len(join),len(members)))
    rr=join.RRP_is-join.RRP
    dif=join[rr.abs().gt(.0001)]
    bind=c.filter((pl.col("INTERVENTION")=="0")&(pl.col("MARGINALVALUE").abs()>1.e-6))
    unknown=bind.filter(pl.col("GENCONID_EFFECTIVEDATE").is_null()&~pl.col("CONSTRAINTID").str.starts_with("#")&~pl.col("CONSTRAINTID").str.starts_with("$"))
    if len(unknown):raise ValueError(("missing equation version",unknown.head(2)))
    bind=bind.filter(pl.col("GENCONID_EFFECTIVEDATE").is_not_null()&~pl.col("CONSTRAINTID").str.starts_with("#")&~pl.col("CONSTRAINTID").str.starts_with("$"))
    flow=None
    if b"INTERCONNECTORRES" in fields:
        cols=["SETTLEMENTDATE","INTERVENTION","INTERCONNECTORID","METEREDMWFLOW","MWFLOW","EXPORTGENCONID","IMPORTGENCONID"]
        flow=material(headers,body,b"INTERCONNECTORRES",cols,["MWFLOW","METEREDMWFLOW"])
        flow=flow.filter((pl.col("INTERVENTION")=="0")&(pl.col("INTERCONNECTORID")=="VIC1-NSW1"))
    audit=dict(rows=len(c),marginal=len(bind),price_rows=len(join),price_diff=len(dif),max_price_diff=float(rr.abs().max()),repeats=len(index)-len(members))
    return bind,pd.DataFrame(index),flow,dif,audit

def task(d,archive,current,price):
    key=d.strftime("%Y%m%d")
    path=LEDGER/(key+".json")
    prev=read(path,{})
    sig={"code":code_hash("isdispatch","native"),"price":sha(DATA/"market.parquet")}
    if prev.get("signature")==sig and all((LOC/name).exists() and sha(LOC/name)==v for name,v in prev["outputs"].items()):return prev
    rec,members=bundle(d,archive,current)
    bind,idx,flow,dif,audit=project(d,members,price)
    files={key:bind,key+"_members":idx}
    if flow is not None:files[key+"_flow"]=flow
    if len(dif):files[key+"_prices"]=dif
    outputs={}
    for name,f in files.items():
        p=LOC/(name+".parquet")
        store_frame(f,p);outputs[p.name]=sha(p)
    rec.update(outputs=outputs,signature=sig,audit=audit,complete_utc=utc())
    dump(path,rec)
    print(key,rec["mode"],audit["marginal"],audit["price_diff"],flush=True)
    return rec

def run(selected=()):
    with own("isdispatch"):
        guard(270_000_000,"generic constraint projections including reused local inputs")
        price=pd.read_parquet(DATA/"market.parquet",columns=["SETTLEMENTDATE","region","RRP"]).rename(columns={"region":"REGIONID"})
        srcs=dates(end=END+timedelta(days=1))
        if selected:srcs=[d for d in srcs if d.strftime("%Y%m%d") in selected]
        need=any(not (LEDGER/(d.strftime("%Y%m%d")+".json")).exists() for d in srcs)
        archive,current=listings() if need else ({},{})
        errors={};out=[]
        def job(d):
            lo=d.strftime("%Y/%m/%d 00:00:00")
            hi=(d+timedelta(days=1)).strftime("%Y/%m/%d 00:00:00")
            f=price[(price.SETTLEMENTDATE>lo)&(price.SETTLEMENTDATE<=hi)]
            return task(d,archive,current,f)
        # Process the case day and current releases before the historical range.
        srcs.sort(key=lambda d:(d.strftime("%Y%m%d") not in ["20261012","20261220","20261221"],d))
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending={pool.submit(job,d):d for d in srcs}
            for q in as_completed(pending):
                d=pending[q];key=d.strftime("%Y%m%d")
                try:
                    out.append(q.result())
                    if len(out)%15==0:guard(250_000_000,"generic extraction")
                except Exception as exc:
                    print("ERROR",key,str(exc)[:240],flush=True)
                    errors[key]=str(exc)
                    if len(errors)>=6:
                        for h in pending:h.cancel()
                        break
        dump(STATE/"generic_errors.json",errors)
        if errors:raise ValueError(errors)
        if not selected:
            if sum(r["expected"] for r in out)!=len(dates())*288:raise ValueError("generic coverage")
            print(len(out),sum(r["audit"]["marginal"] for r in out),sum(r["audit"]["price_diff"] for r in out),guard(stage="generic ready"),flush=True)
if __name__=="__main__":run(sys.argv[1:])
