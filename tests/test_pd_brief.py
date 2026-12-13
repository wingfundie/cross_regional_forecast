import unittest
from scripts.pd_forward_brief import compose_shift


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
