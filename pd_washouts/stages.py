"""Freeze price cases, reconcile offers and keep per-day checkpoints."""
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from math import isclose
from . import bids, fundamentals, prices, sources, native
from .native import START, END, CACHE, ROOT, OUT, dump, key, price_rows, read, sha

MPC, FLOOR = 23200, -1000
REGISTERS = (Path("rebid_mistress/reports/downloads/inventory.csv"),
             Path("reports/congestion_attribution_v1/evidence/unit_registry.csv"))
DAYS = [(START + timedelta(days=i)).isoformat() for i in range((END-START).days+1)]
PROTOCOL = Path("execution/pd_washouts/CONTRACT.md")


def registry():
    result = {}
    with REGISTERS[0].open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if r["REGIONID"] in prices.REGIONS:
                r["registry_status"] = "Historical AEMO mapping. Check both December participant flags."
                result[r["DUID"]] = r
    with REGISTERS[1].open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if (r["region"] + "1" not in prices.REGIONS or r["fuel"] not in ("hydro","liquid")
                    or not r["valid_to"].startswith("2026-07-01") or r["DUID"] in result):
                continue
            result[r["DUID"]] = dict(DUID=r["DUID"], REGIONID=r["region"]+"1",
                DISPATCHTYPE=r["dispatch_type"], PARTICIPANTID=r["participant_id"], plant=r["station"],
                controller=r["portfolio"] if r["portfolio"]!="Other" else r["participant_id"],
                technology=r["fuel"], fuel=r["fuel"], registered_mw=r["registered_mw"],
                registry_status="Historical mapping to June 2026. December control unverified.")
    return result


def controls(blocks):
    """Nearest quiet same-region, same NEM interval ending. Reuse is explicit."""
    quiet = defaultdict(list)
    for b in blocks:
        if b["outcome"]=="quiet" and not b["event_id"] and b["n_dispatch"]==6 and not b.get("revision_gap"):
            quiet[b["region"],b["target"][11:]].append(b)
    pairs = []
    for event in blocks:
        if not event["event_id"]:
            continue
        candidates = quiet[event["region"],event["target"][11:]]
        if not candidates:
            continue
        day = date.fromisoformat(event["day"])
        match = min(candidates, key=lambda x: (abs((day-date.fromisoformat(x["day"])).days),x["day"]))
        match["is_control"] = True
        pairs.append({**{k:match[k] for k in ("day","region","target","outcome","first_pd","peak_pd","dispatch_mean")},
                      "control_for":event["target"],"event_id":event["event_id"]})
    return pairs


def check_prices(e):
    if len(e["blocks"])!=672 or len(e["daily"])!=14:
        raise ValueError("Incomplete market grid")
    for day in DAYS:
        days = [b for b in e["daily"] if b["day"]==day]
        if len({x["first_seq"] for x in days})!=1 or len({x["first_issue"] for x in days})!=1:
            raise ValueError("Incoherent regional reference")
        for d in days:
            sub = [b for b in e["blocks"] if b["day"]==day and b["region"]==d["region"]]
            if len(sub)!=48 or len({b["target"] for b in sub})!=48:
                raise ValueError("Unexpected regional denominator")
            if d["day_impact"] is None:
                continue
            for k in ("day_impact","cap_impact"):
                if not isclose(sum(b[k] for b in sub),d[k],abs_tol=1e-6):
                    raise ValueError(f"Failed daily reconciliation for {k}")
            actual = [x for b in sub for x in b["dispatch_prices"]]
            if len(actual)!=288 or not isclose(d["actual_cap"],sum(max(0,x-300) for x in actual)/12,abs_tol=1e-6):
                raise ValueError("Incomplete five-minute payout calculation")


def freeze(manifest):
    deps = [(r["filename"],r["sha256"],r["extract_sha256"]) for r in manifest if r["kind"] in native.PRICE_TABLES]
    token = key(START,END,MPC,FLOOR,deps,sha(Path(prices.__file__)),sha(PROTOCOL),sha(Path(__file__)))
    dest = CACHE / ("events-"+token+".json.gz")
    if not dest.exists():
        e = prices.analyse(START,END,*(price_rows(manifest,k) for k in ("pd","p5","prices")),mpc=MPC)
        # A sparse sequence cannot identify a true maximum, quiet control or last reversal.
        seen = {native.canonical(r["filename"]) for r in manifest}
        index = ROOT / "nemweb_urls.txt"
        if index.exists():
            missing = [(native.kind_for(n),datetime.strptime(n.split("_")[2],"%Y%m%d%H%M"))
                       for n in (s.rsplit("/",1)[-1] for s in index.read_text(encoding="utf8").splitlines())
                       if n not in seen and native.kind_for(n) in ("pd","p5") and n.count("_")==3]
            for b in e["blocks"]:
                end = datetime.fromisoformat(b["target"])
                start = end - timedelta(minutes=30)
                first = datetime.fromisoformat(b["first_issue"]) if b["first_issue"] else datetime.min
                pd_gap = any(first<t<=start for kind,t in missing if kind=="pd")
                p5_gap = any(end-timedelta(minutes=85)<=t<=end for kind,t in missing if kind=="p5")
                b.update(revision_gap=pd_gap or p5_gap, pd_gap=pd_gap,p5_gap=p5_gap)
                if b["revision_gap"]:
                    b["outcome"]="incomplete revisions"
                    for field in ("durable_washout_issue","durable_washout_product","durable_washout_seq",
                                  "washout_lead_minutes","reappearance_count","first_washout_issue"):
                        b[field]=None
                    b["washout_terminal_supported"]=False
                if pd_gap:
                    b["observed_peak_pd"]=b["peak_pd"]
                    for field in ("peak_pd","peak_seq","peak_runno","peak_issue","peak_lead_minutes"):
                        b[field]=None
        e["controls"] = controls(e["blocks"])
        check_prices(e)
        dump(dest,e)
    e = read(dest)
    check_prices(e)
    return dest, e


def selected(e):
    return [b for b in e["blocks"] if b["event_id"] or b.get("is_control")]


def compact(result):
    """Lossless full records are stored separately. Keep the interactive copy bounded."""
    for k,rows in result.items():
        if k=="revisions":
            result[k]=[r for r in rows if r.get("changed") and r.get("prospective")]
        if k in ("stacks","movements","revisions"):
            for r in result[k]:
                for field in ("before_solution","after_solution","offer_parameters","dispatch_intervals",
                              "tracker_source","bidmove_source","offer_source","reference_id","registry_status",
                              "transmission_loss_factor","distribution_loss_factor","registered_mw","owner","fuel"):
                    r.pop(field,None)
                if k=="movements":
                    for field in list(r):
                        if field.endswith("_limited") and field not in {"before_low_limited","after_low_limited"}:
                            r.pop(field)
                for field in list(r):
                    if r[field] is None or r[field]=={}:
                        del r[field]
    return result


def day_bid(args):
    day, blocks, paths, token = args
    where = CACHE / f"offers-{day}-{token}.json.gz"
    info = where.with_suffix(".meta.json")
    if info.exists() and where.exists() and sha(where)==read(info)["sha256"]:
        return read(info)
    print("Matching bids",day,len(blocks),flush=True)
    result = bids.analyse(date.fromisoformat(day),blocks,paths["offers"]+paths["bidmove"],
                          paths["pd_units"],paths["units"],registry(),mpc=MPC,floor=FLOOR)
    rows = result["movements"]
    matched = [r for r in rows if r["released"] is not None]
    if blocks and not matched:
        raise ValueError(f"{day} has no matched offers. {Counter(r['before_status'] for r in rows)} "
                         f"{Counter(r['after_status'] for r in rows)}")
    if any(len(r["dispatch_intervals"])!=6 for r in rows):
        raise ValueError("Missing five-minute unit grid")
    dump(where,result)
    meta = dict(day=day, artifact=where.name, sha256=sha(where), count={k:len(v) for k,v in result.items()},
                matches=len(matched), validated=sum(eligible(r) for r in matched),
                before=dict(Counter(r["before_status"] for r in rows)),
                after=dict(Counter(r["after_status"] for r in rows)),
                reconciliation=dict(Counter(r["bidmove"] for r in rows)))
    dump(info,meta)
    print(day,meta,flush=True)
    return meta


def eligible(r):
    return (r.get("released") is not None and r.get("bidmove")=="matched"
            and r.get("participant_match") is True and r.get("before_participant_match") is True)


def bid_jobs(manifest, e, folder):
    for day in DAYS:
        blocks = [r for r in selected(e) if r["day"]==day]
        paths = {k:[] for k in ("offers","bidmove","units","pd_units")}
        digests = []
        for row in manifest:
            k = row["kind"]
            if k in paths and day.replace("-","") in row["filename"]:
                paths[k].append(folder / row["filename"])
                digests.append((row["filename"],row["sha256"]))
        if blocks and not all(paths.values()):
            raise FileNotFoundError(f"Missing {day} archives for {[k for k,v in paths.items() if not v]}")
        token = key(day,blocks,digests,MPC,FLOOR,*(sha(p) for p in (*REGISTERS,PROTOCOL,Path(__file__),
                                                                  Path(bids.__file__),Path(sources.__file__))))
        yield day,blocks,paths,token


def dispatch_needed(e):
    return sorted({s.replace("-","").replace(" ","").replace(":","")[:12] for b in selected(e)
                   for s in b["dispatch_times"] if s>"2026-12-11 00:00:00"})


def network_paths(e,manifest,folder):
    targets = selected(e)
    anchors = {(b["region"],b["target"],b[f"{a}_seq"]) for b in targets for a in ("first","peak")}
    issues = {s for b in targets for s in b["final_p5_seqs"] if s}
    sources_pd = {r["source"] for r in e["trajectory"] if r["product"]=="PD" and r["usable"] and
                  (r["region"],r["target"],r["seq"]) in anchors}
    sources_p5 = {r["source"] for r in e["trajectory"] if r["product"]=="P5" and r["seq"] in issues}
    needed = set(dispatch_needed(e))
    inputs = {name:[] for name in ("pd","p5","dispatch","units")}
    for s in manifest:
        k,name = s["kind"],s["filename"]
        if k not in inputs:
            continue
        if k=="pd" and name not in sources_pd or k=="p5" and name not in sources_p5:
            continue
        if k=="dispatch" and name.count("_")>2 and name.split("_")[2] not in needed:
            continue
        inputs[k].append(folder/name)
    return inputs
