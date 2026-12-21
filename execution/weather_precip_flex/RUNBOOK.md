# Weather flex-down operator guide

Use this package for research on Australian east-coast temperature and regional demand risk. All delivery hours use fixed AEST (UTC+10), including Melbourne and Sydney in summer. A positive demand delta means more grid demand. All paths below are relative to the repository root.

## Start here

Use Python 3.11 with pandas, numpy, pyarrow, scipy, requests, scikit-learn, highspy, LightGBM, threadpoolctl, Markdown and Plotly. The working environment and fitted versions are recorded in the bundle manifest. Use a trusted local bundle and matching libraries. The daily command needs HTTPS access to the Open-Meteo forecast, previous-runs and ensemble APIs. Windows trust anchors are applied by `nemic.common.session`.

**Daily forecast** from the repository root

```powershell
.\run_weather_flex_forward.cmd
python scripts/run_weather_precip_flex.py --stage forecast --horizon-days 7
```

These two commands are equivalent. Run one. Open the printed timestamped HTML or `results/weather_precip_flex/forward/latest/forward_briefing.html`. The run starts tomorrow AEST. Use 1–7 complete delivery days. Set `--no-ensemble` to omit the ensemble calls. The context CSV then contains headers only. Use `--bundle-dir PATH` for a different trusted bundle or `--output-dir PATH` for another parent of both timestamped and latest directories.

**Periodic update and refit** requires the local Phase 0 audit, complete Stage 1 snapshot, parquet files, source archives and phase 1 report under `data/weather_precip_flex` and the original NEM archive locations.

```powershell
.\run_weather_flex_refresh.cmd
```

The launcher performs the following two stages. Run them individually to check the refresh before fitting.

```powershell
python scripts/run_weather_precip_flex.py --stage refresh
python scripts/run_weather_precip_flex.py --stage train_bundle
```

The default inclusive cutoff is six days before the current UTC date. An explicit `--end-date YYYY-MM-DD` can request a later completed UTC day. Earlier dates never truncate history. UTC weather and METAR coverage and AEST climate labels are checked independently. The original year ranges remain in filenames for compatibility. New core temperatures also extend the long GFS series. ERA5 stops before the first incomplete day. The BOM and NOAA endpoints publish whole series, so refresh keeps new records and fills newly published SOI gaps. Local NEM tables are rebuilt from available local sources only when a growth or change check triggers.

Inspect `data/weather_precip_flex/refresh_manifest.json` for requested and available ends, rows added, HTTP attempts, no-op status and panel cutoff. The Stage 1 source ledger remains in `ingest_manifest.json`. Use `--skip-panels` only for acquisition, then `--force-panels` before fitting. A panel refresh runs the Phase 1 analyses. It can take much longer than a cache check. Never run two writers against one study directory.

**One command for all three stages**

```powershell
python scripts/run_weather_precip_flex.py --stage refresh_and_forecast --horizon-days 7
```

**Original historical campaign and report**

```powershell
python scripts/run_weather_precip_flex.py --stage all
python scripts/run_weather_precip_flex.py --stage report
python -m pytest tests/test_weather_precip_flex.py -v
python -m pytest -q
```

The first line runs the original fixed-snapshot stages in order, `ingest`, `events`, `flex`, `fragility`, `nem`, `report`. Use an isolated copy of the data cache for the frozen historical campaign because ingestion replaces canonical files. The second line alone regenerates the original report from consistent cached phase results. After refreshing Phase 1, old downstream results can have mismatched panel hashes. Rebuild the matching downstream phases before publishing that report. Do not treat a forward refit as a backtest.

## Models and governance

`models/weather_precip_flex/latest/` contains three trusted Python pickles, `bundle_manifest.json` and its SHA256 sidecar. The loader checks the manifest, schema, allowlist and every artifact before deserialization. These hashes detect corruption. Verify the manifest digest against a separately trusted copy before importing a bundle from another machine. A checksum stored alongside a pickle cannot authenticate its author.

* `phase2_bundle.pkl` holds the pooled elevated-day ERA5 conditional M2 and M3 pinball trees, continuous physical offsets and six state/regime hourly fits. The fitted parameters are pre-onset cloud response, maximum cooling amplitude, relaxation rate and frontal shift. Quantiles are rearranged into ascending order. Scores below the elevated training population are extrapolations.
* `phase3_bundle.pkl` holds provider-specific D1, D2, D3 and D5 M1 fits over all eligible days. The refit broadens the historical elevated-day analysis to provide daily screening. It adds Platt calibration to the original direct logistic probabilities. The last quarter of training dates supplies calibration with seven clear days after the early fit. Single-class splits retain identity calibration. Quantile regression uses the original linear penalty. The file includes train-only median fill and scaling, state base rates, pooled quantiles and a frozen 366-day site P85 curve from a circular 31-day ERA5 window. The manifest records both the allowlist and selected fields. Revised climate, outcomes and ensemble observations are excluded.
* `phase4_bundle.pkl` stores separate afternoon and evening ridge fits. Temperature combines coastal and inland sites using a 2025 validation search after pre-2025 training. Final coefficients use all matched hours through each region's available cutoff. Calendar, trend, temperature hinges, humidity and shortwave effects follow the study. Public holidays are not explicitly modeled.

Manifest parity measures numerical agreement only. Training rows overlap across sites and leads. No forward performance, forecast issuance or calibration quality has been independently certified. The source APIs may stitch runs. UTC and AEST receipt times identify acquisition, not the model cycle. Never use these results for dispatch instructions or as a promoted forecast feed.

## Reading the desk package

Each timestamped folder is named by run start in UTC. Its files are mirrored to `latest` after scoring. The Markdown and self-contained HTML briefings show the largest estimated bust probability among four site/provider combinations per state and day. This is a screen, not a regional probability. The HTML selector changes site, provider, temperature and MW charts and M3 scenario table. The regional chart uses both sites. `forward_manifest.json` records delivery dates, receipt times, raw directory, request parameters and hashes, actual drift counts, bundle hash, row counts and SHA256 for every other desk file. Raw responses and request records stay local under `data/weather_precip_flex/live/<run>/`.

**Keys in all CSVs** include `forward_date_aest`, `lead_days_actual` (calendar difference), `mapped_model_lead` (trained lead), `region` (NSW1, QLD1 or VIC1), `state` and `model` (deterministic provider). D+1/2/3/5 use their own lead. D+4 uses D3 and D+6/7 use D5. The latter three are approximations. Site tables add `site`. Where present, `role` indicates coastal or inland. Empty cells mean unavailable or inapplicable. Probabilities and fractions range from 0 to 1.

### forward_summary.csv

One row per site, day and provider. ICON contributes only to metro comparisons. Hours below are inclusive clock labels.

| Fields | Definition |
|---|---|
| `n_hours`, `n_valid_hours`, `n_core_hours`, `n_precip_hours`, `supersaturated_hours`, `scoreable` | Hour slots, valid temperatures, valid 09–20 temperatures, valid rain hours, dewpoint above air temperature hours and all-24-temperature check |
| `tmax_c`, `tmax_hour_aest`, `t_peak_mean_c` | Maximum over 09–20, earliest maximum hour, mean over 12–18 in °C |
| `precip_day_mm`, `precip_peak_mm`, `precip_prepeak_mm`, `precip_post_mm`, `precip_06_23`, `precip_solar_weighted` | Preceding-hour mm summed over 00–23, 08–16, 08–15, 17–23, 06–23 and solar-weighted 08–16 respectively |
| `precip_onset_hr`, `precip_com_hr`, `has_fcst_onset`, `fcst_onset_minus_peak_hr` | First hour since 06 with ≥0.5 mm or ≥1 mm cumulative, rainfall-weighted hour if ≥1 mm, onset indicator and onset minus Tmax hour |
| `cloud_peak_mean`, `sw_peak_mean`, `dewpoint_peak`, `q2_gkg`, `wbd_peak_mean` | Mean 09–16 cloud %, radiation W/m², dewpoint °C and specific humidity g/kg. Wet-bulb depression °C averages 11–16 |
| `u_mean_ms`, `v_mean_ms`, `cooling_wind_frac`, `cape_max`, `gfs_cape_max` | 10–18 east/north wind m/s and cooling-sector fraction, 09–16 own and GFS maximum CAPE J/kg |
| `ecmwf_tmax_c`, `gfs_tmax_c`, `icon_tmax_c`, `intermodel_n`, `intermodel_tmax_min`, `intermodel_tmax_spread` | Provider maxima, number available, minimum and range in °C |
| `det_minus_other_model_tmax`, `tmax_minus_intermodel_min`, `intermodel_precip_peak_max`, `intermodel_onset_spread`, `other_model_wetter_flag` | Own minus mean of others and minimum in °C, highest peak mm, onset range in hours, another provider wetter |
| `drift_dX_to_dY_{tmax,precip_peak,onset_hr}` | Current minus older nominal D-X forecast for the same site and date, in °C, mm or hours. D1 uses D2/D3, D2 uses D3/D5, D3 uses D5, D5 uses none. Missing onset may indicate dry weather. Unavailable drift uses the training imputer |
| `ring_{N,E,S,W}_precip_peak`, `ring_precip_peak_max`, `ring_precip_peak_mean`, `ring_wet_frac` | GFS 120 km directional peak mm, maximum, mean and fraction ≥1 mm |
| `ring_precip_day_max`, `ring_cloud_peak_max`, `ring_precip_onset_earliest_hr`, `ring_minus_site_precip_peak` | Ring maximum daily mm, maximum peak cloud %, earliest onset and ring maximum minus site peak mm. D5 excludes ring and CAPE from scoring |
| `p85_prior_c`, `tmax_minus_p85`, `tmax_minus_p85_prior`, `elev_p85_flag`, `elev_hot30_flag`, `sin_doy`, `cos_doy` | Frozen site P85, identical °C excess fields, Tmax ≥P85 and ≥30°C, annual harmonics |
| `p_bust_era5_3c`, `p_precip_bust_3c`, `p_precip_timing_bust_3c`, `p_rerate_3c` | Chances of ERA5 at least 3°C cooler, rain-attributed bust, stricter timing bust and D0 at least 3°C cooler. Independently calibrated estimates need not be nested |
| `exante_q{10,25}_delta_c`, `implied_tmax_q{10,25}_c` | Lower quantiles of ERA5 minus deterministic Tmax and corresponding absolute temperatures |
| `risk_tier`, `top_risk_drivers` | Illustrative thresholds on overall bust probability. LOW below 10%, WATCH from 10%, ELEVATED from 20%, HIGH from 35%. Drivers are descriptive inputs, not causal attribution |

### forward_scenarios.csv and forward_hourly_profiles.csv

`estimator` identifies M2 or M3. `scenario` identifies S0 current rain and timing with zero additional shock, S1 3 mm at 13h, S2 8 mm at 11h, S3 the same with +0.5 cooling-wind fraction, or S4 8 mm at 17h. The 15h reference gives −2, −4 and +2 hours. The model uses actual forecast peak time. `rain_mm`, `onset_hour_aest`, `onset_rel_peak_hr`, `delta_cooling_wind_frac`, `extrapolated_onset` and `wind_outside_support` describe the stress and flag arrival after 16h or resulting wind fraction above one. Stresses use the historical uniform 1/9 solar weight. S4 is a synthetic equivalent dose outside the peak window. `q{05,10,25,50}_delta_c` and `implied_tmax_q{05,10,25,50}_c` give conditional deltas and levels. S0 can include model bias.

Hourly profiles select elevated days, days ≥28°C or the state maximum if none qualify. `regime` is convective or frontal, `hour_aest` runs 08–20 and `wbd_c` is hourly wet-bulb depression. `baseline_c` is the original path, `flexed_c` includes an 11h 8 mm storm with +30 percentage points pre-onset cloud and `delta_c` is the difference. The original forecast may already contain rain.

### forward_nem_mw_flex.csv

Regional provider-day rows show window means over (12,16] and (17,20]. `baseline_{pm,eve}_mw` are conditional references. `inland_weight_{pm,eve}` are fitted shares with coastal weight equal to one minus inland. Each site temperature delta is applied uniformly to the corresponding hourly path with dewpoint held fixed. These paired quantile stresses do not estimate a joint MW quantile.

* `q10_dry_pm_delta_mw` applies the ex-ante P10 temperature shock. `pm_solar_offset_mw` isolates a fixed −250 W/m² afternoon radiation stress, including the trend interaction. Their sum is `q10_storm_pm_delta_mw`.
* `q10_eve_delta_mw` uses the temperature shock alone. `storm_{s2,s3}_{pm,eve}_delta_mw` applies M3 median stresses with the cloud change only in the afternoon. The fixed stress can exceed available sunlight. The radiation term combines rooftop-PV and other weather associations.

### forward_ensemble_context.csv

Live Ensemble Context is descriptive. `ensemble_model` pairs ECMWF ENS with ECMWF and GEFS with GFS. `det_tmax_c` is the deterministic reference. `ens_n_members` counts complete 24-hour paired traces against `ens_expected_members` of 51 or 31. `ens_tmax_p{10,25,50,90}` are member Tmax percentiles and `ens_det_minus_p10` is deterministic minus ensemble P10 in °C. `ens_prob_bust_3c` is the member fraction at least 3°C below deterministic and `ens_prob_peak_rain_1mm` is the fraction with ≥1 mm in 08–16. `ens_onset_iqr_hr` uses members with a defined onset. `ens_corr_rain_tmax` is Pearson correlation across members and `ens_slope_c_per_mm` regresses Tmax on peak rain. Undefined metrics are blank.

## Troubleshooting

* For HTTP 429 check the retry header and wait for quota reset. Acquisition is serial. Avoid parallel retries. On a persistent ensemble outage use `--no-ensemble` and label the missing context. Inspect the run's raw request ledger if a required delivery grid fails.
* For an ERA5 lag rerun on a later UTC day. A missing preceding SOI month or AAO day can delay panel eligibility. Never fill observations with forecast data.
* For hash mismatches restore trusted files or refit from verified panels. Do not edit checksums. Check `forward_manifest.json` timestamps before relying on `latest` after an interrupted run.
* For TLS errors verify Windows trust anchors and the repository certificate bundle. Keep certificate verification enabled. For offline viewing use a browser with JavaScript enabled, or read the Markdown and CSVs directly.
