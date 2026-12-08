"""Chronological comparisons of seasonal, border-only and whole-network day analogues."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from .common import DATA, EVIDENCE, FEATURES, GRIDS, LINKS, REGIONS, records, write_json
from .day import library, robust_scales

METHODS = ("clock","border","network","network_outages")
COUNTS = (8,16,24)


def distance_matrices(lib,scale):
    # Root mean squared distance over every supplied half-hour and region.
    scaled = lib.x/scale[None,None,:]
    regional = {}
    for region in REGIONS:
        select = [j for j,c in enumerate(FEATURES) if c.startswith(region+".")]
        v = scaled[:,:,select].reshape(len(lib.days),-1)
        regional[region] = cdist(v,v,"sqeuclidean")/v.shape[1]
    network = np.mean(list(regional.values()),axis=0)
    return regional,network


def compatible(lib,day,pool):
    return pool[lib.same_season(lib.days[day])[pool]]


def order_candidates(lib,i,link,pool,method,region_dist,net_dist):
    if method=="clock":
        return pool
    if method=="border":
        a,b = LINKS[link]
        dist = (region_dist[a][i,pool]+region_dist[b][i,pool])/2
    else:
        dist = net_dist[i,pool].copy()
        if method=="network_outages":
            q = lib.sets[link][i]
            if q:
                mismatch = [1-len(q & lib.sets[link][j])/max(1,len(q | lib.sets[link][j])) for j in pool]
                dist += np.square(mismatch)
    return pool[np.argsort(dist,kind="stable")]


def onset(series,threshold):
    hit = np.flatnonzero(np.abs(series)>threshold)
    return hit[0]*.5 if len(hit) else np.nan


def first_reverse(series):
    signed = np.sign(np.where(np.abs(series)>=1,series,0))
    nonzero = np.flatnonzero(signed)
    opposite = nonzero[signed[nonzero]!=signed[nonzero[0]]] if len(nonzero) else []
    return opposite[0]*.5 if len(opposite) else np.nan


def score(lib,i,link,neighbours,adj,threshold,alert_cut):
    s,f = lib.spread[link],lib.flow[link]
    q = np.quantile(s[neighbours],[.1,.5,.9],axis=0)
    p = np.median(f[neighbours],axis=0)
    y = s[i]
    lo,mid,hi = q[0]-adj,q[1],q[2]+adj
    error = np.abs(y-mid)
    flow_err = np.abs(f[i]-p)
    true_tail = np.abs(y)>threshold
    scarcity = lib.series[link+".scarcity"]
    prob = (scarcity[neighbours]>0).mean(axis=0)
    alert, actual = prob>=alert_cut,scarcity[i]>0
    result = dict(spread_mae=error.mean(),flow_mae=flow_err.mean(),flow_direction_accuracy=(np.sign(f[i])==np.sign(p)).mean(),
            spread_sign_accuracy=(np.sign(mid)==np.sign(y)).mean(),peak_error_hours=abs(np.argmax(np.abs(y))-np.argmax(np.abs(mid)))*.5,
            separation_opening_error_hours=abs(onset(y,threshold)-onset(mid,threshold)),
            observed_opening=int(np.isfinite(onset(y,threshold))),predicted_opening=int(np.isfinite(onset(mid,threshold))),
            spread_reversal_timing_error_hours=abs(first_reverse(y)-first_reverse(mid)),
            observed_spread_reversal=int(np.isfinite(first_reverse(y))),predicted_spread_reversal=int(np.isfinite(first_reverse(mid))),
            flow_reversal_timing_error_hours=abs(first_reverse(f[i])-first_reverse(p)),
            observed_flow_reversal=int(np.isfinite(first_reverse(f[i]))),predicted_flow_reversal=int(np.isfinite(first_reverse(p))),
            ordinary_error_sum=error[~true_tail].sum(),ordinary_count=(~true_tail).sum(),
            high_spread_flow_error_sum=flow_err[true_tail].sum(),tail_count=true_tail.sum(),
            scarcity_error_sum=error[actual].sum(),scarcity_count=actual.sum(),
            reversal_day_correct=int(np.isfinite(first_reverse(y))==np.isfinite(first_reverse(mid))),
            coverage=((y>=lo)&(y<=hi)).mean(),width=(hi-lo).mean(),
            pinball=np.mean([np.maximum(t*(y-pred),(t-1)*(y-pred)).mean() for t,pred in [(0.1,lo),(.5,mid),(.9,hi)]]),
            interval_score=np.mean(hi-lo+10*np.maximum(lo-y,0)+10*np.maximum(y-hi,0)),
            true_alerts=int((alert & actual).sum()),false_alerts=int((alert & ~actual).sum()),
            missed_alerts=int((~alert & actual).sum()), actual_peak_spread=np.max(np.abs(y)))
    for direction in ("forward","reverse"):
        key = link+".payout_"+direction
        if key not in lib.series:
            continue
        amounts = lib.series[key]
        histories = amounts[neighbours].sum(axis=1)
        valid = histories[np.isfinite(histories)]
        actual_cash = np.sum(amounts[i])
        if len(valid) and np.isfinite(actual_cash):
            result["payout_mae_"+direction] = abs(actual_cash-valid.mean())
    return result, error,flow_err


def pool_without_shared_episodes(lib,link,train,late):
    held = set.union(set(),*(lib.episodes[link][i] for i in late))
    return np.array([j for j in train if not held.intersection(lib.episodes[link][j])],dtype=int)


def summarize(rows,groups):
    output=[]
    for key,g in rows.groupby(groups):
        key = key if isinstance(key,tuple) else (key,)
        row = dict(zip(groups,key))
        row.update(days=len(g),half_hours=48*len(g),first_evaluation_day=g.date.min(),last_evaluation_day=g.date.max())
        simple = ["spread_mae","flow_mae","flow_direction_accuracy","spread_sign_accuracy","peak_error_hours",
                  "separation_opening_error_hours","spread_reversal_timing_error_hours","flow_reversal_timing_error_hours","coverage","width","pinball","interval_score",
                  "payout_mae_forward","payout_mae_reverse","reversal_day_correct"]
        for c in simple:
            if c in g:
                row[c] = g[c].mean()
        for event,timing in [("opening","separation_opening_error_hours"),("spread_reversal","spread_reversal_timing_error_hours"),
                             ("flow_reversal","flow_reversal_timing_error_hours")]:
            obs=int(g["observed_"+event].sum())
            pred=int(g["predicted_"+event].sum())
            both=int(g[timing].notna().sum())
            row.update({event+"_observed_days":obs,event+"_predicted_days":pred,event+"_both_days":both,event+"_recall":both/obs if obs else np.nan})
        for label,num,den in [("ordinary_spread_mae","ordinary_error_sum","ordinary_count"),("scarcity_spread_mae","scarcity_error_sum","scarcity_count"),
                ("flow_mae_high_spread","high_spread_flow_error_sum","tail_count")]:
            row[label] = g[num].sum()/g[den].sum() if g[den].sum() else np.nan
        tp,fp,fn = (g[c].sum() for c in ("true_alerts","false_alerts","missed_alerts"))
        row.update(scarcity_recall=tp/(tp+fn) if tp+fn else np.nan,scarcity_precision=tp/(tp+fp) if tp+fp else np.nan,
                   false_alerts_per_day=fp/len(g),scarcity_half_hours=int(tp+fn))
        output.append(row)
    return pd.DataFrame(output)


def evaluate():
    lib = library()
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    n = len(lib.days)
    scores, folds, bands = [],[],[]
    choices = []
    day_ids=np.arange(n)
    # Freeze separate train, model selection, interval calibration and alert tuning periods.
    for test_start in pd.date_range(lib.days[0]+pd.Timedelta(days=455),lib.days[-1],freq="90D"):
        boundary = [test_start-pd.Timedelta(days=k) for k in (90,45,15,0)]
        partition = np.searchsorted(lib.days, boundary)
        train,select,cal,alert,test = np.split(day_ids,partition)
        test = test[lib.days[test]<test_start+pd.Timedelta(days=90)]
        rd,nd = distance_matrices(lib,robust_scales(lib.x[train]))
        for link in LINKS:
            observed = np.isfinite(lib.flow[link]).all(axis=1)
            train_ids = pool_without_shared_episodes(lib,link,train[observed[train]],np.r_[select,cal,alert,test])
            selection = pool_without_shared_episodes(lib,link,select[observed[select]],np.r_[cal,alert,test])
            calibration = pool_without_shared_episodes(lib,link,cal[observed[cal]],np.r_[alert,test])
            tuning = pool_without_shared_episodes(lib,link,alert[observed[alert]],test)
            if not len(train_ids) or not len(selection):
                continue
            s,f = lib.spread[link],lib.flow[link]
            scale_s, scale_f = [max(np.nanquantile(np.abs(arr[train_ids]),.75),1) for arr in (s,f)]
            threshold = np.nanquantile(np.abs(s[train_ids]),.9)
            validation = {}
            for method in METHODS:
                def candidates(i):
                    ids = compatible(lib,i,train_ids)
                    # All methods start with the same train days and own physical grid regime.
                    ids = ids[lib.grids[ids]==lib.grids[i]]
                    return order_candidates(lib,i,link,ids,method,rd,nd)
                losses=defaultdict(list)
                for i in selection:
                    ids = candidates(i)
                    if len(ids)<8:
                        continue
                    for k in COUNTS if method!="clock" else [0]:
                        ix=ids[:k or None]
                        loss=np.abs(np.median(s[ix],axis=0)-s[i]).mean()/scale_s+np.abs(np.median(f[ix],axis=0)-f[i]).mean()/scale_f
                        losses[k].append(loss)
                if not losses:
                    continue
                k = min(losses,key=lambda j:np.mean(losses[j]))
                residuals, probability, truth = [],[],[]
                for i in calibration:
                    ids=candidates(i)[:k or None]
                    if len(ids)<8:
                        continue
                    low,high=np.quantile(s[ids],[.1,.9],axis=0)
                    residuals.extend(np.maximum(low-s[i],s[i]-high))
                for i in tuning:
                    ids=candidates(i)[:k or None]
                    if len(ids)>=8:
                        probability.extend((lib.series[link+".scarcity"][ids]>0).mean(axis=0))
                        truth.extend(lib.series[link+".scarcity"][i]>0)
                if not residuals or not truth:
                    continue
                validation[method] = {}
                for i in selection:
                    ix=candidates(i)[:k or None]
                    if len(ix)>=8:
                        validation[method][lib.dates[i]]=(
                            np.abs(np.median(s[ix],axis=0)-s[i]).mean(),
                            np.abs(np.median(f[ix],axis=0)-f[i]).mean())
                adj=max(0,float(np.quantile(residuals,.8)))
                prob,y=np.array(probability),np.array(truth)
                def alert_f1(c):
                    return 2*np.sum((prob>=c)&y)/max(1,np.sum(prob>=c)+np.sum(y))
                cut=max([.10,.25,.50,.75],key=lambda v:(alert_f1(v),v))
                used=0
                accumulation=defaultdict(lambda: np.zeros((48,3)))
                for i in test[observed[test]]:
                    ix=candidates(i)[:k or None]
                    if len(ix)<8:
                        continue
                    record,se,fe=score(lib,i,link,ix,adj,threshold,cut)
                    season="DJF MAM JJA SON".split()[(lib.days[i].month%12)//3]
                    scores.append(dict(date=lib.dates[i],fold_start=str(test_start.date()),season=season,grid=lib.grids[i],method=method,link=link,**record))
                    accumulation[season]+=np.c_[se,fe,np.ones(48)]
                    used+=1
                for season,arr in accumulation.items():
                    for period,(se,fe,count) in enumerate(arr):
                        bands.append(dict(link=link,method=method,season=season,period=period+1,spread_abs=se,flow_abs=fe,n=count))
                folds.append(dict(link=link,method=method,test_start=str(test_start.date()),train=len(train_ids),
                    purged_train=int(observed[train].sum())-len(train_ids),selection=len(selection),calibration=len(calibration),
                    tuning=len(tuning),tested=used,eligible=int(observed[test].sum()),k=k,calibration_width_addition=adj,scarcity_cut=cut))
            choices.extend(select_targets(validation,link,str(test_start.date())))
    rows = pd.DataFrame(scores)
    if rows.empty:
        raise ValueError("No chronologically evaluable day predictions")
    rows.to_parquet(DATA/"daily_errors.parquet",index=False)
    selection_card=pd.DataFrame(choices)
    for i,choice in selection_card.iterrows():
        held=rows[(rows.link==choice.link)&(rows.fold_start==choice.fold_start)&(rows.method==choice.method)]
        selection_card.loc[i,"evaluation_days"]=len(held)
        selection_card.loc[i,"evaluation_mae"]=held[choice.target].mean()
    selection_card.to_csv(EVIDENCE/"day_method_selection.csv",index=False)
    table=summarize(rows,["link","method"])
    table.to_csv(EVIDENCE/"day_scores.csv",index=False)
    summarize(rows,["link","method","season"]).to_csv(EVIDENCE/"day_seasons.csv",index=False)
    band=pd.DataFrame(bands).groupby(["link","method","season","period"],as_index=False).sum()
    band["spread_mae"]=band.spread_abs/band.n
    band["flow_mae"]=band.flow_abs/band.n
    band.to_csv(EVIDENCE/"day_periods.csv",index=False)
    pd.DataFrame(folds).to_csv(EVIDENCE/"day_folds.csv",index=False)
    return rows,table


def select_targets(validation,link,fold):
    """Require a paired one-standard-error improvement to replace a simpler reference."""
    if not validation:
        return []
    dates=sorted(set.intersection(*(set(errors) for errors in validation.values())))
    if not dates:
        return []
    weeks=pd.to_datetime(dates).to_period("W")
    choices=[]
    for j,target in enumerate(("spread_mae","flow_mae")):
        errors=pd.DataFrame({method:[values[d][j] for d in dates] for method,values in validation.items()})
        winner=errors.columns[0]
        for candidate in errors.columns[1:]:
            difference=errors[candidate]-errors[winner]
            weekly=difference.groupby(weeks).mean()
            if len(weekly)>=2 and difference.mean() < -weekly.sem():
                winner=candidate
        choices.append(dict(link=link,fold_start=fold,target=target,method=winner,selection_days=len(dates),
                            selection_weeks=len(set(weeks)),selection_mae=errors[winner].mean()))
    return choices


def transfer(lib):
    """At each recent origin compare within-configuration donors with earlier grids on identical days."""
    rows=[]
    northern_rows=[]
    rd,nd=distance_matrices(lib,robust_scales(lib.x[lib.days<"2026-07-01"]))
    for i in np.where(lib.days>="2026-07-01")[0]:
        for link in LINKS:
            if not np.isfinite(lib.flow[link][i]).all():
                continue
            prior=np.where((lib.days<lib.days[i]) & np.isfinite(lib.flow[link]).all(axis=1))[0]
            ids=pool_without_shared_episodes(lib,link,compatible(lib,i,prior),[i])
            same=ids[lib.grids[ids]==lib.grids[i]]
            older=ids[lib.grids[ids]!=lib.grids[i]]
            if link in {"QNI","Directlink"} and lib.northern[i] not in {"unknown","mixed"}:
                matching=same[lib.northern[same]==lib.northern[i]]
                older_matching=older[lib.northern[older]==lib.northern[i]]
                if len(matching)>=5 and len(older_matching)>=5:
                    for name,pool in [("same_grid_any_north",same),("same_grid_same_north",matching),
                                      ("older_grid_same_north",older_matching)]:
                        ix=order_candidates(lib,i,link,pool,"network",rd,nd)[:24]
                        northern_rows.append(dict(date=lib.dates[i],link=link,grid=lib.grids[i],method=name,
                            flow_mae=np.abs(np.median(lib.flow[link][ix],axis=0)-lib.flow[link][i]).mean(),
                            spread_mae=np.abs(np.median(lib.spread[link][ix],axis=0)-lib.spread[link][i]).mean()))
            # Compare borrowed donors only where some current history is independently available.
            if len(same)<5 or len(older)<5:
                continue
            for name,pool,method in [("same_grid",same,"network"),("older_grid",older,"network"),("season_clock",ids,"clock")]:
                order=order_candidates(lib,i,link,pool,method,rd,nd)
                ix=order[:24] if method!="clock" else order
                prediction=lambda arr: np.median(arr[ix],axis=0)
                flow=lib.flow[link]; spread=lib.spread[link]
                rows.append(dict(date=lib.dates[i],link=link,grid=lib.grids[i],method=name,donors=len(ix),
                        flow_mae=np.abs(prediction(flow)-flow[i]).mean(),spread_mae=np.abs(prediction(spread)-spread[i]).mean(),
                        direction_accuracy=(np.sign(prediction(flow))==np.sign(flow[i])).mean(),
                        upper_limit_mae=np.abs(prediction(lib.series[link+".upper"])-lib.series[link+".upper"][i]).mean(),
                        lower_limit_mae=np.abs(prediction(lib.series[link+".lower"])-lib.series[link+".lower"][i]).mean()))
    northern_columns=["link","grid","method","days","flow_mae","spread_mae","first_day","last_day"]
    controlled=pd.DataFrame(columns=northern_columns)
    if northern_rows:
        controlled=pd.DataFrame(northern_rows).groupby(["link","grid","method"],as_index=False).agg(
            days=("date","size"),flow_mae=("flow_mae","mean"),spread_mae=("spread_mae","mean"),
            first_day=("date","min"),last_day=("date","max"))
    controlled.to_csv(EVIDENCE/"day_northern_transfer.csv",index=False)
    if not rows:
        return []
    d=pd.DataFrame(rows)
    result=d.groupby(["link","grid","method"],as_index=False).agg(days=("date","size"),flow_mae=("flow_mae","mean"),
        spread_mae=("spread_mae","mean"),direction_accuracy=("direction_accuracy","mean"),
        upper_limit_mae=("upper_limit_mae","mean"),lower_limit_mae=("lower_limit_mae","mean"))
    result.to_csv(EVIDENCE/"day_transfer.csv",index=False)
    return records(result)


def build():
    lib=library()
    from .drivers import contrasts
    contrasts(lib)
    rows,table=evaluate()
    comparative=[]
    for link,g in rows.groupby("link"):
        d=g.pivot(index="date", columns="method",values="spread_mae").dropna()
        if d.empty:
            continue
        delta=(d.network-d.border).to_numpy()
        blocks=[grp.network.sub(grp.border).to_numpy() for _,grp in d.groupby(pd.to_datetime(d.index).to_period("W"))]
        rng=np.random.default_rng(4819)
        boot=[np.concatenate([blocks[j] for j in rng.integers(0,len(blocks),len(blocks))]).mean() for _ in range(400)]
        comparative.append(dict(link=link,days=len(d),network_minus_border_spread_mae=delta.mean(),
                                p025=np.quantile(boot,.025),p975=np.quantile(boot,.975)))
    pd.DataFrame(comparative).to_csv(EVIDENCE/"day_paired.csv",index=False)
    shifts=transfer(lib)
    summary={"days":len(lib.days),"first_day":lib.dates[0],"last_day":lib.dates[-1],"test_days":rows.date.nunique(),
             "first_test_day":rows.date.min(),"last_test_day":rows.date.max(),
             "scores":records(table),"coverage":[{"grid":k,"label":GRIDS[k],"days":int((lib.grids==k).sum())} for k in GRIDS],
             "comparisons":comparative,"transfer":shifts,
             "sources":["AEMO DISPATCHPRICE, DISPATCHREGIONSUM and DISPATCHINTERCONNECTORRES","AEMO settled directional residue and dated unit proportions",
                        "Open-Meteo capital-city historical temperatures","Six-link conditional outage and electrical-group panel","PEC interval configurations and chronology"],
             "limitations":["The first scorecard conditions on known regional fundamentals. No auction-time receipt is inferred.",
                 "Training donors for the primary comparison require an identical full-network era. Short new eras are audited separately.",
                 "The clock reference and interval scores use pointwise medians; the explorer displays representative actual whole days.",
                 "The five-region daily form matches regional aggregates. Generator interventions are evaluated separately in dated dispatch replays."]}
    write_json(EVIDENCE/"day_summary.json",summary)
    save_example(lib)
    return summary


def save_example(lib):
    inputs=lib.inputs("2025-02-24")
    example=lib.scenario({**inputs,"outage":"any","link":"VNI"})
    example["illustration_rule"]="This date was selected retrospectively to illustrate two recurring network shapes among days with the same documented QNI state. The shares refer to the closest qualifying days."
    write_json(EVIDENCE/"day_example.json",example)


if __name__=="__main__":
    build()
