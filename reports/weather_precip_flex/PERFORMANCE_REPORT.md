# When the forecast high fails

Forecast versus realised temperature, model performance and grid demand in New South Wales, Queensland and Victoria. All hours use fixed Australian Eastern Standard Time (UTC+10).

- An early change can stop daytime heating before a storm arrives. On 14 December 2026, Bankstown reached 30.2°C in ERA5 against a three-day ECMWF forecast of 39.2°C, with just 0.2 mm of peak rain.
- Of 5,052 elevated forecasts, 991 missed high by at least 3°C. Only 176 of those misses qualified as rain associated. The advance model ranked general misses more reliably than rain timing.
- Realised temperature reached or fell below the estimated tenth percentile 13.5% of the time. The model understated downside risk, particularly in early 2026.
- In a 32°C to 27°C afternoon scenario, weaker sunlight offsets 58.4% to 74.7% of the modelled fall in grid demand. The evening calculation assumes no solar change.

## I · From forecast vintages to grid demand

A forecast maximum depends on how long the surface can keep heating. Cloud reduces the incoming energy, evaporation cools unsaturated air and a wind change can replace the air mass. Once the high has passed, the same processes can reduce evening load without changing the daily maximum. The study separates the size of a specified shock from the probability that a forecast will miss. [1, 2]

[Exhibit 1 · The information available at each stage](performance_report.html#exhibit-1)

### Phase 1 · Measure the heat available to lose

The unit is a site, delivery date, provider and nominal lead. D3 means the archive offset three days before delivery. The six sites pair Sydney with Bankstown, Brisbane with Amberley and Melbourne with Laverton. The study requires 24 valid temperatures and takes the maximum over 09:00 to 20:00 inclusive. For hourly forecast $F_h$ and ERA5 temperature $T_h$, negative error means the day finished cooler than forecast.

$$
F=\max_{9\le h\le20}F_h,\qquad y=\Delta T_{\max}=\max_{9\le h\le20}T_h-F
$$

At each hour, cap dewpoint at the air temperature, $D=\min(T,T_d)$. The Magnus–Tetens approximation gives saturation pressure in hPa. The calculation uses surface pressure $P$ where available and otherwise assumes 1013.25 hPa.

$$
e_s(T)=6.112\exp\left(\frac{17.67T}{T+243.5}\right),\qquad e=e_s(D)
$$

$$
\gamma(w)=0.00066(1+0.00115w)
$$

$$
e_s(T_w)-\gamma(T_w)P(T-T_w)=e_s(D)
$$

Bisect the interval from $D$ to $T$ 28 times, raising the lower bound when the left side is below the right. The midpoint gives wet-bulb temperature. The gap to dry-bulb temperature measures evaporative cooling potential, while specific humidity measures moisture in grams per kilogram.

$$
\mathrm{WBD}=T-T_w,\qquad q_2=\frac{622e}{P-0.378e}
$$

Peak exposure includes all nine preceding-hour rain amounts $p_h$ labelled 08:00 to 16:00. Weighting by positive solar elevation gives a mean hourly amount. A millimetre near midday therefore carries more weight than a millimetre near sunrise. Latitude, solar declination and hour angle enter as $\phi,\delta,H_h$.

$$
w_h=\max(0,\sin\phi\sin\delta+\cos\phi\cos\delta\cos H_h)
$$

$$
P_{\rm peak}=\sum_{h=8}^{16}p_h,\qquad P_{\rm sol}=\frac{\sum_{h=8}^{16}w_hp_h}{\sum_{h=8}^{16}w_h}
$$

From 06:00 to 23:00, onset is the first hour with at least 0.5 mm or a cumulative 1 mm. A negative shift means earlier rain. The measured shift is undefined if either onset is absent.

$$
\Delta\tau_{\rm onset}=\tau_{\rm obs}-\tau_{\rm fcst}
$$

The long GFS census tests whether a cool miss of at least 3°C with at least 1 mm of ERA5 peak rain became more common in the year ending 15 December 2026. For elevated forecasts, the site intercept, seasonal harmonics and standardised moisture and climate controls distinguish a recent-period change from a different mix of days. With day angle $a_t=2\pi\,\mathrm{DOY}_t/365.25$, recent indicator $R_t$ and site $i$, the fitted log odds are

$$
\begin{gathered}
H_t=\sum_{k=1}^2(b_k\sin ka_t+c_k\cos ka_t)\\
\operatorname{logit}\Pr(Y_{i,t}=1)=\alpha_i+\beta R_t+H_t+\theta^\top Z_{i,t}
\end{gathered}
$$

$$
Z_{i,t}=z\left(q_2^{\rm ERA5},T_d^{\rm ERA5},\mathrm{SOI}_{-1\,\rm month},\mathrm{AAO}_{-1\,\rm day}\right)
$$

The Southern Oscillation and Antarctic Oscillation indices enter with delivery-date lags. Every state's weekly refit interval for the odds ratio $e^\beta$ includes one. This retrospective test uses realised moisture and cannot supply advance warning. [1]

### Phase 2 · Translate a weather change into cooling

Start with the mean forecast wet-bulb gap $W$ from 11:00 to 16:00. Let $P'$ be scenario peak rain in millimetres and $\tau_{\rm rel}$ the arrival hour less the forecast peak hour. Rain has diminishing incremental influence as the surface gets wetter. Earlier arrival leaves more time for cooling.

$$
\sigma(v)=\frac{1}{1+e^{-v}}
$$

$$
\operatorname{dose}(x)=W\left(1-e^{-\ln(1+P')}\right)\sigma\left(-\frac{\tau_{\rm rel}}{3}\right)
$$

M2 uses this dose. M3 adds the change in cooling-wind frequency $\Delta U$ to the offset and shortwave change to the controls. Estimate the exposure slopes by least squares with forecast and location controls, then cap each slope at zero. For exposure vector $A$, the shared offset and residual target at probability $q$ are

$$
\begin{gathered}
O=A^\top\min(\hat\gamma,0)\\
b_q=Q_q(y-O),\quad z=y-O-b_q
\end{gathered}
$$

Pinball loss penalises a forecast above the outcome more heavily at low quantiles. The boosted trees use the exact subgradient with respect to the tree prediction $f$ and a positive curvature approximation.

$$
\rho_q(u)=u(q-\mathbb{1}_{u<0}),\qquad u=z-f
$$

$$
\begin{gathered}
g=\mathbb{1}_{f>z}-q,\quad h_{\rm approx}=0.16\\
\tilde q=O+b_q+f_q(x)
\end{gathered}
$$

Holding other inputs fixed, more rain cannot increase the fitted error and later arrival cannot decrease it. Sorting the four fitted values within a row imposes an isotonic ordering without fitting a separate calibrator.

$$
\hat q_{05}\le\hat q_{10}\le\hat q_{25}\le\hat q_{50}
$$

The hourly curve treats cloud before onset separately. Let $C_*$ be the mean cloud change in percentage points from 06:00 until just before onset $\tau$. After arrival, evaporative cooling builds towards a fraction of the instantaneous wet-bulb gap. The half hour allows cooling in the arrival hour. Only the coupled wind regime permits a frontal term $d_f$.

$$
G_h=\gamma_{\max}\frac{P'}{P'+2}(F_h-T_{w,h})
$$

$$
R_h=1-\exp\{-\lambda(h-\tau+0.5)\}
$$

$$
\hat T(h)=F_h+\begin{cases}
\beta C_* & h<\tau,\\
-G_h R_h-d_f & h\ge\tau.
\end{cases}
$$

On 436 rainy holdout cases over 74 dates, mean absolute error from 12:00 to 18:00 fell from 2.41°C to 2.24°C. A flat shift still estimated the daily maximum better, with 2.06°C error against 2.30°C for relaxation. The coupled fits had only six or seven training dates per state. [2]

### Phase 3 · Assess fragility before the weather arrives

For each provider and lead $L$, the historical model sees only forecast fields. The heat group includes the excess over the site's 85th percentile, computed over a centred 31-day seasonal window using years before the proxy issue year. Local physics includes moisture, cloud, wind and forecast rain. The nearby ring samples four GFS points about 120 km from the coastal site. [3]

$$
\begin{gathered}
B=\{\text{heat, calendar, geography}\}\\
\mathcal F_L=B\cup\{\text{local physics, peers}\}\cup R_L\cup D_L
\end{gathered}
$$

Here $R_L$ adds ring and available instability information at D1 to D3. Drift $D_L$ compares the current forecast with older offsets in the following sets. D5 has neither group.

$$
J_1=\{3,2\},\quad J_2=\{5,3\},\quad J_3=\{5\},\quad J_5=\varnothing
$$

$$
D_L=\{x_L-x_j:j\in J_L,\ x\in\{F,P_{\rm peak},\tau\}\}
$$

An allowlist excludes outcomes, later revisions and realised weather. Climate enters a separate sensitivity. Training medians fill missing linear inputs before standardisation. For binary label $Y_i$ and logit $z_i=\alpha+x_i^\top\beta$, the M1 classifier uses L2 shrinkage.

$$
\min_{\alpha,\beta}\sum_i[\ln(1+e^{z_i})-Y_iz_i]+\frac{\|\beta\|_2^2}{2C},\qquad C=0.07
$$

Historical M1 returns direct probabilities. The M2 LightGBM classifier fits a Platt adjustment on the final quarter of training dates after a seven-day gap. The separate forward M1 bundle also uses chronological calibration. A single-class calibration split leaves the transformation at identity. [3, 5]

$$
\hat p_{\rm cal}=\sigma(az+b)
$$

For advance downside, M1 instead fits independent linear quantiles with an L1 penalty on slopes. Adding the predicted error to the original high gives a temperature percentile, which can still be breached.

$$
\begin{gathered}
u_i=y_i-\alpha-x_i^\top\beta,\quad q\in\{0.10,0.25\}\\
\min_{\alpha,\beta}\frac{1}{n}\sum_i\rho_q(u_i)+0.012\|\beta\|_1
\end{gathered}
$$

$$
T_{10}=F+\hat q_{10}(y\mid\mathcal F_L)
$$

### Phase 4 · Separate cooling demand from lost rooftop generation

Regional weights minimise 2025 validation error separately for afternoon and evening. The model averages dewpoint and shortwave radiation equally across the two sites. Temperature weights can differ because the hottest inland hours need not coincide with the regional peak. [4]

$$
T_{\rm reg}=(1-w_{\rm in})T_{\rm coast}+w_{\rm in}T_{\rm inland}
$$

Writing $T=T_{\rm reg}$ and $[x]_+=\max(0,x)$, the cooling slopes change at four knots. Separate terms capture heating below 18°C and moisture during hot hours.

$$
Z=\left(([T-\kappa]_+)_{\kappa\in\{22,26,30,34\}},[18-T]_+,\frac{T_d[T-24]_+}{20}\right)
$$

The design $X$ combines these terms with shortwave $s=S/100$, its interaction with time in years from January 2026, trend, weekday, hour and seasonal effects. The regional ridge fit uses complete hourly means of operational demand $M$.

$$
\min_{\alpha,\beta}\sum_i(M_i-\alpha-X_i\beta)^2+60\|\beta\|_2^2
$$

At the January reference date the shortwave coefficient converts less sunlight into additional grid load. The offset ratio measures how much of the thermal saving disappears.

$$
\begin{gathered}
\Delta M_{\rm cloud}=\beta_s\Delta S/100\\
\Delta M_{\rm grid}=\Delta M_{\rm thermal}+\Delta M_{\rm cloud}
\end{gathered}
$$

$$
\mathrm{Offset}=\frac{\Delta M_{\rm cloud}}{|\Delta M_{\rm thermal}|}
$$

## II · Forecast versus realised temperature

### The gap between a hot forecast and a verified high

The common replay runs from 22 March 2025 to 15 December 2026. Training expands across five folds, each separated from evaluation by seven clear days. A site can contribute several leads on the same day. The 5,052 rows therefore count forecasts, with repeated exposure to the same weather systems. [3]

[Exhibit 2 · Forecast highs and independent airport checks](performance_report.html#exhibit-2)

A verified high finishes less than 1.5°C below forecast or warmer. Intermediate misses remain visible between that threshold and a 3°C bust. A rain bust requires a bust and at least 1 mm of extra peak rain or 2 mm of extra daily rain. The narrower timing target needs at least 1 mm more peak rain and either onset at least two hours earlier or a shift from below 0.5 mm to at least 1 mm. D0 instead measures a downward forecast revision of at least 3°C.

Airport METAR maxima provide a second temperature check for Sydney, Melbourne, Brisbane and Amberley. These points represent their station environments. Bankstown and Laverton have no paired station in the panel. The chart uses open markers for available airport observations.

### Where the lower tail was too shallow

The original highs averaged 1.96°C of absolute error. The issue-date linear models reduced pinball loss against unconditional training quantiles by 28.7% at q10 and 30.2% at q25, averaging the eight provider and lead cells equally. Yet the share reaching q10 ranged from 7.4% to 17.8% by fold. Skill and calibration answer different questions.

[Exhibit 3 · Realised errors against the advance downside bands](performance_report.html#exhibit-3)

| Fold | Rows | Busts | MAE °C | ≤ q10 | ≤ q25 |
| --- | --- | --- | --- | --- | --- |
| 1 | 786 | 42 | 1.36 | 7.4% | 19.0% |
| 2 | 1547 | 441 | 2.38 | 16.3% | 30.4% |
| 3 | 1070 | 237 | 2.11 | 17.8% | 34.5% |
| 4 | 626 | 19 | 1.08 | 8.9% | 27.5% |
| 5 | 1023 | 252 | 2.20 | 12.3% | 23.7% |

The q10 to q25 interval averaged 0.90°C in signed width and contained 14.4% of outcomes, close to its nominal 15%. Independent fits crossed on 51 rows. The chart preserves each prediction as issued in the replay. Summer absolute error averaged 2.51°C against 1.11°C in Winter. A pooled threshold would hide that seasonal difference.

### Two different failures in Sydney

On Monday 14 December 2026, the airport already reported southerly wind at 05:00. At 08:00 it reported 190° while ECMWF D3 still had 322° at Sydney. That forecast reached 181° at 13:00, five hours after the 08:00 observation. Comparing with 07:00 gives a six-hour gap. Neither comparison pinpoints the first arrival. GFS already had southerly flow that morning. ERA5 peak rain was only 0.2 mm at both sites. [1, 3]

[Exhibit 4 · The early southerly and the following afternoon storm](performance_report.html#exhibit-4)

The two selected Monday ECMWF forecasts put general risk at 62% to 76% and rain-bust risk at 2% to 16%. The Bankstown high at D3 exceeded its seasonal threshold by 8.5°C despite only 1°C of model spread. The Sydney D5 forecast reached 42°C. Both outcomes fell below their predicted tenth percentiles. Other leads gave much weaker warnings.

| December · site | Forecast | High °C | Bust | Rain bust | q10 °C | q25 °C | Error °C |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 14 Bankstown | ECMWF D3 | 39.2 | 62.4% | 1.7% | -4.5 | -3.4 | -9.0 |
| 14 Sydney | ECMWF D5 | 42.0 | 76.5% | 16.1% | -7.8 | -5.9 | -9.9 |
| 15 Bankstown | GFS D2 | 43.3 | 99.6% | 40.0% | -9.6 | -9.1 | -10.8 |
| 15 Bankstown | GFS D3 | 40.4 | 98.4% | 79.5% | -9.6 | -8.3 | -7.9 |
| 15 Sydney | GFS D3 | 39.2 | 99.9% | 98.3% | -12.6 | -11.3 | -4.4 |

On Tuesday 15 December, GFS predicted 39.2°C to 43.3°C across the three rows above with no peak rain. Sydney's D3 high was 13.8°C above the lowest model. ERA5 rain reached the onset threshold at 14:00 and airport weather codes indicated rain or storm activity. Airport wind turned from 40° at 14:00 to 170° at 15:00. The inland and coastal grids did not turn at the same time.

Across the three Tuesday rows the probability of any bust ranged from 98.4% to 99.9%. The D3 rain-bust estimates reached 79% at Bankstown and 98% at Sydney. Bankstown D2 gave only 40% despite its larger temperature error. The D3 downside estimates span −8.3°C at Bankstown q25 to −12.6°C at Sydney q10. Bankstown's actual D3 and D2 misses were 7.9°C and 10.8°C. Sydney's D3 miss was only 4.4°C.

With realised rain and cloud supplied, the GFS D3 hourly relaxation gave a Sydney maximum of 35.72°C against 34.8°C in ERA5. The difference was under 1°C, but the curve missed by 9.67°C at 16:00. The airport maximum of 29°C also sat well below the ERA5 high. At Bankstown, 0.9 mm of peak rain fell below the hourly model's 1 mm eligibility threshold. A close daily maximum gives limited assurance about the path of afternoon demand. [2]

### Follow each revision to its comparator

The February and October examples were selected for large changes. Bankstown on 1 February cooled from a GFS D5 high of 39.6°C to 31.8°C at D0, yet ERA5 reached only 27.5°C. Melbourne on 22 February reached 26.2°C against 26.0°C at D0. At Amberley on 22 October the corresponding readings were 20.3°C and 20.0°C. Revisions can resolve much of a miss or leave a sizeable residual. [1]

[Exhibit 5 · Five 2026 events across successive forecast vintages](performance_report.html#exhibit-5)

The two December dates each include both NSW sites. The final two points are separate checks on the forecasts. No missing airport reading is replaced with a neighbouring station.

### Ranking, reliability and conditional skill

The baseline using only forecast rain and cloud is B1. B2 uses the model minimum relative to the forecast, temperature spread and maximum predicted peak rain. Average precision weights precision by each increase in recall. Reliability compares mean probabilities with event frequencies in ten probability bins. [3]

$$
\begin{gathered}
\mathrm{AP}=\sum_j\mathrm{Precision}_j\,\Delta\mathrm{Recall}_j\\
\mathrm{ECE}=\sum_b\frac{n_b}{n}|\bar p_b-\bar Y_b|
\end{gathered}
$$

[Exhibit 6 · Benchmark scores, probability calibration and conditional loss](performance_report.html#exhibit-6)

| Target | Events | B1 rain | B2 spread | M1 logit | M2 trees |
| --- | --- | --- | --- | --- | --- |
| All busts | 991 | 0.183 | 0.364 | 0.519 | 0.494 |
| Rain | 176 | 0.119 | 0.143 | 0.163 | 0.130 |
| Timing | 107 | 0.033 | 0.080 | 0.119 | 0.075 |
| D0 | 339 | 0.136 | 0.267 | 0.279 | 0.210 |

For general busts, the logistic fit beat B2 with a positive lower paired 95% bound in six of eight cells. Only one timing cell cleared that test. The mean cell calibration error was 3.0 percentage points. Pooling rows within bins for the chart gives larger cells more weight.

| Forecast | Rows | PR-AUC | Precision | Recall | False alerts | ECE |
| --- | --- | --- | --- | --- | --- | --- |
| ECMWF D1 | 499 | 0.257 | 22.0% | 44.0% | 39 | 2.3% |
| ECMWF D2 | 487 | 0.183 | 18.4% | 28.1% | 40 | 3.9% |
| ECMWF D3 | 486 | 0.372 | 30.6% | 32.6% | 34 | 3.1% |
| ECMWF D5 | 510 | 0.434 | 51.0% | 30.2% | 25 | 2.6% |
| GFS D1 | 786 | 0.759 | 87.3% | 37.9% | 10 | 2.5% |
| GFS D2 | 771 | 0.704 | 78.2% | 32.8% | 17 | 2.1% |
| GFS D3 | 771 | 0.739 | 82.1% | 31.8% | 14 | 4.1% |
| GFS D5 | 742 | 0.704 | 85.3% | 27.5% | 11 | 3.4% |

Precision, recall and false alerts use the highest-ranked tenth within each pooled cell, splitting ties fractionally. These retrospective counts would require a separately tuned threshold before live use. The contrast between GFS and ECMWF also reflects different event frequencies.

The Phase 2 comparison instead supplies observed weather shocks. Its benchmark B0 uses state and lead training quantiles. A positive value means a reduction in matched mean pinball loss.

$$
\mathrm{Skill}_q=1-\frac{\bar\rho_{q,\rm model}}{\bar\rho_{q,\rm B0}}
$$

From 8 October 2025 to 15 December 2026 the full M3 response improved median loss by 28.4% and q10 loss by 27.95% across 4,415 cases. Its q05 to median band covered 46.0% at a mean width of 3.01°C. On the 249 newly wet cases from dry forecasts, median skill reached 39.9%. These conditional scores measure the translation of a known shock. [2]

## III · What changes the forecast

### Timing, humidity and wind

The scenario starts at 35°C with a 15:00 maximum and no forecast rain. Each cell averages fitted quantiles equally across states, site roles, providers and leads. Shortwave change stays at zero. The 17:00 and 19:00 columns impose an effective dose beyond the 08:00 to 16:00 window and are extrapolations. [2]

[Exhibit 7 · Cooling surfaces and advance predictive drivers](performance_report.html#exhibit-7)

At 8 mm in dry air, moving rain from 17:00 to 11:00 deepens median M2 cooling by 1.76°C using unrounded estimates. Raising the wet-bulb gap from 5°C to 12°C adds 2.71°C at 11:00 and 2.91°C at 09:00. In M3, increasing the cooling-wind fraction by 0.5 at 11:00 adds 0.78°C in humid air and 0.91°C in dry air. Adding contrasts from the two fits would count some cooling twice.

### Which information survives the forecast cutoff

Starting from local physics and calendar terms, adding the nearby ring reduced average precision by 0.007. Peer disagreement then added 0.048 and older forecast drift cost 0.007. These are paired increments. The ring and drift comparisons use six cells because D5 has neither. The disagreement comparison includes all eight. [3]

Permuting one input at a time in the tree model puts the gap to peer forecasts and coastal versus inland location ahead of raw spread among frequently reported inputs. Shuffling heat above seasonal P85 cost 0.055 across eight cells. The ranking includes variables appearing in at least five cells' retained lists. Correlated predictors can substitute for one another.

The regularised logistic fit can estimate a common slope from many days. A tree dividing rare timing events among small leaves has fewer examples per split. That is a plausible explanation for the observed ranking, although the experiment does not isolate the effect of regularisation. Two or three deterministic paths cannot measure the share of outcomes on either side of a narrow onset threshold. A historical test would need coherent member paths, for example all 31 GEFS and 51 ECMWF ENS members separately.

## IV · How much cooling reaches the grid

### The rooftop solar offset

In the National Electricity Market, air conditioning and rooftop solar move grid demand in opposite directions during a storm. Hold dewpoint and calendar terms fixed and cut temperature from 32°C to 27°C. The storm afternoon also loses 250 W/m² of shortwave radiation. The evening response uses its own fitted slopes and no radiation change. [4]

| Region | Dry MW | Cloud MW | Offset | Storm MW | Evening MW |
| --- | --- | --- | --- | --- | --- |
| NSW1 | -1,704 | +1,178 | 69.1% | -526 | -1,899 |
| QLD1 | -1,071 | +800 | 74.7% | -271 | -1,720 |
| VIC1 | -1,273 | +743 | 58.4% | -529 | -1,316 |

[Exhibit 8 · Regional demand effects and the seven-day forward screen](performance_report.html#exhibit-8)

The afternoon window covers interval ends after noon through 16:00. Evening covers ends after 17:00 through 20:00. Without the solar offset, modelled evening demand falls by 1,316 to 1,899 MW. The radiation coefficient includes associated weather effects, so the implied solar offset is a sensitivity rather than a metered PV estimate.

### What actually happened to peaks and revisions

Across October to March observations, select the D2 or D3 forecast closest to the median among forecasts meeting P85 or 30°C. Verified days (V) and rain busts (B) use one forecast per region and day. The table compares mean peak MW within each season, weighted by bust days, with weekly bootstrap intervals. Median peak regional reference prices use available days in Australian dollars per MWh. Demand and price can peak in different half hours.

| Region | Days V / B | Matched Δ MW [95% interval] | Median RRP V → B | PD MW (n) | ST PASA MW (n) |
| --- | --- | --- | --- | --- | --- |
| NSW1 | 47 / 16 | -1,194 [-1,798, -537] | 234 → 192 | +61 (16) | +304 (7) |
| QLD1 | 173 / 14 | -421 [-703, -121] | 179 → 154 | +11 (10) | +188 (5) |
| VIC1 | 103 / 11 | -1,191 [-1,621, -684] | 161 → 88 | +7 (11) | +210 (5) |

Peak prices fell in all three group comparisons. The price sample includes only 13 NSW, 14 Queensland and nine Victorian rain days. Outages and other market conditions remain uncontrolled. Each half hour requires all six five-minute readings and the combined noon to 20:00 peak requires all 16 halves.

In a separate partial 2026 archive, mean afternoon Predispatch revisions (late less early) and short-term projected assessment of system adequacy (ST PASA) revisions (D1 less D3 demand at the 50% level) were positive in every region on qualifying rain busts. Predispatch uses a proxy lead to the first afternoon interval. Restricting the window to after 13:00 flips Victoria to −9 MW. No same-day ST PASA intervals were available and Queensland had no matched actuals for those five pairs. [4]

### A single forward snapshot, 22 to 28 December 2026

The 21 December retrieval at 19:39 AEST pairs six GFS sites with 31-member GEFS forecasts. The ensemble is a separate comparator, independent of the fitted correction but related to GFS. The saved model uses D3 parameters on day four and D5 on days six and seven. The gap below is the implied tenth percentile less the ensemble tenth percentile. [5]

| December · site | GFS °C | Implied q10 °C | GEFS P10 °C | Gap °C |
| --- | --- | --- | --- | --- |
| 22 Melbourne | 40.4 | 36.13 | 36.30 | -0.17 |
| 26 Amberley | 33.7 | 26.56 | 27.10 | -0.54 |
| 28 Bankstown | 38.8 | 27.31 | 27.50 | -0.19 |

These three selected differences round to 0.2°C to 0.5°C in magnitude. Across all 42 pairs the median absolute gap was 1.28°C and the largest was 3.10°C. The seven delivery days have no realised outcomes in this snapshot. Agreement between two forecasts cannot certify prospective coverage.

## V · Research boundaries and reproduction

### Limitations register

- Historical numerical weather prediction offsets can combine cycles. Publication and first receipt remain unverified. The feature checks establish nominal chronology only.
- ERA5 is gridded reanalysis. Airport temperature and weather codes supply a local check. Confirm amounts and onset against quality-controlled Bureau of Meteorology gauges before revising event definitions.
- A deterministic spread is a proxy. Archive complete ensemble cycles, member identities, actual receipt times and hashes before testing a probability model for storm timing.
- The AEMO archives cover parts of 2026. Matched comparisons are descriptive. The ridge regressions use realised weather and have limited support above 34°C.
- This research has no production route or scheduled service. A prospective evaluation would freeze alert thresholds, use separate selection and calibration periods and pass only out-of-fold weather forecasts to the demand model.

### Reproduce the edition

Run the following command from the repository root with the frozen phase outputs, aligned panels and December forward snapshot available. It uses the local Node.js renderer, embedded KaTeX fonts, Plotly and Playwright Chromium. It performs no model fitting or weather requests.

```powershell
python scripts/run_weather_precip_flex.py --stage performance_report
```

The following commands belong to the separate forward workflow. The first updates inputs, the second refits the research bundle and the third retrieves a new seven-day forecast. Preserve the December inputs before refreshing. A later run does not reproduce the original issue.

```powershell
python scripts/run_weather_precip_flex.py --stage refresh
python scripts/run_weather_precip_flex.py --stage train_bundle
python scripts/run_weather_precip_flex.py --stage forecast --horizon-days 7
```

### Sources and evidence

1. Open-Meteo Previous Runs and ERA5, Iowa Environmental Mesonet airport reports, Bureau of Meteorology Southern Oscillation Index and NOAA Climate Prediction Center Antarctic Oscillation series. Phase 1 site panels and weekly trend tests, March 2021 to December 2026. Common hourly alignment begins 14 March 2024.
2. Weather precipitation study, Phase 2 conditional surfaces, fitted hourly response coefficients and holdout loss tables. Training through 30 September 2025, evaluation through 15 December 2026.
3. Weather precipitation study, Phase 3 common-panel prior-year P85 replay, out-of-sample predictions, reliability bins, paired scores and feature tests, March 2025 to December 2026.
4. Australian Energy Market Operator, dispatch regional demand and prices from September 2023, Predispatch and ST PASA extracts for parts of 2026. Phase 4 matched contrasts and conditional demand matrix. Focal demand windows end on 1 September 2026 for Queensland and 22 November for NSW and Victoria. Peak price coverage ends on 1 September.
5. Open-Meteo deterministic and ensemble products, 21 December 2026 retrieval. Research bundle fitted separately from historical evaluation. The accompanying performance manifest records source and output SHA-256 digests.

- [Elevated forecasts, airport checks and downside quantiles](evidence/perf_walkforward_series.csv)
- [Lead and provider scores by outcome and estimator](evidence/perf_oos_summary.csv)
- [Error and lower-tail coverage by fold and season](evidence/perf_coverage.csv)
- [Observed and predicted frequencies by risk bin](evidence/perf_reliability.csv)
- [Sydney and Bankstown hourly temperatures, rain and wind](evidence/perf_dec14_15_hourly.csv)
- [Forecast revisions and corresponding warnings](evidence/perf_case_cascades.csv)
- [Conditional quantile losses and interval checks](evidence/perf_conditional.csv)
- [Timing and moisture response grid](evidence/perf_surface.csv)
- [Feature additions and permutation tests](evidence/perf_drivers.csv)
- [Regional sensitivities, observed contrasts and forecast revisions](evidence/perf_nem.csv)
- [GFS forecasts and paired GEFS percentiles](evidence/perf_live_forward_snapshot.csv)
