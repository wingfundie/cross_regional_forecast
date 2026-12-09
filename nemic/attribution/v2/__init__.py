"""Flagship v2 NEM Congestion Drivers & SRA Attribution analytics package.

Kept strictly separate from v1 (`nemic/attribution/corridor_*.py`) so the frozen
v1 baseline (`reports/congestion_attribution_v1/`) and its tests remain untouched.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_V1_CORRIDORS = ROOT / "data" / "congestion_attribution_v1" / "corridors"
DATA_VALUATION_BIDS = ROOT / "data" / "valuation_v2" / "tables" / "RESIDUE_PRICE_FUNDS_BID"
OUT_DIR = ROOT / "reports" / "nem_congestion_drivers_and_attribution_v2"
EVIDENCE_DIR = OUT_DIR / "evidence"

COVERAGE_MONTHS = (
    [f"2024-{m:02d}" for m in range(9, 13)]
    + [f"2025-{m:02d}" for m in range(1, 13)]
    + [f"2026-{m:02d}" for m in range(1, 7)]
)
PRE_COVERAGE_MONTHS = (
    [f"2021-{m:02d}" for m in range(10, 13)]
    + [f"2022-{m:02d}" for m in range(1, 13)]
    + [f"2023-{m:02d}" for m in range(1, 13)]
    + [f"2024-{m:02d}" for m in range(1, 9)]
)
ALL_MONTHS = PRE_COVERAGE_MONTHS + COVERAGE_MONTHS

DISCOVERY_MONTHS = [f"2024-{m:02d}" for m in range(9, 13)] + [f"2025-{m:02d}" for m in range(1, 7)]
REPLICATION_MONTHS = [f"2025-{m:02d}" for m in range(9, 13)] + [f"2026-{m:02d}" for m in range(1, 7)]
BRIDGE_MONTHS = ["2025-07", "2025-08"]

BORDERS = {
    "Northern Border": ["QNI", "Directlink"],
    "Central Spine": ["VNI"],
    "Southern Ring": ["Heywood", "Murraylink"],
    "Bass Strait": ["Basslink"],
}

ASSET_TO_BORDER = {a: b for b, assets in BORDERS.items() for a in assets}
ASSET_TO_IC = {
    "QNI": "NSW1-QLD1",
    "Directlink": "N-Q-MNSP1",
    "VNI": "VIC1-NSW1",
    "Heywood": "V-SA",
    "Murraylink": "V-S-MNSP1",
    "Basslink": "T-V-MNSP1",
}
DIR_META = {
    "NSWQLD": ("NSW", "QLD", 1, "Northern Border"),
    "QLDNSW": ("QLD", "NSW", -1, "Northern Border"),
    "VICNSW": ("VIC", "NSW", 1, "Central Spine"),
    "NSWVIC": ("NSW", "VIC", -1, "Central Spine"),
    "VICSA": ("VIC", "SA", 1, "Southern Ring"),
    "SAVIC": ("SA", "VIC", -1, "Southern Ring"),
    "TASVIC": ("TAS", "VIC", 1, "Bass Strait"),
    "VICTAS": ("VIC", "TAS", -1, "Bass Strait"),
}
ROUTE_ORDER = [
    ("QNI", "QLDNSW"),
    ("QNI", "NSWQLD"),
    ("Directlink", "QLDNSW"),
    ("Directlink", "NSWQLD"),
    ("VNI", "VICNSW"),
    ("VNI", "NSWVIC"),
    ("Heywood", "VICSA"),
    ("Heywood", "SAVIC"),
    ("Murraylink", "VICSA"),
    ("Murraylink", "SAVIC"),
    ("Basslink", "TASVIC"),
    ("Basslink", "VICTAS"),
]
