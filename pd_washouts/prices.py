"""Construct matched PD, P5 and dispatch price evidence for NEM trading days."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite
from statistics import fmean


REGIONS = ("QLD1", "NSW1")
FIVE = timedelta(minutes=5)
HALF = timedelta(minutes=30)
DAY = timedelta(days=1)
NEM = timezone(timedelta(hours=10))
STRIKE = 300.0


@dataclass(frozen=True)
class Observation:
    region: str
    delivery: datetime
    target: datetime
    product: str
    seq: str
    run: str
    intervention: str
    price: float | None
    issue: datetime | None
    nominal: datetime | None
    changed: datetime | None
    source: str
    member: str
    version: str
    apc: str
    suspended: str


def _time(value):
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("/", "-"))
    except (ValueError, TypeError):
        return None
    if stamp.tzinfo is not None:
        return stamp.astimezone(NEM).replace(tzinfo=None)
    return stamp


def _stamp(value):
    return value.isoformat(" ", timespec="seconds") if value is not None else None


def _number(value):
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return number if isfinite(number) else None


def _nominal_pd(seq):
    if len(seq) == 10 and seq.isascii() and seq.isdigit():
        slot = int(seq[-2:])
        if 1 <= slot <= 48:
            try:
                return datetime.strptime(seq[:8], "%Y%m%d") + timedelta(hours=4) + (slot - 1) * HALF
            except ValueError:
                return None
    return None


def _flag(value):
    flag = str(value or "0").strip()
    number = _number(flag)
    return str(int(number)) if number is not None and number.is_integer() else flag


def _parse(product, rows, targets, parents, counts):
    for row in rows:
        region = row.get("REGIONID")
        if region not in REGIONS:
            continue
        table = row.get("_table")
        report = row.get("_report")
        if product == "PD":
            if table not in (None, "REGION_PRICES", "REGIONPRICE"):
                continue
            delivery = _time(row.get("DATETIME"))
            if delivery not in targets:
                continue
            target = delivery
            seq = str(row.get("PREDISPATCHSEQNO") or "").strip()
            nominal = _nominal_pd(seq)
        elif product == "P5":
            if table not in (None, "REGIONSOLUTION", "REGION_PRICE", "REGIONPRICE"):
                continue
            delivery = _time(row.get("INTERVAL_DATETIME"))
            if delivery not in parents:
                continue
            target = parents[delivery]
            nominal = _time(row.get("RUN_DATETIME"))
            seq = _stamp(nominal) or ""
        else:
            if table not in (None, "", "PRICE", "REGIONPRICE", "REGION_PRICES"):
                continue
            if table == "" and report not in (None, "DREGION"):
                continue
            delivery = _time(row.get("SETTLEMENTDATE"))
            if delivery not in parents:
                continue
            target = parents[delivery]
            nominal = None
            seq = str(row.get("DISPATCHINTERVAL") or _stamp(delivery))
        price = _number(row.get("RRP"))
        if price is None:
            counts[(product, "missing_price")] += 1
        yield Observation(
            region, delivery, target, product, seq, _flag(row.get("RUNNO") or "1"),
            _flag(row.get("INTERVENTION")), price, _time(row.get("_issued")), nominal,
            _time(row.get("LASTCHANGED")), str(row.get("_source") or ""),
            str(row.get("_member") or ""), str(row.get("_version") or ""),
            _flag(row.get("APCFLAG")), _flag(row.get("MARKETSUSPENDEDFLAG")),
        )


def _observation_order(row):
    return (row.issue or datetime.max, row.nominal or datetime.max, row.seq, row.run)


def _forecast_problem(row):
    if not row.seq or row.product == "P5" and row.nominal is None:
        return "missing_run"
    if row.issue is None:
        return "unverified_publication"
    if row.changed is not None and row.issue < row.changed:
        return "publication_precedes_revision"
    if row.issue >= row.delivery:
        return "published_at_or_after_delivery"
    if row.product == "PD" and row.nominal is not None and row.nominal >= row.delivery:
        return "run_at_or_after_delivery"
    if row.product == "P5" and row.nominal > row.delivery:
        return "run_after_delivery"
    return None


def _native_observations(inputs, targets, parents):
    grouped = defaultdict(list)
    counts = Counter()
    for product, rows in inputs.items():
        for row in _parse(product, rows, targets, parents, counts):
            # Dispatch products disagree on whether DISPATCHINTERVAL is included.
            native_key = "" if product == "DISPATCH" else row.seq
            grouped[(product, row.region, row.delivery, native_key, row.run, row.intervention)].append(row)

    trajectory = []
    usable = defaultdict(list)
    flags = defaultdict(set)
    for key, duplicates in grouped.items():
        choices = defaultdict(list)
        for row in duplicates:
            choices[(row.price, row.apc, row.suspended)].append(row)
        conflict = len(choices) > 1
        for identical in choices.values():
            row = min(identical, key=lambda item: (
                item.product != "DISPATCH" and _forecast_problem(item) is not None,
                *_observation_order(item), item.source, item.member, item.version,
            ))
            after_start = row.issue is not None and row.issue > row.target - HALF
            problem = _forecast_problem(row) if row.product != "DISPATCH" else None
            if row.intervention != "0":
                problem = "intervention"
            elif conflict:
                problem = "conflicting_native_key"
            elif row.price is None:
                problem = "missing_price"
            block = (row.region, row.target)
            if conflict:
                flags[block].add("conflict")
            if row.intervention != "0":
                flags[block].add("intervention")
            if row.apc not in ("", "0"):
                flags[block].add("administered_price")
            if row.suspended not in ("", "0"):
                flags[block].add("market_suspended")
            if row.product != "DISPATCH" and after_start:
                flags[block].add("forecast_published_after_block_start")
            if problem and problem != "missing_price":
                counts[(row.product, problem)] += 1
            if problem is None:
                usable[(row.product, *block)].append(row)
            trajectory.append({
                "region": row.region, "target": _stamp(row.target), "delivery": _stamp(row.delivery),
                "product": row.product, "seq": row.seq, "runno": row.run, "issue": _stamp(row.issue),
                "nominal_issue": _stamp(row.nominal), "lastchanged": _stamp(row.changed),
                "price": row.price, "source": row.source, "member": row.member,
                "version": row.version, "intervention": row.intervention,
                "apc": row.apc, "suspended": row.suspended, "conflict": conflict,
                "excluded": problem, "usable": problem is None, "after_block_start": after_start,
                "duplicates": len(identical) - 1,
                "lead_minutes": ((row.delivery - row.issue).total_seconds() / 60
                                 if row.issue is not None and row.product != "DISPATCH" else None),
            })
    trajectory.sort(key=lambda row: (row["target"], row["region"], row["issue"] or "",
                                     row["product"], row["delivery"], row["seq"], row["runno"]))
    return usable, flags, trajectory, counts


def _run_grid(rows):
    runs = defaultdict(dict)
    for row in rows:
        runs[(row.seq, row.run)][(row.region, row.delivery)] = row
    return runs


def _coherent_run(runs, regions, targets, cutoff, first=False):
    required = {(region, delivery) for region in regions for delivery in targets}
    candidates = []
    for (seq, run), observations in runs.items():
        if required <= observations.keys():
            issue = max(observations[key].issue for key in required)
            if issue <= cutoff:
                candidates.append((issue, seq, run, observations))
    if not candidates:
        return None, None, None, {}
    return (min if first else max)(candidates, key=lambda candidate: candidate[:3])


def _payout(prices, intervals_per_hour):
    return sum(max(0.0, price - STRIKE) for price in prices) / intervals_per_hour


def _complete_actuals(rows, deliveries):
    by_delivery = defaultdict(list)
    for row in rows:
        by_delivery[row.delivery].append(row)
    selected = []
    conflict = False
    for delivery in deliveries:
        candidates = by_delivery[delivery]
        if len({(row.price, row.apc, row.suspended) for row in candidates}) > 1:
            conflict = True
            selected.append(None)
        else:
            selected.append(min(candidates, key=_observation_order, default=None))
    return selected, conflict


def _max_streak(rows, threshold, inclusive):
    predicate = (lambda price: price >= threshold) if inclusive else (lambda price: price > threshold)
    longest = current = 0
    previous = None
    for row in sorted(rows, key=lambda item: (item.nominal or item.issue, item.issue)):
        if row.nominal is None or row.nominal == previous:
            continue
        if previous is None or row.nominal - previous != HALF:
            current = 0
        current = current + 1 if predicate(row.price) else 0
        longest = max(longest, current)
        previous = row.nominal
    return longest


def _delivery_streak(blocks, field, hit):
    longest = current = 0
    for block in blocks:
        price = block[field]
        current = current + 1 if price is not None and hit(price) else 0
        longest = max(longest, current)
    return longest


def _signals(pd, p5, deliveries, start):
    signals = [(row.issue, "PD", row.seq, row.price) for row in pd if row.issue <= start]
    p5_rows = [row for row in p5 if row.issue <= start]
    for (seq, _), run in _run_grid(p5_rows).items():
        if len(run) == len(deliveries):
            signals.append((max(row.issue for row in run.values()), "P5", seq,
                            max(row.price for row in run.values())))
    signals.sort()
    first_low = None
    durable = None
    reappearances = 0
    seen_high = False
    was_low = False
    for issue, product, seq, price in signals:
        if price > STRIKE:
            reappearances += was_low
            durable = None
            seen_high = True
            was_low = False
        elif price < STRIKE and seen_high:
            if first_low is None:
                first_low = issue
            if durable is None:
                durable = (issue, product, seq)
            was_low = True
        elif price == STRIKE:
            durable = None
    return first_low, durable, reappearances, signals


def _outcome(first, peak, actual_prices, durable, terminal, reappearances, start):
    if first is None or any(value is None for value in actual_prices):
        return "missing"
    forecast_high = peak is not None and peak.price > STRIKE
    above = sum(price > STRIKE for price in actual_prices)
    if not forecast_high:
        return "missed" if above else "quiet"
    if above == len(actual_prices):
        return "survivor"
    if above or STRIKE in actual_prices:
        return "partial"
    if reappearances or first.price <= STRIKE:
        return "transient"
    if durable is None or terminal is None or terminal[0] < start - HALF:
        return "washout_unknown"
    return "early" if start - durable[0] >= timedelta(hours=1) else "late"


def _vintage(day, targets, runs, daily_blocks, cutoff, name):
    future = [target for target in targets if target > cutoff]
    issue, seq, run, observations = _coherent_run(runs, REGIONS, future, cutoff)
    for region in REGIONS:
        blocks = daily_blocks[region]
        predictions = [observations.get((region, target)) if target > cutoff else None for target in targets]
        yield {
            "day": day.isoformat(), "region": region, "label": name, "cutoff": _stamp(cutoff),
            "issue": _stamp(issue), "seq": seq, "runno": run, "complete": issue is not None,
            "targets": [_stamp(target) for target in targets],
            "prices": [row.price if row else None for row in predictions],
            "leads_minutes": [(target - issue).total_seconds() / 60 if row else None
                              for target, row in zip(targets, predictions)],
            "actuals": [block["dispatch_mean"] if target <= cutoff else None
                        for target, block in zip(targets, blocks)],
            "asof_actuals": [
                block["dispatch_mean"] if target <= cutoff and all(stamp and stamp <= _stamp(cutoff)
                    for stamp in block["dispatch_issues"]) else None
                for target, block in zip(targets, blocks)
            ],
        }


def analyse(start: date, end: date, pd_rows, p5_rows, dispatch_rows, mpc=23200):
    """Return audit records for the inclusive trading-day window in fixed NEM time."""
    if end < start:
        raise ValueError("end must be on or after start")
    mpc = _number(mpc)
    if mpc is None or mpc <= STRIKE:
        raise ValueError("mpc must be a finite price above the cap strike")
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    openings = {day: datetime.combine(day, time(4)) for day in days}
    targets_by_day = {day: [opening + n * HALF for n in range(1, 49)]
                      for day, opening in openings.items()}
    parents = {}
    for targets in targets_by_day.values():
        for target in targets:
            parents.update({target - n * FIVE: target for n in range(6)})
    usable, flags, trajectory, counts = _native_observations(
        {"PD": pd_rows, "P5": p5_rows, "DISPATCH": dispatch_rows}, set(parents.values()), parents,
    )
    outputs = {name: [] for name in ("blocks", "daily", "vintages", "trajectory", "tiers", "issues")}
    outputs["trajectory"] = trajectory
    issues = outputs["issues"]
    for (product, kind), count in sorted(counts.items()):
        issues.append({"stage": "prices", "product": product, "kind": kind, "count": count})
    limits = (("over_300", STRIKE, False), ("at_least_1000", 1000.0, True),
              ("at_least_5000", 5000.0, True), ("near_mpc", .95 * mpc, True), ("mpc", mpc, True))
    last_event = {}

    for day, targets in targets_by_day.items():
        opening = openings[day]
        pd_runs = _run_grid(row for target in targets for region in REGIONS
                            for row in usable[("PD", region, target)])
        issue, seq, run, first = _coherent_run(pd_runs, REGIONS, targets, opening - datetime.resolution, first=True)
        if not first:
            issues.append({"stage": "prices", "day": day.isoformat(), "product": "PD",
                           "kind": "no_complete_pre_day_run", "count": 1})
        daily_blocks = {region: [] for region in REGIONS}
        for region in REGIONS:
            blocks = daily_blocks[region]
            for target in targets:
                block_start = target - HALF
                deliveries = [block_start + i * FIVE for i in range(1, 7)]
                baseline = first.get((region, target))
                pd = usable[("PD", region, target)]
                p5 = usable[("P5", region, target)]
                actual, conflict = _complete_actuals(usable[("DISPATCH", region, target)], deliveries)
                quality = flags[(region, target)]
                if conflict:
                    quality.add("conflict")
                n_dispatch = sum(row is not None for row in actual)
                prices = [row.price if row else None for row in actual]
                complete = n_dispatch == 6
                dispatch_mean = fmean(prices) if complete else None
                dispatch_cap = _payout(prices, 12) if complete else None
                first_price = baseline.price if baseline else None
                pd_cap = _payout([first_price], 2) if baseline else None
                pd_before = [row for row in pd if row.issue <= block_start]
                peak = min(pd_before, key=lambda row: (-row.price, *_observation_order(row)), default=None)
                last_pd = max(pd_before, key=_observation_order, default=None)
                low, durable, reappearances, signals = _signals(pd_before, p5, deliveries, block_start)
                terminal = signals[-1] if signals else None
                final_p5_by_delivery = {}
                for row in sorted(p5, key=_observation_order):
                    final_p5_by_delivery[row.delivery] = row
                final_p5 = [final_p5_by_delivery.get(delivery) for delivery in deliveries]
                final_prices = [row.price if row else None for row in final_p5]
                outcome = _outcome(baseline, peak, prices, durable, terminal, reappearances, block_start)
                high = ((peak is not None and peak.price > STRIKE) or any(
                    price is not None and price > STRIKE for price in prices
                ) or any(signal[3] > STRIKE for signal in signals))
                event = ""
                if high:
                    previous_target, previous_event = last_event.get(region, (None, None))
                    event = (previous_event if previous_target == target - HALF
                             else f"{region}/{target:%Y%m%d%H%M}")
                    last_event[region] = target, event
                block = {
                    "day": day.isoformat(), "region": region, "target": _stamp(target),
                    "first_pd": first_price, "first_seq": seq, "first_runno": run,
                    "first_issue": _stamp(issue), "first_row_issue": _stamp(baseline.issue) if baseline else None,
                    "first_lead_minutes": (target - issue).total_seconds() / 60 if baseline else None,
                    "peak_pd": peak.price if peak else None, "peak_seq": peak.seq if peak else None,
                    "peak_runno": peak.run if peak else None, "peak_issue": _stamp(peak.issue) if peak else None,
                    "peak_lead_minutes": (target - peak.issue).total_seconds() / 60 if peak else None,
                    "last_pd": last_pd.price if last_pd else None, "last_pd_seq": last_pd.seq if last_pd else None,
                    "last_pd_issue": _stamp(last_pd.issue) if last_pd else None,
                    "pd_streak": _max_streak(pd_before, STRIKE, False) if pd_before else None, "n_pd": len(pd_before),
                    "n_dispatch": n_dispatch, "dispatch_times": [_stamp(delivery) for delivery in deliveries],
                    "dispatch_prices": prices, "dispatch_issues": [_stamp(row.issue) if row else None for row in actual],
                    "dispatch_mean": dispatch_mean, "dispatch_max": max(prices) if complete else None,
                    "endpoint": prices[-1], "pd_cap": pd_cap, "actual_cap": dispatch_cap,
                    "day_impact": (first_price - dispatch_mean) / 48 if baseline and complete else None,
                    "cap_impact": pd_cap - dispatch_cap if baseline and complete else None,
                    "outcome": outcome, "event_id": event, "quality": sorted(quality),
                    "dispatch_at_300": prices.count(STRIKE),
                    "dispatch_above_300": sum(price is not None and price > STRIKE for price in prices),
                    "dispatch_below_300": sum(price is not None and price < STRIKE for price in prices),
                    "first_pd_at_300": first_price == STRIKE if baseline else None,
                    "first_washout_issue": _stamp(low), "durable_washout_issue": _stamp(durable[0]) if durable else None,
                    "durable_washout_product": durable[1] if durable else None,
                    "durable_washout_seq": durable[2] if durable else None,
                    "washout_lead_minutes": (block_start - durable[0]).total_seconds() / 60 if durable else None,
                    "washout_terminal_supported": bool(durable and terminal and terminal[0] >= block_start - HALF),
                    "reappearance_count": reappearances, "n_block_forecasts": len(signals),
                    "last_block_forecast_issue": _stamp(terminal[0]) if terminal else None,
                    "last_block_forecast_product": terminal[1] if terminal else None,
                    "last_block_forecast_seq": terminal[2] if terminal else None,
                    "last_block_forecast_price": terminal[3] if terminal else None,
                    "final_p5_prices": final_prices,
                    "n_final_p5": sum(row is not None for row in final_p5),
                    "final_p5_max": max(final_prices) if None not in final_prices else None,
                    "final_p5_issues": [_stamp(row.issue) if row else None for row in final_p5],
                    "final_p5_seqs": [row.seq if row else None for row in final_p5],
                    "final_p5_leads_minutes": [(row.delivery - row.issue).total_seconds() / 60 if row else None
                                               for row in final_p5],
                    "forecast_tiers": [],
                }
                for name, threshold, inclusive in limits:
                    if peak is not None and (peak.price >= threshold if inclusive else peak.price > threshold):
                        block["forecast_tiers"].append(name)
                blocks.append(block)
            outputs["blocks"].extend(blocks)
            n_actual = sum(block["n_dispatch"] for block in blocks)
            if n_actual < 288:
                issues.append({"stage": "prices", "day": day.isoformat(), "region": region,
                               "product": "DISPATCH", "kind": "missing_dispatch_intervals", "count": 288 - n_actual})
            n_p5 = sum(block["n_final_p5"] for block in blocks)
            if n_p5 < 288:
                issues.append({"stage": "prices", "day": day.isoformat(), "region": region,
                               "product": "P5", "kind": "missing_delivery_forecasts", "count": 288 - n_p5})
            pda = fmean(block["first_pd"] for block in blocks) if first else None
            actual_avg = fmean(block["dispatch_mean"] for block in blocks) if n_actual == 288 else None
            pd_cash = sum(block["pd_cap"] for block in blocks) if first else None
            actual_cash = sum(block["actual_cap"] for block in blocks) if n_actual == 288 else None
            outcomes = Counter(block["outcome"] for block in blocks)
            outputs["daily"].append({
                "day": day.isoformat(), "region": region, "pd_avg": pda, "actual_avg": actual_avg,
                "pd_cap": pd_cash, "actual_cap": actual_cash,
                "day_impact": pda - actual_avg if pda is not None and actual_avg is not None else None,
                "cap_impact": pd_cash - actual_cash if pd_cash is not None and actual_cash is not None else None,
                "first_seq": seq, "first_issue": _stamp(issue), "n_pd": 48 if first else 0,
                "n_dispatch": n_actual, "n_p5": n_p5, "outcomes": dict(outcomes),
                "dispatch_at_300": sum(block["dispatch_at_300"] for block in blocks),
                "first_pd_at_300": sum(block["first_pd_at_300"] for block in blocks) if first else None,
            })
            n_peak = sum(block["peak_pd"] is not None for block in blocks)
            for name, threshold, inclusive in limits:
                hit = (lambda p: p >= threshold) if inclusive else (lambda p: p > threshold)
                outputs["tiers"].append({
                    "day": day.isoformat(), "region": region, "tier": name, "threshold": threshold,
                    "inclusive": inclusive, "n_blocks": 48, "n_first_pd": 48 if first else 0,
                    "n_peak_pd": n_peak,
                    "n_dispatch": n_actual, "first_pd_hits": sum(hit(block["first_pd"]) for block in blocks) if first else None,
                    "peak_pd_hits": sum(name in block["forecast_tiers"] for block in blocks) if n_peak else None,
                    "dispatch_hits": sum(hit(price) for block in blocks for price in block["dispatch_prices"]
                                         if price is not None) if n_actual else None,
                    "n_matched_blocks": sum(block["first_pd"] is not None and block["n_dispatch"] == 6 for block in blocks),
                    "max_first_pd_delivery_streak": _delivery_streak(blocks, "first_pd", hit) if first else None,
                    "max_peak_pd_delivery_streak": _delivery_streak(blocks, "peak_pd", hit) if n_peak else None,
                    "max_pd_run_streak": max(
                        _max_streak([row for row in usable[("PD", region, target)] if row.issue <= target - HALF],
                                    threshold, inclusive) for target in targets
                    ) if n_peak else None,
                })
        for offset, label in ((-12, "D-1 16:00"), (-8, "D-1 20:00"), (2, "D0 06:00"),
                              (8, "D0 12:00"), (12, "D0 16:00")):
            outputs["vintages"].extend(_vintage(day, targets, pd_runs, daily_blocks,
                                               opening + timedelta(hours=offset), label))
    return outputs
