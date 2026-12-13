"""Matched offers at each price for one lead, with a separate physical screen."""

import gzip
import json
from collections import defaultdict
from datetime import datetime
from math import isclose
from pathlib import Path

from .. import bids, prices, sources
from . import feed, history


class Stack:
    """A signed offer curve. Generation clears below p, load bids at or above p."""

    def __init__(self):
        self.steps = defaultdict(float)
        self.initial = 0.0

    def add(self, offer, *, limit=None, sign=1, load=False):
        remaining = offer["max_avail"]
        if limit is not None:
            remaining = min(remaining, limit)
        bands = sorted(zip(offer["prices"], offer["volumes"]), reverse=load)
        at_strike = 0.0
        for price, volume in bands:
            mw = min(remaining, volume)
            if not mw:
                continue
            remaining -= mw
            self.steps[price] += sign * mw
            if load:
                self.initial -= sign * mw
                if price >= 300:
                    at_strike -= sign * mw
            elif price < 300:
                at_strike += sign * mw
        return at_strike

    def below(self, levels):
        mw = self.initial
        for level in levels:
            yield mw
            mw += self.steps.get(level, 0)


def screened_limit(offer, state, minutes):
    """Diagnostic upper limit with raise regulation and overlapping contingencies."""
    if state is None:
        return None
    start = state["initial_mw"]
    rate = state["ramp_up_mw_hour"]
    available = state["availability"]
    reserve = state["fcas_mw"]
    reg = reserve.get("RAISEREG")
    fast = [reserve.get("RAISE" + speed) for speed in ("1SEC", "6SEC", "60SEC", "5MIN")]
    constraints = (rate, available, reg, *fast)
    if start is None or any(v is None or v < 0 for v in constraints):
        return None
    # The products overlap in time. Summing them would reserve the same MW repeatedly.
    ceiling = min(offer["max_avail"], available) - reg - max(fast)
    ramp = start + rate * minutes / 60 - reg
    return max(0, min(ceiling, ramp))


def _evidence(paths, day, names, run, ends):
    runs = {(run["seq"], run["run"], end) for end in ends}
    pd, pd_sol = bids._market_rows(day, [paths["pd_units"]], names, ends, runs)
    ds, ds_sol = bids._market_rows(day, [paths["units"]], names, ends)
    times = {
        record["BIDOFFERDATE"]
        for table in (pd, ds) for rows in table.values() for record in rows
        if record.get("BIDOFFERDATE")
    }
    offers, candidates, times_by_unit, moves = bids._versions(
        feed.start(day).date(), [paths["offers"], paths["bidmove"]], names,
        ends, [], offer_times=times,
    )
    return bids.Evidence(offers, candidates, times_by_unit, moves, pd, pd_sol, ds, ds_sol)


def _battery_pair(evidence, tracker, unit, end, period, cutoff, dispatch):
    """An undirected tracker must identify one complete two-sided offer."""
    if len(tracker) != 1:
        return None
    stamp = bids._date_time(tracker[0].get("BIDOFFERDATE"))
    changed = bids._date_time(tracker[0].get("LASTCHANGED"))
    if not stamp or not changed or stamp > min(changed, cutoff):
        return None
    uid = unit["DUID"]
    if evidence.candidates.get((uid, stamp)) != {"GEN", "LOAD"}:
        return None
    pair = []
    for side in ("GEN", "LOAD"):
        offer = evidence.offers.get((uid, side, stamp))
        if not offer or offer.header.get("PARTICIPANTID") != unit["PARTICIPANTID"]:
            return None
        if dispatch:
            records = evidence.bidmove.get((end, uid, side), [])
            if bids._bidmove_status(records, offer, period) != "matched":
                return None
        pair.append(offer.snapshot(period))
    return pair


def _generator(evidence, tracker, unit, ladder, end, period, cutoff, dispatch):
    uid = unit["DUID"]
    offer, status = bids._tracked(
        tracker, uid, "GEN", evidence.offers, evidence.candidates, None
    )
    if dispatch:
        records = evidence.bidmove.get((end, uid, "GEN"), [])
        status = bids._bidmove_status(records, offer, period)
    if status != "matched" or offer.time > cutoff:
        raise ValueError(f"Unverified {uid} offer at {end} ({status})")
    snap = offer.snapshot(period)
    native = [str(offer.time), snap["max_avail"], snap["prices"], snap["volumes"]]
    if native != ladder or offer.header.get("PARTICIPANTID") != unit["PARTICIPANTID"]:
        raise ValueError(f"Offer or participant mismatch for {uid} at {end}")
    return snap, offer.header.get("REBIDEXPLANATION") or None


def _interval(evidence, reg, profile, ladders, run, end, j, region, marks):
    seq = run["seq"]
    period = j * 6
    issue = datetime.fromisoformat(run["issue"])
    before, after, screened, battery = Stack(), Stack(), Stack(), Stack()
    units, batteries = [], []
    for uid, bi, ai, a, b in profile["units"]:
        unit = reg[uid]
        old, new = ladders[bi], ladders[ai]
        initial, _ = _generator(
            evidence, evidence.pd_trackers.get((seq, uid), []), unit,
            old, end, period, issue, False,
        )
        final, reason = _generator(
            evidence, evidence.dispatch_trackers.get((end, uid), []), unit,
            new, end, period, end, True,
        )
        moved = after.add(final) - before.add(initial)
        if not (isclose(moved, b, abs_tol=1e-6) and
                isclose(bids._changes(initial, final)["released"], a, abs_tol=1e-6)):
            raise ValueError(f"MW mismatch for {uid} at {end}")
        pd_rows = evidence.pd_solutions.get((seq, run["run"], end, uid), [])
        ds_rows = evidence.dispatch_solutions.get((None, "1", end, uid), [])
        pd_limit = screened_limit(initial, bids._solution(pd_rows, False), 30)
        ds_limit = screened_limit(final, bids._solution(ds_rows, False), 5)
        physical = None
        if pd_limit is not None and ds_limit is not None:
            physical = screened.add(initial, limit=pd_limit, sign=-1)
            physical += screened.add(final, limit=ds_limit)
        units.append([uid, unit["PARTICIPANTID"], old[0], new[0], reason, a, b,
                      new[1] - old[1], bi, ai, physical])

    for uid, pd_clear, ds_clear in profile["battery"]:
        old = _battery_pair(
            evidence, evidence.pd_trackers.get((seq, uid), []), reg[uid],
            end, period, issue, False,
        )
        new = _battery_pair(
            evidence, evidence.dispatch_trackers.get((end, uid), []), reg[uid],
            end, period, end, True,
        )
        delta = None
        if old is not None and new is not None:
            delta = sum(
                battery.add(leg, sign=sign, load=load)
                for sign, pair in ((-1, old), (1, new))
                for load, leg in zip((False, True), pair)
            )
        batteries.append([uid, pd_clear, ds_clear, delta])

    checked = sum(row[-1] is not None for row in units)
    paired = sum(row[-1] is not None for row in batteries)
    stacks = before, after, screened, battery
    levels = sorted(set(marks).union(*(s.steps for s in stacks)))
    curve = [
        [p, x, y, y - x, phys if checked else None, net if paired else None]
        for p, x, y, phys, net in zip(levels, *(s.below(levels) for s in stacks))
    ]
    if not isclose(next(r[3] for r in curve if r[0] == 300), profile["B"], abs_tol=1e-6):
        raise ValueError(f"Regional delta mismatch for {region} at {end}")
    registered = sum(
        u["REGIONID"] == region and u["technology"] != "battery" for u in reg.values()
    )
    return dict(
        seq=seq, issue=run["issue"], curve=curve, units=units, battery=batteries,
        matched=len(units), screened=checked, eligible=profile["eligible"],
        registered=registered, bduTotal=len(batteries), bduMatched=paired,
    )


def _day(paths, day, run, data):
    reg = history.registry()
    historical = data["history"][day]
    ends = {p["j"]: feed.start(day) + p["j"] * feed.HALF for p in run["points"]}
    records = _evidence(paths, day, set(reg), run, set(ends.values()))
    results = {}
    for point in run["points"]:
        j = point["j"]
        actual = data["days"][day]["actual"].get(str(j))
        for i, region in enumerate(prices.REGIONS):
            identifier = f"{region}/{j}"
            profile = historical["series"][f"{identifier}/{run['k']}"]
            if profile["seq"] != run["seq"] or not profile["units"]:
                raise ValueError(f"Missing matched offers at {day} {identifier}")
            marks = {*data["limits"], 0, 100, 300, 500, 1000, 5000, 10000, point["z"][0][i]}
            if actual:
                marks.update(p for p in actual[i] if p is not None)
            results[identifier] = _interval(
                records, reg, profile, historical["ladders"], run, ends[j], j, region, marks
            )
    return results


def build_supply(data, *, raw=feed.RAW, cache=feed.ROOT / "supply"):
    """Return each reference day's historical offer curves at the latest target lead."""
    k = data["days"][data["target"]]["runs"][-1]["k"]
    modules = (bids, prices, sources, history, feed)
    digests = [feed.sha(Path(m.__file__)) for m in modules]
    digests.extend([feed.sha(Path(__file__)), feed.sha(history.UNIT_MAP)])
    result = {}
    for day in data["refs"]:
        matches = [r for r in data["days"][day]["runs"] if r["k"] == k]
        if len(matches) != 1:
            raise ValueError(f"Expected one historical paired run for {day} at lead {k}")
        run = matches[0]
        files = [r for r in data["sources"] if r["kind"] in feed.STACKS
                 and day.replace("-", "") in r["file"]]
        paths = {r["kind"]: raw / r["file"] for r in files}
        if len(files) != len(feed.STACKS) or set(paths) != set(feed.STACKS):
            raise ValueError(f"Missing or conflicting raw stack inputs for {day}")
        for record in files:
            path = paths[record["kind"]]
            if path.name != record["file"] or feed.sha(path) != record["sha256"]:
                raise ValueError(f"Invalid raw stack source {path}")
        if cache is not None:
            token = feed.key(digests, files, run, data["history"][day],
                             data["days"][day]["actual"], data["limits"])
            path = cache / f"{day}-{token}.gz"
            sig = path.with_suffix(".sha256")
            if path.exists() and sig.exists() and sig.read_text() == feed.sha(path):
                result[day] = json.loads(gzip.decompress(path.read_bytes()))
                continue
        result[day] = _day(paths, day, run, data)
        if cache is not None:
            blob = gzip.compress(feed.pack(result[day]), compresslevel=3, mtime=0)
            if sum(f.stat().st_size for f in cache.glob("*")) + len(blob) + 64 <= 15_000_000:
                feed.save(path, blob)
                feed.save(sig, feed.sha(path).encode())
    return result
