"""Regression cases from the v2 review plus accounting and state-invariance gates."""

from __future__ import annotations

from dataclasses import replace
import numpy as np
import pandas as pd
import pytest

from btm_battery_v3 import engine
from btm_battery_v3.accounting import validate
from btm_battery_v3.drivers import drivers
from btm_battery_v3.engine import histories, forecast_batch, one_path, asof_indices
from btm_battery_v3.fleet import (
    COUNT,
    ENERGY,
    POWER,
    LOAD,
    PV,
    RESERVE,
    EXPORT,
    POLICY,
    ENROLLED,
    COMMERCIAL,
    MIDDAY,
    VPP,
    Scenario,
    Stock,
    cells,
    MODES,
)
from btm_battery_v3.physics import (
    HOUSE,
    SUN,
    PRICE,
    FREE,
    SETTLE,
    IX,
    COLUMNS,
    N_GRID,
    choose,
    schedule,
    rule,
    predict,
    replay,
)
from btm_battery_v3.vintages import STEP
from btm_battery_v3.walkforward import advance

S = Scenario()
ETA = np.sqrt(0.88)


def stock():
    return Stock(
        "SA1",
        pd.Timestamp("2025-06-30"),
        np.array(
            [
                [1000.0, 14.0, 6.0],
                [1500.0, 34.0, 10.0],
                [500.0, 17.0, 4.0],
                [0.0, 0.0, 0.0],
            ]
        ),
        2000.0,
        0.3,
    )


def one():
    return np.array([1.0, 100.0, 12.0, 1.0, 10.0, 0.10, 5.0, VPP, 1.0, 0.0, 1.0])


def input_path():
    x = np.zeros((12, 9))
    x[:, HOUSE] = 1.0
    x[:, PRICE] = [40, 10, 20, -200, -300, 60, 80, 100, 140, 300, 1200, 100]
    x[:, SETTLE] = x[:, PRICE]
    return x


def solve(row, x, initial, sc=S):
    return forecast_batch(
        row[None, None, :], np.array([0]), x[None], np.array([[initial]]), sc
    )[0]


@pytest.mark.parametrize("mode", MODES)
def test_stock_constraints_mean_invariance_and_commercial_segment(mode):
    s = stock()
    a = cells(s, mode)
    np.testing.assert_allclose(
        [
            a[:, COUNT].sum() * 1000,
            a[:, COUNT] @ a[:, ENERGY],
            a[:, COUNT] @ a[:, POWER],
        ],
        s.totals,
    )
    assert a[:, COUNT] @ a[:, LOAD] == pytest.approx(3.0)
    avg = cells(s, "single")[0]
    assert a[:, COUNT] @ a[:, PV] == pytest.approx(3.0 * avg[PV])
    if mode != "single":
        assert len(a) == 244
        assert a[a[:, COMMERCIAL] > 0, COUNT] @ a[
            a[:, COMMERCIAL] > 0, ENERGY
        ] == pytest.approx(65.0 / 21)
        assert a[:, LOAD].std() > 0 and a[:, RESERVE].std() > 0
    if mode == "vpp":
        assert a[a[:, POLICY] == VPP, COUNT].sum() == pytest.approx(
            0.3 * 0.72 * 3.0 * (1 - 1 / 84)
        )
        assert (a[:, ENROLLED] > 0).sum() > 0
    else:
        assert not (a[:, POLICY] == VPP).any()


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(capacity_multiplier=0),
        dict(round_trip_efficiency=1.1),
        dict(load_multiplier=-0.5),
        dict(tou_share=0.9, vpp_share=0.11),
        dict(midday_adoption=1.25),
        dict(round_trip_efficiency=0),
        dict(max_soc=0.1),
        dict(export_cap_kw=-1),
        dict(terminal_value=np.nan),
    ],
)
def test_invalid_physical_prior(kwargs):
    with pytest.raises(ValueError):
        Scenario(**kwargs)


def test_full_battery_negative_price_cannot_hide_charge_or_losses():
    row = one()
    x = input_path()[:1].copy()
    x[0, HOUSE] = 0.0
    x[0, PRICE] = -1000.0
    ans = schedule(row, x, 95.0, 0.95, ETA, 0.5, 42.0, 125.0, False)
    assert ans[0] == pytest.approx(0.0)
    out = predict(
        row[None, None],
        np.array([0]),
        x[None],
        np.array([[0.95]]),
        0.95,
        ETA,
        42.0,
        125.0,
        True,
    )
    assert out[0, 0, IX["soc_mwh"]] == 95.0
    assert np.all(
        out[0, 0, [IX[c] for c in ("charge_mw", "discharge_mw", "loss_mwh")]] == 0.0
    )
    assert max(validate(out).values()) < 1e-10


def test_controller_matches_independent_piecewise_minimum():
    """Check one Bellman update with arbitrary, even non-convex, future values.

    At each possible end energy the meter cost is linear between energy
    knots, zero power, zero meter flow and the export limit. Enumerating
    these in energy space checks both the chosen action and its reported cost.
    """
    rng = np.random.default_rng(20261221)
    for i in range(216):
        cap = rng.uniform(3, 100)
        lo, hi = cap * rng.uniform(0.05, 0.25), cap * rng.uniform(0.8, 1)
        energy = (lo, hi, rng.uniform(lo, hi))[i % 3]
        power = rng.uniform(1, 20)
        limit = 0.0 if i % 5 == 0 else rng.uniform(0.1, 12)
        native = rng.uniform(-20, 15)
        eta = np.sqrt(rng.uniform(0.7, 1))
        duration = 0.5 if (i // 18) % 2 else 1 / 12
        price = (-1000, -50, 0, 300, 20000, rng.uniform(-1000, 12000))[(i // 3) % 6]
        wear = rng.uniform(0, 120)
        future = rng.normal(0, 2000, N_GRID + 1)
        action, cost = choose(
            energy,
            cap,
            power,
            limit,
            lo,
            hi,
            eta,
            duration,
            native,
            float(price),
            wear,
            future,
        )
        # The grid can supply only 7 kW of charge above available solar.
        low = max(lo, energy - duration / eta * min(power, max(0, native + limit)))
        high = min(hi, energy + duration * eta * min(power, 7 + max(0, -native)))
        knots = np.linspace(lo, hi, len(future))
        splits = np.array([0.0, native, native + limit])
        breaks = energy - duration * np.where(splits >= 0, splits / eta, splits * eta)
        ends = np.clip(np.concatenate(([low, high], knots, breaks)), low, high)
        kw = np.where(ends < energy, eta, 1 / eta) * (energy - ends) / duration
        meter = np.maximum(native - kw, -limit)
        bill = np.maximum(meter, 0) * (price + 180) + np.minimum(meter, 0) * price
        optimum = np.min(
            (bill + wear * np.maximum(kw, 0)) * duration
            + np.interp(ends, knots, future)
        )
        end = energy - duration * (action / eta if action > 0 else action * eta)
        assert low - 1e-9 <= end <= high + 1e-9
        grid = max(native - action, -limit)
        actual = duration * (
            grid * price + 180 * max(grid, 0) + wear * max(action, 0)
        ) + np.interp(end, knots, future)
        assert actual == pytest.approx(optimum, abs=1e-8)
        assert cost == pytest.approx(actual, abs=1e-8)


def test_surplus_is_volume_limited_and_meter_cap_binds():
    row = one()
    x = input_path()
    x[:, PRICE] = 80.0
    x[0, PRICE] = -800.0
    x[0, SUN] = 0.35
    y = solve(row, x, 0.20)
    assert y[0, IX["solar_charge_mw"]] == pytest.approx(2.5)
    assert y[0, IX["grid_charge_mw"]] == pytest.approx(7.0)
    assert (y[:, IX["charge_mw"]] * y[:, IX["discharge_mw"]] == 0.0).all()
    x[:, PRICE] = 2000.0
    x[:, SUN] = 0
    y = solve(row, x, 0.8)
    assert y[:, IX["export_mw"]].max() <= 5.0 + 1e-9
    assert y[:, IX["discharge_mw"]].max() == pytest.approx(6.0)
    validate(y, continuous=True)


def test_free_midday_charging_respects_usage_allowance():
    row = one()
    row[POLICY] = MIDDAY
    x = input_path()[0]
    x[FREE] = 1.0
    assert rule(row, x, 20.0, 95.0, ETA, 0.5, 6.5) == pytest.approx(-1.5)
    assert rule(row, x, 20.0, 95.0, ETA, 0.5, 8.5) == pytest.approx(0.0)


def test_household_imports_and_exports_are_not_netted_before_clipping():
    a = one()
    a[POLICY] = 0
    a[ENROLLED] = 0
    a[PV] = 0
    b = a.copy()
    b[PV] = 12
    x = input_path()[:1].copy()
    x[:, SUN] = 1.0
    cat = np.stack([a, b])[None]
    y, _ = replay(
        cat, np.array([0]), x, 0.95, ETA, 0.5, np.array([0.1, 0.95]), cat[0], False
    )
    assert y[0, IX["import_mw"]] == 1.0 and y[0, IX["export_mw"]] == 5.0
    assert y[0, IX["net_grid_mw"]] == -4.0 and y[0, IX["curtail_mw"]] == 6.0
    validate(y)


def test_absorbing_curtailment_does_not_raise_meter_demand():
    row = one()
    row[POLICY] = 0
    row[ENROLLED] = 0
    row[EXPORT] = 0
    x = input_path()
    x[:, SUN] = 1.0
    y = solve(row, x, 0.15)
    assert y[0, IX["net_mw"]] == -9 and y[0, IX["demand_reduction_mw"]] == 0
    validate(y, continuous=True)


def test_settlement_only_shock_does_not_redispatch_and_planning_shock_can():
    row = one()
    x = input_path()
    y = solve(row, x, 0.25)
    other = x.copy()
    other[:, SETTLE] *= 2
    z = solve(row, other, 0.25)
    only = IX["vpp_meter_saving_aud"]
    np.testing.assert_array_equal(
        np.delete(y, only, axis=1), np.delete(z, only, axis=1)
    )
    assert not np.allclose(y[:, only], z[:, only])
    other = x.copy()
    other[:, PRICE] = 80.0
    control = solve(row, other, 0.25)
    assert not np.allclose(y[:, IX["net_mw"]], control[:, IX["net_mw"]])
    assert np.any(np.abs(y[:, IX["incremental_dr_mw"]]) > 0)
    assert not control[:, IX["incremental_dr_mw"]].any()
    with pytest.raises(ValueError, match="complete fixed"):
        forecast_batch(
            row[None, None], np.array([0]), x[None, :2], np.array([[0.25]]), S
        )


def test_policy_uses_later_leads_not_only_first_price():
    row = one()
    x = input_path()
    x[:, PRICE] = 180.0
    y = solve(row, x, 0.1)
    x[-1, PRICE] = 5000.0
    z = solve(row, x, 0.1)
    assert z[-1, IX["discharge_mw"]] > y[-1, IX["discharge_mw"]] + 1.0
    assert z[:-1, IX["charge_mw"]].sum() > y[:-1, IX["charge_mw"]].sum()


def test_fleet_energy_transfer_entry_and_retirement():
    a = one()
    a[POLICY] = 0
    a[ENROLLED] = 0
    b = a.copy()
    b[COUNT] *= 2
    cat = np.array([[a], [b]])
    x = np.zeros((4, 9))
    y, states = histories(cat, np.array([0, 1, 1, 0]), x, S, save_states=True)
    np.testing.assert_allclose(
        y[:, IX["fleet_energy_change_mwh"]], [0.0, 35.0, 0.0, -35.0]
    )
    np.testing.assert_allclose(y[:, IX["soc_mwh"]], [35.0, 70.0, 70.0, 35.0])
    assert states.shape == (4, 1)
    assert max(validate(y, continuous=True).values()) < 1.0e-9
    y[2, IX["net_mw"]] += 1.0
    with pytest.raises(ValueError):
        validate(y)


def test_state_cutoff_is_independent_of_later_actuals():
    a = cells(stock(), "vpp")
    b = cells(stock(), "vpp", replace(S, capacity_multiplier=1.1))
    cat = np.stack([a, b])
    x = input_path()
    ix = np.array([0] * 7 + [1] * 5)
    pos = np.array([8])
    _, actual = histories(cat, ix, x, S, save_states=True)
    state = advance(cat, ix, actual, pos, x[None, 7:9], 0.95, ETA)
    np.testing.assert_allclose(state, actual[[8]])
    bad = x.copy()
    bad[7:, PRICE] = -1000
    bad[7:, SUN] = 1.0
    _, changed = histories(cat, ix, bad, S, save_states=True)
    newer = advance(cat, ix, changed, pos, x[None, 7:9], 0.95, ETA)
    assert not np.allclose(changed[8], actual[8])
    np.testing.assert_array_equal(state, newer)


def test_scenario_and_state_window_are_independent_of_request(monkeypatch):
    t = pd.date_range("2023-09-01 00:30", periods=480, freq=STEP)
    p = pd.DataFrame(
        dict(
            rrp=np.resize(input_path()[:, PRICE], len(t)),
            temp_c=17.0,
            rooftop=1500 * np.maximum(0, np.sin((t.hour - 6) * np.pi / 12)),
            n_5min_obs=6,
        ),
        index=t,
    )
    monkeypatch.setattr(engine, "historical_inputs", lambda *args: p)
    s = replace(stock(), month_end=pd.Timestamp("2023-01-31"))
    monkeypatch.setattr(engine, "stocks_from_v2", lambda region: [s])
    left = engine.simulation("SA1", t[90], t[175], mode="vpp")
    right = engine.simulation("SA1", t[125], t[235], mode="vpp")
    pd.testing.assert_frame_equal(left.loc[t[125] :], right.loc[: t[175]])
    with pytest.raises(ValueError):
        engine.simulation("SA1", t[-3], t[-1] + STEP)
    p.drop(index=t[23], inplace=True)
    with pytest.raises(ValueError):
        engine.simulation("SA1", t[125], t[225])


def test_stock_lag_never_interpolates_future_month():
    s = stock()
    next_s = replace(s, month_end=pd.Timestamp("2025-07-31"))
    a = next_s.month_end + pd.Timedelta(days=46)
    assert asof_indices([a - STEP, a], [s, next_s], 45).tolist() == [0, 1]
    with pytest.raises(ValueError):
        asof_indices([s.month_end], [s], 45)


def test_pv_shape_uses_dc_basis_and_price_paths_are_separate():
    t = pd.date_range("2026-04-01", periods=12, freq=STEP)
    x = drivers(
        t,
        "SA1",
        23.0,
        1000.0,
        2000.0,
        200.0,
        replace(S, settlement_price_multiplier=1.5),
    )
    assert (
        np.all(x[:, SUN] == 0.5)
        and np.all(x[:, PRICE] == 200.0)
        and np.all(x[:, SETTLE] == 300.0)
    )
    assert len(COLUMNS) == len(IX)
    with pytest.raises(ValueError):
        drivers(t, "SA1", 23.0, 1000.0, 2000.0, np.nan)
    with pytest.raises(ValueError):
        drivers(t, "SA1", 23.0, 1000.0, 0.0, 100.0)
    y = one_path(stock(), "passive", S, x, x)
    assert max(validate(y, continuous=True).values()) < 1.0e-8
