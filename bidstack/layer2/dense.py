"""Memory-bounded nested lift for complete path-day tensors with constant block caps."""
import numpy as np
from numba import njit
from bidstack.config import DIURNAL_BLOCKS
EDGES=np.array([0]+[v[2] for v in DIURNAL_BLOCKS])

@njit(cache=True)
def project(curve,profile,out):
    # Scale incremental columns to target means, alternating with row ceilings.
    # Allocate residual deficits over spare row capacity to finish sparse cells.
    n=len(profile)
    need=np.empty(11)
    spare=np.empty(n)
    cap=curve[11]
    for i in range(n):
        out[i,11]=cap
        for j in range(11):out[i,j]=max(1e-5,profile[i,j])
    for p in range(24):
        for j in range(11):
            total=0.
            for i in range(n):total+=out[i,j]
            amount=max(0.,curve[j]-(curve[j-1] if j else 0.))*n
            need[j]=amount
            scale=amount/total if total else 0.
            for i in range(n):out[i,j]*=scale
        short=0.
        for i in range(n):
            total=0.
            for j in range(11):total+=out[i,j]
            scale=cap/total if total>cap else 1.
            spare[i]=max(0.,cap-total)
            short+=max(0.,total-cap)
            for j in range(11):
                out[i,j]*=scale
                need[j]-=out[i,j]
        if short<1e-8:break
    free=spare.sum()
    for i in range(n):
        cum=0.
        for j in range(11):
            cum+=out[i,j]+(max(0.,need[j])*spare[i]/free if free>1e-9 else 0.)
            out[i,j]=min(cap,cum)

@njit(cache=True)
def dense_lift(blocks,profiles,groups):
    # [days,5,entity,12] -> [days,36,entity,12], 24 hourly then 12 HH.
    days,_,size,_=blocks.shape
    out=np.empty((days,36,size,12))
    for d in range(days):
        for e in range(size):
            shape=profiles[groups[d],e]
            for b in range(5):
                a,z=EDGES[b],EDGES[b+1]
                project(blocks[d,b,e],shape[a:z],out[d,a:z,e])
            for i in range(6):
                a=24+2*i
                project(out[d,i+15,e],shape[a:a+2],out[d,a:a+2,e])
    return out
