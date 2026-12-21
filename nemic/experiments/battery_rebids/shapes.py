"""Clock profiles by DUID and group, plus the pre-event to post-event timeline."""
from __future__ import annotations

import numpy as np
import pandas as pd
from .common import DATA,DAILY,EVIDENCE,STATE,sha,read,dump,code_hash
from .profiles import FIRST,LAST,dates_before,write,ratio
from .storage import measure
from .native import store_frame
from .runner import own

FIELDS="""duid period initial target g_cap g_q300 g_q100 g_q1000 l_q50 l_cap g_t30_q300 g_t30_cap
g_t60_q300 g_t15_q300 gen load eligible withdrawal_ok step soc fcas_share network_complete""".split()
METRICS="""t60 t30 t15 applied available at_100 at_1000 discharge charge bid_50 buy_available release remove
storage enabled applied_frac pre_frac""".split()

def clock_values(x):
    """Create interval sums and distinct denominators before time aggregation."""
    cp=x.eligible
    buy=x.withdrawal_ok
    out=x[["duid","region","day","period","mw","load_mw","normal"]].copy()
    out["slot"]=((out.period-1)//6).astype(int)
    for label,k in [("t60","g_t60_q300"),("t30","g_t30_q300"),("t15","g_t15_q300"),("applied","g_q300"),
                  ("available","g_cap"),("at_100","g_q100"),("at_1000","g_q1000")]:
        out[label]=(x[k]/x.mw).where(cp)
    out["discharge"]=(x.gen*12/x.mw).where(cp)
    out["charge"]=(x.load*12/x.load_mw).where(buy)
    out["bid_50"]=(x.l_q50/x.load_mw).where(buy)
    out["buy_available"]=(x.l_cap/x.load_mw).where(buy)
    out["release"]=x.step.ge(.2-1.e-7).astype(float).where(cp&x.step.notna())
    out["remove"]=x.step.le(-.2+1.e-7).astype(float).where(cp&x.step.notna())
    out["storage"]=x.soc
    out["enabled"]=x.fcas_share
    out["applied_frac"]=ratio(x.g_q300,x.g_cap).where(cp)
    out["pre_frac"]=ratio(x.g_t30_q300,x.g_t30_cap).where(cp)
    return out

def summarise(y,by,keys):
    q=y.groupby(by,observed=True)
    a=q[keys].mean()
    b=q[["applied","t30","bid_50","storage","release"]].count().add_suffix("_n")
    return pd.concat([a,b,q.day.nunique().rename("dates"),q.size().rename("observations")],axis=1).reset_index()

def labels(data):
    return (data.slot.astype(int)*30+240).mod(1440).map(lambda v:f"{v//60:02d}:{v%60:02d}")

def times():
    f=pd.read_parquet(DATA/"statistics.parquet")
    mem=pd.read_parquet(DATA/"membership.parquet")
    assignments=mem[mem.as_at.isin([FIRST,LAST])][["duid","as_at","strategy","soc_usable"]]
    pre,post=[v.set_index("duid") for _,v in assignments.groupby("as_at")]
    clock=[];templates=[]
    m=pd.read_parquet(DATA/"opportunities.parquet")
    first=m[m.onset&m.day.gt(FIRST)&m.region.ne("TAS1")][["region","day","period","end","RRP","episode","p5_30"]]
    first=first.rename(columns={"day":"origin_day","period":"origin_slot","end":"origin_end","RRP":"origin_price","p5_30":"forecast"})
    first["warn"]=first.forecast.gt(300)
    v=first.merge(pd.DataFrame({"offset":np.arange(-60,61,5)}),how="cross")
    v["end"]=v.origin_end+pd.to_timedelta(v.offset,unit="m")
    v=v.merge(m[["region","day","end","period","RRP"]],on=["region","end"],validate="m:1",how="inner")
    timeline=[]
    for d,batch in f[f.day.ge(dates_before(FIRST)[0])].groupby("day"):
        reg=batch[["duid","day","region","mw","load_mw"]].copy()
        reg["normal"]=batch.valid_day&~batch.event_day
        x=pd.read_parquet(DAILY/d.replace("-","")/"replay.parquet",columns=FIELDS).merge(reg,on="duid",validate="m:1")
        if len(x)!=288*len(reg):raise ValueError(("shape coverage",d))
        full=clock_values(x)
        one=full[full.normal]
        g=one.groupby(["duid","region","day","slot"])
        daily=g[METRICS].sum()
        count=g[METRICS].count().add_suffix("_n")
        clock.append(daily.join(count).reset_index())
        if d>=dates_before(LAST,21)[0]:
            z=x[x.period.between(145,204)&x.duid.map(post.strategy).ne("S0")]
            templates.append(z[["day","duid","region","period","mw","g_q300","g_cap","g_t30_q300"]].copy())
        if d>=FIRST:
            r=v[v.day.eq(d)]
            if len(r):
                w=r.merge(full.drop(columns="day"),on=["region","period"],validate="m:m")
                w["strategy"]=w.duid.map(pre.strategy).fillna("S0")
                w["storage"]=w.storage.where(w.duid.map(pre.soc_usable).eq(True))
                timeline.append(w[w.strategy.ne("S0")])
    all_slots=pd.concat(clock,ignore_index=True)
    units=[];groups=[]
    for sample,a,b,ref in [("discovery",dates_before(FIRST)[0],FIRST,pre),("latest",dates_before(LAST)[0],LAST,post),
                           ("retest","2026-10-01",LAST,pre)]:
        s=all_slots[all_slots.day.between(a,b)&all_slots.duid.isin(ref.index)].copy()
        g=s.groupby(["duid","region","slot"])
        z=g.sum(numeric_only=True)
        z["dates"]=g.day.nunique()
        for metric in METRICS:z[metric]=ratio(z[metric],z[metric+"_n"])
        z=z.reset_index()
        z["strategy"]=z.duid.map(ref.strategy)
        z["storage"]=z.storage.where(z.duid.map(ref.soc_usable))
        z["start_clock"]=labels(z)
        z["sample"]=sample
        units.append(z[["sample","duid","region","strategy","slot","start_clock","dates","applied_n","t30_n","bid_50_n",
                        "release_n","storage_n",*METRICS]])
        supported=z[z.strategy.ne("S0")]
        grp=supported.groupby(["strategy","slot"])
        summary=grp[METRICS].mean()
        summary["units"]=grp.duid.nunique()
        summary["release_units"]=grp.release.count()
        summary["storage_units"]=grp.storage.count()
        summary=summary.reset_index()
        summary["sample"]=sample
        summary["start_clock"]=labels(summary)
        groups.append(summary)
    u=pd.concat(units,ignore_index=True)
    if u.duplicated(["sample","duid","slot"]).any():raise ValueError("repeated profile")
    write(u,"duid_half_hours")
    write(pd.concat(groups,ignore_index=True),"group_half_hours")
    s=pd.concat(templates,ignore_index=True)
    s["share"]=s.g_q300/s.mw
    s["earlier"]=s.g_t30_q300/s.mw
    profiles=s.groupby(["duid","region","period"]).agg(days=("day","nunique"),mw=("mw","last"),median_mw=("g_q300","median"),
              mean_mw=("g_q300","mean"),q25_mw=("g_q300",lambda v:v.quantile(.25)),q75_mw=("g_q300",lambda v:v.quantile(.75)),
              median_available=("g_cap","median"),median_share=("share","median"),median_earlier=("earlier","median")).reset_index()
    profiles["interval_end"]=((profiles.period*5+240)%1440).map(lambda v:f"{v//60:02d}:{v%60:02d}")
    profiles["strategy"]=profiles.duid.map(post.strategy)
    profiles["begin"]=dates_before(LAST,21)[0];profiles["through"]=LAST
    if not profiles.days.eq(21).all() or len(profiles)!=post.strategy.ne("S0").sum()*60:raise ValueError("reference clock history")
    write(profiles,"evening_reference")
    t=pd.concat(timeline,ignore_index=True)
    if t.duplicated(["episode","duid","offset"]).any():raise ValueError("repeated onset")
    # Equal DUID weights for a given episode. Give each event one vote across episodes.
    t["units"]=1
    c=t.groupby(["origin_day","region","episode","warn","offset","strategy"],as_index=False)
    detailed=c.agg(**{k:(k,"mean") for k in METRICS+["RRP"]},units=("duid","size"),usable=("applied","count"),matched=("release","count"))
    write(detailed,"event_path_cells")
    out=[]
    for key,w in [("all",t),*list(t.groupby("strategy"))]:
        for regime,q in [("all",w),("warned",w[w.warn]),("unwarned",w[~w.warn])]:
            if not len(q):continue
            av=q.groupby(["episode","offset"])[METRICS+["RRP"]].mean().reset_index()
            a=av.groupby("offset")[METRICS+["RRP"]].mean()
            a["episodes"]=av.groupby("offset").episode.nunique()
            a["eligible_episodes"]=av.groupby("offset").applied.count()
            a["covered_units"]=q[q.applied.notna()].groupby("offset").duid.nunique()
            a["unit_bars"]=q.groupby("offset").applied.count()
            a["eligible_for_release"]=q.groupby("offset").release.count()
            out.append(a.reset_index().assign(strategy=key,warning=regime))
    write(pd.concat(out,ignore_index=True),"event_paths")
    return len(u),len(t),len(profiles)

def run():
    with own("shapes"):
        measure(35_000_000,"shape tables")
        n=times()
        print("Profiles, path observations and clock references",n,measure(stage="shapes complete")["bytes"])

if __name__=="__main__":run()
