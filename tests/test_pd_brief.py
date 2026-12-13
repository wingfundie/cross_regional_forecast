import unittest
from scripts.pd_forward_brief import cap_rate, compose_shift, observed_stack


def profiles():
    return {
        d: {
            "series": {
                "slot": {
                    "A": a + b,
                    "B": x + y,
                    "units": [["U", 0, 1, a, x], ["V", 2, 3, b, y]],
                }
            }
        }
        for d, a, b, x, y in [
            ("09", 70, 30, 80, -110),
            ("10", 0, 30, 30, -20),
            ("11", 130, 0, 0, 10),
        ]
    }


class ContributionChecks(unittest.TestCase):
    def test_quarter_contribution_converts_legacy_intervals_once(self):
        day = "2026-12-14"
        self.assertAlmostEqual(cap_rate({"cap": "300"}, day, 1), 300 / 2208)
        self.assertAlmostEqual(
            cap_rate({"cap": "600", "cap_unit": "$/MWh"}, day, 1), 300 / 2208
        )
        row = dict(
            cap="0.5",
            cap_unit="$/MWh",
            cap_basis="quarter_contribution",
            quarter="Q4 2026",
            quarter_intervals="26496",
        )
        self.assertEqual(cap_rate(row, day, 1), 0.5)
        with self.assertRaises(ValueError):
            cap_rate(row, "2027-01-01", 1)
        with self.assertRaises(ValueError):
            cap_rate({"cap": "40", "cap_unit": "ambiguous"}, day, 1)

    def test_observed_stack_keeps_opposing_units(self):
        p = dict(
            seq="42",
            A=15,
            B=0,
            units=[["A", 0, 2, 15, 10], ["B", 1, 3, 0, -10], ["C", 2, 4, 0, 0]],
        )
        stack = observed_stack("2026-12-09", p)
        self.assertEqual(stack["units"], [["A", 15, 10], ["B", 0, -10]])
        self.assertEqual(stack["matched"], 3)
        with self.assertRaises(ValueError):
            observed_stack("2026-12-09", {**p, "B": -1})

    def test_regional_median_selects_one_actual_day(self):
        self.assertEqual(
            compose_shift(profiles(), "slot", "A"), (["09"], {"U": 70, "V": 30}, 100)
        )

    def test_tied_signed_totals_average_decompositions(self):
        self.assertEqual(
            compose_shift(profiles(), "slot", "B"),
            (["10", "11"], {"U": 15, "V": -5}, 10),
        )

    def test_no_missing_or_unmatched_default(self):
        bad = profiles()
        bad["09"]["series"]["slot"]["A"] = 110
        with self.assertRaises(ValueError):
            compose_shift(bad, "slot", "A")
        bad.pop("11")
        with self.assertRaises(ValueError):
            compose_shift(bad, "slot", "B")
