"""November offer test. A lagged time profile, then price and frozen group ablations.

The complete comparison was added after the static lookup experiment. It is
exploratory and conditional on archive availability, not a new unseen trial.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from .common import DATA,STATE,sha,code_hash,dump
from .profiles import FIRST,write
from .runner import own
from .storage import measure
from .native import store_frame

SPLITS=["2026-10-01","2026-10-13","2026-10-19","2026-10-26","2026-11-01","2026-12-01"]
PARTS=["fit","select","calibrate","tune","test"]
DAY=["pd_rrp","pd_peak"]
NOW=["p5_30","resid_30","to_30"]
NEXT=["p5_15","resid_15","to_15"]
LAGS=["d2","d3","d7","d14","d21","median7","median21","mean7","mean21","usual7","diff7","clock7","variation"]
BASIC=LAGS+["period","dow","weekend","rated_hours","size_at_cut"]
FORBIDDEN={"y","RRP","eligible","cap","prior","step","event_day","valid_day","initial","target","mw","soc"}
CONFIGS=[("squared_error",7),("absolute_error",7),("absolute_error",15)]

def lagged(q):
    """Use only the same delivery time on completed dates through D−2."""
    if q.duplicated(["duid","period","day"]).any():raise ValueError("duplicate slot")
    x=q.sort_values(["duid","period","day"]).reset_index(drop=True).copy()
    for k in ["duid","region","strategy","day"]:x[k]=x[k].astype(str)
    x["dow"]=pd.to_datetime(x.day).dt.dayofweek
    x["weekend"]=x.dow.ge(5).astype(float)
    daily=x.pivot(index="day",columns=["duid","period"],values="y").sort_index()
    grid=pd.date_range(daily.index.min(),daily.index.max()).strftime("%Y-%m-%d")
    if not daily.index.equals(grid):raise ValueError("missing date")
    if daily.isna().any().any():raise ValueError("incomplete panel of fixed cohort")
    a=daily.to_numpy(dtype=float)
    ix=daily.index.get_indexer(x.day)
    j=daily.columns.get_indexer(pd.MultiIndex.from_frame(x[["duid","period"]]))
    for k in [2,3,7,14,21]:
        x["d"+str(k)]=np.where(ix>=k,a[ix-k,j],np.nan)
    for width in [7,21]:
        views=np.lib.stride_tricks.sliding_window_view(a,width,axis=0)
        for tag,fun in [("median",np.median),("mean",np.mean)]:
            y=fun(views,axis=2)
            x[tag+str(width)]=np.where(ix>=width+1,y[np.maximum(0,ix-width-1),j],np.nan)
        if width==7:
            v=np.std(views,axis=2)
            x["variation"]=np.where(ix>=width+1,v[np.maximum(0,ix-width-1),j],np.nan)
    x["usual7"]=(x.d7+x.d14+x.d21)/3
    x["diff7"]=x.mean7-x.mean21
    x["clock7"]=x.groupby(["day","duid"],sort=False).mean7.transform("mean")
    return x

def build():
    base=pd.read_parquet(DATA/"evening.parquet")
    base=base[base.day.astype(str).ge("2026-09-01")].copy()
    f=lagged(base)
    f=f[f.day.between(SPLITS[0],SPLITS[-1],inclusive="left")].sort_values(["day","duid","period"]).reset_index(drop=True)
    p=pd.read_parquet(DATA/"opportunities.parquet")
    f=f.merge(p[["region","day","period","pd_peak","resid_30","resid_15","start","proc_30","proc_15"]],
              on=["region","day","period"],validate="m:1")
    if (f.proc_15>f.start-pd.Timedelta(minutes=15)).any() or (f.proc_30>f.start-pd.Timedelta(minutes=30)).any():
        raise ValueError("forecast chronology")
    f["to_30"]=f.p5_30-f.pd_rrp
    f["to_15"]=f.p5_15-f.p5_30
    ref=pd.read_parquet(DATA/"discovery_fixed.parquet").set_index("duid")
    if not f.duid.map(ref.strategy).eq(f.strategy).all():raise ValueError("label mismatch")
    f["rated_hours"]=f.duid.map(ref.hours)
    f["size_at_cut"]=f.duid.map(ref.mw)
    dummies=pd.get_dummies(f[["region","strategy"]],dtype=float)
    f=f.join(dummies)
    base=BASIC+[k for k in dummies if k.startswith("region_")]
    groups=[k for k in dummies if k.startswith("strategy_")]
    f["partition"]=pd.cut(pd.to_datetime(f.day),pd.to_datetime(SPLITS),labels=PARTS,right=False).astype(str)
    if f[LAGS+base+groups+DAY+NOW+NEXT].isna().any().any():raise ValueError("forecast or lag unavailable")
    if not np.all(f.groupby("day").size().to_numpy()==55*60) or f.day.nunique()!=61:raise ValueError("coverage")
    schema={h:{kind:base+features+(groups if kind=="with_group" else []) for kind in ["history","with_group"]}
            for h,features in [("D1",DAY),("T30",DAY+NOW),("T15",DAY+NOW+NEXT)]}
    for variants in schema.values():
        for cols in variants.values():
            if set(cols)&FORBIDDEN:raise AssertionError("contemporaneous unit input")
    return f,schema

def target_scores(actual,predicted,thr):
    truth=actual>=.5
    alert=predicted>=thr
    tp=int((truth&alert).sum());fp=int((~truth&alert).sum());fn=int((truth&~alert).sum())
    return dict(true_hit=tp,false_alert=fp,miss=fn,recall=tp/(tp+fn) if tp+fn else np.nan,
                precision=tp/(tp+fp) if tp+fp else np.nan,f1=2*tp/max(1,2*tp+fp+fn))

def evaluate(f,columns):
    masks={k:f.partition.eq(k).to_numpy() for k in PARTS}
    truth=f.y.to_numpy(dtype=float)
    all_preds={k:f[k].to_numpy() for k in ["d2","d7","median7","mean7","median21","usual7"]}
    selection=[]
    for horizon,options in columns.items():
        for name,cols in options.items():
            v=f[cols].to_numpy(dtype=float)
            models=[]
            for loss,size in CONFIGS:
                reg=HistGradientBoostingRegressor(loss=loss,max_iter=60,learning_rate=.08,min_samples_leaf=150,
                      l2_regularization=1.,max_leaf_nodes=size,random_state=880,early_stopping=False)
                reg.fit(v[masks["fit"]],truth[masks["fit"]])
                est=reg.predict(v[masks["select"]]).clip(0,1)
                score=np.abs(est-truth[masks["select"]]).mean()
                selection.append(dict(horizon=horizon,kind=name,loss=loss,leaves=size,mae=score,rows=len(est)))
                models.append((score,reg))
            best=min(models,key=lambda r:r[0])
            all_preds[horizon+"_"+name]=best[1].predict(v).clip(0,1)
            print(horizon,name,round(best[0],4),flush=True)
    sel=pd.DataFrame(selection)
    sel["selected"]=sel.groupby(["horizon","kind"]).mae.rank(method="first").eq(1)
    write(sel,"adaptive_selection")
    names=list(all_preds.keys())
    panel=f.loc[masks["test"],["day","region","duid","period","strategy","hour","mw","RRP","y"]].reset_index(drop=True)
    panel["delivery"]=np.select([panel.hour.lt(18),panel.hour.lt(20)],["16-18","18-20"],default="20-21")
    panel["spike"]=panel.RRP.gt(300)
    daily=[];tests=[];tunes=[];conf=[]
    u=truth[masks["test"]]
    losses={k:np.abs(v[masks["test"]]-u) for k,v in all_preds.items()}
    rng=np.random.default_rng(1093)
    for k,pred in all_preds.items():
        ca=masks["calibrate"];tu=masks["tune"]
        calibration=np.abs(truth[ca]-pred[ca])
        half=np.quantile(calibration,.80,method="higher")
        scores=[]
        for thresh in np.arange(1,20)*.05:
            item=target_scores(truth[tu],pred[tu],thresh)
            scores.append((item["f1"],-abs(thresh-.5),thresh))
            tunes.append(dict(model=k,threshold=thresh,sample=int(tu.sum()),**item))
        threshold=max(scores)[2]
        forecast=pred[masks["test"]]
        panel[k]=forecast
        stats=panel[["region","day","duid","strategy","delivery","spike","mw"]].copy()
        stats["diff"]=forecast-u
        stats["mae"]=losses[k];stats["abs_mw"]=stats.mae*stats.mw
        stats["base"]=losses["d2"];stats["week"]=losses["median7"]
        ref=k.split("_")[0]+"_history" if "_" in k else "d2"
        stats["no_group"]=losses[ref]
        stats["width"]=np.minimum(1.,forecast+half)-np.maximum(0.,forecast-half)
        stats["inside"]=stats.mae.le(half+1.e-8)
        stats["estimated"]=forecast;stats["observed"]=u
        z=stats.groupby("day").agg(rows=("duid","size"),mae=("mae","mean"),mw_mae=("abs_mw","mean"),width=("width","mean"),
            coverage=("inside","mean"),observed=("observed","mean"),estimated=("estimated","mean")).reset_index()
        daily.append(z.assign(model=k))
        for cut in ["all","strategy","region","delivery","spike"]:
            groups=[("all",stats)] if cut=="all" else stats.groupby(cut)
            for key,b in groups:
                n=len(b)
                r=dict(model=k,cut=cut,sample=key,rows=n,units=b.duid.nunique(),dates=b.day.nunique(),mae=b.mae.mean(),
                      mw_mae=b.abs_mw.mean(),rmse=np.sqrt((b["diff"]**2).mean()),bias=b["diff"].mean(),
                      skill_d2=1-b.mae.sum()/b.base.sum() if b.base.sum()>0 else np.nan,
                      skill_week=1-b.mae.sum()/b.week.sum() if b.week.sum()>0 else np.nan,
                      lift_group=b.no_group.mean()-b.mae.mean() if k.endswith("with_group") else np.nan,
                      radius=half,coverage=b.inside.mean(),width=b.width.mean(),threshold=threshold,
                      **target_scores(b.observed,b.estimated,threshold))
                if cut=="all":
                    a=b.groupby("day")[["mae","base","no_group"]].mean()
                    idx=rng.integers(0,len(a),size=(3000,len(a)))
                    num=a.mae.to_numpy()[idx].mean(1)
                    low,high=np.quantile(1-num/a.base.to_numpy()[idx].mean(1),[.025,.975])
                    r.update(skill_d2_low=low,skill_d2_high=high)
                    if k.endswith("with_group"):
                        low,high=np.quantile(a.no_group.to_numpy()[idx].mean(1)-num,[.025,.975])
                        r.update(lift_low=low,lift_high=high)
                tests.append(r)
    out=pd.DataFrame(tests)
    write(out,"adaptive_results");write(pd.concat(daily,ignore_index=True),"adaptive_daily")
    write(pd.DataFrame(tunes),"adaptive_alert_tuning")
    records=[]
    for uid,z in panel.groupby("duid"):
        for k in names:
            records.append(dict(duid=uid,model=k,strategy=z.strategy.iloc[0],region=z.region.iloc[0],rows=len(z),
                mae=(z.y-z[k]).abs().mean(),bias=(z[k]-z.y).mean(),actual=z.y.mean(),prediction=z[k].mean()))
    write(pd.DataFrame(records),"adaptive_units")
    store_frame(panel,DATA/"adaptive_predictions.parquet")
    print(out[out.cut.eq("all")][["model","mae","skill_d2","lift_group","lift_low","lift_high","coverage","precision","recall"]].round(5).to_string(index=False))

def run():
    with own("adaptive"),threadpool_limits(limits=1):
        measure(28_000_000,"adaptive comparisons")
        f,cols=build()
        s=f.groupby("partition").day.agg(["min","max","nunique","size"]).reindex(PARTS).reset_index()
        write(s,"adaptive_windows")
        evaluate(f,cols)
        digest=sha(DATA/"adaptive_predictions.parquet")
        dump(DATA/"adaptive.json",dict(features=cols,predictions=digest,code=code_hash("adaptive"),experiment="conditional",
                                      inputs={k:sha(DATA/(k+".parquet")) for k in ["evening","discovery_fixed","opportunities"]}))
        print("Evaluation",digest,measure(stage="adaptive done")["bytes"])

if __name__=="__main__":run()
