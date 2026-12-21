# Behind-the-meter battery forecasts, version 3

V3 estimates the change in operational demand caused by small batteries over the next twelve complete half-hours. It keeps a separate, unchanged AEMO operational demand forecast for use as the default. The fitted alternatives are research outputs. No dispatcher, market bid, interconnector feature or scheduled service consumes them.

Open the [latest reported battery paths](../reports/btm_battery_v3/evidence/latest_issue.csv), [results](../reports/btm_battery_v3/REPORT.md) or [offline interactive edition](../reports/btm_battery_v3/index.html). The CSV records the issue at the last report build. The [protocol](../configs/btm_battery_v3.json) specifies the decision grid, chronological partitions and tests. The original [v2 report](../reports/btm_battery/NEM_BTM_Battery_Fleet_Report.html) remains a historical reference.

## Published results

The [release CSV](../reports/btm_battery_v3/ISSUED_RESULTS.csv) contains all 180 regional forecasts from the three on-time decisions saved before publication. It joins the original physical estimates, any on-time demand alternatives and the observations already available in the local record. The snapshot was closed on 22 December 2026 with 170 demand matches, 175 complete price comparisons and 170 rooftop comparisons. Of the 170 demand matches, 110 had an on-time correction. Blank fields mean unavailable. The battery values are model estimates and the observed demand is for the entire region.

The optional one-day exercise ended after the sunrise issue. The two later windows shown as pending at the report cutoff were never issued. There is no process scheduled to collect them. The separate release CSV preserves this publication snapshot when the offline report is rebuilt. Its SHA-256 is `4e8fd9f4675a51abbc7655529ba01fa1429b22ff96c241a9843088f66f22378e`.

## Run one forecast

Use Python 3.11 and install the repository requirements in the research environment. Run from the repository root. All times below are NEM time, a fixed UTC+10. Input timestamps with an offset are converted before checking boundaries.

```powershell
python -m btm_battery_v3 status
python -m btm_battery_v3 freeze
python -m btm_battery_v3 issue
```

The first capture needs access to the frozen local v2 inputs and downloads about a week of state history. Subsequent captures reuse the fixed anchor and earlier receipts. The capture needs internet access to NEMWEB, the CER and Open-Meteo. Research and commercial use of each service are subject to the provider’s terms. Nothing is sent to an electricity market or a third-party model.

* `capture` records the current price, PV, operational demand, weather and fleet vintages together with recent observations. `--refresh-stock` checks for a new CER receipt immediately. Each capture writes an immutable JSON snapshot of the referenced content hashes. Raw bytes and previous versions are retained locally.
* `forecast --snapshot SNAPSHOT_ID` uses a saved snapshot offline. `issue` runs capture and forecast in sequence. The origin is the first half-hour boundary on or after the snapshot cutoff. For an input cutoff at 20:04 the origin is 20:30 and the first interval ends at 21:00. A run completed after the origin is a replay. Every issue has a content-based directory and a manifest with its write time.
* `show FORECAST_ID SA1 --first 1 --last 4` reads four leads from an existing complete solution. Rerunning the optimiser with a truncated horizon would give a different decision problem.
* `issue --shadow` also writes forecasts from the locally validated research coefficients after completing the physical forecast. A shadow can count prospectively only if the bundle existed by the snapshot cutoff and both forecasts were written by the origin. Missing required demand lags block the correction. The physical output remains intact.
* `score --fetch` downloads only due half-hourly operational demand observations and records coverage. `score` uses existing outcome files, including for a report rebuild without network access. Only the last eligible default issue for a given origin counts. Previous versions, prototypes, replays and sensitivities are listed in the audit. Every new evaluation retains the previous forecasts.
* `score --inputs --fetch` additionally checks the original price and rooftop forecasts. Use `score --inputs` for an offline update from the saved outcomes. The price outcome requires six complete interval-ending dispatch observations across all regions. A rooftop measurement bulletin is matched by its internal interval end, half an hour before the bulletin timestamp. Both use the first complete release available in the local history. The active solar subset includes rows with over 1 MW in the forecast or the later AEMO estimate. Input errors and high-price events remain separate from operational demand accuracy and measured battery dispatch.
* `--root PATH` before the command selects an independent local v3 store. The default is `data/btm_battery_v3`. No command sets up a recurring capture.

### Reading a forecast

The issue folder contains `forecast.csv`, `vintages.csv`, `observations.csv`, `state_weather.csv` and `manifest.json`. The 60 forecast rows are keyed by region, origin and interval end. A positive battery output means discharge. MW is average power over an interval. Stored energy and conversion losses are in MWh.

| Field | Meaning |
| --- | --- |
| `aemo_mw`, `demand_mw` | Issued operational demand POE50 and the unchanged recommended demand forecast. |
| `single_net_mw` | One representative device with self-consumption. |
| `passive_net_mw` | Weighted households and small businesses with self-consumption. |
| `tariff_net_mw` | The same population with time-of-use and eligible midday plans. |
| `vpp_net_mw` | The entire regional fleet under the scenario including virtual power plants. |
| `detail_charge_mw`, `detail_discharge_mw` | Gross fleet charging and gross fleet discharge under the VPP scenario. Their difference, discharge less charge, gives `vpp_net_mw`. |
| `detail_solar_charge_mw`, `detail_grid_charge_mw` | Solar and grid contributions to gross fleet charging. |
| `vpp_soc_mwh`, `vpp_soc_frac` | Fleet energy and fraction of installed energy capacity at the end of the interval in the VPP scenario. |
| `detail_vpp_net_mw` | Just the enrolled VPP segment, including members unavailable for orchestration. |
| `{model}_demand_reduction_mw` | Counterfactual grid exchange without a battery less exchange with a battery. Export curtailment can make this differ from battery output. |
| `{model}_soc_frac` | Stored energy divided by the installed energy capacity at the end of the interval. |
| `detail_incremental_dr_mw` | Change in metered demand reduction when forecast prices at or above $300/MWh are present versus capped to $80/MWh. Other inputs and the incoming state are identical. |
| `detail_vpp_meter_saving_aud` | Modelled difference in enrolled household meter costs against no battery. This uses illustrative tariffs and excludes degradation and capital cost. It is not measured operator income. |

A shadow folder contains `shadow.csv`, the demand lag lineage and a separate manifest. `candidate` is the selection-period winning battery correction in MW of total demand. `shadow_adjustment_mw` is its signed addition to AEMO. `baseline` is the selection-period best non-battery method. `shadow_low_mw` and `shadow_high_mw` are demand intervals. There is no calibrated interval for physical battery power. Never subtract total battery output from a baseline that reflects typical battery operation.

## Rebuild the research sample

Use the original v2 aggregate evidence and local inputs. The `freeze` command validates the v2 report and evidence and pins the input hashes. The market files are `data/btm_battery/market/nem_market_30min.parquet` and `nem_market_5min_recent.parquet`. The monthly fleet and rooftop tables and CER snapshots live in `data/btm_battery/fleet`. Fitted v2 predictions are never features in the new demand model.

```powershell
python -m btm_battery_v3 acquire
python -m btm_battery_v3 parse
python -m btm_battery_v3 backtest
python -m btm_battery_v3 score --inputs
python -m btm_battery_v3 report
python -m btm_battery_v3 verify
```

The research report includes a measured issue and a registration sensitivity. At least one on-time `issue` is needed for that evidence. The historical physical experiment and correction fit can be run first using `walkforward` and `evaluate`. `backtest` invokes those commands, `diagnostics` and `sensitivities` in order. `report` uses cached outputs and does not refit. `verify` checks raw inventory, the baseline, saved models, physical arrays, promotion decisions and the report. The presentation can also be rebuilt from the compact evidence as described in the report manifest.

### Resume and provenance

Inspect `python -m btm_battery_v3 status`, the last line of `jobs/STAGE/events.jsonl` and the process tree before restarting a stage. The append-only log records the last attempted state. The operating system owns an exclusive stage lock until process exit. Let a healthy worker continue. After an interruption rerun the exact command. For a source download, parsed shard or regional model cache, a matching manifest and hashes allow reuse. Changes to inputs, code or the protocol create a different campaign. Keep older content-addressed records when comparing versions.

The historical archive is an availability proxy. The AEMO monthly pre-dispatch price tables carry a change timestamp and a run sequence. They do not reconstruct the original receipt. The proxy takes the later of nominal issue and last change, then adds five minutes. Operational demand and rooftop PV use the later bulletin and internal timestamp plus the same buffer. A bulletin containing multiple internal versions is quarantined. One daily 12 UTC ECMWF IFS run is eligible after a ten-hour allowance. Historical stock becomes eligible 45 complete days after month close and still reflects later registration revisions. Results remain retrospective.

Current forecasts require both issue and observed local receipt by the frozen cutoff. The raw response is timestamped after the last byte. Every product must supply the full horizon across all five regions from one run. A prior complete issue within the age limit is allowed and identified. Maximum ages are two hours for market products and 60 hours for weather. Late or incomplete inputs cannot be silently spliced. Raw source files, run IDs, member hashes, age and units remain in the input registry.

### State and site model

* Reconstruct prior charge from a fixed anchor, starting at 35% or the operating reserve if higher. In the annual experiment observations end an hour before the decision. Advance the last two intervals from an earlier issued path. The live bridge uses received data, the current bulletin at the decision boundary where covered, and short explicitly recorded persistence for missing trailing measurements. An interior hole or a tail longer than three half-hours fails. A live snapshot uses the as-received stock and earlier IFS temperature paths to approximate recent state. VPP state before origin is inferred by a causal policy. It is unobserved.
* A modelled residential population uses twelve deterministic combinations of load, solar size, battery size and inverter power per installation era. Each has a reserve and export constraint. The five policy groups are passive, time-of-use, optional midday charging, enrolled but inactive and actively controlled. Four installation eras and a separate small-business site in each era give 244 weighted groups. Summed site count, AC power, energy, reference load scale and PV are checked against the stock. The small-commercial energy allocation, non-scheme uplift and participation shares are assumptions.
* Interval midpoints determine civil clocks with regional daylight saving. The ordinary time-of-use schedule is illustrative. The free-use windows follow published commencement dates, with a conservative 8 kW usage allowance over three hours, after native demand. Eligibility and take-up are scenarios. No automatic LOR or wholesale demand response trigger is used. Dispatchable load is never subtracted a second time.
* Each cohort has a single signed AC control. Separate import, export, curtailment, solar charge, grid charge and losses are calculated at the meter. New capacity brings its declared commissioning charge, and retired capacity removes its proportional energy. The region can both charge and discharge when different sites act in opposite directions. The accounting tolerance is 0.000001 MW or MWh as appropriate.
* The VPP controller optimises the twelve issued prices, local net demand, solar opportunity cost and meter export limits. Dynamic programming interpolates future value over 21 energy knots and uses continuous signed actions. Base assumptions include 88% round-trip efficiency, $180/MWh import adder, $42/MWh discharge cost and $125/MWh terminal energy value. These are illustrative cost parameters. The optimiser fails on a physically invalid transition.

### Observable demand test

The chronological phases use origins with all twelve deliveries before the next boundary. December 2025 through March 2026 trains a fixed regularised demand-error model. April and May select a non-battery baseline and a battery model separately in each region and lead band. June calibrates absolute-error intervals at 80%. July selects high-demand alert thresholds using training-period 90th-percentile demand, F1 and a false positive constraint. August through November score untouched v3 evaluation rows. V2 had previously examined this period, so this remains an internal retrospective comparison. Each half-hour origin is advanced separately.

Every method sees the same complete paths. Alternatives include persistence from the previous half-hour, the previous day, the previous week, unchanged AEMO, a common control correction and four physical variants. All scaling and coefficients are fitted on training rows only. The control uses forecast demand, temperature, rooftop generation, forecast price, calendar, lead and lagged demand gaps. The four variants add only simulated battery impact, two time-of-day interactions and change from the first lead. Predictions are adjusted by fitted residuals. The score reports the mean absolute error, RMSE, bias, peak and ramp errors, alerts, episodes, interval coverage and width. Uncertainty on the paired gain uses 500 resamples of seven consecutive origin days. Neither a forecast interval nor the bootstrap implies independent observations.

The numerical gates in the protocol include at least 60 evaluation days, 95% matching, a 1% gain over the strongest simpler method, a positive lower bootstrap bound versus the preselected baseline, a peak MAE within 2%, interval coverage within five percentage points of 80%, width no more than 10% greater, recall at least 60% and false positive rate at most 12%. Even a pass requires independent prospective evaluation and explicit review. There is no promotion command.

## Conditional scenarios

```powershell
python -m btm_battery_v3 simulate SA1 "2026-06-20 00:30" "2026-06-20 23:30" --mode vpp
python -m btm_battery_v3 simulate NSW1 "2026-06-20 00:05" "2026-06-20 23:30" --resolution 5min --output data/btm_battery_v3/native.csv
```

The historical simulator reads observed prices, weather and rooftop values, with an optional `--lag-days`. It uses a fixed initial history for each continuous data block. Five-minute price observations stay native. Historical rooftop generation and temperature are estimates from the enclosing half-hour. A complete aggregate needs all six five-minute ends. No such future realised half-hour enters a forecast. The simulator rejects requests extending beyond the supported history, including the final five-minute partial block.

Supply a JSON file to `--scenario` on `simulate`, `forecast` or `issue`. The [scenario definition](fleet.py) validates each override. For example `{"vpp_availability":0.5,"reserve_addition":0.1}` changes physical behaviour. `{"settlement_price_multiplier":2.0}` changes valuation without changing dispatch. `forecast_price_multiplier` changes the price the controller sees.

The optional `--stock-completion` on `issue` and `forecast` applies the first observed monthly revision ratio to the newest installation month only. The initial comparison uses a frozen October 2026 table and the November release. Each new release retains the previous distinct month by content hash. Refreshing the same month preserves that link. A gap between release months blocks this sensitivity while the registered stock remains usable. The ratio is a sensitivity based on one release pair. It cannot estimate the full registration delay curve.

## Read-only Python access

These calls read local files. They never download inputs, fit a model or publish a forecast.

```python
from btm_battery_v3.api import demand_response_curve, estimate_btm, issued_btm

# Replace the example origin with one present in the local issue audit.
issue = issued_btm("SA1", "2026-12-21 21:00", asof="2026-12-21 20:55", include_shadow=True)
print(issue.provenance)
print(issue.intervals[["delivery_end", "demand_mw", "vpp_net_mw", "candidate"]])

history = estimate_btm("NSW1", "2026-06-20 00:30", "2026-06-20 23:30")
bins = demand_response_curve("SA1")
```

`issued_btm` filters by both origin and write time before selecting the last eligible revision. The `first` and `last` arguments slice a complete twelve-step solution. A requested shadow must already exist for that exact revision at the supplied cutoff. An unavailable issue or shadow raises an error. `estimate_btm` is an observed-input simulation. `demand_response_curve` groups evaluation paths by issued price, projected opening charge, NEM interval-start hour and lead band. The row, origin and delivery counts identify sparse or overlapping bins. The curve describes the simulated policy only.

## Optional independent telemetry

`python -m btm_battery_v3 telemetry PATH_TO_AGGREGATE_CSV` scores only earlier, eligible forecasts. The CSV has one row per region, interval, population scope and source. Use fixed NEM interval ends or explicit UTC offsets. Required fields are `region,delivery_end,received,scope,source,net_mw,rated_mw,sites`. Positive net battery power is discharge. `rated_mw` is the observed population's AC nameplate power. Optional fields are `dispatch_confirmed` (0 or 1) and `opening_soc_frac` (0 to 1). Use `fleet` and `enrolled_vpp` only for the corresponding complete regional populations. For `fleet_sample` or `vpp_sample` the scorer reports per-unit differences and capacity coverage, with no extrapolation to the full fleet. Only independent VPP dispatch labels support event accuracy. Check selection bias, technology, dwelling type, tariff, location and capacity distributions before interpreting these results. No household identifiers are required.

## Verification

The [one-day forward check](../configs/btm_battery_v3_forward_check.json) fixes three additional research decisions on 22 December 2026 in NEM time. They cover sunrise, midday charging and the afternoon ramp. The earlier evening issues are separate. Only the recorded model code, coefficient bundle, default scenario and on-time receipts qualify for these three slots. A missed origin cannot be replaced. Demand accuracy is observed only after delivery. These windows check execution and coverage, and are too few to establish sustained skill. The file is a record of a finite experiment and starts no process.

The [one-day battery CSV](../reports/btm_battery_v3/evidence/forward_batteries.csv) keeps the eligible paths from these decisions. It uses `net_discharge_mw` for the full fleet in the VPP scenario, equivalent to `vpp_net_mw` in the underlying issue. Positive values mean discharge. `vpp_segment_net_mw` is already part of that total. The passive and tariff columns are alternative scenarios. Group by origin and delivery end before summing regions. Overlapping forecasts can refer to the same interval. All battery values in this file are estimates.

```powershell
python -m pytest -q
python -m btm_battery_v3 verify
python -m btm_battery_v3.qa
```

The optional layout check uses Playwright with Chromium in offline mode. It exercises a region selector, verifies both embedded downloads and saves screenshots under `data/btm_battery_v3/qa`.

The tests include mixed or late runs, winter and summer tariff alignment, negative prices at full charge, within-household clipping, fleet changes, state replay, altered future data, chronological partitions, sample limits and immutable forward issues. Results and coverage belong in the [report](../reports/btm_battery_v3/REPORT.md).
