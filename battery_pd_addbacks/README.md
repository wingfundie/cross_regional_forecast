# Battery Predispatch add-backs

This study measures how mainland NEM batteries changed the MW they offered at or below A$300/MWh between a selected lead time and dispatch. A positive value means more MW were offered by dispatch. A negative value means supply was withdrawn from that price range. The replay does not measure dispatched energy, state of charge or price impact.

## Run from the repository root

Use Python 3.11 with the repository dependencies, Matplotlib and pytest.

```console
python -m pip install -r requirements.txt "matplotlib>=3.6" pytest
python -m battery_pd_addbacks status
python -m battery_pd_addbacks run --no-ingest --output reports/battery_pd_trial
python -m battery_pd_addbacks verify --output reports/battery_pd_trial
```

Open `index.html` directly in a browser. The page embeds the calculator, battery and regional fleet explorer, six charts and ten CSV downloads. JavaScript drives the controls. The adjacent `REPORT.md` includes source links and uses the local `charts/` directory. Keep the whole folder together for verification.

- **Offline rebuild** uses prepared days, including compatible local files from the earlier rebidding study. Select a reproducible ending trading day with `--as-of YYYY-MM-DD`. The default is the newest prepared day. Use `--window-days N` to change the measurement period. On a fresh installation without the legacy warmup table, the cache must cover the label history plus the 28-day activity-screen warmup (`label_days + screen_warmup_days`, or `horizon_days` if longer) without gaps.
- **Live refresh** fetches available public NEMWEB inputs. The first command below prepares days without publishing. The second refreshes inputs and builds the report in one step. Use either workflow. An unavailable feed can delay the most recent complete day. Check the reported dates.

```console
python -m battery_pd_addbacks ingest --through 2026-12-20 --workers 2
python -m battery_pd_addbacks run --workers 2 --output reports/battery_pd_trial
```

`run`, `ingest` and `status` accept `--config FILE`. Paths in the configuration are relative to the repository root. The default report directory is `reports/battery_pd_addbacks_v1/`. Use a separate `--output DIR` for experiments. `verify` reads the default report unless given an output directory. It checks file sizes and SHA-256 digests, embedded assets, internal links, CSS units and strict Virtual Barrels lint.

A file lock serialises writers sharing a cache. A run builds and verifies a sibling staging directory before renaming the previous report aside and moving the new one into place. A failed replacement restores the old directory (if a forced termination interrupts between renames, the prior copy remains in the sibling `.<name>.previous-*` directory). A nonempty report with an absent or incompatible manifest or extra files needs `--overwrite-unversioned`. This replaces the whole directory. Preserve any files you need first.

## Interpret the results

Trading days start at 04:00 in fixed NEM time (UTC+10). Five-minute periods carry their end time. Relative leads count back from the interval start. The default comparison starts at 13:00 on the previous day (`D1_1300`). Unit-level registers (`battery_horizon_register.csv` and `commissioning_s0_assumptions.csv`) anchor `wave1_mw`, `add_mw`, `add_low_mw`, and `add_high_mw` at the 12:30 bid gate (`D1_1230`). Each lead already measures the change remaining until dispatch, so adding rows would count offers twice. Scenario labels (`low`, `central`, `high`) are ordered by full-peak mainland addition and do not guarantee ordered values at every individual region, horizon, or sparse price regime.

The label at the end of the rolling window describes the entire sample. Earlier study days exclude network-constrained intervals from labelling. The report discloses days without this screen. Washouts and spikes depend on the eventual clearing price. These are retrospective comparisons, and the percentiles describe historical variation.

## Update commissioning assumptions

Edit a copy of [the configuration](../configs/battery_pd_addbacks.json) and pass it to `run --config FILE --no-ingest`. Add an entry under `assumptions` keyed by the registered DUID. Choose `low`, `central` and `high` from S1 (early supply), S2 (late release), S3 (higher offers), S4 (FCAS-active) and S5 (mixed offers). Record the evidence category in `tier`, operator or site in `owner_note` and reasoning in `basis`.

An unlisted commissioning battery uses `default_assumption` and is flagged. Provisional units keep their earned group in all three scenarios. Measured units use their own offers. Each assigned group needs measured peers. Review the assumptions CSV and the report's register coverage after a change.

## Code and cache

`config.py` defines the shared bundle and table schemas. `ingest.py` prepares inputs, `replay.py` reconstructs standing offers, `classify.py` assigns groups and `analytics.py` builds the bundle and evidence. `charts.py`, `prose.py` and `html_report.py` consume that same bundle. The offline theme lives in `theme/`. `cli.py` coordinates publication and `manifest.py` verifies it.

Under `data/battery_pd_addbacks/`, `source/archives/` holds downloads and `state/sources/` records provenance. `daily/` holds prepared dispatch and price tables. `daily_horizons/` and `daily_statistics/` cache replay and classification inputs with JSON metadata. Use `run --no-ingest --force-replay` to rebuild horizon tables from local inputs. The earlier battery study and its published labels remain read-only.

```console
python -m pytest -q tests/test_battery_pd_addbacks_report.py
python -m pytest -q tests/test_battery_pd_addbacks_core.py
python -m pytest -q
```

The report tests write to temporary directories. For the optional audit comparison, set `BATTERY_PD_REFERENCE_BUNDLES` to the parent of the saved `2026-12-20/` directory. Without that override, the test looks for the local audit snapshot and skips if absent.
