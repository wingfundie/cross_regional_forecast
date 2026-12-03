"""Generate the archived RHS dependency registers and lead-time routes offline."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple
from zipfile import ZipFile


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
INVENTORY = ROOT / "reports/rhs_replay/inventory"
DUDETAIL = ROOT / "data/constraint_basslink_2y/raw/PUBLIC_ARCHIVE#DUDETAILSUMMARY#FILE01#202602010000.zip"
DISPATCHIS = ROOT / "data/rhs_replay/inventory/dispatchis.zip"
CASE_AT = "2026/02/04 04:05:00"
SELECTED = (
    "V::S_NIL_MAXG_1", "N::Q_NIL_KC", "DATASNAP_TE_967_1",
    "F_MAIN+NIL_MG_R60", "F_MAIN++NIL_MG_R60",
)
EXTERNAL = frozenset("ASERMINWT")
RESOLVED = {"observed", "case_entered_value", "case_initial_mw", "case_offer_value",
            "derived_inputs_joint_rhs_check"}
INTERNAL = {
    "C": "Versioned constant or literal; use exact formulation effective at delivery and available by issue",
    "G": "Group result; recursively retain its same-owner GroupTerm children and stack",
    "U": "Stack operation; consumes or rearranges previously computed terms",
    "X": "Shared generic equation; recursively retain its exact loaded version and occurrence path",
}


class Route(NamedTuple):
    route_key: str
    source_candidate_8_14d: str
    source_candidate_15_56d: str
    fallback: str
    role_and_materiality: str


ROUTES = {
    "A": Route("analog", "Issued physical proxy keyed to the same asset and measurement definition; retain issue and receipt",
               "Matched historical load, dispatch or topology scenarios; no direct future SCADA",
               "Calibrate a conditional analogue by asset and branch or retain an unresolved range",
               "Analog may carry physical flow, load, generation, reactive power or even integer status; perturb the exact input"),
    "S": Route("status", "As-issued NOS booking with exact equipment and set mapping; use as scenario weight",
               "Revision-aware NOS booked topology and independent forced-outage alternatives",
               "Run feasible states separately; retain unknown state when switch/protection mapping is unresolved",
               "Status can change branch or enablement; a booking is not the future EMS bit"),
    "E": Route("entered", "Dated public instruction or an independently matched issued monitor, if one exists",
               "Only a scheduled, dated and received instruction carries through; otherwise scenario",
               "Keep last eligible setting while valid and run an override or unresolved case",
               "Code E includes constants, operator adjustments, forecasts and ratings; confirm the exact value definition"),
    "R": Route("regional_demand", "Issued client regional load ensemble if receipted; AEMO ST PASA only covers near origins and limited edge intervals",
               "Longer-range client regional demand scenarios and MT PASA daily adequacy demand context",
               "Match the delivery definitions using historical dispatch engine components, then run demand and loss scenarios",
               "Regional R combines demand, five-minute demand change, ADE and allocated initial losses in tested QNI case; same definition in another equation needs verification"),
    "I": Route("metered_flow", "Signed connector and topology trajectories from an issued network/dispatch scenario; public previous meters as labels and anchors",
               "Signed clock/season flows conditioned on outages and plausible regional balance scenarios",
               "Simulate alternative flow directions and initialize from an eligible prior meter; retain exact flow bounds",
               "Metered initial flow in named direction; distinguish it from the dispatch target and preserve sign"),
    "M": Route("from_region_offer", "Eligible private accepted MNSP offer and vintage if authorized, else outage and capacity scenarios",
               "Directional capability bounds and as-issued outage scenarios; latest eligible public offers supply priors",
               "Model distinct offer caps by direction and link state; keep private offer value unresolved",
               "From-region MNSP MaxAvail, a directional offer ceiling rather than dispatch or rating"),
    "N": Route("to_region_offer", "Eligible private accepted MNSP offer and vintage if authorized, else outage and capacity scenarios",
               "Directional capability bounds and as-issued outage scenarios; latest eligible public offers supply priors",
               "Model distinct offer caps by direction and link state; keep private offer value unresolved",
               "To-region MNSP MaxAvail, a directional offer ceiling rather than dispatch or rating"),
    "T": Route("unit_output", "DUID commitment and dispatch scenarios with available original-vintage MT PASA daily caps and local VRE forecasts",
               "DUID outage, energy and clock scenarios under original-vintage MT PASA caps and issued weather ensembles",
               "Use DUID-level clock/commitment ensemble. Check generator, load or battery sign, capacity, registration and no target-period actuals",
               "Trader InitialMW can decide largest loss or mode; availability and UIGF cap the simulated InitialMW, which remains dispatch-dependent"),
    "W": Route("switch_run", "Solve each eligible switch run with matched offers, equipment status and FCAS LHS; user-supplied operator scenario if available",
               "Maintain both modes and report the range from jointly coherent energy and FCAS branches",
               "Keep the winning run unresolved unless an exact/corroborated solver selection rule succeeds",
               "Request switch-run bit from the selected solution. A same-ID EMS status alone does not establish the winning run"),
    "rating": Route("equipment_rating", "SPD-matched NETWORK_STATICRATING plus confirmed effective application; asset-specific weather model for dynamic rating",
                    "Keep published dated application and rated seasonal/weather states; no exact future real-time or hand-dressed rating",
                    "Compare last eligible and standing fallback values under the documented rating application; stress weather and overrides",
                    "Historical NETWORK_REALTIMERATING captures applied MVA. An E match requires equipment, rating class, time, and vintage"),
    "rating_unconfirmed": Route("equipment_rating_unconfirmed", "Verify a dated NETWORK_RATING alias to Lismore line 9W1 LDSH, or model the entered-alert scenario using received lagged DATA_MMS_ALERT1 monitor labels",
                                "Use the applicable standing rating only after confirming alias and application. Otherwise keep distinct entered-alert scenarios",
                                "Preserve the archived entered value and the 1400 default separately. Confirm any related monitor only as a lagged value",
                                "EMS maps an LDSH tag to this alert. No standing SPD_ID match confirms the rating route"),
    "asefs": Route("rooftop_pv", "Eligible ROOFTOP_PV_FORECAST region/area at coverage edge, otherwise issue-time irradiance × distributed-PV capacity",
                   "Daylight, installed capacity and cloud/weather scenarios using the same region/area definition",
                   "Use a clear-sky envelope and historical cloud shares; keep separate measured controlled PV or hand dress",
                   "ASEFS2 entered PV input. Confirm region/area and sign against historical case before substituting a public rooftop product"),
    "local_load": Route("local_load", "Issued regional demand and electrical-footprint head calibrated on independently recovered lagged monitor labels",
                         "Regional demand scenarios and local electrical clock/season shares, fitted before issue",
                         "Use a range around local/regional shares with delivery-hour and seasonal condition; monitor only when release time is eligible",
                         "Local electrical load. Shared NEMDE branch can amplify or reuse the same point"),
    "serial": Route("serial_previous_target", "Previous interval of the same issued linked-dispatch trajectory or an eligible latest historic target for initialization",
                    "Joint signed flow, mode and target scenarios with temporal continuity",
                    "Run positive, zero and negative path regimes; observe prior-target publication and never substitute metered flow",
                    "Solver state from the previous dispatch interval, not I-type physical meter"),
    "generation": Route("analog_unit_output", "Commitment and output scenarios for the exact turbine or station; day-level MT PASA where DUID matches",
                        "Unit, station and outage scenarios under issue-time availability and fuel constraints",
                        "Use per-machine schedules and check for station aggregate double-counting",
                        "Physical individual gas/steam turbine MW that can set the maximum; plant DUID may aggregate turbines"),
    "override": Route("hand_dress", "Contemporaneously receipted operator instruction only if the exact signal is accessible",
                      "Normal and hand-dressed cases with separately stated ranges",
                      "Preserve the 10000 sentinel and any period gate. Keep future override unresolved without eligible instruction",
                      "Hand-dressed PV analog; swamped 10000 is a sentinel, not measured generation or forecast PV"),
    "clock": Route("period_flag", "Forecast-controlled calendar/period flag only after validating its scope, vintage and value; monitor labels remain lagged",
                   "Deterministic period index only if verified for the specific run; otherwise separate scenarios",
                   "Preserve exact archived 1 and test flag alternatives. Never infer flag solely from similar monitor name",
                   "Entered PERIOD_ID_01 gates the SA override path; case value is known at replay but generation rule remains unverified"),
    "branch_flow": Route("branch_loading", "Asset-level flow model for exact 6F line and terminal using issued topology, injections and flows",
                         "Conditional local flow scenarios under known/bounded topology and correlated regional injections",
                         "Use a matched flow distribution by topology. Retain the 6F observation key and don't substitute a connector aggregate",
                         "Buronga to Bundey line 6F, direct +1 MW/MW term on SA restrictive branch before its final bypass"),
    "count": Route("equipment_count", "NOS-confirmed outages tied to specific capacitor or inverter, and issue-time unit availability when relevant",
                   "Discrete availability cases under booked outages and failure scenarios",
                   "Run feasible integer counts and record the date-and-version mapping and state assumption",
                   "Analog integer count can switch formula branch; zero and missing quality/default are distinct"),
    "irradiance": Route("site_irradiance", "Issue-time site irradiance/cloud forecast plus solar geometry; classify daylight and near-trigger uncertainty",
                        "Solar geometry for daylight plus cloud and availability regime scenarios; verify exact sensor units and threshold",
                        "Bound the night/day branch and propagate sensor availability or near-zero alternatives",
                        "Horizontal irradiance enters a STEP gate; preserve sensor units and archived default"),
    "controlled_pv": Route("controlled_pv", "Dated SAPN telemetry or control instruction if accessible; eligible regional rooftop output only as covariate",
                           "Distributed PV and curtailment/control scenarios keyed to the SAPN footprint",
                           "Use issued rooftop estimate and calibrated local shares with a separate controlled-PV contribution",
                           "SAPN controlled non-market non-scheduled PV is its own additive component, distinct from E:SA_ASEFS2"),
    "electrical": Route("local_electrical_state", "Calibrated topology and injection scenarios for the exact EMS voltage, reactive or apparent-power measurement",
                        "Conditional terminal/substation distributions under booked topology and dispatch scenarios",
                        "Use an equipment-level analogue or a solved power-flow range. Preserve measurement unit and signed terminal",
                        "An electrical state that can change with reactive dispatch and topology even when regional MW is fixed"),
    "inertia": Route("inertia_proxy", "Exact dated inertia constants and scenarios for the contemporaneous online units and synchronous condensers",
                     "Issue-time unit availability and topology scenarios with distinct online-machine counts",
                     "Fit clock and season regimes on historical inertia and retain low-inertia branch alternatives",
                     "The EMS inertia quantity needs its machine or area definition and unit verified"),
    "analog_availability": Route("analog_availability", "Map the EMS point to exact units/equipment. Apply receipted availability or outage as a scenario",
                                  "Joint outage, commitment and equipment availability scenarios",
                                  "Run count, online and unavailable alternatives with documented thresholds",
                                  "Availability or online state is carried as analog in the EMS metadata"),
}

OVERRIDES = {
    ("A", "TERRANORA_LOAD"): "local_load", ("A", "SE_SUMLOAD_MW"): "local_load",
    ("A", "BL_PREVDI_TARGET"): "serial", ("A", "MW_BU_6F"): "branch_flow",
    ("A", "SA_ASEFS2_DEF_HDRESS"): "override", ("A", "SA_SAPN_CONTRL_PV"): "controlled_pv",
    ("E", "PERIOD_ID_01"): "clock", ("E", "DATA_MMS_ALERT1"): "rating_unconfirmed",
    **{("A", tag): "generation" for tag in ("MW_PPT_GT11", "MW_PPT_GT12", "MW_PPT_ST18")},
    **{("A", tag): "count" for tag in ("NO_OF_BLKRG_CAP_IS", "NO_TBSF1_INV")},
    **{("A", tag): "irradiance" for tag in ("BNGSF1_IRAD_H", "BNGSF2_IRAD_H", "TBSF1_IRAD_H")},
}

ANALOG_TAGS = {
    **dict.fromkeys(("MVA", "SMVA", "MVAR", "KV"), "electrical"),
    **dict.fromkeys(("ON", "NIAV", "UNAV", "NO"), "analog_availability"),
    "INER": "inertia",
}

ROLES = {
    ("N::Q_NIL_KC", "TERRANORA_LOAD"): "Additional linear local-load contribution: -0.6394 MW/MW",
    ("X_N::Q_KPP_1_DS", "TERRANORA_LOAD"): "Local load also enters the squared (flow + load) term with -0.001 multiplier",
    ("X_N::Q_KPP_1_DS", "N-Q-MNSP1"): "Signed Terranora initial flow enters the squared sum; preserve joint flow and load",
    ("X_N::Q_KPP_1_DS", "NSW1"): "-2.39 MW RHS per +100 MW exact NSW R with other terms fixed",
    ("X_N::Q_KPP_1_DS", "QLD1"): "+5.24 MW RHS per +100 MW exact QLD R with other terms fixed",
    ("DATASNAP_TE_967_1", "TERRANORA_LOAD"): "RHS - 10000 recovers chosen local-load point at published precision; lag at issue",
    ("V::S_NIL_MAXG_1", "SE_SUMLOAD_MW"): "+2.13 MW RHS per +1 MW southeast load with restrictive branch fixed",
    ("V::S_NIL_MAXG_1", "NO_OF_BLKRG_CAP_IS"): "Direct input to final branch comparison; retain discrete capacitor states",
    ("X_SA_DAY", "NO_TBSF1_INV"): "Availability count goes through STEP alongside site irradiance",
}


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def csv_bytes(rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode()


def duid_metadata():
    entries = defaultdict(list)
    with ZipFile(DUDETAIL) as archive, archive.open(archive.namelist()[0]) as stream:
        rows = csv.reader(io.TextIOWrapper(stream, encoding="cp1252", newline=""))
        next(rows)
        fields = next(rows)[4:]
        for row in rows:
            if row[0] != "D":
                continue
            record = dict(zip(fields, row[4:]))
            if record["START_DATE"] <= CASE_AT and (not record["END_DATE"] or CASE_AT < record["END_DATE"]):
                entries[record["DUID"]].append(record)
    result = {}
    for duid, records in entries.items():
        newest = max(r["START_DATE"] for r in records)
        matches = [r for r in records if r["START_DATE"] == newest]
        if len(matches) == 1:
            result[duid] = matches[0]
    return result


def classify(point, units):
    kind, spd_id = point["spd_type"], point["spd_id"]
    route_key = ANALOG_TAGS.get(point["ems_ids"], kind) if kind == "A" else kind
    rating_candidate = kind == "E" and point["unit"].startswith("MVA (verify")
    if kind == "E" and spd_id.endswith("_ASEFS2"):
        route_key = "asefs"
    if rating_candidate:
        route_key = "rating"
    route_key = OVERRIDES.get((kind, spd_id), route_key)
    route = ROUTES[route_key]
    duid, _, cp = spd_id.partition(".")
    unit = units.get(duid, {}) if kind == "T" else {}
    if cp and unit.get("CONNECTIONPOINTID") != cp:
        unit = {}
    meaning = point["meaning"]
    if route_key == "asefs":
        meaning = "ASEFS2 entered PV value for " + spd_id.removesuffix("_ASEFS2")
    if kind == "T" and unit:
        meaning = f"Trader InitialMW for {duid}, {unit['STATIONID']} ({unit['DISPATCHTYPE']}, {unit['SCHEDULE_TYPE']})"
    availability = "Exact delivery input unavailable in audited public issue-time evidence"
    if route_key == "clock":
        availability = "Issue-time generation rule unresolved; archived case observation only"
    if route_key == "rating":
        availability = "Standing rating candidate if applicable and received; exact dynamic rating unknown"
    if route_key == "rating_unconfirmed":
        availability = "EMS tag candidate only; dated standing SPD match and issue-time source unconfirmed"
        point = dict(point, alternate_public_source="Lagged DISPATCHIS.CONSTRAINT[DATA_MMS_ALERT1].RHS minus 10000; verified in snapshot. Standing rating alias unconfirmed")
    return dict(point, meaning=meaning, historical_coverage=("located_or_jointly_reconciled"
                if point["historical_status"] in RESOLVED else "qualified_or_unresolved"),
                issue_time_evidence=availability, ems_rating_candidate=rating_candidate,
                register_basis="dispatch snapshot, 2026-02-04 04:05 NEM",
                registration_region=unit.get("REGIONID", ""), station_id=unit.get("STATIONID", ""),
                dispatch_type=unit.get("DISPATCHTYPE", ""), schedule_type=unit.get("SCHEDULE_TYPE", ""),
                connection_point=unit.get("CONNECTIONPOINTID", ""),
                registration_lastchanged=unit.get("LASTCHANGED", ""), **route._asdict())


def walk(programs, owner, parent_path=(), ancestors=()):
    if owner in ancestors:
        raise ValueError(f"Cyclic shared reference: {ancestors + (owner,)}")
    for term in programs[owner]:
        term_path = (*parent_path, term["term_id"])
        yield term, term_path
        if term["spd_type"] == "X":
            target = ("shared", term["spd_id"])
            if target not in programs:
                raise ValueError(f"Missing shared equation: {target}")
            yield from walk(programs, target, term_path, (*ancestors, owner))


def equation_register(programs, points, equations):
    output = []
    keys = defaultdict(Counter)
    for equation in SELECTED:
        base = equations[equation]
        for term, path in walk(programs, ("constraint", equation)):
            kind, spd_id = term["spd_type"], term["spd_id"]
            key = (kind, spd_id)
            point = points.get(key, {})
            external = kind in EXTERNAL
            if external:
                if not point:
                    raise ValueError(f"Unregistered external term: {key}")
                keys[equation][key] += 1
            role = ROLES.get((term["owner_id"], spd_id), point.get("role_and_materiality", INTERNAL.get(kind, "")))
            output.append(dict(equation=equation, equation_effective_date=base["effective_date"],
                               equation_version=base["version"], term_path="/" + "/".join(path),
                               row_kind="external_input" if external else "program_instruction", **term,
                               snapshot_value=point.get("snapshot_value", ""),
                               historical_status=point.get("historical_status", "versioned_program"),
                               meaning=point.get("meaning", INTERNAL.get(kind, "")),
                               route_key=point.get("route_key", ""), branch_role=role))
    return output, keys


def qni_components():
    source = read_csv(INVENTORY / "region_components.csv")
    fields = {
        "InitialDemand": ("RegionInitialCondition.InitialDemand", "Issued local regional demand ensemble mapped to exact convention"),
        "DemandChange": ("RegionPeriod.DF", "Intraday demand trajectory and inferred five-minute change"),
        "ADE": ("RegionInitialCondition.ADE", "Residual distribution fitted on prior cases; zero may be a baseline"),
        "allocated_initial_loss_segment": ("InterconnectorInitialCondition.InitialMW and InterconnectorPeriod.LossModelID → Interconnector.LossModel.Segment",
                                           "Evaluate dated loss model on coherent signed connector flows and regional shares"),
    }
    return [dict(row, case_xml_field=fields[row["component"]][0],
                 route_8_56d=fields[row["component"]][1],
                 version_scope="N::Q_NIL_KC v1 joint regional replay only")
            for row in source if row["region"] in {"NSW1", "QLD1"} and row["component"] in fields]


def monitor_checks(programs, points):
    monitors = ("DATASNAP_TE_967_1", "DATA_MMS_ALERT1")
    dispatch = {}
    with ZipFile(DISPATCHIS) as archive:
        report, = [name for name in archive.namelist() if "_202602040405_" in name]
        with ZipFile(io.BytesIO(archive.read(report))) as member:
            name, = member.namelist()
            rows = csv.reader(io.StringIO(member.read(name).decode("cp1252")))
            cover = next(rows)
            generated = " ".join(cover[5:7])
            for row in rows:
                if row[1:3] != ["DISPATCH", "CONSTRAINT"]:
                    continue
                if row[0] == "I":
                    fields = row[4:]
                if row[0] == "D":
                    record = dict(zip(fields, row[4:]))
                    if record["CONSTRAINTID"] in monitors and record["INTERVENTION"] == "0" and record["RUNNO"] == "1":
                        dispatch[record["CONSTRAINTID"]] = record
    controls = []
    for monitor in monitors:
        first, second = programs[("constraint", monitor)]
        assert first["spd_type"] == "C" and not first["operation"] and not second["operation"]
        assert not first["group_term"] and not second["group_term"]
        record = dispatch[monitor]
        effective = second["effective_date"][:19].replace("T", " ").replace("-", "/")
        assert (effective, second["version"], CASE_AT) == (record["GENCONID_EFFECTIVEDATE"],
                                                          record["GENCONID_VERSIONNO"], record["SETTLEMENTDATE"])
        key = (second["spd_type"], second["spd_id"])
        observed = Decimal(points[key]["snapshot_value"])
        rhs = Decimal(record["RHS"])
        implied = (rhs - Decimal(first["multiplier"])) / Decimal(second["multiplier"])
        assert abs(implied - observed) <= Decimal("0.00001"), monitor
        controls.append(dict(monitor=monitor, effective_date=effective, version=second["version"],
                             spd_type=key[0], spd_id=key[1], interval_end_nem=CASE_AT,
                             constant_offset=first["multiplier"], multiplier=second["multiplier"],
                             case_input=observed, published_rhs=rhs, implied_input=implied,
                             absolute_difference=abs(implied - observed), missing_default=second["default_value"],
                             dispatchis_generated_nem=generated, source_member=report,
                             release_scope="Generated after this run cutoff. Lag requires measured receipt"))
    return controls


def build():
    source_names = ("terms.csv", "inputs.csv", "equations.csv", "dependencies.csv", "sources.json",
                    "summary.json", "region_components.csv", "region_validation.csv", "datasnap.csv")
    sources = [INVENTORY / name for name in source_names] + [DUDETAIL, DISPATCHIS]
    inputs = read_csv(INVENTORY / "inputs.csv")
    units = duid_metadata()
    points = {(r["spd_type"], r["spd_id"]): classify(r, units) for r in inputs}
    terms = read_csv(INVENTORY / "terms.csv")
    programs = defaultdict(list)
    for term in terms:
        programs[(term["owner_type"], term["owner_id"])].append(term)
    for owner, program in programs.items():
        assert len({(row["effective_date"], row["version"]) for row in program}) == 1, owner
        assert len({row["term_id"] for row in program}) == len(program), owner
        program.sort(key=lambda row: int(row["ordinal"]))
    equations = {e["equation"]: e for e in read_csv(INVENTORY / "equations.csv")}
    register, keys = equation_register(programs, points, equations)
    rels = defaultdict(set)
    for row in read_csv(INVENTORY / "dependencies.csv"):
        rels[row["equation"]].add((row["spd_type"], row["spd_id"]))
    counts = Counter(row["equation"] for row in register)
    summaries = []
    leaf_register = []
    for equation, key_counts in keys.items():
        active = equations[equation]
        assert set(key_counts) == rels[equation], equation
        assert len(key_counts) == int(active["external_inputs"]), equation
        for key, occurrences in sorted(key_counts.items()):
            leaf_register.append(dict(equation=equation, occurrences=occurrences, **points[key]))
        dtype = Counter(kind for kind, _ in key_counts)
        summaries.append(dict(equation=equation, effective_date=active["effective_date"],
                              version=active["version"], sense=active["relation"],
                              registered_program_rows=counts[equation], external_occurrences=sum(key_counts.values()),
                              distinct_external_inputs=len(key_counts), located_or_jointly_reconciled=sum(
                                  points[key]["historical_status"] in RESOLVED for key in key_counts),
                              qualified_or_unresolved=sum(points[key]["historical_status"] not in RESOLVED for key in key_counts),
                              input_type_counts=json.dumps(dtype, sort_keys=True),
                              invocation_set_ids=active["sets"], issue_valid_exact_delivery_inputs_verified=0))
    assert set(keys[SELECTED[-1]]) == set(keys[SELECTED[-2]])
    assert keys["N::Q_NIL_KC"]["A", "TERRANORA_LOAD"] == 2
    assert len({(r["equation"], r["term_path"]) for r in register}) == len(register)
    expected = json.loads((INVENTORY / "summary.json").read_text(encoding="utf-8"))
    assert len(terms) == expected["program_terms"]
    assert len(points) == expected["external_input_count"]
    assert sum(map(len, rels.values())) == expected["external_input_equation_pairs"]
    assert len(equations) == expected["active_in_period"]
    by_type = []
    for kind, count in sorted(expected["by_spd_type"].items()):
        matched = [p for key, p in points.items() if key[0] == kind]
        assert len(matched) == count
        by_type.append(dict(spd_type=kind, distinct_keys=count,
                            located_or_jointly_reconciled=sum(p["historical_status"] in RESOLVED for p in matched),
                            qualified_or_unresolved=sum(p["historical_status"] not in RESOLVED for p in matched),
                            distinct_equations_in_snapshot=sum(any(k[0] == kind for k in keys) for keys in rels.values()),
                            equation_input_pairs=sum(sum(k[0] == kind for k in keys) for keys in rels.values()),
                            ems_rating_candidates=sum(p["ems_rating_candidate"] for p in matched),
                            issue_valid_exact_delivery_inputs_verified=0, route_keys="|".join(sorted({p["route_key"] for p in matched}))))
    universe = []
    for equation, definition in equations.items():
        equation_keys = rels.get(equation, set())
        assert len(equation_keys) == int(definition["external_inputs"]), equation
        gaps = sum(points[key]["historical_status"] not in RESOLVED for key in equation_keys)
        assert gaps == int(definition["unresolved_inputs"]), equation
        universe.append(dict(definition, located_or_jointly_reconciled=len(equation_keys) - gaps,
                             per_input_route_counts=json.dumps(Counter(points[key]["route_key"] for key in equation_keys), sort_keys=True),
                             issue_valid_exact_delivery_external_inputs_verified=0))
    outputs = {
        "equation_program.csv": csv_bytes(register), "equation_leaves.csv": csv_bytes(leaf_register),
        "equation_coverage.csv": csv_bytes(summaries), "snapshot_input_routes.csv": csv_bytes(list(points.values())),
        "snapshot_input_coverage.csv": csv_bytes(by_type), "qni_regional_components.csv": csv_bytes(qni_components()),
        "snapshot_equation_coverage.csv": csv_bytes(universe),
        "monitor_inverse_checks.csv": csv_bytes(monitor_checks(programs, points)),
    }
    manifest = dict(case_interval=expected["interval"], case_cutoff=expected["cutoff"],
                    evidence_scope="One loaded dispatch case. Exact issue coverage measured only as verification in this audit.",
                    source_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                    output_sha256={name: hashlib.sha256(body).hexdigest() for name, body in outputs.items()})
    outputs["register_manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return outputs


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Rebuild in memory and verify all generated bytes")
    check = cli.parse_args().check
    for name, body in build().items():
        output = OUT / name
        if check:
            if not output.is_file() or output.read_bytes() != body:
                raise SystemExit(f"Output differs from frozen evidence: {output}")
        else:
            output.write_bytes(body)
        print(f"{'Verified' if check else 'Wrote'} {name}: {len(body):,} bytes")
