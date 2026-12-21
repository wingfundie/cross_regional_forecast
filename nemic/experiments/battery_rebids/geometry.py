"""Discovery-only standardisation, curve distances and convex archetypes.

The reported alpha values are mixture coordinates. They are not posterior
probabilities and they do not identify owners, software or commercial terms.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from .profiles import SUPPLY,DEMAND,GEN,LOAD

# All inputs are observable on completed, routine historical days.
BLOCKS={
    "supply":(.23,["peak_cheap","peak_low","peak_top","t30_cheap","high_cheap","peak_cap"]),
    "shifts":(.18,["t30_release","t30_remove","cap_change","load_release","load_drop"]),
    "use":(.23,["cycles","solar_fraction","evening_fraction","power_sd","soc_at17","peak_full"]),
    "services":(.13,["fcas_intensity","fcas_frequency"]),
    "charge":(.08,["load50_rated","solar_cap"]),
}
CURVE_WEIGHT=.15

def simplex(z):
    """Euclidean projection on the probability simplex for each row."""
    a=np.atleast_2d(z)
    u=np.sort(a,axis=1)[:,::-1]
    cs=u.cumsum(axis=1)-1
    js=np.arange(1,u.shape[1]+1)
    idx=(u-cs/js>0).sum(axis=1)-1
    theta=cs[np.arange(len(a)),idx]/(idx+1)
    return np.maximum(a-theta[:,None],0)

def membership(x,centres,steps=130,warm=None):
    """Solve nonnegative least squares with coefficients summing to one."""
    k=len(centres)
    if warm is None:warm=np.full((len(x),k),1/k)
    cen=centres.mean(axis=0)
    z=centres-cen
    gram=z@z.T
    rhs=(x-cen)@z.T
    lip=max(np.linalg.eigvalsh(gram)[-1],1e-12)
    a=warm.copy(); y=a
    for i in range(steps):
        new=simplex(y-(y@gram-rhs)/lip)
        if i%10==9 and np.max(np.abs(new-a))<1e-8:
            a=new;break
        y=new+(i/(i+3))*(new-a)
        a=new
    return a

def fit_aa(x,k,seed=571,restarts=6,steps=90):
    """Alternating projected gradients on ||X - A B X||². Both A and B are convex."""
    best=None
    rng=np.random.default_rng(seed)
    base=x.mean(0)
    v=x-base
    spectral=max(np.linalg.eigvalsh(v.T@v)[-1],1e-12)
    for restart in range(restarts):
        ids=[int(np.argmax(np.sum(v*v,axis=1))) if not restart else int(rng.integers(len(v)))]
        while len(ids)<k:
            d=np.min(cdist(v,v[ids],"sqeuclidean"),axis=1)
            if d.sum()<1e-10:raise ValueError("insufficient distinct profiles")
            ids.append(int(np.argmax(d)) if not restart else int(rng.choice(len(v),p=d/d.sum())))
        b=np.eye(len(v))[ids]
        a=membership(v,b@v,35)
        prev=np.inf
        for it in range(steps):
            aa=a.T@a
            av=a.T@v
            lip=max(np.linalg.eigvalsh(aa)[-1]*spectral,1e-12)
            # With A fixed, the gradient has Lipschitz constant ||A||² ||X||².
            for _ in range(5):
                b=simplex(b-((aa@(b@v)-av)@v.T)/lip)
            z=b@v
            a=membership(v,z,14,a)
            obj=np.sum((v-a@z)**2)
            if prev-obj<1e-8*max(obj,1):break
            prev=obj
        a=membership(v,b@v)
        obj=np.sum((v-a@(b@v))**2)
        if best is None or obj<best[0]:best=obj,a,b,b@x
    return best

def align_labels(y,other,k):
    tab=np.zeros((k,k),int)
    np.add.at(tab,(other,y),1)
    i,j=linear_sum_assignment(-tab)
    mapping=np.empty(k,dtype=int);mapping[i]=j
    return mapping[other],mapping

def weights(prices,knots):
    """Empirical price mass at the nearest knot, no outcome or future prices."""
    t=np.asarray(knots,dtype=float)
    ix=np.searchsorted((t[1:]+t[:-1])/2,prices)
    n=np.bincount(ix,minlength=len(knots))
    if n.sum()==0:raise ValueError("no prices for curve metric")
    return n/n.sum()

def design(f):
    return np.column_stack([np.ones(len(f)),*[f.region.eq(r).astype(float) for r in ("NSW1","QLD1","SA1","VIC1")],
                            np.log2(f.hours.clip(.25,8)).to_numpy()])

class Geometry:
    """OOF-safe out-of-sample map frozen at the last discovery trading day."""

    def __init__(self,train,market,adjust=True,blocks=None,curves=True):
        self.blocks=blocks or BLOCKS
        self.cols=sum([list(cs) for wt,cs in self.blocks.values()],[])
        self.center=train[self.cols].median().fillna(0).to_numpy()
        self.adjust=adjust
        self.curves=curves
        raw=self.raw(train)
        mat=design(train)
        p=np.diag(np.r_[0.,np.full(mat.shape[1]-1,4.)])
        coef=np.linalg.solve(mat.T@mat+p,mat.T@raw)
        if not adjust:coef[1:]=0
        self.coef=coef
        resid=raw-mat@coef
        self.loc=np.median(resid,axis=0)
        q1,q3=np.percentile(resid,[25,75],axis=0)
        self.scale=np.maximum.reduce([(q3-q1)/1.349,np.std(resid,axis=0)*.6,np.full(len(self.cols),.025)])
        self.mul=np.concatenate([np.full(len(cs),np.sqrt(wt/len(cs))) for wt,cs in self.blocks.values()])
        self.contribution=[]
        ix=0
        for name,(wt,cs) in self.blocks.items():
            self.contribution.append((name,slice(ix,ix+len(cs))));ix+=len(cs)
        if not curves:return
        m=market[~market.event_day & ~market.region.eq("TAS1")]
        gw=weights(m.loc[m.hour.between(17,19),"RRP"],SUPPLY)
        lw=weights(m.loc[m.solar,"RRP"],DEMAND)
        self.w=np.r_[gw,lw]/2
        self.med=train[GEN+LOAD].median().fillna(0).to_numpy()
        self.ref=self.curve(train)
        d2=cdist(self.ref,self.ref,"cityblock")**2
        self.cm=d2.mean(0)
        matrix=-.5*(d2-self.cm[None,:]-self.cm[:,None]+self.cm.mean())
        vals,vecs=np.linalg.eigh(matrix)
        keep=np.flatnonzero(vals>1e-9)[::-1][:4]
        if len(keep)<1:raise ValueError("no curve variation")
        self.eig_fraction=vals[keep].sum()/vals[vals>1e-9].sum()
        self.basis=vecs[:,keep]/np.sqrt(vals[keep])
        projected=matrix@self.basis
        self.curve_coef=np.linalg.solve(mat.T@mat+p,mat.T@projected)
        if not adjust:self.curve_coef[1:]=0
        self.div=max(np.sqrt(np.sum(np.var(projected-mat@self.curve_coef,axis=0))),1e-8)
        self.contribution.append(("curves",slice(ix,ix+len(keep))))

    def raw(self,f):
        x=f[self.cols].to_numpy(dtype=float)
        return np.where(np.isfinite(x),x,self.center)
    def curve(self,f):
        a=f[GEN+LOAD].to_numpy(dtype=float)
        return self.w*np.where(np.isfinite(a),a,self.med)
    def transform(self,f):
        m=design(f)
        z=(self.raw(f)-m@self.coef-self.loc)/self.scale
        x=np.clip(z,-3,3)*self.mul
        if not self.curves:return x
        d2=cdist(self.curve(f),self.ref,"cityblock")**2
        proj=(-.5*(d2-self.cm[None,:]-d2.mean(1,keepdims=True)+self.cm.mean()))@self.basis
        extra=(proj-m@self.curve_coef)/self.div*np.sqrt(CURVE_WEIGHT)
        return np.column_stack([x,extra])

def tilt_values(train,f):
    """Observed routine retention pressure. No event outcomes, cash or price foresight."""
    use=[("prior_cheap",-1),("peak_full",1),("cycles",-1),("high_cheap",-1)]
    out={}
    for k,sign in use:
        ref=np.sort((train[k].dropna()*sign).to_numpy())
        v=(f[k]*sign).to_numpy(dtype=float)
        score=(np.searchsorted(ref,v,side="left")+np.searchsorted(ref,v,side="right"))/max(2*len(ref),1)
        out[k]=np.where(np.isfinite(v),score,np.nan)
    a=pd.DataFrame(out,index=f.index)
    return a.mean(axis=1).where(a.count(axis=1).eq(len(use)))
