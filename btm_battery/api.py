from __future__ import annotations

import os
import json
from typing import Optional, Union
import numpy as np
import pandas as pd

from btm_battery.types import NEM_REGIONS, PRESET_SCENARIOS, ScenarioSpec, ModelOutput
from btm_battery.models import (
    M4CalibratedParams,
    fit_m3_statistical,
    run_m1_rule,
    run_m2_optim,
    run_m3_statistical,
    run_m4_hybrid,
    compute_incremental_dr,
    compute_demand_response_function,
)


def _load_selected_params(data_dir: str) -> dict:
    path = os.path.join(data_dir, "models", "selected_model_params.json")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Model parameters not found at {path}. Run `python -m btm_battery.validation` first."
        )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def resolve_scenario(scenario: Union[str, ScenarioSpec]) -> ScenarioSpec:
    if isinstance(scenario, ScenarioSpec):
        scenario.validate()
        return scenario
    if scenario in PRESET_SCENARIOS:
        return PRESET_SCENARIOS[scenario]
    raise ValueError(f"Unknown scenario '{scenario}'. Available presets: {sorted(PRESET_SCENARIOS.keys())}")


def estimate_btm(
    region: str,
    start: str,
    end: str,
    scenario: Union[str, ScenarioSpec] = "baseline",
    resolution: str = "30min",
    model: Optional[str] = None,
    include_incremental_dr: bool = False,
    data_dir: str = "data/btm_battery",
) -> ModelOutput:
    """Estimate interval-level BTM battery charge/discharge MW and fleet SoC with sensitivity ranges.

    Parameters
    ----------
    region : str
        One of 'NSW1', 'QLD1', 'VIC1', 'SA1', 'TAS1'.
    start, end : str
        Interval-ending timestamps in fixed NEM time (UTC+10), e.g. '2026-10-12 00:00'.
    scenario : str or ScenarioSpec
        Preset ('baseline', 'high_vpp', 'passive_only', 'high_fleet', 'fleet_180pct_stress')
        or custom ScenarioSpec instance.
    resolution : str
        '30min' (2023-09-01 to 2026-11-30) or '5min' (Jan-Feb 2025 and Dec 2025-Nov 2026).
    model : str, optional
        One of 'm1_rule', 'm2_issue_time_mpc', 'm2_optim', 'm3_stat', 'm4_hybrid'.
        Defaults to the primary selected historical simulator ('m1_rule').
    include_incremental_dr : bool
        If True, also runs the matched $80/MWh no-spike counterfactual and attaches
        `incremental_dr_mw`, `counterfactual_net_mw`, and `rebound_charge_mw`.
    data_dir : str
        Path to cached BTM data directory (default 'data/btm_battery').
    """
    region_u = region.upper().strip()
    if region_u not in NEM_REGIONS:
        raise ValueError(f"Invalid region '{region}'. Choose from {NEM_REGIONS}.")
    if resolution not in ("30min", "5min"):
        raise ValueError("resolution must be '30min' or '5min'.")

    ts_start = pd.Timestamp(start)
    ts_end = pd.Timestamp(end)
    if ts_end < ts_start:
        raise ValueError(f"end ({ts_end}) must be >= start ({ts_start}).")

    spec = resolve_scenario(scenario)
    meta = _load_selected_params(data_dir)
    chosen_model = model or meta["selected_model"]
    if chosen_model not in ("m1_rule", "m2_issue_time_mpc", "m2_optim", "m3_stat", "m4_hybrid"):
        raise ValueError(f"Unknown model '{chosen_model}'.")
    if chosen_model == "m2_issue_time_mpc" and resolution != "30min":
        raise ValueError("m2_issue_time_mpc requires resolution='30min' (AEMO PREDISPATCHPRICE is half-hourly).")

    panel_file = "nem_market_30min.parquet" if resolution == "30min" else "nem_market_5min_recent.parquet"
    panel_path = os.path.join(data_dir, "market", panel_file)
    if not os.path.exists(panel_path):
        raise FileNotFoundError(f"Market panel missing at {panel_path}.")

    df_all = pd.read_parquet(panel_path)
    df_reg = df_all[df_all["region"] == region_u].sort_values("time").reset_index(drop=True)

    warmup_start = ts_start - pd.Timedelta(hours=48)
    df_win = df_reg[(df_reg["time"] >= warmup_start) & (df_reg["time"] <= ts_end)].copy()
    target_slice = df_win[(df_win["time"] >= ts_start) & (df_win["time"] <= ts_end)]
    if target_slice.empty:
        raise ValueError(
            f"No {resolution} data for {region_u} in [{ts_start}, {ts_end}]. "
            f"Available range: [{df_reg['time'].min()}, {df_reg['time'].max()}]."
        )

    # Reject incomplete grids inside requested window (guarantees continuous interval-by-interval SoC)
    step = pd.Timedelta(minutes=30 if resolution == "30min" else 5)
    t_vals = pd.to_datetime(target_slice["time"]).sort_values().reset_index(drop=True)
    if len(t_vals) > 1:
        diffs = t_vals.diff().dropna()
        if (diffs != step).any():
            raise ValueError(
                f"Incomplete {resolution} interval grid for {region_u} in [{ts_start}, {ts_end}]: "
                f"found {int((diffs != step).sum())} timestamp gap(s)."
            )

    if chosen_model == "m1_rule":
        raw_out = run_m1_rule(df_win, region=region_u, scenario=spec, resolution=resolution)
    elif chosen_model == "m2_issue_time_mpc":
        from btm_battery.forecast_replay import run_issue_time_mpc
        pd_vint = pd.read_parquet(os.path.join(data_dir, "market", "predispatch_price_vintages.parquet"))
        raw_out = run_issue_time_mpc(df_win, pd_vint[pd_vint["region"] == region_u], region=region_u, scenario=spec)
    elif chosen_model == "m2_optim":
        raw_out = run_m2_optim(df_win, region=region_u, scenario=spec, resolution=resolution)
    elif chosen_model == "m4_hybrid":
        p4 = M4CalibratedParams(**meta["m4_params"][region_u])
        raw_out = run_m4_hybrid(df_win, region=region_u, params=p4, scenario=spec, resolution=resolution)
    else:
        df30 = pd.read_parquet(os.path.join(data_dir, "market", "nem_market_30min.parquet"))
        df_tr = df30[(df30["region"] == region_u) & (df30["time"] <= pd.Timestamp(meta["train_end"]))]
        m3_fit = fit_m3_statistical(df_tr, region_u)
        raw_out = run_m3_statistical(df_win, fitted=m3_fit, scenario=spec, resolution=resolution)

    iv = raw_out.intervals
    if include_incremental_dr and chosen_model in ("m1_rule", "m2_optim", "m4_hybrid"):
        p4_opt = M4CalibratedParams(**meta["m4_params"][region_u]) if chosen_model == "m4_hybrid" else None
        inc_full = compute_incremental_dr(df_win, region=region_u, scenario=spec, resolution=resolution, model=chosen_model, params=p4_opt)
        iv = iv.copy()
        iv["counterfactual_net_mw"] = inc_full["counterfactual_net_mw"].values
        iv["incremental_dr_mw"] = inc_full["incremental_dr_mw"].values
        iv["rebound_charge_mw"] = inc_full["rebound_charge_mw"].values

    iv = iv[(iv["time"] >= ts_start) & (iv["time"] <= ts_end)].reset_index(drop=True)
    dt_hr = 0.5 if resolution == "30min" else (5.0 / 60.0)
    n_days = max(len(iv) * dt_hr / 24.0, 1e-6)
    dis_mwh = float(iv["discharge_mw"].sum() * dt_hr)
    chg_mwh = float(iv["charge_mw"].sum() * dt_hr)
    vpp_dis_mwh = float(iv["vpp_discharge_mw"].sum() * dt_hr)
    summary = {
        "n_intervals": int(len(iv)),
        "total_discharge_mwh": round(dis_mwh, 2),
        "total_charge_mwh": round(chg_mwh, 2),
        "avg_daily_discharge_mwh": round(dis_mwh / n_days, 2),
        "avg_daily_charge_mwh": round(chg_mwh / n_days, 2),
        "vpp_discharge_mwh": round(vpp_dis_mwh, 2),
        "peak_discharge_mw": round(float(iv["discharge_mw"].max()), 2),
        "peak_net_mw": round(float(iv["net_mw"].max()), 2),
        "peak_vpp_net_mw": round(float(iv["vpp_net_mw"].max()), 2),
        "peak_charge_mw": round(float(iv["charge_mw"].max()), 2),
        "mean_soc_frac": round(float(iv["soc_frac"].mean()), 4),
        "min_soc_frac": round(float(iv["soc_frac"].min()), 4),
        "max_soc_frac": round(float(iv["soc_frac"].max()), 4),
        "fleet_mw_mean": round(float(iv["fleet_mw"].mean()), 1),
        "fleet_mwh_mean": round(float(iv["fleet_mwh"].mean()), 1),
    }
    if "incremental_dr_mw" in iv.columns:
        summary["peak_incremental_dr_mw"] = round(float(iv["incremental_dr_mw"].max()), 2)
        summary["total_incremental_dr_mwh"] = round(float(iv["incremental_dr_mw"].clip(lower=0).sum() * dt_hr), 2)
        summary["total_rebound_charge_mwh"] = round(float(iv["rebound_charge_mw"].sum() * dt_hr), 2)

    return ModelOutput(
        model_name=chosen_model,
        region=region_u,
        scenario=spec.name,
        resolution=resolution,
        intervals=iv,
        summary=summary,
    )


def get_demand_response_curve(
    region: str,
    month: Optional[str] = None,
    data_dir: str = "data/btm_battery",
) -> pd.DataFrame:
    """Return simulator-unified demand-response table E[MW | price, hour, SoC, temp]."""
    region_u = region.upper().strip()
    fleet = pd.read_parquet(os.path.join(data_dir, "fleet", "monthly_fleet_by_region.parquet"))
    f_reg = fleet[fleet["region"] == region_u].sort_values("month")
    row = f_reg.iloc[-1] if month is None else f_reg[f_reg["month"] == pd.Timestamp(month + "-01")].iloc[0]
    return compute_demand_response_function(
        fleet_mw=float(row["mw_p50"]),
        fleet_mwh=float(row["mwh_p50"]),
        vpp_share=float(row["vpp_share_p50"]),
        tou_share=float(row["tou_share"]),
        region=region_u,
        avg_kwh_per_unit=float(row["avg_kwh_per_unit"]),
    )
