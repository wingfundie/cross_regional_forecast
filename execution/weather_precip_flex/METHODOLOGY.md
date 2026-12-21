# Weather precipitation flex | End-to-end methodology specification

**Research snapshot through 15 December 2026 · NSW, Queensland and Victoria · fixed UTC+10**

[Scope](#scope) · [Stage 1 inputs](#inputs) · [Physics](#physics) · [Event tests](#events) · [Conditional flex](#flex) · [Fragility](#fragility) · [NEM demand](#demand) · [Forward use](#forward) · [Audit](#audit)

<a name="scope"></a>

## 1. Decision questions and limits of inference

A hot forecast depends on sustaining daytime heating. Extra cloud can suppress incoming shortwave radiation before rain starts. Evaporation can cool unsaturated air toward its wet-bulb temperature. A change to maritime or southerly flow can replace the air mass. If these changes arrive after the maximum, the evening can cool substantially with little change to the recorded maximum. The same cloud can reduce rooftop photovoltaic generation and offset part of the afternoon fall in grid demand.

The unit of weather analysis is one **site, delivery date, deterministic provider and nominal lead**. Write $F$ for that forecast's maximum, $F_h$ for its hourly path and $\Delta T$ for comparator minus forecast. Negative values indicate cooling. Repeated site, provider and lead observations of the same weather system do not represent independent storms.

| Question | Estimand | Information boundary |
|---|---|---|
| Have wet misses or timing revisions become more frequent? | Changes in conditional incidence, signed temperature errors and adjusted odds | Phase 1 retrospective archive census |
| How much heat is lost for a specified change in rain, wind or radiation? | Lower conditional quantiles of $\Delta T$ and a revised hourly path | Phase 2 uses realised or later-vintage shocks |
| Which elevated forecasts looked fragile in advance? | Event probabilities and lower error quantiles using only permitted forecast features | Phase 3 nominal issue-date replay |
| How much reaches the NEM? | Regional MW sensitivity, observed peak contrasts and changes between AEMO vintages | Phase 4 conditional weather regression and partial archive audit |

The study is isolated from the original six-interconnector conditional backtest (`run_pipeline.py` and top-level `nemic`), the QNI/VNI research campaigns and saved bundles, and the `nemic.production` registry and routing scaffold. It inherits no fitted parameters, operational status or performance claims from them. The labels B0, M1 and M2 have different definitions in Phases 2 and 3. No stage establishes a causal effect, a dispatch limit, a trading signal or a scheduled forecast service.

Open-Meteo Previous Runs supplies an unsuffixed D0 and `_previous_dayN` fixed day offsets. Hours within a day may come from different cycles. Neither a nominal offset nor a later archive download proves historical issue, publication, run coherence or first receipt. ERA5 provides gridded reanalysis. It cannot establish local gauge amounts or onset. Airport observations provide an independent temperature and occurrence check. The historical spread across two or three deterministic products has no ensemble-member probability interpretation. The archived AEMO pilot covers parts of 2026. The Phase 3 manifest records both `leakage_audit_pass=true` and `receipt_time_verified=false`. The first covers feature construction, the second limits the forecast claim.

<a name="inputs"></a>

## 2. Stage 1 — spatial network, time and storage

### 2.1 Fixed locations

| State | Region | Site | Role | Latitude | Longitude | IEM METAR proxy |
|---|---|---|---|---:|---:|---|
| NSW | NSW1 | Sydney | coastal | −33.87 | 151.21 | YSSY |
| NSW | NSW1 | Bankstown | inland | −33.92 | 150.99 | — |
| QLD | QLD1 | Brisbane | coastal | −27.47 | 153.03 | YBBN |
| QLD | QLD1 | Amberley | inland | −27.63 | 152.71 | YAMB |
| VIC | VIC1 | Melbourne | coastal | −37.81 | 144.96 | YMML |
| VIC | VIC1 | Laverton | inland | −37.86 | 144.75 | — |

Each coastal centre $(\phi,\ell)$ in degrees has four additional GFS sampling points. Set $d_\phi=120/111.32$ and $d_\ell=d_\phi/\cos(\pi\phi/180)$. Add $(d_\phi,0),(0,d_\ell),(-d_\phi,0),(0,-d_\ell)$ respectively for `_N`, `_E`, `_S` and `_W`. These 12 nominal 120 km points use `cell_selection=nearest`. Record returned coordinates and elevation by request. Both sites in a state share that coastal ring. The approximation does not trace a storm trajectory.

### 2.2 Canonical inputs

Local root is `data/weather_precip_flex/`. Each row below names a Zstandard Parquet file under `processed/`, with the extension omitted. Endpoints describe rows, including incomplete fields. All table times below are **AEST (UTC+10 year-round, no daylight saving)**. Preserve `valid_time_utc`, `valid_time_aest`, `valid_date_aest` and `hour_aest`. Use the date of the interval end, including midnight.

| Table | Rows | First through last AEST | Grain and payload |
|---|---:|---|---|
| `vintages_gfs_temp_2021_2026` | 301,248 | 2021-03-25 10:00 – 2026-12-16 09:00 | Six GFS sites, hourly temperature at five offsets |
| `era5_hourly_2021_2026` | 301,248 | 2021-03-25 10:00 – 2026-12-16 09:00 | Six sites, hourly reanalysis |
| `metar_hourly_2021_2026` | 200,832 | 2021-03-25 10:00 – 2026-12-16 09:00 | Four stations on an hourly grid |
| `vintages_core_2024_2026` | 362,880 | 2024-03-13 10:00 – 2026-12-16 09:00 | 15 provider–site combinations per hour |
| `vintages_doorstep_2024_2026` | 290,304 | 2024-03-13 10:00 – 2026-12-16 09:00 | 12 GFS points, hourly rain and cloud D1–D3 |
| `climate_indices` | 17,519 | 1979-01-01 – 2026-12-18 | Daily midnight calendar labels, revised BOM SOI and NOAA CPC AAO |
| `nem_actual_demand_30min` | 165,492 | 2023-09-01 00:30 – 2026-12-20 06:00 | Region and half-hour end, demand and price with separate counts |
| `nem_predispatch_demand` | 1,965,639 | 2026-03-01 00:30 – 2026-12-15 04:00 | Region, delivery and source member, 11,798 reports over 247 creation dates |
| `nem_stpasa_demand` | 137,376 | 2026-10-02 04:30 – 2026-11-29 04:00 | Same grain, 159 reports over 53 creation dates |

Weather requests use UTC dates inclusive, starting 2021-03-25 for the long panel and 2024-03-13 for common support, ending 2026-12-15. Use 180-day chunks for ERA5 and early GFS through 2024-03-12, 90 days otherwise. Append common GFS to the early temperature series. The Previous Runs endpoint is `https://previous-runs-api.open-meteo.com/v1/forecast` and ERA5 uses `https://archive-api.open-meteo.com/v1/archive`.

- At D0, D1, D2, D3 and D5 request `temperature_2m` (°C), `precipitation` (mm), `cloud_cover` (%), `shortwave_radiation` (W/m²), `dew_point_2m` (°C), `wind_speed_10m` (km/h) and `wind_direction_10m` (degrees) for `gfs_seamless` and `ecmwf_ifs025`. GFS adds `cape` at D1–D3. `icon_seamless` supplies only the first three fields at the three coastal sites. Unrequested fields in the union schema are structural nulls. ERA5 adds `surface_pressure` (hPa), `relative_humidity_2m` (%) and `total_column_integrated_water_vapour` (kg/m²) to the seven base fields.
- IEM ASOS report types 3 and 4 use UTC calendar-year chunks. Floor observation time to the UTC clock hour $[h,h+1)$, take the last non-null value separately for temperature, dewpoint, direction and wind in knots, retain last observation time and report count. Set `metar_rain_wx` to the maximum substring match `RA|DZ|TS` across reports, including SHRA and TSRA. No matching code in a reported hour gives zero. An absent hour has zero reports and null readings. All 434,630 raw `p01m` values were zero. Never translate these into dry hours or gauge millimetres.
- Parse BOM monthly SOI by YYYYMM and CPC daily `aao_index_cdas` by date. Join SOI to all days of its month, shift one calendar month for `soi_lag1m` and one day for `aao_lag1d`. Check the daily calendar from 1979, unique SOI months through at least November 2026 and SOI coverage through its last available month. Publication and historical receipt stay null. Same-month and same-day values are retrospective.
- AEMO source times are localised directly to fixed AEST. Section 7 specifies native observations, selection of issued reports and aggregation. Weather rain and shortwave retain their preceding-hour labels. METAR clock-hour bins have a different support and must retain that distinction.

### 2.3 Integrity and coverage

Hash sorted JSON of URL and parameters with SHA-256 for the original cache key. The refresh client can prefix a UTC-date namespace for lagged ERA5 and mutable climate responses. Reuse only matching request metadata and payload digest. Keep response headers, retrieval UTC, byte count, SHA-256 and returned grids. Validate ordered locations, zero UTC offset, exact field set, units and every expected UTC timestamp. Weather values are stored as float32. Inputs are sorted by entity keys and UTC, with duplicate keys and null times rejected. Recheck row counts and hashes after writing. `ingest_manifest.json` contains local archive hashes, the Phase 0 audit hash, HTTP accounting and inclusive gap runs `[first,last,count]` by group. An absent time and a null value at an existing time are distinct.

Acquisition is serial with 1.25 s minimum spacing. Estimated weather cost is sites times $\max(1,\text{fields}/10)$ times $\max(1,\text{days}/14)$. The rolling budgets are 600, 5,000 and 10,000 units per 60, 3,600 and 86,400 seconds, using Phase 0 costs and the persistent attempt ledger. Use reported cost when available. Allow seven attempts, connect/read timeouts 25/420 s, exponential delays starting at 2 s subject to Retry-After. HTTP 429 adds a minimum 65 s, 3,600 s for hourly or 86,400 s for daily limits. Other 4xx except 408 terminate retries.

**Known gaps, UTC unless indicated.** ERA5 column water is missing from 2024-01-01 00:00 through 2024-06-30 23:00, 4,368 hours per site. The derived ERA5 near-surface humidity remains complete. Long GFS D3/D5 lack the first 24/72 hours. D1/D2/D3/D5 gaps beginning 2023-12-30 00:00 end at 11:00 on 19/20/21/23 January 2024 respectively.

| April 2026 gap | Affected fields |
|---|---|
| 10 Apr 01:00 – 13 Apr 05:00 | ICON temperature D1/D3/D5 and rain and cloud D1/D2 |
| 17 Apr 13:00 – 22 Apr 23:00 | IFS dewpoint D1 and cloud D2/D3. D5 precipitation ends its gap at 21:00 on 22 Apr |
| 18 Apr 13:00 – 19 Apr 17:00 | GFS cloud D3/D5, CAPE D3 and ring cloud D3 |

In AEST, the last observed focal demand windows are 1 September 2026 in QLD1 and 22 November in NSW1/VIC1, with a September gap. All three peak price histories stop on 1 September. Later overnight observations cannot recover these peaks. Archive gaps do not establish provider outages.

<a name="physics"></a>

## 3. Phase 1A — hourly physics and frozen panels

### 3.1 Completeness and physical transformations

Recompute all local labels from UTC and check equality. Restrict weather analysis to local dates from 25 March 2021 through 15 December 2026. Within site/date and, for forecasts, model, sort by hour, reject duplicates, require `n_hours == 24` and the sequence 0 through 23. Partial boundary dates fall away. Each lead is reduced separately. Count finite temperatures over the day (`n_valid_hours`) and 09–20 (`n_core_hours`). A 12-hour complete core is diagnostic. Only 24 finite temperatures make `scoreable` true and enable **all** daily temperature summaries, including airport maxima. Other reductions propagate any missing value in their own window. Never compact, interpolate or fill missing weather hours.

Cast selected forecast and ERA5 fields to double and round to five decimals. Keep raw hourly fields. Daily calculations floor precipitation at zero and clip cloud to $[0,100]$. Psychrometrics use $D=\min(T,T_d)$ and flag $T_d>T$. The reported dewpoint mean retains the supplied dewpoint. The aligned forecast audit found 198 negative rain and 432 out-of-range cloud readings. ERA5 had two supersaturated site-hours, counted once.

For temperature in °C use liquid-water Magnus saturation pressure in hPa. Use finite surface pressure $P$ where present and 1013.25 hPa otherwise, including forecasts without pressure.

$$
e_s(x)=6.112\exp\left(\frac{17.67x}{x+243.5}\right),\qquad e=e_s(D).
$$

Solve the ventilated psychrometer balance

$$
f(w)=e_s(w)-0.00066(1+0.00115w)P(T-w)-e=0.
$$

Initialise $l=D,u=T$. Repeat **28** times. Set $m=(l+u)/2$, replace $l$ by $m$ if $f(m)<0$, otherwise replace $u$ by $m$ for a nonnegative residual. Return $T_w=(l+u)/2$ and enforce $D\le T_w\le T$. There is no residual-based stopping tolerance. The final bracket width is $(T-D)/2^{28}$ in exact arithmetic. Define

$$
\mathrm{WBD}=T-T_w,\qquad q_2=\frac{622e}{P-0.378e}\quad\text{g/kg}.
$$

`tw_c`, `wbd` and `q2_gkg` come from hourly inputs before averaging. $q_2$ measures near-surface moisture and does not reconstruct missing column water. No valid dewpoint means no derived wet bulb or humidity.

For meteorological direction $\theta$ in radians and speed $s$ in km/h, $u=-s\sin(\theta)/3.6$, $v=-s\cos(\theta)/3.6$ in m/s. Cooling is the indicator of positive speed and an inclusive direction sector in degrees, NSW 70–210, QLD 30–170, VIC 135–250. Missing speed or direction yields null. `cooling_wind_frac` is the mean indicator and serves as an air-mass proxy.

### 3.2 Diurnal reductions

All ranges in this table include both hour labels. Distinguish the eight-hour atmospheric peak window $W_{\rm peak}=09\ldots16$ from the **nine-hour rain exposure** $08\ldots16$.

| Labels | Fields and reduction |
|---|---|
| 00–23 | `precip_day_mm` sum, `n_precip_hours` finite count, `supersaturated_hours` count where available |
| 09–20 | `tmax_c` maximum and `tmax_hour_aest` first hour attaining it |
| 12–18 | `t_peak_mean_c` arithmetic mean |
| 08–16 / 08–15 / 17–23 | `precip_peak_mm` / `precip_prepeak_mm` / `precip_post_mm` sums. Pre-peak overlaps peak |
| 06–23 | `precip_06_23` sum, `precip_onset_hr` and `precip_com_hr` |
| 09–16 | Means `cloud_peak_mean`, `sw_peak_mean`, `dewpoint_peak`, `q2_gkg`, `tcwv` and maximum `cape_max` |
| 11–16 | `wbd_peak_mean` |
| 10–18 | `u_mean_ms`, `v_mean_ms` and `cooling_wind_frac` |
| 08–18 | METAR `rain_wx` maximum of hourly code flags |

With clipped hourly rain $p_h$, round sums and cumulative sums to five decimals. Require a finite 06–23 total $A$ for onset. Take the first $h\in\{6,\ldots,23\}$ with $p_h\ge0.5$ mm in one hour or $\sum_{j=6}^h p_j\ge1$ mm. An empty hit set gives null. The centre of mass is $\sum_{h=6}^{23}h p_h/A$ only for $A\ge1$. A single 0.5 mm hour can therefore yield onset without a centre of mass.

For local ordinal day $j$ starting at one, define $b=2\pi(j-81)/365$, declination $\delta=(23.45\pi/180)\sin b$, equation of time $E=9.87\sin(2b)-7.53\cos b-1.5\sin b$ and hour angle $H_h=(\pi/180)[15(h-12)+\ell-150+E/4]$. Use configured longitude $\ell$ in degrees and latitude $\phi_r$ in radians. The clear-sky solar-elevation proxy is

$$
w_h=\max(0,\sin\phi_r\sin\delta+\cos\phi_r\cos\delta\cos H_h),\qquad
P_\odot=\frac{\sum_{h=8}^{16}w_hp_h}{\sum_{h=8}^{16}w_h}.
$$

`precip_solar_weighted` is a weighted mean of hourly amounts. A uniform solar weight would give peak total divided by nine. Realised cloud never enters the weights.

### 3.3 Spatial and vintage features

Group by site, date and lead across available deterministic providers. `intermodel_n` counts valid maxima. With at least two, save `intermodel_tmax_min`, `intermodel_tmax_spread` (maximum minus minimum) and `det_minus_other_model_tmax` equal to own $F$ minus $(\sum_i F_i-F)/(n-1)$. Require at least two valid peak totals for `intermodel_precip_peak_max` and two defined onsets for `intermodel_onset_spread` (latest minus earliest). These supports may differ.

For each state/date at D1, D2 and D3 store the four `ring_{N,E,S,W}_precip_peak` amounts. Require four available peak totals for `ring_precip_peak_max`, `ring_precip_peak_mean` and `ring_wet_frac` (share at least 1 mm). Require four available values separately for `ring_precip_day_max` and `ring_cloud_peak_max`. `ring_precip_onset_earliest_hr` takes the earliest defined onset when all four 06–23 totals exist. All dry gives null. Attach by state/date/lead to every provider. D5 has no ring.

For each fixed model/site/date and field $x$, define `drift_d{old}_to_d{L}_{field}` as $x_L-x_{\rm old}$. Use `tmax`, `precip_peak` and `onset_hr` for the daily maximum, peak amount and onset. A negative onset drift means earlier rain. Preserve missing differences. Only the following pairs are admissible.

| Current lead | Older leads in feature order |
|---|---|
| D1 | D3, D2 |
| D2 | D5, D3 |
| D3 | D5 |
| D5 | None |

### 3.4 Panel assembly

Join D0 and D1 as comparators by site/date/provider, ERA5 and METAR by site/date, and climate by date. The hourly join uses site and UTC timestamp. Verify many-to-one joins, ERA5 temperature and $q_2$, climate completeness, equal GFS maxima in overlapping daily panels, and exact agreement between temperature eligibility and ERA5 outcome availability. Persist sorted panels with SHA-256 and missing counts.

| Processed panel | Complete AEST dates | Rows | Construction |
|---|---|---:|---|
| `daily_long_gfs_panel_2021_2026` | 2021-03-26 – 2026-12-15 | 50,184 | 2,091 days × 6 × 4 leads, approximately 5.7 years |
| `daily_event_panel_2024_2026` | 2024-03-14 – 2026-12-15 | 60,420 | 1,007 days × 15 × 4 leads, approximately 2.76 years |
| `hourly_aligned_2024_2026` | 2024-03-14 – 2026-12-15 | 1,450,080 | 1,007 days × 12 IFS/GFS site combinations × 5 offsets including D0 × 24 |

There are 570 and 36 unscoreable forecast maxima in the long and common daily panels respectively. The common panel has 54 missing peak rain totals, 15,105 missing ring maxima (D5), 6,600 missing ERA5 column-water means and zero missing ERA5 $q_2$ means. Count denominators per outcome.

<a name="events"></a>

## 4. Phase 1B — elevation, attribution and regime tests

### 4.1 Conditioning and outcomes

Map month/day onto leap year 2000 and subtract one from its ordinal day to form $j\in[0,365]$. For each site and target index $i$, use ERA5 daily maxima in eligible years with $((j-i+15)\bmod366)<31$. Take the linear empirical 0.85 quantile, null for an empty window. The elevation test compares **forecast** $F$ to that threshold with inclusive $\ge$. Missing inputs produce unknown membership.

| Flag | Reference and permissible use |
|---|---|
| `elev_p85` | `p85_c` from the full history through 2026-12-15. Descriptive only because future observations affect historical selection |
| `elev_p85_fixed` | `p85_fixed_c` through 2024 applied from 2025. Earlier membership null |
| `elev_p85_prior` | `p85_prior_c` from years strictly before the valid year, starting in 2022 where available. Phase 3 additionally aligns to issue year |
| `elev_hot28`, `elev_hot30`, `elev_hot32` | Fixed 28, 30 and 32°C thresholds respectively |

Primary census comparisons use full P85 and 30°C. Fixed P85, prior P85, 28°C and 32°C are sensitivities. Prior-only or frozen references prevent evaluation weather from redefining the validation cohort. `warm_season` is October–March and `warm_season_extended` is September–April.

Round each difference to five decimals. Define a sharp event at $\Delta T\le-3$°C. Missing comparisons remain unscored.

| Difference | Comparator minus $F$ | Flags |
|---|---|---|
| `delta_d0_c` | Same provider D0 | `rerate_3c`, `rerate_4c` |
| `delta_d1_c` | Same provider D1, only $L\ge2$ | `rerate_to_d1_3c` |
| `delta_era5_c` | ERA5 maximum | `bust_era5_3c`, `bust_era5_4c` |
| `delta_metar_c` | Paired airport maximum | `bust_metar_3c` |

For example, a D3 maximum of 35°C followed by D0 at 31°C and ERA5 at 33°C gives a −4°C rerating and a −2°C verification error. It enters the sharp D0 census only. With peak rain increasing from 0 to 1 mm by D0, rule 1 below applies even if the original forecast had no onset. A change from 0.4 to 1.0 mm alone would fail the separate 1 mm increase requirement.

The 4°C variants use $\le-4$. The first two rows describe forecast changes. Verification uses the latter two rows. A rerating can occur without a realised bust.

### 4.2 Ordered attribution

For D0, D1 or ERA5 on the common panel, compute each change as comparator minus original, rounded to five decimals. Let $P$ be peak rain, $A_d$ daily rain, $o$ onset, $S$ shortwave, $C$ cloud and $U$ cooling-wind fraction. A prime denotes the comparator. Require both $\Delta P$ and $\Delta A_d$ finite and a sharp event. Otherwise leave the category null. Save availability, peak change and onset change separately. Stop at the first satisfied rule.

| Order | Label | Test |
|---:|---|---|
| 1 | `precip_higher_shifted_or_new_peak` | $\Delta P\ge1$ and either $\Delta o\le-2$ hours or both $P<0.5$ and $P'\ge1$ |
| 2 | `precip_higher_other_timing` | $\Delta P\ge1$ or $\Delta A_d\ge2$ mm |
| 3 | `cloud_or_dry_wind_shift` | $\Delta S\le-80$ W/m² or $\Delta C\ge20$ percentage points or $\Delta U\ge0.25$ |
| 4 | `other_thermal_synoptic` | All remaining eligible sharp events |

Missing onset cannot satisfy the earlier-onset test, but newly wet peaks can qualify. A missing cooling channel never triggers rule 3. ICON can trigger it via cloud alone. Rule 4 is a residual category. These labels identify coincident changes without isolating physical causation.

### 4.3 Denominators and comparisons

- **Long GFS** requires elevation, signed error and corresponding rain measure. `sharp` is a 3°C miss. `wet_event` requires that miss and ERA5 peak rain at least 1 mm or, in the separate airport series, an 08–18 METAR code. This series cannot identify increases versus earlier forecast rain.
- **Common timing trend** uses D1/D2/D3 to D0 and D5 to D1, complete paired rain and finite revision. Only rule 1 counts as `wet_event`. The D0 census and Phase 3 rerating target use D0 for all leads. Compare providers on their own cases and again on the intersection of elevated, scoreable metro site/date/lead keys for all three. Compute paired differences in changes and label directions all up, all down, flat or mixed/zero.
- **Windows** compare 2025-12-16 through 2026-12-15 with all earlier dates. Separately restrict both sides to 1 September–15 December, yielding 2026 versus prior years pooled, and report each matched year. Repeat by state and pooled, each lead and pooled. Equally weight forecast rows. Tabulate $n$, sharp and wet counts, respective rates over $n$, wet share among sharp cases, mean and 10th percentile of signed change. Differences are recent minus prior.
- **Airport cross-check** pairs valid ERA5 and airport errors for all, P85 and 30°C cases. For all paired rows, ERA5 busts and wet ERA5 busts report Pearson correlation and mean METAR minus ERA5 error. Common wet uses rules 1–2 and long wet uses ERA5 peak rain at least 1 mm. Report airport bust confirmation and code hits among available wet checks. Both errors share $F$.
- **Case selection** pools D0 and ERA5 rule 1 cases at all temperatures, sorts by signed change ascending then date, site, model and lead, keeps one per state/date and retains the first 25 overall and first eight recent per state.

### 4.4 Regression and weekly uncertainty

For long GFS primary and prior-P85 samples, estimate a logistic GLM for `wet_event` and OLS for signed `delta`. The coefficient of interest is on $R=1$ for recent dates. With $a=2\pi\,\mathrm{DOY}/365.25$, the nested designs are

$$
X_0=(1,R),\qquad X_A=(X_0,\sin a,\cos a,\sin 2a,\cos 2a,\text{site indicators}),
$$
$$
X_B=(X_A,z(q_2^{ERA5}),z(T_d^{ERA5}),z(\mathrm{SOI}_{-1m}),z(\mathrm{AAO}_{-1d})).
$$

Drop the first site level. Standardise controls on the comparison sample using population SD floored at $10^{-10}$. `B_plus_tcwv` subsets the B design to observed column water and adds its subset-standardised value. These climate lags refer to delivery day. Report log odds or °C and exponentiate logistic coefficients and endpoints for odds ratios. No trend regression is fitted to common timing changes.

Use NumPy `default_rng(241215)`. Factorise occupied Monday–Sunday weeks (`W-SUN`) jointly across rows in each comparison. For $G$ weeks draw 1,000 multinomial count vectors $m$ with $G$ trials and equal probabilities. For raw differences recompute both period means with the same week weights, dropping zero-denominator draws. This preserves related sites, leads and paired providers.

For a full-rank $n\times k$ design require $n,G>k$ and both outcomes in each logistic period. Start coefficients at zero. Use $\mu=\sigma(X\beta)$ and $W_{ii}=\mu_i(1-\mu_i)$ for logit, $\mu=X\beta,W=I$ for OLS. Solve $H s=X^\top(y-\mu)$ with $H=X^\top W X$, updating by $s$ until $\max|s|<10^{-8}$ within 50 iterations. Reject condition number above $10^{12}$. With $e_R$ selecting the recent coefficient, define

$$
u_g=\sum_{i\in g}(y_i-\mu_i)x_i^\top H^{-1}e_R,\qquad
SE=\sqrt{\frac{G}{G-1}\frac{n-1}{n-k}\sum_g u_g^2}.
$$

Reject $SE<10^{-10}$. Use a two-sided Student $t_{G-1}$ test. Ordinary regression bootstrap columns use the one-step estimate $\hat\beta_R+\sum_g(m_g-1)u_g$. **Only A and B with more than one lead** also run 1,000 full weighted refits (`refit_*`). Use reduced QR coordinates, initialise at the full fit, split into ten batches, require condition number below $10^{10}$, allow 25 iterations with maximum step below $10^{-6}$ for logit and one solve for OLS. Discard unsuccessful draws.

For finite draws $d_b$ and point $d$, report 2.5th and 97.5th percentiles and centred two-sided $p=(1+\#\{|d_b-d|\ge |d|-10^{-12}\})/(B_{\rm valid}+1)$. Suppress intervals and bootstrap tests below 900 valid draws or range below $10^{-10}$. Flag empty periods, separation, rank, conditioning, convergence and degeneracy failures. All inference is exploratory without multiplicity adjustment.

### 4.5 Seasonal change-point test

Report calendar quarters and October–March seasons labelled by end year, including partial boundaries. For primary long targets, form monthly wet counts and eligible counts, filling empty months with zero counts. Drop partial March 2021 and December 2026. For April 2021–November 2026 calculate trailing three-month summed wet counts divided by summed eligible counts, omitting zero-denominator rates.

Rank finite rates with average ties. For $n$ finite points compute $U_t=\sum_{i\le t}(2r_i-n-1)$ skipping missing terms, $K=\max_t|U_t|$. Report the first maximising window end as `split_after` when $K>0$. Independently permute monthly numerator/denominator **pairs** across years within each calendar month 1,000 times. Rebuild overlapping rates and ranks for every permutation. Use $(1+\#\{K^*\ge K\})/1001$. This tests ordering conditional on seasonality. The estimated split is exploratory.

<a name="flex"></a>

## 5. Phase 2 — conditional temperature response

### 5.1 Sample and chronological design

Fit the IFS and GFS common panel separately for the responses `delta_era5_c` and `delta_d0_c`. This estimates **what would happen given a specified shock**. The comparator weather is known ex post. It cannot enter the advance-warning model. Fit both a pooled model and three independent state models for each condition and split. Both providers and all four leads share a fit within each scope.

`elev_p85_frozen` uses prior P85 for 2024 (history through 2023) and fixed P85 through 2024 thereafter. Separately refit `elev_hot30`. For each target require all transformed predictors finite, the target observed and forecast `precip_06_23` present, even for benchmarks with fewer inputs. For primary test prediction also include descriptive full-P85 rows, scoring them separately. Validation never changes the frozen threshold.

| Split | Expanding fit through | First evaluation | Last evaluation |
|---|---|---|---|
| cv1 | 2024-12-31 | 2025-01-08 | 2025-03-31 |
| cv2 | 2025-03-31 | 2025-04-08 | 2025-06-30 |
| cv3 | 2025-06-30 | 2025-07-08 | 2025-09-30 |
| test | 2025-09-30 | 2025-10-08 | 2026-12-15 |

Endpoints are inclusive AEST delivery dates. Leave seven entire days between each fit and evaluation. Record exclusions and empty validation cells. Use fixed settings without tuning on the final holdout.

### 5.2 Design and dry-onset convention

Let $P',o'$ be comparator peak rain and onset, $P,o$ their forecast counterparts, $h_F$ forecast maximum hour and $W$ forecast `wbd_peak_mean`. Keep the following numeric columns in order. Convert indicators to floats.

| Columns | Construction |
|---|---|
| `tmax_c`, `wbd_peak_mean`, `lead_days`, `inland`, `gfs`, `QLD`, `VIC` | $F,W,L$ and role, provider and state indicators, with NSW as reference |
| `log_rain`, `has_peak_rain`, `new_peak_rain_from_dry` | $r=\log(1+P')$, $1[P'\ge1]$, $1[P'\ge1, P<0.5]$ |
| `forecast_onset_missing` | $1[o\text{ missing}]$ |
| `onset_rel_peak_hr` | $a=o'-h_F$ if defined, otherwise $+16$ |
| `timing_shift_hr` | $s=o'-o$ if both exist. Otherwise −8 when a defined comparator onset is at or before $h_F$, zero in all other cases |
| `delta_precip_peak_mm`, `delta_precip_solar_weighted`, `delta_cooling_wind_frac`, `delta_sw_peak_mean` | Comparator minus forecast for $P,P_\odot,U,S$ respectively |

A dry onset has no measured time. The sentinel and fallback shifts are model encodings only. The daily fit checks forecast 06–23 completeness explicitly. It does not add a separate comparator 06–23 completeness filter beyond transformed inputs. Rain is allowed to be zero.

### 5.3 B0 and M1

At each $\tau\in\{0.05,0.10,0.25,0.50\}$, **B0_unconditional** uses the training empirical quantile of $y$ by state and lead, pooled across providers on the same eligible rows.

**M1_spline_quantreg** uses $t=\operatorname{clip}(a,-8,8)/8$ and $w=W/10$. Start with an intercept, then inland, GFS, peak-rain, newly wet, missing forecast onset, QLD and VIC indicators, followed by

$$
L/5,\ (F-30)/10,\ w,\ s/8,\ \operatorname{asinh}(\Delta P),\ \Delta P_\odot,\ rt,\ rw.
$$

Append degree-two B-spline bases for $r$ and $t$ with full knot vectors

$$
(0,0,0,0.7,1.6,3.2,3.2,3.2),\qquad
(-1,-1,-1,-0.25,0.25,1,1,1).
$$

Clip each spline argument to its boundary knots. Drop the last basis column in each block. Use the original $r$ in interactions. Append for QLD then VIC the state indicator times $(r,t,L/5)$. With $e_i=x_i^\top\beta-y_i$ and $\sigma$ the logistic function, minimise

$$
\frac1n\sum_i\left[0.01\log(1+\exp(e_i/0.01))-\tau e_i\right]
+\frac{0.0005}{2}\sum_{j>0}\beta_j^2 .
$$

Evaluate softplus with log-add-exp. The data gradient is $X^\top[\sigma(e/0.01)-\tau]/n$. Leave the intercept unpenalised. Initialise it at the training quantile and other coefficients at zero. Use BFGS with analytic gradient, `gtol=1e-6` and `maxiter=500`. Reject failure.

### 5.4 M2 and M3 monotone quantile boosting

**M2_monotone_lgbm_precip_only** removes the wind and shortwave changes. **M3_monotone_lgbm_full_mech** uses the full design. The difference measures adding both channels jointly. Neither fit is an additive correction to the other.

Define the continuous physical exposure

$$
D(x)=W(1-\exp(-r))\,\sigma(-a/3)
=W\frac{P'}{1+P'}\,\sigma(-a/3).
$$

Use $A=(D)$ for M2 and $A=(D,\Delta U)$ for M3. On training data solve ordinary least squares of $y$ on $A$, controls $(F,L,\text{inland},\text{gfs},\text{QLD},\text{VIC},W)$ and an intercept. M3 additionally controls for $\Delta S$. Retain only the coefficients on $A$, clip each **after** fitting at an upper bound of zero, and define $O(x)=A(x)\hat\gamma$. This is one shared offset per fit across quantiles. It allows continuous responses between tree splits.

For each $\tau$ let $b_\tau=Q_\tau(y-O)$ in training and tree label $z=y-O-b_\tau$. For current tree prediction $f$, use exact pinball subgradient $g=1[f>z]-\tau$ and constant positive curvature surrogate $h=0.16$. Train 100 rounds. The prediction before rearrangement is $O(x)+b_\tau+f_\tau(x)$. This custom objective avoids a native quantile leaf refit that would conflict with monotonicity.

| `monotone_constraints` sign | Columns |
|---|---|
| −1 | `delta_precip_peak_mm`, `log_rain`, `delta_precip_solar_weighted`, `has_peak_rain`, `new_peak_rain_from_dry`, `wbd_peak_mean`, `delta_cooling_wind_frac` |
| +1 | `onset_rel_peak_hr`, `timing_shift_hr`, `delta_sw_peak_mean` |
| 0 | All other retained predictors |

Look up signs in actual column order after dropping M2 exclusions. Use LightGBM `learning_rate=0.08`, `num_leaves=9`, `min_data_in_leaf=25`, `lambda_l2=1.0`, `max_bin=63`, `seed=42`, `num_threads=1`, `deterministic=True`, `force_col_wise=True` and `verbosity=-1`. Sort each row's four predictions ascending for every estimator. This order-statistic rearrangement guarantees zero crossings while preserving the four values. It does not fit an isotonic calibrator.

### 5.5 Scoring and scenario surface

For residual $u=y-\hat q_\tau$, pinball loss is $\rho_\tau(u)=\max(\tau u,(\tau-1)u)$. Report mean loss, skill $1-\bar\rho/\bar\rho_{B0}$ for positive reference loss, empirical $\Pr(y\le\hat q_\tau)$, mean width $\hat q_{.50}-\hat q_{.05}$ and inclusive band coverage (nominal 45%). Count rows with any adjacent reversal before and after sorting. Require finite predictions and identical counts across candidates.

Report pooled test scores, provider, state and state-by-lead cuts (lead 0 denotes pooled), both-onset and newly wet subsets and the descriptive P85 slice. Apply ERA5-scenario predictions and the same B0 unchanged to paired METAR errors, pooled and by airport. Do not refit on airport observations.

The primary pooled test fits generate **26,880 rows**, each with four quantiles. The two plotted dimensions are onset and dose.

| Axis | Values |
|---|---|
| Target × estimator | ERA5 and D0 × M2 and M3 |
| State × role × provider × lead | NSW, QLD, VIC × coastal, inland × IFS, GFS × 1, 2, 3, 5 |
| Forecast WBD | 5°C humid, 12°C dry |
| Arrival relative to 15:00 | −6, −4, −2, 0, +2, +4 hours, No Rain |
| Peak dose | 0, 1, 3, 8, 20 mm |
| Cooling fraction change | 0 convective, +0.5 coupled shift |

Set $F=35$°C at 15:00 with dry baseline, absent onset, zero solar exposure, wind fraction and shortwave. Effective dose is zero for No Rain or zero amount. Suppress comparator onset in either case. Use effective amount divided by nine for $\Delta P_\odot$ and hold $\Delta S=0$. Apply status precedence `no_rain_override` for missing arrival with positive amount, `zero_dose` for defined arrival with zero amount, `post_window_extrapolation` for remaining arrivals later than +1 hour, otherwise `reference`. Thus positive doses at **17:00 and 19:00 (+2 and +4)** are artificial exposures outside the 08–16 total. No physically consistent same-window accumulation is implied.

Check unique cells, finite ordered quantiles and all adjacent differences, holding other dimensions fixed. Later arrival including No Rain last must weakly raise the signed prediction. More rain, WBD or cooling fraction must weakly lower it, with tolerance $10^{-9}$. At 8 mm and zero wind change require strictly higher predictions at 19:00 than 11:00 and strictly lower predictions at WBD 12 than 5. The manifest records zero violations. The report displays ERA5 fixed-arrival means across roles, providers and leads. These are means of fitted quantiles.

### 5.6 Hourly truncation and relaxation

Use frozen elevated train/test cases with ERA5 peak rain $P'\ge1$ and ERA5 onset $o'\in[8,16]$. Require the full hourly path, all hourly forecast WBD values and finite pre-onset cloud change. Check both reconstructed maxima. Define `coupled_shift` by $\Delta U\ge0.25$ and `convective` otherwise. Fit separate state × regime parameters. Let $C_*$ be the mean ERA5 minus forecast cloud in percentage points from 06 through the hour strictly before onset, clipping each cloud series independently to 0–100. For $e=h-o'$,

$$
\hat T_h=F_h+
\begin{cases}
\beta C_*, & e<0,\\
-\gamma_{\max}\dfrac{P'}{P'+2}(F_h-T_{w,h})
\left[1-\exp\{-\lambda(e+0.5)\}\right]-d_f,&e\ge0.
\end{cases}
$$

The half-hour term gives cooling in the arrival hour. Relaxation scales the hourly wet-bulb gap and the frontal term allows additional cooling. The pre-onset term does not persist after onset. Fit by SciPy bounded `least_squares` on flattened $\hat T_h-T_h^{ERA5}$ over 06–20, using every eligible training rain case.

| Parameter | Initial | Lower | Upper |
|---|---:|---:|---:|
| $\beta$ °C/percentage point | −0.02 | −0.12 | 0 |
| $\gamma_{\max}$ | 0.5 | 0 | 1 |
| $\lambda$ per hour | 0.5 | 0.01 | 3 |
| $d_f$ °C, coupled only | 1 | 0 | 12 |

Fix $d_f=0$ for convection. Abort on optimisation failure. Save fitted parameters, active bounds and sample support. Compare raw, flat shift (matching state/regime training median daily ERA5 error applied every hour) and relaxation. Compute MAE and RMSE over 12–18 hourly errors and separately over differences of 09–20 maxima. Report cases, unique dates and hours, both for all eligible rain cases and the realised 3°C bust subset, pooled and by state/regime. The coupled fits have only 6, 6 and 7 training dates in NSW, QLD and VIC. Their frontal offsets hit the lower bound.

For the synthetic profiles interpolate linearly at hours $(0,5,7,9,11,13,15,16,18,20,23)$ through $(23,20,21,25,30,33.5,35,34.5,31,27,24)$°C. Set hourly WBD to $3+0.6(F_h-20)$, $P'=8$, $C_*=30$ and onset to 10, 12, 14, 16 or 19. Flag 19 as extrapolated. The resulting 720 rows cover three states, two regimes, five arrivals and 24 hours.

<a name="fragility"></a>

## 6. Phase 3 — nominal issue-time fragility and downside

### 6.1 Eligibility and leakage controls

Fit separately by panel, deterministic provider, lead, condition, fold and target. Pool states for fitting. Common fits use IFS and GFS. ICON contributes only to disagreement. The long panel uses GFS temperature. Sort by delivery date then site, reject duplicate forecast keys and fit separately on `elev_p85_prior` and `elev_hot30`.

Set `issue_date_proxy` to local delivery date minus $L$ calendar days. At a January crossover use the previous year's same site and calendar day's `p85_prior_c` from that panel. This excludes all years from the issue year onward. A missing lookup stays missing. Recompute prior membership and $F-\mathrm{P85}_{prior}$, checking unchanged membership elsewhere. This changes 32 common-panel and 34 long-panel memberships in the frozen inputs. Reindex already lagged SOI and AAO by the proxy issue date, giving the previous month and previous day relative to that date. Do not backfill. Climate remains a sensitivity because publication is unverified.

| Response | Definition |
|---|---|
| `bust_era5_3c` | ERA5 error at most −3°C |
| `precip_bust_3c` | ERA5 bust with rule 1 or 2 |
| `precip_timing_bust_3c` | ERA5 bust with rule 1 |
| `rerate_3c` | D0 revision at most −3°C, including D5 |
| `q10`, `q25` | 0.10 and 0.25 conditional quantiles of `delta_era5_c` |

Require ERA5 error, ERA5 bust and D0 flag. On common support also require both precipitation labels and `intermodel_tmax_min`. A known non-bust is negative even if rain attribution is missing. A sharp bust lacking attribution has unknown precipitation labels. The long panel omits both precipitation responses. Common eligibility across candidates controls comparison denominators while conditioning on label availability.

**Zero-leakage feature contract.** Before encoding and again on selected columns, require membership of `ISSUE_TIME_FEATURES[lead]`, reject mixed leads and reject any match of this anchored regular expression.

```text
^(?:d\d+_|era5_|metar_|delta_|rerate_|bust_|p85_c|elev_)
```

Independently recompute each same-model drift from strictly older leads and check equality including missing positions on the common panel. Reject any `drift_` field outside the current lead's list. The following groups specify the raw allowlist and the order within each group.

| Group | Raw columns |
|---|---|
| TEMP | `tmax_c`, `tmax_hour_aest`, `t_peak_mean_c`, `tmax_minus_p85_prior` |
| CALENDAR | `sin_doy`, `cos_doy`, `state`, `role` |
| THERMO | `precip_day_mm`, `precip_peak_mm`, `precip_prepeak_mm`, `precip_post_mm`, `precip_solar_weighted`, `precip_onset_hr`, `has_fcst_onset`, `fcst_onset_minus_peak_hr`, `cloud_peak_mean`, `sw_peak_mean`, `dewpoint_peak`, `q2_gkg`, `wbd_peak_mean`, `u_mean_ms`, `v_mean_ms`, `cooling_wind_frac` |
| RING | `ring_precip_peak_max`, `ring_precip_peak_mean`, `ring_wet_frac`, `ring_precip_day_max`, `ring_cloud_peak_max`, `ring_precip_onset_earliest_hr`, `ring_W_precip_peak`, `ring_S_precip_peak`, `ring_E_precip_peak`, `ring_N_precip_peak`, `ring_minus_site_precip_peak` |
| CROSS | `intermodel_tmax_spread`, `intermodel_tmax_min`, `det_minus_other_model_tmax`, `tmax_minus_intermodel_min`, `intermodel_precip_peak_max`, `intermodel_onset_spread`, `other_model_wetter_flag` |
| CLIMATE | `soi_lag1m`, `aao_lag1d` |

All leads permit TEMP, CALENDAR, THERMO, CROSS, CLIMATE, `site` and `intermodel_min_minus_tmax`. D1–D3 also permit RING, `cape_max`, `gfs_cape_max` and the three drift suffixes for each older lead in Section 3.3. The resulting raw sets have 54, 54, 51 and 35 entries for D1, D2, D3 and D5. Permitted columns are a superset of the columns used by any one fit.

Use calendar sine/cosine at $2\pi\,\mathrm{DOY}/365.25$. `has_fcst_onset` is defined only with a complete 06–23 total. Relative forecast onset subtracts $h_F$. The two minimum contrasts are $F-\min F_i$ and its negative. `other_model_wetter_flag` is one if maximum peak rain exceeds own rain and null when the difference is missing. Ring contrast subtracts own peak rain from the ring maximum. Attach GFS CAPE by site/date/lead. Encode site, state and role by sorted configured levels, dropping the first in each. Never learn levels from test data.

### 6.2 Expanding walk-forward and calibration

| Fold | Common train through | Common evaluation | Long train through | Long evaluation |
|---|---|---|---|---|
| 1 | 2025-03-14 | 2025-03-22 – 2025-08-31 | 2022-08-24 | 2022-09-01 – 2023-08-31 |
| 2 | 2025-08-31 | 2025-09-08 – 2025-12-31 | 2023-08-24 | 2023-09-01 – 2024-08-31 |
| 3 | 2025-12-31 | 2026-01-08 – 2026-04-30 | 2024-08-24 | 2024-09-01 – 2025-08-31 |
| 4 | 2026-04-30 | 2026-05-08 – 2026-08-31 | 2025-08-24 | 2025-09-01 – 2026-08-31 |
| 5 | 2026-08-31 | 2026-09-08 – 2026-12-15 | 2026-08-24 | 2026-09-01 – 2026-12-15 |

Require an eight-day difference between training end and first test date and every test proxy issue after training end. Skip empty tests. Pool nonoverlapping out-of-sample rows and reject repeated site/date within a job.

For each M2 binary response and feature stage let $c$ be the unique sorted training date at zero-based index $\lfloor0.75N_{\rm dates}\rfloor$. Fit an inner tree on dates strictly before $c-7$ days and predict raw logits $z$ on dates from $c$ onward. If either part has fewer than two classes, retain $(a,b)=(1,0)$. Otherwise minimise from $(1,0)$

$$
\sum_i[\log(1+\exp(a z_i+b))-y_i(a z_i+b)]+2[(a-1)^2+b^2],
\qquad 0.05\le a\le4,\quad -4\le b\le4.
$$

Reject optimisation failure. Refit the tree on all outer training rows and apply $\sigma(az+b)$. This is ridge-stabilised **Platt scaling**. No isotonic classifier calibration is implemented. An outer single-class training sample gives $(\sum y+0.5)/(n+1)$ for fitted classifiers. A constant M2 quantile target gives its constant value. Linear classifiers return direct probabilities.

### 6.3 Benchmark ladder and cumulative ablation

| Method | Fit |
|---|---|
| `B0_base_rate` | Training state event mean, falling back to overall training mean. For quantiles use the unconditional training quantile pooled across states |
| `B1_naive_det_rain` | `precip_peak_mm`, `precip_day_mm`, `cloud_peak_mean` using M1 linear estimators |
| `B2_raw_multimodel` | `intermodel_min_minus_tmax`, `intermodel_tmax_spread`, `intermodel_precip_peak_max` using M1 linear estimators |
| `raw_intermodel_min` | Direct minimum minus own maximum as a separate untrained quantile comparator |
| `M1_regularized_logit_or_qr` | L2 logistic classifier or **L1** linear quantile regression |
| `M2_lgbm_exante` | Binary LightGBM with calibration or native quantile LightGBM |

B1, B2 and raw minimum require common support. For linear estimators replace nonfinite predictor entries with training column medians, using zero for entirely missing columns. Fit `StandardScaler` on filled training rows only. Logistic regression uses `C=0.07`, `max_iter=500` and `tol=1e-6`. Linear quantile regression minimises mean pinball plus $0.012\|\beta\|_1$ excluding intercept. In the HiGHS dual maximise $y^\top u$ with $\tau-1\le u_i\le\tau$, $\sum_i u_i=0$ and $|X^\top u|\le0.012n$ componentwise. Use one thread, require an optimal result and take row duals as intercept and slopes.

Trees retain native missing values. Train 50 rounds with `objective=binary` or `quantile`, `alpha` equal to the quantile or 0.5 for binary, `learning_rate=0.07`, `num_leaves=7`, `min_data_in_leaf=22`, `lambda_l2=4.0`, `max_bin=31`, `seed=31723`, `num_threads=1`, `force_col_wise=True`, `verbosity=-1`. Phase 3 historical quantiles are independently evaluated without the Phase 2 sort.

For both fitted families refit cumulatively, skipping empty stages. Each increment is current minus previous metric on the same rows.

1. **Own** uses TEMP, CALENDAR, THERMO and GFS's own CAPE for GFS D1–D3.
2. **Ring** adds RING at D1–D3.
3. **Spread** adds CROSS and GFS CAPE for IFS D1–D3.
4. **Drift** adds the permitted older-lead contrasts.
5. **Climate** adds CLIMATE for sensitivity only.

Headline fits stop after drift, or spread for D5. Long GFS uses TEMP, CALENDAR and site, then older temperature drift alone where available. D5 stops at own. For common M2 headline and climate fits, seed a generator with 31723 plus fold number. For each explained stage use one shared test-row permutation across group and single-variable trials, moving encoded columns jointly. Pool folds and report original minus permuted average precision or the increase in pinball loss. Keep up to 15 features and 15 groups separately. Correlated variables may mask one another.

### 6.4 Evaluation

Score by state and overall, per fold and across pooled folds. For binary outcomes sort by descending probability, grouping equal scores. At group end $j$ let $t_j,f_j$ be cumulative true and false positives, $n_j=t_j+f_j$, with totals $N_+,N_-$. Starting from zero counts,

$$
AP=\frac{\sum_j(t_j/n_j)\Delta t_j}{N_+},\qquad
AUC_{ROC}=\frac{\sum_j(t_j-\Delta t_j/2)\Delta f_j}{N_+N_-}.
$$

PR-AUC denotes average precision. Record precision at the first group reaching 50% recall. For top 10% and 20% take $k=\lceil n b\rceil$ for budget fraction $b$. Allocate a fractional share of the boundary tie to fill exactly $k$. With weighted hits $H$, precision is $H/k$, recall $H/N_+$, false alerts $k-H$ and lift precision divided by prevalence. These retrospective budgets do not define live alert thresholds. For pooled overall scores apply the same alert weights before restricting to observed airport busts and, separately, available rain codes.

Brier loss is $\overline{(p-y)^2}$, Brier skill is one minus its ratio to matched B0. Bin by $\min(\lfloor10p\rfloor,9)$. ECE is $\sum_b n_b|\bar p_b-\bar y_b|/n$. Keep bin counts and means. For quantiles report mean predicted change, pinball, skill against B0 and raw minimum where available, empirical coverage and skill difference versus B2. Leave undefined metrics blank.

For common binary headline comparisons pooled across folds, group dates by $\lfloor(d-d_{\min})/7\rfloor$ within each state or pooled sample. Resample occupied blocks with replacement using equal-probability multinomial counts, preserving all sites and candidate pairs. Use 1,000 draws, generator seed 31723 per evaluation job. Recompute tie-aware AP and squared-error sums for each draw. Differences are $AP_m-AP_{B2}$ and $(SSE_{B2}-SSE_m)/SSE_{B0}$. Report percentile 95% intervals if at least 900 finite draws survive. These are paired score intervals without refitting. The report calls an AP gain clear only if its lower endpoint exceeds zero. No such interval is produced for quantile skill.

The headline report averages provider × lead metrics equally after pooling folds for common prior-P85 cases. Its reliability chart pools counts within bins. Read `phase3_oos_predictions.csv` with round-trip floating-point parsing to preserve ties. Filter panel and condition before aggregation.

<a name="demand"></a>

## 7. Phase 4 — regional operational demand and AEMO vintages

### 7.1 From dispatch observations to modelling windows

Use `DISPATCHREGIONSUM.TOTALDEMAND` in MW and `DISPATCHPRICE.RRP` in dollars/MWh for NSW1, QLD1 and VIC1 with numeric `INTERVENTION=0`. Keep native five-minute records. Start with sorted base tables, then PEC regional demand, then Q4 overnight files. Reject off-grid times, count duplicate and conflicting region/end keys separately and retain the first occurrence. The ingest recorded 11,304 duplicate demand rows and zero conflicting slots. Price had neither.

Assign each five-minute end to its ceiling half-hour end. Average **six distinct non-null** readings independently for demand and RRP. Preserve `n5_TOTALDEMAND` and `n5_RRP`, left-joining price to demand. Reapply both 6/6 checks before use. For hourly demand, assign half-hour ends to their ceiling hour and average exactly two valid halves. HE00 includes the preceding 23:30 and current 00:00. Price is used at half-hour resolution.

Join each region/hour to both ERA5 sites' temperature, dewpoint and shortwave with complete fields. Retain 2023-09-01 through 2026-12-31 where observed. The regression models **hourly mean MW**. Separately, daily audits take independent maxima of complete half-hour means for each variable.

| Window | Hour ends in regression | Required half hours for peak |
|---|---|---:|
| Afternoon $(12,16]$ | 13, 14, 15, 16 | 8 |
| Evening $(17,20]$ | 18, 19, 20 | 6 |
| Combined $(12,20]$ | Daily comparison only | 16 |
| Strict afternoon $(13,16]$ | Predispatch sensitivity only | 6 |

A missing interval invalidates the affected peak. Demand and price peaks may occur at different times, as may forecast and actual peaks.

### 7.2 Regional composite and ridge regression

Fit one model per region and focal window. Fit other hours independently for the full diurnal curve. Within-window hour reports reuse the pooled window coefficients. With inland weight $w$ let $T=(1-w)T_c+wT_i$. Always use equal coastal/inland means for dewpoint $D$ and radiation $S$. Write $[x]_+=\max(0,x)$ and define

$$
Z(T,D)=([T-22]_+,[T-26]_+,[T-30]_+,[T-34]_+,[18-T]_+,D[T-24]_+/20).
$$

Let $t$ be elapsed fractional days since local 2026-01-01 00:00 divided by 365.25, $a=2\pi t$, $s=S/100$, $J$ the seven weekday indicators (Monday first), $H$ the 24 hour indicators (00 first), $B$ the Saturday/Sunday indicator and $A=(\sin a,\cos a,\sin2a,\cos2a)$. The ordered design and objective are

$$
X=(Z,s,st,t,J,A,H,HB,H\sin a,H\cos a),\qquad
\min_{\alpha,\beta}\sum_i(y_i-\alpha-X_i\beta)^2+60\|\beta\|_2^2 .
$$

Use scikit-learn Ridge with an unpenalised intercept and Cholesky solver, retaining the physical scales above. Weekday captures calendar effects imperfectly. There is no explicit public holiday series.

For each regional fit, train on available September 2023–December 2024 and choose the first minimum 2025 MAE over $w=0,0.05,\ldots,1$. Refit through December 2025 and evaluate available 2026 hours. Also refit coastal-only and equal-weight alternatives. The historical optimised weights provide replication checks.

| Region | Afternoon inland | Evening inland | Last focal test date |
|---|---:|---:|---|
| NSW1 | 0.10 | 0.55 | 2026-11-22 |
| QLD1 | 0.20 | 0.25 | 2026-09-01 |
| VIC1 | 0.00 | 0.00 | 2026-11-22 |

Report test counts, MAE, $R^2=1-\sum(y-\hat y)^2/\sum(y-\bar y)^2$ and matched skill $1-\mathrm{MAE}_{fit}/\mathrm{MAE}_{base}$ versus same-region load exactly seven days earlier and the pre-2026 region/hour/month/weekend median. Restrict each comparison to available baseline rows. Keep validation errors for all 21 weights. The conditional holdout uses realised weather.

### 7.3 Finite changes and the rooftop-PV offset

For each window take median training dewpoint among composite $T\ge26$°C, falling back to all training hours. Hold it fixed at $D_*$ and write $L(T)=Z(T,D_*)\beta_{0:6}$ using the first six slopes. Report $L(T+0.5)-L(T-0.5)$ at 28, 32 and 36°C, training maximum and counts strictly above 34°C. Let $\beta_s$ be the coefficient of $S/100$. At 1 January 2026 the solar interaction vanishes and the MW response per W/m² lost is $k=-\beta_s/100$. Save the algebraic $300k$ response and daylight-limited $k\,\operatorname{mean}[\min(300,S)]$ over October–March training hours. The coefficient on $st$ is the annual change per 100 W/m².

Cross three regions, two focal windows, initial temperatures 28/32/36°C, changes −3/−5/−8/−10°C and dry/storm to form 144 optimised scenarios. Flag starts above the training maximum. Set $\Delta S=-250$ W/m² for storm afternoons only and zero otherwise. For the report's 32°C to 27°C example, use each window's own fitted coefficients.

| Report quantity | Signed calculation |
|---|---|
| Dry PM MW | $A=L_{PM}(27)-L_{PM}(32)$ |
| Cloud MW | $C=-k_{PM}\Delta S=250k_{PM}$ |
| Offset % | $100 C/(-A)$ for a thermal reduction |
| Storm PM MW | $A+C$ |
| Evening MW | $L_{EV}(27)-L_{EV}(32)$ |

Negative net MW means reduced operational load. A positive cloud term offsets the thermal reduction. The solar coefficient includes correlated weather influences. No separately metered rooftop-PV effect is identified. Validate `net_mw = thermal_mw + cloud_mw` throughout.

### 7.4 Realised warm-season matching

Use scoreable IFS/GFS D2 and D3 forecasts in October–March. Select elevated candidates before ranking. Run the union of descriptive P85 and 30°C, each individually, and the union with hottest-forecast selection. For each region/date choose the candidate closest to the eligible median $F$ by absolute distance rounded to five decimals. Break ties by shorter lead, then model and site ascending. The hottest alternative instead ranks by $-F$. Join one-to-one to daily actuals and require complete combined and evening demand peaks.

Verified hot means $\Delta T_{ERA5}>-1.5$°C. Among busts at or below −3°C, the reported **Precip-Timing Bust** includes rules 1 and 2. Also report rule 1 alone and rule 3 as the dry/cloud group. Omit intermediate outcomes and residual busts from these contrasts. Assign October–December to the following season year. Define excess demand relative to the median peak for the same region, month and weekend status in calendar years strictly before the delivery year, frozen each January for 2024–2026.

Report means and medians for combined and evening demand and both excesses. For combined peak RRP report median, P90 and shares reaching 150 and 300 dollars/MWh. These refer to any qualifying half-hour mean. Omit missing values separately by measure. For combined MW, evening MW, excess combined MW, peak RRP and both price indicators, compute a matched contrast within region

$$
\Delta_{\rm matched}=\frac{\sum_s n_{b,s}(\bar y_{b,s}-\bar y_{v,s})}{\sum_s n_{b,s}},
$$

using only seasons $s$ with eligible bust and verified observations. This matches season, weighting by bust days. It does not match individual storm dates, outages or price drivers.

Use `default_rng(42026)`, 1,000 equal-probability Monday–Sunday week resamples within each season. Use shared weeks across the two cohorts for each contrast, recomputing verified means and bust weights and skipping draws' seasons with no verified support. For group summaries require at least 900 nonempty draws and two observed weeks per metric for percentile 95% intervals. For matched differences require at least 900 valid draws and more than one original matched bust day. Quantiles use linear interpolation at $q(n-1)$ in the replicated sample.

### 7.5 Local AEMO pilot

Read nested ZIP CSV tables `PREDISPATCH,REGION_SOLUTION` with intervention zero and `STPASA,REGIONSOLUTION`. Use Predispatch from `raw`, `pec_limits_v1/issued` and `pd_forward/raw` under the data root, ST PASA from `pec_limits_v1/issued`. Retain member, archive, report creation, region, delivery, sequence and run identifiers or ST run time/type. Within source remove identical member/region/delivery duplicates and reject conflicts. Check source counts against Phase 0. Creation is from the MMS report header. Both historical receipt columns have zero populated rows.

| Archive | First and last report creation AEST in 2026 | Creation dates per month |
|---|---|---|
| Predispatch | Mar 1 00:01:33 – Dec 13 19:01:55 | Mar–Dec in order 31, 30, 31, 30, 31, 31, 4, 31, 22, 6 |
| ST PASA | Oct 1 05:13:18 – Nov 22 07:15:32 | Oct 31 days, Nov 22 days |

For each region/date/window/creation require a single source member and every expected half hour in every requested field. Compute separate within-report maxima. Let $l,u$ be the minimum and maximum hours from report creation to interval end. Check that regional selections agree on creation time for each date at a given vintage. Never splice reports to fill holes.

**Predispatch.** For evening and strict afternoon take the latest early report with $l\ge24,u\le36$ and latest late report with $l\ge1,u\le4$. For full afternoon take the **earliest** report with $23.75\le l\le24,u\le36$ and latest with $1\le l\le4$. The latter pair is a first-interval proxy because full afternoon begins at 12:30. Preserve exact leads and `strict_all_intervals`. Outer-join early and late, then actual peaks. Revision is late minus early peak TOTALDEMAND. Errors are actual minus early and actual minus late.

Select the all-day representative and separate event representatives after restricting to D0 rain reratings (`pd_event_`) or ERA5 rain busts (`st_event_`), both rules 1–2. Rank by nearest eligible median as above. These side-by-side matches use all seasons. For all, D0 precipitation, rule 1, elevated D0 precipitation and ERA5 precipitation cohorts require observed revision and `delta_d0_c`. Report counts, mean/median revision, mean weather change, fraction negative and mean actual errors. With at least three pairs and variation in both series compute Pearson correlation and intercept-OLS slope $\operatorname{Cov}(\Delta T_{D0},\Delta MW)/\operatorname{Var}(\Delta T_{D0})$.

**ST PASA.** Assert native `DEMAND10 ≥ DEMAND50 ≥ DEMAND90` at every interval. For calendar delivery date minus run date 0, 1, 2, 3 and 5 days, choose the latest complete creation with $l>0$. Require at least one D0–D3 midpoint. For separate peak maxima $H=M_{10},M=M_{50},L=M_{90}$ record actual $Y$ above $H$, below $L$, $Y-M$ and $(Y-L)/(H-L)$. A zero width gives null position. Unknown observations leave flags null. Compute D0 minus each earlier midpoint, and for D2/D3/D5 also D1 minus earlier and D1 position in the earlier band. The snapshot contains **zero same-day ST PASA intervals**. Keep D0 comparisons blank. Report D1 comparisons separately for D1–D3 by all, ERA5 rain and D0 rain cohorts. These envelopes are separate scenario maxima without calibrated peak-quantile semantics.

The case audit takes the three largest absolute Predispatch revisions and D1-minus-D3 ST PASA changes per region/window among the corresponding rain events, joining ST onto Predispatch keys. The Amberley GFS D5 example on 22 October 2026 lies outside the primary D2/D3 sample and has no QLD1 actual peak. Weather and demand forecast horizons differ throughout this pilot.

<a name="forward"></a>

## 8. Refresh, frozen research bundle and forward inference

This section specifies the forward research path separately from the historical evaluation. The bundle uses full-history refits. The historical test scores do not evaluate these particular fitted objects, their live inputs or the substitute lead mappings.

### 8.1 Execution and refresh boundary

Run the following stages from the repository root. Use the first three separately to control when parameters change. The fourth combines them.

```powershell
python scripts/run_weather_precip_flex.py --stage refresh
python scripts/run_weather_precip_flex.py --stage train_bundle
python scripts/run_weather_precip_flex.py --stage forecast --horizon-days 7
python scripts/run_weather_precip_flex.py --stage refresh_and_forecast --horizon-days 7
```

`refresh` requires a complete Stage 1 manifest. Validate the six weather/climate tables against their hashes, row counts and latest timestamps. Non-climate series must end at 23 UTC. Default requested end is the current UTC date minus six calendar days. `--end-date YYYY-MM-DD` must precede the current UTC day. Start each missing span one day after its own last date. No earlier requested cutoff truncates history.

Append core, ring and ERA5 separately. Extend long temperature from new common GFS rows. Accept only the contiguous new ERA5 prefix with 24 × 6 observed values per UTC day for **every** ERA field. Extend station data and climate as available, filling previously unpublished SOI entries while retaining earlier observations. Re-extract local AEMO sources when new archives or new/changed actuals are detected. Reject row-count or end-time regression. The common panel limit is the earliest available end across the six sources, further limited to the day before any missing lagged climate input. Weather endpoints use UTC dates and climate uses its AEST calendar date.

`refresh_manifest.json` records the requested cutoff, dates, row additions, changed hashes, attempts, completion state and panel rebuild status. Refresh normally rebuilds Phase 1 on changed or stale inputs. `--skip-panels` defers this and `--force-panels` requests a rebuild. Do not mix refreshed panels with old downstream results. Rebuilding Phase 1 alone does not re-evaluate Phases 2–4. The historical recent-period boundary and evaluation splits are fixed constants.

### 8.2 What is frozen

`train_bundle` defaults to `models/weather_precip_flex/latest/`. Use `--bundle-dir` to retain a distinct snapshot. Check the daily and hourly hashes against Phase 1, ERA5 and actuals against Stage 1, consistent panel cutoffs, complete status and 144 non-null temperature entries on the terminal ERA5 day. Restrict ERA5 to the panel cutoff.

| Artifact | Full-history training contract |
|---|---|
| `phase2_bundle.pkl` | Pooled ERA5-error M2/M3 on frozen elevated rows with complete transformed inputs. Store ordered columns, offset slopes, four biases and boosters per fit. Refit six state/regime hourly parameter sets over eligible dates. No D0 surface or spline is used for live stress |
| `phase3_bundle.pkl` | Eight IFS/GFS × D1/D2/D3/D5 linear M1 fits on **all eligible days** with prior P85 available, complete targets and multi-model minimum. Store ordered headline predictors without climate, medians, scalers, coefficients, B0 references and per-classifier Platt parameters. Store 366-point site P85 curves from complete ERA5 days through the bundle cutoff |
| `phase4_bundle.pkl` | Six region/window ridge models. Repeat the 2025 weight selection then refit on every available matched hour in the Phase 4 modelling range. Save weights, counts, spans, validation MAE and maximum composite temperature |

The bundle's Phase 3 inner scaler and median are fit on the early subset only. Fit an early linear logit, calibrate its held-out logits by the purged Platt procedure in Section 6 and apply that transform to the full fit's logit. Identity applies when either inner part lacks both classes. **Historical M1 uses direct probabilities and elevated cohorts.** The live climatology uses all available complete years and partial years up to freeze, while historical training features use prior years. Forward P85 flags consequently differ in construction from both historical selection rules.

The `weather-flex-1` manifest stores build time, research-only flag, input and artifact SHA-256 values, exact `ISSUE_TIME_FEATURES`, versions, training span, model metadata and numerical parity checks. Compare Phase 2 serialised predictions and Phase 3 raw linear predictions on up to the first 16 fit rows with absolute tolerance $10^{-10}$ and zero relative tolerance. These are implementation checks only. Stage protocol-5 pickles, `bundle_manifest.json` and `bundle_manifest.sha256` and validate before replacement. On load require a trusted local origin, matching manifest digest, version, research flag, allowlist, exact artifact names and all three byte hashes before deserialisation. A checksum alone cannot authenticate an untrusted pickle.

### 8.3 Live inputs and lead mapping

`forecast` loads the frozen bundle without training. The training end must precede today's AEST date. Select tomorrow through day $H$, $1\le H\le7$, default seven. Reject acquisition that crosses AEST midnight. Preserve raw bytes and `requests.json` in `data/weather_precip_flex/live/<UTC timestamp>/` with URL, request parameters, request and response times, headers, status and response SHA-256. Fetch time documents this capture. Upstream issue time and publication remain unverified.

Request UTC data with `forecast_days=9` and `past_days=1`, then convert and subset to complete AEST days. The deterministic forecast endpoint supplies IFS and GFS at all six sites, GFS CAPE, coastal ICON temperature/rain/cloud and the nearest-cell GFS ring. Previous Runs supplies IFS and GFS temperature, rain and cloud at older offsets 1, 2, 3 and 5. The optional ensemble endpoint supplies temperature and rain only. The live client requests four deterministic core/ring products, two drift products and optionally two ensemble products. It spaces attempts by 1.4 seconds, uses 20/150-second connect/read timeouts and allows three attempts. Backoff begins at 2 seconds and doubles. HTTP 429 uses at least 65 seconds or Retry-After if longer. A 400 response, a wait over 180 seconds or exhausted attempts ends retries. Only the drift products may be skipped on such failure. Check location ordering, UTC offsets, unique on-hour timestamps and complete site grids. Reuse daily reducers and compute cross-model information before restricting scored rows to IFS and GFS. Require valid forecast temperatures and finite WBD, 06–23 rain, peak rain, shortwave and cooling fraction. Compute ring summaries from the single current delivery forecast. A missing older product leaves missing drift predictors for training-median treatment. Review per-field availability in the forward manifest.

| Actual AEST lead | `mapped_model_lead` | Older offsets eligible for drift | Interpretation |
|---|---:|---|---|
| +1 | 1 | 3, 2 | Direct lead |
| +2 | 2 | 5, 3 | Direct lead |
| +3 | 3 | 5 | Direct lead |
| +4 | 3 | 5 | D3 proxy one day beyond fitted lead |
| +5 | 5 | None | Direct lead |
| +6 | 5 | None | D5 proxy one day beyond fitted lead |
| +7 | 5 | None | D5 proxy two days beyond fitted lead |

Preserve `lead_days_actual` and `mapped_model_lead` together. Only use older offsets allowed by the mapped contract and strictly greater than the actual lead. Take current minus older at identical site, provider and delivery. Current ring values may be displayed at long horizons even though mapped D5 excludes ring, CAPE and drift. The model input lead is mapped in both risk and scenario calculations. D4, D6 and D7 have no directly trained or evaluated lead-specific models.

### 8.4 Forward products

**Risk.** For each provider/lead apply the frozen ordered features, median fill, scaling and coefficients. Report the four calibrated binary probabilities. Separate binary fits do not enforce nested probabilities. Sort q10/q25 error predictions within row and add $F$ for implied maxima. Assign tiers on general bust probability with left-inclusive bounds, LOW below 0.10, WATCH from 0.10 to below 0.20, ELEVATED from 0.20 to below 0.35 and HIGH from 0.35. These are display bands. Driver text reports model maxima and spread, departure from P85, forecast and ring rain and the first available temperature drift. It is descriptive.

**Conditional stresses.** Apply both ERA5 M2 and M3 to every scored row, including rows outside the elevated training cohort. These latter outputs require particular caution. For S1–S4 replace peak total and onset by the listed absolute values, set solar-weighted dose to amount divided by nine, hold shortwave fixed and add the specified wind increment. S0 preserves the forecast, including any existing rain.

| Identifier | Peak rain | Onset AEST | Added cooling fraction |
|---|---:|---|---:|
| `S0_dry_or_baseline` | Forecast | Forecast | 0 |
| `S1_moderate_early_3mm_13h` | 3 mm | 13:00 | 0 |
| `S2_heavy_early_8mm_11h_conv` | 8 mm | 11:00 | 0 |
| `S3_heavy_early_8mm_11h_frontal` | 8 mm | 11:00 | 0.5 |
| `S4_late_8mm_17h` | 8 mm | 17:00 | 0 |

Recompute differences against the actual forecast. Sort the four quantiles and add $F$. S0 can still predict a nonzero conditional error. Flag onset after 16:00 and stressed wind fraction above one. M2 ignores the wind increment. Compare S2 and S3 within M3. These conditional quantiles carry no assigned scenario probability.

**Hourly paths.** Keep P85-elevated forecasts or $F\ge28$°C. If a state has none, retain rows tied for its highest forecast across the run. Apply both fitted regimes to actual hourly WBD and temperature for 08–20, imposing onset 11:00, 8 mm and pre-onset cloud increase 30 percentage points.

**Regional MW.** For each provider, region and date, form both window means of hourly ridge predictions using the frozen regional temperature weights, contemporaneous equal-weight dewpoint and shortwave and delivery-time calendar. Use three site-level shifts, the Phase 3 q10 and the M3 S2 and S3 medians. Combine each as $(1-w)\Delta T_c+w\Delta T_i$. Add this constant change at every hour of the window, rebuild all six thermal terms and subtract baseline mean MW. For afternoon cloud subtract 2.5 from the $S/100$ column and $2.5t$ from the interaction. Add the resulting MW difference to storm cases. Show dry and storm q10 afternoon changes and no evening solar shock. This is a plug-in sensitivity. Dependence between sites prevents interpreting this weighted sum as a calibrated regional quantile. The hourly relaxation traces do not drive this calculation.

**Ensemble context.** Unless `--no-ensemble` is set, pair `ecmwf_ifs025` ENS (51 expected) with IFS and `gfs025` GEFS (31 expected) with GFS. Treat unsuffixed temperature and each member suffix as distinct, pairing precipitation by suffix. Reject empty, duplicate or excessive member structures. Use members with all 24 temperatures and precipitation values finite. Reject a site/day with none. Display actual and expected counts, since partial sets may enter research summaries. Calculate maxima 09–20, nonnegative rain totals 08–16 and onset from 06 as in Section 3. For each product/site/day report

- member Tmax P10, P25, P50 and P90, deterministic maximum minus P10, and shares with $T_{\max,m}\le F-3$ or peak precipitation at least 1 mm as two separate frequencies
- onset interquartile range among members with defined onset, null if none
- Pearson rain–Tmax correlation if both vary and slope $\operatorname{Cov}(P_m,T_{\max,m})/\operatorname{Var}(P_m)$ using population moments if rain varies.

Keep ensemble products separate. These summaries neither enter the historical deterministic fits nor calibrate forward probabilities.

The daily screen in `forward_briefing.md` and `forward_briefing.html` selects the largest general bust probability across the four site/provider rows for each state and delivery date. It attaches the regional MW estimate from that same provider. This maximum over four forecasts is a screen and has no interpretation as a joint probability of a state-wide event. The interactive site views compare deterministic Tmax, ex-ante P10 and frontal M3 P50.

The default output is `results/weather_precip_flex/forward/<UTC timestamp>/` mirrored to `latest/`. Preserve `forward_summary.csv`, `forward_scenarios.csv`, `forward_hourly_profiles.csv`, `forward_nem_mw_flex.csv`, `forward_ensemble_context.csv`, the briefing and `forward_manifest.json`. The manifest records delivery dates, mapping, bundle digest/version and span, receipt times, row counts, output hashes, drift counts, requests, ensemble setting and caveats. A full seven-day run has 84 site/provider risk rows, 840 stress rows and 42 regional MW rows if all required grids pass. These are design counts.

### 8.5 Evidence required before operational promotion

The following are validation requirements. The historical archive and a live context fetch cannot satisfy them by themselves.

1. **BOM gauge verification.** Register station IDs, distance to site/grid, coordinates, elevation, instrument and active periods. Retain native intervals, accumulation definitions, units, quality flags, traces, revisions, publication and first receipt UTC and file hashes. Build complete interval-ending AEST hourly totals. Reapply onset, peak and attribution rules on matched complete observations. Report ERA5 agreement by station, season and timing, preserving airport occurrence checks independently.
2. **Five-year GEFS Icechunk replay.** Pin a read-only snapshot per retrieval and retain snapshot ID, product/version, initialisation, lead, valid time, grid, member ID, variable, units and checksums. Verify the complete expected 31-member GEFS set per cycle. Keep 51-member ECMWF ENS as a separate product with its own completeness check. Difference cumulative precipitation within each run and member, explicitly handling resets. Reject incomplete cycles for promotion. Preserve previous snapshots. Derive member-wise Tmax, relative onset, dose, WBD, radiation and wind features before forming probabilities or quantiles. The five-year span is a proposed acceptance requirement. The saved study contains no such ensemble replay.
3. **Measured availability.** Require issue, publication and actual first receipt by the decision cutoff, including older cycles, climate indices and labels used for retraining. Record time zone, age, delivery and hashes. Require one coherent cycle per product across sites and regions. Reject substituted future observations and missing provenance.
4. **Independent validation.** Freeze a versioned challenger contract. Evaluate the actual forward cohort, recalibration and each lead on purged walk-forward predictions. Separate selection, calibration, alert tuning and untouched evaluation. Benchmark on identical support against B2, persistence, seasonal references and matched available AEMO vintages. Pass only out-of-fold weather forecasts downstream. Report errors, skill, event precision/recall, false alerts, probability reliability, coverage, widths and sample counts by provider, region, lead, season and delivery period. Explicitly validate extrapolated leads before claiming performance. Require documented review and sign-off before any operational use.

<a name="audit"></a>

## 9. Reproduction and audit trail

The historical CLI is `python scripts/run_weather_precip_flex.py --stage <stage>`. `all` executes the six historical stages below in order. The forward commands in Section 8 are separate. Archive files, fitted parameters and large predictions stay local.

| Stage | Main evidence relative to the local data root | Audit focus |
|---|---|---|
| `ingest` | `ingest_manifest.json`, `http.jsonl`, `processed/` | Phase 0 baseline, request and archive provenance, nine tables, gap profiles |
| `events` | `results/phase1_events_and_trends.json` | Ingest hash, three frozen panels, census, taxonomy, timing, regression, bootstrap, changepoint and airport checks |
| `flex` | `results/phase2_flex_models.json` | Input hashes, splits, constraints, offset coefficients, hourly fits, grid checks, 7,168 score rows and 72 hourly score rows |
| `fragility` | `results/phase3_fragility_models.json` | Folds, raw allowlists, matched samples, calibration audit, classification and quantile scores, out-of-sample predictions and ablations |
| `nem` | `results/phase4_nem_bridge.json` | Selection grids, sensitivities, peak matches and vintage calculations. Saved audits have 2,244 Predispatch and 330 ST PASA rows |
| `report` | Repository `reports/weather_precip_flex/` | Cached Markdown, offline HTML, evidence CSVs and build manifest |

### 9.1 Frozen snapshot checks

The following SHA-256 prefixes identify the inspected files. Use the full hashes in the manifests for integrity checks. The historical source digest is the digest stored by each phase at execution. Subsequent changes to expose fitting helpers for the bundle changed the Phase 2 and 3 source digests. Reproducing the historical run byte for byte requires the archived revisions.

| Manifest | Manifest SHA-256 prefix | Recorded phase source prefix |
|---|---|---|
| `ingest_manifest.json` | `edfee567499ace6e` | — |
| `phase1_events_and_trends.json` | `6e4fbe8f52f09ec9` | `73b941efa3e3` |
| `phase2_flex_models.json` | `31f26703c0664de7` | `90789da98f43` |
| `phase3_fragility_models.json` | `53d8b4369747c370` | `932003101aa3` |
| `phase4_nem_bridge.json` | `e6696fddac231de3` | `a907837419ba` |

For a numerical check, both Phase 2 pooled frozen-P85 test fits used 4,175 training and 4,415 primary evaluation cases per target. The fitted offset slopes below are rounded to eight decimals. They belong to the historical training cutoff. The full-history bundle estimates its own slopes.

| Target | M2 dose | M3 dose | M3 wind |
|---|---:|---:|---:|
| `delta_era5_c` | −0.36444716 | −0.17925225 | −0.83853717 |
| `delta_d0_c` | −0.43931089 | −0.25101812 | −2.11292862 |

The Phase 3 calibration audit has 1,436 binary fold/stage/target records, including 205 identity fallbacks. This count includes intermediate ablations. It is not a count of unique forecasts.

The historical evidence comprises 12 Phase 1, four Phase 2, seven Phase 3 and six Phase 4 CSV files. The Phase 3 snapshot records HiGHS 1.13.1, LightGBM 4.6.0, scikit-learn 1.6.1, pandas 2.2.3 and NumPy 2.2.6. Use the stored source hashes to identify historical implementations. A helper refactor or a new research refit does not update these historical records. For exact bootstrap replication preserve iteration order and NumPy generator state across groups. The three resampling procedures have different block origins and conditioning.

Rebuild presentation alone with `python scripts/run_weather_precip_flex.py --stage report`. The renderer reads the four cached result manifests, checks shared Phase 1 panel identities and verifies digests of consumed CSVs. It embeds Plotly and the six chart datasets, validates internal anchors, navigation, figure count and absence of external resource dependencies, then records source, generator and output digests. Keep `evidence/` beside `index.html` for downloads. Reconcile input or source changes before comparing runs. A report build checks consistency of the supplied evidence and does not rerun or certify the models.
