"""One entry point for this fixed study, including a data-free report rebuild."""
from __future__ import annotations
import argparse
import contextlib
import os
import sys
import subprocess
from .common import DATA, STATE, REPORT, ROOT, HERE, sha, read, dump, utc
from .runner import own
from .storage import measure

PREFIX="nemic.experiments.battery_rebids."
READ=["acquire","native","context","vintages","support","checksources"]
COMPUTE=["runner dispatch","isdispatch","network offline","runner offers","carry","opportunity",
         "energy","certify","bounds","effective","joint grid=32","joint grid=64","joint grid=128",
         "features","freeze resample cadence","profiles","strategy","cadence","changes","communities",
         "replay","controls","economics","transfer","adaptive","deferral","p5_complete offline","extensions",
         "quality --verify","hypotheses","diagnostics","shapes","forward","uncertainty","crossing","release",
         "scan_sources offline","measured","trailing","respond","limits","outputs"]
PUBLISH=["figures","catalog","report","validate"]
PLAN={"all":READ+[k.removesuffix(" offline") for k in COMPUTE]+["workbook"]+PUBLISH,
      "analyse":COMPUTE+["workbook"]+PUBLISH,"report":PUBLISH,"workbook":["workbook"]+PUBLISH,
      "verify":["validate --check"],"audit":["quality --verify","release","scan_sources offline","measured","trailing","respond","limits","validate --check"]}

@contextlib.contextmanager
def bidmove_input(stage):
    """Use a verified alias of the 10 October member only if no legacy copy exists."""
    original=ROOT/"rebid_mistress/data/raw/bidmove.zip"
    if stage!="runner offers" or original.exists():
        yield
        return
    from .acquire import path,meta
    key="verified_20261010"
    item=path(key)
    if not item.is_file() or sha(item)!=read(meta(key))["sha256"]:raise ValueError("missing 10 October verification member")
    original.parent.mkdir(exist_ok=True,parents=True)
    original.hardlink_to(item)
    try:yield
    finally:
        if original.exists() and original.samefile(item):original.unlink()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=PLAN,nargs="?",default="verify")
    parser.add_argument("--from-stage",help="Resume at an exact stage, including its arguments")
    parser.add_argument("--list",action="store_true",help="Print stages without running")
    args=parser.parse_args()
    stages=PLAN[args.mode]
    if args.from_stage:stages=stages[stages.index(args.from_stage):]
    if args.list:
        print("\n".join(stages))
        return
    env={**os.environ,"PYTHONUTF8":"1","OMP_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"1",
         "MKL_NUM_THREADS":"1","POLARS_MAX_THREADS":"3"}
    with own("pipeline"):
        note=dict(mode=args.mode,protocol=sha(HERE/"protocol.json"),at=utc(),stages=stages,completed=[])
        log=STATE/("pipeline_"+args.mode+".json")
        for k in stages:
            note["active"]=k
            dump(log,note)
            print("Stage",k,flush=True)
            measure(stage=k+" start")
            with bidmove_input(k):
                subprocess.run([sys.executable,"-u","-m",PREFIX+k.split()[0],*k.split()[1:]],cwd=ROOT,env=env,check=True)
            usage=measure(stage=k+" end")
            note["completed"].append(dict(key=k,at=utc(),bytes=usage["bytes"]))
            note["active"]=None
            dump(log,note)

if __name__=="__main__":main()
