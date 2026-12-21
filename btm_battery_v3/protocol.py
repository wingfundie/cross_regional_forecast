"""Frozen chronological gates. No path may straddle an evidence partition."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .jobs import config
from .vintages import STEP

SPLITS = ("train", "selection", "calibration", "alert", "evaluation")
SIMPLE = ("aemo", "persistence", "yesterday", "week")
BASELINES = (*SIMPLE, "control")
BATTERY = ("single", "passive", "tariff", "vpp")
METHODS = (*BASELINES, *BATTERY)


def assign_partitions(origins, cfg=None):
    cfg = cfg or config()
    h = cfg["historical"]
    ends = pd.DatetimeIndex(
        [
            h[k + "_end_exclusive"]
            for k in ("train", "selection", "calibration", "alert_tuning")
        ]
        + [pd.Timestamp(h["last_target"]) + STEP]
    )
    limits = pd.DatetimeIndex([h["first_origin"], *ends])
    if not limits.is_monotonic_increasing or limits.has_duplicates:
        raise ValueError("Non-chronological evidence windows")
    t = pd.DatetimeIndex(origins)
    partition = np.full(len(t), "buffer", dtype=object)
    for name, a, b in zip(SPLITS, limits[:-1], limits[1:]):
        partition[(t >= a) & (t + cfg["horizon_steps"] * STEP < b)] = name
    return partition


def bands(leads, cfg=None):
    cfg = cfg or config()

    def names():
        for a, b in cfg["lead_bands"]:
            for i in range(a, b + 1):
                yield i, f"{a:02d}-{b:02d}"

    pairs = list(names())
    if [i for i, _ in pairs] != list(range(1, cfg["horizon_steps"] + 1)):
        raise ValueError("Non-consecutive lead bands")
    lab = np.array([n for _, n in pairs])
    leads = np.asarray(leads)
    if (
        not np.issubdtype(leads.dtype, np.integer)
        or (leads < 1).any()
        or (leads > len(lab)).any()
    ):
        raise ValueError("Invalid lead")
    return lab[leads - 1]


def categories(ends):
    t = pd.DatetimeIndex(ends) - STEP / 2
    season = np.array(["summer", "autumn", "winter", "spring"])[
        t.month.to_numpy() % 12 // 3
    ]
    period = np.array(["overnight", "morning", "solar", "evening", "late"])[
        np.searchsorted([6, 10, 16, 21], t.hour.to_numpy(), side="right")
    ]
    return season, period
