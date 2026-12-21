"""Time the last sustained increase on a fixed delivery, including reversals.

Compare *all* intermediate accepted versions between T-30 and the applied
offer. A later unrelated update must not move the measured release time.
"""
from __future__ import annotations
import sys,time
import numpy as np
import pandas as pd
from .common import DATA,STATE,DAILY,dates,read,dump,sha,code_hash,utc
from .profiles import FIRST,LAST,dates_before,write
from .offers import read_bids,key_segments,seconds,GRID,P
from .native import store_frame,getday
from .storage import measure
from .runner import own

PATH=DATA/"crossings"
LOG=STATE/"crossings"
BAR=["duid","period","g_t30_at","g_t30_q300","g_q300","g_t30_cap","g_cap","applied_sec","step","stable","eligible","carry"]
FIELDMAP={"lead":"float32","first_lead":"float32","applied_lead":"float32","delta":"float32","cap":"float32",
          "period":"int16","versions":"int16"}

def trace(times,prices,x,ends,slots,begin,end):
    """Flatten the short variable-length revision paths, including both endpoints."""
    stop=GRID[slots]
    if (np.diff(times)<=0).any() or (end<begin).any() or (begin<0).any() or (end>=len(times)).any():
        raise ValueError("invalid version index")
    if (times[begin]>stop-1800).any() or (times[end]>stop).any():raise ValueError("future bid")
    size=end-begin+1
    last=np.cumsum(size)-1
    first=last-size+1
    ix=np.repeat(np.arange(len(slots)),size)
    num=np.arange(len(ix))
    v=begin[ix]+num-first[ix]
    row=np.searchsorted(ends,v*288+slots[ix])
    cap=x[row,10]
    qty=np.minimum(cap,np.where(prices[v]<=300,x[row,:10],0.).sum(axis=1))
    level=(qty-qty[first][ix])/np.maximum(.00001,cap[first][ix])
    same=np.isclose(cap,cap[first][ix],rtol=0,atol=.001)&(prices[v]==prices[begin[ix]]).all(axis=1)
    ok=same&(level>=.2-1.e-7)
    up=ok[last]
    reached=np.logical_or.reduceat(ok,first)
    stays=np.logical_and.reduceat(same,first)
    first_ok=np.minimum.reduceat(np.where(ok,num,len(ix)),first)
    after_last_fail=np.maximum.reduceat(np.where(ok,-1,num),first)+1
    if not (same[last].all() and np.all(cap[first]>0)):raise AssertionError("not a matched pair")
    if (after_last_fail[up]>last[up]).any():raise ValueError("release boundary")
    lead=lambda a,mask:np.where(mask,stop-times[v[np.minimum(a,len(ix)-1)]],np.nan)
    first_lead=lead(first_ok,reached)
    lead_s=lead(after_last_fail,up)
    if np.any((lead_s<0)|(lead_s>=1800)|(lead_s>first_lead)):raise ValueError("invalid lead")
    return pd.DataFrame(dict(delta=qty[last]-qty[first],prior=qty[first],final=qty[last],cap=cap[last],versions=size-1,
           through=stays,release=up,ever=reached,withdrawn=reached&~up,reopened=up&(first_ok!=after_last_fail),
           first_lead=first_lead,lead=lead_s,applied_lead=stop-times[end]))

def calculate(day,reg,spike,src):
    f=pd.read_parquet(DAILY/day/"replay.parquet",columns=BAR)
    f=f[f.stable].merge(reg[["duid","region"]],on="duid",validate="m:1")
    f["spike"]=pd.MultiIndex.from_frame(f[["region","period"]]).isin(spike.index)
    f=f.loc[f.period.between(145,204)|f.spike].copy()
    # Carried offers cannot have a new upward step from the previous trading day.
    if f[f.carry].step.abs().gt(.00001).any():raise ValueError(("nonconstant carry",day))
    direct=f[~f.carry].copy()
    h,kids,_=read_bids(src,set(direct.duid),day)
    h=h[h.DIRECTION.eq("GEN")].copy()
    h["seconds"]=seconds(h.OFFERDATE,np.datetime64(pd.Timestamp(day)+pd.Timedelta(hours=4),"s"))
    groups=dict(tuple(h.groupby("DUID",sort=False)))
    result=[]
    for uid,z in direct.groupby("duid"):
        headers=groups[uid]
        state,_,ends=key_segments(kids[(uid,"GEN")],headers)
        times=headers.seconds.to_numpy()
        slots=z.period.to_numpy(dtype=int)-1
        begin=np.searchsorted(times,GRID[slots]-1800,side="right")-1
        applied=np.searchsorted(times,z.applied_sec.to_numpy())
        if not np.all(times[begin]==z.g_t30_at.to_numpy()) or not np.all(times[applied]==z.applied_sec.to_numpy()):
            raise ValueError(("version reconciliation",day,uid))
        a=trace(times,headers[P].to_numpy(float),state,ends,slots,begin,applied)
        for k,v in {"prior":"g_t30_q300","final":"g_q300","cap":"g_cap"}.items():
            if not np.allclose(a[k],z[v].to_numpy(),atol=.00015,rtol=0):raise ValueError(("endpoint",day,uid,k))
        if not np.array_equal(a.release.to_numpy(),z.step.ge(.2-1.e-7).to_numpy()):raise ValueError(("threshold",day,uid))
        a["duid"]=uid
        a["period"]=slots+1
        a["eligible"]=z.eligible.to_numpy()
        a["spike"]=z.spike.to_numpy()
        result.append(a.drop(columns=["prior","final"]))
    out=pd.concat(result,ignore_index=True).astype(FIELDMAP)
    if len(out)!=len(direct):raise AssertionError("paths missing")
    return out,len(f)-len(out)

def paths(requested=()):
    reg=pd.read_parquet(DATA/"registry.parquet",columns=["day","duid","region"])
    m=pd.read_parquet(DATA/"opportunities.parquet",columns=["day","region","period","spike"])
    code=code_hash("crossing","native","offers","features")
    common=dict(code=code,registry=sha(DATA/"registry.parquet"),prices=sha(DATA/"opportunities.parquet"))
    support=[]
    for dt in dates():
        d=str(dt);day=dt.strftime("%Y%m%d")
        if requested and day not in requested:continue
        t=time.perf_counter()
        out=PATH/(day+".parquet")
        ledger=LOG/(day+".json")
        source=read(STATE/"offers"/(day+".json"))["audit"]["offers"]
        sig=dict(**common,source=source["sha256"],comparison=sha(DAILY/day/"replay.parquet"))
        record=read(ledger,{})
        if record.get("sig")!=sig or not out.is_file() or sha(out)!=record["hash"]:
            measure(40_000_000,"path timing "+day)
            subset=m[m.day.eq(d)&m.spike].set_index(["region","period"])
            src,key=getday("offers",day)
            rawhash=sha(src)
            if rawhash!=sig["source"] or key["sha256"]!=rawhash:raise ValueError(("source digest",day))
            a,carried=calculate(day,reg[reg.day.eq(d)],subset,src)
            store_frame(a,out)
            record=dict(day=d,sig=sig,hash=sha(out),rows=len(a),carried=carried,roundtrips=int(a.withdrawn.sum()),
                  releases=int(a.release.sum()),reopened=int(a.reopened.sum()),cap_or_ladder=int((~a.through).sum()),
                  at=utc(),seconds=round(time.perf_counter()-t,2))
            dump(ledger,record)
            print(d,record["rows"],record["releases"],record["cap_or_ladder"],record["seconds"],flush=True)
        support.append({k:v for k,v in record.items() if k!="sig"})
    if not requested:write(pd.DataFrame(support),"release_audit")

def run(args=()):
    with own("crossing"):
        PATH.mkdir(exist_ok=True,parents=True)
        paths(args)
        print("Version paths",measure(stage="release paths complete")["bytes"],flush=True)

if __name__=="__main__":run(sys.argv[1:])
