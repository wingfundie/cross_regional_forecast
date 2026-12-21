"""Join signed dispatch, binding LHS coefficients and AEMO's applied-offer key."""
from __future__ import annotations
from functools import lru_cache
import hashlib
import zipfile
import numpy as np
import pandas as pd
import polars as pl

from .common import SERVICES,DATA,sha
from .acquire import path
from .native import section,csv_bytes,getday

DT="%Y/%m/%d %H:%M:%S"
@lru_cache(maxsize=1)
def coefficients():
    tab=pd.read_parquet(DATA/"coefficients.parquet")
    tab=tab.rename(columns={"GENCONID":"CONSTRAINTID","EFFECTIVEDATE":"GENCONID_EFFECTIVEDATE","VERSIONNO":"GENCONID_VERSIONNO"})
    eq=pd.read_parquet(DATA/"equations.parquet").rename(columns={"GENCONID":"CONSTRAINTID","EFFECTIVEDATE":"GENCONID_EFFECTIVEDATE","VERSIONNO":"GENCONID_VERSIONNO"})
    return tab,eq

def dispatch(day,reg):
    try:
        p,source=getday("dispatch",day)
    except ValueError:
        # The October archive contains two releases for 28 October. A report
        # header-only change is safe. A data revision needs explicit review.
        key="dispatch_"+day[:6]
        versions=[]
        with zipfile.ZipFile(path(key)) as archive:
            names=sorted(n for n in archive.namelist() if "_"+day+"_" in n)
            if len(names)<2:raise
            for name in names:
                p=archive.read(name)
                raw=csv_bytes(p)
                line=raw.find(b"\n")
                versions.append(dict(member=name,header=raw[:line].decode().strip(),sha256=sha(p),
                                     rows_sha256=hashlib.sha256(memoryview(raw)[line+1:]).hexdigest()))
                del raw
        if len({v["rows_sha256"] for v in versions})!=1:
            raise ValueError(("Data changed between releases",versions))
        source={"source":key,"member":name,"sha256":sha(p),"versions":versions}
    audit={"dispatch":source}
    raw=csv_bytes(p)
    units=list(reg.index)
    nums=["INITIALMW","TOTALCLEARED","AVAILABILITY","MIN_AVAILABILITY","INITIAL_ENERGY_STORAGE","ENERGY_STORAGE","RAMPUPRATE","RAMPDOWNRATE"]+SERVICES
    fields=["SETTLEMENTDATE","DUID","INTERVENTION","CONNECTIONPOINTID"]
    s=section(raw,"UNIT_SOLUTION",fields+nums,nums,duids=units).to_pandas()
    # Intervention runs: retain flags and physical dispatch if present. The subsequent
    # research masks every such interval from unqualified price-response comparisons.
    ns=s.duplicated(["SETTLEMENTDATE","DUID","INTERVENTION"])
    if ns.any():raise ValueError("Duplicate unit solution")
    s=s.sort_values("INTERVENTION").drop_duplicates(["SETTLEMENTDATE","DUID"],keep="last")
    audit["intervention_rows"]=int(s.INTERVENTION.eq("1").sum())
    audit["cp_disagreements"]=int((s.CONNECTIONPOINTID!=s.DUID.map(reg.cp)).sum())
    applied=section(raw,"OFFERTRK",["SETTLEMENTDATE","DUID","BIDTYPE","BIDSETTLEMENTDATE","BIDOFFERDATE","LASTCHANGED"],duids=units).filter(pl.col("BIDTYPE")=="ENERGY").to_pandas()
    key=["SETTLEMENTDATE","DUID"]
    audit["track_rows"]=len(applied)
    audit["prior_day_default"]=int((~applied.BIDSETTLEMENTDATE.fillna("").str.startswith(f"{day[:4]}/{day[4:6]}/{day[-2:]}")).sum())
    if applied.duplicated(key).any():raise ValueError("Duplicate energy tracking key")
    s=s.merge(applied.drop(columns="BIDTYPE"),on=key,how="left",validate="1:1")
    local=section(raw,"LOCAL_PRICE",key+["LOCAL_PRICE_ADJUSTMENT","LOCALLY_CONSTRAINED"],["LOCAL_PRICE_ADJUSTMENT","LOCALLY_CONSTRAINED"],duids=units,empty_ok=True).to_pandas()
    s=s.merge(local,on=key,how="left",validate="1:1")
    eqkey=["CONSTRAINTID","GENCONID_EFFECTIVEDATE","GENCONID_VERSIONNO"]
    constraints=section(raw,"CONSTRAINT",["SETTLEMENTDATE","INTERVENTION","DUID"]+eqkey+["MARGINALVALUE","VIOLATIONDEGREE"],["MARGINALVALUE","VIOLATIONDEGREE"])
    del raw
    bind=constraints.filter((pl.col("INTERVENTION")=="0")&(pl.col("MARGINALVALUE").abs()>1e-6)).to_pandas()
    audit["unit_rows"]=len(s)
    audit["binding_total"]=len(bind)
    internal=bind[bind.DUID.isin(units)&bind.GENCONID_EFFECTIVEDATE.isna()]
    internal=internal[key].drop_duplicates().assign(unit_row=True)
    s=s.merge(internal,on=key,how="left",validate="1:1")
    s["unit_row"]=s.unit_row.eq(True)
    external=bind[bind.GENCONID_EFFECTIVEDATE.notna()].drop(columns="DUID")
    tab,all_eq=coefficients()
    audit["versioned_bindings"]=len(external)
    unmatched=external.merge(all_eq[eqkey].assign(known=True),on=eqkey,how="left")
    missing=unmatched.loc[unmatched.known.isna()]
    audit["unmatched_versions"]=len(missing)
    audit["unmatched_ids"]=sorted(missing.CONSTRAINTID.unique().tolist())
    matched=external.merge(tab,on=eqkey,how="inner")
    matched=matched[matched.CONNECTIONPOINTID.isin(reg.cp)].copy()
    matched["physical_down"]=matched.physical & matched.down
    matched["physical_up"]=matched.physical & matched.up
    matched["other_bind"]=~matched.physical
    point=["SETTLEMENTDATE","CONNECTIONPOINTID"]
    flags=["physical_down","physical_up","other_bind"]
    b=matched.groupby(point,as_index=False)[flags].max()
    s=s.merge(b,on=point,how="left",validate="m:1")
    s[flags]=s[flags].eq(True)
    s["network_unknown"]=s.SETTLEMENTDATE.isin(missing.SETTLEMENTDATE)
    s["end"]=pd.to_datetime(s.SETTLEMENTDATE,format=DT)
    s["applied"]=pd.to_datetime(s.BIDOFFERDATE,format=DT)
    s["run_saved"]=pd.to_datetime(s.LASTCHANGED,format=DT)
    s["period"]=((s.end-pd.Timestamp(day)-pd.Timedelta(hours=4)).dt.total_seconds()/300).astype(int)
    if not s.period.between(1,288).all() or s.duplicated(["DUID","period"]).any():raise ValueError("Interval range")
    s=s.sort_values(["DUID","period"])
    if not np.all(s.end==pd.Timestamp(day)+pd.Timedelta(hours=4)+pd.to_timedelta(s.period*5,unit="m")):raise ValueError("Grid")
    s["bid_day"]=pd.to_datetime(s.BIDSETTLEMENTDATE,format=DT).dt.strftime("%Y%m%d")
    s=s.drop(columns=["BIDOFFERDATE","LASTCHANGED","SETTLEMENTDATE","BIDSETTLEMENTDATE","CONNECTIONPOINTID"]).rename(columns={"DUID":"duid","INITIAL_ENERGY_STORAGE":"stored","ENERGY_STORAGE":"projected","INITIALMW":"initial","TOTALCLEARED":"target","AVAILABILITY":"avail","MIN_AVAILABILITY":"min_avail","INTERVENTION":"intervention","LOCAL_PRICE_ADJUSTMENT":"local_adj","LOCALLY_CONSTRAINED":"local_code"})
    s["intervention"]=s.intervention.eq("1")
    s["local_code"]=s.local_code.fillna(0).astype("int8")
    audit["missing_offertrack"]=int(s.applied.isna().sum())
    audit["missing_dispatch"]=sorted(set(units)-set(s.duid))
    audit["partial_units"]={k:int(n) for k,n in s.duid.value_counts().items() if n!=288}
    audit["storage_rows"]=int(s.stored.notna().sum())
    audit["directions"]={k:int(s[k].sum()) for k in flags+["network_unknown","unit_row"]}
    matches=matched[point+eqkey+["FACTOR","CONSTRAINTTYPE","LIMITTYPE","MARGINALVALUE","VIOLATIONDEGREE","physical","down","up"]]
    return s,external,audit
