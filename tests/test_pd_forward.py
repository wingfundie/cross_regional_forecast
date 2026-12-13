import csv
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from pd_washouts.forward import feed, market, history


class ForwardMonitor(unittest.TestCase):
    def test_time_conventions(self):
        self.assertTrue(
            feed.in_scope(
                "pd",
                "PUBLIC_PREDISPATCHIS_202612131300_20261213123217.zip",
                [feed.MON],
                [],
            )
        )
        self.assertFalse(
            feed.in_scope(
                "pd",
                "PUBLIC_PREDISPATCHIS_202612131230_20261213120217.zip",
                [feed.MON],
                [],
            )
        )
        self.assertTrue(
            feed.in_scope(
                "sens",
                "PUBLIC_PREDISPATCH_SENSITIVITIES_20261213124043_0000000553771952.zip",
                [feed.MON],
                [],
            )
        )
        self.assertEqual(
            market.OUTPUTS,
            ["QLD1", "NSW1", "NSW1-QLD1", "N-Q-MNSP1", "VIC1-NSW1", "NSW1-SA1"],
        )
        self.assertEqual(
            market.IDS,
            [35, 33, 31, 29, 30, 32, 34, 7, 5, 3, 1, 2, 4, 6, 25, 26, 27, 28],
        )

    def test_missing_five_minute(self):
        t = feed.start(feed.MON)
        s = {(str(t + feed.HALF * j / 6), 0): j for j in range(1, 6)}
        self.assertEqual(market.actuals(s, t + feed.HALF)[0], [1, 2, 3, 4, 5, None])

    def test_dashboard_arithmetic(self):
        subprocess.run(["node", "tests/forward_cases.js"], check=True)

    def test_pair_gate_and_incomplete_flows(self):
        first = feed.start(feed.MON)
        files = [
            dict(
                kind=k,
                file=k,
                issue="2026-12-13 12:" + m + ":00",
                receipt="2026-12-13 12:46:00",
            )
            for k, m in (("pd", "32"), ("sens", "43"))
        ]
        rows = {
            k: [
                [
                    "2026121318",
                    "1",
                    str(first + j * feed.HALF),
                    i,
                    i if k == "pd" else [i] * len(market.IDS),
                ]
                for j in range(1, 49)
                for i in range(6)
            ]
            for k in ("pd", "sens")
        }

        def pairs():
            return market.market([feed.MON], files, lambda _: None)[0][feed.MON]["runs"]

        with patch.object(market, "extract", lambda f: rows[f["kind"]]), patch.object(
            market, "now", lambda: first
        ):
            self.assertEqual(pairs()[0]["issue"], "2026-12-13 12:43:00")
            self.assertEqual(pairs()[0]["points"][0]["gate"], str(first))
            rows["sens"][-1][1] = "2"
            self.assertEqual(pairs(), [])
            rows["sens"].pop()
            self.assertEqual(pairs(), [])

    @unittest.skipUnless(
        (feed.ROOT / "profiles").exists(), "requires local historical archives"
    )
    def test_december_reconciliation(self):
        source = Path("reports/pd_washouts/20261205_20261211/evidence/exceedances.csv")
        records = feed.inventory((), feed.DAYS)
        count = 0
        for day in feed.DAYS:
            p = history.history(day, records)
            self.assertEqual(p["coverage"]["slots"], 79)
            self.assertEqual(p["coverage"]["rows"], 5232)
            with source.open(encoding="utf-8-sig") as f:
                for x in csv.DictReader(f):
                    if x["day"] != day:
                        continue
                    j = int(
                        (feed.datetime.fromisoformat(x["target"]) - feed.start(day))
                        / feed.HALF
                    )
                    r = p["series"][f"{x['region']}/{j}/-31"]
                    self.assertAlmostEqual(r["A"], float(x["released"]))
                    self.assertAlmostEqual(r["B"], float(x["low_limited_delta"]))
                    count += 1
        self.assertEqual(count, 37)
