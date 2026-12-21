"""Exact convex storage recursion for the energy-only linear program.

A concave terminal-inventory value function is represented by decreasing
marginal values (slope, MWh). Adding an interval is a max-plus convolution,
so we merge its two marginal blocks and trim inventory to [0, rated MWh].
Store the insertion coordinates for one backward pass. A cycle budget is a
single extra linear inequality. Bracket its multiplier, then interpolate
the adjacent optimal paths on the common supporting face of the LP.
"""
from __future__ import annotations
import os
import numpy as np
from .common import DATA

os.environ.setdefault("NUMBA_CACHE_DIR",str(DATA/"numba"))
from numba import njit

@njit(cache=True)
def _policy(buy,sell,c,d,capacity,start,penalty):
    n=len(c)
    rates=np.empty(n*2+2)
    qty=np.empty(n*2+2)
    lo=0;hi=0
    min_soc=start
    left=np.empty(n)
    right=np.empty(n)
    for t in range(n):
        # State before clipping can span [old_min - discharge, old_max + charge].
        origin=min_soc-d[t]
        for side in range(2):
            slope=penalty-sell[t] if side==0 else -buy[t]
            length=d[t] if side==0 else c[t]
            j=lo
            offset=origin
            while j<hi and rates[j]>=slope:
                offset+=qty[j];j+=1
            if side==0:left[t]=offset
            else:right[t]=offset
            if length>1.e-12:
                for k in range(hi,j,-1):
                    rates[k]=rates[k-1];qty[k]=qty[k-1]
                rates[j]=slope;qty[j]=length;hi+=1
        extra=max(-origin,0.)
        while lo<hi and extra>1.e-12:
            if qty[lo]<=extra+1.e-12:
                extra-=qty[lo];lo+=1
            else:
                qty[lo]-=extra;extra=0.
        min_soc=max(origin,0.)
        # Truncate the right tail and simultaneously account for reachable SOC.
        room=capacity-min_soc
        j=lo
        while j<hi and room>1.e-12:
            if qty[j]>room:qty[j]=room
            room-=qty[j];j+=1
        hi=j
    s=start;g=np.empty(n);l=np.empty(n)
    for t in range(n-1,-1,-1):
        # Unused discharge capacity and the filled purchase block are the
        # two sides of one signed inventory movement.
        g[t]=d[t]-min(d[t],max(0.,s-left[t]))
        l[t]=min(c[t],max(0.,s-right[t]))
        if g[t]<1.e-10:g[t]=0.
        if l[t]<1.e-10:l[t]=0.
        s+=g[t]-l[t]
    return g,l

@njit(cache=True)
def _bounded(buy,sell,c,d,capacity,start,limit):
    gu,lu=_policy(buy,sell,c,d,capacity,start,0.)
    if gu.sum()<=limit+1.e-8:return gu,lu
    lo=0.;hi=max(0.,np.max(sell)-np.min(buy))+1.
    gl,ll=_policy(buy,sell,c,d,capacity,start,hi)
    for _ in range(52):
        mid=.5*(lo+hi)
        g,l=_policy(buy,sell,c,d,capacity,start,mid)
        if abs(g.sum()-limit)<1.e-8:return g,l
        if g.sum()>limit:
            gu=g;lu=l;lo=mid
        else:
            gl=g;ll=l;hi=mid
        if hi-lo<1.e-10:break
    wt=(limit-gl.sum())/(gu.sum()-gl.sum())
    return gl+wt*(gu-gl),ll+wt*(lu-ll)

def inventory_solve(prices,mw,charge,capacity,lf_g,lf_l,efficiency=.86,cycles=1.5,
                    initial=.5,gen_cap=None,load_cap=None):
    p=np.asarray(prices,dtype=np.float64)
    if len(p) not in (48,288) or not np.isfinite(p).all():raise ValueError("Full unbroken price day required")
    if not (min(mw,charge,capacity,lf_g,lf_l,efficiency)>0 and 0<=initial<=1 and cycles>=0):
        raise ValueError("plant/throughput bounds")
    if lf_g*efficiency>=lf_l:raise ValueError("loss factors admit wash cycles")
    eta=np.sqrt(efficiency)
    dt=24/len(p)
    c=np.broadcast_to(np.minimum(charge,charge if load_cap is None else load_cap),p.shape).astype(float)*dt*eta
    d=np.where(p>0,np.minimum(mw,mw if gen_cap is None else gen_cap),0.)*dt/eta
    buy=p*lf_l/eta
    sell=p*lf_g*eta
    g,l=_bounded(buy,sell,c,d,float(capacity),float(initial*capacity),float(cycles*capacity))
    storage=initial*capacity+np.cumsum(l-g)
    if (np.max(np.minimum(g,l))>1.e-6 or storage.min()<-1.e-5 or storage.max()>capacity+1.e-5
        or abs(storage[-1]-initial*capacity)>1.e-5 or g.sum()>cycles*capacity+1.e-5 or
        np.min(g)<-1.e-6 or np.min(l)<-1.e-6 or np.max(g-d)>1.e-5 or np.max(l-c)>1.e-5):
        raise AssertionError("Storage path infeasible")
    return g*eta,l/eta,storage
