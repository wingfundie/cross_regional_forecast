"""Direct held-later checks on release probability, net late MW and regional supply.

Changing capacity and ladders count in the net MW target. The binary target
requires a comparable positive-capacity pair. Its denominator is every slot.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DAILY, DATA, STATE, EVIDENCE, dump, sha, code_hash
from .profiles import FIRST,LAST,write
from .storage import measure
from .runner import own
from .adaptive import target_scores
from .outputs import csv

KEY=["duid","period"]
REG=["day","region","period"]
SOURCES=["applied","net","release"]
ALIASES={"applied":"g_q300","prior":"g_t30_q300"}
RULES=["lag2","lag7","mean7","median21","mean21","region_peer","strategy_peer","strategy_blend"]

def features(q,field):
    """Lag through D-2 and leave out the target unit in both peer pools."""
    x=q.sort_values(KEY+["day"]).reset_index(drop=True)
    d=x.pivot(index="day",columns=KEY,values=field).sort_index()
    dates=pd.date_range(d.index.min(),d.index.max()).strftime("%Y-%m-%d")
    if not d.index.equals(dates) or d.isna().any().any():raise ValueError("incomplete target panel")
    z=d.to_numpy(float)
    i=d.index.get_indexer(x.day)
    j=d.columns.get_indexer(pd.MultiIndex.from_frame(x[KEY]))
    if i.min()<0 or j.min()<0:raise AssertionError("unknown date or unit")
    for k in [2,7]:x[f"lag{k}"]=np.where(i>=k,z[i-k,j],np.nan)
    for k in [7,21]:
        a=np.lib.stride_tricks.sliding_window_view(z,k,axis=0)
        for f,op in [("mean",np.mean),("median",np.median)]:
            if k==7 and f=="median":continue
            r=op(a,axis=2)
            x[f+str(k)]=np.where(i>=k+1,r[np.maximum(0,i-k-1),j],np.nan)
    out=x.loc[x.day.ge("2026-10-01")].copy()
    for r in ["region","strategy"]:
        g=out.groupby(["day","period",r]).mean21
        others=g.transform("size")-1
        if (others<1).any():raise ValueError("singleton peer group")
        out[r+"_peer"]=(g.transform("sum")-out.mean21)/others
    out["strategy_blend"]=(out.mean21*21+out.strategy_peer*3)/24
    if out[RULES].isna().any().any():raise ValueError("lag coverage")
    return out

def load():
    profile=pd.read_parquet(DATA/"discovery_fixed.parquet")
    classes=profile.loc[profile.classifiable].set_index("duid").strategy
    latest=csv("strategy_membership")
    chosen=latest.loc[latest.as_at.eq(LAST)&latest.strategy.ne("S0")].set_index("duid").strategy
    panel=pd.read_parquet(DATA/"registry.parquet",columns=["duid","day","region","mw"])
    rows=[]
    for d,a in panel[panel.day.ge("2026-09-01")].groupby("day"):
        p=DAILY/d.replace("-","")/"replay.parquet"
        z=pd.read_parquet(p,columns=KEY+list(ALIASES.values())+["step","g_cap"])
        z=z.loc[z.period.between(145,204)].merge(a,on="duid",validate="m:1")
        z["strategy"]=z.duid.map(classes)
        z["latest"]=z.duid.map(chosen)
        z=z[z.strategy.notna() | ((d>="2026-11-30") & z.latest.notna())].copy()
        if z[list(ALIASES.values())+["g_cap"]].isna().any().any():raise ValueError(("missing prior",d))
        z["comparable"]=z.step.notna()
        z["release"]=z.step.ge(.20-1.e-7).astype(float)
        for label,key in ALIASES.items():z[label]=(z[key]/z.mw).astype(np.float32)
        z["net"]=(z.g_q300-z.g_t30_q300)/z.mw
        rows.append(z)
    x=pd.concat(rows,ignore_index=True)
    if x.duplicated(["duid","day","period"]).any():raise ValueError("duplicate delivery")
    u=x.loc[x.latest.notna()&x.day.ge("2026-11-30")].copy()
    if len(u)!=21*len(chosen)*60:raise ValueError("reference support")
    reference(u)
    x=x[x.strategy.notna()].copy()
    if len(x)!=111*55*60:raise ValueError(("frozen coverage",len(x)))
    return x

def clock(g):
    return (g.period.astype(int)*5+240).mod(1440).map(lambda t:f"{t//60:02d}:{t%60:02d}")

def reference(u):
    u["net_mw"]=u.g_q300-u.g_t30_q300
    u["added_mw"]=u.net_mw.where(u.release.eq(1),0)
    outs=[]
    for keys,label in [(["duid"],"unit"),(["region","latest"],"regional group"),(["region"],"regional total"),(["latest"],"group total")]:
        daily=u.groupby([*keys,"day","period"]).agg(mw=("mw","sum"),prior=("g_t30_q300","sum"),applied=("g_q300","sum"),
            net=("net_mw","sum"),added=("added_mw","sum"),available=("g_cap","sum"),units=("duid","size"),
            releases=("release","sum"),comparable=("comparable","sum")).reset_index()
        q=daily.groupby([*keys,"period"])
        y=q.agg(days=("day","size"),units=("units","min"),mw=("mw","max"),observed_min_mw=("mw","min"),
                matched=("comparable","sum"),releases=("releases","sum"),average_add_mw=("added","mean"))
        y["release_per_slot"]=y.releases/(y.units*y.days)
        y["release_given_match"]=y.releases/y.matched.replace(0,np.nan)
        for k in ["available","prior","applied","net"]:
            for prob in [.10,.25,.50,.75,.90]:
                y[f"{k}_p{round(prob*100)}"]=q[k].quantile(prob)
            y[k+"_mean"]=q[k].mean()
        y=y.reset_index()
        y["interval_end"]=clock(y)
        y["level"]=label
        if label=="unit":
            a=u.drop_duplicates("duid").set_index("duid")
            y["region"]=y.duid.map(a.region)
            y["latest"]=y.duid.map(a.latest)
        outs.append(y)
    data=pd.concat(outs,ignore_index=True).rename(columns={"latest":"strategy"}).fillna({"duid":"All","region":"All","strategy":"All"})
    data["begin"]="2026-11-30";data["through"]=LAST
    ref=csv("evening_reference").set_index(KEY).sort_index()
    check=data.loc[data.level.eq("unit")].set_index(KEY).sort_index()
    if not ref.index.equals(check.index) or not np.allclose(ref.median_mw,check.applied_p50):raise ValueError("profile reconciliation")
    cols=["level","region","strategy","duid","period","interval_end","begin","through"]
    write(data[cols+[k for k in data if k not in cols]],"supply_reference")

def scoresets(x,field):
    data=features(x.drop(columns="latest"),field)
    if field=="applied":
        prior=csv("adaptive_results").query('cut=="all"').set_index("model")
        nov=data[data.day.str.startswith("2026-11")]
        for a,b in [("d2","lag2"),("d7","lag7"),("median21","median21"),("mean7","mean7")]:
            if abs(prior.at[a,"mae"]-(nov[field]-nov[b]).abs().mean())>1e-6:raise ValueError(("November comparison",a))
    isprob=field=="release"
    calibrate=data[data.day.between("2026-10-19","2026-10-25")]
    tune=data[data.day.between("2026-10-26","2026-10-31")]
    test=data[data.day.ge("2026-11-01")].copy()
    y=test[field].to_numpy(float)
    for method in RULES:
        if isprob:
            test["loss_"+method]=(test[method]-test[field])**2
        else:test["loss_"+method]=(test[method]-test[field]).abs()
    scores=[];regional=[];daily=[];by_unit=[]
    rng=np.random.default_rng(440)
    for method in RULES:
        forecast=test[method].to_numpy(float)
        if isprob:
            t=max((target_scores(tune[field],tune[method],k)["f1"],-abs(k-.5),k) for k in np.arange(1,20)*.05)[2]
            radius=np.nan
        else:
            t=np.nan
            radius=np.quantile((calibrate[field]-calibrate[method]).abs(),.8,method="higher")
            test["width"]=np.minimum(1.,forecast+radius)-np.maximum(-1. if field=="net" else 0.,forecast-radius)
            test["inside"]=test["loss_"+method].le(radius+1.e-8)
        test["err"]=forecast-y
        test["loss"]=test["loss_"+method]
        test["err_mw"]=(test.err if isprob else test.err*test.mw)
        test["absolute_mw"]=test.err_mw.abs()
        z=test.groupby(["day","duid","strategy","region"],as_index=False).agg(n=("day","size"),loss=("loss","mean"),
                  bias=("err","mean"),observed=(field,"mean"),estimated=(method,"mean"))
        a=z.groupby("day",as_index=False).agg(n=("n","sum"),loss=("loss","mean"),bias=("bias","mean"),
                  observed=("observed","mean"),estimated=("estimated","mean"))
        daily.append(a.assign(target=field,method=method))
        b=z.groupby(["duid","strategy","region"],as_index=False).agg(n=("n","sum"),loss=("loss","mean"),bias=("bias","mean"),
                  observed=("observed","mean"),estimated=("estimated","mean"))
        by_unit.append(b.assign(target=field,method=method))
        a=test.groupby(REG,as_index=False).agg(residual=("err_mw","sum"),units=("duid","size"),capacity=("mw","sum"))
        for mo,a1 in [("Nov-Dec",a),*list(a.groupby(a.day.str[:7]))]:
            for region,r in [("all",a1),*list(a1.groupby("region"))]:
                regional.append(dict(target=field,method=method,window=mo,region=region,rows=len(r),dates=r.day.nunique(),
                    units="DUID count" if isprob else "MW",mae=r.residual.abs().mean(),bias=r.residual.mean(),p90=r.residual.abs().quantile(.9),
                    rmse=np.sqrt(np.mean(r.residual**2))))
        for window,z in [("Nov-Dec",test),*list(test.groupby(test.day.str[:7])),*list(test.groupby("strategy")),*list(test.groupby("region"))]:
            table=z.groupby("day")[["loss","loss_lag2","loss_mean21"]].mean()
            samp=rng.integers(0,len(table),size=(2000,len(table)))
            diff=(table.loss_mean21-table.loss).to_numpy()
            lo,hi=np.quantile(diff[samp].mean(1),[.025,.975])
            vals=dict(target=field,method=method,window=window,rows=len(z),dates=z.day.nunique(),units=z.duid.nunique(),
                loss=z.loss.mean(),average_observed=z[field].mean(),average_estimate=z[method].mean(),bias=z.err.mean(),
                skill_lag=1-z.loss.mean()/z.loss_lag2.mean() if z.loss_lag2.mean()>0 else np.nan,
                lift_mean21=diff.mean(),low=lo,high=hi,threshold=t)
            if isprob:vals.update(target_scores(z[field],z[method],t))
            else:vals.update(coverage=z.inside.mean(),width=z.width.mean(),radius=radius,mae_mw=z.absolute_mw.mean())
            scores.append(vals)
    return [pd.DataFrame(scores),pd.DataFrame(regional),pd.concat(daily),pd.concat(by_unit)]

def run():
    with own("forward"):
        measure(18_000_000,"late offer test")
        panel=load()
        result=[scoresets(panel,k) for k in SOURCES]
        for name,items in zip(["later_results","later_regional","later_daily","later_units"],zip(*result)):
            f=pd.concat(items,ignore_index=True)
            write(f,name)
            if name=="later_results":
                print(f[f.window.eq("Nov-Dec")][["target","method","loss","skill_lag","lift_mean21","low","high"]].round(5).to_string(index=False))
        audit=dict(source=sha(DATA/"discovery_fixed.parquet"),code=code_hash("forward","adaptive"),
                   rows=len(panel),outputs={s:sha(EVIDENCE/(s+".csv")) for s in
                   ["supply_reference","later_results","later_daily","later_regional","later_units"]})
        dump(STATE/"forward.json",audit)
        print("Reconciled",audit["rows"],measure(stage="late offer test done")["bytes"])
if __name__=="__main__":run()
