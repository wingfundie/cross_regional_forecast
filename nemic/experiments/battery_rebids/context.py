"""Market prices, conservative forecast vintages and equation-version joins."""
from __future__ import annotations
import sys
from functools import lru_cache
import numpy as np
import pandas as pd
import polars as pl

from .common import DATA,STATE,START,END,SERVICES,MONTHS,dates,dump,guard,sha,read
from .acquire import path,meta
from .native import csv_bytes,section,store_frame,text_table

def build_market():
    blocks=[]
    prices=["RRP"]+[s+"RRP" for s in SERVICES]
    cols=["SETTLEMENTDATE","REGIONID","INTERVENTION","APCFLAG","MARKETSUSPENDEDFLAG"]+prices
    for m in MONTHS:
        f=section(csv_bytes(path("DISPATCHPRICE_"+m)),"PRICE",cols,prices)
        blocks.append(f.filter(pl.col("INTERVENTION")=="0"))
    for d in dates():
        if d.isoformat()<"2026-11-30":continue
        k="prices_"+d.strftime("%Y%m%d")
        f=section(csv_bytes(path(k)),"",cols,prices,version="3")
        blocks.append(f.filter(pl.col("INTERVENTION")=="0"))
    mr=pl.concat(blocks).to_pandas()
    mr["end"]=pd.to_datetime(mr.SETTLEMENTDATE,format="%Y/%m/%d %H:%M:%S")
    mr["start"]=mr.end-pd.Timedelta(minutes=5)
    overlap=mr.duplicated(["end","REGIONID"])
    if overlap.any():
        checks=mr.loc[mr.duplicated(["end","REGIONID"],False)].groupby(["end","REGIONID"]).RRP.agg(["min","max"])
        print("Price overlap",len(checks),float((checks["max"]-checks["min"]).max()))
    mr=mr.loc[~overlap].sort_values(["end","REGIONID"])
    mr["day"]=(mr.start-pd.Timedelta(hours=4)).dt.strftime("%Y-%m-%d")
    mr["period"]=((mr.start.dt.hour*60+mr.start.dt.minute-240)%1440)//5+1
    mr=mr[mr.day.between(str(START),str(END))].copy().rename(columns={"REGIONID":"region"})
    mr["region_day_high"]=mr.groupby(["region","day"]).RRP.transform("max")
    mr["event_day"]=mr.region_day_high>300
    mr["spike"]=mr.RRP>300
    mr["severe"]=mr.RRP>1000
    mr["prev_rrp"]=mr.groupby("region").RRP.shift()
    print("Market",len(mr),mr.start.min(),mr.end.max(),mr.groupby("region")[["spike","severe"]].sum())
    if len(mr)!=288*5*len(dates()) or mr[prices].isna().any().any() or not mr.groupby(["region","day"]).size().eq(288).all():
        raise ValueError("Incomplete five-minute regional prices")
    store_frame(mr,DATA/"market.parquet")
    return mr

def build_p5():
    data=[];src=[]
    for month in MONTHS:
        k="P5MIN_REGIONSOLUTION_"+month
        fields=["RUN_DATETIME","INTERVAL_DATETIME","REGIONID","RRP","LASTCHANGED","INTERVENTION","TOTALDEMAND","SS_SOLAR_UIGF","SS_WIND_UIGF"]
        raw=csv_bytes(path(k))
        f=section(raw,"REGIONSOLUTION",fields,["RRP","TOTALDEMAND","SS_SOLAR_UIGF","SS_WIND_UIGF"])
        del raw
        f=(f.filter(pl.col("INTERVENTION")=="0").with_columns(
            [pl.col(t).str.to_datetime("%Y/%m/%d %H:%M:%S") for t in ["RUN_DATETIME","INTERVAL_DATETIME","LASTCHANGED"]])
            .with_columns((pl.col("INTERVAL_DATETIME")-pl.col("RUN_DATETIME")).dt.total_minutes().alias("lead_end")))
        f=f.filter(pl.col("lead_end").is_in([35,20,10,5]) & (pl.col("LASTCHANGED")<=pl.col("RUN_DATETIME")))
        f=f.with_columns(pl.lit(k).alias("source"))
        print(k,len(f),f["RUN_DATETIME"].min(),f["RUN_DATETIME"].max(),flush=True)
        src.append((k,len(f)))
        data.append(f)
    f=pl.concat(data)
    if f.select(["REGIONID","INTERVAL_DATETIME","lead_end"]).is_duplicated().any():raise ValueError("Duplicate P5 vintage")
    store_frame(f,DATA/"p5.parquet")
    guard(stage="p5")

def build_network():
    # No lookup by latest constraint ID. Match the effective date and version from dispatch.
    reg=pd.read_parquet(DATA/"registry.parquet")
    cps=set(reg.cp)
    lhs=[];rhs=[]
    for month in MONTHS:
        f=text_table(path("SPDCONNECTIONPOINTCONSTRAINT_"+month))
        lhs.append(f.loc[f.CONNECTIONPOINTID.isin(cps)&f.BIDTYPE.eq("ENERGY")].copy())
        g=text_table(path("GENCONDATA_"+month))
        rhs.append(g[["GENCONID","EFFECTIVEDATE","VERSIONNO","CONSTRAINTTYPE","LIMITTYPE","DESCRIPTION","LASTCHANGED"]].copy())
    join=["GENCONID","EFFECTIVEDATE","VERSIONNO"]
    l=pd.concat(lhs).drop_duplicates()
    r=pd.concat(rhs).drop_duplicates()
    if r.groupby(join).CONSTRAINTTYPE.nunique().gt(1).any():raise ValueError("Ambiguous constraint type")
    r=r.sort_values("LASTCHANGED").drop_duplicates(join,keep="last")
    l.FACTOR=pd.to_numeric(l.FACTOR)
    if l.groupby(join+["CONNECTIONPOINTID"]).FACTOR.nunique().gt(1).any():raise ValueError("Ambiguous connection-point coefficient")
    l=l.sort_values("LASTCHANGED").drop_duplicates(join+["CONNECTIONPOINTID"],keep="last")
    table=l.merge(r,how="left",on=join,suffixes=("","_rhs"))
    eligible=["Thermal","Voltage Stability","Transient Stability","System Strength","Oscillatory Stability","ROC Frequency","Inertia"]
    table["physical"]=table.LIMITTYPE.isin(eligible)&~table.GENCONID.str.startswith(("#","$"))
    table["down"],table["up"]=directions(table.CONSTRAINTTYPE,table.FACTOR)
    store_frame(table,DATA/"coefficients.parquet")
    store_frame(r,DATA/"equations.parquet")
    print("Network",len(l),len(table),table.CONSTRAINTTYPE.isna().sum(),table.physical.sum())
    guard(stage="network")

def directions(sense,c):
    return ((sense=="<=")&(c>0))|((sense==">=")&(c<0))|((sense=="=")&(c!=0)),((sense=="<=")&(c<0))|((sense==">=")&(c>0))|((sense=="=")&(c!=0))

if __name__=="__main__":
    for k in sys.argv[1:] or ["market","network","p5"]:
        {"market":build_market,"p5":build_p5,"network":build_network}[k]()
