"""Independent final-offer audit and compact service trapezia, including monthly fallback."""
from __future__ import annotations
import zipfile
import re,sys
import numpy as np
import polars as pl
import pandas as pd

from .common import DATA,DAILY,STATE,read,guard,sha,dump,code_hash,utc
from .acquire import path,meta
from .native import csv_bytes,section,store_frame
from .checksources import target_days,key
from .offers import B,P,limit_bands
from .runner import own

SHAPE=["MAXAVAIL","ENABLEMENTMIN","LOWBREAKPOINT","HIGHBREAKPOINT","ENABLEMENTMAX"]
ROLL=["DUID","PERIODID","BIDTYPE","DIRECTION","OFFERDATE"]+SHAPE+B

def single_day_from_month(src,day):
    # The flat monthly CSV exceeds 4 GB. Never write it to disk or expand it in
    # memory. Numeric period records have no free text or multiline fields.
    with zipfile.ZipFile(src) as z:
        with z.open(z.namelist()[0]) as f:
            top=f.readline()+f.readline()
            stamp=pd.Timestamp(day).strftime("%Y/%m/%d").encode()
            pat=re.compile(rb'(?m)^D,BID,BIDPEROFFER_D,\d+,"?'+stamp+rb'[^\n]*\n')
            out=bytearray(top)
            while True:
                data=f.read(12<<20)
                if not data:break
                data+=f.readline()
                if stamp in data:out.extend(b"".join(pat.findall(data)))
    out.extend(b'C,"END OF REPORT",0\n')
    return bytes(out)

def extract(day,units):
    src=path(key(day))
    raw=single_day_from_month(src,day) if day=="20261116" else csv_bytes(src)
    f=section(raw,"BIDPEROFFER_D",ROLL,SHAPE+B+["PERIODID"],duids=units)
    if day=="20261116":raw=csv_bytes(path("final_ladder_202611"))
    h=section(raw,"BIDDAYOFFER_D",["SETTLEMENTDATE","DUID","BIDTYPE","DIRECTION"]+P,P,duids=units)
    del raw
    h=h.filter((pl.col("SETTLEMENTDATE")==pd.Timestamp(day).strftime("%Y/%m/%d 00:00:00"))&(pl.col("BIDTYPE")=="ENERGY"))
    f=f.with_columns(pl.sum_horizontal(B).alias("offered"),pl.col("PERIODID").cast(pl.Int16))
    if f.select("DUID","BIDTYPE","DIRECTION","PERIODID").is_duplicated().any():
        raise ValueError(f"nonunique effective file on {day}")
    cols=["DUID","BIDTYPE","DIRECTION","PERIODID"]+SHAPE+["offered"]
    service=f.select(cols).sort(["DUID","BIDTYPE","DIRECTION","PERIODID"])
    energy=f.filter(pl.col("BIDTYPE")=="ENERGY").join(h,on=["DUID","BIDTYPE","DIRECTION"],how="left",validate="m:1").to_pandas()
    if energy[P+B].isna().any().any() or not len(energy):raise ValueError(f"Missing band in effective file {day}")
    label=pd.Timestamp(day)+pd.Timedelta(hours=4)
    energy["sec"]=(pd.to_datetime(energy.OFFERDATE,format="%Y/%m/%d %H:%M:%S")-label).dt.total_seconds()
    cols=["DUID","DIRECTION","PERIODID","sec","MAXAVAIL","offered"]
    for direction,idx in energy.groupby("DIRECTION").groups.items():
        a=energy.loc[idx]
        load=direction=="LOAD"
        w=limit_bands(a[B].to_numpy(),a.MAXAVAIL.to_numpy(),load)
        prices=a[P].to_numpy()
        for q in [0,50,100,300]:
            k=f"q{q}"
            energy.loc[idx,k]=np.where(prices>=q if load else prices<=q,w,0).sum(axis=1)
        energy.loc[idx,"pxsum"]=(w*prices).sum(axis=1)
    return energy[cols+["q0","q50","q100","q300","pxsum"]],service

def check(day,normalized):
    f=pd.read_parquet(DAILY/day/"verified.parquet")
    rows=[]
    for dr,prefix in [("GEN","g"),("LOAD","l")]:
        x=f.loc[f.DIRECTION.eq(dr)].rename(columns={"DUID":"duid","PERIODID":"period"})
        z=x.merge(normalized,on=["duid","period"],how="outer",validate="1:1",indicator=True)
        valid=z[prefix+"_valid"].eq(True)&z._merge.eq("both")
        n=(~valid).sum()
        same=np.ones(len(z),bool)
        for c,other in [("sec","applied_sec"),("MAXAVAIL",prefix+"_cap"),("offered",prefix+"_raw"),("pxsum",prefix+"_price_sum")]+[(f"q{q}",f"{prefix}_q{q}") for q in [0,50,100,300]]:
            same&=np.isclose(z[c],z[other],rtol=5e-7,atol=.001,equal_nan=False)
        rows.append(dict(day=day,direction=dr,source_rows=len(x),compared=int(valid.sum()),gap=int(n),
                         mismatches=int((valid&~same).sum()),mismatch_duids=" ".join(sorted(z.loc[valid&~same,"duid"].unique()))))
    return rows

def run():
    reg=pd.read_parquet(DATA/"registry.parquet")
    with own("effective"):
        for day in target_days():
            p=STATE/"effective"/f"{day}.json"
            src=path(key(day))
            sig={"code":code_hash("effective","offers","native"),"sha256":sha(src),"registry":sha(DATA/"registry.parquet")}
            if day=="20261116":sig["ladder"]=sha(path("final_ladder_202611"))
            prev=read(p,{})
            if prev.get("sig")==sig and all((DAILY/day/k).is_file() and sha(DAILY/day/k)==v for k,v in prev["files"].items()):continue
            units=reg[reg.day.eq(str(pd.Timestamp(day).date()))].duid.unique()
            guard(35_000_000,"validation sample")
            energy,service=extract(day,units)
            store_frame(energy,DAILY/day/"verified.parquet")
            store_frame(service,DAILY/day/"shapes.parquet")
            dump(p,dict(day=day,sig=sig,rows=len(energy),service_energy_rows=len(service),time=utc(),
                        files={k:sha(DAILY/day/k) for k in ["verified.parquet","shapes.parquet"]}))
            print(day,len(energy),len(service),flush=True)
        guard(stage="effective")

if __name__=="__main__":run()
