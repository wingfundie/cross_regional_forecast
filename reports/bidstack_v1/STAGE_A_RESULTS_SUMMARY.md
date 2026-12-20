# NEM quarterly bid stacks | Stage A

[Open the offline workbench](2027_q1_forward_bidstack_workbench.html) · [Rolling scores](../../execution/bidstack_v1/rolling_scores.csv) · [Run evidence](../../execution/bidstack_v1/phase5_forward_summary.json)

## Summer 2027 scenario

The workbook opens on a stress case for January through March 2027. It compares 200 paired paths with the summer reference, seed 42. Eraring unit ER01 is unavailable for the quarter, temperature rises 3 °C and the LGC assumption rises from A$10 to A$25. Two unchanged pillars contribute zero.

The table shows mean 15:00–21:00 offer depth at A$300/MWh and expected days with at least one negative coupled half-hour margin. The screen approximates transfer feasibility using historical dispatch limits. It cannot establish secure transfer capability, an energy shortage or a spot price.

| Region | Reference MW | Stress MW | Reference days | Stress days | Outage Δ days | Weather Δ days | Fuel/LGC Δ days |
|---|---:|---:|---:|---:|---:|---:|---:|
| NSW1 | 13,729.91 | 13,029.09 | 0.23 | 1.07 | 0.33 | 0.52 | 0.00 |
| QLD1 | 13,607.32 | 13,618.49 | 0.00 | 0.01 | 0.00 | 0.01 | 0.00 |
| VIC1 | 10,073.54 | 10,061.36 | 0.45 | 1.30 | 0.00 | 0.85 | 0.00 |
| SA1 | 2,290.19 | 2,290.14 | 6.36 | 8.04 | 0.00 | 1.70 | -0.02 |
| TAS1 | 1,722.29 | 1,722.15 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

Across all prices, five regions and 32 subsets, maximum Shapley reconciliation errors were 1.14e-13 MW and 4.44e-16 days. The reference and stress manifests are stored under the hashes `6b3b81a1cf63c00474ea4dfbc5f2a6a11a1ac49bf79bb9180665bbe0563f2d86` and `1c6adc5d5c535c25beb1db5ed8938ef251dda118a434794d854e7c79d9ca4500` in `data/bidstack_v1/runs`.

## Rolling evidence

The first 14 months form the nominal warm-up. Every training window ends before the quarter-specific origin. FY26 Q1 has only partial prior-year support and is excluded from selection. FY26 Q2–Q4 supply the three full outer quarters. Numbers are equal-weight means across quarter and region.

| Mode | Lead | Model | Evening MW | Tightest HH MW | Solar MW | LGC MW | 24h MW | Flat MW | CRPS | 80% coverage | Tight-day bias |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | T−1 | B1 | 491.2 | 478.6 | 665.9 | 320.6 | 491.7 | 503.7 | 491.7 | 0.2% | +12.7 |
| A | T−1 | B2 | 470.5 | 471.7 | 589.1 | 585.8 | 467.4 | 479.3 | 467.4 | 0.3% | +10.9 |
| A | T−1 | C1 | 504.2 | 494.8 | 708.0 | 320.6 | 506.8 | 519.2 | 506.8 | 0.2% | +13.2 |
| A | T−1 | P0 | 743.5 | 744.3 | 852.4 | 602.8 | 675.0 | 680.5 | 675.0 | 0.2% | +29.8 |
| A | T−90 | B1 | 492.2 | 481.3 | 666.0 | 320.6 | 493.7 | 503.7 | 493.7 | 0.2% | +12.3 |
| A | T−90 | B2 | 497.8 | 500.4 | 591.3 | 390.7 | 495.1 | 502.6 | 495.1 | 0.2% | +9.9 |
| A | T−90 | C1 | 511.1 | 505.2 | 725.0 | 320.6 | 516.2 | 526.3 | 516.2 | 0.2% | +13.3 |
| A | T−90 | P0 | 942.5 | 932.8 | 1043.4 | 472.3 | 865.1 | 867.8 | 865.1 | 0.2% | +39.5 |
| B | T−1 | B1 | 892.3 | 930.7 | 590.5 | 294.1 | 757.4 | 764.2 | 641.6 | 19.3% | +26.1 |
| B | T−1 | B2 | 914.1 | 957.7 | 678.7 | 536.1 | 807.3 | 813.7 | 647.5 | 34.4% | +26.7 |
| B | T−1 | C1 | 888.3 | 914.2 | 589.3 | 294.1 | 760.7 | 767.9 | 646.0 | 19.0% | +27.1 |
| B | T−1 | P0 | 1493.9 | 1544.0 | 1234.5 | 602.8 | 1253.0 | 1254.8 | 1148.1 | 6.1% | +51.6 |
| B | T−90 | B1 | 905.1 | 945.2 | 594.6 | 294.3 | 770.0 | 775.1 | 661.7 | 17.8% | +26.8 |
| B | T−90 | B2 | 853.5 | 887.0 | 711.2 | 313.0 | 788.1 | 793.8 | 641.8 | 32.4% | +20.6 |
| B | T−90 | C1 | 898.4 | 922.7 | 603.3 | 294.3 | 777.9 | 783.5 | 671.1 | 17.3% | +26.9 |
| B | T−90 | P0 | 1478.7 | 1521.5 | 1213.1 | 453.6 | 1234.7 | 1237.2 | 1164.3 | 7.9% | +51.1 |

Paired B1 evening squared-error uplift was 65.76% at T−90 and 64.85% at T−1. The 75% complexity cap did not apply. This loss difference is a diagnostic, not a causal variance decomposition.

### Routes selected for research

| Region | T−90 | T−1 | July–September 2026 sanity check, MW |
|---|---|---|---:|
| NSW1 | B1 | B1 | 1395.5 |
| QLD1 | C1 | C1 | 1552.8 |
| VIC1 | B1 | B1 | Outside sandbox |
| SA1 | B1 | B1 | Outside sandbox |
| TAS1 | B1 | C1 | Outside sandbox |

The frozen short-lead routes were checked once against 92 daily evening blocks in NSW1 and QLD1. Fitting through June makes this a quarter-boundary comparison. It provides no T−90 confirmation.

**Evidence limits.** The chronological split and exclusion of same-day RRP passed. The strict issue and receipt audit failed for fuel and LGC. Mode A uses realised inputs and a single conditional path, so its interval coverage is degenerate. Mode B replays seasonal archive proxies on five common draws. The ensemble is small and calibration is weak. Neither mode is verified live evidence.

No future spot. Mode B fuel, LGC and hydro are latest eligible observations. Constant 0.65 AUD/USD. No corporate, MT PASA or MLF predictor vintages. RRN labels use dated loss factors. Interpolated VRE shares censored past the last completed quarter.

B1 split on regional evening block squared errors at 0/100/300. Route selection on Mode B equal mean of hourly evening and tightest HH MAE. Require 1% improvement, negative upper paired 95% quarter bootstrap, solar and CRPS degradation <=2%. B2 shared tiered, other cells diagnostic. P0 comparator only.

Scorecard arrays in fold files follow the labelled knot order. Peak station MAE on observed station-days. Rolling season-slot lift with constant block ceilings. Coupled margin uses pre-origin median directional envelopes, renewable availability and demand. Dispatch limits are conditional outputs. No intertemporal or FCAS correction in this screen.

Repricing uses compact RRN knot proxies. Pooled duration, incomplete signed receipt history, no exact VRE band sigma, conditional point-path coverage and sparse outer quarters limit inference. No verified issue-time performance.

[Selection and paired bootstrap](../../execution/bidstack_v1/phase4_backtest_summary.json) · [Fold scorecards](../../execution/bidstack_v1/folds/) include the six donor and repricing cells, normalized and tightness-weighted errors, overnight A$75 diagnostic, event counts and quantile checks.

## Historical offer behaviour

August 2024 through June 2026 covers 52 flagship stations and 25 residual pools. Yabulu has two controller identities. FY25 lacks July. These are observed offer changes, with no causal hedge interpretation.

For FY26 Q4 versus Q3, evening Q(100) rose 161.9 MW at Loy Yang A, including +170.4 MW of availability and −8.5 MW of repricing. Eraring fell 37.8 MW despite +89.1 MW of availability. Stanwell/Tarong rose 54.5 MW while Kogan/Callide B fell 72.2 MW. The mixed-controller residual pool is excluded from controller-specific contrasts.

Across 101 weekly observations, Hydro Tasmania storage relative to PSL had correlation 0.023 with Q(300). The nine active wind and solar pools moved from 17.70% to 15.25% LGC-pegged volume. Below-peg shares excluding deep bids rose from 27.90% to 36.61%. The quarterly LGC close fell to A$2.90 in March 2026 and rebounded to A$7 in June. Historical interpolation and changes in the peg window affect these shares.

Median absolute FY-to-FY hourly Q(100) share shifts were 3.7 percentage points for black coal and 12.9 for pooled batteries. Median station correlations between evening errors against a trailing 91-day median and their lagged 28-day median were 0.315 at T−1 and -0.079 at T−90.

Across 63,945 matched peak entity-hours, maximum concurrent Raise enablement per unit summed to a mean 122.2 MW per battery pool and 10.9 MW per hydro entity. Duration classes cannot be identified from the pooled bid tables. The separate sustained dispatch diagnostic uses a two-hour battery proxy.

[Analytics tables](../../execution/bidstack_v1/analytics/) · [Input and evidence hashes](../../execution/bidstack_v1/phase2_analytics_summary.json)

## Reproduction

From the repository root with the local mounts and compact partitions present, run the following commands. The server binds to loopback. The HTML includes the risk CSV, workbook data and signed run manifest.

```powershell
python -m bidstack.ingest.raise_audit
python -m bidstack run-phase2
python -m bidstack run-phase4
python -m bidstack run-forecast
python -m bidstack export-html
python -m bidstack serve --port 8070
```

Resting data size at export was 75.778286 decimal MB under the 5,000 MB cap. Repeated runs verify the frozen evidence and reuse the one-time sandbox result. The example predictor requires explicit `--illustrative`.
