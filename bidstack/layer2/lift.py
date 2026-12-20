"""KL projection of block means to hourly MW and nested evening half hours."""

import numpy as np
import pandas as pd
from bidstack.config import DIURNAL_BLOCKS
from .contracts import (
    BlockStackForecast,
    HourlyStackForecast,
    incremental_mw,
    ID_COLS,
    Q_COLS,
    nem_series,
)


def ipf_lift(tranche_means, availability, profiles=None, *, tol=1e-9, max_iter=2000):
    """Batch axes optional. Last two axes of profiles are time and tranche.

    Start with column projection, then alternately cap rows and restore column
    deficits. After the first cap, column multipliers only increase, so active
    row constraints stay active. Structural zeros are given by block totals.
    """
    cap = np.asarray(availability, float)
    target = np.asarray(tranche_means, float) * cap.shape[-1]
    seed = (
        np.ones((*cap.shape, 11)) if profiles is None else np.asarray(profiles, float)
    )
    if seed.shape != (*cap.shape, 11) or target.shape != (*cap.shape[:-1], 11):
        raise ValueError("expected [...,time,11] profiles and [...,11] means")
    if any((a < 0).any() or not np.isfinite(a).all() for a in (cap, target, seed)):
        raise ValueError("invalid MW or shape")
    if (target.sum(-1) > cap.sum(-1) + tol).any():
        raise ValueError("infeasible availability")
    # Smooth sparse sample cells only within nonzero target columns.
    x = np.maximum(seed, np.maximum(seed.mean(axis=-2, keepdims=True), 1) * 1e-5) * (
        cap[..., None] > 0
    )
    for _ in range(max_iter):
        totals = x.sum(axis=-2)
        x *= np.divide(target, totals, out=np.zeros_like(target), where=totals > 0)[
            ..., None, :
        ]
        rows = x.sum(-1)
        x *= np.minimum(1, cap / np.where(rows > 0, rows, 1))[..., None]
        deficit = target - x.sum(axis=-2)
        if np.max(np.abs(deficit), initial=0) <= tol:
            return x
    # Sparse, saturated shapes may converge slowly. Finish with convex dual
    # optimisation on the small number of time-row multipliers.
    from scipy.optimize import minimize

    for i in np.ndindex(cap.shape[:-1]):
        if abs(deficit[i]).max() <= tol:
            continue
        base = np.maximum(seed[i], np.maximum(seed[i].mean(0), 1) * 1e-5) * (
            cap[i][:, None] > 0
        )

        def evaluate(lam):
            scaled = base * np.exp(-lam[:, None])
            sums = scaled.sum(0)
            mw = scaled * (target[i] / sums)
            return lam @ cap[i] + np.log(sums) @ target[i], cap[i] - mw.sum(1), mw

        res = minimize(
            lambda l: evaluate(l)[:2],
            np.zeros(len(base)),
            jac=True,
            bounds=[(0, 100)] * len(base),
            method="L-BFGS-B",
            options={"ftol": 1e-15, "gtol": tol},
        )
        z = evaluate(res.x)[2]
        z *= np.minimum(1, cap[i] / np.maximum(z.sum(1), 1e-30))[:, None]
        slack = np.maximum(cap[i] - z.sum(1), 0)
        if slack.sum() > 0:
            z += (slack / slack.sum())[:, None] * np.maximum(target[i] - z.sum(0), 0)
        x[i] = z
    if np.max(abs(x.sum(-2) - target), initial=0) > tol * 2:
        raise ArithmeticError("IPF failed")
    return x


def _expand(df, starts, time, availability, library, pair_caps=None):
    n = len(starts)
    rows = df.loc[df.index.repeat(n), ID_COLS + ["maxavail_mw"]].reset_index(drop=True)
    rows[time] = pd.to_datetime(rows.calendar_date) + pd.to_timedelta(
        np.tile(starts, len(df)), unit="min"
    )
    if availability is not None:
        keys = ["path_id", "model_entity", time]
        data = availability.copy()
        data[time] = nem_series(data[time])
        rows[time] = nem_series(rows[time])
        cols = [
            "maxavail_mw",
            *[
                c
                for c in (
                    "net_load_mw",
                    "net_load_tercile",
                    "local_clock_or_sunset_bin",
                )
                if c in data
            ],
        ]
        rows = rows.drop(columns="maxavail_mw").merge(
            data[keys + cols], on=keys, how="left", validate="1:1"
        )
    profiles = (
        None
        if library is None
        else library.profiles(rows, time).reshape(len(df), n, 11)
    )
    cap = rows.maxavail_mw.to_numpy(float)
    if pair_caps is not None:
        # Account for binding half-hour ceilings before allocating the hour.
        # Preserve the original hourly availability in the returned panel.
        idx = pd.MultiIndex.from_frame(rows[["path_id", "model_entity", "hour_start"]])
        cap = np.minimum(cap, pair_caps.reindex(idx, fill_value=np.inf).to_numpy())
    cap = cap.reshape(len(df), n)
    target = incremental_mw(df)
    mw = ipf_lift(target, cap, profiles)
    err = np.max(abs(target - mw.mean(1)), initial=0)
    rows["offered_mw"] = np.minimum(rows.maxavail_mw, mw.sum(2).ravel())
    rows[Q_COLS] = np.minimum(
        mw.reshape(-1, 11).cumsum(1)[:, :10], rows.offered_mw.to_numpy()[:, None]
    )
    return rows, err


def lift_blocks_to_hours_and_evening_hh(
    block_forecast: BlockStackForecast,
    hourly_availability=None,
    evening_hh_availability=None,
    diurnal_library=None,
) -> HourlyStackForecast:
    """Inputs are keyed by path_id, model_entity and hour_start/evening_hh_start.

    With no explicit ceiling frames use the parent availability. Each pair of
    half-hours reconciles to its hour, including 15:00 inside the solar block.
    """
    df = block_forecast.df.reset_index(drop=True)
    df["calendar_date"] = nem_series(df.calendar_date).dt.normalize()
    if (
        df.empty
        or df.duplicated(["path_id", "model_entity", "calendar_date", "block_id"]).any()
    ):
        raise ValueError("empty or duplicate block rows")
    parts = []
    errors = []
    pair_caps = None
    if evening_hh_availability is not None:
        hh = evening_hh_availability
        pair_caps = hh.groupby(
            ["path_id", "model_entity", nem_series(hh.evening_hh_start).dt.floor("h")],
            observed=True,
        ).maxavail_mw.mean()
    for block, a, b, _ in DIURNAL_BLOCKS:
        sub = df[df.block_id == block]
        if len(sub):
            part, e = _expand(
                sub,
                np.arange(a, b) * 60,
                "hour_start",
                hourly_availability,
                diurnal_library,
                pair_caps if a < 21 and b > 15 else None,
            )
            parts.append(part)
            errors.append(e)
    if not df.block_id.isin([b[0] for b in DIURNAL_BLOCKS]).all():
        raise ValueError("unknown block")
    hours = pd.concat(parts, ignore_index=True).sort_values(
        ["path_id", "model_entity", "hour_start"], ignore_index=True
    )
    scan = hours[hours.hour_start.dt.hour.between(15, 20)].copy()
    scan["calendar_date"] = scan.hour_start
    hh, he = _expand(
        scan, [0, 30], "evening_hh_start", evening_hh_availability, diurnal_library
    )
    hh["calendar_date"] = hh.evening_hh_start.dt.normalize()
    return HourlyStackForecast(
        hours,
        hh,
        dict(
            max_block_mean_error_mw=float(max(errors)),
            max_hour_mean_error_mw=float(he),
            max_ceiling_violation_mw=float(
                max(
                    0,
                    (hours.offered_mw - hours.maxavail_mw).max(),
                    (hh.offered_mw - hh.maxavail_mw).max(),
                )
            ),
        ),
    )
