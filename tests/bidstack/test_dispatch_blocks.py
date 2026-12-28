"""Independent LP rows can release scratch space at a basis reset."""

import numpy as np
import pytest

from bidstack.layer25 import coupled_lp as lp


@pytest.mark.parametrize("links,tail", [(6, 1), (7, 2048)])
def test_blocked_dispatch_matches_single_call(monkeypatch, links, tail):
    rng = np.random.default_rng(218)
    n = 2 * 2048 + tail
    supply = rng.uniform(0, 500, (n, 5, 11))
    demand = rng.uniform(1100, 2900, (n, 5))
    lo = rng.uniform(-600, -50, (n, links))
    hi = rng.uniform(50, 600, (n, links))
    lo[2047:2049, 0] = 25
    hi[4095:, 2] = -15
    loss = np.linspace(0.02, 0.1, links)
    args = supply, demand, lo, hi, np.arange(5) * 12.5
    single = lp.CoupledLP(loss)
    expected = single.clear(*args)
    monkeypatch.setattr(lp, "_BLOCK_ROWS", 2048)
    blocked = lp.CoupledLP(loss)
    sizes = []
    original = blocked._clear_block

    def record(rows, *args):
        sizes.append(len(rows))
        return original(rows, *args)

    monkeypatch.setattr(blocked, "_clear_block", record)
    actual = blocked.clear(*args)
    assert sizes == ([2048, 2049] if tail == 1 else [2048] * 3)
    assert blocked.last_fallbacks == single.last_fallbacks
    for a, b in zip(actual, expected):
        np.testing.assert_array_equal(a, b)

    demand[-1, 0] = np.nan
    with pytest.raises(ValueError, match="invalid MW"):
        blocked.clear(*args)
