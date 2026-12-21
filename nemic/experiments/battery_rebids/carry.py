"""Follow bid settlement date and offer timestamp for persisted default offers."""
from __future__ import annotations
import re
import pandas as pd
import numpy as np
import polars as pl

from .common import DAILY,STATE,dates,DATA,sha,read,dump,guard
from .native import csv_bytes,getday,section,parts,store_frame
from .acquire import path,meta
from .offers import P,NUMS,HEAD,CHILD,DT,PERIOD,curve,key_segments
from .runner import own

def original_dates():
    rows=[]
    for d in dates():
        day=d.strftime("%Y%m%d")
        p=DAILY/day/"dispatch.parquet"
        if not p.exists():continue
        f=pd.read_parquet(p,columns=["duid","period","bid_day","applied","avail","min_avail"])
        f=f[f.bid_day.ne(day)].copy()
        if not f.empty:
            f["day"]=str(d);rows.append(f)
    return pd.concat(rows,ignore_index=True)

def selected(day,duids):
    src=path("original_"+day) if day<"20260701" else getday("offers",day)[0]
    raw=csv_bytes(src)
    h=section(raw,"BIDDAYOFFER",HEAD,P,duids=duids).to_pandas()
    want=[re.escape(x.encode()) for x in duids]
    start=next(st for sec,v,header,st,en in parts(raw) if sec=="BIDOFFERPERIOD_SPARSE")
    # Filter on the numeric period table only. The full header table, including
    # free-text reasons, is always parsed by a quoting-aware CSV reader.
    sep=raw.rfind(b"\nI,",0,start)
    pat=re.compile(rb'(?m)^D,BIDS,BIDOFFERPERIOD_SPARSE,\d+,(?:'+b'|'.join(want)+rb'),ENERGY,[^\n]*\n')
    data=raw[sep:start]+b"".join(pat.findall(raw,start))+b'C,"END OF REPORT",0\n'
    k=section(data,"BIDOFFERPERIOD_SPARSE",CHILD,NUMS+["PERIODID","PERIODIDTO"])
    return h,k

def make():
    defaults=original_dates()
    reg=pd.read_parquet(DATA/"registry.parquet").set_index(["duid","day"])
    out=[]
    for orig,block in defaults.groupby("bid_day"):
        h,k=selected(orig,block.duid.unique())
        for (unit,applied),batch in block.groupby(["duid","applied"]):
            version=applied.strftime(DT)
            hd=h[h.DUID.eq(unit)&h.OFFERDATE.eq(version)]
            for side,px,load in [("GEN","g_",False),("LOAD","l_",True)]:
                a=hd[hd.DIRECTION.eq(side)]
                kid=k.filter((pl.col("DUID")==unit)&(pl.col("OFFERDATETIME")==version)&(pl.col("DIRECTION")==side))
                if len(a)!=1:raise ValueError(("missing carry version",orig,unit,version,side))
                state,v,ends=key_segments(kid,a)
                grid=state[np.searchsorted(ends,PERIOD)]
                price=np.repeat(a[P].to_numpy(float),288,axis=0)
                for d,b in batch.groupby("day"):
                    idx=b.period.to_numpy()-1
                    lf=reg.loc[(unit,d),"load_lf" if load else "gen_lf"]
                    vals=curve(grid,price,load,lf)
                    if not np.allclose(vals["cap"][idx],b["min_avail" if load else "avail"],atol=.001,rtol=0):
                        raise ValueError(("carry availability",orig,unit,d,side))
                    res={px+name:x[idx] for name,x in vals.items()}
                    res[px+"price_at_low"]=price[idx,0]
                    res[px+"price_at_high"]=price[idx,-1]
                    res[px+"valid"]=True
                    res["duid"]=unit;res["day"]=d;res["period"]=b.period.to_numpy()
                    out.append(pd.DataFrame(res))
            print(orig,unit,applied,len(batch),flush=True)
    idx=["duid","day","period"]
    f=pd.concat(out,ignore_index=True)
    z=f.groupby(idx,as_index=False).first()
    if len(z)!=len(defaults) or z.g_valid.isna().any() or z.l_valid.isna().any():raise ValueError("carry reconciliation")
    # An earlier day's applied offer can be retrieved. A new submission time on
    # this day cannot be invented, so T-minus movement tests stay null.
    store_frame(z,DATA/"carry.parquet")
    store_frame(defaults,DATA/"carry_index.parquet")
    print("Carried unit periods",len(z),guard(stage="resolved carry"),flush=True)

def patch(day,f,c):
    add=c[c.day.eq(day)]
    if add.empty:return f
    keys=["duid","period"]
    q=f.set_index(keys)
    extra=add.set_index(keys).drop(columns=["day"])
    if not q.loc[extra.index,"carry"].all():raise ValueError("overlapping same-day offer")
    for col in extra:
        q.loc[extra.index,col]=extra[col].to_numpy(dtype=q[col].dtype)
    return q.reset_index()

if __name__=="__main__":
    with own("carry"):make()
