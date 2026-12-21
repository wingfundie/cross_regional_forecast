"""Evidence inventory, source reconciliations and pre/post split integrity."""
from __future__ import annotations
import hashlib,sys
from pathlib import Path
import numpy as np
import pandas as pd
from .common import DATA,DAILY,STATE,HERE,RAW,ROOT,EVIDENCE,START,END,SPLIT,REPORT,sha,dump,read,guard,utc,code_hash,dates
from .profiles import FIRST,LAST,write,ratio
from .freeze import check
from .acquire import path,meta
from .runner import own
from .storage import measure

def sources(verify=False):
    rows=[]
    for p in sorted((STATE/"sources").glob("*.json")):
        r=read(p)
        loc=path(p.stem)
        if loc.stat().st_size!=r["bytes"] or verify and sha(loc)!=r["sha256"]:raise ValueError(("changed raw input",p))
        rows.append(dict(key=p.stem,product=p.stem.rsplit("_",1)[0],source=r["url"],mode=r["source_mode"],
             member=r.get("archive_member",""),sha256=r["sha256"],bytes=r["bytes"],retrieved_utc=r.get("retrieved_utc"),
             source_modified=r.get("last_modified"),historical_receipt=None,local_reuse=not loc.is_relative_to(DATA)))
    for p in sorted((STATE/"generic").glob("*.json")):
        r=read(p)
        if verify:
            for name,h in r["outputs"].items():
                if sha(DATA/"generic"/name)!=h:raise ValueError(("generic projection",name))
            if r.get("local_path") and sha(ROOT/r["local_path"])!=r["sha256"]:raise ValueError(("local reuse changed",p))
        rows.append(dict(key="DISPATCHIS_"+p.stem,product="DISPATCHIS",source=r["url"],mode=r["mode"],
                         member="All selected files" if r["mode"]!="current reports" else "Digest of sorted member names and hashes",
                         sha256=r["sha256"],bytes=r["bytes"],retrieved_utc=r["retrieved_utc"],source_modified=r.get("last_modified"),
                         historical_receipt=None,local_reuse=r["mode"]=="local",first=r["first"],last=r["last"],selected=r["expected"]))
    for p in sorted((RAW/"benchmark").glob("*.meta.json")):
        r=read(p)
        a=p.with_name(p.name.replace(".meta.json",".json"))
        if sha(a)!=r["sha256"]:raise ValueError(("benchmark changed",p))
        rows.append(dict(key="NEMPulse_"+a.stem,product="NEMPulse",source=r["url"],mode="CC BY 4.0, derived from AEMO",
                        sha256=r["sha256"],bytes=r["bytes"],retrieved_utc=r.get("retrieved"),local_reuse=False))
    for f,kind,u in [("proposal.txt","Extracted public proposal","https://share.gemini.google/5UYRUGaSx3ET"),
                     ("gemini.html","Public proposal page","https://gemini.google.com/share/861356fbdf7be3c4299ef4b4cebb557d")]:
        p=RAW/f
        if p.is_file():
            rows.append(dict(key=kind,product="Methodology",source=u,mode="public share",sha256=sha(p),bytes=p.stat().st_size,
                             retrieved_utc="2026-12-21",local_reuse=False))
    source=pd.DataFrame(rows)
    if source.key.duplicated().any() or not source.sha256.str.fullmatch("[a-f0-9]{64}").all():raise ValueError("source lineage")
    write(source,"sources")
    return source

def audit_daily(verify=False):
    rows=[];summaries=[]
    source_hashes={k:sha(DATA/f"{k}.parquet") for k in ["registry","opportunities","binding_flags","unknown_bindings","carry"]}
    prices={k:sha(DATA/f"{k}.parquet") for k in ["registry","market","pd"]}
    dispatch_inputs={k:sha(DATA/f"{k}.parquet") for k in ["registry","coefficients","equations"]}
    for day in dates():
        key=day.strftime("%Y%m%d")
        f=read(STATE/"features"/(key+".json"))
        d=read(STATE/"dispatch"/(key+".json"))
        o=read(STATE/"offers"/(key+".json"))
        en=read(STATE/"energy"/(str(day)+".json"))
        src=DAILY/key
        if not d.get("ok") or not o.get("ok"):raise ValueError(("daily owner",key))
        if (o["signature"]["dispatch"]!=d["files"]["dispatch.parquet"] or
            o["signature"]["code"]!=code_hash("common","native","offers") or
            d["signature"]["code"]!=code_hash("common","native","dispatch") or
            f["signature"]["code"]!=code_hash("features","carry","effective","energy") or
            en["signature"]["code"]!=code_hash("energy","inventory") or
            f["signature"]["context"]!=source_hashes or en["signature"]["inputs"]!=prices or
            d["signature"]["inputs"]!=dispatch_inputs or o["signature"]["inputs"]["registry"]!=prices["registry"]):
            raise ValueError(("stale output",key))
        for name in ["offers","dispatch"]:
            release=read(meta(name+"_"+(key[:6] if day.month<=10 else key)))
            if release["sha256"]!=(o if name=="offers" else d)["signature"]["source"]:raise ValueError(("raw archive changed",key,name))
        files={**d["files"],**o["files"],**f["outputs"],**en["outputs"]}
        extra=read(STATE/"effective"/(key+".json"),{})
        if extra:
            from .checksources import key as effective_key
            if (extra["sig"]["code"]!=code_hash("effective","offers","native") or
                extra["sig"]["sha256"]!=read(meta(effective_key(key)))["sha256"] or extra["sig"]["registry"]!=prices["registry"]):
                raise ValueError(("stale effective sample",key))
            files.update(extra["files"])
            for option in ["joint32","joint64","joint128"]:
                j=read(STATE/option/(key+".json"))
                if j["sig"]["common"]!={**prices,"code":code_hash("joint","energy")}:raise ValueError(("stale joint model",key))
                if j["sig"]["shape"]!=extra["files"]["shapes.parquet"]:raise ValueError("service availability mismatch")
                files[option+".parquet"]=j["sha256"]
        if verify:
            for name,h in files.items():
                if sha(src/name)!=h:raise ValueError(("hash mismatch",name,key))
        for name,h in f["signature"]["daily"].items():
            if files[name+".parquet"]!=h:raise ValueError(("stale features",name,key))
        a=o["audit"];b=d["audit"];bidmove=a["bidmove"]
        row=dict(day=str(day),pairs=a["linked"],intraday=a["intraday"],headers=a["headers"],sparse=a["sparse"],
                 pairs_applied=a["available_pairs"],carry_pairs=a["invalid_pairs"],track_rows=b["track_rows"],
                 power_rows=b["unit_rows"],storage_present=b["storage_rows"],prior_defaults=b["prior_day_default"],
                 missing_track=b["missing_offertrack"],unit_intervention=b["intervention_rows"],cp_mismatch=b["cp_disagreements"],
                 mirror_issues=a["mirrored_differences"],missing_same_day=a["unmatched_same_day"],
                 price_ladder_flag=a["ladder_after_gate"],unusual_time=a["unexpected_time"],
                 mismatch_g_cap=a["mismatch_g_cap"],mismatch_l_cap=a["mismatch_l_cap"],extra_duids=" ".join(a["extra_pairs"]),
                 no_daily_header=" ".join(a["missing_submissions"]),band_check=bidmove.get("compared",0),
                 band_differences=bidmove.get("mismatches",0),offer_source=a["offers"]["sha256"],dispatch_source=b["dispatch"]["sha256"],
                 output_digest=sha("".join(k+v for k,v in sorted(files.items())).encode()),outputs=len(files))
        rows.append(row)
    out=pd.DataFrame(rows)
    if not out.headers.eq(2*out.pairs).all() or not out.power_rows.eq(out.pairs_applied+out.carry_pairs).all():raise ValueError("panel not balanced")
    if not out.track_rows.eq(out.power_rows).all():raise ValueError("tracking journal")
    if out[["missing_track","missing_same_day","unusual_time","mirror_issues","band_differences","cp_mismatch"]].sum().sum()>0:raise ValueError("raw audit failed")
    write(out,"daily_reconciliation")
    return out

def coverage(stat):
    extra=pd.read_parquet(DATA/"registry_other.parquet")
    other=extra.groupby(["duid","reason"]).agg(start=("day","min"),last=("day","max"),days=("day","size")).reset_index()
    write(other,"non_scheduled")
    roster=pd.read_parquet(DATA/"registry.parquet")
    z=roster.groupby("duid").agg(first=("day","min"),last=("day","max"),registered_days=("day","size"),fuel=("fuel","last"),
         station=("station","last"),connection=("cp","last"),participant=("participant","last"),snapshot=("snapshot","last"),
         registration_versions=("reg_start","nunique"),mw_min=("mw","min"),mw_max=("mw","max"),registered_mw=("registered_mw","last"),
         mwh_min=("mwh","min"),mwh_max=("mwh","max"),gen_lf_low=("gen_lf","min"),gen_lf_high=("gen_lf","max"),
         load_lf_low=("load_lf","min"),load_lf_high=("load_lf","max"))
    g=stat.groupby("duid")
    z=z.join(g[["obs","valid_soc","missing_soc","over_soc","negative_soc","bad_soc","flat_soc","any_offer","active_day","valid_day",
                "soc_day","carried","submissions","pre_day","effective_any","late_cross","late_cut","vol_only","vol_mixed","avail_only",
                "avail_and_other","no_future_change","other_only","clip_g","clip_l","intervention_n","dispatch_cap_diff","fcas_missing",
                "grid_dn","dn_n","up_n","uncertain_n","missing_network_n"]].sum())
    z["first_eligible"]=stat[stat.valid_day].groupby("duid").day.min()
    z["storage_clean"]=ratio(z.valid_soc,z.obs)
    z["offer_fraction"]=ratio(z.any_offer,z.obs)
    z["rebids_per_open_day"]=ratio(stat[stat.active_day].groupby("duid").submissions.sum(),z.active_day)
    write(z.reset_index(),"unit_coverage")
    if not np.allclose((roster.g_max/roster.gen_lf).round(0),23200) or not np.allclose((roster.l_max/roster.load_lf).round(0),23200):
        raise ValueError("loss directions")
    return z

def price_audit():
    m=pd.read_parquet(DATA/"opportunities.parquet")
    if len(m)!=len(dates())*288*5 or m.duplicated(["region","end"]).any():raise ValueError("time coverage")
    f=m[m.region.ne("TAS1")]
    if (f.pd_time>=f.start).any() or f.loc[f.spike,"p5_30"].isna().any():raise ValueError("forecast misalignment")
    for lag in [30,15,5,0]:
        if (m["proc_"+str(lag)]>(m.start-pd.Timedelta(minutes=lag))).any():raise ValueError("processing time")
    f=f.assign(sample=np.where(f.day.ge(str(SPLIT)),"assessment","before"),alert=f.p5_30>300,warning=f.onset&f.p5_30.gt(300))
    u=f.groupby(["sample","region"]).agg(days=("day","nunique"),bars=("end","size"),max_rrp=("RRP","max"),min_rrp=("RRP","min"),
        above_300=("spike","sum"),above_1000=("severe","sum"),episodes=("onset","sum"),severe_episodes=("onset_1000","sum"),
        warned_episodes=("warning","sum"),event_days=("event_day","sum"),p5_rows=("p5_30","count"))
    u.event_days=u.event_days//288
    u["severe_days"]=f[f.severe].groupby(["sample","region"]).day.nunique().reindex(u.index,fill_value=0)
    write(u.reset_index(),"price_coverage")
    pre=pd.read_parquet(DATA/"pd.parquet")
    fields=["day","source","PREDISPATCHSEQNO","report_time","processed"]
    v=pre[fields].groupby("day").agg({"source":"first","PREDISPATCHSEQNO":"first","report_time":"min","processed":"max"}).reset_index()
    v["rows"]=pre.groupby("day").size().reindex(v.day).to_numpy()
    if not (v.rows==48*5).all() or v.day.nunique()!=len(dates()):raise ValueError("PD coverage")
    write(v,"predispatch_issues")
    return f

def run(verify=False):
    with own("quality"):
        start=measure(55_000_000,"evidence reconciliation",verify=verify)
        stat=pd.read_parquet(DATA/"statistics.parquet")
        members=pd.read_parquet(DATA/"membership.parquet")
        frozen=check(stat,members)
        src=sources(verify)
        day=audit_daily(verify)
        reg=coverage(stat)
        market=price_audit()
        checker=pd.read_parquet(DATA/"bidmove_audit.parquet")
        write(checker,"effective_bid_checks")
        if (len(checker)!=38 or checker[["gap","mismatches"]].sum().sum()!=0):raise ValueError("Independent sample failed")
        if len(reg)!=stat.duid.nunique() or stat.obs.sum()!=day.power_rows.sum():raise ValueError("unit-hour aggregation")
        if (stat.valid_soc>stat.obs).any() or (stat.valid_day&~stat.screened).any():raise ValueError("screen mismatch")
        if (stat.event_cash.abs().gt(1e-4)&~stat.event_day).any():raise ValueError("regime overlap")
        for k in ["day","duid","region"]:
            if stat[k].isna().any():raise ValueError(k)
        if not np.allclose(stat[["peak_cheap","peak_mid","peak_tail","peak_ceiling"]].sum(axis=1),stat.peak_base,atol=.01):raise ValueError("tier sums")
        a=read(STATE/"network_final.json")
        a.pop("unknown_times",None)
        dd=[read(p) for p in (STATE/"generic").glob("*.json")]
        grid=read(STATE/"network_sources.json")
        summary=dict(dates=len(day),unit_days=len(stat),unit_bars=int(stat.obs.sum()),valid_days=int(stat.valid_day.sum()),raw_sources=len(src),
             registration_rows=len(reg),frozen=frozen,raw_dates_vetted=bool(verify),joined_headers=int(day.headers.sum()),sparse_rows=int(day["sparse"].sum()),
             messages=int(day.pairs.sum()),intra=int(day.intraday.sum()),pre=int(stat.pre_day.sum()),standing=int(day.prior_defaults.sum()),
             effective_checks=int(checker.compared.sum()),comparators=checker.day.nunique(),storage_clean=int(stat.valid_soc.sum()),
             storage_over=int(stat.over_soc.sum()),storage_flat=int(stat.flat_soc.sum()),storage_missing=int(stat.missing_soc.sum()),
             max_only=int(stat.avail_only.sum()),other_only=int(stat.other_only.sum()),no_change=int(stat.no_future_change.sum()),
             max_other=int(stat.avail_and_other.sum()),volume_only=int(stat.vol_only.sum()),volume_mixed=int(stat.vol_mixed.sum()),
             late=int(stat.late_cross.sum()),large=int(stat.large_cross.sum()),any_move=int(stat.crossed.sum()),
             mismatched_bands=int(day.band_differences.sum()),checked_bands=int(day.band_check.sum()),power_diff=int(stat.dispatch_cap_diff.sum()),
             duplicates=int(sum(r["audit"]["repeats"] for r in dd)),price_differences=int(sum(r["audit"]["price_diff"] for r in dd)),
             prices=int(sum(r["audit"]["price_rows"] for r in dd)),network=a,network_products=grid,
             network_missing_times=int(pd.read_parquet(DATA/"unknown_bindings.parquet").end.nunique()),
             unknown_unit_bars=int(stat.missing_network_n.sum()),local_unknown=int(stat.uncertain_n.sum()),
             table_coverage=int(stat.obs.sum()-stat.missing_network_n.sum()),mapped_up=int(stat.up_n.sum()),mapped_down=int(stat.dn_n.sum()),
             positive_grid=int(stat.grid_dn.sum()),interventions=int(stat.intervention_n.sum()),seconds_anchor=int(stat.obs.sum()),
             oversub_gen=int(stat.clip_g.sum()),oversub_load=int(stat.clip_l.sum()),soc_checked=int(stat.soc_day.sum()),
             forecast_rows=len(market),time_share=read(STATE/"time_share.json")["exceptions"])
        if summary["prices"]!=5*288*len(day) or summary["price_differences"]:raise ValueError("independent RRP comparison")
        if sum(summary[k] for k in ["max_only","other_only","no_change","max_other","volume_only","volume_mixed"])!=summary["intra"]:raise ValueError("classification partition")
        dump(EVIDENCE/"reconciliation.json",summary)
        for n in ["bound_checks","solver_checks"]:
            write(pd.read_parquet(DATA/(n+".parquet")),n)
        print("Reconciled",len(reg),len(src),summary["effective_checks"],measure(stage="provenance done")["bytes"])

if __name__=="__main__":run("--verify" in sys.argv)
