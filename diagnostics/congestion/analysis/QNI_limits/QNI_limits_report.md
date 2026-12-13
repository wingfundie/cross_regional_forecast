# Choosing Q3 border forecasts for NSW

Which limit profiles should drive the QNI and Terranora backtest, and how should it estimate NSW imports from Victoria? This study compares forecasts frozen on 30 June with the next three market months. It runs no dispatch simulation.

## 1. What the data check establishes

**The IFC gate remains open.** The requested Atlas command could not import stack_simulator. No matching INTERCONNECTOR_FLOW_CONSTRAINTS extract or l1_parity.json was located. All four IFC match rates are unknown. Do not approve 2024 or 2025 IFC limits on this evidence.

**The direct AEMO comparison passed.** The rest of this report uses AEMO dispatch records throughout. I matched the daily DispatchIS release to the monthly MMSDM DISPATCHINTERCONNECTORRES archive from 1 June 04:05 through 1 October 04:00, 2026. The two releases describe the same underlying dispatch decisions.

| Link | Five-minute pairs | Export match | Import match | Both setter series |
|---|---:|---:|---:|---:|
| NSW1-QLD1 | 35,136 | 100% | 100% | 100% |
| N-Q-MNSP1 | 35,136 | 100% | 100% | 100% |

No pairs were missing. Maximum absolute raw limit difference was 0 MW in each direction. The comparison used a tolerance of 0.000001 MW and required at least 95% for every direction. There were no public mismatches to display. This check cannot detect transformations in IFC.

## 2. Changes in limits and prolonged contractions

QNI and Terranora export from NSW to Queensland. Imports run south. AEMO reports limits calculated in the dispatch solution. These values do not measure maximum secure physical transfer capability.

In July 2026, QNI export p90 rose by 229 MW and import p90 rose by 105 MW. Terranora import p90 fell by 58 MW. September showed the largest QNI change against 2025. Across the weekday and weekend evening slots, the median absolute shift in p50 was 510 MW for export and 512 MW for import. Outside those hours it was 582 MW and 337 MW. The static limit fields at the three origins did not change.

[Monthly p90 data](monthly_p90.csv)

### Which monthly moves persisted?

Each row compares the month's p90 with the previous month. The difference must exceed 50 MW in the same direction for the month and both following months. This definition allows overlapping moves and cannot confirm new shifts in August or September 2026. The profiles file also reports p10, p50 and p90 separately for every month, day type and half-hour.

| Link      | Direction   | Month   |   Prior |    p90 |   Next |   Two later |
|:----------|:------------|:--------|--------:|-------:|-------:|------------:|
| Terranora | import      | 2026-07 |   176.8 |  118.9 |  120.8 |       118.4 |
| QNI       | export      | 2024-06 |   601.3 |  821.1 |  833.5 |       849.2 |
| QNI       | export      | 2024-10 |   615.7 |  706.4 |  834.2 |       850.0 |
| QNI       | export      | 2024-11 |   706.4 |  834.2 |  850.0 |       843.8 |
| QNI       | export      | 2025-10 |   628.1 |  864.2 |  891.4 |       890.2 |
| QNI       | export      | 2026-05 |   884.3 |  663.1 |  577.9 |       806.8 |
| QNI       | export      | 2026-07 |   577.9 |  806.8 |  841.4 |       881.6 |
| QNI       | import      | 2024-07 |  1228.8 | 1127.5 | 1174.9 |      1051.5 |
| QNI       | import      | 2024-09 |  1174.9 | 1051.5 | 1034.4 |      1078.0 |
| QNI       | import      | 2024-12 |  1078.0 | 1138.4 | 1132.4 |      1144.6 |
| QNI       | import      | 2026-07 |  1093.4 | 1198.2 | 1194.9 |      1156.8 |

### Which constraints led each month?

AEMO's export and import setter fields identify the equation setting the limit. They do not establish a nonzero shadow price. The requested IC_LHS_BINDING_CONSTRAINTS feed was unavailable. First observation starts in January 2025. A monthly leader has the most five-minute observations, even if its share is below 50%. The table omits leaders already dominant in the first month.

| Link      | Side   | Setter         | First observed   | First lead   |   Share (%) |
|:----------|:-------|:---------------|:-----------------|:-------------|------------:|
| Terranora | export | N_X_MBTE2_A    | 2025-01-30 15:30 | 2025-02      |        39.3 |
| Terranora | export | N>NIL_LSDU     | 2025-01-22 15:40 | 2025-03      |        50.7 |
| Terranora | export | NQTE_ROC       | 2025-01-22 12:05 | 2025-05      |        53.4 |
| Terranora | import | QNTE_ROC       | 2025-01-22 12:05 | 2025-02      |        64.2 |
| Terranora | import | N_X_MBTE2_B    | 2025-01-30 15:30 | 2025-10      |        37.0 |
| QNI       | export | N^^Q_NIL_KPP_1 | 2025-01-22 19:35 | 2025-02      |        23.2 |
| QNI       | export | N::Q_NIL_KC    | 2025-01-01 06:10 | 2025-04      |        55.7 |
| QNI       | export | N::Q_BWMP_KC   | 2025-01-20 07:35 | 2025-08      |        34.4 |
| QNI       | export | N::Q_DMSR_1    | 2025-09-02 07:05 | 2025-09      |        31.7 |
| QNI       | export | N::Q_ARDM_1    | 2025-05-13 07:05 | 2025-10      |        32.2 |
| QNI       | export | N>>NIL_33_34   | 2025-01-01 16:50 | 2025-11      |        23.5 |
| QNI       | export | F_Q++8C_R6     | 2025-05-13 08:05 | 2026-03      |        10.9 |
| QNI       | export | N::Q_ARSR_1    | 2025-01-10 05:05 | 2026-04      |        34.6 |
| QNI       | export | N::Q_LDTM_KC   | 2025-03-03 06:35 | 2026-07      |        37.9 |
| QNI       | export | N::Q_LDTM_LDTW | 2025-03-03 07:30 | 2026-08      |        32.0 |
| QNI       | export | N::Q_BWMP_LDTW | 2026-04-08 07:05 | 2026-09      |        38.4 |
| QNI       | import | Q^^N_NIL_SRAR  | 2025-01-22 19:10 | 2025-02      |        47.5 |
| QNI       | import | F_Q++BCDM_L6   | 2025-09-02 07:05 | 2025-09      |        41.2 |
| QNI       | import | F_Q++8C_L6     | 2025-05-13 06:35 | 2025-10      |        44.8 |
| QNI       | import | QN+RAISE_NIL   | 2025-04-03 16:25 | 2025-12      |        21.3 |
| QNI       | import | F_Q++8E_L6     | 2025-01-10 05:10 | 2026-04      |        25.5 |

### Where did imports contract for at least six hours?

QNI recorded **168** spells and Terranora **390**. Each spell has at least 12 consecutive half-hours below 60% of its monthly p90. The threshold updates at a month boundary. The start is the beginning of the first qualifying interval. The following table lists the longest four per link.

|   ID | Link      | Start            | End              |   Hours |   Low MW |
|-----:|:----------|:-----------------|:-----------------|--------:|---------:|
|  978 | QNI       | 2024-05-07 07:00 | 2024-05-19 15:00 |   296.0 |    151.7 |
|  987 | QNI       | 2024-10-24 05:00 | 2024-11-05 08:30 |   291.5 |      6.8 |
| 1038 | QNI       | 2025-09-02 06:30 | 2025-09-13 19:00 |   276.5 |     99.9 |
| 1042 | QNI       | 2025-09-30 06:30 | 2025-10-11 18:00 |   275.5 |      8.0 |
|  141 | Terranora | 2025-01-01 20:00 | 2025-01-07 17:30 |   141.5 |      0.7 |
|  180 | Terranora | 2025-07-21 06:00 | 2025-07-25 17:00 |   107.0 |      1.8 |
|   81 | Terranora | 2024-06-24 05:30 | 2024-06-28 14:00 |   104.5 |      1.5 |
|  379 | Terranora | 2026-07-27 06:30 | 2026-07-31 14:30 |   104.0 |      1.1 |

The 2 to 13 September 2025 QNI spell reached 99.9 MW. For 2,356 five-minute intervals, the import setter F_Q++BCDM_L6 matched invoked set N-DMSR_8J and scheduled outage 959540. AEMO recorded LASTCHANGED for this invocation on 28 July 2025 at 21:44:03. Historical receipt time is unknown. The snapshot was generated at 06:00:04 on 2 September. Publication time is unverified. This is a possible association.

The spell index covers all 558 primary spells. A matching set included the observed setter in 162 spells. Of these, 19 matched only ramp constraints. The spell index flags them separately because they provide no evidence of a scheduled outage. A recent schedule existed for 289 spells. For 84 spells the invocation, setter and outage windows overlapped. The 269 spells without a recent schedule have unknown NOS coverage. **No NOS match has verified publication time.** A missing record cannot establish that an outage was absent.

## 3. Limit rankings

MAE and bias are in MW. Bias is forecast minus actual. Evening covers intervals beginning at 16:00 through 20:30. Near-limit MAE uses only half-hours with mean cleared flow within 5 MW of the signed directional bound. Every method scored the same 4,416 half-hours per quarter, including 920 evening observations. The evidence gives counts for each subset, monthly scores and persistence skill.

### Q3 2024 and Q3 2025, equally weighted

The two-year monthly median had the lowest QNI error in both directions. Its export lead over the 90-day mean was 6.4 MW, but it lost to that mean in 2024. Terranora's two leading methods were separated by less than 0.6 MW in each direction. Two quarters give little evidence that such small differences will persist.

#### QNI export

|   Rank | Method          |    MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|-------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  201.3 |   -8.3 |     189.0 |            18.5 |        391.3 |
|      2 | latest_90d_mean |  207.6 |   72.2 |     204.6 |            18.2 |        464.6 |
|      3 | latest_28d_p50  |  212.9 |   80.4 |     198.8 |            17.1 |        464.1 |
|      4 | seasonal_diff   |  225.0 |  151.0 |     221.4 |            16.5 |        492.9 |
|      5 | latest_120d_p50 |  226.0 |  153.9 |     249.8 |            16.2 |        523.6 |
|      6 | seasonal_ratio  |  240.7 |  165.9 |     219.1 |            13.4 |        497.8 |
|      7 | rated           | 1758.9 | 1758.9 |    1902.3 |             0.0 |       2114.2 |

#### QNI import

|   Rank | Method          |    MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|-------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  177.3 |   56.0 |     166.2 |            26.6 |        296.6 |
|      2 | latest_90d_mean |  191.7 |  100.1 |     173.4 |            27.4 |        347.4 |
|      3 | seasonal_ratio  |  194.3 |  121.0 |     190.1 |            23.9 |        320.2 |
|      4 | seasonal_diff   |  194.6 |  122.1 |     189.2 |            24.3 |        322.5 |
|      5 | latest_120d_p50 |  198.3 |  139.9 |     180.6 |            28.7 |        359.5 |
|      6 | latest_28d_p50  |  232.9 |  215.3 |     196.8 |            24.8 |        432.9 |
|      7 | rated           | 1576.0 | 1576.0 |    1512.2 |             0.0 |       1804.2 |

#### Terranora export

|   Rank | Method          |   MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|------:|-------:|----------:|----------------:|-------------:|
|      1 | latest_120d_p50 |  37.9 |    4.2 |      36.1 |            71.4 |         54.7 |
|      2 | latest_90d_mean |  38.4 |    0.3 |      35.9 |            69.6 |         54.8 |
|      3 | latest_28d_p50  |  39.8 |   -2.1 |      34.8 |            69.4 |         57.2 |
|      4 | seasonal_diff   |  41.2 |    2.2 |      38.9 |            66.9 |         53.7 |
|      5 | two_years_p50   |  75.0 |  -63.8 |      76.1 |            32.7 |         66.5 |
|      6 | seasonal_ratio  |  83.1 |  -30.4 |      96.3 |            53.2 |         87.1 |
|      7 | rated           | 224.5 |  224.5 |     237.2 |             0.0 |        235.8 |

#### Terranora import

|   Rank | Method          |   MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|------:|-------:|----------:|----------------:|-------------:|
|      1 | latest_90d_mean |  29.1 |    5.0 |      27.4 |            80.3 |         44.6 |
|      2 | latest_120d_p50 |  29.7 |    5.2 |      28.1 |            79.4 |         44.7 |
|      3 | latest_28d_p50  |  31.9 |   11.1 |      29.6 |            78.7 |         47.0 |
|      4 | seasonal_ratio  |  32.6 |   -2.5 |      31.6 |            77.6 |         44.8 |
|      5 | seasonal_diff   |  34.1 |   -6.0 |      33.7 |            75.2 |         46.3 |
|      6 | two_years_p50   |  42.3 |   22.6 |      50.4 |            64.9 |         51.7 |
|      7 | rated           | 180.3 |  180.3 |     169.1 |             0.0 |        198.2 |

### Does the export sign change the decision?

The main tables preserve signed export limits. Terranora had 2,346 negative export half-hours across the three quarters. Negative values can require flow in the opposite direction. The alternative target export_magnitude averages six absolute five-minute limits. Both targets use the signed bound to identify near-limit intervals.

| Terranora export target | 120-day median MAE | 90-day mean MAE |
|---|---:|---:|
| Signed | 37.91 MW | 38.37 MW |
| Magnitude | 25.39 MW | 25.25 MW |

In 2024 and 2025 the preferred method changes with the definition. Use the 90-day mean if both directions are scored as magnitudes. Compare errors within a row because the two targets have different meanings. QNI export still favours the two-year median under both definitions.

### Q3 2026, backtest window

Treat this quarter as in-sample for the backtest choice. The two-year median led all four overall comparisons. QNI export remained difficult near the limit. Its 258.2 MW overall MAE rose to 549.0 MW on just 52 near-limit observations. The 90-day mean reached 370.9 MW on those 52 observations but lost overall.

#### QNI export

|   Rank | Method          |    MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|-------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  258.2 | -153.7 |     306.6 |            12.0 |        549.0 |
|      2 | latest_90d_mean |  402.1 | -378.3 |     378.5 |             2.8 |        370.9 |
|      3 | latest_120d_p50 |  494.4 | -479.8 |     450.8 |             2.0 |        330.1 |
|      4 | seasonal_ratio  |  521.8 | -507.9 |     491.2 |             1.8 |        324.3 |
|      5 | latest_28d_p50  |  531.2 | -519.3 |     499.8 |             1.5 |        331.6 |
|      6 | seasonal_diff   |  604.4 | -593.1 |     627.2 |             1.8 |        301.2 |
|      7 | rated           | 1574.9 | 1574.9 |    1654.3 |             0.0 |       2173.9 |

#### QNI import

|   Rank | Method          |    MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|-------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  133.2 |  -56.6 |     113.7 |            26.2 |        152.9 |
|      2 | latest_120d_p50 |  382.5 | -372.5 |     417.7 |             6.2 |        316.4 |
|      3 | latest_90d_mean |  385.6 | -374.7 |     442.3 |             3.0 |        300.4 |
|      4 | latest_28d_p50  |  400.9 | -387.7 |     422.6 |             7.3 |        314.5 |
|      5 | seasonal_ratio  |  455.4 | -449.7 |     479.2 |             3.5 |        387.3 |
|      6 | seasonal_diff   |  503.1 | -498.4 |     521.4 |             3.2 |        440.1 |
|      7 | rated           | 1465.6 | 1465.6 |    1380.5 |             0.0 |       1610.9 |

#### Terranora export

|   Rank | Method          |   MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  25.7 |    4.1 |      19.5 |            84.8 |         47.3 |
|      2 | latest_28d_p50  |  32.3 |  -11.7 |      20.2 |            73.7 |         67.5 |
|      3 | seasonal_diff   |  32.6 |   -6.6 |      22.4 |            75.9 |         58.3 |
|      4 | latest_120d_p50 |  33.2 |  -15.7 |      22.4 |            73.0 |         65.1 |
|      5 | seasonal_ratio  |  35.0 |   -4.8 |      30.8 |            71.9 |         62.4 |
|      6 | latest_90d_mean |  38.9 |  -26.5 |      28.3 |            70.4 |         64.8 |
|      7 | rated           | 216.1 |  216.1 |     222.8 |             0.0 |        230.8 |

#### Terranora import

|   Rank | Method          |   MAE |   Bias |   Evening |   Within 50 (%) |   Near limit |
|-------:|:----------------|------:|-------:|----------:|----------------:|-------------:|
|      1 | two_years_p50   |  26.4 |   -1.0 |      17.5 |            84.1 |         39.5 |
|      2 | latest_120d_p50 |  28.0 |   12.8 |      20.6 |            81.5 |         50.1 |
|      3 | latest_90d_mean |  29.5 |   19.1 |      16.9 |            79.5 |         57.8 |
|      4 | latest_28d_p50  |  30.7 |   20.7 |      18.9 |            80.0 |         57.3 |
|      5 | seasonal_diff   |  31.4 |   10.0 |      21.4 |            80.7 |         53.6 |
|      6 | seasonal_ratio  |  32.7 |   10.2 |      21.2 |            79.8 |         56.0 |
|      7 | rated           | 177.8 |  177.8 |     169.9 |             0.0 |        207.6 |

## 4. VNI exchange into NSW

Positive cleared VIC1-NSW1 flow represents NSW net import, ignoring losses. The two-year mean led the earlier comparison. In 2026, the 90-day mean led by 26.7 MW. All entries are errors in MW.

### Q3 2024 and Q3 2025, equally weighted

|   Rank | Method          |   MAE |   Bias |   Evening |
|-------:|:----------------|------:|-------:|----------:|
|      1 | two_years_mean  | 413.2 |   98.1 |     412.9 |
|      2 | latest_28d_mean | 449.4 | -170.6 |     417.9 |
|      3 | latest_90d_mean | 455.8 | -179.2 |     433.2 |
|      4 | seasonal_diff   | 492.7 | -152.3 |     450.5 |

### Q3 2026, backtest window

|   Rank | Method          |   MAE |   Bias |   Evening |
|-------:|:----------------|------:|-------:|----------:|
|      1 | latest_90d_mean | 344.0 |   93.0 |     346.2 |
|      2 | two_years_mean  | 370.8 |   98.8 |     350.4 |
|      3 | latest_28d_mean | 378.4 |  161.8 |     353.5 |
|      4 | seasonal_diff   | 504.9 |  347.2 |     411.3 |

## 5. What to run

Use **two_years_p50** for both QNI directions. Run **latest_90d_mean** as the alternative, especially for ordinary import conditions. Use **latest_120d_p50** for signed Terranora export and **latest_90d_mean** for Terranora import. Include the two-year median in the Terranora comparison to test the 2026 reversal. For VNI use **two_years_mean**. Keep the 2026 result separate from selection.

**Keep all 2024 and 2025 periods.** The long QNI restrictions in September 2025 matter to the backtest. Removing the 2 to 13 September spell alone lowers two-year median import MAE from 177.3 to 150.8 MW across the two selection quarters. Removing the Q3 portions of all three long spells starting 2, 15 and 30 September drops 846 half-hours from 2025. The 90-day mean then has the lower MAE at 129.8 MW, compared with 132.5 MW for the two-year median. This sensitivity uses realised conditions and cannot select dates in advance.

### Definitions and reproducibility

- Use fixed UTC+10. The market date is the interval end less 4 hours and 5 minutes. Each half-hour averages six distinct consecutive readings. Physical intervention rows take precedence, then highest numeric RUNNO and latest LASTCHANGED.
- Export uses EXPORTLIMIT. The requested import magnitude averages the six absolute IMPORTLIMIT readings. Signed sensitivity uses minus IMPORTLIMIT, preserving forced flow. For Terranora the earlier winning import MAE increases from 29.1 to 42.4 MW when signed. Use signed bounds for any subsequent dispatch work.
- A forecast uses interval ends and changes strictly before 30 June 04:00. The latest eligible end was 03:30 each year. Q3 starts with the interval ending 1 July 04:30 and ends 1 October 04:00. Historical receipt timestamps are unavailable. This is an archive replay, with no claim of live issue-time performance.
- Every profile uses market weekday or weekend and half-hour. Recent windows end at the origin. Two-year profiles pool the same delivery month in both previous years. Seasonal ratio multiplies the latest 90-day median by the historical target-month median divided by the pooled median of the corresponding two 90-day windows. Seasonal difference adds the historical change to the latest median. Both limit adjustments have an upper cap at the static rating. VNI uses the same additive median adjustment without a cap.
- Rated uses the effective, authorised AEMO INTERCONNECTORCONSTRAINT EXPORTLIMIT and IMPORTLIMIT fields at origin. The NEMPY copy was unavailable. QNI used 2,204 and 2,478 MW. Terranora used 264 MW both ways. Persistence repeats the last eligible half-hour. Monthly and quarterly scores include the share within 50 MW and skill equal to one minus MAE divided by persistence MAE.
- For each primary spell, the invocation file lists NEM-wide non-system-normal, non-intervention NETWORK records whose latest available change was at or before spell start. Open ends use 2200 as a calculation sentinel. Monthly invocation history starts in December 2023. Earlier open or superseded records may be missing or stale. Set membership uses versions effective and changed by spell start from September 2022 onward. The strongest links require the observed setter during the overlapping invocation.
- NOS uses the latest report generated within 90 minutes before spell start, beginning 29 August 2025. It joins the same set and outage ID during overlapping scheduled intervals and excludes superseded, withdrawn, complete and informational bookings. Generation is a proxy only. Schedules and setters enter the diagnostic analysis only.

### Evidence and rerun

[The evidence ZIP](evidence.zip) contains the CSVs, the public parity result and the Atlas error. Start with rankings.csv, scores.csv and spell_index.csv. Use the spell ID to join invoked_sets.csv, setter_invocations.csv and setter_nos_proxy.csv. Profiles and year comparisons are in profiles.csv and yoy.csv. The source inventory gives archive hashes, URLs, extract hashes and row counts. The spell audit records NOS members and archive hashes.

From the project root, run these Python scripts under scripts in order. Install the repository requirements first. The input collector uses cached files or downloads the required public AEMO archives. The outage step also requires the existing NOS weekly change archives under data/forecast_experiments/vni_diurnal_nos_v2/nos/weeks and data/nos_binding_v1/nos_weeks. Without those archives, use the published outage CSVs and skip steps 3 and 4. The independent score replay in step 5 uses the five-minute extracts and published profiles. The prose refers to this fixed data cut. Recheck it if the inputs change.

1. qni_public_inputs.py
2. qni_q3_study.py
3. qni_q3_outages.py
4. qni_q3_links.py
5. qni_q3_check.py
6. qni_q3_report.py
