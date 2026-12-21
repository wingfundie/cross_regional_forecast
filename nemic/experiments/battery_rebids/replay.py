"""Outcome windows, forecast warning evidence and same-delivery changes."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,STATE,EVIDENCE,DAILY,START,END,SPLIT,guard,dump
from .profiles import write,FIRST,LAST,ratio
from .native import store_frame
from .runner import own

MEASURED=["duid","day","region","mw","load_mw","mwh","hours","participant","name","station","gen_lf","load_lf",
          "event_day","valid_day","soc_day","active_day","screened","co_located","shared_cp","season"]
PRICES=["day","period","region","end","RRP","prev_rrp","pd_rrp","p5_30","p5_15","p5_5","p5_0","hour","pd_peak",
        "spike","severe","episode","onset","episode_1000","onset_1000","full_p5","period_group"]
CASES=[("2026-10-09","SA1"),("2026-10-10","NSW1"),("2026-10-12","NSW1"),("2026-12-15","SA1")]

def label_days(rows,membership):
    """Frozen primary and a separate weekly update restricted to completed trading days."""
    tabs=sorted(membership.as_at.unique())
    ref=membership[membership.as_at.eq(FIRST)].set_index("duid")
    z=rows.copy()
    z["holdout"]=z.day.ge(str(SPLIT))
    z["frozen"]=z.duid.map(ref.strategy).fillna("S0").where(z.holdout,"pre")
    z["tilt"]=z.duid.map(ref.retention_rank).where(z.holdout)
    z["storage_test"]=z.duid.map(ref.soc_usable).eq(True)&z.holdout
    z["vintage"]=z.day.map({d:max([v for v in tabs if v<d],default="") for d in z.day.unique()})
    lagged=membership[["as_at","duid","strategy","soc_usable","retention_rank"]].rename(columns={
        "as_at":"vintage","strategy":"rolling","soc_usable":"roll_storage","retention_rank":"roll_rank"})
    z=z.merge(lagged,on=["vintage","duid"],how="left",validate="m:1")
    z["rolling"]=z["rolling"].fillna("S0").where(z.holdout,"pre")
    if not (z.loc[z.holdout,"vintage"]<z.loc[z.holdout,"day"]).all():raise AssertionError("leaky label")
    return z

def previous_hours(y,d):
    """Prior 4h ending before delivery, including a previous day when necessary."""
    pv=DAILY/(pd.Timestamp(d)-pd.Timedelta(days=1)).strftime("%Y%m%d")/"replay.parquet"
    cur=y[["duid","period","gen","load"]]
    if pv.is_file():
        q=pd.read_parquet(pv,columns=list(cur.columns))
        q=q[q.period.gt(240)].copy()
        q["period"]=q.period.astype(int)-288
        cur=pd.concat([q,cur],ignore_index=True)
    cur=cur.sort_values(["duid","period"])
    for k in ["gen","load"]:
        cur["pre4_"+k]=cur.groupby("duid")[k].transform(lambda x:x.shift().rolling(48,min_periods=48).sum())
    return cur[cur.period.gt(0)][["duid","period","pre4_gen","pre4_load"]]

def collect(stats,market):
    m=market[market.region.ne("TAS1")]
    tails=[];case=[];events=[];calendar=[];wall=[]
    for d in sorted(m.loc[m.spike,"day"].unique()):
        hot=m[m.day.eq(d)&m.spike]
        s=stats[stats.day.eq(d)&stats.region.isin(hot.region)][MEASURED]
        if s.empty:continue
        p=DAILY/d.replace("-","")/"replay.parquet"
        y=pd.read_parquet(p)
        y=y[y.duid.isin(s.duid)]
        y=y.merge(previous_hours(y,d),on=["duid","period"],validate="1:1")
        y=y.merge(s,on="duid",validate="m:1")
        y=y.merge(m.loc[m.day.eq(d),PRICES],on=["day","region","period"],validate="m:1")
        front=y[y.spike].copy()
        tails.append(front)
        for region,g in y.groupby("region"):
            u=g[g.spike]
            if (d,region) in CASES:
                px=u.loc[u.RRP.idxmax()]
                focus=int(px.period)
                start=min(int(u.period.min()),focus-25)
                finish=max(int(u.period.max()),focus+12)
                vv=g[g.period.between(max(1,start-6),min(288,finish+3))].copy()
                case.append(vv)
            afternoon=g[g.spike&g.hour.between(12,16)]
            if not afternoon.empty:
                initial=int(afternoon.period.min())
                w=g[g.period.eq(initial)].copy().set_index("duid")
                w=w[["region","day","period","end","RRP","pd_peak","soc","target","mw","g_cap","g_q300","eligible"]]
                evening=g[g.hour.between(17,20)&g.eligible]
                z=evening.groupby("duid")
                w["evening_max"]=z.RRP.max()
                w["evening_mwh"]=z.gen.sum()
                w["evening_offer"]=ratio(z.g_q300.sum(),z.g_cap.sum())
                w["idle_full"]=((w.soc>=.6)&(abs(w.target)<.05*w.mw)).where(w.soc.notna())
                wall.append(w.reset_index())
    a=pd.concat(tails,ignore_index=True)
    lp=pd.read_parquet(DATA/"energy_tail.parquet")
    a=a.merge(lp,on=["day","duid","period"],how="left",validate="1:1")
    if a[["perfect_mw","pd_mw","p5_30"]].isna().any().any():raise ValueError("event coverage")
    return a,pd.concat(case,ignore_index=True),pd.concat(wall,ignore_index=True)

def metrics(z):
    q=z.copy()
    q["warn"]=q.p5_30.gt(300)
    q["warning"]=np.select([q.pd_rrp.gt(300)&q.warn,q.warn,q.pd_rrp.gt(300)],
                           ["both","P5 only","PD only"],default="neither")
    q["surprise"]=~q.warn
    q["entry"]=q.onset&q.eligible
    q["soc_primary"]=q.soc.where(q.storage_test&q.eligible)
    q["power"]=q.target.clip(lower=0)
    q["rated_mwh"]=q.mw/12
    q["utilisation"]=q.gen/q.rated_mwh
    q["target_share"]=q.power/q.mw
    q["max_share"]=q.g_cap/q.mw
    q["pre_max_share"]=q.g_t30_cap/q.mw
    q["offer_before"]=q.g_t30_q300/q.mw
    q["offer_applied"]=q.g_q300/q.mw
    q["matched"]=q.stable & q.eligible
    q["added"]=(q.step>=.20-1e-7).astype(float).where(q.matched)
    q["removed"]=(q.step<=-.20+1e-7).astype(float).where(q.matched)
    q["ready_before"]=(q.offer_before>=.20).astype(float).where(q.offer_before.notna())
    q["already_flowing"]=(q.initial>=.20*q.mw)
    q["skipped"]=q.target.lt(.05*q.mw)
    q["gen20"]=q.power.ge(.20*q.mw)
    offset=(q.period.astype(float)-1)*300
    q["lead_min"]=(offset-q.applied_sec)/60
    q["t30_age_min"]=(offset-1800-q.g_t30_at)/60
    q["pd_mwh"]=q.pd_mw.clip(lower=0)/12
    q["perfect_mwh"]=q.perfect_mw.clip(lower=0)/12
    for label in ("pd","perfect"):
        p=q[label+"_mw"]
        q[label+"_cash"]=q.RRP*(p.clip(lower=0)*q.gen_lf+p.clip(upper=0)*q.load_lf)/12
    q["pre4_discharge"]=q.pre4_gen/q.mwh
    q["pre4_charge"]=q.pre4_load/q.mwh
    q["step_class"]=np.select([~q.eligible,q.g_t30_cap.isna(),~q.stable&(q.g_t30_cap!=q.g_cap),q.g_cap.le(0),~q.stable,
        q.added.eq(1),q.removed.eq(1)],["screened","no prior","cap changed","closed","other unmatched","release","withdrawal"],default="no large move")
    if (q.t30_age_min< -1.e-5).any() or (q.lead_min<0).any():raise ValueError("snapshot chronology")
    return q

def group_response(y,by):
    # Include all assigned assets whether or not they had a positive offer.
    # Mask only known impediments for the screened version of the comparison.
    f=y.copy()
    f["soc_count"]=f.soc_primary.notna().astype(int)
    f["dollar_den"]=f.RRP*f.rated_mwh*f.gen_lf
    g=f.groupby(by,observed=True,dropna=False)
    w=g.agg(units=("duid","nunique"),unit_bars=("period","size"),dates=("day","nunique"),
          episodes=("episode","nunique"),soc_count=("soc_count","sum"),soc=("soc_primary","mean"),
          initial=("already_flowing","mean"),target20=("gen20","mean"),zero_to_5=("skipped","mean"),
          exposure_mwh=("rated_mwh","sum"),gen_mwh=("gen","sum"),import_mwh=("load","sum"),gross_mw=("power","sum"),
          dispatch_fraction=("utilisation","mean"),pre_offer=("offer_before","mean"),applied_offer=("offer_applied","mean"),
          prior_cap=("pre_max_share","mean"),cap=("max_share","mean"),ready30=("ready_before","mean"),
          repricing_n=("added","count"),release=("added","mean"),remove=("removed","mean"),
          previous_discharge=("pre4_discharge","mean"),fcas_share=("fcas_share","mean"),
          value=("cash","sum"),fcas_value=("fcas","sum"),pd_value=("pd_cash","sum"),
          oracle_value=("perfect_cash","sum"),oracle_mwh=("perfect_mwh","sum"),pd_mwh=("pd_mwh","sum"),
          potential=("dollar_den","sum"),screened_in=("eligible","mean"))
    w["delivered"]=ratio(w.gen_mwh,w.exposure_mwh)
    w["perfect_delivery"]=ratio(w.oracle_mwh,w.exposure_mwh)
    w["pd_delivery"]=ratio(w.pd_mwh,w.exposure_mwh)
    w["value_per_exposed_mwh"]=ratio(w.value,w.exposure_mwh)
    w["value_per_discharge_mwh"]=ratio(w.value,w.gen_mwh)
    w["price_weighted"]=ratio(w.value,w.potential)
    w["relative_to_oracle"]=ratio(w.value,w.oracle_value,1.)
    return w.reset_index()

def group_tables(panel):
    out=[]
    for version in ["frozen","rolling"]:
        f=panel[panel.holdout&panel[version].ne("S0")].copy()
        f["strategy"]=f[version]
        if version=="rolling":f["soc_primary"]=f.soc.where(f.roll_storage.eq(True)&f.eligible)
        for name,mask in [("above_300",f.spike),("above_1000",f.severe),("onset",f.onset),
                    ("onset_unwarned",f.onset&~f.warn),("onset_warned",f.onset&f.warn),("onset_neither",f.onset&f.warning.eq("neither")),
                    ("follow_on",~f.onset),("first_above_1000",f.onset_1000),("evening",f.hour.between(16,20)),
                    ("before_10",f.hour.lt(10)&f.hour.ge(4)),("no_shared_site",~f.co_located&~f.shared_cp)]:
            for filter_name,q in [("all",f[mask]),("screened",f[mask&f.eligible]),("mapped",f[mask&f.no_mapped_limit])]:
                if not len(q):continue
                if filter_name!="screened":
                    q=q.copy()
                    q["soc_primary"]=q.soc.where(q.storage_test if version=="frozen" else q.roll_storage.eq(True))
                    q["added"]=q.step.ge(.20-1e-7).astype(float).where(q.stable)
                    q["removed"]=q.step.le(-.20+1e-7).astype(float).where(q.stable)
                out.append(group_response(q,["strategy"]).assign(sample=name,mask=filter_name,version=version))
    return pd.concat(out,ignore_index=True)

def bootstrap_dates(f,rng,reps=3000):
    """Equal region-day weights. Resample whole dates to retain cross-region dependence."""
    g=f.groupby("day").delta.agg(["sum","count"])
    n=len(g)
    if n<2:return dict(dates=n,lo=np.nan,hi=np.nan,leave_min=np.nan,leave_max=np.nan)
    lo=hi=np.nan
    if n>=8:
        draws=rng.integers(0,n,size=(reps,n))
        vals=g["sum"].to_numpy()[draws].sum(1)/g["count"].to_numpy()[draws].sum(1)
        lo,hi=np.quantile(vals,[.025,.975])
    loo=(g["sum"].sum()-g["sum"])/(g["count"].sum()-g["count"])
    return dict(dates=n,lo=lo,hi=hi,leave_min=loo.min(),leave_max=loo.max())

def compare_groups(x,by,keys,source,ref="S1",col="strategy",seed=992):
    result=[];raw=[];rng=np.random.default_rng(seed)
    # One value per unit/opportunity, one vote per group, then one vote per region-date.
    u=x.groupby([col,"duid",*by],observed=True)[keys].mean().reset_index()
    p=u.groupby([col,*by],observed=True)[keys].mean()
    if ref not in p.index.get_level_values(0):return pd.DataFrame(),pd.DataFrame()
    for k in sorted(set(u[col])-{ref}):
        dif=(p.loc[k]-p.loc[ref])
        for metric in keys:
            a=dif[metric].dropna().rename("delta").reset_index()
            if not len(a):continue
            b=a.groupby(["region","day"]).delta.mean().reset_index()
            names=dict(source=source,group=k,reference=ref,metric=metric)
            row=dict(**names,delta=b.delta.mean(),median=b.delta.median(),positive=(b.delta>0).mean(),
                     region_days=len(b),strata=len(a),regions=b.region.nunique(),**bootstrap_dates(b,rng))
            result.append(row)
            raw.append(b.assign(**names))
    return pd.DataFrame(result),pd.concat(raw,ignore_index=True) if raw else pd.DataFrame()

def paired_tests(tail):
    f=tail[tail.holdout&tail.frozen.ne("S0")&tail.eligible].copy()
    f["strategy"]=f.frozen
    f["duration"]=pd.cut(f.hours,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    f["keep_bin"]=np.select([f.tilt.ge(2/3),f.tilt.le(1/3)],["upper","lower"],default="mid")
    metrics=["utilisation","target_share","soc_primary","offer_before","offer_applied","max_share","added","pre4_discharge","fcas_share"]
    output=[];cells=[]
    for name,mask in [("all",f.spike),("onset",f.onset),("unwarned",f.onset&~f.warn),("severe",f.severe),
                       ("follow_on",~f.onset),("without_12oct",f.spike&f.day.ne("2026-10-12"))]:
        for exact in [False,True]:
            by=["region","day","period"]+(["duration"] if exact else [])
            a,b=compare_groups(f[mask],by,metrics,name+("_duration" if exact else ""))
            if not a.empty:output.append(a);cells.append(b)
            if name in ["onset","unwarned","severe","all"]:
                a,b=compare_groups(f[mask&f.keep_bin.ne("mid")],by,metrics,"tilt_"+name+("_duration" if exact else ""),ref="lower",col="keep_bin")
                if not a.empty:output.append(a);cells.append(b)
    return pd.concat(output,ignore_index=True),pd.concat(cells,ignore_index=True)

def build():
    stat=pd.read_parquet(DATA/"statistics.parquet")
    m=pd.read_parquet(DATA/"opportunities.parquet")
    labels=pd.read_parquet(DATA/"membership.parquet")
    guard(75_000_000,"event replay")
    raw,case,wall=collect(stat,m)
    q=metrics(label_days(raw,labels))
    case=label_days(case,labels)
    wall=label_days(wall,labels)
    print("Events",len(q),"cases",len(case),"walls",len(wall),flush=True)
    store_frame(q,DATA/"tails.parquet")
    store_frame(case,DATA/"case_replay.parquet")
    store_frame(wall,DATA/"afternoon.parquet")
    e=q[q.holdout]
    events=m[m.spike&m.region.ne("TAS1")].copy()
    events["warn"]=events.p5_30.gt(300)
    events["sample"]=np.where(events.day.ge(str(SPLIT)),"holdout","earlier")
    write(events[[*PRICES,"warn","sample"]],"event_calendar")
    write(group_tables(q),"event_group_results")
    write(group_response(e,["day","region","period","end","RRP","p5_30","onset","severe"]),"event_fleet")
    write(group_response(e[e.eligible&e.frozen.ne("S0")],["region","day","frozen"]),"event_by_day")
    write(group_response(e[e.eligible],["duid","region","frozen"]),"duid_event_results")
    write(group_response(e,["duid","region","frozen"]),"duid_all_event_results")
    write(group_response(e[e.eligible&e.onset],["duid","region","frozen"]),"duid_onsets")
    write(group_response(e[e.eligible&e.severe],["duid","region","frozen"]),"duid_severe_results")
    write(group_response(e[e.eligible&e.frozen.ne("S0")],["region","period_group","frozen"]),"event_periods")
    report=["day","end","period","region","duid","mw","mwh","frozen","rolling","vintage","onset","severe","episode","RRP","pd_rrp","p5_30","warn",
            "eligible","step_class","initial","target","gen","load","cash","fcas","g_cap","g_t30_cap","g_t30_q300","g_q300","g_q1000",
            "g_r300","step","lead_min","applied_sec","g_t30_at","stored","soc","soc_primary","soc30","pre4_gen","pre4_load",
            "network_complete","no_mapped_limit","grid_down","other_down","unassigned_local","local_adj","perfect_mw","pd_mw"]
    write(e[report],"event_observations")
    columns=["day","end","period","region","duid","frozen","mw","mwh","initial","target","gen","load","stored","soc","RRP",
              "pd_rrp","p5_30","p5_15","p5_5","g_cap","g_q300","g_t30_q300","step","eligible","network_complete","grid_down","other_down","local_adj","unassigned_local"]
    write(case[columns],"case_intervals")
    write(wall,"afternoon_opportunities")
    a,b=paired_tests(q)
    write(a,"matched_event_tests")
    write(b,"matched_event_cells")
    print("Tests",len(a),guard(stage="replay complete"),flush=True)

if __name__=="__main__":
    with own("replay"):build()
