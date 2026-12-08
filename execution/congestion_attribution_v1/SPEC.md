# Congestion attribution v1: study specification

## Goal

The user wants to understand, from history, which regional macro drivers explain interregional flow, price separation and settlement residue. The drivers are regional coal and gas costs, the regional generation stack, and gentailer portfolio positions and hedging. The end use is trading interregional cap-cap spreads, swap spreads and SRA units, using the cap-cap spread to strip capacity risk (prices above A$300/MWh) out of swap spreads and SRAs. This stage is historical research using comparable days. It fits no forecasting model and uses no futures prices.

## Settled decisions

- Window: five-minute intervals ending 2021-10-01 00:05 to 2026-07-01 00:00, fixed NEM time (UTC+10). Assign an interval to its hour, day and quarter using interval end minus five minutes. The 2022 crisis is shown separately. The loop and EnergyConnect period from October 2026 gets a separate descriptive chapter.
- Directions: VICNSW, NSWVIC, QLDNSW, NSWQLD, VICSA, SAVIC, plus Basslink TASVIC and VICTAS. Basslink before July 2026 uses notional residue computed with the same formula on metered flow and loss factors and is labelled notional.
- Residue is reported as four parts: how often prices separate, spread size during separation, flow during separation, and losses. Each part is split at A$300/MWh into an energy band and a cap band.
- Unit of comparison: days, split into three blocks by interval-start hour. Midday is 10:00 to 15:00, evening is 16:00 to 21:00, and overnight is everything else.
- Method: historical comparables. Joint regional state classes give the quarter view. Distance on macro variables only picks representative days. No fitted statistical model.
- Costs in A$/MWh:
  - coal is fixed at NSW 80, QLD 70, VIC 50, with a 2022 stress case of NSW 120 and QLD 95;
  - gas is 10 GJ/MWh × the daily hub price (NSW Sydney STTM, QLD Brisbane STTM, SA Adelaide STTM, VIC and TAS the Victorian DWGM);
  - wind and utility solar are minus the LGC spot price, or a linear path from −20 in October 2021 to −5 in June 2026 if no LGC series is found;
  - hydro is 0.9 × the regional gas cost in the evening block and the regional coal cost + 10 otherwise;
  - batteries do not set price; their observed discharge and charging change residual demand;
  - liquid fuel, and shortfalls after imports, sit above A$300.
- Peakers (gas, hydro): hedged capacity offers at cost, below A$300. Unhedged capacity offers above cost and sits in the cap band. Hedge cover cases live in `nemic/attribution/common.py:HEDGE_CASES` and stay sensitivities.
- Price setter check: AEMO NEMDE NemPriceSetter files. Report a table of assumed against observed marginal technology for each region and block.
- Portfolios: AGL, Origin, EnergyAustralia, Snowy Hydro, Alinta, Stanwell, CS Energy, and Other. A portfolio is the trading (registered) participant, with dates. Equity owner appears as a note where it differs.
- Hedging assumption: portfolios sell swaps backed by coal and caps backed by gas and hydro. Wind, solar and batteries are unhedged. Generation drivers come first; hedge cases are sensitivities.
- Revealed cover: dispatched output in low-price hours against estimated retail load.
- Constraint co-ownership: two constraint families per direction, one energy-band and one cap-band, chosen by residue-weighted shadow rent from the constraint atlas (September 2024 to August 2026).
- Storage: at most 5 GB under `data/congestion_attribution_v1/`, checked with `nemic.attribution.common.reserve`. Stream raw archives, aggregate, delete the raw file, and record URL, bytes, SHA-256 and retrieval time.
- Deliverables:
  - `reports/congestion_attribution_v1/` with `report.md`, an offline `report.html`, `evidence/`, and `manifest.json` with hashes;
  - `execution/congestion_attribution_v1/BID_DATA_PLAN.md`.

## Data contracts

Every stage is a module in `nemic/attribution/` with `main(argv)` and runs as `python -m nemic.attribution <stage>`. Stages are idempotent: a completed month with a valid meta JSON is skipped on rerun. Vocabulary (`REGIONS`, `FUELS`, `PORTFOLIOS`, `BLOCKS`, `DIRECTIONS`, cost constants) comes only from `nemic/attribution/common.py`. Never redefine it.

| Stage | Module | Output | Columns |
|---|---|---|---|
| registry | `registry.py` | `data/congestion_attribution_v1/reference/unit_registry.parquet`, committed copy `reports/congestion_attribution_v1/evidence/unit_registry.csv` | DUID, station, region, fuel, dispatch_type, registered_mw, participant_id, portfolio, valid_from, valid_to, equity_owner, source |
| registry | `registry.py` | `reports/congestion_attribution_v1/evidence/retail_shares.csv` | portfolio, region, period, small_customer_share, source_url, basis |
| dispatch | `dispatch.py` | `data/congestion_attribution_v1/dispatch/YYYY-MM.parquet` plus `.json` meta | DUID, hour_start, availability_mw, cleared_mw, intervals |
| setters | `price_setter.py` | `data/congestion_attribution_v1/price_setter/YYYY-MM.parquet` plus `.json` meta | interval_end, region, DUID, increase, band_cost, price, dispatched_market |
| context | `context.py` | `reports/congestion_attribution_v1/evidence/context/{gas_daily,lgc_quarterly,coal_newc_monthly,policy_events}.csv` plus `sources.json` | date or period, series, value, unit, measure, source_url, retrieved, method, note, date_precision (events use `event` in place of value and unit) |

Existing inputs, read-only:
- `data/valuation_v2/panel/prices.parquet` has columns time, REGIONID, RRP.
- `data/valuation_v2/panel/interconnectors.parquet` has physical link flows.
- `data/valuation_v2/settlement/directional_5min.parquet` has `<DIR>_pos`, `<DIR>_neg` and `<border>_netflow`, indexed by interval-end time.
- `nemic.congestion.quarter.unit_terms` gives dated unit proportions.

## Fences

- Do not edit files outside your assigned modules, apart from new tests under `tests/`.
- Do not modify `nemic/attribution/common.py`, `nemic/attribution/__main__.py` or this file. Ask the parent agent if the contract needs a change.
- Do not commit or push.
- No comments that narrate steps. Keep a comment only for a non-obvious reason.

## Analysis stage (`analysis.py`)

Inputs are the stage outputs above plus the existing valuation panels. The output is compact CSV evidence under `reports/congestion_attribution_v1/evidence/` and a working panel under `data/congestion_attribution_v1/panel/`. Each step below names its output file.

1. **Residue bands** (`direction_blocks.parquet`, evidence `residue_bands_quarterly.csv`). Per direction, day and block, from five-minute prices, flow towards the destination and `<DIR>_pos`:
   - Price band per interval: `cap` if either regional price is above A$300, else `energy`. Keep the sub-state (destination only, both, origin only) as a detail column.
   - Spread `s = P_dest − P_origin`, flow `v = sign × border net flow`.
   - For each band:
     - `intervals`;
     - `sep_intervals` (s > 1 and v > 0);
     - frequency `f = sep_intervals / intervals_in_day_block`;
     - severity `mean s` over separated intervals;
     - volume `mean v` over separated intervals;
     - `lossless_aud = Σ s·v/12` over separated intervals;
     - `cash_aud = Σ <DIR>_pos` over all band intervals;
     - `loss_and_other_aud = lossless_aud − cash_aud`.
   - Per day-block:
     - swap spread = mean s;
     - energy (clipped) spread = mean(min(P_d,300) − min(P_o,300));
     - cap-cap spread = mean(max(P_d−300,0) − max(P_o−300,0));
     - destination cap payout = mean(max(P_d−300,0)).
   - Check per direction-quarter that band cash sums to the ledger total, and that clipped + cap-cap equals the swap spread to 1e-9.
   - Unit cash uses `nemic.congestion.quarter.unit_terms`. Basslink before 2026-07-01 is notional: use the same metered-flow formula with loss factors from `data/valuation_v2` (see `nemic/valuation/v3_analytics.py:698-716` for the existing backcast), with `notional = True`.
2. **Regional stack state** (`region_blocks.parquet`, evidence `stack_states_quarterly.csv`). Per region, day and block, from the dispatch panel joined to the registry:
   - mean availability and cleared MW by fuel;
   - operational demand = Σ generator cleared − Σ load cleared + net imports from `interconnectors.parquet`. Validate against `data/processed/drivers.parquet` `<R>1__demand` from 2023-09 and report the error.
   - Battery net output reduces demand before the stack.
   - Stack in cost order with the SPEC costs:
     - wind and solar at −LGC;
     - coal at the fixed regional cost;
     - hydro by block rule;
     - gas at 10 × hub;
     - unhedged peaker MW (gas and hydro × (1 − cap cover)) above A$300;
     - liquid above A$300.
   - Marginal technology = first technology whose cumulative availability meets demand; marginal cost = that technology's cost. A$300 margin = MW available below A$300 minus demand.
   - Report under each hedge case; base case for headlines.
   - Observed:
     - mean price;
     - share of intervals above A$300;
     - NEMDE setter fuel shares (weighted by `increase`, setters mapped to fuel via the registry; interconnector setters as `import`).
   - Evidence `setter_confusion.csv`: assumed against observed marginal technology by region and block.
3. **Pair state and natural flow** (`pair_blocks.parquet`, evidence `natural_flow_summary.csv`). Per direction, day and block:
   - origin and destination marginal technology and cost;
   - natural sign = sign(cost_dest − cost_origin), zero inside A$5;
   - joint class label `origin_tech>dest_tech`, with technology classes VRE, brown coal, black coal, hydro, gas, cap;
   - consistent / counter-natural / balanced against observed mean flow.
   - Summarise frequency, residue bands, swap, clipped and cap-cap spreads by class and label, with and without 2022.
4. **Comparable quarter view** (evidence `state_values.csv`, `quarter_view_examples.csv`).
   - Per direction, season and block: mean and P10/P50/P90 of day-block cash per band, swap, clipped and cap-cap spread for each joint class, with the day count.
   - Quarter value under a class-frequency view = Σ frequency × mean class value, from comparable days in the same season.
   - Worked examples for QLDNSW and VICNSW: historical frequencies against a stated shifted view, e.g. NSW evening gas or cap frequency +50%.
   - Representative days: the nearest day by standardised distance on regional margins, fuel costs and demand.
5. **Portfolio positions** (evidence `portfolio_positions.csv`, `revealed_cover.csv`, `constraint_coownership.csv`).
   - Per portfolio, region, quarter and block: available and cleared MW by fuel.
   - Retail load = small-customer share × regional demand × 0.45 mass-market fraction (assumption, stated).
   - Sold swaps = coal cover × available coal MW. Sold caps = peaker cover × gas and hydro MW.
   - Net position = available − retail load − swaps − caps, under each hedge case.
   - Revealed cover = cleared MW in hours with regional price below A$50, divided by retail load.
   - Constraint co-ownership: from `reports/constraint_pressure_atlas_v2/evidence/{constraint_economic_influence,duid_economic_influence}.csv` and the constraint data under `data/constraint_*_2y`, pick two families per direction (highest shadow rent in the energy band and in the cap band). Report coefficient- or rent-weighted portfolio shares per family and per link.
   - Relate portfolio net position in the destination region to counter-natural flow frequency and cap-band residue through comparable days (tabulated, no regression).
6. **Prior findings check** (evidence `prior_findings_check.csv`). Recompute and compare with the published figures:
   - v3 band shares of residue (VICNSW 80% sub-$300, 13% scarcity; QLDNSW 40% / 51%; VICSA 35% / 58%);
   - congestion-drivers four-state shares (QLDNSW 41.2% destination-only, VICNSW 11.2%);
   - mean unit cash per direction (v3 ch02);
   - realised ÷ clearing ratio by direction from `reports/congestion_drivers/evidence/quarter_benchmark.csv`;
   - quarterly correlation of unit cash with clipped and cap-cap spreads.

   Flag every difference larger than 1 percentage point or 2%.
