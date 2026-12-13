"""Five-minute historical diagnostics. The forward inputs remain period six."""

import gzip
import json
from datetime import datetime
from math import isclose
from pathlib import Path

from .. import bids, prices, sources
from . import feed, history, supply


def _sample(records, run, cohort, period, end, half_end, actual):
    seq = run["seq"]
    levels = (300, 500, actual)
    max_shift = [0.0] * 3
    screened_shift = [0.0] * 3
    matched = screened = 0
    for unit in cohort:
        uid, participant, before_time = unit[:3]
        before = records.offers[(uid, "GEN", datetime.fromisoformat(before_time))]
        after, _ = bids._tracked(
            records.dispatch_trackers.get((end, uid), []), uid, "GEN",
            records.offers, records.candidates, None,
        )
        if not after or after.header["PARTICIPANTID"] != participant:
            continue
        moves = records.bidmove.get((end, uid, "GEN"), [])
        if bids._bidmove_status(moves, after, period) != "matched":
            continue
        matched += 1
        pd = before.snapshot(period)
        ds = after.snapshot(period)
        pd_rows = records.pd_solutions.get((seq, run["run"], half_end, uid), [])
        ds_rows = records.dispatch_solutions.get((None, "1", end, uid), [])
        pd_cap = supply.screened_limit(pd, bids._solution(pd_rows, False), 30)
        ds_cap = supply.screened_limit(ds, bids._solution(ds_rows, False), 5)
        paired = pd_cap is not None and ds_cap is not None
        screened += paired
        for index, price in enumerate(levels):
            if price is None:
                continue
            old, new = (
                min(offer["max_avail"], sum(
                    v for p, v in zip(offer["prices"], offer["volumes"]) if p < price
                ))
                for offer in (pd, ds)
            )
            max_shift[index] += new - old
            if paired:
                screened_shift[index] += min(ds_cap, new) - min(pd_cap, old)
    row = [str(end), actual, matched, screened]
    for i, price in enumerate(levels):
        row += [max_shift[i] if price is not None and matched else None,
                screened_shift[i] if price is not None and screened else None]
    return row


def _check_sixth(row, group):
    if row[2:4] != [group["matched"], group["screened"]]:
        raise ValueError(f"Native supply coverage mismatch at {row[0]}")
    by_price = {p[0]: p[3:5] for p in group["curve"]}
    for i, level in enumerate((300, 500, row[1])):
        if level is None:
            continue
        for k, expected in enumerate(by_price[level]):
            value = row[4 + i * 2 + k]
            if value != expected and (
                value is None or expected is None or not isclose(value, expected, abs_tol=1e-6)
            ):
                raise ValueError(f"Native offer shift mismatch at {row[0]} for {level}")


def _day(paths, day, run, groups, actuals):
    origin = feed.start(day)
    names = {u[0] for group in groups.values() for u in group["units"]}
    periods = range(1, 289)
    ends = {origin + i * bids.FIVE_MINUTES for i in periods}
    records = supply._evidence(paths, day, names, run, ends)
    result = {}
    for key, group in groups.items():
        region, j = key.split("/")
        if run["seq"] != group["seq"]:
            raise ValueError(f"Historical PD sequence mismatch for {day} {key}")
        prices_5m = actuals.get(j)
        native = prices_5m[prices.REGIONS.index(region)] if prices_5m else [None] * 6
        final = int(j) * 6
        half_end = origin + final * bids.FIVE_MINUTES
        rows = []
        for period in range(final - 5, final + 1):
            end = origin + period * bids.FIVE_MINUTES
            rows.append(_sample(
                records, run, group["units"], period, end, half_end, native[period - final + 5]
            ))
        _check_sixth(rows[-1], group)
        result[key] = rows
    return result


def build_native(data, groups, *, raw=feed.RAW, cache=feed.ROOT / "supply"):
    """Six historical rows for each conventional cohort returned by build_supply."""
    deps = [supply, bids, prices, sources, feed, history]
    digests = [feed.sha(Path(m.__file__)) for m in deps] + [feed.sha(Path(__file__))]
    output = {}
    for day in data["refs"]:
        seq = next(iter(groups[day].values()))["seq"]
        run, = (r for r in data["days"][day]["runs"] if r["seq"] == seq)
        actuals = data["days"][day]["actual"]
        files = [r for r in data["sources"] if r["kind"] in feed.STACKS
                 and day.replace("-", "") in r["file"]]
        paths = {r["kind"]: raw / r["file"] for r in files}
        for r in files:
            source = paths[r["kind"]]
            if source.name != r["file"] or feed.sha(source) != r["sha256"]:
                raise ValueError(f"Invalid raw stack source {source}")
        if cache is not None:
            token = feed.key(digests, files, run, groups[day], actuals)
            path = cache / f"native-{day}-{token}.gz"
            sig = path.with_suffix(".sha256")
            if path.exists() and sig.exists() and sig.read_text() == feed.sha(path):
                output[day] = json.loads(gzip.decompress(path.read_bytes()))
                continue
        output[day] = _day(paths, day, run, groups[day], actuals)
        if cache is not None:
            blob = gzip.compress(feed.pack(output[day]), compresslevel=3, mtime=0)
            if sum(f.stat().st_size for f in cache.glob("*")) + len(blob) + 64 <= 15_000_000:
                feed.save(path, blob)
                feed.save(sig, feed.sha(path).encode())
    return output
