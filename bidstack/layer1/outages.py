"""Unit-day MW. MT PASA retrieval time gates strict replay."""

import numpy as np
import pandas as pd
from bidstack.config import REPO_ROOT
from .calendar import NEM

MTPASA = REPO_ROOT / "data/forecast_experiments/qni_vni_fundamentals_v3/sources/mtpasa"


def load_baseline(origin, *, root=MTPASA, archive_proxy=False):
    origin = pd.Timestamp(origin)
    if origin.tzinfo is None:
        raise ValueError("aware origin required")
    latest = None
    for path in root.rglob("*.parquet"):
        d = pd.read_parquet(path)
        eligible = (d.available_at <= origin) & (
            pd.to_datetime(d.run_id).dt.tz_localize(NEM) <= origin
        )
        if not archive_proxy:
            eligible &= d.retrieved_at <= origin
        if eligible.any():
            stamp = d.loc[eligible, "run_id"].max()
            if latest is None or stamp > latest[0]:
                latest = stamp, d[eligible & (d.run_id == stamp)].copy()
    if latest is None:
        raise ValueError("no eligible MT PASA run")
    frame = latest[1]
    frame["mode"] = "archive proxy" if archive_proxy else "receipt gated"
    return frame.set_index(["day", "duid"], verify_integrity=True)


def schedule(days, units, baseline=None):
    """Indexed DUID fleet with registered_mw, commission, retire (exclusive), ramp_days."""
    days = pd.DatetimeIndex(days)
    if days.tz is None:
        days = days.tz_localize(NEM)
    days = days.tz_convert(NEM)
    mw = np.empty((len(days), len(units)))
    for j, (duid, row) in enumerate(units.iterrows()):
        age = (days - pd.Timestamp(row.commission, tz=NEM)).days
        ramp = np.clip((age + 1) / max(1, row.ramp_days), 0, 1)
        mw[:, j] = row.registered_mw * ramp * (days < pd.Timestamp(row.retire, tz=NEM))
    if baseline is not None:
        plan = baseline.capacity_mw.unstack().reindex(index=days, columns=units.index)
        mw = np.minimum(mw, plan.fillna(np.inf).values)
    if not np.isfinite(mw).all() or (mw < 0).any():
        raise ValueError("bad scheduled MW")
    return mw


def simulate(
    planned,
    stations,
    temp_c,
    *,
    n=200,
    seed=42,
    forced_rate=0.04,
    common_rate=0.01,
    repair=0.3,
    heat_slope=0.01
):
    """Station-common and independent persistent outages, then incremental heat loss."""
    rng = np.random.default_rng(seed)
    planned = np.asarray(planned, float)
    station, idx = np.unique(stations, return_inverse=True)
    days, units = planned.shape
    if (
        len(idx) != units
        or (planned < 0).any()
        or heat_slope < 0
        or not 0 < repair <= 1
    ):
        raise ValueError("bad outage inputs")
    temp = np.broadcast_to(temp_c, (n, days, units))
    if not np.isfinite(temp).all() or not np.isfinite(planned).all():
        raise ValueError("missing input")

    def chain(count, rate):
        rate = np.broadcast_to(rate, (count,))
        if ((rate < 0) | (rate >= 1)).any():
            raise ValueError("bad outage rate")
        enter = repair * rate / (1 - rate)
        if (enter > 1).any():
            raise ValueError("incompatible rate and repair")
        down = rng.random((n, count)) < rate
        for _ in range(days):
            yield down
            down = rng.random(down.shape) < np.where(down, 1 - repair, enter)

    result = np.empty(temp.shape)
    for d, (common, unit) in enumerate(
        zip(chain(len(station), common_rate), chain(units, forced_rate))
    ):
        left = planned[d] * (~common[:, idx]) * (~unit)
        result[:, d] = left * np.clip(
            1 - heat_slope * np.maximum(temp[:, d] - 38, 0), 0, 1
        )
    return result
