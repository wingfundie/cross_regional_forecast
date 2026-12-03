from dataclasses import replace

import pandas as pd
import pytest

from evaluate import HORIZONS, make_features, native_branch, scenario_sets, score_transitions
from extract_dispatch import ABLE, UNABLE
from replay_case import SWAMP, Gate


def test_physical_gate_uses_directional_headroom_and_all_statuses():
    negative = Gate(-80, -90, 594, 1, 0, 0)
    assert negative.offsets() == (SWAMP, 50)
    positive = replace(negative, flow=500, previous_target=510)
    assert positive.offsets() == (SWAMP, -594)
    for disabled in [
        replace(negative, flow=-50),
        replace(negative, previous_target=-50),
        replace(negative, frequency_controller=0),
        replace(negative, tas_50hz=1),
        replace(negative, reduced_voltage_mode=1),
        replace(positive, flow=594),
    ]:
        assert disabled.offsets() == (0.0001, SWAMP)


def test_exact_offer_headroom_boundary_can_allow_both_native_branches():
    gate = Gate(593.5, 590, 594, 1, 0, 0)
    assert gate.offsets() == (0.0001, -594)


def test_branch_truth_requires_two_present_equations_and_one_active():
    rhs = pd.DataFrame({ABLE: [-9000, 100, 100, -9400, None], UNABLE: [600, -9300, 500, -9600, 300]})
    branch = native_branch(rhs)
    assert branch.iloc[:2].tolist() == [0, 1]
    assert branch.iloc[2:].isna().all()


@pytest.mark.parametrize("horizon", HORIZONS)
def test_features_ignore_new_observations_after_maturity_cutoff(horizon):
    minutes = pd.date_range("2025-01-01", "2025-05-01", freq="5min")
    y = pd.Series(0.0, index=minutes)
    offset = pd.Timedelta(days=horizon + 1)
    mature = minutes[-1] - offset
    original = make_features(y, horizon).iloc[-1]
    y.loc[y.index > mature] = 1
    assert make_features(y, horizon).iloc[-1].equals(original)
    y.loc[mature] = 1
    later = make_features(y, horizon).iloc[-1]
    assert later["origin_persistence"] == 1
    expected_weekly = float((6 - horizon) % 7 == 0)
    assert later["same_week_slot"] == expected_weekly


def test_transition_matching_uses_time_direction_and_distinct_events():
    index = pd.date_range("2026-06-01", periods=8, freq="5min")
    actual = pd.Series([0, 0, 1, 1, 0, 0, 1, 1], index=index)
    predicted = pd.Series([0, 0, 0, 1, 1, 0, 0, 0], index=index)
    exact = score_transitions(actual, predicted, 0)
    tolerant = score_transitions(actual, predicted, 5)
    assert exact["matched_transitions"] == 0
    assert tolerant["matched_transitions"] == 2
    assert tolerant["median_signed_timing_error_minutes"] == 5


def test_scenarios_keep_both_plausible_branches_without_averaging():
    able, unable = scenario_sets(pd.Series([0.05, 0.4, 0.95]), 0.2)
    assert able.tolist() == [False, True, True]
    assert unable.tolist() == [True, True, False]
