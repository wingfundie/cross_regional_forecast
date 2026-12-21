"""Matched ex-post availability sensitivity with joint energy and ten FCAS markets.

Five-minute service prices and declared trapezia. Half-hour energy is constant
through six subintervals. Optimisation is exact on the specified finite grid,
conditional on realised availability, with no forward claim.
"""
from __future__ import annotations
from numba import njit
import numpy as np
import pandas as pd
import sys,time
from .common import DATA,DAILY,STATE,SERVICES,dump,read,sha,guard,code_hash
from .native import store_frame
from .checksources import target_days
from .runner import own
from .energy import RTE,CYCLES

# Two regulating sides per service, followed by four joint contingency trapezia.
ORDER=[]
for side in ("RAISE","LOWER"):
    ORDER.extend([(side+"REG","GEN"),(side+"REG","LOAD")])
    ORDER.extend([(side+svc,"BIDIRECTIONAL") for svc in ("1SEC","6SEC","60SEC","5MIN")])
GRID=32

@njit(cache=True)
def available(s,lo,hi):
    """Minimum of two sides of a trapezium across [lo, hi] in signed MW."""
    m,e,l,h,u,off=s[0],s[1],s[2],s[3],s[4],s[5]
    if m<=0. or off<=0. or lo<e-1.e-8 or hi>u+1.e-8:return 0.
    q=min(m,off)
    if l>e:q=min(q,m*(lo-e)/(l-e))
    if h<u:q=min(q,m*(u-hi)/(u-h))
    return max(0.,q)

@njit(cache=True)
def services(shapes,p0,up,down,px,real):
    """Optimise a regulation pair then jointly respect all four contingency slopes.

    Each competing raise service shares its own capability with raise regulation.
    The four contingencies are not stacked as simultaneous activations.
    Both extremes of the regulation band must fit each enabled trapezium.
    """
    rmax=min(up,max(available(shapes[0],p0,p0),available(shapes[1],p0,p0)))
    lmax=min(down,max(available(shapes[6],p0,p0),available(shapes[7],p0,p0)))
    nr=4 if rmax>0. and px[1]>0. else 0
    nl=4 if lmax>0. and px[6]>0. else 0
    best=0.;realised=0.
    for ar in range(nr+1):
        r=rmax*ar/4
        for al in range(nl+1):
            l=lmax*al/4
            planned=r*px[1]+l*px[6]
            value=r*real[1]+l*real[6]
            for c in range(4):
                if px[2+c]>0. and up>r:
                    q=min(up-r,available(shapes[2+c],p0-l,p0+r))
                    planned+=q*px[2+c]
                    value+=q*real[2+c]
                if px[7+c]>0. and down>l:
                    q=min(down-l,available(shapes[8+c],p0-l,p0+r))
                    planned+=q*px[7+c]
                    value+=q*real[7+c]
            if planned>best+1.e-10:
                best=planned;realised=value
    return best/12,realised/12

@njit(cache=True)
def rewards(plant,shapes,gen,load,fc,real,n):
    """Cache rewards for transitions sharing power and interior headroom."""
    mw,withdraw,energy,gf,lf,eta=plant
    shape=(48,n+1,n+1)
    fore=np.full(shape,-1.e60);cash=np.zeros(shape);anc=np.zeros(shape);fore_energy=np.full(shape,-1.e60)
    for t in range(48):
        a,b=t*6,(t+1)*6
        gmax=min(mw,gen[a:b].min())
        lmax=min(withdraw,load[a:b].min())
        has_fcas=shapes[a:b,:,0].max()>0.
        sp=fc[a:b,0].sum()/12
        act=real[a:b,0].sum()/12
        # Positive move consumes inventory. End inventory is i - move.
        for move in range(-n,n+1):
            p=move*energy*2/n*(eta if move>=0 else 1/eta)
            if p>gmax+1.e-7 or p< -lmax-1.e-7:continue
            gain=p*(gf if p>=0 else lf)
            known=False;f0=0.;v0=0.
            for i in range(max(0,move),min(n,n+move)+1):
                j=i-move
                # Headroom over a whole 5-min response at the most restrictive
                # of the six starting inventory levels in this half-hour.
                lo=(i-max(move,0)*5/6)*energy/n
                hi=(i-min(move,0)*5/6)*energy/n
                upper=min(mw,lo*12*eta)
                lower=min(withdraw,(energy-hi)*12/eta)
                up=max(0.,upper-p);down=max(0.,lower+p)
                flat=upper>=mw-1e-8 and lower>=withdraw-1e-8
                if flat and known:fee=f0;observed=v0
                else:
                    fee=0.;observed=0.
                    if has_fcas:
                        for k in range(a,b):
                            q,w=services(shapes[k],p,up,down,fc[k],real[k])
                            fee+=q;observed+=w
                    if flat:
                        known=True;f0=fee;v0=observed
                fore_energy[t,i,j]=gain*sp
                fore[t,i,j]=gain*sp+fee
                cash[t,i,j]=gain*act
                anc[t,i,j]=observed
    return fore,cash,anc,fore_energy

@njit(cache=True)
def route(value,n,cycle_budget):
    """Backward finite-horizon optimisation with exact throughput accounting."""
    terminal=n//2
    table=np.full((n+1,cycle_budget+1),-1.e60)
    table[terminal,:]=0.
    choices=np.full((48,n+1,cycle_budget+1),-1,dtype=np.int16)
    for time_left in range(48):
        t=47-time_left
        work=np.full_like(table,-1.e60)
        for i in range(n+1):
            for j in range(n+1):
                gain=value[t,i,j]
                if gain< -1.e40:continue
                cost=max(0,i-j)
                for budget in range(cost,cycle_budget+1):
                    v=table[j,budget-cost]+gain
                    if v>work[i,budget]+1.e-8:
                        work[i,budget]=v
                        choices[t,i,budget]=j
        table=work
    trace=np.empty(49,dtype=np.int16)
    trace[0]=terminal
    free=cycle_budget
    for t in range(48):
        j=choices[t,trace[t],free]
        if j<0:raise ValueError("No feasible route")
        free-=max(0,trace[t]-j)
        trace[t+1]=j
    if trace[-1]!=terminal or free<0:raise ValueError("Grid inventory")
    return table[terminal,cycle_budget],trace

def case(plant,shapes,gen,load,forecast,real,grid=GRID):
    if grid%2 or min(plant)<=0 or not np.isfinite(plant).all():raise ValueError("plant bounds")
    if not (np.isfinite(forecast).all() and np.isfinite(real).all()):raise ValueError("missing prices")
    y,energy,ancillary,energy_only=rewards(plant,shapes,gen,load,forecast,real,grid)
    budget=int(grid*CYCLES)
    objective,states=route(y,grid,budget)
    a,b=states[:-1],states[1:]
    idx=(np.arange(48),a,b)
    em=float(energy[idx].sum())
    fm=float(ancillary[idx].sum())
    if not np.isclose(y[idx].sum(),objective,atol=1e-6,rtol=0):raise AssertionError("grid objective")
    plan,other=route(energy_only,grid,budget)
    value=energy[np.arange(48),other[:-1],other[1:]].sum()
    if objective<plan-1.e-5 or fm< -1.e-5:raise AssertionError("joint value")
    return dict(joint_plan=objective,energy=em,fcas=fm,joint=em+fm,only_plan=plan,only=float(value),
                cycles=float(np.maximum(a-b,0).sum()/grid),cycles_only=float(np.maximum(other[:-1]-other[1:],0).sum()/grid))

def shape_arrays(f):
    t=f[~f.BIDTYPE.eq("ENERGY")]
    raw=t[["MAXAVAIL","ENABLEMENTMIN","LOWBREAKPOINT","HIGHBREAKPOINT","ENABLEMENTMAX","offered"]].to_numpy(float)
    ok=raw[:,0]>0
    if not np.isfinite(raw[ok]).all() or np.any(np.diff(raw[ok,1:5],axis=1)< -1.e-7):
        raise ValueError("malformed positive service trapezium")
    table=np.zeros((288,12,6))
    periods=t.PERIODID.to_numpy(int)-1
    svc=[ORDER.index(k) for k in zip(t.BIDTYPE,t.DIRECTION)]
    table[periods,svc]=np.nan_to_num(raw)
    def capacity(direction):
        a=f[f.BIDTYPE.eq("ENERGY")&f.DIRECTION.eq(direction)].sort_values("PERIODID")
        if len(a)!=288:raise ValueError("incomplete energy")
        return np.minimum(a.MAXAVAIL.to_numpy(float),a.offered.to_numpy(float))
    return table,capacity("GEN"),capacity("LOAD")

def trial(day,reg,spot,pdprice,grid=GRID):
    source=DAILY/day/"shapes.parquet"
    f=pd.read_parquet(source)
    fields=["RRP"]+[s+"RRP" for s in SERVICES]
    forecasts={};actual={}
    for region in reg.region.unique():
        a=spot[spot.region.eq(region)].sort_values("period")
        b=pdprice[pdprice.REGIONID.eq(region)].sort_values("end")
        if not np.array_equal(a.end.to_numpy()[5::6],b.end.to_numpy()):raise ValueError("joint clock")
        actual[region]=np.ascontiguousarray(a[fields].to_numpy(float))
        forecasts[region]=np.repeat(b[fields].to_numpy(float),6,axis=0)
    out=[]
    groups=f.groupby("DUID").indices
    for r in reg.itertuples():
        plant=np.array([r.mw,r.load_mw,r.mwh,r.gen_lf,r.load_lf,np.sqrt(RTE)],float)
        shape,g,l=shape_arrays(f.iloc[groups[r.duid]])
        result=dict(day=r.day,duid=r.duid,region=r.region,grid=grid,mw=r.mw,positive_service_intervals=int((shape[:,:,0].max(axis=1)>0).sum()))
        a=actual[r.region]
        for label,price in [("pd",forecasts[r.region]),("perfect",a)]:
            values=case(plant,shape,g,l,price,a,grid)
            result.update({label+"_"+k:v for k,v in values.items()})
        if (result["perfect_joint"]<result["pd_joint"]-.0001 or result["perfect_only"]<result["pd_only"]-.0001 or
                abs(result["perfect_joint"]-result["perfect_joint_plan"])>.0001):
            raise ValueError(("joint dominance",day,r.duid,result))
        out.append(result)
    return pd.DataFrame(out)

def run(requested=(),grid=GRID):
    reg=pd.read_parquet(DATA/"registry.parquet")
    spot=pd.read_parquet(DATA/"market.parquet")
    pdp=pd.read_parquet(DATA/"pd.parquet")
    common={k:sha(DATA/f"{k}.parquet") for k in ["registry","pd","market"]}
    common["code"]=code_hash("joint","energy")
    key=f"joint{grid}"
    rows=[]
    with own(key):
        for day in target_days():
            if requested and day not in requested:continue
            t=time.perf_counter()
            folder=DAILY/day
            stage=STATE/key/f"{day}.json"
            path=folder/f"{key}.parquet"
            sig=dict(common=common,shape=sha(folder/"shapes.parquet"),grid=grid)
            last=read(stage,{})
            if last.get("sig")!=sig or not path.exists() or sha(path)!=last["sha256"]:
                guard(12_000_000,key)
                d=str(pd.Timestamp(day).date())
                table=trial(day,reg[reg.day.eq(d)],spot[spot.day.eq(d)],pdp[pdp.day.eq(d)],grid)
                store_frame(table,path)
                dump(stage,dict(sig=sig,sha256=sha(path),units=len(table)))
                print(day,len(table),round(table.perfect_joint.sum()),round(table.pd_joint.sum()),round(time.perf_counter()-t,2),flush=True)
            rows.append(pd.read_parquet(path))
        if not requested:
            f=pd.concat(rows,ignore_index=True)
            store_frame(f,DATA/f"{key}.parquet")
            print(len(f),f.positive_service_intervals.gt(0).sum(),guard(stage=key+" done"),flush=True)

if __name__=="__main__":
    args=sys.argv[1:]
    run([x for x in args if x.isnumeric()],grid=next((int(x.split("=")[1]) for x in args if x.startswith("grid=")),GRID))
