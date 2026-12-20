# A thinner evening stack and the timing of Summer risk

Executive research note · Australian National Electricity Market · First Quarter 2027

## Decision in brief

- In the New South Wales stress case, an Eraring unit outage removes 687.17 MW of average evening offer depth at A$300 per MWh. Weather adds more tight days than the outage, contributing 0.520 days against 0.325.
- South Australia's expected tight days rise from 6.355 to 8.035 even though average qualifying supply moves from 2,290.19 to 2,290.14 MW. The risk lies in the hours when demand rises and imports cannot close the gap.
- At ninety days, seasonal scaling reduces archive evening error by 38.79% against persistence. Its nominal 80% interval covers just 17.8% of observations. Stage A supports comparisons between assumptions, while the absolute alert rate remains unreliable.
- Of five regions, only Queensland warrants the structural model at both leads. The next investment should establish which inputs were available at each forecast date and improve the calibration of the five-draw archive replay.

## What the market can supply at a given price

A generator can have capacity available and offer most of it above the price a buyer wants to test. From August 2024 through June 2026, Colongra offered an average 654.39 MW in the evening. Only 39.75 MW qualified at A$300 per MWh. Darling Downs offered 421.66 MW, of which 417.93 MW qualified. At that threshold the smaller offer contributed more to the regional balance.

The Australian Energy Market Operator (AEMO) clears energy subject to network and operating constraints. To compare stations, Stage A divides each submitted price by its combined transmission and distribution loss factor. A bidirectional unit can have a separate transmission factor for charging. The model adds quantities at or below each adjusted price up to the unit's available capacity, retaining sent-out MW. A regional offer curve therefore describes the supply submitted at a common price basis. Dispatch can differ when constraints bind.

The archive takes the energy offer effective for each five-minute interval. Daily price ladders and revised quantities can have different submission times. Requiring identical timestamps would lose 45.7% to 50.3% of observations in the New South Wales and Queensland engineering sample. Matching unit, trading date, product and direction instead retained 101,532,054 rows across the full historical archive. This preserves the outcome of rebidding without attempting to predict the time of a participant's next revision.

The named fleet contains 52 stations and 110 registrations across AGL, Alinta, Snowy Hydro, EnergyAustralia, Origin and gas plants outside those groups. Residual pools complete the regional totals. Ten price thresholds include A$75 per MWh because an overnight coal offer can cross that level in a single step. Averaging depth at A$50 and A$100 would place some of that volume on the wrong side of the threshold.

## Availability and price placement can offset each other

The first distinction in a quarterly review is between a change in available capacity and a change in the share offered below a price. Multiplying the availability change by the average share gives the physical contribution. Multiplying the share change by average availability gives the repricing contribution. The two add exactly before rounding.

At A$100 per MWh from 16:00 to 21:00, the move from the first to the second calendar quarter of 2026 differed considerably by station. Bayswater's nearly unchanged depth concealed a fall in availability offset by a larger low-priced share. Eraring gained capacity but lost qualifying supply.

| Evening change in MW | Availability | Repricing | Total |
|---|---:|---:|---:|
| Bayswater | −181.10 | +178.58 | −2.52 |
| Loy Yang A | +170.40 | −8.54 | +161.86 |
| Eraring | +89.15 | −126.94 | −37.79 |
| Stanwell and Tarong | −223.58 | +278.09 | +54.52 |
| Kogan and Callide B | −63.60 | −8.62 | −72.22 |

Queensland's government-owned portfolios need separate treatment by registered controller. Combining the last two rows would conceal opposing changes. None of these public offer movements identifies the size or maturity of a private hedge book. In Tasmania, storage relative to the monthly Prudent Storage Level had a correlation of only 0.023 with hydro depth at A$300 across 101 weeks. The value of conserving water can change without moving offers across that particular price.

Renewable supply has another source of revenue. A large-scale generation certificate can offset a negative energy price for an eligible generator, depending on its contracts. The quarterly close fell from A$51.75 per certificate in September 2023 to A$2.90 in March 2026, then recovered to A$7.00 in June. Offer observations begin in August 2024, partway through the decline.

![Certificate prices and the changing distribution of offers across nine wind and solar pools](figures/fig02_lgc_collapse_and_vre_regimes.png)

Across nine active wind and solar pools, the share offered near the negative certificate value fell from 17.70% in August 2024 to June 2025 to 15.25% in July 2025 to June 2026. The share below that band, excluding deep negative bids, rose from 27.90% to 36.61%. The band narrows as certificates become cheaper. Some reclassification can therefore occur without any change in a generator's offer.

The timing of supply is less stable for batteries than for coal. Across matched August to June periods, the median absolute change in hourly availability shares offered at A$100 was 12.87 percentage points for battery pools and 3.75 for black coal. Across 63,945 matched peak entity-hours, battery pools averaged 122.25 MW of Raise frequency response enablement. Battery duration remains pooled, limiting estimates of how long that capacity can sustain an evening discharge.

## Which forecasts earned a place

The backtest uses three complete quarters from October 2025 through June 2026. July to September 2025 has incomplete prior-year coverage and remains diagnostic. Each forecast uses training history ending before its origin. One day and ninety days refer to the lead before the start of the delivery quarter.

Mode A supplies realised conditions on a single path. Mode B draws five common historical days for each delivery date using the fleet known at origin. Both test how a model distributes available supply across prices. Only the second exposes it to the additional uncertainty of the archive proxies. Neither establishes performance with verified live inputs.

| Evening absolute error in MW | Conditional, 90 days | Archive, 90 days | Conditional, one day | Archive, one day |
|---|---:|---:|---:|---:|
| Persistence | 942.54 | 1,478.71 | 743.51 | 1,493.87 |
| Seasonal scaling | 492.16 | 905.07 | 491.16 | 892.29 |
| Shared analogue | 497.82 | 853.46 | 470.55 | 914.08 |
| Structural model | 511.13 | 898.41 | 504.16 | 888.27 |

The score averages hourly depth errors at zero, A$100 and A$300 per MWh across five regions and three quarters. In the exhibit, P0 denotes persistence, B1 seasonal scaling, B2 a common historical offer date for the fleet and C1 the structural model with regularised corrections. Seasonal scaling transfers historical price shares to available capacity. The structural model also allows for fuel costs, portfolio patterns and water value.

![Conditional and archive evening errors with selected regional models](figures/fig04_rolling_backtest_scorecard.png)

At ninety days, moving from realised inputs to the archive accounts for 65.76% of paired seasonal squared error. At one day the corresponding share is 64.85%. This comparison includes interactions between inputs and bidding behaviour. It gives a reason to improve availability and demand histories before adding model complexity, without identifying a causal contribution from weather alone.

The analogue has the lowest pooled long-lead evening error. It also increases solar trough error from 594.64 to 711.24 MW relative to seasonal scaling. Selection requires consistent improvement across quarters in both evening and tightest half-hour performance taken together, while protecting solar and distribution scores. Victoria's analogue failed the solar test. No region selected it.

New South Wales, Victoria and South Australia retain seasonal scaling at both leads. Queensland uses the structural model at both, while Tasmania switches to it only at one day. A separate July to September 2026 check of frozen short-lead choices produced daily evening block errors of 1,395.47 MW in New South Wales and 1,552.77 MW in Queensland. It covers only those regions and supplies no ninety-day confirmation.

The alert record warrants more caution than the point errors. Seasonal scaling at ninety days identified eleven of 31 observed tight region-days and produced 318 false alarms. The wider analogue interval covered 32.4% of outcomes against an intended 80%. A larger simulation can describe more possible sequences without fixing that historical calibration problem.

## A paired Summer stress test

For January to March 2027 the engine draws 200 paired paths from a 135,840-hour weather archive. Each path carries the same multi-day weather spells across neighbouring regions. Unit outages can persist across days. The combined case removes Eraring unit one for the quarter, raises temperature by 3 °C and lifts the certificate assumption from A$10 to A$25 per MWh. These changes are sensitivities with no assigned probability.

A tight day has at least one negative margin across twelve half-hours from 15:00 to 21:00 in fixed market time. At A$300 per MWh, the calculation allows neighbouring regions to transfer surplus subject to directional bounds and losses. AEMO's reported interconnector limits are dispatch-solution outputs. They do not measure maximum secure physical transfer capability. A negative margin can be resolved by higher-priced offers and does not establish unserved energy or a spot price.

| Expected tight days | Reference | Combined stress | Stress median |
|---|---:|---:|---:|
| New South Wales | 0.225 | 1.070 | 1 |
| Queensland | 0.000 | 0.005 | 0 |
| Victoria | 0.445 | 1.300 | 1 |
| South Australia | 6.355 | 8.035 | 8 |
| Tasmania | 0.000 | 0.000 | 0 |

![Regional tight days and contributions to lost New South Wales evening depth](figures/fig06_q1_2027_risk_and_shapley.png)

Across all 32 combinations of assumption groups, the Shapley calculation averages each group's contribution over the orders in which it could enter. New South Wales loses 700.83 MW of mean depth, comprising 687.17 MW from the outage and 13.66 MW from weather and demand. The outage removes supply even on comfortable days. Heat can push a smaller set of already constrained evenings across zero, explaining its larger effect on the count.

In South Australia, weather and demand add 1.705 days while fuel and certificates offset 0.025. In Victoria, weather and demand account for the entire 0.855-day increase. These differences make the regional timing of demand and imports a useful first check when a portfolio review starts with an outage elsewhere.

## Priorities for the next review

Use the paired cases to study dependence on specific units, demand and transfer assumptions. Keep alert thresholds and absolute event probabilities outside operational decisions. The strict historical audit failed for fuel and certificate issue or publication times and receipt times. Mode C requires prospective records of those timestamps, consistent regional vintages and independent evaluation.

Additional history from July 2023 through July 2024 would help test whether regional choices survive a broader seasonal comparison. Earlier observations from October 2021 through June 2023 would address fuel stress. Neither extension repairs a missing record of what was known at the forecast date.

## Sources and evidence

The underlying Stage A record includes the offer inventory, chronological scores, regional selections, station profiles and scenario contributions. Market definitions follow AEMO's [dispatch information](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/dispatch-information) and [loss schedules](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/loss-factors-and-regional-boundaries). The [Clean Energy Regulator's quarterly reports](https://cer.gov.au/document/quarterly-carbon-market-report-june-quarter-2026), Hydro Tasmania's weekly storage history and [Open-Meteo reanalysis](https://open-meteo.com/en/docs/historical-weather-api) supply certificate, water and weather context. The offline evidence includes the source register and full-precision results.
