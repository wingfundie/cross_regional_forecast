"""Transparent operating groups and independent continuous behavioural structure."""
from __future__ import annotations
import sys
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.cluster import HDBSCAN,KMeans
from sklearn.mixture import GaussianMixture
from sklearn.metrics import adjusted_rand_score,normalized_mutual_info_score,silhouette_score
from sklearn.decomposition import PCA
from .common import DATA,STATE,EVIDENCE,SPLIT,START,END,guard,sha,dump,read,code_hash
from .geometry import Geometry,membership,fit_aa,align_labels,tilt_values
from .profiles import aggregate,dates_before,write,SUPPLY,DEMAND,FIRST,LAST,WINDOW,window_digest
from .native import store_frame
from .runner import own

TITLES={"S1":"Early supply","S2":"Late release","S3":"Higher offers","S4":"FCAS-active","S5":"Mixed offers","S0":"Limited evidence"}
CODES=list(TITLES)
MIN_SUPPORT=4
KEY=["cycles","peak_cheap","t30_cheap","t30_release","peak_cap","high_cheap","peak_full","hold_60","fcas_intensity",
     "load50_rated","power_sd","rebids_day","late_messages","load_release","solar_fraction","evening_fraction"]
REPS=100

def classify(f,service=.35,late=.25,early=.70,low=.40,shift="t30_release",pre="t30_cheap",post="peak_cheap"):
    """Keep independent flags. A single primary code follows a published priority."""
    q=f.classifiable & f[shift].notna() & f[pre].notna() & f[post].notna()
    return pd.Series(np.select([~q,f.fcas_intensity.ge(service),f[shift].ge(late),f[pre].ge(early),f[post].le(low)],
                               ["S0","S4","S2","S1","S3"],default="S5"),index=f.index,name="strategy")

def stability_variants(f):
    configs={"fcas_30":{"service":.30},"fcas_40":{"service":.40},"late_20":{"late":.20},"late_30":{"late":.30},
             "early_60":{"early":.6},"early_80":{"early":.8},"higher_30":{"low":.3},"higher_50":{"low":.5},
             "step_10":{"shift":"release_10pct"},"step_30":{"shift":"release_30pct"},
             "strike_1000":{"shift":"release_1000"},"loss_adjusted":{"shift":"release_regional","post":"effective_q300"},
             "lead_15":{"shift":"t15_release","pre":"t15_cheap"},"lead_60":{"shift":"t60_release","pre":"t60_cheap"},
             "unmasked_peak":{"post":"unfiltered"}}
    return pd.DataFrame({k:classify(f,**kw) for k,kw in configs.items()})

def sil(x,y):
    if len(np.unique(y))<2 or len(np.unique(y))>=len(y):return np.nan
    return silhouette_score(x,y)

def quality(x,y,base):
    sample=pd.Series(y).value_counts()
    return dict(silhouette=sil(x,y),smallest=int(sample.min()),largest=int(sample.max()),n=len(y),
                groups=len(sample),ari_rules=adjusted_rand_score(base,y),nmi_rules=normalized_mutual_info_score(base,y))

def seed_history(data,end,reps=REPS):
    """Resample seven-day blocks jointly across DUIDs. Preserve the original activity screen."""
    path=DATA/f"resamples_{end}.parquet"
    rec=STATE/f"resamples_{end}.json"
    sig=[window_digest(data,end),code_hash("profiles","strategy"),reps]
    if path.exists() and read(rec,{}).get("signature")==sig and read(rec)["sha256"]==sha(path):
        return pd.read_parquet(path)
    begin,_=dates_before(end)
    f=data[data.day.between(begin,end)].copy()
    seed=8821+int(end.replace("-",""))
    rng=np.random.default_rng(seed)
    ix={k:v for k,v in f.groupby("day").indices.items()}
    dates=sorted(ix)
    if len(dates)!=WINDOW:raise ValueError("incomplete sample")
    out=[]
    cols=list(set(["duid","hours","region","classifiable","normal_days","late_eligible","peak_intervals","charge_intervals"]+
                  KEY+["t30_remove","peak_top","peak_low","cap_change","load_drop","soc_at17","fcas_frequency","solar_cap"]+
                  ["supply_"+str(t) for t in SUPPLY]+["demand_"+str(t) for t in DEMAND]))
    cols.sort()
    for b in range(reps):
        starts=rng.integers(0,len(dates),size=13)
        sample=((starts[:,None]+np.arange(7))%len(dates)).ravel()[:WINDOW]
        rows=np.concatenate([ix[dates[j]] for j in sample])
        p=aggregate(f.iloc[rows].reset_index(drop=True),end,roster=f).reset_index()
        out.append(p[cols].assign(draw=b))
        if (b+1)%20==0:print("Resampled",end,b+1,flush=True)
    result=pd.concat(out,ignore_index=True)
    store_frame(result,path)
    dump(rec,dict(signature=sig,sha256=sha(path)))
    return result

def model_comparison(train,market,boot):
    """AA component count chosen with discovery data only. Compare alternatives on identical rows."""
    geo=Geometry(train,market)
    x=geo.transform(train)
    ref=classify(train)
    output=[dict(method="rules",**quality(x,ref,ref))]
    labels=pd.DataFrame({"duid":train.index,"rules":ref.to_numpy()})
    d=HDBSCAN(min_cluster_size=max(4,int(.085*len(x))),min_samples=3).fit_predict(x)
    labels["density"]=d
    output.append(dict(method="HDBSCAN",noise=int((d<0).sum()),**quality(x,d,ref)))
    pca=PCA(n_components=min(5,x.shape[1]),svd_solver="full").fit(x)
    xp=pca.transform(x)
    seeds={}
    anchor_records=[]
    for k in range(2,7):
        yh=KMeans(n_clusters=k,n_init=25,random_state=73).fit_predict(x)
        output.append(dict(method="k-means",k=k,**quality(x,yh,ref)))
        labels[f"kmeans_{k}"]=yh
        gm=GaussianMixture(n_components=k,covariance_type="diag",reg_covar=1e-3,n_init=12,random_state=425).fit(xp)
        g=gm.predict(xp)
        output.append(dict(method="GMM PCA",k=k,bic=gm.bic(xp),**quality(x,g,ref)))
        labels[f"gmm_{k}"]=g
        obj,a,b,z=fit_aa(x,k,restarts=7,steps=110)
        # Order by the weighted proportion of early supply. This also fixes
        # comparability for all later windows scored on these same corners.
        order=np.argsort(b@train.t30_cheap.to_numpy())[::-1]
        a=a[:,order];b=b[order];z=z[order]
        y=np.argmax(a,axis=1)
        seeds[k]=(a,b,z,y)
        labels[f"archetypes_{k}"]=y+1
        for j in range(k):
            for i in np.flatnonzero(b[j]>.00001):
                anchor_records.append({"k":k,"corner":"A"+str(j+1),"duid":train.index[i],"weight":b[j,i]})
        stat=quality(x,y,ref)
        total=np.sum((x-x.mean(0))**2)
        drop=[]
        for name,sl in geo.contribution:
            mask=np.ones(x.shape[1],bool);mask[sl]=False
            al=membership(x[:,mask],z[:,mask]).argmax(axis=1)
            drop.append(np.mean(al==y))
            stat["retained_without_"+name]=drop[-1]
        output.append(dict(method="archetypes",k=k,explained=1-obj/total,**stat))
        print("k",k,"corner counts",np.bincount(y),"silhouette",round(stat["silhouette"],3),flush=True)
    scores=pd.DataFrame(output)
    stable=[]
    for draw,t in boot.groupby("draw"):
        # Fitted geometry is fixed. Refit the convex hull on resampled behaviour.
        if draw>=32:break
        f=t.set_index("duid").reindex(train.index)
        ok=f.classifiable.fillna(False).to_numpy()
        q=geo.transform(f)
        if ok.sum()<12:continue
        for k,(a,b,z,y) in seeds.items():
            _,ab,bb,zb=fit_aa(q[ok],k,seed=557+draw,restarts=2,steps=36)
            yb=ab.argmax(1)
            same,_=align_labels(y[ok],yb,k)
            stable.append(dict(k=k,draw=draw,ari=adjusted_rand_score(y[ok],yb),match=(same==y[ok]).mean(),n=int(ok.sum())))
        if (draw+1)%8==0:print("Archetypes refit",draw+1,flush=True)
    sb=pd.DataFrame(stable)
    scores=scores.merge(sb.groupby("k").agg(refit_ari=("ari","median"),refit_match=("match","mean"),refit_runs=("draw","size")).assign(method="archetypes").reset_index(),on=["method","k"],how="left",validate="m:1")
    mask=scores.method.eq("archetypes")&scores.k.ge(3)&scores.smallest.ge(MIN_SUPPORT)&scores.groups.eq(scores.k)
    if not mask.any():mask=scores.method.eq("archetypes")
    opt=scores[mask].copy()
    # Bounded composite gives extra weight to repeatability. Continuous
    # memberships, rather than these hard argmax codes, are the intended use.
    opt["criterion"]=.55*opt.refit_ari+.25*opt.silhouette+.20*opt.explained
    scores["criterion"]=opt.criterion
    k=int(opt.loc[opt.criterion.idxmax(),"k"])
    a,b,z,y=seeds[k]
    raw=Geometry(train,market,adjust=False)
    unadjusted=fit_aa(raw.transform(train),k,restarts=5)[1].argmax(1)
    labels["unadjusted_AA"]=unadjusted+1
    write(scores,"model_selection")
    write(sb,"model_resampling")
    write(labels,"partition_comparisons")
    write(pd.DataFrame(anchor_records),"archetype_weights")
    write(pd.DataFrame({"direction":["GEN"]*len(SUPPLY)+["LOAD"]*len(DEMAND),"knot":SUPPLY+DEMAND,"weight":geo.w}),"market_curve_weights")
    wt=pd.DataFrame(b.T,index=train.index,columns=[f"A{i+1}" for i in range(k)])
    dist=cdist(z,x)
    table=[]
    for j,c in enumerate(wt.columns):
        r={"archetype":c,"nearest_duid":train.index[dist[j].argmin()],"largest_contributor":wt[c].idxmax(),"primary_members":int((y==j).sum())}
        for name in KEY:
            col=train[name].dropna()
            w=wt.loc[col.index,c].to_numpy()
            r[name]=np.average(col,weights=w) if w.sum()>1e-7 else np.nan
        table.append(r)
    write(pd.DataFrame(table),"archetypes")
    stats=dict(components=k,curve_eig_fraction=float(geo.eig_fraction),unadjusted_ari=adjusted_rand_score(y,unadjusted),
               rule_ari=adjusted_rand_score(ref,y),rule_silhouette=sil(x,ref),discovery_n=len(x),
               pca_variance=float(pca.explained_variance_ratio_.sum()),hdbscan_noise=int((d<0).sum()))
    dump(STATE/"model_summary.json",stats)
    np.savez_compressed(DATA/"archetypes.npz",corners=z,weights=b,duids=train.index.to_numpy(str))
    return geo,z,stats

def sensitivity(f,boot):
    base=classify(f)
    v=stability_variants(f)
    result=[]
    for name,y in v.items():
        ok=base.ne("S0")&y.ne("S0")
        result.append(dict(test=name,n=int(ok.sum()),same=float((y[ok]==base[ok]).mean()),ari=adjusted_rand_score(base[ok],y[ok])))
    b=boot.copy()
    b["code"]=classify(b)
    freq=pd.crosstab(b.duid,b.code,normalize="index").reindex(index=f.index,columns=CODES,fill_value=0)
    agreement=pd.Series([freq.at[i,c] for i,c in base.items()],index=f.index)
    return agreement,v.eq(base,axis=0).mean(1),pd.DataFrame(result),freq

def run(reps=REPS):
    guard(30_000_000,"strategy")
    data=pd.read_parquet(DATA/"statistics.parquet")
    m=pd.read_parquet(DATA/"opportunities.parquet")
    m=m[m.day.between(*dates_before(FIRST))]
    profiles=pd.read_parquet(DATA/"profiles.parquet")
    early=profiles[profiles.as_at.eq(FIRST)].set_index("duid")
    train=early[early.classifiable]
    assert train.as_at.max()<str(SPLIT) and m.day.max()==FIRST
    print("Training",len(train),flush=True)
    bs=seed_history(data,FIRST,reps)
    geo,z,stats=model_comparison(train,m,bs)
    out=[];stress=[];freqs=[]
    for end,batch in profiles.groupby("as_at"):
        f=batch.set_index("duid")
        f["strategy"]=classify(f)
        f["strategy_name"]=f.strategy.map(TITLES)
        f["early_flag"]=f.t30_cheap.ge(.70)
        f["release_flag"]=f.t30_release.ge(.25)
        f["higher_flag"]=f.peak_cheap.le(.40)
        f["retention_rank"]=tilt_values(train,f).where(f.classifiable)
        idx=f.index[f.classifiable]
        x=geo.transform(f.loc[idx])
        a=membership(x,z)
        for i,col in enumerate(a.T):
            f.loc[idx,"A"+str(i+1)]=col
        f.loc[idx,"corner"]=["A"+str(i+1) for i in np.argmax(a,axis=1)]
        f.loc[idx,"weight"]=a.max(axis=1)
        f.loc[idx,"gap"]=a.max(axis=1)-np.sort(a,axis=1)[:,-2]
        f.loc[idx,"residual"]=np.linalg.norm(x-a@z,axis=1)
        if end in [FIRST,LAST]:
            b=bs if end==FIRST else seed_history(data,end,reps)
            stability,sensitive,stress_table,frequencies=sensitivity(f,b)
            f["block_stability"]=stability.where(f.classifiable)
            f["rule_stability"]=sensitive.where(f.classifiable)
            f["confidence"]=np.select([~f.classifiable,(f.block_stability>=.85)&(f.rule_stability>=.80)&f.normal_days.ge(45),
                                       (f.block_stability>=.65)&(f.rule_stability>=.65)],["unrated","stable","moderate"],default="sensitive")
            stress.append(stress_table.assign(as_at=end))
            freqs.append(frequencies.reset_index().assign(as_at=end))
        out.append(f.reset_index())
    for name in ["strict","no_bind","active","all"]:
        other=pd.read_parquet(DATA/f"profiles_{name}.parquet").set_index("duid")
        y=classify(other);ref=classify(early)
        ok=(ref!="S0")&(y!="S0")
        stress.append(pd.DataFrame([dict(test=name,n=int(ok.sum()),same=float((ref[ok]==y[ok]).mean()),
                                         ari=adjusted_rand_score(ref[ok],y[ok]),as_at=FIRST)]))
    full=pd.concat(out,ignore_index=True)
    write(pd.concat(stress,ignore_index=True),"sensitivity")
    write(pd.concat(freqs,ignore_index=True),"group_resampling")
    edges=full[full.as_at.isin([FIRST,LAST])]
    summary=edges[edges.classifiable].groupby(["as_at","strategy","strategy_name"])[KEY].median()
    summary["units"]=edges[edges.classifiable].groupby(["as_at","strategy","strategy_name"]).size()
    write(summary.reset_index(),"strategy_centres")
    write(edges,"strategy_membership")
    basic=["duid","as_at","from_day","strategy","strategy_name","normal_days","reason","corner","weight","gap","retention_rank"]+[c for c in full if c.startswith("A")]+KEY
    write(full[basic],"strategy_history")
    store_frame(full,DATA/"membership.parquet")
    print(stats,summary[["units","t30_cheap","peak_cheap","t30_release","cycles","fcas_intensity"]].round(3).to_string(),guard(stage="strategy done"),flush=True)

if __name__=="__main__":
    with own("strategy"):run(int(sys.argv[1]) if len(sys.argv)>1 else REPS)
