# Cross-regional congestion and SRA research

Start with the [interactive quarter-ahead chapters](../../reports/congestion_drivers/report.html#regional-costs) for regional fuel and offered supply, diurnal scarcity cash and the held-out cap hedge comparison. The [valuation note](QUARTER_AHEAD_VALUATION.md) explains the model design. The [research handoff](HANDOFF.md) records the studies, inputs, reproduction commands and next valuation test.

Open the [offline report](../../reports/congestion_drivers/report.html) or its [Markdown companion](../../reports/congestion_drivers/report.md). For the interactive explorer, open [the Windows launcher](../../start_congestion_explorer.cmd) or run `python -m nemic.congestion serve --open`. The explorer calculates from local data at [127.0.0.1:8064](http://127.0.0.1:8064/).

## Compare two operating days

The explorer opens on 24 February 2025 with the documented QNI north-850 and south-1400 test families. Run VNI with the date's unchanged regional paths to reproduce the report. Eighty-two other days meet the conditions. Among the closest 24, sixteen form one network shape and eight form another. To see which assumptions distinguish them, inspect the regional driver differences and both representative days. To run a sensitivity, change NSW demand on the second scenario and compare the resulting curves and donor counts.

1. Select a reference date for each scenario. Adopting a date specifies all 25 regional driver paths. Compare different dates or start with the same day twice and change one assumption. The clock uses fixed UTC+10. Period 1 ends at 00:30 and period 48 at the following midnight.
2. Choose the southern grid, QNI operating condition and outage requirement. A named set means observed invocation during the day. If compatible examples are scarce, inspect their dates and differences. A broader search is an explicit choice.
3. Adjust regional paths using empirical P20/P50/P80 clock profiles, numeric values or the upload template. Regional demand already reflects rooftop PV. Available grid wind and solar use the unconstrained intermittent generation forecast in the physical dispatch record. Regional available generation is AEMO's total. A unit assumption additionally specifies its composition.
4. Add a DUID, station, electrical group or stored-energy profile where coverage permits. Cleared MW specifies realised output. Dispatch availability can incorporate offered capacity and the unconstrained generation forecast for semi-scheduled units. Missing observations disqualify a donor day for that control.
5. Inspect simultaneous regional prices and signed link flows. Native downloads include signed bounds, headroom, reported setters, reconstructed equation versions and DUID evidence where available. Parallel assets can contribute to one directional SRA pool. Adding their displayed pooled cash would count the same dollars twice.

The descriptive search uses whole days within 45 calendar days of the requested time of year, excluding the reference day. Driver distances use historical interquartile ranges with scaling floors. Typical-shape frequencies require 20 qualifying days and, for a named outage, five independently linked episodes among the selected neighbours. The displayed frequencies describe those neighbours. Seasonal prevalence for quarter valuation is measured separately.

## Replay a change or value a delivery quarter

The replay tab uses dated five-minute energy offers, regional balances, loss curves, network equations and unit limits. The control panel specifies which quantities stay fixed, including FCAS awards. The baseline gate requires maximum errors of $10/MWh across the five regional prices and 35 MW across freely dispatched links. The outage experiment releases one documented bound. Future PEC transfers are modelled sensitivities under the dated network assumptions.

The quarterly view samples contiguous seven-day multi-region blocks. Change fundamental weights or supply a target quarterly prevalence for a selected group of daily analogues. Inspect the base prevalence, effective block count, expected payout and range. The November commissioning sensitivity extrapolates a short sample under the loop rule. Historical AEMO settlements and computed cash use separate fields.

The auction-origin research uses a 28-day maturity proxy for settled training quarters. Historical downloads contain retrospective revisions. The full feature contract lacks verified receipt at historical auction time. Compare the seasonal, prior-tranche and clearing-price benchmarks on matched rows. The target is gross payout per unit before desk costs and risk premia.

## Rebuild and verify

```powershell
python -m nemic.congestion build
python -m nemic.congestion verify
python -m pytest -q
```

Individual stages include `prepare`, `units`, `northern`, `quarter`, `evaluate`, `benchmarks`, `replay` and `report`. Use `report` for presentation-only changes. The full build expects the upstream valuation, conditional-regime, NOS, PEC and February case archives described in the [project map](../../README.md). Targeted downloads fill historical price, weather and settlement gaps. Generated native panels and compiled cases stay under `data/forecast_experiments/congestion_drivers/`. Run `python -m nemic.congestion status` to inspect the stage ledger.

The [evidence directory](../../reports/congestion_drivers/evidence/) contains high/low driver comparisons, 48-period response curves, chronological fold counts, seasonal and period scores, structural-transfer checks, replay source hashes, settlement reconciliation and matched auction results. Driver contrasts pair high and low days within grid era, season and day type while matching the other regional inputs. Later-era tests compare earlier and contemporary donors on the same recent days.

The [target selection table](../../reports/congestion_drivers/evidence/day_method_selection.csv) chooses a reference separately for spread and flow in each chronological fold. Replacing a simpler method requires a reduction in selection-period mean absolute error exceeding one standard error of the paired weekly differences. The evaluation columns score that frozen choice on later days. The [northern transfer comparison](../../reports/congestion_drivers/evidence/day_northern_transfer.csv) compares earlier and contemporary grid eras at the same documented QNI configuration. A second contemporary reference allows any northern state on those same dates.

Local interfaces are `GET /api/catalog`, `GET /api/day/<date>/inputs`, `GET /api/day/<date>/intervals?link=VNI`, and JSON `POST` to `/api/day`, `/api/replay` and `/api/quarter`. Download a complete scenario from the form for the exact request schema. The study uses a separate research contract from the saved QNI/VNI bundles and production routing.
