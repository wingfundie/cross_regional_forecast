"""Leiden partitions of observable execution evidence. No provider inference."""
from __future__ import annotations
import random,sys
import pandas as pd
import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score,normalized_mutual_info_score,adjusted_mutual_info_score
from .common import DATA,STATE,guard,dump
from .cadence import EXTERNAL
from .profiles import FIRST,LAST,write
from .native import store_frame
from .runner import own

sys.path.insert(0,str(DATA/"deps"))
import igraph as ig

WEIGHTS={"full":(.38,.27,.07,.18,.10),"clock":(.70,0,0,.30,0),
         "no_text":(.55,0,0,.30,.15),"text":(0,.8,.2,0,0),"no_correlation":(.42,.30,.08,.20,0)}

def score(p,kind="full"):
    w=WEIGHTS[kind]
    z=np.column_stack([np.exp(-p.phase_w1/16),p.templates,p["format"],(p.excess/.25).clip(0,1),
                       (p.resid_correlation.where(p.shared_intervals>=576,0).fillna(0)/.35).clip(0,1)])
    return np.where(p.support,z@np.array(w),0)

def community(units,p,kind="full",threshold=.36,k=6,res=1.0,seed=7411,return_graph=False):
    u={v:i for i,v in enumerate(units)}
    idx=p.left.map(u).to_numpy();jdx=p.right.map(u).to_numpy()
    val=score(p,kind)
    mat=np.zeros((len(u),len(u)))
    mat[idx,jdx]=val
    mat[jdx,idx]=val
    rank=np.argsort(np.argsort(-mat,axis=1,kind="stable"),axis=1,kind="stable")
    use=(rank<k)&(rank.T<k)&(mat>=threshold)
    a,b=np.triu_indices(len(u),1)
    keep=use[a,b]
    edges=list(zip(a[keep].tolist(),b[keep].tolist()))
    gr=ig.Graph(n=len(u),edges=edges)
    gr.es["weight"]=mat[a[keep],b[keep]].tolist()
    ig.set_random_number_generator(random.Random(seed))
    if gr.ecount():
        partition=gr.community_leiden(objective_function="modularity",weights="weight",resolution=res,n_iterations=10)
        labels=np.array(partition.membership)
        modularity=float(gr.modularity(labels.tolist(),weights="weight",resolution=res))
    else:labels=np.arange(len(u));modularity=0.
    # A singleton is an unlinked unit, not a new execution family.
    ordered=sorted(set(labels),key=lambda k:(-np.sum(labels==k),np.flatnonzero(labels==k)[0]))
    label={k:("E"+str(j+1).zfill(2) if np.sum(labels==k)>1 else "*"+units[np.flatnonzero(labels==k)[0]]) for j,k in enumerate(ordered)}
    out=pd.Series([label[k] for k in labels],index=units,name="id")
    stats=dict(method=kind,threshold=threshold,neighbours=k,resolution=res,n=len(u),edges=len(edges),
               linked=int((~out.str.startswith("*")).sum()),communities=int(out[~out.str.startswith("*")].nunique()),
               modularity=modularity)
    if return_graph:return out,stats,mat,use,use[idx,jdx]
    return out,stats

def external(y,p):
    u=y.index.intersection(EXTERNAL)
    ref=pd.Series([EXTERNAL[i] for i in u],index=u)
    which=p.left.isin(u)&p.right.isin(u)
    stats=dict(ref_n=len(u),ari=adjusted_rand_score(ref,y.loc[u]),nmi=normalized_mutual_info_score(ref,y.loc[u]),
               ami=adjusted_mutual_info_score(ref,y.loc[u]))
    for prefix,mask in [("",which),("cross_",which&~p.same_participant&~p.same_station)]:
        pp=p.loc[mask]
        actual=pp.left.map(ref).eq(pp.right.map(ref))
        guess=pp.left.map(y).eq(pp.right.map(y))
        tp=int((guess&actual).sum())
        stats.update({prefix+"pairs":len(pp),prefix+"known_same":int(actual.sum()),prefix+"linked_pairs":int(guess.sum()),
                      prefix+"correct_pairs":tp,prefix+"precision":tp/guess.sum() if guess.sum() else np.nan,
                      prefix+"recall":tp/actual.sum() if actual.sum() else np.nan})
    return stats

def match_communities(prev,y):
    """Maximise overlap with discovery, leaving singletons and unmatched groups separate."""
    if prev is None:return y
    idx=y.index.intersection(prev.index)
    common=idx[(~prev.loc[idx].str.startswith("*"))&(~y.loc[idx].str.startswith("*"))]
    cross=pd.crosstab(y[common],prev[common])
    r,c=linear_sum_assignment(-cross.to_numpy())
    mapper={cross.index[i]:cross.columns[j] for i,j in zip(r,c) if cross.iat[i,j]>=2}
    top=max([int(i[1:]) for i in prev.unique() if i.startswith("E")]+[0])
    for k in sorted(y.unique()):
        if k not in mapper and not k.startswith("*"):
            top+=1;mapper[k]=f"E{top:02}"
    return y.replace(mapper)

def same_partition_score(y,y2):
    """Jaccard of other members of each community, including unlinked outcomes."""
    result={}
    for u in y.index:
        a=set(y.index[y==y[u]])-{u};b=set(y2.index[y2==y2[u]])-{u}
        result[u]=len(a&b)/len(a|b) if a or b else 1.
    return pd.Series(result)

def fast_nmi(x,y):
    ix=pd.factorize(x)[0];iy=pd.factorize(y)[0]
    return nmi_codes(ix,iy)
def nmi_codes(i,j):
    m=j.max()+1
    a=np.bincount(i*m+j,minlength=(i.max()+1)*m).reshape(-1,m)/len(i)
    p=a.sum(1);q=a.sum(0)
    b=np.outer(p,q)
    h=-np.dot(p,np.log(p+1e-12))-np.dot(q,np.log(q+1e-12))
    nz=a>0
    return 2*np.sum(a[nz]*np.log(a[nz]/b[nz]))/h if h>1e-10 else 0.

def dependence(table,seed=1288,reps=4999):
    f=table[table.strategy.ne("S0")&~table.family.isin(["E0","EU"])].copy().reset_index(drop=True)
    x=pd.factorize(f.family)[0];y=pd.factorize(f.strategy)[0]
    rng=np.random.default_rng(seed)
    chunks=list(f.groupby("region").indices.values())
    observed=nmi_codes(x,y)
    draws=[]
    for _ in range(reps):
        b=y.copy()
        for ids in chunks:b[ids]=rng.permutation(y[ids])
        draws.append(nmi_codes(x,b))
    sims=np.array(draws)
    return dict(units=len(f),nmi=observed,ami=adjusted_mutual_info_score(x,y),ari=adjusted_rand_score(x,y),
                permutation_p=(1+int((sims>=observed-1e-12).sum()))/(1+reps),permutations=reps,
                null_median=float(np.median(sims)),null_q95=float(np.quantile(sims,.95)),
                families=f.family.nunique(),multi_strategy=int(f.groupby("family").strategy.nunique().gt(1).sum()))

def run():
    guard(20_000_000,"execution groups")
    tests=[];joins=[];members=[];pairs=[];prev=None;fits=[];timings=[];cross=[];ext=[]
    codes=pd.read_parquet(DATA/"membership.parquet")
    for end in [FIRST,LAST]:
        meta=pd.read_parquet(DATA/f"clock_{end}.parquet").set_index("duid")
        p=pd.read_parquet(DATA/f"pairs_{end}.parquet")
        u=meta.index[meta.min_support]
        y,s,a,use,edge=community(u,p,return_graph=True)
        y=match_communities(prev,y)
        prev=y
        p["similarity"]=score(p);p["graph_edge"]=edge
        p["same_family"]=p.left.map(y).eq(p.right.map(y))
        p["as_at"]=end
        pairs.append(p)
        tests.append(dict(as_at=end,**s,**external(y,p),ari_primary=1.))
        for kind in list(WEIGHTS)[1:]:
            q,t=community(u,p,kind)
            tests.append(dict(as_at=end,**t,**external(q,p),ari_primary=adjusted_rand_score(y,q)))
        overlap=[]
        for thr,k,res in [(.32,6,1.),(.40,6,1.),(.36,4,1.),(.36,8,1.),(.36,6,.8),(.36,6,1.2)]:
            q,t=community(u,p,threshold=thr,k=k,res=res)
            overlap.append(same_partition_score(y,q))
            fits.append(dict(as_at=end,**t,ari_primary=adjusted_rand_score(y,q),**external(q,p)))
        for seed in range(10):
            q,t=community(u,p,seed=seed+101)
            fits.append(dict(as_at=end,**t,seed=seed+101,ari_primary=adjusted_rand_score(y,q)))
        meta.loc[u,"link_stability"]=pd.concat(overlap,axis=1).mean(1)
        meta.loc[u,"degree"]=use.sum(axis=1)
        meta.loc[u,"closest_score"]=a.max(axis=1)
        meta.loc[u,"closest_duid"]=u[a.argmax(axis=1)].to_numpy()
        meta["family"]=y.mask(y.str.startswith("*"),"EU").reindex(meta.index,fill_value="E0")
        meta["as_at"]=end
        sub=codes[codes.as_at.eq(end)].set_index("duid")
        meta=meta.join(sub[["strategy","region","participant","name"]],validate="1:1")
        members.append(meta.reset_index())
        check=meta.loc[meta.index.isin(EXTERNAL),["family","min_support"]].copy()
        check["published_label"]=check.index.map(EXTERNAL)
        check["as_at"]=end
        ext.append(check.reset_index())
        table=meta.reset_index()
        result=dependence(table)
        joins.append(dict(as_at=end,**result))
        c=table.groupby(["family","strategy"]).duid.agg(["size",lambda x:" ".join(sorted(x))]).reset_index()
        c.columns=["family","strategy","units","duids"];c["as_at"]=end
        cross.append(c)
        hist=pd.read_parquet(DATA/f"phase_{end}.parquet").set_index("duid")
        for fam,g in table.groupby("family"):
            if fam in ("EU","E0"):continue
            h=hist.loc[g.duid].to_numpy(dtype=float)
            mass=(h/h.sum(axis=1,keepdims=True)).mean(axis=0)
            timings.extend(dict(as_at=end,family=fam,second=i,density=v,units=len(h)) for i,v in enumerate(mass))
        print(end,s,result,flush=True)
    f=pd.concat(members,ignore_index=True)
    write(f,"execution_membership")
    write(pd.concat(pairs,ignore_index=True),"execution_pairs")
    write(pd.concat(ext,ignore_index=True),"historical_crosscheck")
    write(pd.DataFrame(tests),"execution_validation")
    write(pd.DataFrame(fits),"execution_sensitivity")
    write(pd.DataFrame(joins),"cross_layer_tests")
    write(pd.concat(cross,ignore_index=True),"cross_layer_groups")
    write(pd.DataFrame(timings),"execution_density")
    store_frame(f,DATA/"execution.parquet")
    guard(stage="execution done")

if __name__=="__main__":
    with own("communities"):run()
