"""Operating proxies, separate optimisation experiments and external context."""
from __future__ import annotations
from calendar import monthrange
import numpy as np
import pandas as pd
from .common import DATA,STATE,RAW,DAILY,guard,read,dump,sha
from .profiles import write,ratio
from .replay import label_days,compare_groups
from .native import store_frame
from .runner import own

MEASURES=["cash","target_cash","cash_dis","cash_in","fcas_cash","combined","perfect_value","time_share","pd_value","event_cash","severe_cash",
          "perfect_event","pd_event","perfect_severe","pd_severe","movement_mwh","import_mwh","event_dis","severe_dis"]

def prepare():
    s=pd.read_parquet(DATA/"statistics.parquet")
    e=pd.read_parquet(DATA/"energy.parquet")
    f=s.merge(e,on=["day","duid","region"],how="left",validate="1:1")
    relaxed=pd.read_parquet(DATA/"time_share.parquet")
    f=f.merge(relaxed[["duid","day","time_share","leg_overlap","pd_exceeds_restricted","relaxation"]],on=["duid","day"],validate="1:1")
    if len(f)!=len(e) or f.perfect_value.isna().any() or (f[["pd_value","perfect_value"]].max(axis=1)>f.time_share+.0001).any():
        raise ValueError("baseline alignment or time-share envelope")
    write(f.loc[f.pd_exceeds_restricted,["day","region","duid","pd_value","perfect_value","time_share","leg_overlap"]],"benchmark_exceptions")
    f=label_days(f,pd.read_parquet(DATA/"membership.parquet"))
    f["combined"]=f.cash+f.fcas_cash
    f["off_event"]=f.cash-f.event_cash
    f["ramp_gap"]=f.cash-f.target_cash
    f["block"]=np.select([~f.event_day,f.severe_n.gt(0)],["ordinary","severe day"],default="other event day")
    for name in MEASURES+["off_event","ramp_gap"]:
        f[name+"_rate"]=f[name]/f.mw
    f["strict_ordinary"]=~f.event_day&f.soc_day&~f.co_located&f.dn_n.eq(0)&f.up_n.eq(0)
    f["period"]=f.day.str[:7]
    return f

def values(f,keys):
    g=f.groupby(keys,observed=True)
    x=g.agg(unit_days=("day","size"),dates=("day","nunique"),units=("duid","nunique"),
            cycles=("cycles","mean"),load_cycles=("import_mwh","sum"),gen_cycles=("movement_mwh","sum"),
            rated_mw_days=("mw","sum"),mean_offer_days=("active_day","mean"),
            clean_days=("soc_day","mean"),events=("event_n","sum"),severe=("severe_n","sum"),
            down_bars=("dn_n","sum"),any_dispatch=("active","mean"),mean_fcas=("fcas_peak","mean"))
    y=g[MEASURES].sum()
    z=g[[k+"_rate" for k in MEASURES+["off_event","ramp_gap"]]].mean()
    out=x.join(y).join(z)
    out["value_ratio"]=ratio(out.cash,out.perfect_value,1)
    out["vs_time_share"]=ratio(out.cash,out.time_share,1)
    out["pd_ratio"]=ratio(out.pd_value,out.perfect_value,1)
    out["extreme_ratio"]=ratio(out.severe_cash,out.perfect_severe,1)
    out["tail_ratio"]=ratio(out.event_cash,out.perfect_event,1)
    out["fleet_rate"]=ratio(out.cash,out.rated_mw_days)
    out["combined_fleet_rate"]=ratio(out.combined,out.rated_mw_days)
    out["event_fraction"]=ratio(out.event_cash,out.cash,1)
    out["fcas_fraction"]=ratio(out.fcas_cash,out.combined,1)
    return out.reset_index()

def daily_results(f):
    h=f[f.holdout].copy()
    by=[]
    for method in ["frozen","rolling"]:
        included=h[h[method].ne("S0")].copy()
        included["strategy"]=included[method]
        for key,mask in [("all",included.holdout),("ordinary",~included.event_day),("event days",included.event_day),
                         ("severe days",included.severe_n.gt(0)),("strict",included.strict_ordinary),
                         ("active ordinary",included.valid_day&~included.event_day),("pre December",included.day.lt("2026-12-01"))]:
            sub=included.loc[mask]
            by.append(values(sub,["strategy"]).assign(assignment=method,sample=key))
    write(pd.concat(by,ignore_index=True),"operating_results")
    main=h[h.frozen.ne("S0")].copy()
    write(values(main,["frozen","region","block"]),"region_economics")
    write(values(main,["frozen","season","block"]),"season_economics")
    write(values(h,["duid","region","frozen"]),"duid_economics")
    write(values(h[~h.event_day],["duid","region","frozen"]),"duid_ordinary")
    write(values(h[h.event_day],["duid","region","frozen"]),"duid_event_days")
    write(values(f,["duid","period","region"]),"monthly_economics")
    main["strategy"]=main.frozen
    main["duration"]=pd.cut(main.hours,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    pairs=[];cells=[]
    for label,mask in [("ordinary",~main.event_day),("all",main.holdout),("event days",main.event_day),
                       ("active",~main.event_day&main.valid_day),("no_shared",~main.event_day&~main.shared_cp&~main.co_located)]:
        for bucket in [False,True]:
            cols=["region","day"]+(["duration"] if bucket else [])
            a,b=compare_groups(main[mask],cols,["cash_rate","combined_rate","target_cash_rate","fcas_cash_rate","pd_value_rate","cycles"],
                               label+("_duration" if bucket else ""))
            if len(a):pairs.append(a);cells.append(b)
    write(pd.concat(pairs,ignore_index=True),"matched_ordinary_tests")
    write(pd.concat(cells,ignore_index=True),"matched_ordinary_cells")
    cols=["duid","day","region","season","participant","vintage","frozen","rolling","active_day","screened","valid_day","soc_day","valid_soc","mw","load_mw","mwh",
          "co_located","shared_cp","gen_lf","load_lf","hours","cycles","event_day","region_day_high","event_n","severe_n",
          "t30_n","t30_down","t30_up","t30_cap","t30_cheap","peak_n","peak_cheap","peak_base","peak_ceiling",
          "leg_overlap","pd_exceeds_restricted","mid_n","load_base","load_50","dn_n","up_n","grid_dn","uncertain_n","active",
          "submissions","effective_any","large_cross","late_cross","late_cut"]+MEASURES
    write(f[cols],"daily_unit_results")

def joint_comparison(f):
    finer=pd.read_parquet(DATA/"joint128.parquet")
    match=["duid","day","region","mw"]
    z=finer.copy()
    previous=""
    for n in (64,32):
        coarse=pd.read_parquet(DATA/f"joint{n}.parquet")
        suffix="_"+str(n)
        objectives=["perfect_joint","perfect_only","pd_joint_plan","pd_only_plan"]
        z=z.merge(coarse[match+objectives+["pd_joint","pd_only","positive_service_intervals"]],on=match,suffixes=("",suffix),validate="1:1")
        if len(z)!=len(coarse) or len(z)!=len(finer):raise ValueError("grid benchmark coverage")
        if not z.positive_service_intervals.eq(z["positive_service_intervals"+suffix]).all():raise ValueError("different service support")
        # Only an optimised objective is monotone. Realised cash on its plan need not be.
        for k in objectives:
            if (z[k+previous]+1e-4<z[k+suffix]).any():raise ValueError(("finer lattice lost a feasible optimum",k,n))
        previous=suffix
    z=z.merge(f[match+["holdout","frozen","cash","fcas_cash","combined","pd_value","perfect_value","valid_day","event_day","severe_n","dn_n"]],
              on=match,validate="1:1")
    z["stratum"]=np.select([z.severe_n.gt(0),z.event_day],["severe region-day","other event region-day"],default="ordinary region-day")
    z["grid_gain"]=z.perfect_joint-z.perfect_joint_64
    z["coarse_gain"]=z.perfect_joint_64-z.perfect_joint_32
    z["service_option"]=z.perfect_joint-z.perfect_only
    z["pd_service_option"]=z.pd_joint-z.pd_only
    z["offered"]=z.positive_service_intervals.gt(0)
    write(z,"matched_optimisation")
    rows=[]
    for n,a in [("all",z),("offered FCAS",z[z.offered]),("no offers",z[~z.offered]),("without flags",z[z.dn_n.eq(0)])]:
        for key,q in [("all",a),*list(a.groupby("stratum"))]:
            if not len(q):continue
            r=dict(availability=n,sample=key,unit_days=len(q),units=q.duid.nunique(),dates=q.day.nunique(),
                   mw_days=q.mw.sum(),positive_days=int(q.offered.sum()),negative_pd=int(q.pd_joint.lt(0).sum()),
                   exceedances=int(q.combined.gt(q.perfect_joint+.01).sum()))
            for k in ["cash","fcas_cash","combined","pd_value","perfect_value","pd_joint","pd_energy","pd_fcas","perfect_joint","perfect_energy",
                      "perfect_fcas","pd_only","perfect_only","perfect_joint_32","perfect_joint_64","pd_joint_32","pd_joint_64",
                      "coarse_gain","grid_gain","service_option","pd_service_option"]:
                r[k]=q[k].sum()
                r[k+"_rate"]=q[k].sum()/q.mw.sum()
            rows.append(r)
    result=pd.DataFrame(rows)
    write(result,"joint_summary")
    print("Joint",result[["availability","sample","unit_days","perfect_joint","pd_joint","service_option","grid_gain"]].head(3).round(1).to_string(index=False),flush=True)
    return result

def nempulse():
    data=[]
    for month in range(7,13):
        name="optimal" if month==10 else f"optimal_{month}"
        p=RAW/"benchmark"/(name+".json")
        receipt=read(p.with_suffix(".meta.json"))
        if sha(p)!=receipt["sha256"]:raise ValueError(name)
        for row in read(p)["data"]:
            keep=["duid","region","capacity_mw","capacity_mwh","is_commissioning","is_hybrid","unit_class","peer_comparable",
                  "actual_rev","optimal_rev","actual_cycles_per_day","days_solved","days_in_range","forecast_combined_rev","forecast_combined_actual",
                  "forecast_combined_perfect","energy_capture_pct","combined_capture_pct"]
            obs={k:row.get(k) for k in keep}
            for k in ["energy","fcas"]:
                for label in ["actual","optimal","forecast"]:
                    obs[f"{k}_{label}"]=row.get("market_breakdown",{}).get(k,{}).get(label)
            obs["period"]=f"2026-{month:02}";obs["source"]=receipt["url"]
            data.append(obs)
    return pd.DataFrame(data)

def third_party(f):
    gross=nempulse()
    months=f.groupby(["duid","period","region"]).agg(unit_days=("day","size"),registered_mwh=("mwh","mean"),registered_mw=("mw","mean"),
        own_energy=("cash","sum"),own_target=("target_cash","sum"),own_fcas=("fcas_cash","sum"),own_cycles=("cycles","mean"),
        own_joint_proxy=("combined","sum"),own_pd_energy=("pd_value","sum"),own_perfect_energy=("perfect_value","sum"),
        usable_days=("valid_day","sum")).reset_index()
    result=gross.merge(months,on=["duid","period","region"],how="outer",indicator=True,validate="1:1")
    result["combined_gap"]=result.own_joint_proxy-result.actual_rev
    result["capacity_diff"]=ratio(result.capacity_mwh,result.registered_mwh)-1
    # Trading-day boundaries differ from midnight calendar boundaries. Reconstruct
    # calendar-ending months too where the first four hours are in hand.
    early=[]
    for mo in range(7,13):
        day=monthrange(2026,mo)[1] if mo!=12 else 20
        key=f"2026{mo:02}{day:02}"
        p=DAILY/key/"replay.parquet"
        x=pd.read_parquet(p,columns=["duid","period","cash","fcas"])
        q=x[x.period>240].groupby("duid")[["cash","fcas"]].sum().sum(axis=1)
        for i in [mo,mo+1]:
            early.append(pd.DataFrame({"duid":q.index,"period":f"2026-{i:02}","adj":q.to_numpy()*(1 if i>mo else -1)}))
    adj=pd.concat(early,ignore_index=True).groupby(["duid","period"]).adj.sum()
    result=result.join(adj,on=["duid","period"])
    result["calendar_proxy"]=(result.own_joint_proxy+result.adj.fillna(0)).where(result.period.ne("2026-07"))
    result["calendar_gap"]=result.calendar_proxy-result.actual_rev
    result["close_capacity"]=(result.capacity_diff.abs()<=.05)&((ratio(result.registered_mw,result.capacity_mw)-1).abs()<=.05)
    result["both"]=result._merge.eq("both")
    result["matched_days"]=result.both&result.unit_days.eq(result.days_solved)&result.days_in_range.eq(result.days_solved)
    result["comparable"]=result.matched_days&result.close_capacity&result.peer_comparable.eq(True)&~result.is_commissioning.eq(True)
    write(result.drop(columns="_merge"),"external_comparison")
    rows=[]
    for name,a in [("all overlapping",result[result.both]),("similar capacity and coverage",result[result.comparable])]:
        for p,g in a.groupby("period"):
            mv=g.dropna(subset=["own_joint_proxy","actual_rev","optimal_rev"])
            j=mv.dropna(subset=["forecast_combined_rev","forecast_combined_actual","forecast_combined_perfect"])
            rows.append(dict(sample=name,period=p,duids=len(g),common_values=len(mv),forecast_n=len(j),site_mismatch=int((~g.close_capacity).sum()),
                  median_abs_gap=mv.combined_gap.abs().median(),median_abs_calendar_gap=mv.calendar_gap.abs().median(),
                  rank_correlation=mv.own_joint_proxy.corr(mv.actual_rev,method="spearman") if len(mv)>3 else np.nan,
                  actual=mv.actual_rev.sum(),measured=mv.own_joint_proxy.sum(),external_perfect=mv.optimal_rev.sum(),
                  external_same_actual=j.forecast_combined_actual.sum(),external_same_perfect=j.forecast_combined_perfect.sum(),
                  external_same_predispatch=j.forecast_combined_rev.sum()))
    write(pd.DataFrame(rows),"external_summary")
    print("External",result._merge.value_counts().to_dict(),"comparable",result.comparable.sum(),flush=True)

def run():
    guard(285_000_000,"economics including carried local inputs")
    f=prepare()
    daily_results(f)
    joint_comparison(f)
    third_party(f)
    print("Operating results",len(f),guard(stage="operating results"),flush=True)

if __name__=="__main__":
    with own("economics"):run()
