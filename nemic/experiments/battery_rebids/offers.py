"""Same-delivery reconstruction. Do not compare adjacent interval stacks as rebids."""
from __future__ import annotations
import re
from functools import lru_cache
import numpy as np
import pandas as pd
import polars as pl

from .common import DAILY,DATA,ROOT,read,sha
from .acquire import path,meta
from .native import getday,csv_bytes,section,store_frame

P=["PRICEBAND"+str(i) for i in range(1,11)]
B=["BANDAVAIL"+str(i) for i in range(1,11)]
NUMS=B+["MAXAVAIL","ENERGYLIMIT","RAMPUPRATE","RAMPDOWNRATE","FIXEDLOAD","PASAAVAILABILITY","RECALL_PERIOD"]
HEAD=["DUID","DIRECTION","OFFERDATE","PARTICIPANTID","SETTLEMENTDATE","ENTRYTYPE","REBIDEXPLANATION","REBID_CATEGORY","REFERENCE_ID","REBID_DECISION_TIME","VERSIONNO"]+P
CHILD=["DUID","DIRECTION","OFFERDATETIME","PERIODID","PERIODIDTO"]+NUMS
SEC_DAY=86400
GRID=np.arange(288)*300
PERIOD=np.arange(288)
DT="%Y/%m/%d %H:%M:%S"

@lru_cache(25000)
def skeleton(raw):
    if not raw:return ""
    t=raw.upper()
    t=re.sub(r"\b(NSW|VIC|QLD|SA|TAS)1\b"," REG ",t)
    t=re.sub(r"(?:RAISE|LOWER)[\s_]*(?:1SEC|6SEC|60SEC|5MIN|REG)"," SVC ",t)
    t=re.sub(r"\d{4}[-/]\d\d[-/]\d\d|\b\d{1,2}:\d{2}(?::\d{2})?\b"," TM ",t)
    t=re.sub(r"[-+]?\$?\d+(?:\.\d+)?"," N ",t)
    return " ".join(re.findall(r"[A-Z]+",t))[:210]

def grammar(s):
    if not s:return "missing"
    if re.fullmatch(r"[\da-fA-F]{8}-(?:[\da-fA-F]{4}-){3}[\da-fA-F]{12}",s):return "uuid"
    if re.search(r"_EO_",s):return "eo"
    if re.search(r"_\d*BID\d+_",s):return "bid"
    if re.search(r"[a-fA-F0-9]{20,}",s):return "longhex"
    return re.sub(r"[a-zA-Z]+","A",re.sub(r"\d+","#",s))[:36]

def limit_bands(vol,cap,load=False):
    """Retain cheapest supply first and highest willingness to pay first."""
    vol=np.asarray(vol,dtype=float)
    if np.any(vol<0) or np.any(np.asarray(cap)<0):raise ValueError("negative offered MW")
    v=vol[:,::-1] if load else vol
    w=np.minimum(v,np.maximum(0,np.asarray(cap)[:,None]-np.cumsum(v,axis=1)+v))
    return w[:,::-1] if load else w

def validate_ranges(lo,hi,n):
    starts=np.flatnonzero(lo==1)
    if n==0 or len(starts)!=n or starts[0]!=0 or hi[-1]!=288 or np.any(lo>hi) or np.any(hi>288) or np.any(lo<1):
        raise ValueError("missing sparse range or invalid endpoints")
    if not np.all(np.where(lo[1:]==1,hi[:-1]==288,hi[:-1]==lo[1:]-1)):
        raise ValueError("gap or overlap in sparse ranges")
    return starts

def read_bids(src,units,day):
    raw=csv_bytes(src)
    headers=section(raw,"BIDDAYOFFER",HEAD+["BIDTYPE"],P).filter(pl.col("BIDTYPE")=="ENERGY")
    # Census of every DUID with both energy directions, including possible registry lags.
    gen=set(headers.filter(pl.col("DIRECTION")=="GEN")["DUID"].unique())
    load=set(headers.filter(pl.col("DIRECTION")=="LOAD")["DUID"].unique())
    h=headers.filter(pl.col("DUID").is_in(list(units))).sort(["DUID","DIRECTION","OFFERDATE"])
    if h.height and h["SETTLEMENTDATE"].unique().to_list()!=[pd.Timestamp(day).strftime("%Y/%m/%d 00:00:00")]:
        raise ValueError("wrong bid trading day")
    sparse=section(raw,"BIDOFFERPERIOD_SPARSE",CHILD+["BIDTYPE","TRADINGDATE"],NUMS+["PERIODID","PERIODIDTO"],duids=units)
    del raw
    if sparse.height and (sparse["BIDTYPE"].unique().to_list()!=["ENERGY"] or sparse["TRADINGDATE"].unique().to_list()!=[pd.Timestamp(day).strftime("%Y/%m/%d 00:00:00")]):
        raise ValueError("unexpected service/date")
    sparse=sparse.drop("TRADINGDATE","BIDTYPE")
    # Rows normally arrive in key order. Sort only where ordering isn't monotonic.
    kids=sparse.partition_by(["DUID","DIRECTION"],as_dict=True,maintain_order=True)
    h=h.to_pandas()
    info=dict(extra_pairs=sorted((gen&load)-set(units)),headers=len(h),sparse=len(sparse),
              missing_submissions=sorted(set(units)-set(h.DUID)))
    if h.duplicated(["DUID","DIRECTION","OFFERDATE"]).any():raise ValueError("nonunique version key")
    return h,kids,info

def check_one(day,units):
    if day=="20261010":
        p=ROOT/"rebid_mistress/data/raw/bidmove.zip"
    elif meta("bidmove_"+day).exists():p=path("bidmove_"+day)
    else:return {},{}
    raw=csv_bytes(p)
    f=section(raw,"BIDPEROFFER_D",["DUID","DIRECTION","BIDTYPE","PERIODID","OFFERDATE","MAXAVAIL"]+B,B+["MAXAVAIL","PERIODID"],duids=units)
    f=f.filter(pl.col("BIDTYPE")=="ENERGY").sort(["DUID","DIRECTION","PERIODID"])
    return f.partition_by(["DUID","DIRECTION"],as_dict=True),dict(sha256=sha(p),rows=len(f),compared=0,mismatches=0)

def key_segments(kid,header):
    n=len(header)
    lo=kid["PERIODID"].to_numpy().astype(np.int32)
    hi=kid["PERIODIDTO"].to_numpy().astype(np.int32)
    offer=kid["OFFERDATETIME"]
    if not kid["OFFERDATETIME"].is_sorted() or np.any((lo[1:]<lo[:-1])&(lo[1:]!=1)):
        kid=kid.sort(["OFFERDATETIME","PERIODID"])
        lo=kid["PERIODID"].to_numpy().astype(np.int32)
        hi=kid["PERIODIDTO"].to_numpy().astype(np.int32)
        offer=kid["OFFERDATETIME"]
    idx=validate_ranges(lo,hi,n)
    if not np.array_equal(offer.gather(idx).to_numpy(),header.OFFERDATE.to_numpy()) or offer.n_unique()!=n:
        raise ValueError("parent/child key mismatch")
    x=kid.select(NUMS).to_numpy(order="c")
    if not np.isfinite(x[:,:11]).all():raise ValueError("null band/max")
    # Search the sparse end-period key in an ordered array. This keeps the entire
    # revision history without a day × version × interval × field expansion.
    version=np.cumsum(lo==1,dtype=np.int32)-1
    ends=hi-1+version*288
    return x,version,ends

def curve(state,price,load,lf):
    w=limit_bands(state[:,:10],state[:,10],load)
    total=w.sum(axis=1);cap=state[:,10]
    res=dict(cap=cap,total=total,raw=state[:,:10].sum(axis=1),limit=state[:,11],ru=state[:,12],rd=state[:,13],fixed=state[:,14])
    if load:
        for cut in [-100,-50,0,25,50,75,100,150,300]:
            res["q"+str(cut)]=np.where(price>=cut,w,0).sum(axis=1)
        res["r50"]=np.where(price>=50*lf,w,0).sum(axis=1)
    else:
        for cut in [0,50,75,100,150,200,250,300,500,1000,5000]:
            res["q"+str(cut)]=np.where(price<=cut,w,0).sum(axis=1)
        res["r300"]=np.where(price<=300*lf,w,0).sum(axis=1)
        res["r1000"]=np.where(price<=1000*lf,w,0).sum(axis=1)
        res["ceiling"]=np.where(price>=np.maximum(15000,.90*price.max(axis=1,keepdims=True)),w,0).sum(axis=1)
        base=np.where(price<=300,w,0)
        f=base/np.maximum(base.sum(axis=1,keepdims=True),1e-9)
        res["entropy"]=-np.sum(f*np.log(np.maximum(f,1e-30)),axis=1)
        res["cheap_price_sum"]=(base*price).sum(axis=1)
    res["price_sum"]=(w*price).sum(axis=1)
    return res

def revised(x,v,ends,ts,prices,load):
    """Classify linked revisions on future deliveries, including replaced revisions."""
    n=len(ts)
    hit=lambda:np.zeros(n,dtype=bool)
    cap=x[:,10];vol=x[:,:10]
    w=limit_bands(vol,cap,load)
    cheap=(w*np.where(prices[v]>=50,1,0)).sum(axis=1) if load else (w*np.where(prices[v]<=300,1,0)).sum(axis=1)
    out={k:hit() for k in ("cap","ladder","bands","other","shift","material","cut","late","latecut")}
    out["max_cross"]=np.zeros(n,dtype="f4")
    out["max_up"]=np.zeros(n,dtype="f4")
    if n<2:return out
    # Range union for successive versions. The new or old curve can change inside
    # the other one's segment. Compare both on each common elementary block.
    own=ends[ends>=288]
    prev=ends[ends<(n-1)*288]+288
    b=np.union1d(own,prev)
    new=np.searchsorted(ends,b)
    old=np.searchsorted(ends,b-288)
    j=b//288; end=b%288
    first=np.r_[288,b[:-1]+1]%288
    keep=GRID[end]>=ts[j]
    j,old,new,first,end=(a[keep] for a in (j,old,new,first,end))
    def flag(k,mask):out[k][j[mask]]=True
    equal=np.isclose(cap[new],cap[old],atol=1e-5,rtol=0)
    valid=equal&(cap[new]>0)
    flag("cap",~equal)
    band_change=np.any(vol[new]!=vol[old],axis=1)
    flag("bands",band_change)
    ladder=np.any(prices[1:]!=prices[:-1],axis=1)
    flag("ladder",ladder[j-1])
    other=~np.isclose(x[new,11:],x[old,11:],equal_nan=True,rtol=0,atol=1e-5).all(axis=1)
    flag("other",other)
    delta=cheap[new]-cheap[old]
    clean=valid&~ladder[j-1]&band_change
    flag("shift",clean&(np.abs(delta)>1e-5))
    material=clean&(np.abs(delta)>=.20*cap[new]-1e-5)
    flag("material",material)
    flag("cut",material&(delta>0))
    # A late change must touch an interval starting less than 30 minutes ahead.
    late=material&(GRID[first]<ts[j]+1800)
    flag("late",late)
    flag("latecut",late&(delta>0))
    np.maximum.at(out["max_cross"],j,np.where(clean,np.abs(delta),0))
    np.maximum.at(out["max_up"],j,np.where(clean,delta,0))
    return out

def leg(kid,h,times,applied,load,lf,verify,audit):
    x,v,ends=key_segments(kid,h)
    prices=h[P].to_numpy(float)
    if not np.isfinite(prices).all() or (np.diff(prices,axis=1)<0).any():raise ValueError("unordered or missing bands")
    ch=revised(x,v,ends,times,prices,load)
    def get(ix):
        return np.searchsorted(ends,ix.clip(min=0)*288+PERIOD)
    app=np.searchsorted(times,applied)
    bad=(app==len(times))|(times[app.clip(max=len(times)-1)]!=applied)
    app[bad]=0
    z=x[get(app)]
    now=prices[app]
    out=curve(z,now,load,lf)
    out["valid"]=~bad
    out["price_at_low"]=now[:,0]
    out["price_at_high"]=now[:,-1]
    if verify is not None:
        obs=verify.select(B+["MAXAVAIL"]).to_numpy()
        obs_time=pd.to_datetime(verify["OFFERDATE"].to_numpy(),format=DT).to_numpy(dtype="datetime64[s]")
        ok=(obs_time==pd.to_datetime(h.OFFERDATE,format=DT).to_numpy(dtype="datetime64[s]")[app])&np.isclose(obs,z[:,:11],rtol=0,atol=1e-5,equal_nan=True).all(axis=1)
        audit["compared"]+=int((~bad).sum())
        audit["mismatches"]+=int((~ok&~bad).sum())
    for minutes in ([30,60] if load else [15,30,60]):
        cutoff=GRID-60*minutes
        ix=np.searchsorted(times,cutoff,side="right")-1
        before=x[get(ix)]
        p=prices[ix.clip(min=0)]
        w=limit_bands(before[:,:10],before[:,10],load)
        key="t"+str(minutes)+"_"
        out[key+"cap"]=before[:,10].copy()
        out[key+"at"]=times[ix.clip(min=0)].astype(float)
        if load:
            for strike in [0,50,100]:out[key+"q"+str(strike)]=np.where(p>=strike,w,0).sum(axis=1)
        else:
            for strike in [100,300,1000]:
                out[key+"q"+str(strike)]=np.where(p<=strike,w,0).sum(axis=1)
            out[key+"r300"]=np.where(p<=300*lf,w,0).sum(axis=1)
            out[key+"same_price"]=(now==p).all(axis=1).astype(float)
        for k,a in out.items():
            if k.startswith(key):a[(ix<0)|(ix>app)]=np.nan
    for k in out:
        if k!="valid":
            out[k]=out[k].astype(float)
            out[k][bad]=np.nan
    # Keep the full accepted history in the source and small, auditable summaries
    # for each direction. Do not duplicate mirror headers in cadence statistics.
    return out,ch,app,bad

def seconds(a,base):
    return (pd.to_datetime(a,format=DT).to_numpy(dtype="datetime64[s]")-base).astype("timedelta64[s]").astype(np.int64)

def reconstruct(day,reg):
    disp=pd.read_parquet(DAILY/day/"dispatch.parquet")
    src,source=getday("offers",day)
    h,kids,audit=read_bids(src,set(reg.index),day)
    del src
    audit["offers"]=source
    verifies,check=check_one(day,reg.index)
    audit["bidmove"]=check
    base=np.datetime64(pd.Timestamp(day)+pd.Timedelta(hours=4),"s")
    h["time"]=seconds(h.OFFERDATE,base)
    h=h.reset_index(drop=True)
    splits=h.groupby(["DUID","DIRECTION"],sort=False).indices
    legs={};missing=[];missing_legs=0;events=[]
    audit.update(ladder_after_gate=0,unmatched_same_day=0,unmatched_carry=0,mirrored_differences=0,
                 invalid_pairs=0,no_dispatch=0,available_pairs=0,unexpected_time=0)
    rows=[]
    for unit in reg.index:
        d=disp.loc[disp.duid.eq(unit)]
        if d.empty:
            audit["no_dispatch"]+=1
            continue
        applied=np.full(288,-10**9,dtype=np.int64)
        periods=d.period.to_numpy().astype(int)-1
        good=d.applied.notna().to_numpy()
        applied[periods[good]]=seconds(d.applied[good],base)
        record={"duid":np.repeat(unit,288),"period":PERIOD+1}
        combined={}
        pair=None
        carry=np.zeros(288,bool)
        carry[periods]=d.bid_day.ne(day).to_numpy()
        record["carry"]=carry
        record["applied_sec"]=np.where(applied==-10**9,np.nan,applied)
        for direction in ["GEN","LOAD"]:
            name=(unit,direction)
            if name not in splits:
                missing.append(name)
                if np.any(~carry[periods]&good):audit["unmatched_same_day"]+=int((~carry[periods]&good).sum())
                audit["unmatched_carry"]+=int((carry[periods]&good).sum())
                continue
            headers=h.iloc[splits[name]]
            ts=headers.time.to_numpy()
            if np.any(np.diff(ts)<=0):raise ValueError(f"non-chronological key {day} {unit}")
            load=direction=="LOAD"
            prefix="l_" if load else "g_"
            if not load:
                pair=headers
            elif pair is None or not np.array_equal(ts,pair.time.to_numpy()):
                raise ValueError(f"unpaired energy submission {day} {unit}")
            else:
                for k in ["PARTICIPANTID","REFERENCE_ID","REBIDEXPLANATION","ENTRYTYPE"]:
                    audit["mirrored_differences"]+=int((headers[k].fillna("").to_numpy()!=pair[k].fillna("").to_numpy()).sum())
            lf=reg.loc[unit,"load_lf" if load else "gen_lf"]
            out,ch,app,bad=leg(kids.pop(name),headers,ts,applied,load,lf,verifies.get(name),check)
            audit["unmatched_same_day"]+=int((bad[periods]&~carry[periods]&good).sum())
            audit["unmatched_carry"]+=int((bad[periods]&carry[periods]&good).sum())
            # The cutoff is 12:30 on D-1, 15.5 hours before this day starts.
            audit["ladder_after_gate"]+=int((ch["ladder"]&(ts>-55800)).sum())
            for k,val in out.items():record[prefix+k]=val
            for k,val in ch.items():combined[prefix+k]=val
            if not load:
                combined["used"]=np.bincount(app[~bad],minlength=len(headers))
        for legname in ["g","l"]:
            if legname+"_valid" not in record:record[legname+"_valid"]=np.zeros(288,bool)
        valid=record["g_valid"]&record["l_valid"]
        audit["available_pairs"]+=int(valid[periods].sum())
        audit["invalid_pairs"]+=int((~valid[periods]).sum())
        audit["unexpected_time"]+=int(((applied>GRID)&valid).sum())
        rows.append(pd.DataFrame(record).iloc[periods])
        if pair is not None:
            f=pair[["DUID","time","ENTRYTYPE","REBID_CATEGORY","PARTICIPANTID","VERSIONNO"]].copy().reset_index(drop=True)
            f.columns=["duid","sec","entry","category","participant","version"]
            f["skeleton"]=[skeleton(t) for t in pair.REBIDEXPLANATION]
            f["mask"]=[grammar(t) for t in pair.REFERENCE_ID]
            f["decision"]=pair.REBID_DECISION_TIME.to_numpy()
            events.append(pd.concat([f,pd.DataFrame(combined)],axis=1))
    if kids: raise ValueError(f"Orphan child {list(kids)[:5]}")
    if check and check["mismatches"]:raise ValueError(str(check))
    audit["no_headers"]=missing
    panel=pd.concat(rows,ignore_index=True)
    ledger=pd.concat(events,ignore_index=True)
    if len(ledger)*2!=len(h):raise ValueError("mirror header count mismatch")
    for c in panel.select_dtypes("float").columns:
        if not c.endswith("_at") and c!="applied_sec":panel[c]=panel[c].astype("float32")
    for c in ["g_cap","l_cap"]:
        aligned=disp.merge(panel[["duid","period",c]],on=["duid","period"],validate="1:1")
        test=aligned[c].notna()
        audit["mismatch_"+c]=int((test&~np.isclose(aligned[c],aligned["avail" if c=="g_cap" else "min_avail"],rtol=0,atol=.001)).sum())
    audit["linked"]=len(ledger)
    audit["intraday"]=int((ledger.entry.eq("REBID")&ledger.sec.between(0,86399)).sum())
    return {"offers":panel,"events":ledger},audit

