"""Ex-post checks of the warning-only edit. Never use these flags to issue a sale.

The model moves power between scheduled deliveries. A pair is retained as a
whole or removed as a whole at the DUID-day level. All summaries keep the
original denominator and assign zero incremental value to removed edits.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA, DAILY, STATE, EVIDENCE, read, sha, code_hash
from .profiles import write
from .replay import bootstrap_dates
from .runner import own
from .storage import measure

ID=["day","duid"]
EPS=.001


def screen(rows):
    """Positive changes need export headroom. Reductions need room to move down."""
    if rows.duplicated(ID+["period"]).any() or rows.delta_mwh.abs().le(1e-8).any():
        raise ValueError("unexpected timing edit")
    q=rows.copy()
    q["increase"]=q.delta_mwh.gt(0)
    q["change_mw"]=12*q.delta_mwh
    q["scheduled_mw"]=12*q.edited_mwh
    q["larger_mw"]=12*np.maximum(q.planned_mwh,q.edited_mwh)
    q["cap_ok"]=q.g_cap.add(EPS).ge(q.larger_mw)&q.avail.add(EPS).ge(q.larger_mw)
    q["direction_ok"]=q.eligible.where(q.increase,q.withdrawal_ok)
    q["mapped"]=q.network_complete
    q["known_clear"]=q.no_mapped_limit.where(q.increase,True)
    q["increase_ok"]=~q.increase|(q.cap_ok&q.direction_ok)
    q["changed_ok"]=q.cap_ok&q.direction_ok
    q["export_flag"]=q.increase&q.grid_down
    q["over_cap"]=q.increase&~q.cap_ok
    q["unmapped"]=~q.mapped
    q["add_mwh"]=q.delta_mwh.clip(lower=0)
    return q


def attach(legs):
    pieces=[]
    for day,a in legs.groupby("day"):
        key=day.replace("-","")
        src=DAILY/key
        state=read(STATE/"features"/(key+".json"))
        if (sha(src/"replay.parquet")!=state["outputs"]["replay.parquet"]
            or sha(src/"dispatch.parquet")!=state["signature"]["daily"]["dispatch"]):
            raise ValueError(("stale daily replay",day))
        fields=["duid","period","initial","target","g_cap","g_q300","soc","grid_down","other_down",
                "unassigned_local","eligible","withdrawal_ok","network_complete","no_mapped_limit","fcas_share"]
        b=pd.read_parquet(src/"replay.parquet",columns=fields)
        c=pd.read_parquet(src/"dispatch.parquet",columns=["duid","period","avail"])
        q=a.merge(b,on=["duid","period"],validate="1:1").merge(c,on=["duid","period"],validate="1:1")
        if len(q)!=len(a):raise ValueError(("dispatch and sale edits",day))
        pieces.append(q)
    out=pd.concat(pieces,ignore_index=True)
    readings=pd.read_csv(EVIDENCE/"telemetry_intervals.csv",usecols=["end","duid","observed","gross_export","mean_power","status"])
    q=out.merge(readings,on=["end","duid"],how="left",validate="1:1")
    if q.RRP.gt(300).ne(q.status.notna()).any():raise ValueError("telemetry calendar")
    return screen(q)


def daily_edits(q,main):
    x=q.groupby(ID,as_index=False).agg(net=("delta_mwh","sum"),gain_sum=("gain","sum"),
        increases_checked=("increase","sum"),export_flags=("export_flag","sum"),unknown=("unmapped","sum"),
        over_cap=("over_cap","sum"),cap_ok=("cap_ok","all"),known_clear=("known_clear","all"),mapped=("mapped","all"),
        increase_ok=("increase_ok","all"),changed_ok=("changed_ok","all"))
    m=main.merge(x,on=ID,how="left",validate="1:1")
    if (m.changed.ne(m.gain_sum.notna()).any() or x.net.abs().max()>1e-5 or
        (m.gain-m.gain_sum.fillna(0)).abs().max()>1e-4 or not m.increases.eq(m.increases_checked.fillna(0)).all()):
        raise ValueError("edited unit-day balance")
    m["all"]=True
    for k in ["cap_ok","known_clear","mapped","increase_ok","changed_ok"]:
        m[k]=m[k].eq(True)|~m.changed
    return m


def effects(p):
    rng=np.random.default_rng(9041)
    rows=[]
    for name,a in [("all",p),("without Oct 12",p[p.day.ne("2026-10-12")]),
                   ("November onwards",p[p.day.ge("2026-11-01")]),*list(p.groupby("strategy")),*list(p.groupby("region"))]:
        for key in ["all","known_clear","mapped","cap_ok","increase_ok","changed_ok"]:
            change=a.gain.where(a[key],0)
            b=bootstrap_dates(a[["day"]].assign(delta=change),rng)
            active=a[key]&a.changed
            rows.append(dict(sample=name,screen=key,units=a.duid.nunique(),observations=len(a),attempts=int(a.changed.sum()),
                retained=int(active.sum()),active_dates=a.loc[active,"day"].nunique(),gain=change.mean(),
                weighted=np.average(change,weights=a.mw),above=int(change.gt(1e-5).sum()),below=int(change.lt(-1e-5).sum()),
                added=int(a.loc[active,"increases"].sum()),reduced=int(a.loc[active,"reductions"].sum()),**b))
    return pd.DataFrame(rows)


def weighting(p,base):
    r=base[base.plan.eq("T30")].pivot(index=ID,columns="window",values="delta").rename(columns={"day":"full"})
    m=p.set_index(ID).join(r,validate="1:1")
    if m["evening"].isna().any() or not np.allclose(m.reserve,m["full"]):
        raise ValueError("timing match")
    m=m.reset_index()
    rows=[]
    for tag,d in [("all",m),("without Oct 12",m[m.day.ne("2026-10-12")]),*list(m.groupby("strategy")), *list(m.groupby("region"))]:
        for k in ["base","evening","full","gain"]:
            per_unit=d[k]
            rows.append(dict(sample=tag,quantity=k,unit_days=len(d),units=d.duid.nunique(),dates=d.day.nunique(),
                rated_mw_days=d.mw.sum(),equal=per_unit.mean(),weighted=np.average(per_unit,weights=d.mw)))
    return pd.DataFrame(rows)


def run():
    with own("limits"):
        measure(4_000_000,"sale feasibility sensitivity")
        history=read(STATE/"response_test.json")
        if (history["code"]!=code_hash("respond","inventory","energy","replay","uncertainty")
            or sha(DATA/"policy_extension.parquet")!=history["previous"]):
            raise ValueError("schedule digest")
        for k in ["response_changes","response_panel"]:
            if sha(EVIDENCE/(k+".csv"))!=history["output"][k]:raise ValueError("stale sale evidence")
        main=pd.read_csv(EVIDENCE/"response_panel.csv")
        q=attach(pd.read_csv(EVIDENCE/"response_changes.csv"))
        panel=daily_edits(q,main)
        v=effects(panel)
        # The unfiltered arm is exactly the previously simulated schedule.
        # Reuse the identical draws for that arm in both published tables.
        saved=pd.read_csv(EVIDENCE/"response_tests.csv")
        baseline=saved.loc[saved.rule.eq("T30")].set_index("sample",verify_integrity=True)
        use=v.screen.eq("all")
        same=baseline.loc[v.loc[use,"sample"]]
        if not np.allclose(v.loc[use,"gain"],same.gain,atol=.00001):
            raise ValueError("unfiltered schedule comparison changed")
        v.loc[use,["lo","hi"]]=same[["lo","hi"]].to_numpy()
        z=weighting(panel,pd.read_parquet(DATA/"policy_extension.parquet",columns=ID+["window","plan","delta"]))
        write(q,"response_limits")
        write(v,"response_stress")
        write(z,"response_weights")
        print(v[v["sample"].eq("all")].round(4).to_string(index=False),flush=True)
        print(z[z["sample"].eq("all")].round(4).to_string(index=False),flush=True)
        print(measure(stage="sale feasibility checked")["bytes"])


if __name__=="__main__":run()
