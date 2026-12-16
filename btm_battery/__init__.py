"""NEM Behind-the-Meter (BTM) Battery Fleet Charge/Discharge Model."""

from btm_battery.types import (
    NEM_REGIONS,
    PRESET_SCENARIOS,
    ScenarioSpec,
    FleetSnapshot,
    ModelOutput,
)

__all__ = [
    "NEM_REGIONS",
    "PRESET_SCENARIOS",
    "ScenarioSpec",
    "FleetSnapshot",
    "ModelOutput",
    "estimate_btm",
    "get_demand_response_curve",
]


def estimate_btm(
    region: str,
    start: str,
    end: str,
    scenario: str | ScenarioSpec = "baseline",
    resolution: str = "30min",
    model: str | None = None,
    include_incremental_dr: bool = False,
    data_dir: str = "data/btm_battery",
):
    """Estimate interval-level BTM battery charge/discharge MW and fleet SoC with sensitivity ranges."""
    from btm_battery.api import estimate_btm as _estimate_btm

    return _estimate_btm(
        region=region,
        start=start,
        end=end,
        scenario=scenario,
        resolution=resolution,
        model=model,
        include_incremental_dr=include_incremental_dr,
        data_dir=data_dir,
    )


def get_demand_response_curve(
    region: str,
    month: str | None = None,
    data_dir: str = "data/btm_battery",
):
    """Return simulator-unified demand-response table E[MW | price, hour, SoC, temp]."""
    from btm_battery.api import get_demand_response_curve as _get_dr

    return _get_dr(region=region, month=month, data_dir=data_dir)
