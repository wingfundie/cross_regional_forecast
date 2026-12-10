# The conditions behind congestion

How regional fuel costs, offers and transfer conditions shape the cash earned by a quarterly settlement residue unit and its regional cap hedge.

Read each direction in five steps. Regional offers and residual demand establish the incentive to exchange. Releasing a specified bound in a dated dispatch case estimates the incremental transfer. Signed limits and headroom describe the feasible dispatch. Directional setters and shadow prices identify economic pressure. Joint five-minute prices and flows determine the cash available to each instrument. For a delivery quarter, compare coherent scenarios and apply the dated entitlement to each pool. [Directional evidence and replication results](../nem_congestion_drivers_and_attribution_v2/NEM_Congestion_Drivers_and_SRA_Attribution_v2.md).

Operating-day panel **1,178** · Replay checks passed **2/12** · Quarterly market panel **1,790** · Simulation length **7 days**

## Principal findings

- On 261 matched pairs of days, higher NSW evening residual demand coincided with an extra 30 MW flowing from Victoria to NSW and a $54.40/MWh wider evening spread. Forward unit income over the whole day fell by $11.55 on average. [1]
- On 121 matched days, VNI flow error averaged 238 MW for AEMO predispatch and 310 MW for the five-region analogue. Spread error averaged $20.55/MWh and $19.05/MWh respectively. The analogue had access to realised regional conditions. [2]
- Across 438 tranche-direction observations in 11 delivery quarters, the block model missed gross payout by $10,123 per unit on average. The preceding tranche price missed by $7,389. [3]
- NSW-only cap events earned 41.2% of Queensland-to-NSW residue and 11.2% of Victoria-to-NSW residue across 19 pre-loop quarters. [16]
- Across ten later quarters, the cap-difference hedge reduced mean absolute cash mismatch by A$3,588 per Queensland-to-NSW unit and increased it by A$3,143 per Victoria-to-NSW unit. [16]

## The interval that earns the residue

An SRA unit gives its holder a share of settlement residue in a specified direction and delivery quarter. When NSW demand rises, Victorian generation can supply some of the increase if offers, losses and the active network equations permit it. The Victorian and NSW reference prices can separate as additional transfer becomes more costly or a constraint binds. The cash attached to that separation depends on how much energy crosses during those same five minutes. [4]

Consider a lossless illustration. In one five-minute interval, 600 MW flows towards the higher-priced region across a $10/MWh spread. In the next interval the spread rises to $100/MWh and transfer falls to 60 MW. Each interval contributes $500, for a total of $1,000. Multiplying the average transfer of 330 MW by the average spread of $55/MWh over ten minutes gives $3,025. The averaging discards the coincidence of restricted volume and high prices. In the historical analysis the settlement ledger supplies the actual directional cash, including the applicable loss and allocation treatment. [3, 4]

## From regional conditions to an operating day

A hot NSW evening can increase demand for imports while low Victorian wind reduces what the source can supply. An interconnector can also run below its reported limit because the two regions have little reason to trade. Compare the five regional price paths, signed flows, loss component, tightest directional headroom and reported setters for the same intervals. The spread is destination RRP less source RRP. Regional operational demand already reflects rooftop PV.

Each matched historical day carries its own linked prices, flows and settlements across the NEM. Compare an edited NSW demand ramp with the original holding the other input paths and selected outage family fixed. A difference in matched outcomes is a historical association. Use the dispatch replay to isolate a permitted unit intervention in a dated interval.

The QNI operating or test configuration is a separate condition from southern grid and settlement eras. Apply it to any chosen interconnector to inspect cross-border effects. Any QNI configuration pools available states. Unknown identifies unavailable coverage, and Mixed identifies a change within the day. An exact configuration comparison requires a homogeneous observed state. A dated input carries its observed state when the catalogue contains it.

The daily form accepts 48 values for operational demand, available wind, available grid solar, available generation and capital-city air temperature in NSW, Queensland, South Australia, Tasmania and Victoria. It also accepts named generation or electrical-group conditions with measured coverage. Compare days in the requested network era within 45 calendar days of the delivery date. Within the supported history, the explorer groups similar observed flow and spread shapes and returns a real day from each recurring group. Frequency requires at least 20 qualifying days and, for a specified outage, five linked episodes.

For each five-minute interval, the loss component equals source price multiplied by the marginal loss factor less one, expressed as source price × (MLF − 1). The remaining spread can include several simultaneous network or scarcity effects. Inspect the reported setters and their effective equations before attributing it to a particular asset. Negative source prices can change the sign of the loss contribution.

| Configuration | Complete operating days |
| --- | --- |
| Pre-PEC · merchant Basslink | 1,034 |
| Pre-PEC · regulated Basslink | 91 |
| PEC commissioning · October settlement | 31 |
| PEC commissioning · loop settlement before Stage 2 tests | 3 |
| Stage 2 commissioning transition day | 1 |
| Stage 2 testing · loop settlement | 18 |
| Future PEC release · modelled sensitivity | 0 |

This date was selected retrospectively to illustrate two recurring network shapes among days with the same documented QNI state. The shares refer to the closest qualifying days.

| Observed shape | Representative day | Group members | Share of closest supported days |
| --- | --- | --- | --- |
| Typical matched day | 2025-01-30 | 16 | 66.7% |
| Alternative matched day | 2025-02-27 | 8 | 33.3% |

For the 2025-02-24 VNI input day, 82 other days met the seasonal, configuration and numerical conditions. The representative trajectory comes from 2025-01-30. Its largest absolute VIC to NSW spread occurred at 09:30 NEM time. The signed spread was AUD 114.92/MWh and signed transfer was -440 MW in the same half-hour. Its reported forward and reverse setters were Export N>>NIL_990_051 / import N>>NIL_060_051.

![VNI flow and spread across the matched operating shapes](figures/exhibit-01.png)

*VNI flow and spread across the matched operating shapes. Each point uses the same six five-minute observations. Positive flow follows the displayed link orientation. The chart preserves the sign of both outcomes.*

## What moves when conditions change across a border?

The high–low comparison pairs days without replacement within each network era, calendar quarter and weekday/weekend class. High and low days fall respectively in the top and bottom quartiles of a stated driver. Other regional conditions are matched on three-hour blocks. This limits variation in the observed controls while allowing generator commitment, offers or unmeasured network state to differ. Uncertainty bands resample high-side calendar weeks.

Across 261 matched day-pairs on VNI, destination evening residual demand in NSW averaged 3,009 MW higher in the high group. During 16:00–21:00 the signed VIC to NSW flow difference was 30.1 MW, and the destination-minus-source price difference moved by AUD 54.40/MWh. The paired 95% interval for this spread change was 9.23 to 97.06 AUD/MWh.

Across 257 matched day-pairs on QNI, source midday available wind and solar in NSW averaged 2,149 MW higher in the high group. During 10:00–15:00 the signed NSW to QLD flow difference was 298.9 MW, and the destination-minus-source price difference moved by AUD 29.10/MWh. The paired 95% interval for this spread change was 13.80 to 44.66 AUD/MWh.

Across 269 matched day-pairs on Heywood, third-region evening wind availability in NSW averaged 1,173 MW higher in the high group. During 16:00–21:00 the signed VIC to SA flow difference was -5.1 MW, and the destination-minus-source price difference moved by AUD 56.23/MWh. The paired 95% interval for this spread change was 7.48 to 124.48 AUD/MWh.

| Link | Driver | Region | Paired days | Change in flow (MW) | Change in spread ($/MWh) | Forward cash change ($/unit/day) | Cash-covered pairs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QNI | Destination evening residual demand | QLD | 261 | 161.2 | 45.98 | 260.08 | 261 |
| QNI | Source midday available wind and solar | NSW | 257 | 298.9 | 29.10 | 12.41 | 257 |
| QNI | Third-region evening wind availability | VIC | 267 | 382.5 | 133.34 | 80.79 | 267 |
| Directlink | Destination evening residual demand | QLD | 261 | 6.9 | 45.98 | 260.08 | 261 |
| Directlink | Source midday available wind and solar | NSW | 257 | 26.7 | 29.10 | 12.41 | 257 |
| Directlink | Third-region evening wind availability | VIC | 267 | 31.0 | 133.34 | 80.79 | 267 |
| VNI | Destination evening residual demand | NSW | 261 | 30.1 | 54.40 | -11.55 | 261 |
| VNI | Source midday available wind and solar | VIC | 258 | 317.9 | 20.45 | 303.54 | 258 |
| VNI | Third-region evening wind availability | SA | 269 | 441.8 | 42.61 | 294.94 | 269 |
| Heywood | Destination evening residual demand | SA | 257 | 362.0 | 184.51 | 561.52 | 257 |
| Heywood | Source midday available wind and solar | VIC | 258 | 41.1 | -31.98 | -75.34 | 258 |
| Heywood | Third-region evening wind availability | NSW | 269 | -5.1 | 56.23 | 121.24 | 269 |
| Murraylink | Destination evening residual demand | SA | 257 | 48.0 | 184.51 | 561.52 | 257 |
| Murraylink | Source midday available wind and solar | VIC | 258 | 24.7 | -31.98 | -75.34 | 258 |
| Murraylink | Third-region evening wind availability | NSW | 269 | 7.3 | 56.23 | 121.24 | 269 |
| Basslink | Destination evening residual demand | VIC | 262 | 352.5 | 111.89 | 81.72 | 17 |
| Basslink | Source midday available wind and solar | TAS | 264 | 13.5 | 14.74 | -10.64 | 16 |
| Basslink | Third-region evening wind availability | SA | 269 | -285.7 | -94.98 | -77.60 | 17 |
| PEC | Destination evening residual demand | SA | 0 | n/a | n/a | n/a | n/a |
| PEC | Source midday available wind and solar | NSW | 0 | n/a | n/a | n/a | n/a |
| PEC | Third-region evening wind availability | VIC | 0 | n/a | n/a | n/a | n/a |

![How VNI’s diurnal flow and spread differ on high and low NSW evening residual-demand days](figures/exhibit-02.png)

*How VNI’s diurnal flow and spread differ on high and low NSW evening residual-demand days. Means across 261 matched day-pairs. Shading marks 16:00–21:00 NEM time. The two curves describe groups of observed days.*

## Reading the seven physical interconnectors

The following chapters compare high and low operating days within the same grid era, calendar quarter and weekday class. For each driver, the other 24 regional paths enter the match in three-hour blocks. An evening contrast covers 16:00 to 21:00 NEM time and a midday contrast covers 10:00 to 15:00. The study requires at least 40 eligible days in a stratum and at least 25 MW between quartile thresholds, or 1°C for temperature. No pair means the effect is unestimated. [9]

Temperature is measured at the destination capital. Matching on regional demand removes part of the pathway through which heat affects the market, so the temperature row cannot estimate the total effect of a hot day. Available generation measures regional supply capability. It does not establish how much a specific unit offered at a competitive price. Wind and solar measure available grid-scale output. Operational demand already includes the effect of rooftop generation. Each row has its own matched sample. Adding rows would count overlapping conditions more than once. [9]

## QNI | NSW to QLD

QNI carries much of the observed change in transfer between NSW and Queensland. On evenings of high Queensland residual demand, northbound QNI flow averaged 161 MW more than in the matched low group. With higher NSW midday wind and solar availability, northbound flow averaged 299 MW more. The first comparison starts from Queensland’s requirement for imports; the second starts from supply available on the NSW side. Both can increase northbound transfer. [1]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 264 | 6.2 deg C | 335.0 | 128.97 | 60.08 to 211.34 |
| Destination operational demand | 16:00–21:00 | 266 | 1,141.4 MW | 56.4 | 47.85 | -42.17 to 124.52 |
| Source generation availability | 16:00–21:00 | 254 | 2,755.3 MW | 225.5 | 101.63 | 30.46 to 214.23 |
| Source wind availability | 10:00–15:00 | 267 | 1,247.3 MW | 177.9 | -6.67 | -30.58 to 10.64 |
| Source solar availability | 10:00–15:00 | 266 | 1,909.5 MW | 284.0 | 38.06 | 19.48 to 61.76 |

The individual supply contrasts separate volume from price. Higher NSW wind coincided with 178 MW more northbound flow and a slightly narrower spread. Higher NSW solar coincided with 284 MW more and a wider spread. Victorian evening wind also distinguished high-transfer days on QNI. That association can include Victorian supply moving into NSW and common weather patterns. The documented northern operating families and the actual five-minute setters provide a check on which route was available. [1, 9]

![QNI through the day · NSW to QLD](figures/exhibit-03.png)

*QNI through the day · NSW to QLD. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards QLD; positive spread means QLD is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median QNI transfer was 463 MW from QLD to NSW. At 19:00 it was 251 MW from QLD to NSW. The corresponding median QLD less NSW price spreads were -4.43 and 0.89 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![QNI on high and low NSW midday wind and solar days](figures/exhibit-04.png)

*QNI on high and low NSW midday wind and solar days. Means across 257 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was N-ARDM_8C, covering 10,901 half-hours across 21 episodes. The matched change in reported forward limit was -446.9 MW and the spread difference was -23.94 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, TUMUT3 (Hydro) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 6. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## Directlink | NSW to QLD

Directlink faces the same NSW and Queensland reference prices as QNI, but its transfer changes by a different amount. High Queensland evening residual demand coincided with 7 MW more northbound Directlink flow, alongside 161 MW more on QNI. Higher NSW midday renewable availability added 27 MW on Directlink, alongside 299 MW on QNI. Multiplying the common spread by an assumed fixed split between the two links would miss both responses. [1]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 264 | 6.2 deg C | 9.2 | 128.97 | 60.08 to 211.34 |
| Destination operational demand | 16:00–21:00 | 266 | 1,141.4 MW | 2.4 | 47.85 | -42.17 to 124.52 |
| Source generation availability | 16:00–21:00 | 254 | 2,755.3 MW | 13.2 | 101.63 | 30.46 to 214.23 |
| Source wind availability | 10:00–15:00 | 267 | 1,247.3 MW | 12.9 | -6.67 | -30.58 to 10.64 |
| Source solar availability | 10:00–15:00 | 266 | 1,909.5 MW | 20.9 | 38.06 | 19.48 to 61.76 |

The hotter Queensland evening group makes the distinction especially clear. The spread widened by about $129/MWh on both links. Directlink transferred 9 MW more northward and QNI transferred 335 MW more. Higher Victorian evening wind likewise coincided with a 31 MW increase on Directlink and 383 MW on QNI. The forward settlement amount is a single NSW-to-Queensland pool. Its repetition beside each physical link must be counted once when valuing a unit. [1, 9]

![Directlink through the day · NSW to QLD](figures/exhibit-05.png)

*Directlink through the day · NSW to QLD. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards QLD; positive spread means QLD is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median Directlink transfer was 12 MW from QLD to NSW. At 19:00 it was 14 MW from QLD to NSW. The corresponding median QLD less NSW price spreads were -4.43 and 0.89 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![Directlink on high and low NSW midday wind and solar days](figures/exhibit-06.png)

*Directlink on high and low NSW midday wind and solar days. Means across 257 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was Q-GBMU_835_836, covering 13,885 half-hours across 17 episodes. The matched change in reported forward limit was 1.1 MW and the spread difference was -0.04 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, TUMUT3 (Hydro) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 2. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## VNI | VIC to NSW

Victorian export availability and NSW import requirements leave different signatures on VNI. On days with higher Victorian evening generation availability, signed transfer towards NSW rose by 389 MW while the NSW premium narrowed by about $18/MWh. Higher NSW operational demand alone coincided with a wider premium and 47 MW less northbound flow. Operational demand and residual demand select different days because the latter subtracts available grid wind and solar. [1, 9]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 260 | 8.3 deg C | 145.6 | 93.48 | 55.58 to 129.08 |
| Destination operational demand | 16:00–21:00 | 264 | 2,472.8 MW | -47.3 | 60.33 | 21.38 to 110.25 |
| Source generation availability | 16:00–21:00 | 261 | 2,851.7 MW | 389.2 | -18.22 | -119.84 to 48.06 |
| Source wind availability | 10:00–15:00 | 267 | 2,783.2 MW | 332.7 | 17.30 | -30.40 to 55.77 |
| Source solar availability | 10:00–15:00 | 262 | 597.8 MW | -130.1 | 43.25 | 6.84 to 97.65 |

The renewable mix also matters. Higher Victorian midday wind coincided with 333 MW more northbound flow, whereas higher Victorian solar coincided with 130 MW less. Pooling wind and solar conceals that difference. Across the SA evening wind comparison, VNI carried 442 MW more northward. Victorian availability, SA conditions, NSW demand and the dated network equations all bear on whether the NSW premium can be earned on substantial transfer. [1, 9]

![VNI through the day · VIC to NSW](figures/exhibit-07.png)

*VNI through the day · VIC to NSW. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards NSW; positive spread means NSW is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median VNI transfer was 70 MW from NSW to VIC. At 19:00 it was 365 MW from VIC to NSW. The corresponding median NSW less VIC price spreads were 8.33 and 13.69 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![VNI on high and low SA evening wind days](figures/exhibit-08.png)

*VNI on high and low SA evening wind days. Means across 269 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was N-MNYS_5_WG_CLOSE, covering 9,345 half-hours across 15 episodes. The matched change in reported forward limit was -45.1 MW and the spread difference was -72.06 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, TUMUT3 (Hydro) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 3. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## Heywood | VIC to SA

The largest measured Heywood response to the three combined drivers came during SA evening residual demand. With a 1,563 MW difference between high and low groups, westbound flow rose 362 MW and the SA premium rose $184.51/MWh. Forward pool income averaged $562 more per unit over the full day. These are means across 257 pairs and the payout covers the entire Victoria-to-SA settlement direction. [1]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 259 | 7.9 deg C | 126.9 | 84.48 | -11.18 to 202.35 |
| Destination operational demand | 16:00–21:00 | 261 | 661.3 MW | 82.9 | 131.24 | 58.89 to 216.48 |
| Source generation availability | 16:00–21:00 | 261 | 2,851.7 MW | -10.0 | -28.17 | -81.75 to 20.53 |
| Source wind availability | 10:00–15:00 | 267 | 2,783.2 MW | 4.9 | -30.89 | -80.92 to 5.12 |
| Source solar availability | 10:00–15:00 | 262 | 597.8 MW | 119.6 | 14.75 | -19.09 to 69.10 |

More available Victorian generation alone did little to raise evening westbound flow. The signed change was minus 10 MW. At midday, higher Victorian solar coincided with 120 MW more westbound flow, while higher Victorian wind coincided with only 5 MW more. On higher NSW evening wind days the SA premium widened despite a small decline in Heywood flow. Price separation provides limited evidence about Heywood utilisation without the simultaneous Victorian and NSW supply conditions. [1, 9]

![Heywood through the day · VIC to SA](figures/exhibit-09.png)

*Heywood through the day · VIC to SA. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards SA; positive spread means SA is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median Heywood transfer was 100 MW from SA to VIC. At 19:00 it was 80 MW from VIC to SA. The corresponding median SA less VIC price spreads were 0.03 and 3.06 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![Heywood on high and low SA evening residual demand days](figures/exhibit-10.png)

*Heywood on high and low SA evening residual demand days. Means across 257 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was S-SECB6611_10, covering 7,861 half-hours across 38 episodes. The matched change in reported forward limit was 0.6 MW and the spread difference was -9.14 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, KESSB1 (BESS) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 5. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## Murraylink | VIC to SA

Murraylink provides a second physical observation of the Victoria to SA border. Higher SA evening residual demand coincided with 48 MW more westbound Murraylink flow against 362 MW more on Heywood. For SA operational demand alone the links even moved in different directions, with Murraylink down about 5 MW and Heywood up 83 MW. The same two regional prices can accompany materially different dispatch decisions on parallel routes. [1, 9]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 259 | 7.9 deg C | 15.6 | 84.48 | -11.18 to 202.35 |
| Destination operational demand | 16:00–21:00 | 261 | 661.3 MW | -4.7 | 131.24 | 58.89 to 216.48 |
| Source generation availability | 16:00–21:00 | 261 | 2,851.7 MW | -7.6 | -28.17 | -81.75 to 20.53 |
| Source wind availability | 10:00–15:00 | 267 | 2,783.2 MW | 8.3 | -30.89 | -80.92 to 5.12 |
| Source solar availability | 10:00–15:00 | 262 | 597.8 MW | 64.5 | 14.75 | -19.09 to 69.10 |

Murraylink’s midday change was larger in the Victorian solar comparison than in the wind comparison, at 64 MW and 8 MW respectively. Higher evening wind in NSW coincided with a modest 7 MW rise on Murraylink while Heywood moved slightly eastward. A unit holder receives the published share of pooled directional cash. Inferring an additional Murraylink entitlement from its distinct utilisation would overstate exposure. [1, 9]

![Murraylink through the day · VIC to SA](figures/exhibit-11.png)

*Murraylink through the day · VIC to SA. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards SA; positive spread means SA is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median Murraylink transfer was 134 MW from VIC to SA. At 19:00 it was 26 MW from VIC to SA. The corresponding median SA less VIC price spreads were 0.03 and 3.06 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![Murraylink on high and low SA evening residual demand days](figures/exhibit-12.png)

*Murraylink on high and low SA evening residual demand days. Means across 257 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was N-CTMN_4_WG_CLOSE, covering 7,268 half-hours across 12 episodes. The matched change in reported forward limit was -1.9 MW and the spread difference was -7.83 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, LIMOSF11 (Solar) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 3. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## Basslink | TAS to VIC

Basslink links Tasmanian supply to the Victorian market. High Victorian evening residual demand coincided with 352 MW more flow towards Victoria and a $111.89/MWh wider Victorian premium. Higher SA wind produced the opposite association, with 286 MW less northbound flow and a roughly $95/MWh narrower premium. Mainland supply conditions can therefore distinguish Tasmanian export days even at the same season and southern grid configuration. [1]

| Driver (high less low) | Window | Pairs | Driver change | Flow change (MW) | Spread change ($/MWh) | 95% range for spread ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Destination temperature | 16:00–21:00 | 263 | 9.4 deg C | 31.9 | -35.46 | -96.26 to 7.95 |
| Destination operational demand | 16:00–21:00 | 265 | 1,840.0 MW | 219.4 | 71.92 | 39.26 to 118.76 |
| Source generation availability | 16:00–21:00 | 273 | 446.7 MW | -48.8 | 28.59 | 4.54 to 66.45 |
| Source wind availability | 10:00–15:00 | 268 | 283.7 MW | 17.0 | 15.62 | 2.20 to 32.85 |
| Source solar availability | 10:00–15:00 | 0 | n/a | n/a | n/a | n/a |

Available Tasmanian generation includes resources whose dispatch depends on offers and the value of stored energy. Higher aggregate availability coincided with 49 MW less northbound evening flow. The study cannot infer hydro release decisions from that association. The Tasmanian grid-solar comparison yielded no eligible pairs. Regulation also changes the meaning of cash observations. Only 17 of the 262 residual-demand pairs had matched forward settlement cash, so applying that cash difference to the merchant years would extend it beyond its evidence. [1, 9]

![Basslink through the day · TAS to VIC](figures/exhibit-13.png)

*Basslink through the day · TAS to VIC. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards VIC; positive spread means VIC is dearer. 1178 complete days, 2023-09-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median Basslink transfer was 375 MW from VIC to TAS. At 19:00 it was 26 MW from TAS to VIC. The corresponding median VIC less TAS price spreads were -45.63 and 6.83 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![Basslink on high and low VIC evening residual demand days](figures/exhibit-14.png)

*Basslink on high and low VIC evening residual demand days. Means across 262 matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day.*

The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was S-TBSE, covering 8,561 half-hours across 48 episodes. The matched change in reported forward limit was 0.0 MW and the spread difference was -22.80 AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]

At unit level, MREHA3 (BESS) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was 1. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]

## PEC | NSW to SA

Project EnergyConnect introduces a third path around NSW, Victoria and SA. NSW midday renewable availability can alter the incentive for westbound transfer, SA evening residual demand can draw on imports, and Victorian generation can change how the loop carries both. Commissioning limits changed over the 53 observed days. None of the eight driver comparisons produced eligible within-era pairs, including temperature and NSW generation availability. No empirical sensitivity per MW or degree can be inferred here. [1, 9]

| Operating window | Dates | Days | Median flow (MW) | Median SA less NSW ($/MWh) | Eastbound half-hours (%) |
| --- | --- | --- | --- | --- | --- |
| Midday | 2026-10-01 to 2026-10-31 | 31 | 15.3 | -93.12 | 26.8 |
| Evening | 2026-10-01 to 2026-10-31 | 31 | -55.6 | -14.40 | 68.1 |
| Midday | 2026-11-01 to 2026-11-03 | 3 | 0.0 | -106.60 | 0.0 |
| Evening | 2026-11-01 to 2026-11-03 | 3 | -73.2 | -17.71 | 76.7 |
| Midday | 2026-11-04 to 2026-11-04 | 1 | 28.0 | -153.73 | 20.0 |
| Evening | 2026-11-04 to 2026-11-04 | 1 | -254.9 | -96.37 | 90.0 |
| Midday | 2026-11-05 to 2026-11-22 | 18 | 231.8 | -71.89 | 12.2 |
| Evening | 2026-11-05 to 2026-11-22 | 18 | -79.8 | -10.62 | 55.6 |

The observed clock profile still distinguishes operating states. In October, median midday NSW-to-SA flow was 15 MW and median evening flow was 56 MW in the reverse direction. Across the 18 testing days from 5 to 22 November, the corresponding medians were 232 MW westbound and 80 MW eastbound. These samples differ in dates, weather and commissioning state. Their difference cannot isolate a release of transfer capability. October settled income and the November loop-rule sensitivity retain separate accounting treatments. [5, 10]

![PEC through the day · NSW to SA](figures/exhibit-15.png)

*PEC through the day · NSW to SA. The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards SA; positive spread means SA is dearer. 53 complete days, 2026-10-01 to 2026-11-22. The bands describe history and pool the observed grid states.*

At the half-hour ending 12:00, median PEC transfer was 48 MW from NSW to SA. At 19:00 it was 103 MW from SA to NSW. The corresponding median SA less NSW price spreads were -90.33 and -5.02 AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.

![EnergyConnect across two commissioning periods](figures/exhibit-16.png)

*EnergyConnect across two commissioning periods. Clock medians for 1–31 October and 5–22 November 2026. Weather, offers and network state also changed between periods.*

## Two ways the same Victorian border can clear

The operating assumptions for 24 February 2025 admitted 82 historical matches. Of the 24 closest days, 16 formed the first group and eight the second. The table compares their representative days at identical clock times. Comparing the hours directly distinguishes a change in direction from a change in the timing of price separation. The example was selected after examining the historical groups. [7]

| Representative day | Interval ending (UTC+10) | VIC price ($/MWh) | NSW price ($/MWh) | NSW less VIC ($/MWh) | VIC to NSW flow (MW) |
| --- | --- | --- | --- | --- | --- |
| 2025-01-30 | 07:30 | 42.58 | 51.92 | 9.34 | 287 |
| 2025-02-27 | 07:30 | 200.83 | 63.85 | -136.98 | -453 |
| 2025-01-30 | 09:30 | -39.53 | 75.38 | 114.92 | -440 |
| 2025-02-27 | 09:30 | 50.91 | 40.95 | -9.96 | -519 |

At their respective peak absolute spreads, both representative days had southbound flow. The higher-priced region nevertheless changed sides between the two peaks. A signed half-hour flow and a signed half-hour spread are useful diagnostics, but the pair alone cannot identify a binding equation or establish which directional pool received cash. For that attribution, inspect the six native dispatch intervals, their setters and their settlement entries. [7]

The matched driver comparisons separate two commercially different Victorian export conditions. Higher NSW evening residual demand coincided with a wider evening spread and little extra transfer. Higher Victorian midday wind and solar availability coincided with about 318 MW more northbound transfer and $304 more forward cash per unit across the day. The estimated midday spread change was $20.45/MWh, with a paired 95% range from minus $38.78 to plus $58.89/MWh. In the second comparison the price response is uncertain even though the observed volume difference is large. Neither comparison holds offers and commitment fixed. [1]

## The seasonal cost of getting the border wrong

A seasonal average can hide a change in which quantity is hardest to estimate. The table uses held-out VNI days and gives each day equal weight. The date bounds span the available observations for each season. Some seasons contain parts of two calendar years. [6]

| Australian season | Days | First evaluated | Last evaluated | Spread error ($/MWh) | Flow error (MW) | 80% spread coverage (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Autumn | 96 | 2025-05-28 | 2026-05-31 | 21.12 | 318 | 82.5 |
| Winter | 122 | 2025-06-01 | 2026-06-30 | 25.95 | 326 | 87.2 |
| Spring | 91 | 2025-09-01 | 2025-11-30 | 37.43 | 348 | 72.2 |
| Summer | 90 | 2025-12-01 | 2026-02-28 | 40.61 | 308 | 88.1 |

Summer had the largest spread error at $40.61/MWh, against $21.12/MWh in Autumn. Spring had the largest flow error at 348 MW, against 308 MW in Summer. The ranking depends on whether the decision requires the regional price difference or the volume available to earn it. The unequal counts and limited number of seasons prevent attributing the ranking to temperature alone. [6]

## How well do regional conditions explain later days?

Evaluate an operating day against earlier eligible history. The seasonal clock profile establishes how much the delivery period alone explains. A condition match earns its place when it improves on that reference on identical days, especially during separation or scarce supply. Accuracy on an ordinary afternoon carries little information about whether NSW can import through a high-price event.

The daily panel covers 2023-09-01 through 2026-11-22. The primary scorecard covers 579 later evaluation days from 2024-11-29 to 2026-06-30. It compares a seasonal clock reference, both border regions, all five regions and the five-region model with outage-set overlap. Candidate counts, interval adjustments and scarcity thresholds are fitted before evaluation. Boundary-crossing outage episodes are purged. The table scores pointwise summaries of each donor set. The explorer displays complete representative trajectories. The later-era transfer test is reported separately.

| Physical link | Method | Days | Spread MAE ($/MWh) | Flow MAE (MW) | Flow MAE in high spreads (MW) | 80% spread coverage (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Basslink | border | 489 | 37.32 | 242.1 | 165.6 | 81.5 |
| Basslink | clock | 489 | 40.97 | 242.4 | 190.2 | 81.4 |
| Basslink | network | 489 | 37.95 | 247.6 | 169.4 | 81.9 |
| Basslink | network outages | 489 | 38.45 | 241.1 | 172.4 | 81.7 |
| Directlink | border | 579 | 28.64 | 38.7 | 67.2 | 80.7 |
| Directlink | clock | 579 | 29.49 | 38.3 | 67.6 | 83.1 |
| Directlink | network | 579 | 29.16 | 37.7 | 66.9 | 80.6 |
| Directlink | network outages | 579 | 29.27 | 37.7 | 66.9 | 80.5 |
| Heywood | border | 489 | 35.65 | 209.7 | 239.0 | 81.2 |
| Heywood | clock | 489 | 36.62 | 256.7 | 306.7 | 81.7 |
| Heywood | network | 489 | 36.08 | 220.4 | 249.1 | 81.9 |
| Heywood | network outages | 489 | 36.08 | 223.7 | 252.8 | 82.1 |
| Murraylink | border | 489 | 35.55 | 59.6 | 79.8 | 81.8 |
| Murraylink | clock | 489 | 36.62 | 67.1 | 86.9 | 82.7 |
| Murraylink | network | 489 | 36.08 | 61.6 | 82.3 | 82.4 |
| Murraylink | network outages | 489 | 36.15 | 63.0 | 79.6 | 81.8 |
| QNI | border | 489 | 29.85 | 307.3 | 316.9 | 81.0 |
| QNI | clock | 489 | 30.74 | 348.9 | 393.8 | 83.5 |
| QNI | network | 489 | 30.53 | 327.7 | 328.2 | 80.1 |
| QNI | network outages | 489 | 30.50 | 330.6 | 334.4 | 80.1 |
| VNI | border | 399 | 31.83 | 316.1 | 325.8 | 81.2 |
| VNI | clock | 399 | 35.42 | 395.3 | 369.3 | 81.9 |
| VNI | network | 399 | 30.71 | 325.1 | 324.1 | 82.9 |
| VNI | network outages | 399 | 31.84 | 336.3 | 334.7 | 83.0 |

The paired week-block bootstrap measures the change in spread MAE when all five regions enter the match. A negative number favours the full network. The interval lies wholly below zero for VNI. The interval lies wholly above zero for Directlink, Heywood, Murraylink, QNI.

| Physical link | Paired days | Network less border MAE ($/MWh) | 95% paired interval ($/MWh) |
| --- | --- | --- | --- |
| Basslink | 489 | 0.63 | -0.07 to 1.37 |
| Directlink | 579 | 0.51 | 0.06 to 1.01 |
| Heywood | 489 | 0.43 | 0.04 to 0.78 |
| Murraylink | 489 | 0.53 | 0.28 to 0.76 |
| QNI | 489 | 0.68 | 0.20 to 1.14 |
| VNI | 399 | -1.11 | -1.95 to -0.33 |

The commissioning-era check compares same-grid and older-grid donors on later dates where both are available. The test explicitly measures whether borrowing an old physical configuration changes the answer. The table focuses on VNI and PEC; the complete transfer scorecard covers the other links and directional limits.

| Link | Configuration | Donor pool | Days | Flow MAE (MW) | Spread MAE ($/MWh) |
| --- | --- | --- | --- | --- | --- |
| PEC | Stage 2 testing · loop settlement | older grid | 13 | 193.6 | 46.77 |
| PEC | Stage 2 testing · loop settlement | same grid | 13 | 149.8 | 49.81 |
| VNI | PEC commissioning · October settlement | older grid | 26 | 253.6 | 79.38 |
| VNI | PEC commissioning · October settlement | same grid | 26 | 283.1 | 77.31 |
| VNI | Stage 2 testing · loop settlement | older grid | 13 | 332.9 | 38.19 |
| VNI | Stage 2 testing · loop settlement | same grid | 13 | 307.8 | 41.72 |
| VNI | Pre-PEC · regulated Basslink | older grid | 71 | 308.0 | 20.73 |
| VNI | Pre-PEC · regulated Basslink | same grid | 71 | 294.3 | 24.11 |

Future realised regional conditions enter this experiment as analyst inputs. A forecast made before delivery needs the contemporaneously issued input and its actual receipt time. The earlier six-link conditional study recorded zero complete historically receipt-verified rows. The results here describe retrospective conditional performance.

## How do day shapes compare with persistence and AEMO predispatch?

The model gets the stated day’s realised fundamentals. The persistence reference repeats yesterday’s observed flow and price spread at the same 48 half-hour endings. The AEMO reference comes from the latest complete eligible predispatch run before midnight NEM time, identified by its original data-file creation time plus a one-minute publication proxy. One run supplies all regional prices and link flows. The last previous-day settlement interval also ends at midnight. Neither benchmark has measured historical receipt evidence.

An evaluation day contributes only when the compared series cover the same delivery intervals, 00:30 through 24:00. Flow and spread errors are scored against the same native five-minute observations aggregated to half-hours. The wider persistence sample and the smaller three-way sample answer different questions. A skill advantage for the conditional model measures the value of knowing the operating conditions as well as its modelling method.

The archive search covered 579 distinct evaluation days and 2,934 link-days. It returned a complete matching AEMO run for 121 days. The search found no earlier retained run on 458 dates. The vintage audit lists each issue time, archive member, sequence and source hash.

Across the full prior-day comparison, the five-region model reduces spread MAE on 6 of 6 links. It reduces signed-flow MAE on Heywood, Murraylink, VNI. The physical and price outcomes therefore warrant separate model choices.

| Link | Matching days | First day | Last day | Flow MAE · model / prior day (MW) | Spread MAE · model / prior day ($/MWh) |
| --- | --- | --- | --- | --- | --- |
| Basslink | 489 | 2025-02-27 | 2026-06-30 | 247.6 / 106.6 | 37.95 / 42.05 |
| Directlink | 579 | 2024-11-29 | 2026-06-30 | 37.7 / 37.6 | 29.16 / 44.43 |
| Heywood | 489 | 2025-02-27 | 2026-06-30 | 220.4 / 279.2 | 36.08 / 59.17 |
| Murraylink | 489 | 2025-02-27 | 2026-06-30 | 61.6 / 72.2 | 36.08 / 59.17 |
| QNI | 489 | 2024-11-29 | 2026-06-30 | 327.7 / 310.6 | 30.53 / 46.82 |
| VNI | 399 | 2025-05-28 | 2026-06-30 | 325.1 / 424.7 | 30.71 / 45.52 |

Across the 6 eligible physical links, the five-region model achieved lower flow MAE than AEMO on 0 and lower spread MAE on 5. Parallel assets on the same border share the regional spread outcome. The count of links is descriptive and does not represent independent statistical tests.

| Link | Three-way dates | Days / half-hours | Flow MAE · model / prior day / AEMO (MW) | Spread MAE · model / prior day / AEMO ($/MWh) |
| --- | --- | --- | --- | --- |
| Basslink | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 298.0 / 73.1 / 44.0 | 32.22 / 33.08 / 18.94 |
| Directlink | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 42.3 / 41.1 / 30.5 | 12.65 / 15.04 / 19.16 |
| Heywood | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 221.4 / 254.7 / 149.0 | 31.71 / 49.20 / 32.74 |
| Murraylink | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 60.3 / 67.6 / 39.5 | 31.71 / 49.20 / 32.74 |
| QNI | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 301.4 / 250.3 / 148.1 | 13.39 / 15.04 / 19.16 |
| VNI | 2026-03-02 to 2026-06-30 | 121 / 5,808 | 309.5 / 366.3 / 238.1 | 19.05 / 26.35 / 20.55 |

![Which method had the smaller flow and spread errors?](figures/exhibit-17.png)

*Which method had the smaller flow and spread errors?. 121 matched delivery days · 2 March to 30 June 2026. Shorter bars indicate smaller mean absolute error. The analogue conditions on realised regional inputs.*

On 121 common VNI days, the five-region model had 309.5 MW flow MAE against 238.1 MW for AEMO and 366.3 MW for persistence. Its spread error was AUD 19.05/MWh, compared with AUD 20.55/MWh for the same predispatch runs. These are matched historical delivery dates. Archived run availability limits seasonal generalisation.

## Does a QNI operating state transfer across southern grid changes?

The northern-state register spans 2023-09-01 through 2026-11-22. Among 1,179 calendar days, 366 have unknown coverage and 39 change configuration within the day. Exact-state comparisons require a homogeneous observed configuration. The state identifies the active test or operating equations in each direction. The MW number in a test name describes the control; actual transfer and AEMO’s reported dispatch limit can both differ.

QNI northbound and southbound controls can operate together. Treat the combined state as one observation when pairing donors across southern grid changes. The register uses retained invocation records and covered native intervals. An eq_ entry identifies an observed equation without complete dated evidence for its named set and coefficients. A zero marginal value can occur while an equation is active, so economic binding and activation carry separate meanings.

| QNI operating state | Coverage class | First recorded day | Last recorded day | Days |
| --- | --- | --- | --- | --- |
| Northern operating coverage unavailable | unknown | 2023-09-01 | 2024-08-31 | 366 |
| North I-NQ_950_TEST / South I-QN_1400_TEST | active_equation_census, invocation_register | 2025-10-03 | 2026-11-22 | 350 |
| North I-NQ_850_TEST / South I-QN_1400_TEST | active_equation_census | 2024-09-01 | 2025-04-28 | 239 |
| South I-QN_1400_TEST | active_equation_census | 2025-04-30 | 2025-10-01 | 155 |
| Multiple northern operating configurations within the day | active_equation_census, invocation_register | 2024-11-28 | 2026-11-14 | 39 |
| North I-NQ_630 / North I-NQ_950_TEST / South I-QN_1400_TEST / South I-QN_590 | active_equation_census | 2026-05-13 | 2026-06-26 | 28 |
| North I-NQ_950_TEST / South I-QN_1400_TEST / South I-QN_550 | active_equation_census | 2026-04-30 | 2026-05-01 | 2 |

From 2026-10-01 to 2026-11-22, 53 of 53 days have complete native dispatch-equation coverage. On 38 of these calendar days the homogeneous signature was I-NQ_950_TEST+I-QN_1400_TEST. On 15 days the QNI state changed within the day. This distinction survives even when the southern link is in a single commissioning phase.

An older grid can have many seasonal donors yet very few days with the requested QNI controls. The eligibility counts below start from complete five-region days, require earlier observations within the seasonal window and count target dates with five donors in each specified class. The source-day screen is shared by QNI and Directlink. The subsequent evaluation also removes shared outage episodes for each physical link.

| Southern configuration | Target dates | First target | Last target | ≥5 older-grid donors, any QNI | ≥5 older-grid donors, same QNI | ≥5 in both grids, same QNI |
| --- | --- | --- | --- | --- | --- | --- |
| Pre-PEC · regulated Basslink | 91 | 2026-07-01 | 2026-09-30 | 91 | 57 | 52 |
| PEC commissioning · October settlement | 31 | 2026-10-01 | 2026-10-31 | 31 | 24 | 19 |
| PEC commissioning · loop settlement before Stage 2 tests | 3 | 2026-11-01 | 2026-11-03 | 3 | 2 | 0 |
| Stage 2 commissioning transition day | 1 | 2026-11-04 | 2026-11-04 | 1 | 0 | 0 |
| Stage 2 testing · loop settlement | 18 | 2026-11-05 | 2026-11-22 | 18 | 12 | 7 |

Starting 1 July 2026, each QNI or Directlink target day must have at least five earlier donors in its own southern grid and at least five from earlier southern grids, all with the same known northern state. The evaluation day and shared outage episodes are excluded. All three methods then predict the same eligible days. Differences between same-grid methods measure the effect of requiring the northern state. Differences between same-north methods measure the cost or benefit of borrowing an earlier southern grid.

| Physical link | Southern configuration | Donor method | First evaluated | Last evaluated | Target days | Flow MAE (MW) | Spread MAE ($/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Directlink | PEC commissioning · October settlement | older grid same north | 2026-10-06 | 2026-10-31 | 19 | 21.3 | 15.32 |
| Directlink | PEC commissioning · October settlement | same grid any north | 2026-10-06 | 2026-10-31 | 19 | 20.2 | 19.03 |
| Directlink | PEC commissioning · October settlement | same grid same north | 2026-10-06 | 2026-10-31 | 19 | 21.0 | 19.38 |
| Directlink | Stage 2 testing · loop settlement | older grid same north | 2026-11-16 | 2026-11-22 | 7 | 24.1 | 19.21 |
| Directlink | Stage 2 testing · loop settlement | same grid any north | 2026-11-16 | 2026-11-22 | 7 | 23.2 | 15.71 |
| Directlink | Stage 2 testing · loop settlement | same grid same north | 2026-11-16 | 2026-11-22 | 7 | 27.7 | 16.09 |
| Directlink | Pre-PEC · regulated Basslink | older grid same north | 2026-07-21 | 2026-09-29 | 40 | 48.0 | 11.90 |
| Directlink | Pre-PEC · regulated Basslink | same grid any north | 2026-07-21 | 2026-09-29 | 40 | 29.3 | 10.92 |
| Directlink | Pre-PEC · regulated Basslink | same grid same north | 2026-07-21 | 2026-09-29 | 40 | 29.3 | 10.94 |
| QNI | PEC commissioning · October settlement | older grid same north | 2026-10-06 | 2026-10-31 | 19 | 334.7 | 15.32 |
| QNI | PEC commissioning · October settlement | same grid any north | 2026-10-06 | 2026-10-31 | 19 | 322.6 | 19.03 |
| QNI | PEC commissioning · October settlement | same grid same north | 2026-10-06 | 2026-10-31 | 19 | 342.6 | 19.38 |
| QNI | Stage 2 testing · loop settlement | older grid same north | 2026-11-16 | 2026-11-22 | 7 | 339.8 | 19.21 |
| QNI | Stage 2 testing · loop settlement | same grid any north | 2026-11-16 | 2026-11-22 | 7 | 272.3 | 15.71 |
| QNI | Stage 2 testing · loop settlement | same grid same north | 2026-11-16 | 2026-11-22 | 7 | 263.0 | 16.09 |
| QNI | Pre-PEC · regulated Basslink | older grid same north | 2026-07-21 | 2026-09-29 | 40 | 390.0 | 11.90 |
| QNI | Pre-PEC · regulated Basslink | same grid any north | 2026-07-21 | 2026-09-29 | 40 | 287.2 | 10.90 |
| QNI | Pre-PEC · regulated Basslink | same grid same north | 2026-07-21 | 2026-09-29 | 40 | 288.3 | 10.88 |

The largest paired QNI sample covers 40 target days in Pre-PEC · regulated Basslink. Flow MAE was 287.2 MW with any northern state and 288.3 MW when matching both configurations. Holding the northern state fixed while borrowing an earlier southern grid produced 390.0 MW flow MAE and AUD 11.90/MWh spread MAE, against AUD 10.88/MWh on the same grid. Eligibility conditions restrict this result to dates with historical support on both sides of the change.

## What changes when a unit becomes unavailable?

The historical replay varies generator availability, fixed dispatch or storage energy at a single five-minute interval. The solver holds the historical network case and bids as specified, recomputes feasible transfers and estimates changes in regional prices. Check its unedited case against observed prices and free-flow links before interpreting an intervention. A hypothetical NSW–SA allowance tests transfer sensitivity under the selected equations.

Each solve uses the case energy offers, unit ramps, signed network equations and regional balances. Conventional units providing contingency reserve retain their awarded reserve inside the offer enablement envelope. Units with regulation awards, FCAS-enabled batteries, fast-start units, legacy loads and merchant Basslink are held at cleared output. Residual demand is reconstructed at the observed operating point and network slack uses observed LHS and RHS. Results condition on these realised quantities. Regulated link losses follow the case piecewise-linear curves. Storage controls cover one five-minute interval with constant output. Hypothetical PEC adds a lossless transfer path to the historical topology with the historical constraints held fixed. Its bounds are scenario assumptions. The solves estimate conditional dispatch and price responses and cannot recover a future secure network or a quarterly SRA cashflow.

| Five-minute interval ending | Active equations | Maximum price error ($/MWh) | Maximum free-flow error (MW) | Baseline gate |
| --- | --- | --- | --- | --- |
| 2026-02-01T04:05:00+10:00 | 785 | 2.87 | 0.01 | Passed |
| 2026-02-01T04:35:00+10:00 | 761 | 83.57 | 0.00 | Failed |
| 2026-02-01T05:05:00+10:00 | 758 | 82.04 | 0.00 | Failed |
| 2026-02-01T05:35:00+10:00 | 796 | 80.04 | 0.00 | Failed |
| 2026-02-15T12:05:00+10:00 | 847 | 4.69 | 0.01 | Passed |
| 2026-02-15T12:35:00+10:00 | 846 | 89.07 | 0.00 | Failed |
| 2026-02-15T13:05:00+10:00 | 836 | 90.68 | 0.01 | Failed |
| 2026-02-15T13:35:00+10:00 | 845 | 90.69 | 0.01 | Failed |
| 2026-02-19T10:05:00+10:00 | 868 | 45.18 | 0.00 | Failed |
| 2026-02-19T10:35:00+10:00 | 855 | 45.18 | 0.02 | Failed |
| 2026-02-19T11:05:00+10:00 | 857 | 45.18 | 0.51 | Failed |
| 2026-02-19T11:35:00+10:00 | 843 | 45.18 | 3.24 | Failed |

Among the gate-passing unit interventions, the largest absolute change on a single link occurred for PAREPW1 availability to 172.377 MW at 2026-02-01T04:05:00+10:00. The table gives the same solved change across every reported link. This comparison selects the example after observing its result.

| Interconnector | Scenario flow (MW) | Change from replayed base (MW) |
| --- | --- | --- |
| N-Q-MNSP1 | -0.00 | 0.00 |
| NSW1-QLD1 | -62.05 | -7.35 |
| T-V-MNSP1 | -60.00 | 0.00 |
| V-S-MNSP1 | 6.11 | 51.10 |
| V-SA | -17.00 | -26.54 |
| VIC1-NSW1 | 945.45 | -18.56 |

## When do directional residues accrue?

Trading direction and clock time change which intervals carry settlement dollars. The historical v3 ledger groups gross directional residues into three operating blocks. Their durations differ, so dollar shares describe contributions to the pool. Dollars per exposed hour would answer a separate question.

![Gross historical residue share by operating block and SRA direction](figures/exhibit-18.png)

*Gross historical residue share by operating block and SRA direction. Source: retained interregional valuation v3 diurnal ledger. Shares are calculated within each settlement direction.*

| Direction | Solar midday (%) | Evening ramp (%) | Overnight and shoulder (%) |
| --- | --- | --- | --- |
| VICNSW | 18.3 | 26.2 | 55.6 |
| NSWVIC | 56.8 | 12.8 | 30.3 |
| NSWQLD | 19.4 | 57.2 | 23.4 |
| QLDNSW | 41.7 | 38.4 | 19.9 |
| VICSA | 13.8 | 42.6 | 43.7 |
| SAVIC | 58.8 | 23.7 | 17.4 |

## What the physical view changes per SRA unit

The settlement sample contains 1,790 complete days between 2021-10-01 and 2026-08-30. Reweighting coherent seven-day blocks changes the frequency of joint price, flow and scarcity outcomes. The paths preserve the observed relationship between flow and spread during expensive intervals. The applicable directional pool and unit proportion convert these outcomes into gross dollars per unit.

QNI and Directlink contribute to a shared NSW–Queensland settlement direction. Heywood and Murraylink do the same for Victoria–South Australia. A loss-adjusted price spread can coexist with tight headroom, reversed flow or scarcity at both ends. Settle the native five-minute observations before adding up dollars across the day and quarter.

The examples below compare the chosen view with neutral weights on exactly its available history. A view that requires a measured driver can have fewer source seasons than unconditional climatology. The same-support column isolates reweighting from that change in history.

| Quarter | Direction | Operating view | Source days | Neutral on same support ($/unit) | Scenario mean ($/unit) | P10–P90 ($/unit) |
| --- | --- | --- | --- | --- | --- | --- |
| 2026Q2 | VICNSW | Seasonal history | 364 | 31,522 | 31,522 | 20,625 – 44,317 |
| 2026Q2 | QLDNSW | Seasonal history | 364 | 49,445 | 49,445 | 21,845 – 83,772 |
| 2026Q2 | VICNSW | High NSW residual demand | 182 | 13,126 | 12,645 | 9,552 – 15,847 |
| 2026Q2 | QLDNSW | High NSW residual demand | 182 | 80,185 | 90,762 | 47,601 – 143,655 |
| 2026Q2 | VICNSW | Low QLD availability | 182 | 13,126 | 13,210 | 9,568 – 16,749 |
| 2026Q2 | QLDNSW | Low QLD availability | 182 | 80,185 | 61,160 | 24,244 – 120,938 |
| 2026Q4 | QLDNSW | Seasonal history | 460 | 20,905 | 20,905 | 9,296 – 37,949 |
| 2026Q4 | QLDNSW | High NSW residual demand | 276 | 30,518 | 52,224 | 26,366 – 80,957 |
| 2026Q4 | QLDNSW | Low QLD availability | 276 | 30,518 | 25,324 | 12,110 – 41,923 |
| 2026Q4 | QLDNSW | Hot VNI corridor | 184 | 38,028 | 59,383 | 32,444 – 91,055 |
| 2026Q4 | QLDNSW | More concurrent VNI outage sets | 184 | 38,028 | 54,540 | 27,730 – 87,954 |
| 2027Q1 | QLDNSW | Seasonal history | 451 | 17,296 | 17,296 | 6,882 – 28,876 |
| 2027Q1 | QLDNSW | High NSW residual demand | 271 | 24,691 | 37,052 | 19,918 – 55,529 |
| 2027Q1 | QLDNSW | Low QLD availability | 271 | 24,691 | 21,935 | 6,937 – 39,327 |
| 2027Q1 | QLDNSW | Hot VNI corridor | 180 | 26,374 | 32,345 | 15,403 – 50,301 |
| 2027Q1 | QLDNSW | More concurrent VNI outage sets | 180 | 26,374 | 24,815 | 11,653 – 38,431 |
| 2027Q2 | QLDNSW | Seasonal history | 455 | 42,738 | 42,738 | 16,941 – 77,836 |
| 2027Q2 | QLDNSW | High NSW residual demand | 273 | 54,866 | 66,178 | 34,698 – 114,499 |
| 2027Q2 | QLDNSW | Low QLD availability | 273 | 54,866 | 59,000 | 23,696 – 111,781 |
| 2027Q2 | QLDNSW | Hot VNI corridor | 182 | 36,388 | 18,722 | 9,010 – 51,842 |
| 2027Q2 | QLDNSW | More concurrent VNI outage sets | 182 | 36,388 | 51,703 | 25,199 – 83,719 |

Across 438 matched auction-direction observations and 11 delivery quarters, the historical block model had mean absolute error of AUD 10,123 per unit. The prior tranche clearing benchmark had error of AUD 7,389. Its nominal 80% model interval contained 34.5% of realised payouts. The interval missed more payouts than its nominal range implies.

| Benchmark | Matched observations | Model MAE ($/unit) | Benchmark MAE ($/unit) | Skill (%) |
| --- | --- | --- | --- | --- |
| trailing four | 438 | 10,123 | 9,370 | -8.0 |
| same calendar quarter | 438 | 10,123 | 10,161 | 0.4 |
| prior tranche clearing | 438 | 10,123 | 7,389 | -37.0 |
| auction clearing ex post | 438 | 10,123 | 7,246 | -39.7 |

The prior tranche clearing price is available before the next auction. The current clearing price is an ex-post reference. Complete source quarters end at least 28 days before the valuation date, and the ledger contains the latest revised observations. Historical receipt times, market-implied base/cap calibration and a prospective trading evaluation remain open.

| First full regulated Basslink quarter | Direction | Settled intervals | Gross settled AUD/unit |
| --- | --- | --- | --- |
| 2026Q3 | TASVIC | 26,496 | 3,799.86 |
| 2026Q3 | VICTAS | 26,496 | 2,711.08 |

The separate 2026 Q3 replay added 66 matched auction observations from one delivery quarter. Model MAE was AUD 11,542/unit against AUD 4,322/unit for the prior tranche clearing.

The southern loop, EnergyConnect commissioning and Basslink regulation change which historical periods support a settlement result. Unsupported directions retain their reason. Fixed-dispatch loop sensitivities hold historical price and flow assumptions fixed, including assumed PEC transfer. They describe a settlement rule counterfactual.

The QNI bridge carries 24 observed member dates from the daily model into 2027Q1. Those dates account for 5.70% of eligible seasonal days under neutral weights. The analyst specifies 11.40% and the block weighting achieves 11.40%. The shape’s frequency among nearest neighbours answers a different question from its assumed quarter-wide frequency.

| Direction | Neutral on same history ($/unit) | Selected shape weights ($/unit) | P10–P90 ($/unit) |
| --- | --- | --- | --- |
| NSWQLD | 23,326 | 22,239 | 9,338 – 38,140 |
| QLDNSW | 17,296 | 20,608 | 7,728 – 35,037 |

The separate commissioning stress repeats complete observed weeks from 2026-11-05 through 2026-11-22. This covers 18 qualifying days and 12 overlapping blocks. Applying the observed prices, metered transfers and loss shares across 2027Q1 produces a conditional stress value for each eligible direction. The short sample and overlap can make its payout range narrow. The seasonal probability of this commissioning state remains unknown.

| Direction | Commissioning stress mean ($/unit) | P10–P90 ($/unit) |
| --- | --- | --- |
| VICNSW | 7,699 | 6,899 – 8,549 |
| NSWVIC | 561 | 481 – 629 |
| NSWQLD | 498 | 393 – 608 |
| QLDNSW | 20,300 | 18,298 – 22,288 |
| VICSA | 1,098 | 846 – 1,388 |
| SAVIC | 4,315 | 3,108 – 5,503 |
| TASVIC | 1,932 | 1,630 – 2,199 |
| VICTAS | 17,530 | 13,647 – 21,435 |
| NSWSA | 1,291 | 999 – 1,591 |
| SANSW | 5,610 | 5,278 – 5,937 |

## From a conditional day to a quarter of unit income

A recurrent shape within a narrow set of operating conditions can still be rare across an entire quarter. For the first quarter of 2027, a separate QNI example identifies 24 historical member dates. Under neutral seasonal sampling they account for 5.70% of eligible days. Raising their assumed quarterly frequency to 11.40% changes which complete weeks enter the simulated quarter. The reweighting carries through the prices and flows in adjacent intervals and across the other regions. [8]

With the same eligible history and unit entitlements, estimated Queensland-to-NSW income rises from $17,296 to $20,608 per unit. The reverse direction falls from $23,326 to $22,239. The two changes have different magnitudes because the costly intervals, transferred volumes and directional entitlements differ. These are sensitivities to an assumed frequency. The historical auction test below measures how closely the model recovered realised payouts when that frequency was unknown. [3, 8]

![One QNI operating view changes the two unit values in opposite directions](figures/exhibit-19.png)

*One QNI operating view changes the two unit values in opposite directions. First quarter of 2027 · same eligible historical blocks · assumed day-group frequency rises from 5.70% to 11.40%.*

## Where the historical valuation missed

Repeated tranches for a delivery quarter ultimately settle against the same directional payout. The 438 observations therefore contain fewer independent outcomes than their count suggests. The scorecard below compares each direction with its own preceding tranche on the same observations. Mean signed error retains the direction of the miss. Mean absolute error measures its size. [3]

| Direction | Tranche observations | Model absolute error ($/unit) | Prior clearing absolute error ($/unit) | Model signed error ($/unit) | P10 to P90 coverage (%) |
| --- | --- | --- | --- | --- | --- |
| NSW to QLD | 73 | 7,322 | 4,045 | 6,950 | 41.1 |
| NSW to VIC | 73 | 2,962 | 2,629 | -1,515 | 34.2 |
| QLD to NSW | 73 | 22,386 | 16,773 | -13,087 | 26.0 |
| SA to VIC | 73 | 4,117 | 2,681 | 3,005 | 9.6 |
| VIC to NSW | 73 | 11,933 | 5,685 | 11,658 | 42.5 |
| VIC to SA | 73 | 12,020 | 12,523 | -3,533 | 53.4 |

![Valuation error by settlement direction](figures/exhibit-20.png)

*Valuation error by settlement direction. AUD per unit · 11 delivery quarters · matched tranche observations [3]*

Across all directions, the model’s nominal 80% interval contained 34.5% of settled payouts. Drawing more paths from the same weeks would improve numerical precision under those weights. It would leave the historical range of scarcity events and network configurations unchanged. A scenario value can quantify the exposure to a specified operating view even when the probability assigned to that view remains poorly measured. [3, 8]

## Which megawatts set the price of an import?

A quarter-ahead view can start with the cost of replacing one regional megawatt. Apply a delivered fuel price and heat rate to each group of available plants. Place the resulting costs alongside the offers that met residual demand at similar times of day. A fuel differential matters most when one of the affected plants supplies the next increment and the border can carry some of its output.

Across the reviewed active stations, the median base coal assumption was A$5.25/GJ in NSW, A$2.30/GJ in Queensland and A$0.72/GJ in Victoria. At an illustrative common heat rate of 10 GJ/MWh, the NSW premium would add A$29.50/MWh of fuel cost against Queensland. The equal heat rate isolates the fuel assumption. Actual Victorian brown-coal units have their own efficiencies, and each region’s marginal unit depends on outages, mine arrangements and remaining headroom. [13]

![Coal procurement assumptions by region](figures/exhibit-21.png)

*Coal procurement assumptions by region. Real June 2025 A$/GJ · evidence to 19 September 2026. Equal-weight station medians in each scenario. NSW has four active stations, Queensland eight and Victoria three. The cases describe analyst assumptions.*

Gas affects a different part of the stack. The Sydney hub averaged A$12.82/GJ against A$12.02/GJ in Victoria in October–December 2025. By January–March 2026 the spread had narrowed to A$0.15/GJ, or A$1.50/MWh at the illustrative heat rate, down from A$8.00/MWh. For an evening when a gas unit might set price, add transport, contract basis and the cost of calling on limited gas. For an hour covered by renewables and coal, the same hub repricing may have little effect on the regional spread. [14]

## How much supply is actually offered below the cap strike?

On the trading day beginning 10 October 2026, the Queensland coal, gas and battery cohort offered an average of 6,356 MW at or below A$300/MWh in the hour starting at noon. By 18:00 it offered 8,225 MW. The corresponding NSW volumes were 3,306 and 5,297 MW. Both regions added lower-priced supply into the evening. Whether Queensland could cover the next NSW megawatt still depended on regional demand, other technologies, dispatch constraints and transfer headroom. [15]

![The evening offer stack on one trading day](figures/exhibit-22.png)

*The evening offer stack on one trading day. MW · 04:00 on 10 October to 04:00 on 11 October 2026. Generation-side energy offers only. Each unit’s low-priced MW is capped at its declared maximum availability before aggregation. Hourly values average twelve dispatch-effective observations.*

Mount Piper 1 illustrates the distinction between repricing and adding physical supply. Its 07:17:45 rebid cited the price event and moved existing MW into lower bands while declared maximum availability stayed unchanged. A portfolio short NSW caps can benefit from covering local scarcity with NSW generation. Queensland generation owned by the same group may earn a different price when exports bind. A constraint equation identifies which units can tighten or relieve the transfer. It does not disclose who sold the cap or why each unit rebid. Treat bidding rights, regional generation and observed offer changes as evidence, and vary private hedge cover as an assumption. [12] [15]

## When regional scarcity reaches the auction pool

Only 5,148 of the 499,392 five-minute intervals had NSW above A$300/MWh while Queensland remained at or below it. Those intervals supplied 41.2% of the Queensland-to-NSW gross positive pool. Against Victoria, 6,959 NSW-only exceedances supplied 11.2% of the Victorian import pool. The count of expensive intervals alone gives the opposite ranking. Median signed flow towards NSW during the respective events was 845 MW and 403 MW. The counterpart price, flow and settlement allocation determine the dollars that accrue. [16]

![Which side exceeded A$300/MWh when the pool earned cash?](figures/exhibit-23.png)

*Which side exceeded A$300/MWh when the pool earned cash?. Share of positive settled residue · October 2021 to June 2026. Each direction sums to 100%. The Queensland border pools QNI and Directlink. The SA border pools Heywood and Murraylink.*

Timing further distinguishes the two routes into NSW. The five hours from 16:00 to 21:00 accounted for 37.5% of Queensland-to-NSW residue and 21.9% of Victoria-to-NSW residue. Restrict those hours to NSW-only cap events and the shares fall to 21.8% and 5.0% of each route’s full-sample cash. A view on evening demand therefore needs both the probability of NSW-only scarcity and the distribution of import volume when that state occurs. [16]

![The hour in which an import earns its residue](figures/exhibit-24.png)

*The hour in which an import earns its residue. Share of full-period directional pool · October 2021 to June 2026. Dashed lines count NSW-only scarcity within the same hour and use the same denominator as the solid line for their route.*

## What remains after hedging the regional cap difference?

For each five-minute interval, split the destination-minus-origin spread into the difference between the two prices clipped at A$300/MWh and the difference between their excesses above A$300/MWh. These components add back to the base spread. In the first two quarters of 2026, the NSW-minus-Queensland base spread averaged A$8.08 and A$7.97/MWh respectively. The cap component moved from A$7.28/MWh to approximately zero. Gross Queensland-to-NSW unit cash moved from A$25,635 to A$12,667. Nearly identical base spreads concealed different scarcity and transfer outcomes. [16] [17]

![Four quarters of the same regional price spread](figures/exhibit-25.png)

*Four quarters of the same regional price spread. A$/MWh · July 2025 to June 2026. All three legs settle over identical delivery intervals. Hover for the two component values.*

A second test asks how much of one SRA unit’s terminal cash a regional cap position could offset. Each quarter, fit a cash intercept and one hedge size in MW on earlier quarters, then hold both fixed for the test quarter. The destination-cap case uses one regional leg. The cap-difference case adds an equal and opposite origin leg. Each leg settles on realised excess price multiplied by delivery hours. The cash-only reference holds the historical mean payout. All three face the same ten delivery quarters, January 2024 through June 2026. [16] [17]

![How much unit cash was left unexplained?](figures/exhibit-26.png)

*How much unit cash was left unexplained?. Gross A$/unit · January 2024 to June 2026. Ten held-out quarters per direction. Initial fit uses eight quarters. The immediately preceding quarter is excluded at each refit. Smaller values indicate a closer terminal cash offset.*

For Queensland-to-NSW the cap difference reduced the mean absolute residual from A$18,722 to A$15,134 per unit. The destination cap alone reduced it to A$14,543. For Victoria-to-NSW, adding the cap difference increased the residual from A$9,991 to A$13,134. In April–June 2024 the earlier Victorian fit assigned 0.435 MW of cap spread to each unit. Cash plus the realised cap leg came to A$71,988 against A$10,623 of gross unit income. A signed hedge size can amplify the mismatch when high NSW prices coincide with a small pool.

These residuals measure terminal co-movement in a pre-loop sample. The calculation uses revised settlements, gross positive pool cash and the published directional unit proportions, with one equal-weight observation per quarter. It omits hedge entry prices, auction costs, margin, and fees. The fitted cash intercept is a statistical reference. A trade evaluation needs the executable price of each leg and the resulting distribution of net cash. Cap cash uses unrounded interval payoffs. The short history leaves the fitted sizes sensitive to individual scarcity quarters. [5] [17] [18]

## From a regional view to a quarter-ahead valuation

Start with joint regional conditions for solar midday, evening demand and the remaining hours. Estimate their frequencies from comparable seasons. Shift those frequencies for a dated coal or gas cost change, regional availability and the observed depth of the offer stack near residual demand. Use contemporaneous regional conditions in the same draw so a common heat event can lift both cap legs together. Westward and eastward transfers can face different constraints under the same fuel assumptions.

| At the auction date | Change in the calculation | Question for the payout |
| --- | --- | --- |
| Higher NSW delivered fuel cost | Reprice exposed available MW at station heat rates | Does the NSW marginal block change, and can imports reach it? |
| Less southern transfer headroom | Reweight restricted and reversed flow blocks for the dated topology | How much NSW price separation occurs with little qualifying volume? |
| A portfolio covers NSW exposure from Queensland | Vary assumed contracted load and short caps, then stress the offer bands it can physically move | Does local cover survive an export restriction or shared scarcity? |
| More common eastern scarcity | Raise the joint exceedance frequency while preserving paired five-minute cash | How much of the long destination cap is offset by the short origin leg? |

Carry the same sampled weeks into the base spread, cap spread and directional SRA. Reconcile the five-minute cash before aggregating to a quarter, then apply the unit entitlement and allocation regime in force for delivery. Compare the resulting range with the prior auction tranche and market quotes archived at the decision time. The pre-loop results favour testing the two NSW import routes separately. EnergyConnect loop allocation and regulated Basslink require their own evidence before transferring a hedge size. [3] [5] [17]

## Source records, methods and downloadable evidence

The operating-day panel combines retained AEMO regional dispatch solutions, five-minute prices and physical link records with regional weather. Physical intervention records and pricing-run observations follow their respective source conventions. Reported directional limits are dispatch-solution outputs. Negative directional limits can express a required flow in the opposite direction. A complete half-hour retains the six underlying five-minute intervals and fixed NEM clock.

Cross-regional analogues build on the six-link diurnal and conditional-regime studies. Dated equation evidence comes from the two-year constraint studies, NOS outage families and RHS replay work. The SRA ledger, directional unit mapping and cash benchmarks come from interregional valuation v3. The standalone report embeds its charts and tables. The evidence package alongside it contains the underlying machine-readable records.

[[13] Station procurement review, delivered coal cost scenarios and source register, September 2026](../../station_modelling/README.md)

[[14] AEMO, Quarterly Energy Dynamics Q1 2026, east coast wholesale gas prices](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q1-2026.pdf#page=50)

[[15] Generation offer reconstruction and portfolio case evidence, 10 October 2026](../../rebid_mistress/RESULTS_SUMMARY.md)

[[16] Quarter-ahead attribution, hedge methods and reproduction handoff](../../execution/congestion_drivers/HANDOFF.md)

[[17] ASX Australian electricity contracts and regional cap specifications](https://www.asx.com.au/markets/trade-our-derivatives-market/overview/commodity-derivatives/energy-derivatives/electricity)

[[18] AEMO maximum number of units and proportions, 1 May 2026](https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number-of-units-and-proportions/number-of-units-and-proportions-1-may-2026.pdf)

[[11] Outage Risk Handbook v2, matched constraint-family effects](https://github.com/wingfundie/cross_regional_forecast/blob/0deb81b8fc0c81c313a696713138a341a205fd3e/reports/outage_risk_handbook_v2/evidence/nos_economic_effects.csv)

[[12] Constraint Pressure Atlas v2, unit-level economic influence](https://github.com/wingfundie/cross_regional_forecast/blob/0deb81b8fc0c81c313a696713138a341a205fd3e/reports/constraint_pressure_atlas_v2/evidence/duid_economic_influence.csv)

[[1] Matched high and low operating days, September 2023 to November 2026](evidence/day_driver_comparisons.csv)

[[2] AEMO original predispatch vintages and matched errors, March to June 2026](evidence/day_benchmarks.csv)

[[3] Directional auction payout benchmarks, 11 matched delivery quarters](evidence/quarter_benchmark_scores.csv)

[[4] AEMO, Guide to settlements residue auction, accessed 8 December 2026](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/guide-to-settlements-residue-auction)

[[5] AEMO, Settlements residue auction rules, effective 7 August 2026](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/settlements-residue-auction-rules)

[[6] Held-out performance by season and physical link](evidence/day_seasons.csv)

[[7] Observed paths and neighbours for the February 2025 VNI case](evidence/day_example.json)

[[9] Individual driver contrasts and matched settlement coverage](evidence/day_individual_drivers.csv)

[[10] EnergyConnect commissioning clock windows](evidence/pec_commissioning_windows.csv)

[[8] First-quarter 2027 valuation under a change in operating-day frequency](evidence/quarter_day_shape.json)

Six-link joint-condition results · [reports/conditional_regimes_v1/limits.md](../../reports/conditional_regimes_v1/limits.md)

Named outage families and constraint mechanics · [execution/nos_constraint_binding_v1/RESULTS_SUMMARY.md](../../execution/nos_constraint_binding_v1/RESULTS_SUMMARY.md)

RHS and switch-state studies · [reports/rhs_branch_addon/report.md](../../reports/rhs_branch_addon/report.md)

Project EnergyConnect commissioning evidence · [reports/ic_forecasting_and_pec_v2/research_report.md](../../reports/ic_forecasting_and_pec_v2/research_report.md)

Valuation ledger, settlement regimes and hedge evidence · [reports/interregional_valuation_research_v3/README.md](../../reports/interregional_valuation_research_v3/README.md)

[AEMO schedule of units and proportions](https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number_of_units_and_proportions-09112014.pdf)

[AEMO schedule of units and proportions](https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number-of-units-and-proportions/number-of-units-and-proportions-1-may-2026.pdf)

- [Daily source coverage and conditional evaluation](evidence/day_summary.json)

- [Worked daily profile](evidence/day_example.json)

- [Dated replay gates and scenario outputs](evidence/replay_catalog.json)

- [Settlement coverage, sources and hashes](evidence/quarter_summary.json)

- [Conditional quarterly values by direction](evidence/quarter_scenarios.csv)

- [Auction-level observations and benchmark matches](evidence/quarter_benchmark.csv)

- [Direction and horizon scorecards](evidence/quarter_benchmark_scores.csv)

- [Day benchmarks](evidence/day_benchmarks.csv)

- [Day benchmarks vintages](evidence/day_benchmarks_vintages.csv)

- [Day driver comparisons](evidence/day_driver_comparisons.csv)

- [Day driver shapes](evidence/day_driver_shapes.csv)

- [Day folds](evidence/day_folds.csv)

- [Day individual drivers](evidence/day_individual_drivers.csv)

- [Day method selection](evidence/day_method_selection.csv)

- [Day northern donors](evidence/day_northern_donors.csv)

- [Day northern equations](evidence/day_northern_equations.csv)

- [Day northern invocations](evidence/day_northern_invocations.csv)

- [Day northern states](evidence/day_northern_states.csv)

- [Day northern transfer](evidence/day_northern_transfer.csv)

- [Day paired](evidence/day_paired.csv)

- [Day periods](evidence/day_periods.csv)

- [Day scores](evidence/day_scores.csv)

- [Day seasons](evidence/day_seasons.csv)

- [Day transfer](evidence/day_transfer.csv)

- [Link clock profiles](evidence/link_clock_profiles.csv)

- [Pec commissioning windows](evidence/pec_commissioning_windows.csv)

- [Quarter ahead cap attribution](evidence/quarter_ahead_cap_attribution.csv)

- [Quarter ahead cash](evidence/quarter_ahead_cash.csv)

- [Quarter ahead coal](evidence/quarter_ahead_coal.csv)

- [Quarter ahead hedges](evidence/quarter_ahead_hedges.csv)

- [Quarter ahead hourly](evidence/quarter_ahead_hourly.csv)

- [Quarter ahead offers](evidence/quarter_ahead_offers.csv)

- [Quarter commissioning days](evidence/quarter_commissioning_days.csv)

- [Quarter commissioning reconciliation](evidence/quarter_commissioning_reconciliation.csv)

- [Quarter q3 auction replay](evidence/quarter_q3_auction_replay.csv)

- [Quarter q3 auction scores](evidence/quarter_q3_auction_scores.csv)

- [Quarter regulated q3 settlement](evidence/quarter_regulated_q3_settlement.csv)

- [Day benchmarks](evidence/day_benchmarks.json)

- [Day northern catalog](evidence/day_northern_catalog.json)

- [Quarter ahead inputs](evidence/quarter_ahead_inputs.json)

- [Quarter commissioning stress](evidence/quarter_commissioning_stress.json)

- [Quarter day shape](evidence/quarter_day_shape.json)

| Evidence file | SHA-256 |
| --- | --- |
| day_summary.json | 6e81f468fb045268f866819ea774c6f1b7b87e23129de8f84114e4ef3c73ba99 |
| day_example.json | d805e3395e37b2eb5d0d487ba2c7e5be885d650894738bd9701d11ce7e8b2e0c |
| replay_catalog.json | 2df831e88e8640e375695aaa793ca9e811668435e00bf468c45ab43143b67283 |
| quarter_summary.json | 79c9c01ab7fc0b304448578056d59534bb461b182808367321a1201d9fe6bca7 |
| quarter_scenarios.csv | 17d7401a8797057689986291509b83845dae1a62af474522891430012f465ecf |
| quarter_benchmark.csv | 469b0942ffe1c7734ab2b957064253d69b1a813fe3c7b38fc072347be72193cc |
| quarter_benchmark_scores.csv | 2b4c725c151384d6a2583d3daf62e5e8a0ee005e787d5e01c4a2e57a8e1337f4 |
| day_benchmarks.csv | d88443dadd8069b7e4f17152246e9cda78dfe56a9c432cbd6524bacde24b6c23 |
| day_benchmarks_vintages.csv | b1b9d3ccb25040ae89c1071a1eaf54fbd6c5ece997a150012790bf068918a2e3 |
| day_driver_comparisons.csv | 797f0de3e21b247512776005f7836b59a3d245a894e224f1bf5a91fa5609e879 |
| day_driver_shapes.csv | e67071dafdd6c2bbb8c3c4d2788298aafa7a6e036a12bd5faecc5bd7cecaf909 |
| day_folds.csv | 67ce942af89189a5a776deb637f43ed08f04933a4a3247df7895d91ce8d7619b |
| day_individual_drivers.csv | d968927a81fb8de092190a78ae2ff9cb548c5b2543a18112a014c7cbac82d3cb |
| day_method_selection.csv | 1b1f7274ed7be40859090a9a6819ddb6fb4ba6e27182a91bcc23f0cca5168899 |
| day_northern_donors.csv | 2794cc5cb3261795d9930833c35a5cc4f698c2f3132dcee35d1a5be10f8d86f3 |
| day_northern_equations.csv | 89c9b877df356c357d847e06aed7cc28b0924b6febc9ff41b7d41ba3f3d8b074 |
| day_northern_invocations.csv | 517dadc8cd63c5ec123385164573efe56273a2330f1746c2d5e000be7f6d4e7f |
| day_northern_states.csv | af14e789a7ef713d82d5dc6587e07c56ac091d75f5de63015c2184e754e92814 |
| day_northern_transfer.csv | 82cd9693a4e83ad4ec21672bbc2dd89bc3d477f1e3ba2e81cb0361f6e2090111 |
| day_paired.csv | acbcd6e4b183c9ed59e293cf42657e3818ed73c1548b90c21a2896a1fd9810d5 |
| day_periods.csv | 33f7df65aaa1b9321bdb85548b54f6a0a71e437df1063d0d997993e5465eb1c9 |
| day_scores.csv | 9fca7c51ec3b8ced5e9e8727541d220533b1bb70b05badf084ae33cf9e703afe |
| day_seasons.csv | 51b0781a7f0cde4c7da4372917caae38c3a2e82914067022daffa25d8d90cd6f |
| day_transfer.csv | d44e9b4a8fc88c203c9b893e3f2ab401bee13b29aa5f36aa557b8f67e830cf6f |
| link_clock_profiles.csv | a40bf6f28e1ae28345186fda383236c8ffab6ad7c17f30475042ffb8372c9331 |
| pec_commissioning_windows.csv | a7e90836fa2bce5e60af69feb7a016a22e78284ae487707804a3eaaa0ef12295 |
| quarter_ahead_cap_attribution.csv | 32bd7b3cb885c2e48f4f98f268ce743433db6749ead54ed78f19273e3f19755f |
| quarter_ahead_cash.csv | 82ac28a4384afb4d8857901d6442f1fecbfe66de33aa6a3f0ccaa13c66ebd658 |
| quarter_ahead_coal.csv | c3833cd24c41c4a952b1ab79a1be5d7555ce31a0087c9c3af67113bcbaf46e74 |
| quarter_ahead_hedges.csv | 6e1eb611c617d801af18dec6e78b879204f9a696e3edc45b3832570df96688d4 |
| quarter_ahead_hourly.csv | 0bd0ecc6817a86b6b23e61239559982d51371babb3107158d7facc27a8113de0 |
| quarter_ahead_offers.csv | f8fc9827bede1683d47754f7b5782cefdd77892d8a204cc896d83a01ad7a313c |
| quarter_commissioning_days.csv | ebcf0d1d9a248a05837855f1e1f077e1a044e3d4bfcccce8203f2b13a2bb60b5 |
| quarter_commissioning_reconciliation.csv | da5d71325466c4175cbb04df48b61227f0c33523ff5de3ca1eb9fc3db41fe9fd |
| quarter_q3_auction_replay.csv | 8f426c5b39a0698b9a7dde42b4c2a3c0e475aa5739755c74856276f0ede09a68 |
| quarter_q3_auction_scores.csv | 1bd30d5069aa0049fcbd9ef2f0676dfdcf92548dd9893a8c5d4ecbc858c9c135 |
| quarter_regulated_q3_settlement.csv | 6ccd809fa728858610993228d82ca11af9584fae706324befecc7068e5244e17 |
| day_benchmarks.json | 3e10eca1d7fe18278c458c861b39094c38d07a045ccaf9817465db4d1deeaa7d |
| day_northern_catalog.json | 44c44840352d75113adf5c57689eb95d3e6e5fb35295829faff885326b2fe306 |
| quarter_ahead_inputs.json | e4d79ffac0e3f4001478fadb170c45c45f506d86bd994f01539402aef20e1e7a |
| quarter_commissioning_stress.json | 6c0db3e127a7628c0d8bf19d5ac51c72d7b11299b4c8660209fbb92bbd295611 |
| quarter_day_shape.json | 382ce3b6ae71eb14d5cca3092df174e7a02787d22744adbe8b03e024acab82de |

[Open the congestion explorer](index.html)
