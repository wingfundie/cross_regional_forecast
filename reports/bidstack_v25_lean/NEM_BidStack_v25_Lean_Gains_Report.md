# NEM quarterly bid stack | Gains from dated fleet and offer allocation

Lean 80/20 research track · v25_lean · National Electricity Market · Fixed NEM time (UTC+10)

## 01  Headline gains and their limits

An offer stack adds the megawatts that generators bid at or below each price. A forecast can miss because it assigns the wrong capacity to a unit or because it allocates the wrong share below the price threshold. The largest matched reduction in evening error came from estimating capacity unit by unit for each delivery date instead of carrying historical MW forward.

- On the same daily draws, dated capacity reduced Mode B evening mean absolute error (MAE) by 106.2 MW at T−90 and 167.1 MW at T−1. The combined target correction and refit reduced MAE by 2.30 and 2.17 MW on the preceding step.
- The updated B1 allocation reduced evening MAE by a further 70.24 and 60.38 MW on identical coherent paths. Its longer-lead solar-trough error increased.
- The short-lead intervals covered 72.07% to 76.82% of hourly outcomes after marginal calibration. The nominal target was 80%. The alarm still detected only 6 of 96 events in the opening hour.
- The previously inspected boundary quarter produced corrected MAE reductions of 40.70% in NSW1 and 64.27% in QLD1. It cannot provide prospective confirmation.

The rolling sample runs from 1 Oct 2025 to 30 Jun 2026. Each complete route covers 1,365 region-days and 327,600 hourly price observations across 15 equally weighted region-quarter cells. T−90 and T−1 denote days before the quarter begins. Mode A uses realised future inputs. Mode B replays historical drivers with retrospective capacity evidence. Both are conditional research comparisons.

| Source of change | Measure | First comparison | Second comparison |
| --- | ---: | ---: | ---: |
| Target definition | Paired A$300 cell sums | Blocks | Evening half-hours |
| Signed migration | Corrected less legacy, summed MW | −46,788.1 | −121,123.5 |
| Rolling comparison | All five regions | T−90 | T−1 |
| Target plus refit | Same-code change in B evening MAE, MW | −2.30 | −2.17 |
| Dated fleet | B4 MSE cut, 5 daily paths | 20.62% | 33.62% |
| Dated fleet | B4 MSE cut, 50 coherent paths | 17.99% | 29.36% |
| B1_v25 | Mean peak loss cut, Mode A | 10.79% | 17.95% |
| B1_v25 | Mean peak loss cut, Mode B | 10.31% | 10.14% |
| Whole comparison | B evening MAE, frozen to updated, MW | 905.1 → 705.6 | 892.3 → 628.8 |
| Raw interval | B coverage, frozen to updated | 17.80% → 39.65% | 19.31% → 42.82% |
| Marginal interval | B coverage across innovation weights | Abstained | 72.07%–76.82% |
| Boundary diagnostic | Daily B4 MAE change | NSW1 | QLD1 |
| v1_legacy | Q3 2026, evaluation only | −40.32% | −64.27% |
| v2_corrected | Q3 2026, evaluation only | −40.70% | −64.27% |

These rows have different denominators. Migration counts movements in submitted offers. The fleet comparison uses mean squared error (MSE) in MW². The B1 comparison uses the mean of evening and tightest half-hour MAE. Percentage changes across these measures cannot be added.

> Research use only. All 10 region and lead choices retained the prespecified B1_v25 fallback. No challenger cleared the combined error, event and raw coverage tests.

Evidence  ·  [Protocol, calendar and campaign record](../../execution/bidstack_v25_lean/v25_lean_campaign_summary.json)  ·  [Matched sequence of changes](../../execution/bidstack_v25_lean/ablation_waterfall.csv)  ·  [Regional eligibility decisions](../../execution/bidstack_v25_lean/promotion_decisions_v25.json)  ·  [Frozen v1 rolling results](../../execution/bidstack_v1/rolling_scores.csv)  ·  [Frozen v1 backtest and boundary reference](../../execution/bidstack_v1/phase4_backtest_summary.json)

## 02  How directional loss factors change the target

A bidirectional unit (BDU) can submit offers to generate and bids to consume. The legacy conversion used the primary transmission loss factor for generation. The correction divides a BDU generation price by the distribution loss factor times the secondary transmission factor where available. Load and other generation use the primary factor. The conversion changes which price thresholds include an offer, leaving its MW cap unchanged.

For QPSFB2, an illustrative A$290/MWh generation offer converts to A$284.79 at the regional reference node on the legacy basis and A$316.26 on the corrected basis. It leaves the A$300 stack without any change in the unit’s registered capacity.

Across 23 monthly snapshots, 51 dispatchable unit identifiers (DUIDs) had unequal factors in 809 of 1,010 registration slices. The affected units represented 10,563 MW on 30 Jun 2026. Only 29 DUIDs moved across an observed generation price knot. A registration repeated in two months contributes two slices.

![A$300 depth after directional price conversion](figures/fig1_bdu_target_migration.png)

At A$300/MWh, evening changes summed to −121,123.5 MW across matched entity half-hours, with 125,599.5 MW of absolute movement. SA1 accounted for 68.07% of the absolute total. The sum adds MW observations across time. It does not measure energy or simultaneous capacity.

| Region | Block signed MW | Block absolute MW | Evening signed MW | Evening absolute MW | Changed HH cells |
| --- | ---: | ---: | ---: | ---: | ---: |
| NSW1 | −4,722.1 | 4,945.5 | −13,348.0 | 14,715.0 | 358 |
| QLD1 | −1,180.8 | 1,180.8 | −2,356.0 | 2,356.0 | 30 |
| VIC1 | −9,726.8 | 10,334.4 | −19,930.0 | 23,039.0 | 233 |
| SA1 | −31,158.4 | 31,158.4 | −85,489.5 | 85,489.5 | 2,130 |
| TAS1 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| ALL | −46,788.1 | 47,619.1 | −121,123.5 | 125,599.5 | 2,751 |

The maximum non-BDU difference was 0.0 MW for blocks and 0.0 MW for half-hours. All 265,340 blocks and 637,356 evening cells matched. The 14/14 native gaps remain missing. The delivery-calendar cut excluded the final 48 five-minute positions, leaving 0 July spillover rows in Stage A.

On 18 Jan 2026, the SA1 minimum under the legacy T−1 transfer screen moved from 0.0 to −1.0348 MW. Crossing zero added a tight day. The T−90 version recorded 0 flips. The later local screen omits transfers, so its counts have a different interpretation.

The corrected load calculation cumulates willingness to pay from higher prices downwards. The paired native test holds that direction fixed to isolate the loss factor. An offer to consume cannot establish cleared charging, battery energy or dispatch.

Evidence  ·  [Directional loss factors and paired target audit](../../execution/bidstack_v25_lean/target_migration_audit.json)  ·  [Changes by region, quarter and price](../../execution/bidstack_v25_lean/target_migration_by_region_quarter.csv)

## 03  From corrected targets to dated fleet and bid allocation

The rolling test first reruns the legacy specification under the common code. It then scores the same predictions against corrected labels before fitting on corrected history. The difference from the published result to the same-code refit also includes mapping and screen changes. Only the latter two comparisons isolate the change of target and its refit.

Each evening score averages absolute errors at A$0, A$100 and A$300/MWh for hourly offers from 16:00 to 21:00. The separate B4 comparison takes the median across paths of each day’s five-hour block and scores it against the submitted block. The paired fleet test changes unit support on identical driver draws. Each of the 3 outer quarters improves under both sampling laws.

![Rolling MAE and the separate Q3 boundary comparison](figures/fig2_gains_waterfall_and_q3.png)

### Evening error through the Mode B sequence

| Lead | Specification | Paths | Evening MW | Step Δ MW | Tightest MW | B4 MSE MW² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| T−90 | Frozen v1 | 5 daily | 905.07 | Base | 945.20 | n/a |
| T−90 | Same-code refit | 5 daily | 904.60 | −0.47 | 930.83 | 1,400,030 |
| T−90 | Labels only | 5 daily | 902.50 | −2.10 | 928.46 | 1,394,982 |
| T−90 | Corrected refit | 5 daily | 902.31 | −0.20 | 928.25 | 1,394,772 |
| T−90 | Dated fleet | 5 daily | 796.09 | −106.21 | 812.05 | 1,107,188 |
| T−90 | Coherent paths | 50 coherent | 775.87 | −20.23 | 788.18 | 1,066,414 |
| T−90 | B1 v25 | 50 coherent | 705.62 | −70.24 | 697.22 | 892,748 |
| T−1 | Frozen v1 | 5 daily | 892.29 | Base | 930.67 | n/a |
| T−1 | Same-code refit | 5 daily | 886.73 | −5.56 | 912.29 | 1,347,854 |
| T−1 | Labels only | 5 daily | 884.77 | −1.96 | 910.22 | 1,342,960 |
| T−1 | Corrected refit | 5 daily | 884.56 | −0.21 | 909.96 | 1,342,682 |
| T−1 | Dated fleet | 5 daily | 717.41 | −167.15 | 728.88 | 891,241 |
| T−1 | Coherent paths | 50 coherent | 689.21 | −28.21 | 696.83 | 836,893 |
| T−1 | B1 v25 | 50 coherent | 628.82 | −60.38 | 616.72 | 714,337 |

The switch from 5 daily draws to 50 coherent paths changes both the ensemble size and the dependence between days. It is a separate step. The frozen tightest-hour convention also differs from the tie-aware refit. The archive reconciles 4,860 published measures to within 4.55e-13, subject to the legacy source limitation in the methods.

### Fleet scaling on matched B1 draws

| Lead | Sampling | B4 knot observations | Stale MW² | Dated MW² | MSE cut | Every quarter lower |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| T−90 | 5 daily | 4,095 | 1,394,772.5 | 1,107,187.6 | 20.62% | Yes |
| T−90 | 50 coherent | 4,095 | 1,300,310.5 | 1,066,414.3 | 17.99% | Yes |
| T−1 | 5 daily | 4,095 | 1,342,681.8 | 891,240.7 | 33.62% | Yes |
| T−1 | 50 coherent | 4,095 | 1,184,702.6 | 836,892.8 | 29.36% | Yes |

Rolling Mode B uses the unit’s pre-origin peak offer capped at its registration to estimate supported capacity. A newly registered unit with no operating record does not automatically supply nameplate MW. Mode A keeps observed capacity, so it cannot identify a fleet scaling gain.

### Seven B1 specifications at fixed driver inputs

The control normalises median allocations across price bands. The next specification takes medians of cumulative shares, then differences them back into bands. Subsequent steps use seasonal means, recent observations, a participation hurdle and a joint estimate of participation and allocation by load. The last step distributes block quantities across time subject to available capacity.

Each cell below is the mean of evening and tightest half-hour MAE, in MW. Parentheses give the change from the preceding row. Negative values reduce error. A single conditional path is used in A and the same dated coherent paths in B.

| B1 specification | A · T−90 | A · T−1 | B · T−90 | B · T−1 |
| --- | ---: | ---: | ---: | ---: |
| 1 · Legacy | 480.58 | 479.48 | 782.02 | 693.02 |
| 2 · Cumulative median | 469.54 (−11.04) | 467.53 (−11.95) | 752.35 (−29.67) | 662.08 (−30.94) |
| 3 · Seasonal mean | 482.53 (+12.99) | 478.90 (+11.38) | 713.98 (−38.37) | 629.07 (−33.00) |
| 4 · Trailing 90 days | 457.37 (−25.16) | 397.57 (−81.33) | 734.71 (+20.73) | 649.56 (+20.48) |
| 5 · Hurdle | 430.78 (−26.59) | 398.37 (+0.80) | 708.57 (−26.14) | 630.09 (−19.47) |
| 6 · Joint | 428.41 (−2.37) | 394.39 (−3.98) | 706.90 (−1.66) | 626.95 (−3.15) |
| 7 · B1 v25 | 428.73 (+0.32) | 393.43 (−0.96) | 701.42 (−5.48) | 622.77 (−4.17) |

The recent-history step increases loss in both Mode B runs. The participation and joint estimates subsequently recover part of that increase. At T−90 the final time allocation reduces boundary MAE from 823.86 to 749.31 MW. Across all seven specifications, mean Mode B peak loss falls by 80.60 MW at this lead.

Evidence  ·  [Fixed predictions and target refits](../../execution/bidstack_v25_lean/target_refit_bridge.csv)  ·  [Quarterly capacity comparisons](../../execution/bidstack_v25_lean/fleet_scaling_ablation.csv)  ·  [Seven B1 specifications by window](../../execution/bidstack_v25_lean/b1_steps_ablation.csv)  ·  [Matched sequence of changes](../../execution/bidstack_v25_lean/ablation_waterfall.csv)

## 04  Where the simpler allocation holds up

The structural C1 model pools information across related units and shifts prices with eligible fuel and hydro assumptions. Its optional residual model uses earlier out-of-fold errors. The B2 hybrid draws a common historical day for dispatchable units. Its B3 variant replaces the coal allocation in the solar block with a seasonal allocation.

Solar-trough error covers submitted offers from 09:00 to 16:00 at −A$50, −A$15 and A$0/MWh. The large-scale generation certificate (LGC) measure scores renewable MW offered near the certificate price. The continuous ranked probability score (CRPS) measures the raw distribution across all hours and price knots. A single conditional path reduces CRPS to absolute error.

![Model families on matched regional observations](figures/fig3_model_family_head_to_head.png)

The Mode B T−90 solar error rises from 605.64 to 619.11 MW with B1_v25. The −A$50 error falls by 77.02 MW, while −A$15 and A$0 rise by 27.35 and 90.08 MW. Each solar knot receives its own guardrail because improvements at one price can conceal deterioration at another.

At T−1, adding C1 residuals changes mean peak loss by −35.02 MW in A and +46.97 MW in B. The additional correction helps when future fundamentals are observed. It hurts on the historical driver draws. The residual remains an opt-in diagnostic. T−90 abstains for insufficient history.

### Paired model scores in MW

| Run | Model | Loss | Evening | Tightest | Solar | −$50 | −$15 | $0 | LGC | CRPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · T−90 | B1_legacy | 480.58 | 492.25 | 468.91 | 666.03 | 896.50 | 633.79 | 467.79 | 320.62 | 494.32 |
| A · T−90 | B1_v25 | 428.73 | 426.47 | 430.99 | 541.51 | 722.47 | 548.37 | 353.69 | 321.58 | 436.70 |
| A · T−90 | C1_structural | 499.63 | 493.73 | 505.53 | 578.41 | 780.14 | 553.78 | 401.31 | 321.58 | 461.92 |
| A · T−90 | B2_hybrid | 498.10 | 500.37 | 495.83 | 554.11 | 719.11 | 575.41 | 367.80 | 321.58 | 489.99 |
| A · T−90 | B2_hybrid_B3 | 497.56 | 500.37 | 494.75 | 561.09 | 757.94 | 540.58 | 384.76 | 321.58 | 485.33 |
| A · T−1 | B1_legacy | 479.48 | 491.22 | 467.73 | 665.90 | 895.55 | 634.50 | 467.66 | 320.62 | 492.39 |
| A · T−1 | B1_v25 | 393.43 | 395.33 | 391.53 | 526.52 | 706.13 | 537.46 | 335.97 | 321.58 | 412.51 |
| A · T−1 | C1_structural | 495.02 | 490.90 | 499.13 | 575.46 | 777.19 | 548.53 | 400.67 | 321.58 | 459.72 |
| A · T−1 | C1_residual | 460.00 | 469.67 | 450.33 | 668.97 | 874.17 | 638.89 | 493.85 | 321.58 | 490.12 |
| A · T−1 | B2_hybrid | 468.33 | 472.88 | 463.78 | 542.40 | 714.07 | 560.39 | 352.73 | 321.58 | 464.74 |
| A · T−1 | B2_hybrid_B3 | 468.09 | 472.88 | 463.31 | 555.65 | 751.75 | 534.64 | 380.57 | 321.58 | 463.12 |
| B · T−90 | B1_legacy | 782.02 | 775.87 | 788.18 | 605.64 | 757.21 | 588.19 | 471.52 | 300.87 | 543.32 |
| B · T−90 | B1_v25 | 701.42 | 705.62 | 697.22 | 619.11 | 680.19 | 615.54 | 561.60 | 299.16 | 522.24 |
| B · T−90 | C1_structural | 724.83 | 729.64 | 720.02 | 597.33 | 694.16 | 567.87 | 529.95 | 299.16 | 526.38 |
| B · T−90 | B2_hybrid | 728.20 | 725.80 | 730.59 | 612.82 | 676.17 | 600.92 | 561.37 | 299.16 | 500.52 |
| B · T−90 | B2_hybrid_B3 | 727.79 | 725.80 | 729.78 | 592.58 | 681.71 | 565.45 | 530.57 | 299.16 | 500.56 |
| B · T−1 | B1_legacy | 693.02 | 689.21 | 696.83 | 608.75 | 783.34 | 611.11 | 431.80 | 312.46 | 495.52 |
| B · T−1 | B1_v25 | 622.77 | 628.82 | 616.72 | 570.18 | 670.59 | 578.42 | 461.53 | 310.71 | 467.55 |
| B · T−1 | C1_structural | 634.39 | 637.83 | 630.94 | 575.66 | 705.33 | 560.45 | 461.20 | 310.71 | 471.84 |
| B · T−1 | C1_residual | 681.36 | 687.30 | 675.42 | 612.54 | 761.97 | 617.34 | 458.32 | 310.71 | 494.31 |
| B · T−1 | B2_hybrid | 647.87 | 644.94 | 650.79 | 569.84 | 664.44 | 567.91 | 477.17 | 310.71 | 441.62 |
| B · T−1 | B2_hybrid_B3 | 646.77 | 644.94 | 648.60 | 564.47 | 687.68 | 548.72 | 456.99 | 310.71 | 440.80 |

B2_hybrid_B3 records a better T−1 Mode B CRPS than B1_v25, 440.80 against 467.55 MW. Its corresponding peak loss is 646.77 against 622.77 MW. The selection rule evaluates both point and distributional performance alongside events.

### Common B2 donor support

| Run | Unique dates | Effective dates | Largest weight | Concentration (HHI) | Donor fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · T−90 | 39.67 | 26.42 | 8.41% | 0.0401 | 0 |
| A · T−1 | 47.00 | 30.95 | 8.77% | 0.0371 | 0 |
| B · T−90 | 151.67 | 56.96 | 6.92% | 0.0291 | 0 |
| B · T−1 | 161.00 | 53.30 | 5.52% | 0.0190 | 0 |

Each entry averages quarterly fleet-level audits. The same donor dates support both hybrid variants. Effective dates equal the reciprocal of the sum of squared donor weights within an audit. Zero failed date matches can coexist with entity-level seasonal substitutions. The audit does not count its repeated regional copies as new donors.

Evidence  ·  [Family scores and donor diversity](../../execution/bidstack_v25_lean/model_family_summary.csv)  ·  [Regional rolling scores](../../execution/bidstack_v25_lean/rolling_scores_v25.csv)  ·  [Structural and residual pairs](../../execution/bidstack_v25_lean/c1_residual_ablation.csv)  ·  [Regional eligibility decisions](../../execution/bidstack_v25_lean/promotion_decisions_v25.json)

## 05  The sealed July to September 2026 diagnostic

The fits, route maps, 5 common donor paths and forecasts were sealed before opening the two outcome panels. The quarter was previously inspected and remained excluded from fitting, route choice, calibration and tuning. This is an evaluation-only check of the June boundary. It cannot establish a genuine T−1 or T−90 forecast.

Each region supplies 92 days and 460 hourly observations in the 16:00–21:00 block. The calculation sums concurrent entities within each path, takes the path median, then compares the daily block with offers at A$0, A$100 and A$300/MWh. The frozen hourly aggregation order and single-precision regional means reproduce the legacy reference. ERB02 can enter NSW outcomes after 11 August. No historical fit or forecast roster uses this later observation.

| Target | Region | Frozen route | New route | Frozen MW | Updated MW | Δ MAE MW | Δ MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v1_legacy | NSW1 | B1 | B1_v25 | 1,395.474 | 832.792 | −562.682 | −40.32% |
| v1_legacy | QLD1 | C1 | B1_v25 | 1,552.766 | 554.850 | −997.915 | −64.27% |
| v2_corrected | NSW1 | B1 | B1_v25 | 1,364.844 | 809.357 | −555.487 | −40.70% |
| v2_corrected | QLD1 | C1 | B1_v25 | 1,552.766 | 554.850 | −997.915 | −64.27% |

### Separating capacity from the offered share

Write depth as capacity A times the share s offered below the threshold. Subscripts f and y denote forecast and observation. The symmetric capacity term is (Af − Ay) × (sf + sy) / 2. The share term is (sf − sy) × (Af + Ay) / 2. Each averages the two possible orders of substitution. A zero-capacity unit receives zero share, with entries and exits retained separately.

The two terms sum to signed forecast minus observed depth. The calculation uses full-precision entity means over paths, days and price knots. Taking a median and an absolute value is nonlinear, so these components cannot be allocated directly to the MAE reduction.

| Target | Region | Fit | Capacity MW | Share MW | Signed error MW |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1_legacy | NSW1 | v1 | −1,410.08 | +544.26 | −865.82 |
| v1_legacy | NSW1 | v25_lean | −651.37 | +118.19 | −533.18 |
| v1_legacy | QLD1 | v1 | −1,477.00 | −34.63 | −1,511.63 |
| v1_legacy | QLD1 | v25_lean | −184.73 | +1.11 | −183.62 |
| v2_corrected | NSW1 | v1 | −1,396.67 | +563.66 | −833.01 |
| v2_corrected | NSW1 | v25_lean | −642.15 | +141.77 | −500.37 |
| v2_corrected | QLD1 | v1 | −1,477.00 | −34.63 | −1,511.63 |
| v2_corrected | QLD1 | v25_lean | −184.73 | +1.11 | −183.62 |

In NSW1 the corrected capacity shortfall narrows by 754.52 MW. The positive share offset also shrinks, from +563.66 to +141.77 MW. The maximum reported entity identity error across the diagnostic is 4.547e-13 MW. Displayed components can differ by rounding.

Evidence  ·  [Boundary seal and evaluation method](../../execution/bidstack_v25_lean/q3_2026_v25_eval.json)  ·  [Boundary scores by label basis](../../execution/bidstack_v25_lean/q3_2026_v25_eval.csv)  ·  [Capacity and share by fuel and entry status](../../execution/bidstack_v25_lean/q3_2026_capacity_share.csv)  ·  [Frozen v1 backtest and boundary reference](../../execution/bidstack_v1/phase4_backtest_summary.json)

## 06  What the lower alarm count misses

Each day is tight if local resource-limited offers at A$300/MWh fall below demand in any half-hour of the selected window. Expected counts sum raw path probabilities. An alarm requires probability at least 0.5. Recall counts the share of observed events detected. Precision counts the share of alarms that were correct.

> Weak Mode B recall at 15:00–16:00 is the central risk. T−90 caught 5 of 96 (5.21%). T−1 caught 6 of 96 (6.25%). The corresponding 16:00–21:00 recalls were 54.07% and 55.56%. A lower false-alarm count therefore offers little reassurance about the opening hour.

![Tight-day counts, false alarms and timing](figures/fig4_tight_day_boundary_tradeoff.png)

### Full 15:00–21:00 window

The frozen v1 columns use the historical transfer screen. Expected v1 counts equal observed v1 counts plus the published count bias. All arrows compare B1_legacy with B1_v25 on the same corrected local labels. Comparing a transfer-screen count directly with a local count would confound the change of model and the change of event.

| Run | v1 observed | v1 expected | Local observed | Local expected | Local hits | Local false alarms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · T−90 | 31 | 215.0 | 293 | 529.00 → 363.00 | 242 → 210 | 287 → 153 |
| A · T−1 | 31 | 222.0 | 293 | 537.00 → 367.00 | 241 → 216 | 296 → 151 |
| B · T−90 | 31 | 433.2 | 293 | 726.86 → 501.60 | 213 → 159 | 559 → 252 |
| B · T−1 | 31 | 422.6 | 293 | 683.12 → 478.22 | 215 → 167 | 497 → 259 |

The subwindows overlap on 73 observed region-days. Their counts cannot be added. Mode B still overstates the full-window expectation by 208.60 days at T−90 and 185.22 at T−1. Expected totals can exceed observed days even when most opening-hour events are missed at a fixed threshold.

### Counts and rates by window

| Run | Model | NEM window | Observed | Expected | Hits | Missed | False alarms | Recall | Precision | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · T−90 | B1_legacy | 15:00–16:00 | 96 | 368.00 | 91 | 5 | 277 | 94.79% | 24.73% | 0.2070 |
| A · T−90 | B1_legacy | 16:00–21:00 | 270 | 403.00 | 205 | 65 | 198 | 75.93% | 50.87% | 0.1928 |
| A · T−90 | B1_legacy | 15:00–21:00 | 293 | 529.00 | 242 | 51 | 287 | 82.59% | 45.75% | 0.2477 |
| A · T−90 | B1_v25 | 15:00–16:00 | 96 | 199.00 | 69 | 27 | 130 | 71.88% | 34.67% | 0.1152 |
| A · T−90 | B1_v25 | 16:00–21:00 | 270 | 300.00 | 189 | 81 | 111 | 70.00% | 63.00% | 0.1405 |
| A · T−90 | B1_v25 | 15:00–21:00 | 293 | 363.00 | 210 | 83 | 153 | 71.67% | 57.85% | 0.1728 |
| A · T−1 | B1_legacy | 15:00–16:00 | 96 | 372.00 | 91 | 5 | 281 | 94.79% | 24.46% | 0.2099 |
| A · T−1 | B1_legacy | 16:00–21:00 | 270 | 403.00 | 206 | 64 | 197 | 76.30% | 51.12% | 0.1914 |
| A · T−1 | B1_legacy | 15:00–21:00 | 293 | 537.00 | 241 | 52 | 296 | 82.25% | 44.88% | 0.2550 |
| A · T−1 | B1_v25 | 15:00–16:00 | 96 | 202.00 | 72 | 24 | 130 | 75.00% | 35.64% | 0.1130 |
| A · T−1 | B1_v25 | 16:00–21:00 | 270 | 295.00 | 186 | 84 | 109 | 68.89% | 63.05% | 0.1412 |
| A · T−1 | B1_v25 | 15:00–21:00 | 293 | 367.00 | 216 | 77 | 151 | 73.72% | 58.86% | 0.1669 |
| B · T−90 | B1_legacy | 15:00–16:00 | 96 | 415.02 | 37 | 59 | 271 | 38.54% | 12.01% | 0.1847 |
| B · T−90 | B1_legacy | 16:00–21:00 | 270 | 574.12 | 165 | 105 | 391 | 61.11% | 29.68% | 0.2359 |
| B · T−90 | B1_legacy | 15:00–21:00 | 293 | 726.86 | 213 | 80 | 559 | 72.70% | 27.59% | 0.3060 |
| B · T−90 | B1_v25 | 15:00–16:00 | 96 | 187.46 | 5 | 91 | 34 | 5.21% | 12.82% | 0.0795 |
| B · T−90 | B1_v25 | 16:00–21:00 | 270 | 441.50 | 146 | 124 | 241 | 54.07% | 37.73% | 0.1815 |
| B · T−90 | B1_v25 | 15:00–21:00 | 293 | 501.60 | 159 | 134 | 252 | 54.27% | 38.69% | 0.1951 |
| B · T−1 | B1_legacy | 15:00–16:00 | 96 | 397.74 | 34 | 62 | 266 | 35.42% | 11.33% | 0.1817 |
| B · T−1 | B1_legacy | 16:00–21:00 | 270 | 523.28 | 172 | 98 | 346 | 63.70% | 33.20% | 0.2142 |
| B · T−1 | B1_legacy | 15:00–21:00 | 293 | 683.12 | 215 | 78 | 497 | 73.38% | 30.20% | 0.2859 |
| B · T−1 | B1_v25 | 15:00–16:00 | 96 | 188.30 | 6 | 90 | 46 | 6.25% | 11.54% | 0.0806 |
| B · T−1 | B1_v25 | 16:00–21:00 | 270 | 407.02 | 150 | 120 | 237 | 55.56% | 38.76% | 0.1700 |
| B · T−1 | B1_v25 | 15:00–21:00 | 293 | 478.22 | 167 | 126 | 259 | 57.00% | 39.20% | 0.1837 |

Probability accuracy is measured with the mean squared gap between the raw probability and the event indicator (Brier score). Lower is better. The test holds the threshold fixed. It uses neither outer outcomes for tuning nor marginal interval adjustments for event probabilities. The full-window mean absolute count bias per region-quarter is 17.37 days at T−90 and 15.68 at T−1.

Evidence  ·  [Raw probability thresholds](../../execution/bidstack_v25_lean/event_precision_recall.csv)  ·  [Seven B1 specifications by window](../../execution/bidstack_v25_lean/b1_steps_ablation.csv)  ·  [Family scores and donor diversity](../../execution/bidstack_v25_lean/model_family_summary.csv)  ·  [Directional loss factors and paired target audit](../../execution/bidstack_v25_lean/target_migration_audit.json)  ·  [Frozen v1 rolling results](../../execution/bidstack_v1/rolling_scores.csv)

## 07  How the interval gains were obtained

An 80% interval spans the 10th to the 90th percentile of depth for each hour and price knot. The frozen Mode B paths cover 17.80% at T−90 and 19.31% at T−1. Enumerating all 35 donor dates removes sampling noise within a day. The enumeration has no coherent ordering across days, so its multi-day count quantiles have no path interpretation.

The coherent law draws consecutive three-to-five-day blocks with matching weekday classes. It changes the dependence structure as well as the path count. The following comparisons retain the stale-fleet controls so that extra dispersion from a different driver law remains distinguishable from changes in capacity.

![Coverage, width and path convergence](figures/fig5_calibration_coverage_ladder.png)

### Raw paths and origin-only marginal calibration

The out-of-fold (OOF) method adds historical errors to the allocation shares that are free to vary, while keeping the shares feasible. The free-simplex innovation weight λ sets the scale of that change. A zero weight leaves the path centre unchanged. Each nonzero weight changes the raw distribution and can change CRPS.

| Lead and construction | Raw cover | Width MW | Raw CRPS MW | Adjusted cover | Adjusted width MW |
| --- | ---: | ---: | ---: | ---: | ---: |
| T−90 · v1 · 5 daily | 17.80% | n/a | 661.67 | n/a | n/a |
| T−90 · 35 enumerated · stale | 25.62% | 748.41 | 622.91 | n/a | n/a |
| T−90 · 5 daily · stale | 17.82% | 513.12 | 661.25 | n/a | n/a |
| T−90 · 5 daily · dated | 19.50% | 500.64 | 597.52 | n/a | n/a |
| T−90 · 50 coherent · stale | 33.98% | 987.31 | 593.27 | n/a | n/a |
| T−90 · 50 coherent · dated | 34.87% | 892.94 | 543.32 | n/a | n/a |
| T−90 · B1_v25 · λ 0 | 39.65% | 931.11 | 522.24 | n/a | n/a |
| T−1 · v1 · 5 daily | 19.31% | n/a | 641.56 | n/a | n/a |
| T−1 · 35 enumerated · stale | 28.95% | 812.53 | 600.49 | n/a | n/a |
| T−1 · 5 daily · stale | 19.34% | 543.76 | 640.33 | n/a | n/a |
| T−1 · 5 daily · dated | 21.77% | 505.79 | 540.90 | n/a | n/a |
| T−1 · 50 coherent · stale | 37.74% | 1,031.12 | 561.77 | n/a | n/a |
| T−1 · 50 coherent · dated | 38.33% | 878.06 | 495.52 | n/a | n/a |
| T−1 · B1_v25 · λ 0 | 42.82% | 898.40 | 467.55 | 72.07% | 1,799.38 |
| T−1 · B1_v25 · λ 0.5 | 57.60% | 1,228.09 | 469.92 | 75.80% | 1,908.72 |
| T−1 · B1_v25 · λ 1.0 | 60.96% | 1,732.88 | 574.94 | 76.82% | 2,403.08 |

For T−1, 45 later calibration days precede each outer origin. The marginal conformal adjustment uses a scaled error score from the same model, lead, path count, driver law and innovation weight. It adjusts endpoints while preserving the median. Pooled cells supply a fallback when a detailed cell has insufficient dates. The adjustment leaves the underlying paths, CRPS, alarm probabilities and promotion test unchanged.

With λ at zero, mean width rises from 898.40 to 1,799.38 MW as coverage moves from 42.82% to 72.07%. With λ at 1.0, adjusted coverage reaches 76.82% at 2,403.08 MW. Raw CRPS deteriorates from 467.55 to 574.94 MW. The mean widening conceals 3 region-quarter cells with narrower bands at the highest weight.

> T−90 abstained from C1 residuals, learned error innovations and marginal calibration. After lead embargoes, the three origins retained 0 / 20 / 110 initial training days against a minimum of 180. T−1 retained 284 / 376 / 466. An unavailable result is marked n/a and carries no score.

### B1_v25 by region, λ at zero

| Region | T−90 raw | T−1 raw | T−1 adjusted | Raw width MW | Adj. width MW | Raw interval score | Adj. score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW1 | 41.78% | 41.71% | 70.47% | 1,259.41 | 2,800.11 | 5,560.38 | 4,894.31 |
| QLD1 | 37.95% | 45.93% | 70.53% | 1,266.16 | 2,160.71 | 4,229.35 | 3,553.41 |
| VIC1 | 36.28% | 42.42% | 70.32% | 1,264.65 | 2,529.29 | 4,973.75 | 4,351.99 |
| SA1 | 52.24% | 51.49% | 75.72% | 541.30 | 1,026.84 | 1,747.68 | 1,602.48 |
| TAS1 | 30.01% | 32.54% | 73.34% | 160.49 | 479.95 | 1,085.99 | 773.04 |

The interval score charges both width and misses beyond the band. TAS1 starts at 32.54% T−1 coverage and reaches 73.34% after adjustment. Its mean width reaches 479.95 MW. These are marginal hourly results. They provide no joint coverage guarantee across hours or regions.

### Path convergence in April to June 2026

| T−90 law | Paths | Coverage | Δ pp | CRPS MW | Tight days per region | Max abs. Δ days | Stability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| coherent | 5 | 27.24% | n/a | 598.22 | 31.000 | n/a | Base |
| coherent | 50 | 37.78% | +10.542 | 564.13 | 31.952 | 3.040 | Unstable |
| coherent | 200 | 39.21% | +1.429 | 558.76 | 32.395 | 1.865 | Unstable |
| coherent | 400 | 39.41% | +0.203 | 557.54 | 32.631 | 0.540 | Pass |
| daily | 5 | 20.08% | n/a | 650.57 | 51.600 | n/a | Base |
| daily | 50 | 29.09% | +9.013 | 613.51 | 51.148 | 2.840 | Unstable |
| daily | 200 | 29.97% | +0.876 | 611.06 | 51.502 | 0.895 | Pass |
| daily | 400 | 30.14% | +0.170 | 611.26 | 51.435 | 0.322 | Pass |

The pilot reuses nested prefixes within each sampling law. It permits a coverage move of at most two percentage points and at most one expected tight day in any region. The coherent run moves by up to 1.865 days from 50 to 200 paths, then 0.540 days at 400. Even the last run covers only 39.41%. Stability here measures Monte Carlo variation over one quarter.

Evidence  ·  [Raw and marginal intervals](../../execution/bidstack_v25_lean/uncertainty_calibration_summary.csv)  ·  [Regional uncertainty scores](../../execution/bidstack_v25_lean/uncertainty_by_region.csv)  ·  [Path convergence pilot](../../execution/bidstack_v25_lean/convergence_pilot.csv)  ·  [Matched sequence of changes](../../execution/bidstack_v25_lean/ablation_waterfall.csv)

## 08  A dated stress test for January to March 2027

The reference and stress cases use the same 200 weather and forced-outage paths over 90 days. The reference starts from the end-June registered fleet and excludes unsupported cold starts. It is an illustrative seasonal scenario. The output is the daily mean of resource-limited A$300 depth over the twelve simultaneous half-hours from 15:00 to 21:00, with renewable offers capped once at available resource.

The stress case removes 720 MW of planned ER01 capacity from 1 Feb 2027 through 21 Feb 2027, inclusive. Across the same 21 days, temperature increases by +3°C in NSW1, QLD1, SA1. VIC1 and TAS1 receive no heat shock. NSW1 mean depth falls by 578.55 MW during the window. The quarter average includes the unaffected days.

On 22 Feb 2027 the planned schedule returns to 720 MW. All 200 paired paths recover the reference forced state. Only 181 have nonzero availability, leaving a mean of 651.6 MW after forced outages.

![The ER01 outage and regional attribution](figures/fig6_2027q1_scenario_shapley.png)

### Regional depth and expected local tight days

| Region | Reference MW | Stress MW | Δ MW | Reference days | Stress days | Δ days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NSW1 | 14,011.03 | 13,876.03 | −134.995 | 0.410 | 0.740 | +0.330 |
| QLD1 | 13,066.36 | 13,053.31 | −13.046 | 0.005 | 0.010 | +0.005 |
| VIC1 | 9,959.43 | 9,959.43 | +0.000 | 0.455 | 0.455 | +0.000 |
| SA1 | 2,622.95 | 2,627.99 | +5.041 | 3.180 | 3.590 | +0.410 |
| TAS1 | 1,757.45 | 1,757.45 | +0.000 | 0.005 | 0.005 | +0.000 |

QLD1 gas is A$18/GJ and the supplied NSW1, VIC1 and SA1 quotes are A$20/GJ throughout the quarter. TAS1 retains the scalar proxy. B1 does not reprice thermal bids with gas, so these gas changes have no thermal offer effect. The LGC assumption is A$25/MWh. Exposed capacity in the input audit does not measure the change in stack depth.

SA1 gains 5.04 MW of average depth while expected tight days rise by 0.410. The screen compares supply and requirement at each half-hour. Higher average offers can coexist with a larger deficit in the tightest periods. These results do not measure unserved energy or imply a price outcome.

### Exact attribution for NSW1 at A$300/MWh

The calculation averages each group’s incremental effect over all orders of entry. It uses all 32 subsets of 5 groups and 8 distinct input packs because the network and hydro or portfolio assumptions do not change. The outage and heat windows coincide by design. Separate subset runs identify the modelled contribution of each.

| Assumption group | Δ mean MW | Δ expected days |
| --- | ---: | ---: |
| Outage / fleet | −156.6467 | +0.1425 |
| Weather / demand | +21.6521 | +0.1875 |
| Fuel / LGC | +0.0000 | +0.0000 |
| NOS limits | +0.0000 | +0.0000 |
| Hydro / portfolio | +0.0000 | +0.0000 |
| Stress less reference | −134.9946 | +0.3300 |

The NSW1 outage and fleet term is −156.647 MW. Weather and demand return +21.652 MW of depth. Together the groups account for −134.995 MW. Maximum additivity errors across the supplied regions and prices were 2.84217e-14 MW and 2.22045e-16 days.

The scenario setting was include_lp_dispatch=False. The calculation used a local algebraic margin and recorded 0 LP or HiGHS calls. The T−90 pilot’s variability at the same path count warrants care with small event differences.

Evidence  ·  [Scenario inputs and outcomes](../../execution/bidstack_v25_lean/forward_2027q1_v25_summary.json)  ·  [Daily paths and outage dates](../../execution/bidstack_v25_lean/forward_2027q1_daily_trajectory.csv)  ·  [Regional scenario comparisons](../../execution/bidstack_v25_lean/forward_2027q1_regional.csv)  ·  [Exact Shapley contributions](../../execution/bidstack_v25_lean/forward_2027q1_shapley.csv)  ·  [All scenario subsets](../../execution/bidstack_v25_lean/forward_2027q1_subsets.csv)  ·  [Assumption effects and unsupported inputs](../../execution/bidstack_v25_lean/forward_2027q1_levers.csv)

## 09  Selection, verification and limits on use

### Calendar, target and sampling

Stage A uses 101,532,054 matched five-minute energy rows before calendar clipping. The first target starts at 2024-08-01 04:00:00 and the last at 2026-06-30 23:55:00 in fixed NEM time. This bid-stack study labels half-hours by their starts. It keeps the first trading-day edge and native gaps unfilled. The paired comparison holds keys and non-price fields fixed.

The outer tests cover October to December 2025, January to March 2026 and April to June 2026. The earlier diagnostic quarter is excluded. Mode A conditions on realised demand, renewable resource, fuel inputs and capacity ceilings. Mode B uses archived driver draws and a retrospective fleet. Neither has a complete issue, publication and receipt record. There is no receipt-verified Mode C evaluation.

The tightest score selects the actual minimum A$300 local margin from the twelve half-hours starting at 15:00. All minima tied within 1e−9 MW share the day’s weight. The score at those times averages absolute price-knot errors at A$0, A$100 and A$300. Point scores weight region-quarters equally. Event counts pool individual days. Hourly distribution measures cover 10 knots. Rolling draws use seed 472, and the final fit and forward simulations use seed 42.

### Chronological partitions

Training history ends before the applicable origin. The selection, calibration and alert windows follow in order, separated by lead embargoes. A listed window does not establish eligibility when initial history is too short. The event threshold stays fixed.

| Quarter and lead | Outer origin | Initial days | Selection | Calibration | Alert window |
| --- | ---: | ---: | ---: | ---: | ---: |
| FY26Q2 · T−90 | 3 Jul 2025 | 0 | 19 Aug 2024 to 17 Oct 2024 | 17 Jan 2025 to 2 Mar 2025 | 2 Jun 2025 to 1 Jul 2025 |
| FY26Q2 · T−1 | 30 Sep 2025 | 284 | 13 May 2025 to 11 Jul 2025 | 14 Jul 2025 to 27 Aug 2025 | 30 Aug 2025 to 28 Sep 2025 |
| FY26Q3 · T−90 | 3 Oct 2025 | 20 | 19 Nov 2024 to 17 Jan 2025 | 19 Apr 2025 to 2 Jun 2025 | 2 Sep 2025 to 1 Oct 2025 |
| FY26Q3 · T−1 | 31 Dec 2025 | 376 | 13 Aug 2025 to 11 Oct 2025 | 14 Oct 2025 to 27 Nov 2025 | 30 Nov 2025 to 29 Dec 2025 |
| FY26Q4 · T−90 | 1 Jan 2026 | 110 | 17 Feb 2025 to 17 Apr 2025 | 18 Jul 2025 to 31 Aug 2025 | 1 Dec 2025 to 30 Dec 2025 |
| FY26Q4 · T−1 | 31 Mar 2026 | 466 | 11 Nov 2025 to 9 Jan 2026 | 12 Jan 2026 to 25 Feb 2026 | 28 Feb 2026 to 29 Mar 2026 |

### Why B1_v25 fills every research slot

The selectable run uses corrected Mode B observations, 50 coherent paths, dated capacity and zero added error. C1_structural, B2_hybrid and B2_hybrid_B3 must improve on both B1_legacy and B1_v25 on identical rows. Mean peak loss must improve by more than 1% and the paired upper bound must be negative. Each guarded error, including each solar knot and CRPS, may deteriorate by at most 2%.

The event checks apply separately to 15:00–16:00 and 16:00–21:00. Each requires adequate positive and negative examples, no increase in false alarms or Brier score, and no fall in recall or precision. The combined window is a separate diagnostic. Raw 80% coverage must lie within 72–88% at the region, lead and pooled levels. Post-processing cannot satisfy this test. Among qualifying routes, mean peak loss determines the choice.

| Region | Lead | Point checks passed | All checks passed | Fallback | Promoted |
| --- | ---: | ---: | ---: | ---: | ---: |
| NSW1 | T−1 | None | None | B1_v25 | False |
| QLD1 | T−1 | None | None | B1_v25 | False |
| VIC1 | T−1 | None | None | B1_v25 | False |
| SA1 | T−1 | B2_hybrid, B2_hybrid_B3 | None | B1_v25 | False |
| TAS1 | T−1 | None | None | B1_v25 | False |
| NSW1 | T−90 | None | None | B1_v25 | False |
| QLD1 | T−90 | None | None | B1_v25 | False |
| VIC1 | T−90 | None | None | B1_v25 | False |
| SA1 | T−90 | None | None | B1_v25 | False |
| TAS1 | T−90 | None | None | B1_v25 | False |

Only the SA1 T−1 hybrids passed the point checks. Both missed the event and raw coverage requirements. B1_v25 is the preassigned fallback and its use conveys no individual gate pass. The 3 quarters were previously inspected. The smallest one-sided sign-test probability is 0.125 before Holm adjustment. Resampling and leave-one-quarter-out comparisons are descriptive.

The fits use corrected history through 30 Jun 2026 at an origin of 1 Jul 2026. Both route maps have promoted=False. The sealed Q3 outcomes are absent from the fits. The full model SHA-256 digests follow.

| Lead | Research use | Bundle SHA-256 |
| --- | ---: | ---: |
| T−1 | Boundary | 6c7cd451fcaa754f2f03ab0241f1562147d7b4f9a1d534aa3185e19e42558ea9 |
| T−90 | Scenario | 6de95689499c6311e988a2186c195a72250a12b4c43a1af89032078c27edf8f9 |

### Limits on interpretation

The local screen subtracts requirement from resource-limited offers in the same region. It omits transfers, state of charge (SoC), storage energy feasibility, economic dispatch and frequency control ancillary services (FCAS). AEMO interconnector limits are dispatch-solution outputs. They do not measure maximum secure physical transfer capability.

The dated fleet uses historical operating support as a research proxy. Asset entry dates, controller changes and unknown activity can alter regional membership. Registration alone supplies no operating evidence. The forward run starts from registered MW with common forced states and excludes unsupported cold starts. CAPBES1 enters once.

| Unit or station | Registered MW | Supported MW |
| --- | ---: | ---: |
| KIDSPHES | 252 | 0 |
| Yabulu | 242 | 240 |
| CAPBES1 | 125 | 100 |

Without a dated coal regime the structural adjustment assigns zero coal prior exposure. The Eraring FY27 assumption disclosed in April 2026 remains quarantined from historical fits. The forward outage is a scenario input. Gas-insensitive B1 routes cannot support an inference about market-wide fuel sensitivity.

Unresolved v1 dense.py byte drift limits replication to the verified published reductions. The fit code and data dependencies are identified by their recorded hashes. The historical record includes uncommitted work. Its execution and verification checkouts differ, with the reconciliation retained in the verification record. The largest recorded within-block lift discrepancy was 2.73e-12 MW.

### Verification and storage at the Wave 3 seal

| Archived suite | Passed | Failures | Errors | Sole failing case |
| --- | ---: | ---: | ---: | ---: |
| Bid stack | 206/207 | 1 | 0 | test_offline_workbook |
| Repository | 860/861 | 1 | 0 | test_offline_workbook |

The pre-existing failure is a byte comparison on the frozen offline workbook. Its 209 CRLF sequences explain the mismatch. In-memory LF normalisation reproduced the archived digest. The workbook remained unchanged. The campaign’s rolling, selection, boundary, scenario and attribution calls recorded 0 LP or HiGHS invocations. Separate repository regression tests exercise legacy solver code.

At verification, the two data roots plus the lean execution and report roots occupied 262,163,088 bytes (262.16 MB). Counting both data roots and the entire execution and reports trees gave 1,550,648,367 bytes (1.55 GB). These decimal figures precede this edition. The report manifest records the new resting inventory against the 5,000,000,000-byte ceiling.

Evidence  ·  [Protocol, calendar and campaign record](../../execution/bidstack_v25_lean/v25_lean_campaign_summary.json)  ·  [Regional eligibility decisions](../../execution/bidstack_v25_lean/promotion_decisions_v25.json)  ·  [Fit dates, routes and bundle digests](../../execution/bidstack_v25_lean/bundle_manifest.json)  ·  [Verification, solver counters and storage](../../execution/bidstack_v25_lean/v25_lean_verification.json)

## 10  Sources and downloadable evidence

The source register contains 28 local evidence files. The paired target audit was prepared on 21 Dec 2026 and the campaign verification was sealed on 21 Dec 2026. The register preserves the original CSV and JSON bytes. The HTML edition embeds each file for offline use.

| Source collection | Evidence | Format | Bytes | SHA-256 prefix |
| --- | ---: | ---: | ---: | ---: |
| Wave 1A | [Directional loss factors and paired target audit](../../execution/bidstack_v25_lean/target_migration_audit.json) | JSON | 543,900 | 5b75afe64034 |
| Wave 1A | [Changes by region, quarter and price](../../execution/bidstack_v25_lean/target_migration_by_region_quarter.csv) | CSV | 85,041 | c79b64ffd449 |
| Wave 3 | [Protocol, calendar and campaign record](../../execution/bidstack_v25_lean/v25_lean_campaign_summary.json) | JSON | 330,877 | 094ee6db1f99 |
| Wave 3 | [Verification, solver counters and storage](../../execution/bidstack_v25_lean/v25_lean_verification.json) | JSON | 40,362 | ea1b9df5a3bf |
| Wave 3 | [Fit dates, routes and bundle digests](../../execution/bidstack_v25_lean/bundle_manifest.json) | JSON | 3,266 | dc237cbc60eb |
| Wave 3 | [Regional eligibility decisions](../../execution/bidstack_v25_lean/promotion_decisions_v25.json) | JSON | 1,275,092 | fa93ec23b583 |
| Wave 3 | [Matched sequence of changes](../../execution/bidstack_v25_lean/ablation_waterfall.csv) | CSV | 203,826 | 18228d0e48e3 |
| Wave 3 | [Quarterly capacity comparisons](../../execution/bidstack_v25_lean/fleet_scaling_ablation.csv) | CSV | 3,812 | 8f31d39564cc |
| Wave 3 | [Fixed predictions and target refits](../../execution/bidstack_v25_lean/target_refit_bridge.csv) | CSV | 935,565 | a0cb5303c18b |
| Wave 3 | [Regional rolling scores](../../execution/bidstack_v25_lean/rolling_scores_v25.csv) | CSV | 7,843,043 | 263b8a569660 |
| Wave 3 | [Seven B1 specifications by window](../../execution/bidstack_v25_lean/b1_steps_ablation.csv) | CSV | 1,493,037 | 85831989318e |
| Wave 3 | [Family scores and donor diversity](../../execution/bidstack_v25_lean/model_family_summary.csv) | CSV | 161,287 | 8ad97eb46cd8 |
| Wave 3 | [Structural and residual pairs](../../execution/bidstack_v25_lean/c1_residual_ablation.csv) | CSV | 80,557 | 478939849440 |
| Wave 3 | [Raw probability thresholds](../../execution/bidstack_v25_lean/event_precision_recall.csv) | CSV | 607,920 | f133de185615 |
| Wave 3 | [Raw and marginal intervals](../../execution/bidstack_v25_lean/uncertainty_calibration_summary.csv) | CSV | 766,800 | c73acebb9c7c |
| Wave 3 | [Regional uncertainty scores](../../execution/bidstack_v25_lean/uncertainty_by_region.csv) | CSV | 526,624 | 9fec2770ce93 |
| Wave 3 | [Path convergence pilot](../../execution/bidstack_v25_lean/convergence_pilot.csv) | CSV | 28,902 | 7f9e826e849a |
| Wave 3 | [Boundary seal and evaluation method](../../execution/bidstack_v25_lean/q3_2026_v25_eval.json) | JSON | 184,666 | cfcfe8fb4226 |
| Wave 3 | [Boundary scores by label basis](../../execution/bidstack_v25_lean/q3_2026_v25_eval.csv) | CSV | 16,385 | 8c90813db09d |
| Wave 3 | [Capacity and share by fuel and entry status](../../execution/bidstack_v25_lean/q3_2026_capacity_share.csv) | CSV | 128,792 | 604c999db923 |
| Wave 3 | [Scenario inputs and outcomes](../../execution/bidstack_v25_lean/forward_2027q1_v25_summary.json) | JSON | 637,592 | 07ae0200369d |
| Wave 3 | [Daily paths and outage dates](../../execution/bidstack_v25_lean/forward_2027q1_daily_trajectory.csv) | CSV | 166,409 | 185f4e0e23b0 |
| Wave 3 | [Regional scenario comparisons](../../execution/bidstack_v25_lean/forward_2027q1_regional.csv) | CSV | 3,080 | 5b86e547f948 |
| Wave 3 | [Exact Shapley contributions](../../execution/bidstack_v25_lean/forward_2027q1_shapley.csv) | CSV | 19,060 | e6d9d4063930 |
| Wave 3 | [All scenario subsets](../../execution/bidstack_v25_lean/forward_2027q1_subsets.csv) | CSV | 61,171 | 34d87cd3632c |
| Wave 3 | [Assumption effects and unsupported inputs](../../execution/bidstack_v25_lean/forward_2027q1_levers.csv) | CSV | 1,866 | ab4de1b83b07 |
| Frozen v1 | [Frozen v1 rolling results](../../execution/bidstack_v1/rolling_scores.csv) | CSV | 96,152 | a3cff4a9ee78 |
| Frozen v1 | [Frozen v1 backtest and boundary reference](../../execution/bidstack_v1/phase4_backtest_summary.json) | JSON | 25,352 | 8a22b0c1cb0b |

The conclusions apply to the archived conditional experiments and the stated scenario only. Further validation requires independently received vintages and new outcomes kept outside model selection.
