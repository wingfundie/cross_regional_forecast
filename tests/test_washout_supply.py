import csv
import io
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from pd_washouts import bids
from pd_washouts.forward import feed, native_supply, supply


def fixture(folder, *, conflict=False):
    day, target, seq = "2026-12-09", "2026-12-14", "2026120828"
    trade = "2026/12/09 00:00:00"
    end = "2026/12/09 04:30:00"
    times = ["2026/12/08 15:00:00", "2026/12/09 04:21:00"]
    ladders, series = [], {}
    rows = defaultdict(lambda: defaultdict(list))
    for uid, participant, region in (
        ("BRAEMAR1", "NEWGEN", "QLD1"), ("BW02", "MACQGEN", "NSW1"), ("BHB1", "MACQGEN", "NSW1")
    ):
        battery = uid == "BHB1"
        for final, time in enumerate(times):
            key = "units" if final else "pd_units"
            stamp = {"SETTLEMENTDATE": end} if final else {"PREDISPATCHSEQNO": seq, "DATETIME": end}
            rows[key]["OFFERTRK"].append(dict(
                **stamp, DUID=uid, BIDTYPE="ENERGY", BIDSETTLEMENTDATE=trade,
                BIDOFFERDATE=time, LASTCHANGED=time,
            ))
            rows[key]["UNIT_SOLUTION"].append(dict(
                **stamp, DUID=uid, INTERVENTION=0, RUNNO=1, INITIALMW=0, AVAILABILITY=60,
                RAMPUPRATE=120, RAISEREG=5, RAISE1SEC=10, RAISE6SEC=10, RAISE60SEC=10, RAISE5MIN=10,
            ))
            for side in (["GEN", "LOAD"] if battery else ["GEN"]):
                prices = [50, 500, 23200] + [23200] * 7
                volumes = [40, 30 * final, 30 * (1 - final)] + [0] * 7
                if battery:
                    volumes = [25 * final, 0] if side == "GEN" else [0, 20 * (1 - final)]
                    volumes.extend([0] * 8)
                elif region == "QLD1":
                    ladders.append([time.replace("/", "-"), 60, prices, volumes])
                identity = dict(DUID=uid, BIDTYPE="ENERGY", DIRECTION=side)
                bands = dict(zip(bids.BANDS, volumes))
                rows["offers"]["BIDDAYOFFER"].append(dict(
                    **identity, SETTLEMENTDATE=trade, OFFERDATE=time, VERSIONNO=1,
                    PARTICIPANTID=participant, REBIDEXPLANATION="Updated offer", **dict(zip(bids.PRICES, prices)),
                ))
                rows["offers"]["BIDOFFERPERIOD_SPARSE"].append(dict(
                    **identity, TRADINGDATE=trade, OFFERDATETIME=time, PERIODID=1, PERIODIDTO=288,
                    MAXAVAIL=60, **bands,
                ))
                if final:
                    move = dict(
                        **identity, BIDSETTLEMENTDATE=trade, INTERVAL_DATETIME=end,
                        OFFERDATE=time, PERIODID=6, VERSIONNO=1, MAXAVAIL=60, **bands,
                    )
                    rows["bidmove"]["BIDPEROFFER_D"].append(move)
                    if conflict and side == "LOAD":
                        rows["bidmove"]["BIDPEROFFER_D"].append({**move, "OFFERDATE": times[0]})
        if not battery:
            series[f"{region}/1/-21"] = dict(
                seq=seq, eligible=1, A=0, B=0, units=[[uid, 0, 1, 0, 0]],
                battery=[["BHB1", -20, 25]] if region == "NSW1" else [],
            )
    sources = []
    for kind, tables in rows.items():
        stream = io.StringIO()
        writer = csv.writer(stream)
        for name, records in tables.items():
            writer.writerow(["I", "TEST", name, "1", *records[0]])
            for record in records:
                writer.writerow(["D", "TEST", name, "1", *record.values()])
        path = folder / f"{kind}_20261209.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("sample.csv", stream.getvalue())
        sources.append(dict(kind=kind, file=path.name, sha256=feed.sha(path)))
    run = dict(seq=seq, k=-21, run="1", issue="2026-12-08 17:40:00", points=[dict(j=1, z=[[1000, 5000]])])
    return dict(
        refs=[day], target=target, sources=sources, limits=[-1000, 23200],
        history={day: dict(ladders=ladders, series=series)},
        days={day: dict(runs=[run], actual={"1": [[70] * 6, [120.12345] * 6]}), target: dict(runs=[run])},
    )


class SupplyReplay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.raw = Path(folder.name)
        self.cache = self.raw / "cache"

    def replay(self, data):
        return supply.build_supply(data, raw=self.raw, cache=self.cache)["2026-12-09"]["NSW1/1"]

    def test_ladder_at_each_price_and_paired_battery(self):
        data = fixture(self.raw)
        row = self.replay(data)
        self.assertEqual(row, self.replay(data))
        curve = {p: values for p, *values in row["curve"]}
        self.assertEqual(curve[300], [40, 40, 0, -35, 45])
        self.assertEqual(curve[500][2], 0)
        self.assertEqual(curve[1000][2], 20)
        self.assertIn(120.12345, curve)
        self.assertEqual(row["battery"], [["BHB1", -20, 25, 45]])
        self.assertEqual(row["units"][0][0:5], [
            "BW02", "MACQGEN", "2026-12-08 15:00:00", "2026-12-09 04:21:00", "Updated offer"
        ])
        self.assertEqual(row["units"][0][8:], [0, 1, -35])
        self.assertEqual(row["screened"], 1)

    def test_battery_conflict_is_unknown_even_if_clears_exist(self):
        row = self.replay(fixture(self.raw, conflict=True))
        self.assertEqual(row["bduMatched"], 0)
        self.assertEqual(row["battery"], [["BHB1", -20, 25, None]])
        self.assertTrue(all(point[-1] is None for point in row["curve"]))

    def test_unverified_ladder_never_reuses_cached_result(self):
        data = fixture(self.raw)
        self.replay(data)
        data["history"]["2026-12-09"]["ladders"][1][1] = 99
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.replay(data)

    def test_native_sixth_matches_the_curve_and_earlier_gaps_stay_unknown(self):
        data = fixture(self.raw)
        groups = supply.build_supply(data, raw=self.raw, cache=self.cache)
        native = native_supply.build_native(data, groups, raw=self.raw, cache=self.cache)
        observations = native["2026-12-09"]["NSW1/1"]
        self.assertEqual(len(observations), 6)
        self.assertEqual(observations[0][:4], ["2026-12-09 04:05:00", 120.12345, 0, 0])
        self.assertTrue(all(p[4:] == [None] * 6 for p in observations[:5]))
        self.assertEqual(observations[-1], [
            "2026-12-09 04:30:00", 120.12345, 1, 1, 0, -35, 0, -35, 0, -35,
        ])
        groups["2026-12-09"]["NSW1/1"]["matched"] = 2
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            native_supply.build_native(data, groups, raw=self.raw, cache=self.cache)

    def test_repeated_contingency_products_do_not_consume_reserve_five_times(self):
        state = dict(initial_mw=100, ramp_up_mw_hour=120, availability=60,
                     fcas_mw=dict(RAISEREG=5, RAISE1SEC=10, RAISE6SEC=10, RAISE60SEC=10, RAISE5MIN=10))
        self.assertEqual(supply.screened_limit({"max_avail": 55}, state, 5), 40)
        state["fcas_mw"].pop("RAISEREG")
        self.assertIsNone(supply.screened_limit({"max_avail": 55}, state, 5))
