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

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bidstack.config import (
    CONFIG_DIR,
    DATA_DIR,
    FLAGSHIP_GENTAILER_FUELS,
    FLAGSHIP_GENTAILERS,
    LOCAL_MOUNTS,
    PARTICIPANT_PORTFOLIO_OVERRIDES,
    STAGE_A_START_MONTH,
)
from bidstack.contracts.local_mounts import load_unit_registry
from bidstack.contracts.manifest import sha256_file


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


# Explicit generation-side aliases from the Stage A registry. Never collapse
# a multi-unit station (e.g. WDBESS1 and WDBESS2) by station name or MW.
_SUCCESSORS = {
    "BHBG1": "BHB1", "CAPBES1G": "CAPBES1", "DPNTBG1": "DPNTB1",
    "QBYNBG1": "QBYNB1", "RESS1G": "RESS1", "RIVNBG2": "RIVNB2",
    "WALGRVG1": "WALGRV1", "BBATTERY": "BBATTERY1", "CHBESSG1": "CHBESS1",
    "WANDBG1": "WANDB1", "WDBESSG1": "WDBESS1", "ADPBA1G": "ADPBA1",
    "BOWWBA1G": "BOWWBA1", "CBWWBA1G": "CBWWBA1", "DALNTH01": "DALNTH1",
    "HPRG1": "HPR1", "HVWWBA1G": "HVWWBA1", "LBBG1": "LBB1",
    "TB2BG1": "TB2B1", "TIBG1": "TIB1", "BALBG1": "BALB1",
    "BULBESG1": "BULBES1", "GANNBG1": "GANNB1", "HBESSG1": "HBESS1",
    "PIBESSG1": "PIBESS1", "VBBG1": "VBB1",
}


def reporting_bucket_v25(region_id: str, station: str, fuel: str, portfolio: str = "") -> str:
    """Extend the frozen bucket map without renaming existing identities."""
    if region_id == "TAS1" and fuel in ("solar", "battery"):
        return "TAS1_Solar" if fuel == "solar" else "TAS1_BESS"
    return _assign_reporting_bucket(region_id, station, fuel, portfolio)


def _nem_timestamp(value):
    t = pd.Timestamp(value)
    return t if t.tz is None else t.tz_convert("Etc/GMT-10").tz_localize(None)


def _nem_column(series):
    return pd.to_datetime(series.map(_nem_timestamp)).astype("datetime64[ns]")


def build_dated_registry(roster_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return unit, controller and reporting identities for the v25 research view.

    The frozen CSV has effective dates but no point-in-time registration feed.
    In that case each change is knowable only on its effective date (proxy).
    Supply known_at and optionally end_known_at for independently dated notices.
    The original validity intervals remain available for actual reconciliation.
    """
    r = pd.read_csv(CONFIG_DIR / "station_roster.csv") if roster_df is None else roster_df.copy()
    r = r[r.dispatch_type.isin(["GENERATOR", "BIDIRECTIONAL"])].copy().reset_index(drop=True)
    for c in ("valid_from", "valid_to"):
        r[c] = _nem_column(r[c])
    explicit = "known_at" in r
    r["known_at"] = _nem_column(r.known_at) if explicit else r.valid_from
    if "known_at_basis" not in r:
        r["known_at_basis"] = "provided" if explicit else "effective_date_proxy"
    if "end_known_at" in r:
        r["end_known_at"] = _nem_column(r.end_known_at)
    else:
        r["end_known_at"] = r.known_at if explicit else r.valid_to
    r["registered_mw"] = pd.to_numeric(r.registered_mw, errors="raise")
    if (r[["DUID", "station", "region_id", "participant_id", "fuel"]].isna().any().any()
            or not (r.valid_from < r.valid_to).all() or not np.isfinite(r.registered_mw).all()
            or (r.registered_mw < 0).any()):
        raise ValueError("Invalid dated registration, capacity or controller")
    physical = r.DUID.replace(_SUCCESSORS)
    r["physical_unit_id"] = r.get("physical_unit_id", physical).fillna(physical)
    if "cohort_tier" not in r:
        r["cohort_tier"] = np.where(r.fuel.eq("gas"), "flagship", "residual")
    if "model_entity" not in r:
        r["model_entity"] = pd.NA
    if "reporting_bucket" not in r:
        r["reporting_bucket"] = pd.NA
    # Even the pre-Stage-A controller has a stable station identity.
    yabulu = r.DUID.isin(["YABULU", "YABULU2"]) & r.station.eq("YABULU")
    r.loc[yabulu, "cohort_tier"] = "flagship"
    r.loc[yabulu, "model_entity"] = "QLD1__YABULU__" + r.loc[yabulu, "participant_id"]
    tas = r.region_id.eq("TAS1") & r.fuel.isin(["solar", "battery"])
    r.loc[tas, "cohort_tier"] = "residual"
    for i in r.index[r.reporting_bucket.isna() | tas]:
        row = r.loc[i]
        r.loc[i, "reporting_bucket"] = reporting_bucket_v25(
            row.region_id, row.station, row.fuel, row.get("portfolio_resolved", ""))
    pooled = r.cohort_tier.eq("residual")
    default_entity = r.region_id + "__" + r.station
    default_entity = default_entity.mask(pooled, r.region_id + "__POOL_" + r.fuel)
    r["model_entity"] = r.model_entity.mask(tas | r.model_entity.isna(), default_entity)
    r["reporting_entity"] = r.model_entity.where(pooled, r.region_id + "__" + r.station)
    r["is_vre_pool"] = pooled & r.fuel.isin(["wind", "solar"])
    return r.reset_index(drop=True)


def dated_fleet(
    as_of_date, delivery_dates, roster_df: pd.DataFrame | None = None, *, reconciliation: bool = False,
) -> pd.DataFrame:
    """Materialize one registration per physical unit and NEM delivery day.

    Origin views filter notices independently of [valid_from, valid_to).
    Reconciliation uses the full effective ledger, including late registrations.
    """
    dates = [delivery_dates] if pd.api.types.is_scalar(delivery_dates) else delivery_dates
    dates = pd.DatetimeIndex([_nem_timestamp(x).normalize() for x in dates]).unique().sort_values()
    if dates.hasnans:
        raise ValueError("Missing delivery date")
    r = build_dated_registry(roster_df)
    r["delivery_valid_to"] = r.valid_to
    if not reconciliation:
        origin = _nem_timestamp(as_of_date)
        if pd.isna(origin):
            raise ValueError("An issue time is required for the origin-known fleet")
        known = r.known_at.le(origin)
        for c in ("published_at", "received_at"):
            if c in r:
                known &= _nem_column(r[c]).le(origin)
        r = r.loc[known].copy()
        # A later change must not leak its exit date to an earlier origin.
        unknown_end = r.end_known_at.isna() | r.end_known_at.gt(origin)
        r.loc[unknown_end, "delivery_valid_to"] = pd.Timestamp("2200-01-01")
        r.loc[unknown_end, ["valid_to", "end_known_at"]] = pd.NaT
    d = dates.to_numpy()[None, :]
    i, j = np.nonzero((r.valid_from.to_numpy()[:, None] <= d) &
                      (d < r.delivery_valid_to.to_numpy()[:, None]))
    units = r.iloc[i].copy()
    units["delivery_date"] = dates.take(j)
    key = ["delivery_date", "physical_unit_id"]
    # A BDU and its legacy generation registration can coexist at changeover.
    # Select the successor once. Conflicting simultaneous registrations fail.
    units["_bdu"] = units.dispatch_type.eq("BIDIRECTIONAL")
    rank = [*key, "_bdu", "valid_from", "known_at"]
    if units.duplicated(rank).any():
        raise ValueError("Ambiguous simultaneous physical-unit registrations")
    units = units.sort_values(rank).drop_duplicates(key, keep="last").drop(columns="_bdu")
    if units.duplicated(["delivery_date", "DUID"]).any():
        raise ValueError("A DUID cannot represent two physical units on one day")
    return units.reset_index(drop=True)


def _stage_a_activity(origin: pd.Timestamp) -> pd.DataFrame:
    """Only verified Stage A partitions are eligible. No lookup in the Q3 namespace."""
    root = DATA_DIR.parent / "bidstack_v25_lean" / "stage_a"
    tables = []
    for path in sorted((root / "meta").glob("????_??.json")):
        first = pd.Timestamp(path.stem.replace("_", "-") + "-01")
        if first >= min(origin, pd.Timestamp("2026-07-01")):
            continue
        meta = json.loads(path.read_text(encoding="utf-8"))
        rel = f"unit_daily_activity/{path.stem}.parquet"
        if (meta["population"] != "stage_a" or meta["loss_factor_basis"] != "v2_corrected"
                or sha256_file(root / rel) != meta["outputs"][rel]["sha256"]):
            raise ValueError(f"Unverified Stage A activity for {path.stem}")
        tables.append(pd.read_parquet(root / rel))
    if not tables:
        return pd.DataFrame(columns=["DUID", "calendar_date", "peak_offered_mw"])
    return pd.concat(tables, ignore_index=True)


def _eligible_peaks(history, origin, registry):
    """Positive offered MW is evidence of activity, never proof of future availability."""
    if history.empty:
        return pd.Series(dtype=float)
    date = pd.to_datetime(history.calendar_date)
    if date.dt.tz is not None:
        date = date.dt.tz_convert("Etc/GMT-10").dt.tz_localize(None)
    eligible = date.dt.normalize() < origin.normalize()
    for c in ("known_at", "published_at", "received_at"):
        if c in history:
            eligible &= _nem_column(history[c]).le(origin)
    h = history.loc[eligible].copy()
    value = "peak_offered_mw" if "peak_offered_mw" in h else "offered_mw"
    offers = pd.to_numeric(h[value], errors="raise")
    if not np.isfinite(offers).all() or offers.lt(0).any():
        raise ValueError("Invalid historical offered MW")
    mapping = registry[["DUID", "physical_unit_id"]].drop_duplicates()
    if mapping.DUID.duplicated().any():
        raise ValueError("Conflicting DUID to physical unit mapping")
    physical = h.DUID.map(mapping.set_index("DUID").physical_unit_id)
    return offers.groupby(physical).max()


def _apply_commissioning_priors(units, priors, origin):
    """Apply only a known, explicit MW schedule on its stated delivery interval."""
    p = priors.copy()
    for col in ("known_at", "valid_from", "valid_to", "published_at", "received_at"):
        if col in p:
            p[col] = _nem_column(p[col])
    known = p.known_at.le(origin)
    for col in ("published_at", "received_at"):
        if col in p:
            known &= p[col].le(origin)
    p = p.loc[known, ["DUID", "valid_from", "valid_to", "known_at", "active_mw"]]
    if not (p.valid_from < p.valid_to).all():
        raise ValueError("Invalid commissioning validity")
    match = units[["delivery_date", "DUID", "registered_mw"]].reset_index().merge(p, on="DUID")
    match = match[(match.valid_from <= match.delivery_date) & (match.delivery_date < match.valid_to)]
    if match.duplicated(["index", "known_at"]).any():
        raise ValueError("Ambiguous commissioning priors")
    match = match.sort_values("known_at").drop_duplicates("index", keep="last").set_index("index")
    if (not np.isfinite(match.active_mw.astype(float)).all()
            or not match.active_mw.between(0, match.registered_mw).all()):
        raise ValueError("Commissioning prior outside registered MW")
    units.loc[match.index, "active_mw"] = match.active_mw
    units.loc[match.index, "prior_applied"] = True


def origin_active_fleet_capacity(
    as_of_date, delivery_dates, roster_df: pd.DataFrame | None = None, *,
    history: pd.DataFrame | None = None, commissioning_priors: pd.DataFrame | None = None,
    reconciliation: bool = False,
) -> pd.DataFrame:
    """Daily registered and evidence-supported MW by region and model entity.

    Active MW is the historical peak offered before the origin, capped at the
    current registration, or an explicitly dated commissioning prior. With no
    positive history and no prior we abstain (zero supported MW, registered MW
    separately flagged). The optional reconciliation switch changes membership
    only. Stage A effective-date and observation proxies are retrospective.
    An explicit history may supply DUID, calendar_date, offered_mw and notice
    timestamps. A prior supplies DUID, valid_from, valid_to, known_at, active_mw.
    """
    origin = _nem_timestamp(as_of_date)
    if pd.isna(origin):
        raise ValueError("Missing activity origin")
    registry = build_dated_registry(roster_df)
    units = dated_fleet(origin, delivery_dates, registry, reconciliation=reconciliation)
    if history is None:
        history = _stage_a_activity(origin)
    if not reconciliation:
        known = registry.known_at.le(origin)
        for c in ("published_at", "received_at"):
            if c in registry:
                known &= _nem_column(registry[c]).le(origin)
        registry = registry[known]
    peaks = _eligible_peaks(history, origin, registry)
    observed = units.physical_unit_id.map(peaks)
    units["active_mw"] = np.minimum(units.registered_mw, observed.fillna(0.0))
    units["prior_applied"] = False
    if commissioning_priors is not None and len(commissioning_priors):
        _apply_commissioning_priors(units, commissioning_priors, origin)
    units["cold_start"] = observed.fillna(0.0).eq(0)
    units["no_history"] = observed.isna()
    units["unsupported_mw"] = units.registered_mw.where(units.cold_start & ~units.prior_applied, 0.0)
    units["commissioning_prior_mw"] = units.active_mw.where(units.prior_applied, 0.0)
    keys = ["delivery_date", "region_id", "model_entity"]
    grouped = units.groupby(keys, observed=True, sort=True)
    invariant = ["reporting_bucket", "reporting_entity", "fuel", "cohort_tier"]
    if grouped[invariant].nunique().gt(1).any().any():
        raise ValueError("Inconsistent reporting identity")
    totals = grouped.agg(
        **{c: (c, "first") for c in invariant},
        registered_mw=("registered_mw", "sum"), active_mw=("active_mw", "sum"),
        commissioning_prior_mw=("commissioning_prior_mw", "sum"),
        unsupported_mw=("unsupported_mw", "sum"), unit_count=("physical_unit_id", "size"),
        cold_start_units=("cold_start", "sum"), unknown_history_units=("no_history", "sum"),
        participant_id=("participant_id", "first"), controller_count=("participant_id", "nunique"),
    ).reset_index()
    totals.loc[totals.controller_count.ne(1) | totals.cohort_tier.eq("residual"), "participant_id"] = pd.NA
    totals["as_of_date"] = origin
    totals["fleet_basis"] = "actual_reconciliation" if reconciliation else "origin_known"
    return totals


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
