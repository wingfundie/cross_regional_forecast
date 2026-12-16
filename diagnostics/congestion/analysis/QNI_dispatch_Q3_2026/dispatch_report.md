# What changed in Q3 dispatch?

**VNI supplied 63% of the reduction in transfer error.** Together, the three recommended forecasts lowered mean absolute error for combined NSW–Queensland flow from **199.36 to 178.06 MW** across 4,406 matching half-hours. All three months improved. NSW price accuracy depended on how the model treated renewables and scarce supply.

This is a **conditional two-region economic dispatch replay**. It clears real final energy offers against historical unit conditions every five minutes. Only the three border inputs are forecast. The results measure their effect inside this simplified dispatch model. They cannot establish live forecasting performance or replicate the full five-region NEMDE solution.

[Download the evidence and scripts](evidence.zip)

## How much did each forecast help?

The table shows changes in mean absolute error (MAE). **Negative means better.** Each change averages the forecast's incremental contribution over all six orders of switching the three forecasts on from persistence. This divides interactions among the forecasts and adds to the total before rounding.

| Forecast   |   Flow MW | 95% flow range   |   NSW A$/MWh |   QLD A$/MWh |
|:-----------|----------:|:-----------------|-------------:|-------------:|
| QNI        |     -4.33 | -11.65 to +1.87  |         1.81 |         3.86 |
| Terranora  |     -3.53 | -5.67 to -1.51   |         8.03 |        -0.91 |
| VNI        |    -13.43 | -24.96 to -0.58  |       -18.93 |        -3.44 |

The estimated flow gain for QNI is less certain than the other two. Its range includes zero. Ranges are percentiles of 2,000 paired resamples of seven consecutive market days, wrapping across quarter-end. They describe sensitivity within this quarter.

## How much dispatch actually moved

These are mean absolute changes in simulated half-hour values when switching one forecast on alone from persistence. They measure movement, regardless of whether it helped accuracy. NSW battery output is signed net injection and forms part of the NSW total. QLD output moved by the same magnitude as combined flow because its residual demand was fixed.

| Switch    |   Flow MW |   NSW output MW |   NSW batteries MW |   NSW A$/MWh |   QLD A$/MWh |
|:----------|----------:|----------------:|-------------------:|-------------:|-------------:|
| QNI       |     24.46 |           24.46 |              17.61 |        21.80 |         6.59 |
| Terranora |      9.19 |            9.19 |               7.12 |        15.15 |         0.98 |
| VNI       |     98.05 |          127.71 |              83.37 |        37.68 |         9.81 |
| All three |    113.02 |          142.50 |              93.12 |        47.82 |        13.87 |

VNI changes the regional energy balance directly. Its forecast moved NSW imports from Victoria by 225.75 MW on average in absolute terms. The two northern links instead change the range of feasible transfers and only move dispatch when the new range affects the solution.

## The eight combinations

P repeats the last complete half-hour strictly before the 30 June 2026 04:00 NEM origin, ending 03:30. Q replaces both QNI limits with **two_years_p50**. T replaces Terranora export with **latest_120d_p50** and signed import with **latest_90d_mean**. V uses **two_years_mean** for net imports over VIC1–NSW1. Letters combine switches. ALL uses the three recommendations. Each forecast uses the market month, weekday or weekend, and half-hour ending time from the prior study. All six five-minute intervals receive the same forecast.

All error columns are MAE against observed dispatch, including the NSW minus QLD price spread.

| Case   |   Half-hours |   Flow MW |   NSW output MW |   NSW A$/MWh |   QLD A$/MWh |   Spread A$/MWh |
|:-------|-------------:|----------:|----------------:|-------------:|-------------:|----------------:|
| P      |         4406 |    199.36 |          256.17 |        43.19 |        15.44 |           35.05 |
| Q      |         4406 |    195.93 |          256.98 |        44.30 |        20.37 |           39.53 |
| T      |         4406 |    194.71 |          257.68 |        57.72 |        14.82 |           49.78 |
| QT     |         4406 |    191.95 |          257.83 |        52.83 |        18.34 |           47.99 |
| V      |         4406 |    186.48 |          239.48 |        24.85 |        12.13 |           19.13 |
| QV     |         4406 |    180.37 |          242.83 |        31.77 |        15.96 |           30.47 |
| TV     |         4406 |    183.20 |          239.33 |        30.77 |        11.96 |           24.92 |
| ALL    |         4406 |    178.06 |          240.88 |        34.10 |        14.95 |           31.70 |

ALL had the lowest transfer error among these eight. V alone had the lowest NSW price error and TV the lowest QLD price error. With ALL, average simulated prices were A$80.06/MWh in NSW and A$63.73/MWh in QLD. Observed averages were A$74.20 and A$60.98/MWh respectively.

## When the result held

Each cell reads persistence → recommended, in MAE. The evening window includes half-hours ending 16:30 through 21:00. September delivered the largest flow gain but QLD price MAE rose by A$7.50/MWh.

| Sample          |   Half-hours | Flow MW         | NSW A$/MWh    | QLD A$/MWh    |
|:----------------|-------------:|:----------------|:--------------|:--------------|
| Full comparison |         4406 | 199.36 → 178.06 | 43.19 → 34.10 | 15.44 → 14.95 |
| July            |         1487 | 191.24 → 165.96 | 34.33 → 17.29 | 17.51 → 11.35 |
| August          |         1486 | 180.37 → 169.32 | 69.88 → 60.91 | 13.37 → 10.86 |
| September       |         1433 | 227.48 → 199.68 | 24.71 → 23.74 | 15.43 → 22.93 |
| 16:00–21:00     |          920 | 189.15 → 171.60 | 20.37 → 17.85 | 10.91 → 8.87  |

## Price risk and model sensitivity

Re-clearing with historical limits and VNI produced MAEs of 46.16 MW for transfer and A$4.17 and A$3.82/MWh for NSW and QLD over all 4,416 half-hours. A stricter screen requires this control to reproduce combined flow within 35 MW and both prices within A$10/MWh in **each** five-minute interval. Only 13,212 of 26,496 intervals and 879 complete half-hours qualified. This retrospective subset is selective and uses realised outcomes.

| Sample                   |   Half-hours | Flow MW         | NSW A$/MWh    | QLD A$/MWh    |
|:-------------------------|-------------:|:----------------|:--------------|:--------------|
| Control screen           |          879 | 220.99 → 194.65 | 22.03 → 43.63 | 12.72 → 8.27  |
| Screen minus 9 Aug 09:30 |          878 | 221.22 → 194.64 | 21.98 → 17.33 | 12.73 → 8.26  |
| Flexible renewables      |         4330 | 197.22 → 173.81 | 43.60 → 34.17 | 15.48 → 14.96 |
| Fixed renewables         |         4330 | 195.29 → 171.48 | 85.86 → 86.20 | 57.98 → 69.23 |

The last two rows compare identical half-hours across two dispatch specifications. The main model permits downward redispatch of semi-scheduled generation up to its observed output. Holding that generation fixed increased infeasible five-minute runs with ALL from 11 to 280. Either way transfer error fell by about 24 MW on the shared sample. **The price improvement did not survive both specifications.**

### The false spike on 9 August, half-hour ending 09:30

| Case       |   VNI MW |   Flow MW |   NSW output MW |   NSW A$/MWh |
|:-----------|---------:|----------:|----------------:|-------------:|
| actual     |   787.75 |  -1164.75 |         6562.14 |        68.57 |
| P          |   143.01 |  -1151.41 |         7220.23 |       135.04 |
| ALL        |  -104.18 |   -962.66 |         7656.16 |     23200.00 |
| VNI_90d    |    37.45 |   -962.66 |         7514.53 |      4293.17 |
| actual_VNI |   787.75 |   -962.66 |         6764.23 |        83.93 |

The recommended VNI forecast had NSW exporting 104 MW to Victoria when it actually imported 788 MW. The northern border supplied another 202 MW less than observed. NSW had to find about 1,094 MW more from its adjustable fleet. This pushed the simulated NSW price to A$23,200/MWh. The event stays in all headline results. Removing just that half-hour reverses the screened NSW price comparison.

Across the main sample, ALL missed both actual NSW half-hours above A$300/MWh and produced seven false alarms. The largest 1% of errors contributed 48% of NSW absolute price error. **Do not use these prices as a validated scarcity signal.**

## Which alternative deserves another quarter?

**Keep the northern recommendations and test VNI's 90-day mean next.** With the other inputs unchanged, it cut transfer MAE by a further 14.79 MW and NSW price MAE by A$9.13/MWh on the smaller, common 18-scenario sample. It also lowered screened transfer MAE from 194.77 to 169.89 MW on 878 half-hours. This comparison uses Q3 2026 for selection and needs a fresh holdout.

| Case               |   Half-hours |   Flow MW |   NSW output MW |   NSW A$/MWh |   QLD A$/MWh |   Spread A$/MWh |
|:-------------------|-------------:|----------:|----------------:|-------------:|-------------:|----------------:|
| ALL                |         4393 |    178.15 |          240.83 |        32.35 |        14.95 |           29.97 |
| VNI_90d            |         4393 |    163.37 |          231.41 |        23.23 |        14.34 |           21.45 |
| QNI_90d            |         4393 |    202.74 |          256.68 |       104.35 |        14.78 |          103.59 |
| Terranora_90d      |         4393 |    178.00 |          241.09 |        32.47 |        14.96 |           30.12 |
| Terranora_two_year |         4393 |    177.96 |          238.54 |        33.81 |        14.88 |           31.36 |
| actual_VNI         |         4393 |     76.51 |           76.51 |         7.33 |         8.49 |           14.68 |
| actual_QNI         |         4393 |    173.15 |          237.09 |        20.11 |        11.65 |           14.01 |
| actual_Terranora   |         4393 |    177.40 |          236.45 |        33.72 |        14.73 |           31.03 |
| observed_inputs    |         4393 |     46.05 |           46.05 |         4.13 |         3.80 |            6.81 |

The 90d rows replace the named input with its latest 90-day mean, for both endpoints where applicable. Terranora_two_year uses both two-year medians. The actual rows supply the named observed five-minute input in place of the recommendation. They measure sensitivity to perfect information. Observed_inputs supplies all three observed inputs. These cases still re-clear supply. Two further diagnostics in the CSVs test absolute import magnitudes and static ratings with zero VNI exchange.


## Dispatch assumptions and checks

- **Scope.** Market days from 1 July through 30 September, fixed UTC+10. Interval endings run from 1 July 04:05 to 1 October 04:00. Each date is the interval ending minus 4 hours 5 minutes, rounded down to a day. An eligible half-hour requires all six dispatches. The main sample is feasible for all eight switches and the observed control. The alternative comparison requires all 18 cases.
- **Energy balance.** F is northbound NSW to Queensland transfer over QNI and Terranora together. V is net Victorian supply into NSW. NSW adjustable generation equals its observed level plus the change in F minus the change in V. Queensland generation changes by the negative of the change in F. Residual demand, other injections and historical losses stay fixed. There is no incremental link loss model or Victorian re-clear.
- **Network.** F lies between the sums of the signed lower and upper endpoints. The two parallel links have no unique split here, so attribution measures the effect of each input on total transfer. Reported limits are dispatch outputs and can imply forced flow. They do not measure maximum secure transfer capacity. In 270 intervals an observed pair crossed, including small rounding differences. In controls using that pair the affected link was pinned to its observed flow. No forecast pair crossed.
- **Offers.** Final ten-band energy offers, with prices adjusted for unit loss factors, are matched by trading date, unit, service and direction following [AEMO's BIDDAYOFFER_D key definition, section 5.9.2](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024_markedup.pdf#page=83). Online scheduled generators, bidirectional storage and eligible downward renewable bids can move within initial MW ramps, availability and bid volumes. Fast-start modes, minimum loads and observed regulation plus maximum contingency awards restrict the range. Storage also uses initial energy and efficiency. Units outside the eligible range stay at observed dispatch.
- **Clearing.** Each interval starts from historical conditions. Clear the pooled merit order with equal-price quantities shared proportionally, then enforce the border range and re-clear each region if constrained. No commitment optimization, sequential storage simulation, generic network constraints or frequency-service co-optimization. Final bids and unit conditions were unavailable at the June origin.
- **Coverage.** Persistence had 25 infeasible five-minute solves and ALL had 11, leaving 4,409 and 4,412 complete half-hours individually. The latter imbalance totalled 136.57 MWh in absolute terms. It represents model infeasibility, with no inference about actual unserved energy. No artificial shortage price was assigned.
- **Verification.** Two renewable specifications × 18 cases × 26,496 intervals gave 953,856 solves. All 844 sampled linear programs agreed on objective within 0.00000002. One marginal price differed by A$2.50/MWh at a bid breakpoint on 4 August at 13:40. The dispatch uses the last accepted band at the breakpoint.

## Reproduction and data

The evidence ZIP includes sources.csv with SHA-256 digests, archive coverage and [AEMO MMSDM archive](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/) links. The October DISPATCHLOAD digest covers the downloaded prefix only. The local native dispatch panel supplies the observed prices, flows and limits. The previous study supplies forecast_profiles.csv. Both are listed in sources.csv.

Run from the project root with those local dependencies available, using Python 3.11 and the project environment. The first step fetches missing offer, registration and unit state extracts. The next steps build both stacks, solve, score and regenerate this report.

    python -B scripts/q3_dispatch_inputs.py
    python -B scripts/q3_dispatch_stack.py
    python -B scripts/q3_dispatch.py
    python -B scripts/q3_dispatch_score.py
    python -B scripts/q3_dispatch_report.py

Use metrics.csv for MAE, bias (simulation minus observation), tails and price events. Changes.csv records direct switches, attribution.csv shares the interactions, and coverage.csv records infeasibility. In half_hours.csv and fixed_half_hours.csv, filter actual.common for the eight-way comparison and actual.common_all for alternatives. Intersect either with actual.pass_all_six for the control screen. Slack records absolute model imbalance in MW. Blank price or output cells indicate incomplete half-hours. The LP checks, matched sensitivities and August example are included.
