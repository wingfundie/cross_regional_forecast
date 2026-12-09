# Congestion attribution v1

This study explains interregional flow, price separation and settlement residue in the NEM from observable regional drivers. The drivers are the regional generation stack and its NEMDE price setters, coal, gas and LGC costs, and gentailer portfolio positions. The window is five-minute intervals ending 2021-10-01 00:05 to 2026-07-01 00:00, fixed NEM time. Residue, swap spreads and SRA cash are split at A$300/MWh so the cap-cap leg can be valued separately.

The study is historical research with comparable days. It fits no forecasting model and uses no futures prices. [`SPEC.md`](SPEC.md) holds the settled decisions and data contracts. [`decisions.tsv`](decisions.tsv) records what was accepted at each stage.

## Read the report

Open the [offline report](../../reports/congestion_attribution_v1/report.html) or its [Markdown edition with static figures](../../reports/congestion_attribution_v1/report.md). Start with the five-minute settlement example, then follow the cash through regional generation, transfer and portfolio positions to the April–June NSW comparison. Interactive figures support hover and zoom; heatmaps and more complex layouts are embedded images.

Every number in the text cites a file under `reports/congestion_attribution_v1/evidence/`. Files named `report_*.csv` are aggregates written by the report stage. The other CSV files come from the analysis and acquisition stages.

## Rebuild

Run each stage from the repository root.

1. `python -m nemic.attribution registry` builds the dated DUID registry and retail shares.
2. `python -m nemic.attribution dispatch` streams monthly DISPATCHLOAD archives into hourly unit aggregates.
3. `python -m nemic.attribution setters` streams daily NEMDE NemPriceSetter files.
4. `python -m nemic.attribution context` collects gas, coal, LGC and dated events.
5. `python -m nemic.attribution analysis` writes the panels under `data/congestion_attribution_v1/panel/` and the evidence CSV files. It takes about four minutes. Add `--skip-bands` to reuse the residue bands.
6. `python -m nemic.attribution report` rebuilds both editions, figures, compact exhibit tables and the manifest from the restored study and upstream inputs. No fit or download is needed.
7. `python -m nemic.attribution verify` checks every manifest hash, confirms that `report.html` loads no network resource, and resolves every anchor, local link and cited evidence file.

Stages 1 to 4 skip completed months. If you change only report text or charts, run stages 6 and 7.

The manifest hashes local inputs that Git does not track: the panels, the month meta files and `setter_confusion_before_minload.csv`. On a checkout without `data/congestion_attribution_v1/`, either restore the release zips described below or run stages 1 to 5 before `verify`.

## Find and restore the data

[`DATA_INVENTORY.md`](DATA_INVENTORY.md) lists every dataset the study reads or writes, with its contents, columns, coverage, original source, the command that makes it and where to get a copy. [`data_inventory.csv`](data_inventory.csv) lists every file with its rows, coverage and SHA-256. [`data_sources.csv`](data_sources.csv) lists every external file the study downloaded, with its URL, bytes, SHA-256 and retrieval time.

The data under `data/` stays out of Git. Two zips on the GitHub release [`congestion-attribution-v1-data`](https://github.com/wingfundie/cross_regional_forecast/releases/tag/congestion-attribution-v1-data) hold it: the study data and the upstream inputs from earlier studies. Extract both at the repository root. `python -m nemic.attribution package` rebuilds the zips and regenerates the three inventory files.

## Offer data

[`BID_DATA_PLAN.md`](BID_DATA_PLAN.md) describes the bid and offer download that would replace assumed fuel costs with offered prices. It includes a decision gate before the 100 to 150 GB backfill.

## Extend the study

[`DATA_EXTENSIONS.md`](DATA_EXTENSIONS.md) ranks the datasets that would most improve the study, such as ASX futures, offers, issue-time forecasts and longer history. For each it says what new analysis the data allows, which report exhibits it improves and how to add it to the pipeline.
