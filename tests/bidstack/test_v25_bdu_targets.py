"""Stage 0B synthetic checks. No network, training or publication in ordinary CI."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bidstack.config import CONFIG_DIR, DATA_DIR, EXECUTION_DIR, REPO_ROOT
from bidstack.contracts.roster import build_dated_registry, dated_fleet, origin_active_fleet_capacity
from bidstack.ingest.compact_d import process_compact_d_month
from bidstack.ingest.dudetail_mlf import CORRECTED, LEGACY, attach_loss_factors, normalize_dudetailsummary
from bidstack.ingest.stage_a_v25_rebuild import (
    DATA, EVAL, STAGE, _clip_runs, _direct_knots, _inventory, _safe, clip_calendar,
    compare_targets, legacy_coupled_margin,
)
from bidstack.ingest.transform import (
    BAND_COLS, KNOT_COLS, PRICE_COLS, compute_interval_load_rrn_curves, compute_interval_rrn_curves,
)


def _registration(**changes):
    row = dict(DUID="QPSFB2", REGIONID="NSW1", DISPATCHTYPE="BIDIRECTIONAL",
               START_DATE="2026-01-20", END_DATE="2999/12/31 00:00:00",
               TRANSMISSIONLOSSFACTOR=1.019, SECONDARY_TLF=0.9176, DISTRIBUTIONLOSSFACTOR=0.9993)
    return {**row, **changes}


def _ladder(prices, mw, capacity, **values):
    return dict(**dict(zip(PRICE_COLS, prices + [9999.] * (10 - len(prices)))),
                **dict(zip(BAND_COLS, mw + [0.] * (10 - len(mw)))),
                MAXAVAIL=capacity, **values)


def _attach(raw, basis):
    dud = normalize_dudetailsummary(pd.DataFrame([raw]), loss_factor_basis=basis)
    bids = pd.DataFrame({"DUID": ["QPSFB2"] * 2, "interval_start": ["2026-05-07 16:25"] * 2,
                         "DIRECTION": ["GEN", "LOAD"]})
    return attach_loss_factors(bids, dud, loss_factor_basis=basis)


def test_qpsfb2_crosses_q300_in_generation_only_and_preserves_volume():
    old, new = (_attach(_registration(), b) for b in (LEGACY, CORRECTED))
    assert 290 / old.effective_lf.iloc[0] == pytest.approx(284.79, abs=0.01)
    assert 290 / new.effective_lf.iloc[0] == pytest.approx(316.26, abs=0.01)
    assert old.effective_lf.iloc[0] == new.effective_lf.iloc[1] == 1.019 * 0.9993
    assert old.effective_lf.iloc[1] == new.effective_lf.iloc[0] == 0.9176 * 0.9993
    assert new.lf_source.tolist() == ["SECONDARY_TLF", "TLF"]
    assert new.secondary_tlf.tolist() == [0.9176] * 2
    curves = compute_interval_rrn_curves(pd.DataFrame([
        _ladder([290], [30], 27, effective_lf=frame.effective_lf.iloc[0]) for frame in (old, new)]))
    assert curves.q_300.tolist() == [27, 0]
    assert curves.offered_mw.tolist() == [27, 27]
    assert curves.q_1000.tolist() == [27, 27]


@pytest.mark.parametrize("secondary", [None, "", "  ", pd.NA, "absent_column"])
def test_missing_secondary_is_a_gen_only_fallback(secondary):
    raw = _registration(SECONDARY_TLF=secondary)
    if isinstance(secondary, str) and secondary == "absent_column":
        raw.pop("SECONDARY_TLF")
    result = _attach(raw, CORRECTED)
    assert result.effective_lf.eq(1.019 * .9993).all()
    assert result.lf_fallback_reason.tolist() == ["missing_secondary_tlf", ""]
    assert result.lf_source.tolist() == ["TLF", "TLF"]


def test_equal_factors_and_non_bdu_do_not_change_gen():
    for row in (_registration(SECONDARY_TLF=1.019), _registration(DISPATCHTYPE="GENERATOR")):
        result = _attach(row, CORRECTED)
        assert result.effective_lf.eq(1.019 * 0.9993).all()
        assert result.lf_fallback_reason.eq("").all()
    assert _attach(_registration(DISPATCHTYPE="GENERATOR"), CORRECTED).lf_source.eq("TLF").all()


@pytest.mark.parametrize("name", ["TRANSMISSIONLOSSFACTOR", "DISTRIBUTIONLOSSFACTOR", "SECONDARY_TLF"])
@pytest.mark.parametrize("bad", ["malformed", "nan", np.nan, np.inf, -np.inf, -1.0, 0.0])
def test_corruption_is_never_a_missing_factor(name, bad):
    with pytest.raises(ValueError, match=name):
        _attach(_registration(**{name: bad}), CORRECTED)


def test_basis_and_registration_ambiguity_fail_closed():
    raw = pd.DataFrame([_registration()])
    with pytest.raises(ValueError, match="loss_factor_basis"):
        normalize_dudetailsummary(raw, loss_factor_basis="typo")
    with pytest.raises(ValueError, match="provenance"):
        attach_loss_factors(pd.DataFrame(), normalize_dudetailsummary(raw), loss_factor_basis=CORRECTED)
    with pytest.raises(ValueError, match="overlapping"):
        normalize_dudetailsummary(pd.DataFrame([_registration(), _registration(
            START_DATE="2026-02-01", SECONDARY_TLF=1.02)]), loss_factor_basis=CORRECTED)


def test_load_willingness_merit_order_ties_positive_prices_and_lf():
    bids = pd.DataFrame([_ladder([0, 80, 160, 80, -80], [40, 10, 20, 10, 90], 35,
                                 effective_lf=.8, DIRECTION="LOAD")], index=[42])
    willing = compute_interval_load_rrn_curves(bids)
    assert willing.index.tolist() == [42]
    assert willing.loc[42, ["q_neg100", "q_0", "q_100", "q_150", "q_300"]].tolist() == [35, 35, 35, 20, 0]
    assert (np.diff(willing[list(KNOT_COLS)], axis=1) <= 0).all()
    assert compute_interval_rrn_curves(bids).loc[42, "q_neg100"] == 35
    with pytest.raises(ValueError, match="consumption"):
        compute_interval_rrn_curves(bids, loss_factor_basis=CORRECTED)
    with pytest.raises(ValueError, match="LOAD"):
        compute_interval_load_rrn_curves(bids.assign(DIRECTION="GEN"))


@pytest.mark.parametrize("side", ["GEN", "LOAD"])
def test_direct_run_replay_matches_capped_ladders_at_all_knots(side):
    rng = np.random.default_rng(419)
    price = rng.choice([-120., -100., 0., 50., 100., 150., 300., 1000., 1300.], size=(250, 10))
    volume = rng.integers(0, 50, size=(250, 11)).astype(float)
    factors = rng.choice([1., 1.019 * .9993, .9176 * .9993], size=len(price))
    bids = pd.DataFrame(price, columns=PRICE_COLS).assign(DIRECTION=side, effective_lf=factors)
    bids[["MAXAVAIL", *BAND_COLS]] = volume
    production = (compute_interval_rrn_curves(bids, loss_factor_basis=CORRECTED)
                  if side == "GEN" else compute_interval_load_rrn_curves(bids))
    independent = _direct_knots(price, factors, volume, side)
    np.testing.assert_array_equal(independent, production[list(KNOT_COLS)].to_numpy())


def _roster(*duids):
    r = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    return r.loc[r.DUID.isin(duids)].reset_index(drop=True)


def test_native_switch_and_two_sided_energy_replay():
    rows = [_registration(END_DATE="2026-06-01 15:30", SECONDARY_TLF=1.0),
            _registration(START_DATE="2026-06-01 15:30", SECONDARY_TLF=.9)]
    dud = normalize_dudetailsummary(pd.DataFrame(rows).assign(
        TRANSMISSIONLOSSFACTOR=1., DISTRIBUTIONLOSSFACTOR=1.), loss_factor_basis=CORRECTED)
    day, per = [], []
    for direction, price in (("GEN", 290.), ("LOAD", 100.)):
        key = dict(DUID="QPSFB2", DIRECTION=direction, BIDTYPE="ENERGY",
                   SETTLEMENTDATE=pd.Timestamp("2026-06-01"))
        ladder = _ladder([price], [12.], 12.)
        day.append({**key, **{c: ladder[c] for c in PRICE_COLS}})
        for end in pd.date_range("2026-06-01 15:05", periods=12, freq="5min"):
            per.append({**key, "INTERVAL_DATETIME": end,
                        **{c: ladder[c] for c in ("MAXAVAIL", *BAND_COLS)}})
    lgc = pd.DataFrame({"calendar_date": [pd.Timestamp("2026-06-01")], "lgc_spot_interp": [5.]})
    result = process_compact_d_month(pd.DataFrame(day), pd.DataFrame(per), dud, _roster("QPSFB2"),
                                     lgc, keep_10band_flagship=False, loss_factor_basis=CORRECTED)
    assert result.entity_evening_hh_gen.q_300_u16.tolist() == [24, 0]
    assert result.entity_hourly_gen.q_300_u16.tolist() == [12]
    assert result.load_hourly.q_100.tolist() == [12]
    assert result.load_hourly.q_150.tolist() == [0]
    assert result.audit["bdu"]["paired_rows"] == 12
    assert result.audit["bdu"]["crossing_rows"] == 0
    assert result.bdu_changes.interval_count.sum() == 24
    assert result.unit_daily_activity.peak_offered_mw.tolist() == [12]


def test_yabulu_two_units_three_controllers_and_independent_masks():
    r = _roster("YABULU", "YABULU2", "KIDSPHG1", "KIDSPHG2")
    dates = ["2023-10-09", "2023-10-10", "2025-10-28", "2025-10-29", "2025-11-18"]
    actual = dated_fleet("2025-10-01", dates, r, reconciliation=True)
    forecast = dated_fleet("2025-10-01", dates, r)
    y = actual[actual.station == "YABULU"]
    expected = ["SOUTHHYD", "QPMENGY", "QPMENGY", "RATCHTOW", "RATCHTOW"]
    for uid, mw in (("YABULU", 160.), ("YABULU2", 82.)):
        part = y[y.DUID == uid]
        assert part.participant_id.tolist() == expected
        assert part.registered_mw.eq(mw).all()
        assert part.reporting_entity.nunique() == 1
        assert part.model_entity.nunique() == 3
    assert y.groupby("delivery_date").registered_mw.sum().eq(242.).all()
    assert "RATCHTOW" not in set(forecast.participant_id)
    assert set(forecast.DUID) == {"YABULU", "YABULU2"}
    assert len(actual[actual.station == "KIDSPHES"]) == 2


def test_announcement_delivery_exit_receipt_and_late_revision_are_independent():
    r = _roster("KIDSPHG1").assign(known_at="2025-10-01", received_at="2025-10-10",
                                   valid_to="2025-12-10")
    dates = ["2025-11-17", "2025-11-18", "2025-12-09", "2025-12-10"]
    assert dated_fleet("2025-10-05", dates, r).empty
    assert dated_fleet("2025-10-11", dates, r).delivery_date.tolist() == list(pd.to_datetime(dates[1:3]))
    r["known_at"] = pd.NaT
    assert dated_fleet("2025-12-01", dates, r).empty
    assert len(dated_fleet("2025-12-01", dates, r, reconciliation=True)) == 2


def test_qld_entity_mask_delta_distinguishes_controller_and_physical_entry():
    days = pd.date_range("2025-10-01", "2025-12-31")
    def entities(reconciliation):
        fleet = dated_fleet("2025-09-30", days, reconciliation=reconciliation)
        qld = fleet[fleet.region_id.eq("QLD1")]
        return set(zip(qld.delivery_date, qld.model_entity))
    origin, actual = entities(False), entities(True)
    assert (len(origin), len(actual), len(origin - actual), len(actual - origin)) == (1748, 1792, 64, 108)
    assert {name for _, name in origin - actual} == {"QLD1__YABULU__QPMENGY"}
    assert sum(name == "QLD1__KIDSPHES" for _, name in actual - origin) == 44
    assert sum(name == "QLD1__YABULU__RATCHTOW" for _, name in actual - origin) == 64


def test_kidston_zero_history_future_activity_and_dated_commissioning():
    r = _roster("KIDSPHG1", "KIDSPHG2")
    history = pd.DataFrame(dict(DUID=["KIDSPHG1", "KIDSPHG2", "KIDSPHG1"],
                                calendar_date=["2025-11-20", "2025-11-20", "2025-12-01"],
                                offered_mw=[0., 0., 126.]))
    dates = ["2025-12-01", "2025-12-02"]
    cold = origin_active_fleet_capacity("2025-12-01", dates, r, history=history)
    assert cold.registered_mw.eq(252.).all()
    assert cold.active_mw.eq(0.).all()
    assert cold.unsupported_mw.eq(252.).all()
    assert cold.cold_start_units.eq(2).all()
    assert cold.unknown_history_units.eq(0).all()
    prior = pd.DataFrame(dict(DUID=["KIDSPHG1", "KIDSPHG2"], known_at=["2025-11-30", "2025-12-02"],
                              valid_from="2025-12-02", valid_to="2025-12-08", active_mw=[25., 126.]))
    ramp = origin_active_fleet_capacity("2025-12-01", dates, r, history=history, commissioning_priors=prior)
    assert ramp.active_mw.tolist() == [0., 25.]
    with pytest.raises(ValueError, match="outside registered"):
        origin_active_fleet_capacity("2025-12-01", dates, r, history=history,
                                     commissioning_priors=prior.assign(active_mw=127.))


def test_capbes1_one_physical_capacity_and_distinct_batteries_in_a_mixed_pool():
    r = _roster("CAPBES1G", "CAPBES1")
    actual = dated_fleet("2024-10-05", ["2024-09-11", "2024-09-12", "2024-10-02"], r)
    assert actual.DUID.tolist() == ["CAPBES1G", "CAPBES1", "CAPBES1"]
    assert actual.registered_mw.tolist() == [125., 125., 125.]
    assert actual.physical_unit_id.nunique() == 1
    pool = _roster("CAPBES1G", "CAPBES1", "BHB1")
    result = origin_active_fleet_capacity("2024-09-20", ["2024-09-28"], pool,
        history=pd.DataFrame(dict(DUID=["CAPBES1G"], calendar_date=["2024-09-02"], offered_mw=[84.])))
    assert result.registered_mw.tolist() == [191.]
    assert result.active_mw.tolist() == [84.]
    assert result.participant_id.isna().all()
    assert result.controller_count.tolist() == [2]


def test_tas_extensions_are_distinct_and_do_not_rename_earlier_entities():
    r = _roster("CAPBES1").assign(region_id="TAS1", station="FUTURE", reporting_bucket="TAS1_Wind")
    rows = [r.assign(DUID=f"NEW{i}", fuel=fuel, model_entity="TAS1__POOL_wind")
            for i, fuel in enumerate(("wind", "solar", "battery"))]
    updated = build_dated_registry(pd.concat(rows, ignore_index=True))
    assert updated.reporting_bucket.tolist() == ["TAS1_Wind", "TAS1_Solar", "TAS1_BESS"]
    assert updated.model_entity.tolist() == ["TAS1__POOL_wind", "TAS1__POOL_solar", "TAS1__POOL_battery"]
    assert updated.is_vre_pool.tolist() == [True, True, False]
    assert "ERB02" not in set(build_dated_registry().DUID)


def test_calendar_clips_all_four_july_hours_and_truncates_runs():
    hours = pd.DataFrame({"hour_start": pd.date_range("2026-06-30 23:00", periods=5, freq="h")})
    assert clip_calendar(hours, "hour_start").hour_start.tolist() == [pd.Timestamp("2026-06-30 23:00")]
    runs = pd.DataFrame({"interval_start": pd.to_datetime(["2026-06-30 23:55", "2026-07-01 00:00"]),
                         "interval_count": [49, 48]})
    assert _clip_runs(runs, pd.Timestamp("2026-07-01")).interval_count.tolist() == [1]
    with pytest.raises(ValueError, match="precedes"):
        clip_calendar(hours, "hour_start", evaluation=True)
    assert STAGE.parent == EVAL.parent == DATA and STAGE != EVAL


def test_v1_is_read_only_and_cannot_be_a_target():
    before = _inventory()
    for path in (DATA_DIR / "blocks.parquet", EXECUTION_DIR / "stage_a_freeze.json",
                 REPO_ROOT / "reports/bidstack_v1", CONFIG_DIR / "v2_4_locked.json",
                 DATA / ".." / "bidstack_v1" / "new.parquet"):
        with pytest.raises(ValueError, match="Unsafe"):
            _safe(path)
    assert _inventory() == before


def test_frozen_greedy_screen_mandatory_flows_zero_and_losses():
    # No discretionary transfers. QNI forward flow is mandatory, reverse on row 2.
    lo = np.zeros((3, 6))
    lo[:, 0] = [100., -100., 0.]
    supply = np.array([[100., 0., 0., 0., 0.], [0., 100., 0., 0., 0.], [0., 0., 0., 0., 0.]])
    demand = np.array([[0., 95., 0., 0., 0.], [80., 0., 0., 0., 0.], [1e-8, 2e-7, 0., 0., 0.]])
    result = legacy_coupled_margin(supply, demand, lo, lo, [.1] * 6)
    np.testing.assert_allclose(result[:, :2], [[0., -5.], [10., 0.], [0., -2e-7]], rtol=0, atol=1e-10)
    # Optional transfers close a deficit without generating surplus in the importing region.
    limit = np.zeros(6)
    limit[0] = 200.
    result = legacy_coupled_margin(supply[:1], demand[:1] * .9, 0., limit, [.1] * 6)
    np.testing.assert_allclose(result[0], [5., 0., 0., 0., 0.], rtol=0, atol=1e-10)


def test_paired_migration_rejects_anti_joins_and_non_bdu_drift():
    old = pd.DataFrame(dict(calendar_date=pd.to_datetime(["2026-02-01"] * 2), region_id="NSW1",
                            model_entity=["NSW1__POOL_battery", "NSW1__POOL_wind"], fuel=["battery", "wind"],
                            block_id="B4_evening_peak", **{k: [12., 5.] for k in KNOT_COLS}))
    new = old.copy()
    new.loc[0, "q_300"] = 2.5
    paired = compare_targets(old, new.iloc[::-1], "blocks")
    assert paired["non_bdu_max_abs_mw"] == 0.
    q = paired["migration"]["FY26Q3"]["NSW1"]["knots"]["300"]
    assert q["absolute_sum_mw"] == 9.5 and q["signed_sum_mw"] == -9.5 and q["changed_cells"] == 1
    with pytest.raises(ValueError, match="Unpaired"):
        compare_targets(old, new.iloc[:1], "blocks")
    with pytest.raises(ValueError, match="duplicate"):
        compare_targets(old, pd.concat([new, new]), "blocks")
    with pytest.raises(ValueError, match="across zero"):
        compare_targets(old, new.assign(q_0=[10., 5.]), "blocks")
    new.loc[1, "q_300"] -= 1e-12
    with pytest.raises(ValueError, match="Non-BDU"):
        compare_targets(old, new, "blocks")


def test_active_history_respects_origins_receipts_and_unknowns():
    units = _roster("YABULU", "YABULU2")
    h = pd.DataFrame(dict(DUID=["YABULU", "YABULU2", "YABULU"],
                          calendar_date=["2025-10-01", "2025-10-02", "2025-10-04"],
                          received_at=["2025-10-02", "2025-10-05", "2025-10-04"],
                          offered_mw=[110., 70., 150.]))
    baseline = origin_active_fleet_capacity("2025-10-04", "2025-11-01", units, history=h)
    assert baseline.unknown_history_units.item() == 1 and baseline.active_mw.item() == 110.
    assert baseline.registered_mw.item() == 242. and baseline.unsupported_mw.item() == 82.
    h.loc[1:, "offered_mw"] = 0.
    replay = origin_active_fleet_capacity("2025-10-04", "2025-11-01", units, history=h)
    pd.testing.assert_frame_equal(baseline, replay, check_exact=True)
