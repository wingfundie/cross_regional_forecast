# Quarterly offer depth and local shortfall risk

The paired test isolates the change in battery loss factors, dated fleet scaling and bid allocation. Three previously inspected quarters support research comparisons. No route qualifies for live use.

Mode A conditions on realised future drivers. Mode B draws historical drivers and applies a retrospective fleet. Source receipt times are unverified. All new margins use local algebraic supply less requirement, without network assistance, storage energy feasibility, FCAS or LP dispatch.

**The fleet explains the larger move**

On five matched daily draws, correcting and refitting cut evening MAE by 2.30 MW at T−90 and 2.17 MW at T−1. Changing to dated capacity then cut 106.2 and 167.1 MW respectively.

**Fewer alarms come at a cost**

At T−90 the 50-path B1 update reduced full-window false alarms from 559 to 252. Hits fell from 213 to 159. The updated model caught only 5 of 96 boundary events.

**Coverage depends on width**

T−1 calibration raised B1 coverage from 42.8% to 72.1%. Mean width grew from 898 to 1,799 MW. This adjustment cannot improve the raw-path gate.

## Separate target migration from the model change

The legacy and corrected panels share 265,340 Stage A entity blocks with identical keys and calendars. All comparison arms use identical regional populations.

FY26 Q2, Q3 and Q4 cover October 2025 through June 2026. Each lead and mode spans 273 days across five regions, or 1,365 region-days and 327,600 hourly price labels per route. Tables give equal weight to each of the 15 region-quarter cells. Event counts pool the underlying days.

The first row of each comparison reuses the frozen B1 score. The same-code legacy refit starts the attribution. Changing only the labels holds the predictions fixed. Refit then changes the training targets. Mode B retains the stale fleet and five daily draws for both steps.

| Mode and lead | Stage | Evening | Tightest | Solar | B4 MSE | CRPS | Coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | Frozen B1 | 492.2 | 481.3 | 666.0 | — | 493.7 | — |
| A · T−90 | Legacy refit | 492.2 | 469.1 | 666.0 | 480,115 | 493.7 | — |
| A · T−90 | Labels only | 492.5 | 469.2 | 666.0 | 480,523 | 493.6 | — |
| A · T−90 | Corrected refit | 492.2 | 468.9 | 666.0 | 480,099 | 494.3 | — |
| A · T−1 | Frozen B1 | 491.2 | 478.6 | 665.9 | — | 491.7 | — |
| A · T−1 | Legacy refit | 491.2 | 467.9 | 665.9 | 478,999 | 491.7 | — |
| A · T−1 | Labels only | 491.5 | 468.0 | 665.9 | 479,408 | 491.7 | — |
| A · T−1 | Corrected refit | 491.2 | 467.7 | 665.9 | 478,984 | 492.4 | — |
| B · T−90 | Frozen B1 | 905.1 | 945.2 | 594.6 | — | 661.7 | 17.8% |
| B · T−90 | Legacy refit | 904.6 | 930.8 | 594.6 | 1,400,030 | 661.6 | 17.8% |
| B · T−90 | Labels only | 902.5 | 928.5 | 594.6 | 1,394,982 | 660.8 | 17.8% |
| B · T−90 | Corrected refit | 902.3 | 928.3 | 594.6 | 1,394,772 | 661.3 | 17.8% |
| B · T−1 | Frozen B1 | 892.3 | 930.7 | 590.5 | — | 641.6 | 19.3% |
| B · T−1 | Legacy refit | 886.7 | 912.3 | 590.5 | 1,347,854 | 640.6 | 19.3% |
| B · T−1 | Labels only | 884.8 | 910.2 | 590.5 | 1,342,960 | 639.9 | 19.4% |
| B · T−1 | Corrected refit | 884.6 | 910.0 | 590.5 | 1,342,682 | 640.3 | 19.3% |

The published comparator reconciles 4,860 reductions to within 4.55e-13 MW. It uses the historical transfer screen. The legacy dense source has unresolved byte drift, so this checks published reductions only. Differences against a local-margin refit cannot be assigned to the battery correction.

### Dated capacity on the same donor paths

| Targets | Lead | Law | Stale MW² | Dated MW² | MSE cut | All quarters improved |
| --- | --- | --- | --- | --- | --- | --- |
| v1_legacy | T−1 | coherent 50 | 1,189,342 | 840,157 | 29.4% | Yes |
| v1_legacy | T−1 | daily 5 | 1,347,854 | 895,100 | 33.6% | Yes |
| v1_legacy | T−90 | coherent 50 | 1,305,471 | 1,070,514 | 18.0% | Yes |
| v1_legacy | T−90 | daily 5 | 1,400,030 | 1,111,635 | 20.6% | Yes |
| v2_corrected | T−1 | coherent 50 | 1,184,703 | 836,893 | 29.4% | Yes |
| v2_corrected | T−1 | daily 5 | 1,342,682 | 891,241 | 33.6% | Yes |
| v2_corrected | T−90 | coherent 50 | 1,300,311 | 1,066,414 | 18.0% | Yes |
| v2_corrected | T−90 | daily 5 | 1,394,772 | 1,107,188 | 20.6% | Yes |

For Mode B the scalar capacity test changes the unit support on the same historical driver draws. B4 MSE compares daily 16:00–21:00 offers at A$0, A$100 and A$300/MWh after taking the median over paths. Mode A keeps observed capacity. The proposed first hurdle is a 5% MSE cut at each lead.

Registration can exceed historical operating support. At the archive boundary the registered and supported pairs are 252 / 0 MW at KIDSPHES, 242 / 240 MW at Yabulu and 125 / 100 MW for a single CAPBES1. The April 2026 Eraring FY27 scenario prior never enters Stage A. Absent dated coal regimes carry zero exposure.

## Which changes reduce offer error?

The lead-specific research loss is the mean of evening and tightest-half-hour MAE. Evening uses 16:00–21:00 hourly means. Tightest uses the actual minimum local A$300 margin across 12 half-hours from 15:00, weighting tied minima equally within each day. Both score the three peak price knots. The boundary column scores 15:00–16:00 separately. All errors are MW.

Seven-step B1 change in mean evening and tightest loss

- A · T−90 · Legacy 480.6 → v25 428.7 MW
- A · T−1 · Legacy 479.5 → v25 393.4 MW
- B · T−90 · Legacy 782.0 → v25 701.4 MW
- B · T−1 · Legacy 693.0 → v25 622.8 MW

### Seven B1 steps with driver inputs held fixed

| Mode and lead | Step | Loss | Evening | Tightest | Boundary | Solar | LGC | Δ loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | B1_legacy | 480.6 | 492.2 | 468.9 | 562.3 | 666.0 | 320.6 | +0.0 |
| A · T−90 | B1_cumulative_median | 469.5 | 477.1 | 461.9 | 532.6 | 555.4 | 320.6 | −11.0 |
| A · T−90 | B1_seasonal_mean | 482.5 | 477.9 | 487.1 | 526.7 | 562.7 | 321.6 | +13.0 |
| A · T−90 | B1_trailing_90d | 457.4 | 459.7 | 455.1 | 522.7 | 551.3 | 321.6 | −25.2 |
| A · T−90 | B1_hurdle | 430.8 | 428.8 | 432.7 | 502.1 | 543.9 | 321.6 | −26.6 |
| A · T−90 | B1_joint | 428.4 | 425.5 | 431.3 | 498.9 | 544.3 | 321.6 | −2.4 |
| A · T−90 | B1_v25 | 428.7 | 426.5 | 431.0 | 466.9 | 541.5 | 321.6 | +0.3 |
| A · T−1 | B1_legacy | 479.5 | 491.2 | 467.7 | 557.5 | 665.9 | 320.6 | +0.0 |
| A · T−1 | B1_cumulative_median | 467.5 | 475.6 | 459.5 | 528.9 | 554.0 | 320.6 | −12.0 |
| A · T−1 | B1_seasonal_mean | 478.9 | 475.4 | 482.4 | 525.0 | 560.6 | 321.6 | +11.4 |
| A · T−1 | B1_trailing_90d | 397.6 | 403.4 | 391.7 | 480.1 | 536.2 | 321.6 | −81.3 |
| A · T−1 | B1_hurdle | 398.4 | 400.5 | 396.3 | 485.6 | 529.5 | 321.6 | +0.8 |
| A · T−1 | B1_joint | 394.4 | 395.2 | 393.6 | 481.8 | 529.3 | 321.6 | −4.0 |
| A · T−1 | B1_v25 | 393.4 | 395.3 | 391.5 | 449.1 | 526.5 | 321.6 | −1.0 |
| B · T−90 | B1_legacy | 782.0 | 775.9 | 788.2 | 811.4 | 605.6 | 300.9 | +0.0 |
| B · T−90 | B1_cumulative_median | 752.4 | 746.7 | 758.0 | 827.1 | 603.4 | 300.9 | −29.7 |
| B · T−90 | B1_seasonal_mean | 714.0 | 712.0 | 716.0 | 788.5 | 593.0 | 299.1 | −38.4 |
| B · T−90 | B1_trailing_90d | 734.7 | 734.0 | 735.4 | 843.5 | 627.4 | 299.1 | +20.7 |
| B · T−90 | B1_hurdle | 708.6 | 708.1 | 709.0 | 821.0 | 621.4 | 299.1 | −26.1 |
| B · T−90 | B1_joint | 706.9 | 705.8 | 708.0 | 823.9 | 621.2 | 299.1 | −1.7 |
| B · T−90 | B1_v25 | 701.4 | 705.6 | 697.2 | 749.3 | 619.1 | 299.2 | −5.5 |
| B · T−1 | B1_legacy | 693.0 | 689.2 | 696.8 | 718.6 | 608.7 | 312.5 | +0.0 |
| B · T−1 | B1_cumulative_median | 662.1 | 658.4 | 665.7 | 727.2 | 577.5 | 312.5 | −30.9 |
| B · T−1 | B1_seasonal_mean | 629.1 | 628.1 | 630.1 | 694.5 | 570.6 | 310.7 | −33.0 |
| B · T−1 | B1_trailing_90d | 649.6 | 649.4 | 649.7 | 710.3 | 579.3 | 310.7 | +20.5 |
| B · T−1 | B1_hurdle | 630.1 | 632.9 | 627.3 | 714.4 | 573.8 | 310.7 | −19.5 |
| B · T−1 | B1_joint | 626.9 | 629.1 | 624.8 | 717.9 | 573.4 | 310.7 | −3.1 |
| B · T−1 | B1_v25 | 622.8 | 628.8 | 616.7 | 652.1 | 570.2 | 310.7 | −4.2 |

The first B1 row is the matched control. Each delta compares with the previous step. A negative change reduces loss. Point estimates use one conditional path in A and the median over 50 coherent dated paths in B. The daily paths and the enumerated control appear separately.

### Model families on the corrected targets

| Mode and lead | Model | Evening | Tightest | Solar | −$50 | −$15 | $0 | LGC | CRPS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | B1_v25 | 426.5 | 431.0 | 541.5 | 722.5 | 548.4 | 353.7 | 321.6 | 436.7 |
| A · T−90 | C1_structural | 493.7 | 505.5 | 578.4 | 780.1 | 553.8 | 401.3 | 321.6 | 461.9 |
| A · T−90 | B2_hybrid | 500.4 | 495.8 | 554.1 | 719.1 | 575.4 | 367.8 | 321.6 | 490.0 |
| A · T−90 | B2_hybrid_B3 | 500.4 | 494.7 | 561.1 | 757.9 | 540.6 | 384.8 | 321.6 | 485.3 |
| A · T−1 | B1_v25 | 395.3 | 391.5 | 526.5 | 706.1 | 537.5 | 336.0 | 321.6 | 412.5 |
| A · T−1 | C1_structural | 490.9 | 499.1 | 575.5 | 777.2 | 548.5 | 400.7 | 321.6 | 459.7 |
| A · T−1 | C1_residual | 469.7 | 450.3 | 669.0 | 874.2 | 638.9 | 493.8 | 321.6 | 490.1 |
| A · T−1 | B2_hybrid | 472.9 | 463.8 | 542.4 | 714.1 | 560.4 | 352.7 | 321.6 | 464.7 |
| A · T−1 | B2_hybrid_B3 | 472.9 | 463.3 | 555.7 | 751.8 | 534.6 | 380.6 | 321.6 | 463.1 |
| B · T−90 | B1_v25 | 705.6 | 697.2 | 619.1 | 680.2 | 615.5 | 561.6 | 299.2 | 522.2 |
| B · T−90 | C1_structural | 729.6 | 720.0 | 597.3 | 694.2 | 567.9 | 529.9 | 299.2 | 526.4 |
| B · T−90 | B2_hybrid | 725.8 | 730.6 | 612.8 | 676.2 | 600.9 | 561.4 | 299.2 | 500.5 |
| B · T−90 | B2_hybrid_B3 | 725.8 | 729.8 | 592.6 | 681.7 | 565.4 | 530.6 | 299.2 | 500.6 |
| B · T−1 | B1_v25 | 628.8 | 616.7 | 570.2 | 670.6 | 578.4 | 461.5 | 310.7 | 467.6 |
| B · T−1 | C1_structural | 637.8 | 630.9 | 575.7 | 705.3 | 560.4 | 461.2 | 310.7 | 471.8 |
| B · T−1 | C1_residual | 687.3 | 675.4 | 612.5 | 762.0 | 617.3 | 458.3 | 310.7 | 494.3 |
| B · T−1 | B2_hybrid | 644.9 | 650.8 | 569.8 | 664.4 | 567.9 | 477.2 | 310.7 | 441.6 |
| B · T−1 | B2_hybrid_B3 | 644.9 | 648.6 | 564.5 | 687.7 | 548.7 | 457.0 | 310.7 | 440.8 |

Solar-trough errors use 09:00–16:00 submitted offers at −A$50, −A$15 and A$0/MWh. The LGC column measures pegged VRE MW. CRPS covers every hour at ten price knots and uses the raw ensemble. In A, its single path makes it an absolute error. C1 residuals are a diagnostic using earlier out-of-fold errors only. T−90 lacks eligible initial history, so no residual score exists there.

The C1 residual changed T−1 loss by −35.02 MW in conditional Mode A and +46.97 MW in Mode B. At T−90 the final B1 model cut mean Mode B peak loss by 80.60 MW while solar error rose by 13.47 MW. B2 with the B3 override recorded T−1 CRPS of 440.80 MW compared with 467.55 MW for B1_v25. Better distribution scores alone cannot qualify a route.

### B2 donor concentration

| Mode and lead | Model | Unique dates | Effective donors | Largest share | HHI | Fallbacks |
| --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | B2_hybrid | 39.7 | 26.4 | 8.4% | 0.0401 | 0.0 |
| A · T−90 | B2_hybrid_B3 | 39.7 | 26.4 | 8.4% | 0.0401 | 0.0 |
| A · T−1 | B2_hybrid | 47.0 | 30.9 | 8.8% | 0.0371 | 0.0 |
| A · T−1 | B2_hybrid_B3 | 47.0 | 30.9 | 8.8% | 0.0371 | 0.0 |
| B · T−90 | B2_hybrid | 151.7 | 57.0 | 6.9% | 0.0291 | 0.0 |
| B · T−90 | B2_hybrid_B3 | 151.7 | 57.0 | 6.9% | 0.0291 | 0.0 |
| B · T−1 | B2_hybrid | 161.0 | 53.3 | 5.5% | 0.0190 | 0.0 |
| B · T−1 | B2_hybrid_B3 | 161.0 | 53.3 | 5.5% | 0.0190 | 0.0 |

The donor audit measures the complete fleet per source ensemble. These figures average the three quarterly audits. Effective donors equal the reciprocal of the sum of squared donor weights (HHI). The five regional copies of each audit are never added together.

## A lower bias can still miss more days

Each region-day is positive if any local resource-limited margin in the stated window falls below zero. Expected counts sum raw probabilities. Bias equals expected less observed. Hits, misses and false alarms use a fixed probability threshold of 0.5. A dash denotes an undefined rate. The two windows can identify the same day.

| Mode and lead | Model | Window | Observed | Expected | Bias | Hits | Misses | False alarms | Recall | Precision | Tied days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | B1_legacy | 15–16 | 96 | 368.00 | +272.00 | 91 | 5 | 277 | 94.8% | 24.7% | 0 |
| A · T−90 | B1_legacy | 16–21 | 270 | 403.00 | +133.00 | 205 | 65 | 198 | 75.9% | 50.9% | 0 |
| A · T−90 | B1_legacy | 15–21 | 293 | 529.00 | +236.00 | 242 | 51 | 287 | 82.6% | 45.7% | 0 |
| A · T−90 | B1_v25 | 15–16 | 96 | 199.00 | +103.00 | 69 | 27 | 130 | 71.9% | 34.7% | 0 |
| A · T−90 | B1_v25 | 16–21 | 270 | 300.00 | +30.00 | 189 | 81 | 111 | 70.0% | 63.0% | 0 |
| A · T−90 | B1_v25 | 15–21 | 293 | 363.00 | +70.00 | 210 | 83 | 153 | 71.7% | 57.9% | 0 |
| A · T−1 | B1_legacy | 15–16 | 96 | 372.00 | +276.00 | 91 | 5 | 281 | 94.8% | 24.5% | 0 |
| A · T−1 | B1_legacy | 16–21 | 270 | 403.00 | +133.00 | 206 | 64 | 197 | 76.3% | 51.1% | 0 |
| A · T−1 | B1_legacy | 15–21 | 293 | 537.00 | +244.00 | 241 | 52 | 296 | 82.3% | 44.9% | 0 |
| A · T−1 | B1_v25 | 15–16 | 96 | 202.00 | +106.00 | 72 | 24 | 130 | 75.0% | 35.6% | 0 |
| A · T−1 | B1_v25 | 16–21 | 270 | 295.00 | +25.00 | 186 | 84 | 109 | 68.9% | 63.1% | 0 |
| A · T−1 | B1_v25 | 15–21 | 293 | 367.00 | +74.00 | 216 | 77 | 151 | 73.7% | 58.9% | 0 |
| B · T−90 | B1_legacy | 15–16 | 96 | 415.02 | +319.02 | 37 | 59 | 271 | 38.5% | 12.0% | 0 |
| B · T−90 | B1_legacy | 16–21 | 270 | 574.12 | +304.12 | 165 | 105 | 391 | 61.1% | 29.7% | 0 |
| B · T−90 | B1_legacy | 15–21 | 293 | 726.86 | +433.86 | 213 | 80 | 559 | 72.7% | 27.6% | 0 |
| B · T−90 | B1_v25 | 15–16 | 96 | 187.46 | +91.46 | 5 | 91 | 34 | 5.2% | 12.8% | 0 |
| B · T−90 | B1_v25 | 16–21 | 270 | 441.50 | +171.50 | 146 | 124 | 241 | 54.1% | 37.7% | 0 |
| B · T−90 | B1_v25 | 15–21 | 293 | 501.60 | +208.60 | 159 | 134 | 252 | 54.3% | 38.7% | 0 |
| B · T−1 | B1_legacy | 15–16 | 96 | 397.74 | +301.74 | 34 | 62 | 266 | 35.4% | 11.3% | 0 |
| B · T−1 | B1_legacy | 16–21 | 270 | 523.28 | +253.28 | 172 | 98 | 346 | 63.7% | 33.2% | 0 |
| B · T−1 | B1_legacy | 15–21 | 293 | 683.12 | +390.12 | 215 | 78 | 497 | 73.4% | 30.2% | 0 |
| B · T−1 | B1_v25 | 15–16 | 96 | 188.30 | +92.30 | 6 | 90 | 46 | 6.2% | 11.5% | 0 |
| B · T−1 | B1_v25 | 16–21 | 270 | 407.02 | +137.02 | 150 | 120 | 237 | 55.6% | 38.8% | 0 |
| B · T−1 | B1_v25 | 15–21 | 293 | 478.22 | +185.22 | 167 | 126 | 259 | 57.0% | 39.2% | 0 |

### Cancellation and probability accuracy

| Mode and lead | Model | Bias per cell | Mean absolute bias | Brier | Count coverage | Total misses |
| --- | --- | --- | --- | --- | --- | --- |
| A · T−90 | B1_v25 | +4.67 | 9.60 | 0.1728 | 13.3% | 83 |
| A · T−90 | C1_structural | +6.87 | 12.20 | 0.1957 | 6.7% | 82 |
| A · T−90 | B2_hybrid | +6.87 | 11.00 | 0.1983 | 0.0% | 84 |
| A · T−90 | B2_hybrid_B3 | +6.67 | 10.80 | 0.1961 | 6.7% | 84 |
| A · T−1 | B1_v25 | +4.93 | 9.60 | 0.1669 | 0.0% | 77 |
| A · T−1 | C1_structural | +6.27 | 12.00 | 0.1920 | 0.0% | 84 |
| A · T−1 | C1_residual | +10.67 | 15.20 | 0.2126 | 0.0% | 65 |
| A · T−1 | B2_hybrid | +6.73 | 8.87 | 0.1751 | 0.0% | 69 |
| A · T−1 | B2_hybrid_B3 | +6.53 | 8.80 | 0.1743 | 0.0% | 70 |
| B · T−90 | B1_v25 | +13.91 | 17.37 | 0.1951 | 6.7% | 134 |
| B · T−90 | C1_structural | +15.99 | 19.62 | 0.2083 | 6.7% | 124 |
| B · T−90 | B2_hybrid | +17.98 | 22.13 | 0.2248 | 13.3% | 142 |
| B · T−90 | B2_hybrid_B3 | +17.96 | 22.04 | 0.2241 | 13.3% | 141 |
| B · T−1 | B1_v25 | +12.35 | 15.68 | 0.1837 | 0.0% | 126 |
| B · T−1 | C1_structural | +13.23 | 17.14 | 0.1941 | 13.3% | 129 |
| B · T−1 | C1_residual | +18.22 | 21.95 | 0.2241 | 0.0% | 103 |
| B · T−1 | B2_hybrid | +17.66 | 19.33 | 0.1952 | 6.7% | 91 |
| B · T−1 | B2_hybrid_B3 | +17.59 | 19.25 | 0.1950 | 6.7% | 89 |

The 15:00–21:00 test averages absolute count errors by region-quarter and compares observed counts with raw P10–P90 path counts. The last column totals missed days across all cells. No alert tuning or probability adjustment uses outer outcomes. The threshold curve is diagnostic only. Historical transfer-screen counts and local event counts have different event definitions.

## How much spread comes from the paths?

The legacy law samples five dates from a 35-donor support for each day. Enumeration includes all 35 atoms. Its rank across days is artificial, so its path count quantiles have no multi-day interpretation. The coherent law samples consecutive three-to-five day blocks. It changes the driver law as well as sample size.

| Lead | Model | Draws | OOF weight | Raw | Width MW | Adjusted | Adj width MW | CRPS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T−90 | Frozen B1 | 5 daily | — | 17.8% | — | — | — | 661.7 |
| T−90 | B1_legacy · stale | 35 enumerated | 0.0 | 25.6% | 748 | — | — | 622.9 |
| T−90 | B1_legacy · stale | 5 daily | 0.0 | 17.8% | 513 | — | — | 661.3 |
| T−90 | B1_legacy · dated | 5 daily | 0.0 | 19.5% | 501 | — | — | 597.5 |
| T−90 | B1_v25 · dated | 5 daily | 0.0 | 22.2% | 515 | — | — | 576.1 |
| T−90 | B1_legacy · stale | 50 coherent | 0.0 | 34.0% | 987 | — | — | 593.3 |
| T−90 | B1_legacy · dated | 50 coherent | 0.0 | 34.9% | 893 | — | — | 543.3 |
| T−90 | B1_v25 · dated | 50 coherent | 0.0 | 39.7% | 931 | — | — | 522.2 |
| T−90 | C1_structural · dated | 50 coherent | 0.0 | 34.1% | 855 | — | — | 526.4 |
| T−90 | B2_hybrid · dated | 50 coherent | 0.0 | 55.1% | 1,228 | — | — | 500.5 |
| T−90 | B2_hybrid_B3 · dated | 50 coherent | 0.0 | 53.4% | 1,154 | — | — | 500.6 |
| T−1 | Frozen B1 | 5 daily | — | 19.3% | — | — | — | 641.6 |
| T−1 | B1_legacy · stale | 35 enumerated | 0.0 | 29.0% | 813 | — | — | 600.5 |
| T−1 | B1_legacy · stale | 5 daily | 0.0 | 19.3% | 544 | — | — | 640.3 |
| T−1 | B1_legacy · dated | 5 daily | 0.0 | 21.8% | 506 | — | — | 540.9 |
| T−1 | B1_v25 · dated | 5 daily | 0.0 | 24.4% | 514 | — | — | 518.8 |
| T−1 | B1_legacy · stale | 50 coherent | 0.0 | 37.7% | 1,031 | — | — | 561.8 |
| T−1 | B1_legacy · dated | 50 coherent | 0.0 | 38.3% | 878 | — | — | 495.5 |
| T−1 | B1_v25 · dated | 50 coherent | 0.0 | 42.8% | 898 | 72.1% | 1,799 | 467.6 |
| T−1 | C1_structural · dated | 50 coherent | 0.0 | 38.5% | 847 | 72.2% | 1,872 | 471.8 |
| T−1 | B2_hybrid · dated | 50 coherent | 0.0 | 60.6% | 1,222 | 75.1% | 1,821 | 441.6 |
| T−1 | B2_hybrid_B3 · dated | 50 coherent | 0.0 | 58.8% | 1,151 | 75.6% | 1,866 | 440.8 |
| T−1 | B1_v25 · dated | 50 coherent | 0.5 | 57.6% | 1,228 | 75.8% | 1,909 | 469.9 |
| T−1 | B1_v25 · dated | 50 coherent | 1.0 | 61.0% | 1,733 | 76.8% | 2,403 | 574.9 |
| T−1 | C1_structural · dated | 50 coherent | 0.5 | 56.3% | 1,224 | 76.9% | 1,947 | 454.2 |
| T−1 | C1_structural · dated | 50 coherent | 1.0 | 62.3% | 1,758 | 77.9% | 2,359 | 544.1 |
| T−1 | B2_hybrid · dated | 50 coherent | 0.5 | 68.3% | 1,462 | 76.7% | 1,908 | 446.8 |
| T−1 | B2_hybrid · dated | 50 coherent | 1.0 | 70.5% | 1,825 | 77.2% | 2,239 | 513.0 |
| T−1 | B2_hybrid_B3 · dated | 50 coherent | 0.5 | 66.7% | 1,363 | 77.0% | 1,892 | 438.8 |
| T−1 | B2_hybrid_B3 · dated | 50 coherent | 1.0 | 70.7% | 1,700 | 77.4% | 2,116 | 480.2 |

The table evaluates nominal 80% bands for the ten hourly offer knots. Innovations use free-simplex out-of-fold errors. A weight of zero leaves the centre unchanged. For T−1 the eligible initial samples are 284, 376 and 466 days. Marginal conformal corrections use the 45-day calibration split before each outer origin. Corrected intervals do not change paths, CRPS, event probabilities or eligibility.

T−90 has only 0, 20 and 110 initial days after embargoes. All fall below the 180-day requirement. This lead abstains from residuals, learned error spread and conformal calibration. Missing cells remain unscored.

T−1 marginal coverage by region, B1_v25 with 50 paths and zero innovation

- NSW1 · Raw 41.7 → Adjusted 70.5 %
- QLD1 · Raw 45.9 → Adjusted 70.5 %
- VIC1 · Raw 42.4 → Adjusted 70.3 %
- SA1 · Raw 51.5 → Adjusted 75.7 %
- TAS1 · Raw 32.5 → Adjusted 73.3 %

| Region | T−90 raw | T−1 raw | T−1 adjusted | Raw MW | Adjusted MW | Raw score | Adjusted score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NSW1 | 41.8% | 41.7% | 70.5% | 1,259.4 | 2,800.1 | 5,560.4 | 4,894.3 |
| QLD1 | 38.0% | 45.9% | 70.5% | 1,266.2 | 2,160.7 | 4,229.3 | 3,553.4 |
| VIC1 | 36.3% | 42.4% | 70.3% | 1,264.7 | 2,529.3 | 4,973.7 | 4,352.0 |
| SA1 | 52.2% | 51.5% | 75.7% | 541.3 | 1,026.8 | 1,747.7 | 1,602.5 |
| TAS1 | 30.0% | 32.5% | 73.3% | 160.5 | 479.9 | 1,086.0 | 773.0 |

### FY26 Q4 T−90 convergence on nested paths

| Model | Law | Paths | Coverage | Δ pp | CRPS | Mean tight days | Max /Δ days/ | Tolerance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1_legacy | daily | 5 | 20.1% | — | 650.57 | 51.60 | — | — |
| B1_legacy | daily | 50 | 29.1% | +9.013 | 613.51 | 51.15 | 2.84 | Unstable |
| B1_legacy | daily | 200 | 30.0% | +0.876 | 611.06 | 51.50 | 0.90 | Pass |
| B1_legacy | daily | 400 | 30.1% | +0.170 | 611.26 | 51.43 | 0.32 | Pass |
| B1_v25 | coherent | 5 | 27.2% | — | 598.22 | 31.00 | — | — |
| B1_v25 | coherent | 50 | 37.8% | +10.542 | 564.13 | 31.95 | 3.04 | Unstable |
| B1_v25 | coherent | 200 | 39.2% | +1.429 | 558.76 | 32.39 | 1.86 | Unstable |
| B1_v25 | coherent | 400 | 39.4% | +0.203 | 557.54 | 32.63 | 0.54 | Pass |

The comparisons use 5 → 50 → 200 → 400 paths within each law. Stability requires an aggregate coverage change of at most two percentage points and a maximum absolute change of at most one expected tight day in each region. This pilot measures Monte Carlo variability on one quarter. It cannot validate the underlying driver law.

At T−1, QLD1 coverage increased from 45.9% to 70.5%. The coherent T−90 pilot moved by as much as 1.865 expected days between 50 and 200 paths, and 0.540 days between 200 and 400. Even the 400-path coverage of 39.4% fell well below the 80% target.

## Region and lead decisions

Only the 50-path corrected Mode B run with zero added error is selectable. Each challenger must clear both B1 controls on matched rows, the event checks and 72–88% raw coverage at region, lead and pooled levels. C1 structural, B2 hybrid and B2 hybrid with B3 are eligible to compete. Other variants, including C1 residual, are diagnostic. The choice minimizes mean evening and tightest loss among qualifying routes.

| Region | Lead | Point passes¹ | Cleared all gates | Research route | Fallback |
| --- | --- | --- | --- | --- | --- |
| NSW1 | T−1 | None | None | B1_v25 | Yes |
| QLD1 | T−1 | None | None | B1_v25 | Yes |
| VIC1 | T−1 | None | None | B1_v25 | Yes |
| SA1 | T−1 | B2_hybrid, B2_hybrid_B3 | None | B1_v25 | Yes |
| TAS1 | T−1 | None | None | B1_v25 | Yes |
| NSW1 | T−90 | None | None | B1_v25 | Yes |
| QLD1 | T−90 | None | None | B1_v25 | Yes |
| VIC1 | T−90 | None | None | B1_v25 | Yes |
| SA1 | T−90 | None | None | B1_v25 | Yes |
| TAS1 | T−90 | None | None | B1_v25 | Yes |

¹ Point passes show competing routes only. B1_v25 is the prespecified fallback when none qualifies. Using it for a scenario does not imply it passed the gates. Three reused quarters give a minimum one-sided sign-test probability of 0.125 even before Holm adjustment. Sign tests, leave-one-quarter-out effects and resampling summaries are descriptive.

Only B2_hybrid in SA1 at T−1, B2_hybrid_B3 in SA1 at T−1 passed the point checks. Both the event and raw coverage gates remained unmet. No challenger was selected.

The research fits use corrected targets through 2026-06-30, with origin 2026-07-01 and seed 42. The T−90 map drives the scenario exercise. The T−1 map drives the boundary diagnostic. No model is promoted. The primary bundle SHA-256 is 6de95689499c6311e988a2186c195a72250a12b4c43a1af89032078c27edf8f9.

## An evaluation-only check on the June boundary

Calendar July–September 2026 is a previously inspected diagnostic. The two route maps, final fits, five common donor paths and forecasts were sealed before opening either outcome panel. This comparison cannot be used for tuning or prospective confirmation. It reproduces the frozen reference on the daily B4 definition.

Daily 16:00–21:00 NEM submitted B4 depth. Sum concurrent entities within each path before the path median. Compare with five-hour observed means at 0, 100 and 300 AUD/MWh. Both label sets use the historical float32 regional mean after hourly sums. The companion full-precision columns and capacity/share analysis preserve unrounded entity means.

Boundary MAE at A$0, A$100 and A$300/MWh

- NSW1 · legacy · Frozen 1,395.5 → v25 832.8 MW
- QLD1 · legacy · Frozen 1,552.8 → v25 554.9 MW
- NSW1 · corrected · Frozen 1,364.8 → v25 809.4 MW
- QLD1 · corrected · Frozen 1,552.8 → v25 554.9 MW

| Targets | Region | Frozen MW | v25 MW | Reduction MW | Reduction % | Max replay gap |
| --- | --- | --- | --- | --- | --- | --- |
| v1_legacy | NSW1 | 1,395.474 | 832.792 | +562.682 | +40.32% | 0 |
| v1_legacy | QLD1 | 1,552.766 | 554.850 | +997.915 | +64.27% | 0 |
| v2_corrected | NSW1 | 1,364.844 | 809.357 | +555.487 | +40.70% | — |
| v2_corrected | QLD1 | 1,552.766 | 554.850 | +997.915 | +64.27% | — |

For every entity and path, write offers as capacity A times share s. The symmetric capacity contribution is (Af − Ay)(sf + sy)/2 and the share contribution is (sf − sy)(Af + Ay)/2. These explain the signed mean over paths, days and knots. Median absolute error is nonlinear. The table therefore keeps the signed decomposition separate from MAE reduction.

| Targets | Region | Fit | Signed MW | Capacity | Share | Capacity first¹ | Share first¹ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v1_legacy | NSW1 | v1 | −865.82 | −1,410.08 | +544.26 | −1,611.2 / +745.3 | −1,209.0 / +343.2 |
| v1_legacy | NSW1 | v25_lean | −533.18 | −651.37 | +118.19 | −789.6 / +256.4 | −513.1 / −20.0 |
| v1_legacy | QLD1 | v1 | −1,511.63 | −1,477.00 | −34.63 | −1,790.1 / +278.5 | −1,163.9 / −347.7 |
| v1_legacy | QLD1 | v25_lean | −183.62 | −184.73 | +1.11 | −457.4 / +273.8 | +87.9 / −271.6 |
| v2_corrected | NSW1 | v1 | −833.01 | −1,396.67 | +563.66 | −1,584.4 / +751.3 | −1,209.0 / +376.0 |
| v2_corrected | NSW1 | v25_lean | −500.37 | −642.15 | +141.77 | −771.2 / +270.8 | −513.1 / +12.8 |
| v2_corrected | QLD1 | v1 | −1,511.63 | −1,477.00 | −34.63 | −1,790.1 / +278.5 | −1,163.9 / −347.7 |
| v2_corrected | QLD1 | v25_lean | −183.62 | −184.73 | +1.11 | −457.4 / +273.8 | +87.9 / −271.6 |

¹ Each ordered pair gives capacity / share in MW. A zero capacity has zero share. The downloadable evidence separates entrants, exits and fuels. The maximum entity-level reconciliation error is 4.55e-13 MW.

## A conditional quarter under dated stress

The stress pack places ER01 offline on 1–21 February, with recovery on 22 February, alongside +3°C in NSW1, QLD1 and SA1. Gas is A$18/GJ in QLD1 and A$20/GJ in NSW1, VIC1 and SA1. The LGC price is A$25/MWh. Both cases use 200 common paths. The companion workbench gives daily quantiles, the exact five-group decomposition and the input audit.

| Region | Reference MW | Stress MW | Δ MW | Ref tight days | Stress tight days | Δ days |
| --- | --- | --- | --- | --- | --- | --- |
| NSW1 | 14,011.0 | 13,876.0 | −135.0 | 0.410 | 0.740 | +0.330 |
| QLD1 | 13,066.4 | 13,053.3 | −13.0 | 0.005 | 0.010 | +0.005 |
| VIC1 | 9,959.4 | 9,959.4 | +0.0 | 0.455 | 0.455 | +0.000 |
| SA1 | 2,623.0 | 2,628.0 | +5.0 | 3.180 | 3.590 | +0.410 |
| TAS1 | 1,757.5 | 1,757.5 | +0.0 | 0.005 | 0.005 | +0.000 |

Each tight-day flag is a negative local half-hour margin between 15:00 and 21:00. The result cannot measure dispatch, transfer feasibility or unserved energy. B1 routes do not reprice thermal offers. Gas assumptions can be present with zero effect.

## Methods, files and reproducibility

All runs use NEM time (UTC+10). Rolling driver paths use seed 472. Forward and frozen-boundary model calls use seed 42. Paired fit and label hashes are recorded in the fold manifest. The largest measured within-block lift discrepancy was 2.73e-12 MW.

Source data come from Stage A monthly bid aggregates and matched regional demand, with the corrected directional loss-factor convention for bidirectional units. Frozen v1 files remain read-only. Ledger, model digests and the environment are recorded with the campaign. No claim is made for issue-time forecast skill.

- [Matched waterfall](../../execution/bidstack_v25_lean/ablation_waterfall.csv)
- [Seven B1 steps](../../execution/bidstack_v25_lean/b1_steps_ablation.csv)
- [Family scores](../../execution/bidstack_v25_lean/model_family_summary.csv)
- [Regional scores](../../execution/bidstack_v25_lean/model_family_by_region.csv)
- [C1 residual check](../../execution/bidstack_v25_lean/c1_residual_ablation.csv)
- [Fleet scaling](../../execution/bidstack_v25_lean/fleet_scaling_ablation.csv)
- [Target and refit bridge](../../execution/bidstack_v25_lean/target_refit_bridge.csv)
- [Intervals by region](../../execution/bidstack_v25_lean/uncertainty_by_region.csv)
- [Full interval tests](../../execution/bidstack_v25_lean/uncertainty_calibration_summary.csv)
- [Path convergence](../../execution/bidstack_v25_lean/convergence_pilot.csv)
- [Daily event flags](../../execution/bidstack_v25_lean/event_daily.parquet)
- [Precision and recall](../../execution/bidstack_v25_lean/event_precision_recall.csv)
- [Reliability bins](../../execution/bidstack_v25_lean/event_reliability.csv)
- [Region decisions](../../execution/bidstack_v25_lean/decisions.tsv)
- [All gates](../../execution/bidstack_v25_lean/promotion_decisions_v25.json)
- [Research fit](../../execution/bidstack_v25_lean/bundle_manifest.json)
- [Sealed boundary](../../execution/bidstack_v25_lean/q3_2026_v25_eval.json)
- [Capacity and share](../../execution/bidstack_v25_lean/q3_2026_capacity_share.csv)
- [Dated scenarios](../../execution/bidstack_v25_lean/forward_2027q1_regional.csv)
- [Source hashes](../../execution/bidstack_v25_lean/dependencies.json)
- [Registered protocol](../../execution/bidstack_v25_lean/protocol.json)
- [Paired folds](../../execution/bidstack_v25_lean/fold_manifest.json)
