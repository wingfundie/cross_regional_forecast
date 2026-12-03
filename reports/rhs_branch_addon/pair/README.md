# Basslink Raise 60 switch replay and 8 to 56 day evaluation

Basslink's ability to transfer FCAS changes at five-minute dispatch resolution. The observed switch can be replayed from the NEMDE inputs and published switch choice. The long-lead experiment shows what a forecast can support when the future switch choice and five-minute telemetry are unavailable. Keep both branches as separate scenarios when a single branch lacks support.

## Exact equation pair

| Basslink state | Dispatch equation | Operator | Observed version |
|---|---|---|---|
| Unable to transfer FCAS | `F_MAIN+NIL_MG_R60` | ≥ | 2013-08-21 v1 |
| Able to transfer FCAS | `F_MAIN++NIL_MG_R60` | ≥ | 2013-08-21 v1 |

Section 4.1.5 of AEMO's *Constraint Implementation Guidelines* describes the mechanism. Table 16 uses a mix of service suffixes. The exact NEMDE formulations establish the matched Raise 60 pair above. The global `F_I+NIL_MG_R60` requirement is a third equation. Both studied equations use the same largest-mainland-generator and load-relief terms. They differ in their final shared expression, `X_BL_MAIN_MAXAVL_OFF` versus `X_BL_MAIN_MAXAVL_ON`, each effective 2014-11-24 v1 in all replayed cases. [AEMO Constraint Implementation Guidelines, §§2.6 and 4.1.5–6](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/constraints-implementation-guidelines/final-constraint-implementation-guidelines-v3.pdf), [version coverage](version_coverage.csv).

The final shared expressions use independent initial Basslink metered flow, the previous dispatch target, MNSP offered availability at the VIC1 end, the frequency-controller switch value, Tasmanian 50 Hz status and reduced-voltage status. The simplified rule uses the ±50 MW no-go zone and directional headroom. The exact expressions also have a 0.5 MW headroom boundary and 0.0001 MW threshold differences. When active, the able member's signed contribution is +50 MW when initial flow is negative or minus offered availability when it is positive. When dormant, either member's final contribution is −10,000 MW. [Exact expressions](../../rhs_replay/inventory/terms.csv), [gate code](replay_case.py).

`BL_FREQ_ONSTATUS` is a `W` term. The normal and forced-off switch runs can lead to different results. The NEMDE output `SwitchRunBestStatus` records the chosen switch run, so an exact gate replay using it is conditional on that dispatch outcome. At 04:10 NEM time on 1 February 2026, flow was −76.90 MW and the prior target was −60 MW. The raw controller read 1 and the selected switch was 0. The published result had the able member swamped at −9,368.15284 MW and the unable member active at 631.84726 MW. Using the raw controller as the switch prediction would have activated the wrong member. [AEMO Guidelines, §2.1](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/constraints-implementation-guidelines/final-constraint-implementation-guidelines-v3.pdf), [case replay](case_replay.csv).

At 17:40 on 4 February 2026, the prior target was +60 MW and independently measured flow was +46.30 MW. The able RHS was −9,414.79072 MW. Five minutes later, measured flow reached +71.40 MW and the able RHS became −13.89766 MW. Its active directional correction was −594 MW. The unable RHS moved from 585.20938 MW to −9,419.89766 MW. A signed negative RHS can represent an active equation. [Case replay](case_replay.csv).

![Observed Basslink flows and native RHSs around two Raise 60 switches](observed_switches.png)

## Dispatch checks

The local monthly MMSDM sample covers 210,239 interval ends, from 1 September 2024 00:05 to 31 August 2026 23:55 in fixed NEM time, using run 1 and no intervention. Each interval had both equations and exactly one active member, using −5,000 MW as the midpoint separator for these two observed versions. The smallest live RHS was −401.37202 MW and the largest swamped RHS was −9,306.21579 MW. The signed difference between the two RHS values extended from −10,000.00011 to +10,050.00001 MW because the active branch can add its own flow-dependent term. There were 8,086 consecutive five-minute changes. The able branch prevailed in 71.95% of the full sample and 59.02% of the evaluation interval ends. [Cohort](cohort_months.csv), [native archive sources and hashes](dispatch_sources.json), [summary](summary.json).

AEMO's `DSNAP_BL_FUNC1O` and `DSNAP_BL_FUNC2O` each report one of the final expressions plus 20,000 MW. All 166,532 intervals with both diagnostics, from 29 November 2024 10:35 to 1 July 2026 12:10, agreed with the binary state and reproduced the observed pair's RHS difference within 0.000011 MW. The decoded gate independently regenerated the two diagnostic expressions and the paired RHS difference in 85 anonymous NEMDE cases. These include three archived February windows, the existing inventory case, and 12 intervals from the first positive crossing above 50 MW on 4 February. This verifies the branch contributions and the difference between the native RHS values. The common largest-generator and regional load-relief payload cancels in the difference. [Case replay summary](case_replay_summary.json), [per-case hashes and inputs](case_replay.csv).

An ex-post proxy used `DISPATCHINTERCONNECTORRES.METEREDMWFLOW` and the previous five-minute row's `MWFLOW` as the prior target. Testing only the two absolute 50 MW rules gave 151,261 true able cases, 57,311 true unable cases, 1,666 false able activations, and zero false unable activations. The 2.82% false-activation rate is conditional on the unable branch. This screen uses delivery-time flows and omits the switch selection, equipment status and offered headroom gates. [Summary](summary.json).

## Forecast issue time and evaluation

The statistical models used only calendar features and switch states ending at least one day before the simulated issue. AEMO publishes the relevant constraint rows in five-minute public DispatchIS files. The monthly MMSDM archive is the later labeled dataset. A check of four dates compared the original archived five-minute DispatchIS CSVs with monthly MMSDM. All 2,304 equation rows across 1,152 interval ends had identical RHS and version. The original file headers recorded generation 4 to 33 seconds after interval start. Actual historic receipt, uninterrupted availability, and revisions outside these four days remain unverified. The one-day maturity convention is grounded in publication cadence. The scores are a retrospective release-time approximation. [DispatchIS publication](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/dispatch), [source and header audit](dispatchis_audit.json), [sample original rows](dispatchis_examples.csv).

The model fit used delivery rows through 30 September 2025. December 2025 calibrated the scenario probability cutoff using 8,928 rows per lead. March through August 2026 provided 52,992 common evaluation rows per lead and 1,923 observed changes. Each phase's earliest issue, with the one-day guard applied, follows the previous phase's last fitted delivery. The logistic challenger used cyclic daily terms, a weekend flag, the trailing 28-day able rate and four earlier same-weekday, same-time slots. These features used later dispatch history only as it became eligible under the maturity convention. [Chronology and counts](retained_counts.csv), [evaluation code](evaluate.py).

| Lead | Seasonal point accuracy | Origin persistence accuracy | Same-week-slot accuracy | 28-day rate Brier | Logistic Brier | Logistic AP / ROC AUC | Logistic exact / ±15 min change matches |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 days | 59.02% | 64.35% | 65.45% | 0.221 | 0.251 | 0.782 / 0.653 | 2 / 13 |
| 21 days | 59.02% | 62.54% | 60.57% | 0.246 | 0.308 | 0.697 / 0.529 | 3 / 10 |
| 42 days | 59.02% | 53.92% | 53.98% | 0.297 | 0.415 | 0.491 / 0.310 | 2 / 17 |

The seasonal point model always chose able in these rows. The 10-, 21-, and 42-day logistic models reduced false able calls to 3.32%, 8.81% and 18.41% of unable rows and detected only 34.37%, 27.16% and 10.94% of true able rows. The strongest persistence timing result among those leads matched 58 of 1,923 exact changes. The 15-minute score counts only one match per transition in the correct direction. The 28-day rate's 42-day AUC was 0.326 even though its Brier score was lower than the seasonal model's 0.307. Ranking, calibration and thresholded state prediction measure different behavior. [Branch scores and false activations](branch_scores.csv), [transition timing](transition_scores.csv), [monthly scores](monthly_scores.csv).

## Scenario choice

The scenario test used the December lower quantile of the probability assigned to the realised state. It kept each state whose probability cleared the cutoff. A single surviving state yields a point branch and two surviving states yield two separate RHS scenarios. The table reports the coverage of the verified *branch*, the share of intervals with no single selected branch, and the mean envelope width of the discrete −10,000 or zero *sentinel* component. The full RHS envelope also includes within-branch uncertainty in the physical RHS. For the full pair, this experiment takes 2.5% and 97.5% marginal RHS quantiles within each branch from training, then scores both equations jointly inside the rectangle for the actual retained branch. [Scenario scores](scenario_scores.csv).

| Lead | Seasonal 90% calibration branch coverage | Two branches | Mean sentinel width | Both RHS jointly covered | Logistic 90% calibration branch coverage |
|---:|---:|---:|---:|---:|---:|
| 10 days | 92.32% | 76.70% | 7,670 MW | 57.61% | 87.67% |
| 21 days | 92.32% | 76.70% | 7,670 MW | 56.63% | 84.84% |
| 42 days | 91.09% | 76.20% | 7,620 MW | 53.20% | 83.00% |

Always carrying both branches covered 100% of the observed states and widened the mean sentinel envelope to 10,000 MW. With the fitted physical payload ranges, joint RHS coverage remained 60.85% to 63.92% across those three leads, so branch coverage alone cannot validate an RHS prediction. The frequently unresolved branch is best carried as paired scenarios for this case. The 90% calibration label describes the December cutoff target. The actual evaluation coverage remains empirical because the delivery periods are serially dependent and the mixture changes. [Scenario scores](scenario_scores.csv).

Effective-date metadata, constraint-set membership and static operands can be prepared in advance when the relevant version is available by issue. The long-lead model needs independent uncertainties for dispatch flow, actual offered availability, equipment switches, controller selection and the common generator/load-relief payload. Capabilities and outages may condition those scenarios when a versioned source supports them. A 10,000 MW sentinel is an algebraic change of branch, so propagate the state in joint scenarios and keep the underlying physical payload separate. The paired result pertains to FCAS constraint equations, and AEMO's reported interconnector limits are dispatch-solution outputs. [AEMO Constraint Formulation Guidelines, §5.8](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/2025/constraint-formulation-guidelines.pdf), [AEMO Constraint Implementation Guidelines](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/constraints-implementation-guidelines/final-constraint-implementation-guidelines-v3.pdf).

## Reproduce

Run from the repository root with pandas, PyArrow, scikit-learn and Matplotlib installed. The scripts reuse 24 monthly MMSDM constraint archives, four original daily DispatchIS archives, the local five-minute interconnector panel and cached anonymous NEMDE windows. The only new download was a 12-member case slice and its ZIP directory for the positive transition. The downloaded range hashes are in the case replay summary. The full local transition list stays with the derived cache under `data/rhs_branch_addon/pair/`.

```powershell
python reports/rhs_branch_addon/pair/extract_dispatch.py
python reports/rhs_branch_addon/pair/replay_case.py
python reports/rhs_branch_addon/pair/compare_publication.py
python reports/rhs_branch_addon/pair/evaluate.py
python reports/rhs_branch_addon/pair/plot_examples.py
python -m pytest -q reports/rhs_branch_addon/pair/test_pair.py
```

[Decisions and checks](decisions.tsv).
