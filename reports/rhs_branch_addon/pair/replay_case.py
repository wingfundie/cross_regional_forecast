"""Replay the paired Basslink branch terms against anonymous NEMDE and MMS."""

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass

import pandas as pd

from extract_dispatch import ABLE, CACHE, DIAGNOSTICS, OUT, ROOT, UNABLE

sys.path.insert(0, str(ROOT))
from scripts.rhs_cases import BASE, WINDOWS, selected_files
from scripts.rhs_inventory import CASE_URL, load_case

SWAMP = -10_000.0
OFF_EQUATION = "X_BL_MAIN_MAXAVL_OFF"
ON_EQUATION = "X_BL_MAIN_MAXAVL_ON"
SNAP_OFFSET = 20_000.0


@dataclass(frozen=True)
class Gate:
    flow: float
    previous_target: float
    offered_availability_to_vic: float
    frequency_controller: int
    tas_50hz: int
    reduced_voltage_mode: int

    def offsets(self):
        headroom = -self.flow - 50 if self.flow <= 0 else self.offered_availability_to_vic - self.flow
        off_test = (
            headroom > 0.5 and abs(self.previous_target) > 50 and abs(self.flow) > 50
            and self.frequency_controller == 1 and self.tas_50hz == 0 and self.reduced_voltage_mode == 0
        )
        on_test = (
            headroom >= 0.5 and abs(self.previous_target) >= 50.0001 and abs(self.flow) >= 50.0001
            and self.frequency_controller == 1 and self.tas_50hz == 0 and self.reduced_voltage_mode == 0
        )
        active_on_offset = 50.0 if self.flow <= 0 else -self.offered_availability_to_vic
        return (SWAMP if off_test else 0.0001, active_on_offset if on_test else SWAMP)


def value_rows(case):
    return {
        (group.get("SpdType"), element.get("SpdID")): element.attrib
        for group in case.iter("ConstraintScadaData") for element in group.iter("ScadaValues")
    }


def gate_inputs(case, solution):
    definitions = {
        "flow": ("I", "T-V-MNSP1"),
        "previous_target": ("A", "BL_PREVDI_TARGET"),
        "frequency_controller": ("W", "BL_FREQ_ONSTATUS"),
        "tas_50hz": ("S", "BL_TAS50HZ_ONSTATUS"),
        "reduced_voltage_mode": ("S", "BL_RVM_STATUS"),
    }
    rows = value_rows(case)
    captured = {}
    metadata = {}
    for field, key in definitions.items():
        row = rows[key]
        captured[field] = float(row["Value"])
        metadata.update({f"{field}_{name}": row.get(name, "") for name in
                         ("EMS_TimeStamp", "EMS_Good", "EMS_Replaced", "Can_Use_Value")})
    raw_controller = captured.pop("frequency_controller")
    selected_switch = float(solution.get("SwitchRunBestStatus"))
    assert {raw_controller, selected_switch, captured["tas_50hz"], captured["reduced_voltage_mode"]} <= {0, 1}
    offer = case.find('.//InterconnectorPeriod[@InterconnectorID="T-V-MNSP1"]/MNSPOfferCollection/MNSPOffer[@RegionID="VIC1"]')
    if offer is None:
        offer, = [item for item in case.find('.//InterconnectorPeriod[@InterconnectorID="T-V-MNSP1"]').iter("MNSPOffer")
                  if item.get("RegionID") == "VIC1"]
    gate = Gate(**captured, offered_availability_to_vic=float(offer.get("MaxAvail")), frequency_controller=selected_switch)
    return gate, raw_controller, metadata


def read_case(case, label, member, member_hash, url, dispatch):
    solution, = [item for item in case.iter("PeriodSolution") if item.get("Intervention") == "0"]
    time = pd.Timestamp(solution.get("PeriodID"))
    gate, raw_frequency, metadata = gate_inputs(case, solution)
    off, on = gate.offsets()
    raw_off, raw_on = Gate(**dict(asdict(gate), frequency_controller=raw_frequency)).offsets()
    solutions = {
        item.get("ConstraintID"): item.attrib
        for item in case.iter("ConstraintSolution") if item.get("Intervention") == "0"
    }
    formulations = {
        item.get("EquationID"): (item.get("EffectiveDate"), item.get("VersionNo"))
        for item in case.iter("GenericEquation")
        if item.get("EquationID") in {OFF_EQUATION, ON_EQUATION}
    }
    assert formulations == {key: ("2014-11-24T00:00:00+10:00", "1") for key in (OFF_EQUATION, ON_EQUATION)}
    pair_terms = []
    for key in (UNABLE, ABLE):
        equation = case.find(f'.//GenericConstraint[@ConstraintID="{key}"]')
        assert equation.get("EffectiveDate") == "2013-08-21T00:00:00+10:00" and equation.get("VersionNo") == "1"
        pair_terms.append([term.attrib for term in equation.iter("RHSTerm")])
    assert pair_terms[0][:-1] == pair_terms[1][:-1] and len(pair_terms[0]) == len(pair_terms[1]) == 6
    assert [terms[-1].get("SpdID") for terms in pair_terms] == [OFF_EQUATION, ON_EQUATION]
    result = {key: float(solutions[key]["RHS"]) for key in (ABLE, UNABLE, *DIAGNOSTICS) if key in solutions}
    mms = dispatch.loc[time.tz_localize(None)]
    return dict(
        time=time.isoformat(), window=label, source_url=url, member=member, member_sha256=member_hash,
        **asdict(gate), **metadata, raw_frequency_controller=raw_frequency,
        mms_off_version=mms.loc[UNABLE, "GENCONID_VERSIONNO"], mms_on_version=mms.loc[ABLE, "GENCONID_VERSIONNO"],
        mms_off_effective=mms.loc[UNABLE, "GENCONID_EFFECTIVEDATE"], mms_on_effective=mms.loc[ABLE, "GENCONID_EFFECTIVEDATE"],
        mms_off_rhs=mms.loc[UNABLE, "RHS"], mms_on_rhs=mms.loc[ABLE, "RHS"],
        off_native=result[UNABLE], on_native=result[ABLE],
        off_offset=off, on_offset=on, raw_controller_off_offset=raw_off, raw_controller_on_offset=raw_on,
        off_datasnap=result.get(DIAGNOSTICS[0], float("nan")) - SNAP_OFFSET,
        on_datasnap=result.get(DIAGNOSTICS[1], float("nan")) - SNAP_OFFSET,
        mms_rhs_difference=mms.loc[ABLE, "RHS"] - mms.loc[UNABLE, "RHS"],
        rebuilt_rhs_difference=on - off,
    )


def main():
    dispatch = pd.read_parquet(CACHE / "dispatch_202602.parquet").set_index(["time", "CONSTRAINTID"])
    case, source = load_case()
    rows = [read_case(case, "Existing inventory case", source["member"], source["member_sha256"], CASE_URL, dispatch)]
    for label, day, first, _ in WINDOWS:
        for member, xml in selected_files(day, range(first, first + 24)):
            rows.append(read_case(
                ET.fromstring(xml), label, member, hashlib.sha256(xml).hexdigest(),
                BASE + f"NemSpdOutputs_{day}_loaded.zip", dispatch,
            ))
    positive_flow_day = "20260204"
    for member, xml in selected_files(positive_flow_day, range(161, 173)):
        rows.append(read_case(
            ET.fromstring(xml), "Positive-flow transition", member, hashlib.sha256(xml).hexdigest(),
            BASE + f"NemSpdOutputs_{positive_flow_day}_loaded.zip", dispatch,
        ))
    columns = pd.DataFrame(rows).sort_values("time")
    errors = {
        name: float((columns[first] - columns[second]).abs().max())
        for name, first, second in [
            ("off_offset_max_error_mw", "off_offset", "off_datasnap"),
            ("on_offset_max_error_mw", "on_offset", "on_datasnap"),
            ("pair_difference_max_error_mw", "mms_rhs_difference", "rebuilt_rhs_difference"),
            ("off_native_mms_max_difference_mw", "off_native", "mms_off_rhs"),
            ("on_native_mms_max_difference_mw", "on_native", "mms_on_rhs"),
        ]
    }
    assert len(columns) == 85 and columns[["off_datasnap", "on_datasnap"]].notna().all().all()
    assert all(error <= 0.00005 for error in errors.values())
    columns.to_csv(OUT / "case_replay.csv", index=False, lineterminator="\n")
    binary_change = columns.raw_controller_on_offset.gt(SWAMP).ne(columns.on_offset.gt(SWAMP))
    switches = columns.on_offset.gt(SWAMP)
    by_window = columns.groupby("window", sort=False)
    transitions = by_window.on_offset.transform(lambda x: x.gt(SWAMP).diff().eq(True))
    new_range_files = list((ROOT / "data/rhs_replay/cases" / positive_flow_day).glob("range_*"))
    range_cache = []
    for path in sorted([*new_range_files, ROOT / "data/rhs_replay/cases" / positive_flow_day / "zip_tail.bin"]):
        range_cache.append(dict(file=path.relative_to(ROOT).as_posix(), bytes=path.stat().st_size,
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    summary = dict(
        cases=len(columns), windows={label: len(group) for label, group in by_window},
        able_cases=int(switches.sum()), unable_cases=int((~switches).sum()),
        within_window_observed_branch_changes=int(transitions.sum()),
        raw_controller_substitution_wrong_branch=int(binary_change.sum()),
        independently_checked_statuses="Metered flow, previous target, offered availability, SCADA and selected switch input.",
        new_positive_window_range_cache=range_cache, **errors,
    )
    (OUT / "case_replay_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return columns


if __name__ == "__main__":
    main()
