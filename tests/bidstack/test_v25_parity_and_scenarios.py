"""Non-LP parity and dated scenario regressions. No acquisition or frozen-tree writes."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import highspy
import numpy as np
import pandas as pd
import pytest
import scipy.optimize

from bidstack.config import DATA_DIR, LOCAL_MOUNTS, NEM_REGIONS
from bidstack.contracts.assumptions import (
    Override,
    as_v2,
    load_pack,
    loads_pack,
    parse_pack,
    resolve,
)
from bidstack.explorer.server import make_server
from bidstack.explorer.static_report import render_html
from bidstack.layer1 import network_envelopes as network, weather_sim
from bidstack.layer25 import bess_soc, coupled_lp
from bidstack.layer3 import engine, shapley
from bidstack.layer3.engine import (
    BaselineFleetPredictor,
    Draws,
    Fleet,
    MW,
    QuarterlyForecastEngine,
    ScenarioInputs,
    read_manifest,
    replay_run,
)
from bidstack.layer3.exporter import export_frames, serialize
from bidstack.layer3.trained import (
    HH,
    SEGMENTS,
    StageAPredictor,
    TrainedFleet,
    check_curves,
    evaluate_slots_from_blocks,
    incremental_tranches,
    inputs,
    reconcile_entity_to_regional,
    weighted_regime_shares,
)
from bidstack.promotion import LOCK

WINDOW = dict(start_nem="2027-02-01", end_exclusive_nem="2027-02-22")
OUTAGE = dict(**WINDOW, scope="duid", id="ER01", remaining_mw=0)
EDGE = dict(
    **WINDOW, link="NSW1-SA1", lower_mw=-100, upper_mw=100, loss=0.07, enabled=True
)
EVENT = dict(
    id="TASB1",
    entity="TAS1__NEW_BESS",
    region="TAS1",
    known_at="2026-09-01T12:00:00+10:00",
    commission_date="2027-02-01",
    retirement_exclusive="2027-02-15",
    ramp_days=4,
    registered_mw=100,
    duration_h=4,
)


def _forbidden(*args, **kwargs):
    raise AssertionError("Lean offer and margin evaluation must never invoke dispatch")


@pytest.fixture(autouse=True)
def no_dispatch(monkeypatch):
    """Guard every path here, including replay, attributed subsets and HTTP."""
    monkeypatch.setattr(coupled_lp.CoupledLP, "__init__", _forbidden)
    monkeypatch.setattr(coupled_lp, "CoupledLP", _forbidden)
    monkeypatch.setattr(bess_soc, "clear_storage", _forbidden)
    monkeypatch.setattr(scipy.optimize, "linprog", _forbidden)
    monkeypatch.setattr(highspy.Highs, "run", _forbidden)
    monkeypatch.setattr(highspy, "Highs", _forbidden)


def case(**changes):
    data = as_v2(load_pack()).model_dump()
    for pillar, update in changes.items():
        data[pillar].update(update)
    return parse_pack(data)


def tiny_draws(pack, n=2, seed=42, days=90):
    """Small deterministic roster on the real NEM clock with no local mounts."""
    d = Draws.__new__(Draws)
    d.n, d.d, d.seed = n, days, seed
    d.days = pd.date_range("2027-01-01", periods=days, tz="Etc/GMT-10")
    d.dates = d.days.strftime("%Y-%m-%d").tolist()
    d.slot_starts = d.days.repeat(48) + pd.to_timedelta(
        np.tile(np.arange(48) * 30, days), unit="min"
    )
    d.sources = {"synthetic": "fixture"}
    d.sampled, d.mismatches = [d.dates] * n, [0] * n
    units = []
    for uid, region, station, fuel, cap in [
        ("ER01", "NSW1", "ERARING", "black_coal", 720),
        ("ER02", "NSW1", "ERARING", "black_coal", 720),
        ("G1", "NSW1", "GasNSW", "gas", 170),
        ("G2", "QLD1", "GasQLD", "gas", 210),
        ("G3", "VIC1", "GasVIC", "gas", 240),
        ("H1", "TAS1", "Hydro", "hydro", 200),
        ("S1", "SA1", "Solar", "solar", 400),
        ("W1", "SA1", "Wind", "wind", 110),
        ("B1", "NSW1", "Battery", "battery", 100),
    ]:
        units.append(
            dict(
                DUID=uid,
                region_id=region,
                station=station,
                fuel=fuel,
                registered_mw=cap,
                model_entity=f"{region}__{station}",
                cohort_tier=(
                    "residual" if fuel in ("battery", "solar", "wind") else "flagship"
                ),
                portfolio_resolved="Owner",
                reporting_bucket=f"{region}_{fuel}",
                is_vre_pool=fuel in ("wind", "solar"),
            )
        )
    d._base_units = pd.DataFrame(units)
    d._set_units(pack)
    d.base_loss = np.array([0.1, 0.04, 0.1, 0.08, 0.05, 0.075])
    d.loss = d.base_loss
    d.bounds = np.broadcast_to(
        np.array([-90.0, 130.0])[None, None, :, None], (days, 2, 2, 6)
    ).copy()
    d._evening_limits, d._network_schedules = {}, {}
    size = (n, days, 24, 5)
    d.demand = np.full(size, 155.0)
    d.temperature = np.full(size, 36.0)
    d.solar = np.broadcast_to(np.linspace(0, 1, 24)[None, None, :, None], size)
    d.wind = np.full(size, 0.44)
    return d


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(engine, "Draws", tiny_draws)
    monkeypatch.setattr(shapley, "Draws", tiny_draws)
    monkeypatch.setattr(engine, "_sources", lambda: {"synthetic": "fixture"})
    return BaselineFleetPredictor()


def test_shared_kernel_every_grid_and_invariants():
    rng = np.random.default_rng(345)
    increments = rng.uniform(0, 2, (2, 3, 5, 6, 11))
    q = np.cumsum(increments, axis=-1)
    blocks = np.concatenate((q, q[..., -1:] + 4), axis=-1)
    original = blocks.copy()
    profile = rng.uniform(0, 1, (2, 6, 36, 11))
    groups = np.array([0, 1, 1])
    flags = np.array([0, 1, 0, 0, 1, 0], bool)
    cf = rng.uniform(size=(2, 3, 48, 2))
    submitted = evaluate_slots_from_blocks(
        blocks, profile, groups, vre_supply_mode="submitted"
    )
    clipped = evaluate_slots_from_blocks(blocks, profile, groups, cf=cf, vre_mask=flags)
    scaled = evaluate_slots_from_blocks(
        blocks, profile, groups, cf=cf, vre_mask=flags, vre_supply_mode="scale"
    )
    assert clipped.shape == (2, 3, 48, 6, 12)
    assert np.isfinite(clipped).all() and (np.diff(clipped, axis=-1) >= 0).all()
    np.testing.assert_array_equal(blocks, original)
    ceiling = submitted[..., flags, 11] * cf
    np.testing.assert_array_equal(
        clipped[..., flags, :], np.minimum(submitted[..., flags, :], ceiling[..., None])
    )
    np.testing.assert_array_equal(
        scaled[..., flags, :], submitted[..., flags, :] * cf[..., None]
    )
    np.testing.assert_array_equal(
        evaluate_slots_from_blocks(submitted, vre_mask=flags, resource_mw=ceiling),
        clipped,
    )
    np.testing.assert_array_equal(clipped[..., ~flags, :], submitted[..., ~flags, :])
    assert np.max(abs(clipped - scaled)) > 1
    for cube in (submitted, clipped, scaled):
        bids = incremental_tranches(cube)
        np.testing.assert_allclose(bids.sum(-1), cube[..., 10], atol=1e-12, rtol=0)
        np.testing.assert_array_equal(bids[..., -1], cube[..., 10] - cube[..., 9])
    reg = np.array([0, 0, 1, 2, 3, 4])
    for grid in ("hh", "hour", "block", [(1, 4), (28, 33), (39, 47), (47, 48)]):
        actual = reconcile_entity_to_regional(clipped, reg, grid)
        periods = SEGMENTS[grid] if isinstance(grid, str) else grid
        expected = np.stack([clipped[:, :, a:b].mean(2) for a, b in periods], axis=2)
        for r in range(5):
            np.testing.assert_allclose(
                actual[..., r], expected[..., reg == r, :].sum(-2), atol=1e-9, rtol=0
            )
    direct = evaluate_slots_from_blocks(submitted, segments="block")
    np.testing.assert_allclose(direct, blocks, atol=1e-9, rtol=0)
    for invalid in ([(0, 0)], [(-1, 1)], [(47, 49)]):
        with pytest.raises(ValueError):
            reconcile_entity_to_regional(clipped, reg, invalid)
    with pytest.raises(ValueError):
        evaluate_slots_from_blocks(blocks, cf=cf, resource_mw=ceiling)
    for bad in (np.nan, -1, 1e4):
        broken = blocks.copy()
        broken[0, 0, 0, 0, 0] = bad
        with pytest.raises(ValueError):
            evaluate_slots_from_blocks(broken)


def test_sparse_fully_offered_station_preserves_every_parent_tranche():
    # With no spare station MW, a small per-unit projection tolerance
    # becomes visible when nested half-hours are summed back to blocks.
    rng = np.random.default_rng(42)
    inc = rng.exponential(size=(4, 5, 24, 11))
    inc[inc < 0.75] = 0
    inc[..., 10] += 0.0001
    q = np.cumsum(inc, -1)
    cap = np.full_like(q[..., 10:], 4200.0)
    blocks = np.concatenate([q / q[..., 10:] * cap, cap], axis=-1)
    profiles = rng.exponential(size=(1, 24, 36, 11))
    profiles[profiles < 1.2] = 0
    slots = evaluate_slots_from_blocks(
        blocks, profiles, np.zeros(4, int), vre_supply_mode="submitted"
    )
    assert np.max(abs(slots[..., 11] - slots[..., 10])) < 1e-9
    reconstructed = evaluate_slots_from_blocks(slots, segments="block")
    assert np.max(abs(reconstructed - blocks)) < 1e-9
    assert (
        np.max(abs(incremental_tranches(reconstructed) - incremental_tranches(blocks)))
        < 1e-9
    )


def test_regime_shares_weight_actual_period_support():
    mw = np.array([[1.0, 0], [0, 9], [0, 0]])
    np.testing.assert_array_equal(weighted_regime_shares(mw, [1, 9, 0]), [0.1, 0.9])
    assert np.isnan(weighted_regime_shares(mw[2:], [0])).all()

    # The same entity with a different mix and outage exposure each day.
    model = TrainedFleet.__new__(TrainedFleet)
    model.d = SimpleNamespace(
        vre=np.array([True]),
        entities=pd.DataFrame(dict(model_entity=["wind"])),
    )
    model.x = SimpleNamespace(daily_mw=np.array([[[1.0], [3.0], [0.0]]]))
    model.groups = np.array([0, 1, 0])
    model.overrides = []
    regime = np.zeros((2, 5, 1, 5))
    regime[0, ..., 0], regime[1, ..., 2] = 1, 1
    offered = np.ones((2, 5, 1))
    offered[0] = 0.5
    offered[:, 0] = 0
    model._regime_summary(regime, offered)
    num, den = model.regime_totals["wind"]
    assert np.isnan(weighted_regime_shares(num[:1], den[:1])).all()
    assert model.shares["wind"]["s_lgc_pegged"] == pytest.approx(3 / 3.5)


@pytest.mark.parametrize(
    "column,value", [(0, -1.0), (4, 2.0), (9, 12.0), (10, 13.0), (11, np.inf)]
)
def test_invalid_transformed_curves_fail_closed(column, value):
    q = np.arange(1, 13, dtype=float)[None, None, None, :]
    q[..., column] = value
    with pytest.raises(ValueError, match="finite"):
        check_curves(q)
    with pytest.raises(ValueError):
        reconcile_entity_to_regional(q, [0])


def test_explicit_48_slot_kernel_checks_capacity_and_masks():
    q = np.broadcast_to(np.linspace(0.1, 1, 12), (2, 48, 2, 12))
    for settings in (
        dict(vre_supply_mode="unknown"),
        dict(vre_mask=[True, False]),
        dict(cf=-0.1),
        dict(cf=1.01),
        dict(cf=np.nan),
        dict(resource_mw=-1),
        dict(resource_mw=2, vre_supply_mode="scale"),
        dict(capacity_mw=-5),
        dict(vre_mask=[1, 0], cf=0.5),
    ):
        with pytest.raises(ValueError):
            evaluate_slots_from_blocks(q, **settings)
    with pytest.raises(ValueError):
        reconcile_entity_to_regional(q, [0, 5])
    with pytest.raises(ValueError):
        reconcile_entity_to_regional(q, [0, 1], exclude=[1, 0])
    with pytest.raises(ValueError):
        reconcile_entity_to_regional(q, [0, 1], columns=[12])
    for start, stop in HH:
        actual = evaluate_slots_from_blocks(q, segments=[(start, stop)])
        np.testing.assert_array_equal(actual, q[:, start:stop])


def test_absolute_and_per_unit_lifts_match_with_moving_caps():
    rng = np.random.default_rng(84)
    profiles = rng.exponential(size=(2, 4, 36, 11))
    profiles[profiles < 0.35] = 0.0
    groups = np.array([0, 1, 1])
    q = np.cumsum(rng.exponential(size=(3, 5, 4, 11)), axis=-1)
    q /= q[..., -1:]
    fractions = np.concatenate([q, np.ones_like(q[..., :1])], axis=-1)
    cap = rng.uniform(0, 4500, size=(3, 4))
    cap[1, 2] = 0
    cf = rng.uniform(size=(3, 48, 4))
    mw = evaluate_slots_from_blocks(
        fractions * cap[:, None, :, None], profiles, groups, cf=cf
    )
    unit = evaluate_slots_from_blocks(
        fractions, profiles, groups, capacity_mw=cap, cf=cf
    )
    np.testing.assert_allclose(mw, unit, rtol=0, atol=1e-9)
    assert not mw[1, :, 2].any()


@pytest.mark.skipif(
    not all(
        p.exists()
        for p in (
            LOCK,
            DATA_DIR / "models",
            weather_sim.OUTPUT,
            network.CAPACITY,
            network.LEADING,
            LOCAL_MOUNTS.interconnectors_5min_parquet,
        )
    ),
    reason="optional mounted Stage A parity probe",
)
def test_trained_seed42_all_slots_levels_and_prices():
    pack = load_pack()
    d = Draws(pack, 1, 42)
    fleet = Fleet(ScenarioInputs(d, pack), pack, StageAPredictor())
    hh = fleet.path(0, "hh")
    assert np.isfinite(hh).all()
    for grid in ("hh", "hour", "block"):
        entity = fleet.path(0, grid)
        regional = fleet.regional(SEGMENTS[grid], list(range(12)))[0]
        assert np.isfinite(regional).all()
        check = np.stack([hh[:, a:b].mean(1) for a, b in SEGMENTS[grid]], axis=1)
        np.testing.assert_allclose(check, entity, rtol=0, atol=1e-9)
        for r in range(5):
            expected = entity[:, :, d.reg == r].sum(2)
            np.testing.assert_allclose(regional[..., r], expected, rtol=0, atol=1e-9)
            for field in ("fuel", "reporting_bucket"):
                ids = d.entities[field].to_numpy()
                grouped = sum(
                    entity[:, :, (d.reg == r) & (ids == k)].sum(2)
                    for k in np.unique(ids[d.reg == r])
                )
                np.testing.assert_allclose(grouped, expected, rtol=0, atol=1e-9)
    submitted = fleet.path(0, "hh", vre_supply_mode="submitted")
    expected = submitted.copy()
    for j in np.flatnonzero(d.vre):
        cf = fleet.x.cf[d.fuels[j]][0, :, :, d.reg[j]]
        limit = fleet.x.daily_mw[0, :, None, j] * cf
        expected[:, :, j] = np.minimum(submitted[:, :, j], limit[..., None])
    np.testing.assert_allclose(hh, expected, rtol=0, atol=1e-9)
    scaled = fleet.path(0, "hh", vre_supply_mode="scale")
    assert abs((hh - scaled)[:, 30:42, d.reg == 3, 8].sum(2)).max() > 250


def test_donor_paths_keep_their_random_stream_when_support_changes():
    class Donor:
        def predict(self, frame, context):
            rng = np.random.default_rng(context["seed"])
            u = np.empty(len(frame))
            for path, rows in frame.groupby("path_id"):
                # A supported extra donor on one path consumes an additional
                # draw. It must not change any later path's innovations.
                if path == 0 and EVENT["entity"] in rows.model_entity.values:
                    rng.random()
                u[rows.index] = rng.random()
            result = pd.DataFrame({k: u for k in MW})
            result["maxavail_mw"] = 1.0
            return SimpleNamespace(df=result)

    def predict(pack):
        model = TrainedFleet.__new__(TrainedFleet)
        model.d = d = tiny_draws(pack, n=3, days=2)
        model.x = ScenarioInputs(d, pack)
        model.x.daily_mw.fill(1)
        return model.fitted_blocks(
            "B2",
            Donor(),
            pack,
            d.entities.model_entity.eq("NSW1__GasNSW").to_numpy(),
            {},
        )[:, 0, 0, 0, 0]

    baseline = predict(case())
    entrant = predict(case(fleet={"events": [EVENT]}))
    assert baseline[0] != entrant[0]
    np.testing.assert_array_equal(baseline[1:], entrant[1:])


def test_dynamic_routes_feed_the_same_slots_before_aggregation():
    """A path-specific offer change affects only the selected entities and path."""
    p = case()
    d = tiny_draws(p, n=2, days=3)
    x = ScenarioInputs(d, p)
    x.daily_mw[:] = 100
    f = TrainedFleet.__new__(TrainedFleet)
    f.x, f.d = x, d
    f.groups = np.zeros(d.d, dtype=int)
    f.shape = np.ones((1, 36, len(d.entities), 12))
    f.shape[..., :10] = 0
    f.cf = np.broadcast_to(
        np.linspace(0, 1, 48)[None, None, :, None], (d.n, d.d, 48, d.vre.sum())
    )
    selected = d.bess | d.vre
    block = np.ones((d.n, d.d, 5, selected.sum(), 12))
    block[..., :10] = 0
    block[0, 1, 3, :, 8:10] = 0.7
    profiles = np.ones((1, selected.sum(), 36, 11))
    f.overrides = [(selected, block, profiles)]
    raw = f.path(0, "hh", vre_supply_mode="submitted")
    limited = f.path(0, "hh")
    assert not f.path(1, "hh")[..., 8].any()
    assert not raw[..., ~selected, 8].any()
    assert not raw[1, :32, :, 8].any() and not raw[1, 42:, :, 8].any()
    np.testing.assert_allclose(raw[1, 32:42, selected, 8], 70, atol=1e-9, rtol=0)
    np.testing.assert_allclose(
        limited[..., d.vre, 8],
        np.minimum(raw[..., d.vre, 8], f.cf[0] * 100),
        atol=1e-9,
        rtol=0,
    )
    for grid in ("hh", "hour", "block"):
        expected = reconcile_entity_to_regional(limited, d.reg, grid)
        np.testing.assert_array_equal(f.regional(grid, range(12))[0], expected)
    block[0, 0, 0, 0, 10] = 2
    with pytest.raises(ValueError, match="finite"):
        f.path(0, "hh")


def test_v1_and_v2_strict_versioned_parser_and_override_round_trip():
    legacy = load_pack()
    assert (
        legacy.model_dump()["version"] == "1.0" and "fleet" not in legacy.model_dump()
    )
    assert loads_pack(legacy.model_dump_json()) == legacy
    payload = legacy.model_dump()
    payload["schema_version"] = payload.pop("version")
    assert parse_pack(payload).model_dump() == legacy.model_dump()
    with pytest.raises(ValueError, match="conflicting"):
        parse_pack(dict(payload, version="2.0"))
    with pytest.raises(ValueError):
        parse_pack(dict(payload, fleet={"events": []}))
    v2 = case()
    assert v2.model_dump()["schema_version"] == "2.0"
    assert loads_pack(v2.model_dump_json()) == v2
    audit = resolve(
        v2,
        datetime.fromisoformat("2026-12-01T00:00:00+10:00"),
        user=[Override("outages.windows", [OUTAGE], "test")],
    )
    assert parse_pack(audit["resolved"]).outages.windows[0].id == "ER01"
    with pytest.raises(ValueError, match="duplicate"):
        loads_pack('{"fuel":{"gas_by_region_aud_gj":{"QLD1":18,"QLD1":20}}}')
    with pytest.raises(ValueError):
        parse_pack(dict(v2.model_dump(), unknown=42))
    with pytest.raises(ValueError):
        parse_pack(dict(v2.model_dump(), schema_version="3.0"))
    with pytest.raises(ValueError):
        case(outages=dict(windows=[OUTAGE, dict(OUTAGE, remaining_mw=10)]))
    with pytest.raises(ValueError):
        case(
            outages=dict(windows=[dict(OUTAGE, start_nem="2027-02-01T00:30:00+10:00")])
        )
    with pytest.raises(ValueError):
        case(weather=dict(windows=[dict(**WINDOW, region="NSW1", extra=1)]))
    with pytest.raises(ValueError):
        case(network=dict(windows=[dict(EDGE, lower_mw=101)]))
    with pytest.raises(ValueError):
        case(network=dict(windows=[dict(EDGE, loss=1)]))
    with pytest.raises(ValueError):
        case(fuel=dict(fx_curve=[dict(**WINDOW, value=0)]))
    with pytest.raises(ValueError):
        case(fleet=dict(events=[dict(EVENT, known_at="2027-03-01")]))
    with pytest.raises(ValueError):
        case(fuel=dict(gas_by_region_aud_gj={"NSW": 18}))
    with pytest.raises(ValueError):
        case(fuel=dict(gas_aud_gj=""))
    with pytest.raises(ValueError):
        case(
            fuel=dict(
                coal_curve=[
                    dict(start_nem="2027-02-01", end_exclusive_nem="", value=120)
                ]
            )
        )
    with pytest.raises(ValueError):
        case(fuel=dict(lgc_curve=[dict(**WINDOW, value=20), dict(**WINDOW, value=21)]))
    with pytest.raises(ValueError):
        case(outages=dict(windows=[dict(OUTAGE, start_nem="2027-02-30")]))
    with pytest.raises(ValueError):
        case(
            outages=dict(
                windows=[
                    dict(OUTAGE, start_nem="2026-10-01", end_exclusive_nem="2027-01-01")
                ]
            )
        )
    with pytest.raises(ValueError, match="unknown at origin"):
        resolve(
            case(fleet=dict(events=[EVENT])),
            datetime.fromisoformat("2026-08-01T12:00:00+10:00"),
        )


def test_outage_schedule_recovery_overlaps_priority_and_fleet_changes():
    p = case(outages=dict(windows=[OUTAGE]), fleet=dict(events=[EVENT]))
    d = tiny_draws(p)
    u = d.units
    er = u.DUID.eq("ER01")
    cap = d.planned_mw(p)
    assert cap.shape == (90, len(u))
    np.testing.assert_array_equal(
        np.flatnonzero(cap[:, er].ravel() == 0), np.arange(31, 52)
    )
    assert cap[30, er].item() == cap[52, er].item() == 720
    baseline = d.availability(case(fleet=dict(events=[EVENT])))
    changed = d.availability(p)
    individual = d.availability(p, by_unit=True)
    assert individual.shape == (2, 90, len(u))
    assert not individual[:, 31:52, er].any()
    np.testing.assert_array_equal(np.add.reduceat(individual, d.first, axis=2), changed)
    mask = np.ones(90, bool)
    mask[31:52] = False
    np.testing.assert_array_equal(changed[:, mask], baseline[:, mask])
    assert np.all(changed <= baseline)
    expected = [0, 25, 50, 75, 100, 100]
    np.testing.assert_array_equal(cap[30:36, u.DUID.eq("TASB1")].ravel(), expected)
    assert np.all(cap[45:, u.DUID.eq("TASB1")] == 0)
    assert p.fleet.events[0].duration_h == 4  # Metadata only in offer accounting.
    small = tiny_draws(case())
    np.testing.assert_array_equal(
        small.availability(case()),
        baseline[..., d.entities.model_entity.isin(small.entities.model_entity)],
    )
    nested = case(
        outages=dict(
            windows=[
                dict(OUTAGE, remaining_mw=360),
                dict(OUTAGE, scope="station", id="ERARING", remaining_mw=540),
                dict(OUTAGE, scope="entity", id="NSW1__ERARING", remaining_mw=270),
            ]
        )
    )
    limiting = small.planned_mw(nested)
    np.testing.assert_array_equal(
        limiting[31, small.units.station.eq("ERARING")], [90, 180]
    )
    high = case(outages=dict(windows=[dict(OUTAGE, remaining_mw=2500)]))
    np.testing.assert_array_equal(small.planned_mw(high), small.planned_mw(case()))
    with pytest.raises(ValueError, match="Unknown"):
        small.planned_mw(case(outages=dict(windows=[dict(OUTAGE, id="MISSING")])))
    retirement = dict(
        id="ER02",
        entity="NSW1__ERARING",
        region="NSW1",
        known_at="2026-12-01",
        retirement_exclusive="2027-02-22",
    )
    retired = case(fleet=dict(events=[retirement]))
    retired_plan = small.planned_mw(retired)[:, small.units.DUID == "ER02"]
    np.testing.assert_array_equal(retired_plan[:52], 720)
    np.testing.assert_array_equal(retired_plan[52:], 0)
    with pytest.raises(ValueError, match="unknown retirement"):
        tiny_draws(case(fleet=dict(events=[dict(retirement, id="MISSING")])))
    with pytest.raises(ValueError, match="same-priority"):
        case(fleet=dict(events=[EVENT, EVENT]))


def test_delivery_steps_and_one_slot_weather_have_no_lookahead():
    p = case(
        fuel=dict(
            fx_curve=[
                dict(**WINDOW, value=0.75),
                dict(start_nem="2027-01-25", value=0.80),
            ]
        ),
        weather=dict(
            windows=[
                dict(
                    start_nem="2027-02-01T15:30:00+10:00",
                    end_exclusive_nem="2027-02-01T16:00:00+10:00",
                    region="SA1",
                    demand_multiplier=1.25,
                )
            ]
        ),
    )
    d = tiny_draws(p)
    before, after = ScenarioInputs(d, case()), ScenarioInputs(d, p)
    np.testing.assert_array_equal(
        after.fuel["aud_usd"][[23, 24, 30, 31, 51, 52]],
        [0.65, 0.8, 0.8, 0.75, 0.75, 0.65],
    )
    expected = before.requirement.copy()
    expected[:, 31, 31, 3] *= 1.25
    np.testing.assert_array_equal(after.requirement, expected)
    np.testing.assert_array_equal(after.daily_mw, before.daily_mw)


def test_lean_b1_gas_is_ineffective_but_lgc_is_consumed():
    """A resolved dated quote is not evidence that the selected route reprices gas."""
    p = case(fuel=dict(gas_by_region_aud_gj={"NSW1": 20, "QLD1": 18}, lgc_aud_mwh=25))
    draws = tiny_draws(p)
    fleet = Fleet(ScenarioInputs(draws, p), p, BaselineFleetPredictor(), include_lp_dispatch=False)
    fleet.trained = SimpleNamespace(routes=dict.fromkeys(NEM_REGIONS, "B1_v25"))
    rows = engine.scenario_audit(fleet, p, case())["lever_diagnostics"]
    gas = [r for r in rows if r["lever"] == "fuel.gas_by_region_aud_gj" and r["target"] in ("NSW1", "QLD1")]
    assert len(gas) == 2
    assert all(r["status"] == "ineffective" and r["affected_mw"] > 0 for r in gas)
    assert any(r["lever"] == "fuel.lgc_curve" and r["target"] == "SA1"
               and r["status"] == "applied" and r["affected_mw"] > 0 for r in rows)


def test_concurrent_hubs_curves_weather_isolation_and_applicability():
    hubs = dict(QLD1=18, NSW1=20, VIC1=20, SA1=20, TAS1=19)
    p = case(
        fuel=dict(
            gas_by_region_aud_gj=hubs,
            fx_curve=[dict(**WINDOW, aud_usd=0.8)],
            coal_curve=[dict(**WINDOW, coal_usd_t=120)],
            lgc_curve=[dict(start_nem="2027-02-01", lgc_aud_mwh=25)],
        ),
        weather=dict(
            windows=[
                dict(**WINDOW, region=r, temperature_delta_c=5, demand_factor=1.1)
                for r in ("NSW1", "QLD1", "SA1")
            ]
        ),
    )
    d = tiny_draws(p)
    x, ref = ScenarioInputs(d, p), ScenarioInputs(d, case())
    frame = inputs(d.entities, d.days.tz_localize(None), p)
    assert frame.groupby("region_id").gas_aud_gj.first().to_dict() == hubs
    assert x.fuel["coal_aud_t"][31] == 150
    assert x.fuel["coal_aud_t"][30] == x.fuel["coal_aud_t"][52] == 110 / 0.65
    assert x.fuel["lgc_aud_mwh"][30] == 10 and x.fuel["lgc_aud_mwh"][-1] == 25
    np.testing.assert_array_equal(
        x.requirement[..., [2, 4]], ref.requirement[..., [2, 4]]
    )
    np.testing.assert_array_equal(
        x.daily_mw[..., np.isin(d.reg, [2, 4])],
        ref.daily_mw[..., np.isin(d.reg, [2, 4])],
    )
    np.testing.assert_array_equal(x.requirement[:, :31], ref.requirement[:, :31])
    np.testing.assert_array_equal(x.requirement[:, 52:], ref.requirement[:, 52:])
    assert (
        x.requirement[:, 31:52, :, [0, 1, 3]] > ref.requirement[:, 31:52, :, [0, 1, 3]]
    ).all()
    assert x.block_frame().gas_aud_gj.max() == 20
    f = Fleet(x, p, BaselineFleetPredictor())
    for mode in ("clip", "submitted", "scale"):
        supply = f.evening_supply(vre_supply_mode=mode)
        for i in range(d.n):
            raw = f.path(i, "evening", vre_supply_mode=mode)
            check = reconcile_entity_to_regional(raw, d.reg, columns=engine.RISK)
            np.testing.assert_allclose(supply[i], check, atol=1e-9, rtol=0)
    f.trained = SimpleNamespace(
        routes=dict.fromkeys(NEM_REGIONS, "B1") | {"QLD1": "C1"}
    )
    audit = engine.scenario_audit(f, p, case())
    by_region = {
        a["target"]: a
        for a in audit["lever_diagnostics"]
        if a["lever"] == "fuel.gas_by_region_aud_gj"
    }
    assert (
        by_region["QLD1"]["status"] == "applied"
        and by_region["QLD1"]["affected_mw"] > 0
    )
    assert (
        by_region["NSW1"]["status"] == "ineffective"
        and by_region["NSW1"]["affected_mw"] > 0
    )
    assert by_region["SA1"]["status"] == "unsupported"


def test_exact_tie_survives_fast_evening_reduction():
    wind = dict(
        id="NSWW1",
        entity="NSW1__CWind",
        region="NSW1",
        fuel="wind",
        registered_mw=150,
        known_at="2026-09-01",
        commission_date="2027-01-01",
    )
    p = case(fleet=dict(events=[wind]))
    d = tiny_draws(p, n=1, days=1)
    x = ScenarioInputs(d, p)
    x.daily_mw.fill(0)
    assert d.fuels[:3].tolist() == ["battery", "wind", "black_coal"]
    x.daily_mw[..., :3] = [80.1, 132.2, 260.2]
    x.cf["wind"] = np.ones_like(x.cf["wind"])
    x.requirement.fill(0)
    x.requirement[..., 0] = 472.5
    f = Fleet(x, p, lambda *_: {"fractions": np.ones((5, len(d.reg), 12))})
    # Grouping non-VRE first would give 472.49999999999994 MW and a false alert.
    for mode in ("clip", "scale", "submitted"):
        expected = reconcile_entity_to_regional(
            f.path(0, "evening", vre_supply_mode=mode), d.reg, columns=engine.RISK
        )
        np.testing.assert_array_equal(
            f.evening_supply(vre_supply_mode=mode)[0], expected
        )
    np.testing.assert_array_equal(f.screen(p, counts_only=True), 0)
    x.requirement[..., 0] = np.nextafter(472.5, np.inf)
    np.testing.assert_array_equal(f.screen(p, counts_only=True)[:, 0], 1)


def test_network_window_inherited_bounds_and_seventh_edge_reversal():
    start = "2027-02-01T15:30:00+10:00"
    end = "2027-02-01T16:00:00+10:00"
    p = case(
        network=dict(
            windows=[
                dict(
                    EDGE,
                    lower_mw=-80,
                    upper_mw=-80,
                    start_nem=start,
                    end_exclusive_nem=end,
                ),
                dict(EDGE, enabled=False, start_nem=end),
            ]
        )
    )
    d = tiny_draws(p)
    bounds, losses = d.slot_limits(p)
    assert bounds.shape == (90, 48, 2, 7)
    assert np.count_nonzero(bounds[..., 6]) == 2
    np.testing.assert_array_equal(bounds[31, 31, :, 6], [-80, -80])
    assert losses[31, 31, 6] == 0.07
    assert not bounds[31, 32, :, 6].any()
    assert d.slot_limits(case())[0].shape[-1] == 6
    with pytest.raises(ValueError):
        d.slot_limits(
            case(network=dict(windows=[dict(**WINDOW, link="QNI", lower_mw=999)]))
        )
    with pytest.raises(ValueError, match="seventh-edge"):
        Fleet(
            ScenarioInputs(d, p), p, BaselineFleetPredictor(), include_lp_dispatch=True
        )


def test_six_link_algebraic_screen_and_half_open_forced_bounds(synthetic):
    override = dict(
        link="QNI",
        start_nem="2027-02-01T15:30:00+10:00",
        end_exclusive_nem="2027-02-01T16:00:00+10:00",
        lower_mw=-80,
        upper_mw=-80,
        loss=0.125,
    )
    p = case(
        network=dict(
            windows=[
                override,
                dict(
                    override,
                    start_nem=override["end_exclusive_nem"],
                    end_exclusive_nem="2027-02-01T16:30:00+10:00",
                    lower_mw=40,
                    upper_mw=40,
                    loss=0.05,
                ),
            ]
        )
    )
    d = tiny_draws(p)
    alias = case(
        network=dict(
            windows=[
                dict(
                    link="QNI",
                    start=override["start_nem"],
                    end=override["end_exclusive_nem"],
                    lower_mw=-80,
                    upper_mw=-80,
                    loss=0.125,
                )
            ]
        )
    )
    assert alias.network.windows[0] == p.network.windows[0]
    bounds, loss = d.slot_limits(p)
    assert bounds.shape == (90, 48, 2, 6)
    np.testing.assert_array_equal(
        bounds[31, 30:34, :, 0], [[-90, 130], [-80, -80], [40, 40], [-90, 130]]
    )
    np.testing.assert_array_equal(loss[31, 30:34, 0], [0.1, 0.125, 0.05, 0.1])
    with pytest.raises(ValueError, match="intraday"):
        d.limits(p)
    x = ScenarioInputs(d, p)
    fleet = Fleet(x, p, synthetic)
    # Set the remaining links off, so the forced-flow balance is unambiguous.
    off = dict.fromkeys(network.LINKS[1:6], 0)
    fixed = case(
        network=dict(
            windows=p.network.model_dump()["windows"], lower_mw=off, upper_mw=off
        )
    )
    q = np.broadcast_to(x.requirement[:, :, 30:42, None, :], (2, 90, 12, 3, 5))
    _, local, _ = fleet.screen(fixed, q)
    assert not local.any()
    _, coupled, isolated = fleet.screen(fixed, q, use_network=True)
    assert not isolated.any()
    np.testing.assert_array_equal(coupled[:, 31, 1, :, 0], 70)
    np.testing.assert_array_equal(coupled[:, 31, 1, :, 1], -80)
    np.testing.assert_array_equal(coupled[:, 31, 2, :, 0], -40)
    np.testing.assert_array_equal(coupled[:, 31, 2, :, 1], 38)
    assert np.count_nonzero(coupled) == 2 * 2 * 3 * 2
    for bad in (
        dict(override, link="not-a-link"),
        dict(override, end_exclusive_nem=override["start_nem"]),
        dict(override, lower_mw=-70),
        dict(override, start_nem="2027-02-01T15:15:00+10:00"),
        dict(override, start_nem="2027-02-01T15:30:00+11:00"),
        dict(override, link="EnergyConnect", loss=None),
    ):
        with pytest.raises(ValueError):
            case(network=dict(windows=[bad]))
    with pytest.raises(ValueError, match="same-priority"):
        case(network=dict(windows=[override, override]))


def test_lean_run_and_replay_match_native_entity_totals(
    synthetic, tmp_path, monkeypatch
):
    # Even the optional network approximation is off on the local screen.
    monkeypatch.setattr(engine, "fast_margin", _forbidden)
    p = case(
        outages=dict(windows=[OUTAGE]),
        weather=dict(windows=[dict(**WINDOW, region="QLD1", demand_factor=1.4)]),
        fuel=dict(
            gas_by_region_aud_gj=dict(QLD1=18, NSW1=20, VIC1=20, SA1=20),
            lgc_curve=[dict(**WINDOW, value=25)],
        ),
        network=dict(windows=[dict(**WINDOW, link="QNI", upper_mw=-20)]),
    )
    runner = QuarterlyForecastEngine(tmp_path)
    options = dict(seed=42, n_paths=2, predictor=synthetic)
    baseline = runner.run_v25(load_pack(), **options)
    path = runner.run(p, **options)
    m = read_manifest(path)
    assert m["reference_manifest_sha256"] == baseline.parent.name
    assert path == runner.run_v25(p, include_lp_dispatch=False, **options)
    assert path == runner.replay_run(path, predictor=synthetic)
    assert m["lp_dispatch_enabled"] is False
    assert m["coupled_lp"] is None and m["solver"] is None
    assert m["margin_mode"] == "algebraic"
    assert {row["mode"] for row in m["risk"]} == {"algebraic"}
    assert m["solar_trough_prices"] == [-50, -15, 0]
    assert m["columns"] == list(MW)
    assert len(m["links"]) == 6 and len(m["risk"]) == 15
    assert m["mean_submitted_depth_mw"] != m["mean_depth_mw"]
    assert m["mean_resource_limited_depth_mw"] == m["mean_depth_mw"]
    assert not read_manifest(
        runner.run(load_pack(), include_lp_dispatch=False, **options)
    )["lp_dispatch_enabled"]
    with pytest.raises(ValueError, match="conflicting"):
        runner.run(p, run_coupled_lp=True, include_lp_dispatch=False, **options)
    with pytest.raises(ValueError, match="seventh-edge"):
        runner.run_v25(
            case(network=dict(windows=[EDGE])), include_lp_dispatch=True, **options
        )
    d = tiny_draws(p)
    x = ScenarioInputs(d, p)
    fleet = Fleet(x, p, synthetic, include_lp_dispatch=False)
    with pytest.raises(ValueError, match="disabled"):
        fleet.dispatch(p)
    for mode, depth_key, solar_key in (
        ("submitted", "mean_submitted_depth_mw", "mean_solar_trough_depth_mw"),
        ("clip", "mean_depth_mw", "mean_resource_limited_solar_trough_depth_mw"),
    ):
        hh = np.stack([fleet.path(i, "hh", vre_supply_mode=mode) for i in range(d.n)])
        assert np.isfinite(hh).all()
        for grid in ("hh", "hour", "block"):
            values = fleet.regional(SEGMENTS[grid], range(12), vre_supply_mode=mode)
            assert np.isfinite(values).all()
            raw = np.stack([hh[:, :, a:b].mean(2) for a, b in SEGMENTS[grid]], 2)
            for r in range(5):
                selected = d.reg == r
                direct = raw[..., selected, :].sum(-2)
                assert np.max(abs(values[..., r] - direct)) < 1e-9
                for field in ("reporting_bucket", "fuel"):
                    codes = d.entities[field].to_numpy()
                    grouped = sum(
                        raw[..., selected & (codes == k), :].sum(-2)
                        for k in np.unique(codes[selected])
                    )
                    assert np.max(abs(grouped - direct)) < 1e-9
            assert np.max(abs(values.sum(-1) - raw.sum(-2))) < 1e-9
        curves = m["mean_block_curves"][mode]
        mean = values.mean((0, 1))
        np.testing.assert_allclose(curves["mw"], mean, atol=1e-9, rtol=0)
        np.testing.assert_allclose(
            curves["open_tail_mw"], mean[:, 10] - mean[:, 9], atol=1e-9, rtol=0
        )
        np.testing.assert_allclose(m[solar_key], mean[2, [1, 2, 3]], atol=1e-9, rtol=0)
        scan = np.stack([hh[:, :, 30:42, d.reg == r, 6:9].sum(3) for r in range(5)], -1)
        np.testing.assert_allclose(
            m[depth_key], scan.mean((0, 1, 2)), atol=1e-9, rtol=0
        )
        if mode == "clip":
            local = scan - x.requirement[:, :, 30:42, None, :]
            np.testing.assert_allclose(
                m["mean_algebraic_margin_mw"], local.mean((0, 1, 2)), atol=1e-9, rtol=0
            )
            np.testing.assert_array_equal(
                engine.algebraic_margin(scan, x.requirement[:, :, 30:42]), local
            )
            with pytest.raises(ValueError, match="matching"):
                engine.algebraic_margin(scan, x.requirement)
            with pytest.raises(ValueError, match="nonfinite"):
                engine.algebraic_margin(scan, x.requirement[:, :, 30:42] * np.nan)
            counts = (local.min(2) < 0).sum(1).mean(0)
            np.testing.assert_array_equal(
                counts.ravel(), [row["mean"] for row in m["risk"]]
            )
            assert 0 < counts[2, 1] < d.d
            for chosen in m["paths"].values():
                expected = local[chosen["path_id"]]
                np.testing.assert_allclose(
                    chosen["daily_min_mw"], expected.min(1), atol=1e-9, rtol=0
                )
                np.testing.assert_array_equal(chosen["tight_index"], expected.argmin(1))
    lgc = x.fuel["lgc_aud_mwh"]
    peg = x.daily_mw[..., d.vre].sum(-1) * 0.985 * (0.55 * lgc / (lgc + 3))
    assert m["mean_lgc_pegged_mw"][3] == pytest.approx(peg.mean(), abs=1e-9)
    assert m["mean_lgc_offered_mw"][3] == pytest.approx(
        (x.daily_mw[..., d.vre].sum(-1) * 0.985).mean(), abs=1e-9
    )


def test_shapley_all_coalitions_with_dated_event_and_network(synthetic, monkeypatch):
    monkeypatch.setattr(engine, "fast_margin", _forbidden)
    screens = []
    original_screen = Fleet.screen

    def record_screen(model, pack, *args, **kwargs):
        screens.append(pack.network.model_dump_json())
        return original_screen(model, pack, *args, **kwargs)

    monkeypatch.setattr(Fleet, "screen", record_screen)
    draws = []

    def record_draws(*args):
        draws.append(tiny_draws(*args))
        return draws[-1]

    monkeypatch.setattr(shapley, "Draws", record_draws)
    p = case(
        fleet=dict(events=[EVENT]),
        outages=dict(windows=[OUTAGE]),
        network=dict(windows=[EDGE]),
        weather=dict(
            windows=[
                dict(**WINDOW, region="QLD1", temperature_delta_c=5, demand_factor=1.4)
            ]
        ),
        fuel=dict(gas_by_region_aud_gj={"QLD1": 18, "VIC1": 20}),
    )
    result = shapley.exact_shapley(
        load_pack(),
        p,
        seed=42,
        n_paths=2,
        predictor=synthetic,
        include_lp_dispatch=False,
    )
    assert len(draws) == 1 and draws[0].seed == 42
    # Three changed non-network pillars, two networks, identical priors.
    assert len(screens) == 8
    assert p.network.model_dump_json() in draws[0]._network_schedules
    assert not result["lp_dispatch_enabled"] and result["margin_mode"] == "algebraic"
    assert len(result["pillars"]) == 5 and result["subset_count"] == 32
    for metric in ("mean_depth_mw", "tight_days"):
        stats = result[metric]
        assert stats["max_error"] < 1e-9
        assert np.any(np.array(stats["delta"])[2] != 0)
        assert len(stats["subsets"]) == 32
        np.testing.assert_array_equal(stats["contributions"]["nos_limits"], 0)
        np.testing.assert_array_equal(
            stats["contributions"]["hydro_portfolio_priors"], 0
        )
        np.testing.assert_array_equal(stats["subsets"][:16], stats["subsets"][16:])
        np.testing.assert_allclose(
            np.sum(list(stats["contributions"].values()), axis=0),
            stats["delta"],
            rtol=0,
            atol=1e-9,
        )
    raw = engine._simulate(p, 42, 2, synthetic, False)
    np.testing.assert_allclose(
        result["mean_depth_mw"]["scenario"], raw["mean_depth_mw"], rtol=0, atol=1e-9
    )
    assert len(raw["links"]) == 7 and raw["links"][-1] == "EnergyConnect"
    assert raw["mean_resource_limited_depth_mw"] != raw["mean_submitted_depth_mw"]
    np.testing.assert_array_equal(
        np.ravel(result["tight_days"]["scenario"]), [row["mean"] for row in raw["risk"]]
    )


def test_v2_export_schedule_identity_and_offline_render(synthetic, tmp_path):
    run = QuarterlyForecastEngine(tmp_path)
    options = dict(seed=42, n_paths=1, predictor=synthetic, include_lp_dispatch=False)
    ref = run.run(case(), **options)
    p = case(
        fleet=dict(events=[EVENT]),
        outages=dict(windows=[OUTAGE]),
        network=dict(windows=[EDGE]),
    )
    path = run.run(p, **options, reference_manifest=ref)
    m = read_manifest(path)
    assert m["reference_manifest_sha256"] == sha256(ref.read_bytes()).hexdigest()
    assert m["schema"] == "bidstack-forward-v2" and len(m["links"]) == 7
    plan = m["resolved_schedule"]["planned_mw"]
    cap = np.array(plan["templates"])[plan["day_template"]]
    np.testing.assert_array_equal(
        np.flatnonzero(cap[:, plan["duid"].index("ER01")] == 0), np.arange(31, 52)
    )
    assert cap[31, plan["duid"].index(EVENT["id"])] == 25
    assert replay_run(path, predictor=synthetic) == path
    common = dict(resolution="hh", path_id=0, predictor=synthetic)
    frames = export_frames(path, **common)
    assert len(frames["entity"]) == 90 * 48 * 9
    assert len(frames["region"]) == 90 * 48 * 5
    assert len(frames["network"]) == 90 * 48 * 7
    assert set(frames["network"].link) == set(network.LINKS)
    assert (
        frames["network"].query("link == 'EnergyConnect'").upper_mw.eq(100).sum()
        == 21 * 48
    )
    assert set(frames["region"].run_id) == {path.parent.name}
    assert set(frames["region"].schedule_sha256) == {m["schedule_sha256"]}
    for level, frame in frames.items():
        assert not frame.lp_dispatch_enabled.any()
        assert set(frame.margin_mode) == {"algebraic"}
        assert set(frame.scenario_pack_sha256) == {m["scenario_pack_sha256"]}
        if level != "network":
            assert not frame[list(MW)].isna().any().any()
            np.testing.assert_array_equal(
                frame.open_tail_mw, frame.offered_mw - frame.q_1000
            )
    assert frames["region"].interval_end_nem.iloc[-1] == "2027-04-01T00:00:00+10:00"
    region = frames["region"]
    for price in m["prices"]:
        np.testing.assert_array_equal(
            region[f"algebraic_margin_{price}_mw"],
            region[f"q_screen_{price}_mw"] - region.net_requirement_mw,
        )
    # Rebuild the exact alert series from the unrounded HH export. The
    # final interval ends on the next calendar date at midnight.
    daily = []
    for name in m["regions"]:
        selected = region[region.region_id == name]
        values = selected[[f"algebraic_margin_{k}_mw" for k in m["prices"]]]
        daily.append(values.to_numpy().reshape(90, 48, 3)[:, 30:42].min(1))
    np.testing.assert_allclose(
        np.stack(daily, -1),
        m["paths"]["representative"]["daily_min_mw"],
        rtol=0,
        atol=1e-9,
    )
    keys = ["interval_end_nem", "region_id"]
    for level in ("entity", "bucket", "fuel"):
        np.testing.assert_array_equal(
            frames[level].groupby(keys)[list(MW)].sum(),
            frames["region"].set_index(keys).sort_index()[list(MW)],
        )
    submitted = export_frames(path, **common, vre_supply_mode="submitted")
    scaled = export_frames(path, **common, vre_supply_mode="scale")
    assert "algebraic_margin_300_mw" not in submitted["region"]
    assert "algebraic_margin_300_mw" not in scaled["region"]
    assert scaled["entity"].q_300.sum() < frames["entity"].q_300.sum()
    assert submitted["entity"].offered_mw.sum() > frames["entity"].offered_mw.sum()
    html = render_html(path, predictor=synthetic)
    assert "live=false" in html and "@@" not in html and "Lever diagnostics" in html
    assert "JSON.parse(input.value)" not in html
    assert "input.value.trim()" in html and "valueAsNumber" in html


def test_duplicate_and_stale_post_rejected_before_work(
    synthetic, tmp_path, monkeypatch
):
    runner = QuarterlyForecastEngine(tmp_path)
    with make_server(
        port=0,
        n_paths=1,
        engine=runner,
        assumption_pack=case(),
        predictor=synthetic,
        include_lp_dispatch=False,
    ) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}"
        calls = []
        original = runner.run

        def tracked(*args, **kwargs):
            calls.append(args)
            return original(*args, **kwargs)

        monkeypatch.setattr(runner, "run", tracked)

        def post(raw, suffix):
            request = Request(
                url + "/run" + suffix,
                data=raw.encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request, timeout=90) as response:
                return json.load(response)

        def rejected(code, raw, suffix):
            previous = len(calls)
            with pytest.raises(HTTPError) as failure:
                post(raw, suffix)
            assert failure.value.code == code and len(calls) == previous

        try:
            first, reference = server.run_id, server.reference_id
            query = f"?run={first}&reference={reference}"
            pack = case(outages=dict(windows=[OUTAGE]), network=dict(windows=[EDGE]))
            body = pack.model_dump_json()
            duplicate = body.replace(
                '"gas_by_region_aud_gj":{}',
                '"gas_by_region_aud_gj":{"QLD1":18,"QLD1":20}',
            )
            assert duplicate != body
            rejected(400, duplicate, query)
            rejected(400, json.dumps({"assumption_pack": str(server.current)}), query)
            rejected(400, body.replace('"gas_aud_gj":12.0', '"gas_aud_gj":""'), query)
            rejected(409, body, "")
            rejected(409, load_pack().model_dump_json(), "")
            rejected(
                409,
                json.dumps(
                    {
                        "assumption_pack": pack.model_dump(),
                        "run_id": "stale",
                        "reference_manifest_sha256": reference,
                    }
                ),
                query,
            )
            rejected(409, body, f"?run=stale&reference={reference}")
            rejected(409, body, f"?run={first}&reference=stale")
            result = post(body, query)
            assert len(calls) == 1 and result["run"] == server.run_id != first
            rejected(409, body, query)
            with pytest.raises(HTTPError) as stale:
                urlopen(url + "/offline?run=" + first, timeout=30)
            assert stale.value.code == 409
            target = f"/export?run={server.run_id}&path=0&level=region&resolution=hour&format=csv"
            with urlopen(url + target, timeout=90) as response:
                api = response.read()
            expected = export_frames(
                server.current, resolution="hour", path_id=0, predictor=synthetic
            )
            assert api == serialize(expected["region"], "csv")
            # Even a coherently replaced sidecar must not change the pinned reference.
            replacement = server.reference.read_bytes() + b" "
            server.reference.write_bytes(replacement)
            server.reference.with_suffix(".sha256").write_text(
                sha256(replacement).hexdigest()
            )
            rejected(409, body, f"?run={server.run_id}&reference={reference}")
        finally:
            server.shutdown()
            thread.join(timeout=10)


def test_server_can_pin_an_existing_dated_comparison(synthetic, tmp_path):
    runner = QuarterlyForecastEngine(tmp_path)
    pack = case(outages=dict(windows=[OUTAGE]))
    previous = runner.run(pack, seed=17, n_paths=1, predictor=synthetic)
    # An existing scenario has its own prior reference. The live comparison
    # must point to the explicitly pinned run, not that run's predecessor.
    with make_server(port=0, engine=runner, reference_manifest=previous) as server:
        shown = read_manifest(server.current)
        assert server.reference_id == previous.parent.name
        assert shown["reference_manifest_sha256"] == server.reference_id
        assert shown["assumption_pack"] == shown["reference"] == pack.model_dump()
        assert shown["seed"] == 17 and shown["n_paths"] == 1
        assert shown["lp_dispatch_enabled"] is False
        assert shown["coupled_lp"] is None
    with pytest.raises(ValueError, match="run settings"):
        make_server(port=0, engine=runner, seed=10, reference_manifest=previous)


def test_v2_layout_and_raw_editor_validation(synthetic, tmp_path):
    sync = pytest.importorskip("playwright.sync_api")
    pack = case(outages=dict(windows=[OUTAGE]), network=dict(windows=[EDGE]))
    with sync.sync_playwright() as api:
        if not Path(api.chromium.executable_path).exists():
            pytest.skip("Chromium unavailable")
        browser = api.chromium.launch(headless=True)
        try:
            with make_server(
                port=0,
                n_paths=1,
                engine=QuarterlyForecastEngine(tmp_path),
                assumption_pack=pack,
                predictor=synthetic,
                include_lp_dispatch=False,
            ) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f"http://127.0.0.1:{server.server_port}"
                    for width in (390, 1440):
                        page = browser.new_page(
                            viewport={"width": width, "height": 880}
                        )
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto(url)
                        page.wait_for_selector("#waterfall svg")
                        assert page.evaluate(
                            "document.documentElement.scrollWidth <= innerWidth"
                        )
                        assert page.locator("#timeline .track").count() == 2
                        assert "LP dispatch disabled" in page.inner_text("#dispatch")
                        assert "EnergyConnect" in page.inner_text("#edgeTable")
                        assert "undefined" not in page.inner_text("body")
                        assert "NaN" not in page.inner_text("body")
                        assert "ER01" in page.inner_text("#diagnostics")
                        assert "EnergyConnect" in page.inner_text("#diagnostics")
                        page.select_option("#basis", "submitted")
                        assert "Submitted offers" in page.inner_text("#stackTitle")
                        page.locator("#changes details").first.locator(
                            "summary"
                        ).click()
                        entry = page.locator("#changes input").first
                        entry.fill("")
                        assert not entry.evaluate("n=>n.checkValidity()")
                        page.select_option("#inputFormat", "raw")
                        page.fill(
                            "#rawPack", '{"fuel":{"gas_aud_gj":1,"gas_aud_gj":2}}'
                        )
                        page.locator("#scenario button").click()
                        page.wait_for_function(
                            "document.querySelector('#status').textContent.includes('duplicate')"
                        )
                        assert not errors, errors
                        page.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=10)
        finally:
            browser.close()
