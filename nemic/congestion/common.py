"""Shared units, directional mappings and locations for the congestion study."""
from pathlib import Path
import hashlib
import json
import os
import tempfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/forecast_experiments/congestion_drivers"
REPORT = ROOT / "reports/congestion_drivers"
EVIDENCE = REPORT / "evidence"
REGIONS = ["NSW", "QLD", "SA", "TAS", "VIC"]
IDS = {"QNI": "NSW1-QLD1", "Directlink": "N-Q-MNSP1", "VNI": "VIC1-NSW1",
       "Heywood": "V-SA", "Murraylink": "V-S-MNSP1", "Basslink": "T-V-MNSP1", "PEC": "NSW1-SA1"}
LINKS = {"QNI": ("NSW","QLD"), "Directlink": ("NSW","QLD"), "VNI": ("VIC","NSW"),
         "Heywood": ("VIC","SA"), "Murraylink": ("VIC","SA"), "Basslink": ("TAS","VIC"), "PEC": ("NSW","SA")}
METRICS = {"demand": ("Operational demand", "MW"), "wind": ("Available wind (UIGF)", "MW"),
           "solar": ("Available grid solar (UIGF)", "MW"), "generation": ("Available generation", "MW"),
           "temperature": ("Capital-city air temperature", "°C")}
FEATURES = [f"{r}.{m}" for r in REGIONS for m in METRICS]
CLOCK = [f"{i//2:02d}:{30*(i%2):02d}" for i in range(1,49)]
GRIDS = {
    "merchant": "Pre-PEC · merchant Basslink",
    "regulated": "Pre-PEC · regulated Basslink",
    "pec_oct": "PEC commissioning · October settlement",
    "pec_nov_150": "PEC commissioning · loop settlement before Stage 2 tests",
    "pec_cutover": "Stage 2 commissioning transition day",
    "pec_testing": "Stage 2 testing · loop settlement",
    "future_pec": "Future PEC release · modelled sensitivity",
}


def grid(day):
    for boundary, label in [("2026-07-01","merchant"), ("2026-10-01","regulated"),
                            ("2026-11-01","pec_oct"), ("2026-11-04","pec_nov_150"),
                            ("2026-11-05","pec_cutover")]:
        if day < boundary:
            return label
    return "pec_testing"


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        json.dump(value, tmp, allow_nan=False, indent=2, default=str)
    os.replace(tmp.name, path)


def records(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso", double_precision=6))


def serial(values):
    return [round(float(v), 5) if np.isfinite(v) else None for v in values]
