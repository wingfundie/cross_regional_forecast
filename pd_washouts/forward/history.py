"""Matched conventional generator stacks. Compare identical delivery periods only."""

from pathlib import Path
import csv
import gzip
import json

from .. import bids, sources
from ..prices import REGIONS, _nominal_pd
from .feed import RAW, ROOT, STACKS, DAYS, HALF, start, inventory, key, sha, save, pack

UNIT_MAP = Path(__file__).with_name("reference_units.csv")


def registry():
    """Pinned historical participant matching keys, independent of local study exports."""
    with UNIT_MAP.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    units = {row["DUID"]: row for row in rows}
    if not units or len(units) != len(rows) or any(
        not row["PARTICIPANTID"] or row["REGIONID"] not in REGIONS for row in rows
    ):
        raise ValueError("Invalid historical unit mapping")
    return units


def trackers(path, day, names, batteries, pd):
    track, power = {}, {}
    tables = sources.Selection(
        {"OFFERTRK", "UNIT_SOLUTION"}, DUID=names, BIDTYPE={"ENERGY"}
    )
    for row in sources.rows([path], tables):
        uid = row["DUID"]
        seq = row.get("PREDISPATCHSEQNO") if pd else None
        t = row.get("DATETIME" if pd else "SETTLEMENTDATE", "").replace("/", "-")
        if row["_table"] == "OFFERTRK":
            if row.get("BIDSETTLEMENTDATE", "")[:10].replace("/", "-") == day:
                bids._insert(track, (seq if pd else t, uid), row)
        elif (
            uid in batteries
            and row.get("INTERVENTION") == "0"
            and row.get("RUNNO", "1") == "1"
        ):
            value = bids._num(row.get("TOTALCLEARED"))
            k = (seq, t, uid)
            power[k] = value if power.get(k, value) == value else None
    return track, power


def build(day, files):
    paths = {r["kind"]: RAW / r["file"] for r in files}
    reg = registry()
    bats = {u for u, r in reg.items() if r["technology"] == "battery"}
    names = set(reg)
    dawn = start(day)
    ends = {dawn + j * HALF for j in range(1, 49)}
    issues = []
    offers, directions, _, moves = bids._versions(
        dawn.date(), [paths["offers"], paths["bidmove"]], names - bats, ends, issues
    )
    pd, pb = trackers(paths["pd_units"], day, names, bats, True)
    ds, db = trackers(paths["units"], day, names, bats, False)
    slots = {int((_nominal_pd(s) - dawn) / HALF): s for s, _ in pd if _nominal_pd(s)}
    units = {
        u: [r["technology"], r.get("controller"), r.get("plant"), r["REGIONID"]]
        for u, r in reg.items()
    }
    ladders, lookup, series = [], {}, {}

    def identify(offer, period, unit):
        k = (offer.header["DUID"], offer.time, period)
        if k not in lookup:
            snap = offer.snapshot(period)
            idx = len(ladders)
            ladders.append(
                [str(offer.time), snap["max_avail"], snap["prices"], snap["volumes"]]
            )
            low = bids._curve(snap, "GEN", -1000, 23200, unit)["low_limited"]
            lookup[k] = (idx, snap, low)
        return lookup[k]

    for region in REGIONS:
        region_bats = sorted(u for u in bats if reg[u]["REGIONID"] == region)
        for j, end in enumerate(sorted(ends), 1):
            period, target = 6 * j, str(end)
            final = {}
            for u, r in reg.items():
                if r["REGIONID"] != region or u in bats:
                    continue
                offer, _ = bids._tracked(
                    ds.get((target, u), []), u, "GEN", offers, directions, None
                )
                if (
                    bids._bidmove_status(moves.get((end, u, "GEN"), []), offer, period)
                    != "matched"
                ):
                    continue
                if (
                    r.get("PARTICIPANTID")
                    and offer.header.get("PARTICIPANTID") == r["PARTICIPANTID"]
                ):
                    final[u] = identify(offer, period, r)
            for k, seq in sorted(slots.items()):
                if k >= j - 1 or k < -31:
                    continue
                matched = []
                for u, (aid, after, alow) in final.items():
                    offer, _ = bids._tracked(
                        pd.get((seq, u), []), u, "GEN", offers, directions, None
                    )
                    if (
                        not offer
                        or offer.header.get("PARTICIPANTID") != reg[u]["PARTICIPANTID"]
                    ):
                        continue
                    bid, before, blow = identify(offer, period, reg[u])
                    matched.append(
                        [
                            u,
                            bid,
                            aid,
                            bids._changes(before, after)["released"],
                            alow - blow,
                        ]
                    )
                if not matched:
                    continue
                battery = [
                    [u, pb.get((seq, target, u)), db.get((None, target, u))]
                    for u in region_bats
                ]
                series[f"{region}/{j}/{k}"] = dict(
                    seq=seq,
                    units=matched,
                    battery=battery,
                    A=sum(x[3] for x in matched),
                    B=sum(x[4] for x in matched),
                    eligible=len(final),
                )
    if not series:
        raise ValueError(f"No matched MW profiles for {day}")
    return dict(
        day=day,
        units=units,
        ladders=ladders,
        series=series,
        coverage=dict(slots=len(slots), rows=len(series), invalid=len(issues)),
        published=max(x["issue"] for x in files),
        receipt=max(x["receipt"] for x in files),
    )


def history(day, records, log=print):
    files = [
        r for r in records if r["kind"] in STACKS and day.replace("-", "") in r["file"]
    ]
    if len(files) != 4 or {r["kind"] for r in files} != set(STACKS):
        raise ValueError(f"Missing or conflicting next-day stack files for {day}")
    deps = [
        Path(__file__),
        Path(bids.__file__),
        Path(sources.__file__),
        UNIT_MAP,
    ]
    token = key(files, [sha(p) for p in deps])
    path = ROOT / "profiles" / f"{day}-{token}.json.gz"
    sig = path.with_suffix(".sha256")
    if path.exists() and sig.exists() and sig.read_text() == sha(path):
        return json.loads(gzip.decompress(path.read_bytes()))
    log(f"Matching offers and trackers for {day}")
    obj = build(day, files)
    save(path, gzip.compress(pack(obj), compresslevel=3, mtime=0))
    save(sig, sha(path).encode())
    log(f"{day} coverage {obj['coverage']}")
    return obj


if __name__ == "__main__":
    records = inventory((), DAYS)
    for d in DAYS:
        history(d, records)
