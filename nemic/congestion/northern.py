"""Dated QNI operating and test families in invocation and active-equation records."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd

from .common import ROOT, DATA, EVIDENCE, grid, sha, write_json
from nemic.ingest import members
from nemic.valuation.acquire import extract_all


STANDING = ROOT / "data/constraint_qni_2y/standing"
LEGACY_RAW = ROOT / "data/constraint_qni_2y/raw"
SUPPLEMENT = ROOT / "data/line_outage_risk_v1/raw/supplements"
EXT = ROOT / "data/forecast_experiments/conditional_regimes_v1/extension"
PEC = ROOT / "data/pec_limits_v1"
CACHE = DATA / "northern"
SET = re.compile(r"^I-(?:NQS?|QNS?)_[0-9]+(?:_TEST)?$")
FAMILY = re.compile(r"^(?:NQS?|QNS?)_[0-9]+(?:_DYN)?(?:_TEST)?$|^QNI_(?:NORTH|SOUTH)_[0-9]+(?:_DYN)?(?:_TEST)?$")
WATCH = re.compile(rb",(DATASNAP_DFS_LS|(?:NQS?|QNS?)_[0-9][A-Z0-9_]*|QNI_(?:NORTH|SOUTH)_[0-9][A-Z0-9_]*),")
FIELDS = ["time", "run", "intervention", "equation", "effective", "version"]


def _collect(block, out):
    for match in WATCH.finditer(block):
        start = block.rfind(b"\n", 0, match.start()) + 1
        end = block.find(b"\n", match.end())
        if not block.startswith(b"D,DISPATCH,CONSTRAINT,", start):
            continue
        row = block[start:end if end >= 0 else len(block)].split(b",")
        if len(row) < 16 or row[6] != match[1]:
            continue
        out.append((row[4].strip(b'"').decode(), int(row[5]), int(row[8]), row[6].decode(),
                    row[14].strip(b'"').decode(), row[15].strip().decode()))


def _native_job(job):
    label, paths, hashes, monthly = job
    fingerprint = hashlib.sha256(("north_records_v1" + "".join(hashes)).encode()).hexdigest()
    destination = CACHE / (label + "_" + fingerprint[:16] + ".parquet")
    if destination.exists():
        return str(destination)
    rows = []
    for p in paths:
        if monthly:
            with zipfile.ZipFile(p) as z:
                name = next(n for n in z.namelist() if n.upper().endswith(".CSV"))
                with z.open(name) as src:
                    head = src.readline() + src.readline()
                    if b"SETTLEMENTDATE,RUNNO,CONSTRAINTID,DISPATCHINTERVAL,INTERVENTION" not in head:
                        raise ValueError(f"Unknown DISPATCH.CONSTRAINT archive format in {p}")
                    while chunk := src.read(8*1024*1024):
                        _collect(chunk + src.readline(), rows)
        else:
            for report in members(Path(p)):
                if b"SETTLEMENTDATE,RUNNO,CONSTRAINTID,DISPATCHINTERVAL,INTERVENTION" not in report:
                    raise ValueError(f"Missing DISPATCH.CONSTRAINT records in {p}")
                _collect(report, rows)
    frame = pd.DataFrame(rows, columns=FIELDS).drop_duplicates()
    if not frame.empty:
        frame["time"] = pd.to_datetime(frame.time)
        frame["effective"] = pd.to_datetime(frame.effective, errors="coerce")
        frame["version"] = pd.to_numeric(frame.version, errors="coerce")
    temp = destination.with_suffix(f".{os.getpid()}.tmp")
    try:
        frame.to_parquet(temp, index=False, compression="zstd")
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return str(destination)


def _inventory():
    jobs, sources = [], []
    for p in sorted(SUPPLEMENT.glob("*#DISPATCHCONSTRAINT#*.zip")):
        match = re.search(r"#(\d{4})(\d{2})010000", p.name)
        if match:
            digest = sha(p)
            jobs.append(("-".join(match.groups()), [str(p)], [digest], True))
            sources.append({"path": str(p.relative_to(ROOT)), "sha256":digest, "role":"complete monthly dispatch equations"})
    manifest = PEC / "dispatch_sources.csv"
    published = pd.read_csv(manifest)
    by_day = {}
    for row in published[published.status.eq("available")].itertuples():
        m = re.fullmatch(r"PUBLIC_DISPATCHIS_(\d{8}|\d{12})(?:_\d+)?\.zip", row.archive)
        if m:
            stamp = m[1]
            day = stamp if len(stamp) == 8 else (_parse_time(stamp) - pd.Timedelta(seconds=1)).strftime("%Y%m%d")
            by_day.setdefault(day, []).append((row.file, row.sha256, len(stamp)==8))
    for day, records in sorted(by_day.items()):
        selected = [r for r in records if r[2]] or records
        paths, digests = [], []
        for name, expected, _ in selected:
            p = ROOT / name
            if sha(p) != expected:
                raise ValueError(f"Dispatch archive hash mismatch for {name}")
            paths.append(str(p))
            digests.append(expected)
        jobs.append((day, paths, digests, False))
    sources.append({"path":str(manifest.relative_to(ROOT)), "sha256":sha(manifest), "role":"manifest of selected native dispatch archives"})
    return jobs, sources


def _parse_time(stamp):
    return pd.to_datetime(stamp, format="%Y%m%d%H%M")


def scan():
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs, sources = _inventory()
    # Publish compact recent evidence first. Historical scans stream each archive in bounded chunks.
    with ProcessPoolExecutor(max_workers=3) as workers:
        paths = list(workers.map(_native_job, sorted(jobs, key=lambda j:j[3])))
    return [Path(p) for p in paths], sources


def _retained_table(path):
    return pd.read_parquet(path) if path.suffix == ".parquet" else next(iter(extract_all(path).values()))


def _select_standing(table, field, pattern, sources):
    filenames = [STANDING / (table+".parquet"), *SUPPLEMENT.glob(f"PUBLIC_DVD_{table}_*.zip"),
                 *(EXT/table).glob("*.parquet"), *(PEC/"raw/standing").glob(f"*#{table}#*.zip")]
    frames=[]
    for p in sorted(set(filenames)):
        frame = _retained_table(p)
        # Retain other equations from an eligible set version to recognise removals.
        frames.append(frame[frame[field].astype(str).str.match(pattern)])
        sources.append({"path":str(p.relative_to(ROOT)),"sha256":sha(p),"role":table})
    return pd.concat(frames,ignore_index=True).drop_duplicates()


def _register(sources):
    paths=[*LEGACY_RAW.glob("*#GENCONSETINVOKE#*.zip"), *(EXT/"GENCONSETINVOKE").glob("*.parquet"),
           *(PEC/"raw/standing").glob("*#GENCONSETINVOKE#*.zip")]
    revisions, months = [], set()
    for p in sorted(paths):
        label = re.search(r"#(\d{4})(\d{2})010000", p.name)
        if not label:
            continue
        months.add("-".join(label.groups()))
        x = _retained_table(p)
        x = x[x.GENCONSETID.astype(str).str.fullmatch(SET)].copy()
        if not x.empty:
            revisions.append(x)
        sources.append({"path":str(p.relative_to(ROOT)),"sha256":sha(p),"role":"versioned invocation records"})
    audit = ROOT / "data/nos_regime_v1/invocation_spells.parquet"
    sources.append({"path":str(audit.relative_to(ROOT)),"sha256":sha(audit),"role":"comparison with derived two-year clipped spells"})
    entries = pd.concat(revisions,ignore_index=True).drop_duplicates()
    entries["changed"] = pd.to_datetime(entries.LASTCHANGED,errors="coerce")
    entries = entries.sort_values("changed").drop_duplicates("INVOCATION_ID",keep="last")
    entries = entries[~entries.INTERVENTION.astype(str).isin(["Y","1"])].copy()
    entries["start"] = pd.to_datetime(entries.STARTINTERVALDATETIME,errors="coerce")
    # An open-ended entry is supported only within months with an archive. Later dates require native observations.
    ends=entries.ENDINTERVALDATETIME.astype(str).str.replace(r"^9999.*","2200-01-01",regex=True)
    entries["end"] = pd.to_datetime(ends,format="mixed",errors="coerce")
    return entries, months


def _canonical(equation):
    name = equation.replace("QNI_NORTH_", "NQ_").replace("QNI_SOUTH_", "QN_")
    return name.replace("_DYN", "")


def _direction(label):
    base=label.removeprefix("I-").removeprefix("eq_")
    return "north" if base.startswith("NQ") else "south"


def _standing(sources):
    members_table = _select_standing("GENCONSET","GENCONSETID",SET,sources)
    # Replaying the latest set version effective at an interval prevents future members leaking backwards.
    members_table["eff"] = pd.to_datetime(members_table.EFFECTIVEDATE)
    members_table["ver"] = pd.to_numeric(members_table.VERSIONNO)
    members_table = members_table[members_table.ver == members_table.groupby(["GENCONSETID","eff"]).ver.transform("max")]
    timeline, by_equation = {}, {}
    for set_id, g in members_table.groupby("GENCONSETID"):
        by_date = g.groupby("eff").GENCONID.agg(frozenset).sort_index()
        timeline[set_id] = (by_date.index, by_date.to_list())
        for eq in g.GENCONID.unique():
            by_equation.setdefault(eq, set()).add(set_id)
    coefficients = _select_standing("SPDINTERCONNECTORCONSTRAINT","GENCONID",FAMILY,sources)
    coefficients = coefficients[coefficients.INTERCONNECTORID.isin(["NSW1-QLD1","N-Q-MNSP1"])].copy()
    coefficients["eff"]=pd.to_datetime(coefficients.EFFECTIVEDATE)
    coefficients["v"]=pd.to_numeric(coefficients.VERSIONNO)
    coefficients["factor"]=pd.to_numeric(coefficients.FACTOR,errors="coerce")
    coefficients=coefficients[coefficients.factor.ne(0) & coefficients.factor.notna()]
    terms = {(eq,eff,int(v)): dict(zip(g.INTERCONNECTORID,g.factor)) for (eq,eff,v),g in coefficients.groupby(["GENCONID","eff","v"])}
    descriptions = _select_standing("GENCONDATA","GENCONID",FAMILY,sources)
    descriptions["eff"]=pd.to_datetime(descriptions.EFFECTIVEDATE)
    descriptions["v"]=pd.to_numeric(descriptions.VERSIONNO)
    descriptions=descriptions.sort_values(["eff","v"]).drop_duplicates(["GENCONID","eff","v"],keep="last")
    desc={(r.GENCONID,r.eff,int(r.v)):str(r.DESCRIPTION) for r in descriptions.itertuples()}
    return timeline, by_equation, terms, desc


def _native_states(records, standing):
    timeline, by_equation, terms, desc = standing
    records=records.drop_duplicates().copy()
    # A heartbeat from the same dispatch solution distinguishes missing coverage from a monitored equation's absence.
    heart=records[records.equation.eq("DATASNAP_DFS_LS")][["time","intervention","run"]]
    modes=heart.sort_values(["time","intervention","run"]).drop_duplicates("time",keep="last")
    x=records[records.equation.ne("DATASNAP_DFS_LS")].merge(modes,on=["time","intervention","run"])
    x=x[x.equation.str.fullmatch(FAMILY)].copy()
    groups, proofs = [], []
    for (eq,eff,version),g in x.groupby(["equation","effective","version"],dropna=False):
        key=(eq,eff,int(version)) if pd.notna(version) else (eq,eff,None)
        coeff=terms.get(key,{})
        # Coefficients are tied to the exact published equation version, even when the same name survives a rewrite.
        static="I-"+_canonical(eq)
        possible=by_equation.get(eq,())
        changes=pd.DatetimeIndex(sorted({t for name in possible for t in timeline[name][0]}))
        periods=changes.searchsorted(g.time-pd.Timedelta(nanoseconds=1),side="right")-1
        labels={}
        for period in np.unique(periods):
            candidates=[]
            for name in possible if period>=0 else ():
                effective, sets=timeline[name]
                pos=effective.searchsorted(changes[period],side="right")-1
                if pos>=0 and eq in sets[pos]:
                    candidates.append(name)
            family = static if static in candidates else candidates[0] if len(candidates)==1 else ""
            backed=bool(family and coeff)
            label=family if backed else "eq_"+_canonical(eq)
            labels[period]=label
            proofs.append((label,eq,str(eff.date()) if pd.notna(eff) else "",version,
                           family,coeff.get("NSW1-QLD1"),coeff.get("N-Q-MNSP1"),desc.get(key,""),
                           "exact_equation_and_set" if backed else "observed_equation_only"))
        groups.append(pd.DataFrame({"time":g.time, "family":pd.Series(periods,index=g.index).map(labels)}))
    active = pd.concat(groups,ignore_index=True).drop_duplicates() if groups else pd.DataFrame(columns=["time","family"])
    return pd.DatetimeIndex(modes.time), active, pd.DataFrame(proofs,columns=[
        "family","equation","equation_effective","equation_version","standing_set","qni_factor","directlink_factor",
        "effective_description","evidence"]).drop_duplicates()


def _assemble(index, entries, months, heart, observed):
    days=(index-pd.Timedelta(nanoseconds=1)).normalize()
    reg=days.to_period("M").astype(str).isin(months)
    native=index.isin(heart)
    # One bit per simultaneous family; the date attributes retain the complete intra-day signature sequence.
    ids=sorted(set(entries.GENCONSETID) | set(observed.family))
    bit={v:1<<i for i,v in enumerate(ids)}
    if len(ids)>63:
        raise ValueError("Northern state encoding exceeded 63 monitored families.")
    flags=np.zeros(len(index),dtype=np.int64)
    for label,g in entries.groupby("GENCONSETID"):
        for r in g.itertuples():
            if pd.isna(r.start) or pd.isna(r.end) or r.end<r.start:
                continue
            lo,hi=index.searchsorted(r.start),index.searchsorted(r.end,side="right")
            flags[lo:hi]|=bit[label]*reg[lo:hi].astype(np.int64)
    for label,g in observed.groupby("family"):
        at=index.get_indexer(g.time)
        flags[at[at>=0]]|=bit[label]
    # A static equation and its dynamic companion can have different archival version coverage.
    # Preserve both rows in the proof table, and count their common named family once when verified.
    for label in ids:
        if not label.startswith("eq_"):
            continue
        counterpart="I-"+label[3:]
        if counterpart in bit:
            named=(flags & bit[counterpart]) != 0
            flags[named]&=~bit[label]
    covered=reg|native
    state={n:("+".join(label for label in ids if int(n)&bit[label]) or "none_documented") for n in np.unique(flags)}
    records=[]
    for offset in range(0,len(index),288):
        sl=slice(offset,offset+288)
        counts=covered[sl].sum()
        variants=sorted({state[v] for v in flags[sl][covered[sl]]})
        names=sorted({n for v in variants for n in v.split("+") if n!="none_documented"})
        signal="unknown" if counts!=288 else variants[0] if len(variants)==1 else "mixed"
        source="+".join(s for s,on in [("invocation_register",reg[sl].any()),("active_dispatch_equations",native[sl].any())] if on) or "no_verified_coverage"
        coverage="unknown" if counts!=288 else "active_equation_census" if native[sl].all() else "invocation_register"
        records.append({"date":str(days[offset].date()),"state":signal,"coverage_class":coverage,
                        "covered_intervals":int(counts),"native_intervals":int(native[sl].sum()),
                        "north_sets":"|".join(n for n in names if _direction(n)=="north"),
                        "south_sets":"|".join(n for n in names if _direction(n)=="south"),
                        "distinct_interval_states":len(variants),"interval_states":";".join(variants),"source":source})
    return pd.DataFrame(records)


def _donors(daily):
    # All five regional conditions and physical flow paths must exist before a day can be a donor.
    from .day import day_arrays, phase
    hh=pd.read_parquet(DATA/"half_hour.parquet")
    dates,_,_=day_arrays(hh)
    base=daily.set_index("date").reindex(dates.strftime("%Y-%m-%d"))
    state=base.state.fillna("unknown").to_numpy()
    south=np.array([grid(str(d.date())) for d in dates])
    cycle=np.array([phase(d) for d in dates])
    rows=[]
    for i in np.where(dates>=pd.Timestamp("2026-07-01"))[0]:
        delta=np.abs(cycle-cycle[i])
        candidates=(dates<dates[i]) & (np.minimum(delta,366-delta)<=45)
        compatible=candidates & (state==state[i]) & (state[i] not in {"mixed","unknown"})
        for link in ("QNI","Directlink"):
            rows.append({"date":str(dates[i].date()),"link":link,"northern_state":state[i],"grid":south[i],
                         "compatible_prior_same_grid_days":int((compatible&(south==south[i])).sum()),
                         "compatible_prior_other_grid_days":int((compatible&(south!=south[i])).sum()),
                         "all_prior_other_grid_days":int((candidates&(south!=south[i])).sum())})
    return pd.DataFrame(rows)


def build():
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    files,sources=scan()
    raw=pd.concat([pd.read_parquet(f) for f in files],ignore_index=True)
    entries, months = _register(sources)
    standing=_standing(sources)
    heart, observed, proofs=_native_states(raw,standing)
    bounds=pd.read_parquet(DATA/"half_hour.parquet",columns=[]).index
    first=(bounds.min()-pd.Timedelta(nanoseconds=1)).normalize()
    last=(bounds.max()-pd.Timedelta(nanoseconds=1)).normalize()
    index=pd.date_range(first+pd.Timedelta(minutes=5),last+pd.Timedelta(days=1),freq="5min")
    daily=_assemble(index,entries,months,heart,observed)
    daily.to_csv(EVIDENCE/"day_northern_states.csv",index=False)
    proofs.to_csv(EVIDENCE/"day_northern_equations.csv",index=False)
    entries[["GENCONSETID","INVOCATION_ID","start","end","changed","SYSTEMNORMAL"]].to_csv(EVIDENCE/"day_northern_invocations.csv",index=False)
    _donors(daily).to_csv(EVIDENCE/"day_northern_donors.csv",index=False)
    mapping={"mixed":"Multiple northern operating configurations within the day","unknown":"Northern operating coverage unavailable",
             "none_documented":"No monitored directional operating or test family documented"}
    catalog_rows=[]
    for state,g in daily.groupby("state"):
        label=mapping.get(state) or " / ".join(("North " if _direction(tag)=="north" else "South ")+tag for tag in state.split("+"))
        catalog_rows.append({"id":state,"label":label,"days":len(g),"first":g.date.min(),"last":g.date.max(),
                             "coverage_class":", ".join(sorted(g.coverage_class.unique()))})
    result={"first_day":daily.date.min(),"last_day":daily.date.max(),"states":catalog_rows,
            "source_notes":["This is a historical operating-family classification, never a numeric transfer capability. Directional SRA unit-count changes are independent.",
                            "Families include explicit QNI numeric directional and summated QNI/Terranora transfer operating or test equations. Other outages, generic constraints and Directlink-only controls remain separate.",
                            "Dispatch coverage is verified using a physical-solution heartbeat. Active includes equations with zero marginal value. Reported limit setters and realised flows do not determine the state.",
                            "Named invocation versions are reconciled by ID and last change, then applied on inclusive interval-ending start/end times. Open ends are used only in covered register months.",
                            "The eq_ prefix means a native numeric equation was observed without both a verified dated set membership and matching equation coefficient. No named-set invocation is inferred for it.",
                            "Mixed dates and unknown dates are ineligible for homogeneous donor transfer. Values are retrospective; original receipt times are unverified."],
            "source_hashes":sources}
    write_json(EVIDENCE/"day_northern_catalog.json", result)
    return result


def states():
    daily=pd.read_csv(EVIDENCE/"day_northern_states.csv",usecols=["date","state"])
    return dict(zip(daily.date,daily.state))


def catalog():
    return json.loads((EVIDENCE/"day_northern_catalog.json").read_text(encoding="utf-8"))


if __name__=="__main__":
    print(json.dumps(build()["states"],indent=2))
