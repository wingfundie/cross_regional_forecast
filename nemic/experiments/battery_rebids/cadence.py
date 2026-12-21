"""Submission evidence with circular time, common-day controls and text ablations."""
from __future__ import annotations
import random,re,sys
from collections import Counter,defaultdict
import numpy as np
import pandas as pd
from numba import njit
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score,normalized_mutual_info_score,adjusted_mutual_info_score
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfTransformer
from .common import DATA,STATE,DAILY,dump,guard,sha,read,code_hash
from .native import store_frame
from .profiles import FIRST,LAST,dates_before,write,window_digest
from .runner import own

# Independent comparison labels, never used to create a feature or select a cut.
# Author-marked confirmed only, Table B12 in Eschenbaum (2026).
REFERENCE={
    "AGL":"BHB1 LDBESS1 DALNTH1 TIB1","Energy Vault":"NESBESS1 NESBESS2",
    "Fluence":"CAPBES1 MLB01 ORABESS1 QBYNB1 WTAHB1 BRNDBES1 ULPBESS1 HBESS1 LVES1 RANGEB1 TRGBESS1",
    "Tesla":"WALGRV1 BBATTERY1 WDBESS1 WDBESS2 HPR1 LBB1 VBB1","Wärtsilä":"ERB01 BUNGAMB1",
    "Doosan":"WANDB1 TB2B1","Habitat":"MANNUMB1","Ubi":"PIBESS1"}
EXTERNAL={unit:provider for provider,units in REFERENCE.items() for unit in units.split()}
SHIFTS=np.array([0,-28,-21,-14,-7,7,14,21,28],dtype=np.int32)

def concentration(hist):
    t=np.arange(300)*2*np.pi/300
    a=hist@np.exp(1j*t)/np.maximum(hist.sum(axis=1),1)
    return np.angle(a)%(2*np.pi)*300/(2*np.pi),np.abs(a)

def circular_dist(hist):
    """1-Wasserstein distance on a ring with a one-second arc cost."""
    mass=hist/np.maximum(hist.sum(axis=1,keepdims=True),1)
    cdf=mass.cumsum(axis=1)
    delta=cdf[:,None,:]-cdf[None,:,:]
    return np.abs(delta-np.median(delta,axis=-1,keepdims=True)).sum(axis=-1)

@njit(cache=True)
def coincidence(seconds,pointers,valid,shifts,window=3):
    """Greedy one-to-one matching on a sorted line. Adjacent pairs cannot double count."""
    n,d=valid.shape
    num=np.zeros((len(shifts),n,n),np.int64)
    count=np.zeros_like(num)
    days=np.zeros_like(num)
    for a in range(n):
        for b in range(a+1,n):
            for si in range(len(shifts)):
                diff=shifts[si]
                for t in range(max(0,-diff),min(d,d-diff)):
                    u=t+diff
                    if not (valid[a,t] and valid[b,u]):continue
                    days[si,a,b]+=1
                    i,i2=pointers[a,t],pointers[a,t+1]
                    j,j2=pointers[b,u],pointers[b,u+1]
                    count[si,a,b]+=(i2-i)+(j2-j)
                    hits=0
                    while i<i2 and j<j2:
                        q=seconds[i]-seconds[j]
                        if q>window:j+=1
                        elif q< -window:i+=1
                        else:
                            hits+=1;i+=1;j+=1
                    num[si,a,b]+=2*hits
    return num+num.transpose(0,2,1),count+count.transpose(0,2,1),days+days.transpose(0,2,1)

def residual_panel(panel,start,roster,mkt,f,units):
    """Inputs for same-state comparisons equally observed for all members of a pair."""
    use=["duid","period","g_cap","step","eligible","soc","soc30"]
    a=pd.read_parquet(panel,columns=use)
    a=a[a.duid.isin(units)&a.eligible&a.step.notna()]
    if a.empty:return None
    a=a.merge(roster[["duid","mw","region"]],on="duid",validate="m:1")
    px=mkt[["period","region","p5_30","p5_0","resid_30","resid_0","pd_rrp","full_p5"]]
    a=a.merge(px,on=["period","region"],validate="m:1")
    a=a[a.full_p5&a.p5_30.notna()&a.p5_0.notna()&a.resid_30.notna()&a.resid_0.notna()]
    if a.empty:return None
    a["time"]=start*288+a.period-1
    a["value"]=a.step*a.g_cap/a.mw
    a["cap"]=a.g_cap/a.mw
    a["prior"]=a.soc30.fillna(.50)
    a["ds"]=(a.soc-a.soc30).fillna(0)
    a["unknown"]=(a.soc.isna()|a.soc30.isna()).astype(float)
    a["load"]=a.resid_30/1000
    a["rev"]=(a.resid_0-a.resid_30)/100
    for k in ["p5_30","p5_0","pd_rrp"]:a[k]=np.arcsinh(a[k]/100.)
    a["pos"]=a.p5_0-a.p5_30
    a["abs_rev"]=a.pos.abs()
    a["unit"]=a.duid.map(units)
    cols=["unit","time","value","pd_rrp","p5_30","p5_0","load","rev","abs_rev","cap","prior","ds","unknown"]
    return a[cols].to_numpy(dtype=np.float32)

def residual_correlation(parts,n,d):
    """Demean by unit x clock slot. Fit a ridge on within-slot changes for each unit."""
    z=np.concatenate(parts)
    raw=np.full((n,d*288),np.nan,dtype=np.float32)
    resid=raw.copy()
    for unit in range(n):
        f=z[z[:,0]==unit]
        if len(f)<576:continue
        t=f[:,1].astype(int);p=t%288
        v=f[:,2:].astype(float)
        raw[unit,t]=v[:,0]
        means=np.zeros((288,v.shape[1]))
        np.add.at(means,p,v)
        v-=means[p]/np.bincount(p,minlength=288)[p,None]
        x=v[:,1:]
        x/=np.maximum(x.std(0),.01)
        y=v[:,0]
        beta=np.linalg.solve(x.T@x+20*np.eye(x.shape[1]),x.T@y)
        resid[unit,t]=y-x@beta
    def corr(a):
        ok=np.isfinite(a).astype(float)
        x=np.nan_to_num(a.astype(float));n=ok@ok.T
        sx=x@ok.T
        ss=(x*x)@ok.T-sx**2/np.maximum(n,1)
        den=np.sqrt(np.maximum(0,ss*ss.T))
        cov=x@x.T-sx*sx.T/np.maximum(n,1)
        out=np.divide(cov,den,out=np.full_like(den,np.nan),where=(n>=576)&(den>1e-8))
        return out,n
    return corr(raw)[0],*corr(resid)

def entropy(c):
    a=np.asarray(list(c.values()),float)
    if len(a)==0:return np.nan
    p=a/a.sum()
    return -np.sum(p*np.log(p))

def cosine(counters):
    m=DictVectorizer().fit_transform(counters)
    u=TfidfTransformer(sublinear_tf=True).fit_transform(m)
    return (u@u.T).toarray()

def safe_templates(sk,censored):
    """Discard terms that expose specific assets and participants. No raw text is exported."""
    tokens=[w for w in sk.split() if w not in censored and len(w)<30]
    return " ".join(tokens)[:180] or "BLANK"

def compile_window(data,end,market):
    days=sorted(data.day.unique())
    units=sorted(data.duid.unique())
    idx={u:i for i,u in enumerate(units)}
    n=len(units);d=len(days)
    open_day=np.zeros((n,d),bool)
    stamps={};daily=[];parts=[]
    text=[Counter() for i in units];grammar=[Counter() for i in units]
    hist=np.zeros((n,300),int)
    drop=set(re.sub("[^A-Z]","",s.upper()) for s in list(data.duid.unique())+list(data.participant.unique())+list(data.station.unique()) if isinstance(s,str))
    mat=market[market.day.isin(days)]
    for j,day in enumerate(days):
        roster=data[data.day.eq(day)&data.valid_day&~data.event_day]
        open_day[[idx[u] for u in roster.duid],j]=True
        base=DAILY/day.replace("-","")
        e=pd.read_parquet(base/"events.parquet",columns=["duid","sec","entry","skeleton","mask","used"])
        e=e[e.entry.eq("REBID")&e.sec.between(0,86399)&e.duid.isin(roster.duid)]
        for u,block in e.groupby("duid"):
            i=idx[u];t=np.sort(block.sec.to_numpy(dtype=np.int32))
            stamps[i,j]=t
            h=np.bincount(t%300,minlength=300)
            hist[i]+=h
            reasons=Counter()
            for k,v in Counter(block.skeleton.fillna("")).items():
                reasons[safe_templates(k,drop)]+=v
            text[i].update(reasons)
            masks=Counter(block["mask"].fillna("missing"));grammar[i].update(masks)
            ang,amp=concentration(h[None,:])
            daily.append(dict(duid=u,day=day,count=len(t),modal=int(h.argmax()),angle=ang[0],amp=amp[0],h=entropy(reasons),
                              top=reasons.most_common(1)[0][0],grammar=masks.most_common(1)[0][0],applied=int(block.used.gt(0).sum())))
        if day<"2026-12-01":
            arr=residual_panel(base/"replay.parquet",j,roster,mat[mat.day.eq(day)],data,idx)
            if arr is not None:parts.append(arr)
        if (j+1)%15==0:print(end,"clock",j+1,flush=True)
    df=pd.DataFrame(daily)
    report=DATA/f"clock_daily_{end}.parquet"
    store_frame(df,report)
    meta=pd.DataFrame(index=pd.Index(units,name="duid"))
    meta["days"]=open_day.sum(1)
    meta["messages"]=hist.sum(1)
    meta["days_with_messages"]=df.groupby("duid").size().reindex(units,fill_value=0)
    meta["modal_second"]=hist.argmax(1)
    meta["phase"],meta["concentration"]=concentration(hist)
    meta["mode_share"]=hist.max(axis=1)/np.maximum(hist.sum(axis=1),1)
    meta["text_entropy"]=[entropy(c) for c in text]
    meta["top_share"]=[sum(k for _,k in c.most_common(5))/max(sum(c.values()),1) for c in text]
    meta["ref_format"]=[c.most_common(1)[0][0] if c else "" for c in grammar]
    meta["min_support"]=meta.days.ge(21)&meta.messages.ge(150)&meta.days_with_messages.ge(15)
    meta["rate"]=meta.messages/meta.days.clip(lower=1)
    meta.loc[meta.messages.eq(0),["phase","modal_second","concentration","mode_share","top_share"]]=np.nan
    # Restrict to support before fitting text weights or building the graph.
    use=np.flatnonzero(meta.min_support)
    active=meta.index[use]
    pointers=np.zeros((len(use),d+1),np.int64)
    chunks=[];total=0
    for k,i in enumerate(use):
        for j in range(d):
            pointers[k,j]=total
            if (i,j) in stamps:
                a=stamps[i,j];chunks.append(a);total+=len(a)
        pointers[k,d]=total
    num,count,overlap=coincidence(np.concatenate(chunks),pointers,open_day[use],SHIFTS)
    observed=num[0]/np.maximum(count[0],1)
    control=num[1:].sum(axis=0)/np.maximum(count[1:].sum(axis=0),1)
    raw,corr,common=residual_correlation(parts,n,d)
    ct=cosine([dict(text[i].most_common(8)) for i in use])
    cm=cosine([dict(grammar[i]) for i in use])
    dist=circular_dist(hist[use])
    j,k=np.triu_indices(len(use),1)
    p=pd.DataFrame(dict(left=active[j],right=active[k],co_days=overlap[0,j,k],co_pairs=num[0,j,k]//2,
                        coincidence=observed[j,k],shift_null=control[j,k],excess=(observed-control)[j,k],
                        phase_w1=dist[j,k],templates=ct[j,k],format=cm[j,k],
                        raw_correlation=raw[use[j],use[k]],resid_correlation=corr[use[j],use[k]],
                        shared_intervals=common[use[j],use[k]].astype(int)))
    reference=data.drop_duplicates("duid",keep="last").set_index("duid")
    p["same_region"]=p.left.map(reference.region)==p.right.map(reference.region)
    p["same_participant"]=p.left.map(reference.participant)==p.right.map(reference.participant)
    p["same_station"]=p.left.map(reference.station)==p.right.map(reference.station)
    p["support"]=p.co_days.ge(14)
    z=pd.DataFrame(hist,index=units,columns=[str(c) for c in range(300)]).rename_axis("duid").reset_index()
    store_frame(z,DATA/f"phase_{end}.parquet")
    return meta,p

def evidence(data,end,market):
    lo,hi=dates_before(end)
    sig=dict(code=code_hash("cadence","profiles"),stats=window_digest(data,end),market=sha(DATA/"opportunities.parquet"))
    src=data[data.day.between(lo,hi)]
    sig["days"]={day:read(STATE/"features"/(day.replace("-","")+".json"))["outputs"]["replay.parquet"] for day in src.day.unique()}
    names=[DATA/f"clock_{end}.parquet",DATA/f"pairs_{end}.parquet",DATA/f"phase_{end}.parquet",DATA/f"clock_daily_{end}.parquet"]
    status=STATE/f"clock_{end}.json"
    prev=read(status,{})
    if prev.get("sig")==sig and all(p.exists() and prev["file"][p.name]==sha(p) for p in names):
        return pd.read_parquet(names[0]).set_index("duid"),pd.read_parquet(names[1])
    meta,p=compile_window(src,end,market)
    store_frame(meta.reset_index(),names[0]);store_frame(p,names[1])
    dump(status,dict(sig=sig,file={p.name:sha(p) for p in names}))
    return meta,p

if __name__=="__main__":
    with own("cadence"):
        f=pd.read_parquet(DATA/"statistics.parquet")
        m=pd.read_parquet(DATA/"opportunities.parquet")
        for date in [FIRST,LAST]:
            guard(20_000_000,"cadence")
            v,p=evidence(f,date,m)
            print(date,v.min_support.sum(),p[['coincidence','shift_null','phase_w1','templates']].describe().round(3).to_string(),flush=True)
        guard(stage="cadence done")
