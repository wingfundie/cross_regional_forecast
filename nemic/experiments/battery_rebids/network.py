"""Revisit binding equations at their exact historical effective date and version."""
from __future__ import annotations

import re
import sys
from urllib.parse import urljoin
from collections import Counter

import numpy as np
import pandas as pd
import polars as pl
from datetime import timedelta

from .common import DATA,DAILY,MONTHS,STATE,dates,guard,read,dump,sha
from .acquire import fetch,mms,meta,path,client
from .native import text_table,store_frame
from .context import directions
from .runner import own

EQ=["GENCONID","EFFECTIVEDATE","VERSIONNO"]
TYPES=["Thermal","Voltage Stability","Transient Stability","System Strength","Oscillatory Stability","ROC Frequency","Inertia"]

def read_bindings(pilot=False):
    """The two dispatch products contain different sets of marginal constraints."""
    rows=[]
    grid=["SETTLEMENTDATE","CONSTRAINTID","GENCONID_EFFECTIVEDATE","GENCONID_VERSIONNO"]
    cols=grid+["MARGINALVALUE","VIOLATIONDEGREE"]
    for d in dates():
        p=DAILY/d.strftime("%Y%m%d")/"binding.parquet"
        if not p.is_file():raise FileNotFoundError(p)
        f=pl.read_parquet(p,columns=cols)
        f=f.filter(~pl.col("CONSTRAINTID").str.starts_with("#")&~pl.col("CONSTRAINTID").str.starts_with("$"))
        rows.append(f.with_columns(pl.lit("next_day").alias("product")))
    n=sum(len(f) for f in rows)
    for d in dates(end=dates()[-1]+timedelta(days=1)):
        key=d.strftime("%Y%m%d")
        p=DATA/"generic"/(key+".parquet")
        rec=read(STATE/"generic"/(key+".json"),{})
        if not p.exists() and pilot:continue
        if not rec or sha(p)!=rec["outputs"][p.name]:raise ValueError(("DISPATCHIS projection",key))
        rows.append(pl.read_parquet(p,columns=cols).with_columns(pl.lit("is").alias("product")))
    f=pl.concat(rows,how="vertical_relaxed")
    raw=len(f)
    if f.unique(grid).height!=raw:
        peaks=f.group_by(grid).agg((pl.col("MARGINALVALUE").max()-pl.col("MARGINALVALUE").min()).alias("delta"))
        if peaks["delta"].max()>.0001:raise ValueError("inconsistent prices of the same constraint")
        f=f.unique(grid,keep="first")
    f=f.rename({"CONSTRAINTID":"GENCONID","GENCONID_EFFECTIVEDATE":"EFFECTIVEDATE","GENCONID_VERSIONNO":"VERSIONNO"})
    f=f.with_columns(pl.col("SETTLEMENTDATE").str.strptime(pl.Datetime,"%Y/%m/%d %H:%M:%S").alias("end"))
    f=f.with_columns((pl.col("end")-pl.duration(hours=4,minutes=5)).dt.strftime("%Y-%m-%d").alias("day"))
    if not pilot:
        dump(STATE/"network_sources.json",dict(next_day=n,dispatchis=raw-n,unique=len(f),overlap=raw-len(f)))
    return f.sort(["day","end","GENCONID"])

def required(bind):
    months=set(q[:7].replace("/","") for q in bind.EFFECTIVEDATE.unique())
    # This version became effective in November but was published on 29 October.
    if bind.get("GENCONID",pd.Series(dtype=str)).eq("NC_N_SEBSF1").any():
        months.add("202110")
    return sorted(months-set(MONTHS))

def sources(bind):
    errors={}
    for m in required(bind):
        if m>MONTHS[-1]:continue
        try:
            tables=["GENCONDATA","SPDCONNECTIONPOINTCONSTRAINT"]
            if all(meta(t+"_"+m).exists() and path(t+"_"+m).exists() for t in tables):
                continue
            if int(m)<201501:
                from .vintages import by_member
                bundle=f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{m[:4]}/MMSDM_{m[:4]}_{m[4:]}.zip"
                by_member(bundle,[(t+"_"+m,"/DATA/PUBLIC_DVD_"+t+"_"+m+"010000[.]zip$") for t in tables])
                continue
            new=int(m)>=202408
            if not new:
                prefix=mms(m,"GENCONDATA").rsplit("/",1)[0]+"/"
                r=client().get(prefix,timeout=(30,60));r.raise_for_status()
                names=re.findall(r'(?i)href="([^"]+?zip)"',r.text)
            for key in ["GENCONDATA","SPDCONNECTIONPOINTCONSTRAINT"]:
                if new:
                    url=mms(m,key)
                else:
                    match=[u for u in names if re.search(r"(?:_|%23)"+key+r"(?:_|%23)",u,re.I)]
                    if len(match)!=1:raise ValueError((m,key,len(match)))
                    url=urljoin(prefix,match[0])
                fetch(key+"_"+m,url)
        except Exception as e:errors[m]=str(e)
    dump(STATE/"network_source_errors.json",errors)
    print("history",len(required(bind)),errors,flush=True)
    return errors

def join(bind,offline=False):
    versions=bind.select(EQ).unique().to_pandas()
    registry=pd.read_parquet(DATA/"registry.parquet")
    ids=set(registry.cp);wanted=set(versions.GENCONID)
    eqs=[];terms=[]
    present=[p.stem.split("_")[-1] for p in (STATE/"sources").glob("GENCONDATA_*.json")]
    for m in sorted(set(required(versions)+MONTHS+present)):
        gkey="GENCONDATA_"+m
        skey="SPDCONNECTIONPOINTCONSTRAINT_"+m
        if not meta(gkey).exists() or not meta(skey).exists():continue
        g=text_table(path(gkey))
        g=g[g.GENCONID.isin(wanted)]
        g=g.reindex(columns=EQ+["LIMITTYPE","CONSTRAINTTYPE","DESCRIPTION","LASTCHANGED"])
        eqs.append(g)
        t=text_table(path(skey))
        t=t[t.GENCONID.isin(wanted)&t.CONNECTIONPOINTID.isin(ids)]
        if "BIDTYPE" in t:t=t[t.BIDTYPE.isin(["ENERGY",""])]
        terms.append(t[EQ+["FACTOR","CONNECTIONPOINTID","LASTCHANGED"]])
    eqs=pd.concat(eqs)
    if eqs.groupby(EQ).CONSTRAINTTYPE.nunique().gt(1).any():raise ValueError("ambiguous direction")
    eqs=eqs.sort_values("LASTCHANGED").drop_duplicates(EQ,keep="last")
    terms=pd.concat(terms)
    terms.FACTOR=pd.to_numeric(terms.FACTOR)
    if terms.groupby(EQ+["CONNECTIONPOINTID"]).FACTOR.nunique().gt(1).any():raise ValueError("ambiguous factor")
    terms=terms.sort_values("LASTCHANGED").drop_duplicates(EQ+["CONNECTIONPOINTID"],keep="last")
    eqs=eqs[eqs.GENCONID.isin(wanted)].copy()
    full=bind.join(pl.from_pandas(eqs),on=EQ,how="left",validate="m:1")
    unknown=full.filter(pl.col("CONSTRAINTTYPE").is_null())
    detail=unknown.group_by(EQ).len("bindings").sort(EQ).to_pandas()
    if not offline and len(detail):
        # Last-changed month can precede effective month. Query just the adjacent
        # release months for unresolved versions, never infer a factor by ID.
        delta=set()
        for x in detail.EFFECTIVEDATE:
            a=pd.Timestamp(x)
            delta.update((a+pd.DateOffset(months=k)).strftime("%Y%m") for k in (-1,1))
        delta=sorted(m for m in delta-set(present) if "201301"<=m<=MONTHS[-1])
        if delta:
            sources(pd.DataFrame({"EFFECTIVEDATE":[m[:4]+"/"+m[4:]+"/01" for m in delta]}))
            return join(bind,offline=True)
    cp=full.join(pl.from_pandas(terms),on=EQ,how="inner",suffix="_term").to_pandas()
    cp=cp.merge(registry[["duid","day","cp"]],left_on=["day","CONNECTIONPOINTID"],right_on=["day","cp"])
    cp["down"],cp["up"]=directions(cp.CONSTRAINTTYPE,cp.FACTOR)
    cp["network"]=cp.LIMITTYPE.isin(TYPES)
    cp["end"]=pd.to_datetime(cp.SETTLEMENTDATE,format="%Y/%m/%d %H:%M:%S")
    cp["grid_down"]=cp.down&cp.network
    cp["grid_up"]=cp.up&cp.network
    cp["other_down"]=cp.down&~cp.network
    cp["other_up"]=cp.up&~cp.network
    cp["other"]=~cp.network
    flags=cp.groupby(["day","duid","end"],as_index=False)[["grid_down","grid_up","other_down","other_up","other"]].max()
    unknown_times=sorted(unknown["SETTLEMENTDATE"].unique().to_list())
    # The missing-version sensitivity can exclude a whole market interval.
    # It never assigns an unknown sign to any particular battery.
    store_frame(unknown.select(["end","day","GENCONID","EFFECTIVEDATE","VERSIONNO","MARGINALVALUE"]),DATA/"unknown_bindings.parquet")
    store_frame(flags,DATA/"binding_flags.parquet")
    store_frame(cp,DATA/"matched_equations.parquet")
    store_frame(detail,DATA/"unresolved.parquet")
    coverage=full.group_by("day").agg(pl.len().alias("bindings"),pl.col("CONSTRAINTTYPE").is_not_null().sum().alias("matched")).sort("day").to_pandas()
    store_frame(coverage,DATA/"network_coverage.parquet")
    audit=dict(binding_rows=len(bind),matched=len(full)-len(unknown),unknown=len(unknown),unknown_times=unknown_times,
               equation_versions=len(versions),matched_terms=len(cp),masked_down=int(flags.grid_down.sum()),
               masked_up=int(flags.grid_up.sum()),other=int(flags.other.sum()))
    dump(STATE/"network_final.json",audit)
    print({k:v for k,v in audit.items() if k!="unknown_times"},guard(stage="network final"),flush=True)

if __name__=="__main__":
    with own("network"):
        b=read_bindings(pilot="fetch" in sys.argv)
        if "offline" not in sys.argv:sources(b.select(EQ).unique().to_pandas())
        if "fetch" not in sys.argv:join(b,offline="offline" in sys.argv)
