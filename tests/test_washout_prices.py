from datetime import date, datetime, timedelta
import json
import unittest

from pd_washouts.prices import analyse


DAY = date(2026, 12, 5)
OPEN = datetime(2026, 12, 5, 4)
REGIONS = ("QLD1", "NSW1")
FIRST = "2026120420"


def native(stamp):
    return stamp.strftime("%Y/%m/%d %H:%M:%S")


def pd_row(region, delivery, issue, seq, price, **kwargs):
    return {
        "_report": "PREDISPATCH", "_table": "REGION_PRICES", "_issued": native(issue),
        "REGIONID": region, "DATETIME": native(delivery), "RRP": str(price),
        "PREDISPATCHSEQNO": seq, "RUNNO": "1", "INTERVENTION": "0", **kwargs,
    }


def baseline(offers=None):
    offers = offers or {}
    return [
        pd_row(region, OPEN + timedelta(minutes=30 * block),
               OPEN - timedelta(hours=14, minutes=28), FIRST, offers.get((region, block), 100))
        for region in REGIONS for block in range(1, 49)
    ]


def dispatch_row(region, delivery, price, **kwargs):
    return {
        "_report": "DREGION", "_table": "", "_issued": native(delivery + timedelta(seconds=9)),
        "REGIONID": region, "SETTLEMENTDATE": native(delivery), "RRP": str(price),
        "RUNNO": "1", "INTERVENTION": "0", **kwargs,
    }


def actuals(offers=None):
    offers = offers or {}
    return [
        dispatch_row(region, OPEN + timedelta(minutes=5 * period), offers.get((region, period), 80))
        for region in REGIONS for period in range(1, 289)
    ]


def p5_row(region, delivery, issue, run, price, **kwargs):
    return {
        "_report": "P5MIN", "_table": "REGIONSOLUTION", "_issued": native(issue),
        "REGIONID": region, "INTERVAL_DATETIME": native(delivery), "RUN_DATETIME": native(run),
        "RRP": str(price), "INTERVENTION": "0", **kwargs,
    }


def block_at(results, region, hour, minute):
    target = f"2026-12-05 {hour:02}:{minute:02}:00"
    return next(block for block in results["blocks"] if block["region"] == region and block["target"] == target)


class PriceAnalysisTests(unittest.TestCase):
    def test_complete_grid_and_shared_first_vintage(self):
        partial = pd_row("QLD1", OPEN + timedelta(minutes=30), OPEN - timedelta(hours=16),
                         "2026120417", 25000)
        results = analyse(DAY, DAY, [partial, *baseline({("QLD1", 1): 1500})], [], actuals())
        self.assertEqual(len(results["blocks"]), 96)
        self.assertEqual(len(results["daily"]), 2)
        self.assertEqual(len(results["vintages"]), 10)
        block = block_at(results, "QLD1", 4, 30)
        self.assertEqual(block["first_pd"], 1500)
        self.assertEqual(block["first_seq"], FIRST)
        self.assertEqual(block["peak_pd"], 25000)
        self.assertEqual(block["dispatch_times"][0], "2026-12-05 04:05:00")
        self.assertEqual(results["blocks"][47]["target"], "2026-12-06 04:00:00")
        self.assertEqual(block["day_impact"], (1500 - 80) / 48)
        self.assertEqual(block["cap_impact"], 600)
        self.assertEqual(results["daily"][0]["pd_avg"], (1500 + 47 * 100) / 48)
        self.assertEqual(results["daily"][0]["actual_avg"], 80)
        self.assertEqual(results["daily"][0]["pd_cap"], 600)
        self.assertEqual(results["daily"][0]["actual_cap"], 0)
        self.assertEqual(block_at(results, "NSW1", 4, 30)["first_seq"], FIRST)
        self.assertEqual(block["forecast_tiers"],
                         ["over_300", "at_least_1000", "at_least_5000", "near_mpc", "mpc"])
        self.assertEqual(json.loads(json.dumps(results, allow_nan=False)), results)

    def test_incomplete_dispatch_stays_unknown_and_exact_300_stays_visible(self):
        prices = [row for row in actuals({("QLD1", 1): 300, ("QLD1", 6): 0})
                  if not (row["REGIONID"] == "QLD1" and row["SETTLEMENTDATE"] == "2026/12/05 04:10:00")]
        results = analyse(DAY, DAY, baseline({("QLD1", 1): 300}), [], iter(prices))
        block = block_at(results, "QLD1", 4, 30)
        self.assertEqual(block["n_dispatch"], 5)
        self.assertEqual(block["dispatch_prices"], [300, None, 80, 80, 80, 0])
        self.assertTrue(block["first_pd_at_300"])
        self.assertEqual(block["dispatch_at_300"], 1)
        self.assertEqual(block["dispatch_above_300"], 0)
        self.assertEqual(block["endpoint"], 0)
        for key in ("dispatch_mean", "dispatch_max", "actual_cap", "day_impact", "cap_impact"):
            self.assertIsNone(block[key])
        self.assertIsNone(results["daily"][0]["actual_avg"])
        self.assertIsNone(results["daily"][0]["actual_cap"])
        self.assertEqual(block["outcome"], "missing")

    def test_distinguishes_washouts_reappearances_survivors_and_misses(self):
        offers = {("QLD1", block): 900 for block in range(1, 6)}
        actual_offers = {("QLD1", i): 850 for i in range(25, 31)}
        actual_offers.update({("QLD1", 19): 1000, ("QLD1", 31): 1000})
        script = {
            1: [("2026120447", OPEN - timedelta(minutes=58), 99),
                ("2026120448", OPEN - timedelta(minutes=28), 99)],
            2: [("2026120448", OPEN - timedelta(minutes=28), 99)],
            3: [("2026120447", OPEN - timedelta(minutes=58), 99),
                ("2026120448", OPEN - timedelta(minutes=28), 1000),
                ("2026120501", OPEN + timedelta(minutes=2), 99)],
        }
        revisions = [pd_row("QLD1", OPEN + timedelta(minutes=block * 30), issue, seq, price)
                     for block, observations in script.items() for seq, issue, price in observations]
        revisions.append(pd_row("QLD1", OPEN + timedelta(minutes=30),
                                OPEN - timedelta(minutes=88), "2026120446", 99))
        revisions.append(pd_row("QLD1", OPEN + timedelta(hours=1),
                                OPEN + timedelta(minutes=2), "2026120501", 99))
        results = analyse(DAY, DAY, baseline(offers) + revisions, [], actuals(actual_offers))
        qld = results["blocks"][:48]
        self.assertEqual([block["outcome"] for block in qld[:7]],
                         ["early", "late", "transient", "partial", "survivor", "missed", "quiet"])
        self.assertEqual(qld[0]["first_washout_issue"], "2026-12-05 02:32:00")
        self.assertEqual(qld[1]["washout_lead_minutes"], 58)
        self.assertEqual(qld[2]["reappearance_count"], 1)
        self.assertEqual(qld[2]["durable_washout_issue"], "2026-12-05 04:02:00")
        self.assertEqual(len({block["event_id"] for block in qld[:6]}), 1)
        self.assertEqual(qld[6]["event_id"], "")
        self.assertAlmostEqual(qld[5]["actual_cap"], 700 / 12)

    def test_p5_requires_true_publication_and_reports_each_native_delivery(self):
        target = OPEN + timedelta(minutes=30)
        first_delivery = OPEN + timedelta(minutes=5)
        cohort = [p5_row("QLD1", OPEN + i * timedelta(minutes=5), OPEN - timedelta(minutes=4),
                         OPEN, 100) for i in range(1, 7)]
        p5 = cohort + [
            p5_row("QLD1", first_delivery, OPEN + timedelta(seconds=40), first_delivery, 175),
            p5_row("QLD1", first_delivery, first_delivery, first_delivery, 900),
            p5_row("QLD1", first_delivery, OPEN + timedelta(minutes=1),
                   OPEN + timedelta(minutes=10), 600),
            p5_row("QLD1", target, OPEN + timedelta(minutes=25), target, 200, INTERVENTION="1"),
            p5_row("QLD1", target, OPEN + timedelta(minutes=25), target, 250, _issued=None),
        ]
        p5[7]["RUNNO"] = "2"
        results = analyse(DAY, DAY, baseline({("QLD1", 1): 5000}), p5, actuals())
        block = block_at(results, "QLD1", 4, 30)
        self.assertEqual(block["final_p5_prices"], [175, 100, 100, 100, 100, 100])
        self.assertEqual(block["final_p5_seqs"][0], "2026-12-05 04:05:00")
        self.assertEqual(block["durable_washout_product"], "P5")
        self.assertEqual(block["outcome"], "late")
        self.assertIn("forecast_published_after_block_start", block["quality"])
        self.assertIn("intervention", block["quality"])
        exclusions = {row["excluded"] for row in results["trajectory"] if row["product"] == "P5"}
        self.assertEqual(exclusions, {None, "published_at_or_after_delivery", "run_after_delivery",
                                      "intervention", "unverified_publication"})

    def test_conflicting_native_keys_and_duplicate_schema_versions(self):
        delivery = OPEN + timedelta(minutes=5)
        original = dispatch_row("QLD1", delivery, 80, _version="2")
        repeated = dispatch_row("QLD1", delivery, 80, _version="3")
        conflict = dispatch_row("QLD1", delivery, 120, _version="3")
        intervention = dispatch_row("QLD1", delivery, 2000, INTERVENTION="1")
        results = analyse(DAY, DAY, baseline(), [], [original, repeated, conflict, intervention])
        block = block_at(results, "QLD1", 4, 30)
        self.assertEqual(block["n_dispatch"], 0)
        self.assertEqual(set(block["quality"]), {"conflict", "intervention"})
        actual = [row for row in results["trajectory"] if row["product"] == "DISPATCH"]
        self.assertEqual(len(actual), 3)
        self.assertEqual(sum(row["duplicates"] for row in actual), 1)
        self.assertEqual({row["price"] for row in actual}, {80, 120, 2000})

    def test_missing_baseline_cannot_be_stitched_and_checkpoints_keep_actuals_separate(self):
        first = baseline()
        mismatch = {**first[0], "RUNNO": "2"}
        missing = analyse(DAY, DAY, first[1:] + [mismatch], [], actuals())
        self.assertIsNone(missing["daily"][0]["pd_avg"])
        self.assertIsNone(missing["daily"][1]["pd_avg"])
        self.assertEqual(missing["daily"][1]["actual_avg"], 80)
        results = analyse(DAY, DAY, first, [], actuals())
        curve = next(row for row in results["vintages"] if row["label"] == "D0 06:00" and row["region"] == "QLD1")
        self.assertEqual(curve["prices"][:5], [None, None, None, None, 100])
        self.assertEqual(curve["actuals"][:5], [80, 80, 80, 80, None])
        self.assertEqual(curve["asof_actuals"][:5], [80, 80, 80, None, None])
        self.assertEqual(curve["seq"], FIRST)

    def test_stale_terminal_evidence_and_sequence_gaps(self):
        target = OPEN + timedelta(minutes=30)
        revisions = [
            pd_row("QLD1", target, OPEN - timedelta(hours=2, minutes=28), "2026120444", 22100),
            pd_row("QLD1", target, OPEN - timedelta(hours=1, minutes=58), "2026120445", 22200),
            pd_row("QLD1", target, OPEN - timedelta(minutes=58), "2026120447", 22200),
            pd_row("QLD1", target, OPEN - timedelta(minutes=40), "2026120448", 120),
        ]
        results = analyse(DAY, DAY, baseline({("QLD1", 1): 22500}) + revisions, [], actuals())
        block = block_at(results, "QLD1", 4, 30)
        self.assertEqual(block["pd_streak"], 2)
        self.assertEqual(block["first_washout_issue"], "2026-12-05 03:20:00")
        self.assertFalse(block["washout_terminal_supported"])
        self.assertEqual(block["outcome"], "washout_unknown")
        self.assertIn("near_mpc", block["forecast_tiers"])
        self.assertNotIn("mpc", block["forecast_tiers"])

    def test_empty_seven_day_run_has_no_prices_or_implied_coverage(self):
        results = analyse(DAY, DAY + timedelta(days=6), (), (), ())
        self.assertEqual(len(results["blocks"]), 672)
        self.assertEqual(len(results["daily"]), 14)
        self.assertEqual(results["blocks"][-1]["target"], "2026-12-12 04:00:00")
        self.assertTrue(all(block["outcome"] == "missing" for block in results["blocks"]))
        self.assertTrue(all(block["dispatch_prices"] == [None] * 6 for block in results["blocks"]))
        self.assertTrue(all(row["pd_avg"] is None and row["actual_avg"] is None for row in results["daily"]))


if __name__ == "__main__":
    unittest.main()
