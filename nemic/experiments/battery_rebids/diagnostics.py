"""Message composition, stability checks and matched case notes independent of price selection."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,EVIDENCE,STATE,DAILY,dates,read,dump,sha,code_hash
from .profiles import FIRST,LAST,write,dates_before
from .outputs import csv
from .runner import own
from .storage import measure

def messages():
    p=STATE/"message_diagnostic.json"
    sig=dict(code=code_hash("diagnostics"),events=[read(STATE/"offers"/(d.strftime("%Y%m%d")+".json"))["files"]["events.parquet"] for d in dates()])
    old=read(p,{})
    if old.get("sig")==sig and all((EVIDENCE/k).is_file() and sha(EVIDENCE/k)==v for k,v in old["files"].items()):return
    use="duid sec entry category skeleton used g_cap l_cap g_bands l_bands g_ladder l_ladder g_other l_other g_material g_late g_latecut l_material".split()
    by=[];h=[];unit=[]
    for dt in dates():
        q=pd.read_parquet(DAILY/dt.strftime("%Y%m%d")/"events.parquet",columns=use)
        timing=np.select([q.sec.lt(-55800),q.sec.lt(0),q.sec.lt(86400)],["before gate","gate to open","in day"],default="later")
        overview=q.groupby(["entry",timing])["used"].agg(["size","sum"]).reset_index()
        overview.columns=["entry","arrival","messages","tracked_slots"]
        h.append(overview.assign(day=str(dt)))
        e=q[q.entry.eq("REBID")&q.sec.between(0,86399)].copy()
        cap=e.g_cap|e.l_cap
        band=e.g_bands|e.l_bands|e.g_ladder|e.l_ladder
        other=e.g_other|e.l_other
        e["move"]=np.select([band&(cap|other),band,cap&other,cap,other],
                            ["bands plus other","bands only","availability and technical","availability only","technical only"],
                            default="no forward change")
        e["mentions_storage"]=e.skeleton.str.contains(r"\b(?:SOC|SOE|STORAGE)\b",regex=True,na=False)
        e["mentions_price"]=e.skeleton.str.contains(r"\b(?:RRP|PRICE|PRICES)\b",regex=True,na=False)
        e["flag_p"]=e.category.fillna("").str.upper().eq("P")
        e["storage_and_p"]=e.mentions_storage&e.flag_p
        e["tracked"]=e.used.gt(0)
        e["messages"]=1
        vals="messages mentions_storage mentions_price flag_p storage_and_p tracked g_material g_late g_latecut l_material".split()
        by.append(e.groupby(["move"],as_index=False)[vals].sum().assign(day=str(dt)))
        unit.append(e.groupby(["duid"],as_index=False)[vals].sum().assign(day=str(dt)))
    h=pd.concat(h,ignore_index=True);y=pd.concat(by,ignore_index=True);u=pd.concat(unit,ignore_index=True)
    rr=csv("daily_reconciliation")
    if h.messages.sum()!=rr.pairs.sum() or y.messages.sum()!=rr.intraday.sum() or u.messages.sum()!=y.messages.sum():raise ValueError("message reconciliation")
    allm=y.groupby("move")[vals].sum().reset_index()
    allm["share"]=allm.messages/allm.messages.sum()
    reg=pd.read_parquet(DATA/"registry.parquet",columns=["day","duid","region"])
    u=u.merge(reg,on=["day","duid"],how="left",validate="1:1")
    frames={"message_types":allm,"arrival_counts":h.groupby(["entry","arrival"],as_index=False)[["messages","tracked_slots"]].sum(),
            "message_months":y.assign(month=y.day.str[:7]).groupby(["month","move"],as_index=False)[vals].sum(),
            "unit_message_counts":u.groupby(["duid","region"],as_index=False)[vals].sum()}
    for k,z in frames.items():write(z,k)
    dump(p,dict(sig=sig,files={k+".csv":sha(EVIDENCE/(k+".csv")) for k in frames}))
    print(allm[["move","messages","storage_and_p","tracked","g_late"]].to_string(index=False))

def conditional_leads():
    """Compare T-60, T-30 and T-15 for the very same high-price deliveries."""
    y=pd.read_parquet(DATA/"tails.parquet")
    y=y[y.holdout&y.frozen.ne("S0")].copy()
    y["t60"]=y.g_t60_q300/y.mw
    y["t15"]=y.g_t15_q300/y.mw
    y["lead_bin"]=np.select([y.lead_min.lt(5),y.lead_min.lt(15),y.lead_min.lt(30),y.lead_min.lt(60)],
                            ["under 5","5 to 15","15 to 30","30 to 60"],default="60 or more")
    rows=[]
    for mask,f in [("screened",y[y.eligible]),("all",y)]:
        for label,sub in [("onset",f[f.onset]),("unwarned onset",f[f.onset&~f.warn]),("later",f[~f.onset]),("severe",f[f.severe])]:
            z=sub.dropna(subset=["t60","offer_before","t15","offer_applied"]).copy()
            for group,g in [("all",z),*list(z.groupby("frozen"))]:
                if g.empty:continue
                rows.append(dict(scope=mask,sample=label,group=group,unit_bars=len(g),units=g.duid.nunique(),days=g.day.nunique(),
                        episodes=g.episode.nunique(),t60=g.t60.mean(),t30=g.offer_before.mean(),t15=g.t15.mean(),applied=g.offer_applied.mean(),
                        available=g.max_share.mean(),earlier=g.pre_max_share.mean(),median_lead=g.lead_min.median(),
                        under_5=g.lead_min.lt(5).mean(),under_15=g.lead_min.lt(15).mean(),under_30=g.lead_min.lt(30).mean(),
                        fixed_n=int(g.stable.sum()),released=int((g.stable&g.step.ge(.20-1e-7)).sum()),
                        removed=int((g.stable&g.step.le(-.20+1e-7)).sum())))
    write(pd.DataFrame(rows),"spike_leads")
    u=y[y.eligible&y.onset].copy()
    v=u.groupby(["region","frozen","warn","step_class"]).agg(dates=("day","nunique"),units=("duid","nunique"),unit_bars=("period","size"),
              mean_start=("initial","mean"),mean_target=("target","mean"),output=("utilisation","mean"),lead=("lead_min","median")).reset_index()
    write(v,"onset_actions")

def retention():
    # An idle first high-price target can still be followed by ordinary production.
    a=csv("afternoon_opportunities")
    f=a[a.holdout&a.eligible&a.storage_test&a.frozen.ne("S0")&a.soc.notna()&a.evening_offer.notna()].copy()
    f["high"]=f.soc.ge(.60)
    f["idle"]=f.high&f.target.abs().lt(.05*f.mw)
    f["later_spike"]=f.evening_max.gt(300)
    f["later_discharge"]=f.evening_mwh/f.mw
    f["later_mw20"]=f.later_discharge.ge(.2)
    stats=[]
    for label,sub in [("all",f),("high charge",f[f.high]),("high and idle",f[f.idle]),("high with material target",f[f.high&~f.idle])]:
        for group,x in [("all",sub),*list(sub.groupby("frozen"))]:
            if not len(x):continue
            stats.append(dict(sample=label,group=group,observations=len(x),units=x.duid.nunique(),days=x.day.nunique(),regions=x.region.nunique(),
               later_spike=int(x.later_spike.sum()),later_export=int(x.later_mw20.sum()),evening_mwh_per_mw=x.later_discharge.mean(),
               median_soc=x.soc.median(),median_price=x.RRP.median(),later_median_peak=x.evening_max.median()))
    write(pd.DataFrame(stats),"afternoon_checks")

def stability():
    x=csv("strategy_membership")
    wide=x.pivot(index="duid",columns="as_at",values="strategy").fillna("new")
    raw=csv("strategy_history").sort_values(["duid","as_at"])
    a=[]
    for uid,block in raw.groupby("duid"):
        supported=block[block.strategy.ne("S0")]
        switched=block.strategy.ne(block.strategy.shift())&block.strategy.ne("S0")&block.strategy.shift().fillna("S0").ne("S0")
        a.append(dict(duid=uid,discovery=wide.at[uid,FIRST],latest=wide.at[uid,LAST],windows=len(block),
          supported=len(supported),labels=supported.strategy.nunique(),switches=int(switched.sum()),
          last_switch=block.loc[switched,"as_at"].max() if switched.any() else None,
          primary=supported.strategy.mode().iloc[0] if len(supported) else None))
    write(pd.DataFrame(a),"membership_persistence")

def run():
    with own("diagnostics"):
        measure(22_000_000,"message validation")
        messages()
        conditional_leads()
        retention()
        stability()
        print("Message and timing checks",measure(stage="diagnostics")["bytes"])

if __name__=="__main__":run()
