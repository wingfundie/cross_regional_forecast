"""Price-taking value of delaying a fixed store of energy inside the evening peak.

This is a trading-day plan replay, not a NEM dispatch model. Every decision uses
the D-1 schedule and at most the warning available for its own delivery interval.
The baseline and alternatives have identical charging, throughput and final energy.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,STATE,sha,code_hash,dump,read
from .storage import measure
from .profiles import write,FIRST
from .energy import RTE,price_cycle
from .runner import own
from .native import store_frame
from .replay import bootstrap_dates

A=144         # 16:00 interval start
B=204         # 21:00 exclusive
CAP=180       # stop deferring at 19:00
FORCE=192     # start unwinding at 20:00
VARIANTS={"clock":("none",300,.20),"clock_small":("none",300,.10),"clock_large":("none",300,.30),
          "p30":("p5_30",300,.20),"p15":("p5_15",300,.20),
          "p30_1000":("p5_30",1000,.20),"p30_small":("p5_30",300,.10),"p30_large":("p5_30",300,.30)}

def feasible_carry(g,l,s,px,mw,mwh,reserve=.2,window=(A,CAP,FORCE,B)):
    """Energy already planned for later intervals takes priority.

    Extra AC MWh held after slot i must fit the storage headroom after slot i,
    and must be releasable in subsequent non-charging positive D-1 slots.
    Minima propagated backwards protect the entire path including a later charge.
    """
    eta=np.sqrt(RTE)
    spare=np.where((l<1.e-9)&(px>0),np.maximum(mw/12-g,0),0.)
    room=np.zeros(len(g))
    first,stop,force,last=window
    if not 0<=first<stop<=force<last<=len(g):raise ValueError("invalid timing window")
    for t in range(last-2,first-1,-1):
        room[t]=max(0,min((mwh-s[t])*eta,mwh*reserve*eta,spare[t+1]+room[t+1]))
    return room,spare

def defer(g,l,s,px,mw,mwh,signal,threshold=300.,reserve=.2,window=(A,CAP,FORCE,B)):
    if not 0<=reserve<=1 or len(g)!=288 or len(signal)!=288:raise ValueError("timing rule")
    first,stop,force,last=window
    room,spare=feasible_carry(g,l,s,px,mw,mwh,reserve,window)
    carry=0.
    moved=g.copy()
    for t in range(first,last):
        # Decide each delivery separately. No future warning is available.
        if t>=force or signal[t]>threshold:
            new=max(0.,carry-spare[t])
        elif t<stop:
            new=min(room[t],carry+g[t])
        else:
            new=min(room[t],carry)
        if new>room[t]+1.e-6:raise AssertionError("unreachable state")
        moved[t]+=carry-new
        carry=new
    eta=np.sqrt(RTE)
    su=mwh*.5+np.cumsum(l*eta-moved/eta)
    if (abs(carry)>1.e-6 or abs(moved.sum()-g.sum())>1.e-5 or np.max(moved)>mw/12+1.e-5 or
        moved.min()<-1.e-5 or np.min(su)<-1.e-5 or np.max(su)>mwh+1.e-5 or abs(su[-1]-mwh*.5)>1.e-5 or
        np.min(su-s)<-1.e-5 or np.max(su-s)>reserve*mwh+1.e-5 or np.minimum(l,moved).max()>1.e-5):
        raise AssertionError("infeasible deferral")
    return moved

def simulate():
    dates=["registry","opportunities","energy","membership"]
    sig=dict(code=code_hash("deferral","inventory","energy"),inputs={k:sha(DATA/(k+".parquet")) for k in dates})
    state=STATE/"deferral.json"
    dest=DATA/"deferral.parquet"
    old=read(state,{})
    if old.get("sig")==sig and dest.exists() and sha(dest)==old["hash"]:return pd.read_parquet(dest)
    m=pd.read_parquet(DATA/"opportunities.parquet")
    labels=pd.read_parquet(DATA/"membership.parquet")
    a=labels[labels.as_at.eq(FIRST)&labels.classifiable].set_index("duid").strategy
    reg=pd.read_parquet(DATA/"registry.parquet")
    reg=reg[reg.day.between("2026-10-01","2026-11-30")&reg.duid.isin(a.index)].copy()
    reg=reg.join(pd.read_parquet(DATA/"energy.parquet").set_index(["day","duid"])[["pd_value"]],on=["day","duid"])
    markets=dict(tuple(m.groupby(["day","region"])))
    rows=[]
    for (d,regid),units in reg.groupby(["day","region"]):
        x=markets[(d,regid)].sort_values("period")
        if len(x)!=288 or not x.evening.iloc[A:B].all() or x.evening.sum()!=B-A:raise ValueError("time grid")
        for time in [15,30]:
            if x.iloc[A:B]["p5_"+str(time)].isna().any():raise ValueError("P5 prices absent")
            if (x.iloc[A:B]["proc_"+str(time)]>x.start.iloc[A:B]-pd.Timedelta(minutes=time)).any():raise ValueError("P5 late")
        actual=x.RRP.to_numpy()
        planned=x.pd_rrp.to_numpy()
        if not np.array_equal(planned,np.repeat(planned[::6],6)):raise AssertionError("D-1 not half-hourly")
        for r in units.itertuples():
            g,l,_,cash,_=price_cycle(planned[::6],actual,r)
            if not np.isclose(r.pd_value,cash.sum(),atol=.0001,rtol=0):raise AssertionError(("independent schedule",d,r.duid))
            s=r.mwh*.5+np.cumsum(l*np.sqrt(RTE)-g/np.sqrt(RTE))
            for name,(key,threshold,reserve) in VARIANTS.items():
                sigs=np.zeros(len(g)) if key=="none" else x[key].to_numpy()
                moved=defer(g,l,s,planned,r.mw,r.mwh,sigs,threshold,reserve)
                delta=moved-g
                gain=delta*actual*r.gen_lf
                rows.append(dict(day=d,region=regid,duid=r.duid,strategy=a[r.duid],plan=name,reserve=reserve,mw=r.mw,mwh=r.mwh,
                  evening_peak=actual[A:B].max(),event=actual[A:B].max()>300,extreme=actual[A:B].max()>1000,base=cash.sum()/r.mw,
                  value=(cash.sum()+gain.sum())/r.mw,delta=gain.sum()/r.mw,moved=delta.clip(0).sum(),
                  additional_on_spike=delta[actual>300].sum(),spike_gain=gain[actual>300].sum()/r.mw,
                  forecast_hits=int((sigs[A:B]>threshold).sum()),max_stored_extra=np.max(np.cumsum(-delta))/np.sqrt(RTE)))
    z=pd.DataFrame(rows)
    if len(z)!=len(reg)*len(VARIANTS) or reg.day.nunique()!=61:raise ValueError("policy panel")
    store_frame(z,dest)
    dump(state,dict(sig=sig,hash=sha(dest),observations=len(z)))
    return z

def results(z):
    keys=["day","region","duid","reserve"]
    a=z.join(z[z.plan.str.startswith("clock")].set_index(keys).delta.rename("blind"),on=keys,validate="m:1")
    if a.blind.isna().any():raise ValueError("need equal hold-back sizes")
    a["lift"]=a.delta-a.blind
    a["changed"]=a.moved.gt(1.e-6)
    a["won"]=a.delta.gt(.00001)
    a["lost"]=a.delta.lt(-.00001)
    a["moved_per_mw"]=a.moved/a.mw
    day=a.groupby(["plan","day","region"],as_index=False).agg(units=("duid","nunique"),changed=("changed","sum"),delta=("delta","mean"),
                against_clock=("lift","mean"),peak=("evening_peak","first"),moved_mwh=("moved","sum"),extra_spike_mwh=("additional_on_spike","sum"),
                base=("base","mean"),value=("value","mean"))
    write(day,"timing_policy_daily")
    by=[]
    rng=np.random.default_rng(203)
    for key,t in a.groupby("plan"):
        for name,f in [("all",t),("changed",t[t.changed]),("ordinary evening",t[~t.event]),("spike evening",t[t.event]),
                       ("extreme evening",t[t.extreme]),("without 12 October",t[t.day.ne("2026-10-12")]),
                       *list(t.groupby("region")),*list(t.groupby("strategy")),*list(t.groupby(t.day.str.slice(0,7)))]:
            if f.empty:continue
            result=dict(plan=key,sample=name,units=f.duid.nunique(),observations=len(f),regions=f.region.nunique(),changed=int(f.changed.sum()),
                        won=int(f.won.sum()),lost=int(f.lost.sum()),base=f.base.mean(),value=f.value.mean(),moved_mwh=f.moved.sum(),
                        incremental_spike_mwh=f.additional_on_spike.sum(),mean_moved_mwh_mw=f.moved_per_mw.mean(),spike_rate=f.spike_gain.mean(),
                        gain=f.delta.mean(),against_clock=f.lift.mean(),lowest=f.delta.min(),highest=f.delta.max(),
                        **bootstrap_dates(f[["day","delta"]],rng))
            ci=bootstrap_dates(f[["day","lift"]].rename(columns={"lift":"delta"}),rng)
            result["lift_low"]=ci["lo"];result["lift_high"]=ci["hi"]
            by.append(result)
    output=pd.DataFrame(by)
    write(output,"timing_policy")
    per=a.groupby(["plan","duid","region","strategy"],as_index=False).agg(days=("day","nunique"),changed=("changed","sum"),wins=("won","sum"),
                    delta=("delta","mean"),against_clock=("lift","mean"),moved_mwh=("moved","sum"),extra_spike_mwh=("additional_on_spike","sum"),
                    base=("base","mean"),value=("value","mean"))
    write(per,"timing_policy_units")
    print(output[output["sample"].eq("all")][["plan","observations","changed","gain","lo","hi","against_clock","lift_low","lift_high"]].round(4).to_string(index=False))

def run():
    with own("deferral"):
        measure(32_000_000,"hypothetical timing")
        z=simulate()
        results(z)
        print("Policy checks complete",len(z),measure(stage="counterfactual complete")["bytes"])

if __name__=="__main__":run()
