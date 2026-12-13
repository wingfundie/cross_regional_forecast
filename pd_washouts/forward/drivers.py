"""Historical sixth-interval MW diagnostics against each reference day's own PD."""

from itertools import pairwise
from math import isclose, isfinite
from pathlib import Path

from .. import fundamentals as f, sources
from ..prices import REGIONS
from .feed import HALF, RAW, in_scope, sha, start
from .market import IDS

GRID = (-1000, -500, -200, -100, 0, 100, 200, 500)


def inverse_grid(prices, target):
    """Report observed grid support. A price step need never take an interior value."""
    if len(prices) != len(GRID) or any(p is None or not isfinite(p) for p in (*prices, target)):
        return None, "Missing price"
    if any(a < b for a, b in pairwise(prices)):
        return None, "Grid reverses"
    if target > prices[0] or target < prices[-1]:
        return None, "Outside published price range"
    lo = next(m for m, p in zip(GRID, prices) if p <= target)
    hi = next(m for m, p in zip(reversed(GRID), reversed(prices)) if p >= target)
    return sorted((lo, hi)), None


def driver_sources():
    """Identify optional, local standing data outside the monitor snapshot."""
    table = "SPDINTERCONNECTORCONSTRAINT"
    base = Path("data/nos_binding_v1/standing") / (table + ".parquet")
    extension = Path("data/forecast_experiments/conditional_regimes_v1/extension") / table
    return {str(p): sha(p) for p in [base, *sorted(extension.glob("*.parquet"))] if p.is_file()}


def _factors():
    factors = {}
    for path in driver_sources():
        import pyarrow.parquet as parquet

        batches = parquet.ParquetFile(path).iter_batches(batch_size=8192)
        for row in (r for batch in batches for r in batch.to_pylist()):
            link = row["INTERCONNECTORID"]
            if link not in f.LINKS:
                continue
            key = link, row["GENCONID"], f._time(row["EFFECTIVEDATE"]), row["VERSIONNO"]
            item = f._number(row["FACTOR"]), f._time(row["LASTCHANGED"])
            factors[key] = item if factors.get(key, item) == item else None
    return factors


def _region(record):
    fields = f._values("region", record)
    generation = f._number(record.get("DISPATCHABLEGENERATION"))
    charging = f._number(record.get("BDU_CLEAREDMW_LOAD"))
    discharge = f._number(record.get("BDU_CLEAREDMW_GEN"))
    net = f._difference(fields["scheduled_load"], generation)
    balance = f._difference(fields["demand"], f._total([net, fields["net_import"]]))
    return dict(
        demand=fields["demand"],
        uigf=fields["vre_uigf"],
        imports=fields["net_import"],
        bdu=f._difference(charging, discharge),
        load=f._difference(charging, fields["scheduled_load"]),
        balance=balance,
    )


def _read(paths, ends, run=None):
    product = "PD" if run else "DISPATCH"
    allowed = f.TABLES[product]
    tables = {
        table for (_, table), name in allowed.items() if name in {"region", "link", "constraint"}
    }
    date = "DATETIME" if run else "SETTLEMENTDATE"
    filters = {
        date: ends | {t.replace("-", "/") for t in ends},
        "INTERVENTION": {"0"},
        "RUNNO": {run["run"] if run else "1"},
        "REGIONID": set(REGIONS),
        "INTERCONNECTORID": set(f.LINKS),
        "DUID": {""},
    }
    if run:
        filters["PREDISPATCHSEQNO"] = {run["seq"]}
    snapshots = {t: f._Snapshot() for t in ends}
    for row in sources.rows(paths, sources.Selection(tables, **filters)):
        kind = allowed.get((row["_report"], row["_table"]))
        if not kind or row.get("INTERVENTION") != "0":
            continue
        end = f._time(row[date])
        if run:
            changed, issued = f._time(row.get("LASTCHANGED")), row["_issued"]
            if (
                not issued
                or issued > run["issue"]
                or issued >= end
                or (changed and changed > issued)
            ):
                continue
        identity = tuple(row.get(field) or "" for field in f.INPUT_KEYS[kind])
        values = _region(row) if kind == "region" else f._values(kind, row)
        snapshots[end].put((kind, *identity), values, row["_member"])
    return snapshots


def _limit(snapshot, link, region, sink):
    import_side = f._link(snapshot.get("link", link), region, sink) or {}
    cid = import_side.get("import_constraint")
    eq = snapshot.get("constraint", cid, "") or {}
    return dict(
        limit=import_side.get("import_limit"),
        id=cid,
        rhs=eq.get("rhs"),
        marginal=eq.get("marginal"),
        effective=eq.get("equation_effective"),
        version=eq.get("equation_version"),
    )


def _links(region, before, after, factors, issue):
    for link, (name, source, sink) in f.LINKS.items():
        if region not in (source, sink):
            continue
        pd = _limit(before, link, region, sink)
        actual = _limit(after, link, region, sink)
        key = link, pd["id"], pd["effective"], pd["version"]
        coef, changed = factors.get(key) or (None, None)
        factor = rhs = None
        if not pd["id"] or not actual["id"]:
            status = "constraint unavailable"
        elif pd["id"] != actual["id"]:
            status = "equation changed"
        elif any(x[k] is None for x in (pd, actual) for k in ("effective", "version", "rhs")):
            status = "constraint unavailable"
        elif any(pd[k] != actual[k] for k in ("effective", "version")):
            status = "version changed"
        elif not coef or not changed or changed > issue:
            status = "factor unavailable"
        else:
            status = "same equation"
            factor = coef if region == sink else -coef
            rhs = (actual["rhs"] - pd["rhs"]) / factor
        yield dict(name=name, pd=pd, actual=actual, factor=factor, rhsMW=rhs, status=status)


def _offers(history, profile, price, stack):
    """Use a physical screen only if it covers the full matched conventional cohort."""
    if not profile or not profile["units"] or price is None:
        return None, None, "unavailable"

    def volume(index):
        _, maximum, prices, volumes = history["ladders"][index]
        return min(maximum, sum(v for p, v in zip(prices, volumes, strict=True) if p < price))

    total = 0
    batteries = {row[0] for row in profile.get("battery", ())}
    for uid, before, after, *_ in profile["units"]:
        if uid in batteries or history["units"][uid][0] == "battery":
            raise ValueError(f"BDU in conventional stack: {uid}")
        total += volume(after) - volume(before)
    if stack is not None:
        if (
            profile["seq"] != stack["seq"]
            or len(profile["units"]) != stack["matched"]
            or {u[0] for u in profile["units"]} != {u[0] for u in stack["units"]}
        ):
            raise ValueError("Supply screen and conventional cohort disagree")
        mark = next((r for r in stack["curve"] if r[0] == price), None)
        if mark is None or not isclose(mark[3], total, abs_tol=1e-6):
            raise ValueError("Supply and offer ladder changes disagree at actual price")
        if stack["screened"] == stack["matched"] and mark[4] is not None:
            return total, mark[4], "Ramp + FCAS screen"
    return total, total, "Max availability only"


def _diagnostic(region, before, after, offers, implied, reason):
    a = before.region(region) or {}
    b = after.region(region) or {}
    changes = {
        field: f._difference(a.get(field), b.get(field), -1 if field in ("demand", "load") else 1)
        for field in ("demand", "uigf", "bdu", "load", "imports")
    }
    known = f._total([offers, *(changes[k] for k in ("demand", "uigf", "bdu", "load"))])
    # AEMO rounds four regional balance fields independently to 0.01 MW.
    if any(v.get("balance") is None or abs(v["balance"]) > 0.020001 for v in (a, b)):
        reason, known = "Regional balance missing or inconsistent", None
    elif known is None:
        reason = "Incomplete driver evidence"
    residual = [x - known for x in implied] if implied and known is not None else None
    return dict(
        **changes, offers=offers, known=known, implied=implied, residual=residual, reason=reason
    )


def build_drivers(snapshot, k=None, *, supply=None):
    """Return day/region/period hindsight diagnostics. Never feed these into a forecast."""
    if snapshot["ids"] != IDS:
        raise ValueError("Unexpected PD sensitivity scenario ordering")
    days = snapshot["days"]
    if k is None:
        k = days[snapshot["target"]]["runs"][-1]["k"]
    files = {r["file"]: r for r in snapshot["sources"]}

    def verified(name):
        path = RAW / name
        if (
            path.name != name
            or path.is_symlink()
            or (path.is_file() and sha(path) != files[name]["sha256"])
        ):
            raise ValueError(f"Unverified source {name}")
        return [path] if path.is_file() else []

    factors = _factors()
    result = {}
    for day in snapshot["refs"]:
        runs = [r for r in days[day]["runs"] if r["k"] == k]
        if len(runs) != 1:
            continue
        run = runs[0]
        history = snapshot["history"][day]
        ends = {p["j"]: str(start(day) + HALF * p["j"]) for p in run["points"]}
        dispatch = [
            path
            for name, file in files.items()
            if file["kind"] == "dispatch" and in_scope("dispatch", name, [day], [])
            for path in verified(name)
        ]
        before = _read(verified(run["pd"]), set(ends.values()), run)
        after = _read(dispatch, set(ends.values()))
        for point in run["points"]:
            j, z = point["j"], point["z"]
            end = ends[j]
            for i, region in enumerate(REGIONS):
                profile = history["series"].get(f"{region}/{j}/{k}")
                if profile and profile["seq"] != run["seq"]:
                    raise ValueError("Historical offer and price runs disagree")
                observations = days[day]["actual"]
                actual = (observations.get(str(j)) or observations[j])[i][5]
                line = [r[i] for r in z[1 + i * 7 : 8 + i * 7]]
                line.insert(4, z[0][i])
                implied, reason = inverse_grid(line, actual)
                stack = supply.get(day, {}).get(f"{region}/{j}") if supply else None
                raw, offers, basis = _offers(history, profile, actual, stack)
                a, b = before[end], after[end]
                result[f"{day}/{region}/{j}"] = dict(
                    seq=run["seq"],
                    issue=run["issue"],
                    pd=z[0][i],
                    actual=actual,
                    offersRaw=raw,
                    offersBasis=basis,
                    matched=len(profile["units"]) if profile else None,
                    eligible=profile["eligible"] if profile else None,
                    links=list(_links(region, a, b, factors, run["issue"])),
                    **_diagnostic(region, a, b, offers, implied, reason),
                )
    return result
