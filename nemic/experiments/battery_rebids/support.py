"""Warm-up for the activity screen and third-party comparisons, never group inputs."""
from __future__ import annotations
import json
from datetime import timedelta
import sys
import zipfile

import numpy as np
import pandas as pd

from .common import ROOT,DATA,RAW,STATE,START,END,dates,guard,sha,utc,read,dump
from .acquire import client,fetch,mms,listing,one,path
from .native import section,csv_bytes,store_frame,text_table
from .runner import own

def warm_sources():
    fetch("DISPATCHLOAD_202606",mms("202606","DISPATCHLOAD"))
    fetch("DUDETAIL_202606",mms("202606","DUDETAIL"))
    fetch("june30",one(listing("dispatch"),"_20260630_"))
    guard(stage="warm sources")

def warm():
    regs=pd.read_parquet(DATA/"registry.parquet")
    units=set(regs.loc[regs.day.eq(str(START)),"duid"])
    fields=["SETTLEMENTDATE","DUID","INITIALMW","TOTALCLEARED","INTERVENTION"]
    chunks=[]
    with zipfile.ZipFile(path("DISPATCHLOAD_202606")) as z:
        with z.open(z.namelist()[0]) as f:
            for x in pd.read_csv(f,skiprows=1,usecols=fields,chunksize=40000,low_memory=False):
                chunks.append(x.loc[x.DUID.isin(units)&x.INTERVENTION.eq(0),fields].copy())
    final=section(csv_bytes(path("june30")),"UNIT_SOLUTION",fields,["INITIALMW","TOTALCLEARED","INTERVENTION"],duids=units).to_pandas()
    df=pd.concat(chunks+[final[final.INTERVENTION.eq(0)]],ignore_index=True)
    df["end"]=pd.to_datetime(df.SETTLEMENTDATE,format="%Y/%m/%d %H:%M:%S")
    df=df.drop_duplicates(["DUID","end"])
    df["day"]=(df.end-pd.Timedelta(hours=4,minutes=5)).dt.strftime("%Y-%m-%d")
    df=df[df.day.ge("2026-06-03")]
    details=text_table(path("DUDETAIL_202606"))
    details["VERSIONNO"]=details.VERSIONNO.astype(int)
    details=details[details.DUID.isin(units)].sort_values(["EFFECTIVEDATE","VERSIONNO","LASTCHANGED"])
    measures=[]
    for d in dates(START-timedelta(days=28),START-timedelta(days=1)):
        tab=details[details.EFFECTIVEDATE.le(d.strftime("%Y/%m/%d 04:00:00"))].drop_duplicates("DUID",keep="last")
        measures.append(pd.DataFrame(dict(day=str(d),DUID=tab.DUID,mwh=pd.to_numeric(tab.MAXSTORAGECAPACITY,errors="coerce"))))
    df=df.merge(pd.concat(measures),on=["day","DUID"],how="left",validate="m:1")
    df["dis"]=(df.TOTALCLEARED+df.INITIALMW).clip(lower=0)/24
    out=df.groupby(["day","DUID"]).agg(obs=("dis","count"),mwh=("mwh","first"),dis=("dis","sum")).reset_index()
    out["cycles"]=np.where((out.obs==288)&(out.mwh>0),out.dis/out.mwh,np.nan)
    out=out.rename(columns={"DUID":"duid"})
    print("warmup",out.day.nunique(),len(out),out.obs.value_counts().to_dict(),out.cycles.notna().sum(),flush=True)
    if out.day.nunique()!=28 or out.obs.max()>288:raise ValueError("warm-up coverage")
    store_frame(out,DATA/"warmup.parquet")

def peer(key,resource,params):
    out=RAW/"benchmark"/(key+".json")
    if out.exists() and read(out.with_suffix(".meta.json"),{}).get("sha256")==sha(out):
        return read(out)
    res=client().get("https://nempulse.com.au/api/v1/public/"+resource,params=params,timeout=(25,100))
    res.raise_for_status()
    parsed=res.json()
    if "data" not in parsed:raise ValueError("Unrecognised public benchmark")
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_bytes(res.content)
    dump(out.with_suffix(".meta.json"),dict(url=res.url,retrieved=utc(),sha256=sha(res.content),bytes=len(res.content),
         attribution="NEMPulse, CC BY 4.0, derived from AEMO"))
    return parsed

def peers():
    # Full overlap with calendar month reports. Event performance is tested on
    # native AEMO intervals, never inferred by multiplying these aggregates.
    oct_params=dict(date_from="2026-10-01",date_to="2026-10-31")
    peer("duids","duids",{})
    peer("rankings","rankings",dict(**oct_params,include_arrangement="true"))
    peer("congestion","congestion",oct_params)
    for m,last in [(7,31),(8,31),(9,30),(10,31),(11,30),(12,20)]:
        params=dict(date_from=f"2026-{m:02}-01",date_to=f"2026-{m:02}-{last:02}")
        data=peer("optimal" if m==10 else "optimal_"+str(m),"optimal",params)
        print("Benchmark",m,len(data["data"]),flush=True)
    guard(stage="peer data")

if __name__=="__main__":
    with own("support"):
        for op in sys.argv[1:] or ["sources","peers","warm"]:
            {"sources":warm_sources,"peers":peers,"warm":warm}[op]()
