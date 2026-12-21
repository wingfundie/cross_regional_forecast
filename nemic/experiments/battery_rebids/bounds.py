"""A second energy bound with a convex within-interval time allocation.

In a negative-price interval it can pay to discharge in order to recharge later.
The restricted benchmark forbids such discharge. This relaxation permits both
directions to divide the available five minutes, subject to a time budget,
endpoint storage and the same daily throughput bound. It bounds the value of
any constant-power single-direction schedule with those plant assumptions.
"""
from __future__ import annotations
import sys,warnings
import numpy as np
import pandas as pd
from numba import njit
from scipy import sparse
from scipy.optimize import linprog,OptimizeWarning
from .inventory import _policy
from .common import DATA,STATE,DAILY,guard,code_hash,sha,dump,read,dates
from .native import store_frame
from .energy import system,RTE,CYCLES
from .runner import own

@njit(cache=True)
def convex_opt(buy,sell,c,d,capacity,start,penalty):
    # The graph has vertices (-d, (sell-lambda)d), (0,0), (c, -buy*c).
    # When the origin is below the chord, replace both slopes by that chord
    # and recover the operating time on each leg from the net state increment.
    left=sell-penalty
    blend=left>buy
    chord=(left*d+buy*c)/(c+d)
    sell0=np.where(blend,chord,left)
    buy0=np.where(blend,chord,buy)
    g,l=_policy(buy0,sell0,c,d,capacity,start,0.)
    frac=(l-g+d)/(c+d)
    return np.where(blend,d*(1.-frac),g),np.where(blend,c*frac,l)

@njit(cache=True)
def price_bounded(buy,sell,c,d,capacity,start,limit):
    gu,lu=convex_opt(buy,sell,c,d,capacity,start,0.)
    if gu.sum()<=limit+1.e-8:return gu,lu
    lo=0.;hi=max(0.,np.max(sell)-np.min(buy))+1.
    gl,ll=convex_opt(buy,sell,c,d,capacity,start,hi)
    for _ in range(54):
        mid=(lo+hi)/2
        g,l=convex_opt(buy,sell,c,d,capacity,start,mid)
        if abs(g.sum()-limit)<1.e-8:return g,l
        if g.sum()>limit:gu=g;lu=l;lo=mid
        else:gl=g;ll=l;hi=mid
        if hi-lo<1.e-10:break
    weight=(limit-gl.sum())/(gu.sum()-gl.sum())
    return gl+weight*(gu-gl),ll+weight*(lu-ll)

def time_share(prices,mw,load,mwh,gen_lf,load_lf,rte=RTE,cycles=CYCLES):
    eta=np.sqrt(rte)
    n=len(prices)
    if n not in (48,288) or min(mw,load,mwh,gen_lf,load_lf,rte)<=0 or cycles<0 or not np.isfinite(prices).all():
        raise ValueError("invalid energy input")
    t=24/n
    pc=np.asarray(prices,float)
    buy=pc*load_lf/eta
    sell=pc*gen_lf*eta
    c=np.full(n,load*eta*t)
    d=np.full(n,mw/eta*t)
    g,l=price_bounded(buy,sell,c,d,float(mwh),mwh*.5,mwh*cycles)
    s=mwh/2+np.cumsum(l-g)
    if (np.max(g/d+l/c)>1.+1.e-6 or min(g.min(),l.min(),s.min())< -1.e-6 or s.max()>mwh+1.e-6 or
            abs(s[-1]-mwh/2)>1.e-6 or g.sum()>mwh*cycles+1.e-6):
        raise ValueError("infeasible time share")
    return g*eta,l/eta,s

def reference(px,mw,load,mwh,gen_lf,load_lf,rte=RTE,cycles=CYCLES):
    n=len(px);t=24/n
    a,b=system(n,rte)
    diag=sparse.eye(n)
    duration=sparse.hstack([diag/(mw*t),diag/(load*t),sparse.csr_matrix((n,n))])
    A=sparse.vstack([b,duration],format="csc")
    c=np.r_[-px*gen_lf,px*load_lf,np.zeros(n)]
    limits=np.r_[cycles*mwh,np.ones(n)]
    target=np.r_[mwh/2,np.zeros(n-1)]
    ub=np.r_[np.full(n,mw*t),np.full(n,load*t),np.full(n,mwh)]
    lb=np.zeros(n*3)
    lb[-1]=ub[-1]=mwh/2
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",category=OptimizeWarning,message="Unrecognized options.*")
        res=linprog(c,A_ub=A,b_ub=limits,A_eq=a,b_eq=target,bounds=np.column_stack([lb,ub]),method="highs",options={"threads":1})
    if not res.success:raise ValueError(res.message)
    return -res.fun

def run():
    with own("bounds"):
        reg=pd.read_parquet(DATA/"registry.parquet")
        spot=pd.read_parquet(DATA/"market.parquet")
        ref=pd.read_parquet(DATA/"energy.parquet")
        sig=dict(code=code_hash("bounds","inventory","energy"),source={k:sha(DATA/f"{k}.parquet") for k in ["market","registry","energy"]})
        status=STATE/"time_share.json"
        p=DATA/"time_share.parquet"
        last=read(status,{})
        if last.get("sig")==sig and p.is_file() and sha(p)==last.get("sha256"):return
        guard(240_000_000,"time-share bound")
        cases=[];checks=[]
        rr=reg.merge(ref[["day","duid","perfect_value","pd_value"]],on=["day","duid"],validate="1:1")
        prices={(d,r):f.sort_values("period").RRP.to_numpy() for (d,r),f in spot.groupby(["day","region"])}
        for i,r in enumerate(rr.itertuples()):
            px=prices[r.day,r.region]
            args=(px,r.mw,r.load_mw,r.mwh,r.gen_lf,r.load_lf)
            g,l,s=time_share(*args)
            v=px*(r.gen_lf*g-r.load_lf*l)
            value=v.sum()
            if value+1.e-4<max(r.pd_value,r.perfect_value):
                raise ValueError(("envelope failure",r.duid,r.day,value,r.perfect_value,r.pd_value))
            if i%982==0 or r.pd_value>r.perfect_value+.0001:
                refval=reference(*args)
                checks.append(dict(day=r.day,duid=r.duid,value=value,reference=refval,difference=value-refval))
                if abs(value-refval)>.0001:raise ValueError(("reference failure",checks[-1]))
                print(r.day,r.duid,round(value-refval,7),flush=True)
            cases.append(dict(day=r.day,duid=r.duid,time_share=value,leg_overlap=int(((g>1.e-6)&(l>1.e-6)).sum()),
                              event=v[px>300].sum(),severe=v[px>1000].sum(),pd_exceeds_restricted=r.pd_value>r.perfect_value+.0001,
                              relaxation=value-r.perfect_value))
        z=pd.DataFrame(cases)
        store_frame(z,p)
        store_frame(pd.DataFrame(checks),DATA/"bound_checks.parquet")
        dump(status,dict(sig=sig,sha256=sha(p),n=len(z),check_cases=len(checks),max_error=max(abs(k["difference"]) for k in checks),
                         exceptions=int(z.pd_exceeds_restricted.sum())))
        print(len(z),z.pd_exceeds_restricted.sum(),z.relaxation.sum(),guard(stage="bound done"),flush=True)

if __name__=="__main__":run()
