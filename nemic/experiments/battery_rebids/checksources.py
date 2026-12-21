"""Additional effective-offer and FCAS panels for scarcity and ordinary days."""
from __future__ import annotations
import sys
import pandas as pd

from .common import DATA,ROOT,RAW,STATE,read,guard,dump,sha
from .acquire import listing,one,fetch,path,meta,record,mms
from .runner import own
from .vintages import by_member

CONTROL=["20260812","20260910","20261014","20261103","20261119","20261201","20261219"]

def target_days():
    f=pd.read_parquet(DATA/"market.parquet")
    spike=set(f.loc[f.severe & f.region.ne("TAS1"),"day"].str.replace("-",""))
    return sorted(spike | set(CONTROL))

def key(d):
    return ("bidmove_" if d in ["20261103","20261119","20261201","20261219"] else "verified_")+d

def get_checks():
    current=listing("bidmove")
    hist=listing("bidmove","ARCHIVE")
    tasks={}
    for day in target_days():
        k=key(day)
        if meta(k).exists():
            if sha(path(k))!=read(meta(k))["sha256"]:raise ValueError(k)
            continue
        if day=="20261010" and (ROOT/"rebid_mistress/data/raw/bidmove.zip").exists():
            old=ROOT/"rebid_mistress/data/raw/bidmove.zip"
            record(k,old,read(old.with_suffix(".zip.json"))["url"],mode="local")
        elif day=="20261116":
            # This daily Bidmove file is absent from the public listing. Use the
            # original monthly table with the same delivery keys instead.
            fetch(k,mms("202611","BIDPEROFFER_D"))
            fetch("final_ladder_202611",mms("202611","BIDDAYOFFER_D"))
        elif day>="20261022":fetch(k,one(current,"_"+day+"_"))
        else:
            m=(pd.Timestamp(day)-pd.Timedelta(days=1)).strftime("%Y%m")
            u=one(hist,m+"02[.]zip$")
            tasks.setdefault(u,[]).append((k,"_"+day+"_"))
    for u,job in tasks.items():by_member(u,job)
    print("Bidmove coverage",len(target_days()),guard(stage="additional bidmove"),flush=True)

def get_legacy():
    # First submitted trading day predates the estimation window for several DUIDs.
    day="20260629"
    k="original_"+day
    if not meta(k).exists():
        u=one(listing("offers","ARCHIVE"),"20260601[.]zip$")
        by_member(u,[(k,"_"+day+"_")])
    print(k,sha(path(k)),flush=True)

def get_dec():
    # Only the December >$300/MWh deliveries and their T-30 forecast files.
    # These extend the event diagnostic. Never mix event-selected rows into fitting.
    f=pd.read_parquet(DATA/"market.parquet")
    pick=f[(f.start>=pd.Timestamp("2026-12-01"))&f.spike&f.region.ne("TAS1")]
    targets=(pick.end-pd.Timedelta(minutes=35)).drop_duplicates().sort_values()
    print("December spike vintages",len(targets),flush=True)
    if len(targets)>350:raise ValueError("Unexpected volume of December spikes")
    hist=listing("p5","ARCHIVE")
    current=listing("p5")
    jobs={};miss=[]
    for run in targets:
        day=run.strftime("%Y%m%d")
        label=run.strftime("%Y%m%d%H%M")
        if run<=pd.Timestamp("2026-12-01"):continue
        k="p5_"+label
        if meta(k).exists():continue
        try:
            if run.strftime("%H%M")=="0000":day=(run-pd.Timedelta(minutes=1)).strftime("%Y%m%d")
            u=one(hist,"_"+day+"[.]zip$")
            jobs.setdefault(u,[]).append((k,"_"+label+"_"))
        except LookupError:
            try:fetch(k,one(current,"_"+label+"_"))
            except LookupError:miss.append(label)
    for url,job in jobs.items():
        try:by_member(url,job)
        except Exception as e:miss.append([url,str(e)])
    dump(STATE/"dec_forecast_gaps.json",miss)
    print("December",miss,guard(stage="dec P5"),flush=True)

if __name__=="__main__":
    with own("checksources"):
        for task in sys.argv[1:] or ["carry","checks","dec"]:
            {"carry":get_legacy,"checks":get_checks,"dec":get_dec}[task]()
