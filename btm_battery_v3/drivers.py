"""Map fixed NEM delivery ends to household clocks and the nine model inputs."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .storage import NEM, REGIONS
from .fleet import Scenario
from .vintages import STEP, FIVE

ZONES = dict(
    zip(
        REGIONS,
        (
            "Australia/Sydney",
            "Australia/Brisbane",
            "Australia/Melbourne",
            "Australia/Adelaide",
            "Australia/Hobart",
        ),
    )
)
BASE = dict(zip(REGIONS, (0.68, 0.80, 0.56, 0.56, 0.64)))
COOLING = dict(zip(REGIONS, (0.042, 0.056, 0.036, 0.044, 0.012)))
HEATING = dict(zip(REGIONS, (0.020, 0.010, 0.036, 0.024, 0.042)))
MIDDAY_PLANS = {
    "NSW1": ("2026-07-01", 11),
    "QLD1": ("2026-07-01", 11),
    "SA1": ("2026-07-01", 12),
    "VIC1": ("2026-10-01", 11),
}


def clocks(ends, region, step=STEP):
    """Use the interval midpoint. Repeated civil hours remain distinct NEM ends."""
    t = pd.DatetimeIndex(ends)
    if t.tz is not None:
        t = t.tz_convert(NEM).tz_localize(None)
    if step not in (FIVE, STEP) or t.hasnans or not t.floor(step).equals(t):
        raise ValueError("Invalid interval clock")
    civil = (t - step / 2).tz_localize(NEM).tz_convert(ZONES[region]).tz_localize(None)
    hour = (civil.hour + civil.minute / 60.0 + civil.second / 3600.0).to_numpy()
    weekday = np.asarray(civil.weekday < 5)
    free = np.zeros(len(t), dtype=bool)
    if region in MIDDAY_PLANS:
        start, h = MIDDAY_PLANS[region]
        free = np.asarray((civil >= start) & (hour >= h) & (hour < h + 3))
    return civil, hour, weekday, free


def bell(h, mid, scale):
    return np.exp(-0.5 * ((h - mid) / scale) ** 2)


def shape(h, weekend):
    return (
        0.78
        + 0.28 * bell(h, 7.8, 1.4)
        + 0.72 * bell(h, 19.2, 2.2)
        - 0.32 * bell(h, 3.2, 2.1)
        + weekend * 0.14 * bell(h, 13.0, 2.8)
    )


def commercial(h, weekday):
    return (
        0.38
        + weekday * (0.62 * bell(h, 9.2, 2.5) + 0.90 * bell(h, 14.0, 3.0))
        + 0.16 * bell(h, 12.0, 4.0)
    )


REF_H = np.arange(0.25, 24, 0.5)
NORMAL = shape(REF_H, 2 / 7).mean()
BIZ_NORMAL = commercial(REF_H, 5 / 7).mean()


def drivers(
    ends,
    region,
    temp,
    pv,
    dc,
    price,
    scenario=Scenario(),
    *,
    step=STEP,
    settlement=None,
):
    """No cross-row scaling or fitted references. Supply exogenous inputs explicitly."""
    _, h, weekday, free = clocks(ends, region, step)
    temp, pv, dc, price, payout = [
        np.broadcast_to(np.asarray(a, dtype=float), h.shape)
        for a in (temp, pv, dc, price, price if settlement is None else settlement)
    ]
    if (dc <= 0).any() or (pv < 0).any():
        raise ValueError("Invalid regional PV")
    cooling = COOLING[region] * np.maximum(temp - 22.0, 0.0)
    heating = HEATING[region] * np.maximum(15.5 - temp, 0.0)
    house = (
        BASE[region] * shape(h, ~weekday) / NORMAL
        + cooling * (0.65 + 0.70 * bell(h, 18.0, 3.5))
        + heating * (0.65 + 0.55 * (bell(h, 7.5, 2.5) + bell(h, 20.0, 3.0)))
    )
    business = BASE[region] * commercial(h, weekday) / BIZ_NORMAL + (
        0.8 * cooling + 0.65 * heating
    ) * (weekday + 0.2)
    result = np.column_stack(
        (
            np.maximum(0.2, house),
            np.maximum(0.2, business),
            np.minimum(1.0, pv / dc),
            price * scenario.forecast_price_multiplier,
            weekday & (h >= 16) & (h < 21),
            free,
            (h >= 1) & (h < 4),
            (h >= 16) & (h < 22),
            payout * scenario.settlement_price_multiplier,
        )
    )
    if not np.isfinite(result).all():
        raise ValueError("Non-finite exogenous input")
    return result
