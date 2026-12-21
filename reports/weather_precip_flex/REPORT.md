# When rain interrupts the heat  
Temperature misses and NEM demand

Rain can stop a hot day warming before its forecast peak. Cloud also cuts rooftop generation, so the largest reduction in grid demand can come later.

Research only · NSW · QLD · VIC · Weather through 2026-12-15 · AEST · UTC+10

## Executive summary

### 1. Are wet misses becoming more common?

No widespread increase. NSW and Queensland were nearly flat. Victoria rose from 3.0% to 4.7%, but the interval includes no change. Several severe 2026 cases stand out against this mixed record.

### 2. How does rain lower the maximum?

Earlier rain cuts off daytime heating. M3 reduces median pinball loss by 28.4% and q10 loss by 27.95% against the training baseline. In dry air, moving 8 mm from two hours after the peak to four hours before it deepens M2 cooling by 1.76°C.

### 3. Can we see the risk in advance?

General ≥3°C misses are predictable in archive replay. Logistic regression averages 0.519 PR-AUC. GFS reaches 0.70–0.76 with 78%–87% top-decile precision. Strict timing and D0 revisions rarely show a reliable gain over raw model disagreement.

### 4. What reaches the NEM?

For a 32°C to 27°C change, afternoon cloud offsets 58.4%–74.7% of the thermal load reduction. With no evening solar shock, demand falls by 1,316–1,899 MW. Both AEMO archives show upward mean afternoon revisions on rain busts in the full afternoon window.

A cool bust means the verifying daily maximum falls at least 3°C below forecast. A rerating is a change between forecasts. D1, D2, D3 and D5 denote nominal days ahead. Historical receipt times remain unverified.

## 1. Coverage and ground truth

All comparisons use fixed AEST (UTC+10) throughout summer. Open-Meteo previous-run offsets supply forecast histories. ERA5 provides a gridded verification field and IEM METAR reports provide airport checks. The NEM bridge uses local AEMO archives. These tables overlap and use different units of observation. Adding them would count the same weather repeatedly.

| Panel | First AEST date | Last AEST date | Rows | Issue days |
| --- | --- | --- | --- | --- |
| GFS long · site-days × lead | 2021-03-26 | 2026-12-15 | 50,184 | — |
| Multi-model · site-days × lead | 2024-03-14 | 2026-12-15 | 60,420 | — |
| Aligned common hours | 2024-03-14 | 2026-12-15 | 1,450,080 | — |
| ERA5 hours | 2021-03-25 | 2026-12-16 | 301,248 | — |
| NEM actual half hours | 2023-09-01 | 2026-12-20 | 165,492 | — |
| Predispatch | 2026-03-01 | 2026-12-15 | 1,965,639 | 247 |
| ST PASA | 2026-10-02 | 2026-11-29 | 137,376 | 53 |

The long series spans 5.7 years and the common panel spans 2.76 years. Sydney and Bankstown, Brisbane and Amberley, Melbourne and Laverton form the coastal and inland pairs. GFS and ECMWF cover both sites. ICON supplies metro temperature, rain and cloud only. The GFS ring samples four cardinal directions about 120 km from each metro at D1–D3. D5 lacks ring and older drift information.

| Panel | Model | Rows | Invalid Tmax | Missing daily rain | No airport Tmax | Missing water column |
| --- | --- | --- | --- | --- | --- | --- |
| common | ECMWF | 24168 | 0 | 42 | 8292 | 2640 |
| common | GFS | 24168 | 0 | 0 | 8292 | 2640 |
| common | ICON | 12084 | 36 | 24 | 136 | 1320 |
| long | GFS | 50184 | 570 | — | 17488 | 4392 |

Hourly labels retain the supplied time. Rain and radiation refer to the preceding hour. A valid day requires 24 unique temperatures for a 09–20 maximum. Rain onset begins at 06:00 with the first 0.5 mm hour or 1 mm cumulative total. A solar-elevation weighted 08–16 measure gives more weight to rain near midday. Missing readings invalidate the affected window. Dry days have no onset.

The common panel has 54 missing peak rain values and 15,105 missing ring maxima. Phase 1 flagged 198 negative precipitation values, 432 out-of-range cloud values and 2 supersaturated ERA5 values. Derived variables floor rain at zero, bound cloud to 0–100% and cap dewpoint at air temperature.

NEM half hours require six complete five-minute observations, separately for load and price. Two adjacent half hours form each hourly demand mean. Daylight saving does not shift the windows. The archive endpoints describe available rows, with regional gaps visible in the holdout table. AEMO report creation is a proxy for issue time. Receipt is unavailable.

| Archive | Issue days by month in 2026 |
| --- | --- |
| Predispatch | 03 (31), 04 (30), 05 (31), 06 (30), 07 (31), 08 (31), 09 (4), 10 (31), 11 (22), 12 (6) |
| ST PASA | 10 (31), 11 (22) |

## 2. Event census and trend tests

The long GFS series measures a **rain-associated miss**. The forecast must reach the site's 85th percentile (P85) within a 31-day seasonal window, ERA5 Tmax must finish at least 3°C lower, and ERA5 must record at least 1 mm during 08–16. Before the common panel, only forecast temperature is available. A wet outcome alone cannot identify a forecast timing error.

The latest twelve months start on 16 December 2025. Earlier observations form the reference. Each site and lead counts separately. The annual comparison holds the calendar window fixed to reduce seasonal distortion.

| State | Prior wet / n | Recent wet / n | Change (pp) | 95% CI (pp) | Adjusted OR [95% CI] |
| --- | --- | --- | --- | --- | --- |
| NSW | 141 / 2738 | 40 / 833 | -0.35 | -3.04 to +2.64 | 1.02 [0.49, 1.91] |
| QLD | 127 / 2352 | 31 / 578 | -0.04 | -3.95 to +4.58 | 0.76 [0.25, 1.78] |
| VIC | 48 / 1585 | 21 / 448 | +1.66 | -1.45 to +5.46 | 2.31 [0.79, 6.11] |

**[Figure 1 · Are rain-associated misses more frequent?](index.html#plot-1)**  
Phase 1 · Select calendar windows, odds or model revisions. Odds of one indicate no change. [Data](evidence/trends.csv)

The adjusted logit controls for seasonality, site, realised specific humidity and dewpoint, plus lagged SOI and AAO. Each odds interval includes one. Victoria warrants monitoring, but the data do not establish a structural break. Full-period P85 here is descriptive. A separate Pettitt test of rolling three-month rates permutes counts within each calendar month. State p-values range from 0.267 to 0.930.

### What changed between forecasts?

For D1–D3 the comparison ends at D0. For D5 the trend test ends at D1. Strict timing requires at least 1 mm extra peak rain with onset at least two hours earlier or a newly wet peak (previously under 0.5 mm, now at least 1 mm). The model samples differ because ICON covers metros only.

| Model | Prior n | Prior rate | Recent n | Recent rate | Change [95% CI], pp |
| --- | --- | --- | --- | --- | --- |
| ECMWF | 1774 | 1.18% | 1159 | 1.73% | +0.54 [-0.69, +1.93] |
| GFS | 2698 | 1.04% | 1859 | 1.24% | +0.20 [-0.46, +1.02] |
| ICON | 1313 | 1.22% | 792 | 1.52% | +0.30 [-0.90, +1.58] |

Restricting all three providers to the same elevated metro forecasts leaves 619 earlier and 361 recent cases. Changes are ECMWF +0.23 pp, GFS -0.05 pp, ICON +0.39 pp. The directions differ and all three paired intervals span zero.

### Attribution and independent checks

The census below uses D0 for every lead. After strict timing, the rule assigns other increases of at least 1 mm in the peak or 2 mm in the day, then cooling from cloud, radiation or wind, then residual thermal or synoptic changes. ICON has cloud alone for the third category. This ordering assigns one explanation per complete case.

| Comparison | Shift / new | Other rain | Cloud / wind | Other | Missing |
| --- | --- | --- | --- | --- | --- |
| D0 revision | 117 | 64 | 309 | 166 | 1 |
| ERA5 bust | 211 | 139 | 597 | 839 | 1 |

**[Figure 2 · What accompanies a sharp fall?](index.html#plot-2)**  
Phase 1 · P85 cases with complete attribution. Airport points use all temperatures. The pooled point includes all four stations. [Data](evidence/mechanisms.csv)

Across all temperatures on the common panel, airports reported rain, drizzle or thunderstorms in **441 of 503** wet busts (87.7%). Signed Tmax errors correlate at **r = 0.742** in that subset. Both errors share the original forecast. The airport observations check direction and rain occurrence, with repeated leads per storm.

### Largest shifted or newly wet cases in 2026

| AEST date | Site | Model | Comparison | ΔT °C | D0 °C | ERA5 °C | Peak rain mm, before → after |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-02-01 | Bankstown | GFS | D5 → ERA5 | -12.1 | 31.8 | 27.5 | 0 → 3.6 |
| 2026-02-22 | Melbourne | GFS | D5 → D0 | -11.5 | 26.0 | 26.2 | 0 → 2 |
| 2026-01-13 | Amberley | GFS | D5 → D0 | -9.9 | 24.8 | 32.6 | 0 → 2.7 |
| 2026-02-24 | Melbourne | ICON | D5 → D0 | -9.9 | 23.0 | 27.1 | 1.1 → 4.5 |
| 2026-10-22 | Amberley | GFS | D5 → D0 | -9.8 | 20.0 | 20.3 | 2.1 → 6.5 |

The largest changes explain why individual storms stand out. Compare D0 with ERA5 before interpreting a downward forecast revision as a realised miss. The case ranking includes all temperatures.

## 3. Rain timing and the daily temperature curve

Wet-bulb depression (WBD) is the gap between air and wet-bulb temperature. A larger gap leaves more room for evaporative cooling. Earlier cloud can suppress solar heating before rain arrives. Wind can then replace the warm air mass. Late rain may cool the evening while leaving the day's maximum intact.

The grid starts from a dry 35°C forecast peaking at 15:00. M2 uses precipitation and thermodynamics. M3 adds wind and shortwave changes. Each cell averages fitted quantiles equally over coastal and inland sites, models and leads. The surface holds the radiation shock at zero. The +2 and +4 hour columns move an effective dose outside its fitted 08–16 window and are extrapolations.

**[Figure 3 · How rain timing changes the daily maximum](index.html#plot-3)**  
Phase 2 · Mean ΔTmax in °C. Choose a state, quantile, wet-bulb depression, regime and model. More negative values mean deeper cooling. [Data](evidence/surfaces.csv)

### What changes at 8 mm?

* **Timing.** For dry air (WBD 12°C), M2 median ΔT changes from -3.15°C at 17:00 to -4.90°C at 11:00.
* **Humidity.** Against WBD 5°C, the dry M2 surface cools an additional 2.71°C at 11:00 and 2.91°C at 09:00.
* **Wind.** At 11:00 the M3 frontal proxy adds 0.78°C in humid air and 0.91°C in dry air. This paired contrast changes the cooling-wind fraction by 0.5. M2 and M3 estimate separate responses. Adding effects across fits would double-count cooling.

### Does the curve improve the forecast?

Three expanding validation folds precede training through 2025-09-30. The final 2025-10-08 to 2026-12-15 holdout follows a seven-day purge. Selection uses a frozen seasonal P85. The benchmark B0 uses unconditional training quantiles by state and lead. M1 fits splines. M2 and M3 constrain the direction of the response and sort predicted quantiles within each row. Skill is one minus the ratio of matched pinball losses.

| Fit | Cases | Median loss °C | Median skill | q10 skill | q05–50 coverage | Width °C |
| --- | --- | --- | --- | --- | --- | --- |
| B0 | 4415 | 0.906 | 0.0% | 0.00% | 48.0% | 3.83 |
| M1 | 4415 | 0.792 | 12.5% | 20.02% | 47.8% | 3.03 |
| M2 | 4415 | 0.698 | 22.9% | 24.68% | 46.5% | 3.13 |
| M3 | 4415 | 0.649 | 28.4% | 27.95% | 46.0% | 3.01 |

The q05–50 band has nominal coverage of 45%. These are conditional errors given realised weather shocks. They measure how to translate a scenario into temperature, leaving the chance of that scenario to the next section.

**[Figure 4 · When the heating curve breaks](index.html#plot-4)**  
Phase 2 · Synthetic dry day, 8 mm and 30 percentage points more cloud before onset. The 19:00 arrival extrapolates. Choose holdout skill for measured performance. B0 is the zero line. [Data](evidence/profiles.csv)

The hourly model fits pre-onset cloud suppression and a saturating post-onset response. On 436 rainy cases over 74 dates it lowers 12–18 hourly MAE from 2.41 to 2.24°C. A flat adjustment still has lower Tmax MAE (2.06 vs 2.30°C). The shape matters more for hourly load than for estimating a single maximum.

## 4. Advance warning of a cool bust

This replay uses only nominally available features. Each model and lead has its own expanding fit with seven clear days before evaluation. P85 uses years before the proxy issue year. The common sample spans 5 evaluation folds. A row represents a forecast, so the same weather system may contribute multiple errors.

B1 uses forecast rain and cloud. B2 uses the model minimum relative to the forecast, the spread and maximum peak rain. M1 is regularised logistic regression. M2 is LightGBM with a separate training-period calibration step. Climate variables enter a sensitivity test only. The table gives equal weight to each model × lead cell after pooling its evaluation folds. PR-AUC uses average precision.

| Outcome | Events / rows | B1 | B2 | M1 | M2 | Clear M1 gains vs B2 |
| --- | --- | --- | --- | --- | --- | --- |
| All busts | 991 / 5052 | 0.183 | 0.364 | 0.519 | 0.494 | 6 / 8 |
| Rain | 176 / 5052 | 0.119 | 0.143 | 0.163 | 0.130 | 2 / 8 |
| Timing | 107 / 5052 | 0.033 | 0.080 | 0.119 | 0.075 | 1 / 8 |
| D0 | 339 / 5052 | 0.136 | 0.267 | 0.279 | 0.210 | 0 / 8 |

**[Figure 5 · Which risks can be ranked in advance?](index.html#plot-5)**  
Phase 3 · Select average precision, successive additions to the feature set or M1 reliability for general busts. [Data](evidence/classification.csv)

A clear gain requires a positive lower bound on the paired 95% interval for M1 minus B2. The rain target includes both precipitation categories. Strict timing uses only the first. D0 includes every lead. Positive average differences can coexist with weak evidence at individual leads.

Adding model disagreement lifts M1 average precision by +0.048 after the available local and ring features. Ring and drift omit D5. In a separate tree permutation check, removing information about heat above seasonal P85 costs 0.055 on average across 8 reported cells. Correlated inputs limit interpretation of these rankings.

### General misses by provider and lead

| Provider | Lead | Cases | Event rate | PR-AUC | Precision¹ | Recall¹ | False alerts¹ | ECE (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ECMWF | D1 | 499 | 5.0% | 0.257 | 22.0% | 44.0% | 39 | 2.3 |
| ECMWF | D2 | 487 | 6.6% | 0.183 | 18.4% | 28.1% | 40 | 3.9 |
| ECMWF | D3 | 486 | 9.5% | 0.372 | 30.6% | 32.6% | 34 | 3.1 |
| ECMWF | D5 | 510 | 16.9% | 0.434 | 51.0% | 30.2% | 25 | 2.6 |
| GFS | D1 | 786 | 23.2% | 0.759 | 87.3% | 37.9% | 10 | 2.5 |
| GFS | D2 | 771 | 24.1% | 0.704 | 78.2% | 32.8% | 17 | 2.1 |
| GFS | D3 | 771 | 26.1% | 0.739 | 82.1% | 31.8% | 14 | 4.1 |
| GFS | D5 | 742 | 31.4% | 0.704 | 85.3% | 27.5% | 11 | 3.4 |

¹ Highest-ranked tenth within each replay, with fractional ties. A live alert threshold would need separate tuning. Expected calibration error (ECE) averages **3.0 percentage points** across cells. The reliability view instead pools counts within probability bins, so large cells contribute more.

Using the same forecast information, M1 linear quantile regression improves pinball loss by **28.7% at q10** and **30.2% at q25** against unconditional training quantiles. These scores concern the full temperature error distribution. They do not certify the timing of a storm.

## 5. Demand, rooftop solar and AEMO revisions

### The storm-cloud rooftop PV paradox

A cooler afternoon reduces air-conditioning demand. Storm cloud can cut rooftop generation, leaving the grid to supply more of the remaining load. A one-for-one conversion from temperature to net demand misses that second term.

The regional ridge model holds calendar and dewpoint fixed. At 32°C → 27°C the storm scenario reduces shortwave radiation by 250 W/m² in (12,16]. The (17,20] scenario imposes no solar change. The implied offset is cloud MW divided by the magnitude of thermal MW. This is a sensitivity calculation. The solar coefficient also absorbs correlated weather and does not isolate metered PV.

| Region | Dry PM MW | Cloud MW | Offset | Storm PM MW | Evening MW |
| --- | --- | --- | --- | --- | --- |
| NSW1 | -1,704 | +1,178 | 69.1% | -526 | -1,899 |
| QLD1 | -1,071 | +800 | 74.7% | -271 | -1,720 |
| VIC1 | -1,273 | +743 | 58.4% | -529 | -1,316 |

**[Figure 6 · How much of the cooling reaches the grid?](index.html#plot-6)**  
Phase 4 · The first view is modelled. Switch to realised group medians for demand and price with weekly 95% intervals. [Data](evidence/mw_scenarios.csv)

### Realised warm-season peaks

Each October–March region-day uses the D2 or D3 GFS or ECMWF forecast nearest the eligible median, after applying either P85 or 30°C. Verified days finish less than 1.5°C below forecast or warmer. Rain busts include both rain mechanisms. The table gives medians of independent (12,20] peak demand and regional reference price (RRP), with weekly 95% bootstrap intervals. Prices may peak in a different half hour.

| Region | Outcome | Days / priced | Peak MW [95% CI] | Peak $/MWh [95% CI] |
| --- | --- | --- | --- | --- |
| NSW1 | Verified | 47 / 43 | 9,955 [9,243, 11,106] | 234 [171, 364] |
| NSW1 | Rain bust | 16 / 13 | 8,782 [8,455, 9,428] | 192 [130, 311] |
| QLD1 | Verified | 173 / 173 | 8,528 [8,421, 8,667] | 179 [155, 217] |
| QLD1 | Rain bust | 14 / 14 | 8,036 [7,906, 8,203] | 154 [122, 249] |
| VIC1 | Verified | 103 / 93 | 6,789 [6,251, 7,031] | 161 [144, 176] |
| VIC1 | Rain bust | 11 / 9 | 5,758 [5,184, 6,036] | 88 [72, 134] |

Within each region and season-year, the mean peak difference (bust minus verified, weighted by bust days) is NSW1 -1,194 [-1,798, -537] MW, QLD1 -421 [-703, -121] MW, VIC1 -1,191 [-1,621, -684] MW. The price intervals are wide. Weather, outages and market conditions can move together, so these contrasts cannot establish a causal price effect.

### Holdout demand fit

Temperature weights minimise validation MAE in 2025 on a five-percentage-point grid. The complement of the inland weight applies to the coast. Fits through December 2025 use temperature hinges, moisture, solar radiation, hour, calendar and trend terms. Matched 2026 MAE skill compares with the preceding week and a pre-2026 seasonal median. Realised weather enters every regression.

| Region | Window | Inland | Last test | Hours | MAE MW | vs week | vs seasonal |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NSW1 | afternoon | 10% | 2026-11-22 | 1188 | 517 | 56.9% | 40.1% |
| NSW1 | evening | 55% | 2026-11-22 | 891 | 422 | 44.9% | 33.9% |
| QLD1 | afternoon | 20% | 2026-09-01 | 976 | 342 | 48.5% | 32.8% |
| QLD1 | evening | 25% | 2026-09-01 | 732 | 279 | 19.6% | 4.8% |
| VIC1 | afternoon | 0% | 2026-11-22 | 1188 | 563 | 47.0% | 30.7% |
| VIC1 | evening | 0% | 2026-11-22 | 891 | 302 | 50.2% | 41.8% |

### AEMO revisions on ERA5 rain busts

The pilot selects days with a qualifying D2 or D3 miss before summarising demand forecasts. Each snapshot is one complete report. Predispatch compares late minus early peaks. The full afternoon is a proxy using leads to the first interval end (23.75–24 hours and 1–4 hours). Evening uses 24–36 and 1–4 hours across all intervals. ST PASA compares D1 minus D3 DEMAND50. The archive contains **0 same-day ST PASA intervals**.

| Region | Window | PD n | Mean Δ MW | PD down | ST pairs | ST mean Δ MW | ST actual n |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NSW1 | afternoon | 16 | +61 | 25% | 7 | +304 | 7 |
| NSW1 | evening | 16 | +139 | 25% | 7 | +61 | 7 |
| QLD1 | afternoon | 10 | +11 | 40% | 5 | +188 | 0 |
| QLD1 | evening | 10 | -71 | 70% | 5 | -29 | 0 |
| VIC1 | afternoon | 11 | +7 | 55% | 5 | +210 | 5 |
| VIC1 | evening | 11 | -100 | 45% | 5 | +123 | 5 |

The sign is sensitive to the delivery window. In the stricter (13,16] Predispatch comparison the mean change is NSW1 +81 MW, QLD1 +17 MW, VIC1 -9 MW. Thin samples, unequal forecast horizons and missing actuals preclude an operational ranking. ST PASA DEMAND10 and DEMAND90 are upper and lower scenario envelopes.

## 6. Methods, limits and operational next steps

Research only. Previous-run offsets may combine model runs. Historical publication and receipt times are unverified.

ERA5 is reanalysis. Airport weather codes cannot establish local gauge amounts or exact rain onset.

Deterministic model disagreement is a proxy for uncertainty. The study has no full ensemble distribution.

AEMO forecast archives cover parts of 2026 only. Cloud coefficients combine solar and other weather associations.

The event models use 1,000 ISO-week bootstrap draws with full refits for pooled-lead odds. Risk intervals use 1,000 paired seven-day resamples. NEM comparisons use 1,000 weekly draws within season. Confidence intervals are exploratory with no multiplicity correction. Sparse tails and overlapping forecast cases limit precision. Regional temperature sensitivity above 34°C has limited support.

### Proposed operational validation

1. **BOM gauges.** Register station ID, coordinates, distance, elevation, instrument and active dates for each site. Retain original interval boundaries, accumulation units, quality flags, trace codes, revisions, publication and first receipt in UTC with file hashes. Australian METAR p01m is zero or unreported here. Keep its weather codes as an independent occurrence check. Build complete interval-ending hourly gauge totals in AEST, flag missing intervals, then repeat the same onset and peak rules. Compare gauge and ERA5 labels on identical complete cases, separately by station and season.
2. **GEFS via Icechunk.** Pin a read-only repository snapshot per retrieval. Store snapshot ID, provider, model version, initialisation, lead, valid time, grid coordinates, member ID, variable, units, publication time, first receipt and checksum. Target the full 31-member GEFS and 51-member ECMWF ENS sets as separate products. Verify expected member IDs per cycle and difference cumulative precipitation within each run and member, handling accumulation resets explicitly. Reject incomplete cycles and preserve prior snapshots.
3. **Replay before promotion.** Gate on both publication and receipt at the issue cutoff. Use one coherent cycle per product across sites. Derive member-wise Tmax, onset relative to peak, rain dose, WBD, shortwave and wind changes before computing event probabilities and quantiles. Freeze a versioned feature contract. Compare the ensemble challenger with B2, persistence, seasonal references and matched AEMO vintages using purged walk-forward splits. Separate selection, calibration, alert tuning and final evaluation. Report lead and seasonal skill, false alerts, precision, recall, coverage, width and sample counts. Feed only out-of-fold weather forecasts to the demand model.

## Evidence and provenance

The offline HTML includes all plots and data required to display them. Keep the evidence directory alongside the report for downloads. The [build manifest](manifest.json) records checksums and the UTC build time. Rebuild with `python scripts/run_weather_precip_flex.py --stage report`.

* [Coverage by lead, state and provider](evidence/coverage.csv) (48 rows)
* [Elevated forecasts · prior and recent rates](evidence/trends.csv) (20 rows)
* [Matched calendar windows](evidence/matched_years.csv) (18 rows)
* [Adjusted log odds and weekly refits](evidence/controlled_odds.csv) (3 rows)
* [Same-site and lead timing changes](evidence/matched_metros.csv) (4 rows)
* [Pettitt change-point tests](evidence/breaks.csv) (4 rows)
* [Attribution by model, lead and state](evidence/mechanisms.csv) (144 rows)
* [Airport temperature and rain checks](evidence/airports.csv) (5 rows)
* [Recent extreme revisions and errors](evidence/recent_cases.csv) (24 rows)
* [Mean conditional quantiles by scenario](evidence/surfaces.csv) (720 rows)
* [Conditional holdout scores by state and lead](evidence/holdout.csv) (256 rows)
* [Hourly scenario paths](evidence/profiles.csv) (720 rows)
* [Hourly validation errors](evidence/hourly_errors.csv) (72 rows)
* [Out-of-sample classification and paired intervals](evidence/classification.csv) (160 rows)
* [Ex-ante quantile scores](evidence/quantiles.csv) (96 rows)
* [Cumulative feature group changes](evidence/ablation.csv) (72 rows)
* [Reliability bins by provider and lead](evidence/reliability.csv) (73 rows)
* [LightGBM permutation checks](evidence/importance.csv) (120 rows)
* [Thermal and cloud components](evidence/mw_scenarios.csv) (144 rows)
* [Realised peaks and weekly intervals](evidence/washouts.csv) (12 rows)
* [Regional load sensitivity and benchmarks](evidence/demand_response.csv) (18 rows)
* [Predispatch revisions by weather cohort](evidence/predispatch.csv) (45 rows)
* [ST PASA vintage comparisons](evidence/stpasa.csv) (54 rows)
