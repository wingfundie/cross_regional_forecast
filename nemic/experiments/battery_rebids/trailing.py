"""Check fixed versus trailing profiles on identical delivery opportunities.

The only difference between assignments is the cut used to label each DUID.
All input files for this sensitivity ship in the evidence archive.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from .common import EVIDENCE
from .profiles import FIRST, write
from .replay import bootstrap_dates
from .runner import own
from .storage import measure

CELL = ["region","day","period"]
LABELS = ["frozen","rolling"]


def check_vintages(events, profiles):
    """Independently verify both assignments against every published window."""
    ends = sorted(profiles.as_at.unique())
    choices = {d:max((v for v in ends if v < d),default="") for d in events.day.unique()}
    if not ends or ends[0] != FIRST or not events.vintage.eq(events.day.map(choices)).all():
        raise ValueError("profile cut after delivery or stale weekly assignment")
    if not (pd.to_datetime(profiles.as_at)-pd.to_datetime(profiles.from_day)).dt.days.eq(89).all():
        raise ValueError("profile length")
    for k in LABELS:
        day = events.vintage if k=="rolling" else pd.Series(FIRST,index=events.index)
        if not day.lt(events.day).all():
            raise ValueError("non-prior assignment")
        assigned = profiles.set_index(["as_at","duid"],verify_integrity=True).strategy
        expected = assigned.reindex(pd.MultiIndex.from_arrays([day,events.duid])).fillna("S0")
        if not np.array_equal(expected.to_numpy(),events[k].to_numpy()):
            raise ValueError(("stale assignment",k))


def paired(d, metric, group, exact=False, reference="S1"):
    """Drop a stratum unless both groups exist under both labelling rules."""
    if d.duplicated(CELL+["duid"]).any():
        raise ValueError("duplicate unit in delivery opportunity")
    p=d.loc[d[metric].notna() & d.frozen.ne("S0") & d["rolling"].ne("S0")]
    axes=CELL+(["duration"] if exact else [])
    pieces=[]
    for k in LABELS:
        w=p.groupby(axes+[k],observed=True)[metric].agg(["mean","size"]).unstack(k)
        if not {group,reference}.issubset(w["mean"].columns):return pd.DataFrame()
        pieces.append(pd.DataFrame({k:w["mean"][group]-w["mean"][reference],
                                    k+"_group":w["size"][group],k+"_ref":w["size"][reference]}))
    return pd.concat(pieces,axis=1).dropna().reset_index()


def rank_bands(events, profiles):
    """Keep the discovery percentiles fixed when refreshing routine features."""
    d=events.copy()
    lookup=profiles.set_index(["as_at","duid"],verify_integrity=True).retention_rank
    for k in LABELS:
        v=d.vintage if k=="rolling" else pd.Series(FIRST,index=d.index)
        x=lookup.reindex(pd.MultiIndex.from_arrays([v,d.duid])).to_numpy()
        d[k]=np.select([x>=2/3,x<=1/3,np.isnan(x)],["upper","lower","S0"],default="middle")
    return d


def analyse(a,rank=False):
    s=a[a.eligible].copy()
    s["duration"]=pd.cut(s.mwh/s.mw,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    s["prior"]=s.g_t30_q300/s.mw
    s["applied"]=s.g_q300/s.mw
    s["measured_cash_mw"]=s.observed_cash/s.mw
    s["prior_discharge"]=s.pre4_gen/s.mwh
    reference="lower" if rank else "S1"
    groups=["upper"] if rank else ["S2","S3","S4","S5"]
    metrics=["prior","applied","utilisation","observed_gen","soc_primary","prior_discharge","measured_cash_mw"]
    rng=np.random.default_rng(47408)
    rows=[];cells=[]
    for name,condition in [("unwarned",s.onset&~s.warn),("onset",s.onset),("spikes",s.RRP.gt(300)),("severe",s.severe)]:
        d=s.loc[condition]
        for exact in [False,True]:
            for metric in metrics:
                for group in groups:
                    v=paired(d,metric,group,exact,reference)
                    if v.empty:continue
                    meta=dict(sample=name,group=group,reference=reference,metric=metric,match="duration" if exact else "region")
                    # One vote per region-date. Pair the two labelled results
                    # before resampling to estimate the effect of reassignment.
                    g=v.groupby(["region","day"])[LABELS].mean().reset_index()
                    g["change"]=g["rolling"]-g["frozen"]
                    g["strata"]=v.groupby(["region","day"]).size().to_numpy()
                    cells.append(g.assign(**meta))
                    r=dict(**meta,dates=g.day.nunique(),strata=len(v),region_days=len(g),regions=g.region.nunique())
                    for kind in LABELS+["change"]:
                        b=bootstrap_dates(g.assign(delta=g[kind]),rng)
                        r[kind]=g[kind].mean()
                        for key in ["lo","hi","leave_min","leave_max"]:
                            r[kind+"_"+key]=b[key]
                    rows.append(r)
    return pd.DataFrame(rows),pd.concat(cells,ignore_index=True)


def run():
    with own("trailing"):
        measure(4_000_000,"paired assignment test")
        events=pd.read_csv(EVIDENCE/"event_observations.csv")
        profiles=pd.read_csv(EVIDENCE/"strategy_history.csv",usecols=["duid","as_at","from_day","strategy","retention_rank"])
        check_vintages(events,profiles)
        power=pd.read_csv(EVIDENCE/"telemetry_intervals.csv",usecols=["end","duid","observed_gen","utilisation","observed_cash"])
        d=events.merge(power,on=["end","duid"],validate="1:1")
        if len(d)!=len(events) or len(d)!=len(power):raise ValueError("telemetry join")
        fixed=analyse(d)
        retention=analyse(rank_bands(d,profiles),rank=True)
        summaries,cells=(pd.concat(b,ignore_index=True) for b in zip(fixed,retention))
        write(summaries,"trailing_tests")
        write(cells,"trailing_cells")
        part=summaries[summaries["sample"].eq("unwarned")&summaries.metric.eq("observed_gen")]
        print(part.round(4).to_string(index=False),flush=True)
        print(measure(stage="trailing comparison finished")["bytes"])


if __name__=="__main__":run()
