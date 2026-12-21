# Overnight electricity prices in eastern Australia

1 October to 19 December 2026

## Opening takeaways

- Victoria accounted for 28 of the 36 Low nights below $80/MWh. Across 240 complete region-nights, a further 17 fell in the $80–$85/MWh Near-low band and 115 met the sustained High threshold above $100/MWh. No night met the spike-masked test. [1]
- Raising the cutoff to $85/MWh takes New South Wales from 1 to 5 qualifying nights. Three-region coincidence rises from 1 date to 5 dates (16 October, 8 November, 1 December, 8 December, 19 December). [1]
- Low nights paired a median wind surplus of 690 MW with demand -184 MW from local norms. On High nights the corresponding departures were -334 MW and +77 MW, increasing the call on thermal units and imports. [1, 2]
- Changes in available capacity and offers together outweighed the change in required generation on 27 of 151 modelled Low and High nights. Median coal availability differed from local norms by -43 MW and +10 MW respectively. [2]
- Export constraints trapped surplus in 63.2% of Victoria’s Low intervals, while 49.9% met the forced inflow test. Queensland and New South Wales faced opposite sides of the same trade, with average net imports across the study of -594 and +1,072 MW respectively. [1]

## Physical and market architecture

After sunset, a coal unit that stays online needs a buyer for its minimum stable output. Local demand can absorb those megawatts, a battery can charge or a neighbouring region can take the power. As wind rises, generators compete for the remaining load, and the price of the last megawatt depends in part on whether the next interconnector can carry it out. [1, 2]

The study follows that balance through 96 five-minute intervals ending from 22:05 to 06:00 in fixed National Electricity Market time (UTC+10). The evening date identifies the night, and the preceding hour from 21:05 to 22:00 captures the starting conditions outside the average. All prices are in Australian dollars per megawatt-hour. [1]

In the late evening from 22:05 to 23:30, cooling load can ease while batteries wind back their evening discharge, removing supply just as demand falls. The 23:35 to 04:30 trough leaves thermal units closest to their minimum operating levels when wind is plentiful. The 04:35 to 06:00 ramp overlaps sunrise in Queensland, where rising solar output can reduce the call on coal even as households start drawing more power. With 60 observations against 18 on either side, the trough carries five eighths of the overnight mean. [1, 2]

An offer at a station gate and a spot price at the regional reference node value power at different locations. Dividing each band price by the product of the applicable transmission and distribution loss factors puts the two on the same delivered basis. Dispatch can accept only the available volume, subject to unit and network constraints. The limits that the Australian Energy Market Operator (AEMO) reports come from that dispatch solution and cannot be read as maximum secure physical transfer ratings. [1, 2]

The Low threshold applies to the eight-hour mean, which must fall below $80/MWh. High requires both a mean above $100/MWh and at least 72 intervals above that level, so a short run of expensive dispatch cannot qualify on its own. All other complete nights remain Neutral, including those flagged as Spike-masked because the mean reaches $80/MWh while the median falls short. [1]

## The overnight regime landscape

Victoria can export low-cost brown coal generation alongside wind, but the market for the next megawatt narrows when the lines out fill. Queensland’s black coal fleet also serves interstate load, with net exports on 80 of 80 nights. Wind supplied an average 1,472 MW on Queensland Low nights against 839 MW on High nights. New South Wales imported on 80 of 80 nights and still had to reach higher-priced black coal and battery offers when local wind fell short. [1–3]

| Region | Complete | Low | Neutral | High | Spike-masked | Median of means $/MWh |
| --- | --- | --- | --- | --- | --- | --- |
| Queensland | 80 | 7 | 37 | 36 | 0 | 102.4 |
| New South Wales | 80 | 1 | 30 | 49 | 0 | 112.1 |
| Victoria | 80 | 28 | 22 | 30 | 0 | 96.8 |

Trade linked the three markets closely enough for all three to share a regime on 32 of 80 comparable dates. On 1 date all three regions cleared Low, against 19 dates when all three cleared High. On the other 48 dates at least one region diverged, even though the same interstate transfer entered one balance as supply and the other as load. [1]

The morning ramp describes a time of day, so its price can fall. On Low nights Queensland moved from $84.17/MWh in the evening through $75.41 in the trough to $63.67 on the ramp. Victoria averaged $18.41/MWh on the same morning block in its Low group, whereas its High group averaged $151.84 even in the trough. The New South Wales Low sample averaged $82.33/MWh in the trough and $55.97 on the ramp. [1]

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

A higher price can arise with every offer unchanged. If wind drops or an import falls away, dispatch must buy further up the local supply curve, sometimes crossing a large price step for very few additional megawatts. Conversely, a coal unit returning to service can put cheaper bands within reach at the same load. The quantity in this comparison is average positive cleared generation from matched units other than wind and utility solar, so it also reflects exports and storage dispatch. [2]

For each region the reference quantity is the median across complete Neutral nights and the reference curve takes the median offer price at each quantity. Where Neutral observations are unavailable, all eligible nights supply the reference. Pricing both the reference and observed quantities on both curves gives four clearing prices. The Shapley calculation averages the cost of moving between quantities on each curve and, separately, the cost of switching curves at each quantity. Together these explain the modelled change, leaving a gap to actual spot that includes the effects of five-minute timing, network losses and system services. [1, 2]

> [!MECHANISM]
> A unit may offer cheap energy it cannot deliver because of network, ramp or frequency control ancillary service requirements. In each interval the model caps bands more than $1/MWh below spot at that unit’s cleared output in aggregate, leaving higher bands intact. The excess is a proxy for constrained-off supply. Only the evaluated prices are bounded between −$100 and $500/MWh to limit the influence of extreme steps. The curves retain original prices, and offer totals and setter estimates retain the available volumes. [2]

Victoria illustrates how a change in the call on generation can outweigh a shift in offers. On Low nights the quantity contribution averaged -108.65 $/MWh alongside a stack contribution of +50.38 $/MWh. On High nights those contributions were +86.56 and -34.97 $/MWh respectively. In Queensland and New South Wales the High quantity effects were +48.76 and +46.98 $/MWh, while the respective stacks contributed +9.07 and -1.35 $/MWh. [2]

Availability and pure offer divide the stack column between them. The first calculation changes each unit’s capacity while retaining its reference band prices and shares, assigning returning units their own offers. The remainder includes repricing, redistribution of volume across bands and changes in the estimated constrained-off volume. A positive pure offer effect can therefore coexist with more megawatts offered below $80/MWh elsewhere on the curve. [2]

| Region | Regime | Nights | Quantity | Stack | Availability | Pure offer | Spot less model ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| New South Wales | High | 49 | 47.0 | -1.3 | -6.6 | 5.2 | -3.1 |
| New South Wales | Low | 1 | -24.0 | 5.0 | 4.1 | 0.9 | -1.4 |
| Queensland | High | 36 | 48.8 | 9.1 | -4.5 | 13.6 | -2.0 |
| Queensland | Low | 7 | -20.9 | 10.2 | 15.3 | -5.1 | 0.3 |
| Victoria | High | 30 | 86.6 | -35.0 | 15.8 | -50.8 | 6.0 |
| Victoria | Low | 28 | -108.7 | 50.4 | 6.5 | 43.9 | 1.5 |

Coal availability measures megawatts relative to each region’s complete-night median, whereas the availability price effect covers the whole modelled fleet. The cheap volume comparison includes all fuels and uses the middle reference night or pair ranked by volume below $80/MWh. Daily and rebid entries identify the offers in force at dispatch, so their differences reconcile to a change in volume with the unclassified balance. They cannot establish the sequence of revisions to any initial bid. [2]

In New South Wales, effective rebids partly filled a gap in cheap daily volumes on High nights. Daily entries averaged 479 MW below reference and rebids supplied 312 MW more, leaving a net change of -167 MW. Queensland recorded -303 MW from daily entries and -60 MW from rebids, even with coal availability +37 MW from its median. Available plant and capacity offered cheaply are distinct measures. [2]

| Regional means (MW) | Coal available | Daily | Rebid | Other | Total offer change |
| --- | --- | --- | --- | --- | --- |
| QLD Low | -60.1 | 460.4 | -168.3 | 0.0 | 292.1 |
| QLD High | 36.7 | -302.5 | -60.1 | 0.0 | -362.6 |
| NSW Low | -390.0 | 397.5 | -178.7 | -0.0 | 218.8 |
| NSW High | 101.5 | -478.6 | 311.7 | -0.0 | -166.9 |
| VIC Low | 56.2 | 1,220.9 | -84.7 | 0.0 | 1,136.2 |
| VIC High | 45.9 | -407.0 | -31.0 | 0.0 | -438.0 |

### Marginal price setters

The station supplying the most energy need not set the cost of one additional megawatt. October and November official energy records allocate weight by the absolute size of each dispatch response. To fill gaps and extend coverage beyond 04:00 on 1 December, the reconstruction looks first for a partially dispatched unit whose output falls in an offer band, then favours proximity to spot. It cannot reproduce every response across a constrained network. [3]

Across all available regions, 29,154 matched observations span 61 of 61 possible evenings. The dominant fuels agree in 52.8% of 25,269 identified pairs, with a mean absolute band price error of $30.1/MWh across 29,154 pairs. That leaves substantial uncertainty even at fuel level. December station names identify candidates only, and several units in one fuel can collectively outweigh the leading individual station. [3]

| Validation | Matched | Fuel pairs | Agreement | Band error $/MWh | Correlation |
| --- | --- | --- | --- | --- | --- |
| Queensland | 5832 | 4918 | 48.0% | 34.2 | 0.49 |
| New South Wales | 5832 | 5047 | 58.9% | 24.5 | 0.68 |
| Victoria | 5830 | 5139 | 56.9% | 26.6 | 0.53 |

## Congestion, forced inflow and trapped surplus

An export ceiling matters most when a neighbouring market will pay more for power than local buyers. If the line cannot carry the next megawatt, cheap wind and brown coal compete for a smaller pool of Victorian load. The study counts trapped surplus when the local discount exceeds $5/MWh, outward headroom is at most 5 MW and either an export-restricting equation binds or the link has a nonzero marginal value. Headroom subtracts scheduled outward flow from the signed outward limit, and matching respects the effective equation version, inequality and coefficient sign. [1]

> [!MECHANISM]
> A negative outward limit requires imports, yet they may already be in merit when local power is expensive. Both forced inflow tests require more than 1 MW coming in. Under a negative limit, local spot must be below $80/MWh or at most $5/MWh above the neighbour. The alternative test requires a local discount above $5/MWh backed by a binding export restriction or nonzero link marginal value. Either identifies potential downward pressure without measuring its price effect. [1]

The distinction matters on Victoria’s High nights. At least one outward limit was negative in 88.9% of intervals on average, while 25.9% met the economic screen for forced inflow. On Low nights the forced share was 49.9% and the trapped share 63.2%. A region can receive power on one link while exporting at the limit on another, so the two shares can overlap. [1]

### South Australia and Tasmania

Flows on parallel routes can offset one another. On Victorian Low nights Heywood and Murraylink contributed +76 and -79 MW towards Victoria, leaving -4 MW in aggregate as South Australia averaged $65.2/MWh. Basslink’s signed contribution moved from -206 MW on Victorian Low nights to +273 MW on High nights, alongside Tasmanian prices of $46.4 and $140.1/MWh respectively. EnergyConnect gives South Australian supply a separate route into New South Wales, so that comparison follows New South Wales dates. Positive flows point to the destination named in each row. [1]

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

The same wind farm output can leave very different amounts of demand for thermal plant to cover. The comparison therefore subtracts each region’s complete-night median from demand, wind, available coal, net imports and temperature. Stack and pure offer contributions already use regional references. Each eligible region-night then carries equal weight. [4]

> [!CONTEXT]
> A common threshold in megawatts can turn a difference in fleet size into an apparent price signal. Victoria’s smaller load can look unusually low against New South Wales even on a busy Victorian night. Each region supplies its own wind and demand quartiles and coal median before counts are pooled. Centring removes level differences but leaves differences in variability. [4]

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

Cliff’s delta measures how often a regime observation exceeds a Neutral one, less how often it falls below. Wind has the largest absolute separation among these measures on both sides of Neutral. Its delta changes from +0.67 for Low nights to -0.59 for High nights. At the weak end of the wind distribution, 52 of 60 bottom-quartile observations cleared High. Strong demand could put similar pressure on the next offer band, with 49 High observations among 60 in the top demand quartile. [4]

Warm nights concentrate the risk of persistent cooling load in a small sample. Of 19 observations averaging above 22°C, 17 cleared High, accounting for 14.8% of High nights with temperature data. At the other end, trapped surplus affected at least a tenth of intervals on 22 of 36 Low nights. Since the network screen incorporates the price spread, part of that association follows directly from its definition. [1, 4]

The denominator changes the inference one can draw from a windy night. Top-quartile wind accompanied 72.2% of Low nights (necessity), yet only 43.3% of top-quartile wind nights cleared Low (sufficiency). Dividing the latter by the Low frequency among nights with wind observations gives a lift of 2.89. Small groups can produce large ratios without identifying a cause. [4]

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

The practical question for classification is whether the observed balance ranks a Low or High night above one outside that regime. Separate logistic regressions use stratified folds, keeping all regions on the same evening together in the pooled exercise. The pooled areas under the receiver operating characteristic curve are 0.924 for Low and 0.918 for High. A regional sample with a single positive observation cannot support this split. The regressions use realised dispatch and same-quarter references, which limits the interpretation to within-quarter ranking and rules out a claim of forecast skill. [4]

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

The six selections pair a Low and a High outcome in each market where coverage permits, favouring distinct mechanisms and more extreme prices. The preceding hour establishes the starting balance, while the offer curves average available, adjusted megawatts at each price over the eight hours that follow. Dotted lines mark actual and reference quantities. A five-minute change can expose a pressure that the average curve smooths away, so the comparison keeps the two time scales separate. [1–3]

### Queensland · Low · 8 November 2026

With 514 MW more coal capacity available than usual, Queensland could meet a sizeable export commitment even as local demand ran 318 MW below its median. Despite net exports of 1,062 MW, generation outside wind and solar exceeded the reference by only 38 MW. From an opening $71.98/MWh, spot averaged $69.78 in the late evening and $71.14 through the trough. The morning ramp averaged $61.80 and ended at $37.92, taking the overnight mean to $69.14/MWh. [1, 2]

Utility solar rose from 464 to 555 MW as demand changed by -35 MW and net imports by +59 MW. The largest five-minute move was -16.99 $/MWh at 05:55, taking spot from 55.71 to 38.72 $/MWh. The official record puts battery at the margin, with WILLBESS carrying the largest individual weight. The region registered neither forced inflow nor trapped surplus during the night. [1–3]

At the observed 5,633 MW, the reference offers would have cleared at $93.26/MWh. The night’s offers supplied the same quantity at $71.82. Of the $18.74/MWh saving averaged over both quantities, $17.09 came from fleet availability, with coal capacity +514 MW from its median. The extra generation requirement added back $5.32/MWh. Although STANWELL led the station ranking, the largest share of marginal weight (40.5%) had no identified fuel. [2, 3]

### New South Wales · Low · 16 October 2026

Local wind and imported power met a larger part of a smaller load. Wind ran 894 MW above its median and demand 151 MW below, leaving less work for local thermal plant alongside net imports of 1,115 MW. Neither the evening nor the trough would have qualified separately as Low. From $91.26/MWh at the open, prices averaged $89.44 and $82.33 in those two blocks. The ramp average of $55.97, including a $42.45 close, brought the mean down to $78.72/MWh. [1, 2]

A brief reversal on the ramp coincided with 431 MW disappearing from the bands below $80/MWh. Imports increased by 291 MW as batteries and pumped storage cut net output by 323 MW. The largest five-minute move was +34.70 $/MWh at 05:15, taking spot from 45.44 to 80.14 $/MWh. The official record puts hydro at the margin, with SNOWY2 carrying the largest individual weight. The region registered neither forced inflow nor trapped surplus during the night. [1–3]

The smaller local requirement explains how the night qualified as Low despite a dearer stack. Moving from 4,597 to 3,911 MW on the reference curve alone takes the price from $99.20 to $77.49/MWh. Averaging both orders gives a $24.04/MWh quantity saving against a $4.98 stack increase, of which $4.12 came from availability. Across the night, battery accounted for 42.1% of official marginal weight and BAYSW led the individual stations. [2, 3]

### Victoria · Low · 18 October 2026

Victoria ran out of room to export the next megawatt on at least one link throughout the night. Wind exceeded its median by 690 MW, and even net exports of 632 MW left low-priced generation competing for local demand. From 0.01 $/MWh at the open and 0.01 across the late evening, prices averaged -11.77 $/MWh in the trough and -11.50 during the ramp. Spot reached -20.00 $/MWh at 03:40 and closed at -4.91, leaving the eight-hour mean at -9.51 $/MWh. [1, 2]

At the sharpest price increase, demand was falling. The 2 MW reduction in net imports exceeded the 27 MW fall in load, and storage lifted net output by 87 MW. The largest five-minute move was -8.04 $/MWh at 01:15, taking spot from -1.01 to -9.05 $/MWh. The official record puts wind at the margin, with KIATAWF carrying the largest individual weight. Forced inflow affected 80.2% of intervals and trapped surplus 100.0%, with #R037296_002_RAMP_F, #R037296_002_RAMP_V, L_PEC_X_6C_6G_6H among the matched equations. [1–3]

At 3,065 MW the reference curve enters negative prices, giving a bounded estimate of -100.00 $/MWh. The night’s own curve values that same volume at -4.03 $/MWh. The distance between those steps helps explain the large -120.50 $/MWh quantity effect and the opposing +28.20 $/MWh stack effect. The latter includes +49.72 $/MWh from the remaining offer changes after allowing for capacity. Across the night, wind accounted for 81.6% of official marginal weight and GPWFWEST led the individual stations. [2, 3]

### Queensland · High · 8 October 2026

Queensland had a second market for its generation even with local demand 203 MW below its median. With net exports of 909 MW, the call on generation outside wind and solar still exceeded the reference by 199 MW. Spot opened at $151.67/MWh and averaged $188.62 through the evening, $223.74 in the trough and $466.02 on the ramp. The price eased from its peak of $860.05 at 05:10 to $170.59 at the close, but 96 intervals exceeded $100/MWh, leaving a mean of $262.58/MWh. [1, 2]

The interstate call on Queensland increased by 352 MW in five minutes, alongside a +350 MW change in net storage output. The largest five-minute move was +559.58 $/MWh at 05:00, taking spot from 265.31 to 824.88 $/MWh. The official record puts battery at the margin, with WTAHBESS carrying the largest individual weight. The region registered neither forced inflow nor trapped surplus during the night. [1–3]

The cost of meeting extra load depended on the offers in force. On the reference curve the move to 5,795 MW cost an extra $23.58/MWh, compared with $96.68 on the night’s curve. Averaging those increments gives $60.13/MWh from quantity, alongside $61.05 from the stack, including +45.38 $/MWh from offer changes after availability. Across the night, battery accounted for 67.4% of official marginal weight and WDBESS led the individual stations. [2, 3]

### New South Wales · High · 8 October 2026

New South Wales had to replace missing wind with less coal capacity available. Wind fell 518 MW short of its median and available coal was down 944 MW, leaving the region reliant on net imports of 1,610 MW as well as local flexible generation. Spot opened at $167.49/MWh and averaged $211.16 through the evening, $263.09 in the trough and $560.02 on the ramp. The price eased from its peak of $992.32 at 05:00 to $200.75 at the close, but 96 intervals exceeded $100/MWh, leaving a mean of $309.03/MWh. [1, 2]

The sharpest increase came with demand only +4 MW away from its previous reading. Net storage output fell 437 MW and the extra 360 MW coming across the borders covered only part of that loss. The largest five-minute move was +692.51 $/MWh at 05:00, taking spot from 299.81 to 992.32 $/MWh. The official record puts battery at the margin, with WTAHBESS carrying the largest individual weight. The region registered neither forced inflow nor trapped surplus during the night. [1–3]

At the reference quantity of 4,597 MW the night’s stack would have cleared at $129.69/MWh. Buying the full 5,108 MW on that curve took the model to $294.38/MWh. Across both orderings, quantity added $92.74/MWh and the stack another $102.43. Capacity accounted for $75.83 of the latter, consistent with a smaller thermal fleet available to cover the morning. Across the night, battery accounted for 68.4% of official marginal weight and WTAHBESS led the individual stations. [2, 3]

### Victoria · High · 12 December 2026

Victoria faced the combined effect of higher load and a shortfall in wind. With demand 353 MW above its median and wind 1,226 MW below, the region recorded net imports of 195 MW. The pressure came early, with spot rising from $173.26 to a peak of $295.20/MWh at 23:30. The late average of $269.36 gave way to $191.46 in the trough and $127.20 on the ramp. Even a close of $78.68 left the mean at $194.02/MWh. [1, 2]

At the sharpest price increase, demand was falling. The 518 MW reduction in net imports exceeded the 145 MW fall in load, and storage lifted net output by 366 MW. The largest five-minute move was +97.96 $/MWh at 22:15, taking spot from 160.37 to 258.33 $/MWh. The reconstruction puts battery at the margin, with MREHA1 carrying the largest individual weight. Forced inflow affected 37.5% of intervals and trapped surplus 4.2%, with L_PEC_NIL among the matched equations. [1–3]

The offers in force softened the cost of replacing wind. At 4,834 MW the reference stack would have cleared at $297.30/MWh against $161.86 on the observed curve. Across both quantities the stack saved $104.11/MWh, including -129.90 $/MWh from changes beyond availability. That was insufficient to absorb the $177.70/MWh cost of the larger generation requirement. The reconstruction puts battery at 70.8% of marginal weight and ranks MURRAY first among stations, subject to the December validation gap. [2, 3]

## Sub-$85/MWh soft overnights and December case studies

The wider definition adds 17 observations and brings the soft sample to 53 of 240 complete region-nights. Queensland moves from 7 to 14 nights and Victoria from 28 to 34. The change in New South Wales, from 1 to 5, matters for the interpretation of interstate trade. All three regions now qualify on 5 dates (16 October, 8 November, 1 December, 8 December, 19 December 2026). One region alone qualifies on 24 dates and two on 7 dates. [1]

> [!TAKEAWAY]
> The $80 and $85/MWh cutoffs apply to the full overnight mean. Near-low includes $80 and excludes $85. These nights stay Neutral in the original analysis and join Low only for the wider comparison. A shared soft date therefore says little about how long all three prices were low at the same time. [1]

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

Queensland continued to export into the Near-low band, averaging 709 MW outward against 684 MW on Low nights. Its wind surplus relative to the median narrowed from 407 to 249 MW. The quantity contribution offered less relief, averaging -8.24 $/MWh against -20.86 on Low nights. Daily offers below $80/MWh rose by 1,217 MW against reference, but the -1,149 MW change in effective rebids left only +68 MW overall. [1, 2]

Across the border, the New South Wales Low sample combined a wind departure of +894 MW with 1,115 MW of imports. Near-low nights drew 1,350 MW from neighbours while local wind averaged just +86 MW from its median. Available coal shifted from -390 to +514 MW relative to normal. That shift coincided with a change in the largest marginal share from batteries (42.1%) to black coal (45.5%), though only 25.0% of Near-low weight comes from official records. [1–3]

In Victoria the nearer demand came to its median, the more local load was available to absorb wind. Demand deviations averaged -181 MW on Low nights and -8 MW on Near-low nights, while the wind surplus narrowed from 839 to 334 MW. The trapped share fell from 63.2% to 33.9%. The quantity contribution moved from -108.65 to -22.97 $/MWh, enough to distinguish the cohorts even with a smaller upward stack shift. [1, 2]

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

The marginal mix answers a different question from the volume of energy supplied. A battery that discharges briefly at the edge of the stack can set the price while coal supplies most of the energy. The three largest shares combine official records and reconstructed estimates and can leave some weight in other fuels. The indicator counts assign a single leading explanation to each night, retaining competing signals in the ledger. [2, 3]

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

Moving Near-low observations across the boundary leaves 72 complete Neutral region-nights at or above $85/MWh for comparison. Excluding High nights makes this a test of what separates softer prices from the middle of the market. Regional quartiles and coal medians still draw on all complete nights, and the original Neutral offer reference still includes Near-low nights. [4]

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

The pooled wind result conceals a regional difference. Against the narrower Neutral group, the wind rank difference is +0.89 in Victoria and -0.20 in New South Wales. Wind reached its regional top quartile on 30 of 53 soft nights, while demand fell in its bottom quartile on 25 of 53. Those groups can overlap, and the lift ratios use only the soft and remaining Neutral observations. [4]

### Individual regional nights

The narrower New South Wales and Queensland samples allow each soft night to be examined individually. For Victoria the list concentrates on the additional Near-low nights, while the ledger retains the full set. Wind and demand measure departures from regional medians, net imports retain their direction and the stack includes the effect of availability. [1–3]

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

The December comparisons follow the same five-minute clock across all three markets. The hour from 21:05 supplies context, and the initial offer views centre on the quantities marked by dotted lines. Downloads retain all 108 observations and the full curves. The price paths are observed, while every December station and fuel assignment here is an estimate. [1–3]

### 8 December 2026 · Five-minute dispatch across three regions

The late evening accounts for New South Wales missing the Low cutoff. Its final 78 intervals averaged $78.08/MWh, but the first 18 averaged $98.53, bringing the full night to $81.91/MWh. Queensland and Victoria averaged $78.26 and $72.46/MWh respectively, leaving a New South Wales premium over Victoria of $9.46/MWh. [1, 2]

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

Wind was already supplying 1,939 MW in the hour before the block and still supplied 1,855 MW through the trough. While net storage discharge fell from 892 to 75 MW, the full-night wind surplus of 690 MW outweighed the 37 MW of extra load relative to local medians. The call on other generation came in 835 MW below reference, worth -34.09 $/MWh. With coal availability down 309 MW, the stack took back $33.09/MWh of that saving. Daily and rebid volumes below $80/MWh moved in opposite directions, leaving -122 MW in aggregate. [1, 2]

At 05:35 solar generation rose from 79 to 141 MW as spot fell from $92.46 to $66.96/MWh. The estimated marginal fuel moved from battery to black coal as the volume offered below $80/MWh changed by +99 MW. Across the night black coal accounted for 87.5% of estimated marginal weight, with STANWELL leading the separate station ranking. [1–3]

#### New South Wales · $81.91/MWh

New South Wales carried an expensive evening into the block. Demand eased from 7,843 MW in the prior hour to 7,397 MW in the late evening, yet net storage discharge still averaged 989 MW and prices averaged $98.53/MWh. Imports fell 262 MW short of the nightly median, helping explain why the local quantity contribution reached +21.52 $/MWh even with demand below normal. Available coal exceeded its median by 630 MW and effective rebids supplied 658 MW of the 701 MW increase in cheap offers. Both capacity and the remaining offer changes lowered the stack, together saving $32.88/MWh in the model. [1, 2]

At 05:35 solar generation rose from 489 to 659 MW as spot fell from $87.68 to $63.28/MWh. The estimated marginal fuel moved from black coal to battery as the volume offered below $80/MWh changed by +277 MW. Across the night black coal accounted for 43.8% of estimated marginal weight, with ERARING leading the separate station ranking. [1–3]

#### Victoria · $72.46/MWh

Victoria was exporting 411 MW on balance while taking 165 MW of forced imports on individual links. Demand averaged 156 MW below the regional median, and the smaller call on local supply cut the model price by $57.51/MWh. That saving had to absorb a $63.79/MWh fleet availability penalty alongside a 327 MW shortfall in available coal. Other offer changes recovered $16.45/MWh, leaving the stack 47.34 $/MWh dearer even as spot fell from $85.32 in the evening to $62.52/MWh on the ramp. [1, 2]

The trapped surplus flag returned at 04:40 as spot moved from $64.35 to $33.36/MWh. Net exports shifted from 627 to 648 MW and cheap rebid volume changed by +154 MW in the same five minutes. Across the night battery accounted for 89.6% of estimated marginal weight, with MREHA3 leading the separate station ranking. [1–3]

The difference between the two thresholds is clearest when the clocks are aligned. All three prices were below $85/MWh together in 58 intervals and below $80/MWh in 43. New South Wales cleared below $80/MWh in 32 of 60 trough intervals. Queensland and New South Wales recorded their largest changes together at 05:35, moving -25.50 and -24.40 $/MWh respectively. [1]

The discount in Victoria varied even under the same binding equation. Across the 22 intervals with trapped surplus, New South Wales averaged $20.57/MWh above Victoria, compared with $6.15 in the other 74. The screen itself requires a discount to a neighbour, so the difference between these spreads cannot isolate the price effect of relaxing a constraint. [1]

The EnergyConnect equation L_PEC_NIL bound in 96 Victorian intervals. Yet the test for forced inflow counted 88 intervals in Victoria and 35 in New South Wales. A single equation can cover multiple links, and its effect on each end depends on the direction of flow, the signed limit and the local price. [1]

| Region | Forced intervals | Trapped intervals | Binding equations (intervals) |
| --- | --- | --- | --- |
| Queensland | 0 | 0 | None matched |
| New South Wales | 35 | 0 | L_PEC_NIL (96) |
| Victoria | 88 | 22 | L_PEC_NIL (96) |

### 19 December 2026 · Five-minute dispatch across three regions

The New South Wales premium persisted through the trough. Even excluding the late evening, the remaining 78 intervals averaged $81.23/MWh. A $73.99/MWh morning ramp could only bring the full-night mean to $82.31/MWh. Queensland and Victoria averaged $76.16 and $60.80/MWh respectively, leaving a New South Wales premium over Victoria of $21.51/MWh. [1, 2]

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

Additional wind had more local load to meet. Against a demand increase of 238 MW relative to the median, wind supplied an extra 290 MW and Queensland still exported 533 MW on balance. The quantity effect was -0.01 $/MWh, putting the emphasis on which units could run. Coal availability exceeded its median by 317 MW, and across the fleet the availability saving of $19.74/MWh more than covered the $12.58 increase from other offer changes. Even after a 744 MW shortfall in cheap rebid volume, the combined volume below $80/MWh stood 332 MW above reference. [1, 2]

The largest move came at 22:15, when effective rebids below $80/MWh changed by +168 MW and net storage discharge moved from 113 to 274 MW. Spot moved from $101.06 to $78.45/MWh, with battery the estimated marginal fuel at the end of the interval. Across the night black coal accounted for 59.4% of estimated marginal weight, with SNB leading the separate station ranking. [1–3]

#### New South Wales · $82.31/MWh

Imports of 1,339 MW supplemented wind that was already 286 MW above normal. With demand 204 MW below its median, the call on other local generation fell 414 MW below reference, cutting the model price by $20.06/MWh. An additional 1,213 MW of available coal did little to expand the volume priced below $80/MWh. Daily entries and rebids nearly cancelled, leaving a net change of -6 MW. The fleet availability contribution of -24.86 $/MWh met a larger +30.65 $/MWh shift in the remaining offers, so the stack actually raised the model price. [1, 2]

The largest price fall still left the region clearing at $80.68/MWh. Between 22:10 and 22:15, cheap rebid volume grew by 442 MW and net storage output changed by +250 MW. The reconstruction keeps black coal at the margin on both sides of the move from $105.99/MWh. Across the night black coal accounted for 55.2% of estimated marginal weight, with SNOWY2 leading the separate station ranking. [1–3]

#### Victoria · $60.80/MWh

Victoria entered the night with wind supplying 1,877 MW and power already clearing at $21.19/MWh in the preceding hour. As wind eased from 1,770 MW in the evening to 1,373 MW in the trough and 1,111 MW by the ramp, spot recovered from its lowest block average despite falling demand. Forced inflows averaged 482 MW on individual links even as net exports reached 703 MW. With demand 350 MW below normal, a -21.95 $/MWh quantity effect combined with a -10.48 $/MWh stack shift as cheaper offers outweighed the cost of reduced availability. [1, 2]

The trapped surplus flag cleared at 00:40 as spot moved from $33.33 to $75.32/MWh. Net exports shifted from 808 to 756 MW and cheap rebid volume changed by -319 MW in the same five minutes. V::N_NIL_V2 ceased to bind in that interval while L_PEC_NIL remained binding, separating the change in export conditions from the continuing inflow. Across the night battery accounted for 97.9% of estimated marginal weight, with MREHA1 leading the separate station ranking. [1–3]

The difference between the two thresholds is clearest when the clocks are aligned. All three prices were below $85/MWh together in 78 intervals and below $80/MWh in 11. New South Wales cleared below $80/MWh in 3 of 60 trough intervals. Queensland and New South Wales recorded their largest changes together at 22:15, moving -22.61 and -25.31 $/MWh respectively. [1]

The Victorian stability equation V::N_NIL_V2 bound in precisely the intervals that met the trapped surplus test. Across the 44 intervals with trapped surplus, New South Wales averaged $37.35/MWh above Victoria, compared with $8.10 in the other 52. The screen itself requires a discount to a neighbour, so the difference between these spreads cannot isolate the price effect of relaxing a constraint. [1]

The EnergyConnect equation L_PEC_NIL bound in 96 Victorian intervals. Yet the test for forced inflow counted 96 intervals in Victoria and 0 in New South Wales. A single equation can cover multiple links, and its effect on each end depends on the direction of flow, the signed limit and the local price. [1]

Only $0.39/MWh separates the two unrounded New South Wales means, but the balance behind them reversed. On 8 December 2026 the cheaper stack absorbed an increase in the local generation requirement. On 19 December 2026 net imports were 581 MW higher and the saving came from buying less local generation against a dearer stack. Victoria’s cheapest block also shifted in time. The late evening average moved from $85.32 to $38.32/MWh, while the respective ramp averages were $62.52 and $66.83. [1, 2]

| Region | Forced intervals | Trapped intervals | Binding equations (intervals) |
| --- | --- | --- | --- |
| Queensland | 0 | 0 | None matched |
| New South Wales | 0 | 0 | L_PEC_NIL (96), V::N_NIL_V2 (44) |
| Victoria | 96 | 44 | L_PEC_NIL (96), V::N_NIL_V2 (44) |

## Methods, coverage and storage

Prices alone determine the regime, so 240 of 240 region-nights with all 96 observations enter the price comparison. The analysis of drivers and selection of reference curves also require complete unit and bid coverage, leaving 240 eligible observations. Averages omit missing measurements and unavailable estimates appear as n/a. [1, 2]

The final evening, 19 December 2026, runs through 06:00 on 20 December. Of 3 regional records, 0 have partial price or unit and bid coverage. The source inventory flags no gap in the last morning.

| 19 December | Prices | Unit and bid intervals | Setter intervals |
| --- | --- | --- | --- |
| New South Wales | 96 | 96 | 96 |
| Queensland | 96 | 96 | 96 |
| Victoria | 96 | 96 | 96 |

Complete interval coverage can still conceal gaps in unit identification. The matching process left 0 generating records without offers and used a transmission loss factor of one in 0 cases. A further check found 701,976 records with unresolved fuel. Units with unresolved fuel accounted for 0.000121% of overnight generation, measured from positive cleared megawatts and excluding loads and charging. [2]

Where a quantity exceeds the supply on a curve, the comparison carries forward the last available price. This affected 0 regional comparisons. Retained data occupy 91.27 MB. The combined resting footprint including this report and its evidence is 101.74 MB against the 3,000 MB ceiling. These decimal figures measure file sizes after processing and exclude temporary downloads.

## Night-by-night ledger

The ledger preserves partial nights so the interval counts can be checked against the full 96 before comparing regions. The leading indicator ranks departures in fundamentals, shifts in offers and time spent under network restrictions. Weak or closely matched signals receive a multi-factor label. Within Neutral only the Near-low observations receive a downward ranking, and the offline filters allow those nights to be read alongside the original Low group. [1–4]

## Sources and evidence

The evidence follows evening dates from 1 October to 19 December 2026. The regional observations and joint classifications support the counts, while the interval histories and offer curves allow each case to be checked against dispatch. Separate downloads cover price-setter validation, separation statistics and the source inventory, which includes hashes for 220 of 220 entries.

- [1] Australian Energy Market Operator (AEMO), 2026. NEMWEB monthly October and November archives and December daily feeds for spot prices, regional demand, scheduled flows and constraint equations.
- [2] AEMO, 2026. Effective daily energy offers, five-minute offer volumes, unit dispatch and registration histories, supplemented by the study station roster.
- [3] AEMO, October and November 2026. Official energy price-setter archives, paired with the study’s loss-adjusted offer reconstruction.
- [4] Overnight study, 2026. Regional comparisons, pooled condition counts and classification results using dispatch, offers and available half-hourly weather from local and Open-Meteo records.

[Download the evidence from the offline edition](index.html#evidence).
