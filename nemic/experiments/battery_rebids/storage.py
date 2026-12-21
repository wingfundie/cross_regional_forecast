"""Size accounting also charges the full size of existing archives used read-only."""
from __future__ import annotations
import sys
from pathlib import Path
from .common import DATA,STATE,HERE,REPORT,ROOT,LIMIT,guard,usage,read,dump,sha,utc

DELIVERY = ROOT / "outputs/battery-rebids-20261221-090734"
WORKBOOK = DELIVERY / "Battery_rebidding.xlsx"

def borrowed():
    other={}
    for p in (STATE/"sources").glob("*.json"):
        r=read(p)
        src=ROOT/r["path"]
        if not src.is_relative_to(DATA):
            other[src]=int(r["bytes"])
    for p in (STATE/"generic").glob("*.json"):
        r=read(p)
        if r["mode"]=="local":other[ROOT/r["local_path"]]=int(r["bytes"])
    return other

def measure(reserve=0,stage="inclusive",verify=False):
    # Total referenced data footprint, including full pre-existing files read
    # without copying. Streaming responses are held in RAM and never spooled.
    used=guard(stage=stage)
    local=borrowed()
    if verify:
        for p,n in local.items():
            if p.stat().st_size!=n:raise ValueError(("borrowed file changed",str(p)))
    check=ROOT/"tests/test_battery_rebids.py"
    source_size=check.stat().st_size if check.exists() else 0
    peaks=list(STATE.glob("peak_*.json"))
    observed=max([used]+[read(p)["bytes"] for p in peaks])
    output_size=sum(p.stat().st_size for p in DELIVERY.glob("**/*") if p.is_file())
    extra=sum(local.values())+source_size+output_size
    high_water=observed+extra
    note=dict(utc=utc(),stage=stage,bytes_in_task_roots=used,local_inputs=len(local),local_input_bytes=sum(local.values()),
              test_bytes=source_size,workbook_folder_bytes=output_size,bytes=used+extra,observed_peak_including_all_borrowed=high_water,
              budget=LIMIT,headroom=LIMIT-high_water,reserve=reserve)
    if high_water+reserve>LIMIT:raise RuntimeError(("insufficient inclusive headroom",note))
    dump(STATE/"inclusive_usage.json",note)
    return note

if __name__=="__main__":print(measure(verify=True))
