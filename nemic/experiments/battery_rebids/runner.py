"""Resumable daily extraction with content and protocol checks."""
from __future__ import annotations
import os
import sys
import time
import traceback
from contextlib import contextmanager
import pandas as pd
import psutil

from .common import STATE,DAILY,DATA,dates,dump,read,sha,guard,utc,code_hash,ROOT
from .native import store_frame
from .acquire import meta,path

@contextmanager
def own(name):
    p=STATE/(name+".lock")
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        who=read(p)
        try:
            proc=psutil.Process(who["pid"])
            if abs(proc.create_time()-who["created"])<.1: raise RuntimeError(f"Active {name} worker {proc.pid}")
        except psutil.NoSuchProcess:pass
        p.unlink()
    with p.open("x") as stream:
        import json
        json.dump(dict(pid=os.getpid(),created=psutil.Process().create_time(),start=utc()),stream)
    try:yield
    finally:p.unlink(missing_ok=True)

def daily_tables(which,requested=()):
    if which=="dispatch":
        from .dispatch import dispatch
        deps=["coefficients","equations"]; fn=dispatch
    elif which=="offers":
        from .offers import reconstruct
        deps=[];fn=reconstruct
    else:raise ValueError(which)
    code=code_hash("common","native",which)
    inputs={q:sha(DATA/f"{q}.parquet") for q in deps+["registry"]}
    reg=pd.read_parquet(DATA/"registry.parquet")
    errors={};verified=set()
    with own(which):
        for d in dates():
            day=d.strftime("%Y%m%d")
            if requested and day not in requested:continue
            start=time.monotonic()
            status=STATE/which/(day+".json")
            try:
                key=which+"_"+(day[:6] if d.month<=10 else day)
                src=read(meta(key))
                if key not in verified:
                    if src["sha256"]!=sha(path(key)):raise ValueError(key+" archive changed")
                    verified.add(key)
                sig=dict(code=code,inputs=inputs,source=src["sha256"])
                if which=="offers":
                    sig["dispatch"]=sha(DAILY/day/"dispatch.parquet")
                    if meta("bidmove_"+day).exists():sig["bidmove"]=sha(path("bidmove_"+day))
                    if day=="20261010":sig["bidmove"]=sha(ROOT/"rebid_mistress/data/raw/bidmove.zip")
                done=read(status,{})
                if (done.get("signature")==sig and done.get("ok") and
                    all((DAILY/day/f).exists() and sha(DAILY/day/f)==h for f,h in done["files"].items())):continue
                guard(55_000_000,which+"_"+day)
                r=reg.loc[reg.day.eq(str(d))].set_index("duid")
                if which=="dispatch":
                    panel,bind,audit=fn(day,r)
                    files={"dispatch":panel,"binding":bind}
                else:
                    files,audit=fn(day,r)
                hashes={}
                for n,f in files.items():
                    out=DAILY/day/(n+".parquet")
                    store_frame(f,out)
                    hashes[out.name]=sha(out)
                dump(status,dict(signature=sig,files=hashes,audit=audit,completed=utc(),ok=True))
                print(day,which,len(r),[len(f) for f in files.values()],
                      round(time.monotonic()-start,2),"s",flush=True)
            except Exception as e:
                traceback.print_exc()
                errors[day]=str(e)
                if len(errors)>=3 or "5 GB" in str(e):break
        dump(STATE/(which+"_errors.json"),errors)
        if errors:raise ValueError(errors)
        print(which,"complete",guard(stage=which),flush=True)

if __name__=="__main__":
    daily_tables(sys.argv[1],sys.argv[2:])
