import pandas as pd
import pytest

from nemic.attribution.common import HEDGE_CASES
from nemic.attribution.stack import CAP_TIER_COST, marginal_stack


def nsw_evening(demand_mw):
    return pd.DataFrame([{
        "region": "NSW", "stack_demand_mw": demand_mw,
        "avail_wind": 60.0, "avail_solar": 40.0, "avail_other": 0.0, "avail_brown_coal": 0.0,
        "avail_black_coal": 600.0, "avail_hydro": 100.0, "avail_gas": 400.0, "avail_liquid": 50.0,
        "cost_vre": -10.0, "cost_coal": 80.0, "cost_hydro": 108.0, "cost_gas": 120.0,
    }])


@pytest.mark.parametrize("case, tech, cost, margin", [
    ("full", "gas", 120.0, 1200.0 - 1050.0),
    ("base", "gas", 120.0, 100 + 600 + 0.75 * 500 - 1050.0),
    ("low", "cap", CAP_TIER_COST, 100 + 600 + 0.60 * 500 - 1050.0),
])
def test_unhedged_peakers_move_the_marginal_unit_into_the_cap_band(case, tech, cost, margin):
    out = marginal_stack(nsw_evening(1050.0), HEDGE_CASES[case][1]).iloc[0]
    assert out.marginal_tech == tech
    assert out.marginal_cost == pytest.approx(cost)
    assert out.margin_300_mw == pytest.approx(margin)


def test_coal_sets_price_when_demand_clears_below_the_peakers():
    out = marginal_stack(nsw_evening(650.0), HEDGE_CASES["low"][1]).iloc[0]
    assert (out.marginal_tech, out.marginal_cost) == ("black coal", 80.0)


def test_shortfall_beyond_all_capacity_is_cap_band():
    out = marginal_stack(nsw_evening(5000.0), HEDGE_CASES["full"][1]).iloc[0]
    assert out.marginal_tech == "cap"
    assert out.margin_300_mw == pytest.approx(1200.0 - 5000.0)
