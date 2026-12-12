import csv
import io
import json
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from pd_washouts import bids


DAY = date(2026, 12, 5)
TARGET = "2026-12-05 04:30:00"
DAY_NATIVE = "2026/12/05 00:00:00"
FIRST_TIME = "2026/12/04 11:00:00"
PEAK_TIME = "2026/12/05 03:00:00"
FINAL_TIME = "2026/12/05 04:23:00"
MARKET_PRICES = (-1000, 100, 300, 500, 23200, 23200, 23200, 23200, 23200, 23200)
REGISTRY = {
    "UNIT1": {
        "REGIONID": "QLD1", "DISPATCHTYPE": "GENERATOR", "PARTICIPANTID": "PART",
        "technology": "gas", "controller": "Operator", "STARTTYPE": "FAST",
        "MINIMUM_ENERGY_PRICE": "-980", "MAXIMUM_ENERGY_PRICE": "22000",
    },
}


def offer(timestamp, version, reason, volumes, availability, *, direction="GEN", periods=((1, 288),)):
    identity = {"DUID": "UNIT1", "BIDTYPE": "ENERGY", "DIRECTION": direction}
    bands = {f"BANDAVAIL{i}": volume for i, volume in enumerate((*volumes, 0, 0, 0, 0, 0), 1)}
    return [
        ("BIDDAYOFFER", {
            **identity, "SETTLEMENTDATE": DAY_NATIVE, "OFFERDATE": timestamp,
            "VERSIONNO": version, "PARTICIPANTID": "PART", "REBIDEXPLANATION": reason,
            "MINIMUMLOAD": 10, "T1": 2, "T2": 5,
            "REBID_EVENT_TIME": "04:20:51", "REFERENCE_ID": f"REF{version}",
            **{f"PRICEBAND{i}": price for i, price in enumerate(MARKET_PRICES, 1)},
        }),
        *[
            ("BIDOFFERPERIOD_SPARSE", {
                **identity, "TRADINGDATE": DAY_NATIVE, "OFFERDATETIME": timestamp,
                "PERIODID": start, "PERIODIDTO": end, "MAXAVAIL": availability,
                "RAMPUPRATE": 6, "RAMPDOWNRATE": 4, **bands,
            })
            for start, end in periods
        ],
    ]


def tracker(timestamp, **fields):
    return ("OFFERTRK", {
        "DUID": "UNIT1", "BIDTYPE": "ENERGY", "BIDSETTLEMENTDATE": DAY_NATIVE,
        "BIDOFFERDATE": timestamp, **fields,
    })


def solution(cleared, **fields):
    return ("UNIT_SOLUTION", {
        "DUID": "UNIT1", "RUNNO": 1, "INTERVENTION": 0, "TOTALCLEARED": cleared,
        "INITIALMW": -5, "RAMPUPRATE": 120, "RAMPDOWNRATE": 60, "RAISE1SEC": 3,
        "INITIAL_ENERGY_STORAGE": 40, "ENERGY_STORAGE": 35, **fields,
    })


def write_zip(path, native_rows):
    grouped = defaultdict(list)
    for table, row in native_rows:
        grouped[table].append(row)
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["C", "NEMP.WORLD", "FIXTURE", "AEMO", "PUBLIC", "2026/12/06", "04:45:00"])
    for table, entries in grouped.items():
        columns = list(dict.fromkeys(key for row in entries for key in row))
        writer.writerow(["I", "FIXTURE", table, 1, *columns])
        for entry in entries:
            writer.writerow(["D", "FIXTURE", table, 1, *(entry.get(key) for key in columns)])
    with ZipFile(path, "w") as archive:
        archive.writestr("fixture.CSV", stream.getvalue())
    return path


class BidAnalysisTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.block = {
            "day": DAY.isoformat(), "target": TARGET, "region": "QLD1",
            "first_seq": "2026120418", "first_issue": "2026-12-04 12:32:00",
            "peak_seq": "2026120541", "peak_runno": "2", "peak_issue": "2026-12-05 04:02:00",
        }
        self.pd = [
            tracker(FIRST_TIME, PREDISPATCHSEQNO=self.block["first_seq"],
                    DATETIME="2026/12/05 05:30:00", PERIODID="2026120503"),
            tracker(PEAK_TIME, PREDISPATCHSEQNO=self.block["peak_seq"],
                    DATETIME="2026/12/05 04:30:00", PERIODID="2026120501"),
            solution(3, PREDISPATCHSEQNO=self.block["first_seq"], DATETIME=TARGET),
            solution(7, PREDISPATCHSEQNO=self.block["peak_seq"], DATETIME=TARGET, RUNNO=2),
            solution(800, PREDISPATCHSEQNO=self.block["peak_seq"], DATETIME=TARGET),
            solution(600, PREDISPATCHSEQNO="2026120542", DATETIME=TARGET),
        ]
        self.dispatch = [
            solution(i, SETTLEMENTDATE=f"2026/12/05 04:{i * 5:02d}:00")
            for i in range(1, 7)
        ] + [tracker(FINAL_TIME, SETTLEMENTDATE=TARGET, LASTCHANGED="2026/12/05 04:25:12")]
        self.offers = (
            offer(FIRST_TIME, 1, "Initial", (10, 10, 5, 30, 5), 40)
            + offer(PEAK_TIME, 2, "Raise quantity at 100", (10, 20, 5, 20, 5), 40)
            + offer("2026/12/05 04:14:00", 3, "No-op declaration", (10, 20, 5, 20, 5), 40)
            + offer(FINAL_TIME, 4, "Raise availability", (10, 35, 5, 15, 5), 45,
                    periods=((1, 5), (6, 288)))
            + offer("2026/12/05 04:28:00", 5, "Accepted after interval start", (10, 50, 5, 5, 0), 50)
        )
        self.bidmove = ("BIDPEROFFER_D", {
            "DUID": "UNIT1", "DIRECTION": "GEN", "BIDTYPE": "ENERGY",
            "BIDSETTLEMENTDATE": DAY_NATIVE, "OFFERDATE": FINAL_TIME, "VERSIONNO": 4,
            "INTERVAL_DATETIME": TARGET, "PERIODID": 6, "MAXAVAIL": 45,
            **{f"BANDAVAIL{i}": volume for i, volume in enumerate((10, 35, 5, 15, 5, 0, 0, 0, 0, 0), 1)},
        })

    def analyse(self, registry=REGISTRY):
        return bids.analyse(
            DAY, [self.block],
            [write_zip(self.root / "offers.zip", self.offers)],
            [write_zip(self.root / "pd.zip", self.pd)],
            [write_zip(self.root / "dispatch.zip", self.dispatch)],
            registry,
        )

    def test_same_delivery_bound_and_effective_cross_check(self):
        early_range = next(row for _, row in self.offers if row.get("PERIODIDTO") == 5)
        early_range["BANDAVAIL2"] = 60
        self.offers += [self.bidmove]
        result = self.analyse()
        first, peak = result["movements"]
        self.assertEqual(first["period_id"], 6)
        self.assertEqual((first["before_low"], first["after_low"]), (20, 45))
        self.assertEqual((first["before_at_300"], first["after_at_300"]), (5, 5))
        self.assertEqual((first["before_floor"], first["before_voll"]), (10, 5))
        self.assertEqual(first["before_native_voll"], 5)
        self.assertEqual((first["after_high"], first["after_high_limited"]), (20, 0))
        self.assertEqual((first["before_avail"], first["after_avail"]), (40, 45))
        self.assertEqual((first["redistributed"], first["released"], first["new_offered"]), (15, 15, 10))
        self.assertEqual((first["churn_redistributed"], peak["churn_redistributed"]), (15, 5))
        self.assertEqual((first["before_target"], peak["before_target"], first["after_target"]), (3, 7, 6))
        self.assertEqual(first["threshold_5mw_crossing"], "up")
        self.assertEqual(first["bidmove"], "matched")
        self.assertEqual([row["target_mw"] for row in first["dispatch_intervals"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual(first["before_solution"]["fcas_mw"], {"RAISE1SEC": 3})
        self.assertEqual(first["after_solution"]["ramp_up_mw_5min"], 10)
        self.assertEqual(first["after_solution"]["energy_storage"], 35)
        effective = next(row for row in result["stacks"] if row["anchor"] == "dispatch")
        self.assertEqual((effective["prices"][1], effective["volumes"][1], effective["available"]), (100, 35, 45))
        self.assertEqual(effective["offer_parameters"]["ramp_up_mw_min"], 6)
        self.assertEqual(effective["offer_parameters"]["t2"], 5)
        self.assertEqual(effective["reason"], "Raise availability")
        self.assertTrue(first["participant_match"])
        self.assertEqual(result["issues"], [])
        self.assertEqual(
            [(row["reason"], row["changed"], row["prospective"]) for row in result["revisions"]],
            [
                ("Raise quantity at 100", True, True),
                ("No-op declaration", False, True),
                ("Raise availability", True, True),
                ("Accepted after interval start", True, False),
            ],
        )
        json.dumps(result, allow_nan=False)

    def test_sparse_gap_invalidates_whole_version(self):
        self.offers[1][1]["PERIODIDTO"] = 287
        result = self.analyse()
        first = result["movements"][0]
        self.assertIsNone(first["before_low"])
        self.assertEqual(first["before_status"], "missing_tracked_offer")
        self.assertIsNone(first["redistributed"])
        self.assertEqual(first["after_low"], 45)
        self.assertIn("invalid_sparse_offer_or_ladder", {row["code"] for row in result["issues"]})

    def test_ambiguous_direction_and_signed_unit_solution(self):
        self.offers += offer(FIRST_TIME, 1, "Load same timestamp", (10, 20, 0, 0, 0), 25, direction="LOAD")
        self.offers += offer(FINAL_TIME, 4, "Load effective", (10, 35, 5, 15, 5), 45, direction="LOAD")
        self.offers += [self.bidmove, (self.bidmove[0], {**self.bidmove[1], "DIRECTION": "LOAD"})]
        self.dispatch[5][1]["TOTALCLEARED"] = -6
        registry = {"UNIT1": {**REGISTRY["UNIT1"], "DISPATCHTYPE": "BIDIRECTIONAL"}}
        result = self.analyse(registry)
        first = {row["direction"]: row for row in result["movements"] if row["anchor"] == "first"}
        self.assertEqual({row["before_status"] for row in first.values()}, {"ambiguous_tracker_direction"})
        self.assertIsNone(first["GEN"]["before_low"])
        self.assertIsNone(first["LOAD"]["before_low"])
        self.assertEqual(first["LOAD"]["after_status"], "bidmove_matched_direction")
        self.assertEqual(first["LOAD"]["after_tracker_status"], "ambiguous_tracker_direction")
        self.assertEqual(first["LOAD"]["after_willing_at_300"], 25)
        self.assertEqual(first["LOAD"]["after_low_limited"], 20)
        self.assertEqual(first["GEN"]["after_target"], 0)
        self.assertEqual(first["LOAD"]["after_target"], 6)
        self.assertEqual(first["LOAD"]["after_solution"]["cleared_signed_mw"], -6)

    def test_bidmove_conflict_keeps_dispatch_target_and_withholds_offer(self):
        self.bidmove[1]["MAXAVAIL"] = 20
        self.offers += [self.bidmove]
        result = self.analyse()
        first = result["movements"][0]
        self.assertEqual(first["after_status"], "bidmove_volume_mismatch")
        self.assertIsNone(first["after_avail"])
        self.assertIsNone(first["released"])
        self.assertEqual(first["after_target"], 6)
        self.assertIn("bidmove_volume_mismatch", {row["code"] for row in result["issues"]})

    def test_conflicting_tracker_is_unknown_and_identical_copy_is_deduplicated(self):
        self.pd += [
            self.pd[0],
            tracker(FINAL_TIME, **{
                key: value for key, value in self.pd[1][1].items()
                if key not in {"DUID", "BIDTYPE", "BIDSETTLEMENTDATE", "BIDOFFERDATE"}
            }),
        ]
        result = self.analyse()
        first, peak = result["movements"]
        self.assertEqual(first["before_status"], "matched")
        self.assertEqual(peak["before_status"], "conflicting_tracker")
        self.assertEqual(peak["before_target"], 7)
        self.assertIsNone(peak["before_avail"])

    def test_offer_after_reference_issue_cannot_be_used_for_anchor(self):
        self.pd[0][1]["BIDOFFERDATE"] = FINAL_TIME
        result = self.analyse()
        first, peak = result["movements"]
        self.assertEqual(first["before_status"], "offer_after_run")
        self.assertIsNone(first["before_low"])
        self.assertEqual(first["before_target"], 3)
        self.assertEqual(peak["before_status"], "matched")


if __name__ == "__main__":
    unittest.main()
