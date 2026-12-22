"""KL projection of block means to hourly MW and nested evening half hours."""

import numpy as np
import pandas as pd
from numba import njit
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
            lambda multipliers: evaluate(multipliers)[:2],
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


# v25 dense lift. Availability and tranche profiles are separate: the former
# fixes each row's budget, the latter only distributes a fixed column total.
@njit(cache=True)
def _project_capped(parent, profile, cap, out):
    """Bounded proportional allocation, with exact residual transportation.

    Project columns onto target means, scale overfull slots, then distribute
    each column's deficit over the remaining row budgets in one pass. There
    is no forbidden cell inside a positive tranche in this lift.
    """
    n = len(cap)
    deficit = np.empty(11)
    slack = np.empty(n)
    for j in range(11):
        target = n * (parent[j] - (parent[j - 1] if j else 0.0))
        weight = 0.0
        for i in range(n):
            weight += profile[i, j] if cap[i] else 0.0
        for i in range(n):
            if weight > 0.0:
                out[i, j] = target * profile[i, j] / weight if cap[i] else 0.0
            else:
                out[i, j] = target / n
        deficit[j] = target
    for i in range(n):
        total = 0.0
        for j in range(11):
            total += out[i, j]
        factor = cap[i] / total if total > cap[i] else 1.0
        for j in range(11):
            out[i, j] *= factor
            deficit[j] -= out[i, j]
        slack[i] = max(cap[i] - total, 0.0)
    free = slack.sum()
    for i in range(n):
        share = slack[i] / free if free > 0.0 else 0.0
        cumulative = 0.0
        for j in range(11):
            cumulative += out[i, j] + share * max(0.0, deficit[j])
            out[i, j] = min(cap[i], cumulative)
        out[i, 11] = cap[i]


@njit(cache=True)
def _nested_capped(blocks, profiles, groups, caps, edges):
    days, _, entities, _ = blocks.shape
    out = np.empty((days, 48, entities, 12))
    hours = np.empty((24, 12))
    hour_caps = np.empty(24)
    for d in range(days):
        for e in range(entities):
            profile = profiles[groups[d], e]
            for i in range(24):
                hour_caps[i] = (caps[d, 2 * i, e] + caps[d, 2 * i + 1, e]) / 2
            for b in range(5):
                i, j = edges[b], edges[b + 1]
                _project_capped(blocks[d, b, e], profile[i:j], hour_caps[i:j], hours[i:j])
            for i in range(24):
                if hour_caps[i] == caps[d, 2 * i, e] == caps[d, 2 * i + 1, e] and not 15 <= i < 21:
                    out[d, 2 * i, e] = hours[i]
                    out[d, 2 * i + 1, e] = hours[i]
                    continue
                if 15 <= i < 21:
                    j = 24 + 2 * (i - 15)
                    pair = profile[j : j + 2]
                else:
                    pair = np.repeat(profile[i], 2).reshape(11, 2).T
                _project_capped(
                    hours[i], pair, caps[d, 2 * i : 2 * i + 2, e], out[d, 2 * i : 2 * i + 2, e]
                )
    return out


def cap_aware_lift(
    blocks, profiles, groups, *, capacity_profiles=None, slot_caps=None, physical_mw=None
):
    """Return [day,48,entity,12] with nested hour and block conservation.

    Supply [type,entity,36] fitted availability shapes or absolute [day,48,entity]
    scenario ceilings. Both child caps are resolved before projecting the hour.
    Outside the HH scan there is only hourly history. Use equal children there.
    The optional [day,5,entity] physical limit shrinks the fitted variation
    toward its block mean, preserving the mean without exceeding nameplate.
    """
    from bidstack.layer3.trained import SLOT_INDEX, check_curves

    z = check_curves(blocks)
    p, g = np.asarray(profiles, float), np.asarray(groups)
    if (
        z.ndim != 4
        or z.shape[1] != 5
        or not z.size
        or p.ndim != 4
        or p.shape[1:] != (z.shape[2], 36, 11)
        or g.shape != (len(z),)
        or g.dtype.kind not in "iu"
        or (g < 0).any()
        or (g >= len(p)).any()
        or not np.isfinite(p).all()
        or (p < 0).any()
    ):
        raise ValueError("invalid block, profile or group dimensions")
    if slot_caps is not None and capacity_profiles is not None:
        raise ValueError("choose a single availability basis")
    limit = None
    if physical_mw is not None:
        limit = np.broadcast_to(np.asarray(physical_mw, float), z.shape[:-1])
        if not np.isfinite(limit).all() or (limit < z[..., 11]).any():
            raise ValueError("infeasible physical capacity")
    if slot_caps is None:
        a = (
            np.ones(p.shape[:-1])
            if capacity_profiles is None
            else np.asarray(capacity_profiles, float)
        )
        if a.shape != p.shape[:-1] or not np.isfinite(a).all() or (a < 0).any():
            raise ValueError("invalid availability profiles")
        caps = a[g][:, :, SLOT_INDEX].transpose(0, 2, 1)
        for b, (_, start, stop, _) in enumerate(DIURNAL_BLOCKS):
            part = caps[:, 2 * start : 2 * stop]
            mean = part.mean(1, keepdims=True)
            # An unobserved shape has no information about within-block timing.
            part[:] = np.divide(part, mean, out=np.ones_like(part), where=mean > 0)
            part *= z[:, b : b + 1, :, 11]
            if limit is not None:
                parent = z[:, b : b + 1, :, 11]
                high = limit[:, b : b + 1]
                excess = part.max(1, keepdims=True) - parent
                ratio = np.divide(high - parent, excess, out=np.ones_like(excess), where=excess > 0)
                part[:] = np.minimum(high, parent + (part - parent) * np.minimum(ratio, 1))
    else:
        caps = np.asarray(slot_caps, float)
        if (
            caps.shape != (len(z), 48, z.shape[2])
            or not np.isfinite(caps).all()
            or (caps < 0).any()
        ):
            raise ValueError("invalid half-hour capacities")
    edges = np.array([0] + [b for _, _, b, _ in DIURNAL_BLOCKS])
    if limit is not None and any(
        (caps[:, 2 * i : 2 * j] > limit[:, b : b + 1]).any()
        for b, (i, j) in enumerate(zip(edges, edges[1:]))
    ):
        raise ValueError("half-hour ceilings exceed physical capacity")
    means = np.stack([caps[:, 2 * i : 2 * j].mean(1) for i, j in zip(edges, edges[1:])], 1)
    if (means + 1e-9 < z[..., 10]).any() or not np.allclose(means, z[..., 11], atol=1e-9, rtol=0):
        raise ValueError("infeasible block totals or inconsistent half-hour ceilings")
    slots = check_curves(_nested_capped(z, p, g, caps, edges))
    for b, i, j in zip(range(5), edges, edges[1:]):
        if not np.allclose(slots[:, 2 * i : 2 * j].mean(1), z[:, b], atol=1e-8, rtol=0):
            raise ArithmeticError("nested slot lift lost block MW")
    return slots
