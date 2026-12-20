"""Locked v2.4 configuration constants, paths, and schema definitions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
CONFIG_DIR: Final[Path] = REPO_ROOT / "configs" / "bidstack"
DATA_DIR: Final[Path] = REPO_ROOT / "data" / "bidstack_v1"
EXECUTION_DIR: Final[Path] = REPO_ROOT / "execution" / "bidstack_v1"

# Locked v2.4 disk hard cap (decimal 5,000 MB = 5,000,000,000 bytes)
HARD_DISK_CAP_BYTES: Final[int] = 5_000_000_000
SAFETY_RESERVE_BYTES: Final[int] = 450_000_000

# Fixed NEM market clock (UTC+10, no DST shift on canonical timestamps)
NEM_UTC_OFFSET_HOURS: Final[int] = 10

# Five complete diurnal blocks (NEM UTC+10 start_hour inclusive, end_hour exclusive)
DIURNAL_BLOCKS: Final[tuple[tuple[str, int, int, int], ...]] = (
    ("B1_overnight", 0, 6, 72),
    ("B2_morning", 6, 9, 36),
    ("B3_solar_trough", 9, 16, 84),
    ("B4_evening_peak", 16, 21, 60),
    ("B5_late_evening", 21, 24, 36),
)

# DST-aware 12 fixed evening half-hours (15:00-21:00 NEM, start times in minutes from 00:00)
EVENING_SCAN_START_MINUTES: Final[tuple[int, ...]] = tuple(range(15 * 60, 21 * 60, 30))

# Tiered completeness thresholds
BLOCK_COMPLETENESS_MIN_FRAC: Final[float] = 0.95
HALF_HOUR_MIN_INTERVALS: Final[int] = 5  # out of 6 native 5-min intervals
HOUR_MIN_INTERVALS: Final[int] = 11      # >= 91.7% (11/12) for hourly mean; flag partial if < 12

# Locked 10 fixed RRN price knots (A$/MWh) -> 11 non-negative incremental tranches
RRN_PRICE_KNOTS: Final[tuple[int, ...]] = (
    -100,
    -50,
    -15,
    0,
    50,
    75,
    100,
    150,
    300,
    1000,
)

# 0.5 MW quantization for uint16 station storage (max 32,767.5 MW; upcast to int32/float32 on rollups)
MW_QUANT_STEP: Final[float] = 0.5
UINT16_MAX_RAW: Final[int] = 65535
UINT16_MAX_MW: Final[float] = UINT16_MAX_RAW * MW_QUANT_STEP  # 32,767.5 MW

# Five NEM regions (canonical REGIONID values)
NEM_REGIONS: Final[tuple[str, ...]] = ("NSW1", "QLD1", "VIC1", "SA1", "TAS1")
SHORT_TO_CANONICAL_REGION: Final[dict[str, str]] = {
    "NSW": "NSW1",
    "QLD": "QLD1",
    "VIC": "VIC1",
    "SA": "SA1",
    "TAS": "TAS1",
    "NSW1": "NSW1",
    "QLD1": "QLD1",
    "VIC1": "VIC1",
    "SA1": "SA1",
    "TAS1": "TAS1",
}

# Locked Stage A compact window (23 months)
STAGE_A_START_MONTH: Final[str] = "2024_08"
STAGE_A_END_MONTH: Final[str] = "2026_06"

# Five named flagship gentailers
FLAGSHIP_GENTAILERS: Final[tuple[str, ...]] = (
    "AGL",
    "Alinta",
    "Snowy Hydro",
    "EnergyAustralia",
    "Origin",
)
FLAGSHIP_GENTAILER_FUELS: Final[tuple[str, ...]] = (
    "black_coal",
    "brown_coal",
    "hydro",
    "gas",
)

# Participant-level portfolio overrides verified against AEMO & corporate filings
# (corrects unit_registry.csv entries where gentailer-owned assets were labelled "Other")
PARTICIPANT_PORTFOLIO_OVERRIDES: Final[dict[str, tuple[str, str]]] = {
    # Braemar 1 (BRAEMAR1..3, 504 MW) is owned & operated by Alinta Energy (registered under NEWGEN)
    "NEWGEN": ("Alinta", "Alinta Energy (NewGen Power Braemar 1)"),
}


@dataclass(frozen=True)
class LocalMountPaths:
    """Authoritative read-only local repository datasets reused without duplication."""

    unit_registry_csv: Path = REPO_ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "unit_registry.csv"
    offer_inventory_csv: Path = (
        REPO_ROOT / "local_exports" / "bidstack_design" / "_review" / "evidence" / "offer-archive-inventory.csv"
    )
    dispatch_hourly_dir: Path = REPO_ROOT / "data" / "congestion_attribution_v1" / "dispatch"
    prices_5min_parquet: Path = REPO_ROOT / "data" / "valuation_v2" / "panel" / "prices.parquet"
    interconnectors_5min_parquet: Path = REPO_ROOT / "data" / "valuation_v2" / "panel" / "interconnectors.parquet"
    regional_30min_parquet: Path = REPO_ROOT / "data" / "processed" / "regional_30min.parquet"
    weather_hourly_parquet: Path = REPO_ROOT / "data" / "processed" / "weather_hourly.parquet"
    gas_daily_csv: Path = REPO_ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "context" / "gas_daily.csv"
    coal_newc_monthly_csv: Path = (
        REPO_ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "context" / "coal_newc_monthly.csv"
    )
    lgc_quarterly_csv: Path = (
        REPO_ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "context" / "lgc_quarterly.csv"
    )
    hydro_tas_xls: Path = (
        REPO_ROOT / "data" / "congestion_attribution_v1" / "corridors" / "supplements" / "EnergyInStorage-HistoricalData.xls"
    )
    coal_exposure_csv: Path = REPO_ROOT / "station_modelling" / "nem_coal_international_exposure.csv"
    q3_2026_sandbox_dir: Path = REPO_ROOT / "data" / "q3_dispatch_2026"
    nos_regime_dir: Path = REPO_ROOT / "data" / "nos_regime_v1"
    nos_binding_dir: Path = REPO_ROOT / "data" / "nos_binding_v1"


LOCAL_MOUNTS: Final[LocalMountPaths] = LocalMountPaths()
