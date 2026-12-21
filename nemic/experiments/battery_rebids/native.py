"""Parse MMS section headers, honour quoted CSV, and select by native column name."""
from __future__ import annotations
import csv
import io
import re
import zipfile
from pathlib import Path

import polars as pl
import numpy as np
import pandas as pd

from .acquire import path,meta
from .common import DAILY,STATE,ROOT,read,sha,dump,guard

def getday(source,day):
    key=source+"_"+day[:6] if day[:6]<="202610" else source+"_"+day
    if not meta(key).exists():
        raise FileNotFoundError(key)
    parent=path(key)
    if len(key.split("_")[-1])==6:
        with zipfile.ZipFile(parent) as z:
            names=[n for n in z.namelist() if "_"+day+"_" in n]
            if len(names)!=1:raise ValueError((key,day,names))
            name=names[0]
            content=z.read(name)
        return content, {"source":key,"member":name,"sha256":sha(content)}
    return parent,{"source":key,"member":parent.name,"sha256":read(meta(key))["sha256"]}

def csv_bytes(src):
    with zipfile.ZipFile(io.BytesIO(src) if isinstance(src,bytes) else src) as z:
        members=[m for m in z.namelist() if m.lower().endswith(".csv")]
        if len(members)!=1:raise ValueError(members)
        return z.read(members[0])

def text_table(src):
    with zipfile.ZipFile(src) as z:
        with z.open(z.namelist()[0]) as f:
            df=pd.read_csv(f,skiprows=1,dtype=str,keep_default_na=False,encoding="utf-8-sig")
    return df.loc[df.iloc[:,0].eq("D")].iloc[:,4:]

def parts(raw):
    # In these MMS products the first four fields form the section/version key.
    cuts=[m.start()+1 for m in re.finditer(rb"\nI,[A-Z_0-9]+,[A-Z_0-9]*,\d+,",raw)]
    end=raw.rfind(b'\nC,"END OF REPORT"')
    if not cuts or end<cuts[-1]:raise ValueError("Invalid MMS envelope")
    for lo,hi in zip(cuts,cuts[1:]+[end+1]):
        at=raw.find(b"\n",lo)
        head=raw[lo:at].decode("utf-8").strip().split(",")
        yield head[2],head[3],["row","product","table","ver"]+head[4:],at+1,hi

def section(raw,sec,columns,nums=(),*,version=None,duids=None,optional=(),empty_ok=False):
    matches=[]
    for tab,ver,h,st,stop in parts(raw):
        if tab==sec and (version is None or version==ver):matches.append((ver,h,st,stop))
    if not matches and empty_ok:
        return pl.DataFrame(schema={c:pl.Float64 if c in nums else pl.String for c in columns})
    if len(matches)!=1:raise ValueError((sec,version,len(matches)))
    ver,h,st,stop=matches[0]
    missing=set(columns)-set(h)
    if missing-set(optional):raise ValueError((sec,missing))
    schema={c:pl.Float64 if c in nums else pl.String for c in h}
    if st>=stop:
        return pl.DataFrame(schema={c:schema.get(c,pl.String) for c in columns})
    # Read bounded chunks. Headers can contain quoted multiline participant text,
    # so chunking applies to the numeric sparse period records only.
    frames=[]
    while st<stop:
        en=stop
        if sec=="BIDOFFERPERIOD_SPARSE" and st+(45<<20)<stop:
            en=raw.find(b"\n",st+(45<<20))+1
        frame=pl.read_csv(raw[st:en],has_header=False,schema=schema,
                          columns=sorted(h.index(c) for c in columns if c in h),rechunk=False,low_memory=True)
        if duids is not None:frame=frame.filter(pl.col("DUID").is_in(list(duids)))
        if missing:frame=frame.with_columns([pl.lit(None,dtype=pl.Float64 if c in nums else pl.String).alias(c) for c in missing])
        frames.append(frame.select(columns))
        st=en
    return pl.concat(frames)

def store_frame(df,p):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(".tmp")
    if isinstance(df,pl.DataFrame):
        df.write_parquet(tmp,compression="zstd",compression_level=6)
    else:
        df.to_parquet(tmp,index=False,compression="zstd",compression_level=6)
    tmp.replace(p)

def build_registry():
    from .common import dates,MONTHS,DATA
    # Only the historical registration valid on each day is used. The November
    # issue contains some forward-dated December records, not a December census.
    rows=[]; log=[]
    for month in MONTHS:
        details=text_table(path("DUDETAIL_"+month))
        summary=text_table(path("DUDETAILSUMMARY_"+month))
        station=text_table(path("STATION_"+month)).sort_values("LASTCHANGED").drop_duplicates("STATIONID",keep="last").set_index("STATIONID").STATIONNAME
        fuel=text_table(path("GENUNITS_"+month)).sort_values("LASTCHANGED").drop_duplicates("GENSETID",keep="last").set_index("GENSETID").CO2E_ENERGY_SOURCE
        alloc=text_table(path("DUALLOC_"+month))
        alloc["VERSIONNO"]=alloc.VERSIONNO.astype(int)
        alloc=alloc.sort_values(["EFFECTIVEDATE","VERSIONNO"])
        details["VERSIONNO"]=details.VERSIONNO.astype(int)
        details=details.sort_values(["EFFECTIVEDATE","VERSIONNO","LASTCHANGED"])
        summary=summary.sort_values(["START_DATE","LASTCHANGED"])
        ds=[d for d in dates() if min(d.strftime("%Y%m"),MONTHS[-1])==month]
        summary=summary.loc[(summary.END_DATE>ds[0].strftime("%Y/%m/%d"))&(summary.START_DATE<=ds[-1].strftime("%Y/%m/%d 04:00:00"))].copy()
        for d in ds:
            at=d.strftime("%Y/%m/%d 04:00:00")
            a=alloc[alloc.EFFECTIVEDATE<=at].drop_duplicates("DUID",keep="last").set_index("DUID")
            u=summary[(summary.START_DATE<=at)&(summary.END_DATE>at)].drop_duplicates("DUID",keep="last").set_index("DUID")
            u["fuel"]=a.GENSETID.map(fuel)
            b=u.DISPATCHTYPE.eq("BIDIRECTIONAL")
            storage=u.fuel.str.contains("Battery",case=False,na=False)
            load=u.STATIONID.isin(u.loc[storage,"STATIONID"])&u.DISPATCHTYPE.eq("LOAD")
            other=u[(storage|b|load)&~(b&u.SCHEDULE_TYPE.eq("SCHEDULED"))]
            log.extend({"day":str(d),"duid":k,"reason":v.SCHEDULE_TYPE+" "+v.DISPATCHTYPE} for k,v in other.iterrows())
            cp=u.groupby("CONNECTIONPOINTID").size()
            coloc=u[u.fuel.str.contains("Wind|Solar",case=False,na=False)&~b]
            u=u[b&u.SCHEDULE_TYPE.eq("SCHEDULED")].copy()
            u["co_located"]=u.CONNECTIONPOINTID.isin(coloc.CONNECTIONPOINTID)|u.STATIONID.isin(coloc.STATIONID)
            u["shared_cp"]=u.CONNECTIONPOINTID.map(cp)>1
            r=details[details.EFFECTIVEDATE<=at].drop_duplicates("DUID",keep="last").set_index("DUID")
            cols=["MAXCAPACITY","MINCAPACITY","REGISTEREDCAPACITY","MAXSTORAGECAPACITY","STORAGEIMPORTEFFICIENCYFACTOR","STORAGEEXPORTEFFICIENCYFACTOR","EFFECTIVEDATE"]
            u=u.join(r[cols])
            out=pd.DataFrame(index=u.index)
            for k,v in {"region":"REGIONID","participant":"PARTICIPANTID","station":"STATIONID","cp":"CONNECTIONPOINTID","reg_start":"START_DATE","details_start":"EFFECTIVEDATE","fuel":"fuel","co_located":"co_located","shared_cp":"shared_cp"}.items():out[k]=u[v]
            out["name"]=u.STATIONID.map(station)
            for k,v in {"mw":"MAXCAPACITY","load_mw":"MINCAPACITY","registered_mw":"REGISTEREDCAPACITY","mwh":"MAXSTORAGECAPACITY","eta_c":"STORAGEIMPORTEFFICIENCYFACTOR","eta_d":"STORAGEEXPORTEFFICIENCYFACTOR","lf1":"TRANSMISSIONLOSSFACTOR","lf2":"SECONDARY_TLF","dlf":"DISTRIBUTIONLOSSFACTOR","g_max":"MAXIMUM_ENERGY_PRICE","l_max":"LOAD_MAXIMUM_ENERGY_PRICE"}.items():
                out[k]=pd.to_numeric(u[v],errors="coerce")
            out.load_mw=out.load_mw.abs()
            out["gen_lf"]=out.lf2.fillna(out.lf1)*out.dlf.fillna(1)
            out["load_lf"]=out.lf1*out.dlf.fillna(1)
            out["hours"]=out.mwh/out.mw
            out["day"]=str(d);out["snapshot"]=month
            rows.append(out.reset_index().rename(columns={"DUID":"duid"}))
    df=pd.concat(rows,ignore_index=True)
    print("Registry",len(df),df.duid.nunique(),"units, excluded",pd.DataFrame(log).duid.unique())
    print(df.loc[df.fuel.ne("Battery Storage")|df.mwh.isna(),["duid","fuel","name","mwh"]].drop_duplicates())
    print("Loss factor checks",[(df[c]/df[b]).round(0).value_counts().to_dict() for c,b in [("g_max","gen_lf"),("l_max","load_lf")]])
    if df.duplicated(["day","duid"]).any():raise ValueError("duplicate registry key")
    store_frame(df,DATA/"registry.parquet")
    store_frame(pd.DataFrame(log),DATA/"registry_other.parquet")
    return df

if __name__=="__main__":
    build_registry()
