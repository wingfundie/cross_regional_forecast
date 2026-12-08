# Research handoff | Congestion, regional cap spreads and forward SRA valuation

The decision is how much to pay for a directional SRA unit before delivery, given an explicit view on regional fuel, offered supply, transfer availability and scarcity. The research has reached historical attribution, conditional payout distributions and a chronological hedge comparison. A quote-based forward valuation still needs auction-time inputs and separate evidence for the southern loop.

- The operating-day study covers 1,178 complete days. Its seven connector chapters explain which regional conditions coincided with changes in spread, flow and residue. Only two of twelve dated dispatch replays passed both price and flow tolerances.
- The seasonal valuation missed gross unit payout by A$10,123 per unit across 438 matched tranche-direction observations in 11 quarters. The previous tranche price missed by A$7,389. Repeated tranches share delivery outcomes.
- The macro extension reconciles 499,392 complete five-minute intervals across 19 pre-loop quarters. NSW-only scarcity earned 41.2% of the Queensland import pool into NSW and 11.2% of the Victorian import pool into NSW. Ten later quarters supply the hedge comparison.

## Work completed and where to pick it up

| Step | What was done | Evidence or entry point |
| --- | --- | --- |
| 1. Settlement architecture | Mapped physical links into directional pools, checked dated entitlements, and separated positive settled cash, fixed-dispatch loop sensitivities and historical auctions. | [Valuation v3](../../reports/interregional_valuation_research_v3/README.md) |
| 2. Operating conditions | Built five-region day profiles, matched comparable days, tested individual drivers and compared target-specific spread and flow forecasts with persistence and archived AEMO predispatch. | [Operating guide](README.md) and [matched drivers](../../reports/congestion_drivers/evidence/day_individual_drivers.csv) |
| 3. Constraints and interventions | Compared northern operating states across southern grid eras and replayed selected dispatch intervals with dated bids, signed equations, losses and fixed FCAS awards. Reported limits describe each dispatch solution. | [Northern transfer comparison](../../reports/congestion_drivers/evidence/day_northern_transfer.csv) and [replay evidence](../../reports/congestion_drivers/evidence/replay_catalog.json) |
| 4. Quarterly cash and historical hurdle | Sampled coherent seven-day blocks, changed operating-state weights, compared the resulting payout with actual gross payouts and auction benchmarks. The model’s nominal 80% interval covered 34.5% of matched observations. | [Quarter scenarios](../../reports/congestion_drivers/evidence/quarter_scenarios.csv) and [auction error by horizon](../../reports/congestion_drivers/evidence/quarter_benchmark_scores.csv) |
| 5. Fuel and offer depth | Aggregated low, base and high delivered-coal assumptions for 15 active stations. Compared published Sydney and Victorian gas hubs. Reconstructed hourly supply offered at or below A$300/MWh for the three-region coal, gas and battery case day. | [Coal assumptions](../../station_modelling/README.md), [case reconstruction](../../rebid_mistress/RESULTS_SUMMARY.md) and [hourly offers](../../reports/congestion_drivers/evidence/quarter_ahead_offers.csv) |
| 6. State and clock attribution | Joined regional prices to settled cash and signed pooled flow. Partitioned each direction into four exhaustive price states. Measured clock-hour cash against the full-sample directional denominator. | [Four-state attribution](../../reports/congestion_drivers/evidence/quarter_ahead_cap_attribution.csv) and [hourly cash](../../reports/congestion_drivers/evidence/quarter_ahead_hourly.csv) |
| 7. Price and hedge accounting | Reconciled base to clipped-energy plus cap spread at five minutes. Applied published unit proportions and evaluated historical cash offsets on later quarters. | [Quarterly components](../../reports/congestion_drivers/evidence/quarter_ahead_cash.csv) and [all hedge fits and residuals](../../reports/congestion_drivers/evidence/quarter_ahead_hedges.csv) |
| 8. Publication | Retained the seven link chapters and their 20 interactive exhibits. Added six interactive exhibits covering coal assumptions, low-priced offers, scarcity states, diurnal pool cash, quarterly spread components and hedge residuals. The Markdown edition has static figures. | [Offline HTML](../../reports/congestion_drivers/report.html#regional-costs), [Markdown edition](../../reports/congestion_drivers/report.md) and [valuation note](QUARTER_AHEAD_VALUATION.md) |

The earlier stages entered the default branch through [the initial research implementation](https://github.com/wingfundie/cross_regional_forecast/pull/15), [connector chapters](https://github.com/wingfundie/cross_regional_forecast/pull/16), [diurnal exhibits](https://github.com/wingfundie/cross_regional_forecast/pull/17) and [offline chart interactions](https://github.com/wingfundie/cross_regional_forecast/pull/18).

## Calculation conventions

The ledger window begins at the five-minute interval ending 00:05 on 1 October 2021 and ends at midnight closing 30 June 2026. Fixed NEM time is UTC+10. Subtract five minutes from each interval ending to assign its delivery quarter and clock hour. Positive pooled flow is towards the named destination. Pool the two physical links on each parallel border once. Regulated Basslink and the EnergyConnect loop enter under later settlement arrangements.

For each regional pair, mark prices strictly above A$300/MWh. Sum the positive settled directional dollars within each of the four state combinations and divide by positive dollars for that direction over all 19 quarters. A clock share uses the same full-sample cash denominator. An ordinary clock line includes every price state and the NSW-only line is a subset. Dollar-weighted shares can be dominated by a few large events. Their values differ from the frequency of the underlying price event.

Multiply gross positive pool dollars by the published fractional entitlement for one unit. For one MW of a regional cap, sum positive excess over A$300/MWh and divide by twelve to convert five-minute observations into quarter cash. The hedge test uses unrounded terminal cash. A positive residual is gross unit cash above the fitted offset. For a long unit, the corresponding risk offset sells the fitted cap exposure when the fitted MW is positive. Short-unit exposures reverse the sign.

The first test quarter is January–March 2024. Fit through July–September 2023 and skip October–December 2023 to allow for the open or recently settled quarter at the decision date. Expand the history each quarter through the final test for April–June 2026. The cash reference is the eligible history’s mean unit payout. For each alternative, regress eligible gross unit cash on one regional cap or the destination-minus-origin cap cash with an intercept. Use realised test-quarter cap cash only to settle that previously sized position. The signed fits allow fractional MW per unit. Minimum lot size and portfolio rounding would enter a trade implementation.

The October 2026 offer case uses the trading day from 04:00 to 04:00. For each generation-side unit, cap offered MW below or at the strike by maximum availability, sum by region, then average the twelve observations per hour. Storage energy, ramping, FCAS, excluded technologies and network restrictions can reduce the supply available to meet a demand change. The case postdates the entire cap attribution and hedge sample. It informs feature design and supplied no observations to the historical hedge fit.

## Reproduce and inspect

From the repository root, run these commands using the retained local archives. The first regenerates the compact macro evidence from the original inputs. The report stage uses cached tables and embeds Plotly locally. The verification stage checks hashes, internal anchors, evidence links and external render dependencies.

```powershell
python -m execution.congestion_drivers.build_quarter_ahead_evidence
python -m nemic.congestion report
python -m nemic.congestion verify
python -m pytest -q
```

The [input fingerprints](../../reports/congestion_drivers/evidence/quarter_ahead_inputs.json) identify the valuation price panel, directional settlement ledger, dispatch-effective offers, case unit mapping and station review. The [report manifest](../../reports/congestion_drivers/manifest.json) also covers the older studies’ compiled inputs, source code and report assets. A clean clone can display the checked-in report and read the CSVs. Full regeneration needs the local archives listed in the manifests and [upstream project map](../../README.md).

For an audit, compare the state counts and cash shares within each direction, check that hourly dollars sum to quarterly dollars, and reconcile the cap and clipped components to the base spread. Inspect the April–June 2024 Victoria-to-NSW hedge row for an example of over-hedging. For visual review, open the HTML locally, hover a bar, drag a zoom box, reset the axes and toggle a legend entry. The toolbar is available on touch screens.

## Next decision and evidence needed

The publication checks on 8 December 2026 reconciled 24 state rows, 144 clock-hour rows, 114 direction-quarter rows and 180 held-out cash offsets. The manifest verifier checked 210 hashes and both offline pages. All 26 charts rendered without network access at desktop and mobile widths. Hover or tap, zoom, reset and legend toggling were exercised on the hedge comparison, and the six new exhibits were visually inspected. The repository suite passed 337 tests with 12 existing numerical warnings. The prose checks passed on the report, guide, valuation note and handoff.

1. Freeze an auction-origin dataset for the two NSW import directions. Preserve issue and receipt time for fuel assumptions, regional forwards, cap quotes, pre-existing offers, PASA availability and planned topology. Record the delivered fuel basis, heat rate and procurement exposure behind each affected supply block.
2. Estimate joint midday, evening and remaining-hour state frequencies using only earlier issues. Add the fuel and available offer-stack information in stages. Condition signed transfer and cash on those same regional states. Carry explicit local, cross-regional and short-scarcity portfolio cover as sensitivities where holdings are private.
3. Settle all legs on the same sampled weeks. Apply delivery-specific allocation and unit proportions. Record premiums, executable bid and offer, lot rounding, costs and collateral assumptions before assessing net trade outcomes.
4. Compare point errors, range coverage and stress losses on identical issue dates against seasonal history and the prior tranche. Check results by delivery quarter and by settlement regime. The present evidence supports testing different hedge sizes by corridor. It leaves live forward values, private portfolio positions and the effectiveness of post-loop hedge sizes unresolved.
