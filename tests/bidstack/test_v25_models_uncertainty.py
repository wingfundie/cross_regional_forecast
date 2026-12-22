"""Wave 2 controls. No downloads, frozen-tree writes or dispatch solvers."""

import json
from types import SimpleNamespace

import highspy
import numpy as np
import pandas as pd
import pytest
import scipy.optimize

from bidstack import promotion
from bidstack.config import CONFIG_DIR, NEM_REGIONS
from bidstack.contracts.assumptions import as_v2, load_pack, parse_pack
from bidstack.contracts.roster import origin_active_fleet_capacity
from bidstack.ingest.transform import project_vre_regimes_to_knots
from bidstack.layer2 import structural
from bidstack.layer2.analogues import donor_diagnostics, grouped_distances
from bidstack.layer2.benchmarks import R
from bidstack.layer2.contracts import ID_COLS, Q_COLS, VRE_REGIME_COLS
from bidstack.layer2.error_blocks import (
    ERROR_COLS,
    LOCK_COLS,
    MEAN_COLS,
    fit_error_library,
    free_clr_errors,
    innovate_curves,
    innovate_weights,
    project_simplex,
    reconcile_regimes,
    validate_oof,
)
from bidstack.layer2.lift import cap_aware_lift
from bidstack.layer2.v25_lean import (
    B1_STEPS,
    FUELS,
    V25Model,
    V25Predictor,
    eligible_history,
    evaluate_path,
)
from bidstack.layer25 import bess_soc, coupled_lp
from bidstack.layer3 import engine, shapley
from bidstack.layer3.engine import BLOCKS, MW, Draws, ScenarioInputs
from bidstack.layer3.trained import (
    check_curves,
    evaluate_slots_from_blocks,
    incremental_tranches,
    inputs,
    reconcile_entity_to_regional,
    weighted_regime_shares,
)
from bidstack.validation import v25_lean_campaign as campaign
from bidstack.validation.folds import rolling_folds


def _forbidden(*args, **kwargs):
    raise AssertionError("LP or coupled dispatch reached from a lean route")


@pytest.fixture(autouse=True)
def no_dispatch(monkeypatch):
    monkeypatch.setattr(coupled_lp.CoupledLP, "__init__", _forbidden)
    monkeypatch.setattr(coupled_lp, "CoupledLP", _forbidden)
    monkeypatch.setattr(bess_soc, "clear_storage", _forbidden)
    monkeypatch.setattr(scipy.optimize, "linprog", _forbidden)
    monkeypatch.setattr(highspy.Highs, "run", _forbidden)
    monkeypatch.setattr(highspy, "Highs", _forbidden)
    monkeypatch.setattr(engine, "fast_margin", _forbidden)


def _fleet():
    units = [
        ("NSW1", "ERARING", "black_coal"),
        ("NSW1", "GAS1", "gas"),
        ("NSW1", "GAS2", "gas"),
        ("TAS1", "WATER", "hydro"),
        ("QLD1", "BATT", "battery"),
        *((r, "WIND", "wind") for r in NEM_REGIONS),
        *((r, "SOLAR", "solar") for r in NEM_REGIONS[:-1]),
    ]
    return pd.DataFrame(
        [
            dict(
                model_entity=r + "__" + name,
                station=name,
                portfolio_resolved="Owner",
                region_id=r,
                reporting_bucket=r + "_" + fuel,
                fuel=fuel,
                cohort_tier="flagship" if fuel in ("gas", "black_coal") else "residual",
                DUID=r + name,
                is_vre_pool=fuel in ("wind", "solar"),
                registered_mw=100.0,
            )
            for r, name, fuel in units
        ]
    ).sort_values("model_entity", ignore_index=True)


def _panel(dates, units=None):
    units = _fleet() if units is None else units
    x = (
        pd.DataFrame(dict(calendar_date=dates))
        .merge(pd.DataFrame(dict(block_id=BLOCKS)), how="cross")
        .merge(units, how="cross")
    )
    d = (x.calendar_date - pd.Timestamp("2024-01-01")).dt.days.to_numpy()
    x["path_id"] = 0
    x["maxavail_mw"] = x["offered_mw"] = 100.0
    load = np.mod(d * 19, 101)
    x["net_load_mw"] = 100 + load
    x["gas_aud_gj"] = 10.0 + d % 2
    x["coal_aud_t"] = 150 + d % 3
    x["storage_minus_psl"] = 8 + d % 4
    x["lgc_aud_mwh"] = 15 + d % 2
    w = np.zeros((len(x), 11))
    part = np.where(load < 25, 0, np.where(load > 75, 1.0, load / 100))
    part = np.where(x.station == "GAS2", 0.9, part)
    w[:, 1] = part * 0.15
    w[:, 6] = part * 0.85
    w[:, 10] = 1 - part
    x[Q_COLS] = np.minimum(w.cumsum(1)[:, :10], 1) * 100
    x[list(VRE_REGIME_COLS)] = np.nan
    flag = x.is_vre_pool
    x.loc[flag, list(VRE_REGIME_COLS)] = np.column_stack(
        [
            20 + d[flag] % 5,
            np.full(flag.sum(), 10),
            45 - d[flag] % 5,
            np.full(flag.sum(), 15),
            np.full(flag.sum(), 10),
        ]
    )
    return x


@pytest.fixture(scope="module")
def history():
    return _panel(pd.date_range("2024-01-01", "2024-12-31"))


@pytest.fixture(scope="module")
def model(history):
    return V25Model(history, "2025-01-01", lead_days=1)


@pytest.fixture
def frame():
    return _panel(pd.date_range("2025-01-02", periods=7))[
        [*ID_COLS, *FUELS, "station", "portfolio_resolved", "maxavail_mw", "net_load_mw"]
    ]


def test_dated_coal_quarantine_all_origins():
    assert structural.coal_priors()["ERARING"] == 0.2
    for fold in rolling_folds():
        assert "ERARING" not in structural.coal_priors(as_of_date=fold.origin)
        assert not structural.coal_priors(fold.test_start, fold.origin)
    assert not structural.coal_priors(origin_date="2027-01-01")


def test_dated_coal_eligibility_and_ledger_veto(monkeypatch):
    p = pd.DataFrame(
        [
            dict(
                station="VALID",
                effective_from="2025-01-01",
                known_at="2024-12-01",
                export_beta_prior_center=0.12,
            ),
            dict(
                station="UNKNOWN",
                effective_from=None,
                known_at="2024-11-01",
                export_beta_prior_center=0.4,
            ),
            dict(
                station="VETO",
                effective_from="2025-01-01",
                known_at="2024-11-01",
                export_beta_prior_center=0.2,
            ),
        ]
    )
    notice = pd.DataFrame([dict(station="VETO", available_from="2024-11-01", use="scenario_only")])
    structural.coal_priors.cache_clear()
    try:
        monkeypatch.setattr(
            pd, "read_csv", lambda path: p if path.name == "coal_priors.csv" else notice
        )
        assert not structural.coal_priors("2024-12-31")
        assert not structural.coal_priors("2025-03-01", "2024-12-01")
        assert structural.coal_priors("2025-03-01", "2024-12-02") == {"VALID": 0.12}
    finally:
        structural.coal_priors.cache_clear()


def test_coal_prior_needs_overlapping_ledger_and_prior_periods(monkeypatch):
    prior = pd.DataFrame(
        [
            dict(
                station="A",
                known_at="2024-01-01",
                effective_from="2024-02-01",
                effective_to="2025-01-01",
                export_beta_prior_center=0.1,
            )
        ]
    )
    notice = pd.DataFrame(
        [
            dict(
                station="A",
                known_at="2024-03-01",
                effective_from="2024-05-01",
                effective_to="2024-10-01",
                use="eligible",
            )
        ]
    )
    structural.coal_priors.cache_clear()
    try:
        monkeypatch.setattr(
            pd, "read_csv", lambda path: prior if path.name == "coal_priors.csv" else notice
        )
        assert not structural.coal_priors("2024-05-01", "2024-03-01")
        assert not structural.coal_priors("2024-04-01", "2024-03-02")
        assert structural.coal_priors("2024-05-01", "2024-03-02") == {"A": 0.1}
        assert not structural.coal_priors("2024-10-01", "2024-03-02")
    finally:
        structural.coal_priors.cache_clear()


def test_outer_outcomes_categories_and_unfinished_prices_cannot_change_fit(history, frame, model):
    future = history.iloc[:70].copy()
    future["calendar_date"] = "2025-01-03"
    future["model_entity"] = "NEVER"
    future["q_300"] = -9999
    future["coal_aud_t"] = 1e9
    merged = pd.concat([history, future], ignore_index=True)
    merged["model_entity"] = merged.model_entity.astype("category")
    fitted = V25Model(merged, "2025-01-01", lead_days=1)
    for route in ("B1_v25", "C1_structural", "B2_hybrid"):
        pd.testing.assert_frame_equal(
            model.predict(frame, route).df, fitted.predict(frame, route).df, check_exact=True
        )
    censored = eligible_history(merged, "2024-12-08")
    assert censored.loc[censored.calendar_date >= "2024-12-01", "coal_aud_t"].isna().all()
    assert (
        censored.loc[censored.calendar_date >= "2024-10-01", list(VRE_REGIME_COLS)]
        .isna()
        .all()
        .all()
    )
    assert not campaign.inner_split(history, "2024-01-23", 90).qualified
    assert campaign.inner_split(history, "2025-01-01", 1).qualified
    late = history.assign(received_at="2025-01-01")
    with pytest.raises(ValueError):
        eligible_history(late, "2025-01-01")
    with pytest.raises(ValueError, match="quarantined"):
        model.predict(frame.assign(calendar_date=pd.Timestamp("2026-07-01")))


def test_paired_paths_spell_calendar_and_enumeration(history):
    days = pd.date_range("2025-01-02", periods=28)
    a = campaign.path_plan(history, days, "2025-01-01")
    b = campaign.path_plan(history, days, "2025-01-01", n_paths=200)
    pd.testing.assert_frame_equal(a, b.iloc[: len(a)])
    assert len(a) == 50 * 28 and a.donor.max() < pd.Timestamp("2025-01-01")
    groups = a.groupby(["path_id", "spell_id"])
    assert groups.size().between(3, 5).all()
    assert groups.donor.diff().dropna().eq(pd.Timedelta("1D")).all()
    assert a.weekday.eq(a.donor.dt.weekday < 5).all()
    assert a.groupby("calendar_date").holiday_mask.nunique().eq(1).all()
    control = campaign.path_plan(history, days, "2025-01-01", law="enumerated")
    assert control.groupby("calendar_date").donor.nunique().eq(35).all()
    assert control.path_id.nunique() == 35
    with pytest.raises(ValueError):
        campaign.path_plan(history, pd.date_range("2026-07-01", periods=5), "2025-01-01")


def test_dated_scaling_physical_continuity_and_unsupported_entry():
    roster = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    ids = ["CAPBES1", "CAPBES1G", "KIDSPHG1", "KIDSPHG2", "YABULU", "YABULU2"]
    roster = roster[roster.DUID.isin(ids)]
    new = roster[roster.DUID.eq("CAPBES1")].iloc[:1].assign(DUID="NEW", valid_from="2025-10-10")
    roster = pd.concat([roster, new], ignore_index=True)
    activity = pd.DataFrame(
        dict(
            DUID=["CAPBES1G", "NEW", "KIDSPHG1", "KIDSPHG2", "YABULU", "YABULU2"],
            offered_mw=[125.0, 125.0, 0.0, 0.0, 160.0, 82.0],
            calendar_date=[
                "2024-09-04",
                "2025-11-05",
                "2025-11-19",
                "2025-11-19",
                "2023-07-01",
                "2023-07-01",
            ],
        )
    )
    y = origin_active_fleet_capacity(
        "2025-12-01", ["2023-10-09", "2025-10-28", "2025-10-29"], roster, history=activity
    )
    y = y[y.model_entity.str.contains("YABULU")]
    assert y.model_entity.nunique() == 3 and y.active_mw.eq(242).all()
    train = _panel(
        pd.date_range("2025-08-01", "2025-09-25"), _fleet()[_fleet().station.isin(["GAS1", "BATT"])]
    )
    gas = train.station.eq("GAS1")
    train.loc[gas, ["model_entity", "region_id", "maxavail_mw"]] = [
        "QLD1__YABULU__QPMENGY",
        "QLD1",
        121.0,
    ]
    train.loc[~gas, ["model_entity", "region_id", "maxavail_mw"]] = [
        "NSW1__POOL_battery",
        "NSW1",
        62.5,
    ]
    days = pd.date_range("2025-12-02", periods=6)
    plan = campaign.path_plan(train, days, "2025-12-01", n_paths=2)
    drivers = campaign.ModeBDrivers(train, plan, "2025-12-01", roster_df=roster, activity=activity)
    a, b = drivers.frame(), drivers.frame(use_dated_fleet_scaling=False)
    pd.testing.assert_frame_equal(a.drop(columns="maxavail_mw"), b.drop(columns="maxavail_mw"))
    assert a.groupby(["path_id", "calendar_date"]).donor.nunique().eq(1).all()
    battery, kid = a.fuel.eq("battery"), a.model_entity.eq("QLD1__KIDSPHES")
    assert battery.any() and a.loc[battery, "registered_mw"].eq(250.0).all()
    assert a.loc[battery, "maxavail_mw"].eq(125).all()
    assert b.loc[battery, "maxavail_mw"].eq(62.5).all()
    assert kid.any() and a.loc[kid, "registered_mw"].eq(252.0).all()
    assert a.loc[kid, "unsupported_mw"].eq(252.0).all() and a.loc[kid, "maxavail_mw"].eq(0.0).all()
    active = a[a.model_entity.eq("QLD1__YABULU__RATCHTOW")]
    assert len(active) and active.maxavail_mw.eq(121.0).all()


def test_forward_archive_end_is_not_a_mass_retirement(history):
    origin = "2026-07-01"
    days = pd.date_range("2027-01-01", periods=5)
    plan = campaign.path_plan(history, days, origin, n_paths=2)
    activity = pd.DataFrame(
        dict(
            DUID=["CAPBES1", "YABULU", "YABULU2", "KIDSPHG1"],
            offered_mw=[125.0, 160.0, 82.0, 100.0],
            calendar_date=["2026-06-30", "2026-06-30", "2026-06-30", "2026-07-01"],
        )
    )
    drivers = campaign.ModeBDrivers(history, plan, origin, activity=activity)
    fleet = drivers.fleet
    assert fleet.carried_stage_a_snapshot.all()
    assert fleet.calendar_date.nunique() == 5
    assert fleet.loc[fleet.model_entity.eq("NSW1__POOL_battery"), "active_mw"].eq(125).all()
    assert fleet.loc[fleet.station.eq("YABULU"), "active_mw"].eq(242).all()
    assert fleet.loc[fleet.model_entity.eq("QLD1__KIDSPHES"), "active_mw"].eq(0).all()
    assert fleet.groupby("calendar_date").active_mw.sum().eq(367).all()
    # An explicit roster is never extended, including a real July retirement.
    roster = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    roster = roster[roster.DUID.isin(["CAPBES1", "YABULU", "YABULU2"])].copy()
    roster.loc[roster.DUID.eq("CAPBES1"), "valid_to"] = "2028-01-01"
    explicit = campaign.ModeBDrivers(
        history, plan, origin, roster_df=roster, activity=activity
    ).fleet
    assert not explicit.carried_stage_a_snapshot.any()
    assert explicit.groupby("calendar_date").active_mw.sum().eq(125).all()


def test_b1_steps_and_joint_vector_shrinkage(model, frame):
    x = frame[frame.model_entity.eq("NSW1__GAS1")].reset_index(drop=True)
    predictions = [model.predict(x, name).df for name in B1_STEPS]
    for pred in predictions:
        check_curves(pred[list(MW)])
    pd.testing.assert_frame_equal(predictions[5], predictions[6])
    assert not np.allclose(predictions[2].q_300, predictions[3].q_300)
    assert not np.allclose(predictions[4].q_300, predictions[5].q_300)
    lower = model.predict(x.assign(net_load_mw=100.0)).df
    upper = model.predict(x.assign(net_load_mw=200.0)).df
    assert upper.q_300.mean() > lower.q_300.mean()
    keys = ("NSW1__GAS1", x.block_id.iloc[0], "weekday", 0)
    low = model.response[2].loc[keys]
    alpha = low.support / (low.support + 20.0)
    expected = (1 - alpha) * predictions[2].q_300.iloc[0] + 100 * alpha * low.iloc[:9].sum()
    assert lower.q_300.iloc[0] == pytest.approx(expected)


def test_legacy_tranche_medians_are_not_cumulative_medians():
    unit = _fleet().query("station == 'GAS1'")
    h = _panel(pd.date_range("2024-01-01", periods=3), unit)
    allocation = np.array([[0.4, 0.6, 0], [0.4, 0, 0.6], [0, 0.6, 0.4]])
    w = np.zeros((len(h), 11))
    w[:, [0, 1, 10]] = np.repeat(allocation, 5, axis=0)
    h[Q_COLS] = w.cumsum(1)[:, :10] * 100
    model = V25Model(h, "2024-01-05", lead_days=1)
    x = _panel([pd.Timestamp("2025-01-02")], unit)
    assert model.predict(x, "B1_legacy").df.q_neg50.iloc[0] == pytest.approx(100 / 1.4)
    assert model.predict(x, "B1_cumulative_median").df.q_neg50.iloc[0] == pytest.approx(60.0)
    assert model.predict(x, "B1_seasonal_mean").df.q_neg50.iloc[0] == pytest.approx(200 / 3)


def test_c1_parents_are_date_balanced_and_exclude_whole_station(model, frame, history):
    keys, table = model.parent
    peer = table.xs("GAS1", level="station")
    assert "station" in keys and peer.parent_days.min() > 0
    assert np.allclose(peer.iloc[:, :9].sum(1), 0.9)
    duplicate = history[history.station.eq("GAS1")].assign(model_entity="NSW1__GAS1__OTHER")
    expanded = V25Model(
        pd.concat([history, duplicate], ignore_index=True), "2025-01-01", lead_days=1
    )
    pd.testing.assert_frame_equal(peer, expanded.parent[1].xs("GAS1", level="station"))
    unknown = frame[frame.station.eq("GAS1")].assign(
        station="NEW", portfolio_resolved="UNKNOWN", model_entity="NSW1__NEW"
    )
    pd.testing.assert_frame_equal(
        model.predict(unknown, "C1_parent").df, model.predict(unknown, "B1_seasonal_mean").df
    )
    water = frame[frame.station.eq("WATER")].assign(storage_minus_psl=-50.0)
    assert not np.allclose(
        model.predict(water, "C1_fuel").df.q_100, model.predict(water, "C1_structural").df.q_100
    )
    assert model.residual is None
    with pytest.raises(ValueError, match="OOF residual"):
        model.predict(frame, "C1_residual")


def test_donor_group_distances_and_concentration():
    a = pd.DataFrame({"x": [-1, 1], "y": [-1, 1], "gas": [-1, 1]})
    b = pd.DataFrame({"x": [0], "y": [0], "gas": [2]})
    d = grouped_distances(a, b, [["x", "y"], ["gas"]])
    np.testing.assert_allclose(d, [[np.sqrt(5), 1]])
    a["x2"], b["x2"] = a.x, b.x
    np.testing.assert_allclose(grouped_distances(a, b, [["x", "y", "x2"], ["gas"]]), d)
    log = pd.DataFrame(dict(donor_date=[1, 1, 1, 2, np.nan], neighbour_support=[4, 4, 4, 4, 0]))
    diag = donor_diagnostics(log)
    assert diag.unique_dates == 2 and diag.fallback_count == 1
    assert diag.max_share == 0.75 and diag.hhi == 0.625 and diag.n_eff == 1.6


def test_shared_b2_uses_supported_vre_even_on_censored_donor(history, frame):
    fitted = V25Model(history, "2024-12-30", lead_days=1)
    x = pd.concat([frame.assign(path_id=p) for p in [1, 3]], ignore_index=True)
    vre = x.fuel.isin(["solar", "wind"])
    assert x.loc[vre, "model_entity"].nunique() == 9
    y = fitted.predict(x, "B1_v25").df
    predictions = []
    for mode in ("none", "uniform", "tiered"):
        result = fitted.predict(x, "B2_hybrid", repricing=mode, seed=99)
        predictions.append(result)
        log = result.metadata["donors"]
        assert len(log) == 14 and not log.duplicated(["path_id", "calendar_date"]).any()
        assert result.metadata["donor_diagnostics"].unique_dates > 1
        assert (result.df.loc[vre, "s_LGC"] > 0).all()
        pd.testing.assert_frame_equal(y.loc[vre], result.df.loc[vre])
        pd.testing.assert_frame_equal(log, predictions[0].metadata["donors"])
    sub = x[x.path_id.eq(3)].sample(frac=1, random_state=9)
    sublog = fitted.predict(sub, "B2_hybrid", seed=99).metadata["donors"]
    pd.testing.assert_frame_equal(sublog, log.loc[log.path_id == 3].reset_index(drop=True))
    # Forcing a donor from an incomplete quarter with missing regimes cannot
    # change the projected VRE curve or the peg.
    assert not fitted.donors.columns.isin(R).any()
    no_support = history[history.calendar_date >= "2024-10-01"]
    unsupported = V25Model(no_support, "2024-12-30", lead_days=1)
    with pytest.raises(ValueError, match="support"):
        unsupported.predict(frame, "B2_hybrid")


@pytest.mark.parametrize("lgc,sigma", [(0, 0), (10, 3), (25, 0)])
def test_b2_b3_coal_only_and_lgc_projection(model, frame, lgc, sigma):
    x = frame.assign(lgc_aud_mwh=lgc)
    pure = model.predict(x, "B2_hybrid", sigma_lgc=sigma).df
    protected = model.predict(x, "B2_hybrid_B3", sigma_lgc=sigma).df
    seasonal = model.predict(x, "B1_seasonal_mean", sigma_lgc=sigma).df
    coal = x.fuel.str.endswith("coal") & x.block_id.eq(BLOCKS[2])
    pd.testing.assert_frame_equal(pure.loc[~coal], protected.loc[~coal])
    pd.testing.assert_frame_equal(seasonal.loc[coal], protected.loc[coal])
    blend = model.predict(x, "B2_hybrid_B3", b3_blend=0.5).df
    np.testing.assert_allclose(
        blend.loc[coal, Q_COLS], (pure.loc[coal, Q_COLS] + seasonal.loc[coal, Q_COLS]) / 2
    )
    vre = x.fuel.eq("solar")
    r = pure.loc[vre, R].mul(pure.loc[vre, "offered_mw"], axis=0)
    r.columns = VRE_REGIME_COLS
    expected = project_vre_regimes_to_knots(r, lgc, sigma_lgc=sigma)
    np.testing.assert_allclose(pure.loc[vre, Q_COLS], expected[Q_COLS], atol=1e-10)


def test_vre_packing_limits_no_synthetic_peg():
    mw = np.array([[1.0, 2.0, 3.0, 4.0, 0.0]])
    np.testing.assert_allclose(reconcile_regimes(mw, [10.25]), mw * 1.025)
    for a, target in [
        (mw, [10.25001]),
        (np.zeros_like(mw), [0.1]),
        (mw * np.nan, [10]),
        (-mw, [10]),
    ]:
        with pytest.raises(ValueError):
            reconcile_regimes(a, target)
    with pytest.raises(ValueError, match="native"):
        reconcile_regimes(mw, [10.2], native_offered_mw=[10.1])


def test_simplex_free_coordinates_locks_and_exact_bypass():
    w = np.array([[0.0, 0.1, 0.4, 0.5, 0.0], [0.0, 1.0, 0.0, 0.0, 0.0]], dtype=np.float64)
    mask = [True, True, False, False, False]
    shocks = np.array([500.0, 500.0, -7.0, -8.0, 7.0])
    np.testing.assert_array_equal(innovate_weights(w, shocks, locked=mask, intensity=0), w)
    assert (
        innovate_weights(w.astype(np.float32), shocks, intensity=0).tobytes()
        == w.astype(np.float32).tobytes()
    )
    z = innovate_weights(w, shocks, locked=mask)
    assert z[0, 4] > 0 and np.all(z[:, :2] == w[:, :2])
    np.testing.assert_array_equal(z[1], w[1])
    np.testing.assert_array_equal(innovate_weights(w, shocks, locked=True), w)
    np.testing.assert_allclose(z.sum(1), 1, atol=1e-14)
    np.testing.assert_allclose(project_simplex([2.0, 1.8, -9.0]), [0.6, 0.4, 0])
    np.testing.assert_allclose(innovate_weights(w, shocks, mu=shocks), w, atol=1e-15)
    np.testing.assert_allclose(free_clr_errors(w, w, locked=mask), 0.0)
    with pytest.raises(ValueError):
        innovate_weights(w * 1.1, shocks, locked=True)


def test_innovated_open_tail_offline_and_zero_intensity():
    rng = np.random.default_rng(88)
    w = rng.dirichlet(np.ones(11), size=128)
    o = np.arange(128, dtype=float)
    q = np.column_stack([w.cumsum(1)[:, :10] * o[:, None], o, o + 10])
    shift = rng.normal(size=w.shape) * 12
    assert innovate_curves(q, shift, intensity=0, fraction_error=1).tobytes() == q.tobytes()
    result = innovate_curves(q, shift, locked=np.arange(11) == 0, fraction_error=0.1)
    check_curves(result)
    inc = incremental_tranches(result)
    np.testing.assert_allclose(result[:, 9] + inc[:, -1], result[:, 10], atol=1e-13, rtol=0)
    assert result[0, 10] == 0
    np.testing.assert_allclose(inc[1:, 0] / result[1:, 10], w[1:, 0])
    assert (result[:, 10] <= result[:, 11]).all()


def test_cap_aware_lift_b3_pair_and_energy_conservation():
    z = np.full((1, 5, 1, 12), 100.0)
    profiles = np.ones((1, 1, 36, 11))
    caps = np.full((1, 48, 1), 100.0)
    caps[:, 30:32, 0] = [30, 170]
    slots = cap_aware_lift(z, profiles, [0], slot_caps=caps)
    check_curves(slots)
    np.testing.assert_allclose(slots[0, 30:32, 0, 8], [30, 170])
    np.testing.assert_allclose(evaluate_slots_from_blocks(slots, segments="block"), z, atol=1e-10)
    caps[:, 31, 0] = 10
    with pytest.raises(ValueError, match="infeasible"):
        cap_aware_lift(z, profiles, [0], slot_caps=caps)


def test_dual_event_windows_tied_minima_and_false_alarms():
    y = np.ones((4, 48))
    y[0, 30] = -1
    y[1, 33] = -1
    y[3, 30:32] = 0.0
    p = np.ones((2, 4, 48))
    p[:, 0, 30] = p[:, 2, 30] = p[:, 2, 31] = -2
    depth = np.full_like(p, 10.0)
    depth[:, 2, 31] = 30
    result = campaign.event_metrics(y, p, actual_q300=np.zeros_like(y), path_q300=depth)
    bound, eve = result["15:00-16:00"], result["16:00-21:00"]
    assert (bound["hits"], bound["misses"], bound["false_alarms"]) == (1, 0, 1)
    assert bound["precision"] == 0.5 and bound["recall"] == 1
    assert eve["misses"] == 1 and eve["precision"] is None and eve["recall"] == 0
    assert bound["predicted_minima"]["false_alarm_signed_mw"] == 20
    assert bound["predicted_minima"]["first_false_alarm_signed_mw"] == 10


def _labels(h, *, mode="A"):
    return h.assign(
        model="B1_v25",
        mode=mode,
        lead_days=1,
        source_sha256="a" * 64,
        train_end=h.calendar_date - pd.Timedelta(days=2),
        inner_origin=h.calendar_date - pd.Timedelta(days=1),
        label_available_at=h.calendar_date + pd.Timedelta(days=1),
    )


@pytest.mark.parametrize(
    "column,value",
    [
        ("train_end", "2024-01-01"),
        ("inner_origin", "2024-01-01"),
        ("lead_days", 90),
        ("mode", "B"),
        ("label_available_at", "2024-03-01"),
        ("source_sha256", "invalid"),
        ("innovation_applied", True),
    ],
)
def test_oof_embargo_and_no_double_count(history, column, value):
    rows = _labels(history.iloc[:70])
    validate_oof(rows, "2024-03-01")
    with pytest.raises(ValueError):
        validate_oof(rows.assign(**{column: value}), "2024-03-01")


def test_conditional_error_library_and_pre_projection_vre_innovation(history, frame):
    days = pd.date_range("2024-08-01", periods=32)
    a, oof = campaign.conditional_oof(history, days, "2024-10-05", lead_days=1, step_days=16)
    assert oof.inner_origin.nunique() == 2
    assert (oof.train_end < oof.inner_origin).all()
    with pytest.raises(ValueError, match="availability"):
        fit_error_library(a, oof.assign(maxavail_mw=101.0), outer_origin="2024-10-05")
    with pytest.raises(ValueError, match="incomplete"):
        fit_error_library(a, oof.iloc[1:], outer_origin="2024-10-05")
    lib = fit_error_library(a, oof, outer_origin="2024-10-05")
    assert lib.loc[lib.fuel.eq("solar"), LOCK_COLS[5:]].to_numpy().all()
    assert np.allclose(
        lib.groupby(["model_entity", "block_id"])[ERROR_COLS].mean(),
        lib.groupby(["model_entity", "block_id"])[MEAN_COLS].mean(),
    )
    model = V25Model(history, "2025-01-01", lead_days=1)
    model.error_libraries["B1_v25"] = lib
    control = model.predict(frame)
    changed = model.predict(frame, intensity=1)
    flags = frame.fuel.isin(["solar", "wind"])
    assert not np.allclose(changed.df.loc[flags, "s_LGC"], control.df.loc[flags, "s_LGC"])
    for lgc, rows in frame[flags].groupby("lgc_aud_mwh"):
        split = changed.df.loc[rows.index, R].mul(changed.df.loc[rows.index, "offered_mw"], axis=0)
        split.columns = VRE_REGIME_COLS
        projected = project_vre_regimes_to_knots(split, lgc)
        np.testing.assert_allclose(changed.df.loc[rows.index, Q_COLS], projected[Q_COLS])
    draws = changed.metadata["error_draws"]["B1_v25"]
    assert draws["support_min"] >= 20
    dates = pd.DatetimeIndex(draws["donor_days"])
    for start in (0, 3):
        assert dates[start + 2] - dates[start] == pd.Timedelta(days=2)
    pd.testing.assert_frame_equal(
        control.df, model.predict(frame, intensity=0).df, check_exact=True
    )
    model.error_libraries["B1_v25"] = lib.iloc[1:]
    with pytest.raises(ValueError, match="incomplete"):
        model.predict(frame, intensity=0.5)


def test_protected_coal_anchors_and_matched_b2_error_design(history, frame):
    route = "B2_hybrid_B3"
    days = pd.date_range("2024-08-01", periods=32)
    a, oof = campaign.conditional_oof(
        history, days, "2024-10-05", lead_days=1, route=route, repricing="none", b3_blend=0.5
    )
    lib = fit_error_library(a, oof, outer_origin="2024-10-05")
    mask = lib.fuel.eq("black_coal") & lib.block_id.eq(BLOCKS[2])
    assert mask.any() and lib.loc[mask, LOCK_COLS[:4]].to_numpy().all()
    assert not lib.loc[mask, LOCK_COLS[4:]].to_numpy().any()
    model = V25Model(history, "2025-01-01", lead_days=1)
    model.error_libraries[route] = lib
    options = dict(route=route, repricing="none", b3_blend=0.5)
    before = model.predict(frame, **options).df
    after = model.predict(frame, intensity=1, **options).df
    coal = frame.fuel.eq("black_coal") & frame.block_id.eq(BLOCKS[2])
    np.testing.assert_allclose(
        before.loc[coal, Q_COLS[:4]], after.loc[coal, Q_COLS[:4]], atol=1e-10
    )
    with pytest.raises(ValueError, match="treatment"):
        model.predict(frame, route, repricing="uniform", intensity=1, b3_blend=0.5)
    with pytest.raises(ValueError, match="treatment"):
        model.predict(frame, route, repricing="none", intensity=1, b3_blend=1.0)


def _calibration(days=30):
    df = pd.DataFrame(
        dict(
            calendar_date=pd.date_range("2024-05-01", periods=days),
            p10=20.0,
            p50=21.0,
            p90=22.0,
            y=22.0 + np.arange(days) * 2,
            period="evening",
            knot="q_100",
            region_id="NSW1",
            split="calibration",
            selection_available_at=pd.Timestamp("2024-04-01"),
        )
    )
    return _labels(df, mode="B")


def test_conformal_rank_pooling_median_and_origin_known_caps():
    rows = _calibration()
    cal = campaign.fit_conformal(rows, "2024-07-01", floor=2.0)
    future = rows.iloc[:1].assign(calendar_date=pd.Timestamp("2024-07-02"), maxavail_mw=1.0)
    applied = cal.apply(future)
    assert applied.q.iloc[0] == 24  # ceil(.8*31) is rank 25.
    assert applied.lower.iloc[0] == 0 and applied.upper.iloc[0] == 70
    capped = cal.apply(future, physical_upper_mw=60.0, bound_known_at="2024-06-01")
    assert capped.upper.iloc[0] == 60.0
    with pytest.raises(ValueError, match="before issue"):
        cal.apply(future, physical_upper_mw=60.0, bound_known_at="2024-07-01")
    with pytest.raises(ValueError, match="overlap"):
        cal.apply(rows.iloc[:1])
    wide = campaign.fit_conformal(rows.assign(y=21.0), "2024-07-01").apply(future)
    assert wide.lower.iloc[0] == wide["median"].iloc[0] == wide.upper.iloc[0]
    sparse = rows.copy()
    sparse.loc[0, "knot"] = "q_75"
    assert campaign.fit_conformal(sparse, "2024-07-01").apply(future).pooling_level.iloc[0] == 1
    with pytest.raises(ValueError, match="30 distinct"):
        campaign.fit_conformal(rows.iloc[:29], "2024-07-01")
    with pytest.raises(ValueError, match="untouched"):
        campaign.fit_conformal(rows.assign(split="selection"), "2024-07-01")
    with pytest.raises(ValueError, match="untouched"):
        campaign.fit_conformal(rows.assign(selection_available_at="2024-05-01"), "2024-07-01")


def test_conformal_is_separate_from_raw_crps_and_events():
    days = pd.date_range("2024-07-02", periods=3)
    actual = campaign._Panel(
        np.full((3, 24, 12, 5), 21.0),
        np.full((3, 12, 12, 5), 21.0),
        np.zeros((3, 24, 5)),
        np.zeros((3, 12, 5)),
    )
    pred = campaign._Panel(
        *(np.stack([x - 3, x - 2]) for x in (actual.hours, actual.scan, actual.peg, actual.margin))
    )
    cal = campaign.fit_conformal(_calibration(), "2024-07-01")
    raw = campaign._score_region(actual, pred, days, 0, "B1_v25", 1)
    corrected = campaign._score_region(actual, pred, days, 0, "B1_v25", 1, cal)
    assert raw["raw"] == corrected["raw"] and raw["events"] == corrected["events"]
    assert raw["raw"]["coverage80"] == 0 and corrected["calibrated"]["coverage80"] == 1
    assert raw["raw"]["crps"] == pytest.approx(2.25)


def test_calibration_must_match_raw_path_design_and_source(history, monkeypatch):
    data = campaign.StageAData(history, None, None, None, None, "a" * 64)
    model = campaign.fit_fold(data, "2025-01-01", 1)
    split = campaign.inner_split(history, model.origin, 1)
    times = pd.date_range(split.calibration[0], periods=45 * 24, freq="h")
    hourly = pd.MultiIndex.from_product(
        [times, NEM_REGIONS], names=["hour_start", "region_id"]
    ).to_frame(index=False)
    hourly["calendar_date"] = hourly.hour_start.dt.normalize()
    hourly[Q_COLS] = 1.0
    data.hourly = hourly
    # Isolate the chronological calibration and score-design gates from disk.
    monkeypatch.setattr(
        campaign, "V25Model", lambda p, issue, **kw: SimpleNamespace(last=issue - campaign.DAY)
    )
    monkeypatch.setattr(campaign, "ModeBDrivers", lambda *a: None)
    monkeypatch.setattr(
        campaign,
        "_ensemble",
        lambda *a, **k: (SimpleNamespace(hours=np.ones((5, 45, 24, 12, 5))), {}),
    )
    cal = campaign.calibrate_fold(data, model, n_paths=5)
    assert cal.fit_days == 45 and cal.design["paths"] == 5
    fold = SimpleNamespace(
        origin=model.origin, lead_days=1, mode="B", test_start="2025-01-02", test_end="2025-01-09"
    )
    for settings in (
        {"n_paths": 50},
        {"seed": 400},
        {"law": "daily"},
        {"use_dated_fleet_scaling": False},
    ):
        with pytest.raises(ValueError, match="mismatched calibration ensemble"):
            campaign.evaluate_fold(
                data,
                fold,
                routes=("B1_v25",),
                model=model,
                calibrators={"B1_v25": cal},
                **{"n_paths": 5, **settings}
            )
    data.source_sha256 = "b" * 64
    with pytest.raises(ValueError, match="source snapshot"):
        campaign.calibrate_fold(data, model)


def _scores(loss):
    events = dict(hits=9, misses=1, false_alarms=1, observed=10, expected=10.0, days=90, brier=0.02)
    return dict(
        n=100,
        days=90,
        evening=loss,
        tightest=loss,
        solar=100.0,
        q_neg50=100.0,
        q_neg15=100.0,
        q_0=100.0,
        lgc=100.0,
        boundary=100.0,
        raw=dict(crps=100.0, coverage80=0.8),
        calibrated=dict(coverage80=0.8),
        events={w: events.copy() for w in campaign.WINDOWS},
    )


def _folds(loss=95.0):
    return [
        dict(
            quarter="FY26Q" + str(k),
            lead=90,
            diagnostic=False,
            mode="B",
            basis="v2_corrected",
            margin_mode="algebraic",
            scores={
                name: {r: _scores(v) for r in NEM_REGIONS}
                for name, v in [("B1_v25", 100.0), ("B2_hybrid_B3", loss)]
            },
        )
        for k in [2, 3, 4]
    ]


@pytest.mark.parametrize(
    "key", ["q_neg50", "q_neg15", "q_0", "solar", "lgc", "boundary", "evening", "tightest", "crps"]
)
def test_promotion_individual_guard_veto(key):
    folds = _folds(80.0)
    for f in folds:
        score = f["scores"]["B2_hybrid_B3"]["NSW1"]
        (score["raw"] if key == "crps" else score)[key] = 102.001
    result = promotion.promote_v25(folds, "B2_hybrid_B3")
    assert not result["decisions"][0]["accepted"]
    assert not result["decisions"][0]["comparisons"]["B1_v25"]["guards"][key]
    assert result["decisions"][1]["accepted"] and not result["promoted"]


def test_promotion_strict_effect_paired_upper_and_raw_coverage(tmp_path):
    def eligible(folds):
        return promotion.promote_v25(folds, "B2_hybrid_B3")["decisions"][0]

    assert not eligible(_folds(99.0))["point_eligible"]
    folds = _folds()
    folds[0]["scores"]["B2_hybrid_B3"]["NSW1"] = _scores(101.0)
    assert not eligible(folds)["comparisons"]["B1_v25"]["guards"]["upper"]
    folds = _folds()
    for f in folds:
        f["scores"]["B2_hybrid_B3"]["NSW1"]["raw"]["coverage80"] = 0.6
    d = eligible(folds)
    assert d["point_eligible"] and not d["coverage_in_range"] and not d["accepted"]
    path = tmp_path / "gates.json"
    promotion.promote_v25(folds, "B2_hybrid_B3", output_path=path)
    assert json.loads(path.read_text())["research_only"]
    with pytest.raises(ValueError):
        eligible(folds[:2])


def test_v1_guard_and_checksum(model, tmp_path):
    for root in (promotion.D, promotion.E, promotion.REPO_ROOT / "reports" / "bidstack_v1"):
        with pytest.raises(PermissionError):
            promotion.guard_v25_path(root / "unused")
        with pytest.raises(PermissionError):
            promotion.save_v25_bundle(model, root=root)
        with pytest.raises(PermissionError):
            promotion.promote_v25([], "B1_v25", output_path=root / "unused.json")
    digest = promotion.save_v25_bundle(model, root=tmp_path)
    adapter = promotion.load_v25_bundle(digest, root=tmp_path)
    assert isinstance(adapter, V25Predictor) and digest in adapter.model_id
    path = tmp_path / (digest + ".joblib")
    path.write_bytes(path.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        promotion.load_v25_bundle(digest, root=tmp_path)


def _draws(pack, n, seed):
    d = Draws.__new__(Draws)
    d.n, d.d, d.seed = n, 6, seed
    d.days = pd.date_range("2027-01-01", periods=d.d, tz="Etc/GMT-10")
    d.dates = d.days.strftime("%Y-%m-%d").tolist()
    d.slot_starts = d.days.repeat(48) + pd.to_timedelta(
        np.tile(np.arange(48) * 30, d.d), unit="min"
    )
    d.sampled, d.mismatches = [d.dates] * n, [0] * n
    d.sources = {"synthetic": "test"}
    d._base_units = _fleet()
    d._set_units(pack)
    d.base_loss = np.full(6, 0.04)
    d.loss = d.base_loss
    d.bounds = np.broadcast_to(
        np.array([-100.0, 150.0])[None, None, :, None], (d.d, 2, 2, 6)
    ).copy()
    d._evening_limits, d._network_schedules = {}, {}
    d.demand = np.full((n, d.d, 24, 5), 140.0)
    d.temperature = np.full_like(d.demand, 24.0)
    d.wind = np.full_like(d.demand, 0.35)
    d.solar = np.broadcast_to(np.linspace(0.1, 0.9, 24)[None, None, :, None], d.demand.shape)
    return d


def test_fitted_engine_adapter_shares_kernel_and_all_32_subsets(model, tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "Draws", _draws)
    monkeypatch.setattr(shapley, "Draws", _draws)
    monkeypatch.setattr(engine, "_sources", lambda: {"synthetic": "test"})
    routes = dict(
        NSW1="B2_hybrid_B3", QLD1="B1_v25", VIC1="B2_hybrid", SA1="B1_v25", TAS1="C1_structural"
    )
    key = promotion.save_v25_bundle(model, routes, root=tmp_path / "models")
    predictor = promotion.load_v25_bundle(key, root=tmp_path / "models")
    base = as_v2(load_pack())
    data = base.model_dump()
    data["fuel"].update(lgc_aud_mwh=25.0, gas_aud_gj=20.0)
    data["weather"]["demand_factor"] = 1.1
    scenario = parse_pack(data)
    draws = _draws(scenario, 2, 42)
    x = ScenarioInputs(draws, scenario)
    fleet = engine.Fleet(x, scenario, predictor, include_lp_dispatch=False)
    frame = inputs(draws.entities, draws.days.tz_localize(None), scenario)
    frame["maxavail_mw"] = np.repeat(x.daily_mw[0, :, None, :], 5, axis=1).ravel()
    net = x.requirement[0].copy()
    for e in np.flatnonzero(draws.vre):
        net[..., draws.reg[e]] -= (
            x.daily_mw[0, :, None, e] * x.cf[draws.fuels[e]][0, :, :, draws.reg[e]]
        )
    block_net = np.stack(
        [net[:, a:b].mean(1) for a, b in [(0, 12), (12, 18), (18, 32), (32, 42), (42, 48)]], axis=1
    )
    frame["net_load_mw"] = block_net[:, :, draws.reg].ravel()
    path = evaluate_path(model, frame, routes, seed=42, pack=scenario)
    np.testing.assert_array_equal(path.slots, fleet.path(0, "hh", vre_supply_mode="submitted"))
    screened = evaluate_slots_from_blocks(path.slots, vre_mask=draws.vre, cf=fleet._vre_cf(0))
    np.testing.assert_array_equal(screened, fleet.path(0, "hh"))
    for grid in ("hour", "block", "evening", "hh"):
        z = reconcile_entity_to_regional(screened, draws.reg, segments=grid)
        np.testing.assert_array_equal(z, fleet.regional(grid, range(12))[0])
    totals = fleet.vre_regime_totals()
    assert len(totals) == 9
    for name, (numerator, denominator) in totals.items():
        np.testing.assert_allclose(
            list(fleet.trained.shares[name].values()),
            weighted_regime_shares(numerator, denominator),
        )
    runner = engine.QuarterlyForecastEngine(tmp_path / "runs")
    options = dict(seed=42, n_paths=2, predictor=predictor, include_lp_dispatch=False)
    manifest = runner.run_v25(scenario, **options)
    result = engine.read_manifest(manifest)
    assert result["solver"] is None and result["coupled_lp"] is None
    assert result["margin_mode"] == "algebraic"
    assert all(x is not None for x in result["mean_lgc_pegged_mw"])
    assert runner.replay_run(manifest, predictor=predictor) == manifest
    attr = shapley.exact_shapley(base, scenario, **options)
    assert attr["subset_count"] == 32 and not attr["lp_dispatch_enabled"]
    for metric in ("mean_depth_mw", "tight_days"):
        assert attr[metric]["max_error"] < 1e-9
        np.testing.assert_array_equal(attr[metric]["contributions"]["nos_limits"], 0)
    np.testing.assert_allclose(
        attr["mean_depth_mw"]["scenario"], result["mean_depth_mw"], atol=1e-9
    )


def test_analogue_centre_for_oof_is_independent_of_sampled_donor(model, frame):
    left = model.predict(frame, "B2_hybrid", seed=1, analogue_mean=True)
    right = model.predict(frame, "B2_hybrid", seed=13, analogue_mean=True)
    assert left.metadata["conditional_centre"]
    pd.testing.assert_frame_equal(left.df, right.df, check_exact=True)
    assert not left.metadata["donors"].donor_date.equals(right.metadata["donors"].donor_date)
    assert not left.df.q_300.equals(model.predict(frame, "B2_hybrid", seed=1).df.q_300)


def test_profile_variation_respects_known_physical_limit():
    z = np.full((2, 5, 1, 12), 80.0)
    profiles = np.ones((1, 1, 36, 11))
    cap = np.ones((1, 1, 36))
    cap[:, :, 24:26] = [0.1, 3.0]
    slots = cap_aware_lift(z, profiles, [0, 0], capacity_profiles=cap, physical_mw=90.0)
    assert slots[..., 11].max() <= 90.0 and slots[0, 30, 0, 11] < 80.0
    np.testing.assert_allclose(evaluate_slots_from_blocks(slots, segments="block"), z, atol=1e-10)
    with pytest.raises(ValueError, match="physical"):
        cap_aware_lift(z, profiles, [0, 0], capacity_profiles=cap, physical_mw=79.0)


def test_sampling_control_uses_identical_enumerated_atoms(history):
    days = pd.date_range("2025-01-02", periods=8)
    plan = campaign.path_plan(history, days, "2025-01-01", law="enumerated")
    # Tag every atom with the selected donor day itself. Resampling those
    # tags must exactly reconstruct the independently materialized plan.
    ids = plan.donor.to_numpy().reshape(35, len(days))
    panel = campaign._Panel(ids, ids, ids, ids)
    resampled = campaign._resample_enumeration(
        panel, plan, history, days, "2025-01-01", 472, (5, 50, 200)
    )
    sampled = campaign.path_plan(history, days, "2025-01-01", law="daily", n_paths=200)
    np.testing.assert_array_equal(resampled.hours.ravel(), sampled.donor.to_numpy())
    original = campaign.path_plan(history, days, "2025-01-01", law="daily", n_paths=5)
    pd.testing.assert_frame_equal(sampled.iloc[: len(original)], original)
    rng = np.random.default_rng(472)
    for day in days:
        atom = plan.loc[plan.calendar_date.eq(day), "donor"].to_numpy()
        expected = rng.choice(atom, 5)
        np.testing.assert_array_equal(
            original.loc[original.calendar_date.eq(day), "donor"], expected
        )


def test_residual_pair_reports_signed_mw_delta():
    folds = _folds()
    for fold in folds:
        fold["scores"] = {
            "C1_structural": {r: _scores(600.0) for r in NEM_REGIONS},
            "C1_residual": {r: _scores(650.0) for r in NEM_REGIONS},
        }
    result = campaign.residual_comparison(folds)
    assert len(result) == 15 and result.delta_mw.eq(50).all()
    folds[0]["scores"].pop("C1_residual")
    with pytest.raises(ValueError, match="paired"):
        campaign.residual_comparison(folds)


def test_vre_label_embargo_and_complete_active_grid(history, model):
    actual = history[history.calendar_date.eq("2024-05-01")].copy()
    oof = _labels(actual)
    oof[R] = 0.2
    with pytest.raises(ValueError, match="unreleased"):
        fit_error_library(actual, oof, outer_origin="2024-06-01")
    with pytest.raises(ValueError, match="incomplete"):
        fit_error_library(actual.iloc[1:], oof.iloc[1:], outer_origin="2024-07-02")
    with pytest.raises(ValueError, match="late actual"):
        fit_error_library(actual.assign(received_at="2024-07-02"), oof, outer_origin="2024-07-02")
    oof.iloc[0, oof.columns.get_loc("inner_origin")] -= pd.Timedelta(hours=1)
    with pytest.raises(ValueError, match="mixed OOF"):
        validate_oof(oof, "2024-07-02")


def test_fitted_shape_and_reference_caches_do_not_affect_identity(history, frame, tmp_path):
    model = V25Model(history, "2025-01-01", lead_days=1)
    first = promotion.save_v25_bundle(model, root=tmp_path)
    prior = evaluate_path(model, frame, "B1_v25")
    other = evaluate_path(model, frame.assign(net_load_mw=999.0), "B1_v25")
    assert not np.array_equal(prior.slots, other.slots)
    evaluated = evaluate_path(model, frame, "B1_v25")
    np.testing.assert_array_equal(prior.slots, evaluated.slots)
    assert first == promotion.save_v25_bundle(model, root=tmp_path)
