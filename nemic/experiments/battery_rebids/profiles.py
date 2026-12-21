"""Observable routine behaviour, strictly trailing windows and transparent support."""
from __future__ import annotations
import numpy as np
import hashlib
import pandas as pd
from .common import DATA, EVIDENCE, STATE, SPLIT, END, dump, guard
from .features import SUPPLY, DEMAND
from .native import store_frame

FIRST=(pd.Timestamp(SPLIT)-pd.Timedelta(days=1)).strftime("%Y-%m-%d")
LAST=str(END)
WINDOW=90
MIN_DAYS=21
MIN_BARS=300
HI_MIN=60
GEN=["supply_"+str(t) for t in SUPPLY]
LOAD=["demand_"+str(t) for t in DEMAND]
STATIC=["name","participant","station","region","mw","load_mw","mwh","hours","co_located","shared_cp","gen_lf","load_lf"]
EVENTS=["submissions","pre_day","effective_any","avail_only","avail_and_other","vol_only","vol_mixed","other_only",
        "no_future_change","crossed","large_cross","late_cross","late_cut","l_reprice","soc_word","price_word"]

def dates_before(end,days=WINDOW):
    return (pd.Timestamp(end)-pd.Timedelta(days=days-1)).date().isoformat(),str(end)

def window_digest(data,end):
    """Later observations cannot invalidate or refit an earlier discovery window."""
    w=data[data.day.between(*dates_before(end))].sort_values(["day","duid"])
    if w.day.nunique()!=WINDOW:raise ValueError("unfilled discovery window")
    return hashlib.sha256(pd.util.hash_pandas_object(w,index=False).values.tobytes()).hexdigest()

def write(frame,name):
    EVIDENCE.mkdir(exist_ok=True,parents=True)
    frame.to_csv(EVIDENCE/f"{name}.csv",index=False,float_format="%.9g",encoding="utf-8",date_format="%Y-%m-%d %H:%M:%S")

def ratio(a,b,min_n=1e-10):
    return a.div(b.where(b>=min_n))

def routine_rows(f,criterion="main"):
    ok=f.valid_day & ~f.event_day
    if criterion=="strict":
        ok &= f.soc_day & ~f.co_located & f.carried.eq(0)
    elif criterion=="active":
        ok=f.active_day & ~f.event_day
    elif criterion=="all":
        ok=f.valid_day
    elif criterion=="no_bind":
        ok &= f.dn_n.eq(0)&f.up_n.eq(0)
    elif criterion!="main":raise ValueError(criterion)
    return f[ok]

def aggregate(data, end, days=WINDOW, criterion="main", *, roster=None):
    """Summarise with period denominators, not an unweighted mean of daily percentages."""
    begin,end=dates_before(end,days)
    f=data[data.day.between(begin,end)].copy()
    if roster is None:roster=f
    info=roster.sort_values("day").drop_duplicates("duid",keep="last").set_index("duid")[STATIC]
    out=info.copy()
    out["as_at"]=end
    out["from_day"]=begin
    days_seen=f.groupby("duid")
    for k,ser in {"registered_days":days_seen.size(),"open_days":days_seen.active_day.sum(),
                  "prior_gate_days":days_seen.screened.sum(),"usable_days":days_seen.valid_day.sum(),
                  "event_days":f[f.event_day&f.valid_day].groupby("duid").size(),
                  "first_eligible":f[f.valid_day].groupby("duid").day.min()}.items():
        out[k]=ser.reindex(info.index,fill_value="" if k=="first_eligible" else 0)
    f=routine_rows(f,criterion)
    g=f.groupby("duid",sort=False)
    sums=g.sum(numeric_only=True)
    avg=g.mean(numeric_only=True)
    def S(k):return sums[k]
    def R(a,b,n=1e-10):return ratio(S(a),S(b),n)
    r={"normal_days":g.size(),"soc_days":S("soc_day"),"clean_soc":R("valid_soc","obs"),
       "peak_intervals":S("peak_n"),"high_intervals":S("high_n"),"prior_high_n":S("prior_hi_n"),
       "charge_intervals":S("mid_n"),"peak_active":R("peak_n","peak_valid_n"),
       "total_obs":S("obs"),"late_eligible":S("t30_n"),"late_releases":S("t30_down"),
       "unchanged_cap":R("t30_n","t30_obs"),"prior_obs":R("t30_obs","peak_valid_n"),
       "capped_out":R("clip_g","obs"),"capped_in":R("clip_l","obs"),"carry_frac":R("carried","obs"),
       "grid_excluded":R("grid_dn","obs"),"local_excluded":R("uncertain_n","obs"),"discharge_excluded":R("dn_n","obs"),
       "charge_excluded":R("up_n","obs"),"power_sd":avg.power_std,"active_intervals":R("active","obs"),
       "fcas_intensity":avg.fcas_peak,"fcas_frequency":R("fcas_enabled","obs"),
       "cycles":avg.cycles,"cycles_sd":g.cycles.std(),"target_cycles":avg.target_cycles,
       "discharge_mwh_day":avg.movement_mwh,"charge_mwh_day":avg.import_mwh,
       "solar_fraction":R("solar_mwh","import_mwh"),"evening_fraction":R("peak_mwh","movement_mwh"),
       "core_solar_fraction":R("solar_core_mwh","import_mwh"),"core_evening_fraction":R("evening_core_mwh","movement_mwh"),
       "peak_cap":avg.peak_headroom,"solar_cap":avg.mid_headroom,"entropy":avg.entropy,
       "peak_cheap_rated":avg.mw_cheap_peak,"load50_rated":avg.mw_cheap_mid,
       "peak_low":R("peak_low","peak_base"),"peak_cheap":R("peak_cheap","peak_base"),
       "peak_100_300":ratio(S("peak_cheap")-S("peak_low"),S("peak_base")),
       "peak_300_1000":R("peak_mid","peak_base"),"peak_tail":R("peak_tail","peak_base"),
       "peak_top":R("peak_ceiling","peak_base"),"effective_q300":R("peak_r300","peak_base"),
       "unfiltered":R("unfiltered_cheap","unfiltered_base"),"day_cheap":R("all_cheap","all_base"),
       "day_tail":R("all_tail","all_base"),"day_top":R("all_ceiling","all_base"),
       "high_cheap":R("high_cheap","high_base"),"high_top":R("high_ceiling","high_base"),
       "high_tail":R("high_tail","high_base"),"high_mid":R("high_mid","high_base"),
       "high_40":R("hi40_cheap","hi40_base"),"high_60":R("hi60_cheap","hi60_base"),
       "stable_cheap":R("stable_high","stable_base"),"prior_cheap":R("prior_cheap","prior_cap"),
       "hold_n":S("hold_n"),"hold_60":R("soc_held","hold_n",12),"hold_80":R("hold80","hold_n",12),
       "peak_full":R("peak_soc_60","peak_soc_n",HI_MIN),"soc_at16":avg.start_16,"soc_at17":avg.start_17,
       "soc_at20":avg.start_20,"soc_peak":avg.open_soc,"high_idle":avg.share_hi_idle,
       "cap_change":R("cap_changed","t30_obs"),"release_10pct":R("t30_cross10","t30_n"),
       "release_30pct":R("t30_cross30","t30_n"),"release_1000":R("down_1000","t30_n"),
       "release_regional":R("down_r300","t30_n"),"full_swing":R("recast","t30_n"),
       "release_size":R("t30_material_mw","t30_down"),"load_release":R("load_step","load_eligible"),
       "load_drop":R("load_drop","load_eligible"),"late_offer":R("late_defend","late_possible"),
       "n_rebids":S("submissions"),"rebids_day":avg.submissions,"pre_day":avg.pre_day,
       "applied_rebid_share":R("effective_any","submissions"),"moved_day":avg.large_cross,
       "late_messages":avg.late_cross,"load_moved_day":avg.l_reprice}
    for k in EVENTS[3:]:r[k+"_share"]=R(k,"submissions")
    for t in [15,30,60]:
        p=f"t{t}_"
        r.update({p+"cheap":R(p+"cheap",p+"cap"),p+"rated":avg[p+"mw"],p+"release":R(p+"down",p+"n"),
                  p+"remove":R(p+"up",p+"n"),p+"eligible":S(p+"n")})
    r.update({"supply_"+str(t):R("gen_"+str(t),"core_base") for t in SUPPLY})
    r.update({"demand_"+str(t):R("load_"+str(t),"load_base") for t in DEMAND})
    out=out.join(pd.DataFrame(r))
    for k in ["normal_days","soc_days","late_eligible","peak_intervals","high_intervals","prior_high_n","charge_intervals","n_rebids"]:
        out[k]=out[k].fillna(0).astype(int)
    out["soc_usable"]=out.clean_soc.ge(.90)&out.soc_days.ge(MIN_DAYS//2)
    out["high_usable"]=out.soc_usable&out.high_intervals.ge(HI_MIN)
    out["prior_usable"]=out.soc_usable&out.prior_high_n.ge(HI_MIN)
    for col in ["soc_at16","soc_at17","soc_at20","soc_peak","hold_60","hold_80","peak_full","stable_cheap"]:
        out.loc[~out.soc_usable,col]=np.nan
    for col in ["high_cheap","high_mid","high_tail","high_top","high_idle","high_40","high_60"]:
        out.loc[~out.high_usable,col]=np.nan
    out.loc[~out.prior_usable,"prior_cheap"]=np.nan
    out["reason"]=np.select([out.registered_days.eq(0),out.open_days.eq(0),out.prior_gate_days.eq(0),out.normal_days.lt(MIN_DAYS),
                              out.peak_intervals.lt(MIN_BARS),out.charge_intervals.lt(MIN_BARS),out.late_eligible.lt(MIN_BARS)],
                             ["outside window","no open day","activity gate pending","short history","thin evening supply","thin daytime load","thin matched history"],default="eligible")
    out["classifiable"]=out.reason.eq("eligible")
    out["fc_flag"]=out.fcas_intensity.ge(.35)
    out["quiet_flag"]=out.power_sd.lt(.075)
    if len(out) and np.isinf(out.select_dtypes("number").to_numpy()).any():raise ValueError("infinite profile")
    return out.sort_index()

def windows():
    ends=pd.date_range(FIRST,LAST,freq="7D").strftime("%Y-%m-%d").tolist()
    return sorted(set(ends+[LAST]))

def run():
    guard(25_000_000,"profiles")
    data=pd.read_parquet(DATA/"statistics.parquet")
    roster=data.drop_duplicates("duid",keep="last")
    history=[]
    for end in windows():
        z=aggregate(data,end)
        history.append(z.reset_index())
        print(end,len(z),z.classifiable.sum(),z.soc_usable.sum(),flush=True)
    f=pd.concat(history,ignore_index=True)
    store_frame(f,DATA/"profiles.parquet")
    a=f[f.as_at.eq(FIRST)]
    b=f[f.as_at.eq(LAST)]
    write(a,"discovery_profiles")
    write(b,"current_profiles")
    write(f,"rolling_profiles")
    write(aggregate(data,LAST,days=data.day.nunique(),roster=roster).reset_index(),"full_period_profiles")
    for name in ["strict","no_bind","active","all"]:
        store_frame(aggregate(data,FIRST,criterion=name).reset_index(),DATA/f"profiles_{name}.parquet")
    dump(STATE/"profile_support.json",{x:df.reason.value_counts().to_dict() for x,df in [(FIRST,a),(LAST,b)]})
    print(a.groupby("reason").size(),b.groupby("reason").size(),guard(stage="profiles done"))
if __name__=="__main__":run()
