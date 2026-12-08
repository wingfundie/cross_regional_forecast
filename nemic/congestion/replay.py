"""Conditional five-minute energy re-clears of retained February 2026 dispatch cases.

Case activation, generic RHS, residual demand, cleared FCAS, fast-start and merchant
dispatch are held at the historical operating point. Free energy offers and five
regulated links re-clear together. Outputs are local counterfactual sensitivities.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "reports/congestion_drivers/evidence"
DATA = ROOT / "data/forecast_experiments/congestion_drivers"
CASE_ROOT = ROOT / "data/rhs_replay/cases"
WINDOWS = {"20260201": 1, "20260215": 97, "20260219": 73}
PRICE_GATE = 10.0
FLOW_GATE = 35.0
PEC = "NSW1-SA1"
METHOD = "Historical five-minute conditional energy dispatch with fixed FCAS awards and case network state"
LIMITS = ("Each solve uses the case energy offers, unit ramps, signed network equations and regional "
          "balances. Conventional units providing contingency reserve retain their awarded reserve "
          "inside the offer enablement envelope. Units with regulation awards, FCAS-enabled batteries, "
          "fast-start units, legacy loads and merchant Basslink are held at cleared output. "
          "Residual demand is reconstructed at the observed operating point and "
          "network slack uses observed LHS and RHS. Results condition on these realised quantities. "
          "Regulated link losses follow the case piecewise-linear curves. Storage controls cover one five-minute interval "
          "with constant output. Hypothetical PEC adds a lossless transfer path to the historical "
          "topology with the historical constraints held fixed. Its bounds are scenario assumptions. "
          "The solves estimate conditional dispatch and price responses and cannot recover a future "
          "secure network or a quarterly SRA cashflow.")


def _retained_cases():
    """Read cached local-file ZIP members without extending the original range archive."""
    for day, start in WINDOWS.items():
        members = {f"NEMSPDOutputs_{day}{n:03}00.loaded" for n in range(start, start + 24, 6)}
        found = set()
        for path in sorted((CASE_ROOT / day).glob("range_*.bin")):
            data = path.read_bytes()
            offset = 0
            while data[offset:offset + 4] == b"PK\x03\x04":
                _, _, flags, method, _, _, crc, size, raw_size, fn, extra = struct.unpack_from("<4s5H3I2H", data, offset)
                name = data[offset + 30:offset + 30 + fn].decode()
                offset += 30 + fn + extra
                if name in members and name not in found:
                    if method != 8 or flags or offset + size > len(data):
                        raise ValueError(f"Unsupported archived ZIP member {name}")
                    raw = zlib.decompress(data[offset:offset + size], -15)
                    if len(raw) != raw_size or zlib.crc32(raw) != crc:
                        raise ValueError(f"Corrupt archived case {name}")
                    found.add(name)
                    yield ET.fromstring(raw), name, hashlib.sha256(raw).hexdigest(), path
                offset += size
        if found != members:
            raise ValueError(f"Missing retained NEMDE cases: {sorted(members - found)}")


def _indexed(root, tag, key):
    return {n.attrib[key]: n for n in root.findall(".//" + tag) if n.get("Intervention", "0") == "0"}


def _num(node, key, default=0.0):
    return float(node.get(key, default))


def _unit(trader, period, solution):
    if trader.get("FastStart") == "1" or trader.get("TraderType") not in ("BIDIRECTIONAL", "GENERATOR"):
        return None
    awarded = {k: float(v) for k, v in solution.attrib.items() if k.endswith("Target") and k[0] in "RL" and float(v) > .00001}
    if any("Reg" in k for k in awarded) or (awarded and trader.get("TraderType") == "BIDIRECTIONAL"):
        return None
    initial = {n.get("InitialConditionID"): float(n.get("Value")) for n in trader.findall(".//TraderInitialCondition")}
    prices = trader.find(f'.//TradePriceStructure[@TradePriceStructureID="{period.get("TradePriceStructureID")}"]')
    energy = [t for t in period.findall(".//Trade") if t.get("TradeType") in ("ENOF", "BDOF")]
    if prices is None or not energy:
        return None
    bands = []
    caps = {}
    up, down = [], []
    for t in energy:
        direction = t.get("Direction", "GEN")
        offer = next(p for p in prices.findall(".//TradeTypePriceStructure")
                     if p.get("TradeType") == t.get("TradeType") and p.get("Direction", "GEN") == direction)
        direction_bands = []
        for i in range(1, 11):
            quantity = _num(t, f"BandAvail{i}")
            if quantity > 0:
                direction_bands.append([1 if direction == "GEN" else -1, quantity, _num(offer, f"PriceBand{i}")])
        bands.extend(direction_bands)
        caps[direction] = min(_num(t, "MaxAvail"), sum(b[1] for b in direction_bands))
        up.append(_num(t, "RampUpRate"))
        down.append(_num(t, "RampDnRate"))
    if not bands or "GEN" not in caps:
        return None
    storage = trader.get("TraderType") == "BIDIRECTIONAL"
    if storage and not all(key in period.attrib for key in ("MaxStorageCapacity", "ImportEfficiencyFactor", "ExportEfficiencyFactor")):
        return None
    e0, emax = initial.get("InitialEnergyStorage"), _num(period, "MaxStorageCapacity") if storage else None
    if storage and (e0 is None or not 0 <= e0 <= emax or min(_num(period, "ExportEfficiencyFactor"), _num(period, "ImportEfficiencyFactor")) <= 0):
        return None
    gen = min(caps["GEN"], _num(period, "UIGF", caps["GEN"]))
    lower, upper = -caps.get("LOAD", 0), gen
    services = {"1SE": "1Target", "6SE": "6Target", "60S": "60Target", "5MI": "5Target"}
    for t in period.findall(".//Trade"):
        code = t.get("TradeType")
        if code[1:] not in services:
            continue
        award = awarded.get(code[0] + services[code[1:]], 0)
        if award:
            # With regulation fixed at zero these are both slopes of the contingency trapezium.
            frac = award / _num(t, "MaxAvail") if _num(t, "MaxAvail") > 0 else float("inf")
            if frac > 1.00001:
                return None
            lo, hi = _num(t, "EnablementMin"), _num(t, "EnablementMax")
            lower = max(lower, lo + frac * (_num(t, "LowBreakpoint") - lo))
            upper = min(upper, hi - frac * (hi - _num(t, "HighBreakpoint")))
    up.append(initial.get("SCADARampUpRate", max(up)))
    down.append(initial.get("SCADARampDnRate", max(down)))
    lower = max(lower, initial["InitialMW"] - min(down) / 12)
    upper = min(upper, initial["InitialMW"] + min(up) / 12)
    observed = _num(solution, "EnergyTarget")
    # Units operating under exceptional ramp/offer violations remain held at their target.
    if upper - lower < 0.01 or not lower - .01 <= observed <= upper + .01:
        return None
    return dict(duid=trader.attrib["TraderID"], region=period.attrib["RegionID"], observed_mw=observed,
                availability_mw=gen, min_mw=min(lower, observed), max_mw=max(upper, observed),
                storage_mwh=e0, max_storage_mwh=emax, bands=bands,
                import_efficiency=_num(period, "ImportEfficiencyFactor", 1),
                export_efficiency=_num(period, "ExportEfficiencyFactor", 1))


def _links(root, solutions):
    links = []
    for name, p in _indexed(root, "InterconnectorPeriod", "InterconnectorID").items():
        s = solutions[name]
        xml = root.find(f'.//Interconnector[@InterconnectorID="{name}"]//LossModel[@LossModelID="{p.get("LossModelID")}"]')
        flow = _num(s, "Flow")
        segments = [[_num(seg, "Limit"), _num(seg, "Factor")] for seg in xml.findall(".//Segment")]
        links.append(dict(ic=name, source=p.get("FromRegion"), sink=p.get("ToRegion"),
                          observed_mw=flow, lower=-_num(p, "LowerLimit"), upper=_num(p, "UpperLimit"),
                          fixed=p.get("MNSP") == "1", loss_share=_num(xml, "LossShare"),
                          loss_lower=-_num(xml, "LossLowerLimit"), segments=segments))
    return links


def _case(root, name, sha, path, mms):
    when = root.find(".//Period").attrib["PeriodID"]
    p = _indexed(root, "TraderPeriod", "TraderID")
    s = _indexed(root, "TraderSolution", "TraderID")
    units = []
    for uid, trader in _indexed(root, "Trader", "TraderID").items():
        if uid in p and uid in s:
            unit = _unit(trader, p[uid], s[uid])
            if unit is not None:
                units.append(unit)
    units_by_id = {u["duid"]: u for u in units}
    region_solutions = _indexed(root, "RegionSolution", "RegionID")
    links = _links(root, _indexed(root, "InterconnectorSolution", "InterconnectorID"))
    active = _indexed(root, "ConstraintSolution", "ConstraintID")
    links_by_id = {l["ic"]: l for l in links}
    equations = []
    for eqid, eq in _indexed(root, "GenericConstraint", "ConstraintID").items():
        if eqid not in active:
            continue
        factors = {}
        for f in eq.findall("./LHSFactorCollection/*"):
            uid, ic = f.get("TraderID"), f.get("InterconnectorID")
            if uid in units_by_id and f.get("TradeType") in ("ENOF", "BDOF"):
                factors[uid] = factors.get(uid, 0) + _num(f, "Factor")
            if ic in links_by_id and not links_by_id[ic]["fixed"]:
                factors[ic] = factors.get(ic, 0) + _num(f, "Factor")
        if not factors:
            continue
        if eqid not in mms.index or pd.isna(mms.at[eqid, "LHS"]):
            raise ValueError(f"Missing compiled constraint LHS for {eqid} at {when}")
        rhs = _num(active[eqid], "RHS")
        if abs(rhs - mms.at[eqid, "RHS"]) > 0.002:
            raise ValueError(f"RHS differs across native sources for {eqid} at {when}")
        equations.append(dict(id=eqid, sense=eq.get("Type"), slack=rhs - mms.at[eqid, "LHS"],
                              allowed_violation=_num(active[eqid], "Deficit"), factors=factors))
    case = dict(case_id=name.removeprefix("NEMSPDOutputs_").removesuffix(".loaded"),
                interval_end=when, source=path.relative_to(ROOT).as_posix(), member=name,
                sha256=sha, units=units, links=links, constraints=equations,
                observed_prices={region: _num(solution, "EnergyPrice") for region, solution in region_solutions.items()})
    if case["case_id"] == "2026020100100":
        case["outage_bound"] = _historical_outage_bound(case, root, mms)
    return case


def _historical_outage_bound(case, root, mms):
    """Validate the single worked example against actual equipment, invocation, membership and dispatch."""
    date = pd.Timestamp(case["interval_end"]).tz_localize(None)
    outage, family, eqid = "985616", "N-BABU", "V_MURRAWRWF_FLT_100"
    paths = {name: ROOT / ("data/nos_regime_v1/" + name + ".parquet")
             for name in ("episodes", "episode_sets", "invocation_spells")}
    paths["complete_set_members"] = ROOT / "data/line_outage_risk_v1/complete_set_members.parquet"
    ep = pd.read_parquet(paths["episodes"], filters=[("OUTAGEID", "=", outage)]).squeeze(axis=0)
    if ep.withdrawn or ep.window_source != "actual" or not ep.actual_start <= date < ep.actual_end:
        raise ValueError("Historical episode does not confirm an in-service outage at this interval")
    linked = pd.read_parquet(paths["episode_sets"], filters=[("OUTAGEID", "=", outage), ("GENCONSETID", "=", family)])
    inv = pd.read_parquet(paths["invocation_spells"], filters=[("GENCONSETID", "=", family)])
    inv = inv.loc[inv.start.le(date) & inv.end.gt(date) & inv.INTERVENTION.eq("N") & inv.SYSTEMNORMAL.eq("0")]
    if len(inv) != 1 or not (linked.set_start.le(date) & linked.set_end.gt(date)).any():
        raise ValueError("Historical equipment-set link and invocation do not both cover the interval")
    members = pd.read_parquet(paths["complete_set_members"], filters=[("GENCONSETID", "=", family)])
    members["effective"] = pd.to_datetime(members.EFFECTIVEDATE)
    members["version"] = pd.to_numeric(members.VERSIONNO)
    version = members.loc[members.effective.le(date)].sort_values(["effective", "version"]).iloc[-1]
    effective = members.loc[members.effective.eq(version.effective) & members.version.eq(version.version)]
    if eqid not in set(effective.GENCONID):
        raise ValueError("Equation absent from effective outage-set version")
    eq = root.find(f'.//GenericConstraint[@ConstraintID="{eqid}"]')
    solution = _indexed(root, "ConstraintSolution", "ConstraintID")[eqid]
    compiled = next(c for c in case["constraints"] if c["id"] == eqid)
    if eq.get("Version") != solution.get("Version") or abs(compiled["slack"]) > .002 or abs(_num(solution, "MarginalValue")) < .01:
        raise ValueError("Named outage-linked bound did not bind in the archived physical solution")
    hashes = {}
    for path in paths.values():
        with path.open("rb") as stream:
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(outage_id=outage, equipment=ep.primary_description, equipment_key=ep.primary_asset,
                actual_start=ep.actual_start.isoformat(), actual_end=ep.actual_end.isoformat(),
                record_basis="Finalised historical equipment record", family=family,
                invocation_id=str(inv.iloc[0].INVOCATION_ID), invocation_start=inv.iloc[0].start.isoformat(),
                invocation_end=inv.iloc[0].end.isoformat(), membership_effective=version.effective.isoformat(),
                membership_version=int(version.version), equation=eqid, equation_version=eq.get("Version"),
                observed_lhs_mw=float(mms.at[eqid, "LHS"]), observed_rhs_mw=_num(solution, "RHS"),
                archived_marginal_value=_num(solution, "MarginalValue"), affected_duids=sorted(compiled["factors"]),
                source_hashes=hashes,
                assumption="Release only the combined Murra Warra wind-farm output bound. All other "
                           "historical equations, offers, reserve awards, demand and interconnector loss "
                           "curves stay at the selected case settings. A physical restoration could change "
                           "equipment states, limit values and the invoked replacement equations.")


def _matrix(rows, n):
    values, i, j = [], [], []
    for k, row in enumerate(rows):
        for column, value in row.items():
            if value:
                i.append(k)
                j.append(column)
                values.append(value)
    return coo_matrix((values, (i, j)), shape=(len(rows), n)).tocsr()


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("Controls require a finite numeric value")
    return float(value)


def _control_bounds(u, control):
    low, high = u["min_mw"], u["max_mw"]
    storage = u["storage_mwh"] is not None
    if control is not None:
        mode, value = control.get("mode"), _finite(control.get("mw"))
        if mode == "availability":
            if not 0 <= value <= u["availability_mw"]:
                raise ValueError(f"{u['duid']} availability must be between zero and its offered availability")
            high = min(high, value)
        elif mode == "fixed_output":
            if not low - 1e-8 <= value <= high + 1e-8:
                raise ValueError(f"{u['duid']} prescribed output is outside its ramp and bid bounds")
            low = high = value
        else:
            raise ValueError("Choose availability or fixed_output")
        if control.get("storage_mwh") is not None and not storage:
            raise ValueError(f"{u['duid']} has no case storage state")
    if storage:
        stored = _finite(control["storage_mwh"]) if control and control.get("storage_mwh") is not None else u["storage_mwh"]
        if not 0 <= stored <= u["max_storage_mwh"]:
            raise ValueError(f"{u['duid']} storage outside case MWh bounds")
        high = min(high, 12 * stored * u["export_efficiency"])
        low = max(low, -12 * (u["max_storage_mwh"] - stored) / u["import_efficiency"])
        if control is None:
            low = max(low, u["observed_mw"])
            high = min(high, u["observed_mw"])
        elif control["mode"] == "availability":
            # The capacity control is explicitly on the generation side.
            low = max(low, 0)
    if low > high + 1e-8:
        raise ValueError(f"{u['duid']} control conflicts with ramp, offered capacity or stored energy")
    return low, max(low, high)


def _loss(link, flow):
    left, value = link["loss_lower"], 0.0
    for right, slope in link["segments"]:
        value += slope * (min(max(flow, left), right) - min(max(0, left), right))
        left = right
    return value


def _network_bounds(case, unit_bounds):
    """Tighten each free link's knot domain using necessary consequences of the native equations."""
    intervals = dict(unit_bounds)
    refs = {u["duid"]: u["observed_mw"] for u in case["units"]}
    free = {l["ic"] for l in case["links"] if not l["fixed"]}
    for link in case["links"]:
        if link["ic"] in free:
            intervals[link["ic"]] = (link["lower"], link["upper"])
            refs[link["ic"]] = link["observed_mw"]
    for _ in range(3):
        for eq in case["constraints"]:
            factors = eq["factors"]
            touched = free.intersection(factors)
            if not touched:
                continue
            rhs = eq["slack"] + sum(a * refs[key] for key, a in factors.items())
            tolerance = abs(eq["allowed_violation"]) + .002001
            entries = {key: sorted((a * intervals[key][0], a * intervals[key][1])) for key, a in factors.items()}
            lowest = sum(e[0] for e in entries.values())
            highest = sum(e[1] for e in entries.values())
            for key in touched:
                a = factors[key]
                if abs(a) < 1e-10:
                    continue
                lower, upper = intervals[key]
                if eq["sense"] in ("LE", "EQ"):
                    v = (rhs + tolerance - (lowest - entries[key][0])) / a
                    if a > 0:
                        upper = min(upper, v)
                    else:
                        lower = max(lower, v)
                if eq["sense"] in ("GE", "EQ"):
                    v = (rhs - tolerance - (highest - entries[key][1])) / a
                    if a > 0:
                        lower = max(lower, v)
                    else:
                        upper = min(upper, v)
                if lower > upper + 1e-7:
                    raise ValueError(f"No feasible transfer under the specified controls ({key}, {eq['id']})")
                intervals[key] = (lower, max(upper, lower))
    return intervals


def _clear(costs, bounds, equalities, targets, inequalities, ceilings, curve_variables):
    """Solve convex loss curves; enforce adjacent segments when negative prices reward excess losses."""
    integer_columns = []
    restricted = set()
    while True:
        n = len(costs)
        e, g = _matrix(equalities, n), _matrix(inequalities, n)
        lp_bounds = list(bounds)
        if integer_columns:
            lower, upper = np.asarray(bounds).T
            integers = np.zeros(n)
            integers[integer_columns] = 1
            mip = milp(costs, integrality=integers, bounds=Bounds(lower, upper), constraints=[
                LinearConstraint(e, targets, targets), LinearConstraint(g, -np.inf, ceilings)],
                options={"mip_rel_gap": 1e-9, "time_limit": 60})
            if not mip.success:
                raise ValueError(f"Loss-segment selection failed ({mip.message})")
            for k in integer_columns:
                lp_bounds[k] = (round(mip.x[k]), round(mip.x[k]))
        result = linprog(costs, A_eq=e, b_eq=targets, A_ub=g, b_ub=ceilings, bounds=lp_bounds, method="highs")
        if not result.success:
            raise ValueError(f"No feasible dispatch for these inputs ({result.message})")
        failed = []
        for link, flow_column, weights, y in curve_variables:
            gap = abs(sum(result.x[k] * loss for k, loss in zip(weights, y)) - _loss(link, result.x[flow_column]))
            if gap > 1e-4:
                if link["ic"] in restricted:
                    raise ValueError("Loss-segment selection failed to reproduce the archived curve")
                failed.append((link, weights))
        if not failed:
            return result
        for link, weights in failed:
            restricted.add(link["ic"])
            # Binary-reflected Gray codes select one segment. Each interior breakpoint
            # can belong to either adjacent segment, which differ by exactly one bit.
            nseg = len(weights) - 1
            codes = [i ^ (i >> 1) for i in range(nseg)]
            for bit in range((nseg - 1).bit_length()):
                k = len(costs)
                integer_columns.append(k)
                costs.append(0.0)
                bounds.append((0, 1))
                ones, zeros = {k: -1.0}, {k: 1.0}
                for idx, w in enumerate(weights):
                    adjacent = {((codes[j] >> bit) & 1) for j in (idx - 1, idx) if 0 <= j < nseg}
                    if adjacent == {1}:
                        ones[w] = 1.0
                    if adjacent == {0}:
                        zeros[w] = 1.0
                inequalities.extend((ones, zeros))
                ceilings.extend((0.0, 1.0))


def _solve(case, controls, pec_capacity_mw=0):
    capacity = _finite(pec_capacity_mw)
    if capacity < 0 or capacity > 800:
        raise ValueError("Hypothetical PEC allowance must be 0–800 MW")
    units = {u["duid"]: u for u in case["units"]}
    requested = {}
    if not isinstance(controls, list):
        raise ValueError("controls must be a list")
    for c in controls:
        if not isinstance(c, dict) or c.get("duid") not in units or c["duid"] in requested:
            raise ValueError("Choose distinct DUIDs from this case")
        requested[c["duid"]] = c
    regions = list(case["observed_prices"])
    balances = {r: {} for r in regions}
    demand = dict.fromkeys(regions, 0.0)
    costs, bounds, equalities, targets, inequalities, ceilings = [], [], [], [], [], []
    columns, reference = {}, {}

    def variable(cost, low, high):
        idx = len(costs)
        costs.append(cost)
        bounds.append((low, high))
        return idx

    unit_bounds = {uid: _control_bounds(u, requested.get(uid)) for uid, u in units.items()}
    tightened = _network_bounds(case, unit_bounds)
    for uid, u in units.items():
        low, high = unit_bounds[uid]
        q = columns[uid] = variable(0, low, high)
        reference[uid] = u["observed_mw"]
        balances[u["region"]][q] = 1.0
        demand[u["region"]] += u["observed_mw"]
        offer_row = {q: 1}
        for sign, volume, price in u["bands"]:
            if (sign == -1 and low >= 0) or (sign == 1 and high <= 0):
                continue
            bid = variable(sign * price, 0, volume)
            offer_row[bid] = -sign
        equalities.append(offer_row)
        targets.append(0.0)
    curve_variables = []
    for link in case["links"]:
        if link["fixed"]:
            continue
        name, obs = link["ic"], link["observed_mw"]
        lower, upper = tightened[name]
        q = columns[name] = variable(0, lower, upper)
        reference[name] = obs
        knots = [lower] + [right for right, _ in link["segments"] if lower < right < upper] + [upper]
        y = [_loss(link, value) for value in knots]
        weights = [variable(0, 0, 1) for _ in knots]
        curve_variables.append((link, q, weights, y))
        equalities.append(dict.fromkeys(weights, 1.0))
        targets.append(1.0)
        flow_row = {w: x for w, x in zip(weights, knots)}
        flow_row[q] = -1.0
        equalities.append(flow_row)
        targets.append(0.0)
        for region, flow_sign, share in ((link["source"], -1, link["loss_share"]),
                                         (link["sink"], 1, 1 - link["loss_share"])):
            balances[region][q] = flow_sign
            balances[region].update({w: -share * loss for w, loss in zip(weights, y)})
            demand[region] += flow_sign * obs - share * _loss(link, obs)
    if capacity:
        q = columns[PEC] = variable(0, -capacity, capacity)
        balances["NSW1"][q] = -1
        balances["SA1"][q] = 1
    for r in regions:
        equalities.append(balances[r])
        targets.append(demand[r])
    network_rows = []
    for eq in case["constraints"]:
        row = {columns[key]: val for key, val in eq["factors"].items()}
        endpoint = eq["slack"] + sum(reference[k] * v for k, v in eq["factors"].items())
        tol = abs(eq["allowed_violation"]) + .002  # Solution tables round to five decimals.
        if eq["sense"] in ("LE", "EQ"):
            inequalities.append(row)
            ceilings.append(endpoint + tol)
            network_rows.append(eq["id"])
        if eq["sense"] in ("GE", "EQ"):
            inequalities.append({k: -v for k, v in row.items()})
            ceilings.append(-endpoint + tol)
            network_rows.append(eq["id"])
    result = _clear(costs, bounds, equalities, targets, inequalities, ceilings, curve_variables)
    flows, loss_error = {}, {}
    for l in case["links"]:
        name, obs = l["ic"], l["observed_mw"]
        flows[name] = obs if l["fixed"] else float(result.x[columns[name]])
    for l, q, weights, y in curve_variables:
        loss_error[l["ic"]] = abs(sum(result.x[k] * v for k, v in zip(weights, y)) - _loss(l, flows[l["ic"]]))
    if capacity:
        flows[PEC] = float(result.x[columns[PEC]])
    shadow = {}
    for name, dual in zip(network_rows, result.ineqlin.marginals):
        if abs(dual) >= .01:
            shadow[name] = max(shadow.get(name, 0.0), abs(float(dual)))
    return dict(prices=dict(zip(regions, map(float, result.eqlin.marginals[-len(regions):]))), flows=flows,
                dispatch={uid: float(result.x[columns[uid]]) for uid in units},
                binding_equations=sorted(shadow, key=shadow.get, reverse=True),
                max_loss_curve_error_mw=float(max(loss_error.values(), default=0.0)))


def _scenario(case, baseline, result, controls, cap, gate, key="custom", label="Edited generator scenario"):
    units = {u["duid"]: u for u in case["units"]}
    stored_energy = {}
    for c in controls:
        uid = c["duid"]
        u = units[uid]
        if u["storage_mwh"] is not None:
            start = c.get("storage_mwh") if c.get("storage_mwh") is not None else u["storage_mwh"]
            power = result["dispatch"][uid]
            end = start - max(power, 0) / (12 * u["export_efficiency"]) + max(-power, 0) * u["import_efficiency"] / 12
            stored_energy[uid] = {"start_mwh": start, "end_mwh": end}
    return dict(scenario_id=key, label=label,
                status="exploratory_baseline_failed" if not gate else "conditional_replay",
                gate_pass=gate, controls=controls, pec_capacity_mw=cap, prices=result["prices"],
                flows=result["flows"], delta_prices={r: v - baseline["prices"][r] for r, v in result["prices"].items()},
                delta_flows={i: v - baseline["flows"].get(i, 0) for i, v in result["flows"].items()},
                dispatch={c["duid"]: result["dispatch"][c["duid"]] for c in controls},
                storage=stored_energy,
                binding_equations=result["binding_equations"],
                newly_binding=sorted(set(result["binding_equations"]) - set(baseline["binding_equations"])),
                released=sorted(set(baseline["binding_equations"]) - set(result["binding_equations"])),
                max_loss_curve_error_mw=result["max_loss_curve_error_mw"])


def _audit(case, baseline):
    price_errors = {r: baseline["prices"][r] - p for r, p in case["observed_prices"].items()}
    flow_errors = {l["ic"]: baseline["flows"][l["ic"]] - l["observed_mw"] for l in case["links"] if not l["fixed"]}
    p = max(map(abs, price_errors.values()))
    f = max(map(abs, flow_errors.values()))
    return dict(price_max_error=p, flow_max_error=f, price_errors=price_errors, flow_errors=flow_errors,
                gate_pass=p <= PRICE_GATE and f <= FLOW_GATE and baseline["max_loss_curve_error_mw"] <= 1e-4)


def _constraint_cache():
    archive = next((ROOT / "data/constraint_pilot/raw").glob("*DISPATCHCONSTRAINT*202602*.zip"))
    digest = hashlib.sha256()
    with archive.open("rb") as inp:
        for chunk in iter(lambda: inp.read(1024 * 1024), b""):
            digest.update(chunk)
    dates = { (pd.Timestamp(day) + pd.Timedelta(hours=4, minutes=n * 5)).strftime("%Y/%m/%d %H:%M:%S")
              for day, start in WINDOWS.items() for n in range(start, start + 24, 6)}
    sha = digest.hexdigest()
    cache = DATA / ("replay_lhs_" + sha[:16] + ".parquet")
    if cache.is_file():
        table = pd.read_parquet(cache)
        if set(table.SETTLEMENTDATE) == dates:
            return table, sha
    chunks = []
    with ZipFile(archive) as z, z.open(z.namelist()[0]) as stream:
        stream.readline()
        header = next(csv.reader([stream.readline().decode().strip()]))
        header[:4] = ["record", "package", "table", "schema"]
        for chunk in pd.read_csv(stream, names=header, usecols=["SETTLEMENTDATE", "CONSTRAINTID", "LHS", "RHS", "INTERVENTION", "RUNNO"],
                                 chunksize=250000, low_memory=False):
            use = chunk.SETTLEMENTDATE.isin(dates) & chunk.INTERVENTION.eq(0) & chunk.RUNNO.eq(1)
            chunks.append(chunk.loc[use])
    table = pd.concat(chunks, ignore_index=True)
    if set(table.SETTLEMENTDATE) != dates:
        raise ValueError("Missing native constraint intervals")
    table.to_parquet(cache, index=False)
    return table, sha


def _presets(case):
    yield "baseline", "Archived operating conditions", [], 0.0
    available = sorted((u for u in case["units"] if u["storage_mwh"] is None and u["observed_mw"] > u["min_mw"] + 2),
                       key=lambda u: u["observed_mw"] - u["min_mw"], reverse=True)
    for region in case["observed_prices"]:
        selected = next((u for u in available if u["region"] == region), None)
        if selected:
            mw = round(max(selected["min_mw"] + .1, selected["observed_mw"] - 25), 3)
            yield "avail_" + selected["duid"], f"{selected['duid']} availability to {mw:g} MW", [
                dict(duid=selected["duid"], mode="availability", mw=mw)], 0.0
    for cap in (150.0, 350.0, 800.0):
        yield f"pec_{int(cap)}", f"Hypothetical NSW–SA path ±{cap:g} MW", [], cap


def _outage_preset(case, baseline):
    evidence = case["outage_bound"]
    eqid = evidence["equation"]
    if eqid not in baseline["binding_equations"]:
        raise ValueError("Archived outage bound is inactive in the calibrated re-clear")
    released = [e for e in case["constraints"] if e["id"] != eqid]
    if len(released) != len(case["constraints"]) - 1:
        raise ValueError("Expected one identified outage equation")
    result = _solve({**case, "constraints": released}, [])
    row = _scenario(case, baseline, result, [], 0.0, True, "release_outage_bound",
                    f"Release {evidence['family']} outage-linked wind output bound")
    row["outage_evidence"] = evidence
    row["affected_dispatch_mw"] = {uid: {"baseline": baseline["dispatch"][uid], "released": result["dispatch"][uid]}
                                   for uid in evidence["affected_duids"]}
    return row


def build():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    lhs, lhs_sha = _constraint_cache()
    solver_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    cases = []
    for xml, name, sha, path in _retained_cases():
        stamp = pd.Timestamp(xml.find(".//Period").get("PeriodID")).strftime("%Y/%m/%d %H:%M:%S")
        native = lhs.loc[lhs.SETTLEMENTDATE.eq(stamp)].set_index("CONSTRAINTID", verify_integrity=True)
        case = _case(xml, name, sha, path, native)
        item = {k: case[k] for k in ("case_id", "interval_end", "source", "member", "sha256", "observed_prices")}
        item["model_sha256"] = _store_case(case)
        checkpoint = DATA / f"replay_result_{item['model_sha256']}_{solver_sha}.json"
        if checkpoint.is_file():
            cases.append(json.loads(checkpoint.read_bytes()))
            continue
        item.update(observed_flows={l["ic"]: l["observed_mw"] for l in case["links"]},
                    units=[{k: v for k, v in u.items() if k not in ("bands", "import_efficiency", "export_efficiency")} for u in case["units"]],
                    active_equations=len(case["constraints"]), scenarios=[])
        try:
            baseline = _solve(case, [])
            item.update(_audit(case, baseline))
            for key, label, controls, cap in _presets(case):
                if key != "baseline" and not item["gate_pass"]:
                    continue
                try:
                    result = _solve(case, controls, cap) if controls or cap else baseline
                    row = _scenario(case, baseline, result, controls, cap, item["gate_pass"], key, label)
                except ValueError as exc:
                    row = dict(scenario_id=key, label=label, controls=controls, pec_capacity_mw=cap,
                               status="solver_unavailable" if "selection failed" in str(exc) else "infeasible",
                               reason=str(exc))
                item["scenarios"].append(row)
            if item["gate_pass"] and "outage_bound" in case:
                item["scenarios"].append(_outage_preset(case, baseline))
        except ValueError as exc:
            item.update(gate_pass=False, price_max_error=None, flow_max_error=None, reason=str(exc))
        cases.append(item)
        _atomic_write(checkpoint, json.dumps(item, allow_nan=False, separators=(",", ":")).encode("utf-8"))
    catalog = dict(method=METHOD, limits=LIMITS, cases=cases, constraint_archive_sha256=lhs_sha, solver_sha256=solver_sha,
                   gate={"max_regional_price_error_aud_mwh": PRICE_GATE, "max_free_flow_error_mw": FLOW_GATE,
                         "max_loss_curve_error_mw": 1e-4, "held_flow": "T-V-MNSP1"},
                   sampling="First, seventh, thirteenth and nineteenth intervals of each prior RHS-study two-hour window. Two windows were originally selected for congestion.")
    _write_catalog(catalog)
    return catalog


def _atomic_write(path, raw):
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)


def _store_case(case):
    raw = json.dumps(case, allow_nan=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    _atomic_write(DATA / f"replay_{case['case_id']}_{digest}.json", raw)
    return digest


def _write_catalog(catalog):
    _atomic_write(EVIDENCE / "replay_catalog.json",
                  json.dumps(catalog, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8"))


def _catalog_case(case_id, evidence_dir):
    catalog = json.loads(((Path(evidence_dir) if evidence_dir else EVIDENCE) / "replay_catalog.json").read_text(encoding="utf-8"))
    for case in catalog["cases"]:
        if case["case_id"] == case_id:
            return case
    raise ValueError("Unknown archived case")


def query(case_id, scenario_id, evidence_dir=None):
    case = _catalog_case(case_id, evidence_dir)
    for s in case["scenarios"]:
        if s["scenario_id"] == scenario_id:
            return dict(case_id=case_id, interval_end=case["interval_end"], limits=LIMITS, **s)
    raise ValueError("Unknown scenario for this archived case")


def custom(case_id, controls, pec_capacity_mw=0, evidence_dir=None):
    entry = _catalog_case(case_id, evidence_dir)
    digest = entry.get("model_sha256")
    path = DATA / (f"replay_{entry['case_id']}_{digest}.json" if digest else f"replay_{entry['case_id']}.json")
    raw = path.read_bytes()
    if digest and hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Compiled replay input hash no longer matches this catalog")
    case = json.loads(raw)
    base = _solve(case, [])
    result = _solve(case, controls, pec_capacity_mw)
    return dict(case_id=case_id, interval_end=case["interval_end"], limits=LIMITS,
                **_scenario(case, base, result, controls, pec_capacity_mw, _audit(case, base)["gate_pass"]))


if __name__ == "__main__":
    catalog = build()
    print(json.dumps([{k: c.get(k) for k in ("case_id", "gate_pass", "price_max_error", "flow_max_error", "reason")}
                      for c in catalog["cases"]], indent=2))
