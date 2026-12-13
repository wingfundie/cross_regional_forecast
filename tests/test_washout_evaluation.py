import unittest

from pd_washouts.forward.evaluation import evaluate
from pd_washouts.forward.market import IDS


def fixture():
    refs = ["2026-12-09", "2026-12-10", "2026-12-11"]
    hold = "2026-12-12"
    data = dict(refs=refs, hold=hold, ids=IDS, history={}, days={}, sources=[])
    for i, day in enumerate(refs + [hold]):
        issue = "2026-12-11 12:00:00" if i == 3 else day + " 03:30:00"
        raw = [200, 500, 100, 500][i]
        z = [[raw, raw]] + [[600, 600] for _ in IDS]
        z[1 + IDS.index(30)][0] = 100
        z[1 + IDS.index(2)][1] = 150
        point = dict(j=1, gate=day + " 04:00:00", z=z)
        run = dict(
            k=-1, seq=day, issue=issue, receipt="2026-12-13 05:30:00", points=[point]
        )
        actual = [100, 100, 100, 100, 100, 700] if i == 3 else [100] * 6
        data["days"][day] = dict(runs=[run], actual={"1": [actual, actual]})
        if i < 3:
            mw = [0, 26, 100][i]
            profile = dict(A=mw, B=-mw, seq=day, units=[["GEN", 0, 1, mw, -mw]])
            pub = f"2026-12-{10+i} 04:57:37"
            data["history"][day] = dict(
                published=pub,
                receipt=run["receipt"],
                series={"QLD1/1/-1": profile, "NSW1/1/-1": profile},
            )
            data["sources"].append(
                dict(
                    kind="prices",
                    file="PUBLIC_PRICES_" + day.replace("-", "") + "0000.zip",
                    issue=pub,
                    receipt=run["receipt"],
                )
            )
    return data


def by_id(scores):
    return {s["id"]: s for s in scores}


class TestWashoutEvaluation(unittest.TestCase):
    def test_native_strike_and_separate_grid_endpoint_votes(self):
        data = fixture()
        regions = evaluate(data)["regions"]
        result = regions["QLD1"]
        self.assertEqual(
            (result["early"], result["late"], result["received"]), (1, 0, 0)
        )
        scores = by_id(result["scores"])
        self.assertEqual(scores["A_hi"]["reliability"], [[0.5, 0, 1]])
        self.assertAlmostEqual(scores["A_hi"]["brier"], 0.25)
        # Half-hour target 200. Ensemble {100,500}. CRPS = 200 - 100.
        self.assertAlmostEqual(scores["A_hi"]["crps"], 100)
        self.assertAlmostEqual(scores["A_hi"]["capMAE"], (600 - 400) / 26496)
        self.assertAlmostEqual(scores["A_lo"]["crps"], 300)
        self.assertAlmostEqual(scores["B_lo"]["crps"], 325)
        self.assertEqual(scores["B_hi"]["brier"], 0)
        self.assertEqual(scores["history"]["brier"], 1)
        self.assertAlmostEqual(by_id(regions["NSW1"]["scores"])["A_hi"]["crps"], 87.5)
        self.assertEqual(
            by_id(result["stateScores"])["A_hi"]["reliability"], [[1, 0, 1]]
        )
        self.assertAlmostEqual(result["within"]["A"], -24)
        self.assertAlmostEqual(result["within"]["B"], 24)
        self.assertEqual(result["within"]["omit"][2]["A"], 26)
        boot = result["within"]["bootstrap"]
        self.assertEqual((boot["draws"], boot["identified"]), (27, 18))
        # The only identified contrasts are -74, -24, +26 with equal weights.
        self.assertAlmostEqual(boot["seA"], (5000 / 3) ** 0.5)
        self.assertAlmostEqual(boot["seB"], (5000 / 3) ** 0.5)

    def test_no_state_variation_cannot_identify_a_contrast(self):
        data = fixture()
        for day in data["refs"]:
            data["days"][day]["runs"][0]["points"][0]["z"][0][0] = 99
        within = evaluate(data)["regions"]["QLD1"]["within"]
        self.assertIsNone(within["A"])
        self.assertEqual(within["bootstrap"]["identified"], 0)
        self.assertIsNone(within["bootstrap"]["seB"])

    def test_spike_only_calls_require_a_strict_majority(self):
        data = fixture()
        scores = by_id(evaluate(data)["regions"]["QLD1"]["spikeScores"])
        self.assertEqual(scores["A_hi"]["calls"], 0)
        self.assertIsNone(scores["A_hi"]["precision"])
        self.assertEqual(scores["history"]["falseAlerts"], 1)
        self.assertEqual(scores["history"]["precision"], 0)
        self.assertIsNone(scores["history"]["recall"])
        data["days"][data["hold"]]["actual"]["1"][0][5] = 270
        scores = by_id(evaluate(data)["regions"]["QLD1"]["spikeScores"])
        self.assertEqual(scores["history"]["recall"], 1)
        self.assertEqual(scores["history"]["precision"], 1)
        self.assertEqual(scores["raw"]["recall"], 0)

    def test_early_and_late_eligibility_and_matching_p5(self):
        data = fixture()
        run = data["days"][data["hold"]]["runs"][0]
        run["issue"] = "2026-12-12 04:58:00"
        run["points"][0]["gate"] = "2026-12-12 05:00:00"
        p5 = {"QLD1/1": dict(issue="2026-12-12 04:57:00", prices=[100] * 5 + [700])}
        result = evaluate(data, p5)["regions"]["QLD1"]
        self.assertEqual(result["late"], 1)
        self.assertAlmostEqual(by_id(result["scores"])["A_hi"]["brier"], 4 / 9)
        p5_score = by_id(result["p5Scores"])["p5"]
        self.assertEqual(
            (p5_score["n"], p5_score["capMAE"], p5_score["crps"]), (1, 0, 0)
        )
        p5["QLD1/1"]["issue"] = "2026-12-12 04:58:01"
        self.assertEqual(
            by_id(evaluate(data, p5)["regions"]["QLD1"]["p5Scores"])["p5"]["n"], 0
        )

    def test_exclusions_preserve_two_sided_coverage(self):
        data = fixture()
        day = data["days"][data["hold"]]
        day["runs"][0]["points"][0]["z"][0][0] = 200
        profile = data["history"][data["refs"][0]]["series"]["QLD1/1/-1"]
        profile["A"] = 501
        result = evaluate(data)["regions"]["QLD1"]
        self.assertEqual(
            (result["n"], result["missedSpikes"], result["actualSpikes"]), (1, 1, 1)
        )
        self.assertEqual(result["overflow"], 1)
        self.assertEqual(result["spikeScores"][0]["n"], 0)
        self.assertTrue(
            all(s["n"] == 0 and s["brier"] is None for s in result["scores"])
        )
        self.assertTrue(all(s["n"] == 1 for s in result["edgeScores"]))
        profile["units"] = []
        self.assertEqual(evaluate(data)["regions"]["QLD1"]["edgeScores"][0]["n"], 0)
        day["actual"]["1"][0][5] = None
        self.assertEqual(evaluate(data)["regions"]["QLD1"]["n"], 0)

    def test_historical_prices_must_be_public_and_paired(self):
        data = fixture()
        data["sources"][0]["issue"] = "2026-12-12 05:00:00"
        self.assertEqual(evaluate(data)["regions"]["QLD1"]["excluded"], 1)
        data = fixture()
        data["history"][data["refs"][0]]["series"]["QLD1/1/-1"]["seq"] = "other"
        self.assertEqual(evaluate(data)["regions"]["QLD1"]["excluded"], 1)

    def test_missing_holdout(self):
        data = fixture()
        data["hold"] = None
        self.assertFalse(evaluate(data)["regions"])
