"""Contribution to the delivery quarter's $300 base-load cap, in AUD/MWh."""

from dataclasses import dataclass, asdict
from datetime import date, timedelta
from functools import lru_cache
from math import isfinite, fsum

BASIS = "quarter_contribution"
STRIKE = 300


@dataclass(frozen=True)
class Quarter:
    label: str
    days: int
    intervals: int
    last_period: int

    def metadata(self):
        return dict(basis=BASIS, strike=STRIKE, **asdict(self))

    def pd(self, price, j):
        """The PD proxy assumes all six dispatch prices equal the half-hour PD."""
        if j > self.last_period:
            return 0.0
        if price is None or not isfinite(price):
            return None
        return max(price - STRIKE, 0) * 6 / self.intervals

    def realised(self, prices, j):
        if len(prices) != 6 or any(p is None or not isfinite(p) for p in prices):
            return None
        if j > self.last_period:
            return 0.0
        return fsum(max(p - STRIKE, 0) for p in prices) / self.intervals

    def profile(self, points, region):
        return fsum(self.pd(p["z"][0][region], p["j"]) for p in points)


@lru_cache(maxsize=128)
def quarter(day):
    d = date.fromisoformat(day)
    q = (d.month - 1) // 3
    start = date(d.year, 3 * q + 1, 1)
    stop = date(d.year + (q == 3), (3 * q + 3) % 12 + 1, 1)
    days = (stop - start).days
    # The NEM day starts at 04:00. Period 40 ends at calendar midnight.
    last = 40 if d + timedelta(days=1) == stop else 48
    return Quarter(f"Q{q+1} {d.year}", days, days * 288, last)
