"""Vectorised NumPy inputs with compiled residual-path augmentation for all risk knots."""

from functools import lru_cache
from typing import NamedTuple
import numpy as np
from numba import njit, prange
from bidstack.layer1.network_envelopes import EDGES, validate_links

KNOTS = (100, 150, 300)


class Margins(NamedTuple):
    isolated: np.ndarray
    coupled: np.ndarray
    flow: np.ndarray


@lru_cache(None)
def _paths(loss):
    """All simple source/sink paths in order of least loss, then hops."""
    paths = []

    def walk(start, node, seen, path, gain):
        if path:
            paths.append(
                (1 - gain, len(path), start, node, *path, *([0] * (4 - len(path))))
            )
        for j, (a, b) in enumerate(EDGES[: len(loss)]):
            if node in (a, b):
                other = b if node == a else a
                if other not in seen:
                    walk(
                        start,
                        other,
                        seen | {other},
                        path + [j + 1 if node == a else -j - 1],
                        gain * (1 - loss[j]),
                    )

    for i in range(5):
        walk(i, i, {i}, [], 1.0)
    return np.array([p[1:] for p in sorted(paths)], np.int32)


@njit(parallel=True, cache=True)
def _augment(supply, requirement, iso, m, lo, hi, loss, paths, flows, edges):
    for t in prange(len(m)):
        for k in range(3):
            r = m[t, k]
            for i in range(5):
                v = float(supply[t, k, i]) - float(requirement[t, i])
                iso[t, k, i] = v
                r[i] = v
            f = flows[t, k]
            for j in range(len(loss)):
                a, b = edges[j]
                v = max(lo[t, j], min(hi[t, j], 0.0))
                f[j] = v
                r[a] -= v + max(-v, 0.0) * loss[j]
                r[b] += v - max(v, 0.0) * loss[j]
            # Reverse residuals refund losses up to zero. Revisit paths when
            # rerouting opens a bottleneck, including on a seven-link mesh.
            while True:
                positive = False
                negative = False
                for i in range(5):
                    positive |= r[i] > 1e-7
                    negative |= r[i] < -1e-7
                if not positive or not negative:
                    break
                changed = False
                for p in paths:
                    n, a, b = p[0], p[1], p[2]
                    if r[a] <= 1e-7 or r[b] >= -1e-7:
                        continue
                    send = r[a]
                    gain = 1.0
                    for h in range(n):
                        code = p[3 + h]
                        j = abs(code) - 1
                        room = hi[t, j] - f[j] if code > 0 else f[j] - lo[t, j]
                        if room < 1e-7:
                            send = 0.0
                            break
                        eta = 1 - loss[j]
                        if code * f[j] < 0:
                            eta = 1 / eta
                            room = min(room, abs(f[j])) / eta
                        send = min(send, room / gain)
                        gain *= eta
                    send = min(send, -r[b] / gain)
                    if send < 1e-8:
                        continue
                    changed = True
                    r[a] -= send
                    for h in range(n):
                        code = p[3 + h]
                        j = abs(code) - 1
                        eta = 1 - loss[j]
                        if code * f[j] < 0:
                            send /= eta
                            f[j] += send if code > 0 else -send
                        else:
                            f[j] += send if code > 0 else -send
                            send *= eta
                    r[b] += send
                if not changed:
                    break


def fast_margin(supply, requirement, lower, upper, loss):
    """Inputs [interval,3,5] cumulative MW and [interval,5] net base MW."""
    supply = np.asarray(supply)
    requirement = np.asarray(requirement)
    if supply.shape != (len(requirement), 3, 5) or requirement.shape != (
        len(supply),
        5,
    ):
        raise ValueError("expected [interval,3,5] and [interval,5]")
    iso = np.empty(supply.shape)
    loss = np.asarray(loss, float)
    shape = (len(iso), len(loss))
    lo, hi = [np.broadcast_to(np.asarray(x, float), shape) for x in (lower, upper)]
    validate_links(lo, hi, loss)
    coupled = np.empty_like(iso)
    flow = np.empty((len(iso), 3, len(loss)))
    # Imported topology can change independently of this module's JIT cache.
    _augment(supply, requirement, iso, coupled, lo, hi, loss, _paths(tuple(loss)), flow, EDGES)
    if not np.isfinite(iso).all():
        raise ValueError("invalid MW")
    return Margins(iso, coupled, flow)
