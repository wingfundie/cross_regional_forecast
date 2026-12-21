"""Project AEMO four-second FPP readings for the fixed, later spike sample.

A half-day member is read through memory. Only exact FPP-unit and delivery
matches are kept. Nothing in this module is a classifier or a model input.
"""
from __future__ import annotations
import csv
from datetime import date, timedelta
import io
from functools import lru_cache
import hashlib
import re
import struct
import sys
import time
from urllib.parse import urljoin
import zipfile
import zlib

import pandas as pd

from .acquire import client, HOST
from .common import DATA, STATE, EVIDENCE, read, dump, utc, sha, code_hash
from .native import store_frame
from .runner import own
from .storage import measure
from .vintages import RequestedArchive

OUT=DATA/"telemetry"
LOG=STATE/"telemetry"
COLUMNS=["INTERVAL_DATETIME","MEASUREMENT_DATETIME","FPP_UNITID","VERSIONNO","MEASURED_MW",
         "MW_QUALITY_FLAG","SCHEDULED_MW","DEVIATION_MW","PARTICIPANTID","LASTCHANGED"]
HEADER=["I","FPP","UNIT_MW","1"]+COLUMNS
PREFIX=b'D,FPP,UNIT_MW,1,"'
MAX_ZIP=135_000_000
BLOCK=3_000_000

def split_key(day,period):
    if not 1<=period<=288:
        raise ValueError(period)
    return day.replace("-","")+("_1" if period<=144 else "_2")

def wanted():
    table={}
    with (EVIDENCE/"event_observations.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            key=split_key(r["day"],int(r["period"]))
            end=r["end"].replace("-","/").encode("ascii")
            table.setdefault(key,{}).setdefault(end,set()).add(r["duid"].encode("ascii"))
    return table

@lru_cache(maxsize=2)
def listing(era):
    address=HOST+"/Reports/"+era+"/FPPDAILY/"
    r=client().get(address,timeout=(20,60))
    r.raise_for_status()
    links=[urljoin(address,v) for v in re.findall(r'(?i)href="([^"]+?FPPMW[^"]+?[.]zip)"',r.text)]
    if not links:
        raise ValueError((era,"no MW files"))
    return links,sha(r.content),utc()

@lru_cache(maxsize=12)
def directory(url):
    with RequestedArchive(url) as r:
        with zipfile.ZipFile(r) as z:
            return r.length,{m.filename:m for m in z.infolist()}

def locate(key):
    day,part=key.split("_")
    delivery=date.fromisoformat(day)
    release=delivery+timedelta(days=1)
    prefix="PUBLIC_NEXT_DAY_FPPMW_"+("2_" if part=="2" else "")
    pattern=re.compile(prefix+release.strftime("%Y%m%d")+r"(?:\d{6})?_\d+[.]zip$",re.I)
    fresh,digest,when=listing("CURRENT")
    candidates=[url for url in fresh if pattern.fullmatch(url.split("/")[-1])]
    if len(candidates)==1:
        return candidates[0],None,None,digest,when
    if candidates:
        raise ValueError((key,candidates))
    archive,digest,when=listing("ARCHIVE")
    files=[]
    for url in archive:
        match=re.fullmatch(prefix+r"(\d{8})[.]zip",url.split("/")[-1],re.I)
        if match:
            distance=(release-date.fromisoformat(match[1])).days
            if -7<=distance<=7:
                files.append((0 if 0<=distance<=6 else 1,abs(distance),url))
    for _,_,url in sorted(files):
        size,lookup=directory(url)
        found=[info for name,info in lookup.items() if pattern.fullmatch(name.split("/")[-1])]
        if len(found)==1:
            return url,size,found[0],digest,when
        if found:
            raise ValueError((key,url))
    raise FileNotFoundError(key)

def in_memory(url,size,info):
    # One byte range per required daily member in the weekly outer archive.
    # Retain the CRC, original ZIP name, byte counts and digest of the complete
    # member. The response may extend beyond the member only to allow a ZIP
    # local header. Never request or buffer a complete weekly archive.
    headers={"Accept-Encoding":"identity"}
    if info is not None:
        if info.file_size>MAX_ZIP or info.compress_size>MAX_ZIP:
            raise ValueError("oversize archive member")
        start=info.header_offset
        end=min(size-1,start+info.compress_size+1023)
        headers["Range"]=f"bytes={start}-{end}"
    buf=io.BytesIO()
    with client().get(url,headers=headers,stream=True,timeout=(20,120)) as r:
        r.raise_for_status()
        if info is None:
            if r.status_code!=200:
                raise ValueError("incomplete daily file")
        else:
            if r.status_code!=206 or r.headers.get("Content-Range")!=f"bytes {start}-{end}/{size}":
                raise ValueError(("unverified range",r.status_code,r.headers.get("Content-Range")))
        n=0
        crc=0
        for chunk in r.iter_content(512_000):
            if info is not None:
                if n==0:
                    magic,_,flag,codec,_,_,_,_,_,namelen,extra=struct.unpack_from("<4s5H3I2H",chunk)
                    if (magic!=b"PK\x03\x04" or flag&1 or codec!=info.compress_type or
                        chunk[30:30+namelen].decode("utf-8")!=info.filename):
                        raise ValueError("invalid archive header")
                    offset=30+namelen+extra
                    if codec not in (0,8):
                        raise ValueError("unexpected compression")
                    stream=zlib.decompressobj(-15) if codec else None
                piece=chunk[max(0,offset-n):max(0,offset+info.compress_size-n)]
                data=stream.decompress(piece) if stream else piece
            else:
                data=chunk
            n+=len(chunk)
            if buf.tell()+len(data)>MAX_ZIP:
                raise ValueError("oversize response")
            crc=zlib.crc32(data,crc)
            buf.write(data)
        if info is not None and (n!=end-start+1 or (stream and not stream.eof) or
                                 crc!=info.CRC or buf.tell()!=info.file_size):
            raise ValueError(("outer checksum",n,buf.tell(),crc,info.CRC))
        metadata=dict(source=url,mode="daily" if info is None else "weekly member",
                  member=url.split("/")[-1] if info is None else info.filename,
                  zip_bytes=buf.tell(),sha256=hashlib.sha256(buf.getbuffer()).hexdigest(),
                  outer_offset=info.header_offset if info is not None else None,
                  crc32=crc,last_modified=r.headers.get("Last-Modified"),retrieved_utc=utc(),
                  historical_receipt=None)
    buf.seek(0)
    return buf,metadata

def extract(raw,select):
    matched=io.BytesIO()
    data_rows=0
    found=set()
    other=0
    off=len(PREFIX)
    with zipfile.ZipFile(raw) as z:
        if len(z.infolist())!=1:
            raise ValueError("expected one MW table")
        member=z.infolist()[0]
        with z.open(member) as f:
            first=f.readline().decode("utf-8-sig").strip()
            head=next(csv.reader([f.readline().decode("utf-8-sig")]))
            if head!=HEADER or not first.startswith("C,"):
                raise ValueError(("schema",head,first))
            tail=b""
            footer=None
            while True:
                block=f.read(BLOCK)
                if not block:break
                lines=(tail+block).split(b"\n")
                tail=lines.pop()
                if len(tail)>5000:
                    raise ValueError("unexpected line length")
                data_rows+=len(lines)
                for row in lines:
                    # Two quoted, fixed-width NEM timestamps precede the unit ID.
                    ids=select.get(row[off:off+19])
                    if ids is not None:
                        k=row[off+43:row.find(b",",off+43)].strip(b'"')
                        if k in ids:
                            matched.write(row+b"\n")
                        found.add(row[off:off+19])
                    elif row[:1]!=b"D":
                        if row.startswith(b"C,"):
                            footer=row
                        else:
                            other+=1
            if tail:
                if not tail.startswith(b"C,"):raise ValueError("truncated CSV")
                footer=tail
                data_rows+=1
            if footer is None or other or int(next(csv.reader([footer.decode()]))[2])!=data_rows+2:
                raise ValueError(("trailer",footer,other,data_rows))
    if found!=set(select) or not matched.tell():
        raise ValueError(("unmatched datetime or DUID",found,set(select),matched.tell()))
    matched.seek(0)
    cols=["type","package","table","schema"]+COLUMNS
    a=pd.read_csv(matched,names=cols,keep_default_na=False,na_values=[""],usecols=COLUMNS,
                  dtype={"FPP_UNITID":str,"PARTICIPANTID":str,"VERSIONNO":"int32","MW_QUALITY_FLAG":"int16"})
    a.columns=["end","scan","duid","version","power","quality","scheduled","deviation","participant","last_changed"]
    for k in ["end","scan","last_changed"]:
        a[k]=pd.to_datetime(a[k],format="%Y/%m/%d %H:%M:%S")
    if a.duplicated(["duid","end","version","scan"]).any():
        raise ValueError("duplicate scan")
    if not set(a.quality.unique())<=set([-1,0,1,2]):
        raise ValueError("quality code")
    checks=dict(internal_file=member.filename,plain_bytes=member.file_size,csv_crc=member.CRC,input_rows=data_rows-1,
                header=first,retained_scans=len(a),good_scans=int(a.quality.eq(1).sum()),fpp_ids=int(a.duid.nunique()),
                expected_pairs=sum(map(len,select.values())),requested_ends=len(select))
    return a,checks

def signature(select):
    source=b"\n".join(k+b"/"+b",".join(sorted(v)) for k,v in sorted(select.items()))
    return dict(code=code_hash("telemetry"),requested=sha(source))

def check(key,select):
    ledger=read(LOG/(key+".json"))
    path=OUT/(key+".parquet")
    if not ledger or not path.is_file():return None
    if signature(select)!=ledger["sig"] or sha(path)!=ledger["projection"]:
        raise ValueError(("stale telemetry",key))
    return ledger

def capture(key,select,offline=False):
    prev=check(key,select)
    if prev:return prev
    if offline:raise FileNotFoundError(key)
    for attempt in range(3):
        try:
            url,size,info,listing_sha,when=locate(key)
            raw,meta=in_memory(url,size,info)
            break
        except Exception:
            if attempt==2:raise
            time.sleep(2+attempt)
    with raw:
        a,summary=extract(raw,select)
    path=OUT/(key+".parquet")
    store_frame(a,path)
    ledger=dict(key=key,sig=signature(select),**meta,**summary,listing_sha256=listing_sha,listing_at=when,
                projection=sha(path),projection_bytes=path.stat().st_size)
    dump(LOG/(key+".json"),ledger)
    return ledger

def run(args):
    with own("telemetry"):
        measure(23_000_000,"start four-second check")
        keys=wanted()
        explicit=set(args)-{"offline"}
        if explicit-set(keys):raise ValueError(explicit-set(keys))
        items=sorted(explicit or keys)
        problems={}
        for i,key in enumerate(items):
            t=time.monotonic()
            try:
                ledger=capture(key,keys[key],"offline" in args)
                print(i+1,len(items),key,ledger["mode"],ledger["retained_scans"],"of",75*ledger["expected_pairs"],
                      ledger["good_scans"],"good",round(time.monotonic()-t,1),flush=True)
            except Exception as exc:
                problems[key]=repr(exc)
                print(key,repr(exc)[:300],flush=True)
                if explicit or len(problems)>=2:raise
            if i%6==5:measure(14_000_000,"telemetry progress")
        if problems:raise ValueError(problems)
        print("Four-second acquisition",len(items),measure(stage="event power captured")["bytes"])

if __name__=="__main__":run(sys.argv[1:])
