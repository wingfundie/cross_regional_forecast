"""Does a historical label improve a later directional offer estimate?

These are historical lookups with public-vintage prices, never live forecasts.
The private T-minus stack is a separately labelled diagnostic only.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,DAILY,STATE,guard,read,dump,sha,code_hash
from .profiles import write,FIRST,dates_before,ratio
from .native import store_frame
from .runner import own

CAL_FIRST="2026-10-03"
TEST_FIRST="2026-10-15"
TEST_LAST="2026-11-30"
PRICES={"D1":"pd_rrp","T30":"p5_30","T15":"p5_15"}
BANDS=[0.,60.,120.,300.]
POINTS=["lag_two_days","region_clock","group_clock","unit_clock","D1_region","D1_group","D1_unit",
        "T30_region","T30_group","T30_unit","T15_region","T15_group","T15_unit","private_T30"]

def extract():
    p=DATA/"evening.parquet"
    status=STATE/"evening.json"
    sig=dict(code=code_hash("transfer"),inputs={k:sha(DATA/f"{k}.parquet") for k in ["statistics","membership","opportunities"]})
    old=read(status,{})
    if old.get("sig")==sig and p.exists() and sha(p)==old["sha256"]:return pd.read_parquet(p)
    m=pd.read_parquet(DATA/"opportunities.parquet")
    m=m[m.day.le(TEST_LAST)&m.evening&m.region.ne("TAS1")]
    if m[list(PRICES.values())].isna().any().any():raise ValueError("incomplete forecast vintages")
    units=pd.read_parquet(DATA/"membership.parquet")
    units=units[units.as_at.eq(FIRST)&units.classifiable].set_index("duid").strategy
    roster=pd.read_parquet(DATA/"statistics.parquet",columns=["duid","day","region","mw","valid_day","event_day"])
    roster=roster[roster.duid.isin(units.index)&roster.day.le(TEST_LAST)].copy()
    roster["strategy"]=roster.duid.map(units)
    rows=[]
    for d,v in roster.groupby("day"):
        cols=["duid","period","g_q300","g_t30_q300","g_cap","step","eligible"]
        a=pd.read_parquet(DAILY/d.replace("-","")/"replay.parquet",columns=cols)
        a=a[a.period.between(145,204)&a.duid.isin(units.index)].copy()
        a=a.merge(v[["duid","region","mw","valid_day","event_day","strategy"]],on="duid",validate="m:1")
        j=m.loc[m.day.eq(d),["region","period","hour","day","RRP","season",*PRICES.values()]]
        a=a.merge(j,on=["region","period"],validate="m:1")
        if len(a)!=60*len(v):raise ValueError("evening panel incomplete")
        for col,term in [("y","g_q300"),("prior","g_t30_q300"),("cap","g_cap")]:
            a[col]=(a[term]/a.mw).astype(np.float32)
        a=a.drop(columns=["g_q300","g_t30_q300","g_cap"])
        rows.append(a)
    table=pd.concat(rows,ignore_index=True)
    for c in ["duid","day","region","strategy","season"]:table[c]=table[c].astype("category")
    store_frame(table,p)
    dump(status,dict(sig=sig,sha256=sha(p)))
    return table

def lookups(source,q,keys,omit_self=False,fallback=None,weight=0):
    """Back off sparse price cells to the clock profile. Peers can exclude own records."""
    s=source.groupby(keys,observed=True).y.agg(["sum","count"])
    def ix(keys):return pd.MultiIndex.from_frame(q[keys])
    v=s.reindex(ix(keys)).fillna(0).to_numpy()
    if omit_self:
        cols=keys+["duid"]
        own=source.groupby(cols,observed=True).y.agg(["sum","count"])
        v-=own.reindex(ix(cols)).fillna(0).to_numpy()
    if fallback is None:fallback=np.full(len(q),np.nan)
    den=v[:,1]+weight
    numer=v[:,0]+weight*np.nan_to_num(fallback)
    return np.divide(numer,den,out=np.array(fallback,dtype=float),where=den>0)

def issue(a):
    f=a.copy()
    f["day"]=f.day.astype(str)
    f["weekend"]=pd.to_datetime(f.day).dt.dayofweek.ge(5)
    for label,k in PRICES.items():f[label]=np.digitize(f[k],BANDS,right=True).astype("int8")
    f["segment"]=np.select([f.hour.lt(18),f.hour.lt(20)],["16–18","18–20"],default="20–21")
    train=f[f.day.between(*dates_before(FIRST))&~f.event_day&f.valid_day]
    q=f[f.day.between(CAL_FIRST,TEST_LAST)].copy().reset_index(drop=True)
    if train.day.max()>=q.day.min():raise AssertionError("fit/test overlap")
    q["source_day"]=(pd.to_datetime(q.day)-pd.Timedelta(days=2)).dt.strftime("%Y-%m-%d")
    base=f[["duid","day","period","y"]].rename(columns={"day":"source_day","y":"lag_two_days"})
    q=q.merge(base,on=["duid","source_day","period"],how="left",validate="1:1")
    q["private_T30"]=q.prior
    q=q[q.lag_two_days.notna()].reset_index(drop=True)
    for label,entity in [("region","region"),("group","strategy"),("unit","duid")]:
        keys=[entity,"period","weekend"]
        omit=entity!="duid"
        fallback=lookups(train,q,[entity,"period"],omit_self=omit)
        if np.isnan(fallback).any():
            # A singleton cannot support a cross-unit estimate. Fall back to
            # the regional peer estimate, never to this unit's own history.
            alt=lookups(train,q,["region","period"],omit_self=True)
            fallback=np.where(np.isfinite(fallback),fallback,alt)
        pred=lookups(train,q,keys,omit_self=omit,fallback=fallback,weight=4)
        q[label+"_clock"]=pred
        for lead in PRICES:
            q[lead+"_"+label]=lookups(train,q,[entity,"period",lead],omit_self=omit,fallback=pred,weight=10)
    ready=q[POINTS[:-1]].notna().all(axis=1)
    if not ready.all():raise ValueError(("unscored public comparisons",int((~ready).sum())))
    return q

def score(q):
    """Target is MW at or below AUD 300 divided by registered export MW."""
    out=[];daily=[];preds=[];rng=np.random.default_rng(817)
    pool=q[q.day.ge(TEST_FIRST)]
    cal=q[q.day.lt(TEST_FIRST)]
    for name in POINTS:
        private=name=="private_T30"
        data=pool[pool[name].notna()].copy()
        an=cal[cal[name].notna()]
        residual=np.abs(an[name]-an.y)
        q80=np.quantile(residual,.80,method="higher")
        data["err"]=data[name]-data.y
        data["own"]=np.abs(data.unit_clock-data.y)
        data["lagerr"]=np.abs(data.lag_two_days-data.y)
        data["regerr"]=np.abs(data.region_clock-data.y)
        data["abs"]=data.err.abs()
        data["sq"]=data.err**2
        data["hit"]=data[name].ge(.50)&data.y.ge(.50)
        data["fp"]=data[name].ge(.50)&data.y.lt(.50)
        data["fn"]=data[name].lt(.50)&data.y.ge(.50)
        data["inside"]=data["abs"].le(q80+1.e-8)
        data["width"]=data[name]+q80-(data[name]-q80).clip(lower=0)
        data["mw_error"]=data["abs"]*data.mw
        for cat,keys in [("whole",[]),("period",["segment"]),("region",["region"]),("strategy",["strategy"]),
                         ("event day",["event_day"]),("tail",["tail"]),("month",["month"])]:
            if cat=="tail":data["tail"]=data.RRP.gt(300)
            if cat=="month":data["month"]=data.day.str[:7]
            if not keys:group=[("all",data)]
            else:group=data.groupby(keys[0],observed=True)
            for val,x in group:
                err=x["abs"].mean();tp=x.hit.sum();fp=x.fp.sum();fn=x.fn.sum()
                a=x.groupby("day",observed=True)[["own","abs","regerr"]].sum()
                low=high=np.nan
                if cat=="whole":
                    draws=rng.integers(0,len(a),size=(3000,len(a)))
                    br=1-a["abs"].to_numpy()[draws].sum(axis=1)/a.own.to_numpy()[draws].sum(axis=1)
                    low,high=np.quantile(br,[.025,.975])
                def skill(col):return 1-err/x[col].mean() if x[col].mean()>0 else np.nan
                out.append(dict(model=name,public_archive=not private,cut=cat,slice=str(val),rows=len(x),days=len(a),
                    units=x.duid.nunique(),mae=err,rmse=np.sqrt(x.sq.mean()),bias=x.err.mean(),mw_mae=x.mw_error.mean(),
                    skill_lag=skill("lagerr"),skill_region=skill("regerr"),skill_unit=skill("own"),unit_low=low,unit_high=high,
                    p80_radius=q80,coverage=x.inside.mean(),width=x.width.mean(),true_hit=tp,false_alert=fp,miss=fn,
                    recall=tp/(tp+fn) if tp+fn else np.nan,precision=tp/(tp+fp) if tp+fp else np.nan))
        agg=data.groupby("day",observed=True).agg(rows=("y","size"),mae=("abs","mean"),actual=("y","mean"),predicted=(name,"mean"),
                                    hits=("hit","sum"),false_alerts=("fp","sum"),misses=("fn","sum")).reset_index()
        daily.append(agg.assign(model=name))
    return pd.DataFrame(out),pd.concat(daily,ignore_index=True)

def price_warnings():
    m=pd.read_parquet(DATA/"opportunities.parquet")
    u=m[m.full_p5&m.day.ge("2026-10-01")&m.region.ne("TAS1")]
    rows=[]
    for name,key in {"D1":"pd_rrp","T30":"p5_30","T15":"p5_15","T5":"p5_5"}.items():
        for threshold,flag in [(300,"onset"),(1000,"onset_1000")]:
            for r,v in [("mainland",u),*list(u.groupby("region"))]:
                v=v[v[key].notna()]
                a=v.RRP.gt(threshold);p=v[key].gt(threshold)
                n=(a&p).sum();early=(v[flag]&p).sum()
                rows.append(dict(signal=name,threshold=threshold,region=r,intervals=len(v),actual=int(a.sum()),alerts=int(p.sum()),
                             hits=int(n),false_alerts=int((~a&p).sum()),misses=int((a&~p).sum()),recall=n/a.sum() if a.any() else np.nan,
                             precision=n/p.sum() if p.any() else np.nan,onsets=int(v[flag].sum()),warned_onsets=int(early)))
    write(pd.DataFrame(rows),"public_warning_accuracy")

def run():
    guard(260_000_000,"holdout lookups")
    price_warnings()
    q=issue(extract())
    out,daily=score(q)
    write(out,"offer_transfer")
    write(daily,"offer_transfer_daily")
    q=q[q.day.ge(TEST_FIRST)].copy()
    q["add"]=(q.step>=.20-1e-7).astype(float).where(q.step.notna()&q.eligible)
    r=q.groupby(["strategy","T30"],observed=True).agg(rows=("duid","size"),units=("duid","nunique"),dates=("day","nunique"),
        release_n=("add","count"),release=("add","mean"),pre=("prior","mean"),applied=("y","mean"),cap=("cap","mean"),
        p5=("p5_30","median"),realized=("RRP","median")).reset_index()
    write(r,"warning_response")
    print(out[out.cut.eq("whole")][["model","rows","mae","skill_unit","coverage","precision","recall"]].round(4).to_string(index=False))
    print("lookup bytes",guard(stage="transfer done"))

if __name__=="__main__":
    with own("transfer"):run()
