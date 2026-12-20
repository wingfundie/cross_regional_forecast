"""Intertemporal dispatch overlay. Fleet dimension can represent regional pools."""

from dataclasses import dataclass
import numpy as np


@dataclass
class Battery:
    energy: np.ndarray
    capacity: np.ndarray
    mw: np.ndarray
    eta_c: float = 0.95
    eta_d: float = 0.95

    def __post_init__(self):
        self.energy, self.capacity, self.mw = [
            x.copy()
            for x in np.broadcast_arrays(
                *[np.asarray(a, float) for a in (self.energy, self.capacity, self.mw)]
            )
        ]
        if not (
            0 < self.eta_c <= 1
            and 0 < self.eta_d <= 1
            and np.all(
                np.isfinite(self.energy + self.capacity + self.mw)
                & (self.energy >= 0)
                & (self.energy <= self.capacity)
                & (self.mw >= 0)
            )
        ):
            raise ValueError("invalid battery")

    def limits(self, dt=0.5, raise_mw=0.0, headroom_factor=1.0):
        if not (
            np.isfinite(dt)
            and dt > 0
            and np.all(np.asarray(raise_mw) >= 0)
            and np.all(
                (np.asarray(headroom_factor) >= 0) & (np.asarray(headroom_factor) <= 1)
            )
        ):
            raise ValueError("invalid time step or reserve")
        charge = np.minimum(self.mw, (self.capacity - self.energy) / (self.eta_c * dt))
        discharge = np.minimum(
            np.maximum(self.mw - raise_mw, 0) * headroom_factor,
            self.energy * self.eta_d / dt,
        )
        return charge, discharge

    def advance(self, charge, discharge, dt=0.5, raise_mw=0.0, headroom_factor=1.0):
        c, d = np.broadcast_arrays(
            np.asarray(charge, float), np.asarray(discharge, float)
        )
        cmax, dmax = self.limits(dt, raise_mw, headroom_factor)
        if not np.all(
            (c >= -1e-7)
            & (d >= -1e-7)
            & (c <= cmax + 1e-7)
            & (d <= dmax + 1e-7)
            & ((c <= 1e-7) | (d <= 1e-7))
        ):
            raise ValueError("infeasible battery dispatch")
        self.energy[...] = np.clip(
            self.energy + dt * (self.eta_c * c - d / self.eta_d), 0, self.capacity
        )
        return self.energy.copy()


def clear_storage(
    solver,
    battery,
    other_supply,
    demand,
    lower,
    upper,
    offers,
    charging,
    *,
    dt=0.5,
    raise_mw=0.0,
    headroom_factor=1.0,
    tranche=7
):
    """Chronological regional storage overlay for hourly, evening or mixed timesteps.

    Other supply excludes storage. Equal-price non-storage is dispatched first.
    Battery tranche must be above all charging bids. The caller retains the
    mutated energy vector for subsequent days. No reset at midnight.
    """
    from .coupled_lp import Dispatch, FLEX

    if not 0 <= tranche < 11 or solver.cost[tranche] <= max(FLEX):
        raise ValueError("storage tranche overlaps charging bids")
    demand = np.asarray(demand)
    t = len(demand)
    shape = demand.shape
    multi = demand.ndim == 3
    if battery.energy.shape != shape[1:] or shape[-1] != 5:
        raise ValueError("expected [time, (path,) region] and matching battery pools")
    offers, charging, raise_mw, headroom_factor = [
        np.broadcast_to(a, shape) for a in (offers, charging, raise_mw, headroom_factor)
    ]
    lo, hi = [np.broadcast_to(a, (*shape[:-1], solver.n)) for a in (lower, upper)]
    if (
        not np.isfinite(offers + charging).all()
        or np.any(offers < 0)
        or np.any(charging < 0)
    ):
        raise ValueError("negative storage MW")
    if multi:
        steps = np.ascontiguousarray(np.broadcast_to(dt, (t,)), dtype=float)
        if not np.all(np.isfinite(steps) & (steps > 0)) or not np.all(
            np.isfinite(raise_mw)
            & (raise_mw >= 0)
            & (headroom_factor >= 0)
            & (headroom_factor <= 1)
        ):
            raise ValueError("invalid time step or reserve")
        paths = shape[1]
        energy = np.empty((paths, t + 1, 5))
        energy[:, 0] = battery.energy
        available = np.minimum(
            offers, np.maximum(battery.mw - raise_mw, 0) * headroom_factor
        )
        storage = (
            energy,
            battery.capacity,
            np.ascontiguousarray(available.swapaxes(0, 1)),
            steps,
            battery.eta_c,
            battery.eta_d,
            tranche,
        )

        def flatten(a):
            return a.swapaxes(0, 1).reshape(paths * t, *a.shape[2:])

        packed, fail = solver.clear(
            flatten(other_supply),
            flatten(demand),
            flatten(lo),
            flatten(hi),
            flatten(np.minimum(charging, battery.mw)),
            _storage=storage,
        )
        result = Dispatch(
            *(a.reshape(paths, t, *a.shape[1:]).swapaxes(0, 1) for a in packed)
        )
        for p in np.flatnonzero(fail.reshape(paths, t).any(1)):
            pool = Battery(
                battery.energy[p],
                battery.capacity[p],
                battery.mw[p],
                battery.eta_c,
                battery.eta_d,
            )
            solved, energy[p] = clear_storage(
                solver,
                pool,
                other_supply[:, p],
                demand[:, p],
                lo[:, p],
                hi[:, p],
                offers[:, p],
                charging[:, p],
                dt=steps,
                raise_mw=raise_mw[:, p],
                headroom_factor=headroom_factor[:, p],
                tranche=tranche,
            )
            for a, b in zip(result, solved):
                a[:, p] = b
        battery.energy[...] = energy[:, -1]
        return result, energy.swapaxes(0, 1)
    states = [battery.energy.copy()]
    dispatch = []
    for i, h in enumerate(np.broadcast_to(dt, (t,))):
        cmax, dmax = battery.limits(h, raise_mw[i], headroom_factor[i])
        stack = np.array(other_supply[i], dtype=float, copy=True)
        existing = stack[..., tranche].copy()
        stack[..., tranche] += np.minimum(offers[i], dmax)
        result = solver.clear(
            stack.reshape(-1, 5, 11),
            demand[i].reshape(-1, 5),
            lo[i],
            hi[i],
            np.minimum(charging[i], cmax),
            batch=False,
        )
        d = np.maximum(
            0.0, result.tranches[:, :, tranche].reshape(existing.shape) - existing
        )
        states.append(
            battery.advance(
                result.charging.reshape(existing.shape),
                d,
                h,
                raise_mw[i],
                headroom_factor[i],
            )
        )
        dispatch.append(result)
    return Dispatch(*(np.concatenate(a) for a in zip(*dispatch))), np.array(states)
