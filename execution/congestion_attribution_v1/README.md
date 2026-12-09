# Congestion attribution v1

The corridor edition asks when a regional imbalance changed a particular interconnector's scheduled transfer, when the dispatch boundary moved instead, and what the corresponding directional pool earned. The physical-equation window is September 2024 to June 2026. October 2021 to June 2026 supplies five-minute flow, price and settlement context. EnergyConnect commissioning and regulated Basslink settlement are separate later populations.

This is historical research, not an issued forecast, physical transfer rating or estimate of an unconstrained trade. Read the [corridor protocol](CORRIDOR_PROTOCOL.md) for the primary contrasts, clocks, binding and replication gates. [`SPEC.md`](SPEC.md) and [`decisions.tsv`](decisions.tsv) document the previous edition's settlement and portfolio conventions.

## Read the report

Open the [offline report](../../reports/congestion_attribution_v1/report.html) or its [Markdown edition with static figures](../../reports/congestion_attribution_v1/report.md). Compare physical siblings on each shared border before reading the quarterly cash and hedge appendices. Each five-minute cash claim is made on the directional pool, not separately on each path.

Every number in the text cites a file under `reports/congestion_attribution_v1/evidence/`. Files named `report_*.csv` are aggregates written by the report stage. The other CSV files come from the analysis and acquisition stages.

## Rebuild

Run each stage from the repository root.

1. `python -m nemic.attribution registry` builds the dated DUID registry and retail shares.
2. `python -m nemic.attribution dispatch` streams monthly DISPATCHLOAD archives into hourly unit aggregates.
3. `python -m nemic.attribution setters` streams daily NEMDE NemPriceSetter files.
4. `python -m nemic.attribution context` collects gas, coal, LGC and dated events.
5. `python -m nemic.attribution analysis` writes the panels under `data/congestion_attribution_v1/panel/` and the evidence CSV files. It takes about four minutes. Add `--skip-bands` to reuse the residue bands.
6. `python -m nemic.attribution corridors --step all` runs the bounded sequential source, monthly panel and comparison stages. To resume, run `--step panel` or `--step compare` after the corresponding prerequisites. One writer owns the stage; completed dependency-addressed months are reused. Comparison freezes discovery before estimating replication.
7. `python -m nemic.attribution report` rebuilds both editions, figures, compact exhibit tables and the manifest from cached evidence. It downloads nothing.
8. `python -m nemic.attribution package --no-zip` updates the inventory against the existing archive record. `python -m nemic.attribution verify` then checks file identities, local links and research gates.

Stages 1 to 4 skip completed months. For presentation-only changes rerun the report, inventory and verification stages, not the archive extraction. The report manifest also hashes local inputs that Git does not track.

## Find and restore the data

[`DATA_INVENTORY.md`](DATA_INVENTORY.md) lists every dataset the study reads or writes, with its contents, columns, coverage, original source, the command that makes it and where to get a copy. [`data_inventory.csv`](data_inventory.csv) lists every file with its rows, coverage and SHA-256. [`data_sources.csv`](data_sources.csv) lists every external file the study downloaded, with its URL, bytes, SHA-256 and retrieval time.

The data under `data/` stays out of Git. Two zips on the [previous edition's data release](https://github.com/wingfundie/cross_regional_forecast/releases/tag/congestion-attribution-v1-data) hold its original study and upstream inputs. Neither ZIP represents the complete corridor dataset. For this edition use the inventory to locate the separately acquired source archives and monthly checkpoints, and inspect the recorded external hashes before reusing or reacquiring them.

## Offer data

[`BID_DATA_PLAN.md`](BID_DATA_PLAN.md) describes the bid and offer download that would replace assumed fuel costs with offered prices. It includes a decision gate before the 100 to 150 GB backfill.

## Extend the study

[`DATA_EXTENSIONS.md`](DATA_EXTENSIONS.md) ranks the datasets that would most improve the study, such as ASX futures, offers, issue-time forecasts and longer history. For each it says what new analysis the data allows, which report exhibits it improves and how to add it to the pipeline.
