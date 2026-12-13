import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from pd_washouts.forward import checks, feed
from scripts.pd_forward_brief import clock, grid_pair


class TestForwardBrief(unittest.TestCase):
    def test_budget_checks_atomic_replacement_before_writing(self):
        with TemporaryDirectory() as tmp, patch.object(
            feed, "STUDY_ROOTS", (Path(tmp),)
        ), patch.object(feed, "CAPACITY", 10):
            path = Path(tmp) / "latest"
            feed.save(path, b"123456")
            with self.assertRaisesRegex(ValueError, "study limit"):
                feed.save(path, b"abcde")
            self.assertEqual(path.read_bytes(), b"123456")
            self.assertEqual(feed.storage(), 6)
            feed.save(path, b"abcd")
            self.assertEqual(path.read_bytes(), b"abcd")

    def test_grid_keeps_steps_and_caps_both_edges(self):
        for mw, expected in [
            (26, (0, 100)),
            (-130, (-200, -100)),
            (99.2, (0, 100)),
            (0, (0, 0)),
            (-1001, (-1000, -1000)),
            (873, (500, 500)),
        ]:
            self.assertEqual(grid_pair(mw), expected)

    def test_trading_day_uses_period_ends(self):
        self.assertEqual((clock(1), clock(48)), ("04:30", "04:00"))
        stamps = list(checks.stamps("2026-12-12", ["2026-12-09"]))
        self.assertEqual(stamps[0], ("P5_Reports", datetime(2026, 12, 12, 3, 40)))
        self.assertEqual(stamps[47], ("P5_Reports", datetime(2026, 12, 13, 3, 10)))
        self.assertEqual(
            stamps[-1], ("STPASA_DUIDAvailability", datetime(2026, 12, 7, 23))
        )


class QuarterPayout(unittest.TestCase):
    def test_single_spike_and_pd_proxy(self):
        from pd_washouts.forward.cap import quarter

        q = quarter("2026-12-14")
        self.assertEqual(q.intervals, 26496)
        self.assertAlmostEqual(
            q.realised([23200, 300, 0, 100, -10, 1], 1), 22900 / 26496
        )
        self.assertAlmostEqual(q.pd(23200, 1), 22900 / 4416)
        self.assertIsNone(q.realised([0] * 5, 1))
        self.assertIsNone(q.realised([None] * 6, 1))
        self.assertEqual(q.pd(300, 1), 0)
        self.assertEqual(q.realised([600, 0, 0, 0, 0, 0], 1), 300 / 26496)

    def test_delivery_calendar_quarter_and_partial_profile(self):
        from pd_washouts.forward.cap import quarter

        q = quarter("2026-12-31")
        self.assertEqual(q.days, 92)
        self.assertEqual(quarter("2027-01-01").days, 90)
        self.assertEqual(quarter("2028-02-29").days, 91)
        self.assertAlmostEqual(
            q.profile([dict(j=j, z=[[900]]) for j in [40, 41]], 0), 600 / 4416
        )
