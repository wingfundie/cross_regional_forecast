"""Local-only research paths, evidence hashes, and a decimal 5 GB ceiling."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
import os
import threading

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT / "data/battery_rebids_v1"
REPORT = ROOT / "reports/battery_rebids_v1"
EVIDENCE = REPORT / "evidence"
RAW = DATA / "source"
STATE = DATA / "state"
DAILY = DATA / "daily"
LIMIT = 5_000_000_000
START = date(2026,7,1)
SPLIT = date(2026,10,1)
END = date(2026,12,20)
MONTHS = [f"2026{m:02}" for m in range(7,12)]
LOCK = threading.RLock()
SERVICES = [s+t for s in ("RAISE","LOWER") for t in ("REG","1SEC","6SEC","60SEC","5MIN")]

def dates(start=START,end=END):
    return [start+timedelta(days=n) for n in range((end-start).days+1)]

def sha(p):
    if isinstance(p, bytes):
        return hashlib.sha256(p).hexdigest()
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def read(p,default=None):
    if not p.exists():
        return default
    return json.loads(p.read_text("utf-8"))

def dump(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,default=str,indent=2,allow_nan=False),encoding="utf-8")
    tmp.replace(p)

def usage():
    # Streamed CSVs and in-memory solver matrices never spill to a temp database.
    def walk(p):
        total = 0
        if not p.exists():
            return 0
        with os.scandir(p) as items:
            for item in items:
                try:
                    total += walk(Path(item.path)) if item.is_dir() else item.stat().st_size
                except FileNotFoundError:
                    pass  # a concurrent atomic rename
        return total
    return {str(p.relative_to(ROOT).as_posix()):walk(p) for p in (DATA,REPORT,HERE)}

def guard(reserve=0,stage="check"):
    with LOCK:
        snapshot = usage()
        used = sum(snapshot.values())
        if used + reserve > LIMIT:
            raise RuntimeError(f"5 GB limit: {used} + {reserve} bytes at {stage}")
        ledger = STATE/"storage.json"
        prev = read(ledger,{})
        # Keep separate ledgers for processes that can overlap during acquisition.
        run = STATE/f"peak_{os.getpid()}.json"
        if read(run,{}).get("bytes",-1)<used:
            dump(run,dict(bytes=used,stage=stage,at=utc(),paths=snapshot))
        if prev.get("bytes",-1)<used:
            dump(ledger,dict(bytes=used,stage=stage,at=utc(),paths=snapshot))
        return used

def code_hash(*modules):
    return sha(b"\0".join((HERE/(name+".py")).read_bytes() for name in modules))
