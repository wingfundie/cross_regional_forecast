"""Clean time bars and tag opportunities independently of DUID outcomes."""
from __future__ import annotations
import csv
import numpy as np
import pandas as pd

from .common import DATA,STATE,guard,dump,sha,read,START,END,dates
from .native import section,csv_bytes,store_frame
from .acquire import path,meta
from .runner import own

def p5tail():
    fields=["RUN_DATETIME","INTERVAL_DATETIME","REGIONID","RRP","LASTCHANGED","INTERVENTION","TOTALDEMAND","SS_SOLAR_UIGF","SS_WIND_UIGF"]
    out=[]
    for m in sorted((STATE/"sources").glob("p5_*.json")):
        rec=read(m)
        raw=csv_bytes(path(m.stem))
        header=next(csv.reader([raw[:raw.find(b"\n")].decode()]))
        built=pd.Timestamp(header[5]+" "+header[6])
        f=section(raw,"REGIONSOLUTION",fields,["RRP","TOTALDEMAND","SS_SOLAR_UIGF","SS_WIND_UIGF"]).to_pandas()
        for k in ("RUN_DATETIME","INTERVAL_DATETIME","LASTCHANGED"):f[k]=pd.to_datetime(f[k],format="%Y/%m/%d %H:%M:%S")
        f=f[f.INTERVENTION.eq("0")&(f.INTERVAL_DATETIME-f.RUN_DATETIME).eq(pd.Timedelta(minutes=35))].copy()
        if len(f)!=5 or (f.LASTCHANGED>built).any() or (f.RUN_DATETIME<built).any():raise ValueError(("P5 chronology",m))
        f["report_time"]=built;f["source"]=rec["key"];f["lead_end"]=35
        out.append(f)
    if out:
        df=pd.concat(out,ignore_index=True)
        if df.duplicated(["INTERVAL_DATETIME","REGIONID"]).any():raise ValueError("duplicate P5")
        store_frame(df,DATA/"p5_dec_events.parquet")
    print("P5 event extensions",len(out),flush=True)

def episodes(m,threshold=300,min_gap=60):
    # One episode stretches across short interruptions. Only actual exceedance
    # bars contribute MWh or money. An onset is the first qualifying interval.
    tail=m[m.RRP.gt(threshold)].sort_values(["region","end"]).copy()
    gap=tail.groupby("region").end.diff().dt.total_seconds().div(60)
    tail["onset"]=gap.isna()|(gap>min_gap)
    tail["episode"]=tail.onset.cumsum().astype(int)
    return tail

def make():
    m=pd.read_parquet(DATA/"market.parquet").sort_values(["region","end"]).reset_index(drop=True)
    for price,label in [(300,""),(1000,"_1000")]:
        tail=episodes(m,price)
        m["episode"+label]=tail.episode.reindex(m.index).fillna(0).astype(int)
        m["onset"+label]=tail.onset.reindex(m.index,fill_value=False)
    pd0=pd.read_parquet(DATA/"pd.parquet")
    pd0=pd0.rename(columns={"REGIONID":"region","end":"hh","RRP":"pd_rrp","report_time":"pd_time"})
    m["hh"]=m.end.dt.ceil("30min")
    m=m.merge(pd0[["region","day","hh","pd_rrp","pd_time"]],on=["region","day","hh"],how="left",validate="m:1")
    if m.pd_rrp.isna().any() or (m.pd_time>=m.start).any():raise ValueError("PD delivery")
    p5=pd.read_parquet(DATA/"p5.parquet")
    dec=DATA/"p5_dec_events.parquet"
    if dec.exists():p5=pd.concat([p5,pd.read_parquet(dec)],ignore_index=True)
    p5=p5.rename(columns={"REGIONID":"region","INTERVAL_DATETIME":"end"})
    p5["residual"]=p5.TOTALDEMAND-p5.SS_SOLAR_UIGF-p5.SS_WIND_UIGF
    for mins in (30,15,5,0):
        f=p5[p5.lead_end.eq(mins+5)].copy()
        rename={"RRP":f"p5_{mins}","LASTCHANGED":f"proc_{mins}","residual":f"resid_{mins}"}
        if not ((f.LASTCHANGED<=f.RUN_DATETIME)&(f.RUN_DATETIME==f.end-pd.to_timedelta(mins+5,unit="m"))).all():
            raise ValueError("P5 run chronology")
        m=m.merge(f[["region","end",*rename]].rename(columns=rename),on=["region","end"],how="left",validate="1:1")
    # December P5 extractions are conditional on events. They cannot contribute
    # to any ordinary-day hit/false-alarm comparison or fitting.
    m["full_p5"]=m.end.le(pd.Timestamp("2026-12-01"))
    m["hour"]=m.start.dt.hour
    m["evening"]=m.hour.between(16,20)
    m["solar"]=m.hour.between(10,14)
    m["pd_peak"]=m.pd_rrp.where(m.hour.between(17,20)).groupby([m.region,m.day]).transform("max")
    m["afternoon_spike"]=m.spike.where(m.hour.between(12,16),False).groupby([m.region,m.day]).transform("max")
    m["period_group"]=np.select([m.hour.between(4,9),m.solar,m.hour.between(15,20)],["04–10","10–15","15–21"],default="21–04")
    m["season"]=m.start.dt.month.map({7:"Winter",8:"Winter",9:"Spring",10:"Spring",11:"Spring",12:"Summer"})
    tail=m[m.spike&m.region.ne("TAS1")]
    if m[m.full_p5].p5_30.isna().any():raise ValueError("missing full-window p5")
    print("Tail rows",len(tail),"without T-30 P5",tail.p5_30.isna().sum(),"onsets",tail.onset.sum(),flush=True)
    print(tail.groupby("region")[["onset","severe","onset_1000"]].sum(),flush=True)
    store_frame(m.sort_values(["day","region","period"]),DATA/"opportunities.parquet")
    guard(stage="opportunity")

if __name__=="__main__":
    with own("opportunity"):
        p5tail();make()
