"""Coordinator for the fixed first window. Run from the repository root."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import traceback

from . import native, stages, prices, bids, fundamentals, sources
from .native import CACHE, ROOT, OUT, START, END, dump, read, sha, key, canonical
from .stages import DAYS, freeze, selected, bid_jobs, day_bid, dispatch_needed

STATUS = ROOT / "status.json"
INVENTORY = ROOT / "inventory.json"
URLS = ROOT / "nemweb_urls.txt"


@contextmanager
def ownership():
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/"run.lock").open("a+b") as f:
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def state(stage,**detail):
    record = dict(stage=stage,pid=os.getpid(),utc=datetime.now(timezone.utc).isoformat(),
                  start=str(START),end=str(END),**detail)
    dump(STATUS,record)
    with (ROOT/"events.jsonl").open("a",encoding="utf8") as f:
        import json
        f.write(json.dumps(record)+"\n")
    print(stage,detail,flush=True)


def refresh(folder):
    files = native.scan(folder)
    prior = {r["filename"]:r for r in read(INVENTORY)} if INVENTORY.exists() else {}
    code = key(sha(Path(native.__file__)),sha(Path(sources.__file__)))
    manifest = []
    locs = {u.rsplit("/",1)[-1]:u for u in URLS.read_text(encoding="utf8").splitlines()} if URLS.exists() else {}
    for name,(k,p) in files.items():
        old = prior.get(name)
        digest = sha(p)
        if old and old["sha256"]==digest and old.get("parser_key")==code:
            manifest.append(old)
            continue
        loc = "ARCHIVE" if k in ("p5","dispatch") and name.count("_")==2 else "CURRENT"
        url = locs.get(canonical(name),f"https://nemweb.com.au/Reports/{loc}/{sources._PRODUCTS[k].directory}/{canonical(name)}")
        stat = p.stat()
        row = dict(kind=k,filename=name,source=url,status="local ZIP",parser_key=code,bytes=stat.st_size,
                   sha256=digest,historical_receipt_time=None,
                   local_modified_utc=datetime.fromtimestamp(stat.st_mtime,timezone.utc).isoformat())
        if k in native.PRICE_TABLES:
            path = native.extract(p,k,digest)
            rows = read(path)
            stamps = [r["_issued"] for r in rows if r["_issued"]]
            row.update(extract=path.name,extract_sha256=sha(path),rows=len(rows),
                       coverage_count=len({r["_member"] for r in rows}),
                       coverage_start=min(stamps,default=None),coverage_end=max(stamps,default=None))
        manifest.append(row)
    dump(INVENTORY,manifest)
    return manifest


def missing(manifest,dispatch=None):
    if not URLS.is_file() or not URLS.stat().st_size:
        raise ValueError("A nonempty NEMWEB source index is required")
    expected = [s.rsplit("/",1)[-1] for s in URLS.read_text(encoding="utf8").splitlines()]
    seen = {canonical(r["filename"]) for r in manifest}
    absent = []
    for name in expected:
        kind = native.kind_for(name)
        if not kind or name in seen:
            continue
        if kind=="dispatch" and name.count("_")>2 and (dispatch is None or name.split("_")[2] not in dispatch):
            continue
        absent.append(name)
    return absent


def run(args):
    folder = args.folder
    if args.stage=="status":
        print(read(STATUS) if STATUS.exists() else "No previous run")
        return
    if args.stage=="report":
        from .publish import publish
        publish()
        return
    if args.stage=="finish":
        manifest=read(INVENTORY)
        record=read(ROOT/"ledger.json")
        ledger=CACHE/record["name"]
        if sha(ledger)!=record["sha256"]:
            raise ValueError("Frozen ledger integrity failure")
        path,e=freeze(manifest)
        if path!=ledger or sha(path)!=record["sha256"]:
            raise ValueError("Price dependencies changed. Rebuild the event ledger first.")
        receipt=read(ROOT/"bid_outputs.json")
        expected=[f"offers-{d}-{token}.json.gz" for d,_,_,token in bid_jobs(manifest,e,folder)]
        if receipt["ledger_sha256"]!=record["sha256"] or [r["artifact"] for r in receipt["days"]]!=expected:
            raise ValueError("Offer history incomplete or stale")
        gaps=missing(manifest,dispatch_needed(e))
        if gaps!=read(ROOT/"missing.json") or (gaps and not args.allow_partial):
            raise ValueError("Missing sources or changed source index")
        for r in manifest:
            if sha(folder/r["filename"])!=r["sha256"]:
                raise ValueError("Changed source "+r["filename"])
        for item in receipt["days"]:
            if sha(CACHE/item["artifact"])!=item["sha256"]:
                raise ValueError("Changed offers "+item["day"])
        finish(folder,manifest,ledger,e)
        return
    state("source_audit")
    manifest = refresh(folder)
    gaps = missing(manifest)
    state("price_audit",counts=dict(Counter(r["kind"] for r in manifest)),missing=len(gaps))
    dump(ROOT/"missing.json",gaps)
    if gaps and (not args.allow_partial or any(native.kind_for(n) not in ("pd","p5") for n in gaps)):
        state("awaiting_sources",missing=dict(Counter(native.kind_for(s) for s in gaps)))
        return
    ledger, e = freeze(manifest)
    counts = dict(Counter(r["day"] for r in selected(e)))
    if any(d["n_dispatch"]!=288 or d["n_pd"]!=48 or (not args.allow_partial and d["n_p5"]!=288) for d in e["daily"]):
        raise ValueError("Incomplete matched price history")
    state("prices_frozen",ledger=ledger.name,sha256=sha(ledger),selected=counts,
          marked=sum(bool(r["event_id"]) for r in e["blocks"]),pairs=len(e["controls"]))
    dump(ROOT/"ledger.json",dict(name=ledger.name,sha256=sha(ledger)))
    needed = dispatch_needed(e)
    gaps = missing(manifest,needed)
    dump(ROOT/"missing.json",gaps)
    if args.stage=="prices":
        return
    jobs = list(bid_jobs(manifest,e,folder))
    outputs = []
    state("matching_offers",remaining_network_files=len(gaps))
    if args.workers==1:
        for job in jobs:
            outputs.append(day_bid(job))
            state("matching_offers",days_done=[m["day"] for m in outputs])
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for result in pool.map(day_bid,jobs):
                outputs.append(result)
                state("matching_offers",days_done=[m["day"] for m in outputs])
    dump(ROOT/"bid_outputs.json",dict(ledger_sha256=sha(ledger),days=outputs))
    state("offers_checked",matches=sum(r["validated"] for r in outputs),remaining_network_files=len(gaps))
    if args.stage=="bids" or (gaps and not args.allow_partial):
        return
    finish(folder,manifest,ledger,e)


def finish(folder,manifest,ledger,e):
    state("fundamentals")
    inputs = stages.network_paths(e,manifest,folder)
    inputs["prices"]=[folder/r["filename"] for r in manifest if r["kind"]=="prices"]
    token = key(sha(ledger),sha(Path(__file__).with_name("network.py")),sha(Path(fundamentals.__file__)),sha(Path(stages.__file__)),sha(Path(sources.__file__)),
                [(r["filename"],r["sha256"]) for r in manifest],stages.registry())
    result = CACHE / f"network-{token}.json.gz"
    if not result.exists():
        from .network import bridges
        dump(result,bridges(e,inputs))
    dump(ROOT/"network.json",dict(name=result.name,sha256=sha(result),ledger_sha256=sha(ledger)))
    state("reporting")
    from .publish import publish
    publish()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=["prices","bids","all","finish","report","status"],default="all")
    p.add_argument("--folder",type=Path,default=Path.home()/"Downloads")
    p.add_argument("--workers",type=int,choices=[1,2,3],default=1)
    p.add_argument("--allow-partial",action="store_true",help="Permit revision gaps only. First PD and realised denominators must be complete.")
    args = p.parse_args()
    if args.stage=="status":
        run(args)
        return
    with ownership():
        try:
            run(args)
        except Exception as exc:
            state("failed",detail=str(exc))
            raise


if __name__=="__main__":
    main()
