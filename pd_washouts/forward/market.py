"""Native six-output vectors for each independently solved AEMO demand shock."""

from collections import defaultdict
import gzip
import json
from pathlib import Path

from .. import sources
from ..fundamentals import LINKS
from ..prices import REGIONS, _nominal_pd, _number
from .feed import (
    ROOT,
    RAW,
    start,
    HALF,
    now,
    pack,
    save,
    sha,
    key,
    DAYS,
    HOLD,
    MON,
    inventory,
)

OUTPUTS = [*REGIONS, *LINKS]
# QLD and NSW local demand shocks followed by AEMO's multi-region scenarios.
IDS = [35, 33, 31, 29, 30, 32, 34, 7, 5, 3, 1, 2, 4, 6, 25, 26, 27, 28]
TABLES = {
    "pd": {"REGION_PRICES", "INTERCONNECTOR_SOLN"},
    "sens": {"PRICESENSITIVITIES", "INTERCONNECTR_SENS"},
    "dispatch": {"PRICE", "INTERCONNECTORRES"},
    "prices": {""},
}
VERSION = key(sha(Path(__file__)), sha(Path(sources.__file__)))


def extract(row):
    kind = row["kind"]
    path = ROOT / "parsed" / VERSION / (row["sha256"] + ".gz")
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    records = []
    for r in sources.rows([RAW / row["file"]], TABLES[kind]):
        uid = r.get("REGIONID") or r.get("INTERCONNECTORID")
        if uid not in OUTPUTS or r.get("INTERVENTION") != "0":
            continue
        i = OUTPUTS.index(uid)
        t = (r.get("DATETIME") or r.get("SETTLEMENTDATE")).replace("/", "-")
        if kind == "sens":
            field = "RRPEEP" if i < 2 else "MWFLOW"
            value = [_number(r.get(field + str(n))) for n in IDS]
        else:
            value = _number(r.get("RRP" if i < 2 else "MWFLOW"))
        records.append([r.get("PREDISPATCHSEQNO"), r.get("RUNNO"), t, i, value])
    save(path, gzip.compress(pack(records), compresslevel=1, mtime=0))
    return records


def actuals(series, end):
    return [
        [series.get((str(end - HALF + HALF * n / 6), i)) for n in range(1, 7)]
        for i in range(6)
    ]


def market(targets, records, log=print):
    paired, actual, conflicts = {}, {}, set()
    runs = defaultdict(lambda: defaultdict(list))
    for file in records:
        kind = file["kind"]
        if kind not in TABLES:
            continue
        seen = set()
        for seq, run, t, i, value in extract(file):
            if kind in ("dispatch", "prices"):
                k = t, i
                if k in actual and actual[k] != value:
                    actual[k] = None
                    conflicts.add(k)
                else:
                    actual[k] = value
                continue
            rk = seq, run
            seen.add(rk)
            k = rk, kind, t, i
            if k in paired and paired[k] != value:
                conflicts.add(k)
                paired[k] = None
            else:
                paired[k] = value
        for rk in seen:
            runs[rk][kind].append(file)
    data = {}
    for d in targets:
        dawn = start(d)
        ends = {j: dawn + HALF * j for j in range(1, 49)}
        result, pending = [], []
        for rk, files in sorted(runs.items()):
            seq, run = rk
            nominal = _nominal_pd(seq)
            if nominal is None or not dawn - 31 * HALF <= nominal < dawn + 48 * HALF:
                continue
            slot = int((nominal - dawn) / HALF)
            if any(len(files[k]) != 1 for k in ("pd", "sens")):
                pending.append(seq)
                continue
            pd, sens = files["pd"][0], files["sens"][0]
            issue = max(pd["issue"], sens["issue"])
            receipt = max(pd["receipt"], sens["receipt"])
            if max(receipt, issue) > str(now()):
                continue
            points = []
            for j, end in ends.items():
                if str(end - HALF) <= issue:
                    continue
                base = [paired.get((rk, "pd", str(end), i)) for i in range(6)]
                shocks = [paired.get((rk, "sens", str(end), i)) for i in range(6)]
                if None in base or any(x is None or None in x for x in shocks):
                    continue
                points.append(
                    dict(j=j, gate=str(end - HALF), z=[base, *map(list, zip(*shocks))])
                )
            expected = sum(str(end - HALF) > issue for end in ends.values())
            if expected == 0:
                continue
            if len(points) != expected:
                pending.append(seq)
                continue
            result.append(
                dict(
                    seq=seq,
                    run=run,
                    k=slot,
                    issue=issue,
                    receipt=receipt,
                    pd=pd["file"],
                    sens=sens["file"],
                    points=points,
                )
            )
        result.sort(key=lambda r: (r["issue"], r["seq"], r["run"]))
        available = {r["k"] for r in result}
        gaps = [
            k
            for k in range(-31, 47)
            if k not in available and dawn + (k + 1) * HALF <= now()
        ]
        data[d] = dict(
            runs=result,
            pending=pending,
            gaps=gaps,
            actual={j: actuals(actual, end) for j, end in ends.items()},
        )
        log(
            f"{d}: {len(result)} complete paired runs, {len(gaps)} gaps, "
            f"{sum(all(None not in y for y in x) for x in data[d]['actual'].values())} realised blocks"
        )
    return data, len(conflicts)


if __name__ == "__main__":
    dates = (*DAYS, HOLD, MON)
    days, bad = market(dates, inventory(dates, ()))
    for d, x in days.items():
        print(d, x["gaps"], x["pending"][:3], x["actual"][20])
    print("conflicts", bad)
