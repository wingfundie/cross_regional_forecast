# Data inventory for congestion attribution v1

This file lists every dataset the study reads or writes: what it holds, where it came from, which command makes it, and where to get a copy. `python -m nemic.attribution package` regenerates it from the files themselves, so the counts, coverage and hashes below match the data on disk when it ran.

## Where the data lives

Git holds code, documents and compact evidence. Large data stays out of Git under `data/`, which `.gitignore` excludes. Copies of that data are attached to the GitHub release below.

| Location | Holds | How to get it |
| --- | --- | --- |
| `reports/congestion_attribution_v1/evidence/` | Compact evidence tables, the unit registry, retail shares and the context series (gas, LGC, coal, policy events) | In Git |
| `congestion_attribution_v1_study_data.zip` (179.5 MB, 245 files) | Everything under `data/congestion_attribution_v1/`: hourly unit dispatch, NEMDE price setters, the unit registry, the analysis panels, logs and QA screenshots | [Release asset](https://github.com/wingfundie/cross_regional_forecast/releases/download/congestion-attribution-v1-data/congestion_attribution_v1_study_data.zip) |
| `congestion_attribution_v1_upstream_inputs.zip` (353.3 MB, 301 files) | The files from earlier studies that the analysis reads: five-minute prices, interconnector flows, the settled directional ledger, the drivers panel, constraint features and coefficients, AEMO standing tables | [Release asset](https://github.com/wingfundie/cross_regional_forecast/releases/download/congestion-attribution-v1-data/congestion_attribution_v1_upstream_inputs.zip) |

Release page: [congestion-attribution-v1-data](https://github.com/wingfundie/cross_regional_forecast/releases/tag/congestion-attribution-v1-data).

| Zip | SHA-256 |
| --- | --- |
| `congestion_attribution_v1_study_data.zip` | `c4133d8c9894951471065fabbca85996f5842fad1a93272be644c305d866a6f9` |
| `congestion_attribution_v1_upstream_inputs.zip` | `22e3b3779271e13c94a8a9441ac443c158f6f805e38eac1a7c8d28d069bf2a16` |

## Restore the data

1. Download both zips from the release page.
2. From the repository root, extract them in place. Each zip stores paths relative to the root, so `data/...` lands where the code expects it:

   ```powershell
   Expand-Archive congestion_attribution_v1_study_data.zip -DestinationPath . -Force
   Expand-Archive congestion_attribution_v1_upstream_inputs.zip -DestinationPath . -Force
   ```

3. Check each file against `INDEX.csv` inside the zip, or against `data_inventory.csv`.
4. Run `python -m nemic.attribution analysis`, `report` and `verify`. The analysis needs only the two zips and the files in Git. It does not download anything.

To rebuild the study data from AEMO instead, run the `dispatch`, `setters`, `registry` and `context` stages. `README.md` in this folder lists the commands.

## Datasets

Each row is one dataset. Monthly files are grouped. `data_inventory.csv` lists every file with its own rows, coverage and SHA-256.

### `dispatch_hourly`

- **Path:** `data/congestion_attribution_v1/dispatch/*.parquet` (57 files, 68.3 MB)
- **Holds:** Hourly mean availability and cleared MW for every scheduled and semi-scheduled unit (DUID). One file per month. Pricing run only (INTERVENTION = 0); hour_start is interval end minus 5 minutes, floored to the hour, fixed UTC+10.
- **Source:** AEMO MMSDM DISPATCHLOAD monthly archives on NEMWEB. Each month's URL, bytes, SHA-256 and retrieval time are in the matching .json file and in data_sources.csv.
- **Made by:** `python -m nemic.attribution dispatch`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 19,716,024
- **Coverage:** 2021-10-01 00:00 to 2026-06-30 23:00 (time column as stored)
- **Columns:** `DUID`, `hour_start`, `availability_mw`, `cleared_mw`, `intervals`

### `dispatch_meta`

- **Path:** `data/congestion_attribution_v1/dispatch/*.json` (57 files, 0.1 MB)
- **Holds:** Per-month acquisition record for dispatch_hourly: source URL, bytes, SHA-256, rows in and out, missing hours, raw-file deletion.
- **Source:** Written by the dispatch stage.
- **Made by:** `python -m nemic.attribution dispatch`
- **Copy:** `congestion_attribution_v1_study_data.zip`

### `price_setter`

- **Path:** `data/congestion_attribution_v1/price_setter/*.parquet` (57 files, 90.4 MB)
- **Holds:** Every energy-market price-setting record per five-minute interval and region: setting unit, interconnector or constraint, participation factor (increase), band cost, regional price and dispatched market (energy offer or FCAS code). One file per month.
- **Source:** AEMO NEMDE NemPriceSetter daily XML files on NEMWEB (Data_Archive/Wholesale_Electricity/NEMDE). Per-day URLs and SHA-256 are in the matching .json file and in data_sources.csv.
- **Made by:** `python -m nemic.attribution setters`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 7,150,808
- **Coverage:** 2021-10-01 00:05 to 2026-07-01 00:00 (time column as stored)
- **Columns:** `interval_end`, `region`, `DUID`, `increase`, `band_cost`, `price`, `dispatched_market`

### `price_setter_meta`

- **Path:** `data/congestion_attribution_v1/price_setter/*.json` (57 files, 0.7 MB)
- **Holds:** Per-month acquisition record for price_setter: every daily source file with URL, bytes and SHA-256, missing days and coverage.
- **Source:** Written by the setters stage.
- **Made by:** `python -m nemic.attribution setters`
- **Copy:** `congestion_attribution_v1_study_data.zip`

### `unit_registry`

- **Path:** `data/congestion_attribution_v1/reference/unit_registry.parquet` (1 file, 0.0 MB)
- **Holds:** Dated unit registry: DUID, station, region, fuel class, dispatch type, registered MW, registered participant, trading portfolio, validity dates, equity owner note and mapping source. Committed copy: reports/congestion_attribution_v1/evidence/unit_registry.csv.
- **Source:** AEMO MMSDM standing tables DUDETAILSUMMARY, GENUNITS, DUALLOC and DUDETAIL, plus sourced trading arrangements (URL per row in the source column).
- **Made by:** `python -m nemic.attribution registry`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 597
- **Columns:** `DUID`, `station`, `region`, `fuel`, `dispatch_type`, `registered_mw`, `participant_id`, `portfolio`, `valid_from`, `valid_to`, `equity_owner`, `source`

### `unit_registry_meta`

- **Path:** `data/congestion_attribution_v1/reference/unit_registry.json` (1 file, 0.0 MB)
- **Holds:** Registry build record: row counts, unknown fuels and SHA-256 of each input table.
- **Source:** Written by the registry stage.
- **Made by:** `python -m nemic.attribution registry`
- **Copy:** `congestion_attribution_v1_study_data.zip`

### `direction_blocks`

- **Path:** `data/congestion_attribution_v1/panel/direction_blocks.parquet` (1 file, 4.7 MB)
- **Holds:** One row per direction, day and block (midday 10-15, evening 16-21, overnight). Residue split into energy band (both prices at or below A$300) and cap band, with frequency, severity, volume, lossless and settled cash, swap, clipped and cap-cap spreads and unit cash.
- **Source:** Derived from data/valuation_v2 five-minute prices, interconnector flows and the settled directional ledger.
- **Made by:** `python -m nemic.attribution analysis`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 41,616
- **Coverage:** 2021-10-01 00:00 to 2026-06-30 00:00 (time column as stored)
- **Columns:** `direction`, `day`, `block`, `intervals`, `swap_spread`, `clipped_spread`, `capcap_spread`, `dest_cap_payout`, `mean_flow`, `origin_price`, `dest_price`, `notional`, `energy_intervals`, `energy_sep_intervals` and 24 more

### `region_blocks`

- **Path:** `data/congestion_attribution_v1/panel/region_blocks.parquet` (1 file, 11.2 MB)
- **Holds:** One row per hedge case, region, day and block: availability and output by fuel, reconstructed demand, assumed marginal technology and cost, A$300 margin, observed price and NEMDE setter shares.
- **Source:** Derived from dispatch_hourly, unit_registry, price_setter and the context cost series.
- **Made by:** `python -m nemic.attribution analysis`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 103,980
- **Coverage:** 2021-10-01 00:00 to 2026-06-30 00:00 (time column as stored)
- **Columns:** `case`, `region`, `day`, `block`, `hours`, `marginal_tech`, `marginal_cost`, `margin_300_mw`, `margin_300_min_mw`, `hours_share_VRE`, `hours_share_other`, `hours_share_brown coal`, `hours_share_black coal`, `hours_share_hydro` and 43 more

### `pair_blocks`

- **Path:** `data/congestion_attribution_v1/panel/pair_blocks.parquet` (1 file, 4.1 MB)
- **Holds:** One row per direction, day and block: origin and destination marginal technology and cost, natural flow sign, joint class, consistent or counter-natural label, joined to the residue bands.
- **Source:** Derived from region_blocks and direction_blocks.
- **Made by:** `python -m nemic.attribution analysis`
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 41,592
- **Coverage:** 2021-10-01 00:00 to 2026-06-30 00:00 (time column as stored)
- **Columns:** `direction`, `day`, `block`, `quarter`, `mean_flow`, `swap_spread`, `clipped_spread`, `capcap_spread`, `dest_cap_payout`, `energy_cash_aud`, `cap_cash_aud`, `cash_aud`, `cash_per_unit_aud`, `unit_proportion` and 17 more

### `setter_confusion_before_minload`

- **Path:** `data/congestion_attribution_v1/setter_confusion_before_minload.csv` (1 file, 0.0 MB)
- **Holds:** Assumed against observed marginal technology before the coal minimum-load tier, kept as the setter-agreement baseline.
- **Source:** Earlier output of the analysis stage.
- **Made by:** saved by hand before the coal minimum-load tier was added (decisions.tsv)
- **Copy:** `congestion_attribution_v1_study_data.zip`
- **Rows:** 557
- **Columns:** `region`, `block`, `assumed_tech`, `observed_tech`, `weight_intervals`, `mean_price`, `share_above_300`, `share_of_assumed`

### `logs`

- **Path:** `data/congestion_attribution_v1/logs/*.log` (5 files, 0.0 MB)
- **Holds:** Console logs of the full acquisition and analysis runs.
- **Source:** Written during the runs.
- **Made by:** stage runs
- **Copy:** `congestion_attribution_v1_study_data.zip`

### `qa_screenshots`

- **Path:** `data/congestion_attribution_v1/qa/*.png` (6 files, 0.5 MB)
- **Holds:** Desktop and mobile screenshots of report.html taken during verification.
- **Source:** Headless Chromium.
- **Made by:** browser QA
- **Copy:** `congestion_attribution_v1_study_data.zip`

### `valuation_prices`

- **Path:** `data/valuation_v2/panel/prices.parquet` (1 file, 37.6 MB)
- **Holds:** Five-minute regional prices (RRP) and price flags for the five NEM regions, interval-end timestamps, October 2021 onward.
- **Source:** AEMO MMSDM DISPATCHPRICE via NEMWEB; download plan in data/valuation_v2/download_plan.json.
- **Made by:** `python -m nemic.valuation (interregional valuation v2; see execution/interregional_valuation_v2/)`
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 2,586,240
- **Coverage:** 2021-10-01 00:05 to 2026-09-01 00:00 (time column as stored)
- **Columns:** `time`, `REGIONID`, `RRP`, `ROP`, `APCFLAG`, `MARKETSUSPENDEDFLAG`, `PRICE_STATUS`, `apc_binding`, `voll_override`, `mpc_binding`, `manual_override`, `irlf_scaling`

### `valuation_interconnectors`

- **Path:** `data/valuation_v2/panel/interconnectors.parquet` (1 file, 116.1 MB)
- **Holds:** Five-minute interconnector flows (target and metered), losses, marginal loss factors and limits for every physical link.
- **Source:** AEMO MMSDM DISPATCHINTERCONNECTORRES via NEMWEB.
- **Made by:** `python -m nemic.valuation (interregional valuation v2; see execution/interregional_valuation_v2/)`
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 3,103,488
- **Coverage:** 2021-10-01 00:05 to 2026-09-01 00:00 (time column as stored)
- **Columns:** `INTERCONNECTORID`, `INTERVENTION`, `MWFLOW`, `METEREDMWFLOW`, `MWLOSSES`, `MARGINALLOSS`, `EXPORTLIMIT`, `IMPORTLIMIT`, `EXPORTGENCONID`, `IMPORTGENCONID`, `LASTCHANGED`, `time`

### `valuation_directional_ledger`

- **Path:** `data/valuation_v2/settlement/directional_5min.parquet` (1 file, 29.8 MB)
- **Holds:** Five-minute settled residue by SRA direction (positive and negative parts) and pooled net flow per border.
- **Source:** AEMO settlement residue (SETIRSURPLUS) pooled by direction; see reports/interregional_valuation_research_v3.
- **Made by:** `python -m nemic.valuation (interregional valuation v2 settlement stage)`
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 517,248
- **Coverage:** 2021-10-01 00:05 to 2026-09-01 00:00 (time column as stored)
- **Columns:** `VICNSW_pos`, `VICNSW_neg`, `NSWVIC_pos`, `NSWVIC_neg`, `VIC-NSW_netflow`, `NSWQLD_pos`, `NSWQLD_neg`, `QLDNSW_pos`, `QLDNSW_neg`, `NSW-QLD_netflow`, `VICSA_pos`, `VICSA_neg`, `SAVIC_pos`, `SAVIC_neg` and 7 more

### `drivers_panel`

- **Path:** `data/processed/drivers.parquet` (1 file, 24.5 MB)
- **Holds:** Half-hourly regional demand, wind and solar availability and related drivers, September 2023 onward. Used only to check the demand reconstruction.
- **Source:** AEMO DISPATCHREGIONSUM and related tables via NEMWEB.
- **Made by:** original six-link pipeline, written by nemic/prepare.py (see run_pipeline.py)
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 52,608
- **Coverage:** 2023-09-01 00:30 to 2026-09-01 00:00 (time column as stored)
- **Columns:** `NSW1__demand`, `QLD1__demand`, `SA1__demand`, `TAS1__demand`, `VIC1__demand`, `NSW1__wind`, `QLD1__wind`, `SA1__wind`, `TAS1__wind`, `VIC1__wind`, `NSW1__solar`, `QLD1__solar`, `SA1__solar`, `TAS1__solar` and 123 more

### `constraint_features`

- **Path:** `data/constraint_*_2y/months/*/constraint_features_5min.parquet` (144 files, 130.3 MB)
- **Holds:** Five-minute constraint state per link and month (which constraint sets each limit, headroom), September 2024 to August 2026. Used to pick constraint families.
- **Source:** AEMO DISPATCHCONSTRAINT and GENCONDATA via NEMWEB.
- **Made by:** `python -m nemic.constraint_longitudinal run --config configs/constraint_<link>_2y.json`
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 1,261,440
- **Coverage:** 2024-09-01 00:00 to 2026-08-31 23:55 (time column as stored)
- **Columns:** `time`, `conditional_upper`, `conditional_lower`, `upper_room`, `lower_room`, `upper_gen_tightening`, `upper_gen_relief`, `lower_gen_tightening`, `lower_gen_relief`, `upper_switch_gap`, `lower_switch_gap`, `upper_family`, `lower_family`, `upper_available_relief` and 14 more

### `constraint_unit_sensitivities`

- **Path:** `data/constraint_*_2y/months/*/unit_sensitivities.parquet` (144 files, 11.5 MB)
- **Holds:** Unit coefficients in each constraint equation per month. Used for constraint co-ownership by portfolio.
- **Source:** AEMO SPDCONNECTIONPOINTCONSTRAINT via NEMWEB.
- **Made by:** `python -m nemic.constraint_longitudinal run --config configs/constraint_<link>_2y.json`
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 4,351,116
- **Columns:** `version_key`, `GENCONID`, `DUID`, `FACTOR`, `ic_factor`, `sensitivity`

### `dudetailsummary`

- **Path:** `data/constraint_*_2y/standing/DUDETAILSUMMARY.parquet` (6 files, 3.2 MB)
- **Holds:** AEMO unit registration history (participant, region, dispatch type, start and end dates) back to 1998.
- **Source:** AEMO MMSDM DUDETAILSUMMARY.
- **Made by:** constraint study standing-data ingest
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`
- **Rows:** 2,157,246
- **Columns:** `DUID`, `START_DATE`, `END_DATE`, `DISPATCHTYPE`, `CONNECTIONPOINTID`, `REGIONID`, `STATIONID`, `PARTICIPANTID`, `LASTCHANGED`, `TRANSMISSIONLOSSFACTOR`, `STARTTYPE`, `DISTRIBUTIONLOSSFACTOR`, `MINIMUM_ENERGY_PRICE`, `MAXIMUM_ENERGY_PRICE` and 15 more

### `standing_zips`

- **Path:** `data/raw/PUBLIC_ARCHIVE%23*%23FILE01%23202607010000.zip` (3 files, 0.1 MB)
- **Holds:** AEMO standing tables GENUNITS (fuel), DUALLOC (unit to generator) and DUDETAIL (registered capacity), July 2026 snapshot.
- **Source:** NEMWEB MMSDM 2026-07 archive.
- **Made by:** downloaded by the rebid study
- **Copy:** `congestion_attribution_v1_upstream_inputs.zip`

## Evidence tables in Git

These files sit in `reports/congestion_attribution_v1/evidence/`. The report cites them by number. Files named `report_*.csv` are aggregates the report stage writes so that every number in the text has a file behind it.

| File | Rows | Holds |
| --- | ---: | --- |
| `constraint_coownership.csv` | 101 | Two constraint families per direction with portfolio coefficient shares and each owner's net position in the destination. |
| `context/basslink_loss_shares.csv` | 10 | Historical Basslink FROMREGIONLOSSSHARE. Select T-V-MNSP1 from MMSDM MARKET_CONFIG INTERCONNECTORCONSTRAINT (August 2026 FILE01 snapshot), retain highest VERSIONNO per EFFECTIVEDATE. SHA-256 of extracted source Parquet: a7013047239a41af220b223119a5945c0b62c9f4fdcee1892167c50aede539b6. |
| `context/coal_newc_monthly.csv` | 114 | World Bank 'Coal, Australian' monthly price (US$/t) and AUDUSD (FRED EXUSAL). |
| `context/gas_daily.csv` | 6,936 | Daily gas prices: STTM Sydney, Brisbane and Adelaide ex ante and the Victorian DWGM 6am price, A$/GJ. |
| `context/lgc_quarterly.csv` | 19 | Quarter-end LGC spot price, transcribed from Clean Energy Regulator Quarterly Carbon Market Reports. |
| `context/policy_events.csv` | 21 | Dated policy and plant events affecting coal, gas and the stack, one source URL each. |
| `context/sources.json` |  | Canonical and fetched URL, bytes, SHA-256 and retrieval date for every context source. |
| `demand_reconstruction.csv` | 170 | Reconstructed regional demand against the drivers panel by region and month. |
| `natural_flow_summary.csv` | 1,364 | Day-block and cash shares by joint class and by consistent, counter-natural or balanced flow, for all years, 2022 and excluding 2022. Rows with joint_class 'all' are subtotals. |
| `portfolio_flow_relation.csv` | 63 | Residue and counter-natural frequency by thirds of the destination gentailers' net position. |
| `portfolio_positions.csv` | 1,539 | Portfolio availability, output, retail load, sold swaps and caps and net position by region, quarter, block and hedge case. |
| `prior_findings_check.csv` | 40 | Published figures from valuation v3 and the congestion-drivers report against this study's recomputation. |
| `quarter_view_examples.csv` | 291 | Historical and shifted state-frequency quarter values for QLDNSW and VICNSW. |
| `remote_setter_residue.csv` | 48 | Share of residue earned in intervals whose NSW price was set entirely outside NSW. |
| `report_band_decomposition.csv` | 24 | Band decomposition by direction and period |
| `report_basslink_notional.csv` | 12 | Basslink notional residue by year |
| `report_cap_book.csv` | 114 | Historical unit and fixed-MW cap settlements per quarter |
| `report_cap_quarterly.csv` | 152 | Quarterly unit cash and spread legs by direction |
| `report_cash_change.csv` | 288 | Sequential quarter-to-quarter cash bridge by band |
| `report_cash_clock.csv` | 2,304 | Monthly and hourly cash, hours and separation counts |
| `report_ch04_blocks.csv` | 30 | Regional fuel balances for 2022 and the last four quarters |
| `report_ch04_clock.csv` | 216 | NSW hourly fuel availability and signed output by clock hour |
| `report_ch04_evening.csv` | 1 | NSW evening demand and margin calculation on the first day of the recent window |
| `report_ch04_margin.csv` | 42 | Below-strike margin bins, evening counts and observed price exceedances |
| `report_ch05_basis.csv` | 6 | Matched daily regional hub basis to Victoria |
| `report_ch05_coal.csv` | 57 | Monthly Newcastle coal in US and Australian dollars |
| `report_ch05_floors.csv` | 19 | Quarterly certificate and assumed offer floors |
| `report_ch05_gas_months.csv` | 228 | Daily gas-derived offer distributions by hub and month |
| `report_ch05_ladder.csv` | 6 | Worked NSW evening: ranked offer tiers, megawatts and cumulative supply |
| `report_ch06_location.csv` | 15 | Local and non-local setter weight and same-technology agreement |
| `report_ch06_mix.csv` | 635 | Observed fuel and location within each assumed technology and operating block |
| `report_ch06_remote.csv` | 12 | Destination-local weight and recorded cash on the two NSW import routes |
| `report_ch06_storage.csv` | 95 | Battery share of energy-price setter weight under two market conventions |
| `report_ch07_case.csv` | 1 | NSW-to-Victoria worked evening, local assumed costs, flow and hedge legs |
| `report_ch07_gaps.csv` | 42 | Signed cost-gap bins and flow quantiles on matched mainland day-blocks |
| `report_ch07_intervals.csv` | 60 | Worked evening: signed five-minute flow, regional prices and positive pool cash |
| `report_ch07_relations.csv` | 54 | Day-block frequencies and positive directional cash by sign and year sample |
| `report_ch08_classes.csv` | 66 | April to June evening class frequencies, conditional cash, quantiles and contributions |
| `report_ch08_days.csv` | 4 | Paired results on representative evenings for the leading classes |
| `report_ch08_years.csv` | 10 | NSW import unit cash by band on April to June evenings, by year |
| `report_ch09_cheap.csv` | 54 | Cleared output, estimated retail and quarter-level cover distribution in low-price hours |
| `report_ch09_demand.csv` | 6 | Independent demand-third comparison of evening NSW import residue by period |
| `report_ch09_terms.csv` | 43 | Signed unit sensitivities on the leading northbound Victorian energy-band constraint |
| `report_ch11_hour.csv` | 48 | Pre-regulation notional Basslink hourly cash, signed flow and regional spread |
| `report_dest_state_values.csv` | 146 | Day-block values by destination marginal technology |
| `report_flow_price_bridge.csv` | 114 | Quarterly bridge from a signed average to positive directional pool cash |
| `report_flow_price_buckets.csv` | 36 | Transfer distribution by destination spread bucket |
| `report_frequency_sensitivities.csv` | 64 | State-frequency sensitivities, with membership and probability checks |
| `report_interval_concentration.csv` | 216 | Concentration of interval cash within each direction and period |
| `report_marginal_costs.csv` | 30 | Regional offer costs used by the assumed stack, by year |
| `report_payoff_geometry.csv` | 75 | Illustrative lossless five-minute settlement payoffs |
| `report_position_summary.csv` | 54 | Portfolio positions summarised for 2022 and the last four quarters |
| `report_quarter_influence.csv` | 12 | April–June sensitivity with each delivery quarter omitted |
| `report_quarter_view_totals.csv` | 8 | Quarter view totals by band and spread leg |
| `report_setter_agreement.csv` | 15 | Setter agreement before and after the coal minimum-load tier |
| `report_setter_quarterly.csv` | 95 | Observed NEMDE setter shares by region and quarter |
| `report_source_archives.csv` | 1,848 | AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256 |
| `residue_bands_quarterly.csv` | 912 | Quarterly residue by direction and band with frequency, severity, volume, losses and the swap, clipped and cap-cap spreads. |
| `retail_shares.csv` | 125 | Residential electricity customer shares by gentailer, state and financial year (AER Schedule 2, ESC Victoria). Used to estimate retail load. |
| `revealed_cover.csv` | 513 | Portfolio output in hours below A$50/MWh against estimated retail load. |
| `setter_confusion.csv` | 635 | Assumed against observed (NEMDE) marginal technology by region and block, with local-setter share. |
| `stack_states_quarterly.csv` | 1,140 | Quarterly regional stack state per hedge case and block: availability and output by fuel, assumed marginal technology shares, observed setter shares, demand, prices. |
| `state_values.csv` | 1,946 | Per direction, season, block and joint class: day counts, frequency, energy and cap cash per unit and spreads with P10, P50 and P90, and a representative day. |
| `unit_registry.csv` | 597 | Committed copy of the dated unit registry. |

## External sources

`data_sources.csv` lists every external file the study read, with its URL, bytes, SHA-256 and retrieval time. The raw AEMO archives were deleted after aggregation to stay inside the 5 GB storage limit. The hashes let you confirm a re-download matches.

| Dataset | Source files | Bytes read |
| --- | ---: | ---: |
| context | 4 | 3,240,886 |
| dispatch | 57 | 5,608,836,705 |
| price_setter | 1,791 | 799,338,072 |
| registry | 5 | 1,182,740 |

| Publisher | What the study used | Where |
| --- | --- | --- |
| AEMO (NEMWEB MMSDM) | DISPATCHLOAD, DUDETAILSUMMARY, GENUNITS, DUALLOC, DUDETAIL, DISPATCHPRICE, DISPATCHINTERCONNECTORRES, settlement residue | https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/ |
| AEMO (NEMWEB NEMDE) | NemPriceSetter daily files | https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/ |
| AEMO gas markets | STTM price and withdrawals, DWGM prices and demand (read through Wayback Machine captures because aemo.com.au blocks scripts) | `context/sources.json` |
| Clean Energy Regulator | Quarterly Carbon Market Reports, LGC spot | `context/lgc_quarterly.csv` source_url column |
| World Bank, FRED | Pink Sheet 'Coal, Australian'; AUDUSD (EXUSAL) | `context/sources.json` |
| AER, Essential Services Commission | Retail customer numbers and shares | `retail_shares.csv` source_url column |
| Company and government pages | Unit trading arrangements, policy events | `unit_registry.csv` source column, `context/policy_events.csv` |
