"""Aggregate accepted paths with both endpoint and all-version screens."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,DAILY,STATE,dates,sha,read,code_hash
from .profiles import FIRST,LAST,dates_before,write
from .crossing import PATH,LOG
from .runner import own
from .storage import measure

def metrics(z):
    r=z[z.through]
    up=r[r.release]
    w=z[z.release]
    a=dict(units=z.duid.nunique(),dates=z.day.nunique(),matched=len(z),released=len(w),rate=z.release.mean(),
           through=len(r),excluded=len(z)-len(r),clean_released=len(up),clean_rate=r.release.mean(),
           prior_share=r.prior.sum()/r.cap.sum() if len(r) else np.nan,
           final_share=r.final.sum()/r.cap.sum() if len(r) else np.nan,
           share_change=r.delta.sum()/r.cap.sum() if len(r) else np.nan,
           raised=r.delta.clip(lower=0).sum(),removed=(-r.delta.clip(upper=0)).sum(),
           cap_observations=r.cap.sum(),prior_volume=r.prior.sum(),final_volume=r.final.sum(),
           reversed=int(r.withdrawn.sum()),reopened=int(up.reopened.sum()),
           ever=int(r.ever.sum()),reversal_fraction=r.withdrawn.sum()/r.ever.sum() if r.ever.any() else np.nan,
           first_seconds=up.first_lead.median(),version_seconds=up.applied_lead.median(),
           later_update=int(up.lead.gt(up.applied_lead).sum()),added_mw=up.delta.mean(),
           lead_p10=up.lead.quantile(.10),lead_p25=up.lead.quantile(.25),lead_p50=up.lead.median(),
           lead_p75=up.lead.quantile(.75),lead_p90=up.lead.quantile(.90))
    for k in [60,120,300,600,900]:
        a["last_"+str(k)]=up.lead.le(k).mean()
    return a

def analyse():
    fp=code_hash("crossing","native","offers","features")
    raw=pd.read_parquet(DATA/"statistics.parquet",columns=["duid","day","region","valid_day","event_day","t30_n","t30_down"])
    labels=pd.read_parquet(DATA/"membership.parquet",columns=["duid","as_at","strategy"])
    obs=pd.read_parquet(DATA/"opportunities.parquet",columns=["day","period","region","onset","p5_30","RRP"])
    compressed=[]
    for dt in dates():
        key=dt.strftime("%Y%m%d")
        ledger=read(LOG/(key+".json"))
        sig=ledger["sig"];p=PATH/(key+".parquet")
        if (sig["code"]!=fp or sha(p)!=ledger["hash"] or sig["comparison"]!=sha(DAILY/key/"replay.parquet") or
            sig["source"]!=read(STATE/"offers"/(key+".json"))["audit"]["offers"]["sha256"]):
            raise ValueError(("path signature",key))
        a=pd.read_parquet(p)
        if a.duplicated(["duid","period"]).any() or len(a)!=ledger["rows"]:raise ValueError(("incomplete",key))
        version=pd.read_parquet(DAILY/key/"replay.parquet",columns=["duid","period","g_t30_q300","g_q300"])
        a=a.merge(version,on=["duid","period"],how="left",validate="1:1").rename(
            columns={"g_t30_q300":"prior","g_q300":"final"})
        for column in ["prior","final","delta","cap"]:
            a[column]=a[column].astype(float)
        if (not np.allclose(a.final-a.prior,a.delta,rtol=0,atol=.00035)
                or a.cap.le(0).any() or a[["prior","final"]].max(axis=1).gt(a.cap+.0002).any()):
            raise ValueError(("inconsistent matched volumes",key))
        a["day"]=str(dt)
        compressed.append(a)
    f=pd.concat(compressed,ignore_index=True)
    f=f.merge(raw,on=["day","duid"],validate="m:1")
    f=f.merge(obs,on=["day","region","period"],validate="m:1")
    r=f.loc[f.period.between(145,204)&f.eligible]
    got=r.groupby(["day","duid"]).release.agg(["size","sum"])
    x=raw.set_index(["day","duid"]).join(got).fillna({"size":0,"sum":0})
    if not x.t30_down.eq(x["sum"]).all() or x.t30_n.lt(x["size"]).any():raise ValueError("bad reconstruction")
    x["carried"]=x.t30_n-x["size"]
    r=r[r.valid_day&~r.event_day]
    primary=labels[labels.as_at.eq(FIRST)].set_index("duid").strategy
    latest=labels[labels.as_at.eq(LAST)].set_index("duid").strategy
    tail=f[f.spike&f.eligible&f.day.gt(FIRST)]
    masks=[
        ("discovery",r[r.day.between(*dates_before(FIRST))],primary),
        ("latest",r[r.day.between(*dates_before(LAST))],latest),
        ("retest",r[r.day.gt(FIRST)],primary),
        ("spike",tail,primary),("unwarned",tail[tail.onset&tail.p5_30.le(300)],primary),
        ("severe",tail[tail.RRP.gt(1000)],primary)]
    groups=[];units=[];dist=[]
    for window,a,ref in masks:
        a=a.assign(strategy=a.duid.map(ref).fillna("S0"))
        a=a.loc[a.strategy.ne("S0")]
        for s,b in a.groupby("strategy"):
            groups.append(dict(sample=window,strategy=s,**metrics(b)))
            v=b[b.through&b.release]
            bins=np.arange(0,1801,30)
            counts=np.histogram(v.lead,bins=bins)[0]
            for lower,n in zip(bins[:-1],counts):
                dist.append(dict(sample=window,strategy=s,sec_from=int(lower),sec_to=int(lower+30),
                       releases=int(n),total=len(v),fraction=n/len(v) if len(v) else np.nan))
        for uid,b in a.groupby("duid"):
            units.append(dict(sample=window,strategy=ref.at[uid],duid=uid,region=b.region.iloc[0],**metrics(b)))
    y=pd.DataFrame(groups)
    write(y,"release_summary")
    write(pd.DataFrame(units),"release_units")
    write(pd.DataFrame(dist),"release_distribution")
    write(x[x.carried.gt(0)].reset_index(),"release_carried")
    print("Release checks",int(x.carried.sum()),int(x["sum"].sum()),len(f),flush=True)
    print(y[y["sample"].isin(["latest","retest"])][["sample","strategy","matched","released","excluded","clean_rate","reversed",
             "reopened","first_seconds","lead_p50","version_seconds","last_300"]].round(3).to_string(index=False))

def run():
    with own("release"):
        measure(11_000_000,"release summaries")
        analyse()
        print("Usage",measure(stage="release summary done")["bytes"])
if __name__=="__main__":run()
