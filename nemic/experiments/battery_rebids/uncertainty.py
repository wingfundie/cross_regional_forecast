"""Resample contiguous days for contrasts that exist on every tested date."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .profiles import write
from .storage import measure
from .outputs import csv
from .runner import own

def infer(samples,label,unit,rng):
    s=samples.sort_index()
    idx=pd.date_range(s.index.min(),s.index.max()).strftime("%Y-%m-%d")
    if not s.index.equals(idx) or s.isna().any():raise ValueError("missing or duplicated days")
    a=s.to_numpy(dtype=float)
    n=len(a)
    for k in (1,7,14):
        start=rng.integers(0,n,size=(5000,(n+k-1)//k,1))
        sampled=((start+np.arange(k))%n).reshape(5000,-1)[:,:n]
        lo,hi=np.quantile(a[sampled].mean(axis=1),[.025,.975])
        leave=(a.sum()-a)/(n-1)
        yield dict(contrast=label,unit=unit,days=n,start=s.index.min(),end=s.index.max(),block=k,reps=5000,
              difference=a.mean(),lo=lo,hi=hi,leave_low=leave.min(),leave_high=leave.max(),positive_days=int(np.sum(a>0)))

def run():
    with own("uncertainty"):
        measure(1_000_000,"contiguous windows")
        rng=np.random.default_rng(9191)
        f=csv("policy_days")
        out=[]
        for window,a in f.groupby("window"):
            if not a.groupby(["plan","day"]).units.sum().eq(55).all():raise ValueError("missing DUIDs")
            g=a.assign(total=a.gain*a.units).groupby(["day","plan"]).total.sum().unstack()/55
            for plan in ("T30","T15","T5","clock","T30_small","T30_large","T30_high"):
                out.extend(infer(g[plan],window+" "+plan+" minus baseline","AUD per MW-day",rng))
                if plan in ("T30","T15","T5"):out.extend(infer(g[plan]-g["clock"],window+" "+plan+" minus clock","AUD per MW-day",rng))
        w=csv("adaptive_daily").pivot(index="day",columns="model",values="mae")
        for base,method in [("d2","median21"),("T30_history","T30_with_group"),("T30_with_group","median21")]:
            out.extend(infer(100*(w[base]-w[method]),base+" MAE minus "+method,"percentage points",rng))
        for field,a in csv("later_daily").groupby("target"):
            t=a.pivot(index="day",columns="method",values="loss")
            if field=="release":pairs=[("lag2","mean21"),("mean21","strategy_blend")]
            else:pairs=[("lag2","median21"),("mean21","median21")]
            for x,y in pairs:
                out.extend(infer(t[x]-t[y],field+" "+x+" error minus "+y,"Brier" if field=="release" else "share",rng))
        z=pd.DataFrame(out)
        write(z,"date_blocks")
        print(z[(z.block==7)&z.contrast.str.contains("T30 minus|release mean21|MAE")].round(5).to_string(index=False))
if __name__=="__main__":run()
