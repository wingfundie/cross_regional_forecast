"""Full-window warning and timing tests, kept independent of the frozen discovery features."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,STATE,EVIDENCE,dump,read,sha,code_hash
from .profiles import FIRST,LAST,write
from .deferral import A,B,CAP,FORCE,defer,price_cycle,RTE
from .runner import own
from .storage import measure
from .native import store_frame
from .replay import bootstrap_dates

SIGNALS={"D1":"pd_rrp","T30":"p5_30","T15":"p5_15","T5":"p5_5"}
VARIANTS={"clock":("none",300,.20),"T30":("p5_30",300,.20),"T15":("p5_15",300,.20),
          "T5":("p5_5",300,.20),"T30_high":("p5_30",1000,.20),"T30_small":("p5_30",300,.10),
          "T30_large":("p5_30",300,.30),"clock_small":("none",300,.10),"clock_large":("none",300,.30)}
WINDOWS={"evening":(A,CAP,FORCE,B),"day":(0,264,276,288)}

def warnings(m):
    rows=[]
    for key in ["all","Oct-Nov","Dec"]:
        q=m if key=="all" else m[m.day.lt("2026-12-01") if key=="Oct-Nov" else m.day.ge("2026-12-01")]
        for name,col in SIGNALS.items():
            for threshold,starts in [(300,"onset"),(1000,"onset_1000")]:
                for label,u in [("mainland",q),*list(q.groupby("region")),*list(q.groupby("period_group"))]:
                    if u[col].isna().any():raise ValueError("selected forecast")
                    actual=u.RRP.gt(threshold);pred=u[col].gt(threshold)
                    tp=int((pred&actual).sum())
                    rows.append(dict(window=key,signal=name,threshold=threshold,region=label,intervals=len(u),dates=u.day.nunique(),
                        actual=int(actual.sum()),alerts=int(pred.sum()),hits=tp,false_alerts=int((~actual&pred).sum()),
                        misses=int((actual&~pred).sum()),recall=tp/actual.sum() if actual.any() else np.nan,
                        precision=tp/pred.sum() if pred.any() else np.nan,onsets=int(u[starts].sum()),warned_onsets=int((u[starts]&pred).sum())))
    out=pd.DataFrame(rows)
    write(out,"warning_full")
    u=m[m.spike].copy()
    u["daypart"]=np.select([u.hour.between(4,9),u.hour.between(10,15),u.hour.between(16,20)],["04-10","10-16","16-21"],default="21-04")
    missing=pd.read_parquet(DATA/"unknown_bindings.parquet",columns=["end"])
    u["resolved"]=~u.end.isin(missing.end)
    u["unwarned"]=u.onset&u.p5_30.le(300)
    u["resolved_start"]=u.resolved&u.onset
    u["resolved_unwarned"]=u.resolved&u.unwarned
    u["resolved_severe"]=u.resolved&u.severe
    for tag,k in SIGNALS.items():u["alert_"+tag]=u[k].gt(300)
    records=[]
    for label,x in [("mainland",u),*list(u.groupby("region")),*list(u.groupby("daypart"))]:
        z=x[["onset","unwarned","resolved","resolved_start","resolved_unwarned","resolved_severe","severe","onset_1000"]].sum().to_dict()
        records.append(dict(segment=label,bars=len(x),days=x.day.nunique(),peak=x.RRP.max(),**z))
    write(pd.DataFrame(records),"event_support")
    cols=["day","region","end","RRP","episode","onset","severe","onset_1000","daypart","resolved","unwarned","pd_time","pd_rrp"]
    cols.extend(["p5_"+str(g) for g in [30,15,5,0]]+["proc_"+str(g) for g in [30,15,5,0]])
    write(u[cols],"event_warnings")
    x=u[u.onset].copy()
    x["first_flag"]=np.select([x.pd_rrp.gt(300),x.p5_30.gt(300),x.p5_15.gt(300),x.p5_5.gt(300),x.p5_0.gt(300)],
                               ["D1","T30","T15","T5","at start"],default="no warning")
    write(x[cols+["first_flag"]],"onset_warnings")

def simulate(m):
    p=DATA/"policy_extension.parquet"
    rec=STATE/"policy_extension.json"
    source={k:sha(DATA/(k+".parquet")) for k in ["registry","discovery_fixed","energy","complete_prices","deferral"]}
    sig=dict(inputs=source,code=code_hash("extensions","deferral","energy","inventory"))
    note=read(rec,{})
    if note.get("sig")==sig and p.is_file() and sha(p)==note["hash"]:return pd.read_parquet(p)
    ref=pd.read_parquet(DATA/"discovery_fixed.parquet")
    units=ref[ref.classifiable].set_index("duid").strategy
    raw=pd.read_parquet(DATA/"registry.parquet")
    reg=raw[raw.day.gt(FIRST)&raw.duid.isin(units.index)].copy()
    e=pd.read_parquet(DATA/"energy.parquet")
    reg=reg.merge(e[["day","duid","pd_value"]],on=["day","duid"],how="left",validate="1:1")
    markets=dict(tuple(m.groupby(["day","region"])))
    rows=[]
    for d,rday in reg.groupby("day"):
        for regid,rset in rday.groupby("region"):
            x=markets[(d,regid)].sort_values("period")
            actual=x.RRP.to_numpy()
            planned=x.pd_rrp.to_numpy()
            if len(x)!=288 or not np.array_equal(planned,np.repeat(planned[::6],6)):raise AssertionError("schedule clock")
            warnings={k:x[k].to_numpy() for k in list(SIGNALS.values())}
            warnings["none"]=np.zeros(288)
            for r in rset.itertuples():
                g,l,_,cash,_=price_cycle(planned[::6],actual,r)
                if not np.isclose(r.pd_value,cash.sum(),atol=.0001,rtol=0):raise ValueError("cash crosscheck")
                soc=r.mwh*.5+np.cumsum(l*np.sqrt(RTE)-g/np.sqrt(RTE))
                for win,window in WINDOWS.items():
                    first,_,_,last=window
                    peak=actual[first:last].max()
                    for name,(key,threshold,reserve) in VARIANTS.items():
                        mover=defer(g,l,soc,planned,r.mw,r.mwh,warnings[key],threshold,reserve,window)
                        delta=mover-g
                        gain=delta*actual*r.gen_lf
                        rows.append(dict(day=d,region=regid,duid=r.duid,strategy=units[r.duid],plan=name,window=win,reserve=reserve,mw=r.mw,
                            max_rrp=peak,base=cash.sum()/r.mw,value=(cash.sum()+gain.sum())/r.mw,delta=gain.sum()/r.mw,moved=delta.clip(0).sum(),
                            spike_rate=gain[actual>300].sum()/r.mw,extreme_rate=gain[actual>1000].sum()/r.mw,spike_mwh=delta[actual>300].sum(),
                            extreme_mwh=delta[actual>1000].sum(),max_extra=np.cumsum(-delta).max()/np.sqrt(RTE)))
        if int(d[-2:])%10==0:print(d,len(rows),flush=True)
    y=pd.DataFrame(rows)
    if len(y)!=len(VARIANTS)*len(WINDOWS)*81*55:raise ValueError("scenario matrix")
    # The original evening test is an independent reconciliation, not additional evidence.
    earlier=pd.read_parquet(DATA/"deferral.parquet")
    for label,k in [("T30","p30"),("clock","clock"),("T15","p15")]:
        a=y[y.plan.eq(label)&y.window.eq("evening")&y.day.le("2026-11-30")].set_index(["day","duid"]).sort_index()
        b=earlier[earlier.plan.eq(k)].set_index(["day","duid"]).sort_index()
        if not a.index.equals(b.index) or not np.allclose(a.delta,b.delta,atol=.00001,rtol=0):raise ValueError(("earlier experiment changed",k))
    store_frame(y,p)
    dump(rec,dict(sig=sig,hash=sha(p),rows=len(y)))
    return y

def compare(y):
    keys=["day","region","duid","window","reserve"]
    v=y[y.plan.str.startswith("clock")].set_index(keys).delta.rename("clock")
    z=y.join(v,on=keys,validate="m:1")
    if z.clock.isna().any():raise ValueError("clock match")
    z["lift"]=z.delta-z.clock
    z["changed"]=z.moved.gt(1.e-6)
    z["win"]=z.delta.gt(.00001);z["loss"]=z.delta.lt(-.00001)
    days=z.groupby(["window","plan","day","region"],as_index=False).agg(units=("duid","size"),base=("base","mean"),
                value=("value","mean"),gain=("delta","mean"),against_clock=("lift","mean"),peak=("max_rrp","first"),
                spike_gain=("spike_rate","mean"),extreme_gain=("extreme_rate","mean"),moved=("moved","sum"))
    write(days,"policy_days")
    u=z[z.plan.eq("T30")].groupby(["window","region","duid","strategy"],as_index=False).agg(days=("day","size"),changes=("changed","sum"),
        base=("base","mean"),value=("value","mean"),gain=("delta","mean"),against_clock=("lift","mean"),
        spike_gain=("spike_rate","mean"),extreme_gain=("extreme_rate","mean"))
    write(u,"policy_units")
    rows=[];rng=np.random.default_rng(191)
    for (window,key),g in z.groupby(["window","plan"]):
        cuts=[("all",g),("ordinary",g[g.max_rrp.le(300)]),("spike",g[g.max_rrp.gt(300)]),("extreme",g[g.max_rrp.gt(1000)]),
              ("without Oct 12",g[g.day.ne("2026-10-12")]),*list(g.groupby("region")),*list(g.groupby("strategy")),*list(g.groupby(g.day.str[:7]))]
        for label,d in cuts:
            if d.empty:continue
            extra=bootstrap_dates(d[["day","lift"]].rename(columns={"lift":"delta"}),rng)
            rows.append(dict(window=window,plan=key,sample=label,reserve=d.reserve.iloc[0],units=d.duid.nunique(),observations=len(d),
                    changed=int(d.changed.sum()),won=int(d.win.sum()),lost=int(d.loss.sum()),base=d.base.mean(),value=d.value.mean(),
                    gain=d.delta.mean(),spike_gain=d.spike_rate.mean(),extreme_gain=d.extreme_rate.mean(),
                    against_clock=d.lift.mean(),lift_low=extra["lo"],lift_high=extra["hi"],
                    lowest=d.delta.min(),highest=d.delta.max(),**bootstrap_dates(d[["day","delta"]],rng)))
    f=pd.DataFrame(rows)
    write(f,"policy_full")
    print(f[f["sample"].eq("all")][["window","plan","observations","gain","lo","hi","against_clock"]].round(3).to_string(index=False),flush=True)

def run():
    with own("extensions"):
        measure(40_000_000,"complete warning test")
        if read(STATE/"price_extension.json")["hash"]!=sha(DATA/"complete_prices.parquet"):raise ValueError("forecast digest")
        m=pd.read_parquet(DATA/"complete_prices.parquet")
        g=m[m.day.gt(FIRST)&m.region.ne("TAS1")].copy()
        warnings(g)
        y=simulate(g)
        compare(y)
        print("Reconciled",len(y),measure(stage="warning and policy done")["bytes"])

if __name__=="__main__":run()
