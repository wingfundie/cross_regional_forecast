from __future__ import annotations

import os
from typing import Dict, Tuple
import numpy as np
import pandas as pd

from btm_battery.types import NEM_REGIONS

# Pre-July 2025 national residential market census anchors from SunWiz Australian Battery Market Reports
# and Clean Energy Council Rooftop Solar and Storage Reports (national totals, all states incl. WA/NT).
SUNWIZ_NATIONAL_ANNUAL = {
    2015: {"units": 2000, "mwh": 14.0},
    2016: {"units": 6750, "mwh": 52.0},
    2017: {"units": 20789, "mwh": 175.0},
    2018: {"units": 21500, "mwh": 200.0},
    2019: {"units": 22661, "mwh": 233.0},
    2020: {"units": 23796, "mwh": 255.0},
    2021: {"units": 34731, "mwh": 388.0},
    2022: {"units": 47100, "mwh": 556.0},
    2023: {"units": 57000, "mwh": 656.0},
    2024: {"units": 72500, "mwh": 852.0},
}

# Jan-Jun 2025 (pre-CHBP H1 2025) national residential estimate (assumption prior before 1 Jul 2025 CHBP launch).
PRE_CHBP_H1_2025_NATIONAL = {"units": 38500, "mwh": 490.0}

# AEMO QED Q4 2025 reported CHBP cumulative MWh by NEM region (Jul-Dec 2025 snapshot taken Jan 2026).
AEMO_QED_Q4_2025_CHBP_MWH = {
    "NSW1": 1468.0,
    "QLD1": 776.0,
    "VIC1": 659.0,
    "SA1": 463.0,
    "TAS1": 32.0,
}

# Regional VPP / orchestrated share trajectories (fraction of installed BTM fleet MW; documented assumptions).
VPP_SHARE_ANCHORS: Dict[str, Dict[str, float]] = {
    "NSW1": {"2023-09": 0.10, "2024-11": 0.14, "2025-07": 0.18, "2026-11": 0.23},
    "QLD1": {"2023-09": 0.09, "2024-11": 0.12, "2025-07": 0.15, "2026-11": 0.19},
    "VIC1": {"2023-09": 0.10, "2024-11": 0.13, "2025-07": 0.16, "2026-11": 0.20},
    "SA1":  {"2023-09": 0.27, "2024-11": 0.30, "2025-07": 0.32, "2026-11": 0.35},
    "TAS1": {"2023-09": 0.05, "2024-11": 0.06, "2025-07": 0.08, "2026-11": 0.11},
}

# Share of non-VPP fleet on Time-of-Use (TOU) tariff arbitrage vs pure passive solar self-consumption.
TOU_SHARE_BASE: Dict[str, float] = {
    "NSW1": 0.24,
    "QLD1": 0.18,
    "VIC1": 0.32,
    "SA1": 0.26,
    "TAS1": 0.15,
}


def postcode_to_region(pc: object) -> str:
    s = str(pc).strip()
    if s.endswith(".0"):
        s = s[:-2]
    s = s.zfill(4)
    if not s.isdigit():
        return "OTHER"
    p = int(s)
    if (1000 <= p <= 2999) or (200 <= p <= 299):
        return "NSW1"
    if (3000 <= p <= 3999) or (8000 <= p <= 8999):
        return "VIC1"
    if (4000 <= p <= 4999) or (9000 <= p <= 9999):
        return "QLD1"
    if 5000 <= p <= 5999:
        return "SA1"
    if 7000 <= p <= 7999:
        return "TAS1"
    if 6000 <= p <= 6999:
        return "WA"
    if 800 <= p <= 999:
        return "NT"
    return "OTHER"


def _clean_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    ).fillna(0.0)


def _interp_vpp_share(region: str, month_ends: pd.DatetimeIndex) -> np.ndarray:
    anchors = VPP_SHARE_ANCHORS[region]
    ax = np.array([(pd.Timestamp(k + "-01") + pd.offsets.MonthEnd(0)).value for k in anchors.keys()], dtype=float)
    ay = np.array(list(anchors.values()), dtype=float)
    mx = np.array([m.value for m in month_ends], dtype=float)
    x_full = np.concatenate([[pd.Timestamp("2015-01-31").value, pd.Timestamp("2019-01-31").value], ax])
    y_full = np.concatenate([[0.01, 0.03 if region != "SA1" else 0.10], ay])
    return np.interp(mx, x_full, y_full)


def _cohort_pe_ratio(avg_kwh: float, pe_scale: float = 1.0) -> float:
    """Physical inverter-limited AC power-to-usable-energy ratio (kW_AC / kWh_usable).

    Australian DNSP residential connections are predominantly 5 kVA single-phase (or 10 kVA hybrid/3-phase).
    """
    if avg_kwh <= 0:
        return 0.40 * pe_scale
    inv_kw = min(4.8 + 0.165 * max(avg_kwh - 11.5, 0.0), 10.5)
    if avg_kwh < 11.5:
        inv_kw = max(3.0, 0.42 * avg_kwh)
    return float((inv_kw / avg_kwh) * pe_scale)


def _build_fleet_series(
    cap_reg: pd.DataFrame,
    cnt_reg: pd.DataFrame,
    chbp_ts_map: dict,
    hist_by_year: pd.DataFrame,
    non_sres_mult: float = 1.05,
    apply_lag_factors: bool = True,
    include_nov_nowcast: bool = True,
    pe_scale: float = 1.0,
    vpp_scale: float = 1.0,
) -> pd.DataFrame:
    """Build monthly cumulative stock stamped strictly at MonthEnd (closing stock of each month)."""
    lag_factors = {
        pd.Timestamp("2026-08-01"): 1.02,
        pd.Timestamp("2026-09-01"): 1.08,
        pd.Timestamp("2026-10-01"): 1.80,
    } if apply_lag_factors else {}

    all_months = pd.date_range("2015-01-01", "2026-11-01", freq="MS")
    month_ends = pd.DatetimeIndex([m + pd.offsets.MonthEnd(0) for m in all_months])

    records = []
    for region in NEM_REGIONS:
        cum_units = float(hist_by_year.loc[2014, region] * 2.3) if 2014 in hist_by_year.index else 100.0
        cum_mwh = cum_units * 0.0085
        cum_mw = cum_mwh * _cohort_pe_ratio(8.5, pe_scale=pe_scale)
        cum_cer_vol_units = float(hist_by_year.loc[2014, region]) if 2014 in hist_by_year.index else 0.0
        cum_chbp_raw_mwh = 0.0
        cum_chbp_raw_units = 0.0
        cum_chbp_jul_dec25_mwh = 0.0
        cum_chbp_jul_dec25_units = 0.0

        ss_mwh_vals = [float(cap_reg.loc[region, chbp_ts_map[pd.Timestamp(m)][0]]) for m in ["2026-06-01", "2026-07-01", "2026-08-01"]]
        ss_cnt_vals = [float(cnt_reg.loc[region, chbp_ts_map[pd.Timestamp(m)][1]]) for m in ["2026-06-01", "2026-07-01", "2026-08-01"]]
        nov_nowcast_mwh = float(np.mean(ss_mwh_vals)) if include_nov_nowcast else 0.0
        nov_nowcast_cnt = float(np.mean(ss_cnt_vals)) if include_nov_nowcast else 0.0

        vpp_series = np.clip(_interp_vpp_share(region, month_ends) * vpp_scale, 0.02, 0.70)

        for idx, m in enumerate(all_months):
            m_end = month_ends[idx]
            yr = m.year
            if m < pd.Timestamp("2025-07-01"):
                if yr in SUNWIZ_NATIONAL_ANNUAL:
                    nat_u = SUNWIZ_NATIONAL_ANNUAL[yr]["units"]
                    nat_mwh = SUNWIZ_NATIONAL_ANNUAL[yr]["mwh"]
                    months_in_bucket = 12.0
                else:
                    nat_u = PRE_CHBP_H1_2025_NATIONAL["units"]
                    nat_mwh = PRE_CHBP_H1_2025_NATIONAL["mwh"]
                    months_in_bucket = 6.0

                row_y = hist_by_year.loc[yr] if yr in hist_by_year.index else hist_by_year.loc[2024]
                reg_share = float(row_y[region] / max(row_y["Total"], 1.0))
                seas_w = 1.0 + 0.08 * np.sin(2.0 * np.pi * (m.month - 4) / 12.0)
                add_units = (nat_u * reg_share / months_in_bucket) * seas_w
                add_mwh = (nat_mwh * reg_share / months_in_bucket) * seas_w
                add_cer_vol = float(row_y[region]) / months_in_bucket
                avg_kwh_add = (add_mwh * 1000.0) / max(add_units, 1.0)
                pe_add = _cohort_pe_ratio(avg_kwh_add, pe_scale=pe_scale)
                add_mw = add_mwh * pe_add
                era = "pre_chbp_reconciled"
                unc_rel = 0.16
                chbp_raw_mwh_m = 0.0
                chbp_raw_u_m = 0.0
            elif m <= pd.Timestamp("2026-10-01"):
                mc, mn = chbp_ts_map[m]
                raw_mwh = float(cap_reg.loc[region, mc])
                raw_u = float(cnt_reg.loc[region, mn])
                lag_f = lag_factors.get(m, 1.0)
                add_mwh = raw_mwh * lag_f * non_sres_mult
                add_units = raw_u * lag_f * non_sres_mult
                add_cer_vol = 0.0
                avg_kwh_add = (raw_mwh * 1000.0) / max(raw_u, 1.0)
                pe_add = _cohort_pe_ratio(avg_kwh_add, pe_scale=pe_scale)
                add_mw = add_mwh * pe_add
                era = "chbp_cer_postcode" if lag_f <= 1.02 else "chbp_cer_lag_adjusted"
                unc_rel = 0.09 if lag_f <= 1.02 else 0.12
                chbp_raw_mwh_m = raw_mwh
                chbp_raw_u_m = raw_u
                if m <= pd.Timestamp("2025-12-01"):
                    cum_chbp_jul_dec25_mwh += raw_mwh
                    cum_chbp_jul_dec25_units += raw_u
            else:
                add_mwh = nov_nowcast_mwh * non_sres_mult
                add_units = nov_nowcast_cnt * non_sres_mult
                add_cer_vol = 0.0
                avg_kwh_add = (nov_nowcast_mwh * 1000.0) / max(nov_nowcast_cnt, 1.0) if nov_nowcast_cnt > 0 else 25.0
                pe_add = _cohort_pe_ratio(avg_kwh_add, pe_scale=pe_scale)
                add_mw = add_mwh * pe_add
                era = "chbp_nowcast"
                unc_rel = 0.13
                chbp_raw_mwh_m = 0.0
                chbp_raw_u_m = 0.0

            cum_units += add_units
            cum_mwh += add_mwh
            cum_mw += add_mw
            cum_cer_vol_units += add_cer_vol
            cum_chbp_raw_mwh += chbp_raw_mwh_m
            cum_chbp_raw_units += chbp_raw_u_m

            fleet_pe = cum_mw / max(cum_mwh, 1e-6)
            fleet_avg_kwh = (cum_mwh * 1000.0) / max(cum_units, 1.0)
            vpp_p50 = float(vpp_series[idx])
            vpp_p10 = max(0.02, vpp_p50 * 0.65)
            vpp_p90 = min(0.65, vpp_p50 * 1.40)
            tou_share = float((1.0 - vpp_p50) * TOU_SHARE_BASE[region])
            passive_share = float(max(0.0, 1.0 - vpp_p50 - tou_share))

            # MW sensitivity spread combines energy uncertainty + +/-10% P/E inverter-sizing spread
            mw_unc_rel = float(np.sqrt(unc_rel**2 + 0.10**2))

            records.append({
                "month": m,
                "month_end": m_end,
                "region": region,
                "era": era,
                "add_units": round(add_units, 1),
                "add_mwh": round(add_mwh, 2),
                "add_mw": round(add_mw, 2),
                "cum_units": round(cum_units, 0),
                "mwh_p10": round(cum_mwh * (1.0 - unc_rel), 2),
                "mwh_p50": round(cum_mwh, 2),
                "mwh_p90": round(cum_mwh * (1.0 + unc_rel), 2),
                "mw_p10": round(cum_mw * (1.0 - mw_unc_rel), 2),
                "mw_p50": round(cum_mw, 2),
                "mw_p90": round(cum_mw * (1.0 + mw_unc_rel), 2),
                "pe_ratio": round(fleet_pe, 4),
                "duration_hr": round(1.0 / max(fleet_pe, 1e-6), 2),
                "avg_kwh_per_unit": round(fleet_avg_kwh, 2),
                "vpp_share_p10": round(vpp_p10, 4),
                "vpp_share_p50": round(vpp_p50, 4),
                "vpp_share_p90": round(vpp_p90, 4),
                "tou_share": round(tou_share, 4),
                "passive_share": round(passive_share, 4),
                "cer_voluntary_cum_units": round(cum_cer_vol_units, 0),
                "cer_chbp_raw_cum_mwh": round(cum_chbp_raw_mwh, 2),
                "cer_chbp_raw_cum_units": round(cum_chbp_raw_units, 0),
                "chbp_jul_dec25_raw_mwh": round(cum_chbp_jul_dec25_mwh, 2),
                "chbp_jul_dec25_raw_units": round(cum_chbp_jul_dec25_units, 0),
            })

    return pd.DataFrame(records)


def build_fleet_tables(data_dir: str = "data/btm_battery") -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    fleet_dir = os.path.join(data_dir, "fleet")
    cap_raw = pd.read_parquet(os.path.join(fleet_dir, "cer_sgu_battery_capacity.parquet"))
    cnt_raw = pd.read_parquet(os.path.join(fleet_dir, "cer_sgu_battery_installations.parquet"))
    hist_raw = pd.read_parquet(os.path.join(fleet_dir, "cer_hist_voluntary_battery_1.parquet"))

    # 1. Clean CER historical voluntary state table (2014-2025)
    hist = hist_raw.copy()
    hist["year"] = pd.to_numeric(hist["Installation year"], errors="coerce")
    hist = hist.dropna(subset=["year"]).copy()
    hist["year"] = hist["year"].astype(int)
    for col in ["ACT", "NSW", "NT", "QLD", "SA", "TAS", "VIC", "WA", "Total"]:
        hist[col] = _clean_num(hist[col])
    hist["NSW1"] = hist["NSW"] + hist["ACT"]
    hist["QLD1"] = hist["QLD"]
    hist["VIC1"] = hist["VIC"]
    hist["SA1"] = hist["SA"]
    hist["TAS1"] = hist["TAS"]
    hist_by_year = hist.set_index("year")

    # 2. Clean CER CHBP postcode tables (Jul 2025 - Oct 2026)
    cap = cap_raw.copy()
    cnt = cnt_raw.copy()
    cap["postcode"] = cap.iloc[:, 0].astype(str).str.strip().str.zfill(4)
    cnt["postcode"] = cnt.iloc[:, 0].astype(str).str.strip().str.zfill(4)
    cap["region"] = cap["postcode"].map(postcode_to_region)
    cnt["region"] = cnt["postcode"].map(postcode_to_region)

    cap_mcols = [c for c in cap.columns if "Usable capacity in kWh" in c]
    cnt_mcols = [c for c in cnt.columns if "Installation Quantity" in c and "Total" not in c]
    for c in cap_mcols:
        cap[c] = _clean_num(cap[c])
    for c in cnt_mcols:
        cnt[c] = _clean_num(cnt[c])

    pc_merged = cap[["postcode", "region"]].copy()
    pc_merged["chbp_mwh_total"] = cap[cap_mcols].sum(axis=1) / 1000.0
    pc_merged["chbp_units_total"] = cnt[cnt_mcols].sum(axis=1)
    pc_merged["avg_kwh_per_unit"] = np.where(
        pc_merged["chbp_units_total"] > 0,
        (pc_merged["chbp_mwh_total"] * 1000.0) / pc_merged["chbp_units_total"],
        0.0,
    )
    pc_nem = pc_merged[pc_merged["region"].isin(NEM_REGIONS)].copy()
    pc_nem.to_parquet(os.path.join(fleet_dir, "postcode_fleet_chbp.parquet"), compression="zstd", index=False)

    cap_reg = cap[cap["region"].isin(NEM_REGIONS)].groupby("region")[cap_mcols].sum() / 1000.0
    cnt_reg = cnt[cnt["region"].isin(NEM_REGIONS)].groupby("region")[cnt_mcols].sum()

    chbp_ts_map = {}
    for mc, mn in zip(cap_mcols, cnt_mcols):
        ts = pd.to_datetime(mc.split(" - ")[0].strip(), format="%b %Y")
        chbp_ts_map[ts] = (mc, mn)

    # 3. Central reconciled monthly fleet (stamped at month_end!)
    fleet_df = _build_fleet_series(cap_reg, cnt_reg, chbp_ts_map, hist_by_year)
    fleet_df.to_parquet(os.path.join(fleet_dir, "monthly_fleet_by_region.parquet"), compression="zstd", index=False)

    # 4. Also compute monthly rooftop PV installed MW from CER SGU solar CSV so models use real CER PV growth!
    solar_pq = os.path.join(fleet_dir, "cer_sgu_solar_capacity.parquet")
    if os.path.exists(solar_pq):
        sol = pd.read_parquet(solar_pq)
        sol["postcode"] = sol.iloc[:, 0].astype(str).str.strip().str.zfill(4)
        sol["region"] = sol["postcode"].map(postcode_to_region)
        sol_nem = sol[sol["region"].isin(NEM_REGIONS)].copy()
        hist_col = [c for c in sol_nem.columns if "Historic Total" in c][0]
        m_sol_cols = [c for c in sol_nem.columns if " - Rated Power Output in kW" in c]
        sol_nem[hist_col] = _clean_num(sol_nem[hist_col])
        for c in m_sol_cols:
            sol_nem[c] = _clean_num(sol_nem[c])
        sol_g = sol_nem.groupby("region")[[hist_col] + m_sol_cols].sum() / 1000.0  # MW_dc
        pv_rows = []
        for r in NEM_REGIONS:
            cum_pv = float(sol_g.loc[r, hist_col])
            for c in m_sol_cols:
                m_ts = pd.to_datetime(c.split(" - ")[0].strip(), format="%b %Y")
                cum_pv += float(sol_g.loc[r, c])
                pv_rows.append({
                    "month": m_ts,
                    "month_end": m_ts + pd.offsets.MonthEnd(0),
                    "region": r,
                    "rooftop_pv_dc_mw": round(cum_pv, 2),
                })
            # Add Nov 2026 steady-state carry (Oct 2026 + Aug-Sep 2026 avg addition)
            last_3 = [float(sol_g.loc[r, c]) for c in m_sol_cols[-4:-1]]
            pv_rows.append({
                "month": pd.Timestamp("2026-11-01"),
                "month_end": pd.Timestamp("2026-11-30"),
                "region": r,
                "rooftop_pv_dc_mw": round(cum_pv + float(np.mean(last_3)), 2),
            })
        pv_df = pd.DataFrame(pv_rows)
        pv_df.to_parquet(os.path.join(fleet_dir, "monthly_rooftop_pv_by_region.parquet"), compression="zstd", index=False)

    # 5. Cross-source reconciliation table
    recon_rows = []
    dec24 = fleet_df[fleet_df["month"] == "2024-12-01"]
    dec25 = fleet_df[fleet_df["month"] == "2025-12-01"]
    oct26 = fleet_df[fleet_df["month"] == "2026-10-01"]
    nov26 = fleet_df[fleet_df["month"] == "2026-11-01"]
    for r in NEM_REGIONS:
        d24 = dec24[dec24["region"] == r].iloc[0]
        d25 = dec25[dec25["region"] == r].iloc[0]
        o26 = oct26[oct26["region"] == r].iloc[0]
        n26 = nov26[nov26["region"] == r].iloc[0]
        qed_mwh = AEMO_QED_Q4_2025_CHBP_MWH[r]
        recon_rows.append({
            "region": r,
            "dec2024_cer_voluntary_units": int(d24["cer_voluntary_cum_units"]),
            "dec2024_reconciled_units": int(d24["cum_units"]),
            "dec2024_reconciled_mwh": float(d24["mwh_p50"]),
            "dec2024_reconciled_mw": float(d24["mw_p50"]),
            "jul_dec2025_aemo_qed_chbp_mwh": qed_mwh,
            "jul_dec2025_cer_oct2026_vintage_mwh": float(d25["cer_chbp_raw_cum_mwh"]),
            "chbp_lag_uplift_ratio": round(float(d25["cer_chbp_raw_cum_mwh"]) / max(qed_mwh, 1.0), 3),
            "dec2025_total_mwh": float(d25["mwh_p50"]),
            "oct2026_cer_raw_chbp_mwh": float(o26["cer_chbp_raw_cum_mwh"]),
            "nov2026_reconciled_units": int(n26["cum_units"]),
            "nov2026_reconciled_mwh_p50": float(n26["mwh_p50"]),
            "nov2026_reconciled_mw_p50": float(n26["mw_p50"]),
            "nov2026_pe_ratio": float(n26["pe_ratio"]),
            "nov2026_vpp_share": float(n26["vpp_share_p50"]),
        })
    recon_df = pd.DataFrame(recon_rows)
    recon_df.to_parquet(os.path.join(fleet_dir, "source_reconciliation.parquet"), compression="zstd", index=False)

    # 6. Single-assumption fleet decomposition (vary ONE assumption at a time at Nov 2026!)
    decomp_specs = [
        ("Central reconciled (Nov 2026)", {}),
        ("No +5% non-SRES C&I uplift (1.00x)", {"non_sres_mult": 1.00}),
        ("No trailing STC lag adjustment (raw CER)", {"apply_lag_factors": False}),
        ("No Nov 2026 nowcast (through Oct 2026 only)", {"include_nov_nowcast": False}),
        ("Inverter P/E curve -10%", {"pe_scale": 0.90}),
        ("Inverter P/E curve +10%", {"pe_scale": 1.10}),
        ("VPP enrollment share low (0.65x)", {"vpp_scale": 0.65}),
        ("VPP enrollment share high (1.40x)", {"vpp_scale": 1.40}),
    ]
    base_nov = fleet_df[fleet_df["month"] == "2026-11-01"]
    base_mwh = float(base_nov["mwh_p50"].sum())
    base_mw = float(base_nov["mw_p50"].sum())
    base_vpp = float((base_nov["mw_p50"] * base_nov["vpp_share_p50"]).sum())
    decomp_rows = []
    for label, kw in decomp_specs:
        fdf = fleet_df if not kw else _build_fleet_series(cap_reg, cnt_reg, chbp_ts_map, hist_by_year, **kw)
        sub = fdf[fdf["month"] == "2026-11-01"]
        mwh = float(sub["mwh_p50"].sum())
        mw = float(sub["mw_p50"].sum())
        vpp = float((sub["mw_p50"] * sub["vpp_share_p50"]).sum())
        decomp_rows.append({
            "assumption_case": label,
            "nem_mwh": round(mwh, 1),
            "delta_mwh": round(mwh - base_mwh, 1),
            "nem_mw": round(mw, 1),
            "delta_mw": round(mw - base_mw, 1),
            "nem_vpp_mw": round(vpp, 1),
            "delta_vpp_mw": round(vpp - base_vpp, 1),
        })
    decomp_df = pd.DataFrame(decomp_rows)
    decomp_df.to_parquet(os.path.join(fleet_dir, "fleet_assumption_decomposition.parquet"), compression="zstd", index=False)

    return fleet_df, pc_nem, recon_df, decomp_df


if __name__ == "__main__":
    fleet_df, pc_nem, recon_df, decomp_df = build_fleet_tables()
    print("=== FLEET ASSUMPTION SINGLE-FACTOR DECOMPOSITION (NOV 2026) ===")
    print(decomp_df.to_string(index=False))
    print("\n=== CHECK MONTH-END TIMING (MAR & APR 2026) ===")
    for dt_s in ["2026-03-31", "2026-04-30", "2026-11-30"]:
        sub = fleet_df[fleet_df["month_end"] == dt_s]
        print(f"month_end={dt_s}: MWh={sub['mwh_p50'].sum():.1f}, MW={sub['mw_p50'].sum():.1f}, units={sub['cum_units'].sum():.0f}")
