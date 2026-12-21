"""Extend the warning audit to every December slot without keeping a second raw archive."""
from __future__ import annotations
import csv,io,zipfile,re,time,sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
import pandas as pd
import numpy as np
from .common import DATA,RAW,STATE,END,dates,read,dump,sha,utc,code_hash
from .native import csv_bytes,store_frame
from .isdispatch import request
from .acquire import listing,path,meta
from .profiles import write
from .runner import own
from .storage import measure

PROJECTED=DATA/"price_extension"
LOG=STATE/"price_extension"
REGIONS={"NSW1","QLD1","SA1","TAS1","VIC1"}
LEADS=(5,10,20,35)
LAST=pd.Timestamp(END)+pd.Timedelta(hours=28)
COLS="RUN_DATETIME INTERVAL_DATETIME REGIONID RRP LASTCHANGED INTERVENTION TOTALDEMAND SS_SOLAR_UIGF SS_WIND_UIGF".split()

def parse_run(label,content):
    raw=csv_bytes(content)
    lo=raw.index(b"\nI,P5MIN,REGIONSOLUTION,")+1
    hi=raw.index(b"\nI,",lo)
    rows=csv.reader(io.StringIO(raw[lo:hi].decode()))
    header=next(rows)
    ix=[header.index(k) for k in COLS]
    desc=next(csv.reader([raw[:raw.find(b"\n")].decode()]))
    report=desc[5]+" "+desc[6]
    issue=datetime.strptime(label,"%Y%m%d%H%M")
    tm="%Y/%m/%d %H:%M:%S"
    # Keep earlier same-target vintages for cuts at which a nominal run is late.
    dates_wanted={(issue+timedelta(minutes=h)).strftime(tm):h for h in range(5,60,5)}
    out=[]
    for row in rows:
        if row[ix[5]]!="0" or row[ix[1]] not in dates_wanted:continue
        if row[ix[0]]!=issue.strftime(tm):raise ValueError(("run ID",label,row[ix[0]]))
        if row[ix[4]]>report:raise ValueError(("late price",label,row[ix[4]],report))
        out.append([row[i] for i in ix]+[dates_wanted[row[ix[1]]],report,label])
    if len(out)!=55 or {(r[2],r[-3]) for r in out}!={(s,h) for s in REGIONS for h in range(5,60,5)}:
        raise ValueError(("incomplete run",label,len(out)))
    return out

def span(d):
    k=pd.date_range(pd.Timestamp(d)+pd.Timedelta(minutes=5),periods=288,freq="5min")
    return k[k<=LAST-pd.Timedelta(minutes=5)].strftime("%Y%m%d%H%M").tolist()

def day(d,archive,current):
    key=d.strftime("%Y%m%d")
    labels=span(d)
    sig=dict(code=code_hash("p5_complete","native","isdispatch"),first=labels[0],last=labels[-1])
    loc=LOG/(key+".json")
    dest=PROJECTED/(key+".parquet")
    old=read(loc,{})
    if old.get("sig")==sig and dest.is_file() and old["hash"]==sha(dest):return old
    out=[];sources=[]
    def process(label,mem,url,name,modified):
        digest=sha(mem)
        check=meta("p5_"+label)
        if check.exists() and read(check)["sha256"]!=digest:raise ValueError(("event snapshot changed",label))
        r=parse_run(label,mem)
        pointer=dict(day=key,run=label,nominal=r[0][0],report_generated=r[0][-2],source=url,member=name,bytes=len(mem),
                      sha256=digest,raw_match=check.exists(),retrieved_utc=utc(),historical_receipt=None,last_modified=modified)
        return r,pointer
    a=archive.get(key)
    outer={}
    if a:
        b,modified=request(a,100_000_000)
        outer=dict(url=a,bytes=len(b),sha256=sha(b),last_modified=modified)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            index={}
            for name in z.namelist():
                mt=re.search(r"PUBLIC_P5MIN_(\d{12})_",name)
                if not mt:continue
                label=mt.group(1)
                if label in index:raise ValueError(("ambiguous member",label))
                index[label]=name
            for label in labels:
                name=index[label]
                r,p=process(label,z.read(name),a,name,modified)
                out.extend(r);sources.append(p)
    else:
        def pull(label):
            k="p5_"+label
            if meta(k).exists():
                r=read(meta(k));mem=path(k).read_bytes()
                return process(label,mem,r["url"],r.get("archive_member",""),r.get("last_modified"))
            url=current[label]
            mem,modified=request(url,1_200_000)
            return process(label,mem,url,"",modified)
        with ThreadPoolExecutor(3) as pool:
            for r,p in pool.map(pull,labels):
                out.extend(r);sources.append(p)
    v=pd.DataFrame(out,columns=COLS+["lead_end","report_time","source"])
    for k in ["RRP","TOTALDEMAND","SS_SOLAR_UIGF","SS_WIND_UIGF"]:v[k]=pd.to_numeric(v[k])
    for k in ["RUN_DATETIME","INTERVAL_DATETIME","LASTCHANGED","report_time"]:v[k]=pd.to_datetime(v[k],format="%Y/%m/%d %H:%M:%S")
    if (len(v)!=len(labels)*55 or v.duplicated(["RUN_DATETIME","INTERVAL_DATETIME","REGIONID"]).any()
        or v[["RRP","LASTCHANGED","report_time","RUN_DATETIME"]].isna().any().any()):
        raise ValueError(("daily forecast coverage",key))
    store_frame(v,dest)
    record=dict(sig=sig,source=outer,hash=sha(dest),runs=len(sources),data=sources)
    dump(loc,record)
    return record

def join():
    z=[];registry=[];outer=[]
    for d in dates(date(2026,12,1),END+timedelta(days=1)):
        key=d.strftime("%Y%m%d")
        p=PROJECTED/(key+".parquet")
        note=read(LOG/(key+".json"))
        if note["hash"]!=sha(p) or note["sig"]["code"]!=code_hash("p5_complete","native","isdispatch"):
            raise ValueError(("bad cached P5 run",key))
        z.append(pd.read_parquet(p))
        registry.extend(note["data"])
        outer.append(dict(day=key,selected_runs=note["runs"],projection=note["hash"],**note["source"]))
    re=pd.DataFrame(registry)
    write(re,"extension_runs");write(pd.DataFrame(outer),"extension_archives")
    new=pd.concat(z,ignore_index=True)
    f=pd.read_parquet(DATA/"opportunities.parquet")
    original=f.duplicated(["region","end"])
    if original.any() or re.run.duplicated().any():raise ValueError("P5 duplicate")
    f=f.set_index(["region","end"])
    new["resid"]=new.TOTALDEMAND-new.SS_SOLAR_UIGF-new.SS_WIND_UIGF
    checked=[];substitutions=[]
    for h in LEADS:
        target=new.INTERVAL_DATETIME
        cut=target-pd.Timedelta(minutes=h)
        orig=new.lead_end.eq(h)&target.le(LAST)
        part=new[new.lead_end.ge(h)&target.le(LAST)&(new.report_time<=cut)&(new.LASTCHANGED<=cut)].copy()
        part=part.sort_values("RUN_DATETIME").drop_duplicates(["REGIONID","INTERVAL_DATETIME"],keep="last")
        if len(part)!=orig.sum() or part.groupby("INTERVAL_DATETIME").RUN_DATETIME.nunique().ne(1).any():
            raise ValueError(("incomplete or mixed P5 run",h))
        late=part[part.lead_end.ne(h)].copy()
        late["requested_lead"]=h-5
        late["decision_cut"]=late.INTERVAL_DATETIME-pd.Timedelta(minutes=h)
        substitutions.append(late)
        part=part.set_index(["REGIONID","INTERVAL_DATETIME"])
        part.index.names=f.index.names
        col="p5_"+str(h-5)
        old=f.loc[part.index,col].dropna()
        if not np.allclose(part.loc[old.index,"RRP"],old,atol=1.e-7,rtol=0):raise ValueError(("published warning differs",h))
        checked.append(dict(lead=h-5,overlap=len(old),rows=len(part)))
        for old,newcol in [(col,"RRP"),("proc_"+str(h-5),"LASTCHANGED"),("resid_"+str(h-5),"resid")]:
            f.loc[part.index,old]=part[newcol].to_numpy()
        if f[col].isna().any() or (f["proc_"+str(h-5)]>(f.start-pd.Timedelta(minutes=h-5))).any():raise ValueError(("gap",h))
    f=f.reset_index()
    fallback=pd.concat(substitutions,ignore_index=True)
    write(fallback,"delayed_runs")
    f["full_p5"]=True
    f["extension"]=f.end.gt("2026-12-01")
    store_frame(f,DATA/"complete_prices.parquet")
    monthly=[]
    for (mo,reg),g in f.groupby([f.day.str[:7],f.region]):
        for lead in [0,5,15,30]:
            delay=((g.start-pd.Timedelta(minutes=lead))-g["proc_"+str(lead)]).dt.total_seconds()
            monthly.append(dict(month=mo,region=reg,minutes_before_start=lead,rows=len(g),first_end=g.end.min(),last_end=g.end.max(),
                      observed=g["p5_"+str(lead)].count(),min_processing_lead_s=delay.min(),median_processing_lead_s=delay.median(),
                      max_processing_lead_s=delay.max()))
    write(pd.DataFrame(monthly),"vintage_coverage")
    audit=dict(runs=len(re),matched=int(re.raw_match.sum()),checked=checked,earlier_rows=len(fallback),
               delayed_releases=int((re.report_generated>re.nominal).sum()),bytes_projected=sum(p.stat().st_size for p in PROJECTED.glob("*.parquet")),
               cover=len(f),hash=sha(DATA/"complete_prices.parquet"),original=sha(DATA/"opportunities.parquet"),made=utc())
    dump(STATE/"price_extension.json",audit)
    print("Joined P5",audit,measure(stage="all warning coverage")["bytes"])

def run():
    with own("p5_complete"):
        PROJECTED.mkdir(exist_ok=True,parents=True)
        if "offline" not in sys.argv:
            hist=listing("p5","ARCHIVE")
            current=listing("p5")
            archives={m[1]:url for url in hist if (m:=re.search(r"_(\d{8})\.zip$",url))}
            urls={m[1]:url for url in current if (m:=re.search(r"_(\d{12})_",url))}
            seq=dates(date(2026,12,1),END+timedelta(days=1))
            for d in [*seq[-2:],*seq[:-2]]:
                measure(29_000_000,"P5 projections "+str(d))
                rec=day(d,archives,urls)
                print(d,rec["runs"],rec["hash"][:12],flush=True)
        join()

if __name__=="__main__":run()
