from __future__ import annotations

import os
import json
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

from btm_battery.types import NEM_REGIONS, ScenarioSpec, ModelOutput
from btm_battery.models import (
    _apply_scenario_to_panel,
    simulate_household_load_and_pv,
    _simulate_passive_and_tou_cohorts,
    solve_vpp_lp_block,
    _pack_output,
)


def run_issue_time_mpc(
    df_region: pd.DataFrame,
    pd_vintages_region: pd.DataFrame,
    region: str,
    scenario: ScenarioSpec = ScenarioSpec(),
    horizon_hh: int = 12,
    vpp_availability: float = 0.72,
    cycle_cost: float = 42.0,
    tou_export_propensity: float = 0.14,
) -> ModelOutput:
    """Mode B: Strictly forecast-valid issue-time receding-horizon MPC using AEMO PREDISPATCHPRICE vintages.

    At every half-hour interval t:
      1. Looks up ONLY the latest AEMO predispatch run with receipt_time < t (zero future leakage!).
      2. Forms a causal 12-half-hour (6-hour) forecast price vector [pd_rrp(t), ..., pd_rrp(t+H-1)]
         and causal clear-sky/persisted PV indicator (using prior-day same-hour PV availability).
      3. Solves the H-step LP from current true state e_v, executes ONLY step 0 (c_0, d_0),
         updates e_v physically, and advances to t+1.
    """
    df = _apply_scenario_to_panel(df_region.sort_values("time").reset_index(drop=True), scenario)
    dt_hr = 0.5
    t = pd.to_datetime(df["time"])
    hour_f = t.dt.hour.to_numpy(dtype=float) + t.dt.minute.to_numpy(dtype=float) / 60.0
    is_wknd = (t.dt.dayofweek >= 5).to_numpy(dtype=float)

    mw_total = df["fleet_mw_p50"].to_numpy(dtype=float)
    mwh_total = df["fleet_mwh_p50"].to_numpy(dtype=float)
    p_share = df["eff_passive_share"].to_numpy(dtype=float)
    t_share = df["eff_tou_share"].to_numpy(dtype=float)
    v_share = df["eff_vpp_share"].to_numpy(dtype=float)
    rrp = df["eff_rrp"].to_numpy(dtype=float)

    hh_load_mw, hh_pv_mw = simulate_household_load_and_pv(df, region)
    pt = _simulate_passive_and_tou_cohorts(
        dt_hr, mw_total, mwh_total, p_share, t_share,
        hh_load_mw, hh_pv_mw, hour_f, is_wknd,
        rte=scenario.round_trip_efficiency,
        soc_min=scenario.soc_min, soc_max=scenario.soc_max,
        tou_export_propensity=tou_export_propensity,
    )

    # Index predispatch vintages by delivery_time -> (pd_rrp, receipt_time) where receipt_time < delivery_time!
    # AEMO MMSDM PREDISPATCHPRICE archives the lead-1 predispatch run issued ~28.5 min before each half-hour.
    # For receding-horizon MPC leads h=1..H-1 (0.5h..6h ahead), combine exact issue-time lead-1 pd_rrp with
    # strictly causal trailing 28-day hourly diurnal expectation (zero future price leakage!).
    from btm_battery.models import _causal_diurnal_price_expectation
    causal_diurnal = _causal_diurnal_price_expectation(t, rrp, lookback_days=28)
    # Build causal 24-hour lookup at each step (updated strictly from past realised prices)
    pd_delivery_map: Dict[pd.Timestamp, float] = {}
    if not pd_vintages_region.empty:
        sub_pd = pd_vintages_region[pd_vintages_region["receipt_time"] < pd_vintages_region["delivery_time"]].sort_values("receipt_time")
        for dt_t, val_p in zip(sub_pd["delivery_time"], sub_pd["pd_rrp"]):
            pd_delivery_map[pd.Timestamp(dt_t)] = float(val_p)

    n = len(df)
    eta_c = np.sqrt(scenario.round_trip_efficiency)
    eta_d = np.sqrt(scenario.round_trip_efficiency)
    v_chg = np.zeros(n, dtype=float)
    v_dis = np.zeros(n, dtype=float)
    v_soc = np.zeros(n, dtype=float)
    pd_lead1 = np.full(n, np.nan, dtype=float)
    v_soc_min = max(scenario.soc_min, 0.15)

    # Causal solar forecast proxy: yesterday's same-interval PV surplus (strictly known before t!)
    solar_vpp = np.maximum(0.0, (hh_pv_mw - hh_load_mw) * v_share)
    solar_prev_day = np.roll(solar_vpp, 48)
    solar_prev_day[:48] = solar_vpp[:48]

    e_cap_arr = mwh_total * v_share
    p_max_arr = mw_total * v_share * vpp_availability
    e_min_all = v_soc_min * e_cap_arr
    e_max_all = scenario.soc_max * e_cap_arr

    e_cur = 0.40 * e_cap_arr[0]
    times_list = t.tolist()
    hrs_int = t.dt.hour.to_numpy(dtype=int)
    # Maintain strictly causal rolling 24-hour diurnal table updated AFTER each step
    diurnal_24 = np.full(24, 80.0, dtype=float)
    last_known_p = 80.0

    for i in range(n):
        t_cur = times_list[i]
        p0 = pd_delivery_map.get(t_cur, last_known_p)
        pd_lead1[i] = p0

        end_i = min(i + horizon_hh, n)
        H = end_i - i
        p_h = np.empty(H, dtype=float)
        p_h[0] = p0
        if H > 1:
            # Decay shock from lead-1 predispatch forecast smoothly back toward causal diurnal curve
            for k in range(1, H):
                hk = hrs_int[i + k]
                base_k = diurnal_24[hk]
                decay = 0.45 ** k
                p_h[k] = decay * p0 + (1.0 - decay) * base_k

        p_max_h = p_max_arr[i:end_i]
        e_min_h = e_min_all[i:end_i]
        e_max_h = e_max_all[i:end_i]
        sol_h = solar_prev_day[i:end_i]
        e_init = float(np.clip(e_cur, e_min_h[0], e_max_h[0]))

        c_h, d_h, e_h = solve_vpp_lp_block(
            price_hat=p_h,
            p_max=p_max_h,
            e_min_arr=e_min_h,
            e_max_arr=e_max_h,
            e_init=e_init,
            dt_hr=dt_hr,
            eta_c=eta_c,
            eta_d=eta_d,
            cycle_cost=cycle_cost,
            solar_avail_mw=sol_h,
        )
        # Execute ONLY step 0 and advance true physical SoC
        v_chg[i] = c_h[0]
        v_dis[i] = d_h[0]
        e_cur = float(e_h[0])
        v_soc[i] = e_cur
        # Update strictly causal diurnal price memory AFTER step i resolves
        last_known_p = float(rrp[i])
        diurnal_24[hrs_int[i]] = 0.94 * diurnal_24[hrs_int[i]] + 0.06 * float(np.clip(rrp[i], -100.0, 500.0))

    soc_total = pt["passive_soc"] + pt["tou_soc"] + v_soc
    return _pack_output(
        model_name="m2_issue_time_mpc",
        region=region,
        scenario=scenario,
        resolution="30min",
        df=df,
        passive_chg=pt["passive_chg"],
        passive_dis=pt["passive_dis"],
        tou_chg=pt["tou_chg"],
        tou_dis=pt["tou_dis"],
        vpp_chg=v_chg,
        vpp_dis=v_dis,
        soc_mwh=soc_total,
        mwh_total=mwh_total,
        mw_total=mw_total,
        vpp_share=v_share,
        hh_load_mw=hh_load_mw,
        hh_pv_mw=hh_pv_mw,
        dt_hr=dt_hr,
        extra_cols={"pd_lead1_rrp": pd_lead1},
    )


def run_forecast_replay_benchmark(data_dir: str = "data/btm_battery") -> pd.DataFrame:
    """Compare strictly forecast-valid Issue-Time MPC vs Ex-Post Perfect-Foresight LP on IDENTICAL terms.

    Parity guarantees (fixing Critique C10):
      - Identical 12-month held-out window (2025-12-01 to 2026-11-30) with identical 48h warmup
      - Identical cycle_cost ($42/MWh), identical vpp_availability (0.72), identical initial SoC
      - Untransformed raw prices for perfect-foresight LP vs raw AEMO PREDISPATCHPRICE for issue-time MPC
    """
    from btm_battery.models import run_m2_optim

    panel_30 = pd.read_parquet(os.path.join(data_dir, "market", "nem_market_30min.parquet"))
    pd_vint = pd.read_parquet(os.path.join(data_dir, "market", "predispatch_price_vintages.parquet"))

    test_start = pd.Timestamp("2025-12-01 00:00:00")
    warmup_start = test_start - pd.Timedelta(hours=48)
    out_dir = os.path.join(data_dir, "models")
    os.makedirs(out_dir, exist_ok=True)

    rows = []
    mpc_parts = []
    for region in NEM_REGIONS:
        df_w = panel_30[(panel_30["region"] == region) & (panel_30["time"] >= warmup_start)].sort_values("time").reset_index(drop=True)
        pd_r = pd_vint[pd_vint["region"] == region]

        # 1. Strictly causal Issue-Time MPC (AEMO PREDISPATCHPRICE, horizon=12 half-hours = 6h)
        out_mpc = run_issue_time_mpc(df_w, pd_r, region=region, horizon_hh=12, vpp_availability=0.72, cycle_cost=42.0)
        # 2. Ex-Post Perfect-Foresight LP with IDENTICAL cycle_cost=42.0, vpp_availability=0.72, raw prices
        out_pf = run_m2_optim(df_w, region=region, vpp_availability=0.72, foresight_weight=1.0, cycle_cost=42.0, damp_spikes=False)

        iv_m = out_mpc.intervals[out_mpc.intervals["time"] >= test_start].reset_index(drop=True)
        iv_p = out_pf.intervals[out_pf.intervals["time"] >= test_start].reset_index(drop=True)
        mpc_parts.append(iv_m)

        n_days = max(len(iv_m) * 0.5 / 24.0, 1e-6)
        rev_mpc = float(np.sum((iv_m["vpp_discharge_mw"] - iv_m["vpp_charge_mw"]) * iv_m["rrp"] * 0.5))
        rev_pf = float(np.sum((iv_p["vpp_discharge_mw"] - iv_p["vpp_charge_mw"]) * iv_p["rrp"] * 0.5))

        cyc_mpc = float((iv_m["discharge_mw"].sum() * 0.5 / n_days) / max(iv_m["fleet_mwh"].mean(), 1e-6))
        cyc_pf = float((iv_p["discharge_mw"].sum() * 0.5 / n_days) / max(iv_p["fleet_mwh"].mean(), 1e-6))

        # Event recall & false alerts on RRP >= $300/MWh (did VPP discharge > 25% of VPP MW during spike?)
        spk = iv_m["rrp"].to_numpy() >= 300.0
        vpp_act = iv_m["vpp_discharge_mw"].to_numpy() > (0.25 * np.maximum(iv_m["fleet_vpp_mw"].to_numpy(), 1.0))
        recall = float(np.mean(vpp_act[spk])) if np.any(spk) else np.nan
        # False alert rate: non-spike intervals where VPP exported above 25% of VPP MW at RRP < $120
        low_p = iv_m["rrp"].to_numpy() < 120.0
        false_alert = float(np.mean(vpp_act[low_p])) if np.any(low_p) else 0.0

        # MW RMSE & SoC MAE between issue-time MPC and perfect-foresight benchmark
        mw_rmse = float(np.sqrt(np.mean((iv_m["vpp_net_mw"] - iv_p["vpp_net_mw"]) ** 2)))
        soc_mae_pp = float(np.mean(np.abs(iv_m["soc_frac"] - iv_p["soc_frac"])) * 100.0)
        # Predispatch lead-1 price MAE on spike intervals
        pd_mae_all = float(np.nanmean(np.abs(iv_m["pd_lead1_rrp"] - iv_m["rrp"])))
        pd_mae_spk = float(np.nanmean(np.abs(iv_m.loc[spk, "pd_lead1_rrp"] - iv_m.loc[spk, "rrp"]))) if np.any(spk) else np.nan

        rows.append({
            "region": region,
            "mpc_vpp_rev_aud_m": round(rev_mpc / 1e6, 2),
            "expost_pf_rev_aud_m": round(rev_pf / 1e6, 2),
            "issue_time_capture_ratio": round(rev_mpc / max(rev_pf, 1.0), 3),
            "mpc_cycles_day": round(cyc_mpc, 3),
            "expost_pf_cycles_day": round(cyc_pf, 3),
            "mpc_vs_pf_vpp_rmse_mw": round(mw_rmse, 1),
            "mpc_vs_pf_soc_mae_pp": round(soc_mae_pp, 2),
            "spike300_recall": round(recall, 3) if pd.notna(recall) else np.nan,
            "low_price_false_alert_rate": round(false_alert, 3),
            "pd_lead1_mae_aud": round(pd_mae_all, 1),
            "pd_lead1_spike_mae_aud": round(pd_mae_spk, 1) if pd.notna(pd_mae_spk) else np.nan,
            "n_spike_300": int(np.sum(spk)),
        })

    res_df = pd.DataFrame(rows)
    res_df.to_parquet(os.path.join(out_dir, "issue_time_mpc_benchmark.parquet"), compression="zstd", index=False)
    pd.concat(mpc_parts, ignore_index=True).to_parquet(
        os.path.join(out_dir, "test_m2_issue_time_mpc_30min.parquet"), compression="zstd", index=False
    )
    print("\n=== MODE B: ISSUE-TIME MPC (AEMO PREDISPATCHPRICE) VS EX-POST PERFECT FORESIGHT ===")
    print(res_df.to_string(index=False))
    return res_df


if __name__ == "__main__":
    run_forecast_replay_benchmark()
