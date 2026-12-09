# What backs an interregional price spread?

How generation, transfer and settlement divide a quarter between ordinary energy and scarcity above A$300/MWh in the Australian National Electricity Market.

Window **Oct 2021 to Jun 2026** · Five-minute intervals **499,392** · Directions **8** · Exhibits **67**

## Two import routes, two exposures

Consider two ways to own an NSW price rise: import from Queensland or import from Victoria. The destination price is identical. Yet 54.1% of Queensland-to-NSW residue accrued when either region exceeded A$300/MWh, against 14.2% from Victoria. Which units set the two regional prices, and how much energy crossed while those prices differed, determined what backed the spread. [12]

An April–June comparison puts that distinction in dollars. Increasing the historical frequency of NSW gas-or-cap evenings by half, without changing their conditional outcomes, adds A$10,681 per QLDNSW unit but only A$497 per VICNSW unit. The analysis below tests which quarters supplied that sensitivity and what a sold cap spread would have paid alongside the unit. It values a stated mix of past conditions, not a forward curve. [65] [67]

## Principal findings

1. The prior block model’s nominal 80% interval covered 34.5% of held-out auction observations. The dispatch replay passed its price-and-flow gate in 2 of 12 cases. Neither supports a precise forward bid or a causal reconstruction from this study. [9] [13]
2. The highest-paying 1% of five-minute intervals earned 58.3% of Queensland-to-NSW positive residue and 18.2% of Victoria-to-NSW residue. Excluding 2022 the shares were 60.9% and 16.7%. [14]
3. Outside 2022, NSW evening prices exceeded A$300/MWh in 30.2% of intervals on the 61 negative-margin evenings, against 0.27% on the 328 evenings with at least 3,000 MW of assumed local margin. [18]
4. The assumed Sydney gas tier averaged A$209.0/MWh in 2022 and A$128.7/MWh in 2025. The mean 2025 Sydney premium to the Victorian gas tier was only A$8.94/MWh at the common heat rate. [26] [29]
5. Battery weight in NSW energy prices rose from 3.0% to 50.4% between 2021Q4 and 2026Q2 including FCAS-linked setting. Restricted to energy offers, the increase was from 0.9% to 46.4% in NSW and 0.6% to 44.8% in Queensland. [38]
6. Flow followed the assumed cost ranking in 71.1% of Victoria-to-NSW day-blocks, accounting for 93.8% of northbound cash. The reverse pool still earned 26.0% of its cash on counter-natural blocks. The ranking partly reflects fixed regional coal costs. [47] [26]
7. The same 119 NSW scarcity-tier evenings accounted for 17.3% of all QLDNSW unit cash but 4.2% of VICNSW cash. On these evenings the cap band paid A$723 versus A$141 per unit on average. [50]
8. QLDNSW cap-band receipts averaged A$251,042 per evening in the shortest third of assumed NSW gentailer positions, against A$817 in the longest. Estimated retail rises with demand, so this association is not a measured portfolio effect. [57] [63]
9. Increasing NSW gas-or-cap evening frequency by half adds A$10,681 to the historical April–June QLDNSW unit and A$497 to VICNSW. Two quarters supplied 87.0% of QLDNSW’s April–June cap-band cash. [66] [11]
10. At fixed historical dispatch the loop rule reduced the VICNSW allocation by A$174.9m over 19 quarters. Pass-through reallocation accounted for A$164.7m; these are counterfactual allocations, not settlement losses. [72] [75]

## What a unit buys: the settlement interval before the quarter

A regional swap pays on a difference between prices. A settlements residue auction (SRA) unit buys a fraction of a directional pool. The price difference matters to both, but a swap specifies the megawatts in advance and the pool does not. The same NSW price spike can settle both import swaps identically on the NSW leg and leave the Victorian and Queensland units with quite different cash. [1] [2]

> [!MECHANISM] **Price each transfer before adding the quarter**
>
> Ignoring losses, a forward transfer of F megawatts for five minutes at a destination premium of S dollars per megawatt-hour earns F × S / 12 dollars. Settlement values energy entering and leaving the link at different regional prices, with metering and loss allocation on each asset. The positive directional amount, not a flat block of nominal capacity, is the base for the unit entitlement. [1] [2]

For one asset, let F be signed metered flow towards the destination, L the MW losses and s the share of losses allocated to the origin. The receiving end values F − (1 − s)L at the destination price; the sending end values F + sL at the origin price. Subtract the sending-end value from the receiving-end value and divide by 12 for five-minute dollars. The ledger then allocates residue by direction. Even equal prices can therefore leave a loss term. [1] [2]

The Victoria–NSW border has one regulated corridor. Queensland–NSW pools QNI with Terranora; Victoria–SA pools Heywood with Murraylink. Asset flows need not have the same sign. A signed regional net transfer cannot reconstruct two asset-level meters, their loss factors or the directional allocation. The mainland results therefore use the positive settlement ledger and the quarter’s dated unit fraction. A counter-price transfer can produce negative residue without becoming an equal negative payment by the unit holder. [2] [1] [3]

### Why the average spread times average flow is not even the lossless answer

Consider two five-minute transfers: 600 MW at A$10/MWh, then 60 MW at A$100/MWh. Each earns A$500 before losses. Pricing the mean 330 MW at the mean A$55/MWh for ten minutes gives A$3,025, not A$1,000. This is not a transmission-loss error. It arises because the wider spread occurred when fewer megawatts crossed. If the widest spread instead accompanied the largest flow, the error would change sign.

**Exhibit 1. Four calculations on the same clock**

| Direction | Product of quarterly means | Interval signed products | Forward, positive spread only | Positive ledger |
| --- | --- | --- | --- | --- |
| VICNSW | 488.8 | 718.1 | 797.3 | 730.9 |
| NSWVIC | 488.8 | 718.1 | 101.5 | 93.5 |
| QLDNSW | 173.1 | 834.7 | 719.4 | 643.5 |
| NSWQLD | 173.1 | 834.7 | 147.0 | 127.5 |
| VICSA | 68.5 | 483.7 | 414.9 | 374.8 |
| SAVIC | 68.5 | 483.7 | 104.8 | 91.6 |

*A$ million, summed across quarters. Signed all-flow diagnostics are identical in the two directions of a border because both signs reverse. The forward proxy and pool are directional. [4]*

On Queensland–NSW, pairing price and flow before summing changes the signed result by A$661.6 million. That is the within-quarter covariance term, not money owed to either direction. Taking only forward MW and positive price differences gives A$719.4 million for Queensland to NSW. The difference from the ledger includes losses, the use of net rather than individual asset flow and the pool’s sign convention; it cannot be labelled pure congestion or pure loss rent. [4]

![Exhibit 2. What changes when each price is paired with its own five-minute flow?](figures/exhibit-01.png)

*Exhibit 2. What changes when each price is paired with its own five-minute flow?. Signed two-way transfer, before losses. Positive means the paired calculation exceeded the product of the quarterly averages. This is not a holder’s payout. [4]*

The sign depends on the ordering of events. A wide destination premium as transfer rises contributes differently from the same premium while transfer collapses. During origin scarcity, both signed quantities can reverse. Their product can then be positive while the named forward pool receives nothing. A price correlation alone cannot identify the directional cash.

![Exhibit 3. NSW import volume changes with the price difference](figures/exhibit-02.png)

*Exhibit 3. NSW import volume changes with the price difference. Median signed five-minute flow including reversals; bucket counts and P10/P90 in the download. [5]*

When NSW exceeded Victoria by more than A$300/MWh, median flow into NSW was 158 MW. The middle 80% of the 4,366 intervals ran from -562 to 932 MW. The spread bucket describes the price outcome, not which limit bound, but the range measures the volume risk a flat spread position cannot absorb. [5]

When NSW exceeded Queensland by more than A$300/MWh, median flow into NSW was 766 MW. The middle 80% of the 2,176 intervals ran from 116 to 1,337 MW. The spread bucket describes the price outcome, not which limit bound, but the range measures the volume risk a flat spread position cannot absorb. [5]

### Two different ways of cutting at A$300

For each region, the price is exactly its lesser of spot and A$300 plus its excess above A$300. Subtract origin from destination in each term. Selling one MW of the destination cap and buying one MW of the origin cap against one MW of long base spread leaves the clipped price difference. Negative spot prices stay negative; no floor is applied. This is an identity of settlement legs, before entry prices, not an empirical hedge ratio. [3] [2]

![Exhibit 4. The cap spread depends on two prices and no power flow](figures/exhibit-03.png)

*Exhibit 4. The cap spread depends on two prices and no power flow. Illustrative grid. Equal spacing indicates cases, not a continuous price scale. [6]*

At origin A$100 and destination A$500, the A$400 swap difference contains A$200 of clipped spread and A$200 of cap difference. Yet every dollar of SRA cash earned in that interval is tagged as cap-band cash in this study. The tag answers “when was the pool paid?” It does not say that every dollar would vanish if the two prices were capped at A$300. Repricing on fixed flow is a different experiment again. [6] [3]

![Exhibit 5. The same prices can leave the unit with no transfer behind it](figures/exhibit-04.png)

*Exhibit 5. The same prices can leave the unit with no transfer behind it. Illustrative fixed forward flows before losses and unit allocation; origin A$100/MWh. [6]*

> [!TAKEAWAY] **Strip the price leg exactly; test the unit hedge empirically**
>
> A cap-cap trade removes the upper price leg of a matched swap. It only offsets part of a directional unit’s exposure, because the unit pays on variable volume and only its share of the pool. First write down the gross unit and cap settlements on the same clock. Only then add premiums, funding and the auction purchase price. [1] [6]

## What clearing prices, hedge errors and dispatch replays actually test

- Gross payout relative to the auction clearing price ranged from 1.04 to 1.77 across the six mainland directions. This comparison contains no price for taking delivery risk.
- On QLDNSW, adding the cap difference changed the held-out absolute residual by -A$3,588 per unit. On VICNSW the change was A$3,143.
- The nominal 80% block-model interval captured 34.5% of settlements. Precision of the cash calculation did not carry through to precision of the bid range. [7] [8] [9]

Three comparisons in the earlier research answer different questions. A settled unit divided by its auction price measures an outcome for a buyer who held to delivery. A regression residual asks how closely two settlement legs move together. A dispatch replay asks whether a physical counterfactual starts from a credible reconstruction of the observed market. Passing one test cannot substitute for passing either of the others. [2] [10]

![Exhibit 6. A positive average purchase discount did not have the same size on each border](figures/exhibit-05.png)

*Exhibit 6. A positive average purchase discount did not have the same size on each border. Aggregated realised payout divided by aggregate clearing price on the matched auction rows, not the proportion of profitable units. [7]*

The ratio was 1.77 on NSWVIC and 1.04 on VICNSW. At the higher ratio, one dollar of purchase price corresponded to 1.77 dollars of eventual gross cash across the sample. It does not follow that the next tranche is cheap. Credit support ties up capital ahead of delivery; bidders can demand compensation for a payout concentrated in a few hours. Thin auction demand or a shared error about dispatch can produce the same ratio. Realised cash and clearing alone cannot separate these explanations. [7] [2]

### Correlation identifies a candidate hedge, not its entry price

![Exhibit 7. Clipped energy and unit payout for the two NSW import pools](figures/exhibit-06.png)

*Exhibit 7. Clipped energy and unit payout for the two NSW import pools. Each point is one delivery quarter, not one observation per auction tranche. [11]*

The correlations with the clipped difference were 0.60 for Victorian imports and 0.61 for Queensland imports. A low origin price can widen this leg even if NSW is nowhere near scarcity. Buying the NSW cap against such an exposure does nothing in those intervals: the relevant price movement happened below the strike. [11]

![Exhibit 8. Cap difference and unit payout for the two NSW import pools](figures/exhibit-07.png)

*Exhibit 8. Cap difference and unit payout for the two NSW import pools. Each point is one delivery quarter, not one observation per auction tranche. [11]*

The same two correlations with the upper leg were 0.13 and 0.80. An NSW spike alone cannot explain the difference between the borders: both have the same destination cap. What differs is the origin cap and how much of each pool was backed by flow at that time. Each point also collapses an entire quarter; it does not tell a trader whether a weekly margin call was covered. [11] [12]

![Exhibit 9. A cap offset reduced errors on one NSW import route and increased them on the other](figures/exhibit-08.png)

*Exhibit 9. A cap offset reduced errors on one NSW import route and increased them on the other. Average absolute residual; 10 delivery quarters, 2024Q1 to 2026Q2. Sizes and fitted cash intercept from preceding history. [8]*

The cap-difference residual on QLDNSW fell from A$18,722 to A$15,134 per unit. On VICNSW it rose from A$9,991 to A$13,134. Adding a volatile leg is not harmless when the pool usually earns its cash below the strike. The fitted intercept is not a tradeable asset, and these residuals exclude entry premiums. They test tracking, not executable returns. [8]

### Reconcile the definitions before interpreting a difference

**Exhibit 10. Changing the loss-state boundary explains the apparent disagreement**

| Boundary used for comparison | Maximum gap (percentage points) |
| --- | --- |
| Two price bands; coupled intervals retained | 5.87 |
| Published v3 convention; separate coupled state | 0.35 |

*Maximum absolute difference from the published rounded residue shares; same cash ledger. [7]*

The three-state v3 decomposition distinguishes loss-related separation from congestion. This study instead partitions time by whether either spot price exceeded the cap strike. Coupled intervals are not a third price band here. Moving their cash between buckets changes the reported share without changing a single dollar of unit settlement. Neither definition measures the marginal cash caused by a generator changing its bid. [2] [7]

> [!CONTEXT] **Two limits on what can be carried forward**
>
> The block model’s nominal 80% range covered 34.5% of outcomes over 11 delivery quarters. Its average error was A$10,123 per unit versus A$7,389 for the prior tranche. Only 2 of 12 dispatch replays passed the price and flow gate. The first result argues against using the model as a calibrated bid range; the second argues against claiming a precise price response to removing a constraint. [9] [13]

**Exhibit 11. A model has to beat information already available at auction**

| Direction | Auction rows | Delivery quarters | Model error | Prior tranche error | Interval hit rate |
| --- | --- | --- | --- | --- | --- |
| VICNSW | 73 | 11 | A$11,933 | A$5,685 | 42.5% |
| NSWVIC | 73 | 11 | A$2,962 | A$2,629 | 34.2% |
| QLDNSW | 73 | 11 | A$22,386 | A$16,773 | 26.0% |
| NSWQLD | 73 | 11 | A$7,322 | A$4,045 | 41.1% |
| VICSA | 73 | 11 | A$12,020 | A$12,523 | 53.4% |
| SAVIC | 73 | 11 | A$4,117 | A$2,681 | 9.6% |

*Matched observations by direction. Mean absolute error in A$ per unit; interval hit rate for nominal P10 to P90. Auction rows sharing a delivery quarter are not independent physical outcomes. [9]*

The block model reduced point error relative to the prior tranche on 1 of the 6 directions. Previous clearing prices embed other bidders’ information at an earlier date; they are not a physical measure of flow. Conversely, a stack model can describe why two regions separated without improving the auction price estimate. A new candidate needs the same auction rows and information cutoff, then a separate test of whether its intervals cover rare payouts. [9] [10]

The remaining task is narrower and answerable: which observed states paid, how much transfer accompanied those prices, and which part of that cash survived a cap offset? Answering those questions on identical delivery intervals gives a quarter-ahead analyst comparable outcomes without treating realised conditions as forecasts.

## Which five minutes paid for the quarter?

There are two clocks in a directional unit. The calendar clock counts every settlement interval. The paying clock counts intervals when a price difference coincides with transfer into the expensive region. A small number of intervals on the second clock can outweigh months on the first. Their dates, direction and flow matter more than the quarter’s average spot price. [3]

**Exhibit 12. How often prices separated and what crossed then**

| Direction | Energy freq. | Energy spread (A$/MWh) | Energy flow (MW) | Cap freq. | Cap spread (A$/MWh) | Cap flow (MW) | Cap share of cash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | 61.7% | 41 | 574 | 2.49% | 333 | 552 | 14.2% |
| NSWVIC | 12.8% | 34 | 358 | 1.22% | 142 | 288 | 33.5% |
| QLDNSW | 46.1% | 24 | 604 | 2.61% | 403 | 733 | 54.1% |
| NSWQLD | 25.3% | 21 | 274 | 1.38% | 644 | 175 | 53.4% |
| VICSA | 39.9% | 25 | 362 | 3.73% | 506 | 308 | 59.1% |
| SAVIC | 23.3% | 28 | 266 | 1.27% | 153 | 230 | 18.9% |

*Separation: forward net flow and destination premium above A$1/MWh. Frequency uses all intervals; severity and volume are means on qualifying intervals. Positive pool cash includes losses and intervals outside that screen. [12]*

On QLDNSW, forward cap-band separation occupied 2.61% of the calendar. Conditional on separation, the destination premium averaged A$403 per MWh and 733 MW crossed into NSW. Cap-band intervals as a whole earned 54.1% of the pool. On VICNSW their share was 14.2%, falling to 8.2% outside 2022. An analyst who substitutes one NSW scarcity frequency for both units loses the volume and origin-price conditions. [12]

![Exhibit 13. Which band paid each NSW import unit in each delivery quarter?](figures/exhibit-09.png)

*Exhibit 13. Which band paid each NSW import unit in each delivery quarter?. Stacked gross cash per unit, with the applicable quarter’s unit share. The two panels use different vertical scales. [11] [3]*

### How many independent observations support a high payout?

![Exhibit 14. The most valuable tenth of the clock is not an average tenth](figures/exhibit-10.png)

*Exhibit 14. The most valuable tenth of the clock is not an average tenth. Ranked independently by positive directional cash, with zero-cash intervals retained in the denominator. [14]*

**Exhibit 15. Concentration with and without the crisis year**

| Direction | Top 0.1% | Top 1% | Top 5% | Top 1%, 2022 | Top 1%, outside 2022 |
| --- | --- | --- | --- | --- | --- |
| VICNSW | 6.8% | 18.2% | 42.9% | 15.6% | 16.7% |
| NSWVIC | 29.7% | 58.2% | 92.8% | 65.1% | 57.0% |
| QLDNSW | 44.3% | 58.3% | 78.3% | 38.6% | 60.9% |
| NSWQLD | 43.2% | 67.9% | 93.0% | 70.3% | 66.4% |
| VICSA | 41.8% | 59.8% | 83.3% | 62.8% | 59.0% |
| SAVIC | 18.3% | 44.7% | 81.3% | 37.4% | 46.0% |

*Share of each period’s pool earned by its highest-paying intervals. A separate ranking is made within each period. [14]*

One interval in a hundred accounted for 58.3% of Queensland-to-NSW cash, against 18.2% from Victoria. Five-minute rows in the same heatwave, unit trip or network outage do not represent independent experiments. Resampling those intervals separately would let the same event count as many unrelated observations. For a forward judgement, inspect whole event days and test the range after removing an influential quarter. [14]

### When the price and the transfer overlap

![Exhibit 16. The paying hours differ by border even within the same month](figures/exhibit-11.png)

*Exhibit 16. The paying hours differ by border even within the same month. Mean positive pool cash per observed hour, not cumulative monthly cash. Each panel has its own scale. [15]*

QLDNSW had its highest historical cash rate in the 17:00 hour in May: A$178,014 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [15]

VICNSW had its highest historical cash rate in the 18:00 hour in December: A$58,245 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [15]

VICSA had its highest historical cash rate in the 19:00 hour in January: A$108,552 per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction. [15]

![Exhibit 17. Frequency measures the clock, not the dollars](figures/exhibit-12.png)

*Exhibit 17. Frequency measures the clock, not the dollars. Qualifying intervals divided by all intervals at that hour. Neither series is conditional on already being in its price band. [15]*

A high-frequency hour can earn little if its spreads stay narrow. Conversely a rare dispatch interval can dominate the cash heatmap without moving hourly frequency much. This distinction matters when shifting the generation mix: adding low-priced midday supply can increase ordinary separation without creating any cap payout. [15] [12]

### What changed between two adjacent quarters?

![Exhibit 18. A change in extreme spreads need not be a change in their frequency](figures/exhibit-13.png)

*Exhibit 18. A change in extreme spreads need not be a change in their frequency. Cap-band positive pool; full duration, frequency, severity, volume and joint settlement bridge in the download. [16]*

The largest adjacent cap-band move for QLDNSW was -A$65.2 million in 2025Q3. Starting at the previous quarter and replacing calendar hours, then separation frequency, then mean spread, then mean qualifying flow gives contributions of A$0.7, -A$28.0, -A$34.9 and A$0.7 million respectively. The remaining -A$3.7 million reconciles the product of separate conditional means to settled cash. It includes within-band price–volume covariance and settlement adjustments. The bridge adds up, but a different replacement order allocates interactions differently; these are accounting contributions, not independent causes. [16]

## The regional stack: what was available, what ran and when prices cleared above the strike

- NSW grid solar delivered 2,494 MW at midday in 2025Q3 to 2026Q2, against 531 MW in the evening.
- NSW batteries absorbed a net 253 MW at midday and supplied 214 MW in the evening over the same period.
- Outside 2022, NSW prices exceeded A$300/MWh in 30.2% of intervals on negative-margin evenings, against 0.3% in the highest margin bin. [17] [18]

The quantity a plant makes available and the quantity it clears answer different questions. The first describes capacity at that time, not how long it can run or the price at which its owner offers it. The second is the dispatch outcome in a connected market. A coal unit can remain available as its output falls; a battery can remain available to discharge while the fleet as a whole is charging. [19] [20]

> [!MECHANISM] **Subtract the battery once**
>
> The regional balance starts with signed local dispatch plus net imports. Subtract observed net battery output to find the demand facing the non-battery stack: discharge reduces that demand, charging increases it. The margin compares this demand with local MW placed strictly below the cap strike under the base assumptions. It is not a physical reserve or an inventory of actual offers. [21] [20]

![Exhibit 19. Availability is a clock-hour quantity, not nameplate capacity](figures/exhibit-14.png)

*Exhibit 19. Availability is a clock-hour quantity, not nameplate capacity. NSW, mean MW by hour of day, 2025Q3 to 2026Q2. Selected fuels; battery is discharge availability. Observed region-hours only. [22] [19] [23]*

Solar adds available megawatts when the sun is up, but cannot carry that availability into the evening. The thermal fleet has a different profile: its aggregate availability varies much less with the clock than its actual loading does. The lines are averages across days, so an evening with unusually weak wind need not have access to the wind quantity on this curve. [22]

![Exhibit 20. Cleared energy changes hands between technologies over the day](figures/exhibit-15.png)

*Exhibit 20. Cleared energy changes hands between technologies over the day. NSW, selected fuels, mean signed dispatched MW by clock hour, 2025Q3 to 2026Q2. Negative battery or hydro output denotes net load. [22] [19] [23]*

At midday, a charging fleet is a buyer even when some individual batteries discharge. Across complete NSW midday blocks the net purchase was 253 MW. By evening the change in net battery supply was 467 MW; that is the change between two block means, not the volume of a single discharge cycle. Neither the charging source nor the stored energy remaining can be inferred from these net MW. [17] [22]

**Exhibit 21. The local fuel mix does not have to cover regional demand**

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

*Mean MW by complete block, 2025Q3 to 2026Q2. Positive imports supply demand. Liquid and other resources are included in demand but not shown separately. The download includes all fuels, other hours and 2022. [17]*

The timing changed as well as the mix. In NSW, midday black coal averaged 4,426 MW in 2022 and 3,303 MW in the recent window. Over the same comparison grid solar moved from 1,440 to 2,494 MW. The changes need not offset: wind, demand, storage and interchange also moved. Tasmania illustrates why a mainland coal-and-solar template cannot simply be applied to every region. [17]

### What does a thin local margin actually tell us?

**Exhibit 22. A worked NSW evening: a positive average can contain a short hour**

| Local balance item | MW |
| --- | --- |
| Regional demand | 12,440 |
| Battery net discharge | 51 |
| Demand after battery | 12,389 |
| Assumed supply below strike | 12,893 |
| Mean margin | 504 |
| Smallest hourly margin | -124 |

*01 July 2025, 5 evening hours; mean MW except where stated. [24]*

The arithmetic on 01 July 2025 is 12,893 MW below strike less 12,389 MW of demand after battery output, leaving roughly 504 MW. In the tightest hour the same balance was -124 MW. NSW actually cleared above the strike in 16.7% of that evening’s intervals. It would be wrong to read the average buffer as insurance for every dispatch interval. [24]

![Exhibit 23. Thin margins coincided with scarcity, but the frequency depended on the year](figures/exhibit-16.png)

*Exhibit 23. Thin margins coincided with scarcity, but the frequency depended on the year. NSW evening, October 2021 to June 2026. Five-minute prices strictly above A$300/MWh; grouped by the evening mean local margin. [18]*

A negative buffer was neither necessary nor sufficient for a cap payout. Outside 2022 the negative bin contained 61 evenings, including 2,553 five-minute intervals at or below strike. Even the highest bin recorded 53 above-strike intervals. The gap between years at a common margin can reflect changes in offers, imports or the timing of tight hours; this comparison does not separate them. [18]

**Exhibit 24. How much history sits behind each margin comparison?**

| Mean margin (MW) | 2022 evenings | 2022 above / total | Other evenings | Other above / total |
| --- | --- | --- | --- | --- |
| Below 0 | 72 | 3,302 / 4,320 | 61 | 1,107 / 3,660 |
| 0 to <500 | 12 | 452 / 720 | 76 | 613 / 4,560 |
| 500 to <1,500 | 44 | 496 / 2,640 | 329 | 898 / 19,740 |
| 1,500 to <3,000 | 149 | 281 / 8,940 | 574 | 388 / 34,440 |
| 3,000 or more | 88 | 5 / 5,280 | 328 | 53 / 19,680 |

*NSW, October 2021 to June 2026. Numerator counts five-minute prices above the strike; denominator counts observed evening intervals. Each evening falls in one bin. [18]*

Several above-strike prices can belong to the same evening. The interval denominator is appropriate for measuring time spent above the strike; it does not give that many independent scarcity events. Retaining the evening count prevents a short run of stressed days from being mistaken for a well-populated operating state. [18]

### Reading the stack for swaps, caps and SRA units

> [!TAKEAWAY] **Compare both ends of the transfer**
>
> A thin NSW evening margin is a reason to examine the destination price tail on comparable days. A swap spread needs the origin price as well; a cap-cap spread pays only the difference between the two excesses. An SRA unit additionally needs directional settlement cash, so a thin destination alongside a constrained import path can be a poor substitute for a fixed-MW spread. [18] [3] [1]

The reconstructed load is not a demand forecast, dispatch availability is not a firm energy budget, and the assumed below-strike supply is not the bid stack that NEMDE cleared. The comparison conditions on realised batteries, availability and load. It neither identifies a particular outage as the cause of scarcity nor measures the price effect of removing a battery. [25] [21] [18]

## What a fuel price puts into the regional cost stack

- At the study heat rate of 10 GJ/MWh, the Sydney gas tier averaged A$209.0/MWh in 2022 and A$128.7/MWh in 2025.
- Outside 2022 the middle four fifths of the daily Sydney premium to Victoria ran from -A$0.24 to A$1.56/GJ. The corresponding mean gas-tier difference was A$6.55/MWh.
- The renewable offer proxy ranged from -A$64.25 to -A$2.90/MWh. The NSW coal reference stayed at A$80/MWh in the base case. [26] [27] [28]

A daily gas purchase, an export tonne of coal and a renewable certificate are not interchangeable quotations. The gas input can be translated directly into a running cost once the heat rate is specified. An export coal quotation still needs a domestic delivered price and a plant conversion rate. A certificate, in contrast, represents revenue attached to eligible renewable generation, so it enters the stylised offer with a negative sign. [29] [30] [31] [21]

> [!MECHANISM] **Rank prices, accumulate available MW**
>
> Put each non-empty tier on the same A$/MWh basis. Sort by the assumed offer and add the available megawatts until the sum covers demand after observed battery output. The price of that last tier is a regional, no-trade reference. Nothing in the calculation requires the actual regional reference price to equal it. [21] [32]

### Gas: separate the common price move from the regional basis

![Exhibit 25. Gas costs can move together across regions without giving either a large relative advantage](figures/exhibit-17.png)

*Exhibit 25. Gas costs can move together across regions without giving either a large relative advantage. Daily A$/GJ × 10 GJ/MWh, by month, October 2021 to June 2026. Ribbon is within-month dispersion, not a forecast interval. [33] [29]*

The Sydney tier on the worked evening starts with A$19.5044/GJ multiplied by 10 GJ/MWh, or A$195.04/MWh before rounding. The daily observations are ex-ante hub prices for Sydney, Brisbane and Adelaide and the beginning-of-day Victorian gas price. Tasmania takes the Victorian reference by assumption. These are hub quotations, not evidence of what an individual unit paid for fuel, transport or a start. [32] [29] [26]

**Exhibit 26. The regional gas basis is a matched-day difference, not a second outright gas price**

| Period | Hub less Victoria | Days | P10 | Median | P90 | Mean A$/MWh |
| --- | --- | --- | --- | --- | --- | --- |
| 2022 | Adelaide | 365 | -0.90 | 1.14 | 4.46 | 15.81 |
| 2022 | Brisbane | 365 | -2.33 | 0.68 | 3.76 | 6.80 |
| 2022 | Sydney | 365 | -1.50 | 0.72 | 3.53 | 8.38 |
| Other years | Adelaide | 1,369 | -0.19 | 0.77 | 1.90 | 8.19 |
| Other years | Brisbane | 1,369 | -0.41 | 0.65 | 2.01 | 7.29 |
| Other years | Sydney | 1,369 | -0.24 | 0.60 | 1.56 | 6.55 |

*Each hub less Victoria in A$/GJ; final column is the mean translated into A$/MWh. Matched days, October 2021 to June 2026. [27] [29]*

If both regional gas tiers are marginal, their relative fuel cost is the daily hub difference times the common heat rate. If coal remains marginal on one side, the relevant comparison is gas against coal instead. In 2025 Sydney averaged A$0.89/GJ above Victoria, while Brisbane averaged A$0.97/GJ above. These are inputs to conditional rankings, not measured effects of gas basis on border flow. [27] [26]

### Coal and certificates: two different reasons not to pass an index straight through

![Exhibit 27. Currency conversion does not turn an export quotation into a domestic power-station cost](figures/exhibit-18.png)

*Exhibit 27. Currency conversion does not turn an export quotation into a domestic power-station cost. World Bank monthly Newcastle FOB coal; US$/t divided by US$/A$ at the monthly exchange rate, October 2021 to June 2026. [34] [30]*

The Australian-dollar export high occurred in September 2022: US$430.80/t divided by 0.6671 US$/A$ gives A$646/t. Domestic contracts and temporary price directions differ from the export basis. The base coal tier is therefore an assumption of A$80, A$70 and A$50/MWh in NSW, Queensland and Victoria. A separate 2022 stress case uses A$120, A$95 and A$50/MWh respectively, not the export-price path. [34] [35] [26]

![Exhibit 28. A lower certificate price moves the assumed renewable offer towards zero](figures/exhibit-19.png)

*Exhibit 28. A lower certificate price moves the assumed renewable offer towards zero. Negative of quarter-end large-scale generation certificate spot price, October 2021 to June 2026. One A$/certificate is mapped to one A$/MWh in the assumption. [28] [31]*

The most negative renewable tier was -A$64.25/MWh in 2022Q3. At the least negative observation, 2026Q1, it was -A$2.90/MWh. The calculation assigns the same quarter-end certificate observation to the whole delivery quarter. It describes a historical incentive for generation, not an intraday bid floor, a vintage available at the start of each day or proof that any observed negative price was certificate-driven. [28] [31]

### A worked merit order: NSW evening supply in price order

**Exhibit 29. How much local capacity is reached at each offer?**

| Tier | A$/MWh | Available MW | Cumulative MW |
| --- | --- | --- | --- |
| Minimum-load coal | -A$11.80 | 3,601 | 3,601 |
| Wind and solar | -A$10.80 | 2,270 | 5,871 |
| Remaining coal | A$80.00 | 3,601 | 9,472 |
| Covered hydro | A$175.54 | 1,847 | 11,319 |
| Covered gas | A$195.04 | 1,574 | 12,893 |
| Uncovered peakers and liquid | A$1,000.00 | 1,140 | 14,034 |

*NSW, 01 July 2025, evening block mean MW, base hedge case. Non-empty tiers only. The final tier is a ranking convention, not a market price forecast. [32] [26]*

At 12,389 MW of demand after batteries, the block-average ladder reaches covered gas at A$195.04/MWh. The first 50% of available coal is placed one dollar below renewables to represent minimum stable running. The remaining coal is priced at fuel cost. Hydro in the evening is priced at 90% of gas; outside the evening it is the regional coal reference plus A$10/MWh, using Victoria as the reference for South Australia and Tasmania. [32] [26] [21]

Only the assumed covered 75% of gas and hydro capacity enters at its reference cost. Uncovered peakers and liquid fuel enter the last tier at A$1,000/MWh; a local shortfall is given the same label. That nominal price identifies a state, not the amount of a cap payout. Ranking the block means illustrates the arithmetic, whereas the underlying study ranks each hour separately before summarising it. An expensive hour can therefore affect the mean marginal cost without changing the most common technology. [32] [21]

### What the cost basis contributes to valuation

> [!TAKEAWAY] **Keep the ranking separate from the payoff**
>
> The gas and certificate series put historical days on comparable input bases. For swaps compare the two observed regional prices; for cap-cap spreads compare only the excesses over A$300/MWh. For SRA units compare the actual directional cash as well as the ranking. A fixed NSW coal premium can make a northward flow look natural without identifying its cause or its value. [26] [36] [3] [1]

The rank excludes actual offer bands, start costs, water inventories, battery opportunity values and interconnector constraints. A quoted gas day and a quarter-end certificate are inputs at different frequencies, not a contemporaneous forward curve. No hedge size or fair auction price follows from this ladder alone. [21] [37] [32]

## Who actually set the price?

- Between 2021Q4 and 2026Q2, battery weight in the NSW energy price rose from 3.0% to 50.4% including FCAS-linked setting. On energy offers alone it rose from 0.9% to 46.4%.
- Adding a minimum-load coal tier moved Queensland midday technology agreement from 34.5% to 59.6%. Queensland evening agreement was only 26.6% afterwards.
- In 2025, 46.7% of Victoria-to-NSW residue accrued with no NSW unit contributing setter weight to the NSW price. [38] [39] [40]

Most of the energy in a region can come from coal while the price of its next increment is set by hydro elsewhere. A historical dispatch mix therefore cannot identify the marginal offer. The local cost stack asks which assumed tier covers the last megawatt if the region supplies itself; the dispatch engine reports what contributes to a regional energy price given the actual offers, interregional transfers and other requirements. Comparing their technologies tests a specific simplification, not whether the engine dispatched the wrong plant. [21] [41] [42]

> [!MECHANISM] **Count contributions, not names or megawatt-hours**
>
> For each priced region and interval the study takes the absolute reported increase attached to each setter record and divides by the total absolute increase. It then allocates that weight to the recorded unit’s technology. Several records can share an interval, so half the weight is not the same as being the sole setter half the time. A match means the same technology, not the same unit, bid or price. [41] [42] [21]

### A battery can affect an energy price without selling the marginal energy offer

![Exhibit 30. The rise in battery setting survives the energy-offer restriction](figures/exhibit-20.png)

*Exhibit 30. The rise in battery setting survives the energy-offer restriction. Quarterly hour-weighted means of block shares, October 2021 to June 2026. Both series concern energy prices. The denominator changes for the energy-only series. [38] [41]*

The all-record measure includes contributions to the energy price through co-optimisation with frequency control ancillary services (FCAS). Reserving capacity for a service can change the incremental cost of supplying energy. The restricted series counts battery weight from energy offers relative to all energy-offer weight within the block. Subtracting the two curves therefore does not give the percentage of total weight contributed by battery FCAS offers. [38] [41] [20]

**Exhibit 31. The endpoint comparison extends beyond NSW and Queensland**

| Priced region | 2021Q4 all | 2021Q4 energy only | 2026Q2 all | 2026Q2 energy only |
| --- | --- | --- | --- | --- |
| NSW | 3.0% | 0.9% | 50.4% | 46.4% |
| QLD | 2.4% | 0.6% | 49.2% | 44.8% |
| VIC | 4.5% | 2.3% | 41.5% | 39.2% |
| SA | 5.7% | 3.8% | 43.1% | 40.3% |
| TAS | 3.0% | 0.5% | 8.0% | 5.2% |

*Battery share of regional energy-price setter weight, 2021Q4 and 2026Q2. Tasmania can be priced by mainland units. These are not local battery generation shares. [38]*

Queensland moved from 2.4% to 49.2% on the inclusive measure and from 0.6% to 44.8% on energy offers. In NSW the endpoints also coincided with a change in mean battery discharge availability from 6 to 1,094 MW. These quantities need not move proportionately: the former is marginal weight at a priced node, the latter is physical availability within the region. The association cannot identify the price effect of the additional capacity. [38]

### Where the assumed local order agrees, and where it misses

![Exhibit 32. The minimum-load assumption improves the midday classification, not the evening one](figures/exhibit-21.png)

*Exhibit 32. The minimum-load assumption improves the midday classification, not the evening one. Exact assumed and observed fuel match as a percentage of weighted observations, October 2021 to June 2026. Before and after refer to adding the coal minimum-load tier. [39] [42]*

Offering 50% of available coal below renewables makes a different technology marginal when demand is low but coal remains running. The midday gain was 25.1 percentage points in Queensland and 20.1 points in Victoria. The largest absolute evening change on the mainland was 2.6 points. Tasmania is a useful contrast: a hydro-heavy system can match technology frequently without matching the marginal water value. [39] [21]

![Exhibit 33. On evenings assigned to gas, hydro carries more observed weight than gas in every mainland region](figures/exhibit-22.png)

*Exhibit 33. On evenings assigned to gas, hydro carries more observed weight than gas in every mainland region. Hourly assumed tier matched to individual five-minute price records within evening blocks, October 2021 to June 2026. Selected technologies, not intended to sum to 100%. [43]*

In NSW gas-classified evening hours, hydro accounted for 9,709.0 of 23,531.0 interval-equivalents, or 41.3%. Gas itself contributed 20.8% and batteries 19.9%. Stored water and stored electricity can reflect the value of waiting to generate. The stack links evening water value to gas and incorporates batteries through net demand rather than an offer tier, so it cannot represent those choices directly. [43] [21]

### The location of a setter is not the location of a binding border

**Exhibit 34. A local technology match and a local setter are separate tests**

| Priced region | Local weight | Match given local | Match given no local unit |
| --- | --- | --- | --- |
| NSW | 39.2% | 38.0% | 27.2% |
| QLD | 53.6% | 32.2% | 20.2% |
| VIC | 40.4% | 43.8% | 18.7% |
| SA | 32.2% | 43.0% | 9.6% |
| TAS | 63.7% | 95.6% | 12.7% |

*Evening setter weight, October 2021 to June 2026. The second and third percentages are technology-match rates within each location category. Non-local includes interconnector, generic and unregistered records where no local unit is identified. [44] [42]*

Only 39.2% of NSW evening weight was attached to a registered NSW unit. Within that local subset, 38.0% matched the assumed technology, against 27.2% elsewhere. Local plants can offer well away from the modelled fuel cost; a remote hydro plant can happen to match the technology predicted by a local ladder. The location flag alone therefore neither validates nor invalidates the ladder. [44]

![Exhibit 35. NSW import pools still earned when the NSW setter weight was entirely non-local](figures/exhibit-23.png)

*Exhibit 35. NSW import pools still earned when the NSW setter weight was entirely non-local. Annual shares, October 2021 to June 2026. The dashed line counts intervals with zero local NSW weight, the solid lines sum each directional pool’s recorded cash in those intervals. [40] [45]*

An identified remote unit indicates a price connection to at least one neighbour, not necessarily the same connection that earned the residue. In 2025, 59.5% of NSW intervals had no local setter weight. Victoria-to-NSW earned A$51.4 million of A$109.9 million in those intervals; Queensland-to-NSW earned 44.6% of its cash there. The zero-local screen is a registration test, not proof that every contributing record names a generator in another region. [40] [41]

### What setter evidence contributes to valuation

> [!TAKEAWAY] **Use the setter to qualify the analogue, not to price the trade**
>
> A battery or hydro setter flags a margin where stored-energy value can matter; it does not specify the level of either regional price. A swap needs their signed difference, a cap-cap spread their difference above strike, and a settlement residue auction unit also needs transfer in the paying intervals. Do not throw away a positive-cash interval solely because the destination setter was remote. [43] [40] [3] [1]

Mainland agreement ranged from 20.3% to 59.6% across region and block, weighted by reported contributions rather than by cash. This measures classification, not the error in a price estimate. Neither the simplified offer ladder nor NEMDE’s setter records reveal a battery’s state of charge, a hydro owner’s water valuation, or the counterfactual price absent its offer. [39] [42] [21]

## Natural against observed flow: a signed test at the border

- On the Victoria-to-NSW route the cost ranking and mean flow agreed in 71.1% of day-blocks. Those blocks accounted for 93.8% of positive directional residue.
- A positive NSW cost premium of more than A$5 and up to A$50/MWh coincided with median flow of 297 MW towards NSW. The middle four fifths ranged from -166 to 689 MW.
- In the reverse pool, NSW to Victoria, 26.0% of positive cash accrued on counter-natural blocks. The same physical classification therefore carries different financial weight in each direction. [46] [47]

A local offer ladder gives each region a reference cost without interchange. Subtract the origin reference from the destination reference: a positive result favours imports to the named destination, while a negative result favours exports from it. The observed side of the comparison is mean signed transfer across the border, not a regional price spread or an interconnector limit. Both the costs and the flow refer to the same operating block. [21] [36]

> [!MECHANISM] **A balanced cost comparison can still have substantial flow**
>
> Within ±A$5/MWh the study assigns no natural direction. Outside this band the label is consistent if the signs of the cost difference and observed flow agree; a different sign is counter-natural. Reversing the route reverses both signs and leaves agreement unchanged. It does not preserve cash, because each direction has its own settlement pool. [21] [36] [1]

### How does signed transfer vary with the size of the cost difference?

![Exhibit 36. Larger positive NSW cost gaps tend to coincide with northbound flow, but the ranges overlap](figures/exhibit-24.png)

*Exhibit 36. Larger positive NSW cost gaps tend to coincide with northbound flow, but the ranges overlap. Complete Victoria and NSW day-blocks, October 2021 to June 2026. P10, median and P90 of signed block-mean flow; bins have unequal widths and equal visual spacing. [46]*

For the 1,083 blocks with NSW dearer by more than A$50 through A$250/MWh, median northbound flow was 557 MW. That was not an export capability: the middle four fifths ran from 10 to 912 MW. In the smaller positive-premium bin the lower decile was already southbound. The same sign of regional cost difference can coexist with different constraint sets, neighbouring trades and storage decisions. [46] [21]

**Exhibit 37. The same cost bins have different transfer implications on different paths**

| Cost gap (A$/MWh) | VIC to NSW: n / positive | QLD to NSW: n / positive | VIC to SA: n / positive |
| --- | --- | --- | --- |
| <−250 | 43 / 32.6% | 79 / 13.9% | 28 / 0.0% |
| −250 to <−50 | 256 / 25.0% | 325 / 37.2% | 502 / 5.0% |
| −50 to <−5 | 472 / 43.2% | 1,060 / 44.9% | 577 / 8.7% |
| −5 to +5 | 547 / 56.5% | 824 / 74.6% | 573 / 23.7% |
| >5 to 50 | 2,631 / 78.9% | 2,239 / 90.0% | 931 / 50.9% |
| >50 to 250 | 1,083 / 90.2% | 490 / 99.2% | 1,394 / 78.3% |
| >250 | 167 / 94.0% | 182 / 100.0% | 1,194 / 96.4% |

*Complete day-blocks, October 2021 to June 2026. Each cell gives count and percentage with positive mean flow towards the named destination. Reverse directions are not independent observations. [46]*

The balanced category is a cost convention and not a zero-flow prediction. Of 547 balanced Victoria-to-NSW blocks, 56.5% had positive mean flow towards NSW. Conversely, a strongly positive cost gap can reflect an arbitrary local scarcity-tier price rather than a proportionately strong transmission opportunity. Nothing in this ranking clears a network or imposes its operating limits. [46] [21]

### Why frequency and directional cash give different answers

![Exhibit 38. The reverse pools earn a different share on the same counter-natural blocks](figures/exhibit-25.png)

*Exhibit 38. The reverse pools earn a different share on the same counter-natural blocks. Mainland, October 2021 to June 2026. Block share weights each block once; cash share weights it by its positive five-minute directional residue. [47]*

On the Victoria-to-NSW pool the 953 counter-natural blocks carried 3.7% of cash. Seen from the NSW-to-Victoria pool, the same blocks carried 26.0%. Part of the asymmetry is built into the local cost comparison: NSW coal is fixed at A$80/MWh against A$50/MWh in Victoria. A ranking that often points towards NSW can agree with profitable northbound trade while missing profitable southbound intervals. [47] [26] [36]

**Exhibit 39. Does agreement still concentrate cash after separating 2022?**

| Direction | 2022: consistent blocks | 2022: consistent cash | Other: consistent blocks | Other: consistent cash |
| --- | --- | --- | --- | --- |
| VIC to NSW | 71.8% | 90.0% | 71.0% | 95.6% |
| NSW to VIC | 71.8% | 57.7% | 71.0% | 47.9% |
| QLD to NSW | 68.3% | 91.3% | 68.0% | 89.9% |
| NSW to QLD | 68.3% | 74.2% | 68.0% | 84.6% |
| VIC to SA | 71.9% | 96.3% | 72.1% | 96.9% |
| SA to VIC | 71.9% | 65.0% | 72.1% | 75.8% |

*Complete mainland blocks, October 2021 to June 2026. Consistent cash is a share of all cash in that direction and year sample, not just cash on active-flow days. [47]*

On the northbound Victorian pool the share of cash on consistent blocks was 90.0% in 2022 and 95.6% outside it. On the reverse pool, counter-natural cash represented 38.7% in 2022 against 24.2% otherwise. The stress year changes the magnitude but does not create the entire reverse-direction exposure. These are separate historical denominators, not two estimates of a fixed trading probability. [47]

### A counter-natural evening that still paid the southbound pool

The example is the middle positive-cash observation among 98 non-2022 evenings where the cost ranking pointed towards NSW and mean flow ran towards Victoria. On 02 August 2025, Victoria’s mean assumed marginal cost was A$117.64/MWh against A$131.76/MWh in NSW. The destination-minus-origin gap was -A$14.11/MWh, outside the balanced band. Even so, mean flow was 96 MW from NSW into Victoria. [48]

![Exhibit 40. Within a counter-natural evening, neither price separation nor signed flow was constant](figures/exhibit-26.png)

*Exhibit 40. Within a counter-natural evening, neither price separation nor signed flow was constant. NSW and Victorian prices and signed flow to Victoria, 02 August 2025. Negative MW is flow towards NSW. The download includes the cash in each interval. [49] [48]*

At 19:40 NEM time, the highest-cash interval, NSW cleared at A$166.83/MWh and Victoria at A$205.53/MWh. Flow towards Victoria was 276 MW, and the ledger credited A$914.94 to the southbound pool. The evening average spread was -A$1.77/MWh. Averaging prices first discards which intervals paid and how much volume moved then. [49] [48]

**Exhibit 41. One evening, three different units of account**

| Position or ledger | Calculation basis | Evening amount |
| --- | --- | --- |
| Directional pool | Sum of positive interval cash | A$4,671.35 |
| One SRA unit | 0.07692% of the pool | A$3.59 |
| Long 1 MW swap spread | Signed price difference × interval hours | -A$8.86 |
| Long 1 MW cap-cap | Signed excess difference × interval hours | A$0.00 |

*NSW to Victoria, 02 August 2025, 5 hours. A long spread receives the Victorian leg and pays NSW. Unit cash is before auction cost or fees. [48] [49] [1]*

The SRA unit earned A$3.59 while the fixed-MW swap spread returned -A$8.86 over the same evening. The cap-cap leg contributed A$0.00: it only compares the two price excesses, not the volume crossing the border. This is a deliberately conditional example, not the return of an unselected evening or the cost of putting on either hedge. [48] [49]

### Using a directional ranking without mistaking it for a hedge

> [!TAKEAWAY] **Keep three signs on the blotter**
>
> Record the sign of the assumed cost gap, the sign of actual flow and the sign of the traded price difference separately. The swap spread follows the third; the cap-cap spread follows the difference of the two excesses, which can be zero even with substantial transfer. The long SRA depends on the paying direction and interval cash. Selling the destination-minus-origin cap-cap receives the origin excess and pays the destination excess, not the other way round. [36] [3] [1] [48]

The natural sign uses the mean of hourly local stack costs, not the observed difference in regional prices or a secure physical transfer capability. A mean flow can conceal reversals within the block, and the extreme cost bins can include the nominal scarcity tier. Nothing here identifies an individual binding equation, actual fuel offer or counterfactual dispatch. The counts and the 2022 split describe the sample; neither is a forecast. [36] [21] [46]

## What a regional state contributes to an SRA unit

- NSW reached the assumed scarcity tier on 6.9% of evenings. Those evenings earned 17.3% of all Queensland-to-NSW unit cash, against 4.2% from Victoria into the same market.
- On April to June evenings the largest Queensland contribution was gas at origin and scarcity in NSW: 52 evenings at A$997 per unit, or A$114 averaged over every evening, including other states.
- Queensland hydro against NSW gas earned A$1,775 per unit on average but only A$59 at the median. The mean describes accumulated cash, not a typical comparable evening. [50] [51]

A destination with little spare capacity can pay a high price without generating much residue on a particular import path. The origin may also be short, or power may be leaving rather than entering the destination when the price separates. To keep those possibilities visible, each evening gets two labels: the assumed marginal technology at the origin and the assumed marginal technology at the destination. Cash is then measured independently from settlement, not imputed from the difference between two assumed fuel costs. [52] [3] [1]

> [!MECHANISM] **Count occurrences before valuing the class**
>
> For Queensland gas against NSW scarcity, 52 of 455 April to June evenings fell in the class. Multiplying 11.4% by its conditional mean of A$997 gives A$114 per unit per calendar evening. Add that product across classes to recover the historical evening mean. The other classes are not zero-value days; they enter through their own products. [51]

### The same NSW state did not pay the two import routes equally

![Exhibit 42. Two import units face the same NSW evening](figures/exhibit-27.png)

*Exhibit 42. Two import units face the same NSW evening. A$ per unit per evening, all seasons, October 2021 to June 2026. Each pair uses identical dates; this is not pool cash. [50]*

On the identical 119 scarcity evenings, the cap band contributed A$723 per Queensland unit and A$141 per Victorian unit. Excluding the crisis year, total conditional cash was A$907 and A$160, respectively. The units have different proportions, origin prices and transfers. Neither the common demand centre nor the scarcity label fixes the difference between them. [50] [3]

### Which pairs accounted for the evening mean?

![Exhibit 43. Frequency changes the rank of the joint states](figures/exhibit-28.png)

*Exhibit 43. Frequency changes the rank of the joint states. April to June evenings. Three largest contributions per route; omitted classes remain in the denominator. All classes and both sample windows are downloadable. [51]*

The leading Victorian pair, brown coal → hydro, contributed A$13 per calendar evening, of which A$12 came from the energy band. Queensland hydro against NSW gas paid more per occurrence than the Queensland leader, but occurred on only 3.5% of evenings. Its contribution was therefore A$62, below the A$114 from Queensland gas against NSW scarcity. Ranking by the largest payment alone gives a different answer to the question of what supported the unit. [51]

![Exhibit 44. A class mean can lie beyond its ninetieth percentile](figures/exhibit-29.png)

*Exhibit 44. A class mean can lie beyond its ninetieth percentile. A$ per unit on observed class evenings, April to June. Percentiles describe the outcomes, not confidence intervals for the mean. [51]*

For the 16 hydro-against-gas evenings from Queensland, the tenth to ninetieth percentile ran from A$11 to A$730. A few larger observations are enough to put the arithmetic mean above the upper end of that range. The median describes an ordinary occurrence better, but replacing the mean with it in the attribution would discard real settlement receipts. Small classes can have a precise historical sum and still offer very little evidence about the next occurrence. [51]

![Exhibit 45. Similar calendar quarters contained very different scarcity evenings](figures/exhibit-30.png)

*Exhibit 45. Similar calendar quarters contained very different scarcity evenings. Sum of actual cap-band unit receipts on April to June evenings only. The rest of each quarter's receipts are excluded. [53]*

The Queensland evening cap band was not primarily a crisis-year result. 2024 and 2025 supplied 95.4% of its April to June total, compared with A$3,354 in 2022 and A$0 in 2026. For VICNSW the 2022 April to June evenings alone paid A$8,295 in that band. Excluding 2022 is a useful check, but it does not remove concentration in other years. [53]

### A representative day represents the physical class, not the payout

**Exhibit 46. Follow both import paths on the class-centre dates**

| Selected for | Evening | Route | Origin → NSW | Flow MW | Swap A$/MWh | Cap-cap A$/MWh | Cash A$/unit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | 23 Jun 2024 | VICNSW | gas → cap | 669 | 41.55 | 32.34 | A$50.34 |
| QLDNSW | 23 Jun 2024 | QLDNSW | gas → cap | 605 | 13.75 | 7.90 | A$47.56 |
| VICNSW | 24 Apr 2025 | VICNSW | brown coal → hydro | 68 | 4.69 | 0.00 | A$1.23 |
| VICNSW | 24 Apr 2025 | QLDNSW | gas → hydro | 47 | -4.68 | 0.00 | A$0.61 |

*Representative evening of the largest frequency-weighted class on each route. Flow is the block mean, positive into NSW. Cash is the sum of interval receipts for one unit. [54] [52]*

On 23 June 2024, the evening closest to the Queensland class centre earned A$47.56, against the class mean of A$997. The corresponding Victorian example on 24 April 2025 earned A$1.23, against A$126. The selection minimises distance to the class centre on standardised regional spare margins, gas costs and demand. It uses neither payout nor trade direction, so a large gap between the selected day and the cash average is informative, not a failed match. [54] [51]

### Reading the state across an SRA unit, a swap and a cap-cap spread

The swap spread is the difference between regional prices averaged over the same hours, whether or not the border carries power. The cap-cap spread isolates destination excess above A$300/MWh less origin excess above that strike. On the representative Queensland evening the swap spread was A$13.75/MWh; removing the A$7.90/MWh cap-cap component leaves A$5.86/MWh. That arithmetic is exact for the price spread. It is not a subtraction of two per-unit SRA cash amounts. [54] [3]

> [!TAKEAWAY] **Use the historical class for three different questions**
>
> For an SRA unit, retain incidence, conditional cash and the distribution on each path. For a swap spread, retain signed prices in every interval, including reverse spreads. For a unit hedged by selling the cap-cap spread, the hedge pays the destination excess and receives the origin excess: a destination spike with little import flow can cost more on the hedge than the unit earns. [52] [3] [1]

These are classifications of realised days, not measurements of the actual marginal offer or probabilities assigned before delivery. Block averaging can hide a flow reversal in the precise interval that set the payout. Neither a representative day nor the spread of historical outcomes establishes an auction valuation, a hedge ratio or a future frequency. [52] [54]

## Who carries the exposure when an import path earns residue?

- NSW AGL had 2,385 MW available against 790 MW of estimated retail. After assumed swaps and caps its residual moved from 183 MW under low cover to -757 MW under full cover; neither endpoint is an observed trading position.
- Outside 2022, Victorian AGL generated 3.46 times its estimated retail load during cheap hours. NSW Snowy Hydro's corresponding ratio was -0.35, reflecting net consumption rather than generation in those hours.
- QLDNSW evening cap-band residue averaged A$251,042 for the shortest third of NSW positions and A$817 for the longest. These are whole-pool amounts; the longest third was still net short at -1,140 MW. [55] [56] [57]

A retailer owes its customers electricity at their contracted terms while buying load at the regional spot price. Generation in the same region can offset some of that price exposure, but capacity that could run is not necessarily energy that did run. The dispatch record gives available and cleared megawatts for each unit. It does not identify the customer book, swaps, caps, bilateral power purchases or SRA units belonging to its registered participant. [58] [23] [59]

> [!MECHANISM] **Build the residual in megawatts, not dollars**
>
> Start with available generation, subtract estimated retail, then subtract assumed coal-backed swaps and gas- or hydro-backed caps sold. For AGL in NSW the base case gives approximately 2,385 − 790 − 1,999 − 0 = -405 MW, before rounding. This is capacity left after assumed obligations, not spot P&L: a sold cap only pays out above its strike. [55] [58]

### How much of the position is observed?

Retail megawatts are estimated from each portfolio's small-customer share times 45% of regional demand. Where financial-year shares are unavailable the nearest published year is used; customer counts are not metered customer consumption. A retail-only book remains in the calculation: Alinta in Queensland had 0 MW of mean cleared generation against 259 MW of estimated demand. Dropping it because no local generator ran would understate the region's short exposure. [59] [55] [58]

![Exhibit 47. The sign of a regional book can change under alternative hedge assumptions](figures/exhibit-31.png)

*Exhibit 47. The sign of a regional book can change under alternative hedge assumptions. Hour-weighted NSW means, 2025Q3 to 2026Q2. Assumed swap / cap cover of eligible availability: low 60% / 60%; base 85% / 75%; full 100% / 100%. Negative is short. [55] [58]*

Raising assumed cover does not change either the plant or the load. For Snowy Hydro in NSW, the residual falls from 688 MW in the low case to -466 MW in the full case because hydro capacity is assigned to sold caps. Alinta in the same region stays at -68 MW: without an eligible local plant there is no assumed hedge to scale. The cases isolate this dependence on hedge assumptions; they are not probabilities, confidence bounds or evidence that a particular contract was sold. [55] [58]

### Cleared generation provides an independent physical comparison

![Exhibit 48. Who generated more than their estimated retail load when prices were low?](figures/exhibit-32.png)

*Exhibit 48. Who generated more than their estimated retail load when prices were low?. Mean MW in matched hours below A$50/MWh outside 2022, October 2021 to June 2026. Signed cleared dispatch includes charging and pumping. Selected contrasting books; all books are downloadable. [56] [60]*

During cheap hours outside 2022, AGL's Victorian units cleared 1,538 MW against estimated retail of 444 MW. Snowy Hydro in NSW cleared -125 MW net against 354 MW of estimated retail: pumping adds to the portfolio's physical purchase rather than covering customer load. A low ratio therefore need not indicate a failed hedge. It may describe a storage portfolio buying energy in cheap hours, a retailer with few local plants, or contracts outside this record. [56] [60]

**Exhibit 49. A pooled output ratio and a typical quarter answer different questions**

| Region | Portfolio | 2022 pooled | Other years pooled | Quarter P10 to P90 | Other years, cheap hours |
| --- | --- | --- | --- | --- | --- |
| NSW | AGL | 3.40 | 2.08 | 1.74 to 2.76 | 7,767 |
| NSW | Snowy Hydro | -0.45 | -0.35 | -0.69 to -0.08 | 7,767 |
| QLD | Alinta | 0.00 | 0.00 | 0.00 to 0.00 | 9,303 |
| QLD | Origin | 0.08 | 0.06 | 0.03 to 0.08 | 9,303 |
| VIC | AGL | 3.94 | 3.46 | 3.07 to 3.86 | 15,760 |
| VIC | EnergyAustralia | 3.25 | 3.00 | 2.64 to 3.36 | 15,760 |

*Cleared output divided by estimated retail load in hours below A$50/MWh. Pooled ratios use matched hours; percentile range is across quarterly ratios outside 2022. [56]*

Pooling the hours answers how much load the output covered in aggregate; each quarter's contribution depends on how many qualifying hours and megawatts of retail load it contained. Giving each quarter an equal place in the distribution instead puts the middle range for Victorian AGL at 3.07 to 3.86 times its retail estimate. Neither calculation identifies the bought or sold contracts. In particular, the gap between output and retail in cheap hours says little about dispatch during a destination price spike. [56]

### Participation in a binding equation has a direction

The northbound Victorian voltage-stability equation ranked first in the energy band: 33.2% of the direction's energy-band residue coincided with it setting the limit in the constraint window. AGL accounted for 12.7% of the equation's absolute generator weight, not that share of the money. The ranking counts directional residue when an equation sets the bound, not shadow rent; if the leader has no generator terms the study retains it and examines the next equation. On QLDNSW the leading frequency equation contained no generator terms but coincided with 24.4% of energy-band cash. [61]

![Exhibit 50. Absolute involvement conceals opposing effects on the same transfer bound](figures/exhibit-33.png)

*Exhibit 50. Absolute involvement conceals opposing effects on the same transfer bound. 2026-06 published northbound Victorian equation, signed sensitivity times registered unit MW, grouped by participant. Scale only: not actual dispatch, simultaneous feasible movements or a change in the reported limit. [62] [23] [61]*

Solving the equation for northbound flow gives a local slope equal to minus the unit coefficient divided by the interconnector coefficient. Holding all other terms fixed, an additional MW from Murray raises this particular bound by 0.473 MW, while an additional MW from the largest negatively weighted unit lowers it by 0.550 MW. AGL had both signs: 315 MW of positive nameplate-weighted involvement and -37 MW of negative involvement. Another equation can become limiting before either movement is realised; absolute weights alone say nothing about the sign of a dispatch change. [62] [61]

### Shorter destination books coincide with, but do not explain, scarcity

![Exhibit 51. Ranking evenings by the destination book also ranks cap-band receipts](figures/exhibit-34.png)

*Exhibit 51. Ranking evenings by the destination book also ranks cap-band receipts. Whole directional pools, not unit cash, October 2021 to June 2026. Within-season ranks are pooled across years. Both NSW import routes share the same NSW rankings. [57]*

The shortest NSW third averaged -1,999 MW, compared with -1,140 MW for the longest. QLDNSW cap-band separation occurred in 10.4% of the intervals in the short group but 0.07% in the long group. A different composition matters in SA: 36.7% of short evenings came from 2022, whereas 79.8% of long evenings came from 2024 onward. Ranking within season controls for the calendar quarter, not for changing plant ownership, availability, demand or year. [57] [58]

**Exhibit 52. A rank based only on NSW demand also separates QLDNSW evening receipts**

| Sample | Demand third | Evenings | Mean demand MW | Mean cap-band pool A$ |
| --- | --- | --- | --- | --- |
| 2022 | Lower | 122 | 8,066 | A$310 |
| 2022 | Middle | 120 | 8,851 | A$4,470 |
| 2022 | Upper | 123 | 9,839 | A$58,318 |
| Outside 2022 | Lower | 456 | 7,990 | A$2,420 |
| Outside 2022 | Middle | 454 | 8,821 | A$130,743 |
| Outside 2022 | Upper | 458 | 10,146 | A$303,629 |

*Independent demand thirds within calendar quarter of year, calculated separately in each sample. These are not the same memberships as the position thirds. Total directional cap-band A$ per evening. [63]*

Retail load enters the residual with a minus sign, so a high-demand evening makes an unchanged generation and contract book look shorter. Outside 2022, sorting on demand alone puts average QLDNSW cap-band pool cash at A$303,629 in the highest third and A$2,420 in the lowest. This alternative sort is not an estimate of the effect of the book after controlling for demand. It demonstrates why the position gradient cannot by itself distinguish a commercial decision from common exposure to system conditions. [63] [58]

### Match the hedge to the obligation, not to the portfolio name

> [!TAKEAWAY] **Separate regional price risk from transfer risk**
>
> A retail short in NSW is exposed to the NSW price. A swap spread buys a regional price difference for contracted megawatts, not the NSW price alone. An import SRA unit pays for a share of positive directional residue and can earn little precisely when imports are constrained. Selling the destination-minus-origin cap-cap leg against the unit pays destination excess and receives origin excess: the retail position and the sold destination cap can both require cash in the same event. [1] [57] [3]

No disclosed portfolio holdings link these calculated positions to a specific auction, cap trade, swap trade or dispatch decision. The participant registry is not ultimate equity ownership; registered MW need not be available, and available MW need not clear. The constraint overlap identifies an exposure worth examining, not control of the dispatch solution, evidence of strategic behaviour or a realised hedge return. [23] [58] [61]

## From a view on NSW evenings to a quarter and a hedge

Start with a view that specifies what changes and what stays put. Suppose NSW has more evenings when the assumed stack reaches gas or the cap tier. Keep the seasonal day count, other blocks and each class’s conditional settlement unchanged. Within the evening block increase the frequency of the selected classes and reduce the others in proportion. This describes a different mix of observed days; it is not a dispatch simulation of building or retiring a plant. [64]

> [!MECHANISM] **Reweight days, not megawatt-hours of already averaged spread**
>
> For each block, multiply each class’s share of days by its mean dollars per unit per block. Sum over classes and blocks, then multiply by delivery days. Do not multiply by block hours again: the unit cash already contains its five-minute energy. For a swap or cap, instead average the per-MWh settlement using the delivery hours in each block. [64] [65]

In April–June, increasing the frequency by half moves the NSW gas-or-cap evening share from 45.7% to 68.6%, not up by fifty percentage points. The QLDNSW quarter moves from A$44,067 to A$54,748 per unit; A$10,205 of the change is cash earned during cap-band intervals. The same NSW view moves VICNSW from A$29,245 to A$29,742. The contracts share an importing region; they do not share a distribution of conditional transfers. [66]

![Exhibit 53. A midday renewable state is not a substitute for an evening scarcity state](figures/exhibit-35.png)

*Exhibit 53. A midday renewable state is not a substitute for an evening scarcity state. April–June. The remaining probability in the affected block funds each increase. A zero initial share stays zero. Download includes both bands for every season. [66]*

The slope is the probability transferred times the difference between the target classes’ mean payoff and that of the classes they displace. It can be small even for a large change in probability. A renewable-marginal midday in NSW also differs from a renewable-marginal midday in Victoria: changing the origin rather than the destination can reverse the expected price difference. The calculation neither prices a new generator nor allows an unprecedented class to appear. [66]

**Exhibit 54. The same evening view translated into the other two instruments**

| Route | Base: historical → shifted | Clipped: historical → shifted | Cap-cap: historical → shifted |
| --- | --- | --- | --- |
| QLDNSW | 22.13 → 28.41 | 12.84 → 13.48 | 9.29 → 14.92 |
| VICNSW | 42.74 → 50.45 | 21.39 → 21.39 | 21.35 → 29.06 |

*Mean A$/MWh, NSW minus origin, April–June. Amounts are expected spot settlement under the stated mix, not observed futures quotes. [65]*

The historical frequencies reproduce the seasonal cash means to within 0.27%; the small discrepancy is in July–September, where incomplete dispatch coverage reduces matched days. That reconciliation verifies the units and weighting, not an ability to predict the mix. The same realised class values enter both sides. [65] [25]

![Exhibit 55. Two April–June quarters supplied most of the Queensland pool’s cap-band cash](figures/exhibit-36.png)

*Exhibit 55. Two April–June quarters supplied most of the Queensland pool’s cap-band cash. All five April–June deliveries in the panel. These are gross unit settlements, not class-weighted projections. [11]*

2024Q2 and 2025Q2 contributed 87.0% of that cash. A large sample of five-minute prices has not supplied a large sample of independent April–June scarcity episodes. To test whether one quarter sets the result, omit it, rebuild both the state frequencies and conditional means, and repeat the same tilt. [11] [67]

![Exhibit 56. Leaving one delivery out changes the size of the same view](figures/exhibit-37.png)

*Exhibit 56. Leaving one delivery out changes the size of the same view. Both the historical mix and class values are recalculated. A sensitivity to sample membership, not a confidence interval. [67]*

The Queensland uplift ranges from A$5,940 to A$13,221 per unit across those omissions. That is a range for the change from each reduced sample’s own baseline, not the range of future payouts. A quarter-ahead analyst can disagree separately with the frequency assumption and with the payoff attached to an assumed gas evening. [67]

### A hedge in MW per unit, not dollars per megawatt-hour

Hold one SRA unit and sell 0.25 MW of destination cap minus origin cap. The short spread pays the destination excess and receives the origin excess. Multiply the quarterly average cap difference by actual delivery hours and by 0.25 before subtracting it from unit cash. This is a fixed illustration, not a fitted or recommended hedge size. The same position is deliberately used across routes so different errors cannot be attributed to different sizing. [68]

![Exhibit 57. A short cap spread offsets some quarters and pays alongside the unit in others](figures/exhibit-38.png)

*Exhibit 57. A short cap spread offsets some quarters and pays alongside the unit in others. 0.25 MW sold per unit. All six mainland books, including whole-unit settlements, are downloadable. Premiums and costs excluded. [68]*

In April–June 2022, Queensland’s cap exceeded NSW’s on average: NSW less Queensland was -A$30.34/MWh. The sold spread therefore received A$16,565 per unit over 2,184 delivery hours, alongside A$14,767 of cap-band SRA cash. Both legs can pay because one is signed across every hour and the other is one-sided and tied to flow. This favourable outcome is basis risk too: a change in which region is scarce can reverse the offset. [68]

**Exhibit 58. Read the short spread in each price state**

| Price state | Intervals | Cap-band cash | Settlement on the short cap spread |
| --- | --- | --- | --- |
| NSW only | 18.7% | 76.12% | Pays NSW excess, even at zero flow |
| Both regions | 51.6% | 23.86% | Receives origin price less destination price; either sign |
| Queensland only | 29.8% | 0.02% | Receives Queensland excess |

*Queensland to NSW. Frequency and cash shares are conditional on at least one region above strike. [12]*

> [!TAKEAWAY] **What to compare at the trade date**
>
> For a given delivery quarter, mark the clipped forward spread as the quoted base difference less the quoted cap difference. Compare that with the scenario’s clipped settlement on the same MW and hours. Separately compare the gross SRA scenario with the tranche purchase price, and add the premium received or paid on the cap overlay. Execution spreads, financing, fees and collateral belong in the comparison. Without dated base and cap quotes the book above measures a historical settlement exposure, not a relative-value signal. [69] [2]

## When the physical interconnector and the settlement right change

- Pre-regulation Basslink had two different earning hours. Notional value into Victoria peaked at 17:00 NEM time (A$39.77 per unit-hour); into Tasmania it peaked at 12:00 (A$33.45). Neither series was payable to an SRA holder.
- In 2022, 67.4% of notional Tasmania-to-Victoria cash fell in the cap band, against 12.0% in the reverse direction. Positive directional cash need not follow the sign of the average spread.
- Holding the old dispatch fixed, the loop calculation reduced the VICNSW pool from A$730.9m to A$556.0m over 19 quarters. The largest adjustment, A$164.7m, reallocated pass-through trade; this was not a settled loss. [70] [71] [72]

A physical transfer, a settlement surplus and a tradable claim are different records. Basslink has metered transfers and regional prices before July 2026, but the two regulated directional SRA categories had no delivery entitlement over those historical quarters. Project EnergyConnect presents a different break: physical commissioning on the NSW to South Australia path and a change in how the southern loop's surplus is allocated. Neither event changes what was actually paid under the rules in force in the earlier sample. [73] [74] [75]

> [!MECHANISM] **Reconstruct an interval, then ask whether anyone owned the claim**
>
> For the pre-regulation Basslink calculation, value metered energy at the two regional prices with dated loss shares and marginal losses. Assign positive residue to the direction of actual flow; a negative amount makes no contribution to this positive-only comparison. Divide the accumulated notional pool by 500 illustrative units. A transfer at a quoted spread is neither that loss-adjusted pool nor evidence that a unit existed for delivery. [3] [21] [73] [1]

### Basslink reversed the time of day at which value was earned

![Exhibit 59. The midday peak into Tasmania and evening peak into Victoria occurred on the same cable](figures/exhibit-39.png)

*Exhibit 59. The midday peak into Tasmania and evening peak into Victoria occurred on the same cable. Notional A$ for one unit in each clock hour averaged over 1,734 days, including hours with no receipt, October 2021 to June 2026. [70]*

At the hour of the southbound peak, mean transfer towards Tasmania was 262 MW. At the northbound peak, mean transfer towards Victoria was only 7 MW, yet that hour earned A$39.77 per notional unit. Mean signed flow nets imports against exports across dates, whereas the northbound ledger retains only positive northbound receipts. A few strongly separated intervals can therefore matter more for cash than many hours of moderate flow. [70]

![Exhibit 60. What the northbound notional evening peak was made of](figures/exhibit-40.png)

*Exhibit 60. What the northbound notional evening peak was made of. A$ per notional unit per clock hour, October 2021 to June 2026. Cap band means either endpoint exceeded A$300/MWh in that interval, not an incremental cap payout. [70] [3]*

At 17:00, intervals above the strike at either endpoint contributed A$25.19 of the A$39.77 northbound notional mean. The balance was positive residue from intervals in the energy band. This difference matters for hedging: a band records the entire receipt in the interval, whereas a cap contract settles only the excess of its own regional price above the strike. Even perfect knowledge of which hours paid would not make these interchangeable. [70] [3]

![Exhibit 61. Year and direction change how much notional cash came from scarcity](figures/exhibit-41.png)

*Exhibit 61. Year and direction change how much notional cash came from scarcity. Mean per sampled quarter within each year, October 2021 to June 2026; first and last years are partial. These bars do not include regulated settlement. [71]*

In 2022 the northbound notional unit earned A$7,041 in ordinary-price intervals plus A$14,577 in cap-band intervals per quarter, or A$21,618 in total. The southbound notional unit earned A$30,691, mostly outside the cap band. Excluding that year, the northbound cap share was 36.9% when weighted by notional receipts rather than by year. It is unsafe to take either the crisis-year mix or the final partial year's average as representative of a complete trading history. [71]

### What the first regulated quarter actually paid

**Exhibit 62. A separate delivery quarter supplies settled evidence for Basslink**

| Quarter | Regulated category | Settled intervals | Gross settled pool | Unit share | Gross settled A$/unit |
| --- | --- | --- | --- | --- | --- |
| 2026Q3 | TASVIC | 26,496 | A$1,899,931 | 0.200% | A$3,799.86 |
| 2026Q3 | VICTAS | 26,496 | A$1,355,539 | 0.200% | A$2,711.08 |

*Gross positive pool divided using each dated entitlement; notional history is excluded, and no auction acquisition costs or fees are deducted. [76] [73]*

In 2026Q3 the regulated northbound pool was A$1,899,930.66. Applying the actual unit proportion of 0.200% yields A$3,799.86 per unit. This is gross settled cash, not a reconstructed price-times-flow proxy or a trading return. The entitlement happens to match the notional scaling in the earlier calculation; it does not turn the earlier values into a history of distributions. [76] [73] [71]

### EnergyConnect commissioning changed the physical comparison

![Exhibit 63. Westbound midday and eastbound evening flow during commissioning](figures/exhibit-42.png)

*Exhibit 63. Westbound midday and eastbound evening flow during commissioning. Half-hour medians, 2026-10-01 to 2026-11-22. The windows have unequal lengths; the cutover observation is not a typical week. [77] [74]*

During 18 testing days from 2026-11-05 to 2026-11-22, median transfer was 232 MW westbound at midday but 80 MW eastbound in the evening. Eastbound flow occurred in 12.2% of midday observations and 55.6% of evening observations. Median SA less NSW price was -A$71.89/MWh at midday, so the two midday medians cannot simply be multiplied into an observed cashflow. The change in release stage coincides with different weather and dispatch; it is not an isolated capacity experiment. [77] [10]

Project EnergyConnect introduced a direct path alongside the route through Victoria. AEMO distinguished the October dispatch representation from the November loop settlement start; a later physical testing window is not the rule commencement date. A megawatt entering Victoria from SA and leaving Victoria for NSW is a trade between the net exporter and net importer to the extent that Victoria passes it through. Physical flow past Victoria does not, by itself, identify the SRA category that benefits under loop settlement. [74] [75] [77]

### Changing the allocation while holding the dispatch record fixed

The loop calculation starts with signed residue on the arms, not with a list of independently payable positive arms. If the loop has no positive net surplus there is nothing to distribute to its unit holders. If it does, net regional exports and imports determine provisional directional allocations, with losses reconciled and negative provisional allocations netted against positive amounts. The adjustment changes who receives the pool without requiring a change to either regional reference price. [75] [74]

![Exhibit 64. The same dispatch record produces a different allocation by direction](figures/exhibit-43.png)

*Exhibit 64. The same dispatch record produces a different allocation by direction. Historical 19-quarter comparison, October 2021 to June 2026. Main study period predates loop settlement; direct EnergyConnect transfer is held at zero. The loop bars are calculated, not settled. [72] [75] [2]*

On VICNSW the fixed-dispatch change was -23.9% cumulatively, with individual-quarter changes from -34.6% to -11.4%. Negative-arm netting accounted for A$9.1m of the reduction, pass-through reallocation for A$164.7m, and secondary netting for A$1.1m. The new SA-to-NSW category received a calculated A$217.5m even with no direct physical transfer on EnergyConnect. Net trade can run between those regions via Victoria, which is precisely what a directional arm ledger misses. [72] [75]

Repeating the observed commissioning weeks is a different calculation again. The archived stress case used 18 days and 12 overlapping blocks of 7 days; its VICNSW result was A$7,699 per unit with a tenth-to-ninetieth percentile range of A$6,899 to A$8,549. It uses observed commissioning prices and metered dispatch proxies under loop allocation, not a complete settled loop quarter. Repeating a short sample can compress the range; it supplies neither the probability of that commissioning regime nor evidence of its long-run yield. [78] [77]

### Keep the price hedge separate from the delivery regime

> [!TAKEAWAY] **Match a cash claim to its settlement rules before comparing it with a spread**
>
> For a swap spread, removing destination excess above A$300/MWh less origin excess leaves a clipped regional spread on the same hours. For an SRA unit the positive directional allocation, dated entitlement and transfer all matter. Selling the cap-cap spread pays the destination excess and receives the origin excess; it cannot reverse a reallocation of surplus to another loop category. Keep pre-regulation Basslink notionals, regulated distributions and fixed-dispatch loop comparisons on separate lines. [3] [76] [75]

The Basslink reconstruction does not identify merchant revenue or a pre-regulation holder return. The loop comparison cannot identify how bids, regional prices, losses or dispatch would have changed with a live parallel path. A settled post-change quarter and the appropriate auction cost are needed before interpreting a computed distribution as an investment return; neither an hourly price shape nor a commissioning stress replaces those records. [73] [72] [78]

## What was measured, what was assumed and how to reproduce it

The core sample covers 01 October 2021 to 30 June 2026. The settlement identity checks span 152 direction-quarters. Their largest absolute band-sum error is A$7.5e-09; the largest error in the price decomposition is A$1.8e-12/MWh at the source precision. An accounting identity is necessary before interpreting a sensitivity. It does not test whether coal set the price, a historical frequency will recur or a hedge can be executed. [3] [21]

**Exhibit 65. Keep the unit of observation with the claim**

| Layer | What enters | What does not follow |
| --- | --- | --- |
| Settlement interval | Regional spot, signed border flow, positive directional pool; merchant Basslink is separately notional. | A price difference need not imply a binding equation or an auction payment. |
| Hourly supply | Available and cleared MW in the non-intervention pricing run, dated unit registry and participant. | Availability is not an energy offer, a private hedge or a secure transfer limit. |
| Day and clock block | Midday 10:00–15:00; evening 16:00–21:00; remaining hours grouped together. | The modal technology can hide an expensive five-minute interval in an otherwise ordinary block. |
| Quarter | Dated unit proportions for traded directions; price legs weighted by delivery hours. | A tranche is not a new physical outcome for the same delivery quarter. |
| Beyond the window | Separate October and November commissioning observations. | A historical southern unit cannot be carried unchanged into a new settlement regime. |

*Market calculations use fixed UTC+10 and the beginning of each five-minute interval for calendar assignment. An interval ending at midnight belongs to the preceding trading day in these calculations. [21] [1] [77]*

**Exhibit 66. Inputs to the stylised supply and portfolio comparisons**

| Assumption | Calculation | Where it matters |
| --- | --- | --- |
| Black and brown coal | NSW A$80/MWh, QLD A$70/MWh, VIC A$50/MWh; 50% of available coal placed A$1 below renewables. | A cost ranking across coal regions is partly built into the comparison. |
| Gas and hydro | Hub price × 10 GJ/MWh; evening hydro 0.9 × regional gas cost, otherwise coal reference plus A$10/MWh. | Hub basis is observed; heat rate, transport and the water value at a particular station are not. |
| Wind, solar and batteries | Wind and solar at minus the quarter-end certificate spot. Battery net discharge reduces residual demand; there is no battery offer tier. | A negative renewable offer is economic in this illustration. Storage can still set the observed market price. |
| Coverage | low: 60% coal, 60% peakers; base: 85% coal, 75% peakers; full: 100% coal, 100% peakers. Retail load proxy: customer share × regional demand × 0.45. | Only the covered part of gas and hydro is placed below the cap tier at assumed cost. This is a scenario, not revealed willingness to bid. |
| Price bands | Either price strictly above A$300/MWh defines a cap-band interval. At the strike the excess is zero; no lower price floor. | Cash during such an interval is not the upper-leg payoff on a flat swap. |

*These are declared sensitivities. They do not reveal contract books or actual dispatch offers. [20] [58] [26] [21]*

**Exhibit 67. How closely reconstructed demand matched the comparison panel**

| Region | Months | Mean bias (MW) | Mean absolute error (MW) | Mean monthly error (%) |
| --- | --- | --- | --- | --- |
| NSW | 34 | 33.0 | 33.6 | 0.46 |
| QLD | 34 | 8.6 | 9.0 | 0.15 |
| SA | 34 | 6.4 | 6.4 | 0.52 |
| TAS | 34 | 1.6 | 1.6 | 0.15 |
| VIC | 34 | 45.5 | 45.6 | 0.98 |

*Equal-weighted averages of available region-month checks, not a full-window test or an evaluation of price. [25]*

The dispatch records flag 20 missing hours in 2025-09, left unfilled. The directional ledger has 1,734 dates; the paired state panel has 1,733. For that reason comparisons requiring both regions’ stacks use their own matched denominator, not the larger settlement panel. Good demand reconstruction does not imply that a stylised fuel stack can reproduce NEMDE’s marginal offer. [19] [25]

### Evidence that would change the interpretation

- For price setting and flow: join dated energy offers, storage levels and binding-equation coefficients to distinguish an expensive offer from missing deliverable MW. Aggregate by interval before attributing a pool.
- For portfolios: obtain actual retail load and dated contract disclosures. Check whether the ranking survives conditioning on demand and year before drawing any behavioural conclusion.
- For quarter values: use longer matched history and dated auction-time information for state frequency, not the final observed demand, weather and availability. Keep commissioning regimes separate.
- For a trade: match an auction tranche and delivery hours to dated, executable base and cap quotes. Include contract multipliers, credit, fees and variation margin. Gross spot settlement alone does not identify a premium. [69] [37]

### Reproduction from cached inputs

Restore both release archives at the repository root using the data inventory. With the cached panels and evidence in place, only the last two commands below are needed to publish the report again. The earlier commands are for reconstruction; they are not part of a presentation-only change. The source register records the original archive locations, retrieval times and SHA-256 values, including the gas, coal and certificate sources. The report manifest covers the report, source modules, input panels and downloadable evidence. [79] [19] [80]

```text
python -m nemic.attribution registry
python -m nemic.attribution dispatch
python -m nemic.attribution setters
python -m nemic.attribution context
python -m nemic.attribution analysis
python -m nemic.attribution report
python -m nemic.attribution verify
```

## Sources and downloadable evidence

[1] [AEMO, Guide to settlements residue auction](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/guide-to-settlements-residue-auction)

[2] [Interregional valuation research v3, report and evidence](../interregional_valuation_research_v3/README.md)

[3] [Residue bands by direction, quarter and band, with reconciliation checks](evidence/residue_bands_quarterly.csv)

[4] [Quarterly bridge from a signed average to positive directional pool cash](evidence/report_flow_price_bridge.csv)

[5] [Transfer distribution by destination spread bucket](evidence/report_flow_price_buckets.csv)

[6] [Illustrative lossless five-minute settlement payoffs](evidence/report_payoff_geometry.csv)

[7] [Earlier published figures recomputed on this panel, with flagged differences](evidence/prior_findings_check.csv)

[8] [Held-out quarterly cap hedge residuals](../congestion_drivers/evidence/quarter_ahead_hedges.csv)

[9] [Block-model auction benchmark scores](../congestion_drivers/evidence/quarter_benchmark_scores.csv)

[10] [The conditions behind congestion, congestion-drivers report, December 2026](../congestion_drivers/report.md)

[11] [Quarterly unit cash and spread legs by direction](evidence/report_cap_quarterly.csv)

[12] [Band decomposition by direction and period](evidence/report_band_decomposition.csv)

[13] [Dispatch replay cases and gate results](../congestion_drivers/evidence/replay_catalog.json)

[14] [Concentration of interval cash within each direction and period](evidence/report_interval_concentration.csv)

[15] [Monthly and hourly cash, hours and separation counts](evidence/report_cash_clock.csv)

[16] [Sequential quarter-to-quarter cash bridge by band](evidence/report_cash_change.csv)

[17] [Regional fuel balances for 2022 and the last four quarters](evidence/report_ch04_blocks.csv)

[18] [Below-strike margin bins, evening counts and observed price exceedances](evidence/report_ch04_margin.csv)

[19] [AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256](evidence/report_source_archives.csv)

[20] [Regional stack states by quarter, block and hedge case](evidence/stack_states_quarterly.csv)

[21] [Congestion attribution v1 study specification](../../execution/congestion_attribution_v1/SPEC.md)

[22] [NSW hourly fuel availability and signed output by clock hour](evidence/report_ch04_clock.csv)

[23] [Dated DUID registry with portfolio and fuel](evidence/unit_registry.csv)

[24] [NSW evening demand and margin calculation on the first day of the recent window](evidence/report_ch04_evening.csv)

[25] [Operational demand reconstruction against the drivers panel](evidence/demand_reconstruction.csv)

[26] [Regional offer costs used by the assumed stack, by year](evidence/report_marginal_costs.csv)

[27] [Matched daily regional hub basis to Victoria](evidence/report_ch05_basis.csv)

[28] [Quarterly certificate and assumed offer floors](evidence/report_ch05_floors.csv)

[29] [Daily STTM and DWGM gas prices](evidence/context/gas_daily.csv)

[30] [Newcastle coal export price and the AUD exchange rate](evidence/context/coal_newc_monthly.csv)

[31] [LGC quarter-end spot prices reported by the Clean Energy Regulator](evidence/context/lgc_quarterly.csv)

[32] [Worked NSW evening: ranked offer tiers, megawatts and cumulative supply](evidence/report_ch05_ladder.csv)

[33] [Daily gas-derived offer distributions by hub and month](evidence/report_ch05_gas_months.csv)

[34] [Monthly Newcastle coal in US and Australian dollars](evidence/report_ch05_coal.csv)

[35] [Dated coal, gas, closure and market events](evidence/context/policy_events.csv)

[36] [Natural against observed flow by direction, joint class and relation](evidence/natural_flow_summary.csv)

[37] [Offer data plan and decision gate](../../execution/congestion_attribution_v1/BID_DATA_PLAN.md)

[38] [Battery share of energy-price setter weight under two market conventions](evidence/report_ch06_storage.csv)

[39] [Setter agreement before and after the coal minimum-load tier](evidence/report_setter_agreement.csv)

[40] [Destination-local weight and recorded cash on the two NSW import routes](evidence/report_ch06_remote.csv)

[41] [AEMO, NEMDE market data and daily energy price-setter files](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/)

[42] [Assumed against observed marginal technology by region and block](evidence/setter_confusion.csv)

[43] [Observed fuel and location within each assumed technology and operating block](evidence/report_ch06_mix.csv)

[44] [Local and non-local setter weight and same-technology agreement](evidence/report_ch06_location.csv)

[45] [Residue earned in intervals whose destination setter weight was entirely remote, by direction and year](evidence/remote_setter_residue.csv)

[46] [Signed cost-gap bins and flow quantiles on matched mainland day-blocks](evidence/report_ch07_gaps.csv)

[47] [Day-block frequencies and positive directional cash by sign and year sample](evidence/report_ch07_relations.csv)

[48] [NSW-to-Victoria worked evening, local assumed costs, flow and hedge legs](evidence/report_ch07_case.csv)

[49] [Worked evening: signed five-minute flow, regional prices and positive pool cash](evidence/report_ch07_intervals.csv)

[50] [Day-block values by destination marginal technology](evidence/report_dest_state_values.csv)

[51] [April to June evening class frequencies, conditional cash, quantiles and contributions](evidence/report_ch08_classes.csv)

[52] [Day-block values by direction, season, block and joint class](evidence/state_values.csv)

[53] [NSW import unit cash by band on April to June evenings, by year](evidence/report_ch08_years.csv)

[54] [Paired results on representative evenings for the leading classes](evidence/report_ch08_days.csv)

[55] [Portfolio positions summarised for 2022 and the last four quarters](evidence/report_position_summary.csv)

[56] [Cleared output, estimated retail and quarter-level cover distribution in low-price hours](evidence/report_ch09_cheap.csv)

[57] [Destination gentailer position against flow and residue](evidence/portfolio_flow_relation.csv)

[58] [Portfolio positions by region, quarter and block](evidence/portfolio_positions.csv)

[59] [Retail small-customer shares by portfolio, region and year](evidence/retail_shares.csv)

[60] [Revealed cover by portfolio, region and quarter](evidence/revealed_cover.csv)

[61] [Constraint co-ownership by direction and band](evidence/constraint_coownership.csv)

[62] [Signed unit sensitivities on the leading northbound Victorian energy-band constraint](evidence/report_ch09_terms.csv)

[63] [Independent demand-third comparison of evening NSW import residue by period](evidence/report_ch09_demand.csv)

[64] [Quarter view worked examples for QLDNSW and VICNSW](evidence/quarter_view_examples.csv)

[65] [Quarter view totals by band and spread leg](evidence/report_quarter_view_totals.csv)

[66] [State-frequency sensitivities, with membership and probability checks](evidence/report_frequency_sensitivities.csv)

[67] [April–June sensitivity with each delivery quarter omitted](evidence/report_quarter_influence.csv)

[68] [Historical unit and fixed-MW cap settlements per quarter](evidence/report_cap_book.csv)

[69] [Data extensions: offers, forecasts and executable hedge prices](../../execution/congestion_attribution_v1/DATA_EXTENSIONS.md)

[70] [Pre-regulation notional Basslink hourly cash, signed flow and regional spread](evidence/report_ch11_hour.csv)

[71] [Basslink notional residue by year](evidence/report_basslink_notional.csv)

[72] [Historical pre-loop baseline and fixed-dispatch allocation changes by quarter and category](../interregional_valuation_research_v3/evidence/loop_attribution_waterfall.csv)

[73] [AEMO, final expedited consultation report on Basslink settlements residue auction arrangements](https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/2026/final-report-expedited-consultation-for-the-nem-basslink-30-april-2026.pdf)

[74] [AEMO, Project EnergyConnect market integration settlements stakeholder reference paper](https://www.aemo.com.au/-/media/files/initiatives/project-energyconnect/pec-mi-settlements---stakeholder-reference-paper.pdf)

[75] [AEMC, interregional settlements residue arrangements for transmission loops, final determination](https://www.aemc.gov.au/sites/default/files/2025-09/Final%20determination-%20ERC0386.pdf)

[76] [First full regulated Basslink quarter, gross settled pool and dated entitlement](../congestion_drivers/evidence/quarter_regulated_q3_settlement.csv)

[77] [EnergyConnect commissioning windows](../congestion_drivers/evidence/pec_commissioning_windows.csv)

[78] [Commissioning stress quarter, 2027Q1](../congestion_drivers/evidence/quarter_commissioning_stress.json)

[79] [Data inventory, source registers, archive hashes and restore instructions](../../execution/congestion_attribution_v1/DATA_INVENTORY.md)

[80] [Context source files with bytes and SHA-256](evidence/context/sources.json)

[Download the report manifest and evidence checksums](manifest.json)
