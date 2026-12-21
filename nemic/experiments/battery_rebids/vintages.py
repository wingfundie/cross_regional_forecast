"""One original D-1 predispatch vintage per delivery day. Read only selected ZIP members."""
from __future__ import annotations
import csv
import io
import re
import time
import zipfile
from datetime import timedelta

import requests

from .common import ROOT,RAW,DATA,STATE,dates,guard,dump,read,sha,utc,SERVICES
from .acquire import client,listing,meta,record,one,fetch,path
from .runner import own

class RequestedArchive(io.RawIOBase):
    """Small HTTP range reader for a public NEMWEB weekly outer ZIP.

    Reject a server that ignores the range. zipfile validates member CRCs.
    """
    def __init__(self,url):
        super().__init__()
        self.url=url
        self.pos=0
        self.buf=b""
        self.offset=0
        self.length=0
        self.request("bytes=-98304")
        self.last=self.buf
        self.at=self.offset

    def request(self,byte_range):
        for attempt in range(4):
            try:
                with client().get(self.url,headers={"Range":byte_range,"Accept-Encoding":"identity"},
                                  timeout=(25,65),stream=True) as r:
                    r.raise_for_status()
                    if r.status_code!=206:raise ValueError(f"Range {r.status_code} {self.url}")
                    m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",r.headers.get("Content-Range",""))
                    if m is None:raise ValueError("Missing Content-Range")
                    a,b,n=map(int,m.groups())
                    if b-a>24_000_000:raise ValueError("Unbounded member")
                    if self.length and n!=self.length:raise ValueError("Archive changed")
                    data=r.content
                    if len(data)!=b-a+1:raise IOError("Short response")
                    self.buf=data;self.offset=a;self.length=n
                    return
            except (requests.RequestException, IOError):
                if attempt==3:raise
                time.sleep(1+attempt)

    def tell(self):return self.pos
    def seekable(self):return True
    def readable(self):return True
    def seek(self,offset,whence=0):
        self.pos=[0,self.pos,self.length][whence]+offset
        if self.pos<0:raise OSError("Negative seek")
        return self.pos

    def read(self,size=-1):
        if self.pos>=self.length:return b""
        stop=self.length if size<0 else min(self.pos+size,self.length)
        start=self.pos
        if start>=self.at:
            self.pos=stop
            return self.last[start-self.at:stop-self.at]
        if start<self.offset or stop>self.offset+len(self.buf):
            self.request(f"bytes={start}-{min(self.length,max(stop,start+256))-1}")
            if self.offset!=start:raise IOError("Wrong range")
        self.pos=stop
        return self.buf[start-self.offset:stop-self.offset]

    def preload(self,member):
        s=member.header_offset
        self.request(f"bytes={s}-{min(self.length-1,s+member.compress_size+240)}")

def by_member(u,desired):
    if not desired:return
    local=ROOT/"data/raw"/u.split("/")[-1]
    if local.exists():
        handle=local
    else:
        handle=RequestedArchive(u)
    with zipfile.ZipFile(handle) as archive:
        for key,pattern in desired:
            if meta(key).exists():
                if sha(path(key))!=read(meta(key))["sha256"]:raise ValueError(key)
                continue
            name=one(archive.namelist(),pattern)
            info=archive.getinfo(name)
            if isinstance(handle,RequestedArchive):handle.preload(info)
            member=archive.read(name)
            if not zipfile.is_zipfile(io.BytesIO(member)):raise ValueError("Invalid child ZIP")
            guard(len(member)+10_000_000,"vintage "+key)
            out=RAW/"vintages"/(key+".zip")
            out.parent.mkdir(exist_ok=True,parents=True)
            out.write_bytes(member)
            record(key,out,u,mode="local member" if local.exists() else "range",
                   extra={"archive_member":name,"crc32":info.CRC,"outer_offset":info.header_offset})

def get_pd():
    current=listing("pd")
    history=listing("pd","ARCHIVE")
    jobs={}; errors={}
    for d in dates():
        issue=(d-timedelta(days=1)).strftime("%Y%m%d")
        key="pd_"+issue
        if meta(key).exists() and path(key).exists() and sha(path(key))==read(meta(key))["sha256"]:continue
        pat="_"+issue+"1330_"
        weekly=[u for u in history if u.split("_")[-2]<=issue<=u.split("_")[-1][:8]]
        if weekly:jobs.setdefault(weekly[-1],[]).append((key,pat))
        else:
            try:fetch(key,one(current,pat))
            except Exception as e:errors[key]=str(e)
    for url,group in jobs.items():
        try:by_member(url,group)
        except Exception as e:errors[url]=str(e);print("PD failure",url,e,flush=True)
    dump(STATE/"pd_errors.json",errors)
    if errors:raise RuntimeError(errors)

def parse_pd():
    import pandas as pd
    from .native import csv_bytes,section,store_frame
    rows=[]
    for d in dates():
        k="pd_"+(d-timedelta(days=1)).strftime("%Y%m%d")
        m=read(meta(k))
        if not m:continue
        raw=csv_bytes(path(k))
        header=next(csv.reader([raw[:raw.find(b"\n")].decode()]))
        generated=pd.Timestamp(header[5]+" "+header[6])
        start=pd.Timestamp(d)+pd.Timedelta(hours=4)
        prices=["RRP"]+[s+"RRP" for s in SERVICES]
        f=section(raw,"REGION_PRICES",["PREDISPATCHSEQNO","REGIONID","DATETIME","LASTCHANGED","INTERVENTION"]+prices,prices).to_pandas()
        f["end"]=pd.to_datetime(f.DATETIME,format="%Y/%m/%d %H:%M:%S")
        f["processed"]=pd.to_datetime(f.LASTCHANGED,format="%Y/%m/%d %H:%M:%S")
        f=f.loc[f.end.gt(start)&f.end.le(start+pd.Timedelta(days=1))&f.INTERVENTION.eq("0")].copy()
        f["source"]=k;f["report_time"]=generated;f["day"]=str(d)
        if not (generated<start and generated.date()==d-timedelta(days=1) and f.processed.max()<=generated and f.PREDISPATCHSEQNO.nunique()==1):
            raise ValueError((k,generated,start,len(f),f.processed.max()))
        if f.duplicated(["end","REGIONID"]).any() or len(f)!=240 or f[prices].isna().any().any():
            raise ValueError((k,len(f),f[prices].isna().sum()))
        rows.append(f)
    pdall=pd.concat(rows,ignore_index=True)
    store_frame(pdall,DATA/"pd.parquet")
    print("PD days",len(rows),"rows",len(pdall),"disk",guard(stage="complete PD"))

if __name__=="__main__":
    with own("predispatch"):
        get_pd()
        parse_pd()
