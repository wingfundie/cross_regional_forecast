"""Read the complete price sample while preserving the 25 November FPP outage.

Keep the normal extractor's completeness check strict. On the affected day
explicitly verify every interval label in both half-day reports and the
archived member identity. A missing label is a source gap for all its DUIDs.
"""
from __future__ import annotations
import sys
import zipfile
import re
from . import telemetry as native
from .common import STATE,DATA,read,dump,sha,utc,code_hash
from .acquire import client,HOST
from .native import store_frame
from .storage import measure
from .runner import own

DAY="20261125"
KEY=DAY+"_1"
RECORD=native.LOG/"outage.json"
NOTICES={146658:"e9fd66f003754cedb43f7cf0220ab45f976f15348419c2ba8f08054862a3906c",
         146659:"1c3ae74d46ff02dea41b8891e460d55aa28e55c4c4c118eeef33d80a124d723a"}
ARCHIVE=HOST+"/Reports/ARCHIVE/FPPDAILY/PUBLIC_NEXT_DAY_FPPMW_20261122.zip"

def labels(raw):
    """Count every data line, checking the native fixed-width leading fields."""
    out=set()
    prefix=native.PREFIX
    off=len(prefix)
    with zipfile.ZipFile(raw) as z:
        if len(z.infolist())!=1:raise ValueError("unexpected files")
        with z.open(z.infolist()[0]) as f:
            count=0
            tail=b""
            while True:
                chunk=f.read(native.BLOCK)
                if not chunk:break
                rows=(tail+chunk).split(b"\n")
                tail=rows.pop()
                for row in rows:
                    if row.startswith(prefix):
                        out.add(row[off:off+19])
                        count+=1
                    elif not row.startswith((b"C,",b"I,")):
                        raise ValueError("unexpected telemetry record")
            if tail and not tail.startswith(b"C,"):
                raise ValueError("truncated")
    if not out or not count:raise ValueError("empty telemetry")
    raw.seek(0)
    return out,count

def read_notices():
    result=[]
    for num,expected in NOTICES.items():
        name=f"NEMITWEB1_MKTNOTICE_{DAY}.R{num}"
        url=HOST+"/Reports/CURRENT/Market_Notice/"+name
        path=DATA/"source"/"telemetry_notices"/name
        if not path.is_file():
            r=client().get(url,timeout=(15,45))
            r.raise_for_status()
            if sha(r.content)!=expected:raise ValueError(("notice changed",num))
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(r.content)
        if sha(path)!=expected:raise ValueError(("notice",num))
        result.append(dict(notice=num,url=url,sha256=expected,bytes=path.stat().st_size,
                           checked_utc=utc(),historical_receipt=None))
    return result

def inspect(select):
    """Scan the complete exception date. Do not remove entries from the denominator."""
    halves=[]
    seen=set()
    notices=read_notices()
    for key in [KEY,DAY+"_2"]:
        url,size,info,digest,when=native.locate(key)
        blob,meta=native.in_memory(url,size,info)
        with blob:
            times,count=labels(blob)
            seen.update(times)
            halves.append(dict(key=key,**meta,first=min(times).decode(),last=max(times).decode(),
                                slots=len(times),all_rows=count))
            if key==KEY:
                _,index=native.directory(ARCHIVE)
                alternative=index[meta["member"]]
                if alternative.CRC!=meta["crc32"] or alternative.file_size!=meta["zip_bytes"]:
                    raise ValueError("weekly archive differs from daily input")
                present={k:v for k,v in select.items() if k in times}
                raw,summary=native.extract(blob,present)
                record=dict(**meta,**summary,listing_sha256=digest,listing_at=when,
                            archive_copy=ARCHIVE,archive_member_crc=alternative.CRC)
    absent=sorted(set(select)-seen)
    if len(absent)!=14 or len(present)+len(absent)!=len(select):
        raise ValueError(("changed outage coverage",absent))
    gap=[dict(end=t.decode(),units=len(select[t]),duids=" ".join(k.decode() for k in sorted(select[t]))) for t in absent]
    p=native.OUT/(KEY+".parquet")
    store_frame(raw,p)
    record.update(key=KEY,expected_pairs=sum(map(len,select.values())),requested_ends=len(select),
                  coverage_gaps=len(gap),absent_pairs=sum(i["units"] for i in gap),
                  projection=sha(p),projection_bytes=p.stat().st_size,
                  sig=native.signature(select),supplement=code_hash("scan_sources"))
    dump(RECORD,dict(source=record,halves=halves,notices=notices,missing=gap))

def check(key,select):
    if key!=KEY:return native.check(key,select)
    exception=read(RECORD)
    if exception is None:return None
    rec=exception["source"]
    if (rec["sig"]!=native.signature(select) or rec["supplement"]!=code_hash("scan_sources")
        or rec["projection"]!=sha(native.OUT/(key+".parquet"))
        or rec["absent_pairs"]!=sum(q["units"] for q in exception["missing"])):
        raise ValueError("stale telemetry exception")
    for n in exception["notices"]:
        f=DATA/"source"/"telemetry_notices"/n["url"].split("/")[-1]
        if sha(f)!=n["sha256"]:raise ValueError("notice digest")
    return rec

def run(offline=False):
    with own("telemetry"):
        measure(19_000_000,"measurement files")
        items=native.wanted()
        for key,query in sorted(items.items(),key=lambda t:(t[0]!=KEY,t[0])):
            if check(key,query) is None:
                if offline:raise FileNotFoundError(key)
                if key==KEY:inspect(query)
                else:native.capture(key,query)
            rec=check(key,query)
            print(key,rec["retained_scans"],"readings,",rec.get("absent_pairs",0),"unavailable pairs",flush=True)
        print("Checked",len(items),"source projections",measure(stage="measurement projections")["bytes"])

if __name__=="__main__":run("offline" in sys.argv)
