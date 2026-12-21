"""Cross-check the specialized solver against SciPy HiGHS, including price ties."""
from __future__ import annotations

import time
import numpy as np
import pandas as pd

from .common import DATA,STATE,DAILY,dump,code_hash,sha
from .inventory import inventory_solve
from .energy import solve
from .native import store_frame

def certify():
    a=pd.read_parquet(DATA/"registry.parquet")
    p=pd.read_parquet(DATA/"market.parquet")
    f=pd.read_parquet(DATA/"pd.parquet")
    comp=[]
    ref=DATA/"reference_lp.parquet"
    if not ref.exists():
        # Replicate the original independent day-one HiGHS solutions on a clean build.
        dt=a.day.min()
        cases=[]
        for b in a[a.day.eq(dt)].itertuples():
            row=dict(day=dt,duid=b.duid)
            for label,price in (("perfect",p[(p.day==dt)&(p.region==b.region)].sort_values("period")),
                               ("pd",f[(f.day==dt)&(f.REGIONID==b.region)].sort_values("end"))):
                px=price.RRP.to_numpy()
                exp,imp,_=solve(px,b.mw,b.load_mw,b.mwh,b.gen_lf,b.load_lf)
                row[label+"_planned"]=np.dot(px,exp*b.gen_lf-imp*b.load_lf)
                row[label+"_dis"]=exp.sum()
            cases.append(row)
        store_frame(pd.DataFrame(cases),ref)
    if ref.exists():
        exact=pd.read_parquet(ref)
        for day,subset in exact.groupby("day"):
            g=a[a.day.eq(day)].set_index("duid")
            for r in subset.itertuples():
                b=g.loc[r.duid]
                for label in ["perfect","pd"]:
                    actual=p[(p.day==day)&(p.region==b.region)].sort_values("period").RRP.to_numpy()
                    if label=="perfect":px=actual
                    else:px=f[(f.day==day)&(f.REGIONID==b.region)].sort_values("end").RRP.to_numpy()
                    t=time.monotonic()
                    ex,im,sc=inventory_solve(px,b.mw,b.load_mw,b.mwh,b.gen_lf,b.load_lf)
                    v=np.dot(px,b.gen_lf*ex-b.load_lf*im)
                    eq=getattr(r,label+"_planned")
                    comp.append(dict(case=r.duid,label=label,objective_aud=v,reference_aud=eq,delta_aud=v-eq,
                                     delta_dis_mwh=ex.sum()-getattr(r,label+"_dis"),seconds=time.monotonic()-t))
        print("Real unit-day comparisons",len(comp),pd.DataFrame(comp).delta_aud.abs().max(),flush=True)
    rng=np.random.default_rng(986)
    for j in range(16):
        n=288 if j>=14 else 48
        px=rng.choice([-800,-20,0,45,150,900,23200],n).astype(float) if j%2==0 else rng.normal(100,200,n)
        kw=dict(efficiency=[.8,.86,.9][j%3],initial=[.1,.5,.95][j%3],cycles=[.33,1.,1.5,5.][j%4])
        if j%3==0:kw.update(gen_cap=rng.uniform(0,90,n),load_cap=rng.uniform(0,70,n))
        args=px,80.,60.,float(rng.uniform(45,215)),.987,.961
        lf_g=args[-2];lf_l=args[-1]
        g,l,s=inventory_solve(*args,**kw)
        x,y,z=solve(*args,**kw)
        v=np.dot(px,lf_g*g-lf_l*l)
        eq=np.dot(px,lf_g*x-lf_l*y)
        comp.append(dict(case="fixture "+str(j),label=str(n),objective_aud=v,reference_aud=eq,
                         delta_aud=v-eq,delta_dis_mwh=g.sum()-x.sum()))
        print(j,v-eq,flush=True)
    table=pd.DataFrame(comp)
    store_frame(table,DATA/"solver_checks.parquet")
    error=float(table.delta_aud.abs().max())
    dump(STATE/"solver_checks.json",dict(code=code_hash("inventory"),cases=len(comp),max_error=error,reference="HiGHS",pass_tolerance=error<.0001))
    if not error<.0001:raise ValueError("LP objective mismatch")

if __name__=="__main__":certify()
