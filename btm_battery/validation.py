from __future__ import annotations

import os
import json
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from btm_battery.types import NEM_REGIONS, ScenarioSpec, ModelOutput
from btm_battery.models import (
    AEMO_QED_Q2_2026_IMPORT_GAP_KW,
    CSIRO_AEMO_DIURNAL_PROFILE_24H,
    M3FittedRegion,
    M4CalibratedParams,
    _build_counterfactual_features,
    fit_m3_statistical,
    fit_m4_hybrid,
    run_m1_rule,
    run_m2_optim,
    run_m3_statistical,
    run_m4_hybrid,
    compute_incremental_dr,
    compute_demand_response_function,
)

TRAIN_END = pd.Timestamp("2025-11-30 23:30:00")
TEST_START = pd.Timestamp("2025-12-01 00:00:00")
Q2_2026_START = pd.Timestamp("2026-04-01 00:30:00")
Q2_2026_END = pd.Timestamp("2026-06-30 23:30:00")
Q3_2026_START = pd.Timestamp("2026-07-01 00:30:00")
Q3_2026_END = pd.Timestamp("2026-09-30 23:30:00")


def is_interval_ending_evening(t: pd.Series, start_hr: int = 16, end_hr: int = 21) -> np.ndarray:
    """Exact interval-ending mask for [start_hr:00, end_hr:00]: 16:30..21:00 (half-hour) or 16:05..21:00 (5-min)."""
    mins = t.dt.hour.to_numpy(dtype=int) * 60 + t.dt.minute.to_numpy(dtype=int)
    return (mins > start_hr * 60) & (mins <= end_hr * 60)


def _physical_audit(out: ModelOutput, rte: float = 0.88, soc_min: float = 0.10, soc_max: float = 0.95) -> Dict[str, float]:
    iv = out.intervals
    dt_hr = 0.5 if out.resolution == "30min" else (5.0 / 60.0)
    eta_c = np.sqrt(rte)
    eta_d = np.sqrt(rte)

    chg = iv["charge_mw"].to_numpy(dtype=float)
    dis = iv["discharge_mw"].to_numpy(dtype=float)
    mw = iv["fleet_mw"].to_numpy(dtype=float)
    mwh = iv["fleet_mwh"].to_numpy(dtype=float)
    soc = iv["soc_mwh"].to_numpy(dtype=float)
    soc_f = iv["soc_frac"].to_numpy(dtype=float)

    pwr_viol = int(np.sum((chg > mw + 1e-4) | (dis > mw + 1e-4) | (chg < -1e-6) | (dis < -1e-6)))
    soc_viol = int(np.sum((soc_f < soc_min - 0.015) | (soc_f > soc_max + 0.015)))

    de_obs = np.diff(soc)
    de_exp = (chg[1:] * eta_c - dis[1:] / eta_d) * dt_hr
    cons_err_pct = float(np.mean(np.abs(de_obs - de_exp) / np.maximum(mwh[1:], 1.0)) * 100.0)
    delta_e = float(soc[-1] - soc[0])
    total_chg_mwh = float(np.sum(chg) * dt_hr)
    total_dis_mwh = float(np.sum(dis) * dt_hr)
    implied_rte = float((total_dis_mwh + max(delta_e, 0.0) * eta_d) / max(total_chg_mwh + max(-delta_e, 0.0) / eta_c, 1e-6))
    n_days = max(len(iv) * dt_hr / 24.0, 1e-6)
    cycles_day = float(total_dis_mwh / n_days / max(np.mean(mwh), 1e-6))

    return {
        "power_bound_violations": pwr_viol,
        "soc_bound_violations": soc_viol,
        "conservation_err_pct_mwh": round(cons_err_pct, 4),
        "implied_rte": round(implied_rte, 4),
        "cycles_per_day": round(cycles_day, 3),
        "physical_pass": bool(
            pwr_viol == 0
            and soc_viol == 0
            and cons_err_pct < 0.25
            and 0.72 <= implied_rte <= 0.96
            and 0.20 <= cycles_day <= 1.35
        ),
    }


def evaluate_matched_qed_household_proxy(
    panel_30: pd.DataFrame,
    model_outputs_test: Dict[str, pd.DataFrame],
    m4_params_map: Dict[str, M4CalibratedParams],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Recreate AEMO QED Q2 2026 & Q3 2026 matched-cohort household net grid import reduction (kW/home).

    Fixes Critique C6:
      - Exact interval-ending 16:30-21:00 NEM time window (5 hours: 16:00-21:00)
      - Exact Q2 2026 quarter (Apr-Jun 2026) and separate Q3 2026 (Jul-Sep 2026)
      - Computes simulated net grid IMPORT reduction per home:
            import_solar_only(t) - import_solar_plus_batt(t)
        where import(t) = max(0, hh_load(t) - hh_pv(t) - net_batt(t)) for battery homes
        and import_solar_only(t) = max(0, hh_load(t) - hh_pv(t)) for matched solar-only homes!
      - Also simulates the exact Jul-Dec 2025 detached residential vintage (24.5 kWh / 7.0 kW inverter / 8.0 kW PV)
        side by side with fleet-wide averages and passive_only baseline.
    """
    q2_rows = []
    q3_rows = []
    mainland = [r for r in NEM_REGIONS if AEMO_QED_Q2_2026_IMPORT_GAP_KW[r] is not None]

    # Build a synthetic Jul-Dec 2025 detached residential cohort panel (10,000 homes, 24.5 kWh / 7.0 kW each, 8.0 kW PV)
    # to match AEMO QED Q2 2026 pp. 11-12 population definition!
    for region in mainland:
        target_q2 = float(AEMO_QED_Q2_2026_IMPORT_GAP_KW[region])
        df_reg = panel_30[(panel_30["region"] == region) & (panel_30["time"] >= "2026-03-25 00:00:00")].copy().reset_index(drop=True)
        # Vintage-matched cohort panel (10,000 homes = 245 MWh, 70 MW AC)
        df_coh = df_reg.copy()
        df_coh["fleet_cum_units"] = 10000.0
        df_coh["fleet_mwh_p50"] = 245.0
        df_coh["fleet_mwh_p10"] = 245.0 * 0.90
        df_coh["fleet_mwh_p90"] = 245.0 * 1.10
        df_coh["fleet_mw_p50"] = 70.0
        df_coh["fleet_mw_p10"] = 70.0 * 0.88
        df_coh["fleet_mw_p90"] = 70.0 * 1.12

        coh_runs = {
            "m1_rule_cohort": run_m1_rule(df_coh, region=region, pv_kw_override=8.0).intervals,
            "passive_only_cohort": run_m1_rule(df_coh, region=region, scenario=ScenarioSpec(name="passive_only", vpp_share_override=0.0, tou_share_override=0.0), pv_kw_override=8.0).intervals,
            "m2_optim_cohort": run_m2_optim(df_coh, region=region).intervals,
            "m4_hybrid_cohort": run_m4_hybrid(df_coh, region=region, params=m4_params_map[region]).intervals,
        }

        for mlabel, iv_all in list(coh_runs.items()) + [(m, dfm[dfm["region"] == region]) for m, dfm in model_outputs_test.items()]:
            t = pd.to_datetime(iv_all["time"])
            units = (
                np.full(len(iv_all), 10000.0)
                if mlabel.endswith("_cohort")
                else df_reg.set_index("time").reindex(iv_all["time"])["fleet_cum_units"].to_numpy(dtype=float)
            )
            # Match units cleanly from panel_30 for full-fleet outputs
            if not mlabel.endswith("_cohort"):
                u_map = panel_30[panel_30["region"] == region].set_index("time")["fleet_cum_units"]
                units = u_map.reindex(iv_all["time"]).to_numpy(dtype=float)

            # Exact household net grid import reduction (kW/home):
            # Solar-only home import = max(0, hh_load - hh_pv)
            # Solar+battery home import = max(0, hh_load - hh_pv - net_mw)
            # Grid import reduction = import_solar_only - import_batt (positive = battery reduced grid import)
            hh_load = iv_all["hh_load_mw"].to_numpy(dtype=float)
            hh_pv = iv_all["hh_pv_mw"].to_numpy(dtype=float)
            net_mw = iv_all["net_mw"].to_numpy(dtype=float)
            imp_solar_only = np.maximum(0.0, hh_load - hh_pv)
            imp_batt = np.maximum(0.0, hh_load - hh_pv - net_mw)
            imp_gap_kw = ((imp_solar_only - imp_batt) * 1000.0) / np.maximum(units, 1.0)
            batt_out_kw = (net_mw * 1000.0) / np.maximum(units, 1.0)

            eve_mask = is_interval_ending_evening(t, 16, 21)
            q2_mask = eve_mask & (t >= Q2_2026_START) & (t <= Q2_2026_END)
            q3_mask = eve_mask & (t >= Q3_2026_START) & (t <= Q3_2026_END)

            q2_imp = float(np.mean(imp_gap_kw[q2_mask]))
            q2_out = float(np.mean(batt_out_kw[q2_mask]))
            q2_rows.append({
                "region": region,
                "model": mlabel,
                "population": "Jul-Dec 2025 residential cohort (matched)" if mlabel.endswith("_cohort") else "Full fleet (all vintages)",
                "aemo_qed_q2_kw": target_q2,
                "sim_grid_import_gap_kw": round(q2_imp, 3),
                "sim_net_batt_output_kw": round(q2_out, 3),
                "import_gap_err_kw": round(q2_imp - target_q2, 3),
                "import_gap_abs_err_kw": round(abs(q2_imp - target_q2), 3),
            })
            if q3_mask.any():
                q3_imp = float(np.mean(imp_gap_kw[q3_mask]))
                q3_out = float(np.mean(batt_out_kw[q3_mask]))
                q3_rows.append({
                    "region": region,
                    "model": mlabel,
                    "population": "Jul-Dec 2025 residential cohort (matched)" if mlabel.endswith("_cohort") else "Full fleet (all vintages)",
                    "sim_q3_grid_import_gap_kw": round(q3_imp, 3),
                    "sim_q3_net_batt_output_kw": round(q3_out, 3),
                })

    return pd.DataFrame(q2_rows), pd.DataFrame(q3_rows)


def evaluate_shared_timestamp_events_and_incremental_dr(
    panel_30: pd.DataFrame,
    test_outputs_by_model: Dict[str, pd.DataFrame],
    m4_params_map: Dict[str, M4CalibratedParams],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Compute time-aligned simultaneous spike aggregation & true counterfactual incremental DR + rebound (C8)."""
    warmup_start = TEST_START - pd.Timedelta(hours=48)
    # Run matched $80/MWh no-spike counterfactual on m1_rule across all 5 regions
    inc_parts = []
    rebound_rows = []
    for region in NEM_REGIONS:
        df_w = panel_30[(panel_30["region"] == region) & (panel_30["time"] >= warmup_start)].copy()
        inc_full = compute_incremental_dr(df_w, region=region, model="m1_rule", spike_threshold=300.0, counterfactual_price=80.0)
        inc_test = inc_full[inc_full["time"] >= TEST_START].reset_index(drop=True)
        inc_parts.append(inc_test)

        # Compute post-event rebound charge over 6h (12 steps) and 24h (48 steps) following spike episodes
        spk_idx = np.where(inc_test["is_local_spike"].to_numpy() == 1)[0]
        # Identify distinct spike episode ends (where next interval is not a spike)
        ep_ends = [idx for idx in spk_idx if (idx + 1 >= len(inc_test) or inc_test["is_local_spike"].iloc[idx + 1] == 0)]
        reb6 = []
        reb24 = []
        inc_ep = []
        for idx in ep_ends:
            # Find start of episode
            s = idx
            while s > 0 and inc_test["is_local_spike"].iloc[s - 1] == 1:
                s -= 1
            inc_mwh = float(inc_test["incremental_dr_mw"].iloc[s:idx + 1].sum() * 0.5)
            r6 = float(inc_test["rebound_charge_mw"].iloc[idx + 1:min(idx + 13, len(inc_test))].sum() * 0.5)
            r24 = float(inc_test["rebound_charge_mw"].iloc[idx + 1:min(idx + 49, len(inc_test))].sum() * 0.5)
            inc_ep.append(inc_mwh)
            reb6.append(r6)
            reb24.append(r24)
        rebound_rows.append({
            "region": region,
            "n_spike_episodes": len(ep_ends),
            "total_incremental_dr_mwh": round(float(np.sum(inc_ep)), 1),
            "mean_episode_inc_dr_mwh": round(float(np.mean(inc_ep)) if inc_ep else 0.0, 2),
            "mean_rebound_6h_mwh": round(float(np.mean(reb6)) if reb6 else 0.0, 2),
            "mean_rebound_24h_mwh": round(float(np.mean(reb24)) if reb24 else 0.0, 2),
            "rebound_24h_ratio": round(float(np.sum(reb24) / max(np.sum(inc_ep), 1.0)), 3) if inc_ep else 0.0,
        })

    inc_all = pd.concat(inc_parts, ignore_index=True)
    # Identify shared timestamps where >= 1 NEM region had RRP >= $300/MWh
    shared_times = inc_all[inc_all["rrp"] >= 300.0]["time"].unique()
    n_shared = len(shared_times)

    # Table 1: Compare aggregation definitions explicitly (C8 transparency!)
    # 1) All 5 regions summed on shared spike timestamps (n_shared)
    all_on_shared = inc_all[inc_all["time"].isin(shared_times)].groupby("time", as_index=False).agg(
        net_mw=("net_mw", "sum"),
        gross_dis_mw=("discharge_mw", "sum"),
        vpp_net_mw=("vpp_net_mw", "sum"),
        cf_net_mw=("counterfactual_net_mw", "sum"),
        inc_dr_mw=("incremental_dr_mw", "sum"),
        net_grid_exch_mw=("net_grid_exchange_mw", "sum"),
    )
    # 2) Spiking regions ONLY summed on those shared timestamps
    spk_only = inc_all[inc_all["rrp"] >= 300.0].groupby("time", as_index=False).agg(
        net_mw=("net_mw", "sum"),
        gross_dis_mw=("discharge_mw", "sum"),
        vpp_net_mw=("vpp_net_mw", "sum"),
        cf_net_mw=("counterfactual_net_mw", "sum"),
        inc_dr_mw=("incremental_dr_mw", "sum"),
        net_grid_exch_mw=("net_grid_exchange_mw", "sum"),
    )
    # 3) Legacy non-simultaneous sum of regional means (documented strictly for before/after comparison)
    reg_local = inc_all[inc_all["rrp"] >= 300.0].groupby("region", as_index=False).agg(
        net_mw=("net_mw", "mean"),
        gross_dis_mw=("discharge_mw", "mean"),
        vpp_net_mw=("vpp_net_mw", "mean"),
        cf_net_mw=("counterfactual_net_mw", "mean"),
        inc_dr_mw=("incremental_dr_mw", "mean"),
    )

    agg_df = pd.DataFrame([
        {
            "aggregation_basis": f"All 5 NEM regions on {n_shared} shared spike timestamps (time-aligned)",
            "net_fleet_mw": round(float(all_on_shared["net_mw"].mean()), 1),
            "gross_discharge_mw": round(float(all_on_shared["gross_dis_mw"].mean()), 1),
            "vpp_enrolled_net_mw": round(float(all_on_shared["vpp_net_mw"].mean()), 1),
            "counterfactual_no_spike_net_mw": round(float(all_on_shared["cf_net_mw"].mean()), 1),
            "incremental_dr_mw": round(float(all_on_shared["inc_dr_mw"].mean()), 1),
            "vpp_share_of_net_pct": round(100.0 * float(all_on_shared["vpp_net_mw"].mean()) / max(float(all_on_shared["net_mw"].mean()), 1.0), 1),
            "incremental_dr_share_of_net_pct": round(100.0 * float(all_on_shared["inc_dr_mw"].mean()) / max(float(all_on_shared["net_mw"].mean()), 1.0), 1),
        },
        {
            "aggregation_basis": f"Spiking regions only on {n_shared} shared timestamps (time-aligned)",
            "net_fleet_mw": round(float(spk_only["net_mw"].mean()), 1),
            "gross_discharge_mw": round(float(spk_only["gross_dis_mw"].mean()), 1),
            "vpp_enrolled_net_mw": round(float(spk_only["vpp_net_mw"].mean()), 1),
            "counterfactual_no_spike_net_mw": round(float(spk_only["cf_net_mw"].mean()), 1),
            "incremental_dr_mw": round(float(spk_only["inc_dr_mw"].mean()), 1),
            "vpp_share_of_net_pct": round(100.0 * float(spk_only["vpp_net_mw"].mean()) / max(float(spk_only["net_mw"].mean()), 1.0), 1),
            "incremental_dr_share_of_net_pct": round(100.0 * float(spk_only["inc_dr_mw"].mean()) / max(float(spk_only["net_mw"].mean()), 1.0), 1),
        },
        {
            "aggregation_basis": "Sum of local regional spike means (non-simultaneous upper envelope)",
            "net_fleet_mw": round(float(reg_local["net_mw"].sum()), 1),
            "gross_discharge_mw": round(float(reg_local["gross_dis_mw"].sum()), 1),
            "vpp_enrolled_net_mw": round(float(reg_local["vpp_net_mw"].sum()), 1),
            "counterfactual_no_spike_net_mw": round(float(reg_local["cf_net_mw"].sum()), 1),
            "incremental_dr_mw": round(float(reg_local["inc_dr_mw"].sum()), 1),
            "vpp_share_of_net_pct": round(100.0 * float(reg_local["vpp_net_mw"].sum()) / max(float(reg_local["net_mw"].sum()), 1.0), 1),
            "incremental_dr_share_of_net_pct": round(100.0 * float(reg_local["inc_dr_mw"].sum()) / max(float(reg_local["net_mw"].sum()), 1.0), 1),
        },
    ])
    return agg_df, pd.DataFrame(rebound_rows)


def run_corrected_capacity_scaling_study(panel_30: pd.DataFrame, n_boot: int = 200) -> pd.DataFrame:
    """Corrected regional demand residual study (C1 fix + matched seasons + placebo + week block bootstrap!).

    Uses AEMO DISPATCHREGIONSUM.TOTALDEMAND directly (NO double deduction of bdu_load_mw!).
    """
    rng = np.random.default_rng(42)
    rows = []
    for region in NEM_REGIONS:
        df = panel_30[panel_30["region"] == region].sort_values("time").reset_index(drop=True)
        # Pre-CHBP reference: 2023-09-01 to 2025-06-30; Post-CHBP test year: 2025-12-01 to 2026-11-30
        pre = df[df["time"] <= "2025-06-30 23:30:00"].copy().reset_index(drop=True)
        post = df[df["time"] >= "2025-12-01 00:00:00"].copy().reset_index(drop=True)

        # Cross-fitted pre-period counterfactual (2-fold chronological split inside pre-CHBP) so pre residuals are OOS!
        mid_pre = len(pre) // 2
        X_pre_all = _build_counterfactual_features(pre).to_numpy(dtype=float)
        y_pre_all = pre["demand"].to_numpy(dtype=float)  # Corrected: TOTALDEMAND already excludes DISPATCHABLELOAD!

        pred_pre_cf = np.zeros(len(pre), dtype=float)
        cf_a = Ridge(alpha=20.0).fit(X_pre_all[:mid_pre], y_pre_all[:mid_pre])
        cf_b = Ridge(alpha=20.0).fit(X_pre_all[mid_pre:], y_pre_all[mid_pre:])
        pred_pre_cf[mid_pre:] = cf_a.predict(X_pre_all[mid_pre:])
        pred_pre_cf[:mid_pre] = cf_b.predict(X_pre_all[:mid_pre])
        resid_pre = y_pre_all - pred_pre_cf

        # Full pre-period model applied to post-CHBP
        cf_full = Ridge(alpha=20.0).fit(X_pre_all, y_pre_all)
        X_post = _build_counterfactual_features(post).to_numpy(dtype=float)
        y_post = post["demand"].to_numpy(dtype=float)
        resid_post = y_post - cf_full.predict(X_post)

        # Match calendar seasons (keep Dec-Nov vs matched months in pre: 2024-06..2025-05 = exact 12 matched months!)
        pre_12m_mask = (pre["time"] >= "2024-06-01 00:00:00") & (pre["time"] <= "2025-05-31 23:30:00")
        t_pre = pd.to_datetime(pre["time"])
        t_post = pd.to_datetime(post["time"])
        hr_pre = t_pre.dt.hour.to_numpy()
        hr_post = t_post.dt.hour.to_numpy()
        eve_pre = is_interval_ending_evening(t_pre, 17, 21)
        eve_post = is_interval_ending_evening(t_post, 17, 21)
        mid_pre_m = (hr_pre >= 10) & (hr_pre <= 14)
        mid_post_m = (hr_post >= 10) & (hr_post <= 14)
        nt_pre = (hr_pre >= 1) & (hr_pre <= 4)
        nt_post = (hr_post >= 1) & (hr_post <= 4)

        # Remove overnight base-load drift (01:00-04:00) on matched 12-month windows
        r_pre_m = resid_pre[pre_12m_mask]
        nt_drift = float(np.mean(resid_post[nt_post]) - np.mean(r_pre_m[nt_pre[pre_12m_mask]]))
        resid_post_adj = resid_post - nt_drift

        mid_shift = float(np.mean(resid_post_adj[mid_post_m]) - np.mean(r_pre_m[mid_pre_m[pre_12m_mask]]))
        eve_shift = float(np.mean(resid_post_adj[eve_post]) - np.mean(r_pre_m[eve_pre[pre_12m_mask]]))
        duck_swing = mid_shift - eve_shift  # Positive = midday charging rose & evening discharge lowered demand!

        # Whole-week block bootstrap (200 resamples) for robust SE on duck_swing and eve_shift
        pre_sub = pd.DataFrame({
            "wk": t_pre[pre_12m_mask].dt.to_period("W").astype(str).values,
            "r": r_pre_m,
            "is_mid": mid_pre_m[pre_12m_mask],
            "is_eve": eve_pre[pre_12m_mask],
            "is_nt": nt_pre[pre_12m_mask],
        })
        post_sub = pd.DataFrame({
            "wk": t_post.dt.to_period("W").astype(str).values,
            "r": resid_post,
            "is_mid": mid_post_m,
            "is_eve": eve_post,
            "is_nt": nt_post,
        })
        pre_wks = pre_sub.groupby("wk").apply(
            lambda g: pd.Series({
                "mid": g.loc[g["is_mid"], "r"].mean(),
                "eve": g.loc[g["is_eve"], "r"].mean(),
                "nt": g.loc[g["is_nt"], "r"].mean(),
            }), include_groups=False,
        ).dropna()
        post_wks = post_sub.groupby("wk").apply(
            lambda g: pd.Series({
                "mid": g.loc[g["is_mid"], "r"].mean(),
                "eve": g.loc[g["is_eve"], "r"].mean(),
                "nt": g.loc[g["is_nt"], "r"].mean(),
            }), include_groups=False,
        ).dropna()

        boot_swings = np.zeros(n_boot)
        boot_eves = np.zeros(n_boot)
        n_pw, n_qw = len(pre_wks), len(post_wks)
        pre_arr = pre_wks[["mid", "eve", "nt"]].to_numpy()
        post_arr = post_wks[["mid", "eve", "nt"]].to_numpy()
        for b in range(n_boot):
            i1 = rng.integers(0, n_pw, size=n_pw)
            i2 = rng.integers(0, n_qw, size=n_qw)
            p_m = pre_arr[i1].mean(axis=0)
            q_m = post_arr[i2].mean(axis=0)
            nt_d = q_m[2] - p_m[2]
            m_s = (q_m[0] - nt_d) - p_m[0]
            e_s = (q_m[1] - nt_d) - p_m[1]
            boot_swings[b] = m_s - e_s
            boot_eves[b] = e_s

        # Placebo test: split pre-CHBP at 2024-07-01 (2023-09..2024-06 vs 2024-07..2025-06, small fleet change)
        plac_a = pre["time"] < "2024-07-01 00:00:00"
        plac_b = pre["time"] >= "2024-07-01 00:00:00"
        p_nt = float(np.mean(resid_pre[plac_b & nt_pre]) - np.mean(resid_pre[plac_a & nt_pre]))
        p_mid = float(np.mean(resid_pre[plac_b & mid_pre_m] - p_nt) - np.mean(resid_pre[plac_a & mid_pre_m]))
        p_eve = float(np.mean(resid_pre[plac_b & eve_pre] - p_nt) - np.mean(resid_pre[plac_a & eve_pre]))
        placebo_swing = p_mid - p_eve

        delta_fleet_mw = float(post["fleet_mw_p50"].mean() - pre.loc[pre_12m_mask, "fleet_mw_p50"].mean())

        rows.append({
            "region": region,
            "delta_fleet_mw": round(delta_fleet_mw, 1),
            "overnight_drift_mw": round(nt_drift, 1),
            "revised_midday_shift_mw": round(mid_shift, 1),
            "revised_evening_shift_mw": round(eve_shift, 1),
            "evening_boot_se_mw": round(float(np.std(boot_eves, ddof=1)), 1),
            "revised_duck_swing_mw": round(duck_swing, 1),
            "duck_swing_boot_se_mw": round(float(np.std(boot_swings, ddof=1)), 1),
            "duck_swing_ci95_lo": round(float(np.percentile(boot_swings, 2.5)), 1),
            "duck_swing_ci95_hi": round(float(np.percentile(boot_swings, 97.5)), 1),
            "placebo_2024_swing_mw": round(placebo_swing, 1),
            "implied_swing_mw_per_fleet_mw": round(duck_swing / max(delta_fleet_mw, 1.0), 3),
        })
    return pd.DataFrame(rows)


def evaluate_aemo_prr_jan_events(panel_30: pd.DataFrame, model_outputs_test: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Audit sustained late-evening exports on 10 Jan 2026 NSW1 & 26 Jan 2026 SA1 (AEMO FY26 PRR Figs 25-26)."""
    targets = [
        ("NSW1", "2026-01-10", "19:00", "AEMO FY26 PRR Fig 25: NSW customer exports rise into 19:00"),
        ("SA1",  "2026-01-26", "19:00", "AEMO FY26 PRR Fig 26: SA exports sustained into 19:00+ high-price period"),
    ]
    rows = []
    for reg, d_str, hr_str, note in targets:
        ts_1730 = pd.Timestamp(f"{d_str} 17:30:00")
        ts_1900 = pd.Timestamp(f"{d_str} {hr_str}:00")
        ts_1930 = pd.Timestamp(f"{d_str} 19:30:00")
        for mname, dfm in model_outputs_test.items():
            sub = dfm[(dfm["region"] == reg) & (dfm["time"] >= f"{d_str} 16:30:00") & (dfm["time"] <= f"{d_str} 21:00:00")]
            if sub.empty:
                continue
            r17 = sub[sub["time"] == ts_1730]
            r19 = sub[sub["time"] == ts_1900]
            r193 = sub[sub["time"] == ts_1930]
            rows.append({
                "event": f"{reg} {d_str}",
                "model": mname,
                "vpp_net_1730_mw": round(float(r17["vpp_net_mw"].iloc[0]), 1) if len(r17) else np.nan,
                "vpp_net_1900_mw": round(float(r19["vpp_net_mw"].iloc[0]), 1) if len(r19) else np.nan,
                "vpp_net_1930_mw": round(float(r193["vpp_net_mw"].iloc[0]), 1) if len(r193) else np.nan,
                "total_net_1900_mw": round(float(r19["net_mw"].iloc[0]), 1) if len(r19) else np.nan,
                "soc_pct_1900": round(float(r19["soc_frac"].iloc[0] * 100.0), 1) if len(r19) else np.nan,
                "sustained_at_1900": bool(len(r19) and float(r19["vpp_net_mw"].iloc[0]) > 25.0),
                "benchmark_note": note,
            })
    return pd.DataFrame(rows)


def run_full_backtest_and_selection(data_dir: str = "data/btm_battery") -> Dict[str, object]:
    """Run v2 end-to-end validation: Pareto multi-axis scorecard, matched Q2/Q3 QED, incremental DR, MPC replay, & corrected demand study."""
    panel_30 = pd.read_parquet(os.path.join(data_dir, "market", "nem_market_30min.parquet"))
    out_dir = os.path.join(data_dir, "models")
    os.makedirs(out_dir, exist_ok=True)

    # Check if Mode B predispatch vintages exist -> run issue-time MPC benchmark too!
    pd_vint_path = os.path.join(data_dir, "market", "predispatch_price_vintages.parquet")
    mpc_df = None
    if os.path.exists(pd_vint_path):
        from btm_battery.forecast_replay import run_forecast_replay_benchmark
        mpc_df = run_forecast_replay_benchmark(data_dir)

    m3_stats_rows = []
    m4_params_dict: Dict[str, dict] = {}
    m3_fitted_map: Dict[str, M3FittedRegion] = {}
    m4_params_map: Dict[str, M4CalibratedParams] = {}

    model_names = ["m1_rule", "m2_optim", "m3_stat", "m4_hybrid", "passive_only"]
    test_outputs_parts: Dict[str, List[pd.DataFrame]] = {m: [] for m in model_names}
    eval_rows = []

    for region in NEM_REGIONS:
        df_reg = panel_30[panel_30["region"] == region].sort_values("time").reset_index(drop=True)
        df_train = df_reg[df_reg["time"] <= TRAIN_END].copy()

        m3_fit = fit_m3_statistical(df_train, region)
        m3_fitted_map[region] = m3_fit
        m3_stats_rows.append({"region": region, **m3_fit.event_study_stats})

        m4_params = fit_m4_hybrid(df_train, region)
        m4_params_map[region] = m4_params
        m4_params_dict[region] = asdict(m4_params)

        outs_full = {
            "m1_rule": run_m1_rule(df_reg, region=region),
            "m2_optim": run_m2_optim(df_reg, region=region),
            "m3_stat": run_m3_statistical(df_reg, fitted=m3_fit),
            "m4_hybrid": run_m4_hybrid(df_reg, region=region, params=m4_params),
            "passive_only": run_m1_rule(
                df_reg, region=region,
                scenario=ScenarioSpec(name="passive_only", vpp_share_override=0.0, tou_share_override=0.0),
            ),
        }

        for mname, out_full in outs_full.items():
            iv_test = out_full.intervals[out_full.intervals["time"] >= TEST_START].reset_index(drop=True)
            test_outputs_parts[mname].append(iv_test)

            # Recompute test-year metrics strictly on the 12-month held-out test window
            n_td = max(len(iv_test) * 0.5 / 24.0, 1e-6)
            t_dis = float(iv_test["discharge_mw"].sum() * 0.5 / n_td)
            t_chg = float(iv_test["charge_mw"].sum() * 0.5 / n_td)
            out_test = ModelOutput(
                model_name=mname, region=region, scenario="baseline", resolution="30min",
                intervals=iv_test,
                summary={"avg_daily_discharge_mwh": round(t_dis, 2), "avg_daily_charge_mwh": round(t_chg, 2)},
            )
            phys = _physical_audit(out_test)

            t_iv = pd.to_datetime(iv_test["time"])
            hr = t_iv.dt.hour.to_numpy()
            net = iv_test["net_mw"].to_numpy()
            mw = iv_test["fleet_mw"].to_numpy()
            vpp_net = iv_test["vpp_net_mw"].to_numpy()
            vpp_mw = iv_test["fleet_vpp_mw"].to_numpy()
            rrp = iv_test["rrp"].to_numpy()

            # Diurnal profile vs 88%-RTE energy-conserving reference
            prof_24 = np.array([
                float(np.mean(net[hr == h] / np.maximum(mw[hr == h], 1.0))) if np.any(hr == h) else 0.0
                for h in range(24)
            ])
            prof_rmse = float(np.sqrt(np.mean((prof_24 - CSIRO_AEMO_DIURNAL_PROFILE_24H) ** 2)))
            prof_corr = float(np.corrcoef(prof_24, CSIRO_AEMO_DIURNAL_PROFILE_24H)[0, 1]) if np.std(prof_24) > 1e-6 else 0.0

            # Exact AEMO VPP Demo KSR #4 p. 43 metric: response frequency when RRP >= $10,000/MWh
            # (fraction of extreme >$10k intervals where VPP net export > 20% of enrolled MW)
            ext10k = rrp >= 10000.0
            resp_freq_10k = float(np.mean(vpp_net[ext10k] > 0.20 * np.maximum(vpp_mw[ext10k], 1.0))) if np.any(ext10k) else np.nan
            spk300 = rrp >= 300.0
            vpp_mw_ratio_300 = float(np.mean(vpp_net[spk300] / np.maximum(vpp_mw[spk300], 1.0))) if np.any(spk300) else np.nan

            eval_rows.append({
                "model": mname,
                "region": region,
                "n_test_intervals": int(len(iv_test)),
                "avg_daily_dis_mwh": round(t_dis, 2),
                "avg_daily_chg_mwh": round(t_chg, 2),
                "csiro_88rte_prof_rmse": round(prof_rmse, 4),
                "csiro_88rte_prof_corr": round(prof_corr, 4),
                "vpp_resp_freq_10k": round(resp_freq_10k, 3) if pd.notna(resp_freq_10k) else np.nan,
                "n_10k_intervals": int(np.sum(ext10k)),
                "vpp_ratio_300": round(vpp_mw_ratio_300, 3) if pd.notna(vpp_mw_ratio_300) else np.nan,
                **phys,
            })

    test_dfs = {m: pd.concat(parts, ignore_index=True) for m, parts in test_outputs_parts.items()}
    if os.path.exists(os.path.join(out_dir, "test_m2_issue_time_mpc_30min.parquet")):
        mpc_iv_all = pd.read_parquet(os.path.join(out_dir, "test_m2_issue_time_mpc_30min.parquet"))
        test_dfs["m2_issue_time_mpc"] = mpc_iv_all
        # Add MPC rows to eval_rows
        for region in NEM_REGIONS:
            iv_test = mpc_iv_all[mpc_iv_all["region"] == region].reset_index(drop=True)
            n_td = max(len(iv_test) * 0.5 / 24.0, 1e-6)
            t_dis = float(iv_test["discharge_mw"].sum() * 0.5 / n_td)
            t_chg = float(iv_test["charge_mw"].sum() * 0.5 / n_td)
            out_t = ModelOutput("m2_issue_time_mpc", region, "baseline", "30min", iv_test, {})
            phys = _physical_audit(out_t)
            hr = pd.to_datetime(iv_test["time"]).dt.hour.to_numpy()
            net, mw = iv_test["net_mw"].to_numpy(), iv_test["fleet_mw"].to_numpy()
            vpp_net, vpp_mw, rrp = iv_test["vpp_net_mw"].to_numpy(), iv_test["fleet_vpp_mw"].to_numpy(), iv_test["rrp"].to_numpy()
            prof_24 = np.array([float(np.mean(net[hr == h] / np.maximum(mw[hr == h], 1.0))) if np.any(hr == h) else 0.0 for h in range(24)])
            ext10k = rrp >= 10000.0
            spk300 = rrp >= 300.0
            eval_rows.append({
                "model": "m2_issue_time_mpc", "region": region, "n_test_intervals": int(len(iv_test)),
                "avg_daily_dis_mwh": round(t_dis, 2), "avg_daily_chg_mwh": round(t_chg, 2),
                "csiro_88rte_prof_rmse": round(float(np.sqrt(np.mean((prof_24 - CSIRO_AEMO_DIURNAL_PROFILE_24H) ** 2))), 4),
                "csiro_88rte_prof_corr": round(float(np.corrcoef(prof_24, CSIRO_AEMO_DIURNAL_PROFILE_24H)[0, 1]), 4),
                "vpp_resp_freq_10k": round(float(np.mean(vpp_net[ext10k] > 0.20 * np.maximum(vpp_mw[ext10k], 1.0))), 3) if np.any(ext10k) else np.nan,
                "n_10k_intervals": int(np.sum(ext10k)),
                "vpp_ratio_300": round(float(np.mean(vpp_net[spk300] / np.maximum(vpp_mw[spk300], 1.0))), 3) if np.any(spk300) else np.nan,
                **phys,
            })

    eval_df = pd.DataFrame(eval_rows)

    # 1. Matched-cohort Q2 2026 & Q3 2026 household meter proxy evaluation (C6)
    qed_q2_df, qed_q3_df = evaluate_matched_qed_household_proxy(panel_30, test_dfs, m4_params_map)

    # 2. AEMO FY26 PRR January sustained-export event audit (C9)
    prr_jan_df = evaluate_aemo_prr_jan_events(panel_30, test_dfs)

    # 3. Shared-timestamp spike aggregation & true counterfactual incremental DR + rebound (C8)
    event_agg_df, rebound_df = evaluate_shared_timestamp_events_and_incremental_dr(panel_30, test_dfs, m4_params_map)

    # 4. Multi-axis Pareto scorecard (NO single arbitrary weighted composite score!)
    q2_fleet_agg = qed_q2_df[qed_q2_df["population"] == "Full fleet (all vintages)"].groupby("model", as_index=False).agg(
        qed_q2_import_mae_kw=("import_gap_abs_err_kw", "mean"),
        qed_q2_import_bias_kw=("import_gap_err_kw", "mean"),
    )
    prr_agg = prr_jan_df.groupby("model", as_index=False).agg(
        prr_jan_1900_sustained_rate=("sustained_at_1900", "mean"),
        prr_jan_1900_vpp_mw_mean=("vpp_net_1900_mw", "mean"),
    )
    info_regime_map = {
        "m1_rule": "Causal simulator (ex-post price)",
        "m2_issue_time_mpc": "Strictly forecast-valid MPC (AEMO predispatch)",
        "m2_optim": "Ex-post LP upper bound (uses future 7d prices)",
        "m4_hybrid": "Ex-post hybrid (45% future LP + 55% rule)",
        "m3_stat": "Top-down residual diagnostic (non-conservative)",
        "passive_only": "Baseline: 0% VPP / 0% TOU counterfactual",
    }
    pareto = eval_df.groupby("model", as_index=False).agg(
        nem_daily_dis_mwh=("avg_daily_dis_mwh", "sum"),
        csiro_88rte_rmse=("csiro_88rte_prof_rmse", "mean"),
        csiro_88rte_corr=("csiro_88rte_prof_corr", "mean"),
        vpp_resp_freq_10k=("vpp_resp_freq_10k", "mean"),
        vpp_ratio_300=("vpp_ratio_300", "mean"),
        phys_pass_rate=("physical_pass", "mean"),
        mean_cycles_day=("cycles_per_day", "mean"),
        mean_implied_rte=("implied_rte", "mean"),
        mean_cons_err_pct=("conservation_err_pct_mwh", "mean"),
    )
    pareto = pareto.merge(q2_fleet_agg, on="model", how="left").merge(prr_agg, on="model", how="left")
    pareto["information_regime"] = pareto["model"].map(info_regime_map)
    # Order clearly by causal deployability & physical validity first (m1_rule selected as primary historical simulator,
    # m2_issue_time_mpc selected as primary forecast-valid controller)
    order_rank = {"m1_rule": 0, "m2_issue_time_mpc": 1, "m2_optim": 2, "m4_hybrid": 3, "passive_only": 4, "m3_stat": 5}
    pareto["_ord"] = pareto["model"].map(order_rank).fillna(9)
    pareto = pareto.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)

    selected_model = "m1_rule"
    selected_forecast_model = "m2_issue_time_mpc" if mpc_df is not None else "m1_rule"

    # 5. Corrected top-down capacity-scaling study (NO double BDU deduction + week block bootstrap + placebo!)
    scaling_df = run_corrected_capacity_scaling_study(panel_30)

    # 6. Sensitivity sweep on selected m1_rule using time-aligned shared spike timestamps + incremental DR!
    sens_specs = [
        ("Baseline (central)", ScenarioSpec(name="baseline")),
        ("Fleet Capacity -20%", ScenarioSpec(name="cap_m20", capacity_multiplier=0.80)),
        ("Fleet Capacity +20%", ScenarioSpec(name="cap_p20", capacity_multiplier=1.20)),
        ("VPP Share 0% (Passive+TOU)", ScenarioSpec(name="vpp_0", vpp_share_override=0.0)),
        ("VPP Share 10%", ScenarioSpec(name="vpp_10", vpp_share_override=0.10)),
        ("VPP Share 35%", ScenarioSpec(name="vpp_35", vpp_share_override=0.35)),
        ("VPP Share 50%", ScenarioSpec(name="vpp_50", vpp_share_override=0.50)),
        ("Low RTE (82%)", ScenarioSpec(name="rte_82", round_trip_efficiency=0.82)),
        ("High RTE (92%)", ScenarioSpec(name="rte_92", round_trip_efficiency=0.92)),
    ]
    warmup_start = TEST_START - pd.Timedelta(hours=48)
    shared_spike_times = panel_30[(panel_30["time"] >= TEST_START) & (panel_30["rrp"] >= 300.0)]["time"].unique()
    sens_rows = []
    for label, spec in sens_specs:
        parts_s = []
        for region in NEM_REGIONS:
            df_w = panel_30[(panel_30["region"] == region) & (panel_30["time"] >= warmup_start)].copy()
            inc_df = compute_incremental_dr(df_w, region=region, scenario=spec, model="m1_rule")
            parts_s.append(inc_df[inc_df["time"] >= TEST_START].reset_index(drop=True))
        all_s = pd.concat(parts_s, ignore_index=True)
        n_td = max(len(all_s) / 5.0 * 0.5 / 24.0, 1e-6)
        nem_daily_dis = float(all_s["discharge_mw"].sum() * 0.5 / n_td)
        eve_m = is_interval_ending_evening(pd.to_datetime(all_s["time"]), 17, 21)
        nem_eve_net = float(all_s[eve_m].groupby("time")["net_mw"].sum().mean())
        sh_s = all_s[all_s["time"].isin(shared_spike_times)].groupby("time").agg(
            net_mw=("net_mw", "sum"), vpp_net_mw=("vpp_net_mw", "sum"), inc_dr_mw=("incremental_dr_mw", "sum")
        )
        sens_rows.append({
            "scenario_label": label,
            "nem_avg_daily_discharge_mwh": round(nem_daily_dis, 1),
            "nem_evening_17_21_net_mw": round(nem_eve_net, 1),
            "shared_spike_net_mw": round(float(sh_s["net_mw"].mean()), 1),
            "shared_spike_vpp_net_mw": round(float(sh_s["vpp_net_mw"].mean()), 1),
            "shared_spike_incremental_dr_mw": round(float(sh_s["inc_dr_mw"].mean()), 1),
            "incremental_dr_share_pct": round(100.0 * float(sh_s["inc_dr_mw"].mean()) / max(float(sh_s["net_mw"].mean()), 1.0), 1),
        })
    sens_df = pd.DataFrame(sens_rows)

    # 7. Simulator-unified Demand-Response Function for Nov 2026 closing fleet
    dr_parts = []
    fleet_nov = pd.read_parquet(os.path.join(data_dir, "fleet", "monthly_fleet_by_region.parquet"))
    fl_nov = fleet_nov[fleet_nov["month"] == "2026-11-01"]
    for region in NEM_REGIONS:
        row = fl_nov[fl_nov["region"] == region].iloc[0]
        dr_parts.append(compute_demand_response_function(
            fleet_mw=float(row["mw_p50"]),
            fleet_mwh=float(row["mwh_p50"]),
            vpp_share=float(row["vpp_share_p50"]),
            tou_share=float(row["tou_share"]),
            region=region,
            avg_kwh_per_unit=float(row["avg_kwh_per_unit"]),
        ))
    dr_fn_df = pd.concat(dr_parts, ignore_index=True)

    # Persist all v2 validation evidence parquets
    eval_df.to_parquet(os.path.join(out_dir, "backtest_metrics_by_region.parquet"), compression="zstd", index=False)
    pareto.to_parquet(os.path.join(out_dir, "model_pareto_scorecard.parquet"), compression="zstd", index=False)
    qed_q2_df.to_parquet(os.path.join(out_dir, "qed_q2_2026_matched_proxy.parquet"), compression="zstd", index=False)
    qed_q3_df.to_parquet(os.path.join(out_dir, "qed_q3_2026_proxy.parquet"), compression="zstd", index=False)
    prr_jan_df.to_parquet(os.path.join(out_dir, "aemo_prr_jan_event_audit.parquet"), compression="zstd", index=False)
    event_agg_df.to_parquet(os.path.join(out_dir, "event_aggregation_audit.parquet"), compression="zstd", index=False)
    rebound_df.to_parquet(os.path.join(out_dir, "post_event_rebound.parquet"), compression="zstd", index=False)
    scaling_df.to_parquet(os.path.join(out_dir, "capacity_scaling_test.parquet"), compression="zstd", index=False)
    sens_df.to_parquet(os.path.join(out_dir, "sensitivity_sweep.parquet"), compression="zstd", index=False)
    dr_fn_df.to_parquet(os.path.join(out_dir, "demand_response_function.parquet"), compression="zstd", index=False)
    pd.DataFrame(m3_stats_rows).to_parquet(os.path.join(out_dir, "m3_event_study_stats.parquet"), compression="zstd", index=False)

    for mname, dfm in test_dfs.items():
        dfm.to_parquet(os.path.join(out_dir, f"test_{mname}_30min.parquet"), compression="zstd", index=False)

    params_payload = {
        "version": "v2.0",
        "selected_model": selected_model,
        "selected_forecast_model": selected_forecast_model,
        "train_end": str(TRAIN_END),
        "test_start": str(TEST_START),
        "m4_params": m4_params_dict,
        "m3_event_stats": m3_stats_rows,
    }
    with open(os.path.join(out_dir, "selected_model_params.json"), "w", encoding="utf-8") as f:
        json.dump(params_payload, f, indent=2)

    return {
        "selected_model": selected_model,
        "pareto": pareto,
        "qed_q2": qed_q2_df,
        "prr_jan": prr_jan_df,
        "event_agg": event_agg_df,
        "rebound": rebound_df,
        "scaling": scaling_df,
        "sens": sens_df,
        "mpc": mpc_df,
    }


if __name__ == "__main__":
    res = run_full_backtest_and_selection()
    print("\n=== V2 MULTI-AXIS PARETO SCORECARD (DEC 2025 - NOV 2026) ===")
    print(res["pareto"].to_string(index=False))
    print("\n=== MATCHED COHORT Q2 2026 HOUSEHOLD GRID-IMPORT PROXY ===")
    print(res["qed_q2"][res["qed_q2"]["population"].str.contains("matched")].to_string(index=False))
    print("\n=== AEMO FY26 PRR JAN 10 NSW & JAN 26 SA 19:00 SUSTAINED EXPORT AUDIT ===")
    print(res["prr_jan"].to_string(index=False))
    print("\n=== SHARED-TIMESTAMP EVENT AGGREGATION & INCREMENTAL DR ===")
    print(res["event_agg"].to_string(index=False))
    print("\n=== POST-EVENT REBOUND ENERGY (6H & 24H) ===")
    print(res["rebound"].to_string(index=False))
    print("\n=== CORRECTED REGIONAL DEMAND RESIDUAL STUDY (WEEK BLOCK BOOTSTRAP + PLACEBO) ===")
    print(res["scaling"].to_string(index=False))
    print("\n=== SENSITIVITY SWEEP (TIME-ALIGNED SHARED SPIKES + INCREMENTAL DR) ===")
    print(res["sens"].to_string(index=False))
