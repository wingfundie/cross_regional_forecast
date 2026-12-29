"""Run directly from repo root via runpy for manifest benchmarks."""

import os
import time
from datetime import datetime
import numpy as np
import pandas as pd
import pytest

from bidstack.config import LOCAL_MOUNTS as M, DATA_DIR, NEM_REGIONS
from bidstack.contracts.assumptions import load_pack, Override, resolve
from bidstack.contracts.manifest import sha256_file
from bidstack.ingest.weather_spine import record
from bidstack.layer1.calendar import quarter_calendar, origins
from bidstack.layer1.load_split import requirement, split_load, flexible_load
from bidstack.layer1.network_envelopes import (
    CAPACITY,
    LEADING,
    IDS,
    LINKS,
    calibrate,
    envelope,
    imports,
)
from bidstack.layer1.outages import simulate, schedule
from bidstack.layer1.weather_sim import sample_days, tilt
from bidstack.layer25.fast_margin import fast_margin
from bidstack.layer25.coupled_lp import CoupledLP, PRICES, FLEX
from bidstack.layer25.bess_soc import Battery, clear_storage


def check_dispatch(d, supply, demand, lo, hi, loss):
    net = imports(d.flow, loss)
    balance = np.abs(net.sum(1) + np.abs(d.flow) @ loss).max()
    residual = np.abs(
        d.tranches.sum(2) + net + d.unserved - d.spill - demand - d.charging
    ).max()
    assert balance < 1e-6 and residual < 1e-6
    assert np.all((d.flow >= lo - 1e-6) & (d.flow <= hi + 1e-6))
    assert np.all((d.tranches >= -1e-6) & (d.tranches <= supply + 1e-6))
    return dict(
        max_loss_error_mw=float(balance),
        max_nodal_error_mw=float(residual),
        max_unserved_mw=float(d.unserved.max()),
        max_spill_mw=float(d.spill.max()),
        spill_intervals=int((d.spill.max(axis=1) > 1e-6).sum()),
    )


def workload(n=200 * 90 * 17):
    rng = np.random.default_rng(1138)
    loss = np.array([0.059, 0.135, 0.091, 0.07, 0.124, 0.044])
    supply = rng.uniform(0.0, 500.0, (n, 5, 11))
    demand = rng.uniform(1100.0, 2900.0, (n, 5))
    lo = rng.uniform(-600.0, -50.0, (n, 6))
    hi = rng.uniform(50.0, 600.0, (n, 6))
    flex = rng.uniform(0.0, 200.0, (n, 5))
    return supply, demand, lo, hi, flex, loss


def benchmark(direct=False, n=200 * 90 * 17):
    s, d, lo, hi, flex, loss = workload(n)
    solver = CoupledLP(loss)
    knots = s.cumsum(axis=2)[:, :, 6:9].transpose(0, 2, 1).copy()
    fast_margin(knots[:3], d[:3], lo[:3], hi[:3], loss)
    solver.clear(s[:3], d[:3], lo[:3], hi[:3], flex[:3])
    start = time.perf_counter()
    margins = fast_margin(knots, d, lo, hi, loss)
    fast = time.perf_counter() - start
    np.testing.assert_allclose(
        margins.coupled, margins.isolated + imports(margins.flow, loss), atol=1e-6
    )
    del margins, knots
    start = time.perf_counter()
    result = solver.clear(s, d, lo, hi, flex, batch=not direct)
    full = time.perf_counter() - start
    return dict(
        intervals=len(s),
        fast_seconds=fast,
        lp_seconds=full,
        highs_rows=solver.last_fallbacks,
        protocol="200 x 90 x 17 synthetic varying supply, demand, bounds and elastic charging. Warm, inputs prepared. Dispatch only, no intertemporal SoC.",
        **check_dispatch(result, s, d, lo, hi, loss),
    )


def historical():
    """June 2026. Keep native bounds. Repeat hour and half-hour observations onto contained 5m ends."""
    files = [DATA_DIR / "stage_a" / "entity_hourly" / "2026_06.parquet"]
    stacks = pd.read_parquet(files[0])
    prior = files[0].with_name("2026_05.parquet")
    if prior.exists():
        files.append(prior)
        stacks = pd.concat([stacks, pd.read_parquet(prior)])
    knots = [f"q_{str(p).replace('-','neg')}_u16" for p in PRICES[:-1]] + [
        "offered_mw_u16"
    ]
    dispatchable = stacks[~stacks.is_vre_pool]
    stack = (
        dispatchable.groupby(["hour_start", "region_id"])[knots].sum().astype(float)
        * 0.5
    )
    raw = pd.read_parquet(
        M.interconnectors_5min_parquet,
        filters=[
            ("time", ">", pd.Timestamp("2026-06-01")),
            ("time", "<=", pd.Timestamp("2026-07-01")),
        ],
    )
    assert raw.INTERVENTION.eq(0).all()

    def wide(col):
        return raw.pivot(index="time", columns="INTERCONNECTORID", values=col)[
            list(IDS)
        ]

    lower, upper, actual = map(wide, ["IMPORTLIMIT", "EXPORTLIMIT", "MWFLOW"])
    crossed = (lower > upper).any(axis=1)
    hour = (lower.index - pd.Timedelta(minutes=5)).floor("h")
    missing = ~hour.isin(stack.index.get_level_values(0))
    valid = ~crossed & ~missing
    t = lower.index[valid]
    lo = lower.loc[t].values
    hi = upper.loc[t].values
    q = stack.reindex(
        pd.MultiIndex.from_product([hour[valid], NEM_REGIONS])
    ).values.reshape(len(t), 5, 11)
    supply = np.diff(q, prepend=0, axis=2)
    panel = pd.read_parquet(M.regional_30min_parquet)
    regional = panel.reindex(pd.MultiIndex.from_product([t.ceil("30min"), NEM_REGIONS]))
    demand = (
        regional.demand
        + regional.dispatchable_load
        - regional.nonscheduled
        - regional.wind
        - regional.solar
    ).values.reshape(-1, 5)
    model = calibrate()
    loss = model[2]
    solver = CoupledLP(loss)
    result = solver.clear(supply, demand, lo, hi, batch=False)
    info = check_dispatch(result, supply, demand, lo, hi, loss)

    def mae(flow):
        return dict(zip(IDS, np.abs(flow - actual.loc[t].values).mean(axis=0).tolist()))

    info.update(
        mode="Conditional June 2026. Observed hourly non-VRE offers, realized half-hour VRE output and dispatchable load held fixed. Native reported dispatch limits, not physical ratings. No SoC or RRP claim.",
        rows=len(t),
        days=len((t - pd.Timedelta(minutes=5)).normalize().unique()),
        native_intervals=len(raw) // 6,
        crossed_intervals=int(crossed.sum()),
        missing_offer_intervals=int(missing.sum()),
        first=str(t.min()),
        last=str(t.max()),
        loss_coefficients=dict(zip(IDS, loss.tolist())),
        flow_mae_mw=mae(result.flow),
        sha256={
            str(p.relative_to(DATA_DIR.parent)): sha256_file(p)
            for p in [
                *files,
                CAPACITY,
                LEADING,
                M.regional_30min_parquet,
                M.interconnectors_5min_parquet,
            ]
        },
    )
    # Exercise the calibrated seasonal NOS bounds separately from the native screen.
    evening = (t - pd.Timedelta(minutes=5)).hour
    peak = ((evening >= 15) & (evening < 20)).astype(int)
    env = [envelope(model, 6, k) for k in [False, True]]
    low, high = [np.array([e[i] for e in env])[peak] for i in (0, 1)]
    empirical = solver.clear(supply, demand, low, high)
    info["empirical"] = dict(
        flow_mae_mw=mae(empirical.flow),
        **check_dispatch(empirical, supply, demand, low, high, loss),
    )
    return info


def test_assumptions():
    a = load_pack()
    o = datetime.fromisoformat("2026-12-01T00:00:00+10:00")

    def product(hour):
        return Override(
            "fuel.gas_aud_gj",
            15.0,
            "feed",
            o,
            o.replace(hour=hour),
            "run",
            "2027Q1",
            "a" * 64,
        )

    u = Override("fuel.gas_aud_gj", 18.0, "scenario")
    r = resolve(a, o, issued=[product(0), product(2)], user=[u])
    assert r["resolved"]["fuel"]["gas_aud_gj"] == 18.0
    assert (
        r["overrides"][-1]["replaced"] == 15 and r["overrides"][-1]["reference"] == 12
    )
    assert resolve(a, o, issued=[product(0)], user=[u]) == r
    assert len(r["sha256"]) == 64
    with pytest.raises(ValueError):
        resolve(a, o, issued=[product(0)] * 2, user=[u])
    with pytest.raises(ValueError):
        resolve(a, o, user=[u, u])
    with pytest.raises(ValueError):
        resolve(a, o, user=[Override("outages.forced_outage_rate", 1.5, "invalid")])


def test_calendar():
    assert origins(2027, 1)[90].date().isoformat() == "2026-10-03"
    assert origins(2027, 1)[1].date().isoformat() == "2026-12-31"
    q = quarter_calendar(2027, 1)
    assert len(q["SA1"]) == 90 * 48
    for r, mins in zip(NEM_REGIONS, [90, 30, 90, 60, 90]):
        local = q[r].local_end.iloc[0]
        assert local.hour * 60 + local.minute == mins
        assert q[r].sunset_nem.dt.hour.between(16, 21).all()
    d = quarter_calendar(2027, 4)["NSW1"]
    assert (
        len(d) == 92 * 48
        and d.index.is_unique
        and d.local_end.dt.tz_localize(None).diff().max() == pd.Timedelta(minutes=90)
    )


def test_sample():
    days = pd.date_range("2011-01-01", "2026-06-30")
    idx, blocks, missing = sample_days(days, 2027, 1)
    assert idx.shape == (200, 90)
    assert np.array_equal(idx, sample_days(days, 2027, 1, n=400)[0][:200])
    for path, lengths in zip(idx, blocks):
        for b in np.split(path, np.cumsum(lengths)[:-1]):
            assert 3 <= len(b) <= 7 and (np.diff(b) == 1).all()
        assert np.array_equal(
            days[path].weekday, pd.date_range("2027-01-01", periods=90).weekday
        )
    assert np.all(missing >= 0)


def test_tilt():
    x = np.linspace(-1, 1, 200)
    result = tilt(x, 0.2)
    assert result.effective_n >= 80 and result.weights.sum() == pytest.approx(1.0)
    assert result.achieved[0] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="N_eff"):
        tilt(x, 0.97)


def test_outages():
    dates = pd.date_range("2027-01-01", periods=5)
    units = pd.DataFrame(
        dict(
            registered_mw=[200, 200],
            commission=["2027-01-02"] * 2,
            retire=["2027-01-05"] * 2,
            ramp_days=[2, 2],
        ),
        index=["a", "b"],
    )
    plan = schedule(dates, units)
    np.testing.assert_array_equal(plan[:, 0], [0, 100, 200, 200, 0])
    a = simulate(plan, ["s", "s"], 48, forced_rate=0, common_rate=0.3)
    assert np.array_equal(a[:, :, 0], a[:, :, 1])
    assert np.array_equal(
        a, simulate(plan, ["s", "s"], 48, forced_rate=0, common_rate=0.3)
    )
    assert a.max() == 180 and np.any(a[:, 2] == 0)


def test_load():
    base, storage = split_load(100, 80)
    assert (
        requirement(500, base, 20, 50, pv_delta=20, btm_net_discharge_delta=10) == 420
    )
    np.testing.assert_array_equal(
        flexible_load(storage, [10, 75, 100, 150, 300]), [80, 40, 0, 0, 0]
    )
    with pytest.raises(ValueError):
        split_load(10, 20)


@pytest.mark.parametrize("n", [6, 7])
def test_margin(n):
    supply = np.zeros((1, 3, 5))
    supply[:, :, 1] = 100
    load = np.array([[0.0, 0.0, 0.0, 80.0, 0.0]])
    loss = np.full(n, 0.01)
    out = fast_margin(supply, load, -100, 100, loss)
    assert out.coupled.min() > -1e-6
    assert out.flow.max() <= 100
    np.testing.assert_allclose(
        out.coupled, out.isolated + imports(out.flow, loss), atol=1e-6
    )
    with pytest.raises(ValueError):
        fast_margin(supply, load, 20, 10, loss)


def objective(result, flex):
    sizes = flex[:, :, None] / 3
    c = np.clip(result.charging[:, :, None] - sizes * np.arange(3), 0, sizes)
    return (
        (result.tranches @ PRICES).sum(1)
        - (c @ np.array(FLEX[::-1])).sum(1)
        + 1e5 * (result.unserved + result.spill).sum(1)
        + 0.001 * abs(result.flow).sum(1)
    )


def test_lp_against_highs():
    s, d, lo, hi, flex, loss = workload(512)
    lo[:100, 0] = 10
    hi[:100, 0] = 200
    hi[100:200, 2] = -10
    solver = CoupledLP(loss)
    a = solver.clear(s, d, lo, hi, flex)
    b = solver.clear(s, d, lo, hi, flex, batch=False)
    check_dispatch(a, s, d, lo, hi, loss)
    np.testing.assert_allclose(
        objective(a, flex), objective(b, flex), atol=1e-5, rtol=1e-10
    )


def test_negative_bid_no_roundtrip():
    solver = CoupledLP([0.1] * 6)
    s = np.zeros((1, 5, 11))
    s[0, 0, 0] = 100
    bounds = [50, 0, 0, 0, 0, 0]
    a = solver.clear(s, np.zeros((1, 5)), -np.array(bounds), bounds)
    assert abs(a.flow).max() < 1e-6
    assert abs(a.tranches).max() < 1e-6


def test_storage():
    b = Battery(np.ones(5) * 100, 100, 100, eta_c=1.0, eta_d=1.0)
    with pytest.raises(ValueError):
        b.advance(10, 10)
    solver = CoupledLP([0.0] * 6)
    s = np.zeros((4, 5, 11))
    s[3, :, 0] = 200
    static = np.full((4, 5), 100.0)
    result, e = clear_storage(solver, b, s, static, 0, 0, static, static, raise_mw=20)
    np.testing.assert_allclose(e[:, 0], [100, 60, 20, 0, 50])
    np.testing.assert_allclose(result.unserved[:, 0], [20, 20, 60, 0])
    assert np.all(static == 100)
    assert b.advance(0, 50, 1.0)[0] == 0


def test_speed():
    # The full 306,000-interval workload matters only for the opt-in timing bound.
    timed = os.environ.get("BIDSTACK_RUN_BENCHMARKS") == "1"
    n = 200 * 90 * 17 if timed else 20_000
    measured = benchmark(n=n)
    print(measured)
    assert measured["intervals"] == n
    assert measured["highs_rows"] == 0
    assert measured["max_nodal_error_mw"] < 1e-6
    assert measured["max_loss_error_mw"] < 1e-6
    if timed:
        assert measured["fast_seconds"] < 0.5 and measured["lp_seconds"] < 10


def test_pathwise_storage():
    s, d, lo, hi, flex, loss = workload(24)
    solver = CoupledLP(loss)
    paths = [a.reshape(12, 2, *a.shape[1:]) for a in (s, d, lo, hi)]
    battery = Battery(np.full((2, 5), 75.0), 100.0, 90.0)
    result, states = clear_storage(solver, battery, *paths, 90.0, 50.0, raise_mw=15.0)
    for i in range(2):
        check_dispatch(
            type(result)(*(x[:, i] for x in result)),
            paths[0][:, i] + np.eye(11)[7] * 75.0,
            paths[1][:, i],
            paths[2][:, i],
            paths[3][:, i],
            loss,
        )
    discharge = np.maximum(0, result.tranches[..., 7] - paths[0][..., 7])
    np.testing.assert_allclose(
        np.diff(states, axis=0),
        0.5 * (0.95 * result.charging - discharge / 0.95),
        atol=1e-6,
    )
    np.testing.assert_allclose(states[-1], battery.energy)


def test_forced_reverse():
    lo = np.zeros(6)
    hi = np.zeros(6)
    lo[0] = hi[0] = -100
    loss = np.full(6, 0.1)
    out = fast_margin(np.zeros((2, 3, 5)), np.zeros((2, 5)), lo, hi, loss)
    assert (out.flow[..., 0] == -100).all()
    assert (out.coupled[..., 0] == 90).all()
    assert (out.coupled[..., 1] == -100).all()


def test_spine():
    from bidstack.ingest.weather_spine import HOURS, OUTPUT

    if not OUTPUT.exists():
        pytest.skip("local ERA5 archive not mounted")
    frame = pd.read_parquet(OUTPUT)
    assert frame.index.equals(HOURS)
    assert frame.shape[1] == 90 and OUTPUT.stat().st_size <= 20_000_000
    assert np.isfinite(frame.values).all()
    cf = frame.filter(like="_cf")
    assert ((cf >= 0) & (cf <= 1)).all().all()


def test_joint_nos_envelopes():
    if not (
        CAPACITY.exists()
        and LEADING.exists()
        and M.interconnectors_5min_parquet.exists()
    ):
        pytest.skip("local NOS archive not mounted")
    model = calibrate()
    for month in range(1, 13):
        for evening in [True, False]:
            for directions in [(), ("forward",), ("reverse",), ("forward", "reverse")]:
                active = {
                    (name, direction) for name in LINKS for direction in directions
                }
                lo, hi, loss = envelope(
                    model, month, evening, active, (-100, 150, 0.02)
                )
                assert np.all(lo <= hi) and lo.shape == hi.shape == loss.shape == (7,)


def scenario_check():
    from bidstack.layer1.weather_sim import scenarios

    frame, idx, blocks, miss = scenarios(2027, 1, n=400)
    daily = (
        frame.filter(like="temperature_2m")
        .values.reshape(-1, 24, 5, 3)[:, :, :, 0]
        .mean(axis=1)
    )
    mean = daily[idx].mean(axis=1)
    target = mean.mean(axis=0) + 0.05
    stats = {}
    for n in (200, 400):
        tilted = tilt(mean[:n], target)
        stats[str(n)] = dict(
            effective_n=tilted.effective_n,
            achieved=tilted.achieved.tolist(),
            mean=mean[:n].mean(axis=0).tolist(),
            holiday_or_dst_mismatches=int(miss[:n].sum()),
            correlation=np.corrcoef(mean[:n].T).tolist(),
        )
    return dict(
        seed=42,
        illustrative_target_c=target.tolist(),
        regions=NEM_REGIONS,
        checks=stats,
    )


def benchmark_storage():
    n = 200 * 90 * 17
    s, d, lo, hi, flex, loss = workload(n)
    solver = CoupledLP(loss)
    solver.clear(s[:3], d[:3], lo[:3], hi[:3], flex[:3])
    battery = Battery(np.full((200, 5), 200.0), 400.0, 200.0)
    # Three blocks before 15:00, twelve half hours, two late segments.
    steps = np.tile([6, 3, 6] + [0.5] * 12 + [1, 2], 90)

    def paths(a):
        return a.reshape(90 * 17, 200, *a.shape[1:])

    clear_storage(
        solver,
        Battery(battery.energy, 400.0, 200.0),
        paths(s)[:2],
        paths(d)[:2],
        paths(lo)[:2],
        paths(hi)[:2],
        200.0,
        paths(flex)[:2],
        dt=steps[:2],
        raise_mw=20.0,
    )
    start = time.perf_counter()
    result, energy = clear_storage(
        solver,
        battery,
        paths(s),
        paths(d),
        paths(lo),
        paths(hi),
        200.0,
        paths(flex),
        dt=steps,
        raise_mw=20.0,
    )
    seconds = time.perf_counter() - start
    discharge = np.maximum(0, result.tranches[..., 7] - paths(s)[..., 7])
    error = np.abs(
        np.diff(energy, axis=0)
        - steps[:, None, None] * (result.charging * 0.95 - discharge / 0.95)
    ).max()
    assert error < 1e-6
    assert not ((result.charging > 1e-6) & (discharge > 1e-6)).any()
    return dict(
        intervals=n,
        seconds=seconds,
        max_energy_error_mwh=float(error),
        protocol="Warm HiGHS-initialized batch with 200 independent paths, 90 days, 17 nonoverlapping steps/day. 400 MWh per region, 200 MW, 20 MW Raise.",
    )


if __name__ == "__main__":
    for name, fn in [
        ("scenario", scenario_check),
        ("benchmark", benchmark),
        ("storage", benchmark_storage),
        ("historical", historical),
    ]:
        result = fn()
        record(name, result)
        print(name, result, flush=True)
