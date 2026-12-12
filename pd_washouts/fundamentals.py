"""Bridge matched market solutions using MW evidence for marked deliveries."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import chain
from math import isfinite
from statistics import fmean

from .sources import rows, Selection


REGIONS = {"QLD1", "NSW1"}
LINKS = {
    "NSW1-QLD1": ("QNI", "NSW1", "QLD1"),
    "N-Q-MNSP1": ("Directlink", "NSW1", "QLD1"),
    "VIC1-NSW1": ("VNI", "VIC1", "NSW1"),
    "NSW1-SA1": ("EnergyConnect", "NSW1", "SA1"),
}
TABLES = {
    "PD": {
        ("PREDISPATCH", "REGION_SOLUTION"): "region",
        ("PREDISPATCH", "INTERCONNECTOR_SOLN"): "link",
        ("PREDISPATCH", "CONSTRAINT_SOLUTION"): "constraint",
    },
    "P5": {
        ("P5MIN", "REGIONSOLUTION"): "region",
        ("P5MIN", "INTERCONNECTORSOLN"): "link",
        ("P5MIN", "CONSTRAINTSOLUTION"): "constraint",
    },
    "DISPATCH": {
        ("DISPATCH", "REGIONSUM"): "region",
        ("DREGION", ""): "region_fallback",
        ("DISPATCH", "INTERCONNECTORRES"): "link",
        ("DISPATCH", "CONSTRAINT"): "constraint",
        ("DISPATCH", "UNIT_SOLUTION"): "unit",
        ("DISPATCH", "UNIT_SCADA"): "scada",
    },
}
INPUT_KEYS = {
    "region": ("REGIONID",),
    "region_fallback": ("REGIONID",),
    "link": ("INTERCONNECTORID",),
    "constraint": ("CONSTRAINTID", "DUID"),
    "unit": ("DUID",),
    "scada": ("DUID",),
}
REGIONAL_FIELDS = {
    "demand": ("TOTALDEMAND",),
    "scheduled_load": ("DISPATCHABLELOAD",),
    "net_import": ("NETINTERCHANGE",),
    "vre_uigf": ("SS_WIND_UIGF", "SS_SOLAR_UIGF"),
    "vre_cleared": ("SS_WIND_CLEAREDMW", "SS_SOLAR_CLEAREDMW"),
}
LINK_FIELDS = {
    "flow": "MWFLOW",
    "metered_flow": "METEREDMWFLOW",
    "export_limit": "EXPORTLIMIT",
    "import_limit": "IMPORTLIMIT",
    "loss": "MWLOSSES",
    "marginal": "MARGINALVALUE",
}


def _number(raw):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if isfinite(value) else None


def _time(raw):
    if not raw or len(raw) < 19:
        return None
    try:
        value = datetime.fromisoformat(raw.replace("/", "-"))
    except ValueError:
        return None
    return value.isoformat(" ", timespec="seconds") if value.tzinfo is None else None


def _sign(value, direction):
    return value * direction if value is not None else None


def _difference(start, end, direction=1):
    return (end - start) * direction if start is not None and end is not None else None


def _total(values):
    return sum(values) if values and None not in values else None


def _summarize(values, summary=fmean):
    return summary(values) if len(values) == 6 and None not in values else None


def _deliveries(target):
    end = datetime.fromisoformat(target)
    return [(end - timedelta(minutes=5 * step)).isoformat(" ") for step in range(5, -1, -1)]


def _values(kind, row):
    if kind.startswith("region"):
        values = {
            key: _total([_number(row.get(column)) for column in columns])
            for key, columns in REGIONAL_FIELDS.items()
        }
        values["net_import"] = _sign(values["net_import"], -1)
        return values
    if kind == "link":
        return {
            **{key: _number(row.get(column)) for key, column in LINK_FIELDS.items()},
            "export_constraint": row.get("EXPORTGENCONID") or None,
            "import_constraint": row.get("IMPORTGENCONID") or None,
        }
    if kind == "constraint":
        return {
            "rhs": _number(row.get("RHS")),
            "lhs": _number(row.get("LHS")),
            "marginal": _number(row.get("MARGINALVALUE")),
            "violation": _number(row.get("VIOLATIONDEGREE")),
            "equation_version": row.get("GENCONID_VERSIONNO") or None,
            "equation_effective": _time(row.get("GENCONID_EFFECTIVEDATE")),
        }
    if kind == "unit":
        return {"uigf": _number(row.get("UIGF")), "cleared": _number(row.get("TOTALCLEARED"))}
    return {"scada": _number(row.get("SCADAVALUE"))}


@dataclass
class _Snapshot:
    run: str | None = None
    issue: str | None = None
    entries: dict = field(default_factory=dict)
    origins: dict = field(default_factory=dict)

    def put(self, key, values, origin):
        if key not in self.entries:
            self.entries[key] = values
            self.origins[key] = [origin]
        elif self.entries[key] != values:
            self.entries[key] = None
            if origin not in self.origins[key] and len(self.origins[key]) == 1:
                self.origins[key].append(origin)

    def get(self, kind, *identity):
        return self.entries.get((kind, *identity))

    def region(self, region):
        key = ("region", region)
        return self.entries[key] if key in self.entries else self.get("region_fallback", region)


EMPTY = _Snapshot()


def _read(product, paths, targets, vre_units, equations=None, registry=None):
    if not targets:
        return {}
    tables = TABLES[product]
    snapshots = {}
    wanted = {table for _, table in tables}
    filters = {}
    if product == "PD":
        filters["PREDISPATCHSEQNO"] = {k[1] for k in targets}
    elif product == "P5" and all(k[1] for k in targets):
        times = {k[1] for k in targets}
        filters["RUN_DATETIME"] = times | {s.replace("-", "/") for s in times}
    if product == "DISPATCH" and not vre_units:
        wanted -= {"UNIT_SOLUTION","UNIT_SCADA"}
    for row in rows(paths, Selection(wanted, **filters)):
        kind = tables.get((row["_report"], row["_table"]))
        if kind is None or row.get("INTERVENTION") not in ("", None, "0"):
            continue
        if (kind=="constraint" and equations is not None and row.get("CONSTRAINTID") not in equations
                and row.get("DUID") not in registry):
            continue
        runno = row.get("RUNNO") or "1"
        issue = _time(row.get("_issued"))
        if product == "PD":
            delivery = _time(row.get("DATETIME"))
            run = row.get("PREDISPATCHSEQNO")
            key = (delivery, run, runno, issue)
            if key not in targets:
                key = (delivery, run, runno, None)
        elif product == "P5":
            delivery = _time(row.get("INTERVAL_DATETIME"))
            run = _time(row.get("RUN_DATETIME"))
            key = (delivery, run, issue)
            if key not in targets:
                key = (delivery, None, None)
        else:
            delivery = _time(row.get("SETTLEMENTDATE"))
            run = row.get("DISPATCHINTERVAL") or None
            key = delivery
            if runno != "1":
                continue
        if key not in targets:
            continue
        if product != "DISPATCH":
            changed = _time(row.get("LASTCHANGED"))
            if not run or issue is None or issue >= delivery or (changed and changed > issue):
                continue
            if product == "P5" and run > delivery:
                continue
        identity = tuple(row.get(name) or "" for name in INPUT_KEYS[kind])
        if not identity[0]:
            continue
        if kind.startswith("region") and identity[0] not in REGIONS:
            continue
        if kind == "link" and identity[0] not in LINKS:
            continue
        if kind in {"unit", "scada"} and identity[0] not in vre_units:
            continue
        snapshot = snapshots.get(key)
        if snapshot is None:
            snapshot = snapshots[key] = _Snapshot(run, issue)
        elif product == "P5" and key[1] is None:
            if (issue, run) < (snapshot.issue, snapshot.run):
                continue
            if (issue, run) > (snapshot.issue, snapshot.run):
                snapshot = snapshots[key] = _Snapshot(run, issue)
        elif product == "PD" and key[3] is None:
            if issue > snapshot.issue:
                continue
            if issue < snapshot.issue:
                snapshot = snapshots[key] = _Snapshot(run, issue)
        elif product == "DISPATCH":
            if issue is not None and (snapshot.issue is None or issue < snapshot.issue):
                snapshot.issue = issue
            if snapshot.run is None and run:
                snapshot.run = run
        origin = f"{row.get('_source')}!{row.get('_member')}"
        snapshot.put((kind, *identity), _values(kind, row), origin)
    return snapshots


def _level_bridge(before, p5, dispatch, fields):
    levels = {}
    for key in fields:
        levels[f"before_{key}"] = before.get(key) if before else None
        levels[f"p5_{key}"] = _summarize([entry.get(key) if entry else None for entry in p5])
        levels[f"after_{key}"] = _summarize([entry.get(key) if entry else None for entry in dispatch])
    return levels


def _relief(levels, metric, prefix, direction=1):
    before, p5, after = (levels[f"{stage}_{metric}"] for stage in ("before", "p5", "after"))
    return {
        f"{prefix}_relief": _difference(before, after, direction),
        f"pd_to_p5_{prefix}_relief": _difference(before, p5, direction),
        f"p5_to_dispatch_{prefix}_relief": _difference(p5, after, direction),
    }


def _link(row, region, sink):
    if not row:
        return None
    if region == sink:
        export_limit = _sign(row["import_limit"], -1)
        import_limit = row["export_limit"]
        direction = 1
    else:
        export_limit = row["export_limit"]
        import_limit = _sign(row["import_limit"], -1)
        direction = -1
    return {
        "net_import": _sign(row["flow"], direction),
        "metered_net_import": _sign(row["metered_flow"], direction),
        "import_limit": import_limit,
        "export_limit": export_limit,
        "import_constraint": row["export_constraint"] if direction == 1 else row["import_constraint"],
        "export_constraint": row["import_constraint"] if direction == 1 else row["export_constraint"],
        "loss": row["loss"],
        "marginal": row["marginal"],
    }


def _link_bridge(base, pd, p5, actual, deliveries):
    found = []
    equations = set()
    for link_id, (name, source, sink) in LINKS.items():
        region = base["region"]
        if region not in (source, sink):
            continue
        before = _link(pd.get("link", link_id), region, sink)
        intermediate = [_link(s.get("link", link_id), region, sink) for s in p5]
        after = [_link(s.get("link", link_id), region, sink) for s in actual]
        records = [record for record in [before, *intermediate, *after] if record]
        if not records:
            continue
        equations.update(
            record[field] for record in records for field in ("import_constraint", "export_constraint")
            if record[field]
        )
        fields = ("net_import", "import_limit", "export_limit", "loss")
        levels = _level_bridge(before, intermediate, after, fields)
        limits = {
            f"{stage}_tight_{key}": _summarize([r.get(key) if r else None for r in records], min)
            for stage, records in (("p5", intermediate), ("after", after))
            for key in ("import_limit", "export_limit")
        }
        found.append({
            **base, "link": link_id, "name": name, **levels, **limits,
            **_relief(levels, "net_import", "import"),
            **_relief(levels, "import_limit", "import_limit"),
            "limit_basis": "signed directional limits from the dispatch solution",
            "after_metered_net_import": _summarize([r["metered_net_import"] if r else None for r in after]),
            "before_equations": [before["import_constraint"], before["export_constraint"]] if before else None,
            "native": [
                {"delivery": delivery, "p5": forecast, "dispatch": realised}
                for delivery, forecast, realised in zip(deliveries, intermediate, after)
            ],
        })
    return found, equations


def _material(equation):
    return equation and (abs(equation["marginal"] or 0) >= 1 or abs(equation["violation"] or 0) > 0)


def _constraint_bridge(base, pd, p5, actual, deliveries, equations, registry):
    selected = set()
    for snapshot in [pd, *p5, *actual]:
        for (kind, *identity), equation in snapshot.entries.items():
            if kind == "constraint" and _material(equation):
                cid, duid = identity
                if cid in equations or registry.get(duid, {}).get("REGIONID") == base["region"]:
                    selected.add((cid, duid))
    records = []
    for cid, duid in sorted(selected):
        before = pd.get("constraint", cid, duid)
        intermediate = [s.get("constraint", cid, duid) for s in p5]
        after = [s.get("constraint", cid, duid) for s in actual]
        records.append({
            **base, "equation": cid, "duid": duid or None,
            "relevance": "interconnector limit setter" if cid in equations else "regional unit equation",
            "before": before,
            "before_material": bool(_material(before)) if before is not None else None,
            "n_p5_material": sum(bool(_material(row)) for row in intermediate),
            "n_dispatch_material": sum(bool(_material(row)) for row in after),
            "n_p5_observed": sum(row is not None for row in intermediate),
            "n_dispatch_observed": sum(row is not None for row in after),
            "native": [
                {"delivery": delivery, "p5": forecast, "dispatch": realised}
                for delivery, forecast, realised in zip(deliveries, intermediate, after)
            ],
        })
    return records


def _cohort(snapshot, kind, metric, units):
    return _total([
        (snapshot.get(kind, unit) or {}).get(metric)
        for unit in units
    ])


def _conflicts(product, snapshots):
    for key, snapshot in snapshots.items():
        delivery = key if product == "DISPATCH" else key[0]
        for (kind, *identity), record in snapshot.entries.items():
            if record is None:
                yield {
                    "code": "conflicting_fundamentals_vintage",
                    "product": product,
                    "delivery": delivery,
                    "seq": snapshot.run,
                    "issue": snapshot.issue,
                    "kind": kind,
                    "identity": identity,
                    "sources": snapshot.origins[(kind, *identity)],
                }


def _pd_key(block, anchor):
    issue = block.get("first_row_issue") if anchor == "first" else block.get("peak_issue")
    if anchor == "first" and not issue and "first_row_issue" not in block:
        issue = block.get("first_issue")
    return (block["target"], str(block.get(f"{anchor}_seq") or ""),
            str(block.get(f"{anchor}_runno") or "1"), issue)


def _p5_keys(block, deliveries):
    if "final_p5_seqs" not in block and "final_p5_issues" not in block:
        return [(delivery, None, None) for delivery in deliveries]
    seqs = block.get("final_p5_seqs") or []
    issues = block.get("final_p5_issues") or []
    if len(seqs) != 6 or len(issues) != 6:
        return [None] * 6
    return [
        (delivery, seq, issue) if seq and issue else None
        for delivery, seq, issue in zip(deliveries, seqs, issues)
    ]


def analyse(blocks, pd_paths, p5_paths, dispatch_paths, unit_paths, registry, *, equations=None):
    """Return first/peak PD bridges with six matched P5 and dispatch endpoints."""
    result = {name: [] for name in ("fundamentals", "links", "constraints", "issues")}
    blocks = [block for block in blocks if block["region"] in REGIONS]
    if not blocks:
        return result

    endpoints = {block["target"]: _deliveries(block["target"]) for block in blocks}
    pd_keys = {
        _pd_key(block, anchor)
        for block in blocks for anchor in ("first", "peak") if block.get(f"{anchor}_seq") is not None
    }
    native_deliveries = {delivery for values in endpoints.values() for delivery in values}
    p5_keys = {key for block in blocks for key in _p5_keys(block, endpoints[block["target"]]) if key}
    vre_by_region = defaultdict(list)
    for duid, unit in sorted(registry.items()):
        tech = f'{unit.get("technology", "")} {unit.get("fuel", "")}'.lower().split()
        status = str(unit.get("registry_status") or "").lower()
        region = unit.get("REGIONID")
        if region in REGIONS and {"solar", "wind"}.intersection(tech):
            if not any(mark in status for mark in ("unverified", "unmatched", "inferred")):
                vre_by_region[region].append(duid)
    vre_units = set(chain.from_iterable(vre_by_region.values()))
    pd_snapshots = _read("PD", pd_paths, pd_keys, vre_units, equations, registry)
    p5_snapshots = _read("P5", p5_paths, p5_keys, vre_units, equations, registry)
    dispatch_snapshots = _read("DISPATCH", chain(dispatch_paths, unit_paths), native_deliveries, vre_units, equations, registry)
    for product, snapshots in (("PD", pd_snapshots), ("P5", p5_snapshots), ("DISPATCH", dispatch_snapshots)):
        result["issues"].extend(_conflicts(product, snapshots))

    for block in blocks:
        target = block["target"]
        region = block["region"]
        deliveries = endpoints[target]
        p5 = [p5_snapshots.get(key, EMPTY) for key in _p5_keys(block, deliveries)]
        actual = [dispatch_snapshots.get(delivery, EMPTY) for delivery in deliveries]
        p5_levels = [snapshot.region(region) for snapshot in p5]
        dispatch_levels = [snapshot.region(region) for snapshot in actual]
        cohort = vre_by_region[region]
        scada = [_cohort(s, "scada", "scada", cohort) for s in actual]
        unit_uigf = [_cohort(s, "unit", "uigf", cohort) for s in actual]
        unit_cleared = [_cohort(s, "unit", "cleared", cohort) for s in actual]
        for anchor in ("first", "peak"):
            seq = block.get(f"{anchor}_seq")
            pd = pd_snapshots.get(_pd_key(block, anchor), EMPTY)
            base = {**{key: block[key] for key in ("day", "region", "target")}, "anchor": anchor, "seq": seq}
            levels = _level_bridge(pd.region(region), p5_levels, dispatch_levels, REGIONAL_FIELDS)
            relief = {
                **_relief(levels, "demand", "demand", direction=-1),
                **_relief(levels, "scheduled_load", "scheduled_load", direction=-1),
                **_relief(levels, "vre_uigf", "vre"),
                **_relief(levels, "net_import", "import"),
            }
            required = ("demand", "vre_uigf", "net_import")
            missing = [
                f"{stage}_{metric}" for stage in ("before", "p5", "after")
                for metric in required if levels[f"{stage}_{metric}"] is None
            ]
            result["fundamentals"].append({
                **base, **levels, **relief,
                "pd_issue": pd.issue or block.get(f"{anchor}_issue"),
                "demand_basis": "AEMO total demand, net of embedded generation; dispatchable load reported separately",
                "vre_basis": "semi-scheduled wind and solar UIGF",
                "import_basis": "AEMO regional net interchange, positive into region",
                "after_vre_scada": _summarize(scada),
                "after_mapped_vre_uigf": _summarize(unit_uigf),
                "after_mapped_vre_cleared": _summarize(unit_cleared),
                "mapped_vre_units": len(cohort),
                "vre_scada_basis": "mapped VRE cohort with complete SCADA" if None not in scada else None,
                "unresolved": bool(missing),
                "missing": missing,
                "native": [
                    {
                        "delivery": delivery, "p5_seq": forecast.run, "p5_issue": forecast.issue,
                        "p5": intermediate, "dispatch": realised, "vre_scada": measured,
                    }
                    for delivery, forecast, intermediate, realised, measured
                    in zip(deliveries, p5, p5_levels, dispatch_levels, scada)
                ],
            })
            if missing:
                result["issues"].append({**base, "code": "fundamentals_unresolved", "missing": missing})
            links, equations = _link_bridge(base, pd, p5, actual, deliveries)
            result["links"].extend(links)
            result["constraints"].extend(_constraint_bridge(base, pd, p5, actual, deliveries, equations, registry))
    return result
