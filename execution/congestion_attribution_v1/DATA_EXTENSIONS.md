# What more data would add to the congestion attribution study

The v1 study explains interregional residue from history, using data that is free and public: AEMO dispatch, price-setter and settlement records, daily gas hub prices, quarterly LGC prices and a dated unit registry. Several of its weakest results trace to a missing dataset rather than to the method. This document lists the datasets that would make the largest difference. For each one it covers:

- what the data is and where to get it;
- what new analysis it allows;
- which section and exhibit it would improve in the [original numbered report](https://github.com/wingfundie/cross_regional_forecast/blob/2da258a041e948fb1e2bb13b8acfb77342ebcf72/reports/congestion_attribution_v1/report.md);
- how to add it to the pipeline.

The study's end use sets the order: valuing and trading interregional cap-cap spreads, swap spreads and SRA units, with the cap-cap leg stripping the part of the value above A$300/MWh.

**Edition note.** Exhibit numbers below identify that original edition. In the [revised report](../../reports/congestion_attribution_v1/report.html), start with the settlement and cash-timing chapters for the old exhibits 1–8, the regional stack, costs and setters for 9–17, flow and regional states for 18–22, portfolios for 23–26, the quarter and hedge for 27–31, and Basslink and the loop for 32–33.

## Priorities at a glance

| Rank | Data | Access | What it fixes | Report areas |
| ---: | --- | --- | --- | --- |
| 1 | ASX futures: regional base and A$300 cap quarterly contracts, daily settlement prices and open interest | Paid (ASX end-of-day data or a broker) | No market prices, so no trade can be marked | Exhibits 2, 6, 27 to 31; new chapter |
| 2 | Generator offers (BIDPEROFFER, BIDDAYOFFER) | Free, large | Assumed fuel costs; batteries and hydro have no price in the stack | Exhibits 9 to 17, 23 to 26 |
| 3 | Issue-time forecasts: MT PASA, ESOO, ST PASA and predispatch vintages | Free, partly held | Values are conditional on knowing the realised state | Exhibits 20 to 22, 27 to 29; new chapter |
| 4 | Longer history before October 2021 | Free | 19 quarters, and some findings rest on two of them | Exhibits 4 to 7, 20 to 22, 27 |
| 5 | Constraint equations and outage plans for 2021 to 2024 | Free | Constraint co-ownership covers only September 2024 to August 2026 | Exhibits 18, 19, 25, 26 |
| 6 | Storage state: battery state of charge, hydro storage levels | Partly free | Batteries and hydro set most evening prices, and their opportunity cost is unknown | Exhibits 10, 11, 16, 17 |
| 7 | SRA auction bids, already held locally | Free, unused | Realised ÷ clearing is measured, but market-implied state values are not | Exhibit 2; new section |
| 8 | Portfolio hedge disclosures and contract-market reports | Public but scattered | Hedge cover is assumed at three fixed levels | Exhibits 23 to 26 |
| 9 | Retail and large-customer load by retailer | Partly public | Retail load uses one 0.45 mass-market factor | Exhibits 23, 24, 26 |
| 10 | Delivered fuel costs and gas transport | Public but scattered | Coal is fixed per region, and gas is one hub price × 10 GJ/MWh | Exhibits 12 to 14, 16, 17 |
| 11 | Weather actuals and forecasts back to 2021 | Free | The drivers panel starts in September 2023 | Exhibits 20 to 22 |
| 12 | FCAS prices and enablement | Free | Battery price-setting through FCAS is disclosed but not explained | Exhibits 10, 11 |
| 13 | A settled EnergyConnect loop quarter | Arrives with time | The loop period is descriptive only | Exhibits 32, 33 |

The first three change what the report can claim. Ranks 4 to 6 make the existing claims stronger. The rest refine single chapters.

## 1. ASX futures and cap prices

**What it is.** Daily settlement prices, volumes and open interest for the quarterly base-load futures and the A$300 cap futures in NSW, Queensland, Victoria and South Australia, from 2019 onward. ASX sells end-of-day history. Some brokers provide daily marks. The AER publishes charts of futures prices, but these do not replace a daily series.

**What it would do.**
- **Mark both legs of the trade.** Today the report values the clipped spread and the cap-cap spread from realised prices only. With futures, the destination-minus-origin base spread and the destination-minus-origin cap price give the market's price for both legs at each trade date. Compare those with the study's state values to find when the market priced the cap-cap leg above or below history.
- **Implied state frequencies.** A cap price is roughly the expected cap payout plus a premium. Divide a quarter's cap price by the average payout per cap-band interval in comparable quarters, and you get the cap-band frequency the market implies. Set that against the historical frequencies in Exhibit 20.
- **SRA relative value.** Exhibit 2 shows that realised payout divided by clearing price ran from 1.04 to 1.77. With futures you can split each auction price into an energy part and a cap part, using the futures-implied clipped and cap-cap spreads and the historical cash per MW of spread for that direction. You then see which part the auction under-priced.
- **Risk premium.** Settled cap payouts against the cap futures price at each horizon measure the premium in each region. That premium is what a hedger pays to strip the cap leg, so it belongs in the Exhibit 30 hedge.

**Report areas.**
- **Exhibit 2** gains a column for the futures-implied value.
- **Exhibits 6 and 28** gain the market price beside the historical clipped and cap-cap spreads.
- **Exhibits 27 to 31** can show the shifted-view quarter value against the market price at the trade date. That makes the quarter view a trade signal rather than a sensitivity.
- **A new chapter**, "What the market priced", covers implied frequencies and premia by region and horizon.

**How to add it.**
1. Add a `futures` stage that loads the purchased files into `data/congestion_attribution_v1/futures/` with contract, trade date, price, volume, open interest and the file hash.
2. Add `futures_daily.csv`, quarterly and regional, to the evidence folder if the licence allows. Otherwise commit only derived spreads and premia.
3. In the analysis stage, join each delivery quarter's state values to the futures curve at fixed horizons (for example 90, 180 and 365 days before delivery).
4. Record the licence terms in `DATA_INVENTORY.md`, because paid data may not be redistributable in the release zips.

## 2. Generator offer data

**What it is.** Each unit's ten price bands per trading day and its band volumes and maximum availability per dispatch interval. Source: the AEMO MMSDM BIDDAYOFFER and BIDPEROFFER tables. [`BID_DATA_PLAN.md`](BID_DATA_PLAN.md) sets out the sizes, the 5 GB storage approach and a decision gate before the backfill.

**What it would do.**
- **Replace assumed costs with offered prices.** The fixed coal costs (A$80, A$70 and A$50/MWh) and the gas proxy become the price at which each unit actually offered its bulk capacity, by day and block.
- **Price batteries and hydro.** The stack has no battery tier and prices hydro with a gas-linked rule. Offers show where those units actually sit. This targets the weakest result in the report: evening setter agreement of 20% to 31% on the mainland (Exhibits 16 and 17).
- **Measure offer depth below A$300.** Offered MW below A$300 against residual demand is a direct measure of how close a region is to the cap band. It is better than availability, which includes capacity offered above A$300.
- **Revealed hedge cover from offers.** A portfolio that offers most of its capacity near the price floor is likely hedged. Comparing that with its retail load gives a better cover estimate than output in cheap hours (Exhibit 24).
- **Rebidding around binding constraints.** For the constraint families in Exhibit 25, test whether the portfolios on each side of the equation rebid before the constraint binds.

**Report areas.**
- Exhibit 13 (offer costs).
- Exhibits 16 and 17 (assumed against observed setter).
- Exhibits 9 to 11 (the stack as observed), which gain offer curves by region and block.
- Exhibits 23 to 26 (portfolios), which gain revealed cover from offers.

**How to add it.** Follow `BID_DATA_PLAN.md`. Phase 1 uses the compact files from August 2024 and costs about 3.5 GB of downloads. The analysis keeps the assumption-based columns next to the offer-based ones, so the report can show how much each conclusion moved.

## 3. Forecasts issued before delivery

**What it is.** Vintages of AEMO forecasts as they stood on past dates:
- MT PASA unit availability, published weekly up to three years ahead;
- the annual ESOO reliability outlook;
- ST PASA and predispatch, for days ahead.

The repository holds MT PASA unit availability for August 2025 to June 2026 under `data/forecast_experiments/qni_vni_fundamentals_v3/sources/mtpasa/`. Older vintages are in the NEMWEB archive.

**What it would do.**
- **Turn state values into a forward valuation.** The report values each joint state on realised conditions. The HANDOFF lists this as an open decision. With issue-time forecasts, estimate each quarter's state frequencies from what was known at the trade date: forecast availability by fuel, forecast demand and the planned outages that were already booked. The quarter view in Exhibit 27 then uses forecast frequencies, not a hand-set +50%.
- **Score that forecast.** Compare forecast state frequencies with realised ones, quarter by quarter, and against simply using the seasonal history. A forecast that does not beat history should not drive a trade.

**Report areas.**
- Exhibits 20 to 22 gain a forecast-frequency column.
- Exhibits 27 to 29 replace the illustrative view with dated forecasts.
- A new chapter, "Could the state have been forecast?", covers frequency errors by horizon and direction.

**How to add it.**
1. Add an `outlook` stage that stores each MT PASA run with its publication time.
2. Aggregate each run to region, fuel and week.
3. Map those aggregates to the study's state classes with the same merit-order rules.
4. Keep issue time and delivery time in separate columns. Follow the project rule against mixing vintages within one row.

## 4. Longer history

**What it is.** The same AEMO dispatch, price, interconnector and settlement tables for 2017 to September 2021. Settlement residue units and unit proportions exist from 2017 (`nemic.congestion.quarter.unit_terms` already handles dates back to 2017Q4).

**What it would do.**
- **More cap-band events.** The study has 19 quarters. The audit showed that the QLDNSW April to June result in Exhibit 27 rests mainly on 2024Q2 and 2025Q2. Adding 2017 to 2021 roughly doubles the number of each season's quarters.
- **Different grid states.** The extra years include periods with more coal, fewer batteries and different gas conditions. They test whether the state values in Exhibit 20 hold across grids. Keep the eras separate rather than pooling them.

**Report areas.**
- Exhibits 4 to 7 (bands by quarter).
- Exhibits 20 to 22 (state values gain day counts).
- Exhibit 27 (dispersion across more quarters).
- Exhibit 31 (more quarterly points for the cap-cap relationship).

**How to add it.** Extend `common.MONTHS` and the window constants behind a flag. Rerun the dispatch and setters stages: NEMDE NemPriceSetter files exist for these years. Then extend the valuation v2 price, interconnector and settlement panels. Budget about 6 GB of streamed DISPATCHLOAD downloads, 0.5 GB of setter files and under 100 MB of kept aggregates.

## 5. Constraint equations and outage plans before September 2024

**What it is.** Constraint results, equation definitions and unit coefficients (MMSDM DISPATCHCONSTRAINT, GENCONDATA, SPDCONNECTIONPOINTCONSTRAINT), and network outage bookings with their revision history, for 2021 to August 2024. The constraint studies under `data/constraint_*_2y/` start in September 2024.

**What it would do.**
- **Constraint co-ownership for the full window.** Exhibit 25 covers the last two years only. With the earlier years it can show who sat on both sides of each binding family through 2022.
- **Explain counter-natural flow.** Exhibits 18 and 19 count day-blocks where flow ran against the cost ranking. Joining those days to the binding constraints and the outages in force shows how many are network-driven and how many are offer-driven.
- **Outage plans as an issue-time input.** Outages booked before the trade date feed the forecast frequencies in item 3.

**Report areas.**
- Exhibits 18 and 19 (counter-natural days split by cause).
- Exhibit 25 (full-window co-ownership).
- Exhibit 26 (positions against binding families).

**How to add it.** Reuse `nemic.constraint_longitudinal` with configs for the earlier window. Then point `portfolios.py` at the new month folders. The co-ownership code already reads `constraint_features_5min.parquet` and `unit_sensitivities.parquet` by month.

## 6. Battery state of charge and hydro storage

**What it is.**
- **Battery stored energy.** AEMO added energy-storage fields to dispatch data with the integrated storage rule change in June 2024. Check the exact DISPATCHLOAD columns before building.
- **Hydro storage levels.** Hydro Tasmania publishes weekly storage levels. Snowy Hydro's levels are not published in a usable series.

**What it would do.**
- **Battery opportunity cost.** Batteries set about half of mainland price-setter weight by 2026Q2 (Exhibit 11). A battery's offer reflects the price it expects later that day. State of charge going into the evening shows how much it can discharge and how high it will bid.
- **Hydro water value.** The stack prices hydro at 0.9 × gas in the evening. Exhibit 17 shows NEMDE naming a hydro unit when the stack expects gas. Storage levels let the hydro cost rise when storage is low.

**Report areas.**
- Exhibits 10 and 11 (who sets price).
- Exhibits 16 and 17 (assumed against observed).
- Exhibit 32 (Basslink, where Tasmanian storage drives export).

**How to add it.**
1. Add the storage columns to the dispatch stage's kept columns for months from June 2024.
2. Add a small `storage` context series for Hydro Tasmania, with source URLs per row.
3. In `stack.py`, give batteries a tier priced at a recent evening price percentile, scaled by state of charge. Make hydro cost a function of storage.

## 7. SRA auction bids already in the repository

**What it is.** The public bid records for each SRA auction tranche, with bidder identities removed. They sit in `data/valuation_v2/tables/RESIDUE_PRICE_FUNDS_BID/` (42 files) and this study did not use them.

**What it would do.**
- **Market-implied state values without futures.** Each tranche's bid curve shows what participants paid for units in each direction and quarter. Comparing clearing prices across directions within one auction gives the market's relative value of each import route. Set that against the study's state values.
- **Depth and crowding.** The spread between the highest and clearing bids, and the number of bids, show how contested each direction was. A thin auction may explain part of the realised ÷ clearing gap in Exhibit 2.

**Report areas.**
- Exhibit 2 (realised ÷ clearing) gains bid depth.
- A new section on what the auction implied about each route.

**How to add it.** Read the parquet files in the analysis stage, aggregate to tranche × direction (clearing price, bid count, MW-weighted bid percentiles), and join them to the quarterly unit cash.

## 8. Portfolio hedge disclosures and contract-market data

**What it is.**
- Statements in company results and annual reports, for example a gentailer's "contracted position" or hedge ratio for a year.
- AER wholesale market and contract-market reports.
- Any state-owned generator disclosures of contract cover.

None of these is a clean series. Expect manual transcription with a source per value.

**What it would do.** Replace the three fixed hedge cases (60/60, 85/75, 100/100) with dated, portfolio-specific cover where a disclosure exists. Even a yearly cover figure for AGL, Origin and EnergyAustralia would test whether the short-position result in Exhibit 26 survives realistic cover.

**Report areas.**
- Exhibit 23 (net positions).
- Exhibit 26 (positions against cap-band residue).
- The assumptions table in Limitations.

**How to add it.** Add a `hedge_disclosures.csv` context file with portfolio, period, measure, value, source URL and a note. Make `portfolios.py` use it where present and fall back to the hedge cases elsewhere.

## 9. Retail and large-customer load

**What it is.** Retailer load by region. Small-customer counts are public (AER Schedule 2, ESC). Energy volumes by retailer appear in some annual reports. Large commercial and industrial load is mostly private.

**What it would do.** The report estimates retail load as small-customer share × regional demand × 0.45. Better volumes would firm up the net positions and the revealed-cover ratios, which depend directly on this denominator.

**Report areas.** Exhibits 23, 24 and 26.

**How to add it.** Extend `retail_shares.csv` with a volume column where a source exists, and keep the share-based estimate where it does not. State the basis per row.

## 10. Delivered fuel costs and gas transport

**What it is.**
- **Coal:** station coal costs from company disclosures, NSW and Queensland coal price cap compliance material for 2023 and 2024, and published analyst estimates.
- **Gas:** Wallumbilla supply hub prices, pipeline tariffs and flows from the Gas Bulletin Board, and ACCC gas inquiry reports on contract prices.

**What it would do.**
- **Time-varying coal costs.** Coal costs could vary by station and over time instead of three fixed regional numbers. This matters most for 2022 and the cap period, where the report uses a single stress case.
- **Plant gas costs.** Gas transport from Queensland to the southern hubs and contract prices separate a plant's cost from the hub price. This tests the untested claim about whether gas basis changes flow direction (Fuel and certificate costs section).

**Report areas.**
- Exhibits 12 to 14 (cost inputs).
- Exhibits 16 and 17 (the stack with better costs).
- Exhibits 18 and 19 (whether cost-driven natural flow holds).

**How to add it.** Extend the `context` stage with one CSV per series, each row with a source. Make `stack.add_costs` read station-level coal where available.

## 11. Weather back to 2021

**What it is.** Bureau of Meteorology station temperatures and wind for capital cities and major renewable regions, plus archived forecasts if available. The drivers panel in this repository starts in September 2023.

**What it would do.** Weather explains joint scarcity: a heatwave across NSW and Queensland lifts both caps together. That is the first residual risk of the cap-cap hedge (Exhibit 30). Weather back to 2021 lets the state classes include a joint-heat flag and shows how often joint scarcity follows joint heat.

**Report areas.**
- Exhibits 20 to 22 (state classes with a weather dimension).
- Exhibit 30 (joint scarcity explained).

**How to add it.** Reuse `nemic/weather.py` for the earlier years and join daily maximum temperature by region to the region-block panel.

## 12. FCAS prices and enablement

**What it is.** Five-minute FCAS prices and unit enablement from MMSDM DISPATCHPRICE and DISPATCHLOAD (already in the archives this study streamed, but not kept).

**What it would do.** The audit found that about 30% of NEMDE setter records come through FCAS co-optimisation, and that these supply part of the battery share (Finding 2 now reports both conventions). FCAS prices and battery enablement show when a battery sets the energy price because of its reserve commitment, not its energy offer.

**Report areas.** Exhibits 10 and 11, and the price-setter convention note.

**How to add it.** Keep the FCAS enablement columns in the dispatch stage, and add the FCAS price columns to the price panel. Both are small at hourly grain.

## 13. A settled EnergyConnect loop quarter

**What it is.** Settlement residue for a full quarter under the loop rule, after EnergyConnect's later commissioning stages. The study window ends in June 2026, and the October and November 2026 data cover commissioning only.

**What it would do.** Give the loop its own state classes and residue bands, as the HANDOFF lists. Test how much VICNSW and VICSA residue moves to the new NSW–SA directions in each state.

**Report areas.**
- Exhibits 32 and 33.
- A new loop chapter in v2 of the report.

**How to add it.** Add the new directions to `common.DIRECTIONS` with their settlement-regime dates. Then rerun the bands stage over the new quarter.

## How any new dataset should enter the pipeline

Every addition follows the same pattern, so the report stays reproducible.

1. Add a stage module in `nemic/attribution/` with `main(argv)`, and register it in `__main__.py`.
2. Write the output contract into `SPEC.md`: path, columns, grain and source.
3. Stream raw files and delete them after aggregation. Check `common.reserve` against the 5 GB cap. Record URL, bytes, SHA-256 and retrieval time per file.
4. Keep the old assumption-based columns beside the new data-based ones. The report should show what each new dataset changed.
5. Rerun `python -m nemic.attribution analysis`, `report` and `verify`.
6. Run `python -m nemic.attribution package` to refresh the release zips and the three inventory files. Add the dataset's description to the `DATASETS` list in `package.py` first.
7. Log each acceptance in `decisions.tsv`.
