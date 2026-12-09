# What made the transfer bind?

From regional demand and generation to physical interconnector flow, dispatch limits and settled cash in Australia’s National Electricity Market.

Network study: Sep 2024 to Jun 2026 · Replication: Sep 2025 to Jun 2026 · Known status: 42.1% · Cash context: 19 quarters

## The imbalance and the boundary

0 of 12 registered link-direction contrasts passed the replication gates. The comparisons did not establish a recurring change in next-hour binding incidence under the required coverage, matching, balance and uncertainty tests. That is a limit on attribution, not evidence that demand and generation never affected transfer. [10]

## Principal findings

1. Across six incumbent links from September 2024 to June 2026, 375,571 asset-direction intervals carried confirmed economic binding. Status was known for 972,037 of 2,308,608 five-minute direction-intervals. Parallel paths can share the same price spread and have different binding observations. [7] [15]
2. The non-replicated contrast with the most matched replication hours was Heywood, SA to VIC: 905 hours and an incidence difference of 1.97 percentage points. No positive upstream dispatch response. [10]
3. Over October 2021 to June 2026, the six settled directional pools contained A$2,061.9 million of positive interval cash and -A$251.5 million on negative intervals. Signed constituent gains (A$2,064.7 million) and offsets (-A$254.3 million) enter before the positive part is taken. Pre-regulation Basslink is excluded. [40] [6]

Start with the two-sided physical transfer. A rising flow can consume headroom at a stable limit; a falling limit can consume it without any increase in flow. Trace the equation before describing a bind, then follow the signed settlements into the directional pool.

<a id="corridor-network"></a>

## One regional price difference, several physical routes

Queensland can send power to New South Wales across QNI and Directlink in the same five minutes. Both trades face the same two regional reference prices. They need not carry power in the same direction or approach the same dispatch boundary. Victoria and South Australia present the same identification problem on Heywood and Murraylink. [1] [2]

![Exhibit 1. Routes between regional reference prices](figures/exhibit-01.png)

*Exhibit 1. Routes between regional reference prices. Schematic, not to scale. Solid routes enter the six-link study; the dashed route is compared separately. All links are examined in both directions. [1] [3]*

> [!MECHANISM] **How to read a transfer**
>
> Transfer pressure is an observed incentive or imbalance, not a measured unconstrained trade. Directional headroom is the signed dispatch limit less the scheduled flow towards the named destination. Flow state records direction, loading and proximity to that boundary. A negative limit can require flow in the opposite direction. None of these quantities is the secure physical rating. [4]

A published binding equation carries a nonzero economic marginal value in dispatch. A reported directional setter is the equation named for a directional limit. These can differ. A constraint affecting a local generator can restrict a transfer even when the regional price spread is small. A wide spread alone identifies neither the equation nor the asset. [2]

A directional pool adds the signed settlements of the constituent assets before taking the positive part in each interval. Accumulated cash sums those interval amounts in Australian dollars. Restricted hours count time and export MWh measure energy. They are not interchangeable exposures. [5] [6]

**Exhibit 2. What the equation record can actually establish**

| Link | Eligible | Known binding status | Unknown | Confirmed binding |
| --- | --- | --- | --- | --- |
| Basslink | 384,768 | 56,912 | 327,856 | 40,272 |
| Directlink | 384,768 | 35,546 | 349,222 | 29,114 |
| Heywood | 384,768 | 306,207 | 78,561 | 69,989 |
| Murraylink | 384,768 | 123,996 | 260,772 | 109,036 |
| QNI | 384,768 | 103,021 | 281,747 | 30,017 |
| VNI | 384,768 | 346,355 | 38,413 | 97,143 |

*September 2024 to June 2026. Counts are asset-direction intervals, not unique market clocks. Unknown includes missing coverage or unmatched versions. A confirmed positive need not be the reported setter. [7]*

<a id="corridor-qni"></a>

## QNI: Gas supply on one side, an evening ramp on the other

- QLD to NSW: 23,454 confirmed binding intervals; status known for 62,712 of 192,384 intervals on 613 of 668 delivery days (September 2024 to June 2026).
- NSW to QLD: 6,563 confirmed binding intervals; status known for 40,309 of 192,384 intervals on 465 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2024-09, NSW to QLD: 38 of 8,640 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

Brisbane and Sydney gas prices provide a dated fuel comparison. A cheaper Brisbane gas day would support southbound transfer only if Queensland units supplied additional MW rather than displacing Queensland coal. In reverse, NSW midday solar can meet local demand, be absorbed locally or cross into Queensland. Directlink faces the same endpoint prices. [8] [2]

The AER distinguishes April and May 2025 network limitations from the June combination of widespread demand, low wind and unavailable coal. The same NSW price premium need not imply the same source of supply. [8] [9]

Same border and regional prices: [compare Directlink](#corridor-directlink).

### QLD to NSW: pressure, transfer and price

QLD to NSW: Brisbane less Sydney gas price, negative versus nonnegative on evening gas days. The replication difference in next-hour onset incidence was +0.68 percentage points (51 matched hours; 27 exposed and 26 control days). Decision: not replicated. Dispatch evidence: dispatch response without additional directional flow growth. [10] [11]

**Exhibit 3. Comparable hours and uncertainty, QLD to NSW**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 485 | 6 | 1.2% | 0.63 | -16.67 | -45.00 to 0.00 |
| September 2025 to June 2026 | 645 | 51 | 7.9% | 0.57 | 0.68 | -3.32 to 4.77 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: fewer than 20 distinct days per arm; discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 2 of 20 omissions. Restricting both arms to higher-quality observations produced 0.68 percentage points from 51 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 4. From dispatch to money, QLD to NSW**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 51 | 1.27 | 1.52 | -0.25 |
| Directional flow growth | MW | 51 | -3.24 | 28.07 | -31.31 |
| Directional limit contraction | MW | 51 | -31.78 | -31.17 | -0.61 |
| Origin price | A$/MWh | 51 | 90.27 | 88.17 | 2.10 |
| Destination price | A$/MWh | 51 | 84.09 | 81.17 | 2.92 |
| Positive pool cash | A$ per outcome hour | 51 | 2,509.87 | 1,945.90 | 563.98 |
| Negative pool cash | A$ per outcome hour | 51 | -943.98 | -415.54 | -528.44 |
| Origin generation change | MW | 51 | 540.00 | 368.35 | 171.66 |
| Origin gas output change | MW | 51 | 79.28 | 66.72 | 12.56 |
| Origin solar output change | MW | 51 | -420.54 | -262.88 | -157.66 |
| Origin wind output change | MW | 51 | 101.85 | 111.50 | -9.64 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 5. Network and fuel alternatives, QLD to NSW**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 13 | 20 | 22 | 0.16 | diagnostic association | not observed |
| Per A$1/GJ higher source-minus-destination gas basis | 64 | 62 | 119 | 1.42 | diagnostic association | not observed |
| Low versus high gas basis | 1 | 1 | 3 | 0.00 | diagnostic association | not observed |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 6. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 8,428 | 0 | 2,612 | 44 | 2,477 | 2,730 | 274.8 | 1,031.0 | 601.8 |
| Autumn | midday | 11,040 | 9,050 | 0 | 1,990 | 13 | 5,225 | 2,043 | 437.0 | 731.8 | 67.5 |
| Autumn | overnight | 30,912 | 24,157 | 0 | 6,755 | 112 | 8,914 | 3,404 | 286.8 | 959.8 | 560.8 |
| Spring | evening | 10,920 | 8,313 | 0 | 2,607 | 215 | 2,867 | 3,016 | 221.9 | 882.5 | 367.1 |
| Spring | midday | 10,920 | 8,206 | 0 | 2,714 | 314 | 5,399 | 3,532 | 245.5 | 477.1 | 13.9 |
| Spring | overnight | 30,576 | 21,457 | 2 | 9,117 | 995 | 10,047 | 5,413 | 159.9 | 760.0 | 307.7 |
| Summer | evening | 10,800 | 5,275 | 0 | 5,525 | 80 | 738 | 2,400 | -17.0 | 975.3 | 987.7 |
| Summer | midday | 10,800 | 6,495 | 0 | 4,305 | 149 | 2,785 | 3,294 | 173.1 | 685.9 | 492.9 |
| Summer | overnight | 30,240 | 15,880 | 0 | 14,360 | 116 | 2,746 | 4,457 | 30.4 | 976.1 | 918.9 |
| Winter | evening | 7,320 | 6,945 | 0 | 375 | 4 | 2,219 | 1,095 | 625.3 | 1,090.9 | 305.0 |
| Winter | midday | 7,320 | 6,902 | 0 | 418 | 27 | 5,086 | 502 | 795.9 | 957.8 | 0.0 |
| Winter | overnight | 20,496 | 16,829 | 0 | 3,667 | 0 | 5,538 | 1,606 | 459.0 | 1,078.0 | 515.5 |

*September 2024 to June 2026, QLD to NSW. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 23,454 confirmed binding ends, the reported setter was confirmed in 21,398 (91.2%); another linked binding equation appeared in 4,170. These groups can overlap. Independently, 51,856, 53,735 and 56,036 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 7. QNI: pressure at different levels of headroom](figures/exhibit-02.png)

*Exhibit 7. QNI: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 379 onsets across 18,540 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 8. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 29 | 23 | 290.1 | 11.3 |
| descriptive | limit-led | 5 | 5 | -36.2 | 109.2 |
| descriptive | mixed | 7 | 7 | 204.7 | 180.0 |
| discovery | flow-led | 130 | 92 | 242.5 | 2.9 |
| discovery | limit-led | 25 | 25 | -17.3 | 189.5 |
| discovery | mixed | 40 | 37 | 124.5 | 98.9 |
| replication | flow-led | 121 | 77 | 272.6 | -0.6 |
| replication | limit-led | 33 | 26 | 2.0 | 177.9 |
| replication | mixed | 28 | 25 | 180.8 | 147.8 |

*September 2024 to June 2026, QLD to NSW. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 9. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 41 | 26 | 2 | 30 | 997.2 | 997.2 | 31.1 |
| descriptive | 30 | 13 | 4 | 1 | 13 | 900.8 | 900.8 | 49.8 |
| descriptive | 60 | 8 | 0 | 0 | 8 | 935.1 | 935.1 | 59.1 |
| descriptive | 120 | 8 | 0 | 0 | 8 | 916.8 | 916.8 | 38.9 |
| discovery | 0 | 195 | 142 | 6 | 127 | 766.9 | 766.9 | 55.1 |
| discovery | 30 | 47 | 13 | 0 | 43 | 753.1 | 753.1 | 55.8 |
| discovery | 60 | 34 | 6 | 0 | 34 | 692.4 | 692.4 | 88.4 |
| discovery | 120 | 25 | 5 | 0 | 25 | 717.8 | 717.8 | 55.1 |
| replication | 0 | 182 | 146 | 6 | 104 | 737.7 | 737.7 | 18.9 |
| replication | 30 | 30 | 13 | 0 | 29 | 717.3 | 717.3 | 50.5 |
| replication | 60 | 17 | 2 | 2 | 17 | 669.0 | 669.0 | 77.1 |
| replication | 120 | 11 | 4 | 1 | 11 | 574.5 | 574.5 | 68.7 |

*September 2024 to June 2026, QLD to NSW. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 10. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 3 | 0 | 1 | 0.0% |
| not exposed | 14 | 2 | 1 | 15.4% |

*September 2025 to June 2026, QLD to NSW. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 11. Case selection, QLD to NSW**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-01-28 09:05:00 | 2025-02-05 09:05:00 | 418.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2026-01-15 18:55:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-07-17 14:45:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| documented alternative: cheap gas with and without dispatch response | 2024-09-03 16:05:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

The contemporaneous Brisbane-minus-Sydney hub basis was A$0.63/GJ. Hourly Queensland gas dispatch was 115 MW across 1 participating units, against 4,556 MW of coal. These are fuel-day and hourly observations, not five-minute innovations. The parallel route carried -33 scheduled MW towards NSW. [21] [22]

At 2025-01-28 09:05:00 the schedule was 603 MW towards the destination against a reported 603 MW limit. Headroom was 0 MW. The source price was A$75.25/MWh and the destination price A$101.61/MWh. The asset contributed A$1,080 signed; the positive directional pool was A$1,080. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 238.6 MW: 141.2 MW of flow growth plus 97.4 MW of limit contraction. Reported setter at the start: N>>NIL_964_84_S|2024-12-19 00:00:00|1. At the selected end: N>>NIL_964_84_S|2024-12-19 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was 357 MW and the destination premium was A$1.63/MWh. [21]

![Exhibit 12. QNI, QLD to NSW: median onset at 2025-01-28 09:05:00](figures/exhibit-03.png)

*Exhibit 12. QNI, QLD to NSW: median onset at 2025-01-28 09:05:00. At minute zero: Out= NIL, avoid O/L Port Macquarie to Herons Creek Tee (964/2) on trip of Tamworth to Liddell (84) line, Feedback. Linked equation: N>>NIL_964_84_S v1; reported setter N>>NIL_964_84_S, published setter marginal value -25.41. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 13. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2025-02-05 09:05:00 | STAN-1 | 188.4 |
| analogue | 2025-02-05 09:05:00 | STAN-2 | 203.4 |
| analogue | 2025-02-05 09:05:00 | STAN-3 | 188.4 |
| analogue | 2025-02-05 09:05:00 | STAN-4 | 228.4 |
| event | 2025-01-28 09:05:00 | GOONSF1 | 37.1 |
| event | 2025-01-28 09:05:00 | KAREEYA1 | 18.2 |
| event | 2025-01-28 09:05:00 | KAREEYA2 | 18.2 |
| event | 2025-01-28 09:05:00 | KAREEYA3 | 18.2 |
| event | 2025-01-28 09:05:00 | KAREEYA4 | 18.2 |
| event | 2025-01-28 09:05:00 | MOLNGSF1 | 6.7 |
| event | 2025-01-28 09:05:00 | PARSF1 | 26.3 |
| event | 2025-01-28 09:05:00 | RANGEB1 | -53.5 |
| event | 2025-01-28 09:05:00 | SUNTPSF1 | 116.9 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

Nearest documented case only. The registered exposure and contrary-day comparison did not qualify; this timeline does not establish the proposed mechanism. [24]

The contemporaneous Brisbane-minus-Sydney hub basis was -A$0.27/GJ. Hourly Queensland gas dispatch was 600 MW across 5 participating units, against 4,550 MW of coal. These are fuel-day and hourly observations, not five-minute innovations. The parallel route carried -93 scheduled MW towards NSW. [21] [22]

At 2024-09-03 16:05:00 the schedule was 921 MW towards the destination against a reported 921 MW limit. Headroom was 0 MW. The source price was -A$35.10/MWh and the destination price A$0.14/MWh. The asset contributed A$3,040 signed; the positive directional pool was A$3,040. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 0.0 MW: 130.0 MW of flow growth plus -130.0 MW of limit contraction. Reported setter at the start: N>>NIL_86_85_S|2023-10-24 00:00:00|1. At the selected end: N>>NIL_964_84_S|2024-09-02 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was unknown; scheduled flow was 629 MW and the destination premium was A$8.05/MWh. [21]

![Exhibit 14. QNI, QLD to NSW: documented alternative: cheap gas with and without dispatch response at 2024-09-03 16:05:00](figures/exhibit-04.png)

*Exhibit 14. QNI, QLD to NSW: documented alternative: cheap gas with and without dispatch response at 2024-09-03 16:05:00. At minute zero: Out= NIL, avoid O/L Port Macquarie to Herron Creek Tee (964/2) on trip of Tamworth to Liddell (84) line, Feedback. Linked equation: N>>NIL_964_84_S v1; reported setter N>>NIL_964_84_S, published setter marginal value -49.86. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 15. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2024-09-03 16:05:00 | ER04 | 486.8 |
| event | 2024-09-03 16:05:00 | REECE2 | 85.3 |
| event | 2024-09-03 16:05:00 | WDGPH1 | 310.1 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

**Exhibit 16. Measured unit terms on an unchanged setter**

| NEM end | Largest measured unit | Unit term (MW) | All measured local terms (MW) | RHS (MW) | Unresolved (MW) |
| --- | --- | --- | --- | --- | --- |
| 2025-01-28 09:05:00 | METZSF1 | 4.0 | 4.7 | -94.1 | -8.1 |
| 2025-07-17 14:45:00 | NEWENSF2 | -25.5 | -50.4 | 34.1 | 106.7 |

*September 2024 to June 2026. Directional limit change in MW, not headroom consumption. The unresolved amount is retained rather than assigned to the largest unit. [25]*

### NSW to QLD: pressure, transfer and price

NSW to QLD: high versus low source available solar at midday. The replication difference in next-hour onset incidence was +3.81 percentage points (7 matched hours; 3 exposed and 3 control days). Decision: not replicated. Dispatch evidence: no positive upstream dispatch response. [10] [11]

**Exhibit 17. Comparable hours and uncertainty, NSW to QLD**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 303 | 1 | 0.3% | 1.28 | 0.00 | not observed to not observed |
| September 2025 to June 2026 | 873 | 7 | 0.8% | 2.72 | 3.81 | 0.00 to 5.56 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: fewer than 20 distinct days per arm; discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: fewer than 20 distinct days per arm; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 0 of 5 omissions. Restricting both arms to higher-quality observations produced 3.81 percentage points from 7 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 18. From dispatch to money, NSW to QLD**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 7 | 5.71 | 0.00 | 5.71 |
| Directional flow growth | MW | 7 | 29.34 | 48.84 | -19.51 |
| Directional limit contraction | MW | 7 | 0.64 | 20.62 | -19.98 |
| Origin price | A$/MWh | 7 | 6.81 | 42.81 | -36.00 |
| Destination price | A$/MWh | 7 | 8.80 | 13.72 | -4.92 |
| Positive pool cash | A$ per outcome hour | 7 | 940.99 | 0.00 | 940.99 |
| Negative pool cash | A$ per outcome hour | 7 | -2.74 | 0.00 | -2.74 |
| Origin generation change | MW | 7 | -20.87 | -29.21 | 8.35 |
| Origin gas output change | MW | 7 | 0.00 | 0.00 | 0.00 |
| Origin solar output change | MW | 7 | 83.20 | 296.75 | -213.55 |
| Origin wind output change | MW | 7 | 21.23 | -124.63 | 145.86 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 19. Network and fuel alternatives, NSW to QLD**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 14 | 17 | 22 | -0.15 | diagnostic association | not observed |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 20. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 2,612 | 0 | 8,428 | 1,440 | 716 | 2,730 | -274.8 | 514.2 | 636.8 |
| Autumn | midday | 11,040 | 1,990 | 0 | 9,050 | 601 | 552 | 2,043 | -437.0 | 694.0 | 802.8 |
| Autumn | overnight | 30,912 | 6,755 | 0 | 24,157 | 2,596 | 1,178 | 3,404 | -286.8 | 570.1 | 711.2 |
| Spring | evening | 10,920 | 2,607 | 0 | 8,313 | 2,275 | 988 | 3,016 | -221.9 | 231.6 | 398.3 |
| Spring | midday | 10,920 | 2,714 | 0 | 8,206 | 753 | 1,494 | 3,532 | -245.5 | 339.5 | 465.4 |
| Spring | overnight | 30,576 | 9,117 | 2 | 21,457 | 4,033 | 2,988 | 5,413 | -159.9 | 311.7 | 400.7 |
| Summer | evening | 10,800 | 5,525 | 0 | 5,275 | 516 | 2,281 | 2,400 | 17.0 | 516.4 | 416.9 |
| Summer | midday | 10,800 | 4,305 | 0 | 6,495 | 293 | 1,335 | 3,294 | -173.1 | 774.7 | 823.8 |
| Summer | overnight | 30,240 | 14,360 | 0 | 15,880 | 306 | 3,103 | 4,457 | -30.4 | 630.8 | 626.3 |
| Winter | evening | 7,320 | 375 | 0 | 6,945 | 1,653 | 153 | 1,095 | -625.3 | 267.9 | 834.7 |
| Winter | midday | 7,320 | 418 | 0 | 6,902 | 265 | 98 | 502 | -795.9 | 596.3 | 1,365.4 |
| Winter | overnight | 20,496 | 3,667 | 0 | 16,829 | 1,509 | 767 | 1,606 | -459.0 | 532.1 | 811.0 |

*September 2024 to June 2026, NSW to QLD. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 6,563 confirmed binding ends, the reported setter was confirmed in 6,308 (96.1%); another linked binding equation appeared in 418. These groups can overlap. Independently, 14,615, 15,820 and 17,390 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 21. QNI: pressure at different levels of headroom](figures/exhibit-05.png)

*Exhibit 21. QNI: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 168 onsets across 20,831 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 22. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 12 | 8 | 248.8 | 2.6 |
| descriptive | limit-led | 6 | 6 | -30.3 | 482.9 |
| descriptive | mixed | 4 | 4 | 109.3 | 112.6 |
| discovery | flow-led | 44 | 33 | 203.5 | 8.8 |
| discovery | limit-led | 11 | 10 | 20.4 | 208.6 |
| discovery | mixed | 5 | 5 | 252.2 | 133.4 |
| replication | flow-led | 74 | 50 | 202.3 | -8.7 |
| replication | limit-led | 19 | 17 | -1.8 | 194.7 |
| replication | mixed | 16 | 15 | 121.7 | 164.0 |

*September 2024 to June 2026, NSW to QLD. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 23. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 22 | 15 | 2 | 16 | 127.7 | 127.7 | 14.8 |
| descriptive | 30 | 5 | 1 | 1 | 5 | 22.9 | 22.9 | 63.1 |
| descriptive | 60 | 3 | 0 | 0 | 3 | -291.5 | -291.5 | 82.8 |
| descriptive | 120 | 1 | 0 | 0 | 1 | -154.7 | -154.7 | 112.4 |
| discovery | 0 | 60 | 42 | 3 | 39 | 401.1 | 401.1 | 50.4 |
| discovery | 30 | 15 | 8 | 1 | 13 | 351.3 | 351.3 | 84.5 |
| discovery | 60 | 6 | 2 | 0 | 6 | 293.5 | 293.5 | 80.7 |
| discovery | 120 | 4 | 2 | 1 | 4 | 454.9 | 454.9 | 68.0 |
| replication | 0 | 109 | 89 | 4 | 64 | 366.8 | 366.8 | 25.3 |
| replication | 30 | 16 | 7 | 0 | 14 | 170.9 | 170.9 | 38.3 |
| replication | 60 | 9 | 3 | 1 | 9 | -35.9 | -35.9 | -3.8 |
| replication | 120 | 2 | 0 | 0 | 2 | -443.2 | -443.2 | 15.5 |

*September 2024 to June 2026, NSW to QLD. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 24. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| not exposed | 9 | 3 | 1 | 37.5% |

*September 2025 to June 2026, NSW to QLD. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 25. Case selection, NSW to QLD**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-12-27 13:40:00 | 2026-01-24 13:40:00 | 191.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2025-11-25 12:20:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-11-13 17:05:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-12-27 13:40:00 the schedule was 880 MW towards the destination against a reported 880 MW limit. Headroom was 0 MW. The source price was -A$12.98/MWh and the destination price -A$7.51/MWh. The asset contributed A$411 signed; the positive directional pool was A$411. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 214.5 MW: 144.1 MW of flow growth plus 70.4 MW of limit contraction. Reported setter at the start: NQ_950_DYN_TEST|2025-10-02 00:00:00|1. At the selected end: NQ_950_DYN_TEST|2025-10-02 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was confirmed economically binding; scheduled flow was 892 MW and the destination premium was -A$0.75/MWh. [21]

![Exhibit 26. QNI, NSW to QLD: median onset at 2025-12-27 13:40:00](figures/exhibit-06.png)

*Exhibit 26. QNI, NSW to QLD: median onset at 2025-12-27 13:40:00. At minute zero: NSW to QLD on QNI upper transfer limit of 950 MW, dynamic headroom with Max calc on the QNI, DS formulation only, limit for testing of QNI minor interconnection upgrade.. Linked equation: NQ_950_DYN_TEST v1; reported setter NQ_950_DYN_TEST, published setter marginal value -7.23. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 27. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2026-01-24 13:40:00 | CROWLWF1 | 5.8 |
| event | 2025-12-27 13:40:00 | CLARESF1 | 13.8 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 28. QNI: where the case dates fell in the cash record](figures/exhibit-07.png)

*Exhibit 28. QNI: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

**Exhibit 29. Does the flow signature also occur on another clock or path?**

| Direction | Comparison | Matched h | Exposed MW | Comparison MW | Difference MW |
| --- | --- | --- | --- | --- | --- |
| QLD to NSW | minus_7d | 0 | not observed | not observed | not observed |
| QLD to NSW | plus_7d | 0 | not observed | not observed | not observed |
| QLD to NSW | matched_nonbinding | 4 | 75.1 | 22.5 | 52.6 |
| QLD to NSW | contemporaneous_sibling | 0 | not observed | not observed | not observed |
| NSW to QLD | minus_7d | 0 | not observed | not observed | not observed |
| NSW to QLD | plus_7d | 0 | not observed | not observed | not observed |
| NSW to QLD | matched_nonbinding | 2 | 142.7 | 104.3 | 38.4 |
| NSW to QLD | contemporaneous_sibling | 0 | not observed | not observed | not observed |

*September 2025 to June 2026. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path. [13]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-directlink"></a>

## Directlink: A second northern path need not carry the marginal MW

- QLD to NSW: 20,609 confirmed binding intervals; status known for 23,818 of 192,384 intervals on 496 of 668 delivery days (September 2024 to June 2026).
- NSW to QLD: 8,505 confirmed binding intervals; status known for 11,728 of 192,384 intervals on 285 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2024-10, NSW to QLD: 11 of 8,928 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

The metered northern border and the controllable converter are different measurement points. Gas in Queensland and solar in New South Wales create the same regional contrasts as for QNI. A change in local load between the measurement points could nevertheless alter Directlink border flow without a matching change in converter dispatch. [29] [2]

Compare Directlink with QNI at the same minute, in the same signed direction. Neither a low flow nor the title of a local incident report establishes a converter instruction. That explanation requires an independent target or telemetry and local load. [29] [9]

Same border and regional prices: [compare QNI](#corridor-qni).

### QLD to NSW: pressure, transfer and price

QLD to NSW: Brisbane less Sydney gas price, negative versus nonnegative on evening gas days. The replication difference in next-hour onset incidence was +6.25 percentage points (8 matched hours; 3 exposed and 4 control days). Decision: not replicated. Dispatch evidence: dispatch response without additional directional flow growth. [10] [11]

**Exhibit 30. Comparable hours and uncertainty, QLD to NSW**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 485 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 645 | 8 | 1.2% | 1.63 | 6.25 | not observed to not observed |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: no complete covered at-risk exposed or control hours; replication: fewer than 20 distinct days per arm; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 1 of 3 omissions. Restricting both arms to higher-quality observations produced 6.25 percentage points from 8 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 31. From dispatch to money, QLD to NSW**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 8 | 8.75 | 4.17 | 4.58 |
| Directional flow growth | MW | 8 | 0.17 | 8.82 | -8.65 |
| Directional limit contraction | MW | 8 | 1.54 | -0.52 | 2.06 |
| Origin price | A$/MWh | 8 | 101.57 | 77.65 | 23.92 |
| Destination price | A$/MWh | 8 | 104.96 | 86.49 | 18.47 |
| Positive pool cash | A$ per outcome hour | 8 | 2,358.83 | 5,486.65 | -3,127.82 |
| Negative pool cash | A$ per outcome hour | 8 | 0.00 | -4.81 | 4.81 |
| Origin generation change | MW | 8 | 481.66 | 417.68 | 63.99 |
| Origin gas output change | MW | 8 | 81.41 | 33.46 | 47.95 |
| Origin solar output change | MW | 8 | -508.38 | -415.90 | -92.48 |
| Origin wind output change | MW | 8 | 141.39 | 108.08 | 33.31 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 32. Network and fuel alternatives, QLD to NSW**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 0 | 0 | 0 | not observed | untestable | no complete covered at-risk exposed or control hours |
| Per A$1/GJ higher source-minus-destination gas basis | 9 | 9 | 21 | -13.07 | diagnostic association | not observed |
| Low versus high gas basis | 0 | 0 | 0 | not observed | untestable | no complete covered at-risk exposed or control hours |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 33. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 6,449 | 1,411 | 3,180 | 32 | 880 | 1,066 | 9.0 | 82.2 | 79.5 |
| Autumn | midday | 11,040 | 7,199 | 573 | 3,268 | 2,104 | 3,905 | 2,277 | 17.7 | 82.0 | 26.4 |
| Autumn | overnight | 30,912 | 22,279 | 3,570 | 5,063 | 881 | 4,093 | 3,106 | 17.0 | 89.4 | 79.3 |
| Spring | evening | 10,920 | 6,447 | 1,699 | 2,774 | 241 | 1,475 | 1,311 | 9.0 | 83.1 | 79.1 |
| Spring | midday | 10,920 | 5,055 | 183 | 5,682 | 4,673 | 4,158 | 3,426 | -9.0 | 17.0 | 0.0 |
| Spring | overnight | 30,576 | 19,053 | 3,834 | 7,689 | 3,012 | 6,879 | 5,102 | 9.0 | 80.0 | 76.7 |
| Summer | evening | 10,800 | 5,113 | 867 | 4,820 | 217 | 2,102 | 2,367 | 0.0 | 69.8 | 79.2 |
| Summer | midday | 10,800 | 4,545 | 543 | 5,712 | 3,782 | 2,891 | 3,435 | -7.7 | 31.1 | 2.0 |
| Summer | overnight | 30,240 | 15,601 | 3,496 | 11,143 | 2,063 | 6,271 | 5,874 | 8.8 | 71.0 | 78.9 |
| Winter | evening | 7,320 | 5,933 | 502 | 885 | 15 | 960 | 325 | 25.0 | 99.0 | 79.3 |
| Winter | midday | 7,320 | 4,277 | 135 | 2,908 | 2,588 | 2,301 | 2,490 | 17.0 | 52.6 | 0.0 |
| Winter | overnight | 20,496 | 15,141 | 1,479 | 3,876 | 818 | 3,055 | 1,928 | 19.8 | 95.5 | 79.0 |

*September 2024 to June 2026, QLD to NSW. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 20,609 confirmed binding ends, the reported setter was confirmed in 17,996 (87.3%); another linked binding equation appeared in 5,396. These groups can overlap. Independently, 38,282, 41,127 and 45,805 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 34. Directlink: pressure at different levels of headroom](figures/exhibit-08.png)

*Exhibit 34. Directlink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 14 onsets across 378 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 35. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | limit-led | 1 | 1 | -79.2 | 132.4 |
| discovery | flow-led | 1 | 1 | 39.7 | -27.2 |
| discovery | limit-led | 7 | 6 | 0.0 | 48.0 |
| replication | flow-led | 8 | 7 | 34.8 | -2.1 |
| replication | limit-led | 5 | 5 | -2.2 | 37.1 |
| replication | mixed | 1 | 1 | 6.0 | 5.0 |

*September 2024 to June 2026, QLD to NSW. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 36. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 1 | 1 | 0 | 1 | -30.2 | -30.2 | 105.6 |
| descriptive | 30 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| descriptive | 60 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| descriptive | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| discovery | 0 | 8 | 4 | 3 | 7 | 25.7 | 25.7 | 37.8 |
| discovery | 30 | 1 | 1 | 0 | 1 | 41.0 | 41.0 | 31.6 |
| discovery | 60 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| discovery | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| replication | 0 | 14 | 13 | 0 | 12 | 64.0 | 64.0 | 18.2 |
| replication | 30 | 1 | 0 | 1 | 1 | 22.6 | 22.6 | 10.1 |
| replication | 60 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| replication | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |

*September 2024 to June 2026, QLD to NSW. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 37. Case selection, QLD to NSW**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2026-04-24 16:55:00 | not observed | 23.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2026-02-05 14:30:00 | not observed | 54,094.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-07-17 14:45:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| documented alternative: cheap gas with and without dispatch response | 2024-09-03 16:05:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

The contemporaneous Brisbane-minus-Sydney hub basis was -A$0.33/GJ. Hourly Queensland gas dispatch was 239 MW across 2 participating units, against 4,724 MW of coal. These are fuel-day and hourly observations, not five-minute innovations. The parallel route carried 704 scheduled MW towards NSW. [21] [22]

At 2026-04-24 16:55:00 the schedule was 79 MW towards the destination against a reported 79 MW limit. Headroom was 0 MW. The source price was A$53.15/MWh and the destination price A$70.97/MWh. The asset contributed A$68 signed; the positive directional pool was A$1,012. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 45.7 MW: 46.0 MW of flow growth plus -0.3 MW of limit contraction. Reported setter at the start: Q>GBMU_MDSSSPD_GBMU|2025-08-21 00:00:00|1. At the selected end: Q>GBMU_MDSSSPD_GBMU|2025-08-21 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was 33 MW and the destination premium was A$7.67/MWh. [21]

![Exhibit 38. Directlink, QLD to NSW: median onset at 2026-04-24 16:55:00](figures/exhibit-09.png)

*Exhibit 38. Directlink, QLD to NSW: median onset at 2026-04-24 16:55:00. At minute zero: Out= 835 or 836 (S3 Greenbank to H4 Mudgeeraba), avoid O/L F916 (T91 Molendinar to Surfers Paradise) 110kV feeder on trip of remaining S3 Greenbank to H4 Mudgeeraba 275kV feeder, Feedback. Linked equation: Q>GBMU_MDSSSPD_GBMU v1; reported setter Q>GBMU_MDSSSPD_GBMU, published setter marginal value -4.12. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 39. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2026-04-24 16:55:00 | TIB1 | 37.8 |
| event | 2026-04-24 16:55:00 | W/HOE#1 | 174.7 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

Nearest documented case only. The registered exposure and contrary-day comparison did not qualify; this timeline does not establish the proposed mechanism. [24]

The contemporaneous Brisbane-minus-Sydney hub basis was -A$0.27/GJ. Hourly Queensland gas dispatch was 600 MW across 5 participating units, against 4,550 MW of coal. These are fuel-day and hourly observations, not five-minute innovations. The parallel route carried 921 scheduled MW towards NSW. [21] [22]

At 2024-09-03 16:05:00 the schedule was -93 MW towards the destination against a reported -93 MW limit. Headroom was 0 MW. The source price was -A$35.10/MWh and the destination price A$0.14/MWh. The asset contributed A$0 signed; the positive directional pool was A$3,040. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 0.0 MW: 0.3 MW of flow growth plus -0.3 MW of limit contraction. Reported setter at the start: N>>NIL_86_85_S|2023-10-24 00:00:00|1. At the selected end: N>>NIL_964_84_S|2024-09-02 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was unknown; scheduled flow was 25 MW and the destination premium was A$8.05/MWh. [21]

![Exhibit 40. Directlink, QLD to NSW: documented alternative: cheap gas with and without dispatch response at 2024-09-03 16:05:00](figures/exhibit-10.png)

*Exhibit 40. Directlink, QLD to NSW: documented alternative: cheap gas with and without dispatch response at 2024-09-03 16:05:00. At minute zero: Out= NIL, avoid O/L Port Macquarie to Herron Creek Tee (964/2) on trip of Tamworth to Liddell (84) line, Feedback. Linked equation: N>>NIL_964_84_S v1; reported setter N>>NIL_964_84_S, published setter marginal value -49.86. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 41. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2024-09-03 16:05:00 | ER04 | 486.8 |
| event | 2024-09-03 16:05:00 | REECE2 | 85.3 |
| event | 2024-09-03 16:05:00 | WDGPH1 | 310.1 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

**Exhibit 42. Measured unit terms on an unchanged setter**

| NEM end | Largest measured unit | Unit term (MW) | All measured local terms (MW) | RHS (MW) | Unresolved (MW) |
| --- | --- | --- | --- | --- | --- |
| 2025-07-17 14:45:00 | NEWENSF2 | -18.9 | -37.4 | 25.3 | -120.4 |

*September 2024 to June 2026. Directional limit change in MW, not headroom consumption. The unresolved amount is retained rather than assigned to the largest unit. [25]*

### NSW to QLD: pressure, transfer and price

NSW to QLD: high versus low source available solar at midday. The replication difference in next-hour onset incidence was not estimable (0 matched hours; 0 exposed and 0 control days). Decision: untestable. Dispatch evidence: untestable: no comparable covered observations. [10] [11]

**Exhibit 43. Comparable hours and uncertainty, NSW to QLD**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 303 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 873 | 0 | 0.0% | not observed | not observed | not observed to not observed |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: no eligible different-day neighbour in the frozen strata/window. [10]

From dispatch to money, NSW to QLD: no qualifying observations were recorded. September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]

**Exhibit 44. Network and fuel alternatives, NSW to QLD**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 0 | 0 | 0 | not observed | untestable | no eligible different-day neighbour in the frozen strata/window |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 45. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 3,180 | 1,411 | 6,449 | 1,542 | 1,335 | 1,066 | -9.0 | 38.9 | 47.4 |
| Autumn | midday | 11,040 | 3,268 | 573 | 7,199 | 3,557 | 2,324 | 2,277 | -17.7 | 40.6 | 67.4 |
| Autumn | overnight | 30,912 | 5,063 | 3,570 | 22,279 | 5,227 | 2,241 | 3,106 | -17.0 | 50.5 | 71.9 |
| Spring | evening | 10,920 | 2,774 | 1,699 | 6,447 | 2,560 | 1,775 | 1,311 | -9.0 | 34.1 | 48.9 |
| Spring | midday | 10,920 | 5,682 | 183 | 5,055 | 2,940 | 5,169 | 3,426 | 9.0 | 55.0 | 2.0 |
| Spring | overnight | 30,576 | 7,689 | 3,834 | 19,053 | 7,244 | 5,330 | 5,102 | -9.0 | 47.3 | 67.5 |
| Summer | evening | 10,800 | 4,820 | 867 | 5,113 | 2,850 | 2,918 | 2,367 | 0.0 | 28.7 | 8.8 |
| Summer | midday | 10,800 | 5,712 | 543 | 4,545 | 2,445 | 3,947 | 3,435 | 7.7 | 60.1 | 13.7 |
| Summer | overnight | 30,240 | 11,143 | 3,496 | 15,601 | 6,630 | 4,263 | 5,874 | -8.8 | 50.4 | 47.0 |
| Winter | evening | 7,320 | 885 | 502 | 5,933 | 1,576 | 425 | 325 | -25.0 | 36.4 | 65.3 |
| Winter | midday | 7,320 | 2,908 | 135 | 4,277 | 1,727 | 2,141 | 2,490 | -17.0 | 43.6 | 60.0 |
| Winter | overnight | 20,496 | 3,876 | 1,479 | 15,141 | 3,737 | 1,423 | 1,928 | -19.8 | 51.9 | 76.3 |

*September 2024 to June 2026, NSW to QLD. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 8,505 confirmed binding ends, the reported setter was confirmed in 6,161 (72.4%); another linked binding equation appeared in 2,669. These groups can overlap. Independently, 31,730, 39,901 and 58,779 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 46. Directlink: pressure at different levels of headroom](figures/exhibit-11.png)

*Exhibit 46. Directlink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 29 onsets across 985 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 47. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | limit-led | 14 | 10 | -36.5 | 60.5 |
| descriptive | mixed | 1 | 1 | 15.5 | 15.2 |
| discovery | flow-led | 3 | 3 | 35.8 | -0.3 |
| discovery | limit-led | 5 | 5 | -0.2 | 25.8 |
| discovery | mixed | 1 | 1 | 5.4 | 5.5 |
| replication | flow-led | 5 | 5 | 24.5 | -3.1 |
| replication | limit-led | 19 | 11 | -34.9 | 51.8 |
| replication | mixed | 1 | 1 | 6.9 | 6.9 |

*September 2024 to June 2026, NSW to QLD. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 48. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 15 | 11 | 3 | 10 | -51.7 | -51.7 | -8.9 |
| descriptive | 30 | 1 | 0 | 0 | 1 | -41.1 | -41.1 | -1.0 |
| descriptive | 60 | 1 | 1 | 0 | 1 | -21.1 | -21.1 | -2.2 |
| descriptive | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| discovery | 0 | 9 | 4 | 1 | 9 | 10.1 | 10.1 | 2.5 |
| discovery | 30 | 4 | 0 | 0 | 4 | -25.5 | -25.5 | 11.2 |
| discovery | 60 | 4 | 1 | 1 | 4 | -36.6 | -36.6 | 11.0 |
| discovery | 120 | 2 | 1 | 0 | 2 | -44.3 | -44.3 | -6.4 |
| replication | 0 | 25 | 14 | 5 | 14 | -20.3 | -20.3 | -5.0 |
| replication | 30 | 6 | 2 | 0 | 6 | -10.9 | -10.9 | 0.6 |
| replication | 60 | 4 | 1 | 0 | 4 | -30.8 | -30.8 | 1.2 |
| replication | 120 | 3 | 2 | 0 | 3 | -37.4 | -37.4 | 0.6 |

*September 2024 to June 2026, NSW to QLD. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 49. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| not exposed | 4 | 1 | 0 | 25.0% |

*September 2025 to June 2026, NSW to QLD. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 50. Case selection, NSW to QLD**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-11-13 21:50:00 | 2025-11-12 21:50:00 | 49.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2025-11-26 11:00:00 | not observed | 53,957.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-11-13 17:05:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-11-13 21:50:00 the schedule was -46 MW towards the destination against a reported -46 MW limit. Headroom was 0 MW. The source price was A$84.79/MWh and the destination price A$78.83/MWh. The asset contributed A$0 signed; the positive directional pool was A$0. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 22.7 MW: -45.9 MW of flow growth plus 68.6 MW of limit contraction. Reported setter at the start: N>96L_96R_967_89|2024-12-09 00:00:00|1. At the selected end: N_DLINK_ECS|2025-07-03 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was -17 MW and the destination premium was -A$4.11/MWh. [21]

![Exhibit 51. Directlink, NSW to QLD: median onset at 2025-11-13 21:50:00](figures/exhibit-12.png)

*Exhibit 51. Directlink, NSW to QLD: median onset at 2025-11-13 21:50:00. At minute zero: Set Directlink flow to 29MW south if DLK flow south is less than 29MW AND Directlink ETC status is ON/Enabled. Swamp if flow south on Directlink is greater than 29 MW Or flow on DLK is northwards Or Directlink ETC status is OFF/Disabled Or DLK is OOS. . Linked equation: N_DLINK_ECS v1; reported setter N_DLINK_ECS, published setter marginal value -4.37. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 52. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2025-11-12 21:50:00 | MURRAY | 382.0 |
| event | 2025-11-13 21:50:00 | GSTONE1 | 181.5 |
| event | 2025-11-13 21:50:00 | GSTONE3 | 181.5 |
| event | 2025-11-13 21:50:00 | MP1 | 568.5 |
| event | 2025-11-13 21:50:00 | MP2 | 568.5 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 53. Directlink: where the case dates fell in the cash record](figures/exhibit-13.png)

*Exhibit 53. Directlink: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

**Exhibit 54. Does the flow signature also occur on another clock or path?**

| Direction | Comparison | Matched h | Exposed MW | Comparison MW | Difference MW |
| --- | --- | --- | --- | --- | --- |
| QLD to NSW | minus_7d | 0 | not observed | not observed | not observed |
| QLD to NSW | plus_7d | 0 | not observed | not observed | not observed |
| QLD to NSW | matched_nonbinding | 2 | 4.2 | 18.6 | -14.4 |
| QLD to NSW | contemporaneous_sibling | 0 | not observed | not observed | not observed |

*September 2025 to June 2026. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path. [13]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-vni"></a>

## VNI: Which region supplied the NSW ramp?

- VIC to NSW: 75,436 confirmed binding intervals; status known for 183,032 of 192,384 intervals on 665 of 668 delivery days (September 2024 to June 2026).
- NSW to VIC: 21,707 confirmed binding intervals; status known for 163,323 of 192,384 intervals on 665 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2025-12, NSW to VIC: 5,722 of 8,928 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

When NSW demand rises after grid wind and solar fall, Victoria can increase coal or hydro output, Snowy can supply within NSW, or QNI can bring power from Queensland. Northbound VNI flow distinguishes only part of that balance. In the reverse direction, pumping can absorb NSW solar and can also change a network limit through its location. [8] [2]

On 28 May 2025 Mt Piper 1 attempted to return from a planned outage but did not return as expected (AER, Table 2). A failed return is not a new loss of online output. A systematic test needs the prior expected return as well as the subsequent availability measurement. [8] [9]

### VIC to NSW: pressure, transfer and price

VIC to NSW: large versus small destination residual-demand ramp. The replication difference in next-hour onset incidence was +2.86 percentage points (66 matched hours; 57 exposed and 29 control days). Decision: not replicated. Dispatch evidence: dispatch response without additional directional flow growth. [10] [11]

**Exhibit 55. Comparable hours and uncertainty, VIC to NSW**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 1,452 | 37 | 2.5% | 0.28 | -4.20 | -13.30 to 4.19 |
| September 2025 to June 2026 | 1,459 | 66 | 4.5% | 0.69 | 2.86 | -0.22 to 6.72 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 0 of 31 omissions. Restricting both arms to higher-quality observations produced 2.52 percentage points from 65 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 56. From dispatch to money, VIC to NSW**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 66 | 2.12 | 0.93 | 1.19 |
| Directional flow growth | MW | 66 | -60.08 | -91.03 | 30.95 |
| Directional limit contraction | MW | 66 | 24.74 | 56.21 | -31.47 |
| Origin price | A$/MWh | 66 | 108.40 | 59.65 | 48.75 |
| Destination price | A$/MWh | 66 | 95.67 | 63.10 | 32.57 |
| Positive pool cash | A$ per outcome hour | 66 | 1,153.64 | 1,335.22 | -181.59 |
| Negative pool cash | A$ per outcome hour | 66 | -156.45 | -14.49 | -141.97 |
| Origin generation change | MW | 66 | 51.85 | -172.52 | 224.36 |
| Origin gas output change | MW | 66 | 18.53 | 19.29 | -0.76 |
| Origin solar output change | MW | 66 | -29.87 | 94.03 | -123.90 |
| Origin wind output change | MW | 66 | -35.93 | -36.54 | 0.62 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 57. Network and fuel alternatives, VIC to NSW**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 86 | 168 | 715 | 1.00 | diagnostic association | not observed |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 58. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 7,320 | 189 | 3,531 | 1,207 | 2,618 | 2,076 | 222.9 | 871.7 | 423.7 |
| Autumn | midday | 11,040 | 4,789 | 25 | 6,226 | 3,266 | 3,031 | 4,606 | -63.7 | 265.5 | 0.0 |
| Autumn | overnight | 30,912 | 21,861 | 10 | 9,041 | 1,867 | 9,452 | 4,942 | 322.9 | 823.9 | 338.4 |
| Spring | evening | 10,920 | 8,130 | 394 | 2,396 | 1,359 | 3,667 | 1,874 | 444.6 | 862.2 | 111.1 |
| Spring | midday | 10,920 | 5,173 | 497 | 5,250 | 2,833 | 3,507 | 5,082 | 0.0 | 393.6 | 0.0 |
| Spring | overnight | 30,576 | 23,198 | 204 | 7,174 | 2,436 | 12,264 | 5,316 | 529.2 | 800.9 | 83.7 |
| Summer | evening | 10,800 | 6,851 | 321 | 3,628 | 1,864 | 3,410 | 2,257 | 238.0 | 689.9 | 83.2 |
| Summer | midday | 10,800 | 3,099 | 436 | 7,265 | 5,475 | 2,295 | 5,848 | -156.4 | -0.0 | 0.0 |
| Summer | overnight | 30,240 | 19,305 | 188 | 10,747 | 4,235 | 9,065 | 6,326 | 280.3 | 753.4 | 190.0 |
| Winter | evening | 7,320 | 4,586 | 21 | 2,713 | 95 | 1,159 | 1,244 | 191.0 | 1,009.3 | 812.9 |
| Winter | midday | 7,320 | 4,045 | 1 | 3,274 | 271 | 1,870 | 1,651 | 66.4 | 695.7 | 486.0 |
| Winter | overnight | 20,496 | 13,534 | 2 | 6,960 | 247 | 7,050 | 2,493 | 325.5 | 896.8 | 451.0 |

*September 2024 to June 2026, VIC to NSW. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 75,436 confirmed binding ends, the reported setter was confirmed in 74,675 (99.0%); another linked binding equation appeared in 7,818. These groups can overlap. Independently, 56,426, 58,293 and 60,507 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 59. VNI: pressure at different levels of headroom](figures/exhibit-14.png)

*Exhibit 59. VNI: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 1,088 onsets across 93,218 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 60. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 48 | 33 | 259.4 | -29.7 |
| descriptive | limit-led | 29 | 16 | -49.4 | 386.5 |
| descriptive | mixed | 11 | 10 | 147.0 | 117.7 |
| discovery | flow-led | 359 | 212 | 234.2 | -20.8 |
| discovery | limit-led | 209 | 145 | -35.5 | 379.7 |
| discovery | mixed | 81 | 75 | 138.9 | 112.5 |
| replication | flow-led | 244 | 153 | 245.0 | -27.9 |
| replication | limit-led | 91 | 72 | -29.3 | 254.1 |
| replication | mixed | 48 | 40 | 175.3 | 158.1 |

*September 2024 to June 2026, VIC to NSW. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 61. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 88 | 58 | 1 | 42 | 587.7 | 587.7 | 21.4 |
| descriptive | 30 | 29 | 8 | 0 | 25 | 828.2 | 828.2 | 58.3 |
| descriptive | 60 | 21 | 0 | 0 | 18 | 892.9 | 892.9 | 67.7 |
| descriptive | 120 | 20 | 0 | 1 | 17 | 861.0 | 861.0 | 68.0 |
| discovery | 0 | 649 | 463 | 4 | 259 | 486.0 | 486.0 | 42.4 |
| discovery | 30 | 182 | 46 | 1 | 151 | 187.9 | 187.9 | 508.5 |
| discovery | 60 | 135 | 22 | 2 | 123 | 187.1 | 187.1 | 87.6 |
| discovery | 120 | 98 | 7 | 1 | 93 | 193.0 | 193.0 | 68.9 |
| replication | 0 | 383 | 260 | 12 | 188 | 679.3 | 679.3 | 22.5 |
| replication | 30 | 111 | 22 | 9 | 96 | 601.3 | 601.3 | 43.4 |
| replication | 60 | 80 | 10 | 3 | 76 | 594.4 | 594.4 | 47.5 |
| replication | 120 | 59 | 3 | 1 | 56 | 605.5 | 605.5 | 53.6 |

*September 2024 to June 2026, VIC to NSW. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 62. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 16 | 3 | 0 | 18.8% |
| not exposed | 64 | 7 | 3 | 11.5% |

*September 2025 to June 2026, VIC to NSW. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 63. Case selection, VIC to NSW**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-03-10 02:10:00 | 2025-03-11 02:10:00 | 1,120.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2025-11-25 12:20:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-07-07 20:05:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-02-03 18:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-03-10 02:10:00 the schedule was 823 MW towards the destination against a reported 823 MW limit. Headroom was 0 MW. The source price was A$35.95/MWh and the destination price A$75.66/MWh. The asset contributed A$2,042 signed; the positive directional pool was A$2,042. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 214.9 MW: 272.8 MW of flow growth plus -57.9 MW of limit contraction. Reported setter at the start: V::N_NIL_V1|2024-10-31 00:00:00|1. At the selected end: V^^N_4+07_1|2025-03-04 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was confirmed economically binding; scheduled flow was 852 MW and the destination premium was A$49.66/MWh. [21]

![Exhibit 64. VNI, VIC to NSW: median onset at 2025-03-10 02:10:00](figures/exhibit-15.png)

*Exhibit 64. VNI, VIC to NSW: median onset at 2025-03-10 02:10:00. At minute zero: Out = Collector - Marulan (4) and Canberra - Lower Tumut (07) 330 kV Lines, avoid voltage collapse around Murray for loss of all APD potlines. Linked equation: V^^N_4+07_1 v1; reported setter V^^N_4+07_1, published setter marginal value -30.19. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 65. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2025-03-11 02:10:00 | ER01 | 615.6 |
| analogue | 2025-03-11 02:10:00 | ER02 | 615.6 |
| event | 2025-03-10 02:10:00 | KPP_1 | 665.7 |
| event | 2025-03-10 02:10:00 | LYA1 | 499.8 |
| event | 2025-03-10 02:10:00 | LYA3 | 499.8 |
| event | 2025-03-10 02:10:00 | LYA4 | 499.8 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

### NSW to VIC: pressure, transfer and price

NSW to VIC: high versus low source available solar at midday. The replication difference in next-hour onset incidence was +4.10 percentage points (26 matched hours; 18 exposed and 16 control days). Decision: not replicated. Dispatch evidence: no positive upstream dispatch response. [10] [11]

**Exhibit 66. Comparable hours and uncertainty, NSW to VIC**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 303 | 48 | 15.8% | 1.23 | 2.31 | 0.66 to 3.57 |
| September 2025 to June 2026 | 873 | 26 | 3.0% | 1.52 | 4.10 | -2.59 to 9.32 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: fewer than 20 distinct days per arm; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 0 of 21 omissions. Restricting both arms to higher-quality observations produced 4.10 percentage points from 26 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 67. From dispatch to money, NSW to VIC**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 26 | 1.92 | 1.44 | 0.48 |
| Directional flow growth | MW | 26 | -34.62 | -12.95 | -21.66 |
| Directional limit contraction | MW | 26 | 7.82 | -26.70 | 34.52 |
| Origin price | A$/MWh | 26 | 0.49 | 63.87 | -63.38 |
| Destination price | A$/MWh | 26 | -2.21 | 25.47 | -27.68 |
| Positive pool cash | A$ per outcome hour | 26 | 48.02 | 177.13 | -129.12 |
| Negative pool cash | A$ per outcome hour | 26 | -11.99 | -1,232.89 | 1,220.90 |
| Origin generation change | MW | 26 | 103.79 | 327.72 | -223.94 |
| Origin gas output change | MW | 26 | 0.52 | 50.06 | -49.54 |
| Origin solar output change | MW | 26 | -78.58 | -29.88 | -48.70 |
| Origin wind output change | MW | 26 | 23.75 | 17.03 | 6.72 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 68. Network and fuel alternatives, NSW to VIC**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 55 | 75 | 166 | 0.36 | diagnostic association | not observed |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 69. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 3,531 | 189 | 7,320 | 518 | 1,583 | 2,076 | -222.9 | 458.0 | 704.0 |
| Autumn | midday | 11,040 | 6,226 | 25 | 4,789 | 156 | 1,477 | 4,606 | 63.7 | 658.2 | 625.3 |
| Autumn | overnight | 30,912 | 9,041 | 10 | 21,861 | 986 | 2,979 | 4,942 | -322.9 | 403.7 | 725.3 |
| Spring | evening | 10,920 | 2,396 | 394 | 8,130 | 594 | 1,210 | 1,874 | -444.6 | 554.8 | 973.3 |
| Spring | midday | 10,920 | 5,250 | 497 | 5,173 | 263 | 2,445 | 5,082 | 0.0 | 666.5 | 641.8 |
| Spring | overnight | 30,576 | 7,174 | 204 | 23,198 | 1,657 | 2,786 | 5,316 | -529.2 | 402.3 | 873.7 |
| Summer | evening | 10,800 | 3,628 | 321 | 6,851 | 603 | 1,957 | 2,257 | -238.0 | 516.8 | 778.2 |
| Summer | midday | 10,800 | 7,265 | 436 | 3,099 | 240 | 2,879 | 5,848 | 156.4 | 742.7 | 560.9 |
| Summer | overnight | 30,240 | 10,747 | 188 | 19,305 | 1,553 | 4,399 | 6,326 | -280.3 | 397.1 | 702.5 |
| Winter | evening | 7,320 | 2,713 | 21 | 4,586 | 859 | 410 | 1,244 | -191.0 | 533.6 | 619.5 |
| Winter | midday | 7,320 | 3,274 | 1 | 4,045 | 577 | 1,839 | 1,651 | -66.4 | 443.9 | 424.3 |
| Winter | overnight | 20,496 | 6,960 | 2 | 13,534 | 1,644 | 2,995 | 2,493 | -325.5 | 371.8 | 664.6 |

*September 2024 to June 2026, NSW to VIC. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 21,707 confirmed binding ends, the reported setter was confirmed in 21,496 (99.0%); another linked binding equation appeared in 618. These groups can overlap. Independently, 25,799, 27,186 and 28,842 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 70. VNI: pressure at different levels of headroom](figures/exhibit-16.png)

*Exhibit 70. VNI: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 811 onsets across 121,484 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 71. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 100 | 48 | 230.3 | -10.9 |
| descriptive | limit-led | 27 | 20 | -52.8 | 231.7 |
| descriptive | mixed | 25 | 22 | 106.5 | 84.9 |
| discovery | flow-led | 292 | 164 | 310.6 | -29.1 |
| discovery | limit-led | 109 | 85 | -28.7 | 518.3 |
| discovery | mixed | 45 | 41 | 149.2 | 124.0 |
| replication | flow-led | 226 | 137 | 260.9 | -15.6 |
| replication | limit-led | 29 | 25 | -16.8 | 201.4 |
| replication | mixed | 32 | 26 | 108.3 | 89.7 |

*September 2024 to June 2026, NSW to VIC. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 72. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 152 | 108 | 5 | 54 | 309.3 | 309.3 | 17.3 |
| descriptive | 30 | 39 | 15 | 0 | 32 | 202.5 | 202.5 | 65.1 |
| descriptive | 60 | 24 | 9 | 1 | 21 | 192.9 | 192.9 | 80.0 |
| descriptive | 120 | 12 | 4 | 1 | 12 | 146.3 | 146.3 | 70.5 |
| discovery | 0 | 446 | 296 | 40 | 213 | 311.3 | 311.3 | -6.1 |
| discovery | 30 | 110 | 39 | 8 | 91 | 282.9 | 282.9 | 55.4 |
| discovery | 60 | 63 | 14 | 2 | 57 | 261.3 | 261.3 | 66.0 |
| discovery | 120 | 31 | 8 | 0 | 31 | 372.9 | 372.9 | 72.4 |
| replication | 0 | 287 | 219 | 12 | 153 | 292.4 | 292.4 | 12.9 |
| replication | 30 | 56 | 19 | 3 | 51 | 306.6 | 306.6 | 54.6 |
| replication | 60 | 34 | 15 | 5 | 32 | 316.4 | 316.4 | 68.2 |
| replication | 120 | 6 | 0 | 1 | 6 | 373.5 | 373.5 | 74.9 |

*September 2024 to June 2026, NSW to VIC. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 73. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| not exposed | 34 | 15 | 5 | 51.7% |

*September 2025 to June 2026, NSW to VIC. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 74. Case selection, NSW to VIC**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-11-06 06:25:00 | 2025-11-03 06:25:00 | 885.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2024-11-26 17:40:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-02-03 18:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-02-03 18:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-11-06 06:25:00 the schedule was 763 MW towards the destination against a reported 763 MW limit. Headroom was 0 MW. The source price was -A$2.20/MWh and the destination price A$0.72/MWh. The asset contributed A$154 signed; the positive directional pool was A$154. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 255.8 MW: 493.3 MW of flow growth plus -237.5 MW of limit contraction. Reported setter at the start: N^^V_NIL_1|2025-10-30 00:00:00|1. At the selected end: N^^V_NIL_1|2025-10-30 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was unknown; scheduled flow was 440 MW and the destination premium was A$0.24/MWh. [21]

![Exhibit 75. VNI, NSW to VIC: median onset at 2025-11-06 06:25:00](figures/exhibit-17.png)

*Exhibit 75. VNI, NSW to VIC: median onset at 2025-11-06 06:25:00. At minute zero: Out = Nil, avoid voltage collapse at Southern NSW for loss of the largest Vic generating unit or Basslink. Linked equation: N^^V_NIL_1 v1; reported setter N^^V_NIL_1, published setter marginal value -2.95. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 76. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2025-11-03 06:25:00 | MREHA1 | 0.0 |
| analogue | 2025-11-03 06:25:00 | STAN-2 | 174.5 |
| event | 2025-11-06 06:25:00 | ER02 | 310.4 |
| event | 2025-11-06 06:25:00 | MCKAY1 | 133.5 |
| event | 2025-11-06 06:25:00 | WALGRV1 | 0.0 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

**Exhibit 77. Measured unit terms on an unchanged setter**

| NEM end | Largest measured unit | Unit term (MW) | All measured local terms (MW) | RHS (MW) | Unresolved (MW) |
| --- | --- | --- | --- | --- | --- |
| 2025-02-03 18:40:00 | TUMUT3 | 85.8 | 34.4 | 2.4 | 1.1 |
| 2025-11-06 06:25:00 | MURRAY | 239.1 | 284.3 | -56.3 | 9.5 |

*September 2024 to June 2026. Directional limit change in MW, not headroom consumption. The unresolved amount is retained rather than assigned to the largest unit. [25]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 78. VNI: where the case dates fell in the cash record](figures/exhibit-18.png)

*Exhibit 78. VNI: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

**Exhibit 79. Does the flow signature also occur on another clock or path?**

| Direction | Comparison | Matched h | Exposed MW | Comparison MW | Difference MW |
| --- | --- | --- | --- | --- | --- |
| NSW to VIC | minus_7d | 0 | not observed | not observed | not observed |
| NSW to VIC | plus_7d | 0 | not observed | not observed | not observed |
| NSW to VIC | matched_nonbinding | 2 | 79.5 | -254.5 | 333.9 |
| VIC to NSW | minus_7d | 3 | 83.2 | 66.8 | 16.4 |
| VIC to NSW | plus_7d | 3 | 141.3 | -112.5 | 253.8 |
| VIC to NSW | matched_nonbinding | 7 | 86.0 | -59.7 | 145.7 |

*September 2025 to June 2026. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path. [13]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-heywood"></a>

## Heywood: Surplus SA wind and the ability to import after sunset

- SA to VIC: 31,337 confirmed binding intervals; status known for 157,444 of 192,384 intervals on 653 of 668 delivery days (September 2024 to June 2026).
- VIC to SA: 38,652 confirmed binding intervals; status known for 148,763 of 192,384 intervals on 665 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2024-09, SA to VIC: 795 of 8,640 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

South Australian wind can supply Victoria or displace South Australian gas. If Victorian wind rises at the same time, or storage absorbs the surplus, the eastbound change may be small. In reverse, a rise in SA demand net of grid renewables tests the pull on Victorian supply. Compare the same clocks on Murraylink. [30] [2]

Distributed solar reduces operational demand, but operational demand does not measure load armed for under-frequency shedding. Two equally sunny hours cannot by themselves identify a protection constraint. An effective equation, armed load and the available import headroom are distinct observations. [30] [9]

Same border and regional prices: [compare Murraylink](#corridor-murraylink).

### SA to VIC: pressure, transfer and price

SA to VIC: high versus low source available wind. The replication difference in next-hour onset incidence was +1.97 percentage points (905 matched hours; 158 exposed and 122 control days). Decision: not replicated. Dispatch evidence: no positive upstream dispatch response. [10] [11]

**Exhibit 80. Comparable hours and uncertainty, SA to VIC**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 1,454 | 280 | 19.3% | 1.97 | 3.75 | 1.50 to 5.85 |
| September 2025 to June 2026 | 2,101 | 905 | 43.1% | 1.52 | 1.97 | 0.07 to 3.80 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 0 of 42 omissions. Restricting both arms to higher-quality observations produced 1.96 percentage points from 904 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 81. From dispatch to money, SA to VIC**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 905 | 2.90 | 1.29 | 1.60 |
| Directional flow growth | MW | 905 | -14.50 | 5.09 | -19.59 |
| Directional limit contraction | MW | 905 | -1.25 | 6.36 | -7.61 |
| Origin price | A$/MWh | 905 | 21.46 | 244.59 | -223.14 |
| Destination price | A$/MWh | 905 | 19.37 | 95.42 | -76.05 |
| Positive pool cash | A$ per outcome hour | 905 | 364.25 | 39.58 | 324.67 |
| Negative pool cash | A$ per outcome hour | 905 | -635.48 | -19.72 | -615.76 |
| Origin generation change | MW | 0 | not observed | not observed | not observed |
| Origin gas output change | MW | 905 | -2.82 | -16.87 | 14.05 |
| Origin solar output change | MW | 905 | 1.73 | 5.23 | -3.50 |
| Origin wind output change | MW | 905 | -35.91 | 18.47 | -54.38 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 82. Network and fuel alternatives, SA to VIC**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 127 | 235 | 1,386 | 0.04 | diagnostic association | not observed |
| High versus low verified load armed for shedding | 0 | 0 | 0 | not observed | untestable | no hourly measurement: verified_ufls_relay_mw |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 83. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 2,717 | 12 | 8,311 | 2,016 | 587 | 1,649 | -192.6 | 255.8 | 390.5 |
| Autumn | midday | 11,040 | 4,460 | 5 | 6,575 | 1,832 | 1,597 | 4,196 | -77.8 | 372.3 | 328.3 |
| Autumn | overnight | 30,912 | 7,852 | 26 | 23,034 | 4,472 | 1,362 | 5,629 | -255.1 | 316.5 | 472.2 |
| Spring | evening | 10,920 | 5,896 | 8 | 5,016 | 536 | 1,918 | 1,967 | 36.3 | 500.0 | 342.0 |
| Spring | midday | 10,920 | 8,382 | 0 | 2,538 | 855 | 4,132 | 5,811 | 295.0 | 474.1 | 79.4 |
| Spring | overnight | 30,576 | 13,574 | 19 | 16,983 | 1,814 | 4,199 | 7,498 | -53.0 | 489.2 | 440.1 |
| Summer | evening | 10,800 | 4,614 | 7 | 6,179 | 2,668 | 1,641 | 2,544 | -68.6 | 268.9 | 232.0 |
| Summer | midday | 10,800 | 5,834 | 2 | 4,964 | 2,904 | 2,806 | 5,615 | 40.9 | 315.6 | 30.8 |
| Summer | overnight | 30,240 | 9,074 | 24 | 21,142 | 5,563 | 1,883 | 7,679 | -170.1 | 384.9 | 412.8 |
| Winter | evening | 7,320 | 3,593 | 21 | 3,706 | 1,006 | 1,349 | 1,270 | -4.1 | 203.5 | 192.8 |
| Winter | midday | 7,320 | 3,932 | 7 | 3,381 | 705 | 2,439 | 1,660 | 25.8 | 224.8 | 122.4 |
| Winter | overnight | 20,496 | 9,777 | 24 | 10,695 | 2,795 | 4,027 | 3,854 | -16.9 | 233.6 | 235.6 |

*September 2024 to June 2026, SA to VIC. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 31,337 confirmed binding ends, the reported setter was confirmed in 30,854 (98.5%); another linked binding equation appeared in 7,535. These groups can overlap. Independently, 26,547, 28,632 and 31,509 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 84. Heywood: pressure at different levels of headroom](figures/exhibit-19.png)

*Exhibit 84. Heywood: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 848 onsets across 97,967 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 85. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 91 | 45 | 133.3 | -33.0 |
| descriptive | limit-led | 28 | 18 | -7.1 | 108.9 |
| descriptive | mixed | 14 | 11 | 101.4 | 103.2 |
| descriptive | no net consumption | 1 | 1 | 16.0 | -16.0 |
| discovery | flow-led | 157 | 108 | 172.8 | -16.3 |
| discovery | limit-led | 154 | 113 | -33.4 | 274.2 |
| discovery | mixed | 38 | 32 | 98.1 | 99.3 |
| replication | flow-led | 185 | 120 | 167.0 | -8.6 |
| replication | limit-led | 218 | 139 | -24.0 | 304.8 |
| replication | mixed | 50 | 44 | 139.6 | 130.5 |
| replication | no net consumption | 1 | 1 | 51.7 | -51.7 |

*September 2024 to June 2026, SA to VIC. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 86. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 134 | 96 | 0 | 53 | 173.0 | 173.0 | -4.3 |
| descriptive | 30 | 38 | 8 | 0 | 30 | 136.7 | 136.7 | 14.4 |
| descriptive | 60 | 30 | 4 | 0 | 24 | 116.2 | 116.2 | 23.7 |
| descriptive | 120 | 20 | 2 | 0 | 17 | 91.6 | 91.6 | 37.7 |
| discovery | 0 | 349 | 257 | 24 | 178 | 162.7 | 162.7 | 8.5 |
| discovery | 30 | 68 | 21 | 2 | 54 | 82.1 | 82.1 | 25.5 |
| discovery | 60 | 45 | 11 | 1 | 41 | 11.7 | 11.7 | 59.7 |
| discovery | 120 | 28 | 4 | 0 | 26 | -9.3 | -9.3 | 55.9 |
| replication | 0 | 454 | 331 | 9 | 219 | 175.9 | 175.9 | 0.3 |
| replication | 30 | 114 | 36 | 1 | 94 | 116.4 | 116.4 | 21.1 |
| replication | 60 | 77 | 11 | 0 | 70 | 19.3 | 19.3 | 28.4 |
| replication | 120 | 54 | 7 | 2 | 52 | -59.6 | -59.6 | 40.0 |

*September 2024 to June 2026, SA to VIC. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 87. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 35 | 7 | 0 | 20.0% |
| not exposed | 42 | 4 | 0 | 9.5% |

*September 2025 to June 2026, SA to VIC. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 88. Case selection, SA to VIC**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-12-20 18:10:00 | 2025-12-07 18:10:00 | 937.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2025-12-28 22:45:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2026-01-09 19:50:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-09-22 19:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-12-20 18:10:00 the schedule was -198 MW towards the destination against a reported -198 MW limit. Headroom was 0 MW. The source price was -A$2.10/MWh and the destination price -A$1.58/MWh. The asset contributed A$0 signed; the positive directional pool was A$0. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 170.1 MW: -392.2 MW of flow growth plus 562.4 MW of limit contraction. Reported setter at the start: V^^V_NIL_KGTS|2025-12-09 00:00:00|1. At the selected end: V^^V_NIL_KGTS_2|2025-12-09 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was -348 MW and the destination premium was -A$10.93/MWh. [21]

![Exhibit 89. Heywood, SA to VIC: median onset at 2025-12-20 18:10:00](figures/exhibit-20.png)

*Exhibit 89. Heywood, SA to VIC: median onset at 2025-12-20 18:10:00. At minute zero: Out= Nil, avoid voltage collapse for loss of Horsham - Murra Warra - Kiamal 220kV line. Murraylink VFRB enabled. Swamp if Murraylink VFRB disabled.. Linked equation: V^^V_NIL_KGTS_2 v1; reported setter V^^V_NIL_KGTS_2, published setter marginal value -1.64. 49 event and 49 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. Dashed lines use the separate comparison date. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 90. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| analogue | 2025-12-07 18:10:00 | MP1 | 647.1 |
| analogue | 2025-12-07 18:10:00 | MP2 | 647.1 |
| event | 2025-12-20 18:10:00 | KESSB1 | -13.2 |
| event | 2025-12-20 18:10:00 | PAREPW1 | 105.9 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

### VIC to SA: pressure, transfer and price

VIC to SA: large versus small destination residual-demand ramp. The replication difference in next-hour onset incidence was -0.27 percentage points (451 matched hours; 202 exposed and 210 control days). Decision: not replicated. Dispatch evidence: dispatch and flow response without higher confirmed onset incidence. [10] [11]

**Exhibit 91. Comparable hours and uncertainty, VIC to SA**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 1,452 | 235 | 16.2% | 0.48 | 0.65 | -2.14 to 3.25 |
| September 2025 to June 2026 | 1,549 | 451 | 29.1% | 0.43 | -0.27 | -3.31 to 1.84 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: match fraction below 60%; discovery: imbalance above 0.2 or unmeasured; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 1 of 43 omissions. Restricting both arms to higher-quality observations produced -0.19 percentage points from 451 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 92. From dispatch to money, VIC to SA**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 451 | 3.07 | 2.80 | 0.27 |
| Directional flow growth | MW | 451 | 10.26 | -20.02 | 30.28 |
| Directional limit contraction | MW | 451 | -9.63 | 20.58 | -30.21 |
| Origin price | A$/MWh | 451 | 48.93 | 35.35 | 13.59 |
| Destination price | A$/MWh | 451 | 45.70 | 29.52 | 16.18 |
| Positive pool cash | A$ per outcome hour | 451 | 918.16 | 384.16 | 534.00 |
| Negative pool cash | A$ per outcome hour | 451 | -761.82 | -620.21 | -141.61 |
| Origin generation change | MW | 443 | 86.34 | -13.36 | 99.71 |
| Origin gas output change | MW | 443 | 15.01 | -2.38 | 17.39 |
| Origin solar output change | MW | 451 | -24.04 | -13.52 | -10.52 |
| Origin wind output change | MW | 451 | -7.83 | 76.61 | -84.44 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 93. Network and fuel alternatives, VIC to SA**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 120 | 241 | 1,107 | 0.31 | diagnostic association | not observed |
| High versus low verified load armed for shedding | 0 | 0 | 0 | not observed | untestable | no hourly measurement: verified_ufls_relay_mw |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 94. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 8,311 | 12 | 2,717 | 520 | 2,343 | 1,649 | 192.6 | 544.4 | 268.4 |
| Autumn | midday | 11,040 | 6,575 | 5 | 4,460 | 880 | 2,928 | 4,196 | 77.8 | 299.8 | 167.1 |
| Autumn | overnight | 30,912 | 23,034 | 26 | 7,852 | 1,732 | 8,846 | 5,629 | 255.1 | 516.3 | 174.2 |
| Spring | evening | 10,920 | 5,016 | 8 | 5,896 | 868 | 1,045 | 1,967 | -36.3 | 431.4 | 399.9 |
| Spring | midday | 10,920 | 2,538 | 0 | 8,382 | 1,046 | 903 | 5,811 | -295.0 | 214.4 | 453.4 |
| Spring | overnight | 30,576 | 16,983 | 19 | 13,574 | 2,366 | 5,632 | 7,498 | 53.0 | 432.6 | 290.6 |
| Summer | evening | 10,800 | 6,179 | 7 | 4,614 | 1,017 | 2,508 | 2,544 | 68.6 | 467.3 | 274.4 |
| Summer | midday | 10,800 | 4,964 | 2 | 5,834 | 1,179 | 2,941 | 5,615 | -40.9 | 220.7 | 202.4 |
| Summer | overnight | 30,240 | 21,142 | 24 | 9,074 | 2,369 | 8,039 | 7,679 | 170.1 | 490.0 | 193.0 |
| Winter | evening | 7,320 | 3,706 | 21 | 3,593 | 1,088 | 1,618 | 1,270 | 4.1 | 216.8 | 192.8 |
| Winter | midday | 7,320 | 3,381 | 7 | 3,932 | 1,748 | 1,801 | 1,660 | -25.8 | 133.4 | 137.8 |
| Winter | overnight | 20,496 | 10,695 | 24 | 9,777 | 3,808 | 5,844 | 3,854 | 16.9 | 212.7 | 140.9 |

*September 2024 to June 2026, VIC to SA. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 38,652 confirmed binding ends, the reported setter was confirmed in 37,484 (97.0%); another linked binding equation appeared in 9,660. These groups can overlap. Independently, 41,831, 44,922 and 48,885 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 95. Heywood: pressure at different levels of headroom](figures/exhibit-21.png)

*Exhibit 95. Heywood: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 1,111 onsets across 78,809 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 96. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 97 | 41 | 143.9 | -27.6 |
| descriptive | limit-led | 42 | 23 | -9.0 | 159.6 |
| descriptive | mixed | 9 | 8 | 65.9 | 74.3 |
| discovery | flow-led | 179 | 110 | 146.9 | -2.2 |
| discovery | limit-led | 174 | 104 | -14.0 | 235.1 |
| discovery | mixed | 39 | 36 | 72.1 | 80.3 |
| discovery | no net consumption | 1 | 1 | 44.1 | -44.1 |
| replication | flow-led | 333 | 179 | 134.6 | -0.3 |
| replication | limit-led | 229 | 143 | -17.7 | 261.9 |
| replication | mixed | 82 | 62 | 86.0 | 70.7 |
| replication | no net consumption | 1 | 1 | 51.0 | -51.0 |

*September 2024 to June 2026, VIC to SA. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 97. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 148 | 119 | 2 | 48 | 48.3 | 48.3 | -4.8 |
| descriptive | 30 | 27 | 7 | 0 | 24 | 41.5 | 41.5 | 3.2 |
| descriptive | 60 | 20 | 4 | 1 | 18 | 31.3 | 31.3 | 16.2 |
| descriptive | 120 | 14 | 0 | 1 | 13 | 82.7 | 82.7 | 8.2 |
| discovery | 0 | 393 | 307 | 16 | 184 | 149.5 | 149.5 | 9.9 |
| discovery | 30 | 70 | 30 | 5 | 61 | 197.5 | 197.5 | 26.3 |
| discovery | 60 | 35 | 15 | 3 | 34 | 135.4 | 135.4 | 18.2 |
| discovery | 120 | 13 | 2 | 0 | 13 | 140.7 | 140.7 | 38.2 |
| replication | 0 | 645 | 507 | 14 | 256 | 210.2 | 210.2 | 5.9 |
| replication | 30 | 124 | 38 | 6 | 102 | 182.8 | 182.8 | 28.2 |
| replication | 60 | 80 | 31 | 0 | 71 | 196.2 | 196.2 | 27.9 |
| replication | 120 | 43 | 7 | 0 | 43 | 222.5 | 222.5 | 37.1 |

*September 2024 to June 2026, VIC to SA. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 98. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 33 | 13 | 0 | 39.4% |
| not exposed | 47 | 18 | 0 | 38.3% |

*September 2025 to June 2026, VIC to SA. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 99. Case selection, VIC to SA**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-07-03 16:40:00 | not observed | 1,186.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2024-10-23 07:30:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-09-24 22:00:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-09-22 19:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| documented alternative: like rooftop output at different protection headroom | 2024-12-01 05:45:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| documented ordinary analogue: like rooftop output at different protection headroom | 2024-12-08 05:45:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-07-03 16:40:00 the schedule was 196 MW towards the destination against a reported 196 MW limit. Headroom was 0 MW. The source price was A$226.97/MWh and the destination price A$299.59/MWh. The asset contributed A$804 signed; the positive directional pool was A$804. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 147.8 MW: 189.4 MW of flow growth plus -41.6 MW of limit contraction. Reported setter at the start: F_S++SETB_R6|2024-10-09 00:00:00|1. At the selected end: V::S_SETB_TBSE_2|2025-06-24 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was confirmed economically binding; scheduled flow was 171 MW and the destination premium was A$13.87/MWh. [21]

![Exhibit 100. Heywood, VIC to SA: median onset at 2025-07-03 16:40:00](figures/exhibit-22.png)

*Exhibit 100. Heywood, VIC to SA: median onset at 2025-07-03 16:40:00. At minute zero: Out = South East to Tailem Bend 275 kV line, SA Islanded for loss of parallel line, SA Raise 6 sec Requirement for risk of islanding; Out = South East to Tailem Bend 275 kV line, SA Islanded for loss of parallel line, SA Raise 60 sec Requirement for risk of islanding; Out= one South East to Tailem Bend 275kV line (NOTE: with both Black Range series capacitors O/S or I/S); Vic to SA Transient Stability limit for loss of one of the Tailem Bend-South East 275kV lines.. Linked equation: F_S++SETB_R6 v1; F_S++SETB_R60 v1; V::S_SETB_TBSE_2 v1; reported setter V::S_SETB_TBSE_2, published setter marginal value -67.17. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 101. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2025-07-03 16:40:00 | ER03 | 699.5 |
| event | 2025-07-03 16:40:00 | PPCCGT | 337.6 |
| event | 2025-07-03 16:40:00 | VBB1 | -159.3 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

Nearest documented case only. The registered exposure and contrary-day comparison did not qualify; this timeline does not establish the proposed mechanism. [24]

At 2024-12-01 05:45:00 the schedule was 596 MW towards the destination against a reported 596 MW limit. Headroom was 0 MW. The source price was A$12.01/MWh and the destination price A$45.52/MWh. The asset contributed A$1,610 signed; the positive directional pool was A$1,859. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 0.0 MW: 8.9 MW of flow growth plus -8.9 MW of limit contraction. Reported setter at the start: V:S_600_HY_TEST_DYN|2023-09-14 00:00:00|1. At the selected end: V_S_HEYWOOD_UFLS|2024-10-08 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was 491 MW and the destination premium was -A$3.76/MWh. [21]

![Exhibit 102. Heywood, VIC to SA: documented alternative: like rooftop output at different protection headroom at 2024-12-01 05:45:00](figures/exhibit-23.png)

*Exhibit 102. Heywood, VIC to SA: documented alternative: like rooftop output at different protection headroom at 2024-12-01 05:45:00. At minute zero: Out = NIL, prevent transient instability for fault and trip of a HWTS-SMTS 500 kV line, VIC accelerates. Yallourn W G1 on 500kV.; Out= Nil, Limit Heywood flows when SA under frequency load shedding (UFLS) is insufficient (i.e. when UFLS blocks in SA <1000 MW) to manage for double-circuit loss of Heywood IC. Note: Constraint is swamped if UFLS blocks >= 1000 MW.. Linked equation: V::N_NIL_V2 v1; V_S_HEYWOOD_UFLS v1; reported setter V_S_HEYWOOD_UFLS, published setter marginal value -0.46. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 103. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2024-12-01 05:45:00 | LOYYB2 | 476.9 |
| event | 2024-12-01 05:45:00 | VP5 | 346.4 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

Nearest documented case only. The registered exposure and contrary-day comparison did not qualify; this timeline does not establish the proposed mechanism. [24]

At 2024-12-08 05:45:00 the schedule was 304 MW towards the destination against a reported 523 MW limit. Headroom was 218 MW. The source price was A$61.19/MWh and the destination price A$65.93/MWh. The asset contributed A$59 signed; the positive directional pool was A$83. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 11.6 MW: -3.9 MW of flow growth plus 15.5 MW of limit contraction. Reported setter at the start: V_S_NIL_ROCOF|2024-09-03 00:00:00|1. At the selected end: V_S_NIL_ROCOF|2024-09-03 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was 295 MW and the destination premium was -A$2.20/MWh. [21]

![Exhibit 104. Heywood, VIC to SA: documented ordinary analogue: like rooftop output at different protection headroom at 2024-12-08 05:45:00](figures/exhibit-24.png)

*Exhibit 104. Heywood, VIC to SA: documented ordinary analogue: like rooftop output at different protection headroom at 2024-12-08 05:45:00. At minute zero: not observed. Linked equation: not observed; reported setter V_S_NIL_ROCOF, published setter marginal value 0.00. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 105. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2024-12-08 05:45:00 | STAN-1 | 225.1 |
| event | 2024-12-08 05:45:00 | STAN-2 | 225.1 |
| event | 2024-12-08 05:45:00 | STAN-3 | 225.1 |
| event | 2024-12-08 05:45:00 | STAN-4 | 225.1 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 106. Heywood: where the case dates fell in the cash record](figures/exhibit-25.png)

*Exhibit 106. Heywood: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

**Exhibit 107. Does the flow signature also occur on another clock or path?**

| Direction | Comparison | Matched h | Exposed MW | Comparison MW | Difference MW |
| --- | --- | --- | --- | --- | --- |
| VIC to SA | minus_7d | 25 | 39.7 | 26.7 | 13.0 |
| VIC to SA | plus_7d | 25 | 43.8 | -6.9 | 50.7 |
| VIC to SA | matched_nonbinding | 59 | 42.7 | -28.5 | 71.2 |
| VIC to SA | contemporaneous_sibling | 8 | -3.1 | -14.8 | 11.7 |
| SA to VIC | minus_7d | 54 | 2.9 | -1.5 | 4.4 |
| SA to VIC | plus_7d | 65 | 8.2 | 20.0 | -11.8 |
| SA to VIC | matched_nonbinding | 103 | 4.2 | -0.1 | 4.2 |
| SA to VIC | contemporaneous_sibling | 12 | -12.7 | -3.7 | -9.0 |

*September 2025 to June 2026. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path. [13]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-murraylink"></a>

## Murraylink: Inland generation and a second route into South Australia

- VIC to SA: 47,146 confirmed binding intervals; status known for 57,465 of 192,384 intervals on 621 of 668 delivery days (September 2024 to June 2026).
- SA to VIC: 61,890 confirmed binding intervals; status known for 66,531 of 192,384 intervals on 648 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2024-11, VIC to SA: 960 of 8,640 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

The westbound contrast uses available solar at inland Victorian units linked to the dated network equations. Statewide solar is not a substitute. Eastbound, SA wind faces the same Victorian demand as on Heywood; different flows on the two paths can still reflect different local network conditions. [1] [2]

A scheme that permits more transfer before a contingency has not necessarily operated. Test the applicable equation against local generation and the signed change on Heywood. Without independent scheme telemetry retain the local movement, not a claim about a particular runback. [1] [9]

Same border and regional prices: [compare Heywood](#corridor-heywood).

### VIC to SA: pressure, transfer and price

VIC to SA: high versus low available inland solar at electrically linked Victorian units. The replication difference in next-hour onset incidence was not estimable (0 matched hours; 0 exposed and 0 control days). Decision: untestable. Dispatch evidence: untestable: no comparable covered observations. [10] [11]

**Exhibit 108. Comparable hours and uncertainty, VIC to SA**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 2 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 1 | 0 | 0.0% | not observed | not observed | not observed to not observed |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: no complete covered at-risk exposed or control hours. [10]

From dispatch to money, VIC to SA: no qualifying observations were recorded. September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]

**Exhibit 109. Network and fuel alternatives, VIC to SA**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 0 | 0 | 0 | not observed | untestable | no complete covered at-risk exposed or control hours |
| High versus low verified load armed for shedding | 0 | 0 | 0 | not observed | untestable | no hourly measurement: verified_ufls_relay_mw |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 110. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 8,793 | 623 | 1,624 | 1,229 | 3,097 | 2,307 | 36.0 | 107.0 | 71.0 |
| Autumn | midday | 11,040 | 8,745 | 540 | 1,755 | 1,021 | 6,942 | 4,219 | 133.2 | 138.4 | 0.0 |
| Autumn | overnight | 30,912 | 22,313 | 1,555 | 7,044 | 6,018 | 10,573 | 7,054 | 45.0 | 107.0 | 2.7 |
| Spring | evening | 10,920 | 6,363 | 1,210 | 3,347 | 1,814 | 3,193 | 2,576 | 18.0 | 89.0 | 64.0 |
| Spring | midday | 10,920 | 8,142 | 1,020 | 1,758 | 1,301 | 8,295 | 3,945 | 144.5 | 145.9 | 0.0 |
| Spring | overnight | 30,576 | 18,948 | 3,120 | 8,508 | 6,685 | 11,013 | 8,058 | 27.0 | 98.0 | 0.0 |
| Summer | evening | 10,800 | 8,162 | 765 | 1,873 | 1,555 | 5,150 | 3,698 | 54.0 | 116.0 | 0.0 |
| Summer | midday | 10,800 | 9,564 | 535 | 701 | 455 | 9,402 | 5,112 | 153.0 | 153.8 | 0.0 |
| Summer | overnight | 30,240 | 23,106 | 736 | 6,398 | 5,645 | 11,018 | 9,699 | 54.0 | 125.0 | 0.0 |
| Winter | evening | 7,320 | 3,255 | 1,423 | 2,642 | 1,679 | 1,931 | 1,615 | 0.0 | 53.0 | 35.3 |
| Winter | midday | 7,320 | 3,751 | 1,310 | 2,259 | 1,553 | 3,104 | 2,220 | 9.0 | 67.0 | 0.0 |
| Winter | overnight | 20,496 | 8,957 | 3,506 | 8,033 | 6,454 | 6,531 | 4,194 | 0.0 | 29.1 | 0.0 |

*September 2024 to June 2026, VIC to SA. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 47,146 confirmed binding ends, the reported setter was confirmed in 41,759 (88.6%); another linked binding equation appeared in 11,081. These groups can overlap. Independently, 79,221, 83,396 and 89,286 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 111. Murraylink: pressure at different levels of headroom](figures/exhibit-26.png)

*Exhibit 111. Murraylink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 111 onsets across 2,512 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 112. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 6 | 5 | 47.0 | 0.1 |
| descriptive | limit-led | 4 | 4 | -0.6 | 23.1 |
| descriptive | mixed | 2 | 2 | 44.9 | 30.2 |
| discovery | flow-led | 15 | 11 | 40.7 | 2.0 |
| discovery | limit-led | 32 | 26 | -4.8 | 26.4 |
| discovery | mixed | 13 | 13 | 8.9 | 8.5 |
| replication | flow-led | 25 | 14 | 27.1 | -2.7 |
| replication | limit-led | 39 | 27 | -3.5 | 42.4 |
| replication | mixed | 7 | 7 | 10.3 | 13.7 |

*September 2024 to June 2026, VIC to SA. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 113. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 12 | 9 | 0 | 10 | 41.3 | 41.3 | 32.4 |
| descriptive | 30 | 3 | 2 | 0 | 3 | 72.8 | 72.8 | 149.8 |
| descriptive | 60 | 1 | 0 | 0 | 1 | 88.5 | 88.5 | 98.2 |
| descriptive | 120 | 1 | 0 | 0 | 1 | 89.1 | 89.1 | 45.2 |
| discovery | 0 | 60 | 36 | 6 | 39 | 40.4 | 40.4 | 13.0 |
| discovery | 30 | 18 | 3 | 1 | 16 | 5.2 | 5.2 | 15.8 |
| discovery | 60 | 14 | 1 | 2 | 13 | -12.9 | -12.9 | 4.1 |
| discovery | 120 | 9 | 1 | 0 | 9 | -65.0 | -65.0 | 3.7 |
| replication | 0 | 71 | 50 | 5 | 36 | 27.1 | 27.1 | 10.8 |
| replication | 30 | 16 | 2 | 0 | 13 | -5.7 | -5.7 | 3.8 |
| replication | 60 | 14 | 0 | 2 | 13 | -17.1 | -17.1 | 3.0 |
| replication | 120 | 11 | 2 | 1 | 10 | -9.8 | -9.8 | 13.4 |

*September 2024 to June 2026, VIC to SA. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 114. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| not exposed | 1 | 0 | 1 | n/a |
| unobserved | 13 | 0 | 1 | 0.0% |

*September 2025 to June 2026, VIC to SA. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 115. Case selection, VIC to SA**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-06-05 14:00:00 | not observed | 143.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2025-12-28 22:45:00 | not observed | 62,285.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-09-24 22:00:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-09-22 19:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-06-05 14:00:00 the schedule was 81 MW towards the destination against a reported 81 MW limit. Headroom was 0 MW. The source price was A$38.74/MWh and the destination price A$65.72/MWh. The asset contributed A$176 signed; the positive directional pool was A$777. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 25.5 MW: 17.8 MW of flow growth plus 7.8 MW of limit contraction. Reported setter at the start: V^SML_BUDP_3|2024-11-04 00:00:00|1. At the selected end: V^SML_BUDP_3|2024-11-04 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was confirmed economically binding; scheduled flow was 42 MW and the destination premium was A$11.57/MWh. [21]

![Exhibit 116. Murraylink, VIC to SA: median onset at 2025-06-05 14:00:00](figures/exhibit-27.png)

*Exhibit 116. Murraylink, VIC to SA: median onset at 2025-06-05 14:00:00. At minute zero: Out = Buronga to Balranald (X3) or Balranald to Darlington Pt (X5) 220 kV line, avoid voltage collapse for loss of Bendigo to Kerang 220kV line. Linked equation: V^SML_BUDP_3 v1; reported setter V^SML_BUDP_3, published setter marginal value -42.91. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 117. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2025-06-05 14:00:00 | ER02 | 382.4 |
| event | 2025-06-05 14:00:00 | ER03 | 400.4 |
| event | 2025-06-05 14:00:00 | ER04 | 382.4 |
| event | 2025-06-05 14:00:00 | HPR1 | -5.2 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

### SA to VIC: pressure, transfer and price

SA to VIC: high versus low source available wind. The replication difference in next-hour onset incidence was not estimable (0 matched hours; 0 exposed and 0 control days). Decision: untestable. Dispatch evidence: untestable: no comparable covered observations. [10] [11]

**Exhibit 118. Comparable hours and uncertainty, SA to VIC**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 1,454 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 2,101 | 0 | 0.0% | not observed | not observed | not observed to not observed |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: no complete covered at-risk exposed or control hours. [10]

From dispatch to money, SA to VIC: no qualifying observations were recorded. September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]

**Exhibit 119. Network and fuel alternatives, SA to VIC**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 1 | 1 | 1 | 33.33 | diagnostic association | not observed |
| High versus low verified load armed for shedding | 0 | 0 | 0 | not observed | untestable | no hourly measurement: verified_ufls_relay_mw |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 120. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 1,624 | 623 | 8,793 | 3,077 | 1,119 | 2,307 | -36.0 | 35.0 | 80.0 |
| Autumn | midday | 11,040 | 1,755 | 540 | 8,745 | 7,145 | 1,423 | 4,219 | -133.2 | -75.0 | 0.0 |
| Autumn | overnight | 30,912 | 7,044 | 1,555 | 22,313 | 11,503 | 5,465 | 7,054 | -45.0 | 26.0 | 76.6 |
| Spring | evening | 10,920 | 3,347 | 1,210 | 6,363 | 2,761 | 2,242 | 2,576 | -18.0 | 44.0 | 71.0 |
| Spring | midday | 10,920 | 1,758 | 1,020 | 8,142 | 7,996 | 2,382 | 3,945 | -144.5 | -98.0 | 0.0 |
| Spring | overnight | 30,576 | 8,508 | 3,120 | 18,948 | 9,724 | 7,827 | 8,058 | -27.0 | 35.0 | 57.2 |
| Summer | evening | 10,800 | 1,873 | 765 | 8,162 | 5,260 | 1,428 | 3,698 | -54.0 | 0.0 | 5.0 |
| Summer | midday | 10,800 | 701 | 535 | 9,564 | 9,449 | 965 | 5,112 | -153.0 | -150.9 | 0.0 |
| Summer | overnight | 30,240 | 6,398 | 736 | 23,106 | 13,188 | 3,890 | 9,699 | -54.0 | 17.0 | 70.0 |
| Winter | evening | 7,320 | 2,642 | 1,423 | 3,255 | 1,031 | 2,003 | 1,615 | 0.0 | 61.2 | 71.0 |
| Winter | midday | 7,320 | 2,259 | 1,310 | 3,751 | 2,974 | 2,683 | 2,220 | -9.0 | 0.0 | 0.0 |
| Winter | overnight | 20,496 | 8,033 | 3,506 | 8,957 | 4,900 | 8,209 | 4,194 | 0.0 | 44.0 | 0.0 |

*September 2024 to June 2026, SA to VIC. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 61,890 confirmed binding ends, the reported setter was confirmed in 57,284 (92.6%); another linked binding equation appeared in 25,361. These groups can overlap. Independently, 39,156, 40,998 and 43,928 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 121. Murraylink: pressure at different levels of headroom](figures/exhibit-28.png)

*Exhibit 121. Murraylink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 29 onsets across 537 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 122. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 9 | 5 | 31.6 | 1.0 |
| descriptive | limit-led | 6 | 4 | -9.0 | 58.5 |
| descriptive | mixed | 1 | 1 | 9.4 | 5.6 |
| discovery | flow-led | 1 | 1 | 74.1 | -2.2 |
| discovery | limit-led | 11 | 9 | -20.8 | 72.0 |
| discovery | mixed | 1 | 1 | 30.5 | 29.6 |
| replication | flow-led | 7 | 5 | 37.6 | -1.2 |
| replication | limit-led | 2 | 2 | -18.0 | 72.3 |

*September 2024 to June 2026, SA to VIC. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 123. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 16 | 12 | 1 | 6 | 36.3 | 36.3 | 16.4 |
| descriptive | 30 | 3 | 1 | 0 | 3 | 41.8 | 41.8 | 0.4 |
| descriptive | 60 | 2 | 0 | 0 | 2 | 38.8 | 38.8 | 35.1 |
| descriptive | 120 | 2 | 0 | 0 | 2 | 36.1 | 36.1 | 27.0 |
| discovery | 0 | 13 | 6 | 2 | 11 | -41.4 | -41.4 | 7.0 |
| discovery | 30 | 5 | 1 | 0 | 5 | -95.9 | -95.9 | 11.1 |
| discovery | 60 | 4 | 0 | 0 | 4 | -50.7 | -50.7 | 36.7 |
| discovery | 120 | 4 | 0 | 0 | 4 | -127.3 | -127.3 | 28.1 |
| replication | 0 | 9 | 6 | 1 | 7 | 61.9 | 61.9 | 3.7 |
| replication | 30 | 2 | 1 | 0 | 2 | 67.5 | 67.5 | 11.9 |
| replication | 60 | 1 | 1 | 0 | 1 | 44.0 | 44.0 | 25.1 |
| replication | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |

*September 2024 to June 2026, SA to VIC. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 124. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 1 | 1 | 0 | 100.0% |

*September 2025 to June 2026, SA to VIC. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 125. Case selection, SA to VIC**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-04-17 12:30:00 | not observed | 38.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2024-10-17 10:25:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2026-01-09 19:50:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2025-09-22 19:40:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

At 2025-04-17 12:30:00 the schedule was -45 MW towards the destination against a reported -45 MW limit. Headroom was 0 MW. The source price was A$19.19/MWh and the destination price A$20.04/MWh. The asset contributed A$0 signed; the positive directional pool was A$0. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 34.4 MW: -0.0 MW of flow growth plus 34.4 MW of limit contraction. Reported setter at the start: V^^V_NIL_KGTS|2025-03-31 00:00:00|1. At the selected end: V^^V_NIL_KGTS|2025-03-31 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was observed nonbinding; scheduled flow was -45 MW and the destination premium was -A$2.48/MWh. [21]

![Exhibit 126. Murraylink, SA to VIC: median onset at 2025-04-17 12:30:00](figures/exhibit-29.png)

*Exhibit 126. Murraylink, SA to VIC: median onset at 2025-04-17 12:30:00. At minute zero: Out= Nil, avoid voltage collapse for loss of Horsham - Murra Warra - Kiamal 220kV line. Murraylink VFRB disabled. Swamp if Murraylink VFRB enabled.. Linked equation: V^^V_NIL_KGTS v1; reported setter V^^V_NIL_KGTS, published setter marginal value -2.41. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 127. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2025-04-17 12:30:00 | VBB1 | -139.0 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

**Exhibit 128. Measured unit terms on an unchanged setter**

| NEM end | Largest measured unit | Unit term (MW) | All measured local terms (MW) | RHS (MW) | Unresolved (MW) |
| --- | --- | --- | --- | --- | --- |
| 2025-04-17 12:30:00 | KERNGSP1 | 8.9 | -1.1 | 18.2 | -51.6 |

*September 2024 to June 2026. Directional limit change in MW, not headroom consumption. The unresolved amount is retained rather than assigned to the largest unit. [25]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 129. Murraylink: where the case dates fell in the cash record](figures/exhibit-30.png)

*Exhibit 129. Murraylink: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-basslink"></a>

## Basslink: Cable reversals separate mainland incentives from Tasmanian supply

- TAS to VIC: 17,473 confirmed binding intervals; status known for 29,105 of 192,384 intervals on 559 of 668 delivery days (September 2024 to June 2026).
- VIC to TAS: 22,799 confirmed binding intervals; status known for 27,807 of 192,384 intervals on 562 of 668 delivery days (September 2024 to June 2026). [7]

> [!CONTEXT] **Coverage and precision**
>
> The least complete month-direction was 2024-10, TAS to VIC: 33 of 8,928 five-minute statuses known. Intervals without a verified status do not enter the nonbinding population. [7]

A Victorian evening ramp can draw Tasmanian wind and hydro north. On a sunny Victorian afternoon the reverse flow can meet Tasmanian load while conserving water. Previously observed stored GWh and available turbine MW measure different constraints; neither is the offered value of water. [31] [2]

Losing an import and losing an export impose different balancing requirements on Tasmania. Compare same-direction operation separately from reversals, outages and zero flows. A local reserve price or a high Victorian price does not identify a cable restriction. [31] [9]

### TAS to VIC: pressure, transfer and price

TAS to VIC: large versus small destination residual-demand ramp. The replication difference in next-hour onset incidence was -12.86 percentage points (7 matched hours; 7 exposed and 5 control days). Decision: not replicated. Dispatch evidence: no positive upstream dispatch response. [10] [11]

**Exhibit 130. Comparable hours and uncertainty, TAS to VIC**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 1,452 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 1,412 | 7 | 0.5% | 0.87 | -12.86 | -63.81 to 6.67 |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: discovery: no eligible different-day neighbour in the frozen strata/window; replication: fewer than 20 distinct days per arm; replication: match fraction below 60%; replication: imbalance above 0.2 or unmeasured; no common nonzero effect direction; replication interval includes zero or is unavailable; BH 10% gate not met. [10]

Removing a single week reversed the estimated sign in 1 of 9 omissions. Restricting both arms to higher-quality observations produced -12.86 percentage points from 7 matched hours. These checks qualify the result; they are not additional primary tests. [10] [13]

**Exhibit 131. From dispatch to money, TAS to VIC**

| Measure | Unit | Matched h | Exposed | Controls | Difference |
| --- | --- | --- | --- | --- | --- |
| Economically binding minutes | minutes per outcome hour | 7 | 0.71 | 7.14 | -6.43 |
| Directional flow growth | MW | 7 | -3.93 | 3.90 | -7.83 |
| Directional limit contraction | MW | 7 | 0.66 | 0.79 | -0.13 |
| Origin price | A$/MWh | 7 | 71.42 | 93.44 | -22.02 |
| Destination price | A$/MWh | 7 | -6.21 | 3.30 | -9.51 |
| Positive pool cash | A$ per outcome hour | 7 | 0.00 | 0.00 | 0.00 |
| Negative pool cash | A$ per outcome hour | 7 | 0.00 | 0.00 | 0.00 |
| Origin generation change | MW | 7 | -38.48 | -41.59 | 3.12 |
| Origin gas output change | MW | 7 | 0.00 | 0.00 | 0.00 |
| Origin solar output change | MW | 7 | 0.00 | 0.00 | 0.00 |
| Origin wind output change | MW | 7 | -1.22 | 5.14 | -6.35 |

*September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]*

**Exhibit 132. Network and fuel alternatives, TAS to VIC**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 10 | 33 | 53 | -8.59 | diagnostic association | not observed |
| High versus low prior hydro inventory | 0 | 0 | 0 | not observed | untestable | no eligible different-day neighbour in the frozen strata/window |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 133. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 3,057 | 3,595 | 4,388 | 4,042 | 900 | 459 | 0.0 | 125.0 | 125.0 |
| Autumn | midday | 11,040 | 259 | 1,242 | 9,539 | 9,270 | 136 | 46 | -337.3 | -170.4 | 174.2 |
| Autumn | overnight | 30,912 | 3,033 | 8,421 | 19,458 | 18,503 | 569 | 601 | -119.1 | -114.6 | 125.0 |
| Spring | evening | 10,920 | 5,932 | 2,285 | 2,703 | 2,366 | 1,867 | 782 | 60.7 | 246.3 | 125.0 |
| Spring | midday | 10,920 | 511 | 3,763 | 6,646 | 6,231 | 745 | 432 | -104.1 | -100.0 | 125.0 |
| Spring | overnight | 30,576 | 12,233 | 8,233 | 10,110 | 9,127 | 4,003 | 2,681 | 0.0 | 125.0 | 125.0 |
| Summer | evening | 10,800 | 2,375 | 2,025 | 6,400 | 5,878 | 848 | 425 | -60.0 | -60.0 | 125.0 |
| Summer | midday | 10,800 | 186 | 515 | 10,099 | 9,796 | 193 | 356 | -314.3 | -171.7 | 151.1 |
| Summer | overnight | 30,240 | 3,376 | 5,760 | 21,104 | 19,760 | 928 | 1,483 | -117.8 | -116.1 | 125.0 |
| Winter | evening | 7,320 | 3,278 | 2,407 | 1,635 | 1,542 | 1,137 | 226 | 0.0 | 125.0 | 125.0 |
| Winter | midday | 7,320 | 572 | 1,559 | 5,189 | 4,810 | 198 | 112 | -155.0 | -129.1 | 125.0 |
| Winter | overnight | 20,496 | 3,678 | 6,459 | 10,359 | 9,573 | 702 | 317 | -8.3 | 92.6 | 125.0 |

*September 2024 to June 2026, TAS to VIC. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 17,473 confirmed binding ends, the reported setter was confirmed in 9,286 (53.1%); another linked binding equation appeared in 13,955. These groups can overlap. Independently, 11,241, 13,199 and 16,193 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 134. Basslink: pressure at different levels of headroom](figures/exhibit-31.png)

*Exhibit 134. Basslink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 142 onsets across 3,711 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 135. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 14 | 11 | 80.1 | -60.5 |
| descriptive | limit-led | 2 | 2 | -8.8 | 19.4 |
| discovery | flow-led | 37 | 29 | 117.1 | -20.3 |
| discovery | limit-led | 1 | 1 | 21.5 | 45.8 |
| replication | flow-led | 134 | 64 | 60.0 | -16.7 |
| replication | limit-led | 4 | 4 | 2.4 | 15.7 |
| replication | mixed | 2 | 2 | 14.5 | 10.7 |

*September 2024 to June 2026, TAS to VIC. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 136. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 16 | 10 | 3 | 12 | -131.1 | -131.1 | -68.8 |
| descriptive | 30 | 3 | 0 | 1 | 3 | -90.8 | -90.8 | -46.7 |
| descriptive | 60 | 2 | 0 | 0 | 2 | -85.3 | -85.3 | -50.1 |
| descriptive | 120 | 2 | 0 | 1 | 2 | -102.5 | -102.5 | -67.9 |
| discovery | 0 | 38 | 21 | 11 | 29 | -90.9 | -90.9 | 0.4 |
| discovery | 30 | 6 | 1 | 2 | 6 | -3.3 | -3.3 | 9.2 |
| discovery | 60 | 3 | 0 | 0 | 3 | -110.4 | -110.4 | 6.5 |
| discovery | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| replication | 0 | 140 | 94 | 17 | 66 | -99.5 | -99.5 | -61.0 |
| replication | 30 | 29 | 18 | 7 | 27 | -124.7 | -124.7 | -75.9 |
| replication | 60 | 4 | 0 | 2 | 4 | -101.8 | -101.8 | -74.2 |
| replication | 120 | 2 | 0 | 1 | 2 | -80.0 | -80.0 | -68.6 |

*September 2024 to June 2026, TAS to VIC. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 137. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| exposed | 1 | 0 | 1 | n/a |
| not exposed | 3 | 0 | 1 | 0.0% |

*September 2025 to June 2026, TAS to VIC. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 138. Case selection, TAS to VIC**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2025-12-02 17:05:00 | not observed | 194.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2024-10-20 14:55:00 | not observed | 48,096.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-10-03 19:30:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2026-01-16 11:20:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

The last eligible Tasmanian system storage observation was 7,661 GWh. Hydro dispatch was 782 MW at the origin and 27 MW at the destination. A prior stock level does not establish the value of water in the price. [21] [22]

At 2025-12-02 17:05:00 the schedule was -113 MW towards the destination against a reported -113 MW limit. Headroom was -0 MW. The source price was A$57.23/MWh and the destination price -A$7.36/MWh. The asset contributed A$0 signed; the positive directional pool was A$0. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 40.7 MW: 111.6 MW of flow growth plus -70.9 MW of limit contraction. Reported setter at the start: F_T++NIL_ML_RECL_L6|2025-01-07 00:00:00|1. At the selected end: F_T++NIL_ML_RECL_L6|2025-01-07 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was unknown; scheduled flow was 0 MW and the destination premium was -A$2.56/MWh. [21]

![Exhibit 139. Basslink, TAS to VIC: median onset at 2025-12-02 17:05:00](figures/exhibit-32.png)

*Exhibit 139. Basslink, TAS to VIC: median onset at 2025-12-02 17:05:00. At minute zero: Out = Nil, Lower 6 sec requirement for a Reclassified Tasmania Load Event, Basslink able to transfer FCAS. Linked equation: F_T++NIL_ML_RECL_L6 v1; reported setter F_T++NIL_ML_RECL_L6, published setter marginal value 0.28. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 140. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2025-12-02 17:05:00 | JBUTTERS | 143.0 |
| event | 2025-12-02 17:05:00 | MREHA1 | 0.0 |
| event | 2025-12-02 17:05:00 | YENDWF1 | 8.5 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

### VIC to TAS: pressure, transfer and price

VIC to TAS: high versus low source available solar at midday. The replication difference in next-hour onset incidence was not estimable (0 matched hours; 0 exposed and 0 control days). Decision: untestable. Dispatch evidence: untestable: no comparable covered observations. [10] [11]

**Exhibit 141. Comparable hours and uncertainty, VIC to TAS**

| Period | Exposed h | Matched h | Match rate | Max imbalance | Difference (pp) | 95% interval (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| September 2024 to June 2025 | 303 | 0 | 0.0% | not observed | not observed | not observed to not observed |
| September 2025 to June 2026 | 876 | 0 | 0.0% | not observed | not observed | not observed to not observed |

*Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching. [10] [12]*

Reason for the decision: no eligible different-day neighbour in the frozen strata/window. [10]

From dispatch to money, VIC to TAS: no qualifying observations were recorded. September 2025 to June 2026. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional. [11]

**Exhibit 142. Network and fuel alternatives, VIC to TAS**

| Comparison | Exposed days | Control days | Matched h | Difference (pp) | Status | Limits |
| --- | --- | --- | --- | --- | --- | --- |
| Different documented network state at like pressure | 1 | 5 | 5 | -13.78 | diagnostic association | not observed |
| High versus low prior hydro inventory | 0 | 0 | 0 | not observed | untestable | no complete covered at-risk exposed or control hours |

*September 2025 to June 2026. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests. [14]*

**Exhibit 143. How the path ran by season and clock block**

| Season | Block | Flow intervals | Forward | Zero | Reverse | Forced opposite | Near limit | Counter-price | Flow MW | Limit MW | Headroom MW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Autumn | evening | 11,040 | 4,388 | 3,595 | 3,057 | 2,828 | 2,752 | 459 | 0.0 | 125.0 | 125.0 |
| Autumn | midday | 11,040 | 9,539 | 1,242 | 259 | 222 | 5,759 | 46 | 337.3 | 381.1 | 0.0 |
| Autumn | overnight | 30,912 | 19,458 | 8,421 | 3,033 | 2,819 | 12,935 | 601 | 119.1 | 309.8 | 42.5 |
| Spring | evening | 10,920 | 2,703 | 2,285 | 5,932 | 5,425 | 1,975 | 782 | -60.7 | 0.0 | 71.4 |
| Spring | midday | 10,920 | 6,646 | 3,763 | 511 | 408 | 5,125 | 432 | 104.1 | 279.3 | 24.3 |
| Spring | overnight | 30,576 | 10,110 | 8,233 | 12,233 | 11,651 | 8,079 | 2,681 | 0.0 | 125.0 | 30.4 |
| Summer | evening | 10,800 | 6,400 | 2,025 | 2,375 | 2,154 | 3,508 | 425 | 60.0 | 254.3 | 100.2 |
| Summer | midday | 10,800 | 10,099 | 515 | 186 | 145 | 5,280 | 356 | 314.3 | 384.1 | 21.9 |
| Summer | overnight | 30,240 | 21,104 | 5,760 | 3,376 | 3,122 | 12,398 | 1,483 | 117.8 | 293.4 | 54.3 |
| Winter | evening | 7,320 | 1,635 | 2,407 | 3,278 | 2,952 | 1,004 | 226 | 0.0 | 96.6 | 125.0 |
| Winter | midday | 7,320 | 5,189 | 1,559 | 572 | 482 | 2,724 | 112 | 155.0 | 314.1 | 66.5 |
| Winter | overnight | 20,496 | 10,359 | 6,459 | 3,678 | 3,199 | 5,914 | 317 | 8.3 | 125.0 | 92.6 |

*September 2024 to June 2026, VIC to TAS. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download. [15]*

At 22,799 confirmed binding ends, the reported setter was confirmed in 15,038 (66.0%); another linked binding equation appeared in 9,000. These groups can overlap. Independently, 65,734, 69,010 and 73,186 ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding. [15]

![Exhibit 144. Basslink: pressure at different levels of headroom](figures/exhibit-33.png)

*Exhibit 144. Basslink: pressure at different levels of headroom. September 2024 to June 2026. Cells give incidence and contributing hours; 19 onsets across 871 eligible starts. Unknown incidence is not zero. [16]*

**Exhibit 145. How the headroom was consumed**

| Period | Classification | Onsets | Days | Flow growth (MW) | Limit contraction (MW) |
| --- | --- | --- | --- | --- | --- |
| descriptive | flow-led | 2 | 1 | 78.6 | -12.7 |
| descriptive | limit-led | 4 | 4 | 1.2 | 39.8 |
| discovery | flow-led | 1 | 1 | 100.4 | -79.3 |
| discovery | limit-led | 3 | 3 | -46.1 | 120.3 |
| replication | flow-led | 11 | 9 | 83.6 | -19.2 |
| replication | limit-led | 7 | 7 | 0.0 | 70.3 |
| replication | mixed | 2 | 2 | 58.8 | 44.7 |

*September 2024 to June 2026, VIC to TAS. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods. [17]*

**Exhibit 146. Which spells lasted another half hour?**

| Period | Age (min) | At risk | Released | Censored | Onset days | Flow (MW) | Limit (MW) | Spread (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive | 0 | 6 | 3 | 1 | 5 | 289.5 | 289.5 | 101.5 |
| descriptive | 30 | 2 | 1 | 0 | 2 | 307.3 | 307.3 | 102.6 |
| descriptive | 60 | 1 | 1 | 0 | 1 | 302.8 | 302.8 | 150.0 |
| descriptive | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| discovery | 0 | 4 | 2 | 0 | 4 | -254.7 | -254.7 | 9.2 |
| discovery | 30 | 2 | 0 | 1 | 2 | -49.6 | -49.6 | 26.2 |
| discovery | 60 | 1 | 0 | 1 | 1 | -495.4 | -495.4 | -7.8 |
| discovery | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |
| replication | 0 | 20 | 17 | 1 | 16 | 199.9 | 199.9 | 65.7 |
| replication | 30 | 2 | 0 | 1 | 2 | 88.8 | 88.8 | 37.4 |
| replication | 60 | 1 | 0 | 1 | 1 | 150.8 | 150.8 | 77.3 |
| replication | 120 | 0 | 0 | 0 | 0 | not observed | not observed | not observed |

*September 2024 to June 2026, VIC to TAS. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release. [18]*

**Exhibit 147. After an hour of binding, did the restriction release?**

| Prior pressure | At risk | Released | Censored | Release fraction |
| --- | --- | --- | --- | --- |
| not exposed | 1 | 0 | 1 | n/a |

*September 2025 to June 2026, VIC to TAS. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour. [19]*

**Exhibit 148. Case selection, VIC to TAS**

| Case | Event | Comparison | Eligible intervals | Selection rule |
| --- | --- | --- | --- | --- |
| median onset | 2026-04-22 06:50:00 | not observed | 30.0 | Confirmed onset closest to median consumption. |
| discordant spread | 2026-01-12 17:00:00 | not observed | 84,754.0 | Lowest signed-flow quartile; maximum absolute spread. |
| highest complete direction cash episode | 2025-08-06 10:35:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |
| highest complete border cash episode | 2026-01-16 11:20:00 | not observed | not observed | Selected independently from the complete cash-episode or matched exposure population. |

*September 2024 to June 2026. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts. [20]*

The last eligible Tasmanian system storage observation was 6,172 GWh. Hydro dispatch was 0 MW at the origin and 703 MW at the destination. A prior stock level does not establish the value of water in the price. [21] [22]

At 2026-04-22 06:50:00 the schedule was -0 MW towards the destination against a reported -0 MW limit. Headroom was 0 MW. The source price was A$19.18/MWh and the destination price A$87.55/MWh. The asset contributed A$0 signed; the positive directional pool was A$0. For Basslink before regulation these are metered notionals. [21]

Over the preceding half-hour, headroom consumption was 55.5 MW: 0.0 MW of flow growth plus 55.5 MW of limit contraction. Reported setter at the start: #R035464_020_RAMP_F|2026-04-22 00:00:00|1. At the selected end: V::N_SETB_O2|2025-12-09 00:00:00|1. A switch is not a generator contribution. [21]

One hour later the directional status was unknown; scheduled flow was 125 MW and the destination premium was A$77.07/MWh. [21]

![Exhibit 149. Basslink, VIC to TAS: median onset at 2026-04-22 06:50:00](figures/exhibit-34.png)

*Exhibit 149. Basslink, VIC to TAS: median onset at 2026-04-22 06:50:00. At minute zero: Out = one South East - Tailembend 275kV line (Black Range series caps I/S), prevent transient instability for fault and trip of a HWTS-SMTS 500 kV line, Other than VIC accelerates. Yallourn W G1 on 500kV.. Linked equation: V::N_SETB_O2 v1; reported setter V::N_SETB_O2, published setter marginal value -43.55. 49 event and 0 analogue observations out of 49 possible on each clock. State 1 is binding, 0 verified nonbinding; gaps in the state trace are unknown. No eligible nonbinding trace is available. Cash is notional for pre-regulation Basslink. [21] [20]*

**Exhibit 150. Named units setting endpoint prices at the selected clocks**

| Clock | Interval end | Unit | Cleared MW |
| --- | --- | --- | --- |
| event | 2026-04-22 06:50:00 | CETHANA | 5.8 |
| event | 2026-04-22 06:50:00 | GORDON | 42.0 |
| event | 2026-04-22 06:50:00 | JBUTTERS | 100.0 |
| event | 2026-04-22 06:50:00 | LYA1 | 465.1 |
| event | 2026-04-22 06:50:00 | LYA3 | 465.1 |
| event | 2026-04-22 06:50:00 | LYA4 | 465.1 |
| event | 2026-04-22 06:50:00 | POAT220 | 1.0 |

*Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track. [23]*

> [!CONTEXT] **How we know**
>
> Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test. [21] [26] [27]

![Exhibit 151. Basslink: where the case dates fell in the cash record](figures/exhibit-35.png)

*Exhibit 151. Basslink: where the case dates fell in the cash record. October 2021 to June 2026. Dots mark selected event days with complete daily cash. The curve sums observed positive five-minute pools; incomplete days are not plotted. Known / eligible direction-intervals: 998,784 / 998,784. Parallel links share the same pool; do not add the sibling curve. [28] [20]*

**Exhibit 152. Does the flow signature also occur on another clock or path?**

| Direction | Comparison | Matched h | Exposed MW | Comparison MW | Difference MW |
| --- | --- | --- | --- | --- | --- |
| TAS to VIC | minus_7d | 0 | not observed | not observed | not observed |
| TAS to VIC | plus_7d | 0 | not observed | not observed | not observed |
| TAS to VIC | matched_nonbinding | 1 | -5.3 | 8.3 | -13.6 |

*September 2025 to June 2026. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path. [13]*

Download evidence: [Case selection and nonbinding analogues](evidence/corridor_cases.csv) · [Five-minute case and comparison traces](evidence/corridor_case_trace.csv) · [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv) · [Monthly binding and interval coverage](evidence/corridor_coverage.csv) · [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

<a id="corridor-basslink-regulated"></a>

## Basslink after regulation: the first settled quarter

A July–September 2026 payment is a settlement observation. Before July, the reconstruction follows the cable meter and regional prices and is not an auction distribution. A change between the two samples would combine dispatch, prices and different settlement rules; it cannot measure the effect of regulation in isolation. [32] [2]

**Exhibit 153. Gross settled cash in the first regulated quarter**

| Direction | Observed intervals | Eligible intervals | Gross pool (A$) | Gross A$/unit |
| --- | --- | --- | --- | --- |
| TAS to VIC | 26,496 | 26,496 | 1,899,930.66 | 3,799.86 |
| VIC to TAS | 26,496 | 26,496 | 1,355,539.34 | 2,711.08 |

*July to September 2026 only. A$ before fees. The unit cash uses the observed quarter entitlement, not a continuation of a pre-regulation notional. [33]*

<a id="corridor-energyconnect"></a>

## EnergyConnect: a new path through the southern network

A transfer from NSW into SA can supply additional SA demand or replace an import previously carried from Victoria. Distinguishing these requires all three metered paths into SA on the same clock; VNI is a fourth observation that can show where Victorian supply went. No missing path is inferred from a balance. [34] [3]

ElectraNet identified first-stage transfer capability as operating by 11 April 2025, within the earlier six-link study. That announcement is not the interval of a hold-point release. The dedicated sample below is 1 October to 22 November 2026. Its observed milestones are not evidence that every preceding incumbent observation came from an unchanged network. [35] [9]

**Exhibit 154. Transfer at the same clock block across commissioning stages**

| Last documented milestone | Block | Joint days | Eligible days | Joint intervals | Eligible intervals | PEC NSW to SA | VNI VIC to NSW | Heywood VIC to SA | Murraylink VIC to SA | Three-path SA import |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Separate dispatch representation | evening | 31 | 31 | 1,860 | 1,860 | -50.8 | 172.3 | 97.5 | 61.1 | 107.8 |
| New settlements rule | evening | 3 | 3 | 180 | 180 | -62.0 | 200.9 | -77.1 | -22.4 | -161.6 |
| Equipment commissioning notice | evening | 5 | 5 | 300 | 300 | -74.2 | 292.2 | -99.7 | 18.6 | -155.4 |
| NSW security control | evening | 14 | 14 | 840 | 840 | -45.8 | 334.6 | -65.6 | 0.0 | -111.4 |
| Separate dispatch representation | midday | 31 | 31 | 1,860 | 1,860 | 16.0 | -168.5 | 51.7 | 113.9 | 181.6 |
| New settlements rule | midday | 4 | 4 | 209 | 209 | 55.9 | 117.9 | 73.2 | 53.5 | 182.6 |
| Equipment commissioning notice | midday | 5 | 5 | 271 | 271 | 114.8 | 13.5 | -202.8 | 17.6 | -70.4 |
| NSW security control | midday | 14 | 14 | 840 | 840 | 182.2 | 143.5 | -156.5 | 0.0 | 25.7 |
| Separate dispatch representation | overnight | 31 | 31 | 5,208 | 5,208 | -16.6 | 220.8 | 49.2 | 80.1 | 112.7 |
| New settlements rule | overnight | 4 | 4 | 624 | 624 | -1.4 | 252.0 | 109.6 | 43.4 | 151.7 |
| Equipment commissioning notice | overnight | 6 | 6 | 828 | 828 | -39.3 | 218.6 | -29.2 | 10.6 | -58.0 |
| NSW security control | overnight | 14 | 14 | 2,244 | 2,244 | -18.3 | 272.8 | 12.2 | -0.0 | -6.1 |

*1 October to 22 November 2026. Means on the joint interval intersection, in MW. Negative values are transfers opposite to each heading. Compare rows within a clock block; the stages have unequal durations. [34]*

**Exhibit 155. Endpoint prices during the same stages**

| Milestone | Block | Joint intervals | SA | VIC | NSW |
| --- | --- | --- | --- | --- | --- |
| Separate dispatch representation | evening | 1,860 | 74.7 | 77.0 | 125.9 |
| New settlements rule | evening | 180 | 89.8 | 117.1 | 121.5 |
| Equipment commissioning notice | evening | 300 | 43.9 | 48.9 | 88.1 |
| NSW security control | evening | 840 | 112.3 | 112.3 | 136.3 |
| Separate dispatch representation | midday | 1,860 | -17.5 | 6.6 | 137.5 |
| New settlements rule | midday | 209 | -6.3 | 52.1 | 84.0 |
| Equipment commissioning notice | midday | 271 | -110.1 | -18.0 | 19.0 |
| NSW security control | midday | 840 | 34.7 | 45.7 | 83.4 |
| Separate dispatch representation | overnight | 5,208 | 64.8 | 60.9 | 125.1 |
| New settlements rule | overnight | 624 | 93.7 | 95.6 | 106.3 |
| Equipment commissioning notice | overnight | 828 | 64.4 | 59.2 | 72.9 |
| NSW security control | overnight | 2,244 | 109.1 | 101.1 | 118.0 |

*1 October to 22 November 2026. Arithmetic means in A$/MWh on the joint intersection. A higher SA price does not establish a change in the dispatch envelope. [34]*

![Exhibit 156. Redistribution versus additional imports into SA](figures/exhibit-36.png)

*Exhibit 156. Redistribution versus additional imports into SA. 1 October to 22 November 2026. Daily means weighted by jointly observed five-minute intervals: 15,264 usable of 15,264. A gap is missing observation, not a zero transfer. Three-path SA import excludes VNI. [36]*

> [!CONTEXT] **What the meter cannot settle**
>
> A change in one route offset by an opposite change elsewhere is redistribution on the observed meters. A fixed-dispatch loop allocation is a different financial calculation. This study does not invent a PEC auction cash flow from a physical transfer times the NSW–SA price difference. [36] [2]

<a id="corridor-synthesis"></a>

## From repeated episodes to a quarter of cash

Three quantities can move independently: the fraction of at-risk intervals that start a spell, time spent in spells, and the money accumulated while prices differ. Onsets measure entry into a network state; they do not weight that state by duration, transferred MWh or price. [18] [28]

![Exhibit 157. The same endpoint, different physical hypotheses](figures/exhibit-37.png)

*Exhibit 157. The same endpoint, different physical hypotheses. September 2025 to June 2026. Points are matched differences; lines are 95% seven-day block-bootstrap intervals. Missing observations are not null effects. Counts and gates are shown in each asset chapter. [10] [12]*

**Exhibit 158. Did the northern gas and southern protection comparisons qualify?**

| Link | Direction | Comparison | Eligible event h | Contrary h | Event | Contrary hour | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QNI | QLD to NSW | cheap gas with and without dispatch response | 9 | 21 | not observed | not observed | No paired cheap-basis hours met observed response, onset, different-day and topology requirements. |
| Heywood | VIC to SA | like rooftop output at different protection headroom | 0 | 0 | not observed | not observed | No independent armed UFLS headroom telemetry. Similar rooftop MW and different reported limits cannot verify the protection comparison. |
| Directlink | QLD to NSW | cheap gas with and without dispatch response | 2 | 6 | not observed | not observed | No paired cheap-basis hours met observed response, onset, different-day and topology requirements. |

*September 2024 to June 2026. Eligible hours satisfy the event-side requirements, not just the named exposure. The contrary pool can be nonempty without a viable pair in the same clock and topology strata. [24]*

**Exhibit 159. Nearest documented cases where the registered pair failed**

| Link | Direction | Failed comparison | Documented hour | Reference hour | Eligibility and limits |
| --- | --- | --- | --- | --- | --- |
| QNI | QLD to NSW | cheap gas with and without dispatch response | 2024-09-03 16:05:00 | not observed | 886 confirmed five-minute ends inside cheap-basis evenings with measured gas response. Earliest such end only; does not establish the complete chain. |
| Heywood | VIC to SA | like rooftop output at different protection headroom | 2024-12-01 05:45:00 | 2024-12-08 05:45:00 | 802 hours contain a confirmed UFLS-family dual. Closest observed SA rooftop output differs by 0.00 MW under like demand, hour, topology and season. Armed load remains unobserved. |
| Directlink | QLD to NSW | cheap gas with and without dispatch response | 2024-09-03 16:05:00 | not observed | 334 confirmed five-minute ends inside cheap-basis evenings with measured gas response. Earliest such end only; does not establish the complete chain. |

*September 2024 to June 2026. These are case observations only, not proof that cheap fuel caused generation or that protection headroom differed. Missing times mean even a documented alternative did not qualify. [24]*

![Exhibit 160. One dollar assigned to one parallel-path state](figures/exhibit-38.png)

*Exhibit 160. One dollar assigned to one parallel-path state. October 2021 to June 2026. Unknown includes the period before detailed network coverage, not cash earned on unconstrained links. Each direction partitions once, independently of whether the physical state could be observed. Cash known for 1,997,568 of 1,997,568 direction-intervals. [37] [6]*

**Exhibit 161. Shared-border pool cash by exclusive state**

| Pool | State | Cash known | Eligible | Positive (A$m) | Negative (A$m) |
| --- | --- | --- | --- | --- | --- |
| QLD to NSW | neither | 1,869.00 | 1,869.00 | 0.49 | -0.00 |
| QLD to NSW | QNI only | 245.00 | 245.00 | 0.64 | 0.00 |
| QLD to NSW | Directlink only | 1,422.00 | 1,422.00 | 0.04 | -0.11 |
| QLD to NSW | both | 17,721.00 | 17,721.00 | 98.91 | -0.47 |
| QLD to NSW | unknown | 478,135.00 | 478,135.00 | 543.41 | -29.66 |
| NSW to QLD | neither | 1,237.00 | 1,237.00 | 0.05 | -0.02 |
| NSW to QLD | QNI only | 46.00 | 46.00 | 0.01 | -0.00 |
| NSW to QLD | Directlink only | 823.00 | 823.00 | 0.03 | -0.03 |
| NSW to QLD | both | 5,450.00 | 5,450.00 | 9.65 | -0.08 |
| NSW to QLD | unknown | 491,836.00 | 491,836.00 | 117.76 | -3.47 |
| VIC to SA | neither | 8,062.00 | 8,062.00 | 0.56 | -0.07 |
| VIC to SA | Heywood only | 762.00 | 762.00 | 0.36 | -0.01 |
| VIC to SA | Murraylink only | 18,198.00 | 18,198.00 | 0.24 | -0.48 |
| VIC to SA | both | 24,814.00 | 24,814.00 | 79.35 | -1.28 |
| VIC to SA | unknown | 447,556.00 | 447,556.00 | 294.34 | -22.11 |
| SA to VIC | neither | 3,600.00 | 3,600.00 | 0.15 | -0.06 |
| SA to VIC | Heywood only | 362.00 | 362.00 | 0.11 | -0.01 |
| SA to VIC | Murraylink only | 29,162.00 | 29,162.00 | 0.55 | -0.67 |
| SA to VIC | both | 25,327.00 | 25,327.00 | 9.15 | -0.43 |
| SA to VIC | unknown | 440,941.00 | 440,941.00 | 81.66 | -10.73 |

*October 2021 to June 2026. Positive pool and signed negative pool are distinct interval sums, in A$ million. Neither means both links had a verified nonbinding observation. [37]*

**Exhibit 162. Where episode frequency and dollars diverged**

| Border | Eligible intervals | Known status | Confirmed onsets | Complete spells | Onset days | Day rank | Cash rank | Positive cash (A$) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VIC-NSW | 192,384 | 182,885 | 1,745 | 1,621 | 565 | 1.0 | 1.0 | 41,355,797.0 |
| NSW-QLD | 192,384 | 35,306 | 0 | 0 | 0 | not observed | not observed | not observed |
| VIC-SA | 192,384 | 108,801 | 3 | 2 | 2 | 2.0 | 2.0 | 89.7 |

*September 2024 to June 2026. Settled borders only, on independent onset days with observed release and complete cash. Shares are among the covered borders, not all settlement dollars. [38]*

**Exhibit 163. Highest gross complete episode on each settled border**

| Border | Eligible spells | Start | End | Five-minute ends | Asset gains (A$) | Asset offsets (A$) | Positive pools (A$) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VIC-NSW | 1,621 | 2025-02-03 18:40:00 | 2025-02-03 19:30:00 | 11.0 | 1,727,047.6 | 0.0 | 1,727,047.6 |
| NSW-QLD | 0 | not observed | not observed | not observed | not observed | not observed | not observed |
| VIC-SA | 2 | 2025-09-22 19:40:00 | 2025-09-22 19:40:00 | 1.0 | 83.4 | 0.0 | 83.4 |

*September 2024 to June 2026. Includes both directional pools once. No complete covered episode means an unknown maximum, not A$0. [39]*

VIC-SA had the largest rank divergence, breaking ties by absolute difference in shares. Its largest complete episode began 2025-09-22 19:40:00. Signed asset gains of A$83 met offsets of A$0. Positive directional pools accumulated A$83 in that episode. Across both directions the entire 2025Q3 positive balance was A$21,904,311; it includes other hours and is not an episode gain. [38] [39] [40]

**Exhibit 164. Concentration on complete cash days**

| Direction | Known days | Eligible days | Top days | Share of observed positive cash |
| --- | --- | --- | --- | --- |
| NSW to QLD | 1,734 | 1,734 | 87 | 65.5% |
| NSW to VIC | 1,734 | 1,734 | 87 | 57.0% |
| QLD to NSW | 1,734 | 1,734 | 87 | 57.9% |
| SA to VIC | 1,734 | 1,734 | 87 | 44.3% |
| TAS to VIC | 1,734 | 1,734 | 87 | 56.1% |
| VIC to NSW | 1,734 | 1,734 | 87 | 25.5% |
| VIC to SA | 1,734 | 1,734 | 87 | 55.7% |
| VIC to TAS | 1,734 | 1,734 | 87 | 22.0% |

*October 2021 to June 2026. Top 5% by positive cash, rounding the number of days upwards. A day with incomplete settlement is excluded. Both the top 1% and 5%, calendar 2022 and ex-2022, are in the download; independent spell-days are a separate population. [41]*

**Exhibit 165. Scarcity-priced intervals and ordinary energy**

| Period | Endpoint prices | Eligible direction-intervals | Cash known | Positive (A$m) | Negative (A$m) | Export MWh |
| --- | --- | --- | --- | --- | --- | --- |
| 2022 | above 300 | 105,990 | 105,990 | 202.4 | -15.8 | 1,670,294.7 |
| 2022 | both below 300 | 516,944 | 516,944 | 275.0 | -20.3 | 7,943,772.5 |
| 2022 | exactly 300 (neither above) | 7,786 | 7,786 | 7.1 | -0.7 | 186,540.0 |
| ex-2022 | above 300 | 47,066 | 47,066 | 588.1 | -96.6 | 735,723.2 |
| ex-2022 | both below 300 | 2,317,748 | 2,317,748 | 988.5 | -117.9 | 38,908,465.0 |
| ex-2022 | exactly 300 (neither above) | 818 | 818 | 0.8 | -0.1 | 7,508.2 |

*October 2021 to June 2026. Whole pools across six settled directions, each counted once before applying any unit entitlement. Above A$300/MWh means either endpoint exceeded the strike. Price at the strike has no cap excess. [42]*

For a fixed MW, the destination-minus-origin swap equals the difference of the two prices clipped above at A$300/MWh plus the signed difference of their excesses. A residue unit, by contrast, depends on observed conditional export volume, losses, settlement allocation and its dated entitlement. Multiplying a spread by a fixed MW is not a hedge return. The tracking register reports metered energy and losses alongside the residual; it does not price the lost MWh at an invented rate. [43] [42]

The monthly and quarterly ledgers retain binding hours, metered export MWh, gross positive and signed negative dollars and gross cash per unit. The asset ledger also counts intervals with a positive price spread but nonpositive signed asset cash. These figures explain why a border can pay less even when its regional spread widens. [44] [40] [45] [46]

<a id="corridor-discovery"></a>

## What the initial explanations missed

Two searches started from different populations. The document search used route names, terminals and dates, without a price or fuel hypothesis. The interval search included ordinary-price days. In September 2024 to June 2025 it looked for three different delivery days per direction: the largest headroom loss at an unexplained onset, the strongest nominated pressure without binding, and the widest absolute spread in the lowest signed-flow quartile. A missing class remains missing. [9] [47] [48]

The Mt Piper restart illustrates what a generation-loss screen can miss. An unavailable unit that fails to return supplies no additional MW, but need not register a fresh fall in availability. A published expected return dated before dispatch would distinguish the failed return from a continuing outage. The AER documents the case; a population-wide rate cannot be inferred from its investigation of price events. [8] [9]

**Exhibit 166. Unexplained equation families in the discovery window**

| Asset | Direction | Candidate | Coverage | Outcome |
| --- | --- | --- | --- | --- |
| VNI | VIC to NSW | Unexplained family: Transient Stability | 28 distinct days; 34 onsets | Family observed, not a newly demonstrated initiating exposure. Out = NIL, prevent transient instability for fault and trip of a HWTS-SMTS 500 kV line, Other than VIC accelerates. Yallourn W G1 on 500kV. |
| VNI | NSW to VIC | Unexplained family: Voltage Stability | 15 distinct days; 19 onsets | Family observed, not a newly demonstrated initiating exposure. Out = Nil, avoid voltage collapse in southern NSW for loss of Ballarat to Waubra to Ararat 220kV lines (this also trips Waubra, Ararat and Crowlands, Bulgana and Murra Warra WFs) |
| QNI | NSW to QLD | Unexplained family: Thermal | 9 distinct days; 10 onsets | Family observed, not a newly demonstrated initiating exposure. Out= Nil, avoid Bayswater to Liddell (33 or 34) O/L on loss of other Bayswater to Liddell (34 or 33), Feedback |
| QNI | QLD to NSW | Unexplained family: Thermal | 16 distinct days; 17 onsets | Family observed, not a newly demonstrated initiating exposure. Out= NIL, avoid O/L Port Macquarie to Herron Creek Tee (964/2) on trip of Tamworth to Liddell (84) line, Feedback |
| Heywood | VIC to SA | Unexplained family: Transient Stability | 20 distinct days; 25 onsets | Family observed, not a newly demonstrated initiating exposure. Out = NIL, prevent transient instability for fault and trip of a HWTS-SMTS 500 kV line, Other than VIC accelerates. Yallourn W G1 on 500kV. |
| Heywood | SA to VIC | Unexplained family: Voltage Stability | 29 distinct days; 37 onsets | Family observed, not a newly demonstrated initiating exposure. Out = Bundey to Buronga (6F) 330kV line, manage flow towards Moorabool across Haunted Gully to Cressy and Mortlake to Cressy 500kV lines to avoid voltage instability for the loss of Haunted Gully to Cressy 500kV line and both APD potlines  |
| Directlink | NSW to QLD | Unexplained family: Thermal | 1 distinct days; 1 onsets | Family observed, not a newly demonstrated initiating exposure. Out = Any one 132 kV line between Ballina and Mullumbimby that opens the 132 kV path, avoid Lismore132 to Dunoon 132kV line (9U6 or 9U7) O/L on trip of the other 9U7 or 9U6 line, Swamp out when all 3 directlink cable O/S, feedback |
| Directlink | QLD to NSW | Unexplained family: Thermal | 2 distinct days; 2 onsets | Family observed, not a newly demonstrated initiating exposure. Out= NIL, avoid O/L Uralla to Tamworth (85) on trip of Armidale to Tamworth (86) line, Feedback |
| Murraylink | VIC to SA | Unexplained family: None | 0 distinct days; 0 onsets | Family observed, not a newly demonstrated initiating exposure. No verified family at an uncovered discovery onset. |
| Murraylink | SA to VIC | Unexplained family: Voltage Stability | 2 distinct days; 3 onsets | Family observed, not a newly demonstrated initiating exposure. Out= Nil, avoid voltage collapse for loss of Horsham - Murra Warra - Kiamal 220kV line. Murraylink VFRB disabled. Swamp if Murraylink VFRB enabled. |
| Basslink | TAS to VIC | Unexplained family: FCAS | 8 distinct days; 9 onsets | Family observed, not a newly demonstrated initiating exposure. Out = Nil, Lower 6 sec requirement for a Reclassified Tasmania Load Event, Basslink able to transfer FCAS |
| Basslink | VIC to TAS | Unexplained family: Transient Stability | 2 distinct days; 2 onsets | Family observed, not a newly demonstrated initiating exposure. Out = NIL, prevent transient instability for fault and trip of a HWTS-SMTS 500 kV line, VIC accelerates. Yallourn W G1 on 220kV. |

*September 2024 to June 2025. The most frequent family is ranked by distinct onset days outside the registered pressure. Frequency identifies an investigation target, not an independently measured initiating mechanism. The complete register includes contrary days, public sources and falsifiers. [49]*

**Exhibit 167. Which mechanisms could be measured?**

| Asset | Direction | Not estimable | Descriptive screen | Case only or not estimable |
| --- | --- | --- | --- | --- |
| VNI | VIC to NSW | 9 | 19 | 5 |
| VNI | NSW to VIC | 9 | 19 | 5 |
| QNI | NSW to QLD | 9 | 19 | 5 |
| QNI | QLD to NSW | 9 | 19 | 5 |
| Heywood | VIC to SA | 11 | 18 | 5 |
| Heywood | SA to VIC | 11 | 18 | 5 |
| Directlink | NSW to QLD | 10 | 19 | 5 |
| Directlink | QLD to NSW | 10 | 19 | 5 |
| Murraylink | VIC to SA | 11 | 18 | 5 |
| Murraylink | SA to VIC | 11 | 18 | 5 |
| Basslink | TAS to VIC | 15 | 14 | 5 |
| Basslink | VIC to TAS | 16 | 13 | 5 |

*September 2024 to June 2026. Entries are counts of registered mechanism rows by disposition, not counts of binding episodes. The download lists the missing independent measurement or test for each direction. [50]*

<a id="corridor-methods"></a>

## How we know: clocks, equations, comparison days and money

### One clock, three populations

The long price, physical flow and cash record covers October 2021 through June 2026. The six-link network intersection covers September 2024 through June 2026. The first September–June pair of seasons (2024–25) sets the exposure definitions; the corresponding months in 2025–26 test them. July and August 2025 enter descriptions only. The separate 1 October to 22 November 2026 commissioning sample and the July–September 2026 regulated Basslink quarter are never added to these comparisons. [2] [7]

Five-minute intervals end on the fixed UTC+10 NEM clock. The interval ending at midnight belongs to the preceding delivery day. Six complete intervals make a half-hour and twelve make an hour. Grid demand is measured independently of the link: do not reconstruct it from its own imports or subtract rooftop PV a second time. Compare available grid wind and solar with dispatch; the difference is undispatched available MW, not proved economic curtailment. [2] [51]

The preceding complete hour supplies slow exposures. Same-hour unit output describes realised operation and is drawn as an hourly step; a missing unit-hour is not a unit trip. A gas-day hub basis measures a regional price difference in A$/GJ, not a particular plant’s fuel contract. Historical stock in GWh is distinct from available turbine MW. Forecast revisions would need two coherent vintages for the same delivery interval and evidence of actual receipt before delivery. [22] [9] [50]

### Identify an equation before counting a restriction

AEMO publishes limits from a dispatch solution. Reverse the sign of both the lower directional bound and native flow to look from the opposite endpoint. After orienting a versioned inequality to less than or equal, a positive link coefficient restricts increasing native flow; a negative coefficient restricts decreasing flow. Match the dispatch time and pricing run, equation identifier, effective version and factor. Absolute marginal value must exceed one billionth for a published economic bind. An equality or ambiguous sign is not labelled in both directions. [2] [52]

Report violations, intervention and discretionary clamps separately. Multiple linked binding equations at one clock still identify one binding interval. A selected outage extract can verify a positive case; its omissions do not establish a nonbinding control. Count a nonbinding observation only on verified source coverage with the relevant equations accounted for. Monthly unknowns remain in the denominator. [15] [7]

**Exhibit 168. The narrower population for generator attribution**

| Link | Direction | Confirmed onsets | Unchanged version | Both ends pass | With measured terms |
| --- | --- | --- | --- | --- | --- |
| Basslink | TAS to VIC | 194 | 172 | 172 | 0 |
| Basslink | VIC to TAS | 30 | 16 | 16 | 2 |
| Directlink | NSW to QLD | 49 | 20 | 20 | 0 |
| Directlink | QLD to NSW | 23 | 17 | 17 | 7 |
| Heywood | SA to VIC | 937 | 485 | 485 | 410 |
| Heywood | VIC to SA | 1,186 | 664 | 664 | 389 |
| Murraylink | SA to VIC | 38 | 28 | 28 | 10 |
| Murraylink | VIC to SA | 143 | 105 | 105 | 25 |
| QNI | NSW to QLD | 191 | 171 | 171 | 160 |
| QNI | QLD to NSW | 418 | 243 | 243 | 206 |
| VNI | NSW to VIC | 885 | 686 | 686 | 684 |
| VNI | VIC to NSW | 1,120 | 586 | 586 | 556 |

*September 2024 to June 2026. Both endpoints must reconstruct the reported limit within the larger of 5 MW and 2% of its absolute value. Directional onsets without independent unit MW are not assigned a numerical unit contribution. [26]*

Six consecutive known nonbinding ends immediately before the first binding end are required for an onset. A gap censors a spell. Half-hour headroom consumed equals flow growth plus limit contraction. When headroom is consumed, a component exceeding two-thirds of positive contributions dominates; otherwise the episode is mixed. No net consumption is a separate state. Only for a matched, unchanged and nonviolating setter may measured unit changes be multiplied by minus the unit-to-link coefficient ratio. Unmeasured terms stay in the residual. [17] [18] [25]

### Match on what was known before the outcome

Each completed exposure hour has one next-hour outcome. The primary endpoint is the fraction of eligible starts that become confirmed onsets. Match up to five controls on different days within 35 days, in the same split, season, clock hour and day type, asset and direction. For fundamental contrasts require the same documented topology class. Pre-event regional demand, available renewables and thermal MW, directional headroom and other-border imports measure comparability. Omit the exposure and its constituents; for ramps use pre-ramp levels. No post-event generation, prices or flows enter the distance. [2] [12] [53]

Use discovery interquartile ranges to scale distances and break ties by earlier time. For most continuous exposures compare the upper and lower discovery quintiles within season and block. For the primary gas contrast compare a negative Brisbane-minus-Sydney basis with a nonnegative one. The other endpoints follow the chain from dispatch to dollars, but cannot rescue a failed primary test. The matched and unmatched means, distinct dates, control reuse and balance diagnostics are in the evidence. [10] [12] [11] [14]

For replication each split needs at least 20 exposed and 20 distinct control days, at least 60% of exposure hours matched, and no absolute matched standardised difference above 0.2. The incidence difference must have the same sign in both periods. The replication interval from 1,000 seven-day block resamples, seed 17, must exclude zero; the family of primary tests uses Benjamini–Hochberg at 10%. Gas observations cluster by gas day. An association that survives is not a counterfactual estimate of changing fuel cost. [2] [10]

Check the signature on verified nonbinding days shifted seven days either side, on matched nonbinding intervals, and on the sibling link where relevant. Dropping an influential week or restricting to better version matches can change the sign. A repeated pattern on both parallel paths may be a shared regional shock; a single documented case cannot establish how often it recurs. [13] [10]

### Reproduce an episode from its interval end

- Choose the link, direction and NEM event end in the case register. Retain its eligible population, selection rule and comparison date. Use the minute-offset column to find the zero and minus-thirty-minute observations on each clock.
- Read the scheduled flow, signed limit, endpoint prices, setter identifier and linked equation versions. Subtract flow from the limit, then difference the two headrooms. Compare the result with the signed flow growth and limit contraction. Do not assign a setter switch to a named plant.
- Move to the independently settled direction and date. Sum signed constituent asset allocations before clipping, then apply the dated unit proportion. For the quarter, add the mutually exclusive physical states including unknown. A$0.01 is the unrounded partition tolerance; the archival comparison separately allows half a unit of its last reported decimal place.
- Locate the inputs and study stages in the provenance register. Verify the compact downloads against the public checksums. The report stage reads the completed comparisons; it does not fetch observations or choose a new case. [20] [21] [6] [52] [54]

Download evidence: [Frozen corridor protocol, populations and inference gates](../../execution/congestion_attribution_v1/CORRIDOR_PROTOCOL.md) · [Discovery leads, sources, tests and outcomes](evidence/corridor_discovery_register.csv) · [Native source and intermediate provenance](evidence/corridor_provenance.csv) · [Released evidence paths and checksums](evidence/corridor_evidence_hashes.csv)

<a id="corridor-background"></a>

## Technical appendices: the earlier settlement and stack studies

The following chapters retain the earlier conditional stack, quarterly cash, portfolio and hedge evidence for reconciliation. Their reconstructed demand, natural-flow comparisons and marginal-technology assumptions are not inputs to the matched corridor tests. Earlier fixed-dispatch financial allocations are not a physical replay. [55] [2]

## Appendix: What a unit buys: the settlement interval before the quarter

A regional swap pays on a difference between prices. A settlements residue auction (SRA) unit buys a fraction of a directional pool. The price difference matters to both, but a swap specifies the megawatts in advance and the pool does not. The same NSW price spike can settle both import swaps identically on the NSW leg and leave the Victorian and Queensland units with quite different cash. [5] [56]

> [!MECHANISM] **Price each transfer before adding the quarter**
>
> Ignoring losses, a forward transfer of F megawatts for five minutes at a destination premium of S dollars per megawatt-hour earns F × S / 12 dollars. Settlement values energy entering and leaving the link at different regional prices, with metering and loss allocation on each asset. The positive directional amount, not a flat block of nominal capacity, is the base for the unit entitlement. [5] [56]

For one asset, let F be signed metered flow towards the destination, L the MW losses and s the share of losses allocated to the origin. The receiving end values F − (1 − s)L at the destination price; the sending end values F + sL at the origin price. Subtract the sending-end value from the receiving-end value and divide by 12 for five-minute dollars. The ledger then allocates residue by direction. Even equal prices can therefore leave a loss term. [5] [56]

The Victoria–NSW border has one regulated corridor. Queensland–NSW pools QNI with Terranora; Victoria–SA pools Heywood with Murraylink. Asset flows need not have the same sign. A signed regional net transfer cannot reconstruct two asset-level meters, their loss factors or the directional allocation. The mainland results therefore use the positive settlement ledger and the quarter’s dated unit fraction. A counter-price transfer can produce negative residue without becoming an equal negative payment by the unit holder. [56] [5] [57]

### Why the average spread times average flow is not even the lossless answer

Consider two five-minute transfers: 600 MW at A$10/MWh, then 60 MW at A$100/MWh. Each earns A$500 before losses. Pricing the mean 330 MW at the mean A$55/MWh for ten minutes gives A$3,025, not A$1,000. This is not a transmission-loss error. It arises because the wider spread occurred when fewer megawatts crossed. If the widest spread instead accompanied the largest flow, the error would change sign.

**Exhibit 169. Four calculations on the same clock**

| Direction | Product of quarterly means | Interval signed products | Forward, positive spread only | Positive ledger |
| --- | --- | --- | --- | --- |
| VICNSW | 488.8 | 718.1 | 797.3 | 730.9 |
| NSWVIC | 488.8 | 718.1 | 101.5 | 93.5 |
| QLDNSW | 173.1 | 834.7 | 719.4 | 643.5 |
| NSWQLD | 173.1 | 834.7 | 147.0 | 127.5 |
| VICSA | 68.5 | 483.7 | 414.9 | 374.8 |
| SAVIC | 68.5 | 483.7 | 104.8 | 91.6 |

*A$ million, summed across quarters. Signed all-flow diagnostics are identical in the two directions of a border because both signs reverse. The forward proxy and pool are directional. [58]*

On Queensland–NSW, pairing price and flow before summing changes the signed result by A$661.6 million. That is the within-quarter covariance term, not money owed to either direction. Taking only forward MW and positive price differences gives A$719.4 million for Queensland to NSW. The difference from the ledger includes losses, the use of net rather than individual asset flow and the pool’s sign convention; it cannot be labelled pure congestion or pure loss rent. [58]

![Exhibit 170. What changes when each price is paired with its own five-minute flow?](figures/exhibit-39.png)

*Exhibit 170. What changes when each price is paired with its own five-minute flow?. Signed two-way transfer, before losses. Positive means the paired calculation exceeded the product of the quarterly averages. This is not a holder’s payout. [58]*

The sign depends on the ordering of events. A wide destination premium as transfer rises contributes differently from the same premium while transfer collapses. During origin scarcity, both signed quantities can reverse. Their product can then be positive while the named forward pool receives nothing. A price correlation alone cannot identify the directional cash.

![Exhibit 171. NSW import volume changes with the price difference](figures/exhibit-40.png)

*Exhibit 171. NSW import volume changes with the price difference. Median signed five-minute flow including reversals; bucket counts and P10/P90 in the download. [59]*

When NSW exceeded Victoria by more than A$300/MWh, median flow into NSW was 158 MW. The middle 80% of the 4,366 intervals ran from -562 to 932 MW. The spread bucket describes the price outcome, not which limit bound, but the range measures the volume risk a flat spread position cannot absorb. [59]

When NSW exceeded Queensland by more than A$300/MWh, median flow into NSW was 766 MW. The middle 80% of the 2,176 intervals ran from 116 to 1,337 MW. The spread bucket describes the price outcome, not which limit bound, but the range measures the volume risk a flat spread position cannot absorb. [59]

### Two different ways of cutting at A$300

For each region, the price is exactly its lesser of spot and A$300 plus its excess above A$300. Subtract origin from destination in each term. Selling one MW of the destination cap and buying one MW of the origin cap against one MW of long base spread leaves the clipped price difference. Negative spot prices stay negative; no floor is applied. This is an identity of settlement legs, before entry prices, not an empirical hedge ratio. [57] [56]

![Exhibit 172. The cap spread depends on two prices and no power flow](figures/exhibit-41.png)

*Exhibit 172. The cap spread depends on two prices and no power flow. Illustrative grid. Equal spacing indicates cases, not a continuous price scale. [60]*

At origin A$100 and destination A$500, the A$400 swap difference contains A$200 of clipped spread and A$200 of cap difference. Yet every dollar of SRA cash earned in that interval is tagged as cap-band cash in this study. The tag answers “when was the pool paid?” It does not say that every dollar would vanish if the two prices were capped at A$300. Repricing on fixed flow is a different experiment again. [60] [57]

![Exhibit 173. The same prices can leave the unit with no transfer behind it](figures/exhibit-42.png)

*Exhibit 173. The same prices can leave the unit with no transfer behind it. Illustrative fixed forward flows before losses and unit allocation; origin A$100/MWh. [60]*

> [!TAKEAWAY] **Strip the price leg exactly; test the unit hedge empirically**
>
> A cap-cap trade removes the upper price leg of a matched swap. It only offsets part of a directional unit’s exposure, because the unit pays on variable volume and only its share of the pool. First write down the gross unit and cap settlements on the same clock. Only then add premiums, funding and the auction purchase price. [5] [60]

## Appendix: What clearing prices, hedge errors and dispatch replays actually test

- Gross payout relative to the auction clearing price ranged from 1.04 to 1.77 across the six mainland directions. This comparison contains no price for taking delivery risk.
- On QLDNSW, adding the cap difference changed the held-out absolute residual by -A$3,588 per unit. On VICNSW the change was A$3,143.
- The nominal 80% block-model interval captured 34.5% of settlements. Precision of the cash calculation did not carry through to precision of the bid range. [61] [62] [63]

Three comparisons in the earlier research answer different questions. A settled unit divided by its auction price measures an outcome for a buyer who held to delivery. A regression residual asks how closely two settlement legs move together. A dispatch replay asks whether a physical counterfactual starts from a credible reconstruction of the observed market. Passing one test cannot substitute for passing either of the others. [56] [64]

![Exhibit 174. A positive average purchase discount did not have the same size on each border](figures/exhibit-43.png)

*Exhibit 174. A positive average purchase discount did not have the same size on each border. Aggregated realised payout divided by aggregate clearing price on the matched auction rows, not the proportion of profitable units. [61]*

The ratio was 1.77 on NSWVIC and 1.04 on VICNSW. At the higher ratio, one dollar of purchase price corresponded to 1.77 dollars of eventual gross cash across the sample. It does not follow that the next tranche is cheap. Credit support ties up capital ahead of delivery; bidders can demand compensation for a payout concentrated in a few hours. Thin auction demand or a shared error about dispatch can produce the same ratio. Realised cash and clearing alone cannot separate these explanations. [61] [56]

### Correlation identifies a candidate hedge, not its entry price

![Exhibit 175. Clipped energy and unit payout for the two NSW import pools](figures/exhibit-44.png)

*Exhibit 175. Clipped energy and unit payout for the two NSW import pools. Each point is one delivery quarter, not one observation per auction tranche. [65]*

The correlations with the clipped difference were 0.60 for Victorian imports and 0.61 for Queensland imports. A low origin price can widen this leg even if NSW is nowhere near scarcity. Buying the NSW cap against such an exposure does nothing in those intervals: the relevant price movement happened below the strike. [65]

![Exhibit 176. Cap difference and unit payout for the two NSW import pools](figures/exhibit-45.png)

*Exhibit 176. Cap difference and unit payout for the two NSW import pools. Each point is one delivery quarter, not one observation per auction tranche. [65]*

The same two correlations with the upper leg were 0.13 and 0.80. An NSW spike alone cannot explain the difference between the borders: both have the same destination cap. What differs is the origin cap and how much of each pool was backed by flow at that time. Each point also collapses an entire quarter; it does not tell a trader whether a weekly margin call was covered. [65] [66]

![Exhibit 177. A cap offset reduced errors on one NSW import route and increased them on the other](figures/exhibit-46.png)

*Exhibit 177. A cap offset reduced errors on one NSW import route and increased them on the other. Average absolute residual; 10 delivery quarters, 2024Q1 to 2026Q2. Sizes and fitted cash intercept from preceding history. [62]*

The cap-difference residual on QLDNSW fell from A$18,722 to A$15,134 per unit. On VICNSW it rose from A$9,991 to A$13,134. Adding a volatile leg is not harmless when the pool usually earns its cash below the strike. The fitted intercept is not a tradeable asset, and these residuals exclude entry premiums. They test tracking, not executable returns. [62]

### Reconcile the definitions before interpreting a difference

**Exhibit 178. Changing the loss-state boundary explains the apparent disagreement**

| Boundary used for comparison | Maximum gap (percentage points) |
| --- | --- |
| Two price bands; coupled intervals retained | 5.87 |
| Published v3 convention; separate coupled state | 0.35 |

*Maximum absolute difference from the published rounded residue shares; same cash ledger. [61]*

The three-state v3 decomposition distinguishes loss-related separation from congestion. This study instead partitions time by whether either spot price exceeded the cap strike. Coupled intervals are not a third price band here. Moving their cash between buckets changes the reported share without changing a single dollar of unit settlement. Neither definition measures the marginal cash caused by a generator changing its bid. [56] [61]

> [!CONTEXT] **Two limits on what can be carried forward**
>
> The block model’s nominal 80% range covered 34.5% of outcomes over 11 delivery quarters. Its average error was A$10,123 per unit versus A$7,389 for the prior tranche. Only 2 of 12 dispatch replays passed the price and flow gate. The first result argues against using the model as a calibrated bid range; the second argues against claiming a precise price response to removing a constraint. [63] [67]

**Exhibit 179. A model has to beat information already available at auction**

| Direction | Auction rows | Delivery quarters | Model error | Prior tranche error | Interval hit rate |
| --- | --- | --- | --- | --- | --- |
| VICNSW | 73 | 11 | A$11,933 | A$5,685 | 42.5% |
| NSWVIC | 73 | 11 | A$2,962 | A$2,629 | 34.2% |
| QLDNSW | 73 | 11 | A$22,386 | A$16,773 | 26.0% |
| NSWQLD | 73 | 11 | A$7,322 | A$4,045 | 41.1% |
| VICSA | 73 | 11 | A$12,020 | A$12,523 | 53.4% |
| SAVIC | 73 | 11 | A$4,117 | A$2,681 | 9.6% |

*Matched observations by direction. Mean absolute error in A$ per unit; interval hit rate for nominal P10 to P90. Auction rows sharing a delivery quarter are not independent physical outcomes. [63]*

The block model reduced point error relative to the prior tranche on 1 of the 6 directions. Previous clearing prices embed other bidders’ information at an earlier date; they are not a physical measure of flow. Conversely, a stack model can describe why two regions separated without improving the auction price estimate. A new candidate needs the same auction rows and information cutoff, then a separate test of whether its intervals cover rare payouts. [63] [64]

The remaining task is narrower and answerable: which observed states paid, how much transfer accompanied those prices, and which part of that cash survived a cap offset? Answering those questions on identical delivery intervals gives a quarter-ahead analyst comparable outcomes without treating realised conditions as forecasts.

## Appendix: Which five minutes paid for the quarter?

There are two clocks in a directional unit. The calendar clock counts every settlement interval. The paying clock counts intervals when a price difference coincides with transfer into the expensive region. A small number of intervals on the second clock can outweigh months on the first. Their dates, direction and flow matter more than the quarter’s average spot price. [57]

**Exhibit 180. How often prices separated and what crossed then**

| Direction | Energy freq. | Energy spread (A$/MWh) | Energy flow (MW) | Cap freq. | Cap spread (A$/MWh) | Cap flow (MW) | Cap share of cash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | 61.7% | 41 | 574 | 2.49% | 333 | 552 | 14.2% |
| NSWVIC | 12.8% | 34 | 358 | 1.22% | 142 | 288 | 33.5% |
| QLDNSW | 46.1% | 24 | 604 | 2.61% | 403 | 733 | 54.1% |
| NSWQLD | 25.3% | 21 | 274 | 1.38% | 644 | 175 | 53.4% |
| VICSA | 39.9% | 25 | 362 | 3.73% | 506 | 308 | 59.1% |
| SAVIC | 23.3% | 28 | 266 | 1.27% | 153 | 230 | 18.9% |

*Separation: forward net flow and destination premium above A$1/MWh. Frequency uses all intervals; severity and volume are means on qualifying intervals. Positive pool cash includes losses and intervals outside that screen. [66]*

On QLDNSW, forward cap-band separation occupied 2.61% of the calendar. Conditional on separation, the destination premium averaged A$403 per MWh and 733 MW crossed into NSW. Cap-band intervals as a whole earned 54.1% of the pool. On VICNSW their share was 14.2%, falling to 8.2% outside 2022. An analyst who substitutes one NSW scarcity frequency for both units loses the volume and origin-price conditions. [66]

![Exhibit 181. Which band paid each NSW import unit in each delivery quarter?](figures/exhibit-47.png)

*Exhibit 181. Which band paid each NSW import unit in each delivery quarter?. Stacked gross cash per unit, with the applicable quarter’s unit share. The two panels use different vertical scales. [65] [57]*

### How many independent observations support a high payout?

![Exhibit 182. The most valuable tenth of the clock is not an average tenth](figures/exhibit-48.png)

*Exhibit 182. The most valuable tenth of the clock is not an average tenth. Ranked independently by positive directional cash, with zero-cash intervals retained in the denominator. [68]*

**Exhibit 183. Concentration with and without the crisis year**

| Direction | Top 0.1% | Top 1% | Top 5% | Top 1%, 2022 | Top 1%, outside 2022 |
| --- | --- | --- | --- | --- | --- |
| VICNSW | 6.8% | 18.2% | 42.9% | 15.6% | 16.7% |
| NSWVIC | 29.7% | 58.2% | 92.8% | 65.1% | 57.0% |
| QLDNSW | 44.3% | 58.3% | 78.3% | 38.6% | 60.9% |
| NSWQLD | 43.2% | 67.9% | 93.0% | 70.3% | 66.4% |
| VICSA | 41.8% | 59.8% | 83.3% | 62.8% | 59.0% |
| SAVIC | 18.3% | 44.7% | 81.3% | 37.4% | 46.0% |

*Share of each period’s pool earned by its highest-paying intervals. A separate ranking is made within each period. [68]*

One interval in a hundred accounted for 58.3% of Queensland-to-NSW cash, against 18.2% from Victoria. Five-minute rows in the same heatwave, unit trip or network outage do not represent independent experiments. Resampling those intervals separately would let the same event count as many unrelated observations. For a forward judgement, inspect whole event days and test the range after removing an influential quarter. [68]

### When the price and the transfer overlap

![Exhibit 184. The paying hours differ by border even within the same month](figures/exhibit-49.png)

*Exhibit 184. The paying hours differ by border even within the same month. Mean positive pool cash per observed hour, not cumulative monthly cash. Each panel has its own scale. [69]*

QLDNSW had its highest historical cash rate in the 17:00 hour in May: A$178,014 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [69]

VICNSW had its highest historical cash rate in the 18:00 hour in December: A$58,245 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [69]

VICSA had its highest historical cash rate in the 19:00 hour in January: A$108,552 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [69]

![Exhibit 185. Frequency measures the clock, not the dollars](figures/exhibit-50.png)

*Exhibit 185. Frequency measures the clock, not the dollars. Qualifying intervals divided by all intervals at that hour. Neither series is conditional on already being in its price band. [69]*

A high-frequency hour can earn little if its spreads stay narrow. Conversely a rare dispatch interval can dominate the cash heatmap without moving hourly frequency much. This distinction matters when shifting the generation mix: adding low-priced midday supply can increase ordinary separation without creating any cap payout. [69] [66]

### What changed between two adjacent quarters?

![Exhibit 186. A change in extreme spreads need not be a change in their frequency](figures/exhibit-51.png)

*Exhibit 186. A change in extreme spreads need not be a change in their frequency. Cap-band positive pool; full duration, frequency, severity, volume and joint settlement bridge in the download. [70]*

The largest adjacent cap-band move for QLDNSW was -A$65.2 million in 2025Q3. Starting at the previous quarter and replacing calendar hours, then separation frequency, then mean spread, then mean qualifying flow gives contributions of A$0.7, -A$28.0, -A$34.9 and A$0.7 million respectively. The remaining -A$3.7 million reconciles the product of separate conditional means to settled cash. It includes within-band price–volume covariance and settlement adjustments. The bridge adds up, but a different replacement order allocates interactions differently; these are accounting contributions, not independent causes. [70]

## Appendix: The regional stack: what was available, what ran and when prices cleared above the strike

- NSW grid solar delivered 2,494 MW at midday in 2025Q3 to 2026Q2, against 531 MW in the evening.
- NSW batteries absorbed a net 253 MW at midday and supplied 214 MW in the evening over the same period.
- Outside 2022, NSW prices exceeded A$300/MWh in 30.2% of intervals on negative-margin evenings, against 0.3% in the highest margin bin. [71] [72]

The quantity a plant makes available and the quantity it clears answer different questions. The first describes capacity at that time, not how long it can run or the price at which its owner offers it. The second is the dispatch outcome in a connected market. A coal unit can remain available as its output falls; a battery can remain available to discharge while the fleet as a whole is charging. [73] [74]

> [!MECHANISM] **Subtract the battery once**
>
> The regional balance starts with signed local dispatch plus net imports. Subtract observed net battery output to find the demand facing the non-battery stack: discharge reduces that demand, charging increases it. The margin compares this demand with local MW placed strictly below the cap strike under the base assumptions. It is not a physical reserve or an inventory of actual offers. [55] [74]

![Exhibit 187. Availability is a clock-hour quantity, not nameplate capacity](figures/exhibit-52.png)

*Exhibit 187. Availability is a clock-hour quantity, not nameplate capacity. NSW, mean MW by hour of day, 2025Q3 to 2026Q2. Selected fuels; battery is discharge availability. Observed region-hours only. [75] [73] [76]*

Solar adds available megawatts when the sun is up, but cannot carry that availability into the evening. The thermal fleet has a different profile: its aggregate availability varies much less with the clock than its actual loading does. The lines are averages across days, so an evening with unusually weak wind need not have access to the wind quantity on this curve. [75]

![Exhibit 188. Cleared energy changes hands between technologies over the day](figures/exhibit-53.png)

*Exhibit 188. Cleared energy changes hands between technologies over the day. NSW, selected fuels, mean signed dispatched MW by clock hour, 2025Q3 to 2026Q2. Negative battery or hydro output denotes net load. [75] [73] [76]*

At midday, a charging fleet is a buyer even when some individual batteries discharge. Across complete NSW midday blocks the net purchase was 253 MW. By evening the change in net battery supply was 467 MW; that is the change between two block means, not the volume of a single discharge cycle. Neither the charging source nor the stored energy remaining can be inferred from these net MW. [71] [75]

**Exhibit 189. The local fuel mix does not have to cover regional demand**

| Region | Block | Coal | Wind + solar | Gas | Hydro | Battery | Net imports | Demand |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW | midday | 3,303 | 3,204 | 32 | -208 | -253 | 319 | 6,397 |
| NSW | evening | 5,942 | 1,411 | 329 | 581 | 214 | 617 | 9,094 |
| QLD | midday | 3,688 | 2,343 | 146 | -308 | -368 | -333 | 5,168 |
| QLD | evening | 5,413 | 1,055 | 776 | 385 | 362 | -317 | 7,678 |
| VIC | midday | 2,881 | 1,751 | 43 | 51 | -334 | -172 | 4,220 |
| VIC | evening | 3,682 | 1,732 | 229 | 498 | 234 | -392 | 5,984 |
| SA | midday | 0 | 759 | 160 | 0 | -171 | 76 | 825 |
| SA | evening | 0 | 950 | 468 | 0 | 87 | 100 | 1,612 |
| TAS | midday | 0 | 170 | 11 | 655 | 0 | 110 | 946 |
| TAS | evening | 0 | 173 | 15 | 948 | 0 | -9 | 1,127 |

*Mean MW by complete block, 2025Q3 to 2026Q2. Positive imports supply demand. Liquid and other resources are included in demand but not shown separately. The download includes all fuels, other hours and 2022. [71]*

The timing changed as well as the mix. In NSW, midday black coal averaged 4,426 MW in 2022 and 3,303 MW in the recent window. Over the same comparison grid solar moved from 1,440 to 2,494 MW. The changes need not offset: wind, demand, storage and interchange also moved. Tasmania illustrates why a mainland coal-and-solar template cannot simply be applied to every region. [71]

### What does a thin local margin actually tell us?

**Exhibit 190. A worked NSW evening: a positive average can contain a short hour**

| Local balance item | MW |
| --- | --- |
| Regional demand | 12,440 |
| Battery net discharge | 51 |
| Demand after battery | 12,389 |
| Assumed supply below strike | 12,893 |
| Mean margin | 504 |
| Smallest hourly margin | -124 |

*01 July 2025, 5 evening hours; mean MW except where stated. [77]*

The arithmetic on 01 July 2025 is 12,893 MW below strike less 12,389 MW of demand after battery output, leaving roughly 504 MW. In the tightest hour the same balance was -124 MW. NSW actually cleared above the strike in 16.7% of that evening’s intervals. It would be wrong to read the average buffer as insurance for every dispatch interval. [77]

![Exhibit 191. Thin margins coincided with scarcity, but the frequency depended on the year](figures/exhibit-54.png)

*Exhibit 191. Thin margins coincided with scarcity, but the frequency depended on the year. NSW evening, October 2021 to June 2026. Five-minute prices strictly above A$300/MWh; grouped by the evening mean local margin. [72]*

A negative buffer was neither necessary nor sufficient for a cap payout. Outside 2022 the negative bin contained 61 evenings, including 2,553 five-minute intervals at or below strike. Even the highest bin recorded 53 above-strike intervals. The gap between years at a common margin can reflect changes in offers, imports or the timing of tight hours; this comparison does not separate them. [72]

**Exhibit 192. How much history sits behind each margin comparison?**

| Mean margin (MW) | 2022 evenings | 2022 above / total | Other evenings | Other above / total |
| --- | --- | --- | --- | --- |
| Below 0 | 72 | 3,302 / 4,320 | 61 | 1,107 / 3,660 |
| 0 to <500 | 12 | 452 / 720 | 76 | 613 / 4,560 |
| 500 to <1,500 | 44 | 496 / 2,640 | 329 | 898 / 19,740 |
| 1,500 to <3,000 | 149 | 281 / 8,940 | 574 | 388 / 34,440 |
| 3,000 or more | 88 | 5 / 5,280 | 328 | 53 / 19,680 |

*NSW, October 2021 to June 2026. Numerator counts five-minute prices above the strike; denominator counts observed evening intervals. Each evening falls in one bin. [72]*

Several above-strike prices can belong to the same evening. The interval denominator is appropriate for measuring time spent above the strike; it does not give that many independent scarcity events. Retaining the evening count prevents a short run of stressed days from being mistaken for a well-populated operating state. [72]

### Reading the stack for swaps, caps and SRA units

> [!TAKEAWAY] **Compare both ends of the transfer**
>
> A thin NSW evening margin is a reason to examine the destination price tail on comparable days. A swap spread needs the origin price as well; a cap-cap spread pays only the difference between the two excesses. An SRA unit additionally needs directional settlement cash, so a thin destination alongside a constrained import path can be a poor substitute for a fixed-MW spread. [72] [57] [5]

The reconstructed load is not a demand forecast, dispatch availability is not a firm energy budget, and the assumed below-strike supply is not the bid stack that NEMDE cleared. The comparison conditions on realised batteries, availability and load. It neither identifies a particular outage as the cause of scarcity nor measures the price effect of removing a battery. [78] [55] [72]

## Appendix: What a fuel price puts into the regional cost stack

- At the study heat rate of 10 GJ/MWh, the Sydney gas tier averaged A$209.0/MWh in 2022 and A$128.7/MWh in 2025.
- Outside 2022 the middle four fifths of the daily Sydney premium to Victoria ran from -A$0.24 to A$1.56/GJ. The corresponding mean gas-tier difference was A$6.55/MWh.
- The renewable offer proxy ranged from -A$64.25 to -A$2.90/MWh. The NSW coal reference stayed at A$80/MWh in the base case. [79] [80] [81]

A daily gas purchase, an export tonne of coal and a renewable certificate are not interchangeable quotations. The gas input can be translated directly into a running cost once the heat rate is specified. An export coal quotation still needs a domestic delivered price and a plant conversion rate. A certificate, in contrast, represents revenue attached to eligible renewable generation, so it enters the stylised offer with a negative sign. [82] [83] [84] [55]

> [!MECHANISM] **Rank prices, accumulate available MW**
>
> Put each non-empty tier on the same A$/MWh basis. Sort by the assumed offer and add the available megawatts until the sum covers demand after observed battery output. The price of that last tier is a regional, no-trade reference. Nothing in the calculation requires the actual regional reference price to equal it. [55] [85]

### Gas: separate the common price move from the regional basis

![Exhibit 193. Gas costs can move together across regions without giving either a large relative advantage](figures/exhibit-55.png)

*Exhibit 193. Gas costs can move together across regions without giving either a large relative advantage. Daily A$/GJ × 10 GJ/MWh, by month, October 2021 to June 2026. Ribbon is within-month dispersion, not a forecast interval. [86] [82]*

The Sydney tier on the worked evening starts with A$19.5044/GJ multiplied by 10 GJ/MWh, or A$195.04/MWh before rounding. The daily observations are ex-ante hub prices for Sydney, Brisbane and Adelaide and the beginning-of-day Victorian gas price. Tasmania takes the Victorian reference by assumption. These are hub quotations, not evidence of what an individual unit paid for fuel, transport or a start. [85] [82] [79]

**Exhibit 194. The regional gas basis is a matched-day difference, not a second outright gas price**

| Period | Hub less Victoria | Days | P10 | Median | P90 | Mean A$/MWh |
| --- | --- | --- | --- | --- | --- | --- |
| 2022 | Adelaide | 365 | -0.90 | 1.14 | 4.46 | 15.81 |
| 2022 | Brisbane | 365 | -2.33 | 0.68 | 3.76 | 6.80 |
| 2022 | Sydney | 365 | -1.50 | 0.72 | 3.53 | 8.38 |
| Other years | Adelaide | 1,369 | -0.19 | 0.77 | 1.90 | 8.19 |
| Other years | Brisbane | 1,369 | -0.41 | 0.65 | 2.01 | 7.29 |
| Other years | Sydney | 1,369 | -0.24 | 0.60 | 1.56 | 6.55 |

*Each hub less Victoria in A$/GJ; final column is the mean translated into A$/MWh. Matched days, October 2021 to June 2026. [80] [82]*

If both regional gas tiers are marginal, their relative fuel cost is the daily hub difference times the common heat rate. If coal remains marginal on one side, the relevant comparison is gas against coal instead. In 2025 Sydney averaged A$0.89/GJ above Victoria, while Brisbane averaged A$0.97/GJ above. These are inputs to conditional rankings, not measured effects of gas basis on border flow. [80] [79]

### Coal and certificates: two different reasons not to pass an index straight through

![Exhibit 195. Currency conversion does not turn an export quotation into a domestic power-station cost](figures/exhibit-56.png)

*Exhibit 195. Currency conversion does not turn an export quotation into a domestic power-station cost. World Bank monthly Newcastle FOB coal; US$/t divided by US$/A$ at the monthly exchange rate, October 2021 to June 2026. [87] [83]*

The Australian-dollar export high occurred in September 2022: US$430.80/t divided by 0.6671 US$/A$ gives A$646/t. Domestic contracts and temporary price directions differ from the export basis. The base coal tier is therefore an assumption of A$80, A$70 and A$50/MWh in NSW, Queensland and Victoria. A separate 2022 stress case uses A$120, A$95 and A$50/MWh respectively, not the export-price path. [87] [88] [79]

![Exhibit 196. A lower certificate price moves the assumed renewable offer towards zero](figures/exhibit-57.png)

*Exhibit 196. A lower certificate price moves the assumed renewable offer towards zero. Negative of quarter-end large-scale generation certificate spot price, October 2021 to June 2026. One A$/certificate is mapped to one A$/MWh in the assumption. [81] [84]*

The most negative renewable tier was -A$64.25/MWh in 2022Q3. At the least negative observation, 2026Q1, it was -A$2.90/MWh. The calculation assigns the same quarter-end certificate observation to the whole delivery quarter. It describes a historical incentive for generation, not an intraday bid floor, a vintage available at the start of each day or proof that any observed negative price was certificate-driven. [81] [84]

### A worked merit order: NSW evening supply in price order

**Exhibit 197. How much local capacity is reached at each offer?**

| Tier | A$/MWh | Available MW | Cumulative MW |
| --- | --- | --- | --- |
| Minimum-load coal | -A$11.80 | 3,601 | 3,601 |
| Wind and solar | -A$10.80 | 2,270 | 5,871 |
| Remaining coal | A$80.00 | 3,601 | 9,472 |
| Covered hydro | A$175.54 | 1,847 | 11,319 |
| Covered gas | A$195.04 | 1,574 | 12,893 |
| Uncovered peakers and liquid | A$1,000.00 | 1,140 | 14,034 |

*NSW, 01 July 2025, evening block mean MW, base hedge case. Non-empty tiers only. The final tier is a ranking convention, not a market price forecast. [85] [79]*

At 12,389 MW of demand after batteries, the block-average ladder reaches covered gas at A$195.04/MWh. The first 50% of available coal is placed one dollar below renewables to represent minimum stable running. The remaining coal is priced at fuel cost. Hydro in the evening is priced at 90% of gas; outside the evening it is the regional coal reference plus A$10/MWh, using Victoria as the reference for South Australia and Tasmania. [85] [79] [55]

Only the assumed covered 75% of gas and hydro capacity enters at its reference cost. Uncovered peakers and liquid fuel enter the last tier at A$1,000/MWh; a local shortfall is given the same label. That nominal price identifies a state, not the amount of a cap payout. Ranking the block means illustrates the arithmetic, whereas the underlying study ranks each hour separately before summarising it. An expensive hour can therefore affect the mean marginal cost without changing the most common technology. [85] [55]

### What the cost basis contributes to valuation

> [!TAKEAWAY] **Keep the ranking separate from the payoff**
>
> The gas and certificate series put historical days on comparable input bases. For swaps compare the two observed regional prices; for cap-cap spreads compare only the excesses over A$300/MWh. For SRA units compare the actual directional cash as well as the ranking. A fixed NSW coal premium can make a northward flow look natural without identifying its cause or its value. [79] [89] [57] [5]

The rank excludes actual offer bands, start costs, water inventories, battery opportunity values and interconnector constraints. A quoted gas day and a quarter-end certificate are inputs at different frequencies, not a contemporaneous forward curve. No hedge size or fair auction price follows from this ladder alone. [55] [90] [85]

## Appendix: Who actually set the price?

- Between 2021Q4 and 2026Q2, battery weight in the NSW energy price rose from 3.0% to 50.4% including FCAS-linked setting. On energy offers alone it rose from 0.9% to 46.4%.
- Adding a minimum-load coal tier moved Queensland midday technology agreement from 34.5% to 59.6%. Queensland evening agreement was only 26.6% afterwards.
- In 2025, 46.7% of Victoria-to-NSW residue accrued with no NSW unit contributing setter weight to the NSW price. [91] [92] [93]

Most of the energy in a region can come from coal while the price of its next increment is set by hydro elsewhere. A historical dispatch mix therefore cannot identify the marginal offer. The local cost stack asks which assumed tier covers the last megawatt if the region supplies itself; the dispatch engine reports what contributes to a regional energy price given the actual offers, interregional transfers and other requirements. Comparing their technologies tests a specific simplification, not whether the engine dispatched the wrong plant. [55] [94] [95]

> [!MECHANISM] **Count contributions, not names or megawatt-hours**
>
> For each priced region and interval the study takes the absolute reported increase attached to each setter record and divides by the total absolute increase. It then allocates that weight to the recorded unit’s technology. Several records can share an interval, so half the weight is not the same as being the sole setter half the time. A match means the same technology, not the same unit, bid or price. [94] [95] [55]

### A battery can affect an energy price without selling the marginal energy offer

![Exhibit 198. The rise in battery setting survives the energy-offer restriction](figures/exhibit-58.png)

*Exhibit 198. The rise in battery setting survives the energy-offer restriction. Quarterly hour-weighted means of block shares, October 2021 to June 2026. Both series concern energy prices. The denominator changes for the energy-only series. [91] [94]*

The all-record measure includes contributions to the energy price through co-optimisation with frequency control ancillary services (FCAS). Reserving capacity for a service can change the incremental cost of supplying energy. The restricted series counts battery weight from energy offers relative to all energy-offer weight within the block. Subtracting the two curves therefore does not give the percentage of total weight contributed by battery FCAS offers. [91] [94] [74]

**Exhibit 199. The endpoint comparison extends beyond NSW and Queensland**

| Priced region | 2021Q4 all | 2021Q4 energy only | 2026Q2 all | 2026Q2 energy only |
| --- | --- | --- | --- | --- |
| NSW | 3.0% | 0.9% | 50.4% | 46.4% |
| QLD | 2.4% | 0.6% | 49.2% | 44.8% |
| VIC | 4.5% | 2.3% | 41.5% | 39.2% |
| SA | 5.7% | 3.8% | 43.1% | 40.3% |
| TAS | 3.0% | 0.5% | 8.0% | 5.2% |

*Battery share of regional energy-price setter weight, 2021Q4 and 2026Q2. Tasmania can be priced by mainland units. These are not local battery generation shares. [91]*

Queensland moved from 2.4% to 49.2% on the inclusive measure and from 0.6% to 44.8% on energy offers. In NSW the endpoints also coincided with a change in mean battery discharge availability from 6 to 1,094 MW. These quantities need not move proportionately: the former is marginal weight at a priced node, the latter is physical availability within the region. The association cannot identify the price effect of the additional capacity. [91]

### Where the assumed local order agrees, and where it misses

![Exhibit 200. The minimum-load assumption improves the midday classification, not the evening one](figures/exhibit-59.png)

*Exhibit 200. The minimum-load assumption improves the midday classification, not the evening one. Exact assumed and observed fuel match as a percentage of weighted observations, October 2021 to June 2026. Before and after refer to adding the coal minimum-load tier. [92] [95]*

Offering 50% of available coal below renewables makes a different technology marginal when demand is low but coal remains running. The midday gain was 25.1 percentage points in Queensland and 20.1 points in Victoria. The largest absolute evening change on the mainland was 2.6 points. Tasmania is a useful contrast: a hydro-heavy system can match technology frequently without matching the marginal water value. [92] [55]

![Exhibit 201. On evenings assigned to gas, hydro carries more observed weight than gas in every mainland region](figures/exhibit-60.png)

*Exhibit 201. On evenings assigned to gas, hydro carries more observed weight than gas in every mainland region. Hourly assumed tier matched to individual five-minute price records within evening blocks, October 2021 to June 2026. Selected technologies, not intended to sum to 100%. [96]*

In NSW gas-classified evening hours, hydro accounted for 9,709.0 of 23,531.0 interval-equivalents, or 41.3%. Gas itself contributed 20.8% and batteries 19.9%. Stored water and stored electricity can reflect the value of waiting to generate. The stack links evening water value to gas and incorporates batteries through net demand rather than an offer tier, so it cannot represent those choices directly. [96] [55]

### The location of a setter is not the location of a binding border

**Exhibit 202. A local technology match and a local setter are separate tests**

| Priced region | Local weight | Match given local | Match given no local unit |
| --- | --- | --- | --- |
| NSW | 39.2% | 38.0% | 27.2% |
| QLD | 53.6% | 32.2% | 20.2% |
| VIC | 40.4% | 43.8% | 18.7% |
| SA | 32.2% | 43.0% | 9.6% |
| TAS | 63.7% | 95.6% | 12.7% |

*Evening setter weight, October 2021 to June 2026. The second and third percentages are technology-match rates within each location category. Non-local includes interconnector, generic and unregistered records where no local unit is identified. [97] [95]*

Only 39.2% of NSW evening weight was attached to a registered NSW unit. Within that local subset, 38.0% matched the assumed technology, against 27.2% elsewhere. Local plants can offer well away from the modelled fuel cost; a remote hydro plant can happen to match the technology predicted by a local ladder. The location flag alone therefore neither validates nor invalidates the ladder. [97]

![Exhibit 203. NSW import pools still earned when the NSW setter weight was entirely non-local](figures/exhibit-61.png)

*Exhibit 203. NSW import pools still earned when the NSW setter weight was entirely non-local. Annual shares, October 2021 to June 2026. The dashed line counts intervals with zero local NSW weight, the solid lines sum each directional pool’s recorded cash in those intervals. [93] [98]*

An identified remote unit indicates a price connection to at least one neighbour, not necessarily the same connection that earned the residue. In 2025, 59.5% of NSW intervals had no local setter weight. Victoria-to-NSW earned A$51.4 million of A$109.9 million in those intervals; Queensland-to-NSW earned 44.6% of its cash there. The zero-local screen is a registration test, not proof that every contributing record names a generator in another region. [93] [94]

### What setter evidence contributes to valuation

> [!TAKEAWAY] **Use the setter to qualify the analogue, not to price the trade**
>
> A battery or hydro setter flags a margin where stored-energy value can matter; it does not specify the level of either regional price. A swap needs their signed difference, a cap-cap spread their difference above strike, and a settlement residue auction unit also needs transfer in the paying intervals. Do not throw away a positive-cash interval solely because the destination setter was remote. [96] [93] [57] [5]

Mainland agreement ranged from 20.3% to 59.6% across region and block, weighted by reported contributions rather than by cash. This measures classification, not the error in a price estimate. Neither the simplified offer ladder nor NEMDE’s setter records reveal a battery’s state of charge, a hydro owner’s water valuation, or the counterfactual price absent its offer. [92] [95] [55]

## Appendix: Natural against observed flow: a signed test at the border

- On the Victoria-to-NSW route the cost ranking and mean flow agreed in 71.1% of day-blocks. Those blocks accounted for 93.8% of positive directional residue.
- A positive NSW cost premium of more than A$5 and up to A$50/MWh coincided with median flow of 297 MW towards NSW. The middle four fifths ranged from -166 to 689 MW.
- In the reverse pool, NSW to Victoria, 26.0% of positive cash accrued on counter-natural blocks. The same physical classification therefore carries different financial weight in each direction. [99] [100]

A local offer ladder gives each region a reference cost without interchange. Subtract the origin reference from the destination reference: a positive result favours imports to the named destination, while a negative result favours exports from it. The observed side of the comparison is mean signed transfer across the border, not a regional price spread or an interconnector limit. Both the costs and the flow refer to the same operating block. [55] [89]

> [!MECHANISM] **A balanced cost comparison can still have substantial flow**
>
> Within ±A$5/MWh the study assigns no natural direction. Outside this band the label is consistent if the signs of the cost difference and observed flow agree; a different sign is counter-natural. Reversing the route reverses both signs and leaves agreement unchanged. It does not preserve cash, because each direction has its own settlement pool. [55] [89] [5]

### How does signed transfer vary with the size of the cost difference?

![Exhibit 204. Larger positive NSW cost gaps tend to coincide with northbound flow, but the ranges overlap](figures/exhibit-62.png)

*Exhibit 204. Larger positive NSW cost gaps tend to coincide with northbound flow, but the ranges overlap. Complete Victoria and NSW day-blocks, October 2021 to June 2026. P10, median and P90 of signed block-mean flow; bins have unequal widths and equal visual spacing. [99]*

For the 1,083 blocks with NSW dearer by more than A$50 through A$250/MWh, median northbound flow was 557 MW. That was not an export capability: the middle four fifths ran from 10 to 912 MW. In the smaller positive-premium bin the lower decile was already southbound. The same sign of regional cost difference can coexist with different constraint sets, neighbouring trades and storage decisions. [99] [55]

**Exhibit 205. The same cost bins have different transfer implications on different paths**

| Cost gap (A$/MWh) | VIC to NSW: n / positive | QLD to NSW: n / positive | VIC to SA: n / positive |
| --- | --- | --- | --- |
| <−250 | 43 / 32.6% | 79 / 13.9% | 28 / 0.0% |
| −250 to <−50 | 256 / 25.0% | 325 / 37.2% | 502 / 5.0% |
| −50 to <−5 | 472 / 43.2% | 1,060 / 44.9% | 577 / 8.7% |
| −5 to +5 | 547 / 56.5% | 824 / 74.6% | 573 / 23.7% |
| >5 to 50 | 2,631 / 78.9% | 2,239 / 90.0% | 931 / 50.9% |
| >50 to 250 | 1,083 / 90.2% | 490 / 99.2% | 1,394 / 78.3% |
| >250 | 167 / 94.0% | 182 / 100.0% | 1,194 / 96.4% |

*Complete day-blocks, October 2021 to June 2026. Each cell gives count and percentage with positive mean flow towards the named destination. Reverse directions are not independent observations. [99]*

The balanced category is a cost convention and not a zero-flow prediction. Of 547 balanced Victoria-to-NSW blocks, 56.5% had positive mean flow towards NSW. Conversely, a strongly positive cost gap can reflect an arbitrary local scarcity-tier price rather than a proportionately strong transmission opportunity. Nothing in this ranking clears a network or imposes its operating limits. [99] [55]

### Why frequency and directional cash give different answers

![Exhibit 206. The reverse pools earn a different share on the same counter-natural blocks](figures/exhibit-63.png)

*Exhibit 206. The reverse pools earn a different share on the same counter-natural blocks. Mainland, October 2021 to June 2026. Block share weights each block once; cash share weights it by its positive five-minute directional residue. [100]*

On the Victoria-to-NSW pool the 953 counter-natural blocks carried 3.7% of cash. Seen from the NSW-to-Victoria pool, the same blocks carried 26.0%. Part of the asymmetry is built into the local cost comparison: NSW coal is fixed at A$80/MWh against A$50/MWh in Victoria. A ranking that often points towards NSW can agree with profitable northbound trade while missing profitable southbound intervals. [100] [79] [89]

**Exhibit 207. Does agreement still concentrate cash after separating 2022?**

| Direction | 2022: consistent blocks | 2022: consistent cash | Other: consistent blocks | Other: consistent cash |
| --- | --- | --- | --- | --- |
| VIC to NSW | 71.8% | 90.0% | 71.0% | 95.6% |
| NSW to VIC | 71.8% | 57.7% | 71.0% | 47.9% |
| QLD to NSW | 68.3% | 91.3% | 68.0% | 89.9% |
| NSW to QLD | 68.3% | 74.2% | 68.0% | 84.6% |
| VIC to SA | 71.9% | 96.3% | 72.1% | 96.9% |
| SA to VIC | 71.9% | 65.0% | 72.1% | 75.8% |

*Complete mainland blocks, October 2021 to June 2026. Consistent cash is a share of all cash in that direction and year sample, not just cash on active-flow days. [100]*

On the northbound Victorian pool the share of cash on consistent blocks was 90.0% in 2022 and 95.6% outside it. On the reverse pool, counter-natural cash represented 38.7% in 2022 against 24.2% otherwise. The stress year changes the magnitude but does not create the entire reverse-direction exposure. These are separate historical denominators, not two estimates of a fixed trading probability. [100]

### A counter-natural evening that still paid the southbound pool

The example is the middle positive-cash observation among 98 non-2022 evenings where the cost ranking pointed towards NSW and mean flow ran towards Victoria. On 02 August 2025, Victoria’s mean assumed marginal cost was A$117.64/MWh against A$131.76/MWh in NSW. The destination-minus-origin gap was -A$14.11/MWh, outside the balanced band. Even so, mean flow was 96 MW from NSW into Victoria. [101]

![Exhibit 208. Within a counter-natural evening, neither price separation nor signed flow was constant](figures/exhibit-64.png)

*Exhibit 208. Within a counter-natural evening, neither price separation nor signed flow was constant. NSW and Victorian prices and signed flow to Victoria, 02 August 2025. Negative MW is flow towards NSW. The download includes the cash in each interval. [102] [101]*

At 19:40 NEM time, the highest-cash interval, NSW cleared at A$166.83/MWh and Victoria at A$205.53/MWh. Flow towards Victoria was 276 MW, and the ledger credited A$914.94 to the southbound pool. The evening average spread was -A$1.77/MWh. Averaging prices first discards which intervals paid and how much volume moved then. [102] [101]

**Exhibit 209. One evening, three different units of account**

| Position or ledger | Calculation basis | Evening amount |
| --- | --- | --- |
| Directional pool | Sum of positive interval cash | A$4,671.35 |
| One SRA unit | 0.07692% of the pool | A$3.59 |
| Long 1 MW swap spread | Signed price difference × interval hours | -A$8.86 |
| Long 1 MW cap-cap | Signed excess difference × interval hours | A$0.00 |

*NSW to Victoria, 02 August 2025, 5 hours. A long spread receives the Victorian leg and pays NSW. Unit cash is before auction cost or fees. [101] [102] [5]*

The SRA unit earned A$3.59 while the fixed-MW swap spread returned -A$8.86 over the same evening. The cap-cap leg contributed A$0.00: it only compares the two price excesses, not the volume crossing the border. This is a deliberately conditional example, not the return of an unselected evening or the cost of putting on either hedge. [101] [102]

### Using a directional ranking without mistaking it for a hedge

> [!TAKEAWAY] **Keep three signs on the blotter**
>
> Record the sign of the assumed cost gap, the sign of actual flow and the sign of the traded price difference separately. The swap spread follows the third; the cap-cap spread follows the difference of the two excesses, which can be zero even with substantial transfer. The long SRA depends on the paying direction and interval cash. Selling the destination-minus-origin cap-cap receives the origin excess and pays the destination excess, not the other way round. [89] [57] [5] [101]

The natural sign uses the mean of hourly local stack costs, not the observed difference in regional prices or a secure physical transfer capability. A mean flow can conceal reversals within the block, and the extreme cost bins can include the nominal scarcity tier. Nothing here identifies an individual binding equation, actual fuel offer or counterfactual dispatch. The counts and the 2022 split describe the sample; neither is a forecast. [89] [55] [99]

## Appendix: What a regional state contributes to an SRA unit

- NSW reached the assumed scarcity tier on 6.9% of evenings. Those evenings earned 17.3% of all Queensland-to-NSW unit cash, against 4.2% from Victoria into the same market.
- On April to June evenings the largest Queensland contribution was gas at origin and scarcity in NSW: 52 evenings at A$997 per unit, or A$114 averaged over every evening, including other states.
- Queensland hydro against NSW gas earned A$1,775 per unit on average but only A$59 at the median. The mean describes accumulated cash, not a typical comparable evening. [103] [104]

A destination with little spare capacity can pay a high price without generating much residue on a particular import path. The origin may also be short, or power may be leaving rather than entering the destination when the price separates. To keep those possibilities visible, each evening gets two labels: the assumed marginal technology at the origin and the assumed marginal technology at the destination. Cash is then measured independently from settlement, not imputed from the difference between two assumed fuel costs. [105] [57] [5]

> [!MECHANISM] **Count occurrences before valuing the class**
>
> For Queensland gas against NSW scarcity, 52 of 455 April to June evenings fell in the class. Multiplying 11.4% by its conditional mean of A$997 gives A$114 per unit per calendar evening. Add that product across classes to recover the historical evening mean. The other classes are not zero-value days; they enter through their own products. [104]

### The same NSW state did not pay the two import routes equally

![Exhibit 210. Two import units face the same NSW evening](figures/exhibit-65.png)

*Exhibit 210. Two import units face the same NSW evening. A$ per unit per evening, all seasons, October 2021 to June 2026. Each pair uses identical dates; this is not pool cash. [103]*

On the identical 119 scarcity evenings, the cap band contributed A$723 per Queensland unit and A$141 per Victorian unit. Excluding the crisis year, total conditional cash was A$907 and A$160, respectively. The units have different proportions, origin prices and transfers. Neither the common demand centre nor the scarcity label fixes the difference between them. [103] [57]

### Which pairs accounted for the evening mean?

![Exhibit 211. Frequency changes the rank of the joint states](figures/exhibit-66.png)

*Exhibit 211. Frequency changes the rank of the joint states. April to June evenings. Three largest contributions per route; omitted classes remain in the denominator. All classes and both sample windows are downloadable. [104]*

The leading Victorian pair, brown coal → hydro, contributed A$13 per calendar evening, of which A$12 came from the energy band. Queensland hydro against NSW gas paid more per occurrence than the Queensland leader, but occurred on only 3.5% of evenings. Its contribution was therefore A$62, below the A$114 from Queensland gas against NSW scarcity. Ranking by the largest payment alone gives a different answer to the question of what supported the unit. [104]

![Exhibit 212. A class mean can lie beyond its ninetieth percentile](figures/exhibit-67.png)

*Exhibit 212. A class mean can lie beyond its ninetieth percentile. A$ per unit on observed class evenings, April to June. Percentiles describe the outcomes, not confidence intervals for the mean. [104]*

For the 16 hydro-against-gas evenings from Queensland, the tenth to ninetieth percentile ran from A$11 to A$730. A few larger observations are enough to put the arithmetic mean above the upper end of that range. The median describes an ordinary occurrence better, but replacing the mean with it in the attribution would discard real settlement receipts. Small classes can have a precise historical sum and still offer very little evidence about the next occurrence. [104]

![Exhibit 213. Similar calendar quarters contained very different scarcity evenings](figures/exhibit-68.png)

*Exhibit 213. Similar calendar quarters contained very different scarcity evenings. Sum of actual cap-band unit receipts on April to June evenings only. The rest of each quarter's receipts are excluded. [106]*

The Queensland evening cap band was not primarily a crisis-year result. 2024 and 2025 supplied 95.4% of its April to June total, compared with A$3,354 in 2022 and A$0 in 2026. For VICNSW the 2022 April to June evenings alone paid A$8,295 in that band. Excluding 2022 is a useful check, but it does not remove concentration in other years. [106]

### A representative day represents the physical class, not the payout

**Exhibit 214. Follow both import paths on the class-centre dates**

| Selected for | Evening | Route | Origin → NSW | Flow MW | Swap A$/MWh | Cap-cap A$/MWh | Cash A$/unit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | 23 Jun 2024 | VICNSW | gas → cap | 669 | 41.55 | 32.34 | A$50.34 |
| QLDNSW | 23 Jun 2024 | QLDNSW | gas → cap | 605 | 13.75 | 7.90 | A$47.56 |
| VICNSW | 24 Apr 2025 | VICNSW | brown coal → hydro | 68 | 4.69 | 0.00 | A$1.23 |
| VICNSW | 24 Apr 2025 | QLDNSW | gas → hydro | 47 | -4.68 | 0.00 | A$0.61 |

*Representative evening of the largest frequency-weighted class on each route. Flow is the block mean, positive into NSW. Cash is the sum of interval receipts for one unit. [107] [105]*

On 23 June 2024, the evening closest to the Queensland class centre earned A$47.56, against the class mean of A$997. The corresponding Victorian example on 24 April 2025 earned A$1.23, against A$126. The selection minimises distance to the class centre on standardised regional spare margins, gas costs and demand. It uses neither payout nor trade direction, so a large gap between the selected day and the cash average is informative, not a failed match. [107] [104]

### Reading the state across an SRA unit, a swap and a cap-cap spread

The swap spread is the difference between regional prices averaged over the same hours, whether or not the border carries power. The cap-cap spread isolates destination excess above A$300/MWh less origin excess above that strike. On the representative Queensland evening the swap spread was A$13.75/MWh; removing the A$7.90/MWh cap-cap component leaves A$5.86/MWh. That arithmetic is exact for the price spread. It is not a subtraction of two per-unit SRA cash amounts. [107] [57]

> [!TAKEAWAY] **Use the historical class for three different questions**
>
> For an SRA unit, retain incidence, conditional cash and the distribution on each path. For a swap spread, retain signed prices in every interval, including reverse spreads. For a unit hedged by selling the cap-cap spread, the hedge pays the destination excess and receives the origin excess: a destination spike with little import flow can cost more on the hedge than the unit earns. [105] [57] [5]

These are classifications of realised days, not measurements of the actual marginal offer or probabilities assigned before delivery. Block averaging can hide a flow reversal in the precise interval that set the payout. Neither a representative day nor the spread of historical outcomes establishes an auction valuation, a hedge ratio or a future frequency. [105] [107]

## Appendix: Who carries the exposure when an import path earns residue?

- NSW AGL had 2,385 MW available against 790 MW of estimated retail. After assumed swaps and caps its residual moved from 183 MW under low cover to -757 MW under full cover; neither endpoint is an observed trading position.
- Outside 2022, Victorian AGL generated 3.46 times its estimated retail load during cheap hours. NSW Snowy Hydro's corresponding ratio was -0.35, reflecting net consumption rather than generation in those hours.
- QLDNSW evening cap-band residue averaged A$251,042 for the shortest third of NSW positions and A$817 for the longest. These are whole-pool amounts; the longest third was still net short at -1,140 MW. [108] [109] [110]

A retailer owes its customers electricity at their contracted terms while buying load at the regional spot price. Generation in the same region can offset some of that price exposure, but capacity that could run is not necessarily energy that did run. The dispatch record gives available and cleared megawatts for each unit. It does not identify the customer book, swaps, caps, bilateral power purchases or SRA units belonging to its registered participant. [111] [76] [112]

> [!MECHANISM] **Build the residual in megawatts, not dollars**
>
> Start with available generation, subtract estimated retail, then subtract assumed coal-backed swaps and gas- or hydro-backed caps sold. For AGL in NSW the base case gives approximately 2,385 − 790 − 1,999 − 0 = -405 MW, before rounding. This is capacity left after assumed obligations, not spot P&L: a sold cap only pays out above its strike. [108] [111]

### How much of the position is observed?

Retail megawatts are estimated from each portfolio's small-customer share times 45% of regional demand. Where financial-year shares are unavailable the nearest published year is used; customer counts are not metered customer consumption. A retail-only book remains in the calculation: Alinta in Queensland had 0 MW of mean cleared generation against 259 MW of estimated demand. Dropping it because no local generator ran would understate the region's short exposure. [112] [108] [111]

![Exhibit 215. The sign of a regional book can change under alternative hedge assumptions](figures/exhibit-69.png)

*Exhibit 215. The sign of a regional book can change under alternative hedge assumptions. Hour-weighted NSW means, 2025Q3 to 2026Q2. Assumed swap / cap cover of eligible availability: low 60% / 60%; base 85% / 75%; full 100% / 100%. Negative is short. [108] [111]*

Raising assumed cover does not change either the plant or the load. For Snowy Hydro in NSW, the residual falls from 688 MW in the low case to -466 MW in the full case because hydro capacity is assigned to sold caps. Alinta in the same region stays at -68 MW: without an eligible local plant there is no assumed hedge to scale. The cases isolate this dependence on hedge assumptions; they are not probabilities, confidence bounds or evidence that a particular contract was sold. [108] [111]

### Cleared generation provides an independent physical comparison

![Exhibit 216. Who generated more than their estimated retail load when prices were low?](figures/exhibit-70.png)

*Exhibit 216. Who generated more than their estimated retail load when prices were low?. Mean MW in matched hours below A$50/MWh outside 2022, October 2021 to June 2026. Signed cleared dispatch includes charging and pumping. Selected contrasting books; all books are downloadable. [109] [113]*

During cheap hours outside 2022, AGL's Victorian units cleared 1,538 MW against estimated retail of 444 MW. Snowy Hydro in NSW cleared -125 MW net against 354 MW of estimated retail: pumping adds to the portfolio's physical purchase rather than covering customer load. A low ratio therefore need not indicate a failed hedge. It may describe a storage portfolio buying energy in cheap hours, a retailer with few local plants, or contracts outside this record. [109] [113]

**Exhibit 217. A pooled output ratio and a typical quarter answer different questions**

| Region | Portfolio | 2022 pooled | Other years pooled | Quarter P10 to P90 | Other years, cheap hours |
| --- | --- | --- | --- | --- | --- |
| NSW | AGL | 3.40 | 2.08 | 1.74 to 2.76 | 7,767 |
| NSW | Snowy Hydro | -0.45 | -0.35 | -0.69 to -0.08 | 7,767 |
| QLD | Alinta | 0.00 | 0.00 | 0.00 to 0.00 | 9,303 |
| QLD | Origin | 0.08 | 0.06 | 0.03 to 0.08 | 9,303 |
| VIC | AGL | 3.94 | 3.46 | 3.07 to 3.86 | 15,760 |
| VIC | EnergyAustralia | 3.25 | 3.00 | 2.64 to 3.36 | 15,760 |

*Cleared output divided by estimated retail load in hours below A$50/MWh. Pooled ratios use matched hours; percentile range is across quarterly ratios outside 2022. [109]*

Pooling the hours answers how much load the output covered in aggregate; each quarter's contribution depends on how many qualifying hours and megawatts of retail load it contained. Giving each quarter an equal place in the distribution instead puts the middle range for Victorian AGL at 3.07 to 3.86 times its retail estimate. Neither calculation identifies the bought or sold contracts. In particular, the gap between output and retail in cheap hours says little about dispatch during a destination price spike. [109]

### Participation in a binding equation has a direction

The northbound Victorian voltage-stability equation ranked first in the energy band: 33.2% of the direction's energy-band residue coincided with it setting the limit in the constraint window. AGL accounted for 12.7% of the equation's absolute generator weight, not that share of the money. The ranking counts directional residue when an equation sets the bound, not shadow rent; if the leader has no generator terms the study retains it and examines the next equation. On QLDNSW the leading frequency equation contained no generator terms but coincided with 24.4% of energy-band cash. [114]

![Exhibit 218. Absolute involvement conceals opposing effects on the same transfer bound](figures/exhibit-71.png)

*Exhibit 218. Absolute involvement conceals opposing effects on the same transfer bound. 2026-06 published northbound Victorian equation, signed sensitivity times registered unit MW, grouped by participant. Scale only: not actual dispatch, simultaneous feasible movements or a change in the reported limit. [115] [76] [114]*

Solving the equation for northbound flow gives a local slope equal to minus the unit coefficient divided by the interconnector coefficient. Holding all other terms fixed, an additional MW from Murray raises this particular bound by 0.473 MW, while an additional MW from the largest negatively weighted unit lowers it by 0.550 MW. AGL had both signs: 315 MW of positive nameplate-weighted involvement and -37 MW of negative involvement. Another equation can become limiting before either movement is realised; absolute weights alone say nothing about the sign of a dispatch change. [115] [114]

### Shorter destination books coincide with, but do not explain, scarcity

![Exhibit 219. Ranking evenings by the destination book also ranks cap-band receipts](figures/exhibit-72.png)

*Exhibit 219. Ranking evenings by the destination book also ranks cap-band receipts. Whole directional pools, not unit cash, October 2021 to June 2026. Within-season ranks are pooled across years. Both NSW import routes share the same NSW rankings. [110]*

The shortest NSW third averaged -1,999 MW, compared with -1,140 MW for the longest. QLDNSW cap-band separation occurred in 10.4% of the intervals in the short group but 0.07% in the long group. A different composition matters in SA: 36.7% of short evenings came from 2022, whereas 79.8% of long evenings came from 2024 onward. Ranking within season controls for the calendar quarter, not for changing plant ownership, availability, demand or year. [110] [111]

**Exhibit 220. A rank based only on NSW demand also separates QLDNSW evening receipts**

| Sample | Demand third | Evenings | Mean demand MW | Mean cap-band pool A$ |
| --- | --- | --- | --- | --- |
| 2022 | Lower | 122 | 8,066 | A$310 |
| 2022 | Middle | 120 | 8,851 | A$4,470 |
| 2022 | Upper | 123 | 9,839 | A$58,318 |
| Outside 2022 | Lower | 456 | 7,990 | A$2,420 |
| Outside 2022 | Middle | 454 | 8,821 | A$130,743 |
| Outside 2022 | Upper | 458 | 10,146 | A$303,629 |

*Independent demand thirds within calendar quarter of year, calculated separately in each sample. These are not the same memberships as the position thirds. Total directional cap-band A$ per evening. [116]*

Retail load enters the residual with a minus sign, so a high-demand evening makes an unchanged generation and contract book look shorter. Outside 2022, sorting on demand alone puts average QLDNSW cap-band pool cash at A$303,629 in the highest third and A$2,420 in the lowest. This alternative sort is not an estimate of the effect of the book after controlling for demand. It demonstrates why the position gradient cannot by itself distinguish a commercial decision from common exposure to system conditions. [116] [111]

### Match the hedge to the obligation, not to the portfolio name

> [!TAKEAWAY] **Separate regional price risk from transfer risk**
>
> A retail short in NSW is exposed to the NSW price. A swap spread buys a regional price difference for contracted megawatts, not the NSW price alone. An import SRA unit pays for a share of positive directional residue and can earn little precisely when imports are constrained. Selling the destination-minus-origin cap-cap leg against the unit pays destination excess and receives origin excess: the retail position and the sold destination cap can both require cash in the same event. [5] [110] [57]

No disclosed portfolio holdings link these calculated positions to a specific auction, cap trade, swap trade or dispatch decision. The participant registry is not ultimate equity ownership; registered MW need not be available, and available MW need not clear. The constraint overlap identifies an exposure worth examining, not control of the dispatch solution, evidence of strategic behaviour or a realised hedge return. [76] [111] [114]

## Appendix: From a view on NSW evenings to a quarter and a hedge

Start with a view that specifies what changes and what stays put. Suppose NSW has more evenings when the assumed stack reaches gas or the cap tier. Keep the seasonal day count, other blocks and each class’s conditional settlement unchanged. Within the evening block increase the frequency of the selected classes and reduce the others in proportion. This describes a different mix of observed days; it is not a dispatch simulation of building or retiring a plant. [117]

> [!MECHANISM] **Reweight days, not megawatt-hours of already averaged spread**
>
> For each block, multiply each class’s share of days by its mean dollars per unit per block. Sum over classes and blocks, then multiply by delivery days. Do not multiply by block hours again: the unit cash already contains its five-minute energy. For a swap or cap, instead average the per-MWh settlement using the delivery hours in each block. [117] [118]

In April–June, increasing the frequency by half moves the NSW gas-or-cap evening share from 45.7% to 68.6%, not up by fifty percentage points. The QLDNSW quarter moves from A$44,067 to A$54,748 per unit; A$10,205 of the change is cash earned during cap-band intervals. The same NSW view moves VICNSW from A$29,245 to A$29,742. The contracts share an importing region; they do not share a distribution of conditional transfers. [119]

![Exhibit 221. A midday renewable state is not a substitute for an evening scarcity state](figures/exhibit-73.png)

*Exhibit 221. A midday renewable state is not a substitute for an evening scarcity state. April–June. The remaining probability in the affected block funds each increase. A zero initial share stays zero. Download includes both bands for every season. [119]*

The slope is the probability transferred times the difference between the target classes’ mean payoff and that of the classes they displace. It can be small even for a large change in probability. A renewable-marginal midday in NSW also differs from a renewable-marginal midday in Victoria: changing the origin rather than the destination can reverse the expected price difference. The calculation neither prices a new generator nor allows an unprecedented class to appear. [119]

**Exhibit 222. The same evening view translated into the other two instruments**

| Route | Base: historical → shifted | Clipped: historical → shifted | Cap-cap: historical → shifted |
| --- | --- | --- | --- |
| QLDNSW | 22.13 → 28.41 | 12.84 → 13.48 | 9.29 → 14.92 |
| VICNSW | 42.74 → 50.45 | 21.39 → 21.39 | 21.35 → 29.06 |

*Mean A$/MWh, NSW minus origin, April–June. Amounts are expected spot settlement under the stated mix, not observed futures quotes. [118]*

The historical frequencies reproduce the seasonal cash means to within 0.27%; the small discrepancy is in July–September, where incomplete dispatch coverage reduces matched days. That reconciliation verifies the units and weighting, not an ability to predict the mix. The same realised class values enter both sides. [118] [78]

![Exhibit 223. Two April–June quarters supplied most of the Queensland pool’s cap-band cash](figures/exhibit-74.png)

*Exhibit 223. Two April–June quarters supplied most of the Queensland pool’s cap-band cash. All five April–June deliveries in the panel. These are gross unit settlements, not class-weighted projections. [65]*

2024Q2 and 2025Q2 contributed 87.0% of that cash. A large sample of five-minute prices has not supplied a large sample of independent April–June scarcity episodes. To test whether one quarter sets the result, omit it, rebuild both the state frequencies and conditional means, and repeat the same tilt. [65] [120]

![Exhibit 224. Leaving one delivery out changes the size of the same view](figures/exhibit-75.png)

*Exhibit 224. Leaving one delivery out changes the size of the same view. Both the historical mix and class values are recalculated. A sensitivity to sample membership, not a confidence interval. [120]*

The Queensland uplift ranges from A$5,940 to A$13,221 per unit across those omissions. That is a range for the change from each reduced sample’s own baseline, not the range of future payouts. A quarter-ahead analyst can disagree separately with the frequency assumption and with the payoff attached to an assumed gas evening. [120]

### A hedge in MW per unit, not dollars per megawatt-hour

Hold one SRA unit and sell 0.25 MW of destination cap minus origin cap. The short spread pays the destination excess and receives the origin excess. Multiply the quarterly average cap difference by actual delivery hours and by 0.25 before subtracting it from unit cash. This is a fixed illustration, not a fitted or recommended hedge size. The same position is deliberately used across routes so different errors cannot be attributed to different sizing. [121]

![Exhibit 225. A short cap spread offsets some quarters and pays alongside the unit in others](figures/exhibit-76.png)

*Exhibit 225. A short cap spread offsets some quarters and pays alongside the unit in others. 0.25 MW sold per unit. All six mainland books, including whole-unit settlements, are downloadable. Premiums and costs excluded. [121]*

In April–June 2022, Queensland’s cap exceeded NSW’s on average: NSW less Queensland was -A$30.34/MWh. The sold spread therefore received A$16,565 per unit over 2,184 delivery hours, alongside A$14,767 of cap-band SRA cash. Both legs can pay because one is signed across every hour and the other is one-sided and tied to flow. This favourable outcome is basis risk too: a change in which region is scarce can reverse the offset. [121]

**Exhibit 226. Read the short spread in each price state**

| Price state | Intervals | Cap-band cash | Settlement on the short cap spread |
| --- | --- | --- | --- |
| NSW only | 18.7% | 76.12% | Pays NSW excess, even at zero flow |
| Both regions | 51.6% | 23.86% | Receives origin price less destination price; either sign |
| Queensland only | 29.8% | 0.02% | Receives Queensland excess |

*Queensland to NSW. Frequency and cash shares are conditional on at least one region above strike. [66]*

> [!TAKEAWAY] **What to compare at the trade date**
>
> For a given delivery quarter, mark the clipped forward spread as the quoted base difference less the quoted cap difference. Compare that with the scenario’s clipped settlement on the same MW and hours. Separately compare the gross SRA scenario with the tranche purchase price, and add the premium received or paid on the cap overlay. Execution spreads, financing, fees and collateral belong in the comparison. Without dated base and cap quotes the book above measures a historical settlement exposure, not a relative-value signal. [122] [56]

## Appendix: When the physical interconnector and the settlement right change

- Pre-regulation Basslink had two different earning hours. Notional value into Victoria peaked at 17:00 NEM time (A$39.77 per unit-hour); into Tasmania it peaked at 12:00 (A$33.45). Neither series was payable to an SRA holder.
- In 2022, 67.4% of notional Tasmania-to-Victoria cash fell in the cap band, against 12.0% in the reverse direction. Positive directional cash need not follow the sign of the average spread.
- Holding the old dispatch fixed, the loop calculation reduced the VICNSW pool from A$730.9m to A$556.0m over 19 quarters. The largest adjustment, A$164.7m, reallocated pass-through trade; this was not a settled loss. [123] [124] [125]

A physical transfer, a settlement surplus and a tradable claim are different records. Basslink has metered transfers and regional prices before July 2026, but the two regulated directional SRA categories had no delivery entitlement over those historical quarters. Project EnergyConnect presents a different break: physical commissioning on the NSW to South Australia path and a change in how the southern loop's surplus is allocated. Neither event changes what was actually paid under the rules in force in the earlier sample. [126] [127] [128]

> [!MECHANISM] **Reconstruct an interval, then ask whether anyone owned the claim**
>
> For the pre-regulation Basslink calculation, value metered energy at the two regional prices with dated loss shares and marginal losses. Assign positive residue to the direction of actual flow; a negative amount makes no contribution to this positive-only comparison. Divide the accumulated notional pool by 500 illustrative units. A transfer at a quoted spread is neither that loss-adjusted pool nor evidence that a unit existed for delivery. [57] [55] [126] [5]

### Basslink reversed the time of day at which value was earned

![Exhibit 227. The midday peak into Tasmania and evening peak into Victoria occurred on the same cable](figures/exhibit-77.png)

*Exhibit 227. The midday peak into Tasmania and evening peak into Victoria occurred on the same cable. Notional A$ for one unit in each clock hour averaged over 1,734 days, including hours with no receipt, October 2021 to June 2026. [123]*

At the hour of the southbound peak, mean transfer towards Tasmania was 262 MW. At the northbound peak, mean transfer towards Victoria was only 7 MW, yet that hour earned A$39.77 per notional unit. Mean signed flow nets imports against exports across dates, whereas the northbound ledger retains only positive northbound receipts. A few strongly separated intervals can therefore matter more for cash than many hours of moderate flow. [123]

![Exhibit 228. What the northbound notional evening peak was made of](figures/exhibit-78.png)

*Exhibit 228. What the northbound notional evening peak was made of. A$ per notional unit per clock hour, October 2021 to June 2026. Cap band means either endpoint exceeded A$300/MWh in that interval, not an incremental cap payout. [123] [57]*

At 17:00, intervals above the strike at either endpoint contributed A$25.19 of the A$39.77 northbound notional mean. The balance was positive residue from intervals in the energy band. This difference matters for hedging: a band records the entire receipt in the interval, whereas a cap contract settles only the excess of its own regional price above the strike. Even perfect knowledge of which hours paid would not make these interchangeable. [123] [57]

![Exhibit 229. Year and direction change how much notional cash came from scarcity](figures/exhibit-79.png)

*Exhibit 229. Year and direction change how much notional cash came from scarcity. Mean per sampled quarter within each year, October 2021 to June 2026; first and last years are partial. These bars do not include regulated settlement. [124]*

In 2022 the northbound notional unit earned A$7,041 in ordinary-price intervals plus A$14,577 in cap-band intervals per quarter, or A$21,618 in total. The southbound notional unit earned A$30,691, mostly outside the cap band. Excluding that year, the northbound cap share was 36.9% when weighted by notional receipts rather than by year. It is unsafe to take either the crisis-year mix or the final partial year's average as representative of a complete trading history. [124]

### What the first regulated quarter actually paid

**Exhibit 230. A separate delivery quarter supplies settled evidence for Basslink**

| Quarter | Regulated category | Settled intervals | Gross settled pool | Unit share | Gross settled A$/unit |
| --- | --- | --- | --- | --- | --- |
| 2026Q3 | TASVIC | 26,496 | A$1,899,931 | 0.200% | A$3,799.86 |
| 2026Q3 | VICTAS | 26,496 | A$1,355,539 | 0.200% | A$2,711.08 |

*Gross positive pool divided using each dated entitlement; notional history is excluded, and no auction acquisition costs or fees are deducted. [129] [126]*

In 2026Q3 the regulated northbound pool was A$1,899,930.66. Applying the actual unit proportion of 0.200% yields A$3,799.86 per unit. This is gross settled cash, not a reconstructed price-times-flow proxy or a trading return. The entitlement happens to match the notional scaling in the earlier calculation; it does not turn the earlier values into a history of distributions. [129] [126] [124]

### EnergyConnect commissioning changed the physical comparison

![Exhibit 231. Westbound midday and eastbound evening flow during commissioning](figures/exhibit-80.png)

*Exhibit 231. Westbound midday and eastbound evening flow during commissioning. Half-hour medians, 2026-10-01 to 2026-11-22. The windows have unequal lengths; the cutover observation is not a typical week. [130] [127]*

During 18 testing days from 2026-11-05 to 2026-11-22, median transfer was 232 MW westbound at midday but 80 MW eastbound in the evening. Eastbound flow occurred in 12.2% of midday observations and 55.6% of evening observations. Median SA less NSW price was -A$71.89/MWh at midday, so the two midday medians cannot simply be multiplied into an observed cashflow. The change in release stage coincides with different weather and dispatch; it is not an isolated capacity experiment. [130] [64]

Project EnergyConnect introduced a direct path alongside the route through Victoria. AEMO distinguished the October dispatch representation from the November loop settlement start; a later physical testing window is not the rule commencement date. A megawatt entering Victoria from SA and leaving Victoria for NSW is a trade between the net exporter and net importer to the extent that Victoria passes it through. Physical flow past Victoria does not, by itself, identify the SRA category that benefits under loop settlement. [127] [128] [130]

### Changing the allocation while holding the dispatch record fixed

The loop calculation starts with signed residue on the arms, not with a list of independently payable positive arms. If the loop has no positive net surplus there is nothing to distribute to its unit holders. If it does, net regional exports and imports determine provisional directional allocations, with losses reconciled and negative provisional allocations netted against positive amounts. The adjustment changes who receives the pool without requiring a change to either regional reference price. [128] [127]

![Exhibit 232. The same dispatch record produces a different allocation by direction](figures/exhibit-81.png)

*Exhibit 232. The same dispatch record produces a different allocation by direction. Historical 19-quarter comparison, October 2021 to June 2026. Main study period predates loop settlement; direct EnergyConnect transfer is held at zero. The loop bars are calculated, not settled. [125] [128] [56]*

On VICNSW the fixed-dispatch change was -23.9% cumulatively, with individual-quarter changes from -34.6% to -11.4%. Negative-arm netting accounted for A$9.1m of the reduction, pass-through reallocation for A$164.7m, and secondary netting for A$1.1m. The new SA-to-NSW category received a calculated A$217.5m even with no direct physical transfer on EnergyConnect. Net trade can run between those regions via Victoria, which is precisely what a directional arm ledger misses. [125] [128]

Repeating the observed commissioning weeks is a different calculation again. The archived stress case used 18 days and 12 overlapping blocks of 7 days; its VICNSW result was A$7,699 per unit with a tenth-to-ninetieth percentile range of A$6,899 to A$8,549. It uses observed commissioning prices and metered dispatch proxies under loop allocation, not a complete settled loop quarter. Repeating a short sample can compress the range; it supplies neither the probability of that commissioning regime nor evidence of its long-run yield. [131] [130]

### Keep the price hedge separate from the delivery regime

> [!TAKEAWAY] **Match a cash claim to its settlement rules before comparing it with a spread**
>
> For a swap spread, removing destination excess above A$300/MWh less origin excess leaves a clipped regional spread on the same hours. For an SRA unit the positive directional allocation, dated entitlement and transfer all matter. Selling the cap-cap spread pays the destination excess and receives the origin excess; it cannot reverse a reallocation of surplus to another loop category. Keep pre-regulation Basslink notionals, regulated distributions and fixed-dispatch loop comparisons on separate lines. [57] [129] [128]

The Basslink reconstruction does not identify merchant revenue or a pre-regulation holder return. The loop comparison cannot identify how bids, regional prices, losses or dispatch would have changed with a live parallel path. A settled post-change quarter and the appropriate auction cost are needed before interpreting a computed distribution as an investment return; neither an hourly price shape nor a commissioning stress replaces those records. [126] [125] [131]

## Appendix: What was measured, what was assumed and how to reproduce it

The core sample covers 01 October 2021 to 30 June 2026. The settlement identity checks span 152 direction-quarters. Their largest absolute band-sum error is A$7.5e-09; the largest error in the price decomposition is A$1.8e-12/MWh at the source precision. An accounting identity is necessary before interpreting a sensitivity. It does not test whether coal set the price, a historical frequency will recur or a hedge can be executed. [57] [55]

**Exhibit 233. Keep the unit of observation with the claim**

| Layer | What enters | What does not follow |
| --- | --- | --- |
| Settlement interval | Regional spot, signed border flow, positive directional pool; merchant Basslink is separately notional. | A price difference need not imply a binding equation or an auction payment. |
| Hourly supply | Available and cleared MW in the non-intervention pricing run, dated unit registry and participant. | Availability is not an energy offer, a private hedge or a secure transfer limit. |
| Day and clock block | Midday 10:00–15:00; evening 16:00–21:00; remaining hours grouped together. | The modal technology can hide an expensive five-minute interval in an otherwise ordinary block. |
| Quarter | Dated unit proportions for traded directions; price legs weighted by delivery hours. | A tranche is not a new physical outcome for the same delivery quarter. |
| Beyond the window | Separate October and November commissioning observations. | A historical southern unit cannot be carried unchanged into a new settlement regime. |

*Market calculations use fixed UTC+10 and the beginning of each five-minute interval for calendar assignment. An interval ending at midnight belongs to the preceding trading day in these calculations. [55] [5] [130]*

**Exhibit 234. Inputs to the stylised supply and portfolio comparisons**

| Assumption | Calculation | Where it matters |
| --- | --- | --- |
| Black and brown coal | NSW A$80/MWh, QLD A$70/MWh, VIC A$50/MWh; 50% of available coal placed A$1 below renewables. | A cost ranking across coal regions is partly built into the comparison. |
| Gas and hydro | Hub price × 10 GJ/MWh; evening hydro 0.9 × regional gas cost, otherwise coal reference plus A$10/MWh. | Hub basis is observed; heat rate, transport and the water value at a particular station are not. |
| Wind, solar and batteries | Wind and solar at minus the quarter-end certificate spot. Battery net discharge reduces residual demand; there is no battery offer tier. | A negative renewable offer is economic in this illustration. Storage can still set the observed market price. |
| Coverage | low: 60% coal, 60% peakers; base: 85% coal, 75% peakers; full: 100% coal, 100% peakers. Retail load proxy: customer share × regional demand × 0.45. | Only the covered part of gas and hydro is placed below the cap tier at assumed cost. This is a scenario, not revealed willingness to bid. |
| Price bands | Either price strictly above A$300/MWh defines a cap-band interval. At the strike the excess is zero; no lower price floor. | Cash during such an interval is not the upper-leg payoff on a flat swap. |

*These are declared sensitivities. They do not reveal contract books or actual dispatch offers. [74] [111] [79] [55]*

**Exhibit 235. How closely reconstructed demand matched the comparison panel**

| Region | Months | Mean bias (MW) | Mean absolute error (MW) | Mean monthly error (%) |
| --- | --- | --- | --- | --- |
| NSW | 34 | 33.0 | 33.6 | 0.46 |
| QLD | 34 | 8.6 | 9.0 | 0.15 |
| SA | 34 | 6.4 | 6.4 | 0.52 |
| TAS | 34 | 1.6 | 1.6 | 0.15 |
| VIC | 34 | 45.5 | 45.6 | 0.98 |

*Equal-weighted averages of available region-month checks, not a full-window test or an evaluation of price. [78]*

The dispatch records flag 20 missing hours in 2025-09, left unfilled. The directional ledger has 1,734 dates; the paired state panel has 1,733. For that reason comparisons requiring both regions’ stacks use their own matched denominator, not the larger settlement panel. Good demand reconstruction does not imply that a stylised fuel stack can reproduce NEMDE’s marginal offer. [73] [78]

### Evidence that would change the interpretation

- For price setting and flow: join dated energy offers, storage levels and binding-equation coefficients to distinguish an expensive offer from missing deliverable MW. Aggregate by interval before attributing a pool.
- For portfolios: obtain actual retail load and dated contract disclosures. Check whether the ranking survives conditioning on demand and year before drawing any behavioural conclusion.
- For quarter values: use longer matched history and dated auction-time information for state frequency, not the final observed demand, weather and availability. Keep commissioning regimes separate.
- For a trade: match an auction tranche and delivery hours to dated, executable base and cap quotes. Include contract multipliers, credit, fees and variation margin. Gross spot settlement alone does not identify a premium. [122] [90]

### Reproduction from cached inputs

Restore both release archives at the repository root using the data inventory. With the cached panels and evidence in place, only the last two commands below are needed to publish the report again. The earlier commands are for reconstruction; they are not part of a presentation-only change. The source register records the original archive locations, retrieval times and SHA-256 values, including the gas, coal and certificate sources. The report manifest covers the report, source modules, input panels and downloadable evidence. [132] [73] [133]

```text
python -m nemic.attribution registry
python -m nemic.attribution dispatch
python -m nemic.attribution setters
python -m nemic.attribution context
python -m nemic.attribution analysis
python -m nemic.attribution corridors --step all
python -m nemic.attribution report
python -m nemic.attribution package --no-zip
python -m nemic.attribution verify
```

## Sources and downloadable evidence

[1] [AEMO, Interconnector Capabilities, 2024](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/2024/interconnector-capabilities.pdf)

[2] [Frozen corridor protocol, populations and inference gates](../../execution/congestion_attribution_v1/CORRIDOR_PROTOCOL.md)

[3] [AEMO, Project EnergyConnect stage 1 and Heywood capacity release, final test program](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/project-energyconnect-stage-1-and-hic-capacity-release/pec-stage-1-and-hic---final-test-program.pdf)

[4] [Definitions of physical transfers and directional pools](../../GLOSSARY.md)

[5] [AEMO, Guide to settlements residue auction](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/guide-to-settlements-residue-auction)

[6] [Reconciliation against the archival ledger](evidence/corridor_pool_reconciliation.csv)

[7] [Monthly binding and interval coverage](evidence/corridor_coverage.csv)

[8] [AER, Electricity prices above A$5,000/MWh, April to June 2025, pp. 5–8 and Tables 1–3](https://www.aer.gov.au/publications/reports/performance/prices-above-5000mwh-april-june-2025)

[9] [Dated source review, search terms and limits of the public chronology](../../execution/congestion_attribution_v1/CORRIDOR_SOURCE_REVIEW.md)

[10] [Frozen primary tests, uncertainty and replication decisions](evidence/corridor_primary.csv)

[11] [Matched dispatch, flow, price and cash diagnostics](evidence/corridor_pathways.csv)

[12] [Matching balance and overlap](evidence/corridor_balance.csv)

[13] [Falsification and sensitivity results](evidence/corridor_falsification.csv)

[14] [Secondary mechanism diagnostics](evidence/corridor_secondary.csv)

[15] [Flow states by asset, direction, season and operating block](evidence/corridor_physical_states.csv)

[16] [Pressure and headroom bins, hours and eligible starts](evidence/corridor_surface.csv)

[17] [Thirty-minute signed headroom components](evidence/corridor_flow_causes.csv)

[18] [Onset, persistence and observed releases](evidence/corridor_spell_timing.csv)

[19] [Release at like elapsed duration under different preceding pressure](evidence/corridor_persistence_pressure.csv)

[20] [Case selection and nonbinding analogues](evidence/corridor_cases.csv)

[21] [Five-minute case and comparison traces](evidence/corridor_case_trace.csv)

[22] [Supplementary products, retrieval clocks and coverage](evidence/corridor_supplement_sources.csv)

[23] [Native cleared MW of named endpoint price-setting units](evidence/corridor_case_plants.csv)

[24] [Paired case eligibility and disposition](evidence/corridor_case_pairs.csv)

[25] [Five-minute unit contributions and unresolved balance in eligible cases](evidence/corridor_case_unit_terms.csv)

[26] [Eligible and excluded onsets for local-unit allocation](evidence/corridor_equation_allocation_coverage.csv)

[27] [Selected actual offers, effective times and observed endpoint setters](evidence/corridor_offer_cases.csv)

[28] [Daily observed accumulation and coverage](evidence/corridor_cash_daily.csv)

[29] [AEMO, NEM Constraint Report 2015, Terranora boundary](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/historical/the-nem-constraint-report-2015.pdf)

[30] [AEMO, Heywood under-frequency load shedding constraints fact sheet, 2020](https://www.aemo.com.au/-/media/files/initiatives/der/2020/heywood-ufls-constraints-fact-sheet.pdf)

[31] [AEMO, Technical review of the NEM frequency control landscape, 2025](https://www.aemo.com.au/-/media/files/initiatives/engineering-framework/2025/technical-review-of-the-nem-frequency-control-landscape.pdf)

[32] [AER, Basslink determination 2025–30, final conversion decision](https://www.aer.gov.au/industry/registers/determinations/basslink-determination-2025-30/final-decision-basslink-conversion)

[33] [First regulated Basslink quarter](evidence/corridor_basslink_regulated_quarter.csv)

[34] [Commissioning stages at matched clock blocks](evidence/corridor_pec_stage_blocks.csv)

[35] [ElectraNet, first stage of electricity interconnector turned on, 11 April 2025](https://electranet.com.au/news/first-stage-of-critical-electricity-interconnector-turned-on/)

[36] [Daily commissioning metering, prices and coverage](evidence/corridor_pec_daily_blocks.csv)

[37] [Exhaustive physical-state cash partition](evidence/corridor_pool_state_quarterly.csv)

[38] [Frequency and cash divergence by border](evidence/corridor_episode_cash_divergence.csv)

[39] [Highest observed complete cash episodes](evidence/corridor_highest_cash_episodes.csv)

[40] [Quarter balances and asset offsets](evidence/corridor_pool_quarterly.csv)

[41] [Concentration on complete delivery days](evidence/corridor_cash_day_concentration.csv)

[42] [Price-band accounting, 2022 and excluding 2022](evidence/corridor_price_band_eras.csv)

[43] [Volume, losses and two-leg tracking by quarter](evidence/corridor_cash_tracking.csv)

[44] [Directional monthly cash, binding hours and energy](evidence/corridor_pool_monthly.csv)

[45] [Signed asset contributions by quarter](evidence/corridor_asset_cash_quarterly.csv)

[46] [Concentration on independent onset days](evidence/corridor_episode_day_concentration.csv)

[47] [Deterministic discovery anomaly days](evidence/corridor_discovery_days.csv)

[48] [Five-minute traces of the discovery anomalies](evidence/corridor_discovery_trace.csv)

[49] [Discovery leads, sources, tests and outcomes](evidence/corridor_discovery_register.csv)

[50] [Mechanism coverage and reasons for withholding claims](evidence/corridor_suppression.csv)

[51] [Native dispatch source register](evidence/corridor_sources.csv)

[52] [Native source and intermediate provenance](evidence/corridor_provenance.csv)

[53] [Discovery exposure thresholds](evidence/corridor_thresholds.csv)

[54] [Released evidence paths and checksums](evidence/corridor_evidence_hashes.csv)

[55] [Congestion attribution v1 study specification](../../execution/congestion_attribution_v1/SPEC.md)

[56] [Interregional valuation research v3, report and evidence](../interregional_valuation_research_v3/README.md)

[57] [Residue bands by direction, quarter and band, with reconciliation checks](evidence/residue_bands_quarterly.csv)

[58] [Quarterly bridge from a signed average to positive directional pool cash](evidence/report_flow_price_bridge.csv)

[59] [Transfer distribution by destination spread bucket](evidence/report_flow_price_buckets.csv)

[60] [Illustrative lossless five-minute settlement payoffs](evidence/report_payoff_geometry.csv)

[61] [Earlier published figures recomputed on this panel, with flagged differences](evidence/prior_findings_check.csv)

[62] [Held-out quarterly cap hedge residuals](../congestion_drivers/evidence/quarter_ahead_hedges.csv)

[63] [Block-model auction benchmark scores](../congestion_drivers/evidence/quarter_benchmark_scores.csv)

[64] [The conditions behind congestion, congestion-drivers report, December 2026](../congestion_drivers/report.md)

[65] [Quarterly unit cash and spread legs by direction](evidence/report_cap_quarterly.csv)

[66] [Band decomposition by direction and period](evidence/report_band_decomposition.csv)

[67] [Dispatch replay cases and gate results](../congestion_drivers/evidence/replay_catalog.json)

[68] [Concentration of interval cash within each direction and period](evidence/report_interval_concentration.csv)

[69] [Monthly and hourly cash, hours and separation counts](evidence/report_cash_clock.csv)

[70] [Sequential quarter-to-quarter cash bridge by band](evidence/report_cash_change.csv)

[71] [Regional fuel balances for 2022 and the last four quarters](evidence/report_ch04_blocks.csv)

[72] [Below-strike margin bins, evening counts and observed price exceedances](evidence/report_ch04_margin.csv)

[73] [AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256](evidence/report_source_archives.csv)

[74] [Regional stack states by quarter, block and hedge case](evidence/stack_states_quarterly.csv)

[75] [NSW hourly fuel availability and signed output by clock hour](evidence/report_ch04_clock.csv)

[76] [Dated DUID registry with portfolio and fuel](evidence/unit_registry.csv)

[77] [NSW evening demand and margin calculation on the first day of the recent window](evidence/report_ch04_evening.csv)

[78] [Operational demand reconstruction against the drivers panel](evidence/demand_reconstruction.csv)

[79] [Regional offer costs used by the assumed stack, by year](evidence/report_marginal_costs.csv)

[80] [Matched daily regional hub basis to Victoria](evidence/report_ch05_basis.csv)

[81] [Quarterly certificate and assumed offer floors](evidence/report_ch05_floors.csv)

[82] [Daily STTM and DWGM gas prices](evidence/context/gas_daily.csv)

[83] [Newcastle coal export price and the AUD exchange rate](evidence/context/coal_newc_monthly.csv)

[84] [LGC quarter-end spot prices reported by the Clean Energy Regulator](evidence/context/lgc_quarterly.csv)

[85] [Worked NSW evening: ranked offer tiers, megawatts and cumulative supply](evidence/report_ch05_ladder.csv)

[86] [Daily gas-derived offer distributions by hub and month](evidence/report_ch05_gas_months.csv)

[87] [Monthly Newcastle coal in US and Australian dollars](evidence/report_ch05_coal.csv)

[88] [Dated coal, gas, closure and market events](evidence/context/policy_events.csv)

[89] [Natural against observed flow by direction, joint class and relation](evidence/natural_flow_summary.csv)

[90] [Offer data plan and decision gate](../../execution/congestion_attribution_v1/BID_DATA_PLAN.md)

[91] [Battery share of energy-price setter weight under two market conventions](evidence/report_ch06_storage.csv)

[92] [Setter agreement before and after the coal minimum-load tier](evidence/report_setter_agreement.csv)

[93] [Destination-local weight and recorded cash on the two NSW import routes](evidence/report_ch06_remote.csv)

[94] [AEMO, NEMDE market data and daily energy price-setter files](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/)

[95] [Assumed against observed marginal technology by region and block](evidence/setter_confusion.csv)

[96] [Observed fuel and location within each assumed technology and operating block](evidence/report_ch06_mix.csv)

[97] [Local and non-local setter weight and same-technology agreement](evidence/report_ch06_location.csv)

[98] [Residue earned in intervals whose destination setter weight was entirely remote, by direction and year](evidence/remote_setter_residue.csv)

[99] [Signed cost-gap bins and flow quantiles on matched mainland day-blocks](evidence/report_ch07_gaps.csv)

[100] [Day-block frequencies and positive directional cash by sign and year sample](evidence/report_ch07_relations.csv)

[101] [NSW-to-Victoria worked evening, local assumed costs, flow and hedge legs](evidence/report_ch07_case.csv)

[102] [Worked evening: signed five-minute flow, regional prices and positive pool cash](evidence/report_ch07_intervals.csv)

[103] [Day-block values by destination marginal technology](evidence/report_dest_state_values.csv)

[104] [April to June evening class frequencies, conditional cash, quantiles and contributions](evidence/report_ch08_classes.csv)

[105] [Day-block values by direction, season, block and joint class](evidence/state_values.csv)

[106] [NSW import unit cash by band on April to June evenings, by year](evidence/report_ch08_years.csv)

[107] [Paired results on representative evenings for the leading classes](evidence/report_ch08_days.csv)

[108] [Portfolio positions summarised for 2022 and the last four quarters](evidence/report_position_summary.csv)

[109] [Cleared output, estimated retail and quarter-level cover distribution in low-price hours](evidence/report_ch09_cheap.csv)

[110] [Destination gentailer position against flow and residue](evidence/portfolio_flow_relation.csv)

[111] [Portfolio positions by region, quarter and block](evidence/portfolio_positions.csv)

[112] [Retail small-customer shares by portfolio, region and year](evidence/retail_shares.csv)

[113] [Revealed cover by portfolio, region and quarter](evidence/revealed_cover.csv)

[114] [Constraint co-ownership by direction and band](evidence/constraint_coownership.csv)

[115] [Signed unit sensitivities on the leading northbound Victorian energy-band constraint](evidence/report_ch09_terms.csv)

[116] [Independent demand-third comparison of evening NSW import residue by period](evidence/report_ch09_demand.csv)

[117] [Quarter view worked examples for QLDNSW and VICNSW](evidence/quarter_view_examples.csv)

[118] [Quarter view totals by band and spread leg](evidence/report_quarter_view_totals.csv)

[119] [State-frequency sensitivities, with membership and probability checks](evidence/report_frequency_sensitivities.csv)

[120] [April–June sensitivity with each delivery quarter omitted](evidence/report_quarter_influence.csv)

[121] [Historical unit and fixed-MW cap settlements per quarter](evidence/report_cap_book.csv)

[122] [Data extensions: offers, forecasts and executable hedge prices](../../execution/congestion_attribution_v1/DATA_EXTENSIONS.md)

[123] [Pre-regulation notional Basslink hourly cash, signed flow and regional spread](evidence/report_ch11_hour.csv)

[124] [Basslink notional residue by year](evidence/report_basslink_notional.csv)

[125] [Historical pre-loop baseline and fixed-dispatch allocation changes by quarter and category](../interregional_valuation_research_v3/evidence/loop_attribution_waterfall.csv)

[126] [AEMO, final expedited consultation report on Basslink settlements residue auction arrangements](https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/2026/final-report-expedited-consultation-for-the-nem-basslink-30-april-2026.pdf)

[127] [AEMO, Project EnergyConnect market integration settlements stakeholder reference paper](https://www.aemo.com.au/-/media/files/initiatives/project-energyconnect/pec-mi-settlements---stakeholder-reference-paper.pdf)

[128] [AEMC, interregional settlements residue arrangements for transmission loops, final determination](https://www.aemc.gov.au/sites/default/files/2025-09/Final%20determination-%20ERC0386.pdf)

[129] [First full regulated Basslink quarter, gross settled pool and dated entitlement](../congestion_drivers/evidence/quarter_regulated_q3_settlement.csv)

[130] [EnergyConnect commissioning windows](../congestion_drivers/evidence/pec_commissioning_windows.csv)

[131] [Commissioning stress quarter, 2027Q1](../congestion_drivers/evidence/quarter_commissioning_stress.json)

[132] [Data inventory, source registers, archive hashes and restore instructions](../../execution/congestion_attribution_v1/DATA_INVENTORY.md)

[133] [Context source files with bytes and SHA-256](evidence/context/sources.json)

[Download the report manifest and evidence checksums](manifest.json)
