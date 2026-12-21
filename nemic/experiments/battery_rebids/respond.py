"""Incremental test of advancing an already planned sale after a P5 warning.

A post-analysis extension of the reserve experiment. A predispatch schedule,
known unit ratings and the warning for the delivery are the only inputs to
the edit. Actual prices enter the scoring function only. It does not simulate
dispatch or submission of a market bid.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from .common import DATA, EVIDENCE, STATE, read, dump, sha, code_hash
from .profiles import FIRST, write
from .inventory import inventory_solve
from .energy import RTE
from .replay import bootstrap_dates
from .uncertainty import infer
from .storage import measure
from .runner import own

SCENARIOS={
    # lead minutes before interval start, warning threshold, maximum drawn
    # from the original inventory path, and last usable delivery
    "T30":(30,300.,.20,288),"T15":(15,300.,.20,288),"T5":(5,300.,.20,288),
    "T30_small":(30,300.,.10,288),"T30_large":(30,300.,.30,288),
    "T30_high":(30,1000.,.20,288),"T30_evening":(30,300.,.20,204),
    "day_ahead":(None,300.,.20,288),
}
EPS=1.e-8


def advance(g,l,prices,warning,mw,mwh,threshold=300.,limit=.20,first=0,last=288):
    """Move later scheduled MWh to an alerted delivery, cheapest forecast first.

    For a swap from j to t<j only the states after t,...,j-1 change. Protect
    both physical energy and the deviation limit across all of those states.
    A later warning never changes the delivery instruction already made.
    """
    if (len(g)!=288 or any(len(a)!=len(g) for a in [l,prices,warning]) or
        not 0<=first<last<=288 or not 0<=limit<=1 or min(mw,mwh)<=0 or
        not all(np.isfinite(a).all() for a in (g,l,prices,warning))):
        raise ValueError("incomplete sale inputs")
    eta=np.sqrt(RTE)
    s=mwh*.5+np.cumsum(l*eta-g/eta)
    if (s.min()<-1e-5 or s.max()>mwh+1e-5 or abs(s[-1]-.5*mwh)>1e-5
        or np.max(np.minimum(g,l))>1e-5 or g.max()>mw/12+1e-5
        or min(l.min(),g.min()) < -1e-6):
        raise ValueError("infeasible starting schedule")
    margin=np.minimum(s,mwh*limit)*eta
    y=g.copy()
    ordered=np.argsort(prices,kind="stable")
    candidates=ordered[(ordered<last)&(g[ordered]>EPS)]
    # Iterate in delivery order. Each step reads only its own warning.
    for t in np.flatnonzero(warning[first:last]>threshold)+first:
        if l[t]>EPS or prices[t]<=0:continue
        room=min(mw/12-y[t],margin[t])
        if room<=EPS:continue
        for j in candidates:
            if prices[j]>=warning[t]:break
            if j<=t or y[j]<=EPS:continue
            move=min(room,y[j],margin[t:j].min())
            if move<=EPS:continue
            y[j]-=move
            y[t]+=move
            margin[t:j]-=move
            room-=move
            if room<=EPS:break
    after=mwh*.5+np.cumsum(l*eta-y/eta)
    if (abs(y.sum()-g.sum())>1e-6 or np.any(y[:first]!=g[:first]) or np.any(y[last:]!=g[last:])
        or y.min()<-1e-6 or y.max()>mw/12+1e-5 or np.minimum(y,l).max()>1e-5
        or after.min()<-1e-5 or after.max()>mwh+1e-5 or (s-after).min()<-1e-5
        or (s-after).max()>limit*mwh+1e-5 or abs(after[-1]-s[-1])>1e-5
        or ((y>g+1e-6)&(warning<=threshold)).any()):
        raise ValueError("infeasible advance")
    return y


def inputs():
    prior=read(STATE/"policy_extension.json")
    sources=prior["sig"]["inputs"]
    if (prior["hash"]!=sha(DATA/"policy_extension.parquet") or
        prior["sig"]["code"]!=code_hash("extensions","deferral","energy","inventory")):
        raise ValueError("prior reserve simulation changed")
    for k,v in sources.items():
        if sha(DATA/(k+".parquet"))!=v:raise ValueError(("input changed",k))
    def table(k):return pd.read_parquet(DATA/(k+".parquet"))
    roster=table("registry")
    fixed=table("discovery_fixed")
    labels=fixed[fixed.classifiable][["duid","strategy"]]
    r=roster[roster.day.gt(FIRST)].merge(labels,on="duid",validate="m:1")
    base=table("policy_extension")
    base=base[base.plan.eq("T30")&base.window.eq("day")][["day","duid","base","delta"]]
    r=r.merge(base,on=["day","duid"],validate="1:1",how="left")
    m=table("complete_prices")
    m=m[m.day.gt(FIRST)&m.region.ne("TAS1")].sort_values(["day","region","period"])
    if (len(r)!=55*81 or r.base.isna().any() or r.delta.isna().any() or len(m)!=4*81*288 or
        not r.groupby("duid").day.nunique().eq(81).all() or m.duplicated(["region","end"]).any()):
        raise ValueError("unequal schedule sample")
    for t in [30,15,5]:
        proc=m[f"proc_{t}"]
        if proc.isna().any() or (proc>m.start-pd.Timedelta(minutes=t)).any():
            raise ValueError("late price record")
    return r,m,dict(sources=sources,previous=prior["hash"],code=code_hash("respond","inventory","energy","replay","uncertainty"))


def simulate(roster,m):
    by_area=dict(tuple(m.groupby(["day","region"])))
    results=[];legs=[]
    for (day,region),reg in roster.groupby(["day","region"]):
        x=by_area[(day,region)]
        actual=x.RRP.to_numpy()
        pd5=x.pd_rrp.to_numpy()
        if not (np.array_equal(x.period,np.arange(1,289)) and np.isfinite(actual).all()
                and np.array_equal(pd5,np.repeat(pd5[::6],6))):
            raise ValueError("price alignment")
        signal={h:x[f"p5_{h}"].to_numpy() for h in [30,15,5]}
        signal[None]=pd5
        for r in reg.itertuples():
            gen,load,_=inventory_solve(pd5[::6],r.mw,r.load_mw,r.mwh,r.gen_lf,r.load_lf)
            g=np.repeat(gen/6,6)
            l=np.repeat(load/6,6)
            base=np.dot(g*r.gen_lf-l*r.load_lf,actual)/r.mw
            if abs(base-r.base)>.00001:raise ValueError("day-ahead plan mismatch")
            key=dict(day=day,region=region,duid=r.duid,strategy=r.strategy,mw=r.mw)
            for name,(h,threshold,limit,last) in SCENARIOS.items():
                first=144 if last==204 else 0
                w=signal[h]
                y=advance(g,l,pd5,w,r.mw,r.mwh,threshold,limit,first,last)
                net=y-g
                cash=net*actual*r.gen_lf/r.mw
                pos=net>EPS
                neg=net<-EPS
                z=np.where(pos,net,0)
                if name=="T30":
                    for t in np.flatnonzero(pos|neg):
                        leg=x.iloc[t]
                        legs.append(dict(**key,period=t+1,end=leg.end,cut=leg.start-pd.Timedelta(minutes=h),
                            processing=leg.proc_30,p5=w[t],pd_rrp=pd5[t],planned_mwh=g[t],edited_mwh=y[t],
                            delta_mwh=net[t],RRP=actual[t],gen_lf=r.gen_lf,gain=cash[t]))
                results.append(dict(**key,rule=name,base=base,gain=cash.sum(),reserve=r.delta,
                    changed=bool(pos.any()),increases=pos.sum(),reductions=neg.sum(),moved=z.sum(),
                    signalled=int((w[first:last]>threshold).sum()),true_increases=(pos&(actual>300)).sum(),
                    additions=cash[pos].sum(),offsets=cash[neg].sum(),severe=cash[actual>1000].sum(),
                    spike=cash[actual>300].sum(),peak=actual[first:last].max(),
                    depth=np.cumsum(net).max()/(r.mwh*np.sqrt(RTE))))
    return pd.DataFrame(results),pd.DataFrame(legs)


def compare(f):
    rng=np.random.default_rng(816)
    rows=[];blocks=[]
    for name,g in f.groupby("rule"):
        d=g.groupby("day").gain.mean()
        blocks.extend(infer(d,name,"AUD per MW-day",rng))
        if name=="T30":
            blocks.extend(infer((g.gain-g.reserve).groupby(g.day).mean(),"T30 versus full reserve","AUD per MW-day",rng))
        best=d.idxmax()
        cuts=[("all",g),("ordinary",g[g.peak.le(300)]),("spike",g[g.peak.gt(300)]),
              ("extreme",g[g.peak.gt(1000)]),("without Oct 12",g[g.day.ne("2026-10-12")]),
              ("without best date",g[g.day.ne(best)]),("without best 3 dates",g[~g.day.isin(d.nlargest(3).index)]),
              ("November onwards",g[g.day.ge("2026-11-01")]),*list(g.groupby("strategy")),
              *list(g.groupby("region")),*list(g.groupby(g.day.str[:7]))]
        for label,u in cuts:
            if not len(u):continue
            h,price,limit,_=SCENARIOS[name]
            b=bootstrap_dates(u[["day","gain"]].rename(columns={"gain":"delta"}),rng)
            counts=u.groupby("day").gain.mean()
            by_unit=u.groupby("duid").gain.mean()
            rows.append(dict(rule=name,sample=label,lead=h,price=price,limit=limit,units=len(by_unit),
                observations=len(u),changed=int(u.changed.sum()),won=int(u.gain.gt(.00001).sum()),
                lost=int(u.gain.lt(-.00001).sum()),units_ahead=by_unit.gt(.00001).sum(),
                days_ahead=counts.gt(.00001).sum(),days_behind=counts.lt(-.00001).sum(),
                base=u.base.mean(),gain=u.gain.mean(),value=(u.base+u.gain).mean(),
                increases=u.increases.sum(),true_increases=u.true_increases.sum(),reductions=u.reductions.sum(),
                mean_mwh_mw=(u.moved/u.mw).mean(),additions=u.additions.mean(),offsets=u.offsets.mean(),
                spike=u.spike.mean(),severe=u.severe.mean(),maximum_depth=u.depth.max(),
                best_day=counts.idxmax(),best=counts.max(),worst_day=counts.idxmin(),worst=counts.min(),**b))
    return pd.DataFrame(rows),pd.DataFrame(blocks)


def run():
    with own("respond"):
        measure(14_000_000,"sale advance sensitivity")
        roster,market,digest=inputs()
        f,legs=simulate(roster,market)
        if len(f)!=55*81*len(SCENARIOS) or f.duplicated(["duid","day","rule"]).any():
            raise ValueError("incomplete schedule set")
        result,blocks=compare(f)
        main=f[f.rule.eq("T30")].copy()
        if legs.duplicated(["duid","end"]).any() or (legs.processing>legs.cut).any():
            raise ValueError("price dates or duplicate")
        check=legs.groupby(["duid","day"]).agg(cash=("gain","sum"),net=("delta_mwh","sum"))
        matching=main.set_index(["duid","day"]).join(check)
        if ((matching.gain-matching.cash.fillna(0)).abs().max()>1e-6 or
           check.net.abs().max()>1e-5 or matching.changed.ne(matching.cash.notna()).any()):
            raise ValueError("changed sales ledger")
        totals=main.groupby(["duid","region","strategy"],as_index=False).agg(
            days=("day","size"),changed=("changed","sum"),base=("base","mean"),gain=("gain","mean"),
            reserve=("reserve","mean"),increases=("increases","sum"),reductions=("reductions","sum"),
            true_increases=("true_increases","sum"),advanced_mwh=("moved","sum"),peak_fraction=("depth","max"))
        daily=f.groupby(["day","region","rule"],as_index=False).agg(
            units=("duid","size"),changed=("changed","sum"),gain=("gain","mean"),base=("base","mean"),
            increases=("increases","sum"),true_increases=("true_increases","sum"),
            additions=("additions","mean"),offsets=("offsets","mean"),moved=("moved","sum"))
        artifacts={"response_tests":result,"response_blocks":blocks,"response_units":totals,
            "response_days":daily,"response_changes":legs,"response_panel":main}
        for k,u in artifacts.items():write(u,k)
        digest.update(observations=len(f),output={k:sha(EVIDENCE/(k+".csv")) for k in artifacts})
        dump(STATE/"response_test.json",digest)
        print(result[result["sample"].eq("all")][
            "rule changed won lost units_ahead days_ahead gain lo hi mean_mwh_mw best_day best worst_day worst".split()
             ].round(4).to_string(index=False),flush=True)
        print("Paired schedule-days",len(f),"net changes",len(legs),measure(stage="sale timing replay complete")["bytes"])


if __name__=="__main__":run()
