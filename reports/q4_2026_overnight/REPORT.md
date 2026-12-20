# Overnight electricity prices in eastern Australia

1 October to 19 December 2026

## Opening takeaways

- Of 240 complete regional price nights, 36 averaged below $80/MWh. Another 115 met the sustained High threshold. [1]
- On 0 of 240 regional nights, the mean reached $80/MWh while the median remained below it. [1]
- All three regions shared a regime on 32 of 80 comparable dates. At least one region differed on 48. [1]
- The absolute stack contribution exceeded the quantity contribution in 27 of 151 Low or High regional nights with both estimates. [2]
- Forced inflow occurred in at least one interval on 75 of 151 Low or High regional nights with flow observations. [1]

## Physical and market architecture

Each night takes its evening date in fixed National Electricity Market time (UTC+10). The 96 five-minute intervals end from 22:05 to 06:00. The preceding hour, 21:05 to 22:00, provides context only. Prices are in Australian dollars per megawatt-hour. [1]

The late evening runs from 22:05 to 23:30, the deep trough from 23:35 to 04:30 and the morning ramp from 04:35 to 06:00. Their 18, 60 and 18 observations give the middle block most of the weight in the overnight mean. A short price excursion can therefore lift the mean even when most intervals clear cheaply.

A Low night averages below $80/MWh. A High night averages above $100/MWh and clears above $100/MWh in at least 72 intervals. Remaining complete nights are Neutral. The Spike-masked diagnostic identifies nights with a mean at or above $80/MWh and a median below $80/MWh. These nights remain in the Neutral count.

A generator can move the marginal offer by changing its prices or the megawatts in each band. The study divides each band price by the applicable transmission and distribution loss factors to put offers on the regional reference node basis. Available capacity caps the volume. Wind, solar output and imports can change how far dispatch moves along the remaining stack. [2]

A negative export limit requires inflow. Conversely, when a cheaper region has little export headroom, local surplus can remain trapped. AEMO reports limits from its dispatch solution. They do not measure maximum secure physical transfer capability. [1]

## The overnight regime landscape

| Region | Complete | Low | Neutral | High | Spike-masked | Median of means $/MWh |
| --- | --- | --- | --- | --- | --- | --- |
| Queensland | 80 | 7 | 37 | 36 | 0 | 102.4 |
| New South Wales | 80 | 1 | 30 | 49 | 0 | 112.1 |
| Victoria | 80 | 28 | 22 | 30 | 0 | 96.8 |

On 1 date all three regions cleared Low. They cleared High together on 19 dates. Coincidence measures agreement on a regime across dates with three complete price records. Prices can still diverge within the same regime. [1]

The largest absolute difference between the trough and morning ramp occurred in the NSW Low group. Its mean price moved from 82.33 to 55.97 $/MWh. The overnight classification weights both periods by their duration. [1]

| Region and regime | Late $/MWh | Trough $/MWh | Ramp $/MWh |
| --- | --- | --- | --- |
| QLD Low | 84.2 | 75.4 | 63.7 |
| QLD Neutral | 100.1 | 92.0 | 91.9 |
| QLD High | 144.9 | 139.5 | 142.7 |
| NSW Low | 89.4 | 82.3 | 56.0 |
| NSW Neutral | 102.8 | 97.0 | 94.6 |
| NSW High | 142.7 | 141.0 | 143.1 |
| VIC Low | 43.9 | 31.8 | 18.4 |
| VIC Neutral | 97.7 | 98.1 | 86.8 |
| VIC High | 138.7 | 151.8 | 133.0 |

## Separating offer changes from quantity changes

The comparison holds the offer stack fixed while changing the average cleared generation requirement, then holds that requirement fixed while changing offers. The Shapley calculation averages both orders. Quantity measures matched generation excluding wind and utility solar. It captures more than changes in consumer demand. [2]

For each unit and interval, the model limits total offers priced more than $1/MWh below spot to the unit’s cleared generation. It retains the available bands at higher prices. The removed volume estimates constrained-off supply. Other dispatch factors can also explain the gap. The cheap-offer totals and price-setter estimates use the original available volumes. [2]

The reference uses median quantities and the median price at each quantity across complete Neutral nights in each region. Where none qualify, it uses all complete nights with a stack. The calculation bounds model prices between −$100/MWh and $500/MWh to limit the influence of extreme offer steps. The case study curves retain the original prices. The two components sum to a modelled price change. Actual spot prices also reflect constraints, losses and system services outside this regional calculation.

Across the 151 regional nights with both estimates, the average stack contribution on High nights differed from Low nights by -48.16 $/MWh. The corresponding quantity difference was +147.09 $/MWh. The gap between observed and modelled prices also changed by -1.60 $/MWh. The regional mix can differ between groups. [2]

| Region | Regime | Nights | Quantity | Stack | Availability | Pure offer | Spot less model ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| New South Wales | High | 49 | 47.0 | -1.3 | -6.6 | 5.2 | -3.1 |
| New South Wales | Low | 1 | -24.0 | 5.0 | 4.1 | 0.9 | -1.4 |
| Queensland | High | 36 | 48.8 | 9.1 | -4.5 | 13.6 | -2.0 |
| Queensland | Low | 7 | -20.9 | 10.2 | 15.3 | -5.1 | 0.3 |
| Victoria | High | 30 | 86.6 | -35.0 | 15.8 | -50.8 | 6.0 |
| Victoria | Low | 28 | -108.7 | 50.4 | 6.5 | 43.9 | 1.5 |

All price contributions are in $/MWh. To isolate availability, the calculation changes unit capacity first while retaining reference band shares. Returning units use their own offers. The remaining stack shift includes repricing, volume redistribution and changes in the estimated constrained-off volume. Availability covers the entire modelled fleet, so the coal comparison below measures a separate physical change. [2]

Coal availability is relative to the regional median across complete nights. The remaining columns measure changes in MW offered below $80/MWh across all fuels against the middle reference night or pair ranked by cheap volume. Daily entries and rebids identify effective offers. They cannot recover the sequence of changes from the initial submission.

| Regional means (MW) | Coal available | Daily | Rebid | Other | Total offer change |
| --- | --- | --- | --- | --- | --- |
| QLD Low | -60.1 | 460.4 | -168.3 | 0.0 | 292.1 |
| QLD High | 36.7 | -302.5 | -60.1 | 0.0 | -362.6 |
| NSW Low | -390.0 | 397.5 | -178.7 | -0.0 | 218.8 |
| NSW High | 101.5 | -478.6 | 311.7 | -0.0 | -166.9 |
| VIC Low | 56.2 | 1,220.9 | -84.7 | 0.0 | 1,136.2 |
| VIC High | 45.9 | -407.0 | -31.0 | 0.0 | -438.0 |

### Marginal price setters

Official October and November energy records receive weights proportional to the absolute dispatch response. The reconstruction favours the band containing a partially dispatched unit’s output, then proximity to the spot price. December uses reconstructed estimates after the official cutoff at 04:00 on 1 December. Earlier gaps also use estimates where possible. [3]

Across all available regions, 29,154 interval pairs covered 61 of 61 possible evenings. Dominant fuel agreement was 52.8% across 25,269 identified pairs. The mean absolute band price difference was 30.1 $/MWh across 29,154 pairs. Agreement on the fuel alone cannot establish which unit set the price.

| Validation | Matched | Fuel pairs | Agreement | Band error $/MWh | Correlation |
| --- | --- | --- | --- | --- | --- |
| Queensland | 5832 | 4918 | 48.0% | 34.2 | 0.49 |
| New South Wales | 5832 | 5047 | 58.9% | 24.5 | 0.68 |
| Victoria | 5830 | 5139 | 56.9% | 26.6 | 0.53 |

## Congestion, forced inflow and trapped surplus

Directional headroom equals the signed dispatch limit less scheduled flow in that direction. Both forced inflow tests require imports above 1 MW. A negative outward limit qualifies when the local price is below $80/MWh or at most $5/MWh above the neighbouring price. The ledger also tracks all intervals with a negative outward limit. The second test requires a local discount greater than $5/MWh and either a binding equation restricting exports or a nonzero link marginal value. [1]

Trapped surplus requires the same discount and at most 5 MW of export headroom, with either a matching binding equation or a nonzero link marginal value. Equation matching uses the effective version, inequality direction and signed coefficient. A price difference alone establishes neither condition. Each share counts intervals with any qualifying link, so the shares can overlap.

### South Australia and Tasmania

Heywood and Murraylink carry the combined South Australian flow into Victoria. Basslink connects Tasmania to Victoria and EnergyConnect links South Australia with New South Wales. Positive values point towards the stated destination. Each comparison uses the destination’s own regime, so the dates can differ across borders. [1]

| Link | Positive towards | Low MW | High MW |
| --- | --- | --- | --- |
| QNI | Queensland | -655.2 | -456.8 |
| Directlink | Queensland | -28.9 | -19.0 |
| VNI | New South Wales | 420.1 | 416.4 |
| Heywood | Victoria | 75.6 | -123.2 |
| Murraylink | Victoria | -79.4 | -15.6 |
| Basslink | Victoria | -205.7 | 273.0 |
| EnergyConnect | New South Wales | 83.7 | 58.6 |

| Regime | Forced inflow | Trapped surplus | South Australia $/MWh | Tasmania $/MWh |
| --- | --- | --- | --- | --- |
| QLD Low | 0.1% | 0.0% | 84.2 | 60.9 |
| QLD High | 0.0% | 0.1% | 122.7 | 106.2 |
| NSW Low | 0.0% | 0.0% | 67.2 | 66.2 |
| NSW High | 20.9% | 15.5% | 123.2 | 108.3 |
| VIC Low | 49.9% | 63.2% | 65.2 | 46.4 |
| VIC High | 25.9% | 19.0% | 148.9 | 140.1 |

## What distinguished Low and High nights across the quarter

Cliff’s delta compares a draw from a Low or High night with a draw from a Neutral night. It subtracts the probability of a smaller value from the probability of a larger one. Positive values indicate higher readings in the selected regime. Pooling gives each eligible region-night equal weight. Before pooling, the study subtracts each region’s complete-night median from demand, wind, available coal capacity, net imports and temperature. The stack and pure offer effects already use regional references. [4]

| Measure | Regime | Nights | Neutral nights | Median | Cliff’s delta |
| --- | --- | --- | --- | --- | --- |
| Demand vs regional median (MW) | Low | 36 | 89 | -184.0 | -0.38 |
| Demand vs regional median (MW) | High | 115 | 89 | 76.8 | 0.37 |
| Wind vs regional median (MW) | Low | 36 | 89 | 690.1 | 0.67 |
| Wind vs regional median (MW) | High | 115 | 89 | -334.0 | -0.59 |
| Coal available vs regional median (MW) | Low | 36 | 89 | -43.3 | -0.07 |
| Coal available vs regional median (MW) | High | 115 | 89 | 10.0 | -0.01 |
| Net imports vs regional median (MW) | Low | 36 | 89 | -234.6 | -0.45 |
| Net imports vs regional median (MW) | High | 115 | 89 | 191.4 | 0.23 |
| Temperature vs regional median (°C) | Low | 36 | 89 | 0.6 | 0.29 |
| Temperature vs regional median (°C) | High | 115 | 89 | 0.9 | 0.35 |
| Stack ($/MWh) | Low | 36 | 89 | 19.6 | 0.26 |
| Stack ($/MWh) | High | 115 | 89 | -1.7 | -0.11 |
| Pure offer ($/MWh) | Low | 36 | 89 | 3.6 | 0.12 |
| Pure offer ($/MWh) | High | 115 | 89 | 0.5 | -0.03 |

Among these measures, Wind vs regional median (MW) had the largest absolute rank difference between Low and Neutral nights. Cliff’s delta was +0.67 across 36 Low and 89 Neutral observations. [4]

Among these measures, Wind vs regional median (MW) had the largest absolute rank difference between High and Neutral nights. Cliff’s delta was -0.59 across 115 High and 89 Neutral observations. [4]

A condition can be common on Low nights even if most nights meeting it clear Neutral. Necessity measures the share of regime nights with the condition. Sufficiency reverses the denominator. Lift divides sufficiency by the regime frequency among nights with that measure available. Each region supplies its own wind and demand quartiles and median coal availability before the study combines the counts. Small counts can produce large ratios. These frequencies cannot establish causality. [4]

| Condition | Regime | Both | Condition nights | Regime nights | Base | Necessity | Sufficiency | Lift |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Top regional wind quartile | Low | 26 | 60 | 36 | 15.0% | 72.2% | 43.3% | 2.89 |
| Top regional wind quartile | High | 7 | 60 | 115 | 47.9% | 6.1% | 11.7% | 0.24 |
| Bottom regional wind quartile | Low | 0 | 60 | 36 | 15.0% | 0.0% | 0.0% | 0.00 |
| Bottom regional wind quartile | High | 52 | 60 | 115 | 47.9% | 45.2% | 86.7% | 1.81 |
| Bottom regional demand quartile | Low | 19 | 60 | 36 | 15.0% | 52.8% | 31.7% | 2.11 |
| Bottom regional demand quartile | High | 16 | 60 | 115 | 47.9% | 13.9% | 26.7% | 0.56 |
| Top regional demand quartile | Low | 2 | 60 | 36 | 15.0% | 5.6% | 3.3% | 0.22 |
| Top regional demand quartile | High | 49 | 60 | 115 | 47.9% | 42.6% | 81.7% | 1.70 |
| Stack below −$10 | Low | 10 | 83 | 36 | 15.0% | 27.8% | 12.0% | 0.80 |
| Stack below −$10 | High | 46 | 83 | 115 | 47.9% | 40.0% | 55.4% | 1.16 |
| Stack above $10 | Low | 21 | 91 | 36 | 15.0% | 58.3% | 23.1% | 1.54 |
| Stack above $10 | High | 40 | 91 | 115 | 47.9% | 34.8% | 44.0% | 0.92 |
| Forced inflow ≥10% | Low | 21 | 85 | 36 | 15.0% | 58.3% | 24.7% | 1.65 |
| Forced inflow ≥10% | High | 38 | 85 | 115 | 47.9% | 33.0% | 44.7% | 0.93 |
| Trapped share ≥10% | Low | 22 | 79 | 36 | 15.0% | 61.1% | 27.8% | 1.86 |
| Trapped share ≥10% | High | 29 | 79 | 115 | 47.9% | 25.2% | 36.7% | 0.77 |
| Coal above regional median | Low | 16 | 120 | 36 | 15.0% | 44.4% | 13.3% | 0.89 |
| Coal above regional median | High | 60 | 120 | 115 | 47.9% | 52.2% | 50.0% | 1.04 |
| Coal below regional median | Low | 20 | 120 | 36 | 15.0% | 55.6% | 16.7% | 1.11 |
| Coal below regional median | High | 55 | 120 | 115 | 47.9% | 47.8% | 45.8% | 0.96 |
| Above 22°C | Low | 0 | 19 | 36 | 15.0% | 0.0% | 0.0% | 0.00 |
| Above 22°C | High | 17 | 19 | 115 | 47.9% | 14.8% | 89.5% | 1.87 |

### Descriptive classification

Separate logistic regressions compare each regime with all other outcomes. The area under the receiver operating characteristic curve measures ranking across stratified validation folds. The pooled regressions use the seven measures above and keep each evening together in one fold. Realised dispatch and reference curves from the same quarter enter the analysis. These scores describe within-quarter separation only and provide no evidence of forecasting performance. [4]

| Scope | Regime | Nights | Positive | Folds | Area under curve |
| --- | --- | --- | --- | --- | --- |
| Queensland | Low | 80 | 7 | 5 | 0.793 |
| Queensland | High | 80 | 36 | 5 | 0.979 |
| New South Wales | Low | 80 | 1 | n/a | n/a |
| New South Wales | High | 80 | 49 | 5 | 0.895 |
| Victoria | Low | 80 | 28 | 5 | 0.988 |
| Victoria | High | 80 | 30 | 5 | 0.919 |
| Pooled | Low | 240 | 36 | 5 | 0.924 |
| Pooled | High | 240 | 115 | 5 | 0.918 |

## Five-minute case studies

Selection favours complete records, distinct leading mechanisms and more extreme prices. The dispatch paths include the prior hour. The offer curves average capped megawatts at each price over the overnight block. Dotted lines mark actual and reference quantities. Each case pairs observed prices with a regional approximation to dispatch. [1–3]

### Queensland · Low · 8 November 2026

The spot price opened at 71.98 and closed at 37.92 $/MWh. It first reached its minimum of 37.92 at 06:00 and its maximum of 79.46 at 01:10. The largest five-minute move was -16.99 $/MWh at 05:55. Demand then stood at 5,576.1 MW and net imports at -899.2 MW. The leading marginal fuel in that interval was battery. Late evening, trough and ramp prices averaged 69.78, 71.14 and 61.80 $/MWh. The full block averaged 69.14 $/MWh.

Relative to 37 Neutral reference nights, the quantity moved from 5,595.9 to 5,633.4 MW. Its contribution was +5.32 $/MWh. The stack contribution was -18.74 $/MWh, including -1.65 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 0.0% of observed intervals and trapped surplus covered 0.0%. Neither flow flag carried a matched binding equation identifier. The leading marginal fuel was unknown. The station with the largest weight was STANWELL. Official records accounted for 100.0% of setter weight.

### New South Wales · Low · 16 October 2026

The spot price opened at 91.26 and closed at 42.45 $/MWh. It first reached its minimum of 42.45 at 04:15 and its maximum of 96.90 at 02:45. The largest five-minute move was +34.70 $/MWh at 05:15. Demand then stood at 6,518.7 MW and net imports at 1,301.2 MW. The leading marginal fuel in that interval was hydro. Late evening, trough and ramp prices averaged 89.44, 82.33 and 55.97 $/MWh. The full block averaged 78.72 $/MWh.

Relative to 30 Neutral reference nights, the quantity moved from 4,597.3 to 3,911.1 MW. Its contribution was -24.04 $/MWh. The stack contribution was +4.98 $/MWh, including +0.87 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 0.0% of observed intervals and trapped surplus covered 0.0%. Neither flow flag carried a matched binding equation identifier. The leading marginal fuel was battery. The station with the largest weight was BAYSW. Official records accounted for 100.0% of setter weight.

### Victoria · Low · 18 October 2026

The spot price opened at 0.01 and closed at -4.91 $/MWh. It first reached its minimum of -20.00 at 03:40 and its maximum of 0.01 at 22:05. The largest five-minute move was -8.04 $/MWh at 01:15. Demand then stood at 4,285.0 MW and net imports at -631.9 MW. The leading marginal fuel in that interval was wind. Late evening, trough and ramp prices averaged 0.01, -11.77 and -11.50 $/MWh. The full block averaged -9.51 $/MWh.

Relative to 22 Neutral reference nights, the quantity moved from 3,926.6 to 3,065.0 MW. Its contribution was -120.50 $/MWh. The stack contribution was +28.20 $/MWh, including +49.72 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 80.2% of observed intervals and trapped surplus covered 100.0%. Matching binding equations included #R037296_002_RAMP_F, #R037296_002_RAMP_V, L_PEC_X_6C_6G_6H. The leading marginal fuel was wind. The station with the largest weight was GPWFWEST. Official records accounted for 100.0% of setter weight.

### Queensland · High · 8 October 2026

The spot price opened at 151.67 and closed at 170.59 $/MWh. It first reached its minimum of 130.75 at 23:20 and its maximum of 860.05 at 05:10. The largest five-minute move was +559.58 $/MWh at 05:00. Demand then stood at 5,873.8 MW and net imports at -1,090.7 MW. The leading marginal fuel in that interval was battery. Late evening, trough and ramp prices averaged 188.62, 223.74 and 466.02 $/MWh. The full block averaged 262.58 $/MWh.

Relative to 37 Neutral reference nights, the quantity moved from 5,595.9 to 5,795.3 MW. Its contribution was +60.13 $/MWh. The stack contribution was +61.05 $/MWh, including +45.38 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 0.0% of observed intervals and trapped surplus covered 0.0%. Neither flow flag carried a matched binding equation identifier. The leading marginal fuel was battery. The station with the largest weight was WDBESS. Official records accounted for 100.0% of setter weight.

### New South Wales · High · 8 October 2026

The spot price opened at 167.49 and closed at 200.75 $/MWh. It first reached its minimum of 146.11 at 23:20 and its maximum of 992.32 at 05:00. The largest five-minute move was +692.51 $/MWh at 05:00. Demand then stood at 7,007.8 MW and net imports at 1,693.0 MW. The leading marginal fuel in that interval was battery. Late evening, trough and ramp prices averaged 211.16, 263.09 and 560.02 $/MWh. The full block averaged 309.03 $/MWh.

Relative to 30 Neutral reference nights, the quantity moved from 4,597.3 to 5,108.2 MW. Its contribution was +92.74 $/MWh. The stack contribution was +102.43 $/MWh, including +26.60 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 0.0% of observed intervals and trapped surplus covered 0.0%. Neither flow flag carried a matched binding equation identifier. The leading marginal fuel was battery. The station with the largest weight was WTAHBESS. Official records accounted for 100.0% of setter weight.

### Victoria · High · 12 December 2026

The spot price opened at 173.26 and closed at 78.68 $/MWh. It first reached its minimum of 78.68 at 06:00 and its maximum of 295.20 at 23:30. The largest five-minute move was +97.96 $/MWh at 22:15. Demand then stood at 5,948.5 MW and net imports at 210.9 MW. The leading marginal fuel in that interval was battery. Late evening, trough and ramp prices averaged 269.36, 191.46 and 127.20 $/MWh. The full block averaged 194.02 $/MWh.

Relative to 22 Neutral reference nights, the quantity moved from 3,926.6 to 4,833.8 MW. Its contribution was +177.70 $/MWh. The stack contribution was -104.11 $/MWh, including -129.90 $/MWh from offer changes. Unit and bid observations covered 96 intervals. 

Forced inflow covered 37.5% of observed intervals and trapped surplus covered 4.2%. Matching binding equations included L_PEC_NIL. The leading marginal fuel was battery. The station with the largest weight was MURRAY. Official records accounted for 0.0% of setter weight.

## Sub-$85/MWh soft overnights and December case studies

- Across 240 complete regional blocks, 53 averaged below $85/MWh. Of these, 17 averaged at least $80/MWh. [1]
- Exactly one region cleared below $85/MWh on 24 dates and exactly two did so on 7 dates. [1]
- All three cleared below $85/MWh on 5 dates (16 October, 8 November, 1 December, 8 December, 19 December 2026). [1]

### How the wider threshold changes the count

A block can spend much of the night below $80/MWh and still average more when the evening price stays high. Near-low covers means from $80/MWh inclusive to $85/MWh exclusive. These nights remain Neutral in the original classification. The wider group combines them with Low nights. It uses the same downward ranking for both, including ties and weak signals. A leading indicator describes an association. It does not identify a unique cause. [1, 4]

| Region | Low < $80 | Near-low $80–$85 | Total < $85 | Neutral ≥ $85 | High |
| --- | --- | --- | --- | --- | --- |
| Queensland | 7 | 7 | 14 | 30 | 36 |
| New South Wales | 1 | 4 | 5 | 26 | 49 |
| Victoria | 28 | 6 | 34 | 16 | 30 |

### Demand, supply and the marginal offer

Wind and imports reduce the amount that other local generation must cover at a given demand. Exports draw on the same supply. The first three MW measures below compare each night with its regional median across complete nights. Net imports are signed levels, with exports negative. The last two columns give the mean shares of intervals with a qualifying restriction. Each complete region-night carries equal weight. [1, 2]

| Group | Nights | Wind MW | Demand MW | Coal MW | Imports MW | Forced | Trapped |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLD Low | 7 | +407 | -181 | -60 | -684 | 0.1% | 0.0% |
| QLD Near-low | 7 | +249 | -144 | +62 | -709 | 0.0% | 1.9% |
| QLD Sub-$85 | 14 | +328 | -162 | +1 | -697 | 0.1% | 1.0% |
| NSW Low | 1 | +894 | -151 | -390 | +1,115 | 0.0% | 0.0% |
| NSW Near-low | 4 | +86 | -108 | +514 | +1,350 | 34.6% | 21.9% |
| NSW Sub-$85 | 5 | +248 | -116 | +333 | +1,303 | 27.7% | 17.5% |
| VIC Low | 28 | +839 | -181 | +56 | -870 | 49.9% | 63.2% |
| VIC Near-low | 6 | +334 | -8 | +81 | -738 | 27.1% | 33.9% |
| VIC Sub-$85 | 34 | +750 | -150 | +61 | -847 | 45.9% | 58.1% |

New South Wales imported an average of 1,350 MW on Near-low nights. Queensland exported 709 MW on its Near-low nights, with wind +249 MW relative to the median. In Victoria the wind departure averaged +839 MW on Low nights and +334 MW on Near-low nights. The corresponding demand departures were -181 and -8 MW. [1, 2]

The Shapley quantity and stack contributions sum to the modelled price change. Availability and the remaining offer effect split the stack contribution. The final two columns track changes in effective daily and rebid volumes offered below $80/MWh against the middle Neutral night or pair by cheap volume. A shift of volume between entry types can leave total cheap supply little changed. [2]

| Mean $/MWh | Quantity | Stack | Availability | Pure offer | Daily MW | Rebid MW |
| --- | --- | --- | --- | --- | --- | --- |
| QLD Low | -20.86 | +10.20 | +15.25 | -5.05 | +460 | -168 |
| QLD Near-low | -8.24 | +8.60 | +8.10 | +0.50 | +1,217 | -1,149 |
| QLD Sub-$85 | -14.55 | +9.40 | +11.68 | -2.28 | +839 | -659 |
| NSW Low | -24.04 | +4.98 | +4.12 | +0.87 | +398 | -179 |
| NSW Near-low | -4.10 | -5.19 | -13.29 | +8.11 | -193 | +268 |
| NSW Sub-$85 | -8.09 | -3.15 | -9.81 | +6.66 | -75 | +179 |
| VIC Low | -108.65 | +50.38 | +6.47 | +43.90 | +1,221 | -85 |
| VIC Near-low | -22.97 | +18.40 | -11.98 | +30.38 | +588 | -240 |
| VIC Sub-$85 | -93.53 | +44.73 | +3.22 | +41.52 | +1,109 | -112 |

Marginal weights combine official records and reconstructed estimates. The three largest fuel shares can sum to less than 100%. The indicator count assigns each night to a single group while the evidence retains the other qualifying signals. [2, 3]

| Group | Largest marginal shares | Official weight |
| --- | --- | --- |
| QLD Low | Black coal 45.4%, Battery 34.1%, Unknown 10.3% | 57.1% |
| QLD Near-low | Black coal 37.3%, Battery 27.7%, Unknown 16.5% | 100.0% |
| QLD Sub-$85 | Black coal 41.4%, Battery 30.9%, Unknown 13.4% | 78.6% |
| NSW Low | Battery 42.1%, Black coal 22.7%, Hydro 21.6% | 100.0% |
| NSW Near-low | Black coal 45.5%, Battery 22.2%, Hydro 18.2% | 25.0% |
| NSW Sub-$85 | Black coal 40.9%, Battery 26.2%, Hydro 18.9% | 40.0% |
| VIC Low | Battery 34.8%, Wind 30.4%, Brown coal 13.4% | 67.8% |
| VIC Near-low | Battery 47.7%, Hydro 21.3%, Black coal 13.2% | 100.0% |
| VIC Sub-$85 | Battery 37.1%, Wind 25.2%, Unknown 11.1% | 73.5% |

| Leading indicator below $85 | QLD | NSW | VIC |
| --- | --- | --- | --- |
| Export-trapped surplus | 0 | 0 | 12 |
| Forced IC inflow | 0 | 2 | 5 |
| High coal availability / min-gen | 3 | 1 | 7 |
| Low demand | 2 | 0 | 0 |
| Multi-factor | 1 | 1 | 8 |
| Offer stack repricing | 3 | 0 | 0 |
| Wind / VRE surplus | 5 | 1 | 2 |

### Comparing the 53 complete soft nights with other Neutral nights

The comparison group contains 72 complete Neutral region-nights at or above $85/MWh. It excludes High nights. The regional quartiles and coal medians still draw on all complete nights. The model retains its original Neutral offer reference, including Near-low nights. Cliff’s delta measures the rank difference against the narrower controls. [4]

| Cliff’s delta | QLD | NSW | VIC | Pooled |
| --- | --- | --- | --- | --- |
| Wind | +0.46 | -0.20 | +0.89 | +0.53 |
| Demand | -0.30 | -0.18 | -0.50 | -0.32 |
| Available coal | -0.25 | +0.25 | +0.00 | +0.01 |
| Net imports | +0.00 | +0.26 | -0.71 | -0.37 |
| Quantity | -0.42 | -0.31 | -0.73 | -0.61 |
| Stack | +0.19 | -0.08 | +0.35 | +0.23 |
| Pure offer | -0.06 | +0.17 | +0.32 | +0.15 |
| Forced inflow | +0.04 | +0.08 | +0.36 | +0.32 |
| Trapped surplus | +0.03 | -0.10 | +0.31 | +0.34 |

| Condition | Both | Condition nights | Necessity | Sufficiency | Lift |
| --- | --- | --- | --- | --- | --- |
| Top regional wind quartile | 30 | 53 | 56.6% | 56.6% | 1.33 |
| Bottom regional demand quartile | 25 | 44 | 47.2% | 56.8% | 1.34 |
| Stack below −$10 | 13 | 37 | 24.5% | 35.1% | 0.83 |
| Forced inflow ≥10% | 27 | 47 | 50.9% | 57.4% | 1.35 |
| Trapped share ≥10% | 30 | 50 | 56.6% | 60.0% | 1.42 |
| Coal above regional median | 25 | 60 | 47.2% | 41.7% | 0.98 |
| Coal below regional median | 28 | 65 | 52.8% | 43.1% | 1.02 |

Wind reached its regional top quartile on 30 of 53 soft nights with observations. Demand fell in its bottom quartile on 25 of 53. The two conditions can overlap. Lift here uses the frequency within this comparison sample, so it cannot be read as a forecast for all nights. [4]

### Individual regional nights

The lists cover every block below $85/MWh in New South Wales and Queensland and every Near-low block in Victoria. The regional breakdown above covers Victoria’s full sample. Wind and demand are departures from their regional medians. The stack column records the full shift, including availability. [1–3]

| New South Wales | Group | Mean $/MWh | Wind MW | Demand MW | Net imports MW | Stack $/MWh | Leading indicator |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16 October 2026 | Low | 78.72 | +894 | -151 | +1,115 | +4.98 | Wind / VRE surplus |
| 8 November 2026 | Near-low | 83.77 | +6 | -179 | +1,896 | +6.52 | Multi-factor |
| 1 December 2026 | Near-low | 83.68 | +29 | +39 | +1,407 | -0.18 | Forced IC inflow |
| 8 December 2026 | Near-low | 81.91 | +24 | -89 | +757 | -32.88 | Forced IC inflow |
| 19 December 2026 | Near-low | 82.31 | +286 | -204 | +1,339 | +5.79 | High coal availability / min-gen |

| Queensland | Group | Mean $/MWh | Wind MW | Demand MW | Net imports MW | Stack $/MWh | Leading indicator |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 14 October 2026 | Near-low | 81.67 | +440 | -190 | -812 | +11.83 | Wind / VRE surplus |
| 15 October 2026 | Near-low | 82.65 | +504 | -269 | -797 | +31.64 | Wind / VRE surplus |
| 16 October 2026 | Low | 71.49 | +365 | -363 | -611 | +15.93 | Low demand |
| 17 October 2026 | Low | 75.47 | +484 | -469 | -852 | +10.25 | Low demand |
| 30 October 2026 | Near-low | 84.50 | +15 | -226 | -774 | +0.00 | Offer stack repricing |
| 31 October 2026 | Low | 79.95 | +8 | -319 | -654 | +11.79 | Offer stack repricing |
| 7 November 2026 | Near-low | 81.12 | -505 | -48 | -508 | -31.41 | High coal availability / min-gen |
| 8 November 2026 | Low | 69.14 | +174 | -318 | -1,062 | -18.74 | High coal availability / min-gen |
| 18 November 2026 | Near-low | 84.16 | +583 | +39 | -1,050 | +0.00 | Multi-factor |
| 21 November 2026 | Near-low | 84.27 | +214 | -186 | -493 | +23.95 | Wind / VRE surplus |
| 22 November 2026 | Near-low | 80.26 | +489 | -126 | -531 | +24.17 | Wind / VRE surplus |
| 1 December 2026 | Low | 73.50 | +842 | -73 | -738 | +26.27 | Offer stack repricing |
| 8 December 2026 | Low | 78.26 | +690 | +37 | -338 | +33.09 | Wind / VRE surplus |
| 19 December 2026 | Low | 76.16 | +290 | +238 | -533 | -7.17 | High coal availability / min-gen |

| Victoria | Group | Mean $/MWh | Wind MW | Demand MW | Net imports MW | Stack $/MWh | Leading indicator |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 14 October 2026 | Near-low | 83.65 | +612 | +320 | -712 | +8.23 | High coal availability / min-gen |
| 15 October 2026 | Near-low | 82.13 | +594 | +135 | -895 | -1.94 | High coal availability / min-gen |
| 31 October 2026 | Near-low | 80.53 | -249 | -305 | -723 | -32.61 | Export-trapped surplus |
| 6 November 2026 | Near-low | 84.51 | +189 | -239 | -582 | +105.66 | Export-trapped surplus |
| 8 November 2026 | Near-low | 81.09 | +424 | +67 | -711 | +6.15 | Multi-factor |
| 24 November 2026 | Near-low | 81.69 | +434 | -29 | -804 | +24.92 | Forced IC inflow |

Each path starts at 21:05. The first hour provides context. Dotted lines on the regional reference node curves mark the actual and reference quantities. The initial view centres on those quantities. The downloads retain the full curves and all 108 five-minute observations. December marginal fuels and stations are estimates. The largest station weight need not belong to the fuel with the largest combined weight. [1–3]

### 8 December 2026 · Five-minute dispatch across three regions

Prices and unit bids covered 96 of 96 overnight intervals in each region. The mean spread between New South Wales and Victoria was 9.46 $/MWh. Victoria’s lowest average occurred in the early ramp. [1, 2]

| Region | Group | Late $/MWh | Trough $/MWh | Ramp $/MWh | Mean $/MWh | Below $80 |
| --- | --- | --- | --- | --- | --- | --- |
| Queensland | Low | 91.98 | 74.72 | 76.35 | 78.26 | 57/96 |
| New South Wales | Near-low | 98.53 | 79.08 | 74.76 | 81.91 | 43/96 |
| Victoria | Low | 85.32 | 71.58 | 62.52 | 72.46 | 76/96 |

| Region | Quantity | Stack | Availability | Pure offer | Daily MW | Rebid MW | Net imports MW |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Queensland | -34.09 | +33.09 | +22.23 | +10.86 | +2,039 | -2,161 | -338 |
| New South Wales | +21.52 | -32.88 | -19.94 | -12.94 | +44 | +658 | +757 |
| Victoria | -57.51 | +47.34 | +63.79 | -16.45 | +366 | -423 | -411 |

#### Queensland · $78.26/MWh

Wind ran 690 MW above its median against just 37 MW of additional demand. The model required 835 MW less local generation excluding wind and solar. That lowered the model price by 34.09 $/MWh, almost offset by a 33.09 $/MWh increase from the offer stack. [1, 2]

Spot opened at 92.50 and closed at 61.12 $/MWh. It first reached its low of 55.97 at 02:35 and its high of 93.83 at 23:10. The largest five-minute change was -25.50 $/MWh at 05:35. Black coal accounted for 87.5% of estimated marginal weight. The leading station was STANWELL. [1, 3]

#### New South Wales · $81.91/MWh

The 98.53 $/MWh evening kept the mean above $80/MWh despite a 79.08 $/MWh trough. The stack moved down 32.88 $/MWh, more than the 21.52 $/MWh increase from quantity. Effective rebids contributed +658 MW to the change in offers below $80/MWh. [1, 2]

Spot opened at 99.37 and closed at 58.34 $/MWh. It first reached its low of 58.34 at 06:00 and its high of 102.20 at 22:40. The largest five-minute change was -24.40 $/MWh at 05:35. Black coal accounted for 43.8% of estimated marginal weight. The leading station was ERARING. [1, 3]

#### Victoria · $72.46/MWh

Demand ran 156 MW below its median. Quantity contributed -57.51 $/MWh. The offer effect was -16.45 $/MWh, but availability added 63.79 $/MWh, leaving a net stack change of +47.34 $/MWh. Forced inflow on individual links averaged 165 MW across the block even as the region exported 411 MW on balance. [1, 2]

Spot opened at 79.51 and closed at 55.14 $/MWh. It first reached its low of 33.36 at 04:40 and its high of 93.41 at 23:30. The largest five-minute change was -30.99 $/MWh at 04:40. Battery accounted for 89.6% of estimated marginal weight. The leading station was MREHA3. [1, 3]

All three prices were below $85/MWh together in 58 intervals. All three were below $80/MWh in 43. Queensland and New South Wales both recorded their largest five-minute changes at 05:35. [1]

New South Wales averaged 20.57 $/MWh above Victoria in the 22 intervals with trapped Victorian surplus. The gap averaged 6.15 $/MWh in the other 74. The test already requires a discount to a neighbour, so the wider gap cannot measure the isolated price effect of a constraint. [1]

The equation counts cover distinct intervals on links touching each region. A binding equation can involve several links without forcing inflow on each of them. The flow tests also use signed limits and regional price differences. [1]

| Region | Forced intervals | Trapped intervals | Binding equations (intervals) |
| --- | --- | --- | --- |
| Queensland | 0 | 0 | None matched |
| New South Wales | 35 | 0 | L_PEC_NIL (96) |
| Victoria | 88 | 22 | L_PEC_NIL (96) |

### 19 December 2026 · Five-minute dispatch across three regions

Prices and unit bids covered 96 of 96 overnight intervals in each region. The mean spread between New South Wales and Victoria was 21.51 $/MWh. Victoria’s lowest average occurred in the late evening. [1, 2]

| Region | Group | Late $/MWh | Trough $/MWh | Ramp $/MWh | Mean $/MWh | Below $80 |
| --- | --- | --- | --- | --- | --- | --- |
| Queensland | Low | 81.79 | 76.73 | 68.61 | 76.16 | 82/96 |
| New South Wales | Near-low | 87.00 | 83.40 | 73.99 | 82.31 | 11/96 |
| Victoria | Low | 38.32 | 65.74 | 66.83 | 60.80 | 94/96 |

| Region | Quantity | Stack | Availability | Pure offer | Daily MW | Rebid MW | Net imports MW |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Queensland | -0.01 | -7.17 | -19.74 | +12.58 | +1,076 | -744 | -533 |
| New South Wales | -20.06 | +5.79 | -24.86 | +30.65 | +324 | -330 | +1,339 |
| Victoria | -21.95 | -10.48 | +10.95 | -21.43 | +567 | -489 | -703 |

#### Queensland · $76.16/MWh

Wind exceeded its median by 290 MW even as demand ran 238 MW above its median. Available coal capacity exceeded its median by 317 MW. The fleet availability effect of -19.74 $/MWh outweighed the offer effect of +12.58 $/MWh. Quantity contributed only -0.01 $/MWh. [1, 2]

Spot opened at 88.55 and closed at 49.84 $/MWh. It first reached its low of 37.34 at 05:55 and its high of 101.06 at 22:10. The largest five-minute change was -22.61 $/MWh at 22:15. Black coal accounted for 59.4% of estimated marginal weight. The leading station was SNB. [1, 3]

#### New South Wales · $82.31/MWh

Demand was 204 MW below its median and wind was 286 MW above. Net imports of 1,339 MW further reduced the local requirement. Quantity lowered the model price by 20.06 $/MWh despite a 5.79 $/MWh upward stack shift. [1, 2]

Spot opened at 97.10 and closed at 53.11 $/MWh. It first reached its low of 39.01 at 05:55 and its high of 105.99 at 22:10. The largest five-minute change was -25.31 $/MWh at 22:15. Black coal accounted for 55.2% of estimated marginal weight. The leading station was SNOWY2. [1, 3]

#### Victoria · $60.80/MWh

Demand ran 350 MW below its median. Quantity contributed -21.95 $/MWh. The offer effect was -21.43 $/MWh, but availability added 10.95 $/MWh, leaving a net stack change of -10.48 $/MWh. Forced inflow on individual links averaged 482 MW across the block even as the region exported 703 MW on balance. [1, 2]

Spot opened at 15.00 and closed at 47.59 $/MWh. It first reached its low of 15.00 at 22:05 and its high of 85.05 at 04:55. The largest five-minute change was +41.99 $/MWh at 00:40. Battery accounted for 97.9% of estimated marginal weight. The leading station was MREHA1. [1, 3]

All three prices were below $85/MWh together in 78 intervals. All three were below $80/MWh in 11. Queensland and New South Wales both recorded their largest five-minute changes at 22:15. [1]

New South Wales averaged 37.35 $/MWh above Victoria in the 44 intervals with trapped Victorian surplus. The gap averaged 8.10 $/MWh in the other 52. The Victorian transient stability equation bound in exactly those same intervals. The test already requires a discount to a neighbour, so the wider gap cannot measure the isolated price effect of a constraint. [1]

The equation counts cover distinct intervals on links touching each region. A binding equation can involve several links without forcing inflow on each of them. The flow tests also use signed limits and regional price differences. [1]

| Region | Forced intervals | Trapped intervals | Binding equations (intervals) |
| --- | --- | --- | --- |
| Queensland | 0 | 0 | None matched |
| New South Wales | 0 | 0 | L_PEC_NIL (96), V::N_NIL_V2 (44) |
| Victoria | 96 | 44 | L_PEC_NIL (96), V::N_NIL_V2 (44) |

## Methods, coverage and storage

Of 240 regional nights, 240 have all 96 prices and 240 also have unit and bid observations in every interval. Regime counts require complete prices. Driver comparisons, separation and reference selection require both. Means omit missing measurements. An unavailable estimate appears as n/a.

The 19 December 2026 evening extends to 06:00 on 20 December. 3 regional records are present and 0 have partial price or unit and bid coverage. The source inventory flags no gap in the last morning.

| 19 December | Prices | Unit and bid intervals | Setter intervals |
| --- | --- | --- | --- |
| New South Wales | 96 | 96 | 96 |
| Queensland | 96 | 96 | 96 |
| Victoria | 96 | 96 | 96 |

Temporal coverage can conceal missing units. Across the three regions there were 0 unmatched generating records, 0 substitutions of one for a transmission loss factor and 701,976 records with unresolved fuel. Units with unresolved fuel accounted for 0.000121% of overnight generation, measured from positive cleared MW across observed five-minute intervals and excluding loads and charging. At least one supply curve reached its endpoint in 0 regional comparisons. Beyond available supply the calculation holds the last price constant. [2]

Retained data occupy 91.27 MB. The combined resting footprint including this report and its evidence is 101.72 MB against the 3,000 MB ceiling. These decimal figures measure file sizes after processing and exclude temporary downloads.

## Night-by-night ledger

The ledger retains partial observations. Price and unit counts each have a maximum of 96. The leading indicator ranks deviations in fundamentals, offer shifts and constrained intervals. Close or weak scores receive a multi-factor label. Only Near-low nights within Neutral receive a downward attribution. The offline edition includes regional and regime filters.

## Sources and evidence

The study covers evening dates from 1 October to 19 December 2026. The source register records hashes for 220 of 220 listed sources. The downloadable evidence includes regional observations, joint classifications, separation statistics, price-setter validation and the underlying case histories.

- [1] Australian Energy Market Operator (AEMO), 2026. NEMWEB monthly October and November archives and December daily feeds for spot prices, regional demand, scheduled flows and constraint equations.
- [2] AEMO, 2026. Effective daily energy offers, five-minute offer volumes, unit dispatch and registration histories, supplemented by the study station roster.
- [3] AEMO, October and November 2026. Official energy price-setter archives, paired with the study’s loss-adjusted offer reconstruction.
- [4] Overnight study, 2026. Regional comparisons, pooled condition counts and classification results using dispatch, offers and available half-hourly weather from local and Open-Meteo records.

[Download the evidence from the offline edition](index.html#evidence).
