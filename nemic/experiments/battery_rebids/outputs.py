"""One DUID register with separate observation dates and event denominators."""
from __future__ import annotations

import numpy as np
import pandas as pd
from .common import DATA,DAILY,EVIDENCE,REPORT,STATE,read,dump,sha
from .profiles import FIRST,LAST,write
from .runner import own
from .strategy import CODES,TITLES
from .storage import measure

WATCH = {
    "S1":"Check available MW and storage before assuming dispatch.",
    "S2":"Look for additions at or below A$300/MWh during the final half-hour at unchanged availability.",
    "S3":"Separate higher prices from closed capacity, low storage and network limits.",
    "S4":"Read enablement and energy headroom together. Check both service directions.",
    "S5":"Use the unit's own clock profile and the two offer snapshots.",
    "S0":"Withhold a primary interpretation until all support tests pass."
}
COLUMNS = """duid name region station participant as_at from_day strategy strategy_name confidence reason
mw load_mw mwh hours co_located shared_cp registered_days open_days usable_days normal_days peak_intervals charge_intervals
late_eligible late_releases peak_cap t60_cheap t30_cheap t15_cheap peak_cheap t30_release t30_remove cap_change
peak_cheap_rated high_cheap peak_full clean_soc soc_usable hold_60 soc_at16 soc_at20 cycles load50_rated load_release
solar_fraction evening_fraction fcas_intensity fcas_frequency rebids_day applied_rebid_share late_messages
peak_low peak_100_300 peak_300_1000 peak_tail peak_top entropy block_stability rule_stability
early_flag release_flag higher_flag fc_flag retention_rank corner weight gap""".split()
CLOCK = "duid family min_support days messages rate modal_second mode_share concentration degree link_stability".split()

def csv(name):
    return pd.read_csv(EVIDENCE/(name+".csv"),keep_default_na=True)

def register(members,clock):
    def phase(f,end):
        return f[f.as_at.eq(end)].set_index("duid").sort_index()
    latest=phase(members,LAST)
    early=phase(members,FIRST)
    out=latest[[k for k in COLUMNS if k!="duid"]].copy()
    for c in ["strategy","confidence","normal_days","retention_rank","t30_cheap","t30_release","peak_cheap"]:
        out["sep_"+c]=early[c]
    out["sep_strategy"]=out.sep_strategy.fillna("new")
    out["transition"]=np.select([out.sep_strategy.eq("new"),out.strategy.eq("S0"),out.sep_strategy.eq("S0"),out.strategy.eq(out.sep_strategy)],
         ["new registration","unrated now","newly supported","same label"],default="different label")
    old_clock=phase(clock,FIRST)
    new_clock=phase(clock,LAST)
    out["sep_family"]=old_clock.family
    out["sep_family"]=out.sep_family.fillna("new")
    out=out.join(new_clock[[k for k in CLOCK if k!="duid"]].rename(columns={"days":"timing_days","rate":"timing_per_day","messages":"timing_messages"}))
    c=csv("unit_coverage").set_index("duid")
    out=out.join(c[["first","last","fuel","registered_mw","connection","first_eligible","storage_clean","offer_fraction"]])
    ch=pd.read_parquet(DATA/"changes.parquet")
    for layer in ["strategy","execution"]:
        good=ch[ch.layer.eq(layer)&ch.strong]
        name="last_"+layer+"_break"
        out[name]=good.groupby("duid").first_week_after.max()
    for key,prefix,cols in [
        ("duid_ordinary","ordinary_","unit_days cycles cash_rate fcas_cash_rate combined_rate perfect_value_rate pd_value_rate value_ratio"),
        ("duid_economics","assessment_","unit_days cash fcas_cash event_fraction severe_cash combined_rate"),
        ("duid_event_results","spike_","unit_bars dates episodes soc_count soc delivered target20 pre_offer applied_offer repricing_n release price_weighted"),
        ("duid_onsets","onset_","unit_bars dates soc_count soc delivered applied_offer"),
        ("duid_severe_results","extreme_","unit_bars dates delivered price_weighted"),
        ("duid_all_event_results","all_spike_","unit_bars dates delivered")]:
        a=csv(key).set_index("duid")
        if a.index.duplicated().any():raise ValueError(("duplicate observations",key))
        out=out.join(a[cols.split()].add_prefix(prefix))
        for col in cols.split():
            if col in ("unit_bars","dates","episodes","soc_count","repricing_n","unit_days"):
                out[prefix+col]=out[prefix+col].fillna(0).astype(int)
    out["event_support"]=np.select([out.spike_dates.eq(0),out.spike_dates.lt(8)],["no screened dates","fewer than 8 dates"],default="8 or more dates")
    out["watch"]=out.strategy.map(WATCH)
    # Keep latest descriptive evidence and earlier fixed-cohort tests explicit.
    z=csv("release_units")
    clean=z.loc[z["sample"].eq("latest")].set_index("duid")
    if set(clean.index)!=set(out.index[out.strategy.ne("S0")]):raise ValueError("path roster")
    for k in "through clean_released clean_rate lead_p25 lead_p50 lead_p75 last_300 reversed prior_share final_share share_change".split():
        out["path_"+k]=clean[k]
    v=csv("supply_reference")
    q=v.loc[v.level.eq("unit")&v.interval_end.eq("18:00")].set_index("duid")
    for k in ("prior_p50","applied_p50","net_p10","net_p50","net_p90"):
        out["at18_"+k]=q[k]
    t=csv("later_units")
    for key,metric,name in [("applied","median21","offer_mae"),("net","median21","net_mae"),("release","strategy_blend","release_brier")]:
        a=t[t.target.eq(key)&t.method.eq(metric)].set_index("duid")
        if not a.strategy.eq(out.sep_strategy.reindex(a.index)).all():raise ValueError("forecast roster")
        out["test_"+name]=a.loss
    t=csv("policy_units")
    for window in ("evening","day"):
        a=t[t.window.eq(window)].set_index("duid")
        out["test_"+window+"_gain"]=a.gain
    earlier=csv("response_units").set_index("duid")
    if not (earlier.strategy.eq(out.sep_strategy.reindex(earlier.index)).all()
            and earlier.days.eq(81).all() and set(earlier.index)==set(a.index)
            and np.allclose(earlier.reserve,out.test_day_gain.reindex(earlier.index))):
        raise ValueError("sale timing comparison cohort")
    out["test_advance_gain"]=earlier.gain
    scans=csv("telemetry_units")
    for key,prefix,columns in [
        ("all","fpp_all_","complete observed_fraction"),
        ("screened","fpp_","complete support coverage ramp_fraction observed_fraction rate_mae"),
        ("unwarned","fpp_start_","slots complete support ramp_fraction observed_fraction")]:
        a=scans[scans["mask"].eq(key)].set_index("duid")
        if a.index.duplicated().any() or set(a.index)!=set(out.index):raise ValueError(("telemetry cohort",key))
        out=out.join(a[columns.split()].add_prefix(prefix))
    if out.fpp_complete.gt(out.spike_unit_bars).any() or out.fpp_start_complete.gt(out.fpp_complete).any():
        raise ValueError("measurement support")
    out=out.reset_index().sort_values(["strategy","region","duid"],key=lambda v:v.map({k:i for i,k in enumerate(CODES)}) if v.name=="strategy" else v)
    if out.duid.duplicated().any() or set(out.duid)!=set(c.index) or out.family.isna().any():raise ValueError("roster coverage")
    if not (out.spike_unit_bars<=out.all_spike_unit_bars).all():raise ValueError("screened event denominators")
    out.to_csv(REPORT/"duid_groups.csv",index=False,float_format="%.9g",encoding="utf-8-sig")
    return out

def groups(members,clock):
    rows=[];families=[];mix=[]
    for dt in [FIRST,LAST]:
        m=members[members.as_at.eq(dt)].copy()
        c=clock[clock.as_at.eq(dt)]
        for key,s in m.groupby("strategy"):
            r=dict(as_at=dt,strategy=key,name=TITLES[key],units=len(s),mw=s.mw.sum(),mwh=s.mwh.sum(),stable=int(s.confidence.eq("stable").sum()),
                   moderate=int(s.confidence.eq("moderate").sum()),sensitive=int(s.confidence.eq("sensitive").sum()),
                   regions=s.region.nunique(),duids=" ".join(sorted(s.duid)),watch=WATCH[key])
            for reg in ["QLD1","NSW1","VIC1","SA1"]:r[reg]=int(s.region.eq(reg).sum())
            if key!="S0":
                for k in """cycles peak_cap peak_cheap_rated t60_cheap t30_cheap t15_cheap peak_cheap t30_release t30_remove cap_change
                    t15_release t60_release fcas_intensity load50_rated load_release power_sd late_messages rebids_day applied_rebid_share
                    solar_fraction evening_fraction high_cheap peak_full hold_60 retention_rank high_tail high_top entropy soc_at16 soc_at20""".split():
                    y=s[k].dropna()
                    if len(y):r[k]=y.median()
                    r[k+"_n"]=len(y)
                for k in ["peak_low","peak_100_300","peak_300_1000","peak_tail","peak_top"]:
                    r["mean_"+k]=s[k].mean()
                if abs(sum(v for k,v in r.items() if k.startswith("mean_peak"))-1)>.00001:raise ValueError("incomplete tiers")
            rows.append(r)
        for key,g in c.groupby("family"):
            n=g.strategy.value_counts()
            families.append(dict(as_at=dt,family=key,units=len(g),participants=g.participant.nunique(),regions=g.region.nunique(),
                strategies=g[g.strategy.ne("S0")].strategy.nunique(),duids=" ".join(sorted(g.duid)),
                median_rate=g.rate.median(),median_mode_share=g.mode_share.median(),median_link_stability=g.link_stability.median(),
                **{k:int(n.get(k,0)) for k in CODES}))
        j=m[m.classifiable]
        for (reg,key),g in j.groupby(["region","strategy"]):
            mix.append(dict(as_at=dt,region=reg,strategy=key,units=len(g),mw=g.mw.sum(),mwh=g.mwh.sum(),duids=" ".join(sorted(g.duid)),
                      median_pre=g.t30_cheap.median(),median_release=g.t30_release.median(),median_cheap=g.peak_cheap.median(),median_intensity=g.fcas_intensity.median()))
    write(pd.DataFrame(rows),"group_guide")
    write(pd.DataFrame(families),"timing_guide")
    write(pd.DataFrame(mix),"region_groups")

def late_supply_concentration(register):
    """Keep dates paired when omitting individual S2 units or the two largest by rating."""
    rated=register.loc[register.strategy.eq("S2")].sort_values(["mw","duid"],ascending=[False,True]).set_index("duid").mw
    path=EVIDENCE/"supply_reference.csv"
    if sha(path)!=read(STATE/"forward.json")["outputs"]["supply_reference"]:
        raise ValueError("changed five-minute reference")
    ref=csv("supply_reference")
    group=ref.loc[ref.level.eq("group total") & ref.strategy.eq("S2")].set_index("period")
    dates=pd.date_range(end=LAST,periods=21)
    parts=[]
    for day in dates:
        key=day.strftime("%Y%m%d")
        src=DAILY/key/"replay.parquet"
        if sha(src)!=read(STATE/"features"/(key+".json"))["outputs"]["replay.parquet"]:
            raise ValueError(("changed replay",key))
        obs=pd.read_parquet(src,columns=["duid","period","g_q300","g_t30_q300"])
        q=obs.loc[obs.duid.isin(rated.index) & obs.period.between(145,204)].copy()
        q["net"]=q.g_q300.astype(float)-q.g_t30_q300.astype(float)
        z=q.pivot(index="period",columns="duid",values="net").reindex(index=range(145,205),columns=rated.index)
        if not np.isfinite(z.to_numpy()).all():raise ValueError(("missing unit or slot",key))
        z["day"]=day.date().isoformat()
        parts.append(z.reset_index())
    panel=pd.concat(parts,ignore_index=True)
    panel["interval_end"]=panel.period.map(group.interval_end)
    panel["group_net_mw"]=panel[rated.index].sum(axis=1)
    out=[]
    for omit in [[],*[[d] for d in rated.index],list(rated.index[:2])]:
        keep=rated.drop(omit)
        v=panel[keep.index].sum(axis=1).groupby(panel.period)
        t=v.agg(["size","mean","std","min","max"]).rename(columns={"size":"days","mean":"net_mean","std":"net_sd","min":"net_low","max":"net_high"})
        for p in [10,50,90]:t["net_p"+str(p)]=v.quantile(p/100)
        t["interval_end"]=group.interval_end
        t["omitted"]=" ".join(omit) if omit else "none"
        t["units"]=len(keep)
        t["mw"]=keep.sum()
        if not omit and not np.allclose(t.net_p50,group.net_p50.reindex(t.index),atol=.0005,rtol=1.e-6):
            raise ValueError("supply median changed")
        out.append(t.reset_index())
    fields=["period","interval_end","omitted","units","mw","days","net_mean","net_p10","net_p50","net_p90","net_sd","net_low","net_high"]
    write(panel[["day","period","interval_end",*rated.index,"group_net_mw"]],"s2_changes")
    write(pd.concat(out,ignore_index=True)[fields],"s2_sensitivity")

def cases():
    x=pd.read_parquet(DATA/"case_replay.parquet").copy()
    x["export_target"]=x.target.clip(lower=0)
    x["withdraw_target"]=(-x.target).clip(lower=0)
    x["ramp_gen_mw"]=x.gen*12
    x["ramp_charge_mw"]=x.load*12
    x["prior_known"]=x.g_t30_cap.notna().astype(int)
    x["prior_missing_mw"]=x.mw.where(x.prior_known.eq(0),0)
    x["soc_low"]=x.soc.lt(.25).astype(int)
    x["soc_high"]=x.soc.ge(.60).astype(int)
    x["soc_valid"]=x.soc.notna().astype(int)
    x["closed"]=x.g_cap.le(0).astype(int)
    x["open_high"]=x.soc.ge(.60)&x.g_cap.gt(0)
    x["large_add"]=x.step.ge(.20-1e-7)
    x["large_cut"]=x.step.le(-.20+1e-7)
    summ="""mw mwh g_cap g_q300 g_t30_cap g_t30_q300 prior_known prior_missing_mw export_target withdraw_target ramp_gen_mw
       ramp_charge_mw target soc_low soc_high soc_valid grid_down other_down unassigned_local closed open_high eligible large_add large_cut""".split()
    cols={k:(k,"sum") for k in summ}
    for k in ["RRP","pd_rrp","p5_30","p5_15","p5_5","network_complete"]:cols[k]=(k,"first")
    def make(keys):
        g=x.groupby(keys)
        v=g.agg(**cols,units=("duid","nunique"),soc_mean=("soc","mean"),soc_median=("soc","median")).reset_index()
        v["apex"]=v.RRP.eq(v.groupby(["day","region"]).RRP.transform("max"))
        return v
    daily=make(["day","region","end","period"])
    write(daily,"case_fleet")
    by=make(["day","region","end","period","frozen"])
    write(by,"case_groups")
    peaks=daily[daily.apex]
    write(peaks,"case_peaks")
    w=x.merge(peaks[["day","region","end"]],on=["day","region","end"],validate="m:1")
    w=w[["day","region","end","RRP","p5_30","duid","name","frozen","initial","soc","step","stored","network_complete",*summ]]
    write(w,"case_units")

def extra_pairs():
    d=csv("daily_reconciliation")
    first=csv("unit_coverage").set_index("duid")["first"]
    records=[]
    for row in d[d.extra_duids.notna()].itertuples():
        for name in row.extra_duids.split():
            start=first.get(name)
            records.append(dict(day=row.day,duid=name,first_in_roster=start,
                            days_before_registration=(pd.Timestamp(start)-pd.Timestamp(row.day)).days if start else None))
    write(pd.DataFrame(records,columns=["day","duid","first_in_roster","days_before_registration"]),"pre_registration_pairs")

def run():
    with own("register"):
        measure(60_000_000,"preparing outputs")
        members=pd.read_parquet(DATA/"membership.parquet")
        timing=pd.read_parquet(DATA/"execution.parquet")
        a=register(members,timing)
        groups(members,timing)
        late_supply_concentration(a)
        cases()
        extra_pairs()
        write(a.groupby(["sep_strategy","strategy"]).agg(units=("duid","nunique"),mw=("mw","sum"),duids=("duid",lambda x:" ".join(sorted(x)))).reset_index(),"transitions")
        print("Roster",len(a),a.groupby(["strategy","confidence"]).size().to_dict(),measure(stage="register done")["bytes"])

if __name__=="__main__":run()
