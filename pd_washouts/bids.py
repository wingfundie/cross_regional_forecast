"""Compare tracked ENERGY offers for matched five-minute delivery periods."""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from itertools import pairwise
from math import isclose, isfinite

from . import sources


BANDS = tuple(f"BANDAVAIL{i}" for i in range(1, 11))
PRICES = tuple(f"PRICEBAND{i}" for i in range(1, 11))
FIVE_MINUTES = timedelta(minutes=5)
DIRECTIONS = {"GEN", "LOAD"}
PERIOD_FIELDS = {
    "max_avail": "MAXAVAIL",
    "fixed_load": "FIXEDLOAD",
    "ramp_up_mw_min": "RAMPUPRATE",
    "ramp_down_mw_min": "RAMPDOWNRATE",
    "pasa_avail": "PASAAVAILABILITY",
    "energy_limit": "ENERGYLIMIT",
    "recall_period": "RECALL_PERIOD",
}
HEADER_FIELDS = {
    "daily_energy_constraint": "DAILYENERGYCONSTRAINT",
    "minimum_load": "MINIMUMLOAD",
    **{f"t{i}": f"T{i}" for i in range(1, 5)},
}
FCAS_SERVICES = tuple(
    f"{side}{speed}"
    for side in ("RAISE", "LOWER")
    for speed in ("1SEC", "6SEC", "60SEC", "5MIN", "REG")
)
STATE_FIELDS = {
    "initial_mw": "INITIALMW",
    "cleared_mw": "TOTALCLEARED",
    "availability": "AVAILABILITY",
    "min_availability": "MIN_AVAILABILITY",
    "ramp_up_mw_hour": "RAMPUPRATE",
    "ramp_down_mw_hour": "RAMPDOWNRATE",
    "dispatch_mode": "DISPATCHMODE",
    "dispatch_mode_time": "DISPATCHMODETIME",
    "initial_energy_storage": "INITIAL_ENERGY_STORAGE",
    "energy_storage": "ENERGY_STORAGE",
    "uigf": "UIGF",
    "semidispatch_cap": "SEMIDISPATCHCAP",
}


def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _date_time(value):
    try:
        return datetime.fromisoformat(value.replace("/", "-"))
    except (AttributeError, ValueError):
        return None


def _time_text(value):
    return value.isoformat(" ", timespec="seconds") if value is not None else None


def _date_text(value):
    return value[:10].replace("/", "-") if value else None


def _provenance(row):
    return {key: row.get(key) for key in ("_source", "_member", "_version", "_issued")}


def _native(row):
    return {key: value for key, value in row.items() if not key.startswith("_")}


def _insert(index, key, row):
    records = index.setdefault(key, [])
    if all(_native(existing) != _native(row) for existing in records):
        records.append(row)


@dataclass
class Offer:
    header: dict
    ranges: list
    prices: list
    time: datetime

    def snapshot(self, period):
        position = bisect_left(self.ranges, period, key=lambda item: item[0])
        _, volumes, parameters = self.ranges[position]
        return {
            "prices": self.prices,
            "volumes": volumes,
            **parameters,
            **{key: _num(self.header.get(field)) for key, field in HEADER_FIELDS.items()},
        }


@dataclass
class Evidence:
    offers: dict
    candidates: dict
    history: dict
    bidmove: dict
    pd_trackers: dict
    pd_solutions: dict
    dispatch_trackers: dict
    dispatch_solutions: dict


def _versions(day, paths, units, endpoints, issues, *, offer_times=None):
    headers, sparse, bidmove = {}, {}, {}
    day_key = day.isoformat()
    tables = {"BIDDAYOFFER", "BIDOFFERPERIOD_SPARSE", "BIDPEROFFER_D"}
    selection = sources.Selection(tables, DUID=units, BIDTYPE={"ENERGY"})
    if offer_times is not None:
        # The sparse table calls this OFFERDATETIME. Keep all bidmove records
        # so conflicting dispatch versions still fail reconciliation.
        selection.filters["OFFERDATETIME"] = offer_times
    for row in sources.rows(paths, selection):
        duid = row.get("DUID")
        if duid not in units or row.get("BIDTYPE") != "ENERGY":
            continue
        table = row["_table"]
        direction = row.get("DIRECTION")
        if table == "BIDPEROFFER_D":
            delivery = _date_time(row.get("INTERVAL_DATETIME"))
            if delivery in endpoints and _date_text(row.get("BIDSETTLEMENTDATE")) == day_key:
                _insert(bidmove, (delivery, duid, direction), row)
            continue
        if table == "BIDDAYOFFER" and offer_times is not None and row.get("OFFERDATE") not in offer_times:
            continue
        bid_day_field = "SETTLEMENTDATE" if table == "BIDDAYOFFER" else "TRADINGDATE"
        if _date_text(row.get(bid_day_field)) != day_key:
            continue
        timestamp = _date_time(row.get("OFFERDATE") or row.get("OFFERDATETIME"))
        version_key = (duid, direction, timestamp)
        if table == "BIDDAYOFFER":
            _insert(headers, version_key, row)
        else:
            # Native records can repeat across archive copies. Keep distinct ranges.
            ranges = sparse.setdefault(version_key, {})
            _insert(ranges, row.get("PERIODID"), row)

    offers_by_tracker = defaultdict(set)
    history = defaultdict(list)
    valid = {}
    for key in sorted(headers.keys() | sparse.keys(),
                      key=lambda key: (key[0], key[1] or "", key[2] or datetime.min)):
        duid, direction, timestamp = key
        matches = headers.get(key, [])
        ranges = sparse.get(key, {})
        if timestamp is not None:
            offers_by_tracker[(duid, timestamp)].add(direction)
            if direction in DIRECTIONS:
                history[(duid, direction)].append(timestamp)
        if direction not in DIRECTIONS or timestamp is None:
            problem = "invalid_offer_identity"
        elif len(matches) != 1:
            problem = "missing_offer_header" if not matches else "conflicting_offer_header"
        elif not ranges:
            problem = "missing_sparse_ranges"
        elif any(len(values) != 1 for values in ranges.values()):
            problem = "conflicting_sparse_ranges"
        else:
            header = matches[0]
            periods = [values[0] for values in ranges.values()]
            periods.sort(key=lambda row: _int(row.get("PERIODID")) or 0)
            prices = [_num(header.get(column)) for column in PRICES]
            reconstructed = []
            end = 0
            for row in periods:
                start = _int(row.get("PERIODID"))
                stop = _int(row.get("PERIODIDTO"))
                volumes = [_num(row.get(column)) for column in BANDS]
                parameters = {key: _num(row.get(field)) for key, field in PERIOD_FIELDS.items()}
                if (
                    start != end + 1
                    or stop is None
                    or not start <= stop <= 288
                    or any(volume is None or volume < 0 for volume in volumes)
                    or parameters["max_avail"] is None
                    or parameters["max_avail"] < 0
                ):
                    break
                end = stop
                reconstructed.append((end, volumes, parameters))
            if end == 288 and len(reconstructed) == len(periods) and None not in prices:
                valid[key] = Offer(header, reconstructed, prices, timestamp)
                continue
            problem = "invalid_sparse_offer_or_ladder"
        issues.append({
            "day": day_key, "duid": duid, "direction": direction,
            "offer_time": _time_text(timestamp), "code": problem,
            "evidence": [
                {**_provenance(row), "version_no": row.get("VERSIONNO"),
                 "period_id": row.get("PERIODID"), "period_id_to": row.get("PERIODIDTO")}
                for row in matches + [row for group in ranges.values() for row in group]
            ],
        })
    return valid, offers_by_tracker, history, bidmove


def _market_rows(day, paths, units, deliveries, runs=None):
    trackers, solutions = {}, {}
    sequences = {seq for seq, _, _ in runs} if runs is not None else None
    filters = {"DUID": units, "BIDTYPE": {"ENERGY"}}
    if sequences is not None:
        filters["PREDISPATCHSEQNO"] = sequences
    for row in sources.rows(paths, sources.Selection({"OFFERTRK", "UNIT_SOLUTION"}, **filters)):
        duid = row.get("DUID")
        if duid not in units:
            continue
        seq = row.get("PREDISPATCHSEQNO") if runs is not None else None
        if sequences is not None and seq not in sequences:
            continue
        if row["_table"] == "OFFERTRK":
            if row.get("BIDTYPE") != "ENERGY" or _date_text(row.get("BIDSETTLEMENTDATE")) != day:
                continue
            track_key = seq if runs is not None else _date_time(row.get("SETTLEMENTDATE"))
            if runs is not None or track_key in deliveries:
                _insert(trackers, (track_key, duid), row)
        elif row.get("INTERVENTION") == "0":
            delivery = _date_time(row.get("DATETIME") if runs is not None else row.get("SETTLEMENTDATE"))
            runno = row.get("RUNNO") or "1"
            if delivery in deliveries and (
                (seq, runno, delivery) in runs if runs is not None else runno == "1"
            ):
                _insert(solutions, (seq, runno, delivery, duid), row)
    return trackers, solutions


def _solution(records, legacy_load):
    if len(records) != 1:
        return None
    row = records[0]
    state = {key: _num(row.get(field)) for key, field in STATE_FIELDS.items()}
    for name in ("cleared", "initial"):
        raw = state[f"{name}_mw"]
        state[f"{name}_signed_mw"] = -abs(raw) if raw is not None and legacy_load else raw
    for rate in ("up", "down"):
        raw = state[f"ramp_{rate}_mw_hour"]
        state[f"ramp_{rate}_mw_5min"] = raw / 12 if raw is not None else None
    for key, suffix in (("fcas_mw", ""), ("fcas_actual_availability_mw", "ACTUALAVAILABILITY")):
        state[key] = {
            service: value for service in FCAS_SERVICES
            if (value := _num(row.get(f"{service}{suffix}"))) is not None
        }
    state["last_changed"] = _time_text(_date_time(row.get("LASTCHANGED")))
    state["source"] = _provenance(row)
    return state


def _curve(snapshot, direction, floor, mpc, unit):
    if snapshot is None:
        return {}
    ladder = list(zip(snapshot["prices"], snapshot["volumes"]))
    allocation = sorted(ladder, key=lambda pair: pair[0], reverse=direction == "LOAD")
    remaining = snapshot["max_avail"]
    limited = []
    for price, volume in allocation:
        served = min(volume, remaining)
        limited.append((price, served))
        remaining -= served
    native_prefix = "LOAD_" if direction == "LOAD" else ""
    native_floor = _num(unit.get(f"{native_prefix}MINIMUM_ENERGY_PRICE"))
    native_voll = _num(unit.get(f"{native_prefix}MAXIMUM_ENERGY_PRICE"))
    buckets = {
        "floor": lambda price: price <= floor,
        "low": lambda price: price < 300,
        "at_300": lambda price: price == 300,
        "high": lambda price: price > 300,
        "voll": lambda price: price >= mpc,
        "near_voll": lambda price: price >= .95 * mpc,
        "total": lambda price: True,
    }
    if native_floor is not None:
        buckets["native_floor"] = lambda price: price <= native_floor
    if native_voll is not None:
        buckets["native_voll"] = lambda price: price >= native_voll
    if direction == "LOAD":
        buckets["willing_at_300"] = lambda price: price >= 300
    values = {"avail": snapshot["max_avail"]}
    for name, match in buckets.items():
        values[name] = sum(volume for price, volume in ladder if match(price))
        values[f"{name}_limited"] = sum(volume for price, volume in limited if match(price))
    return values


CURVE_FIELDS = (
    "avail", "floor", "low", "at_300", "high", "voll", "total",
    "native_floor", "native_voll", "willing_at_300", "near_voll", "near_voll_limited",
    "floor_limited", "low_limited", "at_300_limited", "high_limited",
    "voll_limited", "total_limited", "native_floor_limited", "native_voll_limited",
    "willing_at_300_limited",
)


def _changes(before, after):
    """Bound redistribution after assigning all unmatched MW to net additions or removals."""
    if before is None or after is None:
        return dict.fromkeys(("redistributed", "released", "new_offered", "removed_offered",
                              "ladder_changed", "band_changes", "parameter_changes", "changed"))
    deltas = defaultdict(float)
    for sign, stack in ((-1, before), (1, after)):
        for price, volume in zip(stack["prices"], stack["volumes"]):
            deltas[price] += sign * volume
    values = {price: volume for price, volume in sorted(deltas.items()) if abs(volume) > 1e-9}
    added = sum(max(0, volume) for volume in values.values())
    removed = sum(max(0, -volume) for volume in values.values())
    cheap_added = sum(max(0, volume) for price, volume in values.items() if price < 300)
    expensive_removed = sum(max(0, -volume) for price, volume in values.items() if price > 300)
    parameters = {
        key: [before[key], after[key]]
        for key in (*PERIOD_FIELDS, *HEADER_FIELDS) if before[key] != after[key]
    }
    ladder_changed = before["prices"] != after["prices"]
    return {
        "redistributed": min(added, removed),
        "released": max(0, cheap_added + expensive_removed - max(added, removed)),
        "new_offered": max(0, added - removed),
        "removed_offered": max(0, removed - added),
        "ladder_changed": ladder_changed,
        "band_changes": [[price, volume] for price, volume in values.items()],
        "parameter_changes": parameters,
        "changed": bool(values or parameters or ladder_changed),
    }


def _tracked(records, duid, direction, offers, candidates, cutoff):
    if len(records) != 1:
        return None, "conflicting_tracker" if records else "missing_tracker"
    row = records[0]
    timestamp = _date_time(row.get("BIDOFFERDATE"))
    if timestamp is None:
        return None, "missing_tracked_offer_time"
    gate = cutoff or _date_time(row.get("LASTCHANGED"))
    delivery = _date_time(row.get("SETTLEMENTDATE"))
    if (gate is not None and timestamp > gate) or (delivery is not None and timestamp > delivery):
        return None, "offer_after_run"
    matching = candidates.get((duid, timestamp), set())
    if len(matching) > 1:
        return None, "ambiguous_tracker_direction"
    if matching and direction not in matching:
        return None, "other_tracked_direction"
    offer = offers.get((duid, direction, timestamp))
    return (offer, "matched") if offer else (None, "missing_tracked_offer")


def _bidmove_status(records, offer, period):
    if not records:
        return "missing"
    if len(records) != 1:
        return "conflict"
    if offer is None:
        return "no_tracked_offer"
    row = records[0]
    if (
        _int(row.get("PERIODID")) != period
        or _date_time(row.get("OFFERDATE")) != offer.time
        or _int(row.get("VERSIONNO")) != _int(offer.header.get("VERSIONNO"))
    ):
        return "identity_mismatch"
    expected = offer.snapshot(period)
    actual = [_num(row.get(field)) for field in (*BANDS, "MAXAVAIL")]
    if any(
        value is None or not isclose(value, native, rel_tol=0, abs_tol=0.001)
        for value, native in zip(actual, [*expected["volumes"], expected["max_avail"]])
    ):
        return "volume_mismatch"
    return "matched"


def _offer_details(offer):
    header = offer.header if offer else {}
    return {
        "offer_time": _time_text(offer.time) if offer else None,
        "offer_version": header.get("VERSIONNO") or None,
        "offer_participant": header.get("PARTICIPANTID") or None,
        "reason": header.get("REBIDEXPLANATION") or None,
        "rebid_event_time": header.get("REBID_EVENT_TIME") or None,
        "rebid_aware_time": header.get("REBID_AWARE_TIME") or None,
        "rebid_decision_time": header.get("REBID_DECISION_TIME") or None,
        "rebid_category": header.get("REBID_CATEGORY") or None,
        "reference_id": header.get("REFERENCE_ID") or None,
        "entry_type": header.get("ENTRYTYPE") or None,
        "offer_source": _provenance(header) if offer else None,
    }


def _target(state, direction):
    signed = state["cleared_signed_mw"] if state else None
    return None if signed is None else max(0, signed if direction == "GEN" else -signed)


def _identity(day, region, target, duid, direction, unit):
    return {
        "day": day, "region": region, "target": _time_text(target), "duid": duid,
        "direction": direction, "portfolio": unit.get("controller") or None,
        "plant": unit.get("plant") or None, "technology": unit.get("technology") or None,
        "fuel": unit.get("fuel") or None, "owner": unit.get("owner") or None,
        "registry_participant": unit.get("PARTICIPANTID") or None,
        "registry_status": unit.get("registry_status") or "Unverified registry mapping",
        "start_type": unit.get("STARTTYPE") or None,
        "registered_mw": _num(unit.get("registered_mw")),
        "transmission_loss_factor": _num(unit.get("TRANSMISSIONLOSSFACTOR")),
        "distribution_loss_factor": _num(unit.get("DISTRIBUTIONLOSSFACTOR")),
    }


def _revisions(identity, history, offers, period, target, earliest):
    key = identity["duid"], identity["direction"]
    revisions = []
    if earliest is None:
        return revisions
    for previous, timestamp in pairwise(history.get(key, ())):
        if not earliest < timestamp <= target:
            continue
        offer = offers.get((*key, timestamp))
        predecessor = offers.get((*key, previous))
        before = predecessor.snapshot(period) if predecessor else None
        after = offer.snapshot(period) if offer else None
        revisions.append({
            **identity,
            **_offer_details(offer),
            "offer_time": _time_text(timestamp),
            "previous_offer_time": _time_text(previous),
            "prospective": timestamp <= target - FIVE_MINUTES,
            **_changes(before, after),
        })
    return revisions


def _stack(identity, anchor, offer, snapshot, status, **details):
    return {
        **identity, "anchor": anchor, "status": status, **_offer_details(offer),
        "prices": snapshot["prices"] if snapshot else None,
        "volumes": snapshot["volumes"] if snapshot else None,
        "available": snapshot["max_avail"] if snapshot else None,
        "offer_parameters": {
            key: snapshot[key] for key in (*PERIOD_FIELDS, *HEADER_FIELDS)
        } if snapshot else None,
        **details,
    }


def _churn(revisions, anchor, effective):
    fields = ("redistributed", "released", "new_offered", "removed_offered")
    blank = {f"churn_{field}": None for field in fields}
    if anchor is None or effective is None or anchor.time > effective.time:
        return {"n_revisions": None, "n_prospective_revisions": None, **blank}
    chain = [
        row for row in revisions
        if _time_text(anchor.time) < row["offer_time"] <= _time_text(effective.time)
    ]
    prospective = [row for row in chain if row["prospective"]]
    totals = blank
    if anchor.time == effective.time or chain and all(row["changed"] is not None for row in chain):
        totals = {
            f"churn_{field}": sum(row[field] for row in prospective) for field in fields
        }
    return {"n_revisions": len(chain), "n_prospective_revisions": len(prospective), **totals}


def _issue(result, identity, records, code, anchor, delivery):
    result["issues"].append({
        "day": identity["day"], "region": identity["region"], "target": identity["target"],
        "duid": identity["duid"], "direction": identity["direction"],
        "delivery": _time_text(delivery), "anchor": anchor, "code": code,
        "evidence": [
            {**_provenance(row), "offer_time": row.get("BIDOFFERDATE") or row.get("OFFERDATE")}
            for row in records
        ],
    })


def _unit_delivery(result, identity, target, period, block, unit, legacy_load,
                   evidence, floor, mpc):
    duid, direction = identity["duid"], identity["direction"]
    dispatch_intervals = []
    for offset in range(5, -1, -1):
        delivery = target - FIVE_MINUTES * offset
        trackers = evidence.dispatch_trackers.get((delivery, duid), [])
        offer, status = _tracked(trackers, duid, direction, evidence.offers, evidence.candidates, None)
        tracker_status = status
        if status in {"conflicting_tracker", "ambiguous_tracker_direction", "offer_after_run"}:
            _issue(result, identity, trackers, status, "dispatch", delivery)
        checks = evidence.bidmove.get((delivery, duid, direction), [])
        if status == "ambiguous_tracker_direction" and len(checks) == 1:
            timestamp = _date_time(trackers[0].get("BIDOFFERDATE"))
            offer = evidence.offers.get((duid, direction, timestamp))
        reconciliation = _bidmove_status(checks, offer, period - offset)
        if reconciliation in {"conflict", "identity_mismatch", "volume_mismatch"}:
            _issue(result, identity, checks + trackers, f"bidmove_{reconciliation}", "dispatch", delivery)
            offer, status = None, f"bidmove_{reconciliation}"
        elif reconciliation == "matched" and tracker_status == "ambiguous_tracker_direction":
            status = "bidmove_matched_direction"
        solutions = evidence.dispatch_solutions.get((None, "1", delivery, duid), [])
        state = _solution(solutions, legacy_load)
        if len(solutions) > 1:
            _issue(result, identity, solutions, "conflicting_unit_solution", "dispatch", delivery)
        dispatch_intervals.append({
            "delivery": _time_text(delivery), "period_id": period - offset,
            "target_mw": _target(state, direction),
            "cleared_signed_mw": state["cleared_signed_mw"] if state else None,
            "initial_signed_mw": state["initial_signed_mw"] if state else None,
            "offer_time": _time_text(offer.time) if offer else None,
            "run_time_proxy": _time_text(_date_time(trackers[0].get("LASTCHANGED")))
            if len(trackers) == 1 else None,
            "status": status, "tracker_status": tracker_status, "bidmove": reconciliation,
        })
    effective = offer
    after_state = state
    after = effective.snapshot(period) if effective else None
    after_curve = _curve(after, direction, floor, mpc, unit)
    after_target = _target(after_state, direction)
    result["stacks"].append(_stack(
        identity, "dispatch", effective, after, status, period_id=period, bidmove=reconciliation,
        tracker_status=tracker_status,
        tracker_source=_provenance(trackers[0]) if len(trackers) == 1 else None,
        bidmove_source=_provenance(checks[0]) if len(checks) == 1 else None,
    ))

    comparisons = []
    for anchor in ("first", "peak"):
        seq = str(block.get(f"{anchor}_seq") or "")
        runno = str(block.get(f"{anchor}_runno") or "1")
        issued = _date_time(block.get(f"{anchor}_issue"))
        trackers = evidence.pd_trackers.get((seq, duid), [])
        before, status = _tracked(
            trackers, duid, direction, evidence.offers, evidence.candidates, issued,
        )
        if not seq:
            status = "missing_anchor_run"
        if status in {"conflicting_tracker", "ambiguous_tracker_direction", "offer_after_run"}:
            _issue(result, identity, trackers, status, anchor, target)
        solutions = evidence.pd_solutions.get((seq, runno, target, duid), [])
        if len(solutions) > 1:
            _issue(result, identity, solutions, "conflicting_unit_solution", anchor, target)
        comparisons.append((
            anchor, seq, runno, issued, before, status, _solution(solutions, legacy_load),
            _provenance(trackers[0]) if len(trackers) == 1 else None,
        ))

    earliest = min(
        (offer.time for _, _, _, _, offer, _, _, _ in comparisons if offer),
        default=None,
    )
    if earliest is None:
        earliest = min(
            (issued for _, _, _, issued, _, _, _, _ in comparisons if issued),
            default=None,
        )
    revisions = _revisions(identity, evidence.history, evidence.offers, period, target, earliest)
    result["revisions"].extend(revisions)
    for anchor, seq, runno, issued, before_offer, status, before_state, tracker_source in comparisons:
        before = before_offer.snapshot(period) if before_offer else None
        before_curve = _curve(before, direction, floor, mpc, unit)
        before_target = _target(before_state, direction)
        both_targets = before_target is not None and after_target is not None
        registry_participant = identity["registry_participant"]
        participants = [
            offer.header.get("PARTICIPANTID") if offer else None
            for offer in (before_offer, effective)
        ]
        before_match, after_match = [
            participant == registry_participant if participant and registry_participant else None
            for participant in participants
        ]
        result["stacks"].append(_stack(
            identity, anchor, before_offer, before, status,
            period_id=period, seq=seq or None, runno=runno if seq else None,
            issue=_time_text(issued), tracker_source=tracker_source,
        ))
        result["movements"].append({
            **identity, "anchor": anchor, "seq": seq or None, "issue": _time_text(issued),
            "runno": runno if seq else None,
            "period_id": period, "before_status": status,
            "after_status": dispatch_intervals[-1]["status"], "bidmove": reconciliation,
            "after_tracker_status": tracker_status,
            "before_offer_time": _time_text(before_offer.time) if before_offer else None,
            "before_reason": (before_offer.header.get("REBIDEXPLANATION") or None) if before_offer else None,
            "before_offer_participant": participants[0],
            **_offer_details(effective),
            "before_participant_match": before_match, "participant_match": after_match,
            **{f"before_{key}": before_curve.get(key) for key in CURVE_FIELDS},
            **{f"after_{key}": after_curve.get(key) for key in CURVE_FIELDS},
            "before_target": before_target, "after_target": after_target,
            "before_offer_headroom": max(0, before["max_avail"] - before_target)
            if before is not None and before_target is not None else None,
            "after_offer_headroom": max(0, after["max_avail"] - after_target)
            if after is not None and after_target is not None else None,
            "before_solution": before_state, "after_solution": after_state,
            "fcas_changes_mw": {
                service: after_state["fcas_mw"][service] - before_state["fcas_mw"][service]
                for service in FCAS_SERVICES
                if service in before_state["fcas_mw"] and service in after_state["fcas_mw"]
            } if before_state is not None and after_state is not None else None,
            "threshold_5mw_crossing": (
                "up" if before_target < 5 <= after_target else
                "down" if after_target < 5 <= before_target else None
            ) if both_targets else None,
            "dispatch_intervals": dispatch_intervals,
            **_changes(before, after),
            **_churn(revisions, before_offer, effective),
        })


def analyse(day, blocks, offer_paths, pd_unit_paths, dispatch_unit_paths, registry,
            mpc=23200, floor=-1000):
    """Return matched sixth-period movements, accepted revisions and native stacks."""
    result = {key: [] for key in ("movements", "revisions", "stacks", "issues")}
    origin = datetime.combine(day, time(4))
    day_key = day.isoformat()
    selected = {}
    for block in blocks:
        target = _date_time(block.get("target"))
        if (
            target is None or block.get("day") != day_key
            or not origin < target <= origin + timedelta(days=1)
            or (target - origin) % timedelta(minutes=30)
        ):
            result["issues"].append({**block, "day": day_key, "code": "invalid_bid_block"})
        else:
            selected[(target, block.get("region"))] = block
    if not selected:
        return result
    regions = {region for _, region in selected}
    units = {duid: unit for duid, unit in registry.items() if unit.get("REGIONID") in regions}
    if not units:
        result["issues"].append({"day": day_key, "code": "missing_regional_unit_registry"})
        return result
    targets = {target for target, _ in selected}
    endpoints = {
        delivery for target in targets
        for delivery in (target - FIVE_MINUTES * offset for offset in range(6))
    }
    runs = {
        (str(block[f"{anchor}_seq"]), str(block.get(f"{anchor}_runno") or "1"), target)
        for (target, _), block in selected.items() for anchor in ("first", "peak")
        if block.get(f"{anchor}_seq") is not None and block[f"{anchor}_seq"] != ""
    }
    offers, candidates, history, bidmove = _versions(
        day, offer_paths, units, endpoints, result["issues"]
    )
    pd_trackers, pd_solutions = _market_rows(day_key, pd_unit_paths, units, targets, runs)
    dispatch_trackers, dispatch_solutions = _market_rows(
        day_key, dispatch_unit_paths, units, endpoints
    )
    evidence = Evidence(
        offers, candidates, history, bidmove, pd_trackers, pd_solutions,
        dispatch_trackers, dispatch_solutions,
    )
    directions_by_unit = defaultdict(set)
    for duid, direction in history:
        directions_by_unit[duid].add(direction)
    for _, duid, direction in bidmove:
        if direction in DIRECTIONS:
            directions_by_unit[duid].add(direction)
    for (target, region), block in sorted(selected.items()):
        period = (target - origin) // FIVE_MINUTES
        for duid, unit in sorted(units.items()):
            if unit.get("REGIONID") != region:
                continue
            dispatch_type = (unit.get("DISPATCHTYPE") or "").upper()
            directions = directions_by_unit[duid].copy()
            if dispatch_type in {"BIDIRECTIONAL", "BIDIRECTIONAL UNIT", "BDU"}:
                directions.update(DIRECTIONS)
            if not directions:
                directions.add("LOAD" if dispatch_type == "LOAD" else "GEN")
            legacy_load = dispatch_type == "LOAD" or (not dispatch_type and directions == {"LOAD"})
            for direction in sorted(directions):
                identity = _identity(day_key, region, target, duid, direction, unit)
                _unit_delivery(
                    result, identity, target, period, block, unit, legacy_load,
                    evidence, floor, mpc,
                )
    return result
