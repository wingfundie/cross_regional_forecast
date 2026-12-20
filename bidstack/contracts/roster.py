"""Versioned Flagship Cohort + Full-NEM Residual Roster builder & validator.

Locked scope (20 Dec 2026):
- Flagship Tier A (modelled individually):
    1. All active black_coal, brown_coal, hydro, and gas stations controlled by the
       five named gentailers: AGL, Alinta, Snowy Hydro, EnergyAustralia, Origin.
    2. ALL active NEM gas stations regardless of owner/portfolio (gentailer + non-gentailer).
- Residual Tier B (ingested for 100% regional closure; promotable to Tier A via config):
    All remaining active generators/BDUs rolled into compact regional fuel/VRE pools.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from bidstack.config import (
    CONFIG_DIR,
    FLAGSHIP_GENTAILER_FUELS,
    FLAGSHIP_GENTAILERS,
    LOCAL_MOUNTS,
    PARTICIPANT_PORTFOLIO_OVERRIDES,
    STAGE_A_START_MONTH,
)
from bidstack.contracts.local_mounts import load_unit_registry


def _assign_reporting_bucket(region_id: str, station: str, fuel: str, portfolio: str) -> str:
    """Map every active generator/BDU to one of the 30 locked reporting buckets."""
    if region_id == "NSW1":
        if fuel == "black_coal":
            if station == "ERARING":
                return "NSW1_Eraring"
            if station in {"BAYSW", "LIDDELL"} or portfolio == "AGL":
                return "NSW1_AGL_Coal"
            if station == "MP":
                return "NSW1_Mt_Piper"
            if station == "VP":
                return "NSW1_Vales_Point"
        if fuel == "hydro":
            return "NSW1_Hydro"
        if fuel in {"gas", "liquid", "other"}:
            return "NSW1_Other_Thermal"
        if fuel == "battery":
            return "NSW1_BESS"
        if fuel == "wind":
            return "NSW1_Wind"
        if fuel == "solar":
            return "NSW1_Solar"

    if region_id == "QLD1":
        if fuel == "black_coal":
            if station in {"STANWELL", "TARONG", "TARONGN"}:
                return "QLD1_Stanwell_Tarong"
            if station in {"KOGANCK", "CALLIDE"}:
                return "QLD1_Kogan_CallideB"
            if station == "G/STONE":
                return "QLD1_Gladstone"
            if station in {"MILLMERN", "CALLIDEC"}:
                return "QLD1_Millmerran_CallideC"
        if fuel in {"gas", "liquid", "other"}:
            return "QLD1_Other_Thermal"
        if fuel in {"hydro", "battery"}:
            return "QLD1_Hydro_BESS"
        if fuel in {"wind", "solar"}:
            return "QLD1_VRE"

    if region_id == "VIC1":
        if fuel == "brown_coal":
            if station == "LOYYANGA":
                return "VIC1_Loy_Yang_A"
            if station == "LOYYB":
                return "VIC1_Loy_Yang_B"
            if station == "YALLOURN":
                return "VIC1_Yallourn"
        if fuel == "hydro":
            return "VIC1_Hydro"
        if fuel in {"gas", "liquid", "other"}:
            return "VIC1_Other_Thermal"
        if fuel == "battery":
            return "VIC1_BESS"
        if fuel in {"wind", "solar"}:
            return "VIC1_VRE"

    if region_id == "SA1":
        if fuel in {"gas", "liquid", "other", "black_coal", "brown_coal"}:
            return "SA1_Thermal"
        if fuel == "battery":
            return "SA1_BESS"
        if fuel == "wind":
            return "SA1_Wind"
        if fuel == "solar":
            return "SA1_Solar"

    if region_id == "TAS1":
        if fuel == "hydro":
            return "TAS1_Hydro"
        if fuel in {"gas", "liquid", "other"}:
            return "TAS1_Thermal"
        if fuel in {"wind", "solar", "battery"}:
            return "TAS1_Wind"

    raise ValueError(f"Unmapped reporting bucket for ({region_id}, {station}, {fuel}, {portfolio})")


def build_station_roster(
    registry_df: pd.DataFrame | None = None,
    stage_start: str = "2024-08-01",
) -> pd.DataFrame:
    """Build the dated DUID -> station -> flagship/residual -> bucket -> region roster."""
    ur = load_unit_registry() if registry_df is None else registry_df.copy()
    start_ts = pd.Timestamp(stage_start)

    # Keep only generation-capable units (GENERATOR and BIDIRECTIONAL); track LOAD separately
    gen = ur[ur["dispatch_type"].isin(["GENERATOR", "BIDIRECTIONAL"])].copy()

    # Apply verified participant portfolio overrides (e.g., NEWGEN -> Alinta Braemar 1)
    gen["portfolio_raw"] = gen["portfolio"].astype(str)
    gen["portfolio_resolved"] = gen["portfolio_raw"]
    gen["portfolio_override_note"] = ""
    for pid, (new_port, note) in PARTICIPANT_PORTFOLIO_OVERRIDES.items():
        mask = gen["participant_id"] == pid
        gen.loc[mask, "portfolio_resolved"] = new_port
        gen.loc[mask, "portfolio_override_note"] = note

    # Flag whether this registration row overlaps the Stage A window (>= 2024-08-01)
    gen["active_in_stage_a"] = gen["valid_to_ts"] > start_ts

    # Flagship rule:
    # (a) Any active unit owned/controlled by the 5 named gentailers in {black_coal, brown_coal, hydro, gas}
    # (b) ALL active gas units across the NEM regardless of owner
    is_gentailer_target = (
        gen["portfolio_resolved"].isin(FLAGSHIP_GENTAILERS)
        & gen["fuel"].isin(FLAGSHIP_GENTAILER_FUELS)
    )
    is_any_gas = gen["fuel"] == "gas"
    is_flagship = gen["active_in_stage_a"] & (is_gentailer_target | is_any_gas)

    gen["cohort_tier"] = "residual"
    gen.loc[is_flagship, "cohort_tier"] = "flagship"
    gen.loc[~gen["active_in_stage_a"], "cohort_tier"] = "retired_pre_stage_a"

    gen["flagship_reason"] = ""
    gen.loc[is_flagship & is_gentailer_target & is_any_gas, "flagship_reason"] = "gentailer_gas"
    gen.loc[is_flagship & is_gentailer_target & (~is_any_gas), "flagship_reason"] = (
        "gentailer_" + gen.loc[is_flagship & is_gentailer_target & (~is_any_gas), "fuel"]
    )
    gen.loc[is_flagship & (~is_gentailer_target) & is_any_gas, "flagship_reason"] = "non_gentailer_gas"

    # Controller integrity check: verify no flagship station mixes two distinct participant_ids
    flag_active = gen[gen["cohort_tier"] == "flagship"]
    multi_ctrl = flag_active.groupby(["region_id", "station"])["participant_id"].nunique()
    mixed_stations = set(multi_ctrl[multi_ctrl > 1].index.tolist())

    gen["reporting_bucket"] = gen.apply(
        lambda r: _assign_reporting_bucket(
            r["region_id"], str(r["station"]), str(r["fuel"]), str(r["portfolio_resolved"])
        ),
        axis=1,
    )

    # Check whether (region_id, fuel) among residual rows maps to >1 reporting_bucket
    resid_active = gen[gen["cohort_tier"] == "residual"]
    rf_buckets = resid_active.groupby(["region_id", "fuel"])["reporting_bucket"].nunique()
    split_rf = set(rf_buckets[rf_buckets > 1].index.tolist())

    def _model_entity(row: pd.Series) -> str:
        if row["cohort_tier"] == "flagship":
            if (row["region_id"], row["station"]) in mixed_stations:
                return f"{row['region_id']}__{row['station']}__{row['participant_id']}"
            return f"{row['region_id']}__{row['station']}"
        if row["cohort_tier"] == "retired_pre_stage_a":
            return f"{row['region_id']}__RETIRED_{row['station']}"
        # Keep wind & solar as distinct regional VRE pools; split by reporting_bucket where
        # multiple reporting buckets share a fuel (e.g., QLD1 coal buckets) to preserve strict tree hierarchy
        if (row["region_id"], row["fuel"]) in split_rf:
            return f"{row['reporting_bucket']}__POOL_{row['fuel']}"
        return f"{row['region_id']}__POOL_{row['fuel']}"

    gen["model_entity"] = gen.apply(_model_entity, axis=1)
    gen["is_vre_pool"] = (gen["cohort_tier"] == "residual") & gen["fuel"].isin(["wind", "solar"])

    # Hard hierarchy invariant: every model_entity maps to exactly 1 reporting_bucket and 1 region_id
    act_check = gen[gen["active_in_stage_a"]]
    bad_buckets = act_check.groupby("model_entity")["reporting_bucket"].nunique()
    if (bad_buckets > 1).any():
        raise ValueError(f"model_entity straddles reporting buckets: {bad_buckets[bad_buckets > 1].to_dict()}")
    bad_regions = act_check.groupby("model_entity")["region_id"].nunique()
    if (bad_regions > 1).any():
        raise ValueError(f"model_entity straddles regions: {bad_regions[bad_regions > 1].to_dict()}")

    cols = [
        "DUID",
        "station",
        "region_id",
        "fuel",
        "dispatch_type",
        "registered_mw",
        "participant_id",
        "portfolio_resolved",
        "portfolio_raw",
        "portfolio_override_note",
        "valid_from",
        "valid_to",
        "active_in_stage_a",
        "cohort_tier",
        "flagship_reason",
        "model_entity",
        "is_vre_pool",
        "reporting_bucket",
    ]
    out = gen[cols].sort_values(
        ["cohort_tier", "region_id", "fuel", "station", "DUID", "valid_from"]
    ).reset_index(drop=True)
    return out


def export_coal_priors(
    src_csv: Path | None = None,
    dst_csv: Path | None = None,
) -> pd.DataFrame:
    """Convert audited station_modelling coal exposure CSV into structured Layer 2a priors."""
    src = src_csv or LOCAL_MOUNTS.coal_exposure_csv
    dst = dst_csv or (CONFIG_DIR / "coal_priors.csv")
    raw = pd.read_csv(src)

    # Map station_modelling plant names to canonical registry station IDs
    plant_to_station = {
        "Bayswater": ("NSW1", "BAYSW", "AGL", "black_coal"),
        "Eraring": ("NSW1", "ERARING", "Origin", "black_coal"),
        "Mt Piper": ("NSW1", "MP", "EnergyAustralia", "black_coal"),
        "Vales Point B": ("NSW1", "VP", "Other", "black_coal"),
        "Stanwell PS": ("QLD1", "STANWELL", "Stanwell", "black_coal"),
        "Tarong": ("QLD1", "TARONG", "Stanwell", "black_coal"),
        "Tarong North": ("QLD1", "TARONGN", "Stanwell", "black_coal"),
        "Kogan Creek": ("QLD1", "KOGANCK", "CS Energy", "black_coal"),
        "Callide B": ("QLD1", "CALLIDE", "CS Energy", "black_coal"),
        "Callide C": ("QLD1", "CALLIDEC", "CS Energy", "black_coal"),
        "Gladstone": ("QLD1", "G/STONE", "CS Energy", "black_coal"),
        "Millmerran": ("QLD1", "MILLMERN", "Other", "black_coal"),
        "Loy Yang A": ("VIC1", "LOYYANGA", "AGL", "brown_coal"),
        "Loy Yang B": ("VIC1", "LOYYB", "Alinta", "brown_coal"),
        "Yallourn": ("VIC1", "YALLOURN", "EnergyAustralia", "brown_coal"),
        "Liddell": ("NSW1", "LIDDELL", "AGL", "black_coal"),
    }

    rows: list[dict[str, Any]] = []
    for _, r in raw.iterrows():
        plant = str(r["PLANT"]).strip()
        if plant not in plant_to_station:
            continue
        region_id, station, portfolio, fuel = plant_to_station[plant]
        w_raw = r.get("RECOMMENDED_MODEL_WEIGHT")
        w_val = float(w_raw) if pd.notna(w_raw) else None
        uncov_lo = float(r["DISCLOSED_UNCOVERED_SHARE_LOW"]) if pd.notna(r["DISCLOSED_UNCOVERED_SHARE_LOW"]) else None
        uncov_hi = float(r["DISCLOSED_UNCOVERED_SHARE_HIGH"]) if pd.notna(r["DISCLOSED_UNCOVERED_SHARE_HIGH"]) else None

        # Derive conservative prior pass-through center & bounds without inventing unverified betas
        if w_val is not None:
            prior_center, prior_lo, prior_hi = w_val, max(0.0, w_val - 0.05), min(1.0, w_val + 0.10)
            if w_val == 0.0:
                prior_lo, prior_hi = 0.0, 0.10
        elif uncov_lo is not None and uncov_hi is not None:
            prior_center = round(0.5 * (uncov_lo + uncov_hi), 4)
            prior_lo, prior_hi = uncov_lo, min(0.50, uncov_hi + 0.10)
        else:
            # Unknown confidential domestic/mixed contracts: regularize loosely around 0.15 [0.0, 0.45]
            prior_center, prior_lo, prior_hi = 0.15, 0.0, 0.45

        rows.append(
            {
                "region_id": region_id,
                "station": station,
                "plant_name": plant,
                "portfolio": portfolio,
                "fuel": fuel,
                "regime_period": str(r["REGIME_PERIOD"]).strip(),
                "export_beta_prior_center": prior_center,
                "export_beta_prior_low": prior_lo,
                "export_beta_prior_high": prior_hi,
                "weight_meaning": str(r.get("WEIGHT_MEANING", "")).strip(),
                "confidence": str(r.get("CONFIDENCE", "")).strip(),
                "source_ids": str(r.get("SOURCE_IDS", "")).strip(),
                "notes": str(r.get("NOTES", "")).strip(),
            }
        )

    out = pd.DataFrame(rows)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dst, index=False)
    return out


def write_roster_artifacts(
    roster_csv: Path | None = None,
    coal_priors_csv: Path | None = None,
) -> dict[str, Any]:
    """Generate and persist station_roster.csv and coal_priors.csv, returning summary counts."""
    dst_roster = roster_csv or (CONFIG_DIR / "station_roster.csv")
    dst_roster.parent.mkdir(parents=True, exist_ok=True)

    roster = build_station_roster()
    roster.to_csv(dst_roster, index=False)
    coal = export_coal_priors(dst_csv=coal_priors_csv)

    active = roster[roster["active_in_stage_a"]].sort_values("valid_to").drop_duplicates("DUID", keep="last")
    flag = active[active["cohort_tier"] == "flagship"]
    resid = active[active["cohort_tier"] == "residual"]

    return {
        "stage_a_start": STAGE_A_START_MONTH,
        "roster_rows": int(len(roster)),
        "active_duids_total": int(len(active)),
        "flagship_stations": int(flag["station"].nunique()),
        "flagship_model_entities": int(flag["model_entity"].nunique()),
        "flagship_duids": int(len(flag)),
        "flagship_mw": float(flag["registered_mw"].sum()),
        "residual_duids": int(len(resid)),
        "residual_pools": int(resid["model_entity"].nunique()),
        "residual_mw": float(resid["registered_mw"].sum()),
        "reporting_buckets": int(active["reporting_bucket"].nunique()),
        "coal_prior_rows": int(len(coal)),
    }
