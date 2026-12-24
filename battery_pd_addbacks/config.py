"""Frozen contract shared by both work groups: constants, records, paths, bundle."""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Literal

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "battery_pd_addbacks.json"
REGIONS = ("NSW1", "QLD1", "VIC1", "SA1")
SCOPES = ("NEM", *REGIONS)
STRATEGIES = ("S1", "S2", "S3", "S4", "S5")
STRATEGY_TITLES = {"S0": "Limited evidence", "S1": "Early supply", "S2": "Late release",
                   "S3": "Higher offers", "S4": "FCAS-active", "S5": "Mixed offers"}
STATUS_TITLES = {"measured": "Measured", "provisional": "Provisional", "commissioning": "Commissioning"}
MEASURES = ("cap", "tot", "q100", "q300", "q1000")  # MAXAVAIL, all bands, <= A$100 / 300 / 1,000
SCENARIOS = ("measured", "low", "central", "high")
REGIMES = ("all", "pd_le_300", "pd_gt_300_washout", "pd_gt_300_spike")
WINDOWS = {"peak_17_20": (157, 192), "slot_1800": (168, 168)}  # inclusive interval-ending periods
EVENING = (145, 204)  # interval ends 16:05 to 21:00


class PipelineError(RuntimeError):
    """Expected failure. The CLI prints the message and exits 1."""


class MissingInputError(PipelineError):
    """A required day or table is unavailable."""


class IntegrityError(PipelineError):
    """Data contradicts a declared invariant."""


@dataclass(frozen=True)
class Horizon:
    key: str
    label: str
    short: str
    desc: str
    kind: Literal["abs", "rel", "applied"]
    seconds: int  # abs: offset from 04:00 on day D; rel: lead before the interval START


HORIZONS = (
    Horizon("D1_1230", "D-1 12:30", "12:30", "Bid gate, first full next-day print (12:32)", "abs", -55800),
    Horizon("D1_1300", "D-1 13:00", "13:00", "Second next-day print (13:02)", "abs", -54000),
    Horizon("T24h", "T-24h", "T-24h", "24 hours before the interval", "rel", 86400),
    Horizon("T18h", "T-18h", "T-18h", "18 hours before the interval", "rel", 64800),
    Horizon("T12h", "T-12h", "T-12h", "12 hours before the interval", "rel", 43200),
    Horizon("T6h", "T-6h", "T-6h", "6 hours before the interval", "rel", 21600),
    Horizon("T3h", "T-3h", "T-3h", "3 hours before the interval", "rel", 10800),
    Horizon("T1h", "T-1h", "T-1h", "1 hour before the interval", "rel", 3600),
    Horizon("T30m", "T-30m", "T-30m", "30 minutes before the interval", "rel", 1800),
    Horizon("T15m", "T-15m", "T-15m", "15 minutes before the interval", "rel", 900),
    Horizon("T5m", "T-5m", "T-5m", "5 minutes before the interval", "rel", 300),
    Horizon("app", "Dispatch", "Disp.", "Offer applied in dispatch", "applied", 0),
)
HORIZON_KEYS = tuple(h.key for h in HORIZONS)

COLUMNS: dict[str, tuple[str, ...]] = {
    "fleet": ("region", "measured_units", "measured_mw", "scaled_units", "scaled_mw", "fleet_units", "fleet_mw"),
    "lookup": ("scenario", "region", "window", "regime", "horizon", "horizon_label", "rated_mw", "days", "slots",
               "median_pd_rrp", "median_actual_rrp", "cap_mean_mw", "q100_mean_mw", "q300_mean_mw", "q1000_mean_mw",
               "above300_mean_mw", "add_mean_mw", "add_p10_mw", "add_p25_mw", "add_p50_mw", "add_p75_mw",
               "add_p90_mw", "rem_wave1_mean_mw", "rem_wave2_mean_mw", "rem_q100_mean_mw", "rem_100_300_mean_mw"),
    "half_hours": ("scenario", "region", "half_hour_start", "d1_1230_mw", "t12h_mw", "t6h_mw", "t30m_mw",
                   "applied_mw", "add_from_d1_mean", "add_from_d1_p10", "add_from_d1_p50", "add_from_d1_p90",
                   "add_from_t12h_mean", "add_from_t6h_mean", "add_from_t30m_mean", "wave1_mean", "wave2_mean"),
    "archetypes": ("strategy", "units", "rated_mw",
                   *(f"{h}_{m}_pct" for h in HORIZON_KEYS for m in ("q300", "q100", "cap")),
                   "w1_pct", "w2_pct", "total_add_pct"),
    "regional_strategy": ("region", "strategy", "rated_mw", *(f"{h}_q300" for h in HORIZON_KEYS),
                          "wave1", "wave2", "total_add"),
    "washouts": ("region", "pd_slots", "pd_evenings", "washout_slots", "washout_evenings", "spike_slots",
                 "spike_evenings", "clean_washout_evenings"),
    "units": ("duid", "name", "participant", "region", "mw", "mwh", "hours", "status", "label", "archetype",
              "label_basis", "reason", "first_valid_day", "open_share", "open_slots", "normal_days",
              "peak_intervals", "charge_intervals", "late_intervals", "peak_cheap", "t30_cheap", "t30_release",
              "fcas_intensity", "margin", "persistence", "assumed_low", "assumed_central", "assumed_high", "tier",
              "owner_note", "basis", "is_default", "wave1_mw", "wave2_mw", "add_mw", "add_p10_mw", "add_p50_mw",
              "add_p90_mw", "add_low_mw", "add_high_mw"),
    "unit_curves": ("duid", "basis", "horizon", *MEASURES),
    "sources": ("key", "kind", "day", "url", "path", "bytes", "sha256", "origin"),
}


@dataclass(frozen=True)
class Rules:
    fcas_share: float
    late_release: float
    early_supply: float
    higher_offers: float
    min_days: int
    min_intervals: int
    promote_open_share: float
    min_observed_slots: int
    near_threshold: float
    persistence_days: int
    max_unresolved_share: float
    screen_warmup_days: int = 28


@dataclass(frozen=True)
class Assumption:
    low: str
    central: str
    high: str
    tier: str
    owner_note: str
    basis: str
    is_default: bool = False


@dataclass(frozen=True)
class Paths:
    root: Path
    data: Path  # the only writable data root
    legacy: Path  # data/battery_rebids_v1, read-only
    labels: Path  # reports/battery_rebids_v1/duid_groups.csv, read-only
    report: Path

    def __post_init__(self) -> None:  # also re-checked by dataclasses.replace(paths, report=...)
        for name in ("root", "data", "legacy", "labels", "report"):
            object.__setattr__(self, name, Path(getattr(self, name)).resolve())
        for out in (self.data, self.report):
            if any(out.is_relative_to(p) or p.is_relative_to(out) for p in (self.legacy, self.labels.parent)):
                raise IntegrityError(f"output overlaps the read-only legacy study: {out}")

    @property
    def evidence(self) -> Path:
        return self.report / "evidence"

    @property
    def charts(self) -> Path:
        return self.report / "charts"


@dataclass(frozen=True)
class Config:
    version: str
    paths: Paths
    horizon_days: int
    label_days: int
    workers: int
    rules: Rules
    assumptions: Mapping[str, Assumption]
    default_assumption: Assumption

    def assumption(self, duid: str) -> Assumption:
        return self.assumptions.get(duid, self.default_assumption)


@dataclass(frozen=True)
class Window:
    days: tuple[str, ...]  # contiguous ISO trading days, ascending
    label_from: str
    label_to: str

    @property
    def first(self) -> str:
        return self.days[0]

    @property
    def as_of(self) -> str:
        return self.days[-1]


@dataclass(frozen=True)
class IngestResult:
    added_days: tuple[str, ...]
    latest_day: str
    downloaded_bytes: int
    unavailable: tuple[str, ...]  # human-readable, e.g. "offers 2026-12-24: not published"


@dataclass(frozen=True)
class Audit:
    measured_unit_intervals: int
    max_applied_diff_mw: float | None  # None when no legacy table covers the window
    max_t30_diff_mw: float | None
    availability_mismatches: int
    missing_at_gate: int
    carried_intervals: int
    unresolved_intervals: int
    masked_label_days: int
    unmasked_label_days: int
    label_reference: str | None  # e.g. "75/75", only when as_of equals the published reference date
    unregistered_units: tuple[str, ...]
    default_assumptions: tuple[str, ...]
    unused_assumptions: tuple[str, ...]
    availability_checked: int = 0
    availability_unresolved: int = 0
    statistics_first: str = ""
    warmup_first: str = ""


@dataclass(frozen=True)
class AnalysisBundle:
    config: Config
    window: Window
    audit: Audit
    fleet: pd.DataFrame
    lookup: pd.DataFrame
    half_hours: pd.DataFrame
    archetypes: pd.DataFrame
    regional_strategy: pd.DataFrame
    washouts: pd.DataFrame
    units: pd.DataFrame
    unit_curves: pd.DataFrame
    sources: pd.DataFrame

    def __post_init__(self) -> None:
        for name, expected in COLUMNS.items():
            if tuple(getattr(self, name).columns) != expected:
                raise IntegrityError(f"{name}: columns differ from the contract")


def load_config(path: Path | None = None, *, root: Path | None = None) -> Config:
    raw = json.loads(Path(path or CONFIG_PATH).read_text(encoding="utf-8"))
    base = Path(root or ROOT).resolve()
    paths = Paths(base, *(base / raw["paths"][f.name] for f in fields(Paths) if f.name != "root"))
    known = {k: Assumption(**v) for k, v in raw["assumptions"].items()}
    default = Assumption(**raw["default_assumption"], is_default=True)
    for duid, a in {**known, "default": default}.items():
        if not {a.low, a.central, a.high} <= set(STRATEGIES):
            raise IntegrityError(f"{duid}: unknown archetype")
    return Config(raw["version"], paths, raw["horizon_days"], raw["label_days"], raw["workers"],
                  Rules(**raw["rules"]), known, default)
