# The conditions behind congestion

## From dispatch to SRA value

Five-region operating days, dated dispatch interventions and the cash flow of a directional settlement residue auction unit.

Operating-day panel **1,178** · Replay checks passed **2/12** · Quarterly market panel **1,790** · Simulation length **7 days**

The physical question is how much clears across a particular link when one region needs power and another can supply it. The valuation question is how much eligible flow survives in the five-minute intervals when regional prices separate. A high spread can carry little residue if a binding equation cuts transfer at the same time. Regional demand, available generation and congestion therefore enter the same market trajectory.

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

*VNI flow and spread on matched day 2025-01-30. Each point uses the same six five-minute observations. Positive flow follows the displayed link orientation. The chart preserves the sign of both outcomes. The illustrated edition includes the chart.*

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
| PEC | Destination evening residual demand | SA | 0 | — | — | — | — |
| PEC | Source midday available wind and solar | NSW | 0 | — | — | — | — |
| PEC | Third-region evening wind availability | VIC | 0 | — | — | — | — |

*How VNI’s diurnal flow and spread differ on high and low NSW evening residual-demand days. Means across 261 matched day-pairs. Shading marks 16:00–21:00 NEM time. The two curves describe groups of observed days. The illustrated edition includes the chart.*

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

*Gross historical residue share by operating block and SRA direction. Source: retained interregional valuation v3 diurnal ledger. Shares are calculated within each settlement direction. The illustrated edition includes the chart.*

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

## Source records, methods and downloadable evidence

The operating-day panel combines retained AEMO regional dispatch solutions, five-minute prices and physical link records with regional weather. Physical intervention records and pricing-run observations follow their respective source conventions. Reported directional limits are dispatch-solution outputs. Negative directional limits can express a required flow in the opposite direction. A complete half-hour retains the six underlying five-minute intervals and fixed NEM clock.

Cross-regional analogues build on the six-link diurnal and conditional-regime studies. Dated equation evidence comes from the two-year constraint studies, NOS outage families and RHS replay work. The SRA ledger, directional unit mapping and cash benchmarks come from interregional valuation v3. The standalone report embeds its charts and tables. The evidence package alongside it contains the underlying machine-readable records.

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

- [Quarter commissioning days](evidence/quarter_commissioning_days.csv)

- [Quarter commissioning reconciliation](evidence/quarter_commissioning_reconciliation.csv)

- [Quarter q3 auction replay](evidence/quarter_q3_auction_replay.csv)

- [Quarter q3 auction scores](evidence/quarter_q3_auction_scores.csv)

- [Quarter regulated q3 settlement](evidence/quarter_regulated_q3_settlement.csv)

- [Day benchmarks](evidence/day_benchmarks.json)

- [Day northern catalog](evidence/day_northern_catalog.json)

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
| quarter_commissioning_days.csv | ebcf0d1d9a248a05837855f1e1f077e1a044e3d4bfcccce8203f2b13a2bb60b5 |
| quarter_commissioning_reconciliation.csv | da5d71325466c4175cbb04df48b61227f0c33523ff5de3ca1eb9fc3db41fe9fd |
| quarter_q3_auction_replay.csv | 8f426c5b39a0698b9a7dde42b4c2a3c0e475aa5739755c74856276f0ede09a68 |
| quarter_q3_auction_scores.csv | 1bd30d5069aa0049fcbd9ef2f0676dfdcf92548dd9893a8c5d4ecbc858c9c135 |
| quarter_regulated_q3_settlement.csv | 6ccd809fa728858610993228d82ca11af9584fae706324befecc7068e5244e17 |
| day_benchmarks.json | 3e10eca1d7fe18278c458c861b39094c38d07a045ccaf9817465db4d1deeaa7d |
| day_northern_catalog.json | 44c44840352d75113adf5c57689eb95d3e6e5fb35295829faff885326b2fe306 |
| quarter_commissioning_stress.json | 6c0db3e127a7628c0d8bf19d5ac51c72d7b11299b4c8660209fbb92bbd295611 |
| quarter_day_shape.json | 382ce3b6ae71eb14d5cca3092df174e7a02787d22744adbe8b03e024acab82de |

[Open the congestion explorer](index.html)
