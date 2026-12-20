"""NEM interval ends, local trading covariates and NOAA approximate sunset."""

from datetime import timezone, timedelta
from functools import lru_cache

import holidays
import numpy as np
import pandas as pd

from bidstack.config import NEM_REGIONS
from bidstack.ingest.weather_spine import SITES

NEM = timezone(timedelta(hours=10))
ZONES = dict(
    zip(NEM_REGIONS, ["Sydney", "Brisbane", "Melbourne", "Adelaide", "Hobart"])
)


def origins(year, quarter):
    if quarter not in (1, 2, 3, 4):
        raise ValueError("calendar quarter required")
    start = pd.Timestamp(year=year, month=quarter * 3 - 2, day=1, tz=NEM)
    return {n: start - pd.Timedelta(days=n) for n in (90, 1)}


@lru_cache(None)
def _holidays(state, years):
    return holidays.AU(subdiv=state, years=years)


def local_features(ends, region):
    ends = pd.DatetimeIndex(ends)
    nem = ends.tz_localize(NEM) if ends.tz is None else ends.tz_convert(NEM)
    local = nem.tz_convert("Australia/" + ZONES[region])
    days = (local - pd.Timedelta(nanoseconds=1)).tz_localize(None).normalize()
    h = _holidays(region[:-1], tuple(days.year.unique()))
    return local, days.isin(pd.DatetimeIndex(h.keys()))


def quarter_calendar(year, quarter):
    start = origins(year, quarter)[1] + pd.Timedelta(days=1)
    ends = pd.date_range(
        start, start + pd.DateOffset(months=3), freq="30min", inclusive="right"
    )
    day = (ends - pd.Timedelta(minutes=30)).normalize()
    t = 2 * np.pi * (day.dayofyear - 1) / 365
    eq = 229.18 * (
        0.000075
        + 0.001868 * np.cos(t)
        - 0.032077 * np.sin(t)
        - 0.014615 * np.cos(2 * t)
        - 0.040849 * np.sin(2 * t)
    )
    dec = (
        0.006918
        - 0.399912 * np.cos(t)
        + 0.070257 * np.sin(t)
        - 0.006758 * np.cos(2 * t)
        + 0.000907 * np.sin(2 * t)
        - 0.002697 * np.cos(3 * t)
        + 0.00148 * np.sin(3 * t)
    )
    result = {}
    for r in NEM_REGIONS:
        lat, lon = SITES[r[:-1] + "_" + ZONES[r]]
        phi = np.deg2rad(lat)
        ha = np.rad2deg(
            np.arccos(
                (np.cos(np.deg2rad(90.833)) - np.sin(phi) * np.sin(dec))
                / (np.cos(phi) * np.cos(dec))
            )
        )
        sunset = day + pd.to_timedelta(1320 - 4 * lon - eq + 4 * ha, unit="min")
        local, holiday = local_features(ends, r)
        result[r] = pd.DataFrame(
            dict(
                local_end=local,
                holiday=holiday,
                nem_day=day,
                sunset_nem=sunset,
                sunset_offset_h=(ends - sunset).total_seconds() / 3600,
            ),
            index=ends,
        )
    return result
