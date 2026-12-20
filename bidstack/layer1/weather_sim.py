"""Sample indices once per path for all regions. Expand on demand, not 200 copies."""

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import softmax

from bidstack.config import NEM_REGIONS
from bidstack.ingest.weather_spine import OUTPUT
from .calendar import local_features, origins


@dataclass(frozen=True)
class Tilt:
    weights: np.ndarray
    effective_n: float
    achieved: np.ndarray
    target: np.ndarray


def tilt(moments, target):
    """Minimum relative entropy projection. Refuse infeasible/unstable outlooks."""
    x = np.asarray(moments, float)
    if x.ndim == 1:
        x = x[:, None]
    target = np.atleast_1d(np.asarray(target, float))
    if target.shape != (x.shape[1],) or not len(x) or not np.isfinite(x - target).all():
        raise ValueError("bad seasonal moments")
    z = (x - target) / np.maximum(x.std(axis=0), 1e-9)
    from scipy.special import logsumexp

    result = minimize(
        lambda a: (logsumexp(z @ a), softmax(z @ a) @ z),
        np.zeros(x.shape[1]),
        jac=True,
        method="BFGS",
        tol=1e-9,
    )
    w = softmax(z @ result.x)
    neff = 1 / (w @ w)
    if neff + 1e-10 < 0.4 * len(x) or np.max(abs(w @ z)) > 1e-6:
        raise ValueError(
            f"seasonal tilt rejected: N_eff={neff:.2f}/{len(x)}, achieved={w@x}"
        )
    return Tilt(w, neff, w @ x, target)


def _flags(days):
    cols = []
    for r in NEM_REGIONS:
        local, off = local_features(days + pd.Timedelta(hours=12), r)
        cols.extend([off, local.hour.to_numpy()])
    return np.column_stack(cols)


def sample_days(days, year, quarter, n=200, seed=42):
    """Return [path,day] donor row indices, block lengths and holiday/DST mismatches."""
    days = pd.DatetimeIndex(days)
    if not days.equals(pd.date_range(days.min(), days.max(), freq="D")):
        raise ValueError("continuous daily archive required")
    start = origins(year, quarter)[1].tz_localize(None) + pd.Timedelta(days=1)
    target = pd.date_range(start, start + pd.DateOffset(months=3), inclusive="left")
    flags, desired = _flags(days), _flags(target)
    starts = {}
    for i, date in enumerate(target):
        # Same weekday within three weeks around the solar calendar date.
        delta = abs(days.dayofyear - date.dayofyear)
        candidates = np.flatnonzero(
            (days.weekday == date.weekday()) & (np.minimum(delta, 366 - delta) <= 21)
        )
        for size in range(3, min(7, len(target) - i) + 1):
            idx = candidates[candidates + size <= len(days)]
            if not len(idx):
                continue
            diff = (flags[idx[:, None] + np.arange(size)] != desired[i : i + size]).sum(
                axis=(1, 2)
            )
            starts[i, size] = (idx[diff == diff.min()], int(diff.min()))
    rng = np.random.default_rng(seed)
    indices = np.empty((n, len(target)), dtype=int)
    lengths = []
    mismatches = np.zeros(n, int)
    for path in range(n):
        i = 0
        blocks = []
        while i < len(target):
            sizes = [
                k
                for k in range(3, 8)
                if (i, k) in starts and len(target) - i - k not in (1, 2)
            ]
            if not sizes:
                raise ValueError("no eligible donor block")
            size = sizes[rng.integers(len(sizes))]
            pool, count = starts[i, size]
            indices[path, i : i + size] = pool[rng.integers(len(pool))] + np.arange(
                size
            )
            blocks.append(size)
            mismatches[path] += count
            i += size
        lengths.append(blocks)
    return indices, lengths, mismatches


def scenarios(year, quarter, n=200, seed=42, path=OUTPUT):
    frame = pd.read_parquet(path)
    expected = pd.date_range(
        frame.index[0].normalize() + pd.Timedelta(hours=1), frame.index[-1], freq="h"
    )
    if not frame.index.equals(expected) or len(frame) % 24:
        raise ValueError("archive must contain complete hour-ending days")
    indices, blocks, mismatch = sample_days(
        frame.index[::24].normalize(), year, quarter, n, seed
    )
    return frame, indices, blocks, mismatch


def path_hours(frame, day_indices):
    return frame.iloc[(np.asarray(day_indices)[:, None] * 24 + np.arange(24)).ravel()]
