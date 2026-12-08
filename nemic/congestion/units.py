"""Inspectable day controls from retained unit targets, effective offers and electrical groups."""
from __future__ import annotations
import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .common import DATA, ROOT, sha, write_json
from .data import REGIME, parquet


def complete_means(frame,value):
    if frame.duplicated(["time","DUID"]).any():
        raise ValueError("Unit panel contains duplicate physical intervals")
    g=frame.groupby([frame.time.dt.ceil("30min"),"DUID"],observed=True)[value]
    return g.mean().where(g.count().eq(6)).unstack()


def build():
    source=ROOT/"data/nos_binding_v1"
    registry=ROOT/"data/constraint_vni_2y/standing/DUDETAILSUMMARY.parquet"
    coal=ROOT/"data/forecast_experiments/qni_vni_fundamentals_v3/prepared/coal_registry.parquet"
    grouping=REGIME/"electrical_groups.csv"
    dates=pd.read_parquet(DATA/"half_hour.parquet",columns=[]).index
    reg=pd.read_parquet(registry,columns=["DUID","REGIONID","STATIONID","START_DATE","END_DATE"])
    eligible=reg.START_DATE.str[:10].str.replace("/","-").le(str(dates[-1].date())) & reg.END_DATE.str[:10].str.replace("/","-").ge(str(dates[0].date()))
    mappings=reg[eligible].drop_duplicates(["DUID","REGIONID","STATIONID"])
    mappings=mappings[~mappings.DUID.duplicated(keep=False)].set_index("DUID")
    groups=pd.read_csv(grouping)
    coal_units=pd.read_parquet(coal,columns=["duid"]).duid
    # Cover electrically influential units, coal stations and Tasmanian hydro.
    wanted=set(groups.DUID)|set(coal_units)|set(mappings[mappings.REGIONID.eq("TAS1")].index)
    wanted=sorted(wanted.intersection(mappings.index))
    chunks=[]
    sources=[registry,coal,grouping]
    for path in sorted((source/"dispatchload").glob("*.parquet")):
        sources.append(path)
        df=pd.read_parquet(path,columns=["time","DUID","TOTALCLEARED"],filters=[("DUID","in",wanted)])
        chunks.append(complete_means(df,"TOTALCLEARED"))
    output=pd.concat(chunks).reindex(dates)
    pilot=ROOT/"data/constraint_pilot/tables/DISPATCHLOAD.parquet"
    sources.append(pilot)
    offered=pd.read_parquet(pilot,columns=["SETTLEMENTDATE","DUID","INTERVENTION","RUNNO","LASTCHANGED","AVAILABILITY"],
                           filters=[("DUID","in",wanted)])
    offered["time"]=pd.to_datetime(offered.SETTLEMENTDATE)
    offered["AVAILABILITY"]=pd.to_numeric(offered.AVAILABILITY,errors="coerce")
    offered=offered.sort_values(["time","DUID","INTERVENTION","RUNNO","LASTCHANGED"]).drop_duplicates(["time","DUID"],keep="last")
    available=complete_means(offered,"AVAILABILITY").reindex(dates)
    result={}
    meta=[]
    for metric,wide,label in [("output",output,"Cleared output"),("availability",available,"Dispatch availability")]:
        def add(key,series,region,description):
            counts=series.groupby((dates-pd.Timedelta(nanoseconds=1)).normalize()).count()
            days=int(counts.eq(48).sum())
            if days and series.abs().max()>0:
                result[key]=series.astype("float32")
                meta.append(dict(id=key,region=region,label=description,metric=metric,unit="MW",days=days))
        for unit in wide:
            region=mappings.loc[unit,"REGIONID"][:-1]
            add(f"{unit}.{metric}",wide[unit],region,f"{region} · {unit} · {label}")
        # Only stations where all the mapped member units are represented.
        for station,entries in mappings.groupby("STATIONID"):
            us=entries.index.tolist()
            if len(us)<2 or not set(us).issubset(wide) or entries.REGIONID.nunique()!=1:
                continue
            region=entries.REGIONID.iloc[0][:-1]
            add(f"station.{station}.{metric}",wide[us].sum(axis=1,min_count=len(us)),region,f"{region} · station {station} · {label}")
    selected=pd.read_parquet(DATA/"half_hour.parquet")
    for link,sign in groups[["connector","group"]].drop_duplicates().itertuples(index=False,name=None):
        col=link+".electrical_"+sign+"_mw"
        if col in selected:
            s=selected[col].where(dates>=pd.Timestamp("2025-09-01"))
            days=int(s.groupby((dates-pd.Timedelta(nanoseconds=1)).normalize()).count().eq(48).sum())
            if days:
                result[col]=s.astype("float32")
                meta.append(dict(id=col,label=f"{link} · {sign} electrical group · weighted output",metric="output",region=link,unit="MW",days=days))
    storage_inputs=[]
    for f in sorted((DATA/"native").glob("2026-*.parquet")):
        cols=[c for c in pq.read_schema(f).names if c.endswith(".initial_bdu_mwh")]
        if not cols:
            continue
        df=pd.read_parquet(f,columns=cols)
        grouped=df.groupby(df.index.ceil("30min"))
        storage_inputs.append(grouped.first().where(grouped.count().eq(6)))
    initial=pd.concat(storage_inputs).reindex(dates) if storage_inputs else pd.DataFrame(index=dates)
    for col,s in initial.items():
        days=int(s.groupby((dates-pd.Timedelta(nanoseconds=1)).normalize()).count().eq(48).sum())
        if days:
            result[col]=s.astype("float32")
            meta.append(dict(id=col,label=col.split(".")[0]+" · stored energy at start of half-hour",metric="storage",region=col.split(".")[0],unit="MWh",days=days))
    parquet(DATA/"unit_paths.parquet",pd.DataFrame(result,index=dates))
    write_json(DATA/"unit_inputs.json",{"catalog":meta,"sources":[{"path":str(p.relative_to(ROOT)),"sha256":sha(p)} for p in sources],
                                       "definitions":"Output is prescribed cleared MW. Dispatch availability can incorporate both offered capacity and the unconstrained generation forecast for semi-scheduled units. Weighted groups use frozen electrical memberships."})
    return meta
