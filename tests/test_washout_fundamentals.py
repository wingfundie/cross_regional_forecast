import csv
import io
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZipFile

from pd_washouts.fundamentals import analyse


TARGET = "2026-12-05 18:30:00"
DELIVERIES = [f"2026-12-05 18:{minute:02}:00" for minute in range(5, 31, 5)]
FIRST = "2026120418"
PEAK = "2026120522"
FIRST_ISSUE = "2026-12-04 12:32:45"
PEAK_ISSUE = "2026-12-05 14:32:45"


def stamp(value):
    return value.replace("-", "/")


def earlier(value, minutes):
    return (datetime.fromisoformat(value) - timedelta(minutes=minutes)).isoformat(" ")


def native_table(report, table, **fields):
    return report, table, fields


def regional(demand, load, interchange, uigf, cleared):
    return {
        "REGIONID": "NSW1", "TOTALDEMAND": demand, "DISPATCHABLELOAD": load,
        "NETINTERCHANGE": interchange, "SS_WIND_UIGF": uigf, "SS_SOLAR_UIGF": 0,
        "SS_WIND_CLEAREDMW": cleared, "SS_SOLAR_CLEAREDMW": 0,
    }


def link(identifier, flow, export, imports):
    return {
        "INTERCONNECTORID": identifier, "MWFLOW": flow, "METEREDMWFLOW": flow + 1,
        "EXPORTLIMIT": export, "IMPORTLIMIT": imports, "MWLOSSES": 1,
        "IMPORTGENCONID": "N_IMPORT", "EXPORTGENCONID": "N_EXPORT",
    }


def equation(value):
    return {"CONSTRAINTID": "N_IMPORT", "RHS": 100, "LHS": 100, "MARGINALVALUE": value,
            "VIOLATIONDEGREE": 0, "GENCONID_VERSIONNO": 2, "GENCONID_EFFECTIVEDATE": "2026/01/01 00:00:00"}


class FundamentalsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.block = {"day": "2026-12-05", "region": "NSW1", "target": TARGET,
                      "first_seq": FIRST, "peak_seq": PEAK,
                      "first_row_issue": FIRST_ISSUE, "peak_issue": PEAK_ISSUE}

    def archive(self, name, issue, records):
        data = io.StringIO()
        writer = csv.writer(data)
        date, time = stamp(issue).split()
        writer.writerow(["C", "NEMP.WORLD", name, "AEMO", "PUBLIC", date, time, 1])
        for report, table, fields in records:
            writer.writerow(["I", report, table, 1, *fields])
            writer.writerow(["D", report, table, 1, *fields.values()])
        path = self.directory / f"{name}.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr(f"{name}.CSV", data.getvalue())
        return path

    def pd(self, name, seq, issue, demand, load, interchange, uigf, cleared):
        keys = {"PREDISPATCHSEQNO": seq, "DATETIME": stamp(TARGET), "INTERVENTION": 0, "RUNNO": 1}
        return self.archive(name, issue, [
            native_table("PREDISPATCH", "REGION_SOLUTION", **keys,
                         **regional(demand, load, interchange, uigf, cleared)),
            native_table("PREDISPATCH", "INTERCONNECTOR_SOLN", **keys,
                         **link("NSW1-QLD1", 120, 200, 40)),
            native_table("PREDISPATCH", "CONSTRAINT_SOLUTION", **keys, **equation(200)),
        ])

    def p5(self, name, delivery, issue, demand=1000, load=70, interchange=0, uigf=180):
        keys = {"RUN_DATETIME": stamp(delivery), "INTERVAL_DATETIME": stamp(delivery), "INTERVENTION": 0}
        return self.archive(name, issue, [
            native_table("P5MIN", "REGIONSOLUTION", **keys, **regional(demand, load, interchange, uigf, 160)),
            native_table("P5MIN", "INTERCONNECTORSOLN", **keys, **link("NSW1-QLD1", 50, 150, -20)),
            native_table("P5MIN", "CONSTRAINTSOLUTION", **keys, **equation(14)),
        ])

    def dispatch(self, count=6, include_scada=True):
        records = []
        for index, delivery in enumerate(DELIVERIES[:count]):
            keys = {"SETTLEMENTDATE": stamp(delivery), "INTERVENTION": 0, "RUNNO": 1}
            records.extend([
                native_table("DISPATCH", "REGIONSUM", **keys,
                             **regional(900 + index * 2, 40, -50, 260, 210)),
                native_table("DISPATCH", "INTERCONNECTORRES", **keys,
                             **link("NSW1-QLD1", -40, 160, -80)),
                native_table("DISPATCH", "INTERCONNECTORRES", **keys,
                             **link("NSW1-SA1", -15, 100, -50)),
                native_table("DISPATCH", "CONSTRAINT", **keys, **equation(0)),
                native_table("DISPATCH", "UNIT_SOLUTION", **keys, DUID="WIND01", UIGF=250, TOTALCLEARED=199,
                             INITIALMW=1234),
            ])
            if include_scada:
                records.append(native_table("DISPATCH", "UNIT_SCADA", SETTLEMENTDATE=stamp(delivery),
                                            DUID="WIND01", SCADAVALUE=190))
        return self.archive("dispatch", "2026-12-06 04:10:00", records)

    def test_retains_matched_levels_and_signed_bridges(self):
        self.block["final_p5_seqs"] = DELIVERIES
        self.block["final_p5_issues"] = [earlier(delivery, 4) for delivery in DELIVERIES]
        pd = [self.pd("first", FIRST, FIRST_ISSUE, 1100, 100, 100, 100, 80),
              self.pd("peak", PEAK, PEAK_ISSUE, 1200, 120, 200, 80, 70)]
        p5 = [self.p5(str(i), delivery, earlier(delivery, 4)) for i, delivery in enumerate(DELIVERIES)]
        p5.append(self.p5("later", DELIVERIES[0], earlier(DELIVERIES[0], 1), demand=10))
        unit = {"REGIONID": "NSW1", "technology": "wind", "registry_status": "verified"}
        result = analyse([self.block], pd, p5, [self.dispatch()], [], {"WIND01": unit})
        first, peak = result["fundamentals"]
        self.assertEqual((first["before_demand"], first["p5_demand"], first["after_demand"]), (1100, 1000, 905))
        self.assertEqual((first["demand_relief"], first["pd_to_p5_demand_relief"],
                          first["p5_to_dispatch_demand_relief"]), (195, 100, 95))
        self.assertEqual(first["scheduled_load_relief"], 60)
        self.assertEqual((first["vre_relief"], first["after_vre_cleared"], first["after_vre_scada"]),
                         (160, 210, 190))
        self.assertEqual(first["after_mapped_vre_cleared"], 199)
        self.assertEqual((first["import_relief"], peak["import_relief"]), (150, 250))
        self.assertEqual((first["seq"], peak["seq"], peak["demand_relief"]), (FIRST, PEAK, 295))
        self.assertEqual([row["delivery"] for row in first["native"]], DELIVERIES)
        self.assertEqual(first["native"][0]["p5_issue"], self.block["final_p5_issues"][0])
        self.assertFalse(first["unresolved"])
        qni = next(row for row in result["links"] if row["anchor"] == "first" and row["name"] == "QNI")
        self.assertEqual((qni["before_import_limit"], qni["p5_import_limit"], qni["after_tight_import_limit"]),
                         (-40, 20, 80))
        self.assertEqual((qni["import_relief"], qni["import_limit_relief"], qni["after_metered_net_import"]),
                         (160, 120, 39))
        self.assertTrue(any(row["name"] == "EnergyConnect" for row in result["links"]))
        constraint = next(row for row in result["constraints"] if row["anchor"] == "first")
        self.assertEqual((constraint["equation"], constraint["n_p5_material"], constraint["n_dispatch_material"]),
                         ("N_IMPORT", 6, 0))
        self.assertEqual(constraint["n_dispatch_observed"], 6)
        self.assertEqual(constraint["before"]["equation_version"], "2")
        self.assertEqual(result["issues"], [])

    def test_missing_five_minute_endpoint_stays_unknown(self):
        pd = [self.pd("first", FIRST, FIRST_ISSUE, 1100, 100, 100, 100, 80)]
        p5 = [self.p5("published_at_delivery", DELIVERIES[0], DELIVERIES[0])]
        d = self.dispatch(count=5, include_scada=False)
        unit = {"REGIONID": "NSW1", "fuel": "Wind", "registry_status": "verified"}
        result = analyse([self.block], pd, p5, [d], [], {"WIND01": unit})
        first, peak = result["fundamentals"]
        self.assertIsNone(first["p5_demand"])
        self.assertIsNone(first["native"][0]["p5"])
        self.assertIsNone(first["after_demand"])
        self.assertIsNone(first["after_vre_scada"])
        self.assertIsNone(first["native"][-1]["dispatch"])
        self.assertIsNone(peak["before_demand"])
        self.assertTrue(first["unresolved"])
        self.assertIn("after_demand", first["missing"])
        self.assertTrue(all(row["n_dispatch_observed"] == 5 for row in result["constraints"]))

        d = self.dispatch(include_scada=False)
        complete = analyse([self.block], pd, [], [d], [], {"WIND01": unit})["fundamentals"][0]
        self.assertEqual(complete["after_mapped_vre_cleared"], 199)
        self.assertIsNone(complete["after_vre_scada"])

    def test_conflicting_matching_forecast_does_not_fall_back(self):
        self.block["final_p5_seqs"] = DELIVERIES
        self.block["final_p5_issues"] = [earlier(delivery, 4) for delivery in DELIVERIES]
        p5 = [self.p5(str(i), delivery, earlier(delivery, 4)) for i, delivery in enumerate(DELIVERIES)]
        p5.extend([self.p5("duplicate", DELIVERIES[1], earlier(DELIVERIES[1], 4)),
                   self.p5("conflict", DELIVERIES[0], earlier(DELIVERIES[0], 4), demand=2000),
                   self.p5("alternative", DELIVERIES[0], earlier(DELIVERIES[0], 5), demand=50)])
        result = analyse([self.block], [], p5, [], [], {})
        first = result["fundamentals"][0]
        self.assertIsNone(first["p5_demand"])
        self.assertIsNone(first["native"][0]["p5"])
        self.assertEqual(first["native"][1]["p5"]["demand"], 1000)
        conflicts = [row for row in result["issues"] if row["code"] == "conflicting_fundamentals_vintage"]
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["delivery"], DELIVERIES[0])
        self.assertEqual(len(conflicts[0]["sources"]), 2)


if __name__ == "__main__":
    unittest.main()
