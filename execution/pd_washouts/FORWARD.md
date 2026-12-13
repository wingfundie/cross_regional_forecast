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

Open the [14 December 2026 briefing](../../reports/pd_washouts/20261214_forward/index.html) locally in a modern browser. Choose the region, a historical date, a measure and the delivery end. Select a point on the graph or a date cell to see the published prices and both MW tests. Daily totals follow a single historical date. The synthetic median is available as an interval comparison only.

**Generators** shows the net changes by bidding participant and the opposing unit changes. Select a DUID for both ten-band ladders, version times and any rebid reason. **Offer curves** shows each unit's contribution at different prices. Historical STPASA availability comes from the 23:00 NEM file two days before the reference date. A mismatch does not establish an outage or strategic intent.

**Historical checks** compares the same lead on each date, charts all six native intervals and lets you jump directly to a sign reversal. Only the sixth interval enters the forward replay. For the historical screen, cap the matched offer by solution availability, initial output and ramp-up. Deduct raise regulation and reserve the largest raise contingency service from capacity. PD has 30 minutes to ramp and dispatch has five. The difference includes initial conditions. Battery offers use verified generation and load versions separately, subject to availability. No stored-energy trajectory has been solved.

**Forecast skill** compares raw PD, prior actual outcomes at the same delivery, A and B under each endpoint rule, and six P5 prices on a matched subset. Each eligible reference date has one vote. Test the common-grid, edge, spike and state-matched selections separately. Repeated issues for the same half-hour are correlated. The 12 December check uses file issue times as publication proxies. It cannot establish live reliability or support a region-day confidence interval.

Build the monitor first. The following commands collect the small historical P5 and STPASA checks, generate the report and exercise its downloads in offline Chromium. The supplement command uses NEMWEB current listings and only needs to run when the corresponding local archives are absent. All analysis uses the snapshot plus its local source archives. Run verification with Python Playwright and Chromium installed.

```powershell
python -m pd_washouts.forward.checks
python -m scripts.pd_forward_brief
python -m scripts.verify_pd_brief reports/pd_washouts/20261214_forward
```

Use `--snapshot <saved-folder>` and `--out <directory>` to rebuild a specific issue. The generator checks both regions, all 48 periods, each latest historical MW contribution and price endpoint against the snapshot. The HTML includes interactive CSV exports, even when opened offline. The manifest records sources, hashes, coverage and the exact rebuild command. The writer checks the combined logical size of `data/pd_forward`, `local_exports/pd_forward` and `reports/pd_washouts` against 2,000,000,000 bytes. If a new file will not fit, the monitor retains the last complete snapshot. Existing snapshots are preserved.

The [historical unit mapping](../../pd_washouts/forward/reference_units.csv) freezes the six fields used from `pd_washouts.stages.registry()`. It covers 159 historical units. Check the mapping before extending the study to a new fleet or ownership period. The source SHA-256 digests were `fa72605a0aab137475ef183a2b02160c850619a3d74d498ad446031404454c82` for `rebid_mistress/reports/downloads/inventory.csv` and `a315877c1fc4178440d712e336e463abdd2257be5b23fb345c7cbef8c554a7da` for `reports/congestion_attribution_v1/evidence/unit_registry.csv`.

## Reading a delivery

1. Compare raw PD against the individual shifts and the median at the top of Outlook. The charts below summarise cap exposure, average price and the count above $300. Select a delivery row in the median table to see which historical shifts crossed the strike. After the day begins, the latest issue covers the remaining half-hours only. Select an opening issue to see the complete day.
2. On Run evolution, select the delivery and change the heatmap from price to MW. The table gives the two tests around the crossing. The heatmap shows the first tested MW below $300. A strict washout needs a price below $300. An asterisk flags a curve reversal. The cap history uses the same deliveries for every vintage. The price bridge holds the opening shift fixed and separates the base change, change in response to that shift and effect of updating remaining MW.
3. On Historical stacks, choose each reference day, filter by technology or portfolio and click a generator to compare its ten price bands. The portfolio name is historical. Only participant-matched offers reconciled against bid movement enter A or B. Excluded units and unverified battery offers are not zero-volume observations.
4. On Interconnectors, compare local and spillover effects at the same shock. On Playground add signed generator and battery MW to a chosen profile or start from zero. Set the first and last interval ends in trading-day order. Values are adjustments to the selected profile and do not change the historical evidence.
5. Choose a historical day in Trading day and open Validation. Three reference days replay their own movements in hindsight. The 12 December holdout uses 9 and 10 December until all required 11 December files were issued, then all three. File creation times approximate publication. No historical receipt log was available. Late target backfills are separated from forward scoring. A day with no settled observations has no validation score.

## Interpretation

Both cases compare the same generator’s offer effective in a historic PD run with its validated offer in the **sixth** dispatch interval. The day begins with the interval ending 04:30 and finishes with the next 04:00. Native sequence time determines the matched issue slot relative to the trading day. Every historical slot is compared against the same half-hour on the target day. The first complete next-day profile supplies the frozen comparison. The live desk labels the synthetic median separately. It takes the median of regional MW before evaluation and uses the midpoint if only two reference dates are eligible. The offline scorecard keeps the dates separate. Each case stands alone.

- A is the existing lower bound on volume redistributed from strictly above to strictly below $300, accounting for additions and removals in the ladder.
- B is the signed change in offered generation strictly below $300, capped by each offer’s maximum available MW. A reduction in cheap supply can raise the adjusted price.
- Battery clears are shown as signed MW separately. They are outcomes. The live desk supports a manual battery overlay. The offline briefing also tests changes in verified bidirectional offers separately.

[AEMO's sensitivity definitions](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4) describe demand shocks. Treat each extra cheap MW as a local demand reduction for this approximation. Positive supply shifts of 100, 200 and 500 MW use QLD scenarios 30, 32 and 34 or NSW scenarios 2, 4 and 6. Tightening uses demand increases of 100, 200, 500 and 1,000 MW. The [base](https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/) and [sensitivity files](https://nemweb.com.au/Reports/CURRENT/Predispatch_Sensitivities/) must agree on sequence, run number and delivery, with intervention zero. Each scenario includes both regional prices and all four flows. The last complete pair stays visible when a file is late.

The replay shows adjacent published points including base. Single-value summaries use the endpoint closer to zero. The true intermediate response can be discontinuous. Edge results stop at the last published point. The stress view separately continues the 200–500 MW segment out to 1,000 MW of relief, with December study bounds of −$1,000 and $23,200. Recheck these limits and the scenario map before using a different market rules period. Beyond the stress extent the excess is unpriced. A price cliff makes the separate extrapolation uncertain.

For joint shocks, sum changes relative to the same base and suppress out-of-range prices. A second comparison uses the larger same-direction response for the displayed price and carries that scenario’s flows. Opposing effects give a range. These comparisons cannot reproduce constraint interactions. The four published multi-region cases change additional regions. Import response is already in scenario prices. Never add this MW again. The reported flows and dispatch limits do not measure secure physical transfer capacity.

**Quarterly cap payout contributed by the selected day, in $/MWh.** Under the [ASX quarterly $300 base-load cap specification](https://www.asx.com.au/content/dam/asx/markets/trade-our-derivatives-market/derivatives-market-overview/energy-derivatives/australian-electricity-fact-sheet.pdf#page=12), divide each five-minute positive excess above $300 by all five-minute prices in the calendar quarter. Sum those contributions over the selected periods. For PD, use the same price in all six slots. Historical dispatch and P5 use six individual prices. A missing price makes the realised block unavailable.

Q4 2026 contains 92 days and 26,496 intervals. A five-minute interval at $23,200 contributes $0.8643/MWh. If all six prices stay there, the half-hour contributes $5.1857/MWh. The offline report also shows a separate desk estimate with each full spike assigned $0.88. It scales smaller spikes in proportion to their positive excess over $300.

Partial runs keep the full denominator. Run comparisons use common delivery periods. Every issue replaces the earlier forecast for those same deliveries. The running chart starts at zero for the trading day. On the final trading date of a calendar quarter, only periods ending through midnight count towards that quarter. Exports specify the quarter and calculation basis. Cap MAE compares each half-hour's contribution in $/MWh. Cap figures exclude premiums and costs. Recall and precision use original PD prices strictly above $300 and require all six realised prices strictly below $300 for a complete washout. Repeated run and delivery pairs are correlated. Three reference days provide scenario comparisons, not calibrated probabilities or trading returns.

## Reproduce and verify

Run `python -m pytest -q` and `python -m unittest discover -s tests -p 'test_washout*.py'`. The local archive check reconciles all 37 first-run spike rows for 9–11 December to the original [fixed study](RUN.md). Inspect the manifest and Sources panel for missing runs, hashes, issue times and receipts. Raw archives and parsed data are in `data/pd_forward`. A single writer owns publication. The offline option reuses those archives without contacting NEMWEB.
