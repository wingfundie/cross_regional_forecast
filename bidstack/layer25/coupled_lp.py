"""Persistent five-node HiGHS LP and fixed-matrix dual-simplex batch replay.

Positive flow uses the canonical AEMO direction. Only incremental MW belong
in the supply array. A final indicative tail price represents the open bin.
Shortfall and spill are explicit emergency variables, never silently netted.
"""

from typing import NamedTuple
import highspy
import numpy as np
from numba import njit, prange
from bidstack.config import RRN_PRICE_KNOTS
from bidstack.layer1.network_envelopes import EDGES, validate_links

PRICES = (*RRN_PRICE_KNOTS, 2000)
FLEX = (58.333333333, 75.0, 91.666666667)
FLOW = 55 + 5 * len(FLEX)
# Multiple of the 256-row basis reset in _batch. Keep a short tail with
# the preceding block so the kernel never switches to its small-job width.
_BLOCK_ROWS = 16_384


class Dispatch(NamedTuple):
    tranches: np.ndarray
    charging: np.ndarray
    flow: np.ndarray
    unserved: np.ndarray
    spill: np.ndarray


def _unpack(x, n):
    return Dispatch(
        x[:, :55].reshape(-1, 5, 11),
        x[:, 55:FLOW].reshape(-1, 5, len(FLEX)).sum(2),
        x[:, FLOW : FLOW + n] - x[:, FLOW + n : FLOW + 2 * n],
        x[:, -10:-5],
        x[:, -5:],
    )


@njit(parallel=True)
def _batch(tab0, basic0, state0, rc0, upper, rhs, x, fail, nlinks, storage=None):
    """Bounded dual simplex. Basic columns are zero in state, lower +1, upper -1.

    Last five tableau columns hold B^-1. Recompute basic MW from each new
    dispatch RHS and nonbasic bounds. Rebase periodically to bound drift.
    """
    n = upper.shape[1]
    width = 256 if len(x) >= 2048 else 25
    if storage is not None:
        width = len(storage[3])
    for chunk in prange((len(x) + width - 1) // width):
        tab = tab0.copy()
        basic = basic0.copy()
        state = state0.copy()
        rc = rc0.copy()
        v = np.empty(5)
        existing = np.empty(5)
        for t in range(chunk * width, min(len(x), (chunk + 1) * width)):
            if storage is not None:
                energy, capacity, available, steps, ec, ed, tranche = storage
                step = t - chunk * width
                dt = steps[step]
                for i in range(5):
                    e = energy[chunk, step, i]
                    existing[i] = upper[t, 11 * i + tranche]
                    upper[t, 11 * i + tranche] += min(
                        available[chunk, step, i], e * ed / dt
                    )
                    charge = (capacity[chunk, i] - e) / (dt * ec * len(FLEX))
                    for j in range(55 + i * len(FLEX), 55 + (i + 1) * len(FLEX)):
                        upper[t, j] = min(upper[t, j], charge)
            for i in range(5):
                v[i] = 0.0
                for j in range(5):
                    v[i] += tab[i, n + j] * rhs[t, j]
            for j in range(n):
                if state[j] < 0:
                    for i in range(5):
                        v[i] -= tab[i, j] * upper[t, j]
            for iteration in range(120):
                worst = 1e-7
                row = -1
                sign = 0
                for i in range(5):
                    if -v[i] > worst:
                        worst = -v[i]
                        row = i
                        sign = 1
                    if v[i] - upper[t, basic[i]] > worst:
                        worst = v[i] - upper[t, basic[i]]
                        row = i
                        sign = -1
                if row < 0:
                    break
                col = -1
                ratio = 1e30
                for j in range(n):
                    if sign * tab[row, j] * state[j] < -1e-9:
                        candidate = abs(rc[j] / tab[row, j])
                        if candidate < ratio:
                            ratio = candidate
                            col = j
                if col < 0:
                    fail[t] = True
                    break
                old = basic[row]
                delta = -sign * worst / tab[row, col]
                for i in range(5):
                    v[i] -= delta * tab[i, col]
                v[row] = delta + (upper[t, col] if state[col] < 0 else 0.0)
                state[old] = sign
                state[col] = 0
                basic[row] = col
                pivot = tab[row, col]
                for j in range(n + 5):
                    tab[row, j] /= pivot
                for i in range(5):
                    if i != row:
                        factor = tab[i, col]
                        if factor != 0:
                            for j in range(n + 5):
                                tab[i, j] -= factor * tab[row, j]
                factor = rc[col]
                for j in range(n):
                    rc[j] -= factor * tab[row, j]
            else:
                fail[t] = True
            for j in range(n):
                x[t, j] = upper[t, j] if state[j] < 0 else 0.0
            for i in range(5):
                x[t, basic[i]] = v[i]
            for j in range(nlinks):
                if min(x[t, FLOW + j], x[t, FLOW + nlinks + j]) > 1e-7:
                    fail[t] = True
            if storage is not None:
                for i in range(5):
                    d = max(0.0, x[t, 11 * i + tranche] - existing[i])
                    c = 0.0
                    for j in range(55 + i * len(FLEX), 55 + (i + 1) * len(FLEX)):
                        c += x[t, j]
                    if min(c, d) > 1e-7:
                        fail[t] = True
                    updated = energy[chunk, step, i] + dt * (c * ec - d / ed)
                    energy[chunk, step + 1, i] = max(
                        0.0, min(capacity[chunk, i], updated)
                    )


class CoupledLP:
    def __init__(self, loss, prices=PRICES):
        self.loss = np.asarray(loss, float)
        n = self.n = len(loss)
        validate_links(np.zeros(n), np.zeros(n), self.loss)
        if len(prices) != 11 or not np.all(np.diff(prices) > 0):
            raise ValueError("11 increasing tranche prices required")
        eye = np.eye(5)
        links = np.zeros((5, 2 * n))
        for j, (a, b) in enumerate(EDGES[:n]):
            links[a, j] = links[b, n + j] = -1
            links[b, j] = links[a, n + j] = 1 - self.loss[j]
        self.A = np.column_stack(
            (eye.repeat(11, axis=1), -eye.repeat(len(FLEX), axis=1), links, eye, -eye)
        )
        self.cost = np.r_[
            np.tile(prices, 5),
            -np.tile(FLEX, 5),
            np.full(2 * n, 0.001),
            np.full(10, 1e5),
        ]
        h = self.highs = highspy.Highs()
        for option, value in (
            ("output_flag", False),
            ("presolve", "off"),
            ("solver", "simplex"),
            ("threads", 1),
        ):
            h.setOptionValue(option, value)
        size = len(self.cost)
        self.cols = np.arange(size, dtype=np.int32)
        self.rows = np.arange(5, dtype=np.int32)
        self.zero = np.zeros(size)
        h.addVars(size, self.zero, np.ones(size))
        h.changeColsCost(size, self.cols, self.cost)
        for row in self.A:
            nz = np.flatnonzero(row).astype(np.int32)
            h.addRow(0.0, 0.0, len(nz), nz, row[nz])
        # Derive a dual feasible structural basis from the persistent LP.
        self._solve(np.full(size, 100.0), np.arange(5) * 7.0 + 550.25)
        basic = h.getBasicVariables()[1]
        if min(basic) < 0:
            raise RuntimeError("nonstructural initial basis")
        inv = np.linalg.inv(self.A[:, basic])
        tab = np.ascontiguousarray(np.column_stack((inv @ self.A, inv)))
        rc = self.cost - self.cost[basic] @ tab[:, :size]
        state = np.where(rc < 0, -1, 1).astype(np.int32)
        state[basic] = 0
        self.initial = (tab, basic, state, rc)
        self.last_fallbacks = 0

    def _solve(self, upper, rhs):
        h = self.highs
        h.changeColsBounds(len(upper), self.cols, self.zero, upper)
        h.changeRowsBounds(5, self.rows, rhs, rhs)
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError(h.modelStatusToString(h.getModelStatus()))
        x = np.array(h.getSolution().col_value)
        # Negative supply prices can otherwise reward artificial round trips.
        for j in range(FLOW, FLOW + self.n):
            if min(x[j], x[j + self.n]) > 1e-7:
                candidates = []
                for k in (j, j + self.n):
                    restricted = upper.copy()
                    restricted[k] = 0.0
                    candidates.append(self._solve(restricted, rhs))
                return min(candidates, key=lambda a: a @ self.cost)
        return x

    def clear(
        self, supply, demand, lower, upper, flex=0.0, *, batch=True, _storage=None
    ):
        """[T,5,11], [T,5], [T,links], [T,links], [T,5] maximum flexible load."""
        supply = np.asarray(supply, float)
        demand = np.asarray(demand, float)
        t = len(demand)
        if demand.shape != (t, 5) or supply.shape != (t, 5, 11):
            raise ValueError("expected [interval,5,11] and [interval,5]")
        lo, hi = [
            np.broadcast_to(np.asarray(a, float), (t, self.n)) for a in (lower, upper)
        ]
        validate_links(lo, hi, self.loss)
        flex = np.broadcast_to(flex, (t, 5))
        x = np.empty((t, len(self.cost)))
        fail = np.zeros(t, dtype=bool)
        # Storage paths carry state across steps. Only independent dispatch
        # rows can be split without changing the path index and fallback.
        begin = 0
        while begin < t:
            end = begin + _BLOCK_ROWS
            if _storage is not None or t - end < 2048:
                end = t
            rows = slice(begin, end)
            self._clear_block(
                supply[rows], demand[rows], lo[rows], hi[rows], flex[rows],
                x[rows], fail[rows], batch, _storage,
            )
            begin = end
        self.last_fallbacks = int(fail.sum())
        result = _unpack(x, self.n)
        return (result, fail) if _storage is not None else result

    def _clear_block(self, supply, demand, lo, hi, flex, x, fail, batch, storage):
        t = len(demand)
        cap = np.empty((t, len(self.cost)))
        cap[:, :55] = supply.reshape(t, 55)
        cap[:, 55:FLOW].reshape(t, 5, len(FLEX))[:] = flex[:, :, None] / len(FLEX)
        # Mandatory signed flow is a lower-bound shift. Opposite arc is disabled.
        arc = slice(FLOW, FLOW + 2 * self.n)
        fixed = np.column_stack([np.maximum(lo, 0.0), np.maximum(-hi, 0.0)])
        cap[:, arc] = (
            np.column_stack([np.maximum(hi, 0.0), np.maximum(-lo, 0.0)]) - fixed
        )
        cap[:, -10:] = 1e7
        if not np.isfinite(cap).all() or cap.min() < 0 or not np.isfinite(demand).all():
            raise ValueError("invalid MW")
        rhs = np.ascontiguousarray(demand - fixed @ self.A[:, arc].T)
        if batch:
            _batch(*self.initial, cap, rhs, x, fail, self.n, storage)
        else:
            fail[:] = True
        if storage is None:
            for i in np.flatnonzero(fail):
                x[i] = self._solve(cap[i], rhs[i])
        # For storage, the caller replays the entire path on any failed step.
        x[:, arc] += fixed
