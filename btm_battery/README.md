# NEM behind-the-meter battery fleet model (v2.0)

Estimate aggregate behind-the-meter (BTM) residential and small-commercial battery charge, discharge, state of charge, and counterfactual incremental demand response across all five National Electricity Market regions (`NSW1`, `QLD1`, `VIC1`, `SA1`, `TAS1`) at 30-minute and 5-minute resolution.

## Quick start

Run the CLI on a recent 5-minute peak event in New South Wales with matched `$80/MWh` counterfactual incremental demand response:

```powershell
python -m btm_battery estimate --region NSW1 --start "2026-10-12 00:00" --end "2026-10-12 23:55" --resolution 5min --scenario baseline --incremental-dr
```

Run the strictly forecast-valid Mode B receding-horizon MPC (`m2_issue_time_mpc`, half-hourly, driven by archived AEMO `PREDISPATCHPRICE` vintages with `receipt_time < delivery_time`):

```powershell
python -m btm_battery estimate --region NSW1 --start "2026-01-09 00:30" --end "2026-01-12 23:30" --resolution 30min --model m2_issue_time_mpc
```

Call the Python API from your own script:

```python
from btm_battery import ScenarioSpec, estimate_btm, get_demand_response_curve

res = estimate_btm(
    region="NSW1",
    start="2026-10-12 00:00",
    end="2026-10-12 23:55",
    scenario="baseline",
    resolution="5min",
    include_incremental_dr=True,
)
print(res.summary)
cols = [
    "time", "rrp", "net_mw_low", "net_mw_central", "net_mw_high",
    "passive_net_mw", "vpp_net_mw", "incremental_dr_mw", "soc_frac_central",
]
print(res.intervals[cols].head())

dr_df = get_demand_response_curve(region="NSW1", month="2026-11")
```

Note on uncertainty columns. Columns `net_mw_low`, `net_mw_central`, and `net_mw_high` (and `soc_frac_low`, `soc_frac_central`, `soc_frac_high`) are structured parametric sensitivity ranges propagating fleet capacity and VPP share bands. Legacy column aliases `net_mw_p10`, `net_mw_p50`, `net_mw_p90` and `soc_frac_p10`, `soc_frac_p50`, `soc_frac_p90` are retained for backward compatibility and should not be interpreted as empirically calibrated prediction intervals.

Query the simulator-unified demand-response function `E[discharge MW | price, hour, SoC, temperature]`:

```powershell
python -m btm_battery dr-curve --region NSW1 --hour 18 --temp 38 --soc 0.50
```

Inspect reconciled month-end fleet capacity:

```powershell
python -m btm_battery fleet --region ALL --month 2026-11
```

## Model families and information regimes

Keep Mode A (historical simulation) and Mode B (strictly issue-time forecasting) distinct when citing results:

- `m1_rule` (default Mode A historical simulator). Causal three-tier heterogeneous VPP (`35%` dynamic `$140+/MWh`, `45%` retail event `$300+/MWh` with pre-evening hold, `20%` high-reserve `$1,000+/MWh`) plus passive self-consumption and TOU arbitrage. Evaluates on realised spot prices with zero lookahead.
- `m2_issue_time_mpc` (Mode B strictly forecast-valid). Receding-horizon LP model predictive controller stepping through 87,600 archived AEMO `PREDISPATCHPRICE` vintages (`receipt_time < delivery_time`, `2025-12` to `2026-11`, 30-minute resolution) with identical `$42/MWh` cycle cost and 48-hour warmup.
- `m2_optim` (ex-post LP upper bound). Uses realised 7-day price blocks damped toward a causal 28-day rolling diurnal price expectation. Represents an ex-post arbitrage ceiling, not a live forecast.
- `m4_hybrid` (ex-post hybrid). Blends `45%` `m2_optim` LP with `55%` `m1_rule` dispatch, calibrated on training history (`<= 2025-11-30`).
- `m3_stat` (top-down diagnostic). Weather, calendar, and rooftop PV demand-residual regression on `TOTALDEMAND` (without double-deducting `bdu_load_mw`). Serves as an empirical capacity-scaling diagnostic rather than a standalone physical simulator.

## Presets and custom scenarios

Built-in scenarios passed to `--scenario` or `estimate_btm(..., scenario=...)`:

- `baseline`. Reconciled month-end fleet capacity, regional VPP and TOU shares, observed NEM spot prices.
- `high_vpp`. 50% VPP orchestration share across the region.
- `passive_only`. 0% VPP and 0% TOU share (100% passive solar self-consumption counterfactual).
- `high_fleet`. 1.25x installed capacity stress case.
- `fleet_180pct_stress`. 1.80x capacity stress case with +12 percentage points VPP share (a parametric stress scenario, not a calendar 2028 forecast).

Pass a `ScenarioSpec` dataclass to test arbitrary capacity multipliers, VPP or TOU share overrides (jointly validated so `vpp_share + tou_share <= 1.0`), price multipliers, round-trip efficiencies, or SoC limits.

## Reproduce the full pipeline

Run the master end-to-end runner from the repository root (supports `--from-stage` for targeted restarts):

```powershell
python btm_battery/scripts/run_all.py
```

Or run each of the nine stages individually in order:

1. Download Clean Energy Regulator postcode battery, voluntary historical, and rooftop solar files:
   `python btm_battery/scripts/fetch_fleet_data.py`
2. Build reconciled month-end regional fleet tables, CER rooftop PV denominator, and assumption decomposition:
   `python -m btm_battery.fleet`
3. Build the contiguous 39-month 30-minute panel, causal 5-minute panel, and AEMO `TOTALDEMAND` identity audit:
   `python -m btm_battery.scripts.build_market_data`
4. Attach AEMO Lack of Reserve (`MARKETNOTICEDATA`) flags:
   `python -m btm_battery.scripts.fetch_lor_notices`
5. Fetch archived AEMO MMSDM `PREDISPATCHPRICE` vintages (`2025-12` to `2026-11`) for Mode B issue-time replay:
   `python -m btm_battery.scripts.fetch_predispatch_vintages`
6. Run chronological validation, Pareto scorecard, matched Q2/Q3 QED proxies, Jan 2026 PRR audit, time-aligned incremental DR, corrected capacity-scaling block bootstrap, and Mode B MPC benchmark:
   `python -m btm_battery.validation`
7. Run the fresh 5-minute CLI smoke proof on `NSW1 2026-10-12`:
   `python -m btm_battery estimate --region NSW1 --start "2026-10-12 00:00" --end "2026-10-12 23:55" --resolution 5min --scenario baseline --incremental-dr --out data/btm_battery/models/cli_proof_nsw1_20261012_5min.csv`
8. Generate the self-contained offline HTML report, `manifest.json`, and 18 CSV evidence tables:
   `python -m btm_battery.report`
9. Run the automated regression test suite:
   `python -m pytest -q tests/test_btm_battery.py`

## Repository artifacts

- `btm_battery/fleet.py`. Cross-source month-end capacity reconciliation, CER rooftop PV capacity table, and single-factor assumption decomposition.
- `btm_battery/models.py`. M1 three-tier causal rule simulator, M2 LP solver (`_highspy._core` C++ core), M3 top-down residual model, M4 hybrid, counterfactual incremental DR, and simulator-unified DR curve.
- `btm_battery/forecast_replay.py`. Mode B strictly issue-time receding-horizon MPC using archived AEMO `PREDISPATCHPRICE` vintages and equal-cost perfect-foresight benchmark.
- `btm_battery/validation.py`. Zero-leakage chronological train (`2023-09` to `2025-11`) and held-out test (`2025-12` to `2026-11`) validation suite.
- `btm_battery/api.py` and `btm_battery/cli.py`. Packaged `estimate_btm(...)` API and CLI runner with strict input and grid completeness guards.
- `btm_battery/report.py`. Generates `reports/btm_battery/NEM_BTM_Battery_Fleet_Report.html` (10 embedded offline Plotly charts, provenance badges, v1-to-v2 audit delta) and `reports/btm_battery/manifest.json`.
- `btm_battery/scripts/`. All five reproducible data pull and orchestration scripts (`fetch_fleet_data.py`, `build_market_data.py`, `fetch_lor_notices.py`, `fetch_predispatch_vintages.py`, `run_all.py`).
- `btm_battery/DATA_DICTIONARY.md`. Exact schemas for every cached parquet and JSON audit under `data/btm_battery/`.
- `btm_battery/DATA_LEDGER.md`. Running download and on-disk storage budget ledger (hard cap 5,000 MB).
- `btm_battery/LITERATURE_REVIEW.md`. Academic, AEMO, CSIRO, regulator, and industry methods review with verified citations.
- `btm_battery/ASSUMPTIONS_LOG.md`. Numbered assumption register with sensitivity ranges.
- `btm_battery/V2_UPGRADE_NOTES.md`. Full audit resolution matrix mapping v1 critiques C1 through C13 to v2 code, data, and test fixes.
- `btm_battery/RUN_LOG.md` and `btm_battery/decisions.tsv`. Execution checkpoints and append-only decision trail.
