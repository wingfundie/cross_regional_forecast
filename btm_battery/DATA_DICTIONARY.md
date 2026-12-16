# Data dictionary

All datasets cached under `data/btm_battery/` use fixed NEM time (UTC+10, no daylight saving), AEMO interval-ending timestamps, Zstandard-compressed Parquet storage (or UTF-8 JSON for compact audits), and the five NEM region identifiers (`NSW1`, `QLD1`, `VIC1`, `SA1`, `TAS1`).

---

## 1. Fleet tables (`data/btm_battery/fleet/`)

### `monthly_fleet_by_region.parquet`

Monthly reconciled behind-the-meter (BTM) battery fleet stock, additions, power/energy ratio, VPP/TOU/passive shares, and uncertainty bands (`2015-01-01` to `2026-11-01`, 715 rows = 143 months x 5 regions).

| Column | Type | Units | Description |
|---|---|---|---|
| `month` | datetime64[ns] | UTC+10 | First day of calendar month (label). |
| `month_end` | datetime64[ns] | UTC+10 | Exact calendar month-end timestamp (`MonthEnd(0)`) used for daily interpolation into market panels so cumulative stock is never pulled forward to the 1st of the month. |
| `region` | string | none | NEM region (`NSW1` includes ACT; `QLD1`, `VIC1`, `SA1`, `TAS1`). |
| `era` | string | none | Provenance tier (`pre_chbp_reconciled`, `chbp_cer_postcode`, `chbp_cer_lag_adjusted`, `chbp_nowcast`). |
| `add_units`, `add_mwh`, `add_mw` | float64 | count, MWh, MW | Monthly net additions (usable energy MWh and inverter-limited AC power MW). |
| `cum_units` | float64 | count | Cumulative installed residential and small-commercial BTM battery systems at `month_end`. |
| `mwh_p10`, `mwh_p50`, `mwh_p90` | float64 | MWh | Cumulative usable energy storage capacity (low, central, high structured sensitivity range). |
| `mw_p10`, `mw_p50`, `mw_p90` | float64 | MW | Cumulative inverter-limited AC power capacity (low, central, high structured sensitivity range). |
| `pe_ratio` | float64 | kW/kWh | Fleet average AC power-to-usable-energy ratio (`mw_p50 / mwh_p50`). |
| `duration_hr` | float64 | hours | Implied storage duration at nameplate power (`1 / pe_ratio`). |
| `avg_kwh_per_unit` | float64 | kWh/unit | Cumulative mean usable energy per installed system. |
| `vpp_share_p10`, `vpp_share_p50`, `vpp_share_p90` | float64 | fraction [0,1] | Share of fleet MW enrolled in active VPP orchestration. |
| `tou_share`, `passive_share` | float64 | fraction [0,1] | Non-VPP TOU tariff share and pure passive self-consumption share (`vpp_share_p50 + tou_share + passive_share == 1.0`). |
| `cer_voluntary_cum_units` | float64 | count | Raw cumulative CER voluntary historical state battery count (pre-July 2025). |
| `cer_chbp_raw_cum_mwh`, `cer_chbp_raw_cum_units` | float64 | MWh, count | Unadjusted CER SRES Cheaper Home Batteries postcode sum (Jul 2025 to Oct 2026). |

### `monthly_rooftop_pv_by_region.parquet`

Monthly cumulative installed small-scale rooftop solar DC capacity by NEM region derived directly from `cer_sgu_solar_capacity.parquet` (`month`, `month_end`, `region`, `rooftop_pv_dc_mw`). Provides a window-invariant denominator for rooftop PV capacity factor (`pv_cf = rooftop / rooftop_pv_dc_mw`).

### `fleet_assumption_decomposition.parquet`

Single-factor sensitivity decomposition of Nov 2026 NEM totals (`nem_mwh`, `delta_mwh`, `nem_mw`, `delta_mw`, `nem_vpp_mw`, `delta_vpp_mw`) isolating the `+5%` non-SRES C&I uplift, trailing STC lag completion, Nov 2026 nowcast, `+/-10%` inverter P/E curve, and `0.65x`/`1.40x` VPP enrollment share.

### `postcode_fleet_chbp.parquet` and `source_reconciliation.parquet`

Postcode-level Cheaper Home Batteries Program totals (`Jul 2025` to `Oct 2026`) mapped to NEM regions, and cross-source regional comparison reconciling CER Voluntary (2014-2024), SunWiz/CEC market census, AEMO QED Q4 2025 CHBP snapshot, and October 2026 CER postcode vintage.

---

## 2. Market and weather tables (`data/btm_battery/market/`)

### `nem_market_30min.parquet`

Contiguous 39-month half-hourly NEM market, weather, LOR notice, CER rooftop PV denominator, and `month_end`-interpolated fleet panel (`2023-09-01 00:30` to `2026-11-30 23:30`, **284,875 rows** = 56,975 contiguous intervals x 5 regions, zero missing timestamps including `2026-09-01 00:00:00`).

| Column | Type | Units | Description |
|---|---|---|---|
| `time` | datetime64[ns] | UTC+10 | Interval-ending half-hour timestamp. |
| `region` | string | none | NEM region (`NSW1`, `QLD1`, `VIC1`, `SA1`, `TAS1`). |
| `demand` | float64 | MW | AEMO regional operational demand (`DISPATCHREGIONSUM.TOTALDEMAND` 30-min mean). Already excludes `DISPATCHABLELOAD` (including `BDU_CLEAREDMW_LOAD`). |
| `rooftop` | float64 | MW | AEMO rooftop PV actual/estimate (`ROOFTOP_PV_ACTUAL`, preferring `MEASUREMENT`). |
| `rooftop_pv_dc_mw` | float64 | MW DC | Interpolated CER installed rooftop PV DC capacity on `month_end`. |
| `underlying_demand` | float64 | MW | Gross demand proxy (`demand + rooftop`). |
| `n_5min_obs` | int64 | count | Number of 5-minute dispatch observations aggregated into the half-hour (6 for complete intervals). |
| `wind`, `solar` | float64 | MW | Semi-scheduled wind and utility solar cleared MW. |
| `rrp`, `rrp_max5m`, `rrp_min5m` | float64 | $/MWh | 30-minute mean, max 5-minute, and min 5-minute regional reference price (`DISPATCHPRICE.RRP`). |
| `fcas_raise6_rrp`, `fcas_raise60_rrp`, `fcas_lower6_rrp`, `fcas_raisereg_rrp` | float64 | $/MW/h | 30-minute mean contingency and regulation FCAS regional prices. |
| `wdr_dispatched_mw`, `wdr_available_mw` | float64 | MW | Wholesale Demand Response Mechanism dispatched and available MW. |
| `bdu_gen_mw`, `bdu_load_mw`, `bdu_storage_mwh` | float64 | MW, MWh | Front-of-meter grid-scale Bidirectional Unit (BDU) cleared generation, load, and stored energy. |
| `dispatchable_load`, `nonscheduled`, `excess_gen_mw` | float64 | MW | Dispatchable load, non-scheduled generation, and excess generation from AEMO dispatch. |
| `temp_c`, `humidity_pct`, `cloud_pct`, `ghi_wm2`, `wind_100m` | float64 | C, %, %, W/m2, m/s | Capital-city regional weather (Open-Meteo archive). |
| `lor_level`, `lor_actual_flag`, `lor_stress_flag` | int8 | 0..3 / 0..1 | AEMO LOR notice level, actual LOR2/3 flag, and combined stress flag (`lor_level >= 2` or `rrp >= 1000`). |
| `price_spike_300`, `price_spike_1000`, `neg_price_flag` | int64 | 0/1 | Binary flags for `rrp >= 300`, `rrp >= 1000`, and `rrp < 0`. |
| `fleet_*` | float64 | MW, MWh, frac | Daily `month_end`-interpolated fleet capacity (`mw_p10..p90`, `mwh_p10..p90`, `cum_units`, `pe_ratio`, `vpp_share_p10..p90`, `tou_share`, `passive_share`). |

### `nem_market_5min_recent.parquet`

Native 5-minute dispatch panel covering the summer 2024-25 peak window (`2025-01-10` to `2025-02-28`) and the held-out test year (`2025-12-01` to `2026-11-30 23:55`, **596,165 rows**, **zero nulls across all core market, weather, PV, and fleet features**; AEMO's natively unpopulated `lor_surplus_mw` column remains null). Aligned to 30-minute rooftop PV, weather, and fleet columns strictly causally via `merge_asof(..., direction="backward")`.

### `predispatch_price_vintages.parquet`

Archived AEMO MMSDM `PREDISPATCHPRICE` (`REGION_PRICES`) half-hourly issue-time lead-1 price forecasts across `2025-12-01` to `2026-11-30` (**87,600 rows** = 17,520 half-hours x 5 regions). Narrow schema with 7 columns: `origin_time` (predispatch run origin), `receipt_time` (AEMO `LASTCHANGED` publication timestamp strictly prior to `delivery_time`, median lead 28.5 minutes), `delivery_time` (interval-ending half-hour timestamp), `lead_hh` (`1`), `region`, `pd_rrp` (issued predispatch RRP forecast in $/MWh), and `seqno` (AEMO `PREDISPATCHSEQNO`).

### `demand_identity_audit.json` and `aemo_lor_market_notices.parquet`

- `demand_identity_audit.json`. Direct 596,165-row verification of `DISPATCHABLEGENERATION - NETINTERCHANGE - TOTALDEMAND == DISPATCHABLELOAD` (`p99_abs_err_mw = 0.01 MW`, `corr_dispload_bdu_load = 0.9411`).
- `aemo_lor_market_notices.parquet`. 897 extracted AEMO `MARKETNOTICEDATA` LOR1/LOR2/LOR3 notices with `lor_level`, `regions_mentioned`, `effective_time`, and `creation_time`.

---

## 3. Validation and model evidence tables (`data/btm_battery/models/`)

- `model_pareto_scorecard.parquet`. Multi-axis held-out comparison across all 6 models (`m1_rule`, `m2_issue_time_mpc`, `m2_optim`, `m4_hybrid`, `passive_only`, `m3_stat`) with explicit `information_regime` labels.
- `qed_q2_2026_matched_proxy.parquet` and `qed_q3_2026_proxy.parquet`. Exact interval-ending `16:30-21:00` matched net grid-import reduction proxy vs AEMO QED Q2 2026 (10,000-home Jul-Dec 2025 cohort) and separate Q3 2026 seasonal benchmark.
- `aemo_prr_jan_event_audit.parquet`. 10 Jan 2026 NSW1 and 26 Jan 2026 SA1 17:30-19:30 sustained-export audit against AEMO FY26 PRR Figs 25-26.
- `event_aggregation_audit.parquet` and `post_event_rebound.parquet`. Time-aligned shared-timestamp spike DR (332 shared timestamps) separating enrolled `vpp_net_mw` from true `$80/MWh`-counterfactual `incremental_dr_mw`, plus 6-hour and 24-hour rebound charging recovery.
- `capacity_scaling_test.parquet`. Corrected `TOTALDEMAND` pre/post-CHBP duck-curve swing with 2-fold cross-fitting, matched 12-month seasons, 200-resample whole-week block bootstrap CIs, and 2024 placebo test.
- `issue_time_mpc_benchmark.parquet`. Equal-cost (`$42/MWh`), equal-warmup Mode B issue-time MPC vs ex-post perfect-foresight LP revenue capture, cycles, RMSE, SoC MAE, and predispatch spike-300 recall.
- `sensitivity_sweep.parquet`, `demand_response_function.parquet`, `backtest_metrics_by_region.parquet`, `m3_event_study_stats.parquet`, `selected_model_params.json`, and `test_*_30min.parquet`.
