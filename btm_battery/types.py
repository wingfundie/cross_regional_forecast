from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional
import math
import pandas as pd

NEM_REGIONS = ("NSW1", "QLD1", "VIC1", "SA1", "TAS1")

REGION_LABELS: Dict[str, str] = {
    "NSW1": "New South Wales (incl. ACT)",
    "QLD1": "Queensland",
    "VIC1": "Victoria",
    "SA1": "South Australia",
    "TAS1": "Tasmania",
}


@dataclass(frozen=True)
class ScenarioSpec:
    """Typed scenario overrides for BTM fleet estimation with strict boundary checks."""

    name: str = "baseline"
    capacity_multiplier: float = 1.0
    vpp_share_override: Optional[float] = None
    vpp_share_delta: float = 0.0
    tou_share_override: Optional[float] = None
    price_multiplier: float = 1.0
    price_floor_override: Optional[float] = None
    round_trip_efficiency: float = 0.88
    soc_min: float = 0.10
    soc_max: float = 0.95
    description: str = "Historical central fleet parameters"

    def validate(self) -> None:
        num_fields = {
            "capacity_multiplier": self.capacity_multiplier,
            "vpp_share_delta": self.vpp_share_delta,
            "price_multiplier": self.price_multiplier,
            "round_trip_efficiency": self.round_trip_efficiency,
            "soc_min": self.soc_min,
            "soc_max": self.soc_max,
        }
        for k, v in num_fields.items():
            if not math.isfinite(v):
                raise ValueError(f"{k} must be finite, got {v}.")
        if self.capacity_multiplier <= 0.0:
            raise ValueError("capacity_multiplier must be positive.")
        if not (0.50 <= self.round_trip_efficiency <= 1.0):
            raise ValueError("round_trip_efficiency must be in [0.50, 1.0].")
        if not (0.0 <= self.soc_min < self.soc_max <= 1.0):
            raise ValueError("Require 0.0 <= soc_min < soc_max <= 1.0.")
        if self.vpp_share_override is not None:
            if not math.isfinite(self.vpp_share_override) or not (0.0 <= self.vpp_share_override <= 1.0):
                raise ValueError("vpp_share_override must be finite and in [0.0, 1.0].")
        if self.tou_share_override is not None:
            if not math.isfinite(self.tou_share_override) or not (0.0 <= self.tou_share_override <= 1.0):
                raise ValueError("tou_share_override must be finite and in [0.0, 1.0].")
        if self.vpp_share_override is not None and self.tou_share_override is not None:
            if self.vpp_share_override + self.tou_share_override > 1.0 + 1e-9:
                raise ValueError(
                    f"Joint cohort shares exceed 1.0: vpp_share_override ({self.vpp_share_override}) "
                    f"+ tou_share_override ({self.tou_share_override}) = "
                    f"{self.vpp_share_override + self.tou_share_override:.3f}."
                )
        if self.price_floor_override is not None and not math.isfinite(self.price_floor_override):
            raise ValueError("price_floor_override must be finite.")


PRESET_SCENARIOS: Dict[str, ScenarioSpec] = {
    "baseline": ScenarioSpec(
        name="baseline",
        description="Central reconciled fleet capacity, time-varying VPP/TOU/passive shares, observed prices.",
    ),
    "high_vpp": ScenarioSpec(
        name="high_vpp",
        vpp_share_override=0.50,
        description="50% VPP orchestration scenario (high demand-response participation).",
    ),
    "passive_only": ScenarioSpec(
        name="passive_only",
        vpp_share_override=0.0,
        tou_share_override=0.0,
        description="100% passive solar self-consumption counterfactual (zero VPP and zero TOU).",
    ),
    "high_fleet": ScenarioSpec(
        name="high_fleet",
        capacity_multiplier=1.25,
        description="+25% installed fleet capacity stress case.",
    ),
    "fleet_180pct_stress": ScenarioSpec(
        name="fleet_180pct_stress",
        capacity_multiplier=1.80,
        vpp_share_delta=0.12,
        description="Indicative 1.8x fleet-scale and +12 pp VPP stress case applied to queried historical dates.",
    ),
}


@dataclass
class FleetSnapshot:
    region: str
    month_end: pd.Timestamp
    count_p50: float
    mwh_low: float
    mwh_central: float
    mwh_high: float
    mw_low: float
    mw_central: float
    mw_high: float
    pe_ratio: float
    vpp_share: float
    tou_share: float
    passive_share: float


@dataclass
class ModelOutput:
    """Standardized interval-level output for any BTM candidate model.

    Sign convention:
      net_mw > 0  => fleet discharging to home/grid (reduces net load)
      net_mw < 0  => fleet charging from PV/grid (increases net load)
      discharge_mw >= 0, charge_mw >= 0, net_mw = discharge_mw - charge_mw
      vpp_net_mw  => total net output of VPP-enrolled batteries (includes household self-consumption)
      incremental_dr_mw => optional counterfactual delta vs $80/MWh no-spike baseline
    """

    model_name: str
    region: str
    scenario: str
    resolution: str
    intervals: pd.DataFrame
    summary: Dict[str, float] = field(default_factory=dict)
