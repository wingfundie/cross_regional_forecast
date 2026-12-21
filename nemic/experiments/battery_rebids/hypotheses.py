"""Do ordinary behaviour labels persist and do high-retention units outperform?"""
from __future__ import annotations

import numpy as np
import pandas as pd
from .common import DATA,EVIDENCE
from .storage import measure
from .profiles import FIRST,LAST,write,aggregate,routine_rows
from .replay import compare_groups
from .runner import own

def persistence(stat,labels):
    """Re-measure groups on the next 81 days without changing any assignments."""
    s=stat[stat.day.gt(FIRST)]
    result=aggregate(s,LAST,days=s.day.nunique()).join(labels[["strategy","confidence"]],how="inner")
    result=result[result.strategy.ne("S0")].copy()
    write(result.reset_index(),"assignment_retest_units")
    metrics=["normal_days","cycles","fcas_intensity","peak_cheap","t30_cheap","t30_release","t30_remove","high_cheap",
             "hold_60","peak_full","solar_fraction","evening_fraction","load50_rated","load_release","rebids_day","cap_change"]
    out=[]
    for name,g in [("all classified",result),("still supported",result[result.classifiable]),("stable assignments",result[result.confidence.eq("stable")])]:
        for key,d in g.groupby("strategy"):
            r=dict(sample=name,strategy=key,units=len(d),still_supported=int(d.classifiable.sum()),mw=d.mw.sum())
            for col in metrics:
                a=d[col].dropna()
                if len(a):
                    r[col]=a.median()
                    r[col+"_n"]=len(a)
                    r[col+"_q1"]=a.quantile(.25);r[col+"_q3"]=a.quantile(.75)
            out.append(r)
    write(pd.DataFrame(out),"assignment_retest")

def tilt_tests(stat,labels):
    """Score ex-ante upper/lower index bands. Match ordinary income separately."""
    f=labels[labels.classifiable].copy()
    f["band"]=np.select([f.retention_rank.ge(2/3),f.retention_rank.le(1/3),f.retention_rank.isna()],["upper","lower","unknown"],default="middle")
    row=[]
    for name,d in f.groupby("band"):
        row.append(dict(band=name,units=len(d),mw=d.mw.sum(),duids=" ".join(sorted(d.index)),
                        **{r:int(d.region.eq(r).sum()) for r in sorted(f.region.unique())}))
    write(pd.DataFrame(row),"retention_coverage")
    ids=f[f.band.isin(["upper","lower"])].index
    s=stat[stat.duid.isin(ids)&stat.day.gt(FIRST)].copy()
    s["band"]=s.duid.map(f.band)
    s["cash_rate"]=s.cash/s.mw
    s["combined_rate"]=(s.cash+s.fcas_cash)/s.mw
    s["fcas_rate"]=s.fcas_cash/s.mw
    s["ordinary_release"]=s.t30_down/s.t30_n.replace(0,np.nan)
    s["daily_cheap"]=s.peak_cheap/s.peak_base.replace(0,np.nan)
    s["pre_cheap"]=s.t30_cheap/s.t30_cap.replace(0,np.nan)
    s["duration"]=pd.cut(s.hours,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    out=[];cells=[]
    metrics=["cycles","cash_rate","combined_rate","fcas_rate","ordinary_release","daily_cheap","pre_cheap"]
    for name,mask in [("ordinary",~s.event_day),("active ordinary",~s.event_day&s.valid_day),
                      ("event days",s.event_day),("overall",s.day.gt(FIRST))]:
        for exact in [False,True]:
            a,b=compare_groups(s[mask],["region","day"]+(["duration"] if exact else []),metrics,
                               name+("_duration" if exact else ""),col="band",ref="lower")
            out.append(a);cells.append(b)
    u=pd.read_parquet(DATA/"tails.parquet")
    u=u[u.holdout&u.duid.isin(ids)].copy()
    u["band"]=u.duid.map(f.band)
    u["soc_clean"]=u.soc.where(u.storage_test)
    u["loss_adjusted_output"]=u.cash/((u.mw/12)*u.gen_lf*u.RRP)
    u["cash_mw"]=u.cash/u.mw
    u["duration"]=pd.cut(u.hours,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    for name,mask in [("first no warning",u.onset&~u.warn),("all onsets",u.onset),("all spike intervals",u.spike),
                      ("over 1000",u.severe),("without 12 Oct",u.onset&~u.warn&u.day.ne("2026-10-12"))]:
        for mode,keep in [("",u.eligible),("_duration",u.eligible),("_raw",u.spike),("_mapped",u.no_mapped_limit),
                          ("_no_shared",u.eligible&~u.co_located&~u.shared_cp)]:
            points=["region","day","period"]+(["duration"] if mode=="_duration" else [])
            a,b=compare_groups(u[mask&keep],points,["utilisation","soc_clean","cash_mw","loss_adjusted_output","target_share","offer_before","offer_applied"],
                               name+mode,col="band",ref="lower")
            out.append(a);cells.append(b)
    write(pd.concat(out,ignore_index=True),"retention_tests")
    write(pd.concat(cells,ignore_index=True),"retention_cells")
    return f

def revisions():
    # An ex-post conditional description. A revision can postdate the participant's decision.
    f=pd.read_parquet(DATA/"evening.parquet")
    f=f[f.day.astype(str).gt(FIRST)&f.eligible].copy()
    f["jump"]=f.p5_15-f.p5_30
    f["revision"]=np.select([f.jump.ge(50),f.jump.le(-50)],["up 50+","down 50+"],default="inside 50")
    f["release"]=f.step.ge(.2-1e-7).astype(float).where(f.step.notna())
    f["remove"]=f.step.le(-.2+1e-7).astype(float).where(f.step.notna())
    f["change_mw"]=(f.y-f.prior)*f.mw
    f["low"]=f.p5_30.le(120)
    f["positive"]=f.y.ge(.20)
    rows=[]
    for name,g in [("all",f),("ordinary",f[~f.event_day]),("initial price at most 120",f[f.low])]:
        for keys in [["strategy","revision"],["duid","strategy","revision"]]:
            q=g.groupby(keys,observed=True).agg(days=("day","nunique"),units=("duid","nunique"),bars=("period","size"),matched=("step","count"),
                  release=("release","mean"),remove=("remove","mean"),change_mw=("change_mw","mean"),applied=("y","mean"),before=("prior","mean"),
                  positive=("positive","mean"),available=("cap","mean"),median_jump=("jump","median"),median_forecast=("p5_30","median")).reset_index()
            if "duid" not in q:q["duid"]="group"
            rows.append(q.assign(sample=name))
    z=pd.concat(rows,ignore_index=True)
    write(z,"revision_response")

def run():
    with own("hypotheses"):
        measure(25_000_000,"support tests")
        stat=pd.read_parquet(DATA/"statistics.parquet")
        m=pd.read_parquet(DATA/"membership.parquet")
        labels=m[m.as_at.eq(FIRST)].set_index("duid")
        persistence(stat,labels)
        f=tilt_tests(stat,labels)
        revisions()
        print("Rank support",f.band.value_counts().to_dict(),measure(stage="hypotheses done")["bytes"])

if __name__=="__main__":run()
