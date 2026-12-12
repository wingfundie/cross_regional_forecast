# NEM Pre-Dispatch Washouts · 5–11 Dec 2026

QLD1 and NSW1 · Day-ahead pre-dispatch spikes vs. realised five-minute dispatch

5–11 Dec 2026 · NEM time UTC+10

[Desk report](NEM_PD_Washouts_20261205_20261211_Desk_Report.html) · [Evidence explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html)

## Executive Brief & Weekly Washout Summary

> **Partial evidence coverage:** All first-PD and 5-minute dispatch prices are matched; later revision paths and some BESS/VRE fields have documented gaps.

- Across 672 regional half-hours, 52 first forecasts exceeded $300/MWh. In 52 of those half-hours all six dispatch prices finished below $300. The highest of the 4,032 realised prices was $250.00/MWh.
- 6 and 11 December accounted for 99.1% of the two regions’ combined cap difference, giving each region one MW of exposure. The day-ahead estimate applies the strike to each half-hour forecast. The realised comparison applies it to each five-minute price before summing. The difference is a forecast error per MW. It excludes trading costs and premiums.
- Both regions use the first complete pre-dispatch run for the next trading day, issued shortly after 12:30 NEM on the preceding day. Header creation times are historical publication proxies. No contemporaneous receipt log was available, so this is a retrospective reconstruction.
- Across the 37 QLD1 first-run spikes, matched generators moved at least 375 MW per delivery from above to below $300 on average, including 81 MW of coal, 279 MW of gas and 14 MW of hydro. Maximum availability changed by +391 MW and available volume below $300 by +490 MW between the opening offer and interval six.
- Across the 15 NSW1 first-run spikes, matched generators moved at least 393 MW per delivery from above to below $300 on average, including 179 MW of coal, 174 MW of gas and 40 MW of hydro. Maximum availability changed by -476 MW and available volume below $300 by +30 MW between the opening offer and interval six.

| Region | Day-ahead $/MWh | Realised $/MWh | Reduction $/MWh | Implied cap $/MW | Realised cap $/MW | First PD &gt;$300 | All six &lt;$300 | Highest realised $/MWh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLD1 | 689.66 | 93.43 | 596.23 | 96,943.7 | 0 | 37 | 37 | 250 |
| NSW1 | 670.71 | 96.93 | 573.78 | 94,777.18 | 0 | 15 | 15 | 238.01 |

[Evidence Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html) · [Evidence ZIP](evidence.zip) · [Manifest](manifest.json)

## Daily price and cap payout

### Daily Price, Cap Gap & Exceedance Severity

| Trading day | Region | First PD $/MWh | Dispatch $/MWh | Price gap $/MWh | Cap gap $/MW | PD &gt;$300 | PD ≥$1k | PD ≥$5k | PD ≥95% MPC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-05 | QLD1 | 98.52 | 83.66 | +14.86 | 72.5 | 1 | 0 | 0 | 0 |
| 2026-12-05 | NSW1 | 86.95 | 98.8 | -11.85 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-06 | QLD1 | 954.58 | 74.54 | +880.04 | 20,811.01 | 6 | 2 | 2 | 0 |
| 2026-12-06 | NSW1 | 1,012.13 | 101.24 | +910.89 | 22,070.6 | 6 | 5 | 2 | 0 |
| 2026-12-07 | QLD1 | 112.97 | 104.59 | +8.38 | 287.94 | 2 | 0 | 0 | 0 |
| 2026-12-07 | NSW1 | 99.13 | 108.61 | -9.48 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-08 | QLD1 | 68.51 | 53.12 | +15.38 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-08 | NSW1 | 67.38 | 55.36 | +12.02 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-09 | QLD1 | 150.76 | 82.29 | +68.47 | 611.39 | 8 | 0 | 0 | 0 |
| 2026-12-09 | NSW1 | 115.96 | 72.01 | +43.95 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-10 | QLD1 | 181.12 | 114.87 | +66.25 | 736.69 | 8 | 0 | 0 | 0 |
| 2026-12-10 | NSW1 | 130.15 | 106.5 | +23.65 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-11 | QLD1 | 3,261.14 | 140.92 | +3,120.23 | 74,424.18 | 12 | 7 | 7 | 3 |
| 2026-12-11 | NSW1 | 3,183.29 | 135.99 | +3,047.3 | 72,706.59 | 9 | 7 | 7 | 3 |

## Why Spikes Washed Out: Supply Stacks, Batteries & Fundamentals

### QLD1 Fleet Stack Shift (Mean MW / Spike HH)

| Fuel | Units | PD &lt;$300 MW | Int6 &lt;$300 MW | Repriced MW | PD Cleared MW | Disp Cleared MW | Contribution |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gas | 17 | 529.3 | 940.7 | 279.3 | 742.7 | 885.8 | Major Contributor · Repriced +279 &amp; Avail +284 |
| Coal | 22 | 5,536.3 | 5,669.5 | 81.1 | 5,518.7 | 5,541.1 | Major Contributor · Repriced +81 &amp; Avail +113 |
| Hydro | 8 | 648.7 | 594.1 | 14.2 | 604.1 | 413.8 | Tightened · -55 MW &lt;$300 Supply |
| Liquid | 3 | 0 | 0 | 0 | 1.3 | 0 | Static · Parked Near Cap |

**QLD1 BESS (16 units, PD offer direction ambiguous):** Int-6 Avail 2,369.7 MW (1,550.9 MW <$300), Cleared surge 569.7 → 798.9 MW (+229.2 MW).

### NSW1 Fleet Stack Shift (Mean MW / Spike HH)

| Fuel | Units | PD &lt;$300 MW | Int6 &lt;$300 MW | Repriced MW | PD Cleared MW | Disp Cleared MW | Contribution |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gas | 13 | 21 | 152.1 | 174.1 | 66.2 | 152.1 | Major Contributor · 7× Cheap Supply (+131 MW) |
| Coal | 12 | 6,227.3 | 6,002 | 179.3 | 6,251.3 | 5,854.1 | Mixed · +179 MW Repriced, Avail -393 MW |
| Hydro | 6 | 1,750.7 | 1,875.1 | 40 | 993.8 | 1,100.8 | Contributor · +40 MW Repriced &lt;$300 |
| Liquid | 1 | 0 | 0 | 0 | 17.3 | 0 | Static · Parked Near Cap |

**NSW1 BESS (18 units, PD offer direction ambiguous):** Int-6 Avail 2,961.7 MW (2,254.6 MW <$300), Cleared surge 933.5 → 1,478.6 MW (+545.1 MW).

### Event-Day Drivers

| Day | Region | Spikes | Cap gap $/MW | Repriced MW | Coal | Gas | Hydro | &lt;$300 Avail Δ | Max Avail Δ | Cleared Δ | Demand relief | VRE relief | Import relief |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-05 | QLD1 | 1 | 72.5 | 0 | 0 | 0 | 0 | +462 | +484 | +102 | +17.78 | +279.97 | -696.27 |
| 2026-12-06 | NSW1 | 6 | 22,070.6 | 533.33 | 433.33 | 0 | 100 | -305 | -859.83 | -329.86 | -17.61 | -86.26 | -75.48 |
| 2026-12-06 | QLD1 | 6 | 20,811.01 | 30 | 30 | 0 | 0 | +457 | +490 | -210.81 | -142.26 | +345.83 | -163.19 |
| 2026-12-07 | QLD1 | 2 | 287.94 | 163 | 70 | 93 | 0 | -328 | -239 | -564.57 | -155.54 | +20.98 | -103.61 |
| 2026-12-09 | QLD1 | 8 | 611.39 | 583.25 | 53.75 | 529.5 | 0 | +872.88 | +970.75 | +344.39 | -297.26 | +184.66 | -595.19 |
| 2026-12-10 | QLD1 | 8 | 736.69 | 491.5 | 65 | 360.88 | 65.62 | +350.25 | +25.12 | -40.82 | -47.08 | -268.79 | -111.13 |
| 2026-12-11 | NSW1 | 9 | 72,706.59 | 300.22 | 10 | 290.22 | 0 | +253.78 | -219.56 | -149.44 | +141.15 | Unavailable | -333.14 |
| 2026-12-11 | QLD1 | 12 | 74,424.18 | 396.17 | 144.17 | 252 | 0 | +483.17 | +295.17 | -91.79 | -206.83 | Unavailable | -13.57 |

### Spike vs. Quiet-Period Controls

| Region | Matched pairs | Distinct controls | Spike repriced MW | Quiet repriced MW | Spike &lt;$300 Δ MW | Quiet &lt;$300 Δ MW | Spike vs. Quiet Lift MW |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLD1 | 45 | 22 | 369.33 | 183.78 | +461.67 | +159.36 | +302.31 |
| NSW1 | 20 | 16 | 322.1 | 90.5 | -8.5 | -111.2 | +102.7 |

## Reversal Timing & Flagship Delivery Cases

### Reversal Timing

| Region | Delivery end | First PD $/MWh | Washout lead | Bid − Reversal (min) | Order | Units | Released MW |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLD1 | 2026-12-06 18:30:00 | 986.1 | -12.5h | +163.8 | after | 4 | 40 |
| QLD1 | 2026-12-06 19:00:00 | 20,000 | -10.5h | +14 | after | 4 | 40 |
| QLD1 | 2026-12-06 19:30:00 | 20,000 | -11.0h | +14 | after | 4 | 40 |
| QLD1 | 2026-12-06 20:00:00 | 986.1 | -13.0h | +103.8 | after | 4 | 40 |
| QLD1 | 2026-12-06 20:30:00 | 950 | -12.0h | +14 | after | 1 | 10 |
| QLD1 | 2026-12-06 21:00:00 | 499.8 | -15.0h | +163.8 | after | 1 | 10 |
| NSW1 | 2026-12-06 18:30:00 | 1,003.7 | -12.5h | +119.2 | after | 5 | 720 |
| NSW1 | 2026-12-06 19:00:00 | 21,440.4 | -9.0h | -120.4 | before | 5 | 520 |
| NSW1 | 2026-12-06 19:30:00 | 20,927.6 | -11.0h | -30.7 | before | 5 | 520 |
| NSW1 | 2026-12-06 20:00:00 | 1,028 | -13.0h | +59.1 | after | 5 | 520 |
| NSW1 | 2026-12-06 20:30:00 | 1,012 | -12.0h | +72.9 | after | 4 | 400 |
| NSW1 | 2026-12-06 21:00:00 | 529.5 | -14.5h | +89.1 | after | 5 | 520 |
| QLD1 | 2026-12-07 19:00:00 | 676.1 | -16.0h | +325.4 | after | 6 | 173 |
| QLD1 | 2026-12-07 19:30:00 | 499.8 | -16.0h | +295.3 | after | 5 | 153 |
| QLD1 | 2026-12-09 19:00:00 | 499.8 | -16.5h | +429.3 | after | 2 | 390 |
| QLD1 | 2026-12-09 19:30:00 | 950 | -17.0h | +429.3 | after | 2 | 390 |
| QLD1 | 2026-12-09 20:00:00 | 499.8 | -11.5h | +69.9 | after | 2 | 390 |
| QLD1 | 2026-12-09 20:30:00 | 333.9 | -16.5h | +339.5 | after | 2 | 390 |
| QLD1 | 2026-12-09 21:00:00 | 329.2 | -20.5h | -374.9 | before | 3 | 500 |
| QLD1 | 2026-12-09 21:30:00 | 332.9 | -19.0h | -494.9 | before | 4 | 560 |
| QLD1 | 2026-12-09 22:00:00 | 338.2 | -19.5h | -494.9 | before | 5 | 1,073 |
| QLD1 | 2026-12-09 22:30:00 | 339 | -16.5h | +166.9 | after | 6 | 973 |

### QLD1 · 2026-12-11 19:00

The first forecast was $23,200.00/MWh. The six prices averaged $213.07/MWh and peaked at $230.81/MWh. This half-hour accounted for $11,450.00/MW of the daily cap difference. Incomplete revisions prevent a reliable washout time. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +445 MW. At least 339 MW moved from above to below $300 within individual ladders. The largest such move was BRAEMAR7 (B2PS, 160 MW). The largest change in available volume below $300 came from GSTONE6 (CS Energy, coal) at -280 MW. Its maximum availability changed by -280 MW. Changes in regional conditions, with positive values indicating relief, were demand -161 MW, import +534 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-11&region=QLD1&target=2026-12-11+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW |
| --- | --- | --- | --- | --- | --- |
| 2026-12-11 19:00:00 | incomplete revisions | 23,200 | 213.07 | 230.81 | 11,450 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-11 18:35:00 | Unavailable | Unavailable | 183.61 |
| 2026-12-11 18:40:00 | Unavailable | Unavailable | 182 |
| 2026-12-11 18:45:00 | Unavailable | Unavailable | 227.31 |
| 2026-12-11 18:50:00 | Unavailable | Unavailable | 228.79 |
| 2026-12-11 18:55:00 | Unavailable | Unavailable | 230.81 |
| 2026-12-11 19:00:00 | Unavailable | Unavailable | 225.89 |

#### Fundamentals

| Anchor | Demand relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- |
| first | -160.78 | +533.9 | 9,340.43 | 9,501.21 | missing p5_demand, p5_vre_uigf, p5_net_import, after_vre_uigf |
| peak | Unavailable | Unavailable | Unavailable | 9,501.21 | missing before_demand, before_vre_uigf, before_net_import, p5_demand, p5_vre_uigf, p5_net_import, after_vre_uigf |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | -255 | Unavailable | Unavailable | 687.03 | Unavailable | N^^Q_NIL_MPP_2, F_Q++NIL_R6 |
| first | Directlink | 0 | Unavailable | Unavailable | 24.21 | Unavailable | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |

### NSW1 · 2026-12-11 19:00

The first forecast was $23,000.00/MWh. The six prices averaged $190.14/MWh and peaked at $205.27/MWh. This half-hour accounted for $11,350.00/MW of the daily cap difference. Incomplete revisions prevent a reliable washout time. Across 32 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +256 MW. At least 203 MW moved from above to below $300 within individual ladders. The largest such move was URANQ13 (Origin, 173 MW). The largest change in available volume below $300 came from URANQ13 (Origin, gas) at +157 MW. Its maximum availability changed by +11 MW. Changes in regional conditions, with positive values indicating relief, were demand +290 MW, import -943 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-11&region=NSW1&target=2026-12-11+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW |
| --- | --- | --- | --- | --- | --- |
| 2026-12-11 19:00:00 | incomplete revisions | 23,000 | 190.14 | 205.27 | 11,350 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-11 18:35:00 | Unavailable | Unavailable | 166.67 |
| 2026-12-11 18:40:00 | Unavailable | Unavailable | 166.67 |
| 2026-12-11 18:45:00 | Unavailable | Unavailable | 200.75 |
| 2026-12-11 18:50:00 | Unavailable | Unavailable | 200.75 |
| 2026-12-11 18:55:00 | Unavailable | Unavailable | 205.27 |
| 2026-12-11 19:00:00 | Unavailable | Unavailable | 200.75 |

#### Fundamentals

| Anchor | Demand relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- |
| first | +290.44 | -942.87 | 9,964.96 | 9,674.52 | missing p5_demand, p5_vre_uigf, p5_net_import, after_vre_uigf |
| peak | Unavailable | Unavailable | Unavailable | 9,674.52 | missing before_demand, before_vre_uigf, before_net_import, p5_demand, p5_vre_uigf, p5_net_import, after_vre_uigf |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 255 | Unavailable | Unavailable | 1,103 | Unavailable | F_Q++NIL_R6, N^^Q_NIL_MPP_2 |
| first | Directlink | -0 | Unavailable | Unavailable | 201.6 | Unavailable | Q&gt;NIL_757_758_ECS, N&gt;NIL_LSDU |
| first | VNI | 652.64 | Unavailable | Unavailable | 652.64 | Unavailable | V^^N_CNCW_1, N^^N_NIL_LTWG |
| first | EnergyConnect | -18.43 | Unavailable | Unavailable | -18.43 | Unavailable | N::N_CNCW_2, N^^N_NIL_LTWG |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N::N_CNCW_2 | interconnector limit setter | -23,265.5 | 2,495.04 | Yes | 0 | 0 |
| first | N^^N_NIL_LTWG | interconnector limit setter | -24,167.45 | -1,154.82 | Yes | 0 | 0 |
| first | V^^N_CNCW_1 | interconnector limit setter | -41,470.16 | 185.85 | Yes | 0 | 0 |

### NSW1 · 2026-12-06 19:00

The first forecast was $21,440.38/MWh. The six prices averaged $177.61/MWh and peaked at $195.19/MWh. This half-hour accounted for $10,570.19/MW of the daily cap difference. The final sustained move below $300 began at 2026-12-06 10:01:18 NEM. The forecast had returned above the strike 5 times. Among matched generators with a net release, the earliest observed downward crossing in a submitted bid was at 2026-12-06 08:00:52 NEM, before the sustained price reversal. Across 32 matched generator-side offers, volume below $300 after applying each unit’s availability changed by -450 MW. At least 520 MW moved from above to below $300 within individual ladders. The largest such move was MP1 (EnergyAustralia, 130 MW). The largest change in available volume below $300 came from BW01 (AGL, coal) at -660 MW. Its maximum availability changed by -660 MW. Changes in regional conditions, with positive values indicating relief, were demand +66 MW, VRE -163 MW, import -350 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-06&region=NSW1&target=2026-12-06+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Peak PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW | Durable washout issue | Washout lead min | Reappearances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-06 19:00:00 | transient | 21,440.38 | 23,000 | 177.61 | 195.19 | 10,570.19 | 2026-12-06 10:01:18 | 508.7 | 5 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-06 18:35:00 | 190.56 | Unavailable | 191.78 |
| 2026-12-06 18:40:00 | 175.16 | Unavailable | 174.72 |
| 2026-12-06 18:45:00 | 195.19 | Unavailable | 195.19 |
| 2026-12-06 18:50:00 | 156.99 | Unavailable | 156.99 |
| 2026-12-06 18:55:00 | 157.48 | Unavailable | 156.99 |
| 2026-12-06 19:00:00 | 190.57 | Unavailable | 190 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | +65.89 | -162.89 | -350.2 | 11,016.61 | 10,950.72 | matched |
| peak | +44.06 | -164.42 | -439.14 | 10,994.78 | 10,950.72 | matched |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 606.65 | 658.83 | +52.18 | 1,114 | 1,103 | F_Q++NIL_R6, N&gt;&gt;NIL_83_84_CLOSE |
| first | Directlink | 17 | 23.67 | +6.67 | 201.6 | 96.7 | Q&gt;NIL_757_758_ECS, N&gt;NIL_LSDU |
| first | VNI | 624.2 | 609.21 | -14.99 | 624.2 | 449.59 | N::N_CNCW_2, N^^N_NIL_LTWG |
| first | EnergyConnect | 146.27 | -230.25 | -376.53 | 146.27 | -316.36 | N::N_CNCW_2, N^^N_NIL_LTWG |
| peak | QNI | 765.81 | 658.83 | -106.97 | 1,114 | 1,103 | F_Q++NIL_R6, N&gt;&gt;NIL_33_34 |
| peak | Directlink | 25 | 23.67 | -1.33 | 201.6 | 96.7 | Q&gt;NIL_757_758_ECS, N&gt;NIL_LSDU |
| peak | VNI | 648.03 | 609.21 | -38.82 | 648.03 | 449.59 | V^^N_CNCW_1, N^^N_NIL_LTWG |
| peak | EnergyConnect | 53.04 | -230.25 | -283.3 | 53.04 | -316.36 | N::N_CNCW_2, S&gt;&gt;BRTW_BWPA_WTTP |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N::N_CNCW_2 | interconnector limit setter | -21,710.07 | 2,575.73 | Yes | 6 | 6 |
| first | N^^N_NIL_LTWG | interconnector limit setter | -2,420.36 | -1,141.8 | Yes | 6 | 5 |
| first | S&gt;&gt;BRTW_BWPA_WTTP | interconnector limit setter | -1,329.55 | 627.49 | Yes | 2 | 0 |
| first | V^^N_CNCW_1 | interconnector limit setter | 0 | 218.37 | No | 0 | 2 |
| peak | N::N_CNCW_2 | interconnector limit setter | -24,415.05 | 2,570.88 | Yes | 6 | 6 |
| peak | N^^N_NIL_LTWG | interconnector limit setter | -25,351.1 | -1,161.71 | Yes | 6 | 5 |
| peak | S&gt;&gt;BRTW_BWPA_WTTP | interconnector limit setter | -16,682.79 | 613.25 | Yes | 2 | 0 |
| peak | V^^N_CNCW_1 | interconnector limit setter | -39,270.33 | 180.72 | Yes | 0 | 2 |

### QLD1 · 2026-12-06 19:00

The first forecast was $20,000.00/MWh. The six prices averaged $164.10/MWh and peaked at $174.73/MWh. This half-hour accounted for $9,850.00/MW of the daily cap difference. The final sustained move below $300 began at 2026-12-06 08:31:32 NEM. The forecast had returned above the strike 4 times. Among matched generators with a net release, the earliest observed downward crossing in a submitted bid was at 2026-12-06 08:45:34 NEM, after the sustained price reversal. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +435 MW. At least 40 MW moved from above to below $300 within individual ladders. The largest such move was GSTONE2 (CS Energy, 10 MW). The largest change in available volume below $300 came from DDPS1 (Origin, gas) at +405 MW. Its maximum availability changed by +405 MW. Changes in regional conditions, with positive values indicating relief, were demand -100 MW, VRE +254 MW, import -62 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-06&region=QLD1&target=2026-12-06+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Peak PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW | Durable washout issue | Washout lead min | Reappearances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-06 19:00:00 | transient | 20,000 | 20,780.87 | 164.1 | 174.73 | 9,850 | 2026-12-06 08:31:32 | 598.47 | 4 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-06 18:35:00 | 174.73 | Unavailable | 174.73 |
| 2026-12-06 18:40:00 | 160.5 | Unavailable | 160.45 |
| 2026-12-06 18:45:00 | 174.73 | Unavailable | 174.73 |
| 2026-12-06 18:50:00 | 149.99 | Unavailable | 150 |
| 2026-12-06 18:55:00 | 149.99 | Unavailable | 149.99 |
| 2026-12-06 19:00:00 | 174.73 | Unavailable | 174.73 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | -99.78 | +254.2 | -61.51 | 8,590.61 | 8,690.39 | matched |
| peak | -105.28 | +252.43 | +113.44 | 8,585.11 | 8,690.39 | matched |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | -606.65 | -658.83 | -52.18 | 652.01 | 575.04 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R6 |
| first | Directlink | -17 | -23.67 | -6.67 | 24.16 | 27.92 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |
| peak | QNI | -765.81 | -658.83 | +106.97 | 544.1 | 575.04 | N&gt;&gt;NIL_33_34, F_Q++NIL_R6 |
| peak | Directlink | -25 | -23.67 | +1.33 | 24.71 | 27.92 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |

### QLD1 · 2026-12-10 19:30

The first forecast was $950.00/MWh. The six prices averaged $192.22/MWh and peaked at $237.95/MWh. This half-hour accounted for $325.00/MW of the daily cap difference. Incomplete revisions prevent a reliable washout time. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +367 MW. At least 497 MW moved from above to below $300 within individual ladders. The largest such move was OAKEY1 (ERMPOWER, 173 MW). The largest change in available volume below $300 came from OAKEY1 (ERMPOWER, gas) at +156 MW. Its maximum availability changed by +2 MW. Changes in regional conditions, with positive values indicating relief, were demand -20 MW, VRE -452 MW, import -248 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-10&region=QLD1&target=2026-12-10+19%3A30%3A00)

| Delivery end | Outcome | First PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW |
| --- | --- | --- | --- | --- | --- |
| 2026-12-10 19:30:00 | incomplete revisions | 950 | 192.22 | 237.95 | 325 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-10 19:05:00 | 246.82 | Unavailable | 237.95 |
| 2026-12-10 19:10:00 | 198.81 | Unavailable | 187.98 |
| 2026-12-10 19:15:00 | 180.64 | Unavailable | 180.64 |
| 2026-12-10 19:20:00 | 178.33 | Unavailable | 178.33 |
| 2026-12-10 19:25:00 | 182 | Unavailable | 182 |
| 2026-12-10 19:30:00 | 185.18 | Unavailable | 186.41 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | -20.41 | -451.77 | -247.78 | 9,224.05 | 9,244.46 | matched |
| peak | Unavailable | Unavailable | Unavailable | Unavailable | 9,244.46 | missing before_demand, before_vre_uigf, before_net_import |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 767.55 | 500.68 | -266.87 | 767.55 | 692.06 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R6 |
| first | Directlink | 28.12 | 20.81 | -7.31 | 28.12 | 17.42 | N^^Q_NIL_MPP_2, Q&gt;NIL_757_758_ECS |
| peak | QNI | Unavailable | 500.68 | Unavailable | Unavailable | 692.06 | Unavailable |
| peak | Directlink | Unavailable | 20.81 | Unavailable | Unavailable | 17.42 | Unavailable |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -299.45 | 627.54 | Yes | 0 | 0 |
| first | N&gt;NIL_LSDU | interconnector limit setter | -211.45 | 28.12 | Yes | 1 | 6 |
| first | N^^Q_NIL_MPP_2 | interconnector limit setter | -224.67 | 1,235.78 | Yes | 0 | 0 |
| peak | N&gt;NIL_LSDU | interconnector limit setter | Unavailable | Unavailable | Unavailable | 1 | 6 |

### QLD1 · 2026-12-09 19:30

The first forecast was $950.00/MWh. The six prices averaged $109.97/MWh and peaked at $117.55/MWh. This half-hour accounted for $325.00/MW of the daily cap difference. The final sustained move below $300 began at 2026-12-09 02:32:24 NEM. The forecast had returned above the strike 2 times. Among matched generators with a net release, the earliest observed downward crossing in a submitted bid was at 2026-12-09 09:41:40 NEM, after the sustained price reversal. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +798 MW. At least 390 MW moved from above to below $300 within individual ladders. The largest such move was SWAN_E (CleanCo, 360 MW). The largest change in available volume below $300 came from SWAN_E (CleanCo, gas) at +335 MW. Its maximum availability changed by +335 MW. Changes in regional conditions, with positive values indicating relief, were demand -373 MW, VRE +708 MW, import -726 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-09&region=QLD1&target=2026-12-09+19%3A30%3A00)

| Delivery end | Outcome | First PD $/MWh | Peak PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW | Durable washout issue | Washout lead min | Reappearances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-09 19:30:00 | transient | 950 | 20,212.18 | 109.97 | 117.55 | 325 | 2026-12-09 02:32:24 | 987.6 | 2 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-09 19:05:00 | 116 | Unavailable | 115.32 |
| 2026-12-09 19:10:00 | 105.1 | Unavailable | 104.73 |
| 2026-12-09 19:15:00 | 118.46 | Unavailable | 117.55 |
| 2026-12-09 19:20:00 | 104.73 | Unavailable | 104.73 |
| 2026-12-09 19:25:00 | 116.49 | Unavailable | 116.49 |
| 2026-12-09 19:30:00 | 101 | Unavailable | 101 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | -373.43 | +707.64 | -725.57 | 8,394.18 | 8,767.61 | matched |
| peak | -329.62 | +756.12 | -61 | 8,437.99 | 8,767.61 | matched |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 743.86 | 1.65 | -742.2 | 743.86 | 524.15 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R6 |
| first | Directlink | 40.26 | 10 | -30.26 | 40.26 | 28.66 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |
| peak | QNI | 62.42 | 1.65 | -60.77 | 724.48 | 524.15 | N::Q_LDTM_LDTW, F_Q++NIL_R5 |
| peak | Directlink | 9 | 10 | +1 | 40.55 | 28.66 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -314.24 | 654.47 | Yes | 0 | 0 |
| first | N&gt;NIL_LSDU | interconnector limit setter | -56.57 | 40.26 | Yes | 0 | 0 |

### QLD1 · 2026-12-07 19:00

The first forecast was $676.08/MWh. The six prices averaged $172.87/MWh and peaked at $174.73/MWh. This half-hour accounted for $188.04/MW of the daily cap difference. The final sustained move below $300 began at 2026-12-07 03:02:00 NEM. The forecast had returned above the strike 5 times. Among matched generators with a net release, the earliest observed downward crossing in a submitted bid was at 2026-12-07 08:27:21 NEM, after the sustained price reversal. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by -317 MW. At least 173 MW moved from above to below $300 within individual ladders. The largest such move was BRAEMAR1 (NEWGEN, 56 MW). The largest change in available volume below $300 came from GSTONE4 (CS Energy, coal) at -260 MW. Its maximum availability changed by -270 MW. Changes in regional conditions, with positive values indicating relief, were demand -171 MW, VRE +28 MW, import -57 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-07&region=QLD1&target=2026-12-07+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Peak PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW | Durable washout issue | Washout lead min | Reappearances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 19:00:00 | transient | 676.08 | 676.08 | 172.87 | 174.73 | 188.04 | 2026-12-07 03:02:00 | 928 | 5 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-07 18:35:00 | 164.05 | Unavailable | 164.05 |
| 2026-12-07 18:40:00 | 174.5 | Unavailable | 174.5 |
| 2026-12-07 18:45:00 | 174.5 | Unavailable | 174.5 |
| 2026-12-07 18:50:00 | 174.73 | Unavailable | 174.73 |
| 2026-12-07 18:55:00 | 180.47 | Unavailable | 174.73 |
| 2026-12-07 19:00:00 | 177.93 | Unavailable | 174.73 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | -170.67 | +28.03 | -57.31 | 9,244.76 | 9,415.43 | matched |
| peak | -170.67 | +28.03 | -57.31 | 9,244.76 | 9,415.43 | matched |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 730.54 | 684.38 | -46.17 | 730.54 | 826.58 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R5 |
| first | Directlink | 38.59 | 22.47 | -16.12 | 38.59 | 14.62 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |
| peak | QNI | 730.54 | 684.38 | -46.17 | 730.54 | 826.58 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R5 |
| peak | Directlink | 38.59 | 22.47 | -16.12 | 38.59 | 14.62 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -435.62 | 529.57 | Yes | 0 | 0 |
| first | N&gt;NIL_LSDU | interconnector limit setter | -36.12 | 38.59 | Yes | 6 | 6 |
| peak | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -435.62 | 529.57 | Yes | 0 | 0 |
| peak | N&gt;NIL_LSDU | interconnector limit setter | -36.12 | 38.59 | Yes | 6 | 6 |

### QLD1 · 2026-12-05 19:00

The first forecast was $445.00/MWh. The six prices averaged $131.80/MWh and peaked at $158.81/MWh. This half-hour accounted for $72.50/MW of the daily cap difference. The final sustained move below $300 began at 2026-12-04 13:32:50 NEM. Across 50 matched generator-side offers, volume below $300 after applying each unit’s availability changed by +462 MW. At least 0 MW moved from above to below $300 within individual ladders. The largest change in available volume below $300 came from DDPS1 (Origin, gas) at +438 MW. Its maximum availability changed by +438 MW. Changes in regional conditions, with positive values indicating relief, were demand +18 MW, VRE +280 MW, import -696 MW.

[Inspect delivery in Explorer](NEM_PD_Washouts_20261205_20261211_Evidence_Explorer.html?view=inspector&day=2026-12-05&region=QLD1&target=2026-12-05+19%3A00%3A00)

| Delivery end | Outcome | First PD $/MWh | Peak PD $/MWh | Dispatch mean $/MWh | Dispatch max $/MWh | Cap impact $/MW | Durable washout issue | Washout lead min | Reappearances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-05 19:00:00 | early | 445 | 445 | 131.8 | 158.81 | 72.5 | 2026-12-04 13:32:50 | 1,737.17 | 0 |

#### Native five-minute prices

| Interval end | Final P5 $/MWh | P5 issue | Dispatch $/MWh |
| --- | --- | --- | --- |
| 2026-12-05 18:35:00 | 128.81 | Unavailable | 128.81 |
| 2026-12-05 18:40:00 | 158.81 | Unavailable | 158.81 |
| 2026-12-05 18:45:00 | 125.51 | Unavailable | 125.8 |
| 2026-12-05 18:50:00 | 117.55 | Unavailable | 116.49 |
| 2026-12-05 18:55:00 | 123.72 | Unavailable | 121.48 |
| 2026-12-05 19:00:00 | 139.4 | Unavailable | 139.4 |

#### Fundamentals

| Anchor | Demand relief MW | VRE relief MW | Import relief MW | PD demand MW | Dispatch demand MW | Status |
| --- | --- | --- | --- | --- | --- | --- |
| first | +17.78 | +279.97 | -696.27 | 8,427.68 | 8,409.9 | matched |
| peak | +17.78 | +279.97 | -696.27 | 8,427.68 | 8,409.9 | matched |

#### Interconnectors

| Anchor | Interconnector | PD net import MW | Dispatch net import MW | Import relief MW | PD import limit MW | Tight disp limit MW | PD limit equations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | QNI | 511.43 | -186.3 | -697.73 | 511.43 | 620.75 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R5 |
| first | Directlink | 28.81 | 0 | -28.81 | 28.81 | 37.77 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |
| peak | QNI | 511.43 | -186.3 | -697.73 | 511.43 | 620.75 | N&gt;&gt;NIL_83_84_CLOSE, F_Q++NIL_R5 |
| peak | Directlink | 28.81 | 0 | -28.81 | 28.81 | 37.77 | N&gt;NIL_LSDU, Q&gt;NIL_757_758_ECS |

#### Constraints

| Anchor | Equation | Relevance | PD marginal $/MW | PD RHS | PD binding | P5 binding /6 | Disp binding /6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -204.54 | 482.33 | Yes | 0 | 0 |
| first | N&gt;NIL_LSDU | interconnector limit setter | -14.31 | 28.81 | Yes | 0 | 0 |
| peak | N&gt;&gt;NIL_83_84_CLOSE | interconnector limit setter | -204.54 | 482.33 | Yes | 0 | 0 |
| peak | N&gt;NIL_LSDU | interconnector limit setter | -14.31 | 28.81 | Yes | 0 | 0 |


## Rebid Reason Themes, Portfolio Ledger & Controls

### Rebid Reason Themes

| Theme | Marked rows | Control rows | Total | Most frequent submitted reason |
| --- | --- | --- | --- | --- |
| Plant / Outage &amp; Capability | 999 | 397 | 1,396 | UPDATE CAPABILITY PARAMETERS FOR CHANGE TO OUTAGE PLAN/PLANT CONDITIONS/FUEL SUPPLY |
| Other / General Rebid | 523 | 301 | 824 | Turbine -Vibration-SL |
| PD Price / Forecast Response | 505 | 188 | 693 | Response to PD conditions |
| P5 / Market-Condition Auto-Rebid | 235 | 196 | 431 | Market condition changed--SL QLD1 DI 09-12-2026 19:15:00 demand 8870.45MW vs P5 demand 8780.24 @ P5 RUN 09-12-2026 19:10 |
| Ambient / Fuel / Thermal Limit | 187 | 17 | 204 | Poor Coal CV - SL |
| Contract / Portfolio Position | 85 | 35 | 120 | Portfolio rearrangement -Reduction in portfolio availability-SL |

### Portfolio Offers Summary (Summed Marked Observations)

| Region | Portfolio | Technology | Anchor | Matched rows | Units | Released MW | Redistributed MW | &lt;$300 Δ MW | Floor Δ MW | Avail. Δ MW | Side | Above $300 Δ MW | Near cap Δ MW | At $300 Δ MW | Available below $300 Δ MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLD1 | CleanCo | gas | first | 45 | 1 | 3,600 | 3,600 | +3,600 | 1,050 | +3,410 | GEN | -3,600 | -3,600 | 0 | +3,410 |
| QLD1 | B2PS | gas | first | 135 | 3 | 3,370 | 3,370 | +3,370 | 0 | -335 | GEN | -3,370 | 0 | 0 | +3,194 |
| NSW1 | Origin | gas | first | 80 | 4 | 2,422 | 2,422 | +2,422 | 0 | -814 | GEN | -2,422 | 0 | 0 | +2,130 |
| QLD1 | Stanwell | coal | first | 405 | 9 | 1,890 | 2,235 | +1,595 | 0 | +569 | GEN | -1,595 | -705 | 0 | +1,179 |
| QLD1 | Origin | gas | first | 135 | 3 | 1,852 | 2,082 | +1,837 | 0 | +7,878 | GEN | -1,837 | -1,837 | 0 | +8,025 |
| NSW1 | EnergyAustralia | coal | first | 40 | 2 | 1,820 | 8,950 | +1,820 | 0 | -350 | GEN | -1,820 | -1,820 | 0 | +1,260 |
| QLD1 | NEWGEN | gas | first | 135 | 3 | 1,741 | 4,194 | +1,741 | 0 | -12 | GEN | -1,741 | 27 | 0 | +1,741 |
| QLD1 | CS Energy | coal | first | 405 | 9 | 1,380 | 5,640 | +1,310 | 0 | +4,630 | GEN | -1,310 | 0 | 0 | +4,730 |
| NSW1 | DELTA | coal | first | 40 | 2 | 1,130 | 4,640 | +1,130 | 0 | -40 | GEN | -1,130 | -1,130 | 0 | +1,130 |
| QLD1 | CLEANCO | hydro | first | 360 | 8 | 810 | 9,653 | -3,010 | 0 | -296 | GEN | 3,050 | 210 | 0 | -2,912 |
| QLD1 | ERMPOWER | gas | first | 90 | 2 | 692 | 1,052 | +692 | 0 | +1,244 | GEN | -692 | -752 | 0 | +621 |
| NSW1 | Origin | hydro | first | 20 | 1 | 640 | 640 | +640 | 0 | -880 | GEN | -640 | -640 | 0 | +160 |
| QLD1 | EEQGEN | gas | first | 45 | 1 | 555 | 555 | +555 | 0 | +555 | GEN | -555 | 0 | 0 | +555 |
| QLD1 | QGCSALE1 | gas | first | 45 | 1 | 410 | 410 | +410 | 0 | +410 | GEN | -410 | -410 | 0 | +410 |
| QLD1 | CAPTPL | coal | first | 90 | 2 | 320 | 586 | +204 | 0 | +58 | GEN | -204 | 0 | 0 | +204 |
| NSW1 | Snowy Hydro | hydro | first | 80 | 4 | 240 | 16,098 | +1,895 | 0 | +7 | GEN | -300 | 0 | 0 | +1,676 |

### Retained Controls

| Control day | Region | Control interval | Matched spike | Control 1st PD | Control disp mean |
| --- | --- | --- | --- | --- | --- |
| 2026-12-08 | QLD1 | 2026-12-08 19:00:00 | 2026-12-05 19:00:00 | 129.83 | 98.89 |
| 2026-12-06 | QLD1 | 2026-12-06 23:30:00 | 2026-12-05 23:30:00 | 105.1 | 103.54 |
| 2026-12-05 | QLD1 | 2026-12-05 18:30:00 | 2026-12-06 18:30:00 | 230.74 | 137.87 |
| 2026-12-08 | QLD1 | 2026-12-08 19:00:00 | 2026-12-06 19:00:00 | 129.83 | 98.89 |
| 2026-12-05 | QLD1 | 2026-12-05 19:30:00 | 2026-12-06 19:30:00 | 297.02 | 121.08 |
| 2026-12-05 | QLD1 | 2026-12-05 20:00:00 | 2026-12-06 20:00:00 | 229.83 | 125.04 |
| 2026-12-05 | QLD1 | 2026-12-05 20:30:00 | 2026-12-06 20:30:00 | 217.89 | 123.14 |
| 2026-12-05 | QLD1 | 2026-12-05 21:00:00 | 2026-12-06 21:00:00 | 216.37 | 124.96 |
| 2026-12-05 | QLD1 | 2026-12-05 21:30:00 | 2026-12-06 21:30:00 | 225.79 | 130.94 |
| 2026-12-05 | NSW1 | 2026-12-05 18:30:00 | 2026-12-06 18:30:00 | 166.67 | 134.23 |
| 2026-12-05 | NSW1 | 2026-12-05 19:00:00 | 2026-12-06 19:00:00 | 198.89 | 130.83 |
| 2026-12-05 | NSW1 | 2026-12-05 19:30:00 | 2026-12-06 19:30:00 | 199.98 | 121.7 |
| 2026-12-05 | NSW1 | 2026-12-05 20:00:00 | 2026-12-06 20:00:00 | 199.98 | 127.68 |


## Data Coverage, Audit Trail & Methods

### Run Coverage & Caveats

- 16 regional checkpoint forecasts are withheld because a newer pre-dispatch issue was missing before the cutoff. Observed runs remain in the evidence.
- Daily comparisons cover all 14 region-days. 212 of 672 half-hours have an incomplete revision path. A missing later run does not change the first-run comparison.
- Unavailable source files by product — pd 104, p5 177, dispatch 72. Event counts based on any forecast can be undercounts. No washout time is assigned to a gapped path.
- 5,568 comparisons have ambiguous pre-dispatch bid direction, including battery records. These are excluded from portfolio totals. A missing battery contribution cannot be interpreted as zero.
- 21 of 103 selected first-run comparisons lack at least one demand, renewable or interchange observation across PD, P5 and dispatch. Each reported change requires a complete matched pair of endpoints.
- The explorer shows price paths for marked deliveries and their controls, validated offer comparisons, Interval-6 BESS dispatch records and prospective revisions for units with a validated change. The archive includes every price path, all comparisons and individual issues.

### Source Coverage & Gaps

| Product | Acquisition status | Manifest entries |
| --- | --- | --- |
| bidmove | local ZIP | 7 |
| dispatch | local ZIP | 36 |
| offers | local ZIP | 7 |
| p5 | local ZIP | 165 |
| pd | local ZIP | 264 |
| pd_units | local ZIP | 7 |
| prices | local ZIP | 7 |
| registry | historical mapping | 2 |
| units | local ZIP | 7 |

| Day | Region | Product | Kind | Issue code | Count | Detail |
| --- | --- | --- | --- | --- | --- | --- |
| Unavailable | Unavailable | P5 | published_at_or_after_delivery | Unavailable | 4 | Unavailable |
| 2026-12-11 | QLD1 | P5 | missing_delivery_forecasts | Unavailable | 166 | Unavailable |
| 2026-12-11 | NSW1 | P5 | missing_delivery_forecasts | Unavailable | 166 | Unavailable |
| Unavailable | Unavailable | pd | Unavailable | missing_issue_files | 104 | See missing.json for the exact unavailable sources. |
| Unavailable | Unavailable | p5 | Unavailable | missing_issue_files | 177 | See missing.json for the exact unavailable sources. |
| Unavailable | Unavailable | dispatch | Unavailable | missing_issue_files | 72 | See missing.json for the exact unavailable sources. |
| 2026-12-09 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |
| 2026-12-10 | QLD1 | Unavailable | Unavailable | fundamentals_unresolved | Unavailable | Unavailable |

### Method & Limitations

#### Time and prices

NEM time is fixed at UTC+10. A trading day opens at 04:00. Timestamps are interval ending. The first complete day-ahead PD (issued shortly after 12:30 NEM on D-1) anchors daily comparisons. Dispatch outcomes use all six five-minute intervals when present. Prices are in AUD/MWh.

#### Daily and $300 cap impact

Cap payouts apply the $300/MWh strike per MW of exposure: day-ahead applies it to each half-hour PD forecast, while realised sums the six five-minute payouts divided by 12. Impacts are first PD less realised and exclude premiums or trading costs.

#### Offer stacks, BESS and controls

Read first-PD and peak-PD anchors separately. 'Repriced' (released MW) measures volume moved from strictly above $300 to below $300 within individual ladders; 'Available <$300 Δ' also reflects maximum availability changes. Battery PD offers with ambiguous bidirectional tracking are excluded from validated portfolio totals and shown separately via their observed Interval-6 stacks and PD-to-dispatch cleared targets.

#### Reversal timing

A marked delivery had a forecast or dispatch price above $300. Timing uses PD issues and complete six-interval P5 runs published by the half-hour start. A later bounce above $300 resets the durable washout time. Missing paths receive no assigned washout time.

#### Attribution and provenance

Submitted rebid text does not establish commercial intent. AEMO interconnector limits are dispatch-solution outcomes, not secure physical transfer capability. Causal dollar attribution to individual units requires a validated dispatch counterfactual and is intentionally withheld.

