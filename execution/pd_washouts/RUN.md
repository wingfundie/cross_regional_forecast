# December 2026 pre-dispatch washouts

The study compares the first complete next-day AEMO pre-dispatch run with the six native prices in each delivery for NSW1 and QLD1. It covers the seven NEM trading days from 5 through 11 December. See [the stage contract](CONTRACT.md) for the record definitions. This is a retrospective study with a fixed sample. No live forecast or dispatch replay is fitted.

## Run from the repository root

Python 3.11 or later is sufficient for this package. Place the original ZIPs listed in the run's source inventory under one directory. The coordinator defaults to the local Downloads directory. The index of source URLs belongs at `data/pd_washouts/nemweb_urls.txt`. It defines the expected issues, including missing files. Keep the index and the original ZIPs together with the checkpoints.

```powershell
python -m pd_washouts.run --stage status
python -m pd_washouts.run --stage all --folder "$env:USERPROFILE\Downloads"
python -m unittest discover -s tests -p 'test_washout*.py'
python -m pytest -q
```

Check the live process and status before resuming. A file lock prevents a second owner. The lock file can remain after normal exit. The append-only stage history is in `data/pd_washouts/events.jsonl`. A day checkpoint is eligible for reuse when its key and digest still match. Use the same folder and source index for the whole run.

| Stage | Result |
| --- | --- |
| `prices` | Hash the files, read native prices and freeze the marked deliveries and controls. |
| `bids` | Reuse the matching ledger and resolve each day's offers, tracker identities and six dispatch intervals. |
| `finish` | Validate the frozen inputs and all seven bid checkpoints. Compare regional solutions and links, render the reports and verify the archive. |
| `report` | Rebuild from existing price, offer and network results for presentation changes. |
| `all` | Run the stages in order and reuse any compatible evidence. |

The default run stops on missing required sources. Use `--allow-partial` to retain incomplete revision paths or unavailable dispatch solution files. All first-run and realised prices and all required offer products must still be present. A partial result is labelled explicitly. When new source files become available, run `all` to regenerate affected checkpoints. A report-only rebuild cannot ingest new observations.

## Evidence and interpretation

Unpack `Study.zip` and open `index.html` locally. The explorer works offline. The report, explorer and evidence archive are also available separately. The manifest lists SHA-256 digests for the outputs and code. The evidence ZIP includes the source hashes, missing filenames, full price ledger, full daily unit history, regional solutions, paired comparisons and compact CSV tables.

- `week.csv`, `daily.csv` and `blocks.csv` reconcile the price and cap results. Each five-minute payout is the positive amount above $300 divided by 12, per MW. Each half-hour forecast contributes half of its positive excess above the same strike.
- `exceedances.csv` covers only first-run prices strictly above $300. Timing is withheld on incomplete paths. The first repricing is the earliest verified prospective downward crossing after the first issue among matched generators with a net release by interval six. The ordering requires a supported sustained reversal and observed crossings for every releasing unit. A crossing can subsequently reverse.
- `event_days.csv` and `event_portfolios.csv` use means over covered deliveries. `portfolios.csv` sums observations across all marked deliveries. The same unit can appear repeatedly. First and peak anchors must be read separately.
- `pairs.csv` and `contrast.csv` retain identical generation units in each event-control pair. A quiet clock interval may be used more than once. This descriptive comparison does not identify a causal effect.
- `movements.csv` contains the reduced comparison fields and eligibility decision. The seven `units_*.json.gz` files retain all movements, revisions, bid stacks and issues, including unverified records. Use the unit-level availability and dispatch fields to distinguish offered volume, available volume and cleared targets.
- `fundamentals.csv`, `links.csv` and `network.json.gz` contain the matched regional and network observations. Positive relief means lower demand, higher semi-scheduled wind and solar availability or greater net imports. AEMO solution limits do not measure maximum secure transfer capability.
- `price_ledger.json.gz` is the frozen selection evidence. For coverage-adjusted outcomes and peak metrics use the published block and tier tables. File header times are publication proxies. Actual historical receipt times were unavailable.

The study leaves dollar attribution to individual bidders unresolved. Such attribution would require a validated dispatch counterfactual. No trading P&L, commercial motive or contemporary portfolio ownership is inferred.
