import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pd_washouts.forward import drivers
from pd_washouts.forward.feed import sha
from pd_washouts.forward.market import IDS


class DriverChecks(unittest.TestCase):
    def test_inverse_respects_steps_plateaus_and_missing_support(self):
        curve = [23200, 23200, 900, 600, 301, 120, 90, 0]
        self.assertEqual(drivers.inverse_grid(curve, 300)[0], [0, 100])
        self.assertEqual(drivers.inverse_grid(curve, 23200)[0], [-1000, -500])
        self.assertEqual(drivers.inverse_grid(curve, 120)[0], [100, 100])
        for target in (-1, 24000, None, float("nan")):
            self.assertIsNone(drivers.inverse_grid(curve, target)[0])
        curve[5] = 310
        self.assertIsNone(drivers.inverse_grid(curve, 305)[0])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        raw = patch.object(drivers, "RAW", self.path)
        raw.start()
        self.addCleanup(raw.stop)
        factors = patch.object(drivers, "driver_sources", return_value={})
        self.factors = factors.start()
        self.addCleanup(factors.stop)

    def archive(self, pd, *, uigf=80, bad_balance=False, version="2"):
        report = "PREDISPATCH" if pd else "DISPATCH"
        path = self.path / (
            "PUBLIC_PREDISPATCHIS_202612081300.zip" if pd else "PUBLIC_DISPATCHIS_20261209.zip"
        )
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["C", "NEMP", report, "AEMO", "PUBLIC", "2026/12/08", "12:35:00"])
        t = "2026/12/09 04:30:00"
        keys = dict(PREDISPATCHSEQNO="2026120818", DATETIME=t) if pd else dict(SETTLEMENTDATE=t)

        def table(name, **fields):
            values = dict(**keys, RUNNO="1", INTERVENTION="0", **fields)
            writer.writerow(["I", report, name, "1", *values])
            writer.writerow(["D", report, name, "1", *values.values()])

        table(
            "REGION_SOLUTION" if pd else "REGIONSUM",
            REGIONID="NSW1",
            TOTALDEMAND=1000 if pd else 970,
            NETINTERCHANGE=10 if pd else -30,
            DISPATCHABLEGENERATION=1060 if pd else (900 if bad_balance else 960),
            SS_WIND_UIGF=60 if pd else uigf,
            SS_SOLAR_UIGF=30,
            DISPATCHABLELOAD=50 if pd else 20,
            BDU_CLEAREDMW_GEN=0 if pd else 40,
            BDU_CLEAREDMW_LOAD=25 if pd else 0,
        )
        table(
            "INTERCONNECTOR_SOLN" if pd else "INTERCONNECTORRES",
            INTERCONNECTORID="NSW1-QLD1",
            IMPORTLIMIT=10 if pd else -50,
            IMPORTGENCONID="N_LIMIT",
            EXPORTLIMIT=50,
        )
        table(
            "CONSTRAINT_SOLUTION" if pd else "CONSTRAINT",
            CONSTRAINTID="N_LIMIT",
            RHS=90 if pd else 80,
            MARGINALVALUE=5,
            GENCONID_EFFECTIVEDATE="2026/10/01 00:00:00",
            GENCONID_VERSIONNO="1" if pd else version,
        )
        with ZipFile(path, "w") as z:
            z.writestr("example.csv", output.getvalue())
        return dict(
            file=path.name,
            kind="pd" if pd else "dispatch",
            sha256=sha(path),
            issue="2026-12-08 12:35:00",
        )

    def sample(self, **opts):
        pd = self.archive(True)
        day = "2026-12-09"
        seq = "2026120818"
        values = [300] + [900, 700, 600, 500, 210, 100, 0] * 2 + [1] * 4
        run = dict(
            seq=seq,
            issue="2026-12-08 12:40:00",
            run="1",
            k=-31,
            pd=pd["file"],
            points=[dict(j=1, z=[[p, p] for p in values])],
        )
        profile = dict(seq=seq, eligible=2, units=[["G", 0, 1, 25, 0]])
        history = dict(
            units={"G": ["coal", "", "", "NSW1"]},
            ladders=[["", 100, [199, 200], [10, 40]], ["", 30, [199, 200], [50, 20]]],
            series={"NSW1/1/-31": profile},
        )
        return dict(
            ids=IDS,
            refs=[day],
            history={day: history},
            sources=[pd, self.archive(False, **opts)],
            target=day,
            days={day: dict(runs=[run], actual={"1": [[500] * 5 + [200]] * 2})},
        )

    def test_reconciles_net_bdu_once_and_keeps_endogenous_imports_separate(self):
        row = drivers.build_drivers(self.sample())["2026-12-09/NSW1/1"]
        self.assertEqual(
            [
                row[k]
                for k in ("actual", "demand", "uigf", "bdu", "load", "offers", "imports", "known")
            ],
            [200, 30, 20, 65, 5, 20, 40, 140],
        )
        self.assertEqual(row["implied"], [100, 200])
        self.assertEqual(row["residual"], [-40, 60])
        qni = next(link for link in row["links"] if link["name"] == "QNI")
        self.assertEqual([qni[t]["limit"] for t in ("pd", "actual")], [-10, 50])
        self.assertEqual(qni["status"], "version changed")
        self.assertIsNone(qni["rhsMW"])

    def test_omit_partial_sum_when_any_driver_is_unknown(self):
        for options in ({"uigf": ""}, {"bad_balance": True}):
            row = drivers.build_drivers(self.sample(**options))["2026-12-09/NSW1/1"]
            self.assertIsNone(row["known"])
            self.assertIsNone(row["residual"])
            self.assertTrue(row["reason"])

    def test_screen_must_cover_entire_same_cohort(self):
        data = self.sample()
        stack = dict(
            seq="2026120818",
            units=[["G"]],
            matched=1,
            screened=1,
            curve=[[200, 10, 30, 20, -15, 100]],
        )
        supply = {"2026-12-09": {"NSW1/1": stack}}
        key = "2026-12-09/NSW1/1"
        screened = drivers.build_drivers(data, supply=supply)[key]
        self.assertEqual(
            (screened["offersRaw"], screened["offers"], screened["known"]), (20, -15, 105)
        )
        self.assertEqual(screened["residual"], [-5, 95])
        stack["screened"] = 0
        partial = drivers.build_drivers(data, supply=supply)[key]
        self.assertEqual((partial["offers"], partial["known"]), (20, 140))
        self.assertNotEqual(partial["offersBasis"], screened["offersBasis"])
        stack["curve"][0][3] = 100
        with self.assertRaises(ValueError):
            drivers.build_drivers(data, supply=supply)

    def test_reject_unverified_raw_source(self):
        data = self.sample()
        data["sources"][1]["sha256"] = "corrupt"
        with self.assertRaises(ValueError):
            drivers.build_drivers(data)

    def test_same_equation_reports_equivalent_import_mw_only_for_matching_factor(self):
        import pyarrow as pa
        import pyarrow.parquet as pq

        path = self.path / "factors.parquet"
        factor = dict(
            INTERCONNECTORID="NSW1-QLD1",
            GENCONID="N_LIMIT",
            EFFECTIVEDATE="2026/10/01 00:00:00",
            VERSIONNO="1",
            FACTOR=".5",
            LASTCHANGED="2026/09/01 00:00:00",
        )
        for override in ({}, {"VERSIONNO": "3"}, {"LASTCHANGED": "2026/12/08 12:45:00"}):
            pq.write_table(pa.Table.from_pylist([{**factor, **override}]), path)
            self.factors.return_value = {str(path): sha(path)}
            row = drivers.build_drivers(self.sample(version="1"))["2026-12-09/NSW1/1"]
            qni = next(link for link in row["links"] if link["name"] == "QNI")
            self.assertEqual(qni["rhsMW"], None if override else 20)
            self.assertEqual(row["known"], 140)

    def test_wrong_vintage_and_duplicate_bdu_are_rejected(self):
        day = "2026-12-09"
        data = self.sample()
        stack = data["history"][day]
        stack["units"]["G"][0] = "battery"
        with self.assertRaises(ValueError):
            drivers.build_drivers(data)
        stack["units"]["G"][0] = "coal"
        stack["series"]["NSW1/1/-31"]["seq"] = "2026120819"
        with self.assertRaises(ValueError):
            drivers.build_drivers(data)
