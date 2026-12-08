# Congestion attribution v1: handoff

## What was done

All seven stages ran on the full window, 2021-10-01 to 2026-06-30. The report stage reads cached evidence and the analysis panels and writes one document with 33 numbered exhibits.

- The registry, dispatch, setter and context stages produced a dated DUID registry, 57 months of hourly unit dispatch, 57 months of NEMDE setters and daily gas, monthly coal, quarterly LGC and 21 dated events. [`decisions.tsv`](decisions.tsv) records each acceptance.
- The analysis stage reconciles band cash to the settlement ledger and the swap = clipped + cap-cap identity in all 152 direction-quarters.
- `nemic/attribution/report.py` renders `reports/congestion_attribution_v1/report.md` and `report.html` with the congestion-drivers document builder, Plotly converter and institutional stylesheet. It writes ten `report_*.csv` aggregates so every number in the text cites a committed file.
- `nemic/attribution/verify.py` checks the manifest, the offline page, anchors, links and cited evidence.
- Browser QA screenshots at 1440 px and 390 px sit in `data/congestion_attribution_v1/qa/`, which Git ignores.

## What the report concludes

- Cap-band intervals carry about half of QLDNSW and VICSA residue. VICNSW earns about 92% of its residue in the energy band outside 2022.
- The assumed fuel-cost merit order matches the NEMDE setter technology in 20% to 60% of mainland setter weight. Batteries became the most frequent setter in every mainland region by 2026Q2, and the stack has no battery tier.
- Day-blocks whose flow follows the regional cost ranking earn most of the NSW import residue even though the ranking explains the setter poorly.
- A 50% rise in NSW gas or cap evenings moves QLDNSW value mainly through the cap band and moves VICNSW little.
- A cap-cap hedge (hold the SRA, sell the cap-cap spread) leaves three residual risks: joint scarcity, destination-only scarcity with little qualifying flow, and the energy-band cash the hedge never touches. Origin-only scarcity pays the hedger. Exhibit 30 measures each.

## Where to pick up

- To change text or charts, edit `report.py` and run `python -m nemic.attribution report` and then `verify`. Do not rerun acquisition.
- To change an analysis table, edit the analysis modules, run `python -m nemic.attribution analysis --skip-bands`, then the report and verify stages.
- Section order and numbering follow the function calls in `render()`. Sources are numbered in order of first citation.

## Open decisions

- Whether to download offer data. Offers would replace assumed costs, let the stack price batteries and hydro, and address the weakest result, evening setter agreement. [`BID_DATA_PLAN.md`](BID_DATA_PLAN.md) holds the gate.
- Whether to add an issue-time view of state frequencies. The report values states on realised conditions. A forward valuation needs frequencies from information available at the trade date.
- Whether to mark the energy-band and cap-cap values against ASX swap and cap prices. The repository holds no futures data.
- Whether the EnergyConnect loop period needs its own state classes once a full settled loop quarter exists.

[`DATA_EXTENSIONS.md`](DATA_EXTENSIONS.md) expands each open decision into the data it needs, the analysis it allows and the report exhibits it changes.
