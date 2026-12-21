"""Day-scale sufficient statistics. Every ratio carries its own denominator."""
from __future__ import annotations
import sys,time
from datetime import date
import numpy as np
import pandas as pd

from .common import DATA,STATE,DAILY,SERVICES,dates,read,sha,dump,guard,code_hash,utc
from .native import store_frame
from .carry import patch
from .energy import power_integral
from .effective import check
from .runner import own

SUPPLY=[0,50,75,100,150,200,250,300,500,1000,5000]
DEMAND=[-100,-50,0,25,50,75,100,150,300]
FLAGS=["grid_down","grid_up","other_down","other_up","other"]

def storage_screen(stored,initial,target,mwh,mw):
    """Reject implausible readings. Never infer a full battery from a missing trace."""
    s=np.asarray(stored,float)
    pct=s/np.asarray(mwh,float)
    size=np.maximum(0.25,.03*np.asarray(mw,float))
    active=(np.maximum(np.abs(initial),np.abs(target))>=size)
    bad=~np.isfinite(pct)|(pct<0)|(pct>1.05)
    flat=np.zeros_like(bad)
    # Inputs are DUID rows, 288 interval columns. Only long constant runs that
    # coincide with at least 30 min of material movement are flagged.
    for j,a in enumerate(s):
        starts=np.r_[0,np.flatnonzero(np.diff(a)!=0)+1,len(a)]
        ii=np.flatnonzero(np.diff(starts)>=12)
        for idx in ii:
            lo,hi=starts[idx:idx+2]
            if active[j,lo:hi].sum()>=6:flat[j,lo:hi]=True
    return np.where(bad|flat,np.nan,pct),bad,flat

def clean_shift(before,after,old_max,new_max,ladder,minutes=30):
    """Positive movement increases offered energy at or below a strike, at fixed MAXAVAIL."""
    valid=(new_max>0)&np.isclose(old_max,new_max,rtol=0,atol=.001)&(ladder==1)&np.isfinite(before)&np.isfinite(after)
    delta=after-before
    share=np.divide(delta,new_max,out=np.full(before.shape,np.nan),where=valid)
    return valid,share

def event_sums(events):
    # A simultaneous GEN + LOAD message is a single unit submission. Intraday
    # means that the acceptance falls within the delivery trading day.
    ed=events[events.entry.eq("REBID")].copy()
    e=ed[ed.sec.between(0,86399)].copy()
    f=e[["duid"]].copy()
    f["submissions"]=1
    f["effective_any"]=(e.used>0).astype(int)
    cap=e.g_cap|e.l_cap
    band=e.g_bands|e.l_bands|e.g_ladder|e.l_ladder
    other=e.g_other|e.l_other
    f["avail_only"]=cap&~band&~other
    f["avail_and_other"]=cap&~band&other
    f["vol_only"]=band&~cap&~other
    f["vol_mixed"]=band&(cap|other)
    f["other_only"]=other&~band&~cap
    f["no_future_change"]=~(cap|band|other)
    f["crossed"]=e.g_shift
    f["large_cross"]=e.g_material
    f["late_cross"]=e.g_late
    f["late_cut"]=e.g_latecut
    f["l_reprice"]=e.l_material
    f["soc_word"]=e.skeleton.str.contains(r"\b(?:SOC|SOE|STORAGE)\b",regex=True,na=False)
    f["price_word"]=e.skeleton.str.contains(r"\b(?:RRP|PRICE|PRICES)\b",regex=True,na=False)
    out=f.groupby("duid").sum()
    out["pre_day"]=ed[ed.sec<0].groupby("duid").size().reindex(out.index,fill_value=0)
    if not out[["avail_only","avail_and_other","vol_only","vol_mixed","other_only","no_future_change"]].sum(axis=1).eq(out.submissions).all():
        raise ValueError("rebid classes")
    return out

def calc(day,reg,market,network,carry):
    folder=DAILY/day.replace("-","")
    d=pd.read_parquet(folder/"dispatch.parquet")
    b=patch(day,pd.read_parquet(folder/"offers.parquet"),carry)
    audit=check(day.replace("-",""),b) if (folder/"verified.parquet").is_file() else []
    if not b[["g_valid","l_valid"]].all().all():
        raise ValueError(("unlinked offers",day,b.loc[~b.g_valid,"duid"].unique()))
    events=pd.read_parquet(folder/"events.parquet")
    keys=["duid","period"]
    full=d.merge(b,on=keys,validate="1:1").merge(reg,on="duid",validate="m:1")
    full=full.merge(market,on=["region","end","period"],validate="m:1",suffixes=("","_m"))
    full=full.merge(network.drop(columns="day"),on=["duid","end"],how="left",validate="1:1")
    full=full.sort_values(keys).reset_index(drop=True)
    if len(full)!=288*len(reg) or not full.groupby("duid").period.size().eq(288).all():raise ValueError(("calendar",day,len(full)))
    if not (full.day.eq(day)&full.day_m.eq(day)).all():raise ValueError(("delivery mismatch",day))
    n=len(reg)
    units=full.iloc[::288].duid.to_numpy()
    def v(k):return full[k].to_numpy().reshape(n,288)
    def take(k):return full[k].to_numpy()[::288]
    def num(k):return v(k).astype(float)
    def flag(k):return full[k].eq(True).to_numpy().reshape(n,288)
    def total(x):return np.nansum(x,axis=1)
    def count(mask):return mask.sum(axis=1)
    def mean(x,mask=True):
        denom=count(np.isfinite(x)&mask)
        return np.divide(total(np.where(mask,x,0)),denom,out=np.full(n,np.nan),where=denom>0)
    def rate(numerator,denominator):
        return np.divide(numerator,denominator,out=np.full(n,np.nan),where=denominator>0)
    def masked(x,mask):return total(np.where(mask,x,0))
    stat={k:take(k) for k in ["duid","day","region","name","participant","station","mw","load_mw","mwh","hours","gen_lf","load_lf","co_located","shared_cp","event_day","region_day_high","pd_peak","afternoon_spike","season"]}
    mw=num("mw");l_mw=num("load_mw");cap=num("mwh")
    target=num("target");initial=num("initial");stored=num("stored")
    if not np.isfinite(target).all() or not np.isfinite(initial).all():raise ValueError(("missing power",day))
    soc,bad,flat=storage_screen(stored,initial,target,cap,mw)
    price=num("RRP")
    discharge,charge=power_integral(initial,target)
    cash=price*(discharge*num("gen_lf")-charge*num("load_lf"))
    services=np.stack([num(k) for k in SERVICES])
    service_price=np.stack([num(k+"RRP") for k in SERVICES])
    missing_fcas=~np.isfinite(services).all(axis=0)
    fcas=np.nansum(services*service_price,axis=0)/12
    intensity=np.max(np.nan_to_num(services),axis=0)/mw
    # A service can overlap other contingency products. MW across services are
    # never summed to infer reserved capacity. Dollar contributions are additive.
    op=~v("intervention")&(v("MARKETSUSPENDEDFLAG").astype(str)!="1")
    g=num("g_cap");l=num("l_cap")
    gt=num("g_total");lt=num("l_total")
    local=num("local_code")>0
    # Known opposing terms stay directional. When local adjustment is present
    # without a directional match, exclude it from both primary opportunities.
    uncertain=local&~(flag("grid_down")|flag("grid_up")|flag("other"))
    complete=v("network_complete")
    down=flag("grid_down")|flag("other_down")|uncertain
    up=flag("grid_up")|flag("other_up")|uncertain
    # Unresolved effective versions cannot be presumed irrelevant even in a
    # different region. Keep every observation in the all-interval companion.
    clear=op&~down&complete
    open_g=clear&(gt>0)
    open_l=op&~up&complete&(lt>0)
    peak=v("evening");solar=v("solar");hours=v("hour")
    main=peak&open_g
    high=main&(soc>=.50)
    moderate=peak&clear&(price>=150)&(price<=280)&np.isfinite(soc)
    away=num("g_ceiling")
    cheap=num("g_q300")
    mid=num("g_q1000")-cheap
    spike=price>300
    if not np.allclose(np.minimum(num("g_raw"),g),gt,atol=.002,rtol=0) or not np.allclose(np.minimum(num("l_raw"),l),lt,atol=.002,rtol=0):
        raise ValueError(("clipping",day))
    if np.any((gt<num("g_q1000")+away-.01)|(lt<num("l_q300")-.01)):raise ValueError("overlap")
    if np.any(np.abs(num("avail")-g)>.001) or np.any(np.abs(num("min_avail")-l)>.001):
        # An external availability adjustment can differ from a submitted cap.
        stat["dispatch_cap_diff"]=count((np.abs(num("avail")-g)>.001)|(np.abs(num("min_avail")-l)>.001))
    else:stat["dispatch_cap_diff"]=np.zeros(n,int)
    stat.update(obs=np.full(n,288),valid_soc=count(np.isfinite(soc)),bad_soc=count(bad),flat_soc=count(flat),
                missing_soc=count(~np.isfinite(stored)),over_soc=count(stored>1.05*cap),negative_soc=count(stored<0),
                initial_soc=soc[:,0],end_soc=soc[:,-1],start_16=soc[:,144],start_17=soc[:,156],start_20=soc[:,192],
                open_soc=mean(soc,peak&clear),avg_soc=mean(soc),soc_held=count(moderate&(soc>=.60)&(np.abs(target)<.05*mw)),
                hold_n=count(moderate),hold80=count(moderate&(soc>=.80)&(np.abs(target)<.05*mw)),
                peak_soc_60=count(peak&clear&(soc>=.60)),peak_soc_n=count(peak&clear&np.isfinite(soc)),
                movement_mwh=total(discharge),import_mwh=total(charge),cycles=total(discharge)/cap[:,0],
                gate_cycles=total(np.maximum(initial+target,0)/24)/cap[:,0],
                target_cycles=total(np.maximum(target,0)/12)/cap[:,0],
                power_std=np.std(target/mw,axis=1),active=count(np.abs(target)>.05*mw),
                solar_mwh=masked(charge,solar),peak_mwh=masked(discharge,peak),solar_core_mwh=masked(charge,(hours>=9)&(hours<15)),
                evening_core_mwh=masked(discharge,(hours>=17)&(hours<20)),cash=total(cash),fcas_cash=total(fcas),
                cash_dis=total(discharge*price*num("gen_lf")),cash_in=total(charge*price*num("load_lf")),
                target_cash=total(price*(np.maximum(target,0)*num("gen_lf")+np.minimum(target,0)*num("load_lf"))/12),
                event_cash=masked(cash,spike),severe_cash=masked(cash,price>1000),event_cash_clear=masked(cash,spike&clear),
                event_dis=masked(discharge,spike),severe_dis=masked(discharge,price>1000),event_n=count(spike),
                event_clear_n=count(spike&clear),event_target=masked(np.maximum(target,0)/mw,spike&clear),
                event_hits=count((target>=.2*mw)&spike&clear),severe_n=count(price>1000),
                fcas_peak=mean(intensity,op),fcas_enabled=count(intensity>0),fcas_missing=count(missing_fcas),
                any_offer=count((g>0)|(l>0)),clip_g=count(num("g_raw")>g+.001),clip_l=count(num("l_raw")>l+.001),
                excess_g=total(np.maximum(num("g_raw")-g,0)),excess_l=total(np.maximum(num("l_raw")-l,0)),
                peak_n=count(main),high_n=count(high),peak_valid_n=count(peak&clear),mid_n=count(solar&open_l),
                peak_headroom=mean(g/mw,peak&clear),mid_headroom=mean(l/l_mw,solar&op&~up&complete),
                missing_network_n=count(~complete),peak_unknown_n=count(peak&~complete),
                dn_n=count(down),up_n=count(up),other_n=count(flag("other")),local_n=count(local),
                grid_dn=count(flag("grid_down")),grid_up=count(flag("grid_up")),uncertain_n=count(uncertain),
                intervention_n=count(~op),carried=count(v("carry")),
                entropy=mean(num("g_entropy"),main&(cheap>0)),energy_limited=count(np.isfinite(num("g_limit"))&(num("g_limit")>0)))
    for name,mask in [("all",open_g),("peak",main),("high",high),("hi40",main&(soc>=.4)),("hi60",main&(soc>=.6)),
                      ("unfiltered",peak&(gt>0)),("core",open_g&(hours>=17)&(hours<20))]:
        for col,x in [("base",gt),("low",num("g_q100")),("cheap",cheap),("mid",mid),
                      ("tail",gt-num("g_q1000")-away),("ceiling",away),("r300",num("g_r300"))]:
            stat[name+"_"+col]=masked(x,mask)
    for t in SUPPLY:stat["gen_"+str(t)]=masked(num("g_q"+str(t)),open_g&(hours>=17)&(hours<20))
    for t in DEMAND:stat["load_"+str(t)]=masked(num("l_q"+str(t)),solar&open_l)
    stat["load_base"]=masked(lt,solar&open_l)
    stat["mw_cheap_peak"]=mean(cheap/mw,peak&clear)
    stat["mw_cheap_mid"]=mean(num("l_q50")/l_mw,solar&op&~up&complete)
    stat["share_hi_idle"]=mean((np.abs(target)<.05*mw).astype(float),high)
    stat["high_soc_t30"]=masked(num("g_t30_q300"),high)
    stat["high_cap_t30"]=masked(num("g_t30_cap"),high)
    # Use the initial storage observation six intervals earlier for T-30 state
    # conditioning. It is an operating-state measurement, never a public signal.
    soc30=np.full_like(soc,np.nan)
    soc30[:,6:]=soc[:,:-6]
    prior_hi=peak&clear&(soc30>=.50)&(num("g_t30_cap")>0)
    stat["prior_hi_n"]=count(prior_hi)
    stat["prior_cheap"]=masked(num("g_t30_q300"),prior_hi)
    stat["prior_cap"]=masked(num("g_t30_cap"),prior_hi)
    stat["stable_high"]=masked(cheap,main&(soc30>=.50)&(soc>=.50))
    stat["stable_base"]=masked(gt,main&(soc30>=.50)&(soc>=.50))
    stat["avg_peak_ask"]=rate(masked(num("g_price_sum"),main),stat["peak_base"])
    stat["avg_solar_bid"]=rate(masked(num("l_price_sum"),solar&open_l),stat["load_base"])
    stat["t30_obs"]=count(peak&clear&np.isfinite(num("g_t30_cap")))
    stat["positive_load"]=count(solar&open_l&(num("l_q50")>=.2*l))
    stat["core_v"]=count(open_g&(hours>=17)&(hours<20))
    for horizon in (15,30,60):
        pre="g_t"+str(horizon)+"_"
        before=num(pre+"q300");a=num(pre+"cap")
        valid,step=clean_shift(before,cheap,a,g,num(pre+"same_price"))
        within=peak&clear&valid
        label=f"t{horizon}_"
        stat[label+"n"]=count(within)
        stat[label+"cap"]=masked(a,peak&clear)
        stat[label+"cheap"]=masked(before,peak&clear)
        stat[label+"mw"]=mean(before/mw,peak&clear)
        stat[label+"down"]=count(within&(step>=.20-1e-7))
        stat[label+"up"]=count(within&(step<=-.20+1e-7))
        stat[label+"cross10"]=count(within&(step>=.10-1e-7))
        stat[label+"cross30"]=count(within&(step>=.30-1e-7))
        stat[label+"material_mw"]=masked((cheap-before)/mw,within&(step>=.20-1e-7))
        if horizon==30:
            stable=valid;g_step=step
            stat["cap_changed"]=count(peak&clear&np.isfinite(a)&(np.abs(a-g)>.001))
            stat["recast"]=count(within&(num(pre+"q300")<=.50*a)&(cheap>=.80*g))
            stat["down_r300"]=count(within&(num("g_r300")-num("g_t30_r300")>=.20*g-1.e-6))
            stat["down_1000"]=count(within&(num("g_q1000")-num("g_t30_q1000")>=.20*g-1.e-6))
    changing=events.loc[events.l_ladder,"duid"].unique()
    same=np.broadcast_to(~np.isin(units,changing)[:,None],l.shape)
    lvalid,lstep=clean_shift(num("l_t30_q50"),num("l_q50"),num("l_t30_cap"),l,same)
    stat["load_eligible"]=count(lvalid&solar&op&~up&complete)
    stat["load_step"]=count(lvalid&solar&op&~up&complete&(lstep>=.20-1e-7))
    stat["load_drop"]=count(lvalid&solar&op&~up&complete&(lstep<=-.20+1e-7))
    stat["early_high"]=count((hours>=12)&(hours<17)&spike&clear&np.isfinite(soc))
    stat["early_keep"]=count((hours>=12)&(hours<17)&spike&clear&(soc>=.60)&(target<.05*mw))
    stat["early_full"]=count((hours>=12)&(hours<17)&spike&clear&(soc>=.60))
    stat["late_defend"]=count((hours>=17)&(hours<21)&clear&(g>0)&(cheap>=.50*g))
    stat["late_possible"]=count((hours>=17)&(hours<21)&clear&(g>0))
    summary=pd.DataFrame(stat).set_index("duid")
    ev=event_sums(events).reindex(summary.index,fill_value=0)
    # Include D-1 revisions even for an intraday-silent DUID.
    prebid=events[events.entry.eq("REBID")&events.sec.lt(0)].groupby("duid").size()
    ev["pre_day"]=prebid.reindex(summary.index,fill_value=0)
    summary=summary.join(ev).reset_index()
    # Compact replay panel: the 20 native bands remain recoverable in the ZIPs.
    common=["duid","period","initial","target","stored","g_cap","l_cap","g_q100","g_q300","g_q1000","g_r300","l_q0","l_q50","l_q100",
            "g_t60_q300","g_t60_cap","g_t30_q300","g_t30_cap","l_t30_q50","l_t30_cap","g_t15_q300","g_t15_cap","applied_sec",
            "g_t30_at","g_ceiling","local_code","local_adj","carry","g_limit"]
    panel=full[common].copy()
    for c,x in dict(soc=soc,soc30=soc30,gen=discharge,load=charge,cash=cash,fcas=fcas,fcas_share=intensity,eligible=clear,
                    network_complete=complete,no_mapped_limit=op&~down,withdrawal_ok=op&~up&complete,stable=stable,step=g_step,load_step=lstep,grid_down=flag("grid_down"),
                    other_down=flag("other_down"),unassigned_local=uncertain).items():
        panel[c]=x.ravel()
    for k in panel.select_dtypes("float").columns:
        if k not in ("cash","fcas","applied_sec","g_t30_at"):panel[k]=panel[k].astype(np.float32)
    panel.period=panel.period.astype("int16")
    return summary,panel,audit

def screen(f,warm):
    # This is an observable activity screen, never a statement of COD.
    history=pd.concat([warm[["duid","day","cycles"]],
                       f[["duid","day","gate_cycles"]].rename(columns={"gate_cycles":"cycles"})],ignore_index=True)
    dates=pd.date_range(history.day.min(),history.day.max()).strftime("%Y-%m-%d")
    a=history.pivot(index="day",columns="duid",values="cycles").reindex(dates)
    ok=((a.rolling(7,min_periods=1).sum()>=1)&(a.rolling(28,min_periods=1).sum()>=4))
    # Missing days contribute no evidence. Crossing the threshold today only
    # qualifies tomorrow, including in windowed comparisons.
    prior=ok.cummax().shift(fill_value=False)
    f=f.copy()
    f["screened"]=[prior.at[d,u] for d,u in zip(f.day,f.duid)]
    f["active_day"]=f.any_offer.ge(12)&f.obs.eq(288)&f.intervention_n.eq(0)
    f["valid_day"]=f.screened&f.active_day
    f["soc_day"]=f.valid_day&f.valid_soc.ge(259)
    return f

def run(requested=()):
    reg=pd.read_parquet(DATA/"registry.parquet")
    market=pd.read_parquet(DATA/"opportunities.parquet")
    net=pd.read_parquet(DATA/"binding_flags.parquet")
    unknown=pd.read_parquet(DATA/"unknown_bindings.parquet",columns=["end"])
    market["network_complete"]=~market.end.isin(unknown.end)
    carried=pd.read_parquet(DATA/"carry.parquet")
    aggs=[];checks=[]
    common={n:sha(DATA/(n+".parquet")) for n in ["registry","opportunities","binding_flags","unknown_bindings","carry"]}
    fingerprint=code_hash("features","carry","effective","energy")
    with own("features"):
        for d in dates():
            day=d.strftime("%Y%m%d")
            if requested and day not in requested:continue
            src=DAILY/day
            outputs=[src/"statistics.parquet",src/"replay.parquet"]
            if not (STATE/"offers"/(day+".json")).exists():raise ValueError(("not extracted",day))
            inputs={n:sha(src/(n+".parquet")) for n in ["dispatch","offers","events","verified"] if (src/(n+".parquet")).exists()}
            signature={"code":fingerprint,"context":common,"daily":inputs}
            p=STATE/"features"/(day+".json")
            last=read(p,{})
            if last.get("signature")==signature and all(q.exists() and sha(q)==last["outputs"][q.name] for q in outputs):
                aggs.append(pd.read_parquet(outputs[0]));checks.extend(last["audit"]);continue
            if d.day%5==1:guard(35_000_000,"features")
            x,y,audit=calc(str(d),reg[reg.day.eq(str(d))],market[market.day.eq(str(d))],net[net.day.eq(str(d))],carried)
            store_frame(x,outputs[0]);store_frame(y,outputs[1])
            dump(p,dict(signature=signature,audit=audit,outputs={q.name:sha(q) for q in outputs},at=utc()))
            print(day,len(x),len(y),audit,flush=True)
            aggs.append(x);checks.extend(audit)
        f=screen(pd.concat(aggs,ignore_index=True),pd.read_parquet(DATA/"warmup.parquet"))
        print("Unit days",len(f),"eligible",f.valid_day.sum(),"bad storage",f.bad_soc.sum(),flush=True)
        if not requested:
            if len(f)!=len(reg):raise ValueError("roster mismatch")
            store_frame(f,DATA/"statistics.parquet")
            store_frame(pd.DataFrame(checks),DATA/"bidmove_audit.parquet")
            guard(stage="features done")

if __name__=="__main__":run(sys.argv[1:])
