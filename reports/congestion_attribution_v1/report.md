# What drives interregional residue

Regional stacks, fuel costs and portfolio positions against SRA cash, swap spreads and cap-cap spreads in the National Electricity Market, October 2021 to June 2026.

Window **Oct 2021 to Jun 2026** · Five-minute intervals **499,392** · Directions **8** · Day-blocks **41,616**

## Principal findings

1. QLDNSW separated in the cap band in 2.61% of intervals, and those intervals earned 54.1% of its residue from October 2021 to June 2026. VICSA earned 59.1% in the cap band. VICNSW earned 91.8% of its residue below A$300/MWh outside 2022. [11]
2. Batteries rose from 3.0% to 50.4% of NSW NEMDE setter weight between 2021Q4 and 2026Q2, and from 2.4% to 49.2% in Queensland. These shares include energy prices set through FCAS co-optimisation. On energy offers alone the rise was 0.9% to 46.4% in NSW and 0.6% to 44.8% in Queensland. [17]
3. The assumed fuel-cost merit order matched the observed NEMDE setter technology in 20.3% to 59.6% of mainland setter weight, lowest in SA overnight (20.27%) and SA evening (20.34%). [24]
4. Day-blocks whose flow followed the regional cost ranking were 71.1% of VICNSW day-blocks and earned 93.8% of its residue. Counter-natural day-blocks were 18.3% and earned 3.7%. [26]
5. NSW evenings that the assumed stack placed in the cap band were 6.9% of QLDNSW evening day-blocks but earned 17.3% of all QLDNSW residue, A$780 per unit per evening on average. [28]
6. On QLDNSW evenings, the third of day-blocks with the shortest NSW gentailer position carried A$251,042 of cap-band residue per day-block against A$817 for the longest third. The ranking mostly tracks demand. [34]
7. Raising the frequency of NSW gas or cap evenings by 50% lifts the QLDNSW April to June value from A$44,067 to A$54,748 per unit, 95.5% of it in the cap band. VICNSW moves from A$29,245 to A$29,742. The QLDNSW result rests mainly on 2024Q2 and 2025Q2, which earned 87.0% of its April to June cap-band cash. [36] [13]

## What the earlier work established and what it left open

An SRA unit pays its holder a fixed share of the positive settlement residue in one direction for one quarter. Residue accrues in a five-minute interval when the destination price exceeds the origin price and energy flows towards the destination. Three earlier valuation reports and the congestion-drivers report measured that cash, its relation to regional spreads, and how well historical models predicted it. [1] [2] [3]

This study recomputed the earlier headline figures on its own panel before building on them. Most reproduce exactly. The one material difference comes from a definition. The v3 report moved price-coupled intervals, where residue is only loss rent, into a separate loss state. This study keeps those intervals in the energy band because the energy band is what a clipped swap spread prices. [4]

**Exhibit 1. The v3 band shares reproduce once the v3 loss state is used**

| Check | Direction | Published | Recomputed | Difference (pp) | Flagged |
| --- | --- | --- | --- | --- | --- |
| v3 residue share, sub-A$300 band | VICNSW | 80.0 | 85.8 | 5.80 | yes |
| v3 residue share, scarcity band | VICNSW | 13.0 | 14.2 | 1.20 | yes |
| v3 residue share, sub-A$300 band, v3 definition | VICNSW | 80.0 | 80.3 | 0.28 | no |
| v3 residue share, scarcity band, v3 definition | VICNSW | 13.0 | 13.0 | -0.05 | no |
| v3 residue share, sub-A$300 band | QLDNSW | 40.0 | 45.9 | 5.87 | yes |
| v3 residue share, scarcity band | QLDNSW | 51.0 | 54.1 | 3.13 | yes |
| v3 residue share, sub-A$300 band, v3 definition | QLDNSW | 40.0 | 39.6 | -0.35 | no |
| v3 residue share, scarcity band, v3 definition | QLDNSW | 51.0 | 51.0 | -0.01 | no |
| v3 residue share, sub-A$300 band | VICSA | 35.0 | 40.9 | 5.87 | yes |
| v3 residue share, scarcity band | VICSA | 58.0 | 59.1 | 1.13 | yes |
| v3 residue share, sub-A$300 band, v3 definition | VICSA | 35.0 | 34.8 | -0.17 | no |
| v3 residue share, scarcity band, v3 definition | VICSA | 58.0 | 57.8 | -0.17 | no |
| congestion-drivers destination-only cap share | QLDNSW | 41.2 | 41.2 | -0.00 | no |
| congestion-drivers destination-only cap share | VICNSW | 11.2 | 11.2 | 0.01 | no |

*Share of positive directional residue in percent. October 2021 to June 2026. Flagged means a difference above 1 percentage point. The four-state rows give the share earned while only NSW was above A$300/MWh. [4]*

Under this study's band definition, 6 of the 14 share checks differ by more than one percentage point, by up to 5.9 points. Under the v3 definition the largest difference is 0.35 points. The congestion-drivers four-state shares reproduce to within 0.02 points. Neither definition is wrong. A trader pricing a clipped swap spread needs the coupled intervals inside the energy band, because those intervals settle the swap. [4]

**Exhibit 2. Unit cash tracks the clipped spread on VICNSW and the cap-cap spread on QLDNSW and VICSA**

| Direction | Published unit cash | Recomputed | Realised ÷ clearing | r with clipped spread | r with cap-cap spread |
| --- | --- | --- | --- | --- | --- |
| VICNSW | A$25,642 | A$25,642 | 1.04 | 0.60 | 0.13 |
| NSWVIC | A$3,787 | A$3,787 | 1.77 | 0.42 | -0.07 |
| QLDNSW | A$28,222 | A$28,222 | 1.54 | 0.61 | 0.80 |
| NSWQLD | A$12,201 | A$12,200 | 1.04 | 0.85 | 0.67 |
| VICSA | A$22,418 | A$22,418 | 1.40 | 0.24 | 0.82 |
| SAVIC | A$6,263 | A$6,263 | 1.04 | 0.50 | -0.47 |
| TASVIC | A$20,577 | A$20,577 | n/a | n/a | n/a |
| VICTAS | A$35,301 | A$35,301 | n/a | n/a | n/a |

*Mean quarterly gross unit cash, 19 quarters, October 2021 to June 2026. Basslink rows are notional, 500 units on metered flow. Realised ÷ clearing is settled payout divided by the auction clearing price over 150 tranche rows. Correlations are quarterly, unit cash against each spread leg, from the v3 hedge evidence. [4] [5]*

Auction clearing prices sat below settled payouts in every direction. The ratio of realised payout to clearing price ranged from 1.04 to 1.77. VICNSW unit cash moved with the clipped energy spread (r = 0.60) and barely with the cap-cap spread (r = 0.13). VICSA shows the reverse, r = 0.82 with the cap-cap spread and 0.24 with the clipped spread. QLDNSW cash moved with both legs, r = 0.80 with the cap-cap spread and 0.61 with the clipped spread. [4]

**Exhibit 3. Earlier cap hedges and the block model missed by thousands of dollars per unit**

| Direction | Cash only | Destination cap | Cap difference | Block model | Prior tranche price | 80% interval coverage |
| --- | --- | --- | --- | --- | --- | --- |
| VICNSW | A$9,991 | A$12,801 | A$13,134 | A$11,933 | A$5,685 | 42.5% |
| NSWVIC | A$3,732 | A$3,417 | A$3,973 | A$2,962 | A$2,629 | 34.2% |
| QLDNSW | A$18,722 | A$14,543 | A$15,134 | A$22,386 | A$16,773 | 26.0% |
| NSWQLD | A$9,374 | A$7,991 | A$7,921 | A$7,322 | A$4,045 | 41.1% |
| VICSA | A$12,790 | A$9,274 | A$6,680 | A$12,020 | A$12,523 | 53.4% |
| SAVIC | A$3,881 | A$3,666 | A$3,381 | A$4,117 | A$2,681 | 9.6% |

*Mean absolute residual in A$ per unit over 10 held-out quarters, 2024Q1 to 2026Q2. Hedge sizes were fitted on earlier quarters only. Block-model rows cover 438 auction-direction observations in 11 delivery quarters. [6] [7]*

The cap-difference hedge cut the QLDNSW residual from A$18,722 to A$15,134 per unit and raised the VICNSW residual from A$9,991 to A$13,134. The block model's nominal 80% interval held 34.5% of settled payouts. The prior tranche price missed by A$7,389 on average against A$10,123 for the model. The dispatch replay passed its price and flow gate in 2 of 12 cases, so counterfactual dispatch was not available to this study. [6] [7] [8]

Those results left three questions open. Which observable regional conditions separate a high-value quarter from a low one? How much of the swap spread and of SRA cash belongs to the cap band that a cap-cap spread can strip? What remains after stripping it? The repository holds no ASX futures, cap or swap prices, so this study values states historically and does not mark them against forward prices. [9]

## How residue is earned in the energy and cap bands

Each five-minute interval belongs to the cap band if either regional price exceeded A$300/MWh and to the energy band otherwise. Within each band the residue splits into four parts. Frequency is the share of all intervals in which the destination price exceeded the origin price by more than A$1/MWh while energy flowed towards the destination. Severity is the mean spread in those intervals. Volume is the mean flow in those intervals. Losses and other differences are the gap between the lossless product of spread and flow and the settled cash. [10] [9]

**Exhibit 4. A few cap-band intervals earn half the residue on QLDNSW and VICSA**

| Direction | Period | Energy freq. | Energy severity | Energy volume | Energy loss share | Cap freq. | Cap severity | Cap volume | Cap loss share | Cap share of cash | Unit cash per quarter |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | Full window | 61.7% | 41.0 | 574 | 8.5% | 2.49% | 333 | 552 | 7.4% | 14.2% | A$25,642 |
| VICNSW | 2022 only | 59.8% | 56.6 | 561 | 7.3% | 9.60% | 148 | 604 | 10.2% | 26.8% | A$39,267 |
| VICNSW | Excluding 2022 | 62.3% | 37.0 | 577 | 8.9% | 0.60% | 1,122 | 331 | 2.8% | 8.2% | A$22,008 |
| NSWVIC | Full window | 12.8% | 34.0 | 358 | 6.0% | 1.22% | 142 | 288 | 11.0% | 33.5% | A$3,787 |
| NSWVIC | 2022 only | 11.1% | 18.1 | 332 | 27.5% | 4.04% | 68 | 273 | 27.7% | 54.4% | A$2,248 |
| NSWVIC | Excluding 2022 | 13.2% | 37.5 | 364 | 3.3% | 0.47% | 314 | 322 | 5.4% | 30.5% | A$4,198 |
| QLDNSW | Full window | 46.1% | 24.4 | 604 | 14.2% | 2.61% | 403 | 733 | 7.2% | 54.1% | A$28,222 |
| QLDNSW | 2022 only | 33.5% | 25.8 | 568 | 21.3% | 9.20% | 93 | 688 | 19.8% | 49.6% | A$18,296 |
| QLDNSW | Excluding 2022 | 49.5% | 24.2 | 611 | 12.8% | 0.85% | 1,295 | 865 | 5.0% | 54.8% | A$30,869 |
| NSWQLD | Full window | 25.3% | 20.8 | 274 | 21.7% | 1.38% | 644 | 175 | 4.2% | 53.4% | A$12,200 |
| NSWQLD | 2022 only | 28.0% | 24.7 | 252 | 28.5% | 4.61% | 523 | 142 | 6.2% | 69.2% | A$19,944 |
| NSWQLD | Excluding 2022 | 24.6% | 19.7 | 281 | 19.4% | 0.52% | 929 | 252 | 2.6% | 45.1% | A$10,136 |
| VICSA | Full window | 39.9% | 24.7 | 362 | 17.4% | 3.73% | 506 | 308 | 3.3% | 59.1% | A$22,418 |
| VICSA | 2022 only | 34.5% | 24.7 | 340 | 24.5% | 9.71% | 262 | 296 | 7.9% | 70.0% | A$21,506 |
| VICSA | Excluding 2022 | 41.4% | 24.7 | 367 | 16.0% | 2.13% | 801 | 321 | 1.8% | 56.4% | A$22,661 |
| SAVIC | Full window | 23.3% | 27.9 | 266 | 9.5% | 1.27% | 153 | 230 | 23.1% | 18.9% | A$6,263 |
| SAVIC | 2022 only | 26.8% | 40.5 | 243 | 10.5% | 4.78% | 74 | 231 | 31.3% | 20.0% | A$9,660 |
| SAVIC | Excluding 2022 | 22.4% | 23.9 | 273 | 9.1% | 0.33% | 457 | 226 | 18.0% | 18.4% | A$5,357 |

*Frequency is separated intervals over all intervals. Severity is A$/MWh and volume is MW, both over separated intervals. Loss share is one minus settled cash over lossless residue. Unit cash is the mean per quarter. October 2021 to June 2026, 499,392 intervals per direction. 2022 has four quarters. [11] [10]*

QLDNSW separated in the cap band in 2.61% of intervals, yet those intervals earned 54.1% of its cash. VICSA earned 59.1% of its cash the same way. VICNSW is an energy-band route. Outside 2022 it separated in 62.3% of intervals at a mean A$37.0/MWh and earned 91.8% of its cash below the cap strike. 2022 changes the picture. VICNSW cap-band frequency rose from 0.60% to 9.60% and its cap share rose to 26.8%. Cap-band severity was lower in 2022 than in other years on every route. The administered price cap does not explain most of that. It applied only in June 2022, at A$300, and a price held at exactly A$300 falls in the energy band under the above-A$300 rule. In 2022Q3, with no cap in force, cap-band severity was as low, at A$75/MWh on QLDNSW, A$91/MWh on VICNSW, A$296/MWh on VICSA. [11] [12] [10]

![Exhibit 5. Quarterly unit cash split at the cap strike](figures/exhibit-01.png)

*Exhibit 5. Quarterly unit cash split at the cap strike. Gross A$ per unit by quarter, October 2021 to June 2026, 19 quarters. Bars stack the energy band and the cap band. [13] [10]*

**Exhibit 6. Stripping the cap-cap leg leaves the clipped spread and the energy-band cash**

| Direction | Period | Swap spread | Clipped spread | Cap-cap spread | Destination cap payout | Origin cap payout | Energy-band share of cash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | Full window | 39.03 | 28.62 | 10.41 | 18.91 | 8.51 | 85.8% |
| VICNSW | 2022 only | 48.65 | 40.86 | 7.79 | 24.59 | 16.80 | 73.2% |
| VICNSW | Excluding 2022 | 36.46 | 25.35 | 11.10 | 17.40 | 6.29 | 91.8% |
| NSWVIC | Full window | -39.03 | -28.62 | -10.41 | 8.51 | 18.91 | 66.5% |
| NSWVIC | 2022 only | -48.65 | -40.86 | -7.79 | 16.80 | 24.59 | 45.6% |
| NSWVIC | Excluding 2022 | -36.46 | -25.35 | -11.10 | 6.29 | 17.40 | 69.5% |
| QLDNSW | Full window | 3.42 | 4.57 | -1.14 | 18.91 | 20.05 | 45.9% |
| QLDNSW | 2022 only | -22.43 | 1.76 | -24.19 | 24.59 | 48.78 | 50.4% |
| QLDNSW | Excluding 2022 | 10.32 | 5.31 | 5.00 | 17.40 | 12.40 | 45.2% |
| NSWQLD | Full window | -3.42 | -4.57 | 1.14 | 20.05 | 18.91 | 46.6% |
| NSWQLD | 2022 only | 22.43 | -1.76 | 24.19 | 48.78 | 24.59 | 30.8% |
| NSWQLD | Excluding 2022 | -10.32 | -5.31 | -5.00 | 12.40 | 17.40 | 54.9% |
| VICSA | Full window | 20.19 | 4.27 | 15.92 | 24.43 | 8.51 | 40.9% |
| VICSA | 2022 only | 21.83 | -0.87 | 22.71 | 39.51 | 16.80 | 30.0% |
| VICSA | Excluding 2022 | 19.75 | 5.64 | 14.11 | 20.40 | 6.29 | 43.6% |
| SAVIC | Full window | -20.19 | -4.27 | -15.92 | 8.51 | 24.43 | 81.1% |
| SAVIC | 2022 only | -21.83 | 0.87 | -22.71 | 16.80 | 39.51 | 80.0% |
| SAVIC | Excluding 2022 | -19.75 | -5.64 | -14.11 | 6.29 | 20.40 | 81.6% |

*Interval-weighted mean A$/MWh, destination minus origin. Swap = clipped + cap-cap holds to 1.8e-12 A$/MWh in all 152 direction-quarters. Cap payouts are mean max(P - 300, 0) in each region. October 2021 to June 2026. [11] [10]*

The identity matters for trading because each leg has a market. A long swap spread equals a long clipped spread plus a long cap-cap spread on the same intervals. On QLDNSW the full-window swap spread of A$3.42/MWh split into A$4.57 clipped and -A$1.14 cap-cap. Both regions carried cap payouts, so the cap-cap spread is a small difference of two large numbers. NSW paid A$18.91/MWh and Queensland A$20.05/MWh. Selling the cap-cap spread removes the capacity leg from the swap. It does not remove it from the SRA, because the SRA earns cap-band cash only when flow continues towards the destination during the event. [11]

![Exhibit 7. The cap-cap leg carries the large quarterly moves on QLDNSW](figures/exhibit-02.png)

*Exhibit 7. The cap-cap leg carries the large quarterly moves on QLDNSW. Quarterly interval-weighted spreads, destination minus origin, October 2021 to June 2026. Solid and dashed lines add to the swap spread. [13] [10]*

## The regional stack as observed

The dispatch stage records availability and cleared output for every registered unit by hour. The registry maps each unit to its region, fuel and trading participant on each date. Regional operational demand is generator output less scheduled load plus net imports. Its error against the drivers panel averaged 0.45% from September 2023. [14] [15] [16]

![Exhibit 8. Battery availability rose from near zero to more than 1,000 MW in NSW and Queensland](figures/exhibit-03.png)

*Exhibit 8. Battery availability rose from near zero to more than 1,000 MW in NSW and Queensland. Hour-weighted mean available MW by fuel and quarter, base case, October 2021 to June 2026. Battery is discharge availability. [17] [14]*

**Exhibit 9. Midday coal output fell and evening battery output rose between 2022 and the last four quarters**

| Region | Block | Period | Black coal | Brown coal | Gas | Hydro | Wind | Solar | Battery | Demand | A$300 margin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW | evening | 2022 | 6,267 | 0 | 493 | 768 | 646 | 284 | 1 | 8,922 | 1,489 |
| NSW | evening | Last four quarters | 5,942 | 0 | 329 | 581 | 880 | 531 | 214 | 9,094 | 2,417 |
| NSW | midday | 2022 | 4,426 | 0 | 150 | -14 | 526 | 1,440 | -6 | 7,037 | 4,459 |
| NSW | midday | Last four quarters | 3,303 | 0 | 32 | -208 | 710 | 2,494 | -253 | 6,397 | 6,540 |
| NSW | overnight | 2022 | 5,218 | 0 | 240 | 298 | 698 | 360 | -2 | 7,394 | 3,139 |
| NSW | overnight | Last four quarters | 4,886 | 0 | 69 | 178 | 886 | 668 | -22 | 7,350 | 3,898 |
| QLD | evening | 2022 | 5,474 | 0 | 1,062 | 328 | 207 | 196 | 10 | 7,230 | 694 |
| QLD | evening | Last four quarters | 5,413 | 0 | 776 | 385 | 707 | 348 | 362 | 7,678 | 1,854 |
| QLD | midday | 2022 | 4,390 | 0 | 294 | -211 | 131 | 1,162 | -11 | 5,377 | 3,018 |
| QLD | midday | Last four quarters | 3,688 | 0 | 146 | -308 | 343 | 1,999 | -368 | 5,168 | 4,113 |
| QLD | overnight | 2022 | 4,956 | 0 | 462 | 47 | 253 | 302 | -1 | 5,830 | 2,092 |
| QLD | overnight | Last four quarters | 4,700 | 0 | 274 | 79 | 807 | 557 | -47 | 6,065 | 2,785 |
| SA | evening | 2022 | 0 | 0 | 654 | 0 | 760 | 65 | 1 | 1,619 | -36 |
| SA | evening | Last four quarters | 0 | 0 | 468 | 0 | 877 | 73 | 87 | 1,612 | 494 |
| SA | midday | 2022 | 0 | 0 | 258 | 0 | 558 | 212 | -21 | 951 | 528 |
| SA | midday | Last four quarters | 0 | 0 | 160 | 0 | 562 | 196 | -171 | 825 | 1,072 |
| SA | overnight | 2022 | 0 | 0 | 417 | 0 | 805 | 43 | -7 | 1,368 | 183 |
| SA | overnight | Last four quarters | 0 | 0 | 288 | 0 | 934 | 45 | -5 | 1,398 | 594 |
| TAS | evening | 2022 | 0 | 0 | 23 | 1,156 | 145 | 0 | 0 | 1,276 | 96 |
| TAS | evening | Last four quarters | 0 | 0 | 15 | 948 | 173 | 0 | 0 | 1,127 | 347 |
| TAS | midday | 2022 | 0 | 0 | 7 | 783 | 138 | 0 | 0 | 1,125 | 438 |
| TAS | midday | Last four quarters | 0 | 0 | 11 | 655 | 170 | 0 | 0 | 946 | 472 |
| TAS | overnight | 2022 | 0 | 0 | 9 | 928 | 132 | 0 | 0 | 1,139 | 461 |
| TAS | overnight | Last four quarters | 0 | 0 | 12 | 798 | 166 | 0 | 0 | 1,008 | 446 |
| VIC | evening | 2022 | 0 | 3,808 | 521 | 715 | 1,036 | 108 | 24 | 5,735 | 1,515 |
| VIC | evening | Last four quarters | 0 | 3,682 | 229 | 498 | 1,542 | 190 | 234 | 5,984 | 2,607 |
| VIC | midday | 2022 | 0 | 3,339 | 82 | 128 | 836 | 422 | -43 | 4,488 | 2,992 |
| VIC | midday | Last four quarters | 0 | 2,881 | 43 | 51 | 1,082 | 670 | -334 | 4,220 | 4,232 |
| VIC | overnight | 2022 | 0 | 3,711 | 160 | 330 | 974 | 105 | -6 | 4,705 | 2,598 |
| VIC | overnight | Last four quarters | 0 | 3,500 | 86 | 235 | 1,463 | 175 | -11 | 4,903 | 3,315 |

*Mean cleared MW by fuel, operational demand and the assumed A$300 margin (MW offered below A$300 less demand). 2022 is four quarters. The last four quarters are 2025Q3 to 2026Q2. Battery output is net of charging. [14]*

**Exhibit 10. Hydro sets the evening price more often than gas in every mainland region**

| Region | Block | VRE | Battery | Black coal | Brown coal | Gas | Hydro | Import | Liquid | Local share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW | evening | 2.0% | 17.3% | 25.1% | 1.4% | 15.4% | 35.8% | 1.5% | 0.6% | 39.2% |
| NSW | midday | 23.4% | 16.7% | 38.7% | 5.9% | 2.3% | 11.4% | 0.9% | 0.1% | 45.9% |
| NSW | overnight | 4.5% | 10.7% | 49.3% | 2.7% | 7.3% | 23.4% | 1.3% | 0.1% | 46.5% |
| QLD | evening | 1.2% | 17.3% | 27.8% | 0.8% | 19.7% | 30.7% | 1.1% | 0.6% | 53.6% |
| QLD | midday | 38.0% | 14.3% | 34.9% | 2.9% | 2.0% | 7.3% | 0.4% | 0.0% | 67.2% |
| QLD | overnight | 7.7% | 10.3% | 51.7% | 1.7% | 7.9% | 19.0% | 1.0% | 0.1% | 50.0% |
| SA | evening | 11.6% | 19.2% | 10.3% | 6.0% | 19.6% | 27.4% | 2.4% | 2.6% | 32.2% |
| SA | midday | 46.4% | 20.3% | 9.2% | 9.0% | 5.1% | 7.3% | 1.4% | 0.7% | 44.7% |
| SA | overnight | 15.4% | 14.3% | 20.3% | 11.8% | 14.2% | 19.6% | 2.4% | 1.3% | 28.3% |
| TAS | evening | 0.8% | 7.3% | 4.0% | 1.5% | 2.6% | 68.4% | 12.8% | 0.1% | 63.7% |
| TAS | midday | 4.4% | 7.5% | 3.5% | 2.4% | 0.7% | 70.8% | 8.6% | 0.0% | 71.5% |
| TAS | overnight | 1.5% | 7.1% | 5.8% | 2.6% | 1.6% | 66.6% | 12.2% | 0.1% | 63.6% |
| VIC | evening | 7.3% | 18.3% | 12.5% | 8.9% | 14.2% | 33.8% | 3.1% | 0.8% | 40.4% |
| VIC | midday | 37.4% | 18.2% | 13.2% | 14.5% | 2.9% | 10.8% | 2.2% | 0.1% | 55.9% |
| VIC | overnight | 12.4% | 12.3% | 22.6% | 17.2% | 8.1% | 23.2% | 2.9% | 0.3% | 45.1% |

*NEMDE price-setter weight by technology, weighted by each setter's price increase, October 2021 to June 2026. Setters may sit in another region. Import means an interconnector set the price. Local is the share of weight from units in the priced region. [14]*

NEMDE often names a unit outside the priced region as the setter. In the NSW evening only 39.2% of setter weight came from NSW units. A remote setter means the priced region was coupled to at least one neighbour in that interval. It does not mean no residue accrued. NSW has two interconnectors and can be coupled to Queensland while VNI binds. In 2025, 46.7% of VICNSW residue and 44.6% of QLDNSW residue accrued in intervals whose NSW setter weight was entirely remote. The local share therefore measures coupling of the priced region, not separation on a given border. [14] [18]

![Exhibit 11. Batteries became the most frequent price setter in every mainland region by 2026Q2](figures/exhibit-04.png)

*Exhibit 11. Batteries became the most frequent price setter in every mainland region by 2026Q2. Battery share of NEMDE setter weight, hour-weighted across blocks, October 2021 to June 2026. As in the NEMDE convention, energy prices that NEMDE set through FCAS co-optimisation are included. [17]*

The battery share of NSW setter weight rose from 3.0% in 2021Q4 to 50.4% in 2026Q2. Queensland moved from 2.4% to 49.2%. A battery offers stored energy at a price that reflects what its operator expects to earn later in the day. A battery setter therefore links a midday or overnight price to the expected evening price. The assumed stack has no battery tier, and the merit-order section below shows what that costs. [17]

These shares follow the NEMDE price-setter convention. A record whose DispatchedMarket is an FCAS market (R6SE, L60S and similar) is an energy price set through FCAS co-optimisation, and it counts towards its unit's technology. Counting energy-offer records only, the NSW battery share rose from 0.9% to 46.4% and the Queensland share from 0.6% to 44.8%. The rise survives. The early level is mostly FCAS-linked. [17]

## Fuel and certificate costs

Gas is the most expensive hedged tier of the assumed evening stack and the reference cost for hydro in the evening. Observed evening setters are more often hydro than gas, as the previous chapter shows. The study uses the daily ex-ante price at the Sydney, Brisbane and Adelaide STTM hubs and the 6 am Victorian DWGM price, which also stands for Tasmania. A heat rate of 10 GJ/MWh turns each into an offer cost. [19] [9]

![Exhibit 12. Gas prices spiked in mid-2022 and traded in a narrower range from 2023](figures/exhibit-05.png)

*Exhibit 12. Gas prices spiked in mid-2022 and traded in a narrower range from 2023. Daily hub prices, 2021-10-01 to 2026-06-30, 1,734 days per hub. Red bands mark the market suspension and the coal and gas price-cap events. [19] [12]*

**Exhibit 13. Regional offer costs that the assumed stack uses**

| Year | Region | Gas A$/GJ | Gap to DWGM | Gas cost | Hydro evening | Hydro other | Coal | VRE | Coal min-load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2021 | NSW | 10.65 | 0.63 | 106.5 | 95.9 | 90 | 80 | -42.4 | -43.4 |
| 2021 | QLD | 10.91 | 0.89 | 109.1 | 98.2 | 80 | 70 | -42.4 | -43.4 |
| 2021 | VIC | 10.02 | 0.00 | 100.2 | 90.2 | 60 | 50 | -42.4 | -43.4 |
| 2021 | SA | 10.67 | 0.64 | 106.7 | 96.0 | 60 | n/a | -42.4 | -43.4 |
| 2021 | TAS | 10.02 | 0.00 | 100.2 | 90.2 | 60 | n/a | -42.4 | -43.4 |
| 2022 | NSW | 20.90 | 0.84 | 209.0 | 188.1 | 90 | 80 (120) | -54.7 | -55.7 |
| 2022 | QLD | 20.74 | 0.68 | 207.4 | 186.7 | 80 | 70 (95) | -54.7 | -55.7 |
| 2022 | VIC | 20.06 | 0.00 | 200.6 | 180.6 | 60 | 50 (50) | -54.7 | -55.7 |
| 2022 | SA | 21.64 | 1.58 | 216.4 | 194.8 | 60 | n/a | -54.7 | -55.7 |
| 2022 | TAS | 20.06 | 0.00 | 200.6 | 180.6 | 60 | n/a | -54.7 | -55.7 |
| 2023 | NSW | 11.99 | 0.47 | 119.9 | 107.9 | 90 | 80 | -51.2 | -52.2 |
| 2023 | QLD | 11.89 | 0.38 | 118.9 | 107.0 | 80 | 70 | -51.2 | -52.2 |
| 2023 | VIC | 11.52 | 0.00 | 115.2 | 103.6 | 60 | 50 | -51.2 | -52.2 |
| 2023 | SA | 12.48 | 0.96 | 124.8 | 112.3 | 60 | n/a | -51.2 | -52.2 |
| 2023 | TAS | 11.52 | 0.00 | 115.2 | 103.6 | 60 | n/a | -51.2 | -52.2 |
| 2024 | NSW | 12.97 | 0.69 | 129.7 | 116.7 | 90 | 80 | -41.5 | -42.5 |
| 2024 | QLD | 13.20 | 0.92 | 132.0 | 118.8 | 80 | 70 | -41.5 | -42.5 |
| 2024 | VIC | 12.28 | 0.00 | 122.8 | 110.5 | 60 | 50 | -41.5 | -42.5 |
| 2024 | SA | 12.96 | 0.68 | 129.6 | 116.6 | 60 | n/a | -41.5 | -42.5 |
| 2024 | TAS | 12.28 | 0.00 | 122.8 | 110.5 | 60 | n/a | -41.5 | -42.5 |
| 2025 | NSW | 12.87 | 0.89 | 128.7 | 115.8 | 90 | 80 | -14.0 | -15.0 |
| 2025 | QLD | 12.94 | 0.97 | 129.4 | 116.5 | 80 | 70 | -14.0 | -15.0 |
| 2025 | VIC | 11.98 | 0.00 | 119.8 | 107.8 | 60 | 50 | -14.0 | -15.0 |
| 2025 | SA | 13.00 | 1.02 | 130.0 | 117.0 | 60 | n/a | -14.0 | -15.0 |
| 2025 | TAS | 11.98 | 0.00 | 119.8 | 107.8 | 60 | n/a | -14.0 | -15.0 |
| 2026 | NSW | 9.93 | 0.48 | 99.3 | 89.3 | 90 | 80 | -5.0 | -6.0 |
| 2026 | QLD | 9.94 | 0.49 | 99.4 | 89.4 | 80 | 70 | -5.0 | -6.0 |
| 2026 | VIC | 9.44 | 0.00 | 94.4 | 85.0 | 60 | 50 | -5.0 | -6.0 |
| 2026 | SA | 9.94 | 0.49 | 99.4 | 89.4 | 60 | n/a | -5.0 | -6.0 |
| 2026 | TAS | 9.44 | 0.00 | 94.4 | 85.0 | 60 | n/a | -5.0 | -6.0 |

*Annual means in A$/MWh except gas in A$/GJ. Gas cost is 10 × hub price. Evening hydro is 0.9 × gas cost. Other hydro is regional coal cost + A$10, using Victorian coal for SA and TAS. Coal costs are fixed, with the 2022 stress case in brackets. VRE is minus the LGC spot price. Coal minimum-load tier is 50% of available coal, offered A$1 below VRE. 2021 covers October to December and 2026 covers January to June. [20] [19] [21]*

The Sydney gas cost averaged A$209.0/MWh in 2022 and A$128.7/MWh in 2025. Sydney traded A$0.89/GJ above the DWGM in 2025 and Brisbane A$0.97/GJ. Those gaps are small against the price of an evening cap event. This study did not test whether gas basis changes the direction of flow. At this size it mainly decides which regional peaker is cheaper when both regions need one. [20] [19]

![Exhibit 14. Export coal fell back after 2022 and LGC prices collapsed from 2024](figures/exhibit-06.png)

*Exhibit 14. Export coal fell back after 2022 and LGC prices collapsed from 2024. World Bank monthly Newcastle FOB price converted with the Federal Reserve monthly AUD rate, 2021-10 to 2026-06. LGC quarter-end spot from the CER, 2021Q4 to 2026Q2. [22] [21]*

Export coal peaked at A$646/t in 2022-09. From December 2022 to June 2024 the NSW and Queensland price caps limited coal sold to domestic generators to A$125/t. The export price therefore overstates the domestic fuel cost in 2022 and 2023. The study holds coal cost fixed by region and tests 2022 with a stress case. The LGC fell from A$64.25 to A$2.90. A falling LGC raises the offer floor of wind and solar towards zero, which reduces the depth of negative midday prices. [22] [21] [12] [9]

**Exhibit 15. Dated events that changed fuel costs, unit availability or market rules**

| Date | Region | Type | Event |
| --- | --- | --- | --- |
| 2021-05-25 | QLD | unit outage | Callide C4 explosion forces the unit offline; the other Callide units trip. C4 stays out until 30 Aug 2024, so the outage spans the start of the study window. |
| 2022-02-17 | NSW | closure change | Origin gives notice it may close Eraring (2,880 MW) as early as August 2025, seven years earlier than expected. |
| 2022-04-01 | NSW | closure | AGL closes Liddell Unit 3, the first of Liddell's four units. |
| 2022-06-12 | QLD;NSW;VIC;SA | market intervention | Administered price caps triggered in Queensland, New South Wales, Victoria and South Australia on 12 and 13 June 2022. |
| 2022-06-15 | NEM | market suspension | AEMO suspends the spot market in all NEM regions. |
| 2022-06-24 | NEM | market suspension | AEMO announces the formal end of the spot market suspension in all regions. |
| 2022-10-31 | QLD | unit outage | Partial structural collapse of the Callide C3 cooling plant; C3 taken offline (ABC report of 1 Nov 2022 says the incident occurred on Monday). |
| 2022-12-01 | QLD | coal price cap | In late December 2022 the Queensland Government directs state-owned coal generators to implement the A$125/t coal price cap. |
| 2022-12-09 | NEM | price cap | Energy Price Relief Plan agreed by National Cabinet: temporary A$12/GJ gas price cap and A$125/t coal price caps in NSW and Queensland. |
| 2022-12-22 | NSW | coal price cap | NSW Premier declares a coal market price emergency from 22 Dec 2022 to 30 Jun 2024, enabling A$125/t caps on coal for NSW power stations. |
| 2022-12-23 | NSW | coal price cap | NSW Minister for Energy gazettes directions to coal mines and power stations implementing the coal price cap. |
| 2022-12-23 | NEM | gas price cap | Competition and Consumer (Gas Market Emergency Price) Order 2022 takes effect for 12 months, capping new wholesale gas sales at A$12/GJ. |
| 2023-04-28 | NSW | closure | AGL retires the remaining Liddell units; Liddell closes. |
| 2023-07-11 | NEM | gas price cap | Mandatory Gas Market Code commences, carrying the A$12/GJ reasonable price cap forward. |
| 2023-12-12 | NSW | coal price cap | NSW Minister revokes the existing coal directions and issues revised directions to coal mines and power stations for 2024. |
| 2024-05-23 | NSW | closure change | NSW Government announces Origin will operate Eraring until August 2027 under an underwriting agreement. |
| 2024-06-30 | NSW | coal price cap | NSW coal market price emergency and its coal price cap directions end. |
| 2024-06-30 | QLD | coal price cap | The Energy Price Relief Plan coal price cap expires. |
| 2024-08-30 | QLD | unit return | Callide C4 returns to service after the May 2021 failure. |
| 2025-10-26 | QLD | unit outage | Lightning strike at Calvale switchyard trips Callide C4; the unit returns to service on 29 Oct 2025. |
| 2026-01-20 | NSW | closure change | Origin advises AEMO it will operate Eraring until April 2029; the agreement requires closure by 30 Apr 2029. |

*21 events transcribed from primary sources, 2021-05-25 to 2026-01-20. Each row links to its source in the evidence file. [12]*

## Where the assumed merit order fails

The assumed stack orders each region's available MW by the offer costs in the previous chapter. It meets regional demand from local units only, so the result is the price each region would set without trade. The marginal technology is the first tier whose cumulative availability meets demand after battery output. Comparing it with the NEMDE setter tests whether regional costs explain regional prices. [9] [23]

**Exhibit 16. The coal minimum-load tier fixed midday in QLD and VIC and moved evenings by at most 2.6 pp**

| Region | Block | Before tier | After tier | Change (pp) |
| --- | --- | --- | --- | --- |
| NSW | evening | 31.6% | 31.4% | -0.1 |
| NSW | midday | 41.1% | 48.1% | 7.1 |
| NSW | overnight | 48.0% | 48.7% | 0.8 |
| QLD | evening | 26.6% | 26.6% | -0.0 |
| QLD | midday | 34.5% | 59.6% | 25.1 |
| QLD | overnight | 50.0% | 54.0% | 4.0 |
| SA | evening | 20.3% | 20.3% | -0.0 |
| SA | midday | 43.8% | 43.8% | -0.0 |
| SA | overnight | 20.3% | 20.3% | -0.0 |
| TAS | evening | 65.5% | 65.5% | 0.0 |
| TAS | midday | 69.6% | 69.6% | -0.0 |
| TAS | overnight | 65.2% | 65.2% | 0.0 |
| VIC | evening | 26.2% | 28.9% | 2.6 |
| VIC | midday | 23.9% | 44.0% | 20.1 |
| VIC | overnight | 27.3% | 31.8% | 4.5 |

*Share of NEMDE setter weight whose technology matches the assumed marginal technology, October 2021 to June 2026. The before column is the stack without a minimum-load tier. [24] [23]*

Without a minimum-load tier, all coal offered at its fuel cost and VRE was almost never marginal at midday. Holding 50% of available coal below VRE lifted midday agreement in Queensland from 34.5% to 59.6% and in Victoria from 23.9% to 44.0%. Evening agreement stayed between 20.3% and 31.4% on the mainland. Tasmania agrees in about two thirds of intervals because hydro is both assumed and observed most of the time. [24]

**Exhibit 17. When the stack expects gas in the evening, NEMDE more often names a hydro unit**

| Region | Assumed | Weight | Coal | Gas | Hydro | Battery | VRE | Import, constraint or unregistered | Liquid | Mean price |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW | VRE | 0.9% | 32.8% | 0.3% | 5.1% | 17.3% | 43.6% | 0.8% | 0.0% | 15 |
| NSW | black coal | 28.2% | 40.2% | 8.1% | 28.0% | 17.6% | 4.0% | 1.9% | 0.1% | 89 |
| NSW | cap | 6.5% | 9.2% | 20.5% | 41.0% | 21.4% | 0.5% | 5.3% | 2.1% | 33,282 |
| NSW | gas | 22.6% | 13.6% | 20.8% | 41.3% | 19.9% | 0.6% | 2.6% | 1.2% | 3,045 |
| NSW | hydro | 41.7% | 26.8% | 16.9% | 37.8% | 15.0% | 0.7% | 2.4% | 0.4% | 183 |
| QLD | black coal | 21.0% | 38.1% | 9.7% | 24.0% | 21.9% | 4.3% | 1.7% | 0.2% | 833 |
| QLD | cap | 3.0% | 18.9% | 31.1% | 32.8% | 13.3% | 0.6% | 1.3% | 1.9% | 5,059 |
| QLD | gas | 58.3% | 24.5% | 23.7% | 33.5% | 15.1% | 0.3% | 2.0% | 0.8% | 2,742 |
| QLD | hydro | 17.7% | 32.5% | 16.1% | 28.7% | 19.8% | 0.5% | 2.0% | 0.3% | 2,953 |
| VIC | VRE | 7.2% | 22.4% | 0.3% | 5.4% | 7.2% | 62.7% | 1.8% | 0.0% | -15 |
| VIC | brown coal | 36.3% | 35.4% | 7.3% | 27.9% | 17.9% | 7.1% | 4.3% | 0.0% | 60 |
| VIC | cap | 2.5% | 5.5% | 16.5% | 40.7% | 26.7% | 0.1% | 4.2% | 6.3% | 27,953 |
| VIC | gas | 22.1% | 8.4% | 21.4% | 43.2% | 20.1% | 0.1% | 4.3% | 2.3% | 6,008 |
| VIC | hydro | 31.9% | 15.5% | 19.9% | 39.7% | 19.4% | 0.5% | 4.4% | 0.5% | 1,132 |
| SA | VRE | 19.5% | 17.8% | 3.7% | 12.5% | 14.0% | 49.8% | 2.2% | 0.0% | 26 |
| SA | cap | 27.1% | 8.3% | 30.6% | 28.3% | 22.3% | 0.1% | 3.3% | 7.1% | 7,715 |
| SA | gas | 53.4% | 19.7% | 19.9% | 32.4% | 19.5% | 3.5% | 3.8% | 1.2% | 678 |

*Evening block, October 2021 to June 2026. Each row is one assumed marginal technology, and its columns give the observed setter mix. Weight is the share of the region's evening setter weight. Mean price in A$/MWh. [23]*

Three failures stand out. First, batteries carry about a fifth of evening setter weight on the mainland, and the stack has no tier for them. Second, on evenings the stack assigns to gas, hydro units set the price more often than gas units in every mainland region. The stack prices evening hydro at 0.9 × the gas cost, so it always ranks hydro below gas. Hydro offers price stored water, and NEMDE often finds them at the margin. Third, SA agrees in only about one interval in five outside midday. Under half of SA setter weight comes from SA units, so a local stack describes the SA price poorly. Offer data, planned in the offer data plan, would replace assumed costs with offered prices. [23] [14] [25]

## Natural against observed flow

The natural direction of a border is from the region with the lower assumed marginal cost to the region with the higher one. Costs within A$5/MWh count as balanced. A day-block is consistent when the observed mean flow runs in the natural direction and counter-natural when it runs against it. The joint class names the origin and destination marginal technologies, for example gas>cap. In the evidence file, rows with joint class all are subtotals over classes and must not be added to the class rows. [26] [9]

**Exhibit 18. Consistent day-blocks earn more than their share of residue on the NSW import routes**

| Direction | Period | Consistent days | Consistent cash | Counter days | Counter cash | Balanced days | Balanced cash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | Full window | 71.1% | 93.8% | 18.3% | 3.7% | 10.5% | 2.5% |
| VICNSW | 2022 only | 71.8% | 90.0% | 20.5% | 5.6% | 7.8% | 4.4% |
| VICNSW | Excluding 2022 | 71.0% | 95.6% | 17.8% | 2.8% | 11.3% | 1.6% |
| NSWVIC | Full window | 71.1% | 49.1% | 18.3% | 26.0% | 10.5% | 24.9% |
| NSWVIC | 2022 only | 71.8% | 57.7% | 20.5% | 38.7% | 7.8% | 3.6% |
| NSWVIC | Excluding 2022 | 71.0% | 47.9% | 17.8% | 24.2% | 11.3% | 28.0% |
| QLDNSW | Full window | 68.1% | 90.1% | 16.1% | 2.7% | 15.8% | 7.3% |
| QLDNSW | 2022 only | 68.3% | 91.3% | 21.9% | 3.9% | 9.8% | 4.8% |
| QLDNSW | Excluding 2022 | 68.0% | 89.9% | 14.5% | 2.5% | 17.5% | 7.7% |
| NSWQLD | Full window | 68.1% | 81.0% | 16.1% | 9.3% | 15.8% | 9.6% |
| NSWQLD | 2022 only | 68.3% | 74.2% | 21.9% | 16.6% | 9.8% | 9.2% |
| NSWQLD | Excluding 2022 | 68.0% | 84.6% | 14.5% | 5.5% | 17.5% | 9.9% |
| VICSA | Full window | 72.1% | 96.8% | 16.9% | 2.6% | 11.0% | 0.6% |
| VICSA | 2022 only | 71.9% | 96.3% | 22.9% | 2.7% | 5.2% | 1.0% |
| VICSA | Excluding 2022 | 72.1% | 96.9% | 15.3% | 2.6% | 12.6% | 0.5% |
| SAVIC | Full window | 72.1% | 72.3% | 16.9% | 18.1% | 11.0% | 9.6% |
| SAVIC | 2022 only | 71.9% | 65.0% | 22.9% | 29.1% | 5.2% | 5.9% |
| SAVIC | Excluding 2022 | 72.1% | 75.8% | 15.3% | 12.9% | 12.6% | 11.3% |
| TASVIC (notional) | Full window | 68.2% | 67.4% | 19.2% | 19.9% | 12.5% | 12.7% |
| TASVIC (notional) | 2022 only | 67.9% | 77.4% | 17.5% | 15.7% | 14.6% | 7.0% |
| TASVIC (notional) | Excluding 2022 | 68.3% | 64.6% | 19.7% | 21.1% | 12.0% | 14.3% |
| VICTAS (notional) | Full window | 68.2% | 91.8% | 19.2% | 3.9% | 12.5% | 4.3% |
| VICTAS (notional) | 2022 only | 67.9% | 90.7% | 17.5% | 4.3% | 14.6% | 5.0% |
| VICTAS (notional) | Excluding 2022 | 68.3% | 92.1% | 19.7% | 3.8% | 12.0% | 4.1% |

*Share of day-blocks and share of directional residue by relation, October 2021 to June 2026. A border's two directions share the same day-block classification, so their day-block shares match. [26]*

On VICNSW, consistent day-blocks were 71.1% of the sample and earned 93.8% of the residue. Counter-natural day-blocks were 18.3% and earned 3.7%. QLDNSW shows the same pattern, 90.1% of cash from 68.1% of day-blocks. Part of this is mechanical. The fixed coal cost is A$80/MWh in NSW against A$50/MWh in Victoria, so the ranking usually points into NSW, the direction in which the import routes earn. The ranking still identifies the price setter poorly. NSWVIC is the exception. It earned 26.0% of its cash on counter-natural days, which were 18.3% of day-blocks. On most of those days the cost ranking pointed into NSW while flow ran from NSW to Victoria, and the NSWVIC pool still earned within the day-block. The ranking misses the battery and hydro offers that set evening prices, which may explain part of this. [26] [23]

![Exhibit 19. Counter-natural days earn little on the NSW import routes and VICSA](figures/exhibit-07.png)

*Exhibit 19. Counter-natural days earn little on the NSW import routes and VICSA. Counter-natural share of day-blocks and of residue by direction, October 2021 to June 2026. Basslink is notional. [26]*

## What each regional state is worth

A regional state is the pair of assumed marginal technologies on a day-block. The value of a state is the mean cash per unit earned on the historical day-blocks in that state, split at the cap strike, with its P10 to P90 range and the number of days behind it. Values are per day-block, so a quarter value multiplies them by the number of days in each state. [27] [28]

**Exhibit 20. Scarce destination evenings are rare but pay far more per day-block than any other state**

| Direction | Destination state | Day-blocks | Share of evenings | Energy band | Cap band | P10 to P90 | Cap-cap spread | Share of cash | Mean excluding 2022 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | gas | 428 | 24.7% | A$31 | A$190 | A$0 to A$156 | 19.54 | 17.6% | A$264 |
| QLDNSW | cap | 119 | 6.9% | A$57 | A$723 | A$11 to A$1,014 | 149.58 | 17.3% | A$907 |
| QLDNSW | hydro | 793 | 45.8% | A$9 | A$7 | A$0 to A$27 | -50.89 | 2.3% | A$19 |
| QLDNSW | black coal | 393 | 22.7% | A$4 | A$0 | A$0 to A$10 | -14.17 | 0.3% | A$4 |
| VICNSW | hydro | 793 | 45.8% | A$47 | A$5 | A$1 to A$167 | 12.88 | 8.5% | A$50 |
| VICNSW | gas | 428 | 24.7% | A$38 | A$27 | A$1 to A$173 | 95.80 | 5.7% | A$57 |
| VICNSW | cap | 119 | 6.9% | A$30 | A$141 | A$2 to A$382 | 142.58 | 4.2% | A$160 |
| VICNSW | black coal | 393 | 22.7% | A$42 | A$1 | A$0 to A$145 | -0.86 | 3.5% | A$40 |
| VICSA | cap | 519 | 29.9% | A$46 | A$250 | A$7 to A$334 | 124.27 | 36.1% | A$356 |
| VICSA | gas | 949 | 54.8% | A$7 | A$1 | A$0 to A$16 | -0.40 | 1.8% | A$9 |
| VICSA | VRE | 265 | 15.3% | A$1 | A$0 | A$0 to A$2 | -0.08 | 0.1% | A$1 |

*Evening day-blocks by the destination's assumed marginal technology, October 2021 to June 2026. Values are A$ per unit per day-block. Share of cash is of the direction's full-window residue across all blocks. [28]*

On QLDNSW, NSW evenings assumed short of capacity occurred on 119 day-blocks, 6.9% of evenings. They earned A$723 per unit in the cap band on average and 17.3% of all QLDNSW residue. NSW gas evenings earned A$190 in the cap band, which shows that an assumed gas margin still carried real scarcity. A coal or hydro evening in NSW earned little in either band. [28]

![Exhibit 21. Where each direction's residue came from, by destination state](figures/exhibit-08.png)

*Exhibit 21. Where each direction's residue came from, by destination state. Share of full-window residue by the destination's assumed marginal technology, all blocks, October 2021 to June 2026. [28]*

**Exhibit 22. The six most valuable joint states on April to June evenings**

| Direction | Origin>destination | Days | Frequency | Energy band | Cap band | P10 to P90 | Swap | Clipped | Cap-cap | Representative day |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | hydro>gas | 16 | 3.5% | A$60 | A$1,715 | A$11 to A$730 | 721.26 | 28.92 | 692.34 | 2024-05-22 |
| QLDNSW | black coal>cap | 2 | 0.4% | A$153 | A$1,558 | A$562 to A$2,859 | 330.28 | 42.54 | 287.74 | 2024-05-20 |
| QLDNSW | gas>cap | 52 | 11.4% | A$32 | A$965 | A$6 to A$619 | 218.96 | 11.99 | 206.97 | 2024-06-23 |
| QLDNSW | hydro>cap | 8 | 1.8% | A$171 | A$207 | A$26 to A$864 | 84.32 | 45.52 | 38.80 | 2024-06-15 |
| QLDNSW | black coal>gas | 14 | 3.1% | A$46 | A$157 | A$14 to A$131 | 51.00 | 15.26 | 35.74 | 2024-05-29 |
| QLDNSW | gas>gas | 114 | 25.1% | A$20 | A$170 | A$0 to A$102 | 4.20 | 5.86 | -1.67 | 2023-06-01 |
| VICNSW | brown coal>cap | 2 | 0.4% | A$138 | A$432 | A$119 to A$1,020 | 1,003.11 | 105.71 | 897.41 | 2025-06-06 |
| VICNSW | VRE>gas | 1 | 0.2% | A$257 | A$0 | A$257 to A$257 | 151.77 | 151.77 | 0.00 | 2025-05-05 |
| VICNSW | VRE>hydro | 4 | 0.9% | A$203 | A$0 | A$104 to A$273 | 89.55 | 89.55 | 0.00 | 2025-05-24 |
| VICNSW | brown coal>gas | 21 | 4.6% | A$85 | A$95 | A$10 to A$508 | 323.65 | 74.64 | 249.01 | 2023-05-20 |
| VICNSW | VRE>black coal | 4 | 0.9% | A$165 | A$0 | A$86 to A$242 | 62.87 | 62.87 | 0.00 | 2026-05-02 |
| VICNSW | cap>cap | 13 | 2.9% | A$4 | A$126 | A$1 to A$306 | 65.44 | 6.63 | 58.80 | 2024-06-18 |

*Q2 autumn evenings, five Q2 quarters 2022 to 2026. Values are A$ per unit per day-block. Spreads are A$/MWh. The representative day is nearest the class centre on regional margins, gas cost and demand. [27]*

The P10 to P90 ranges are wide. Within a valuable state most days earn little and a few earn a great deal, so the mean depends on the tail. Several of the highest-value classes rest on fewer than twenty days. Treat their means as a description of what happened, not as an estimate of what a future day in the same state will pay. [27]

## Portfolios, hedging and constraints

A portfolio is the registered trading participant of each unit on each date. Retail load is the portfolio's small-customer share × regional demand × 0.45 for the mass market. Swaps sold are coal cover × available coal MW and caps sold are peaker cover × gas and hydro MW. The low, base and full hedge cases set those covers. They are sensitivities. The headline drivers remain the generation tables above. [29] [30] [15]

**Exhibit 23. NSW gentailers run short in the base case and Queensland government generators run long**

| Region | Portfolio | Available | Cleared | Retail load | Swaps (base) | Caps (base) | Net low | Net base | Net full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW | AGL | 2,385 | 1,737 | 790 | 1,999 | 0 | 183 | -405 | -757 |
| NSW | Alinta | 0 | 0 | 68 | 0 | 0 | -68 | -68 | -68 |
| NSW | EnergyAustralia | 1,694 | 812 | 685 | 1,085 | 278 | 20 | -354 | -639 |
| NSW | Origin | 2,917 | 1,667 | 925 | 1,759 | 487 | 361 | -253 | -726 |
| NSW | Other | 3,400 | 2,515 | 0 | 812 | 10 | 2,819 | 2,578 | 2,431 |
| NSW | Snowy Hydro | 2,904 | 188 | 485 | 0 | 2,164 | 688 | 255 | -466 |
| QLD | AGL | 73 | -1 | 497 | 0 | 0 | -424 | -424 | -424 |
| QLD | Alinta | 0 | 0 | 259 | 0 | 0 | -259 | -259 | -259 |
| QLD | CS Energy | 2,957 | 2,099 | 0 | 2,324 | 0 | 1,317 | 633 | 223 |
| QLD | EnergyAustralia | 0 | 0 | 114 | 0 | 0 | -114 | -114 | -114 |
| QLD | Origin | 553 | 149 | 731 | 0 | 163 | -308 | -341 | -395 |
| QLD | Other | 4,587 | 2,159 | 0 | 625 | 1,260 | 3,138 | 2,702 | 2,171 |
| QLD | Snowy Hydro | 0 | 0 | 121 | 0 | 0 | -121 | -121 | -121 |
| QLD | Stanwell | 2,908 | 2,122 | 0 | 2,175 | 0 | 1,373 | 733 | 350 |
| SA | AGL | 680 | 226 | 218 | 0 | 273 | 244 | 189 | 98 |
| SA | EnergyAustralia | 184 | 7 | 35 | 0 | 138 | 39 | 11 | -35 |
| SA | Origin | 304 | 73 | 177 | 0 | 228 | -55 | -101 | -177 |
| SA | Other | 1,948 | 902 | 0 | 0 | 261 | 1,739 | 1,687 | 1,600 |
| SA | Snowy Hydro | 115 | 1 | 52 | 0 | 0 | 63 | 63 | 63 |
| TAS | Other | 1,878 | 980 | 0 | 0 | 1,282 | 853 | 596 | 169 |
| VIC | AGL | 2,549 | 1,704 | 519 | 1,578 | 422 | 579 | 30 | -389 |
| VIC | Alinta | 1,230 | 985 | 102 | 928 | 56 | 428 | 143 | -39 |
| VIC | EnergyAustralia | 1,492 | 985 | 319 | 873 | 328 | 295 | -28 | -291 |
| VIC | Origin | 412 | 72 | 410 | 0 | 308 | -245 | -307 | -410 |
| VIC | Other | 2,776 | 1,494 | 0 | 0 | 0 | 2,776 | 2,776 | 2,776 |
| VIC | Snowy Hydro | 1,667 | 181 | 290 | 0 | 1,250 | 376 | 126 | -290 |

*Hour-weighted mean MW, 2025Q3 to 2026Q2. Hedge cases: low 60% swaps and 60% caps, base 85% swaps and 75% caps, full 100% swaps and 100% caps. Net = available - retail load - swaps - caps. CleanCo assets sit in Other because AEMO lists CleanCo as participant. [31] [29]*

**Exhibit 24. Revealed cover compares output in cheap hours with retail load**

| Region | Portfolio | Median 2022 | Median excluding 2022 | Low-price hours | Mean retail load MW |
| --- | --- | --- | --- | --- | --- |
| NSW | AGL | 3.57 | 1.92 | 20.3% | 666 |
| NSW | Alinta | 0.00 | 0.00 | 20.3% | 70 |
| NSW | EnergyAustralia | 0.64 | 0.72 | 20.3% | 649 |
| NSW | Origin | 0.80 | 1.30 | 20.3% | 787 |
| NSW | Snowy Hydro | -0.69 | -0.35 | 20.3% | 327 |
| QLD | AGL | 0.27 | -0.03 | 24.9% | 422 |
| QLD | Alinta | 0.00 | 0.00 | 24.9% | 218 |
| QLD | EnergyAustralia | 0.00 | 0.00 | 24.9% | 101 |
| QLD | Origin | 0.11 | 0.07 | 24.9% | 626 |
| QLD | Snowy Hydro | 0.00 | 0.00 | 24.9% | 74 |
| SA | AGL | 1.37 | 1.05 | 42.5% | 179 |
| SA | Origin | 0.71 | 0.07 | 42.5% | 140 |
| VIC | AGL | 3.98 | 3.48 | 44.5% | 444 |
| VIC | Alinta | 10.35 | 10.90 | 44.5% | 84 |
| VIC | EnergyAustralia | 3.23 | 2.93 | 44.5% | 286 |
| VIC | Origin | 0.00 | 0.00 | 44.5% | 336 |
| VIC | Snowy Hydro | 0.07 | 0.04 | 44.5% | 254 |

*Median quarterly ratio of cleared MW in hours with regional price below A$50/MWh to estimated retail load, October 2021 to June 2026. Values above one mean the portfolio generated more than its retail load when energy was cheap. [32]*

Revealed cover uses only observed output. AGL and EnergyAustralia in Victoria generated about three times their estimated retail load in cheap hours. Origin in Victoria and Queensland generated almost none of its load in those hours and must buy the rest from the pool or from contracts. Snowy Hydro pumped in cheap NSW hours, so its ratio is below zero. These ratios are structural. They describe who needs to buy imported energy, not how each portfolio hedged. [32]

**Exhibit 25. Who sits on both sides of each binding constraint family**

| Direction | Band | Constraint | Family | Residue share | Largest generation shares | Destination net MW |
| --- | --- | --- | --- | --- | --- | --- |
| NSWQLD | cap | N>>NIL_33_34 | Thermal | 89.8% | Other 46%, AGL 27%, Origin 13% | AGL -424, Origin -341 |
| NSWQLD | energy | N>>NIL_33_34 | Thermal | 57.7% | Other 46%, AGL 27%, Origin 13% | AGL -424, Origin -341 |
| NSWVIC | cap | N^^V_CTMN_1 | Voltage Stability | 41.3% | Snowy Hydro 60%, Other 25%, Origin 10% | Snowy Hydro 126, Origin -307 |
| NSWVIC | energy | N^^V_NIL_1 | Voltage Stability | 47.6% | Snowy Hydro 60%, Other 25%, Origin 10% | Snowy Hydro 126, Origin -307 |
| QLDNSW | cap | QN+RAISE_NIL | FCAS / Frequency | 45.8% | No generator terms | n/a |
| QLDNSW | cap | N>>NIL_85_86_S | Thermal | 16.8% | Other 100% | n/a |
| QLDNSW | energy | QN+RAISE_NIL | FCAS / Frequency | 24.4% | No generator terms | n/a |
| QLDNSW | energy | N>>NIL_964_84_S | Thermal | 20.8% | Other 100% | n/a |
| SAVIC | cap | SV_550_TEST | not in atlas top list | 36.2% | Other 85%, Origin 15% | Origin -307 |
| SAVIC | energy | S>>BDBU_TUTB_TUTB_1 | not in atlas top list | 12.5% | Other 91%, Origin 9% | Origin -307 |
| VICNSW | cap | N>>NIL_1_7 | not in atlas top list | 29.7% | Other 53%, Snowy Hydro 37%, Origin 8% | Snowy Hydro 255, Origin -253 |
| VICNSW | energy | V^^N_NIL_1 | Voltage Stability | 33.2% | Other 46%, Snowy Hydro 29%, AGL 13% | Snowy Hydro 255, AGL -405 |
| VICSA | cap | VS_600_TEST | Other | 44.0% | Other 92%, Alinta 4%, AGL 3% | Alinta -24, AGL 189 |
| VICSA | energy | VS_600_TEST | Other | 31.0% | Other 92%, Alinta 4%, AGL 3% | Alinta -24, AGL 189 |

*Constraints ranked by directional residue in the intervals where each constraint set the limit, from the constraint data folders. When a constraint has no generator terms, the next constraint by residue is added. Family comes from the constraint atlas where it lists the constraint. 2024-09-01 to 2026-07-01. Residue share is of the direction's band residue. Portfolio shares weight each unit by |coefficient| × registered MW on the constraint's left-hand side. The last column is each named portfolio's base-case net position in MW in the destination region, 2025Q3 to 2026Q2. [33] [31]*

The constraints that earn the most residue are dominated by generators outside the named gentailers. On VICNSW the V^^N_NIL_1 voltage stability equation earned a third of the energy-band residue in the atlas window. Its left-hand side is weighted towards Other (46%) and Snowy Hydro (29%) units. AGL holds 13% and ran a base-case NSW position of -405 MW. A portfolio with generation on a binding equation and a short retail position in the destination sits on both sides of the constraint. Its units enter the limit equation, and the destination price applies to its retail load. This study did not observe whether any portfolio dispatched to move a limit. On QLDNSW the largest equation is the QN+RAISE_NIL frequency constraint, which has no generator terms, so no portfolio sits on it. This study does not observe SRA holdings, so it cannot say whether exposed portfolios hold the matching units. [33] [31]

**Exhibit 26. Short destination gentailers coincide with cap-band residue, through demand on QLDNSW and through time on VICSA**

| Direction | Block | Position third | Mean net MW | Counter-natural share | Cap-band cash | Energy-band cash | Cap-cap spread | Cap separation freq. | In 2022 | 2024 on |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | evening | short | -1,999 | 15.4% | A$251,042 | A$33,117 | -10.43 | 10.38% | 22.2% | 47.8% |
| QLDNSW | evening | middle | -1,525 | 21.2% | A$107,545 | A$15,719 | -11.19 | 2.36% | 23.1% | 48.8% |
| QLDNSW | evening | long | -1,140 | 16.9% | A$817 | A$10,203 | -12.58 | 0.07% | 17.9% | 61.0% |
| VICNSW | evening | short | -1,999 | 15.1% | A$67,865 | A$59,702 | 51.58 | 11.05% | 22.2% | 47.8% |
| VICNSW | evening | middle | -1,525 | 17.4% | A$15,732 | A$61,888 | 63.93 | 2.80% | 23.1% | 48.8% |
| VICNSW | evening | long | -1,140 | 12.8% | A$2,154 | A$69,525 | 2.17 | 0.27% | 17.9% | 61.0% |
| VICSA | evening | short | -206 | 11.1% | A$148,735 | A$27,009 | 74.64 | 16.78% | 36.7% | 24.4% |
| VICSA | evening | middle | -7 | 19.8% | A$50,046 | A$14,278 | 36.35 | 3.75% | 20.5% | 53.3% |
| VICSA | evening | long | 171 | 21.4% | A$688 | A$6,282 | 0.16 | 0.27% | 6.0% | 79.8% |

*Evening day-blocks split into thirds by the destination region's summed gentailer net position (base case), October 2021 to June 2026. Cash is total residue per day-block in A$, not per unit. The year columns give each third's share of day-blocks in 2022 and from 2024. [34]*

On QLDNSW evenings, the shortest third of NSW gentailer positions coincided with A$251,042 of cap-band residue per day-block. The longest third coincided with A$817. Retail load scales with regional demand, so on QLDNSW the short third is largely the high-demand third. On VICSA the thirds track time more than demand. 36.7% of the short third falls in 2022 and 79.8% of the long third falls from 2024, so the VICSA ranking mixes demand with changes in SA portfolios over the window. The table does not show that portfolio positions cause scarcity. It shows that on QLDNSW the days when NSW retailers are most exposed are the days that fill the import SRA. [34]

## Valuing a quarter from regional states

A quarter value is the sum over blocks and joint states of state frequency × mean state value × days in the quarter, using comparable days from the same season. With historical frequencies it reproduces the realised mean quarter to within 0.27%. The worked view raises the frequency of NSW evenings whose assumed margin is gas or cap by 50% and scales the other evening states down so frequencies still sum to one. [35] [36]

**Exhibit 27. A more frequent NSW evening shortfall lifts QLDNSW through the cap band and barely moves VICNSW**

| Direction | Season | Energy, historical | Cap, historical | Total, historical | Energy, shifted | Cap, shifted | Total, shifted | Change |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | Q1 summer | A$6,606 | A$9,982 | A$16,588 | A$6,808 | A$13,757 | A$20,565 | 24.0% |
| QLDNSW | Q2 autumn | A$17,711 | A$26,356 | A$44,067 | A$18,187 | A$36,561 | A$54,748 | 24.2% |
| QLDNSW | Q3 winter | A$19,947 | A$13,327 | A$33,274 | A$20,604 | A$14,958 | A$35,562 | 6.9% |
| QLDNSW | Q4 spring | A$8,930 | A$11,076 | A$20,006 | A$9,217 | A$12,222 | A$21,438 | 7.2% |
| VICNSW | Q1 summer | A$15,424 | A$1,508 | A$16,932 | A$15,524 | A$2,055 | A$17,579 | 3.8% |
| VICNSW | Q2 autumn | A$21,873 | A$7,372 | A$29,245 | A$21,408 | A$8,334 | A$29,742 | 1.7% |
| VICNSW | Q3 winter | A$28,286 | A$2,626 | A$30,913 | A$27,802 | A$3,032 | A$30,834 | -0.3% |
| VICNSW | Q4 spring | A$23,717 | A$2,858 | A$26,575 | A$23,791 | A$3,637 | A$27,428 | 3.2% |

*A$ per unit per quarter. Historical uses observed state frequencies. Shifted applies the view. Each season averages four or five quarters, October 2021 to June 2026. QLDNSW April to June cap-band cash per unit was A$14,767 in 2022Q2, A$2,300 in 2023Q2, A$55,811 in 2024Q2, A$58,889 in 2025Q2, A$13 in 2026Q2. 2024Q2 and 2025Q2 supplied 87.0% of it, so the Q2 class means that the view scales rest mainly on those two quarters. [36] [35]*

For QLDNSW in April to June, the view raises the quarter from A$44,067 to A$54,748 per unit. The cap band supplies 95.5% of the change. VICNSW moves from A$29,245 to A$29,742. VICNSW earns 91.8% of its cash in the energy band outside 2022, so a view on NSW evening scarcity moves it little. QLDNSW April to June cap-band cash per unit was A$14,767 in 2022Q2, A$2,300 in 2023Q2, A$55,811 in 2024Q2, A$58,889 in 2025Q2, A$13 in 2026Q2. 2024Q2 and 2025Q2 supplied 87.0% of it, so the Q2 class means that the view scales rest mainly on those two quarters. [36] [11] [13]

**Exhibit 28. The same view moves the cap-cap spread more than the clipped spread**

| Direction | Season | Swap, historical | Clipped, historical | Cap-cap, historical | Swap, shifted | Clipped, shifted | Cap-cap, shifted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QLDNSW | Q1 summer | -18.18 | -6.20 | -11.98 | -15.83 | -5.81 | -10.02 |
| QLDNSW | Q2 autumn | 22.13 | 12.84 | 9.29 | 28.41 | 13.48 | 14.92 |
| QLDNSW | Q3 winter | 12.79 | 14.19 | -1.40 | 15.36 | 15.00 | 0.37 |
| QLDNSW | Q4 spring | -1.41 | -0.79 | -0.63 | -0.76 | -0.15 | -0.61 |
| VICNSW | Q1 summer | 33.97 | 29.53 | 4.44 | 37.61 | 30.08 | 7.54 |
| VICNSW | Q2 autumn | 42.74 | 21.39 | 21.35 | 50.45 | 21.39 | 29.06 |
| VICNSW | Q3 winter | 23.62 | 23.02 | 0.60 | 24.04 | 22.74 | 1.30 |
| VICNSW | Q4 spring | 52.65 | 39.37 | 13.28 | 54.46 | 40.05 | 14.40 |

*Hour-weighted quarter mean A$/MWh, destination minus origin, under historical and shifted state frequencies. [36]*

![Exhibit 29. Where the shifted view adds value](figures/exhibit-09.png)

*Exhibit 29. Where the shifted view adds value. Shifted minus historical quarter value per unit by band. Seasons Q1 to Q4. [36]*

A trader who wants the energy-band value alone holds the SRA and sells the cap-cap spread, short the destination cap and long the origin cap. Per MWh the hedge pays the destination price above A$300 and receives the origin price above A$300, whatever flows. The SRA pays only for flow that reaches the destination while prices are separated. The next table splits cap-band intervals and cash by which region was above the strike. [11]

**Exhibit 30. What a cap-cap hedge leaves behind**

| Direction | Period | Destination-only intervals | Joint intervals | Origin-only intervals | Cap cash, destination-only | Cap cash, joint | Cap cash, origin-only | Destination cap payout | Origin cap payout | Cap-band loss share | Energy-band loss share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VICNSW | Full window | 31.1% | 55.5% | 13.4% | 79.0% | 21.0% | 0.01% | 18.91 | 8.51 | 7.4% | 8.5% |
| VICNSW | 2022 only | 25.2% | 66.7% | 8.1% | 66.7% | 33.3% | 0.01% | 24.59 | 16.80 | 10.2% | 7.3% |
| VICNSW | Excluding 2022 | 47.6% | 23.8% | 28.6% | 98.1% | 1.9% | 0.01% | 17.40 | 6.29 | 2.8% | 8.9% |
| NSWVIC | Full window | 13.4% | 55.5% | 31.1% | 88.3% | 11.7% | 0.01% | 8.51 | 18.91 | 11.0% | 6.0% |
| NSWVIC | 2022 only | 8.1% | 66.7% | 25.2% | 65.1% | 34.9% | 0.00% | 16.80 | 24.59 | 27.7% | 27.5% |
| NSWVIC | Excluding 2022 | 28.6% | 23.8% | 47.6% | 94.2% | 5.7% | 0.02% | 6.29 | 17.40 | 5.4% | 3.3% |
| QLDNSW | Full window | 18.7% | 51.6% | 29.8% | 76.1% | 23.9% | 0.02% | 18.91 | 20.05 | 7.2% | 14.2% |
| QLDNSW | 2022 only | 16.5% | 58.9% | 24.6% | 75.1% | 24.9% | 0.01% | 24.59 | 48.78 | 19.8% | 21.3% |
| QLDNSW | Excluding 2022 | 24.5% | 31.7% | 43.8% | 76.3% | 23.7% | 0.03% | 17.40 | 12.40 | 5.0% | 12.8% |
| NSWQLD | Full window | 29.8% | 51.6% | 18.7% | 73.7% | 26.3% | 0.00% | 20.05 | 18.91 | 4.2% | 21.7% |
| NSWQLD | 2022 only | 24.6% | 58.9% | 16.5% | 77.6% | 22.4% | 0.00% | 48.78 | 24.59 | 6.2% | 28.5% |
| NSWQLD | Excluding 2022 | 43.8% | 31.7% | 24.5% | 70.6% | 29.4% | 0.01% | 12.40 | 17.40 | 2.6% | 19.4% |
| VICSA | Full window | 41.9% | 51.2% | 6.9% | 90.4% | 9.6% | 0.00% | 24.43 | 8.51 | 3.3% | 17.4% |
| VICSA | 2022 only | 24.3% | 68.4% | 7.3% | 77.4% | 22.6% | 0.00% | 39.51 | 16.80 | 7.9% | 24.5% |
| VICSA | Excluding 2022 | 70.0% | 23.9% | 6.1% | 94.5% | 5.5% | 0.00% | 20.40 | 6.29 | 1.8% | 16.0% |
| SAVIC | Full window | 6.9% | 51.2% | 41.9% | 54.0% | 46.0% | 0.00% | 8.51 | 24.43 | 23.1% | 9.5% |
| SAVIC | 2022 only | 7.3% | 68.4% | 24.3% | 50.2% | 49.8% | 0.00% | 16.80 | 39.51 | 31.3% | 10.5% |
| SAVIC | Excluding 2022 | 6.1% | 23.9% | 70.0% | 56.0% | 44.0% | 0.00% | 6.29 | 20.40 | 18.0% | 9.1% |

*Shares of cap-band intervals and cap-band cash by which region exceeded A$300/MWh, the mean destination and origin cap payouts in A$/MWh over all intervals, and loss shares by band, October 2021 to June 2026. Origin-only intervals earn almost no cash in this direction. [11] [10]*

Joint scarcity is the first residual risk. When both regions exceed the strike, the two caps net to the price spread, which the hedger pays, while SRA cash depends on how much flow reaches the destination. Joint intervals were 51.6% of QLDNSW cap-band intervals and earned 23.9% of its cap-band cash. Destination-only scarcity with little qualifying flow is the second. The hedger pays the full destination excess, and the SRA earns only on the flow that reaches the destination, which falls when the interconnector is limited or flows the other way. Destination-only intervals were 18.7% of QLDNSW cap-band intervals and earned 76.1% of its cap-band cash. The third is the energy-band cash itself, which the hedge never touches. Its frequency and severity carry the whole energy-band value, and losses took 14.2% of QLDNSW lossless energy-band residue and 8.5% on VICNSW. [11]

Origin-only scarcity is not a risk for this position. The long origin cap pays the hedger the origin excess, while the SRA earns 0.02% of QLDNSW cap-band cash in those intervals. They were 29.8% of QLDNSW cap-band intervals and 13.4% on VICNSW. The basis there favours the hedger. [11]

![Exhibit 31. Quarterly cap-band SRA cash against the cap-cap spread](figures/exhibit-10.png)

*Exhibit 31. Quarterly cap-band SRA cash against the cap-cap spread. One point per quarter, October 2021 to June 2026, 19 quarters per direction. A tight line would mean a fixed cap-cap hedge ratio strips the cap band. [13]*

Across 19 quarters the correlation between QLDNSW cap-band cash and the cap-cap spread was 0.72, and 0.87 without 2022. In 2022 Queensland was the scarcer region in several quarters, so the cap-cap spread was negative while QLDNSW still earned cap-band cash. For VICNSW the correlations were 0.48 and 0.65. Outside 2022 a cap-cap hedge would have moved with QLDNSW cap-band cash. In a quarter of origin scarcity both legs paid this position, since the SRA still earned cap-band cash and the hedger received the net origin excess. [13]

## Basslink notional residue and the loop period

Basslink had no SRA units before July 2026. This study computes a notional residue with the same formula on metered flow and loss factors and 500 notional units. The figures are labelled notional everywhere. [9] [37] [10]

**Exhibit 32. Basslink notional residue per unit by year**

| Direction | Year | Quarters | Unit cash | Energy band | Cap band | Cap share | Mean flow MW | Swap spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TASVIC (notional) | 2021 | 1 | A$15,571 | A$15,548 | A$22 | 0.1% | 9 | -1.82 |
| TASVIC (notional) | 2022 | 4 | A$21,618 | A$7,041 | A$14,577 | 67.4% | -75 | -12.95 |
| TASVIC (notional) | 2023 | 4 | A$30,524 | A$25,881 | A$4,642 | 15.2% | -79 | -0.95 |
| TASVIC (notional) | 2024 | 4 | A$21,771 | A$10,355 | A$11,416 | 52.4% | -189 | -13.65 |
| TASVIC (notional) | 2025 | 4 | A$18,588 | A$6,771 | A$11,817 | 63.6% | -149 | -18.12 |
| TASVIC (notional) | 2026 | 2 | A$2,693 | A$2,319 | A$375 | 13.9% | -55 | -40.86 |
| VICTAS (notional) | 2021 | 1 | A$21,043 | A$20,695 | A$348 | 1.7% | -9 | 1.82 |
| VICTAS (notional) | 2022 | 4 | A$30,691 | A$27,005 | A$3,687 | 12.0% | 75 | 12.95 |
| VICTAS (notional) | 2023 | 4 | A$31,246 | A$30,416 | A$829 | 2.7% | 79 | 0.95 |
| VICTAS (notional) | 2024 | 4 | A$41,717 | A$39,388 | A$2,328 | 5.6% | 189 | 13.65 |
| VICTAS (notional) | 2025 | 4 | A$46,715 | A$46,498 | A$217 | 0.5% | 149 | 18.12 |
| VICTAS (notional) | 2026 | 2 | A$24,099 | A$23,694 | A$405 | 1.7% | 55 | 40.86 |

*Notional A$ per unit per quarter, 500 units, metered flow, October 2021 to June 2026. Mean flow is towards the destination. [37]*

**Exhibit 33. EnergyConnect commissioning windows, October and November 2026**

| Era | Window | Days | Dates | Median flow | Median SA less NSW | Eastbound share |
| --- | --- | --- | --- | --- | --- | --- |
| pec_oct | Midday | 31 | 2026-10-01 to 2026-10-31 | 15 | -93.12 | 26.8% |
| pec_oct | Evening | 31 | 2026-10-01 to 2026-10-31 | -56 | -14.40 | 68.1% |
| pec_nov_150 | Midday | 3 | 2026-11-01 to 2026-11-03 | 0 | -106.60 | 0.0% |
| pec_nov_150 | Evening | 3 | 2026-11-01 to 2026-11-03 | -73 | -17.71 | 76.7% |
| pec_cutover | Midday | 1 | 2026-11-04 to 2026-11-04 | 28 | -153.73 | 20.0% |
| pec_cutover | Evening | 1 | 2026-11-04 to 2026-11-04 | -255 | -96.37 | 90.0% |
| pec_testing | Midday | 18 | 2026-11-05 to 2026-11-22 | 232 | -71.89 | 12.2% |
| pec_testing | Evening | 18 | 2026-11-05 to 2026-11-22 | -80 | -10.62 | 55.6% |

*Median NSW-to-SA flow in MW and median SA less NSW price in A$/MWh over midday (10:00 to 15:00) and evening (16:00 to 21:00) half-hours in each commissioning era. Eastbound share is the share of those half-hours with flow from SA to NSW. Descriptive only. The windows lie outside this study's panel. [38]*

The congestion-drivers study repeated the 18 commissioning days from 2026-11-05 to 2026-11-22 across 2027Q1. The result is a stress case, not a forecast. VICNSW came to A$7,699 per unit with a P10 to P90 range of A$6,899 to A$8,549. The loop changes which directions share residue and how flow splits around it, so the regional states of this study do not transfer to the loop period without a separate settlement record. [39] [38]

## Limitations, methods and reproduction

This study describes history. It fits no forecasting model and uses no forward prices. Regional states use realised availability, demand and fuel prices, so the values are conditional on knowing the state. A forward valuation needs a view on state frequencies from information available at the trade date. [9]

| Assumption | Value |
| --- | --- |
| Window | Intervals ending 2021-10-01 00:05 to 2026-07-01 00:00, fixed NEM time (UTC+10). Hour, day and quarter use interval end minus five minutes. |
| Blocks | Midday 10:00 to 15:00, evening 16:00 to 21:00, overnight all other hours, by interval-start hour. |
| Cap strike | A$300/MWh. An interval is cap band if either regional price exceeds it. |
| Coal | Fixed A$/MWh: NSW 80, QLD 70, VIC 50. 2022 stress case: NSW 120, QLD 95, VIC 50. 50% of available coal offered A$1 below VRE. |
| Gas | 10 GJ/MWh × daily hub price: NSW STTM_SYD, QLD STTM_BRI, SA STTM_ADL, VIC DWGM, TAS DWGM. |
| Wind and solar | Minus the CER quarter-end LGC spot price. |
| Hydro | 0.9 × regional gas cost in the evening. Regional coal cost + A$10 otherwise. |
| Batteries | Do not set price in the assumed stack. Net discharge reduces the demand the stack must meet. |
| Peakers | Hedged gas and hydro capacity offers at cost. The unhedged share, liquid fuel and any shortfall sit above A$300. |
| Hedge cases | Low: 60% coal swap cover and 60% peaker cap cover. Base: 85% coal swap cover and 75% peaker cap cover. Full: 100% coal swap cover and 100% peaker cap cover. Base case for headlines. |
| Retail load | AER small-customer share × regional demand × 0.45. |
| Natural flow | Sign of destination minus origin marginal cost. A gap within A$5/MWh is balanced. |

The table below compares hourly reconstructed operational demand with the drivers panel. Bias and MAE are in MW. [16]

| Region | Months | Mean bias | Mean MAE | MAE % |
| --- | --- | --- | --- | --- |
| NSW | 34 | 33.0 | 33.6 | 0.46 |
| QLD | 34 | 8.6 | 9.0 | 0.15 |
| SA | 34 | 6.4 | 6.4 | 0.52 |
| TAS | 34 | 1.6 | 1.6 | 0.15 |
| VIC | 34 | 45.5 | 45.6 | 0.98 |

The dispatch stage read 57 monthly DISPATCHLOAD archives, 5.6 GB in total, and kept hourly unit aggregates. The setter stage read 1,735 daily NemPriceSetter files. Every file's URL, size, SHA-256 and retrieval time is in the archive evidence. Raw archives were deleted after aggregation. The September 2025 DISPATCHLOAD archive lacks 20 hours on 30 September. The study leaves them unfilled, so the pair panel has one fewer day than the residue panel. [40]

| Context source | Bytes | SHA-256 | Retrieved |
| --- | --- | --- | --- |
| https://www.aemo.com.au/-/media/files/gas/sttm/data/sttm-price-and-withdrawals.xlsx | 1,699,764 | d239b47789f938412a2748a4ff65c5d5b237c4aadf124a82d9361bd7edd5ef3e | 2026-12-08 |
| https://www.aemo.com.au/-/media/files/gas/dwgm/dwgm-prices-and-demand.xlsx | 940,388 | d99624b916c5a8c5d170af8d0aad88cb5c3401bfc497f0f86e1ddd898d497b4b | 2026-12-08 |
| https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx | 588,632 | d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14 | 2026-12-08 |
| https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXUSAL | 12,102 | 28f4c340f8e7375943ae91122ba82dfecb1e7907c5146fb05395c5d4ce63b101 | 2026-12-08 |

Offer data would close the largest gap. The assumed stack prices each technology at fuel cost, and the merit-order section shows where that fails. Bid and offer files for the same window would replace assumed costs with offered prices and let the stack represent batteries. The offer data plan sets out the download, the storage budget and the decision gate. [25]

Rebuild the study from the repository root with these commands. The acquisition stages skip completed months.

```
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

[3] [The conditions behind congestion, congestion-drivers report, December 2026](../congestion_drivers/report.md)

[4] [Earlier published figures recomputed on this panel, with flagged differences](evidence/prior_findings_check.csv)

[5] [Quarter-ahead unit cash and spread legs](../congestion_drivers/evidence/quarter_ahead_cash.csv)

[6] [Held-out quarterly cap hedge residuals](../congestion_drivers/evidence/quarter_ahead_hedges.csv)

[7] [Block-model auction benchmark scores](../congestion_drivers/evidence/quarter_benchmark_scores.csv)

[8] [Dispatch replay cases and gate results](../congestion_drivers/evidence/replay_catalog.json)

[9] [Congestion attribution v1 study specification](../../execution/congestion_attribution_v1/SPEC.md)

[10] [Residue bands by direction, quarter and band, with reconciliation checks](evidence/residue_bands_quarterly.csv)

[11] [Band decomposition by direction and period](evidence/report_band_decomposition.csv)

[12] [Dated coal, gas, closure and market events](evidence/context/policy_events.csv)

[13] [Quarterly unit cash and spread legs by direction](evidence/report_cap_quarterly.csv)

[14] [Regional stack states by quarter, block and hedge case](evidence/stack_states_quarterly.csv)

[15] [Dated DUID registry with portfolio and fuel](evidence/unit_registry.csv)

[16] [Operational demand reconstruction against the drivers panel](evidence/demand_reconstruction.csv)

[17] [Observed NEMDE setter shares by region and quarter](evidence/report_setter_quarterly.csv)

[18] [Residue earned in intervals whose destination setter weight was entirely remote, by direction and year](evidence/remote_setter_residue.csv)

[19] [Daily STTM and DWGM gas prices](evidence/context/gas_daily.csv)

[20] [Regional offer costs used by the assumed stack, by year](evidence/report_marginal_costs.csv)

[21] [LGC quarter-end spot prices reported by the Clean Energy Regulator](evidence/context/lgc_quarterly.csv)

[22] [Newcastle coal export price and the AUD exchange rate](evidence/context/coal_newc_monthly.csv)

[23] [Assumed against observed marginal technology by region and block](evidence/setter_confusion.csv)

[24] [Setter agreement before and after the coal minimum-load tier](evidence/report_setter_agreement.csv)

[25] [Offer data plan and decision gate](../../execution/congestion_attribution_v1/BID_DATA_PLAN.md)

[26] [Natural against observed flow by direction, joint class and relation](evidence/natural_flow_summary.csv)

[27] [Day-block values by direction, season, block and joint class](evidence/state_values.csv)

[28] [Day-block values by destination marginal technology](evidence/report_dest_state_values.csv)

[29] [Portfolio positions by region, quarter and block](evidence/portfolio_positions.csv)

[30] [Retail small-customer shares by portfolio, region and year](evidence/retail_shares.csv)

[31] [Portfolio positions summarised for 2022 and the last four quarters](evidence/report_position_summary.csv)

[32] [Revealed cover by portfolio, region and quarter](evidence/revealed_cover.csv)

[33] [Constraint co-ownership by direction and band](evidence/constraint_coownership.csv)

[34] [Destination gentailer position against flow and residue](evidence/portfolio_flow_relation.csv)

[35] [Quarter view worked examples for QLDNSW and VICNSW](evidence/quarter_view_examples.csv)

[36] [Quarter view totals by band and spread leg](evidence/report_quarter_view_totals.csv)

[37] [Basslink notional residue by year](evidence/report_basslink_notional.csv)

[38] [EnergyConnect commissioning windows](../congestion_drivers/evidence/pec_commissioning_windows.csv)

[39] [Commissioning stress quarter, 2027Q1](../congestion_drivers/evidence/quarter_commissioning_stress.json)

[40] [AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256](evidence/report_source_archives.csv)

[41] [Context source files with bytes and SHA-256](evidence/context/sources.json)

- [evidence/constraint_coownership.csv](evidence/constraint_coownership.csv)

- [evidence/context/coal_newc_monthly.csv](evidence/context/coal_newc_monthly.csv)

- [evidence/context/gas_daily.csv](evidence/context/gas_daily.csv)

- [evidence/context/lgc_quarterly.csv](evidence/context/lgc_quarterly.csv)

- [evidence/context/policy_events.csv](evidence/context/policy_events.csv)

- [evidence/context/sources.json](evidence/context/sources.json)

- [evidence/demand_reconstruction.csv](evidence/demand_reconstruction.csv)

- [evidence/natural_flow_summary.csv](evidence/natural_flow_summary.csv)

- [evidence/portfolio_flow_relation.csv](evidence/portfolio_flow_relation.csv)

- [evidence/portfolio_positions.csv](evidence/portfolio_positions.csv)

- [evidence/prior_findings_check.csv](evidence/prior_findings_check.csv)

- [evidence/quarter_view_examples.csv](evidence/quarter_view_examples.csv)

- [evidence/remote_setter_residue.csv](evidence/remote_setter_residue.csv)

- [evidence/report_band_decomposition.csv](evidence/report_band_decomposition.csv)

- [evidence/report_basslink_notional.csv](evidence/report_basslink_notional.csv)

- [evidence/report_cap_quarterly.csv](evidence/report_cap_quarterly.csv)

- [evidence/report_dest_state_values.csv](evidence/report_dest_state_values.csv)

- [evidence/report_marginal_costs.csv](evidence/report_marginal_costs.csv)

- [evidence/report_position_summary.csv](evidence/report_position_summary.csv)

- [evidence/report_quarter_view_totals.csv](evidence/report_quarter_view_totals.csv)

- [evidence/report_setter_agreement.csv](evidence/report_setter_agreement.csv)

- [evidence/report_setter_quarterly.csv](evidence/report_setter_quarterly.csv)

- [evidence/report_source_archives.csv](evidence/report_source_archives.csv)

- [evidence/residue_bands_quarterly.csv](evidence/residue_bands_quarterly.csv)

- [evidence/retail_shares.csv](evidence/retail_shares.csv)

- [evidence/revealed_cover.csv](evidence/revealed_cover.csv)

- [evidence/setter_confusion.csv](evidence/setter_confusion.csv)

- [evidence/stack_states_quarterly.csv](evidence/stack_states_quarterly.csv)

- [evidence/state_values.csv](evidence/state_values.csv)

- [evidence/unit_registry.csv](evidence/unit_registry.csv)

| Evidence file | SHA-256 |
| --- | --- |
| evidence/constraint_coownership.csv | 037f9afc69cf049b2c9d532622b3be65d4fc01fef7229e1cb0c12364b88ddb59 |
| evidence/context/coal_newc_monthly.csv | c5888588850da09a29e5f05ed5516d518d0ee7a3f24305c36769f3086879380b |
| evidence/context/gas_daily.csv | 2a98f2677961ff49d1502bbc7d88b5e9a34799efd2e2750eb10640805ba8fdd7 |
| evidence/context/lgc_quarterly.csv | 8b1c79a65395d6303b12254b2d0b7f789c8065e4e9714a299d65778bf695477b |
| evidence/context/policy_events.csv | 63167e260bb2deebcdc32b761896304b52bc1130404ec303ed1e7c4c7879b022 |
| evidence/context/sources.json | 9bf6fc9067736368aed9a458b79261fcb43540685e2207f9f3dc24886e5e2f95 |
| evidence/demand_reconstruction.csv | 60b9c9e183c048c9233d50fc5090b0525cfcade5f01a0b92b03bf8d78f552e87 |
| evidence/natural_flow_summary.csv | 1534773865178d423dda3f90f754a591e8862cd2adc12da0cfb353b1c19301bc |
| evidence/portfolio_flow_relation.csv | 8f7ffa83eef390d449eea86f32765166fec92f6ebf411e2a84c67751ada2fd35 |
| evidence/portfolio_positions.csv | 34edd730576017a8c1939a329bbae6237e18832b230afd9809eab099c28c6165 |
| evidence/prior_findings_check.csv | 168d3c2b995264610e0d98ad5e8ab2d68af4a16b672f9c25608dfeb29257057a |
| evidence/quarter_view_examples.csv | 6874fb947556f82be943b837fdf7d97bc60359e3d087421ea06faee6936459aa |
| evidence/remote_setter_residue.csv | b0f85b4ce75588c9f32239ad47e70193d1599d384b451165d1911dbb24ccedab |
| evidence/report_band_decomposition.csv | ad004aab9b9a84d3decb3c0197a1239c44c9be6ff6b65cf965fd085db174ee81 |
| evidence/report_basslink_notional.csv | e490ce3b4511a56352a5845d3caa88b6ca5b6dd3a4069f15837f8309bc355c26 |
| evidence/report_cap_quarterly.csv | 19ffc53a689856d27bdc15f673a84cfac6ec7bf52f896defc74bb909f8e1d0b4 |
| evidence/report_dest_state_values.csv | bc34f7dce5b0779ca62918b2efabbf8d6b6eb5748dd3ac44a82fc51a9ff24218 |
| evidence/report_marginal_costs.csv | fe6ab03bfc324939761f8e1afcba887a6f1e00421dd53fc78bb6dea6401c7b94 |
| evidence/report_position_summary.csv | 298312b00c42b1ca018f52de80b0faec833173d952387cc732cc449cdbe9911c |
| evidence/report_quarter_view_totals.csv | 1d551404409972c848166110d3a5aaf1c21a476e9fb8a9a7411abaa21f0c6c71 |
| evidence/report_setter_agreement.csv | f52ef6b651eba7069bb31b3cebca33e7422edd883e55ee19f3d9540823eceff5 |
| evidence/report_setter_quarterly.csv | b55d61a6db67e05e7b8147ca21b0183cce2c40d35eb549c6fec9904c705f83e2 |
| evidence/report_source_archives.csv | 5817bdfa19cf24ccd9e888e26da024e69e176e9001a1d366f55ec5776368e9ea |
| evidence/residue_bands_quarterly.csv | 21adf36bd5a618308058d3e7dbc83d083a7aef58ce6cf337af475f1303e4b3f3 |
| evidence/retail_shares.csv | 65191d957f9115dbd6fa413ddb6cc719110eb019cbd19b8e72354cd8e818a674 |
| evidence/revealed_cover.csv | baf40da2ddd6a62bab43a5543a8083fae7a8ad2e36fbe2285fe5f35a4abbeccb |
| evidence/setter_confusion.csv | 3f297bd273d0a02c008c6975da206db5ae0b6a1c403dda07dd0a2fe9914e6eff |
| evidence/stack_states_quarterly.csv | f67763bd05e48098ba3f0910158286e48e42b3a61629c8e02f0e8e0101a22e60 |
| evidence/state_values.csv | 7538cc05d656156aef17956c5172eb405ea04a19e30a5829e909175b2e554b47 |
| evidence/unit_registry.csv | a315877c1fc4178440d712e336e463abdd2257be5b23fb345c7cbef8c554a7da |
