"""Out-of-sample event sensitivity to four-second measured power.

All group assignments, price cuts and network masks are fixed by the earlier
study. The primary measured comparison requires 75 distinct good readings and
a matching participant in a single FPP version. No gap filling is performed.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from .common import DATA,EVIDENCE,STATE,sha,dump,code_hash,read
from .profiles import write
from .runner import own
from .storage import measure
from .telemetry import OUT,wanted
from .scan_sources import RECORD,check
from .replay import compare_groups

PAIR=["duid","end"]
SIZE=75

def aggregate(raw):
    """At four-second spacing the energy of each sample is MW divided by 900."""
    x=raw.copy()
    if x.duplicated(PAIR+["version","scan"]).any():
        raise ValueError("duplicate telemetry timestamp")
    v=x.groupby(PAIR).version.transform("max")
    x=x.loc[x.version.eq(v)].copy()
    x["remaining"]=(x.end-x.scan).dt.total_seconds()
    x["on_grid"]=x.remaining.between(0,296) & x.remaining.mod(4).eq(0)
    x["good"]=x.quality.eq(1)&np.isfinite(x.power)
    x["late"]=x.quality.eq(-1)
    x["suspect"]=x.quality.eq(2)
    x["bad"]=x.quality.eq(0)
    x["positive"]=x.power.clip(lower=0)
    x["negative"]=(-x.power).clip(lower=0)
    x["end_mw"]=x.power.where(x.remaining.eq(0))
    x["schedule_end"]=x.scheduled.where(x.remaining.eq(0))
    y=x.groupby(PAIR,as_index=False).agg(
        version=("version","first"),users=("participant","nunique"),identities=("participant","count"),meter_participant=("participant","first"),
        scans=("scan","size"),grid=("on_grid","sum"),good=("good","sum"),suspect=("suspect","sum"),
        bad=("bad","sum"),late=("late","sum"),mean_power=("power","mean"),
        mean_schedule=("scheduled","mean"),last_power=("end_mw","first"),last_scheduled=("schedule_end","first"),
        power_min=("power","min"),power_max=("power","max"),gross_export=("positive","sum"),gross_import=("negative","sum"))
    y["full"]=y.scans.eq(SIZE)&y.grid.eq(SIZE)&y.good.eq(SIZE)&y.users.eq(1)&y.identities.eq(SIZE)
    y["gross_export"]/=900
    y["gross_import"]/=900
    if not np.allclose(y.loc[y.full,"mean_power"],(y.gross_export-y.gross_import)[y.full]*12,atol=.00001):
        raise ValueError("signed telemetry energy")
    return y

MEASURES="mean_power mean_schedule last_power last_scheduled power_min power_max gross_export gross_import".split()

def combine(panel,stats):
    a=panel.merge(stats,on=PAIR,how="left",validate="1:1")
    a["status"]=np.select([a.scans.isna(),a.users.ne(1)|a.meter_participant.ne(a.participant)|a.identities.ne(a.scans),
        a.scans.ne(SIZE)|a.grid.ne(SIZE),a.good.ne(SIZE)],
        ["no direct match","participant mismatch","incomplete clock","quality exclusion"],default="complete")
    a["observed"]=a.status.eq("complete")
    if not a.loc[a.observed,"full"].all():
        raise ValueError("bad coverage")
    # Never publish a five-minute value from an incomplete/low-quality trace.
    a.loc[~a.observed,MEASURES]=np.nan
    for k in ["scans","good","suspect","late","bad"]:
        a[k]=a[k].fillna(0).astype(int)
    a["observed_gen"]=a.gross_export/a.rated_mwh
    a["observed_import"]=a.gross_import/a.rated_mwh
    a["observed_cash"]=a.RRP*(a.gross_export*a.gen_lf-a.gross_import*a.load_lf)
    a["observed_rate"]=a.observed_cash/a.mw
    a["ramp_rate"]=a.cash/a.mw
    a["error"]=a.observed_gen-a.utilisation
    a["absolute"]=a.error.abs()
    a["net_ramp"]=(a.gen-a.load)*12
    a["net_difference"]=a.mean_power-a.net_ramp
    a["absolute_mw"]=a.net_difference.abs()
    a["outlier"]=((a.power_max>a.mw*1.05)|(a.power_min<-a.load_mw*1.05))&a.observed
    a["stress_low"]=a.observed_gen.fillna(0)
    a["stress_high"]=a.observed_gen.fillna(1)
    a["duration"]=pd.cut(a.hours,[0,1.5,3,np.inf],labels=["short","medium","long"],right=False)
    a["band"]=np.select([a.tilt.ge(2/3),a.tilt.le(1/3)],["upper","lower"],default="other")
    return a

def collect():
    register=wanted()
    audit=[]
    records=[]
    focus=None
    for key,select in sorted(register.items()):
        entry=check(key,select)
        if entry is None:raise FileNotFoundError(key)
        raw=pd.read_parquet(OUT/(key+".parquet"))
        if len(raw)!=entry["retained_scans"] or raw.quality.eq(1).sum()!=entry["good_scans"]:
            raise ValueError(("telemetry counts",key))
        if key=="20261012_1":focus=raw
        rec={k:v for k,v in entry.items() if k!="sig"}
        rec["requested"]=entry["sig"]["requested"]
        rec["extractor"]=entry["sig"]["code"]
        audit.append(rec)
        q=aggregate(raw)
        records.append(q)
    src=pd.DataFrame(audit)
    exception=read(RECORD)
    dump(EVIDENCE/"telemetry_outage.json",exception)
    write(pd.DataFrame(exception["missing"]),"telemetry_gaps")
    p=pd.read_parquet(DATA/"tails.parquet")
    p=p[p.holdout&p.spike].copy()
    p["end"]=pd.to_datetime(p.end)
    if p.duplicated(PAIR).any() or len(p)!=src.expected_pairs.sum():
        raise ValueError("opportunity grid")
    y=pd.concat(records,ignore_index=True)
    if not y.set_index(PAIR).index.isin(p.set_index(PAIR).index).all():
        raise ValueError("unexpected delivery")
    a=combine(p,y)
    excluded={pd.Timestamp(r["end"]):r["units"] for r in exception["missing"]}
    affected=a[a.end.isin(excluded)]
    if affected.status.ne("no direct match").any() or affected.groupby("end").size().to_dict()!=excluded:
        raise ValueError("outage coverage")
    a.loc[a.end.isin(excluded),"status"]="no published interval"
    if len(a[["region","end"]].drop_duplicates())!=503 or a.day.nunique()!=31:
        raise ValueError("changed later event sample")
    write(src,"telemetry_sources")
    return a,focus

def describe(f):
    g=f[f.observed]
    exposure=g.rated_mwh.sum()
    d=dict(slots=len(f),dates=f.day.nunique(),duids=f.duid.nunique(),expected_scans=len(f)*SIZE,
           returned_scans=int(f.scans.sum()),good_scans=int(f.good.sum()),
           no_match=int(f.status.eq("no direct match").sum()),source_gap=int(f.status.eq("no published interval").sum()),
           wrong_participant=int(f.status.eq("participant mismatch").sum()),
           incomplete=int(f.status.eq("incomplete clock").sum()),quality_excluded=int(f.status.eq("quality exclusion").sum()),
           complete=len(g),support=g.day.nunique(),observed_duids=g.duid.nunique(),coverage=len(g)/len(f) if len(f) else np.nan,
           over_nameplate=int(g.outlier.sum()),rated_mwh=exposure)
    if len(g):
        d.update(ramp_export=g.gen.sum(),measured_export=g.gross_export.sum(),ramp_import=g.load.sum(),
              measured_import=g.gross_import.sum(),ramp_fraction=g.gen.sum()/exposure,
              observed_fraction=g.gross_export.sum()/exposure,zero_target_fraction=g.target.le(0).mean(),
              signed_mw_mae=g.absolute_mw.mean(),rate_mae=g.absolute.mean(),bias=g.error.mean(),
              p95_error=g.absolute.quantile(.95),cash_proxy=g.cash.sum(),measured_proxy=g.observed_cash.sum(),
              per_exposure=g.observed_cash.sum()/exposure,per_discharge=g.observed_cash.sum()/g.gross_export.sum() if g.gross_export.sum()>0 else np.nan)
    return d

def totals(a):
    rows=[]
    for mask,p in [("all",a),("screened",a[a.eligible]),("frozen screened",a[a.eligible&a.frozen.ne("S0")])]:
        for sample,g in [("spikes",p),("onset",p[p.onset]),("unwarned",p[p.onset&~p.warn]),
                         ("severe",p[p.severe]),("later",p[~p.onset])]:
            for dim,k,f in [("total","all",g),*[("group",s,b) for s,b in g.groupby("frozen")],
                            *[("region",r,b) for r,b in g.groupby("region")]]:
                rows.append(dict(mask=mask,sample=sample,level=dim,key=k,**describe(f)))
    units=[]
    for uid,g in a.groupby("duid"):
        for mask,sub in [("all",g),("screened",g[g.eligible]),("unwarned",g[g.eligible&g.onset&~g.warn])]:
            units.append(dict(duid=uid,region=g.region.iloc[0],strategy=g.frozen.iloc[0],mask=mask,**describe(sub)))
    group=pd.DataFrame(rows)
    by_unit=pd.DataFrame(units)
    write(group,"telemetry_summary")
    write(by_unit,"telemetry_units")
    return group

def compare(a):
    base=a[a.frozen.ne("S0")].copy()
    results=[];values=[]
    def test(d,key,reference,axes,sample,screen):
        # The two estimates use exactly the same rows. Separately stress-test
        # the missing observations with opposing 0% and 100% output scenarios.
        d=d.copy()
        ref=d[key].eq(reference)
        d["conservative"]=d.stress_low.where(~ref,d.stress_high)
        d["favourable"]=d.stress_high.where(~ref,d.stress_low)
        d["ramp_overlap"]=d.utilisation.where(d.observed)
        d["ramp_rate_overlap"]=d.ramp_rate.where(d.observed)
        d["signed_overlap"]=d.net_ramp.where(d.observed)/d.mw
        d["measured_net"]=d.mean_power/d.mw
        metrics=["utilisation","ramp_overlap","observed_gen","error","conservative","favourable",
                 "signed_overlap","measured_net","observed_rate","ramp_rate_overlap"]
        report,raw=compare_groups(d,axes,metrics,sample,ref=reference,col=key,seed=187)
        if len(report):
            results.append(report.assign(screen=screen,partition=key))
            values.append(raw.assign(screen=screen,partition=key))
    for name,choice in [("unwarned",base.onset&~base.warn),("all starts",base.onset),
                        ("all spikes",base.spike),("severe",base.severe),
                        ("without 12 October",base.onset&~base.warn&base.day.ne("2026-10-12"))]:
        for screen,mask in [("screened",base.eligible),("duration",base.eligible),
                            ("all",base.spike),("known terms",base.no_mapped_limit),
                            ("separate site",base.eligible&~base.co_located&~base.shared_cp),
                            ("without extremes",base.eligible&~base.outlier)]:
            if name!="unwarned" and screen not in ("screened","duration","all"):continue
            axes=["region","day","period"]+(["duration"] if screen=="duration" else [])
            z=base[choice&mask]
            test(z,"frozen","S1",axes,name,screen)
            test(z[z.band.ne("other")],"band","lower",axes,name,screen)
    f=pd.concat(results,ignore_index=True)
    # One independent join back to the original, unfiltered matched contrast.
    old=pd.read_csv(EVIDENCE/"matched_event_tests.csv")
    check=f[f.partition.eq("frozen")&f.source.eq("unwarned")&f.screen.eq("screened")&f.metric.eq("utilisation")]
    prior=old[old.source.eq("unwarned")&old.metric.eq("utilisation")]
    cols=["group","reference","metric","source","strata","dates","region_days"]
    pairs=check.merge(prior,on=cols,validate="1:1")
    if len(pairs)!=4 or not np.allclose(pairs.delta_x,pairs.delta_y,atol=1e-7):
        raise ValueError("recomputed baseline mismatch")
    write(f,"telemetry_matches")
    write(pd.concat(values,ignore_index=True),"telemetry_cells")
    return f


def case(a,raw):
    short=a[(a.region=="NSW1")&a.end.between("2026-10-12 14:10","2026-10-12 14:35")].copy()
    x=short[short.duid.isin(["WTAHB1","ORABESS1"])].copy()
    # Participant-level speed is descriptive. The initial-to-target line is
    # a cash estimation convention, not the FPP scheduled trajectory.
    trace=raw.merge(x[PAIR+["version","observed","initial","target","RRP","status"]],on=PAIR+["version"],validate="m:1")
    trace["fraction"]=(300-(trace.end-trace.scan).dt.total_seconds())/300
    trace["ramp"]=trace.initial+(trace.target-trace.initial)*trace.fraction
    trace.loc[~trace.observed,["power","scheduled","deviation"]]=np.nan
    cols=["duid","scan","end","initial","target","ramp","power","scheduled","deviation","quality","observed","status","RRP"]
    write(trace[cols].sort_values(["duid","scan"]),"telemetry_october")
    return trace

def power_records(a):
    keys="day region end duid participant frozen mw load_mw RRP onset warn severe eligible initial target net_ramp gen load utilisation".split()
    metrics="version meter_participant scans good late bad suspect status observed mean_power last_power mean_schedule last_scheduled power_min power_max gross_export gross_import observed_gen error observed_cash cash outlier".split()
    observations=a[keys+metrics].copy().sort_values(["day","region","end","duid"])
    write(observations,"telemetry_intervals")

def run():
    with own("measured"):
        measure(18_000_000,"telemetry comparison")
        a,raw=collect()
        overall=totals(a)
        tests=compare(a)
        case(a,raw)
        power_records(a)
        print(overall[overall.level.eq("total")&overall["sample"].isin(["spikes","unwarned"])][
            "mask sample slots complete coverage rate_mae observed_fraction ramp_fraction".split()].round(5).to_string(index=False))
        print(tests[tests.source.eq("unwarned")&tests.screen.eq("screened")&
            tests.metric.isin(["ramp_overlap","observed_gen","conservative","favourable"])][
            "group metric dates strata delta lo hi".split()].round(5).to_string(index=False),flush=True)
        checks=["telemetry_"+k for k in ("sources","summary","units","matches","cells","october","intervals","gaps")]
        digest=dict(period=["2026-10-01","2026-12-20"],code=code_hash("telemetry","scan_sources","measured","replay"),
                event_observations=sha(EVIDENCE/"event_observations.csv"),intervals=len(a),complete=int(a.observed.sum()),
                outputs={k:sha(EVIDENCE/(k+".csv")) for k in checks})
        dump(STATE/"telemetry_results.json",digest)
        print(measure(stage="measured output computed")["bytes"])

if __name__=="__main__":run()

