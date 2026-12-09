import numpy as np
import pandas as pd
import pytest

from nemic.attribution.bands import notional_mask
from nemic.attribution.chapters.ch03_anatomy import cash_change
from nemic.attribution.chapters.ch10_quarter import scenario_grid


@pytest.mark.parametrize(
    "direction, expected", [("TASVIC", [True, False]), ("VICTAS", [True, False]), ("VICNSW", [False, False])]
)
def test_regulation_starts_with_first_july_delivery(direction, expected):
    ends = pd.to_datetime(["2026-07-01 00:00", "2026-07-01 00:05"])
    assert notional_mask(ends, direction).tolist() == expected


def test_frequency_shift_exhausts_the_donors_but_preserves_other_blocks():
    # Gas and cap have different payoffs; preserve their relative frequencies when the target saturates.
    frame = pd.DataFrame(
        [
            ("all", None, np.nan, np.nan, np.nan),
            ("evening", "gas", 0.50, 12.0, 0.0),
            ("evening", "cap", 0.25, 0.0, 24.0),
            ("evening", "hydro", 0.25, 8.0, 0.0),
            ("midday", "coal", 1.0, 3.0, 0.0),
        ],
        columns=[
            "block",
            "dest_tech",
            "historical_frequency",
            "mean_energy_per_unit_aud",
            "mean_cap_per_unit_aud",
        ],
    ).assign(direction="QLDNSW", season="Q2 autumn", days_in_quarter=91)
    grid = scenario_grid(frame)
    assert grid.max_block_mass_error.max() < 1e-14
    evening = grid.loc[grid.view.eq("NSW gas or cap evening")].set_index("increase")
    assert evening.loc[0, "total"] == pytest.approx(91 * (6 + 6 + 2 + 3))
    assert evening.loc[1, "energy"] == pytest.approx(91 * (8 + 3))
    assert evening.loc[1, "cap"] == pytest.approx(91 * 8)
    # An unobserved midday VRE state must not be introduced by the scenario.
    midday = grid.loc[grid.view.eq("NSW VRE midday")]
    assert (midday.scenario_probability == 0).all()
    np.testing.assert_allclose(midday.total, evening.loc[0, "total"])


def test_cash_bridge_reconciles_when_prior_quarter_never_separated():
    bands = pd.DataFrame(
        [("2025Q4", 24, 0.0, np.nan, np.nan, 2.0), ("2026Q1", 12, 0.5, 4.0, 3.0, 10.0)],
        columns=["quarter", "quarter_intervals", "frequency", "severity", "volume", "cash_aud"],
    ).assign(direction="VICNSW", band="cap", substate="all")
    row = cash_change(bands).iloc[0]
    assert row.change == 8
    assert row.pairing_and_settlement == 2  # Residual: 2 dollars then 4 dollars.
    assert row[
        ["duration", "frequency", "severity", "volume", "pairing_and_settlement"]
    ].sum() == pytest.approx(8)
