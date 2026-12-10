"""U2, U3 & U5: Fixed inland solar, structured NOS outage topology, calipered
cross-regional contrast engine (10 drivers x 12 directions x 4 outcomes),
chronological Discovery/Replication verification, multivariate Shapley dominance,
and 2D joint-regime surfaces.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance

from nemic.attribution.common import BLOCKS, GAS_HUB
from nemic.attribution.v2 import (
    ASSET_TO_BORDER,
    ASSET_TO_IC,
    COVERAGE_MONTHS,
    DATA_V1_CORRIDORS,
    DIR_META,
    DISCOVERY_MONTHS,
    REPLICATION_MONTHS,
    ROOT,
    ROUTE_ORDER,
)
from nemic.attribution.v2.binding_repair import repair_month_directional
from nemic.experiments.constraint_pressure_v2 import season_of

HOUR = pd.Timedelta(hours=1)
FIVE = pd.Timedelta(minutes=5)

# Fixed U2: NW VIC / Murray River solar cluster affecting Murraylink (unconditional on setter!)
INLAND_SOLAR_DUIDS = [
    "KARSF1",
    "WEMENSF1",
    "YATSF1",
    "BANNERT1",
    "KARSF2",
    "LIMOSF11",
    "LIMOSF21",
    "GANNW1",
    "GANNSF1",
    "COHUNA1",
    "WINTON1",
    "KIAMSF1",
]
CORE_INLAND_DUIDS = ["KARSF1", "WEMENSF1", "YATSF1"]

DRIVER_SPEC: list[dict[str, str]] = [
    {
        "driver_id": "dest_residual_demand",
        "driver_label": "Destination Residual Demand",
        "layer": "Layer 1 · Own-Border Demand & Thermal",
        "unit": "MW",
        "mechanism": "Higher destination load net of local VRE pulls interconnector flow toward the import limit and lifts destination spot prices.",
    },
    {
        "driver_id": "dest_evening_ramp",
        "driver_label": "Destination 1h Residual Ramp",
        "layer": "Layer 1 · Own-Border Demand & Thermal",
        "unit": "MW/hr",
        "mechanism": "Steep solar-dropoff and evening demand ramps exhaust fast-ramping thermal headroom and compress pre-event corridor margin.",
    },
    {
        "driver_id": "coal_avail_deficit",
        "driver_label": "Thermal Coal Availability Deficit",
        "layer": "Layer 1 · Own-Border Demand & Thermal",
        "unit": "MW offline",
        "mechanism": "Unplanned or planned coal capacity loss raises destination marginal dispatch cost and shifts interconnector flows toward the deficit region.",
    },
    {
        "driver_id": "origin_wind",
        "driver_label": "Origin Region Wind Availability",
        "layer": "Layer 2 · Own-Border VRE & Local Solar",
        "unit": "MW",
        "mechanism": "Origin wind surpluses depress origin spot prices and push exports against thermal, voltage, and stability constraints.",
    },
    {
        "driver_id": "origin_solar",
        "driver_label": "Origin Solar / NW VIC Inland Solar",
        "layer": "Layer 2 · Own-Border VRE & Local Solar",
        "unit": "MW",
        "mechanism": "Midday utility solar creates negative-price loss inversions, backfeed pressure, and local NW VIC LHS clamping on Murraylink and QNI.",
    },
    {
        "driver_id": "third_region_vre",
        "driver_label": "Third-Region VRE Spillover",
        "layer": "Layer 3 · Cross-Regional & Parallel Spillovers",
        "unit": "MW",
        "mechanism": "Remote wind or solar surges in a non-adjacent region re-route multi-border flows across the eastern spine (e.g. SA/VIC wind shifting QNI and Basslink).",
    },
    {
        "driver_id": "competing_border_flow",
        "driver_label": "Competing-Border Flow Substitution",
        "layer": "Layer 3 · Cross-Regional & Parallel Spillovers",
        "unit": "MW",
        "mechanism": "Import flow on a competing corridor into the shared sink region either relieves or crowds the corridor (e.g. VNI vs QNI into NSW; VNI vs Heywood into VIC/SA).",
    },
    {
        "driver_id": "multi_region_coincidence",
        "driver_label": "Joint Multi-Region Load Coincidence",
        "layer": "Layer 3 · Cross-Regional & Parallel Spillovers",
        "unit": "z-score",
        "mechanism": "Simultaneous high residual demand across neighbouring states eliminates surplus export buffers and amplifies extreme spread spikes.",
    },
    {
        "driver_id": "nos_outage_active",
        "driver_label": "Active NOS Transmission Outage",
        "layer": "Layer 4 · Network Topology, Storage & Gas",
        "unit": "Active vs Normal",
        "mechanism": "Invoked planned or forced transmission outage equations step down transfer limits abruptly, causing limit-led contractions and N-1-1 compounding.",
    },
    {
        "driver_id": "bess_net_diff",
        "driver_label": "BESS Net Discharge Differential",
        "layer": "Layer 4 · Network Topology, Storage & Gas",
        "unit": "MW",
        "mechanism": "Five-minute battery charging at midday and rapid evening discharge reshape peak ramps and set marginal regional prices across NSW, VIC, and SA.",
    },
]


@lru_cache(maxsize=1)
def _load_gas_daily() -> pd.DataFrame:
    p = ROOT / "reports" / "congestion_attribution_v1" / "evidence" / "context" / "gas_daily.csv"
    x = pd.read_csv(p, parse_dates=["date"])
    x = x.drop_duplicates(["date", "series"], keep="last")
    return x.pivot(index="date", columns="series", values="value").sort_index()


@lru_cache(maxsize=1)
def _load_nos_hourly_flags() -> dict[str, pd.Series]:
    """Structured NOS outage count per (asset, hour) across Sep 2024 - Jun 2026.

    Replaces v1's brittle exact semicolon-joined topology string with a structured
    count of active verified NOS outage sets affecting each corridor's constraints.
    """
    sets = pd.read_parquet(ROOT / "data" / "nos_regime_v1" / "episode_sets.parquet")
    outages = pd.read_parquet(
        ROOT / "data" / "line_outage_risk_v1" / "outage_ledger.parquet",
        columns=["OUTAGEID", "actual_start", "actual_end", "verified", "withdrawn"],
    )
    z = sets.merge(
        outages[outages["verified"].astype(bool) & ~outages["withdrawn"].astype(bool)].dropna(
            subset=["actual_start", "actual_end"]
        ),
        on="OUTAGEID",
    )
    z["begin"] = z[["set_start", "actual_start"]].max(axis=1)
    z["end"] = z[["set_end", "actual_end"]].min(axis=1)
    z = z[z["end"] > z["begin"]][["GENCONSETID", "begin", "end"]].drop_duplicates()

    t0 = pd.Timestamp("2024-09-01 00:00:00")
    t1 = pd.Timestamp("2026-07-01 00:00:00")
    hours = pd.date_range(t0, t1 - HOUR, freq="h")
    h_vals = hours.values

    slug_map = {
        "QNI": "qni",
        "Directlink": "directlink",
        "VNI": "vni",
        "Heywood": "vsa",
        "Murraylink": "murraylink",
        "Basslink": "basslink",
    }
    out: dict[str, pd.Series] = {}
    for asset, slug in slug_map.items():
        st_dir = ROOT / f"data/constraint_{slug}_2y/standing"
        iv = pd.read_parquet(
            st_dir / "GENCONSETINVOKE.parquet",
            columns=["GENCONSETID", "STARTINTERVALDATETIME", "ENDINTERVALDATETIME"],
        )
        for col in ("STARTINTERVALDATETIME", "ENDINTERVALDATETIME"):
            iv[col] = pd.to_datetime(
                iv[col].replace({"9999/12/31 00:00:00": "2099/12/31 00:00:00", "": None}), errors="coerce"
            )
        iv = iv[iv["STARTINTERVALDATETIME"].le(t1) & (iv["ENDINTERVALDATETIME"].isna() | iv["ENDINTERVALDATETIME"].ge(t0))]
        # Filter to sets that actually touch this interconnector's standing factors
        fac = pd.read_parquet(
            st_dir / "SPDINTERCONNECTORCONSTRAINT.parquet",
            columns=["INTERCONNECTORID", "GENCONID", "FACTOR"],
        )
        ic_id = ASSET_TO_IC[asset]
        rel_ids = set(fac.loc[(fac["INTERCONNECTORID"] == ic_id) & (pd.to_numeric(fac["FACTOR"], errors="coerce") != 0), "GENCONID"])
        mem = pd.read_parquet(st_dir / "GENCONSET.parquet", columns=["GENCONSETID", "GENCONID"])
        rel_sets = set(mem.loc[mem["GENCONID"].isin(rel_ids), "GENCONSETID"])

        # Build boolean hour masks separately for z (verified NOS episodes) and iv (invocations)
        # then bitwise-AND per GENCONSETID to avoid any many-to-many Cartesian explosion!
        z_rel = z[z["GENCONSETID"].isin(rel_sets)]
        iv_rel = iv[iv["GENCONSETID"].isin(rel_sets)]
        common_sets = set(z_rel["GENCONSETID"]).intersection(set(iv_rel["GENCONSETID"]))
        z_groups = {k: g for k, g in z_rel[z_rel["GENCONSETID"].isin(common_sets)].groupby("GENCONSETID")}
        iv_groups = {k: g for k, g in iv_rel[iv_rel["GENCONSETID"].isin(common_sets)].groupby("GENCONSETID")}

        counts = np.zeros(len(hours), dtype=np.int16)
        n_hrs = len(hours)
        for sid in common_sets:
            z_mask = np.zeros(n_hrs, dtype=bool)
            for s_ts, e_ts in zip(z_groups[sid]["begin"].to_numpy(), z_groups[sid]["end"].to_numpy()):
                lo = int(np.searchsorted(h_vals, s_ts, side="left"))
                hi = int(np.searchsorted(h_vals, e_ts, side="left"))
                if hi > lo:
                    z_mask[lo:hi] = True
            if not z_mask.any():
                continue
            iv_mask = np.zeros(n_hrs, dtype=bool)
            end_arr = iv_groups[sid]["ENDINTERVALDATETIME"].fillna(t1).to_numpy()
            for s_ts, e_ts in zip(iv_groups[sid]["STARTINTERVALDATETIME"].to_numpy(), end_arr):
                lo = int(np.searchsorted(h_vals, s_ts, side="left"))
                hi = int(np.searchsorted(h_vals, e_ts, side="left"))
                if hi > lo:
                    iv_mask[lo:hi] = True
            counts += (z_mask & iv_mask).astype(np.int16)
        out[asset] = pd.Series(counts, index=hours, name="nos_active_sets")
    return out


def build_unified_hourly_panel() -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build the 22-month repaired 5-region + 12-direction hourly panel."""
    import time as _t
    _t0 = _t.time()
    gas_daily = _load_gas_daily()
    nos_flags = _load_nos_hourly_flags()
    print(f"      -> NOS hourly flags ready in {_t.time()-_t0:.1f}s", flush=True)

    regional_months: list[pd.DataFrame] = []
    dir_months: list[pd.DataFrame] = []
    inland_solar_audit_rows: list[dict[str, Any]] = []

    for ym in COVERAGE_MONTHS:
        # 1. Regional 5-min endpoints -> hourly means + 5-min BESS ramp metric
        ep = pd.read_parquet(DATA_V1_CORRIDORS / ym / "endpoints.parquet")
        ep["hour"] = (ep["time"] - FIVE).dt.floor("h")
        ep["bess_net"] = ep["bdu_discharge"].fillna(0.0) - ep["bdu_charge"].fillna(0.0)
        ep = ep.sort_values(["region", "time"])
        ep["bess_ramp_5m"] = ep.groupby("region")["bess_net"].diff().abs()
        reg_h = (
            ep.groupby(["region", "hour"], as_index=False)
            .agg(
                demand=("demand", "mean"),
                residual=("residual", "mean"),
                wind_avail=("wind_available", "mean"),
                solar_avail=("solar_available", "mean"),
                wind=("wind", "mean"),
                solar=("solar", "mean"),
                bess_net=("bess_net", "mean"),
                bess_ramp_5m_max=("bess_ramp_5m", "max"),
                storage_mwh=("reported_storage_mwh", "mean"),
            )
        )

        # 2. Units -> hourly fuel availability (coal, gas, hydro, battery) + FIXED U2 inland solar!
        u = pd.read_parquet(
            DATA_V1_CORRIDORS / ym / "units.parquet",
            columns=["DUID", "hour_start", "available_mw", "net_mw", "region", "fuel"],
        )
        u["fuel_grp"] = u["fuel"].replace({"brown_coal": "coal", "black_coal": "coal"})
        fuel_h = (
            u[u["fuel_grp"].isin(["coal", "gas", "hydro", "battery"])]
            .groupby(["region", "hour_start", "fuel_grp"], observed=True)
            .agg(avail=("available_mw", "sum"), net=("net_mw", "sum"))
            .unstack("fuel_grp", fill_value=0.0)
        )
        fuel_h.columns = [f"{a}_{b}" for a, b in fuel_h.columns]
        fuel_h = fuel_h.reset_index().rename(columns={"hour_start": "hour"})
        reg_h = reg_h.merge(fuel_h, on=["region", "hour"], how="left")
        for c in ["avail_coal", "avail_gas", "net_coal", "net_gas", "net_hydro", "net_battery"]:
            if c not in reg_h.columns:
                reg_h[c] = 0.0
            reg_h[c] = reg_h[c].fillna(0.0)

        # FIXED U2: Unconditional NW VIC / Murray River inland solar availability (core 3 DUIDs + broader cluster)
        u_core = u[u["DUID"].isin(CORE_INLAND_DUIDS)].groupby("hour_start")["available_mw"].sum()
        u_broad = u[u["DUID"].isin(INLAND_SOLAR_DUIDS)].groupby("hour_start")["available_mw"].sum()
        hrs_m = sorted(reg_h["hour"].unique())
        midday_hrs = [h for h in hrs_m if 9 <= h.hour <= 15]
        inland_solar_audit_rows.append(
            {
                "ym": ym,
                "midday_hours_total": len(midday_hrs),
                "core3_observed_midday_hours": int(u_core.reindex(midday_hrs).notna().sum()),
                "broad12_observed_midday_hours": int(u_broad.reindex(midday_hrs).notna().sum()),
                "core3_mean_midday_mw": float(u_core.reindex(midday_hrs).mean()),
                "broad12_mean_midday_mw": float(u_broad.reindex(midday_hrs).mean()),
            }
        )
        inland_df = pd.DataFrame({"hour": hrs_m})
        inland_df["nwvic_inland_solar_core3"] = u_core.reindex(hrs_m).fillna(0.0).to_numpy()
        inland_df["nwvic_inland_solar_cluster"] = u_broad.reindex(hrs_m).fillna(0.0).to_numpy()

        # Pivot regional panel wide so EVERY direction sees ALL 5 regions!
        reg_wide = reg_h.pivot(index="hour", columns="region")
        reg_wide.columns = [f"{r}_{c}" for c, r in reg_wide.columns]
        reg_wide = reg_wide.reset_index().merge(inland_df, on="hour", how="left")
        regional_months.append(reg_wide)

        # 3. Repaired directional 5-min -> hourly
        df = repair_month_directional(ym)
        pp = pd.read_parquet(DATA_V1_CORRIDORS / ym / "pools.parquet", columns=["time", "direction", "positive_cash", "negative_cash", "signed_cash"])
        df["hour"] = (df["time"] - FIVE).dt.floor("h")
        pp["hour"] = (pp["time"] - FIVE).dt.floor("h")

        p_h = pp.groupby(["direction", "hour"], as_index=False)[["positive_cash", "negative_cash", "signed_cash"]].sum()
        df["is_nrm_int"] = (df["v2_tier"] == "nrm_discretionary_clamp").astype(np.int8)
        d_h = (
            df.groupby(["asset", "direction", "hour"], as_index=False)
            .agg(
                known_5m=("v2_binding", "count"),
                bind_share=("v2_binding", "mean"),
                onset_count=("v2_onset", "sum"),
                flow_mw=("flow", "mean"),
                limit_mw=("limit", "mean"),
                headroom_mw=("headroom", "mean"),
                spread=("spread", "mean"),
                origin_price=("origin_price", "mean"),
                dest_price=("destination_price", "mean"),
                nrm_5m=("is_nrm_int", "sum"),
            )
        )
        d_h = d_h.merge(p_h, on=["direction", "hour"], how="left")
        d_h["ym"] = ym
        dir_months.append(d_h)

    reg_all = pd.concat(regional_months, ignore_index=True).sort_values("hour").reset_index(drop=True)
    # Compute 1-hour ramps, 30-day rolling P90 coal availability deficit, and z-scores strictly causally (rolling/expanding)
    for r in ["QLD", "NSW", "VIC", "SA", "TAS"]:
        reg_all[f"{r}_residual_ramp"] = reg_all[f"{r}_residual"] - reg_all[f"{r}_residual"].shift(1)
        reg_all[f"{r}_vre_avail"] = reg_all[f"{r}_wind_avail"] + reg_all[f"{r}_solar_avail"]
        if f"{r}_avail_coal" in reg_all.columns and reg_all[f"{r}_avail_coal"].max() > 100:
            # Causal trailing 30-day (720h) P90 coal reference -> positive deficit = MW offline!
            ref_coal = reg_all[f"{r}_avail_coal"].rolling(720, min_periods=48).quantile(0.90)
            reg_all[f"{r}_coal_deficit"] = (ref_coal - reg_all[f"{r}_avail_coal"]).clip(lower=0.0).fillna(0.0)
        else:
            reg_all[f"{r}_coal_deficit"] = 0.0
        # Standardised residual demand (using full discovery-window mean/std to avoid lookahead into replication)
        disc_mask = reg_all["hour"] < pd.Timestamp("2025-07-01")
        mu = float(reg_all.loc[disc_mask, f"{r}_residual"].mean())
        sd = float(reg_all.loc[disc_mask, f"{r}_residual"].std()) or 1.0
        reg_all[f"{r}_res_z"] = (reg_all[f"{r}_residual"] - mu) / sd

    # Add gas daily hub prices (aligned to NEM gas day 06:00-06:00)
    gas_day = (reg_all["hour"] - pd.Timedelta(hours=6)).dt.normalize()
    for r, hub in GAS_HUB.items():
        if hub in gas_daily.columns:
            reg_all[f"{r}_gas_price"] = gas_daily[hub].reindex(gas_day).ffill().to_numpy()

    dir_all = pd.concat(dir_months, ignore_index=True).sort_values(["asset", "direction", "hour"]).reset_index(drop=True)

    # Also pivot key corridor flows onto hour so every direction has competing-border flows!
    flow_piv = dir_all.pivot_table(index="hour", columns=["asset", "direction"], values="flow_mw")
    # Build clean net flows for competing borders:
    # VNI_to_NSW = flow_mw of (VNI, VICNSW); QNI_to_NSW = flow_mw of (QNI, QLDNSW); Heywood_to_VIC = flow_mw of (Heywood, SAVIC)
    comp_flows = pd.DataFrame(index=flow_piv.index)
    comp_flows["vni_to_nsw_mw"] = flow_piv[("VNI", "VICNSW")]
    comp_flows["qni_to_nsw_mw"] = flow_piv[("QNI", "QLDNSW")]
    comp_flows["heywood_to_vic_mw"] = flow_piv[("Heywood", "SAVIC")]
    comp_flows["heywood_to_sa_mw"] = flow_piv[("Heywood", "VICSA")]
    comp_flows["vni_to_vic_mw"] = flow_piv[("VNI", "NSWVIC")]
    comp_flows["basslink_to_vic_mw"] = flow_piv[("Basslink", "TASVIC")]
    comp_flows = comp_flows.reset_index()

    panel = dir_all.merge(reg_all, on="hour", how="left").merge(comp_flows, on="hour", how="left")

    # Attach pre-hour headroom & structured NOS outage active count
    panel = panel.sort_values(["asset", "direction", "hour"]).reset_index(drop=True)
    panel["pre_headroom_mw"] = panel.groupby(["asset", "direction"])["headroom_mw"].shift(1)
    nos_arr = np.zeros(len(panel), dtype=np.int16)
    for asset, s in nos_flags.items():
        m = panel["asset"] == asset
        nos_arr[m] = s.reindex(panel.loc[m, "hour"]).fillna(0).astype(np.int16).to_numpy()
    panel["nos_active_sets"] = nos_arr
    panel["nos_outage_active"] = (panel["nos_active_sets"] > 0).astype(float)

    # Calendar / split metadata
    panel["border"] = panel["asset"].map(ASSET_TO_BORDER)
    panel["origin"] = panel["direction"].map(lambda d: DIR_META[d][0])
    panel["dest"] = panel["direction"].map(lambda d: DIR_META[d][1])
    panel["hod"] = panel["hour"].dt.hour
    panel["block"] = panel["hod"].map(BLOCKS)
    panel["season"] = season_of(pd.DatetimeIndex(panel["hour"]))
    panel["weekend"] = (panel["hour"].dt.weekday >= 5).astype(int)
    panel["day"] = panel["hour"].dt.normalize()
    panel["split"] = np.where(
        panel["ym"].isin(DISCOVERY_MONTHS),
        "discovery",
        np.where(panel["ym"].isin(REPLICATION_MONTHS), "replication", "bridge"),
    )

    # Assign the 10 unified cross-regional driver columns for every row!
    def _build_route_drivers(df_route: pd.DataFrame) -> pd.DataFrame:
        asset = df_route["asset"].iloc[0]
        direction = df_route["direction"].iloc[0]
        orig, dest, _, border = DIR_META[direction]
        g = df_route.copy()

        g["drv_dest_residual_demand"] = g[f"{dest}_residual"]
        g["drv_dest_evening_ramp"] = g[f"{dest}_residual_ramp"]

        # Coal deficit: use destination coal deficit if dest has coal, else origin coal deficit (or VIC for SA/TAS!)
        if dest in ("NSW", "QLD", "VIC"):
            g["drv_coal_avail_deficit"] = g[f"{dest}_coal_deficit"]
        elif orig in ("NSW", "QLD", "VIC"):
            g["drv_coal_avail_deficit"] = g[f"{orig}_coal_deficit"]
        else:
            g["drv_coal_avail_deficit"] = g["VIC_coal_deficit"]

        g["drv_origin_wind"] = g[f"{orig}_wind_avail"]
        # FIXED U2: On Murraylink VIC->SA, use the repaired unconditional NW VIC inland solar cluster!
        if asset == "Murraylink" and orig == "VIC":
            g["drv_origin_solar"] = g["nwvic_inland_solar_cluster"]
        else:
            g["drv_origin_solar"] = g[f"{orig}_solar_avail"]

        # Layer 3: True Third-Region VRE Spillover & Competing-Border Substitution & Multi-Region Coincidence
        if border == "Northern Border":
            # Non-adjacent southern VRE (VIC+SA wind) drives VNI north -> displaces QNI south / shifts NSW-QLD balance!
            g["drv_third_region_vre"] = g["VIC_wind_avail"] + g["SA_wind_avail"]
            g["drv_competing_border_flow"] = g["vni_to_nsw_mw"]
            g["drv_multi_region_coincidence"] = 0.5 * (g["QLD_res_z"] + g["NSW_res_z"]) + 0.35 * g["VIC_res_z"]
        elif border == "Central Spine":
            # SA wind + QLD solar are non-adjacent third-region VRE feeding VNI's endpoints!
            g["drv_third_region_vre"] = g["SA_wind_avail"] + g["QLD_solar_avail"]
            g["drv_competing_border_flow"] = g["qni_to_nsw_mw"]
            g["drv_multi_region_coincidence"] = 0.5 * (g["VIC_res_z"] + g["NSW_res_z"]) + 0.35 * g["QLD_res_z"]
        elif border == "Southern Ring":
            # NSW + QLD VRE and VNI south/north flows re-route Victorian surplus to/from SA!
            g["drv_third_region_vre"] = g["NSW_vre_avail"] + g["QLD_solar_avail"]
            g["drv_competing_border_flow"] = g["vni_to_vic_mw"]
            g["drv_multi_region_coincidence"] = 0.5 * (g["SA_res_z"] + g["VIC_res_z"]) + 0.35 * g["NSW_res_z"]
        else:  # Bass Strait
            # SA wind spills through Heywood into VIC, depressing VIC prices and swinging Basslink south!
            g["drv_third_region_vre"] = g["SA_wind_avail"] + g["NSW_wind_avail"]
            g["drv_competing_border_flow"] = g["heywood_to_vic_mw"]
            g["drv_multi_region_coincidence"] = 0.5 * (g["TAS_res_z"] + g["VIC_res_z"]) + 0.35 * g["SA_res_z"]

        g["drv_nos_outage_active"] = g["nos_outage_active"]
        g["drv_bess_net_diff"] = g[f"{orig}_bess_net"] - g[f"{dest}_bess_net"]
        g["gas_basis"] = g[f"{orig}_gas_price"] - g[f"{dest}_gas_price"]
        # Pre-event controls for calipered matching (opposite-end demand + pre-headroom)
        g["ctrl_orig_demand"] = g[f"{orig}_demand"]
        g["ctrl_dest_demand"] = g[f"{dest}_demand"]
        return g

    chunks = [_build_route_drivers(g) for _, g in panel.groupby(["asset", "direction"], sort=False)]
    panel = pd.concat(chunks, ignore_index=True)

    inland_df_audit = pd.DataFrame(inland_solar_audit_rows)
    inland_summary = {
        "total_midday_hours": int(inland_df_audit["midday_hours_total"].sum()),
        "v1_usable_midday_hours": 18,  # audited from v1 corridor_primary.csv (4 discovery + 14 replication)
        "v2_core3_observed_midday_hours": int(inland_df_audit["core3_observed_midday_hours"].sum()),
        "v2_broad12_observed_midday_hours": int(inland_df_audit["broad12_observed_midday_hours"].sum()),
        "v2_core3_mean_midday_mw": float(inland_df_audit["core3_mean_midday_mw"].mean()),
        "v2_broad12_mean_midday_mw": float(inland_df_audit["broad12_mean_midday_mw"].mean()),
    }
    return panel, inland_summary


def _block_bootstrap_ci(vals_diff: np.ndarray, days: np.ndarray, n_boot: int = 300, seed: int = 42) -> tuple[float, float]:
    """7-day block bootstrap 95% CI on matched pair differences."""
    if len(vals_diff) < 10:
        return (np.nan, np.nan)
    # Group pair differences by calendar week (7-day blocks)
    d_int = (pd.to_datetime(days) - pd.Timestamp("2024-09-01")).days // 7
    df_b = pd.DataFrame({"wk": d_int, "v": vals_diff})
    grp = df_b.groupby("wk")["v"].agg(["sum", "count"])
    sums = grp["sum"].to_numpy()
    cnts = grp["count"].to_numpy()
    n_wk = len(sums)
    if n_wk < 3:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_wk, size=(n_boot, n_wk))
    boot_means = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    return float(np.percentile(boot_means, 2.5)), float(np.percentile(boot_means, 97.5))


def _calipered_block_contrast(
    df: pd.DataFrame,
    driver_col: str,
    is_binary: bool,
    caliper: float = 0.80,
) -> dict[str, Any]:
    """Match High (>=P75 within season/block, or 1) vs Low (<=P25, or 0) hours
    within identical (season, block, weekend) strata using calipered standardized
    nearest-neighbour matching on pre-event controls. Audits match rate & max |SMD|.
    """
    sub = df.dropna(subset=[driver_col, "bind_share", "flow_mw", "spread", "positive_cash", "pre_headroom_mw"]).copy()
    # Restrict solar drivers to daytime hours (08:00-17:00) where solar is physically active
    if driver_col == "drv_origin_solar":
        sub = sub[sub["hod"].between(8, 17)].copy()
    if len(sub) < 120:
        return {"n_treated": 0, "n_matched": 0, "match_rate_pct": 0.0, "max_smd": np.nan}

    if is_binary:
        sub["grp"] = np.where(sub[driver_col] >= 0.5, 1, 0)
        strata_cols = ["season", "block", "weekend"]
        ctrl_cols = ["ctrl_dest_demand", "ctrl_orig_demand"]
    else:
        # Compute P25 and P75 within (season, block) so contrasts reflect genuine meteorological/market shifts
        q25 = sub.groupby(["season", "block"])[driver_col].transform(lambda s: s.quantile(0.25))
        q75 = sub.groupby(["season", "block"])[driver_col].transform(lambda s: s.quantile(0.75))
        # Guard against zero-variance drivers (e.g. coal deficit == 0 on >75% of hours)
        if (q75 <= q25).mean() > 0.5:
            pos_mask = sub[driver_col] > 0
            if pos_mask.sum() < 40:
                return {"n_treated": 0, "n_matched": 0, "match_rate_pct": 0.0, "max_smd": np.nan}
            thresh = float(sub.loc[pos_mask, driver_col].quantile(0.50))
            sub["grp"] = np.where(sub[driver_col] >= thresh, 1, np.where(sub[driver_col] <= 1e-6, 0, -1))
        else:
            sub["grp"] = np.where(sub[driver_col] >= q75, 1, np.where(sub[driver_col] <= q25, 0, -1))
        sub = sub[sub["grp"] >= 0].copy()
        strata_cols = ["season", "block", "weekend", "nos_outage_active"]
        # Choose non-collinear controls so we don't condition away the treatment itself!
        if driver_col in ("drv_dest_residual_demand", "drv_multi_region_coincidence"):
            ctrl_cols = ["pre_headroom_mw"]
        elif driver_col in ("drv_origin_wind", "drv_origin_solar"):
            ctrl_cols = ["ctrl_dest_demand", "pre_headroom_mw"]
        else:
            ctrl_cols = ["ctrl_dest_demand", "ctrl_orig_demand", "pre_headroom_mw"]

    # Standardize controls globally for caliper distance
    z_cols = []
    for c in ctrl_cols:
        sd = float(sub[c].std())
        if sd > 1e-9:
            zc = f"_z_{c}"
            sub[zc] = (sub[c] - float(sub[c].mean())) / sd
            z_cols.append(zc)
    if not z_cols:
        return {"n_treated": 0, "n_matched": 0, "match_rate_pct": 0.0, "max_smd": np.nan}

    tr_idx_list, ct_idx_list = [], []
    n_treated_total = int((sub["grp"] == 1).sum())
    for _, st in sub.groupby(strata_cols, sort=False):
        tr = st[st["grp"] == 1]
        ct = st[st["grp"] == 0]
        if len(tr) == 0 or len(ct) == 0:
            continue
        T = tr[z_cols].to_numpy()
        C = ct[z_cols].to_numpy()
        # Vectorized squared Euclidean distance normalized by sqrt(d)
        # Process in chunks if large to keep memory tiny
        t_indices = tr.index.to_numpy()
        c_indices = ct.index.to_numpy()
        d_scale = np.sqrt(len(z_cols))
        for start in range(0, len(T), 512):
            Tb = T[start : start + 512]
            diff = Tb[:, None, :] - C[None, :, :]
            dist = np.sqrt(np.sum(diff * diff, axis=2)) / d_scale
            best_j = np.argmin(dist, axis=1)
            best_d = dist[np.arange(len(Tb)), best_j]
            ok = best_d <= caliper
            if ok.any():
                tr_idx_list.append(t_indices[start : start + 512][ok])
                ct_idx_list.append(c_indices[best_j[ok]])

    if not tr_idx_list:
        return {"n_treated": n_treated_total, "n_matched": 0, "match_rate_pct": 0.0, "max_smd": np.nan}

    ti = np.concatenate(tr_idx_list)
    ci = np.concatenate(ct_idx_list)
    tr_m = sub.loc[ti]
    ct_m = sub.loc[ci]

    # Audit post-match standardized mean difference (max |SMD|)
    smds = []
    for c in ctrl_cols:
        v_t = tr_m[c].to_numpy()
        v_c = ct_m[c].to_numpy()
        pooled_sd = np.sqrt(0.5 * (np.var(v_t) + np.var(v_c)))
        smds.append(abs(float(np.mean(v_t) - np.mean(v_c))) / pooled_sd if pooled_sd > 1e-9 else 0.0)
    max_smd = max(smds) if smds else 0.0

    drv_delta = float((tr_m[driver_col].to_numpy() - ct_m[driver_col].to_numpy()).mean())
    d_bind = 100.0 * (tr_m["bind_share"].to_numpy() - ct_m["bind_share"].to_numpy())  # percentage points
    d_flow = tr_m["flow_mw"].to_numpy() - ct_m["flow_mw"].to_numpy()
    d_spread = tr_m["spread"].to_numpy() - ct_m["spread"].to_numpy()
    d_cash = tr_m["positive_cash"].to_numpy() - ct_m["positive_cash"].to_numpy()
    days = tr_m["day"].to_numpy()

    b_lo, b_hi = _block_bootstrap_ci(d_bind, days)
    f_lo, f_hi = _block_bootstrap_ci(d_flow, days)
    s_lo, s_hi = _block_bootstrap_ci(d_spread, days)
    c_lo, c_hi = _block_bootstrap_ci(d_cash, days)

    return {
        "n_treated": n_treated_total,
        "n_matched": int(len(ti)),
        "match_rate_pct": round(100.0 * len(ti) / max(n_treated_total, 1), 1),
        "max_smd": round(max_smd, 4),
        "driver_delta": round(drv_delta, 2),
        "bind_pp": round(float(np.mean(d_bind)), 2),
        "bind_ci_lo": round(b_lo, 2) if np.isfinite(b_lo) else np.nan,
        "bind_ci_hi": round(b_hi, 2) if np.isfinite(b_hi) else np.nan,
        "flow_mw": round(float(np.mean(d_flow)), 1),
        "flow_ci_lo": round(f_lo, 1) if np.isfinite(f_lo) else np.nan,
        "flow_ci_hi": round(f_hi, 1) if np.isfinite(f_hi) else np.nan,
        "spread_aud": round(float(np.mean(d_spread)), 2),
        "spread_ci_lo": round(s_lo, 2) if np.isfinite(s_lo) else np.nan,
        "spread_ci_hi": round(s_hi, 2) if np.isfinite(s_hi) else np.nan,
        "cash_aud_hr": round(float(np.mean(d_cash)), 0),
        "cash_ci_lo": round(c_lo, 0) if np.isfinite(c_lo) else np.nan,
        "cash_ci_hi": round(c_hi, 0) if np.isfinite(c_hi) else np.nan,
    }


def run_cross_regional_driver_engine(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Run U2+U3 calipered contrast matrix + U5 multivariate Shapley & joint regimes."""
    import time as _t
    _t0 = _t.time()
    print(f"      -> Panel built ({len(panel):,} rows); running 120 calipered contrasts...", flush=True)
    matrix_rows: list[dict[str, Any]] = []

    for asset, direction in ROUTE_ORDER:
        g = panel[(panel["asset"] == asset) & (panel["direction"] == direction)]
        g_disc = g[g["split"] == "discovery"]
        g_repl = g[g["split"] == "replication"]
        border = ASSET_TO_BORDER[asset]

        for spec in DRIVER_SPEC:
            did = spec["driver_id"]
            col = f"drv_{did}"
            is_bin = did == "nos_outage_active"

            full_res = _calipered_block_contrast(g, col, is_bin)
            disc_res = _calipered_block_contrast(g_disc, col, is_bin)
            repl_res = _calipered_block_contrast(g_repl, col, is_bin)

            # Determine replication status (same sign & CI excludes zero on at least one of bind_pp or spread_aud in both splits!)
            def _sig_dir(res: dict[str, Any], key: str) -> int:
                lo, hi = res.get(f"{key}_ci_lo", np.nan), res.get(f"{key}_ci_hi", np.nan)
                if not (np.isfinite(lo) and np.isfinite(hi)):
                    return 0
                if lo > 0:
                    return 1
                if hi < 0:
                    return -1
                return 0

            b_disc, b_repl = _sig_dir(disc_res, "bind"), _sig_dir(repl_res, "bind")
            s_disc, s_repl = _sig_dir(disc_res, "spread"), _sig_dir(repl_res, "spread")
            f_disc, f_repl = _sig_dir(disc_res, "flow"), _sig_dir(repl_res, "flow")

            replicated_bind = (b_disc != 0) and (b_disc == b_repl)
            replicated_spread = (s_disc != 0) and (s_disc == s_repl)
            replicated_flow = (f_disc != 0) and (f_disc == f_repl)
            def balanced(res):
                return res.get("max_smd", np.nan) <= 0.15 and res["match_rate_pct"] >= 50 and res["n_matched"] >= 40

            balance_ok = all(balanced(res) for res in (full_res, disc_res, repl_res))
            cash_disc, cash_repl = _sig_dir(disc_res, "cash"), _sig_dir(repl_res, "cash")
            replicated_cash = cash_disc != 0 and cash_disc == cash_repl
            if full_res["n_matched"] < 40:
                status = "Sparse / Low Support"
            elif not balance_ok:
                status = "Insufficient match balance or support"
            elif replicated_bind and replicated_spread:
                status = "Replicated (Binding + Spread)"
            elif replicated_bind:
                status = "Replicated (Binding)"
            elif replicated_cash:
                status = "Replicated (Cash)"
            elif replicated_spread or replicated_flow:
                status = "Replicated (Flow / Spread)"
            elif (disc_res.get("bind_pp", 0) * repl_res.get("bind_pp", 0)) > 0 and abs(full_res.get("bind_pp", 0)) >= 2.0:
                status = "Directionally Consistent"
            else:
                status = "Mixed / Regime-Dependent"

            matrix_rows.append(
                {
                    "border": border,
                    "asset": asset,
                    "direction": direction,
                    "route": f"{asset} ({direction})",
                    "driver_id": did,
                    "driver_label": spec["driver_label"],
                    "layer": spec["layer"],
                    "unit": spec["unit"],
                    "status": status,
                    "balance_ok": balance_ok,
                    **{k: v for k, v in full_res.items()},
                    "disc_bind_pp": disc_res.get("bind_pp", np.nan),
                    "repl_bind_pp": repl_res.get("bind_pp", np.nan),
                    "disc_spread_aud": disc_res.get("spread_aud", np.nan),
                    "repl_spread_aud": repl_res.get("spread_aud", np.nan),
                    "disc_flow_mw": disc_res.get("flow_mw", np.nan),
                    "repl_flow_mw": repl_res.get("flow_mw", np.nan),
                    "replicated_any": balance_ok and any((replicated_bind, replicated_spread, replicated_flow, replicated_cash)),
                    **{f"{split}_{k}": res.get(k, np.nan) for split, res in (("disc", disc_res), ("repl", repl_res))
                       for k in ("n_matched", "match_rate_pct", "max_smd", "cash_aud_hr", "bind_ci_lo", "bind_ci_hi", "spread_ci_lo", "spread_ci_hi", "flow_ci_lo", "flow_ci_hi", "cash_ci_lo", "cash_ci_hi")},
                    **{f"replicated_{k}": balance_ok and flag for k, flag in (("binding", replicated_bind), ("spread", replicated_spread), ("flow", replicated_flow), ("cash", replicated_cash))},
                }
            )

    matrix_df = pd.DataFrame(matrix_rows)
    print(f"      -> 120 calipered contrasts done in {_t.time()-_t0:.1f}s; running 24 Shapley models...", flush=True)

    # U5: Chronological Exogenous-Driver Shapley / Permutation Dominance (trained Discovery -> evaluated Replication!)
    # Excludes lagged pre_headroom_mw so autoregressive persistence does not mask exogenous fundamental & cross-regional drivers!
    feature_groups = {
        "Own-Destination Demand & Ramp": ["drv_dest_residual_demand", "drv_dest_evening_ramp"],
        "Thermal Coal Deficit": ["drv_coal_avail_deficit"],
        "Own-Origin VRE (Wind & Solar)": ["drv_origin_wind", "drv_origin_solar"],
        "Third-Region & Competing-Border": [
            "drv_third_region_vre",
            "drv_competing_border_flow",
            "drv_multi_region_coincidence",
        ],
        "NOS Transmission Outage": ["drv_nos_outage_active"],
        "Storage (BESS) & Gas Basis": ["drv_bess_net_diff", "gas_basis"],
    }
    all_feats = [f for fs in feature_groups.values() for f in fs] + ["hod", "weekend"]

    shap_rows: list[dict[str, Any]] = []
    for asset, direction in ROUTE_ORDER:
        g = panel[(panel["asset"] == asset) & (panel["direction"] == direction)].dropna(
            subset=["bind_share", "spread"] + all_feats
        )
        tr = g[g["split"] == "discovery"]
        te = g[g["split"] == "replication"]
        if len(tr) < 500 or len(te) < 500:
            continue

        for target, tlabel in [("bind_share", "Binding Share"), ("spread", "Regional Spread ($/MWh)")]:
            y_tr = tr[target].to_numpy()
            y_te = te[target].to_numpy()
            if target == "spread":
                # Winsorize extreme MPC tails at [-300, 1000] $/MWh for stable variance attribution
                y_tr = np.clip(y_tr, -300.0, 1000.0)
                y_te = np.clip(y_te, -300.0, 1000.0)
            model = HistGradientBoostingRegressor(
                max_depth=4, max_iter=120, learning_rate=0.06, min_samples_leaf=40, l2_regularization=1.0, random_state=42
            )
            model.fit(tr[all_feats], y_tr)
            r2_oos = float(model.score(te[all_feats], y_te))
            # Group permutation importance on chronological out-of-sample Replication window
            pi = permutation_importance(model, te[all_feats], y_te, n_repeats=8, random_state=42)
            imp_map = dict(zip(all_feats, np.maximum(pi.importances_mean, 0.0)))
            grp_raw = {grp_name: sum(imp_map[f] for f in fcols) for grp_name, fcols in feature_groups.items()}
            tot = sum(grp_raw.values()) or 1.0
            row = {
                "border": ASSET_TO_BORDER[asset],
                "asset": asset,
                "direction": direction,
                "target": tlabel,
                "oos_r2": round(r2_oos, 3),
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
            }
            for grp_name, val in grp_raw.items():
                row[grp_name] = round(100.0 * val / tot, 1)
            shap_rows.append(row)

    shap_df = pd.DataFrame(shap_rows)

    # U5: 2D Joint-Regime Surfaces (3 signature non-linear NEM interactions!)
    joint_rows: list[dict[str, Any]] = []
    # Surface A: Coal Loss x NOS Outage (on QLDNSW QNI & VICNSW VNI)
    for asset, direction in [("QNI", "QLDNSW"), ("VNI", "VICNSW"), ("Heywood", "VICSA")]:
        g = panel[(panel["asset"] == asset) & (panel["direction"] == direction)].dropna(
            subset=["bind_share", "spread", "positive_cash", "drv_coal_avail_deficit", "nos_outage_active"]
        )
        c_hi = g["drv_coal_avail_deficit"].quantile(0.75)
        coal_bin = np.where(g["drv_coal_avail_deficit"] >= max(c_hi, 100.0), "High Coal Deficit (>=P75)", "Normal Coal Avail")
        nos_bin = np.where(g["nos_outage_active"] >= 0.5, "NOS Outage Active", "System Normal")
        for (cb, nb), cell in g.groupby([coal_bin, nos_bin]):
            joint_rows.append(
                {
                    "surface": "Coal Deficit x NOS Outage",
                    "asset": asset,
                    "direction": direction,
                    "axis_x": cb,
                    "axis_y": nb,
                    "hours": int(len(cell)),
                    "bind_pct": round(100.0 * float(cell["bind_share"].mean()), 1),
                    "mean_spread_aud": round(float(cell["spread"].mean()), 2),
                    "mean_cash_aud_hr": round(float(cell["positive_cash"].mean()), 0),
                    "mean_headroom_mw": round(float(cell["headroom_mw"].mean()), 1),
                }
            )
    # Surface B: Evening Demand Ramp x Pre-Event Headroom (on VNI VICNSW, QNI QLDNSW, Heywood VICSA)
    for asset, direction in [("VNI", "VICNSW"), ("QNI", "QLDNSW"), ("Heywood", "VICSA"), ("Basslink", "TASVIC")]:
        g = panel[(panel["asset"] == asset) & (panel["direction"] == direction) & panel["hod"].between(15, 20)].dropna(
            subset=["bind_share", "spread", "positive_cash", "drv_dest_evening_ramp", "pre_headroom_mw"]
        )
        r_med = g["drv_dest_evening_ramp"].median()
        h_q33 = g["pre_headroom_mw"].quantile(0.33)
        r_bin = np.where(g["drv_dest_evening_ramp"] >= r_med, "Steep Evening Ramp", "Mild Evening Ramp")
        h_bin = np.where(g["pre_headroom_mw"] <= h_q33, "Tight Pre-Headroom (<=P33)", "Ample Pre-Headroom")
        for (rb, hb), cell in g.groupby([r_bin, h_bin]):
            joint_rows.append(
                {
                    "surface": "Evening Ramp x Pre-Headroom",
                    "asset": asset,
                    "direction": direction,
                    "axis_x": rb,
                    "axis_y": hb,
                    "hours": int(len(cell)),
                    "bind_pct": round(100.0 * float(cell["bind_share"].mean()), 1),
                    "mean_spread_aud": round(float(cell["spread"].mean()), 2),
                    "mean_cash_aud_hr": round(float(cell["positive_cash"].mean()), 0),
                    "mean_headroom_mw": round(float(cell["headroom_mw"].mean()), 1),
                }
            )
    # Surface C: Midday Solar x Negative-Price Loss Inversion (on Murraylink VICSA, QNI NSWQLD, VNI NSWVIC)
    for asset, direction in [("Murraylink", "VICSA"), ("QNI", "NSWQLD"), ("VNI", "NSWVIC"), ("Heywood", "SAVIC")]:
        g = panel[(panel["asset"] == asset) & (panel["direction"] == direction) & panel["hod"].between(9, 15)].dropna(
            subset=["bind_share", "spread", "positive_cash", "negative_cash", "drv_origin_solar", "origin_price"]
        )
        s_med = g["drv_origin_solar"].median()
        s_bin = np.where(g["drv_origin_solar"] >= s_med, "High Midday Solar", "Low Midday Solar")
        p_bin = np.where(g["origin_price"] < 0, "Origin Price < $0/MWh", "Origin Price >= $0/MWh")
        for (sb, pb), cell in g.groupby([s_bin, p_bin]):
            joint_rows.append(
                {
                    "surface": "Midday Solar x Negative Origin Price",
                    "asset": asset,
                    "direction": direction,
                    "axis_x": sb,
                    "axis_y": pb,
                    "hours": int(len(cell)),
                    "bind_pct": round(100.0 * float(cell["bind_share"].mean()), 1),
                    "mean_spread_aud": round(float(cell["spread"].mean()), 2),
                    "mean_cash_aud_hr": round(float(cell["positive_cash"].mean()), 0),
                    "mean_neg_cash_aud_hr": round(float(cell["negative_cash"].mean()), 0),
                    "mean_headroom_mw": round(float(cell["headroom_mw"].mean()), 1),
                }
            )

    joint_df = pd.DataFrame(joint_rows)

    # Also build seasonal x operating-block heatmap table for Explorer #1!
    block_df = (
        panel.groupby(["border", "asset", "direction", "season", "block"], as_index=False)
        .agg(
            hours=("bind_share", "size"),
            bind_pct=("bind_share", lambda s: round(100.0 * float(s.mean()), 1)),
            mean_flow_mw=("flow_mw", lambda s: round(float(s.mean()), 1)),
            mean_headroom_mw=("headroom_mw", lambda s: round(float(s.mean()), 1)),
            mean_spread_aud=("spread", lambda s: round(float(s.mean()), 2)),
            pos_cash_m=("positive_cash", lambda s: round(float(s.sum()) / 1e6, 3)),
            neg_cash_m=("negative_cash", lambda s: round(float(s.sum()) / 1e6, 3)),
        )
    )

    return {
        "driver_matrix": matrix_df,
        "shapley_dominance": shap_df,
        "joint_regimes": joint_df,
        "season_block_profile": block_df,
    }
