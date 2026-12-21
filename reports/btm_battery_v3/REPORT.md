# Behind-the-meter batteries and regional demand

**V3 estimates battery charging, discharge and stored energy for the next six hours. Keep AEMO’s forecast for total regional demand. Using the battery estimates to adjust it produced 6.06 MW higher mean absolute error across five regions. Only 4 of 15 regional lead bands improved on their chosen baseline.**

[Open the interactive charts](index.html) · [Download the evidence](evidence.zip)

Historical evaluation from 01 Aug 2026 to 30 Nov 2026. Forward outcomes checked through 22 Dec 08:00 NEM time. Research use only.

| Measure | Value | Interpretation |
| --- | ---: | ---: |
| Matched forecasts | 350,640 | 5,844 decisions × 12 leads × 5 regions |
| AEMO demand | 117.54 MW | Mean absolute error |
| Battery adjustment | 123.60 MW | 5.15% higher error against AEMO |
| Statistical passes | 0 / 15 | Region and lead combinations |

The historical test uses reconstructed availability times. The forward test uses recorded receipts and saved forecasts. We score regional demand against AEMO observations. Regional battery output and stored energy remain estimates.

**Small gains remain uncertain.** The largest gain against a selected baseline was 1.56% in NSW at 1.5–3 h. Its paired interval spans -2.8% to 5.4%.

**Household demand needs work.** The passive Q3 proxy saved 0.79 kW per home. That is 96% of its modelled evening imports against a published 74%.

**Prices constrain VPP response.** In SA, the shortest two leads identified 7 of 28 high-price forecast rows. Price uncertainty limits how well a virtual power plant can plan ahead.

## What changed in the demand forecast?

We estimated the error left in AEMO’s issued operational demand forecast. One correction used weather, prices, rooftop generation, calendar and demand history. Four others added the simulated effect of batteries. This tests the extra information in the battery estimate without deducting a typical fleet response twice.

The non-battery control averaged **121.29 MW** of error. Choosing the best non-battery baseline during April and May produced **117.83 MW** in the later test. The battery alternatives were also chosen before the test. A different winner could be selected in each region and lead band.

| Region | AEMO | Control | Single site | Passive | Tariffs | VPP | Selected battery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 187.93 | 185.97 | 195.72 | 198.89 | 198.73 | 201.17 | 195.72 |
| QLD | 131.91 | 140.06 | 143.81 | 148.57 | 148.76 | 148.13 | 145.36 |
| VIC | 169.63 | 181.05 | 177.76 | 177.27 | 177.26 | 177.62 | 177.23 |
| SA | 73.00 | 72.78 | 72.40 | 72.48 | 72.46 | 72.49 | 72.49 |
| TAS | 25.23 | 26.61 | 27.16 | 27.19 | 27.20 | 27.19 | 27.18 |

Values are mean absolute errors in MW. Lower is better. Each issued regional lead has equal weight. There are 29,275 unique region and delivery pairs behind 350,640 scored forecasts. Several origins can forecast the same delivery.

South Australia’s selected correction averaged 72.49 MW against 73.00 MW for AEMO. The single-site model averaged 72.40 MW. The more detailed VPP policy has not earned a separate demand adjustment there.

### Decision by region and lead

| Region | Lead | Baseline | Battery | Gain | 95% interval | Peak MAE (MW) | Coverage | Width (MW) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 0.5–1 h | AEMO | Single site | -8.57% | -14.3% to -4.1% | 105.8 | 81.0% | 391.3 |
| NSW | 1.5–3 h | AEMO | Single site | +1.56% | -2.8% to 5.4% | 164.1 | 79.9% | 552.1 |
| NSW | 3.5–6 h | AEMO | Single site | -6.73% | -16.1% to 0.6% | 256.2 | 82.0% | 721.1 |
| QLD | 0.5–1 h | AEMO | VPP | -10.43% | -16.6% to -5.2% | 75.2 | 80.1% | 286.5 |
| QLD | 1.5–3 h | Control | Passive | -5.77% | -8.0% to -3.9% | 124.6 | 81.9% | 497.6 |
| QLD | 3.5–6 h | AEMO | Single site | -11.71% | -24.2% to -1.9% | 120.3 | 84.0% | 585.7 |
| VIC | 0.5–1 h | AEMO | Single site | -3.19% | -6.8% to 0.2% | 122.0 | 79.6% | 333.5 |
| VIC | 1.5–3 h | AEMO | Tariffs | +1.20% | -6.1% to 7.4% | 206.5 | 81.2% | 552.1 |
| VIC | 3.5–6 h | AEMO | Tariffs | -8.04% | -17.0% to 0.4% | 269.3 | 84.2% | 714.7 |
| SA | 0.5–1 h | AEMO | VPP | -1.32% | -4.8% to 1.2% | 48.2 | 75.5% | 133.9 |
| SA | 1.5–3 h | AEMO | VPP | +0.44% | -4.6% to 4.4% | 77.0 | 76.4% | 183.0 |
| SA | 3.5–6 h | AEMO | VPP | +1.27% | -5.2% to 6.9% | 112.8 | 78.6% | 223.3 |
| TAS | 0.5–1 h | Control | VPP | -2.36% | -3.1% to -1.5% | 19.5 | 77.3% | 51.5 |
| TAS | 1.5–3 h | Control | Tariffs | -3.08% | -4.0% to -2.0% | 28.3 | 80.5% | 82.7 |
| TAS | 3.5–6 h | AEMO | Single site | -6.71% | -9.8% to -3.6% | 31.9 | 83.1% | 106.2 |

The gain compares the selection-period winners, with a positive value indicating lower error. **3 bands** cleared 1% against the selected baseline. **0** cleared it against the strongest simpler alternative on the evaluation rows. The second check can veto a candidate. It cannot install a new winner after looking at the answers.

The 95% ranges resample seven-day blocks of decision dates. Coverage and width refer to the candidate’s symmetric 80% demand interval, calibrated on June absolute errors. Peak MAE uses observations at or above the training-period 90th percentile.

### Did the battery estimates add information?

To isolate the value of the battery inputs, compare the chosen correction with the same regression using only non-battery inputs. Adding battery features increased average error by 2.30 MW across the five regions. The paired 95% range was entirely favourable in **2 of 15 bands** and entirely unfavourable in **9**. These individual comparisons do not adjust for testing several regions and horizons.

| Region | Lead | Candidate | Gain over control | 95% range | Best simpler method | Gain over simpler method |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| VIC | 1.5–3 h | Tariffs | +2.48% | +1.27% to +3.61% | Passive | +0.05% |
| VIC | 3.5–6 h | Tariffs | +2.26% | +1.33% to +3.21% | AEMO | -8.04% |

The simpler comparison matters because a fitted correction can itself make the original forecast worse. Across all candidates, 15 bands lacked a positive lower confidence bound against the preselected baseline. Peak error exceeded its limit in 9 bands and intervals were too wide in 9. One band can fail multiple checks.

### What happens near the six-hour peaks?

| Region | Method | Peak size MAE (MW) | Peak timing (min) | Ramp MAE (MW) | Precision | Recall | False alerts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | AEMO | 133.3 | 16.5 | 70.5 | 89.4% | 94.0% | 406 |
| NSW | Selected battery | 144.2 | 16.8 | 79.1 | 87.1% | 94.0% | 510 |
| QLD | AEMO | 103.1 | 14.9 | 52.0 | 73.4% | 88.1% | 235 |
| QLD | Selected battery | 120.9 | 17.2 | 58.9 | 76.8% | 86.8% | 192 |
| VIC | AEMO | 131.1 | 17.0 | 58.8 | 88.6% | 93.6% | 1,965 |
| VIC | Selected battery | 151.3 | 17.0 | 64.0 | 87.2% | 93.4% | 2,255 |
| SA | AEMO | 52.2 | 26.8 | 30.9 | 80.3% | 84.6% | 543 |
| SA | Selected battery | 54.2 | 26.6 | 32.1 | 76.0% | 82.8% | 685 |
| TAS | AEMO | 22.5 | 18.5 | 9.8 | 96.9% | 78.4% | 664 |
| TAS | Selected battery | 23.9 | 18.8 | 10.4 | 96.1% | 78.9% | 830 |

Peak timing measures the first maximum in each six-hour path. Ramp errors compare successive half-hour changes within the same path. False alerts count forecast rows, so several leads can flag the same half-hour. The separate episode table matches overlapping runs of alerts to observed demand events once per lead.

## What do the batteries do over the next six hours?

The most recent eligible issue used data received by **22 Dec 02:10** and was written at **22 Dec 02:11**, before the 22 Dec 02:30 decision. It covers interval ends from 22 Dec 03:00 through 22 Dec 08:30. Times use fixed UTC+10.

V3 estimates the battery fleet’s power and stored energy from household and business behaviour. The separate regional demand column retains AEMO’s POE50 forecast. That forecast may already include typical battery behaviour. Subtracting the full simulated discharge could count it twice.

### Battery forecast for the half-hour ending 22 Dec 03:00

| Region | Solar charge (MW) | Grid charge (MW) | Discharge (MW) | Net power (MW) | Stored (MWh) | Charge level |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 0.0 | 0.0 | 103.5 | 103.5 | 5,522.1 | 68.6% |
| QLD | 0.0 | 0.0 | 50.7 | 50.7 | 2,114.2 | 48.1% |
| VIC | 0.0 | 0.0 | 62.5 | 62.5 | 2,791.2 | 60.6% |
| SA | 0.0 | 0.0 | 49.0 | 49.0 | 1,332.9 | 49.8% |
| TAS | 0.0 | 0.0 | 3.2 | 3.2 | 116.1 | 61.8% |

The table covers the full fleet in the scenario with active virtual power plants (VPPs). Net power equals discharge minus both sources of charging. Positive values mean net discharge. Stored energy and charge level are closing estimates. Different sites can charge and discharge in the same half-hour. The chart compares grid demand with and without storage. Export limits can make the change in grid demand smaller than the change in battery power.

[Download all twelve battery intervals for each region](evidence/latest_issue.csv)

### What was known before delivery?

| Product | Issue or initialisation | Receipt | Age at origin (min) | Run |
| --- | ---: | ---: | ---: | ---: |
| Pre-dispatch price | 22 Dec 02:01 | 22 Dec 02:10 | 28.3 | 2026122145-1 |
| Rooftop PV | 22 Dec 02:00 | 22 Dec 02:10 | 30.0 | 0000000555342208 |
| Demand POE50 | 22 Dec 02:01 | 22 Dec 02:10 | 28.3 | 0000000555342407 |
| IFS temperature | 20 Dec 22:00 | 21 Dec 19:35 | 1,710.0 | 2026-12-20T12:00Z |

For price, observations ran through 22 Dec 02:00. We used the corresponding issued forecast at the decision boundary. For rooftop PV, observations ran through 22 Dec 01:30. We carried the last value forward for 1 half-hour and used the corresponding issued forecast at the decision boundary. All inputs were received by the recorded cutoff. Household charge remains an estimate.

### Forward observations

For deliveries through 22 Dec 08:00, 170 of 180 forecast rows from 3 distinct eligible origins had matching demand observations. Of those, 110 also had a correction written on time. The score excludes late computations, sensitivities and earlier revisions of the same origin.

The most recent paired example uses coefficients ready at 21 Dec 21:33. The correction was written at 22 Dec 02:12 for the 22 Dec 02:30 decision. Its interval-by-interval predictions and any matched observations are in `forward_example.csv` in the evidence archive.

[Open the paired forecast example](evidence/forward_example.csv)

Across the paired sample, AEMO’s mean absolute error was **87.65 MW** and the correction’s was **69.73 MW**. The sample covers 2 distinct decision times and 21 delivery times across the five regions. Treat these figures as a check on execution. They carry no weight in model selection.

| Decision | Issued | Matched | Paired | AEMO MAE (MW) | Control MAE (MW) | Battery MAE (MW) | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21 Dec 20:30 | 60 | 60 | 0 | — | — | — | — |
| 21 Dec 21:00 | 60 | 60 | 60 | 80.63 | 50.85 | 52.33 | 98.3% |
| 22 Dec 02:30 | 60 | 50 | 50 | 96.08 | 88.02 | 90.62 | 92.0% |

Errors and interval coverage use only the paired rows for that decision. The source snapshot, model version and coefficient hashes for each decision are in `forward_origins.csv`.

| Region | Issued rows | Due | Matched | Shadow pairs | AEMO on pairs (MW) | Battery on pairs (MW) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 36 | 35 | 34 | 22 | 48.91 | 65.90 |
| QLD | 36 | 35 | 34 | 22 | 121.23 | 136.99 |
| VIC | 36 | 35 | 34 | 22 | 178.59 | 112.79 |
| SA | 36 | 35 | 34 | 22 | 76.86 | 14.51 |
| TAS | 36 | 35 | 34 | 22 | 12.68 | 18.47 |

The final two columns compare absolute demand errors on identical forward rows only. A dash means the comparison is unavailable. A few overlapping decisions from one weather regime cannot establish sustained forecast skill. Actual demand also cannot verify the power of the batteries themselves.

### One-day check of solar charging and the afternoon ramp

At 21 Dec 21:41 we fixed three additional decision times, the model version and all coefficients. Each decision requires twelve leads in all five regions. On-time forecasts cover **60 of 180 planned rows** and 50 have observed demand. A missed time stays in the denominator. The two initial evening decisions are outside this check.

| Window | Decision | Status | Pairs | Rooftop PV | Passive | Tariffs | VPP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sunrise | 22 Dec 02:30 | Waiting for observations | 50 / 60 | 2,567.7 | -186.3 | -193.8 | -198.1 |
| Midday charging | 22 Dec 08:30 | Pending | 0 / 60 | — | — | — | — |
| Afternoon ramp | 22 Dec 12:00 | Pending | 0 / 60 | — | — | — | — |

The four power columns are six-hour averages of the five regional sums in MW. Rooftop PV is the issued forecast. Each battery scenario shows its simulated reduction in grid demand. A negative value means the fleet increases demand on balance. The windows overlap and should be assessed separately.

The evidence archive retains each on-time battery forecast in `forward_batteries.csv`. Use `net_discharge_mw` for the full fleet in the VPP scenario. The enrolled segment is already included. Keep the decision time with the interval end so that two forecasts for the same period are never added together.

[Download the one-day battery forecasts](evidence/forward_batteries.csv)

### How accurate were the price and rooftop forecasts?

| Region | Due | Price rows | Price MAE ($/MWh) | Spikes | Hits | False alerts | PV rows | Active PV rows | Active PV MAE (MW) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 35 | 35 | 8.29 | 0 | 0 | 0 | 34 | 6 | 203.40 |
| QLD | 35 | 35 | 6.61 | 0 | 0 | 0 | 34 | 6 | 343.59 |
| VIC | 35 | 35 | 19.82 | 0 | 0 | 0 | 34 | 6 | 43.80 |
| SA | 35 | 35 | 33.90 | 0 | 0 | 0 | 34 | 4 | 24.78 |
| TAS | 35 | 35 | 46.60 | 0 | 0 | 0 | 34 | 6 | 3.13 |

Price comparisons require all six five-minute dispatch prices in a half-hour for every region. The spike threshold is $300/MWh for both forecast and realised means. The rooftop comparison uses AEMO’s later half-hour measurement estimate. Active PV rows have more than 1 MW in either the forecast or the later estimate, so agreement on zero overnight cannot mask daytime error. Missing releases stay unscored. These observations assess the input forecasts only.

## How closely do the household estimates match AEMO?

AEMO’s Q2 2026 comparison used two groups of 10,000 detached homes with less than 20 kW of PV. Its battery group installed between 1 July and 1 December 2025. We approximated this with the July to November installation cohort. The Q3 study covered about 2.4 million meter identifiers and included batteries installed before 1 July 2026. We froze the modelled cohort at June for that check.

For each study we calculated signed imports less exports from 16:00 to 21:00 NEM time. Each site has a copy without a battery and keeps the same underlying load and PV. The study compares distinct groups of real homes. Dwelling type, tariff mix and study weights are not observed in the model.

| Period | Model | Signed gap (kW/home) | Imports only (kW/home) | Model share | AEMO share | Regional MAE (kW/home) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q2 | Passive | 0.733 | 0.735 | 84.2% | 73% | 0.063 |
| Q2 | Tariffs | 0.756 | 0.758 | 86.9% | 73% | 0.085 |
| Q2 | VPP | 0.757 | 0.757 | 86.9% | 73% | 0.086 |
| Q3 | Passive | 0.785 | 0.788 | 96.3% | 74% | — |
| Q3 | Tariffs | 0.794 | 0.797 | 97.4% | 74% | — |
| Q3 | VPP | 0.794 | 0.796 | 97.4% | 74% | — |

### Can rounding explain the difference?

| Study | PV only, implied | PV only, model | With battery, implied | With battery, model |
| --- | ---: | ---: | ---: | ---: |
| Q2 | 0.884 to 1.034 | 0.871 | 0.234 to 0.284 | 0.137 |
| Q3 | 0.872 to 1.020 | 0.815 | 0.222 to 0.270 | 0.030 |

All figures are average evening net imports in kW per home. For Q3, even the bottom of the implied range for a battery home is 0.222 kW. The passive model gives 0.030 kW. The model also starts with too little net demand for PV-only homes relative to this benchmark. Check the no-battery load and evening discharge separately before adjusting participation rates.

The source workbooks were unavailable. These ranges use the published differences and percentages, assuming both refer to the same group means and are rounded to the nearest 0.1 kW and one percentage point. Divide the difference by the fractional reduction to infer PV-only imports, then subtract the difference to infer imports with batteries. The ranges account for rounding alone. They exclude sampling uncertainty and differences between the two populations.

### The four Q2 regional benchmarks

| Region | AEMO (kW/home) | Passive | Tariffs | VPP |
| --- | ---: | ---: | ---: | ---: |
| NSW | 0.7 | 0.777 | 0.798 | 0.799 |
| QLD | 0.9 | 0.914 | 0.929 | 0.930 |
| VIC | 0.5 | 0.615 | 0.651 | 0.651 |
| SA | 0.5 | 0.548 | 0.563 | 0.566 |
| TAS | — | 0.642 | 0.671 | 0.672 |

The AEMO NEM-wide gap is rounded to 0.7 kW per household in both quarters. The model’s high percentage reduction suggests a mismatch in the no-battery evening load, the simulated discharge, the population mix, or a combination. A match on kW alone would miss that problem. These comparisons never tune the correction. Tasmania has no Q2 regional reference.

## What limits response to a price spike?

A price spike is a regional half-hour with an average dispatch price of at least $300/MWh. An alert means the pre-dispatch price crossed that threshold. A simulated action means gross discharge exceeded one quarter of enrolled VPP power. A price alert, a battery action and a confirmed operator dispatch are different events.

### South Australian forecasts on held-out dates

| Lead | High-price rows | Alerts | Hits | False alerts | Recall | Precision | Simulated actions on spikes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5–1 h | 28 | 51 | 7 | 44 | 25.0% | 13.7% | 6 |
| 1.5–3 h | 56 | 240 | 11 | 229 | 19.6% | 4.6% | 3 |
| 3.5–6 h | 84 | 565 | 14 | 551 | 16.7% | 2.5% | 10 |

Across 149 high-price rows without a simulated action, the price forecast missed the threshold in **134**. For 1 more there was insufficient stored energy above reserve in the active segment to sustain the action for half an hour. The remaining 14 had energy available. Export limits, power limits, the next prices and the terminal energy value can still affect the decision. This is a diagnostic of the controller. It does not establish how many real VPP events were missed.

### Matched replay of realised prices

| SA replay | High-price intervals | Above 25% power | Episodes | Started below 20% charge |
| --- | ---: | ---: | ---: | ---: |
| v2 retrospective controller | 250 | 10 | 50 | 41 |
| v3 causal state replay | 250 | 74 | 50 | 1 |

The table uses exactly the same episode starts in both historical runs after the common warm-up. V2 used a retrospective controller. V3’s state reconstruction reacts to the observed price, including a direct high-price rule. More action is partly a design choice. The separate forward model uses issued prices and a six-hour optimiser.

For each episode we restarted a second simulation from the same incoming charge, replaced that episode’s decision prices with $80/MWh, and left later prices and settlement unchanged. The median incremental reduction was 44.5 MWh. The median amount added back in the next six hours was 23.9 MWh and over 24 hours it was 45.8 MWh. Only 27 of 50 complete 24-hour windows had no later spike. Avoid adding overlapping recoveries as though they were observed energy.

## Does the simulated energy balance?

The maximum stored-energy discrepancy, including fleet changes, was **1.64e-11 MWh** across the replay and forecast checks. The tolerance was 1e-06 MWh. Extending both ends of the June query changed the common output by at most 0.000000 in the five regional checks.

Each representative device makes one signed decision. Charging draws first on actual surplus solar. Only the remainder can be grid charging. We apply export constraints, curtailment and import clipping at the household meter before adding sites. Opposite actions at different homes are allowed. Incoming and retiring capacity add or remove stored energy explicitly.

### The five-minute check

| Region | Blocks | Substeps | Local clock | Native price | Total MAE | Maximum gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW | 16,847 | 0.000 | 0.085 | 0.282 | 0.360 | 166.00 |
| QLD | 16,847 | 0.000 | 0.056 | 0.079 | 0.131 | 49.94 |
| VIC | 16,847 | 0.000 | 0.043 | 0.318 | 0.357 | 126.27 |
| SA | 16,847 | 0.000 | 0.031 | 1.007 | 1.031 | 105.13 |
| TAS | 16,847 | 0.000 | 0.002 | 0.006 | 0.008 | 2.04 |

All differences are in MW for the VPP scenario. Each half-hour contains six distinct interval ends. The historical check holds regional rooftop generation and temperature at the enclosing half-hour’s value. It then changes the integration step, site clock and native price in sequence. Absolute contributions can offset one another. This comparison measures sensitivity to time resolution. Neither run has metered battery power as a reference.

### Which assumptions matter most?

| Assumption | NSW | QLD | VIC | SA | TAS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5% more fleet | 10.43 | 6.40 | 5.87 | 3.93 | 0.35 |
| 15% more load | 25.83 | 15.58 | 15.00 | 9.09 | 0.80 |
| 15% less PV | 28.16 | 18.74 | 16.86 | 10.05 | 1.01 |
| No exports allowed | 113.56 | 69.40 | 63.45 | 43.07 | 3.72 |
| 10 pp more reserve | 5.42 | 3.65 | 3.14 | 2.81 | 0.33 |
| VPP inactive | 16.57 | 6.81 | 8.36 | 10.88 | 0.23 |
| Flat $80/MWh path | 12.60 | 4.81 | 5.89 | 8.16 | 0.19 |
| No terminal value | 61.00 | 24.20 | 20.32 | 23.27 | 0.48 |
| No midday take-up | 0.84 | 0.29 | 0.39 | 0.25 | 0.00 |
| Double settlement price | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

Entries are mean absolute shifts in the physical demand effect, in MW. The stress test samples every 37th eligible origin, rotating through all times of day. It also examines days with forecast price spikes separately in the evidence. The alternative setting applies to the state and future path unless it is explicitly a path or settlement shock. Doubling the settlement price changes meter economics without changing dispatch. A zero-export case is an extreme sensitivity.

### Registration delay

Between the two CER releases, the same five regions’ October 2026 registrations changed from **359 to 731 MWh**. The latest release is incomplete evidence about final stock. Applying the pooled ratio once to only its newest month would add 456 MWh to the base estimate. The assumption stays outside the default stock.

| Region | Reference MWh | One-step MWh | Change | Mean shift (MW) | Max shift (MW) |
| --- | ---: | ---: | ---: | ---: | ---: |
| NSW | 8,047 | 8,261 | 2.7% | 4.16 | 6.43 |
| QLD | 4,392 | 4,528 | 3.1% | 3.14 | 4.88 |
| VIC | 4,606 | 4,651 | 1.0% | 1.08 | 1.73 |
| SA | 2,675 | 2,731 | 2.1% | 2.12 | 5.45 |
| TAS | 188 | 192 | 2.4% | 0.11 | 0.16 |

The last two columns refer to the six-hour scenario starting 21 Dec 20:00. The base combines an earlier reconciled fleet with reported additions and a 5% assumption for non-scheme coverage. That uplift has a different purpose from registration delay. One pair of releases cannot identify the full revision curve.

## How the comparison works

| Phase | First decision | Last decision | Scheduled | Matched | Share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 15 Dec 2025 | 31 Mar 2026 | 5,124 | 5,117 | 99.86% |
| Select | 01 Apr 2026 | 31 May 2026 | 2,916 | 2,915 | 99.97% |
| Calibrate | 01 Jun 2026 | 30 Jun 2026 | 1,428 | 1,428 | 100.00% |
| Tune alerts | 01 Jul 2026 | 31 Jul 2026 | 1,476 | 1,476 | 100.00% |
| Evaluate | 01 Aug 2026 | 30 Nov 2026 | 5,844 | 5,844 | 100.00% |

Each decision creates a complete twelve-step forecast in all five regions. Paths crossing the next phase boundary are excluded. The last permissible decision is six hours before the last target. This is a chronological test of v3. V2 research had already examined these dates.

### What information can enter a decision?

| Input | Runs | Candidate origins | Usable paths | Missing | Verified at historical origin |
| --- | ---: | ---: | ---: | ---: | ---: |
| Price | 17,520 | 17,364 | 17,364 | 0 | 0 |
| Rooftop PV | 17,466 | 17,364 | 17,358 | 6 | 0 |
| Demand | 17,807 | 17,364 | 17,364 | 0 | 0 |
| Temperature | 363 | 17,364 | 17,364 | 0 | 0 |

| Input | Median age (min) | 95th percentile | Oldest (min) | Earlier complete run | Quarantined runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Price | 28.2 | 28.8 | 29.1 | 0 | 0 |
| Rooftop PV | 30.0 | 30.0 | 120.0 | 0 | 0 |
| Demand | 28.0 | 28.7 | 86.0 | 2 | 2 |
| Temperature | 1,290.0 | 1,950.0 | 2,010.0 | 0 | 0 |

The input audit includes warm-up and phase buffers. 533 source files supply prices, rooftop forecasts, operational demand forecasts and outcomes, and explicit IFS temperature runs. A complete product comes from one run across the regions and horizon. The selection process quarantined 2 mixed-version bulletins. The earlier-run column counts decisions where the newest nominally available issue lacked a coherent path. A missing price, PV, weather or lagged-demand input can remove the whole path.

Historical pre-dispatch uses a change timestamp and the market sequence as an availability proxy. Market inputs receive a five-minute delay allowance. The 12 UTC IFS weather run receives ten hours and uses one representative location per region. We interpolate hourly temperature within the same run. Older fleet estimates have a 45-day month-close lag and still contain later registration revisions. The historical state uses observed inputs only through one hour before origin, then advances with an earlier issued path. Live forecasts require an actual receipt in addition to the source issue time.

### Site and controller assumptions

Four installation eras contain twelve weighted residential types, five operating groups and a separate commercial type per era. Regional power, energy and reference load and PV weights reconcile to the modelled stock. The default commercial energy fraction is one twenty-first. The model uses 88% round-trip efficiency, 95% maximum charge, a 5 kW residential export limit and heterogeneous reserve levels. Power and energy are not interchangeable.

Tariffs use the local civil midpoint, including daylight saving. Only a scenario fraction has a free midday plan. NSW and south-east Queensland use 11 am to 2 pm and South Australia uses noon to 3 pm from July 2026. Victoria uses 11 am to 2 pm from October. Charging approximates a 24 kWh cap with a conservative 8 kW total import allowance. The assumed ordinary tariff periods and adoption rates are not observations.

An active VPP solves a finite-horizon meter-cost problem with continuous signed actions and a 21-point approximation to future stored-energy value. The illustrative cost inputs are $180/MWh above wholesale for imports, $42/MWh for discharge wear and $125/MWh terminal energy value. The availability assumption is 72% of enrolled residential power. No automatic reserve notice or extra dispatchable-load deduction is applied. No claim about realised operator revenue follows.

### Selection, uncertainty and release

Separate models are estimated for every region and lead band. Persistence, previous-day and previous-week demand, unchanged AEMO and a regularised control model compete as non-battery references. Each physical variant adds impact, time-of-day interactions and change from its first lead to the same control. Demand coefficients and scaling are estimated once on training dates. The lowest selection-period MAE chooses each contender.

June errors set symmetric demand intervals using a finite-sample absolute-error quantile. July sets the alert threshold to maximise F1 subject to a false-positive ceiling. Peak timing, ramp errors, episode precision and recall, false alerts, seasonal and delivery-period results are retained in separate tables. Time dependence means achieved coverage must be checked on later data.

For the numerical screen we require at least 60 evaluation days and 95% matched coverage, a 1% gain over the strongest simpler model, a positive lower bound against the preselected baseline, peak MAE within 2% of the reference, interval coverage within 5 percentage points of target, width no more than 10% larger, recall of at least 60% and a false-positive rate at most 12%. Paired comparisons use 500 seven-day block resamples.

**Decision.** Retain AEMO, keep the physical paths for scenarios and continue recording new vintages. Before another selection exercise, collect diverse seasons of forward demand pairs and independent, representative meter or aggregator observations. First check the evening no-battery load and VPP availability against those observations. Any revised model needs a new, predeclared evaluation period.

## Sources, files and reproduction

- AEMO provides [operational demand](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/operational-demand-data), the [half-hour archives](https://nemweb.com.au/Reports/ARCHIVE/Operational_Demand/), [rooftop PV](https://nemweb.com.au/Reports/ARCHIVE/ROOFTOP_PV/), [pre-dispatch reports](https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/) and [monthly price tables](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/). The cached v2 market panel supplies historical prices, rooftop and weather for the conditional state and resolution checks.
- AEMO’s [Q2 2026 study, pp. 11–12](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q2-2026.pdf#page=11) and [Q3 2026 study, p. 13](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q3-2026.pdf#page=13) provide distinct household references. No household microdata were available to match their samples exactly.
- [Clean Energy Regulator postcode data](https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data) supply month-specific additions. Geography uses a postcode approximation, with ACT in NSW. Earlier installations are inherited from the frozen reconciled fleet.
- ECMWF IFS temperature forecasts were obtained through [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api). Weather data attribution goes to ECMWF and Open-Meteo under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The experiment converts timestamps to NEM time and interpolates to half-hours. The source service has separate usage terms.
- The [Solar Sharer Offer](https://www.energymadeeasy.gov.au/hot-topics/solar-sharer-offer-what-you-need-to-know) and [Victorian Midday Power Saver](https://www.energy.vic.gov.au/households/save-energy-and-money/victorian-midday-power-saver) describe the optional windows and allowances. Regional take-up, reserve, availability, tariff costs and other behavioural inputs are assumptions.

The evidence archive contains the error tables, paired uncertainty, seasonal and delivery-period cuts, demand and price events, diagnostic residuals, stock revisions, scenario shifts and an example forecast with its source runs. It includes file hashes. Large source archives, individual fitted coefficients and prediction panels stay in the local research store.

Run `python -m btm_battery_v3 report` from the repository root to assemble the current validated evidence. For a presentation-only rebuild from the frozen compact files, use `python -m btm_battery_v3.report --render-only`. The local `verify` command checks the model store as well as the report.

[Evidence ZIP](evidence.zip) · [Input and output hashes](manifest.json) · [Execution guide](../../btm_battery_v3/README.md) · [Latest regional example](evidence/latest_issue.csv)
