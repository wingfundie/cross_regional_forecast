"""Price-taking benchmarks, intentionally outside both unsupervised models."""
from __future__ import annotations

from functools import lru_cache
import sys,warnings
import pandas as pd
import numpy as np
from scipy import sparse
from scipy.optimize import linprog,OptimizeWarning

from .common import DATA,DAILY,STATE,dates,guard,dump,sha,read,code_hash,utc
from .native import store_frame
from .runner import own
from .inventory import inventory_solve

RTE=.86
CYCLES=1.5

def power_integral(p0,p1):
    """Discharge and withdrawal MWh over 5 minutes, linear ramp including sign changes."""
    a=np.asarray(p0,dtype=float)
    b=np.asarray(p1,dtype=float)
    def above(a,b):
        same=(a>=0)&(b>=0)
        return np.where(same,(a+b)/24,np.maximum(a,b).clip(0)**2/np.maximum(np.abs(a-b),1e-12)/24)
    return above(a,b),above(-a,-b)

@lru_cache(12)
def system(n,efficiency=RTE):
    # Decision variables are scheduled MWh exported, MWh imported and ending MWh.
    e=np.sqrt(efficiency)
    eye=sparse.eye(n,format="csr")
    flow=eye-sparse.diags(np.ones(n-1),-1,shape=(n,n))
    equality=sparse.hstack([eye/e,-eye*e,flow],format="csc")
    upper=sparse.csc_matrix(np.r_[np.ones(n)/e,np.zeros(2*n)][None,:])
    return equality,upper

def solve(prices,mw,charge,capacity,lf_g,lf_l,efficiency=RTE,cycles=CYCLES,
          initial=.5,gen_cap=None,load_cap=None):
    """Energy-only LP with a half-full round trip and separate directional losses.

    Discharge is unavailable at nonpositive model prices. This conservative operating
    rule precludes simultaneous pumping/generation even through negative prices.
    """
    price=np.asarray(prices,dtype=float)
    n=len(price)
    if not (n in (48,288) and np.all(np.isfinite(price))):raise ValueError("A full day is required")
    if min(mw,charge,capacity,lf_g,lf_l,efficiency)<=0 or not (0<=initial<=1):raise ValueError("plant bounds")
    dt=24/n
    e0=initial*capacity
    if lf_g*efficiency>=lf_l:raise ValueError("Positive-price wash cycle possible with these losses")
    gen=np.where(price>0,np.minimum(mw,mw if gen_cap is None else gen_cap),0)*dt
    load=np.broadcast_to(np.minimum(charge,charge if load_cap is None else load_cap),(n,))*dt
    ub=np.r_[gen,load,np.full(n,capacity)]
    lb=np.zeros(n*3)
    lb[-1]=ub[-1]=e0
    A,B=system(n,efficiency)
    b=np.zeros(n);b[0]=e0
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",category=OptimizeWarning,message="Unrecognized options.*")
        res=linprog(np.r_[-price*lf_g,price*lf_l,np.zeros(n)],A_ub=B,b_ub=[cycles*capacity],
                    A_eq=A,b_eq=b,bounds=np.column_stack((lb,ub)),method="highs",
                    options={"threads":1,"presolve":True})
    if not res.success:raise ValueError(res.message)
    g,l,s=np.split(res.x,3)
    residual=np.max(np.abs(A@res.x-b))
    if np.max(np.minimum(g,l))>1e-6 or residual>1e-5 or abs(s[-1]-e0)>1e-5 or g.sum()>cycles*capacity*np.sqrt(efficiency)+1e-5:
        raise AssertionError("Inventory/throughput check")
    return g,l,s

def price_cycle(forecast,actual,r,**kw):
    g,l,s=inventory_solve(forecast,r.mw,r.load_mw,r.mwh,r.gen_lf,r.load_lf,**kw)
    factor=288//len(g)
    gen=np.repeat(g/factor,factor)
    load=np.repeat(l/factor,factor)
    planned=np.dot(forecast,g*r.gen_lf-l*r.load_lf)
    value=actual*(gen*r.gen_lf-load*r.load_lf)
    return gen,load,s,value,planned

def day_values(day,reg,market,pre):
    out=[];event=[]
    for region,rs in reg.groupby("region"):
        px=market[market.region.eq(region)].sort_values("period")
        prices=px.RRP.to_numpy()
        fore=pre[pre.REGIONID.eq(region)].sort_values("end")
        fc=fore.RRP.to_numpy()
        if len(prices)!=288 or len(fc)!=48 or not np.array_equal(px.end.to_numpy()[5::6],fore.end.to_numpy()):raise ValueError(day)
        alert=prices>300
        severe=prices>1000
        for r in rs.itertuples():
            if not np.isfinite([r.mw,r.load_mw,r.mwh,r.gen_lf,r.load_lf]).all() or min(r.mw,r.load_mw,r.mwh)<=0:continue
            rec={"duid":r.duid,"day":day,"region":region}
            trace={"period":np.arange(1,289)[alert],"duid":r.duid,"day":day}
            for label,p in [("perfect",prices),("pd",fc)]:
                g,l,s,v,plan=price_cycle(p,prices,r)
                rec.update({label+"_value":v.sum(),label+"_dis":g.sum(),label+"_charge":l.sum(),
                            label+"_planned":plan,label+"_event":v[alert].sum(),label+"_severe":v[severe].sum(),
                            label+"_event_dis":g[alert].sum(),label+"_severe_dis":g[severe].sum()})
                trace[label+"_mw"]=12*(g[alert]-l[alert])
            if alert.any():event.append(pd.DataFrame(trace))
            out.append(rec)
    return pd.DataFrame(out),pd.concat(event,ignore_index=True) if event else pd.DataFrame(columns=["day","period","duid","perfect_mw","pd_mw"])

def run():
    reg=pd.read_parquet(DATA/"registry.parquet")
    market=pd.read_parquet(DATA/"market.parquet")
    pre=pd.read_parquet(DATA/"pd.parquet")
    signature={"code":code_hash("energy","inventory"),"inputs":{a:sha(DATA/(a+".parquet")) for a in ("market","registry","pd")}}
    pieces=[];traces=[]
    with own("energy"):
        for d in dates():
            day=str(d)
            base=DAILY/d.strftime("%Y%m%d")
            meta=STATE/"energy"/(day+".json")
            paths=[base/"lp.parquet",base/"lp_events.parquet"]
            done=read(meta,{})
            if done.get("signature")!=signature or not all(p.exists() and sha(p)==done["outputs"][p.name] for p in paths):
                a,b=day_values(day,reg[reg.day.eq(day)],market[market.day.eq(day)],pre[pre.day.eq(day)])
                if len(a)!=reg.day.eq(day).sum():raise ValueError(("capacity missing",day))
                store_frame(a,paths[0]);store_frame(b,paths[1])
                dump(meta,dict(day=day,signature=signature,outputs={p.name:sha(p) for p in paths},completed=utc()))
                print(day,len(a),round(a.perfect_value.sum()),round(a.pd_value.sum()),flush=True)
            pieces.append(pd.read_parquet(paths[0]))
            if market[market.day.eq(day)].spike.any():
                v=pd.read_parquet(paths[1])
                if not v.empty:traces.append(v)
            if d.day in (1,15):guard(20_000_000,"energy")
        prices=pd.concat(pieces,ignore_index=True)
        if (prices.perfect_value<-1e-4).any():raise AssertionError("perfect below idle")
        store_frame(prices,DATA/"energy.parquet")
        store_frame(pd.concat(traces,ignore_index=True),DATA/"energy_tail.parquet")
        print(len(prices),guard(stage="energy"),flush=True)

if __name__=="__main__":run()
