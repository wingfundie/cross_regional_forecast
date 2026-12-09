"""Shared vocabulary, assumptions and storage limits for the congestion attribution study."""
from hashlib import sha256
from pathlib import Path

import pandas as pd

from nemic.congestion.common import sha, write_json  # noqa: F401  (re-exported for stage modules)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/congestion_attribution_v1"
REPORT = ROOT / "reports/congestion_attribution_v1"
EVIDENCE = REPORT / "evidence"
STORAGE_CAP_BYTES = 5_000_000_000

FIRST_INTERVAL_END = pd.Timestamp("2021-10-01 00:05")
LAST_INTERVAL_END = pd.Timestamp("2026-07-01 00:00")
MONTHS = pd.period_range("2021-10", "2026-06", freq="M")

REGIONS = ("NSW", "QLD", "SA", "TAS", "VIC")
FUELS = ("wind", "solar", "brown_coal", "black_coal", "gas", "hydro", "battery", "liquid", "other")
PORTFOLIOS = ("AGL", "Origin", "EnergyAustralia", "Snowy Hydro", "Alinta", "Stanwell", "CS Energy", "Other")
GENTAILERS = ("AGL", "Origin", "EnergyAustralia", "Snowy Hydro", "Alinta")

# Clock hour (interval start, fixed UTC+10) -> diurnal block.
BLOCKS = {**{h: "overnight" for h in range(24)},
          **{h: "midday" for h in range(10, 15)},
          **{h: "evening" for h in range(16, 21)}}

# Directional SRA pools in data/valuation_v2/settlement/directional_5min.parquet.
# border column, sign that turns the border's net flow into flow towards the destination, origin, destination
DIRECTIONS = {
    "VICNSW": ("VIC-NSW", 1, "VIC", "NSW"), "NSWVIC": ("VIC-NSW", -1, "NSW", "VIC"),
    "QLDNSW": ("NSW-QLD", -1, "QLD", "NSW"), "NSWQLD": ("NSW-QLD", 1, "NSW", "QLD"),
    "VICSA": ("VIC-SA", 1, "VIC", "SA"), "SAVIC": ("VIC-SA", -1, "SA", "VIC"),
    "TASVIC": ("TAS-VIC", 1, "TAS", "VIC"), "VICTAS": ("TAS-VIC", -1, "VIC", "TAS"),
}
NOTIONAL_BEFORE = {"TASVIC": "2026-07-01", "VICTAS": "2026-07-01"}

CAP_STRIKE = 300.0
COAL_COST = {"NSW": 80.0, "QLD": 70.0, "VIC": 50.0}
COAL_STRESS_2022 = {"NSW": 120.0, "QLD": 95.0, "VIC": 50.0}
GAS_HEAT_RATE = 10.0
GAS_HUB = {"NSW": "STTM_SYD", "QLD": "STTM_BRI", "SA": "STTM_ADL", "VIC": "DWGM", "TAS": "DWGM"}
HEDGE_CASES = {"low": (0.60, 0.60), "base": (0.85, 0.75), "full": (1.00, 1.00)}  # (coal swap cover, peaker cap cover)

GAS_HEAT_RATE = 10.0
COAL_MIN_LOAD = 0.5  # share of available coal MW held at minimum stable load, offered below wind and solar


def manifest_sha(path):
    """Hash binary inputs verbatim and checked-out text with Git-independent LF newlines."""
    if path.suffix.lower() in {".py", ".js", ".css", ".csv", ".md", ".json", ".html"}:
        return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return sha(path)


def interval_start(interval_end):
    return pd.DatetimeIndex(interval_end) - pd.Timedelta(minutes=5)


def storage_used():
    return sum(p.stat().st_size for p in DATA.rglob("*") if p.is_file()) if DATA.exists() else 0


def reserve(extra_bytes):
    """Refuse work that would push the study's local footprint past the 5 GB cap."""
    used = storage_used()
    if used + extra_bytes > STORAGE_CAP_BYTES:
        raise RuntimeError(f"Storage cap: {used + extra_bytes:,} bytes would exceed {STORAGE_CAP_BYTES:,}")
    return used
