"""Event-time references, storage reconciliation and direction-specific case evidence."""
from __future__ import annotations
from collections import defaultdict
import numpy as np
import pandas as pd
from .common import DATA,DAILY,STATE,guard,dump,read
from .native import store_frame
from .profiles import write,dates_before,FIRST,LAST,ratio
from .replay import bootstrap_dates,CASES
from .runner import own

def soc_bins(z):
    # No imputation. The unconditioned clock comparison is a separate view.
    return np.select([z<.25,z<.5,z<.75,z>=.75],[0,1,2,3],default=-1)

def reference(eligible):
    """Build a 288-slot discovery history on eligible non-event days only."""
    source=pd.read_parquet(DATA/"registry.parquet")
    pieces=[];cal=[];traces=defaultdict(list)
    ids=sorted(eligible.duid.unique())
    ids_i={u:x for x,u in enumerate(ids)}
    data=np.zeros((len(ids),288,5,10),dtype=np.float64)
    for day in sorted(eligible.day.unique()):
        u=eligible[eligible.day.eq(day)&eligible.valid_day&~eligible.event_day]
        cols=["duid","period","stored","soc","soc30","gen","load","initial","target","g_cap","g_t30_q300","g_q300","step","eligible"]
        path=DAILY/day.replace("-","")/"replay.parquet"
        p=pd.read_parquet(path,columns=cols)
        reg=source[source.day.eq(day)][["duid","mw","mwh","eta_c","eta_d"]]
        p=p.merge(reg,on="duid",validate="m:1").sort_values(["duid","period"])
        n=len(reg)
        def am(k):return p[k].to_numpy(float).reshape(n,288)
        un=p.duid.iloc[::288].to_numpy()
        s=am("stored")
        denom=am("mwh")
        genuine=np.isfinite(am("soc"))
        flow=am("load")*am("eta_c")-am("gen")/am("eta_d")
        residual=(np.diff(s,axis=1)-flow[:,:-1])/denom[:,:-1]
        ok=genuine[:,1:]&genuine[:,:-1]&np.isfinite(residual)
        for index,duid in enumerate(un):
            raw=s[index];valid=np.isfinite(raw)&(raw>=0)
            if valid.any():traces[duid].append(raw[valid].astype("f4"))
            err=np.abs(residual[index,ok[index]])
            cal.append(dict(day=day,duid=duid,usable=int(ok[index].sum()),over_2pct=int((err>.02).sum()),
                           sum_abs=float(err.sum()),rms_sum=float((err**2).sum())))
        p=p[p.duid.isin(u.duid)&p.eligible].copy()
        i=p.duid.map(ids_i).to_numpy()
        j=p.period.to_numpy(dtype=int)-1
        group=soc_bins(p.soc30)
        stable=p.step.notna()
        full=p.soc.notna()
        a=np.column_stack([np.ones(len(p)),p.gen*12/p.mw,p.g_q300/p.mw,p.g_t30_q300.fillna(0)/p.mw,
                           p.g_t30_q300.notna(),stable,p.step.ge(.20-1e-7),full,p.soc.fillna(0),p.g_cap/p.mw])
        np.add.at(data,(i,j,np.full(len(p),4)),a)
        good=group>=0
        np.add.at(data,(i[good],j[good],group[good]),a[good])
    rows=[]
    for unit,arrays in traces.items():
        v=np.concatenate(arrays)
        rows.append(dict(duid=unit,observations=len(v),p01=np.quantile(v,.01),p50=np.median(v),
                         p995=np.quantile(v,.995),p999=np.quantile(v,.999),maximum=v.max()))
    checks=pd.DataFrame(cal).groupby("duid")[["usable","over_2pct","sum_abs","rms_sum"]].sum()
    checks["storage_mae"]=ratio(checks.sum_abs,checks.usable)
    checks["storage_rmse"]=np.sqrt(ratio(checks.rms_sum,checks.usable))
    checks["over_2pct_share"]=ratio(checks.over_2pct,checks.usable)
    checks=checks.join(pd.DataFrame(rows).set_index("duid"))
    return data,ids_i,checks

def relative_rank(raw,p995):
    """Relative screening sensitivity only. It is not a corrected capacity."""
    return (raw/p995).where((p995>0)&raw.ge(0)&raw.le(1.05*p995))

def enrich(z,data,ids_i,check):
    z=z.copy()
    i=z.duid.map(ids_i).to_numpy(int)
    j=z.period.to_numpy(int)-1
    level=soc_bins(z.soc30)
    r=z.duid.map(check.p995)
    z["relative_fill"]=relative_rank(z.stored,r)
    z["storage_bin"]=level
    z["actual_discharge"]=z.utilisation
    z["actual_shift"]=z.added
    z["actual_prior"]=z.offer_before
    z["actual_effective"]=z.offer_applied
    z["actual_max"]=z.max_share
    z["actual_fill"]=z.soc_primary
    for key,g in [("clock",np.full(len(z),4)),("state",level)]:
        sample=data[i,j,np.maximum(g,0)]
        sample[g<0]=0
        z[key+"_bars"]=sample[:,0].astype(int)
        z[key+"_pairs"]=sample[:,5].astype(int)
        for label,r1,r2 in [("discharge",1,0),("effective",2,0),("prior",3,4),("shift",6,5),("fill",8,7),("max",9,0)]:
            a=np.divide(sample[:,r1],sample[:,r2],out=np.full(len(z),np.nan),where=sample[:,r2]>=12)
            if label=="fill":a[~z.storage_test.to_numpy()]=np.nan
            z[key+"_"+label]=a
    return z

def paired(y):
    rng=np.random.default_rng(1211)
    result=[]
    metrics=["prior","effective","shift","discharge","max","fill"]
    for k,cond in [("onset",y.onset),("unwarned",y.onset&~y.warn),("warned",y.onset&y.warn),
                   ("severe",y.severe),("follow_on",~y.onset)]:
        q=y[cond].copy()
        for tag,g in [("all",q),*list(q.groupby("frozen"))]:
            for comp in ["clock","state"]:
                for label in metrics:
                    keys=[comp+"_"+label,"actual_"+label]
                    sample=g.dropna(subset=keys)
                    if len(sample)<1:continue
                    # Matches first average within the observed region-day,
                    # preserving repeated units and intervals inside each block.
                    byday=sample.groupby(["region","day"])[keys].mean()
                    byday["delta"]=byday[keys[1]]-byday[keys[0]]
                    res=dict(sample=k,group=tag,comparison=comp,metric=label,unit_bars=len(sample),
                             duids=sample.duid.nunique(),region_days=len(byday),actual=byday[keys[1]].mean(),reference=byday[keys[0]].mean(),
                             delta=byday.delta.mean(),**bootstrap_dates(byday.reset_index(),rng))
                    result.append(res)
    return pd.DataFrame(result)

def net_reports():
    cp=pd.read_parquet(DATA/"matched_equations.parquet")
    unknown=pd.read_parquet(DATA/"unresolved.parquet")
    coverage=pd.read_parquet(DATA/"network_coverage.parquet")
    p=pd.read_parquet(DATA/"opportunities.parquet")
    reg=pd.read_parquet(DATA/"registry.parquet")
    c=cp.merge(reg[["duid","day","region"]],on=["duid","day"],validate="m:1")
    c=c.merge(p[["region","end","RRP","spike","severe"]],on=["region","end"],validate="m:1")
    byunit=c.groupby(["duid","region","GENCONID","CONSTRAINTTYPE","LIMITTYPE","FACTOR","down","up","network"],dropna=False)
    stats=byunit.agg(bars=("end","nunique"),days=("day","nunique"),events=("spike","sum"),severe=("severe","sum"),
                     first=("end","min"),last=("end","max")).reset_index()
    write(stats,"directional_exclusions")
    write(unknown,"unmapped_versions")
    write(coverage,"constraint_coverage")
    cols=["day","end","region","duid","cp","GENCONID","EFFECTIVEDATE","VERSIONNO","CONSTRAINTTYPE","LIMITTYPE","FACTOR",
          "MARGINALVALUE","VIOLATIONDEGREE","network","down","up","RRP","severe"]
    write(c[c.spike][cols].sort_values(["end","duid"]),"event_constraints")
    flows=pd.read_parquet(DATA/"generic"/"20261012_flow.parquet")
    flows["end"]=pd.to_datetime(flows.SETTLEMENTDATE,format="%Y/%m/%d %H:%M:%S")
    w=pd.read_parquet(DATA/"generic"/"20261012.parquet")
    w=w[w.CONSTRAINTID.eq("N::N_CNCW_2")].copy()
    w["end"]=pd.to_datetime(w.SETTLEMENTDATE,format="%Y/%m/%d %H:%M:%S")
    flows=flows.merge(w[["end","CONSTRAINTID","MARGINALVALUE","RHS","LHS"]],on="end",how="left",validate="1:1")
    flows=flows.join(p[p.region.isin(["NSW1","VIC1"])].pivot(index="end",columns="region",values="RRP"),on="end",validate="1:1")
    write(flows,"october_interconnector")
    return cp

def run():
    guard(245_000_000,"control groups")
    stats=pd.read_parquet(DATA/"statistics.parquet")
    eligible=stats[stats.day.between(*dates_before(FIRST))]
    data,ix,checks=reference(eligible)
    totals=eligible.groupby("duid").agg(obs=("obs","sum"),missing=("missing_soc","sum"),too_large=("over_soc","sum"),flat=("flat_soc","sum"),
                                      negative=("negative_soc","sum"),valid=("valid_soc","sum"),mwh=("mwh","median"),days=("day","size"))
    checks=checks.join(totals)
    checks["relative_size"]=ratio(checks.p995,checks.mwh)
    write(checks.reset_index(),"storage_checks")
    tail=pd.read_parquet(DATA/"tails.parquet")
    y=tail[tail.holdout&tail.frozen.ne("S0")&tail.eligible].copy()
    z=enrich(y,data,ix,checks)
    paired_results=paired(z)
    write(paired_results,"clock_control_tests")
    keep=["duid","frozen","end","region","onset","warn","RRP","soc","soc_primary","relative_fill","storage_bin"]
    keep+=list(k for k in z if k.startswith(("clock_","state_","actual_")))
    write(z[keep],"clock_control_observations")
    alternate=[]
    for sample,cond in [("onset",z.onset),("unwarned",z.onset&~z.warn),("severe",z.severe)]:
        for name,g in z[cond].groupby("frozen"):
            shared=g.dropna(subset=["soc_primary","relative_fill"])
            alternate.append(dict(group=name,sample=sample,base_n=g.soc_primary.count(),relative_n=g.relative_fill.count(),
                                  base=g.soc_primary.mean(),relative=g.relative_fill.mean(),same_rows=len(shared),
                                  paired_base=shared.soc_primary.mean(),paired_relative=shared.relative_fill.mean()))
    write(pd.DataFrame(alternate),"storage_sensitivity")
    cp=net_reports()
    print(len(z),len(cp),guard(stage="control groups done"),flush=True)

if __name__=="__main__":
    with own("controls"):run()
