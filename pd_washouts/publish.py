"""Build and validate the offline reports from frozen checkpoints, without fitting models."""
import csv
import gzip
from datetime import datetime
from statistics import fmean
import json
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from html.parser import HTMLParser
from zipfile import ZipFile, ZIP_DEFLATED
from . import report,stages,summary,native
from .native import CACHE,ROOT,OUT,START,END,dump,read,sha
from .stages import check_prices,eligible,REGISTERS


class Audit(HTMLParser):
    def __init__(self,path):
        super().__init__()
        self.links=[]
        self.ids=set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        self.links.extend(a[k] for k in ("href","src") if k in a)


def verify(out):
    manifest=read(out/"manifest.json")
    names=report.report_names(manifest.get("metadata") or {})
    html_files=[out/n for n in ("index.html","explorer.html",names["report_html"],names["explorer_html"]) if (out/n).exists()]
    files=html_files+[out/n for n in ("REPORT.md",names["report_md"]) if (out/n).exists()]
    for path in html_files:
        page=Audit(path)
        for href in page.links:
            url=urlsplit(href)
            if url.scheme or url.netloc or (url.path and not (out/url.path).is_file()):
                raise ValueError(f"External or broken link {href}")
            if url.fragment and url.fragment not in page.ids:
                raise ValueError(f"Broken fragment {href}")
    for p in files:
        if p.stat().st_size<600:
            raise ValueError(f"Empty report {p}")
    for file,digest in manifest["sha256"].items():
        if sha(out/file)!=digest:
            raise ValueError("Output integrity failure "+file)
    with ZipFile(out/"evidence.zip") as archive:
        bad=archive.testzip()
        if bad:
            raise ValueError("Evidence ZIP integrity failure "+bad)
        if not {"price_ledger.json.gz","missing.json","findings.json","sources.json","daily.csv","blocks.csv"}<=set(archive.namelist()):
            raise ValueError("Incomplete evidence archive")
        if (out/"evidence/offer_audit.json").exists():
            required={"units_"+d+".json.gz" for d in stages.DAYS}|{"network.json.gz","exceedances.csv"}
            if not required<=set(archive.namelist()):
                raise ValueError("Missing offer or network evidence")
    return manifest


def evidence_csv(out,name,rows):
    if not rows:
        return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    def cell(v):
        if isinstance(v,(list,dict)):
            return json.dumps(v,ensure_ascii=False,separators=(",",":"))
        if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")):
            return "'"+v
        return v
    with (out/(name+".csv")).open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k:cell(v) for k,v in r.items()})


def checked(name,ledger):
    meta=read(ROOT/name)
    if meta.get("ledger_sha256")!=ledger["sha256"]:
        raise ValueError(f"Stale checkpoint {name}")
    return meta


def day_records(path):
    """Read each native day checkpoint one record at a time, including long rebid reasons."""
    decoder=json.JSONDecoder()
    with gzip.open(path,"rt",encoding="utf8") as stream:
        data=""
        pos=0
        def refill():
            nonlocal data,pos
            chunk=stream.read(1024*1024)
            if not chunk:
                raise ValueError("Incomplete checkpoint "+str(path))
            data=data[pos:]+chunk
            pos=0
        def peek():
            if pos>=len(data):
                refill()
            return data[pos]
        def expect(token):
            nonlocal pos
            if peek()!=token:
                raise ValueError("Invalid checkpoint "+str(path))
            pos+=1
        def value():
            nonlocal pos
            while True:
                try:
                    v,pos=decoder.raw_decode(data,pos)
                    return v
                except json.JSONDecodeError:
                    refill()
        expect("{")
        while peek()!="}":
            category=value()
            expect(":")
            expect("[")
            while peek()!="]":
                yield category,value()
                if peek()!="]":
                    expect(",")
            expect("]")
            if peek()!="}":
                expect(",")
        expect("}")
        if data[pos:].strip() or stream.read(1):
            raise ValueError("Trailing data in checkpoint "+str(path))


def compact_day(path,expected):
    counts=Counter()
    keep={k:[] for k in expected}
    for category,row in day_records(path):
        counts[category]+=1
        if category=="revisions" and not (row.get("changed") and row.get("prospective")):
            continue
        keep[category].append(row)
    if counts!=Counter(expected):
        raise ValueError(f"Day totals differ for {path}")
    return stages.compact(keep)


def initialise():
    ledger=read(ROOT/"ledger.json")
    file=CACHE/ledger["name"]
    if sha(file)!=ledger["sha256"]:
        raise ValueError("Ledger hash mismatch")
    e=read(file)
    check_prices(e)
    for day in e["daily"]:
        rows=[b for b in e["blocks"] if b["day"]==day["day"] and b["region"]==day["region"]]
        day["outcomes"]=dict(Counter(b["outcome"] for b in rows))
        day["incomplete_revisions"]=sum(bool(b.get("revision_gap")) for b in rows)
        for b in rows:
            if b.get("pd_gap"):
                b["pd_streak"]=None
            if b.get("p5_gap"):
                b["p5_streak"]=None
    e["week"]=summary.daily_impact(e)
    e["sources"]=read(ROOT/"inventory.json")
    e["sources"].extend({"kind":"registry","filename":str(p),"status":"historical mapping","sha256":sha(p)}
                        for p in REGISTERS)
    missing=read(ROOT/"missing.json")
    gaps=Counter(native.kind_for(n) for n in missing)
    skipped=[datetime.strptime(n.split("_")[-1].split(".")[0],"%Y%m%d%H%M%S").isoformat(" ")
             for n in missing if native.kind_for(n)=="pd"]
    omitted=0
    for item in e["vintages"]:
        if item["issue"] and any(item["issue"]<t<=item["cutoff"] for t in skipped):
            item.update(complete=False,issue=None,seq=None,runno=None,status="Incomplete sequence",
                        prices=[None]*len(item["targets"]),leads_minutes=[None]*len(item["targets"]))
            omitted+=1
    for k,c in gaps.items():
        e["issues"].append(dict(product=k,count=c,code="missing_issue_files",
                                detail="See missing.json for the exact unavailable sources."))
    e["meta"]=dict(start=str(START),end=str(END),status="partial" if missing else "complete",
                   mpc=stages.MPC,floor=stages.FLOOR,notes=[])
    w=e["week"]
    hit=sum(r["hits"] for r in w)
    faded=sum(r["full_fades"] for r in w)
    loss=sum(r["lost"] for r in w)
    share=sum(r["days_6_11"] for r in w)/loss if loss else 0
    e["findings"]=[
        f"Across 672 regional half-hours, {hit} first forecasts exceeded $300/MWh. In {faded} of those "
        f"half-hours all six dispatch prices finished below $300. The highest of the 4,032 realised prices was "
        f"${max(r['maximum'] for r in w):,.2f}/MWh.",
        f"6 and 11 December accounted for {share:.1%} of the two regions’ combined cap difference, giving "
        "each region one MW of exposure. The day-ahead estimate applies the strike to each half-hour forecast. "
        "The realised comparison applies it to each five-minute price before summing. The difference is a "
        "forecast error per MW. It excludes trading costs and premiums.",
        "Both regions use the first complete pre-dispatch run for the next trading day, issued shortly after "
        "12:30 NEM on the preceding day. Header creation times are historical publication proxies. "
        "No contemporaneous receipt log was available, so this is a retrospective reconstruction."
    ]
    incomplete=sum(bool(r.get("revision_gap")) for r in e["blocks"])
    if gaps:
        if omitted:
            e["meta"]["notes"].append(f"{omitted} regional checkpoint forecasts are withheld because a newer "
                "pre-dispatch issue was missing before the cutoff. Observed runs remain in the evidence.")
        e["meta"]["notes"].append(f"Daily comparisons cover all 14 region-days. {incomplete} of 672 half-hours "
            "have an incomplete revision path. A missing later run does not change the first-run comparison.")
        e["meta"]["notes"].append("Unavailable source files by product — "+", ".join(f"{k} {v}" for k,v in gaps.items())+
            ". Event counts based on any forecast can be undercounts. No washout time is assigned to a gapped path.")
        # Peak frequencies and streaks must not silently use incomplete paths.
        for t in e["tiers"]:
            rows=[r for r in e["blocks"] if (r["day"],r["region"])==(t["day"],t["region"])]
            known=[r for r in rows if r["peak_pd"] is not None]
            t["n_peak_pd"]=len(known)
            t["peak_pd_hits"]=sum(t["tier"] in r["forecast_tiers"] for r in known) if known else None
            if len(known)!=48:
                t["max_pd_run_streak"]=t["max_peak_pd_delivery_streak"]=None
    return ledger,e,missing

def offers_and_network(e,ledger):
    items=checked("bid_outputs.json",ledger)["days"]
    if len(items)!=7:
        raise ValueError("Unfinished offer history")
    e["movements"],e["stacks"],e["revisions"]=[],[],[]
    for item in items:
        p=CACHE/item["artifact"]
        if sha(p)!=item["sha256"]:
            raise ValueError(f"Offer checkpoint changed {p}")
        data=compact_day(p,item["count"])
        valid=set()
        for r in data["movements"]:
            r["validated"]=eligible(r)
            if r["validated"] and r.get("changed"):
                valid.add((r["target"],r["duid"],r["direction"]))
            if not r.get("participant_match") or not r.get("before_participant_match"):
                r["portfolio"]="Unverified"
        if sum(r["validated"] for r in data["movements"])!=item["validated"]:
            raise ValueError(f"Changed eligibility for {p}")
        for r in data["stacks"]:
            if r.get("prices") and (r["target"],r["duid"],r["direction"]) in valid:
                e["stacks"].append({k:r.get(k) for k in ("day","region","target","duid","anchor","direction",
                                                          "prices","volumes","available","status","offer_time")})
        for r in data["revisions"]:
            if (r["target"],r["duid"],r["direction"]) not in valid:
                continue
            r["participant_verified"]=bool(r.get("offer_participant") and
                                            r["offer_participant"]==r.get("registry_participant"))
            e["revisions"].append({k:r.get(k) for k in ("region","day","target","direction","duid","offer_time",
                "previous_offer_time","reason","band_changes","parameter_changes","rebid_category","released",
                "redistributed","participant_verified")})
        e["movements"].extend(data["movements"])
        e["issues"].extend(data["issues"])
        del data
    net=checked("network.json",ledger)
    if sha(CACHE/net["name"])!=net["sha256"]:
        raise ValueError("Network checkpoint changed")
    for k,v in read(CACHE/net["name"]).items():
        e.setdefault(k,[]).extend(v)
    by_target=summary.comparison(e)
    summary.event_tables(e,by_target)
    summary.stack_summaries(e)
    for region in ("QLD1","NSW1"):
        spikes=[r for r in e["exceedances"] if r["region"]==region]
        measures=("released","coal_released","gas_released","hydro_released","low_limited_delta","avail_delta")
        if spikes and all(r[k] is not None for r in spikes for k in measures):
            means={k:fmean(r[k] for r in spikes) for k in measures}
            e["findings"].append(f"Across the {len(spikes)} {region} first-run spikes, matched generators moved "
                f"at least {means['released']:,.0f} MW per delivery from above to below $300 on average, "
                f"including {means['coal_released']:,.0f} MW of coal, {means['gas_released']:,.0f} MW of gas "
                f"and {means['hydro_released']:,.0f} MW of hydro. Maximum availability changed by "
                f"{means['avail_delta']:+,.0f} MW and available volume below $300 by "
                f"{means['low_limited_delta']:+,.0f} MW between the opening offer and interval six.")
    timed=[r for r in e["exceedances"] if r.get("repricing_order")]
    if timed:
        count=Counter(r["repricing_order"] for r in timed)
        e["findings"].append(f"Among {len(timed)} first-run exceedances with a sustained reversal and timed "
            "changes for every matched generator with a net release, the first submitted downward crossing "
            f"preceded the reversal in {count['before']} and followed it in {count['after']}. "
            "The ordering describes submission times. It does not identify what drove a forecast revision.")
    e["leaders"]=[]
    for reg in ("QLD1","NSW1"):
        matches=[r for r in e["portfolios"] if r["region"]==reg and r["direction"]=="GEN"
                 and r["anchor"]=="first" and r["released"]>0]
        e["leaders"].extend(matches[:6])
    e["cases"]=summary.cases(e,by_target)
    e["replay"]=[dict(day=b["day"],region=b["region"],target=b["target"],anchor="first",
                 status="No validated dispatch replay. Dollar attribution withheld.") for b in e["blocks"] if b.get("event_id")]
    if e["contrast"]:
        narrative=[]
        for x in e["contrast"]:
            narrative.append(f"{x['region']} averaged {x['available']:+,.0f} MW in available generation below "
                   f"$300 versus {x['control_available']:+,.0f} MW in quiet periods across {x['n']} pairs.")
        e["findings"].append(" ".join(narrative)+" These changes compare identical units within each pair. "
                             "They cannot determine how many dollars a particular rebid caused.")
    confirmed=sum(eligible(r) for r in e["movements"])
    before=Counter(r.get("before_status") for r in e["movements"])
    if before["ambiguous_tracker_direction"]:
        e["meta"]["notes"].append(f"{before['ambiguous_tracker_direction']:,} comparisons have ambiguous "
            "pre-dispatch bid direction, including battery records. These are excluded from portfolio totals. "
            "A missing battery contribution cannot be interpreted as zero.")
    e["findings"].append(f"Of {len(e['movements']):,} attempted unit, side and anchor comparisons, "
        f"{confirmed:,} have both participant matches, matched offer ladders and an independent sixth-interval "
        "bid-movement check. Only these enter the portfolio totals. Controllers come from historical registers. "
        "The coverage is limited to mapped coal, gas, batteries, hydro and liquid fuel. No current ownership, "
        "trading intent or physical output is inferred.")
    unresolved=sum(1 for r in e["fundamentals"] if r["anchor"]=="first" and r["unresolved"])
    e["meta"]["notes"].append(f"{unresolved} of {len(stages.selected(e))} selected first-run comparisons "
        "lack at least one demand, renewable or interchange observation across PD, P5 and dispatch. "
        "Each reported change requires a complete matched pair of endpoints.")
    e["findings"].append("Near cap means at least 95% of $23,200/MWh. Floor volume is also included below "
        "$300, and near-cap volume above $300. Price bands use submitted prices. Cleared targets are distinct "
        "from metered generation. AEMO link limits reflect the dispatch solution, not secure transfer capability. "
        "The archive includes the full revision histories and all six unit intervals in the day files.")
    return items,net


def _round2(value):
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, list):
        return [_round2(v) for v in value]
    if isinstance(value, dict):
        return {k: _round2(v) for k, v in value.items()}
    return value


def inline_detail(e):
    # Keep the complete grid in the report while compacting floats and nested native arrays
    # so explorer.html loads fast offline. Full unrounded records stay in evidence.zip.
    keep={(b["region"],b["target"]) for b in stages.selected(e)}
    def take(r,fields):
        return {k:_round2(r[k]) for k in fields if r.get(k) is not None}
    e["daily"]=[_round2(r) for r in e.get("daily",[])]
    block_drop={"dispatch_issues","final_p5_issues","final_p5_seqs","final_p5_leads_minutes","quality","first_row_issue"}
    e["blocks"]=[{k:_round2(v) for k,v in r.items() if k not in block_drop and v is not None} for r in e.get("blocks",[])]
    e["trajectory"]=[take(r,("region","day","product","target","delivery","seq","issue","price","usable","lead_minutes"))
                     for r in e["trajectory"] if (r["region"],r["target"]) in keep]
    identity=("region","day","target","duid","portfolio","technology","plant","anchor","direction")
    moves=identity+("validated","issue","released","redistributed","new_offered","removed_offered",
                    "reason","bidmove","changed","n_prospective_revisions","before_status","after_status")
    moves+=tuple(a+"_"+field for a in ("before","after") for field in summary.FIELDS)
    e["movements"]=[take(r,moves) for r in e["movements"]
                    if r.get("validated") or (r.get("technology")=="battery" and r.get("anchor")=="first" and r.get("direction")=="GEN")]
    e["stacks"]=[_round2(r) for r in e.get("stacks",[])]
    e["revisions"]=[_round2(r) for r in e.get("revisions",[])]
    e["portfolios"]=[_round2(r) for r in e.get("portfolios",[])]
    e["vintages"]=[_round2(r) for r in e.get("vintages",[])]
    e["fundamentals"]=[{k:_round2(v) for k,v in r.items() if k!="native" and v is not None} for r in e.get("fundamentals",[])]
    e["links"]=[{k:_round2(v) for k,v in r.items() if k!="native" and v is not None} for r in e.get("links",[])]
    compact_constraints=[]
    for r in e.get("constraints",[]):
        before = r.get("before") if isinstance(r.get("before"), dict) else {}
        row = {k:_round2(v) for k,v in r.items() if k not in ("native","before") and v is not None}
        if before:
            if before.get("marginal") is not None: row["pd_marginal"] = round(float(before["marginal"]), 2)
            if before.get("rhs") is not None: row["pd_rhs"] = round(float(before["rhs"]), 2)
            if before.get("lhs") is not None: row["pd_lhs"] = round(float(before["lhs"]), 2)
        compact_constraints.append(row)
    e["constraints"]=compact_constraints
    grouped=Counter()
    issues=[]
    for r in e["issues"]:
        if r.get("duid") and r.get("code"):
            grouped[r.get("day"),r.get("region"),r.get("code"),r.get("anchor")]+=1
        else:
            issues.append(r)
    issues.extend(dict(day=d,region=reg,code=c,anchor=a,count=n,product="offers",
                       detail="Individual records in issues.csv") for (d,reg,c,a),n in grouped.items())
    e["issues"]=issues
    e["meta"]["notes"].append("The explorer shows price paths for marked deliveries and their controls, "
        "validated offer comparisons, Interval-6 BESS dispatch records and prospective revisions for units with a validated change. "
        "The archive includes every price path, all comparisons and individual issues.")


def package(out,manifest):
    names=report.report_names(manifest.get("metadata") or {})
    dest=out/names["study_zip"]
    tmp=dest.with_suffix(".part")
    with ZipFile(tmp,"w",compression=ZIP_DEFLATED,compresslevel=3) as bundle:
        for name in ["manifest.json",*manifest["sha256"]]:
            bundle.write(out/name,name,compress_type=0 if name.endswith(".zip") else ZIP_DEFLATED)
    with ZipFile(tmp) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Package integrity failure")
    tmp.replace(dest)
    legacy=out/"Study.zip"
    if legacy.exists() and legacy!=dest:
        legacy.unlink()


def publish(prices_only=False):
    from .run import state
    ledger,e,missing=initialise()
    out=OUT/"price_check" if prices_only else OUT
    items=[]
    if prices_only:
        e["meta"]["status"]="partial"
        e["meta"]["notes"].append("Price checkpoint only. Offer and network results are excluded.")
    else:
        items,net=offers_and_network(e,ledger)
    out.mkdir(exist_ok=True,parents=True)
    evidence=out/"evidence"
    evidence.mkdir(exist_ok=True)
    dump(evidence/"missing.json",missing)
    dump(evidence/"sources.json",e["sources"])
    (evidence/"nemweb_urls.txt").write_bytes((ROOT/"nemweb_urls.txt").read_bytes())
    (evidence/"RUN.md").write_bytes((stages.PROTOCOL.parent/"RUN.md").read_bytes())
    (evidence/"CONTRACT.md").write_bytes(stages.PROTOCOL.read_bytes())
    dump(evidence/"ledger.json",ledger)
    dump(evidence/"findings.json",dict(week=e["week"],contrast=e.get("contrast"),notes=e["meta"],findings=e["findings"]))
    for k in ("week","daily","blocks","tiers","controls","portfolios","contrast","pairs","fundamentals","links",
              "event_days","event_portfolios","exceedances","movements","issues"):
        evidence_csv(evidence,k,e.get(k,[]))
    if e.get("bess_units"):
        bess_flat=[{"region":rg,**r} for rg,rs in e["bess_units"].items() for r in rs]
        evidence_csv(evidence,"bess_units",bess_flat)
    if e.get("portfolio_stacks"):
        pstack_flat=[{"region":rg,**r} for rg,rs in e["portfolio_stacks"].items() for r in rs]
        evidence_csv(evidence,"portfolio_stacks",pstack_flat)
    if items:
        dump(evidence/"offer_audit.json",items)
        dump(evidence/"network_audit.json",net)
    with ZipFile(out/"evidence.zip","w",compression=ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(evidence.glob("*")):
            z.write(p,p.name)
        z.write(CACHE/ledger["name"],"price_ledger.json.gz",compress_type=0)
        for i in items:
            z.write(CACHE/i["artifact"],"units_"+i["day"]+".json.gz",compress_type=0)
        if items:
            z.write(CACHE/net["name"],"network.json.gz",compress_type=0)
    if not prices_only:
        inline_detail(e)
    report.render(e,out)
    names=report.report_names(e["meta"])
    top_names=list(dict.fromkeys(("index.html","REPORT.md","explorer.html",
                                  names["report_html"],names["report_md"],names["explorer_html"],"evidence.zip")))
    outputs=[out/n for n in top_names if (out/n).exists()]+sorted(evidence.glob("*"))
    manifest=dict(ledger=ledger,metadata=e["meta"],sha256={p.relative_to(out).as_posix():sha(p) for p in outputs},
                  code={p.name:sha(p) for p in Path(__file__).parent.glob("*") if p.suffix in (".py",".js",".css")},
                  counts={k:len(v) for k,v in e.items() if isinstance(v,list)})
    dump(out/"manifest.json",manifest)
    verify(out)
    if not prices_only:
        package(out,manifest)
    print(e["week"],e.get("contrast"),e.get("leaders"),flush=True)
    if not prices_only:
        state("validated_partial" if missing else "validated",report=str(out),missing=len(missing),manifest=sha(out/"manifest.json"))


if __name__=="__main__":
    import sys
    publish("--prices-only" in sys.argv)
