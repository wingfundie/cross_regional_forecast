"""Produce and seal the pre-assessment group map without reading later unit outcomes."""
from __future__ import annotations
import sys
import numpy as np
import pandas as pd
from .common import DAILY,STATE,DATA,HERE,dates,START,SPLIT,read,dump,sha,guard,code_hash,utc
from .features import screen
from .profiles import FIRST,dates_before,aggregate,window_digest
from .strategy import classify,seed_history,REPS
from .native import store_frame
from .runner import own

def history():
    pieces=[]
    fp=code_hash("features","carry","effective","energy")
    sources={n:sha(DATA/(n+".parquet")) for n in ["registry","opportunities","binding_flags","unknown_bindings","carry"]}
    for d in dates(START,pd.Timestamp(FIRST).date()):
        key=d.strftime("%Y%m%d")
        state=read(STATE/"features"/f"{key}.json")
        if state["signature"]["code"]!=fp or state["signature"]["context"]!=sources:
            raise ValueError(("provisional or out-of-date statistics",key))
        path=DAILY/key/"statistics.parquet"
        if state["outputs"][path.name]!=sha(path):raise ValueError(("tampered daily panel",key))
        pieces.append(pd.read_parquet(path))
    rows=screen(pd.concat(pieces,ignore_index=True),pd.read_parquet(DATA/"warmup.parquet"))
    if rows.day.max()>=str(SPLIT):raise AssertionError("future features")
    return rows

def run(compute=()):
    guard(255_000_000,"discovery freeze")
    with own("freeze"):
        data=history()
        early=aggregate(data,FIRST)
        early["strategy"]=classify(early)
        dest=DATA/"discovery_fixed.parquet"
        store_frame(early.reset_index(),dest)
        dump(STATE/"frozen.json",dict(created_utc=utc(),cut=FIRST,begin=dates_before(FIRST)[0],last_day=data.day.max(),
           code=code_hash("profiles","features","strategy","freeze"),protocol=sha(HERE/"protocol.json"),input=window_digest(data,FIRST),
           output=sha(dest),counts=early.strategy.value_counts().to_dict()))
        print(early.groupby("strategy").agg(n=("name","size"),cycles=("cycles","median"),pre=("t30_cheap","median"),
            late=("t30_release","median"),applied=("peak_cheap","median"),intensity=("fcas_intensity","median")).round(4).to_string(),flush=True)
        if "resample" in compute:seed_history(data,FIRST,REPS)
        if "cadence" in compute:
            from .cadence import evidence
            m=pd.read_parquet(DATA/"opportunities.parquet")
            evidence(data,FIRST,m[m.day.le(FIRST)])
        print("Frozen",len(early),guard(stage="discovery frozen"),flush=True)

def check(f,labels):
    meta=read(STATE/"frozen.json")
    p=DATA/"discovery_fixed.parquet"
    if (meta["output"]!=sha(p) or meta["input"]!=window_digest(f,FIRST) or meta["protocol"]!=sha(HERE/"protocol.json")
        or meta["code"]!=code_hash("profiles","features","strategy","freeze")):
        raise ValueError("earlier feature, data or code signature changed")
    z=pd.read_parquet(p).set_index("duid").sort_index()
    actual=labels[labels.as_at.eq(FIRST)].set_index("duid").sort_index()
    pd.testing.assert_frame_equal(z,actual[z.columns],check_dtype=False,rtol=1e-9,atol=1e-9)
    return len(z)

if __name__=="__main__":run(sys.argv[1:])
