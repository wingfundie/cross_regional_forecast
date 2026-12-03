# South Australian MAXG branch switches

The SA MAXG test asks whether an 8–56 day RHS approximation can retain the correct constraint branch when generation or network conditions change. Applying the exact equation to each coherent path preserves both ordinary maximum-generation branches, the rooftop-PV override and the capacitor bypass. In this sample the pre-origin same-clock forecasts missed every observed bypass. A retrospective diagnostic that supplied the correct delivery-time capacitor count isolated how much of the error came from topology. [Lead scores](pooled_scores.csv)

## What changed at delivery

The dispatch equation `V::S_NIL_MAXG_1`, version 1 effective 8 December 2025, uses the greater of two quantities when both Black Range capacitors are in service. One is 1.2 times the statewide generation maximum. The other is 1.2 times the metropolitan maximum plus 0.36 times total distributed PV, multiplied by the day and metro-generation flags. The bypass sets the RHS to 10,000 MW with one or fewer capacitors in service. Each maximum can itself come from several generation or network inputs. The 10,000 MW value applies to this equation and is a swamping value. Interconnector limits still depend on the complete dispatch solution. On 27 February AEMO invoked the separate S-BC_CP constraint set when the capacitor went out. [Original dispatch inputs and replay](transition_replays.csv), [AEMO constraint implementation guidelines](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2023/constraints-implementation-guidelines/final-constraint-implementation-guidelines-v3.pdf), [AEMO notice 133950](https://www.aemo.com.au/Market-Notices?MarketNoticeList=6&fromdate=&marketNoticeFacets=INTER-REGIONAL+TRANSFER%2CMARKET+SUSPENSION%2CMPDI&marketNoticeQuery=&todate=)

In February 2026 the monthly dispatch table has 8,064 non-intervention rows for this version. There are 192 rows at 10,000 MW and four changes into or out of that value. Original dispatch XML confirms the capacitor status changed at each edge. The February sample has 31 rows with nonzero economic marginal value. The 52 newly replayed cases have zero economic marginal value and match published RHS within 0.00000046 MW. The original study supplied another 72 exact replay rows, three windows where forecasts and delivery selected the same branch. The new windows were selected to test branch changes, with one weak-PV sunset control. [Monthly screen](month_screen.json), [Switch endpoints](observed_switches.csv), [Earlier benchmark](../../../local_exports/rhs_8_56/solar/report.md)

| First new five-minute interval ending, fixed NEM time | Observed branch transition | Published RHS change (MW) |
|---|---|---:|
| 6 Feb 18:40 | Metropolitan → bypass | +9,133.99 |
| 7 Feb 05:30 | Bypass → statewide | −9,108.12 |
| 20 Feb 18:30 | Metropolitan → statewide | +111.47 |
| 27 Feb 18:50 | Metropolitan → bypass | +9,018.81 |
| 28 Feb 00:00 | Bypass → statewide | −8,980.86 |
| 28 Feb 00:15 | Statewide → metropolitan | −39.84 |
| 28 Feb 00:20 | Metropolitan → statewide | +59.72 |

On 20 February the ordinary branch margin moved from +90.46 to −52.21 MW at 18:30. Both flags remained on and both capacitors stayed in service. The same unit, BARKIPS1, set the metropolitan maximum at both endpoints with output falling from 189.49 to 86.73 MW. Its weighted contribution fell 123.31 MW, compared with an 18.59 MW fall in the distributed-PV contribution. A five-minute metropolitan pulse occurred at 00:15 on 28 February when one irradiance input briefly registered a positive value and switched the day flag on. The statewide and metropolitan maxima were equal in that interval, leaving 0.97 MW of distributed-PV contribution to select the metropolitan branch. [Observed switch inputs and margins](observed_switches.csv)

The earlier capacitor outage was a No. 1 commissioning booking submitted at 09:57 on 30 January. This was after the latest 8-day midnight origin for the 6 February event. The booking's 18:30 start and next-day 06:30 finish were 10 minutes earlier and 60 minutes later than the corresponding dispatch changes. The later event was an unplanned No. 2 outage at 18:40 on 27 February. Its NOS entry was submitted at 18:50 and the equation switched to the bypass at the 18:50 dispatch interval ending. NOS actual times and dispatch gate times are kept as different observations. [Outage records](outage_audit.csv), [AEMO notice 133950](https://www.aemo.com.au/Market-Notices?MarketNoticeList=6&fromdate=&marketNoticeFacets=INTER-REGIONAL+TRANSFER%2CMARKET+SUSPENSION%2CMPDI&marketNoticeQuery=&todate=), [AEMO MMS outage table definitions](https://visualisations.aemo.com.au/aemo/nemweb/MMSDataModelReport/Electricity/MMS%20Data%20Model%20Report_files/MMS_461.htm)

## Forecast errors around the observed switches

The forecast comparison covers the ordinary 20 February switch and both ends of the later bypass. Each lead has 36 native rows and six complete half-hours. The carry repeats the published RHS at the same clock two market calendar days before issue. The PV route carries that joint input state through the exact equation and replaces entered PV with the geometry-adjusted 14-day same-clock median. The issue cutoffs are midnight fixed NEM time. Historical ZIP member times and the trading-day release cutoff acted as availability proxies for dispatch inputs. Both original report issue time and ZIP member time had to precede each origin for PV. Historical client receipt was unavailable. [Per-interval data and issue clocks](transition_paths.csv), [Pre-origin state snapshots](transition_anchors.csv)

| Lead (days) | Carry MAE (MW) | Prior-state PV MAE (MW) | Delivery capacitor count supplied (MW) | All delivery inputs except entered PV supplied (MW) |
|---:|---:|---:|---:|---:|
| 8 | 3,531.6 | 3,524.9 | 33.5 | 3.1 |
| 10 | 3,560.0 | 3,562.2 | 31.3 | 3.5 |
| 21 | 3,565.1 | 3,567.3 | 60.4 | 6.7 |
| 42 | 3,539.9 | 3,544.5 | 24.3 | 11.8 |
| 56 | 3,654.2 | 3,658.2 | 77.3 | 9.7 |

The last two columns are delivery-time diagnostics. Each pre-origin point method missed all 14 bypass labels at every lead. Neither predicted the correct new branch at the exact time of any of the five eligible switches. The PV method picked statewide at the ending interval of the 20 February switch at 21 and 56 days, but had already picked statewide before the switch. The ordinary switch window alone improved on carry at 8 and 10 days and worsened at 21, 42 and 56 days. At the later bypass edges a five-minute timing miss raised half-hour MAE to approximately 740–880 MW per window and lead, compared with 5–116 MW when the delivered capacitor timing was supplied. The timing test shifts the delivered edge deliberately. [Window scores](transition_scores.csv), [Timing sensitivity](switch_timing_scores.csv)

![Five-minute SA MAXG paths at 21 days](transition_paths.png)

## Evaluate the full equation on each scenario

Start with a dated joint state. Keep each capacitor count, metro flag, day flag and PV source mode intact. Evaluate the override before calculating the gated metropolitan term. Compare both maxima and apply the capacitor bypass where indicated. Save each scenario's native interval-ending RHS, selected outer branch, source mode and MAX margin. The percentile PV input endpoints crossed the ordinary MAX in seven rows at 21 days and six rows at 56 days. They never recovered the 20 February switch timing. Adding the separate one-capacitor path represented all 14 bypass intervals as possibilities. It assigned no probability to them. [Forecast scenario diagnostics](scenario_diagnostics.csv), [Native scenario paths](transition_paths.csv)

In forced tests on the 180 anchor rows, the one-capacitor path always returned 10,000 MW. Simultaneously activating the 500 MW override and turning off both flags left the bypass unchanged. The forced 500 MW override alone moved the RHS between −179.14 and +149.64 MW depending on the initial solar and generation values. Setting the period flag to zero returned the equation to the ordinary PV formula. Near a feasible MAX crossing, increasing entered PV from 1 MW below the switch to 1 MW above it moved RHS by 0.37050 MW. Averaging the two inputs before the MAX missed 0.18525 MW of their illustrative equal-weight mean RHS. Averaging one and two capacitors made a fractional count and selected the ordinary branch, missing approximately 4,514–4,578 MW of the equal-weight mean by lead. Averaging the two path RHS values produced 4,499–4,604 MW five-minute MAE across observed bypass cases and 4,519–4,585 MW when they were ordinary. Keep both paths visible, especially when their weights are unknown. [Forced checks by lead](forced_scores.csv), [Numerical forced examples](forced_examples.csv), [Scenario diagnostics](scenario_diagnostics.csv)

Use the exact evaluator for conditional paths. Use a publication- and receipt-dated asset schedule when one exists, and represent unplanned outages separately. The switch examples establish branch mechanics and sensitivity to timing. Estimating probabilities or claiming forecasting skill on true event rates would require chronological evaluation over both ordinary and event rows with verified issue-time input vintages. This check covers a South Australian equation and supplies no evidence for QNI or VNI coefficient or gate transfer.

## Reproduce

Run `python reports/rhs_branch_addon/sa/experiment.py`, then `python reports/rhs_branch_addon/sa/plot.py`. The compact replay and anchor tables are included. The original SA rooftop measurement table remains in the earlier local study. Run `python -m pytest -q reports/rhs_branch_addon/sa/test_experiment.py` to check the switching endpoints, order and eligibility guards.

To rebuild the replay inputs with network access, run `python reports/rhs_branch_addon/sa/collect.py --screen --capture --anchors --outage-audit`. The monthly dispatch solutions and monthly NOS extracts are read from the existing local cache. The additional NEMDE acquisition used 132,989,761 bytes of ZIP member ranges and directory tails. Those raw cache files are outside the report folder. Original member names, source URLs and XML SHA-256 hashes are recorded per replay row. [Collection code](collect.py), [Experimental code](experiment.py), [Outage evidence](outage_audit.csv)
