# Forward PD washout monitor

This local scenario tool asks how tomorrow’s published PD might change if generators repeated their remaining offer movements on three particular days. It uses no forecasts of demand, weather, renewables or availability. Changes in the published PD curve can already reflect all of those factors.

## Open and refresh

Run `start_pd_washout_monitor.cmd` from the project root or use the commands below. Python 3.11+, the Dash and Plotly packages in the project requirements, and Node.js 22 are sufficient. The same JavaScript scenario engine runs in Node and in the browser. No npm packages are required.

```powershell
python -m pd_washouts.forward --open
python -m pd_washouts.forward --build --day 2026-12-14 --refs 2026-12-09 2026-12-10 2026-12-11
python -m pd_washouts.forward --build --day 2026-12-14 --offline
```

Open [the local desk](http://127.0.0.1:8066). It checks for new files every two minutes while the browser is open. The launcher window hosts the process. Close it to stop. **Follow tomorrow** uses trading days opening at 04:00 UTC+10. Before a new full next-day run appears the monitor can continue showing the current study. Check the displayed day, issue, receipt and pending count. Untick Follow tomorrow to pin a day. Change the three stack dates and press **Refresh now**. Allow several minutes to reconstruct uncached stacks. Keep dates within available NEMWEB current listings or the local cache. The reference days remain fixed unless edited.

Save offline downloads a self-contained HTML with all tabs and evidence. Open it in a current Chromium browser. The CSV button in the upper bar saves the latest pair with both methods, three repeats and medians, dynamic and frozen. Export CSV inside the report uses the selected tab. `local_exports/pd_forward/<day>/latest.json` points to the saved folder with the Markdown report, offline HTML, run summaries, profiles, validation ledger, scores and manifest. All downloads and caches stay local.

## Offline briefing

Open the [14 December 2026 briefing](../../reports/pd_washouts/20261214_forward/index.html) locally. On GitHub, download the raw HTML first. It works offline with no server. Both the briefing and Outlook open on the half-hour comparison. Each dated column uses the individual day's observed change in offers at the matching lead. Prices come from the selected target run. The last column uses the median MW for that specific period and case.

Use **Jump to end** to start at any half-hour. The table initially opens at peak raw PD. Use **Measure** to isolate repricing (A) or available supply (B). **Show** can limit rows to PD above $300 or any crossing in either direction. Price changes are adjusted PD minus raw PD. Click a cell for its full generator list, opposing moves, sensitivity brackets and four interconnector flows. Where a shift extends past the grid the cell shows the actual shift and indicates the priced edge.

**Period CSV** exports the full comparison including signed price changes, MW used, excess MW, sensitivity points and contributor names. **Generator CSV** gives a row for each non-zero contribution. Downloads cover all measures and periods, across both regions in the briefing or the selected region in the dashboard. Select a specific reference date or the median when aggregating the files. The lower interval explorer and its downloads focus on the median cases.

After building the monitor, use `python -m scripts.pd_forward_brief` to generate a briefing from the latest complete day-ahead snapshot. The command requires all 48 half-hours and three complete reference profiles. It verifies input hashes, MW contributions and cap rates before writing HTML, Markdown and a manifest under `reports/pd_washouts/YYYYMMDD_forward`. Use `--snapshot <saved-folder>` for a particular vintage and `--out <directory>` to keep a separate copy. The report is fixed at the displayed issue. Use the local monitor for subsequent runs.

Each case selects the median regional shift independently for each delivery. Contributions come from the historical day that supplied that total. Tied days share equal weight. A unit's MW describe a historical offer change, without predicting its future action or assigning it a share of the price movement.

The [historical unit mapping](../../pd_washouts/forward/reference_units.csv) freezes the six fields used from `pd_washouts.stages.registry()`. It covers 159 historical units. Check the mapping before extending the study to a new fleet or ownership period. The source SHA-256 digests were `fa72605a0aab137475ef183a2b02160c850619a3d74d498ad446031404454c82` for `rebid_mistress/reports/downloads/inventory.csv` and `a315877c1fc4178440d712e336e463abdd2257be5b23fb345c7cbef8c554a7da` for `reports/congestion_attribution_v1/evidence/unit_registry.csv`.

## Reading a delivery

1. Compare raw PD against the individual shifts and the median at the top of Outlook. The charts below summarise cap exposure, average price and the count above $300. Select a delivery row in the median table to see which historical shifts crossed the strike. After the day begins, the latest issue covers the remaining half-hours only. Select an opening issue to see the complete day.
2. On Run evolution, select the delivery and change the heatmap from price to MW. The crossing is linearly estimated. A strict washout needs a price below $300. An asterisk flags a curve reversal. The cap history uses the same deliveries for every vintage. The price bridge holds the opening shift fixed and separates the base change, change in response to that shift and effect of updating remaining MW.
3. On Historical stacks, choose each reference day, filter by technology or portfolio and click a generator to compare its ten price bands. The portfolio name is historical. Only participant-matched offers reconciled against bid movement enter A or B. Excluded units and unverified battery offers are not zero-volume observations.
4. On Interconnectors, compare local and spillover effects at the same shock. On Playground add signed generator and battery MW to a chosen profile or start from zero. Set the first and last interval ends in trading-day order. Values are adjustments to the selected profile and do not change the historical evidence.
5. Choose a historical day in Trading day and open Validation. Three reference days replay their own movements in hindsight. The 12 December holdout uses 9 and 10 December until all required 11 December files were issued, then all three. File creation times approximate publication. No historical receipt log was available. Late target backfills are separated from forward scoring. A day with no settled observations has no validation score.

## Interpretation

Both cases compare the same generator’s offer effective in a historic PD run with its validated offer in the **sixth** dispatch interval. The day begins with the interval ending 04:30 and finishes with the next 04:00. Native sequence time determines the matched issue slot relative to the trading day. Every historical slot is compared against the same half-hour on the target day. The first complete next-day profile supplies the frozen comparison. The monitor takes the median of regional MW **before** evaluating prices. Two eligible days use the midpoint on the early holdout. Each case stands alone.

- A is the existing lower bound on volume redistributed from strictly above to strictly below $300, accounting for additions and removals in the ladder.
- B is the signed change in offered generation strictly below $300, capped by each offer’s maximum available MW. A reduction in cheap supply can raise the adjusted price.
- Battery clears are shown as signed MW separately. They are outcomes. Only the manual battery overlay changes the scenario.

[AEMO's sensitivity definitions](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4) describe demand shocks. Treat each extra cheap MW as a local demand reduction for this approximation. Positive supply shifts of 100, 200 and 500 MW use QLD scenarios 30, 32 and 34 or NSW scenarios 2, 4 and 6. Tightening uses demand increases of 100, 200, 500 and 1,000 MW. The [base](https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/) and [sensitivity files](https://nemweb.com.au/Reports/CURRENT/Predispatch_Sensitivities/) must agree on sequence, run number and delivery, with intervention zero. Each scenario includes both regional prices and all four flows. The last complete pair stays visible when a file is late.

Interpolation uses the adjacent points including base. Edge results stop at the last published point. The stress view separately continues the 200–500 MW segment out to 1,000 MW of relief, with December study bounds of −$1,000 and $23,200. Recheck these limits and the scenario map before using a different market rules period. Beyond the stress extent the excess is unpriced. Rapid price changes between points can make linear interpolation or extrapolation inaccurate.

For joint shocks, sum changes relative to the same base and suppress out-of-range prices. A second comparison uses the larger same-direction response for the displayed price and carries that scenario’s flows. Opposing effects give a range. These comparisons cannot reproduce constraint interactions. The four published multi-region cases change additional regions. Import response is already in scenario prices. Never add this MW again. The reported flows and dispatch limits do not measure secure physical transfer capacity.

All cap values use **$/MWh**. For each forecast interval take `max(price - 300, 0)`. For realised dispatch apply the strike independently to each five-minute price, then average all six results. Incomplete blocks have no realised cap. The full day averages all 48 half-hour rates, including zeroes. Partial runs use the covered intervals. Across runs the comparison chart uses only the same remaining deliveries. Cap MAE also uses $/MWh.

New monitor CSVs identify the unit in `cap_unit` or the column name. The briefing generator converts earlier cash-based snapshots using their covered hours. Cap figures exclude premiums and costs. Recall and precision use original PD prices strictly above $300 and require all six realised prices strictly below $300 for a complete washout. Repeated run and delivery pairs are correlated. Three reference days provide scenario comparisons, not calibrated probabilities or trading returns.

## Reproduce and verify

Run `python -m pytest -q` and `python -m unittest discover -s tests -p 'test_washout*.py'`. The local archive check reconciles all 37 first-run spike rows for 9–11 December to the original [fixed study](RUN.md). Inspect the manifest and Sources panel for missing runs, hashes, issue times and receipts. Raw archives and parsed data are in `data/pd_forward`. A single writer owns publication. The offline option reuses those archives without contacting NEMWEB.
