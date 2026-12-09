# Congestion attribution v1: handoff

## What was done

All seven stages ran on the full window, 2021-10-01 to 2026-06-30. The revised report uses the same settlement and dispatch history. It follows the five-minute cash calculation through the observed stack and regional portfolios to a quarter-level view and a specified cap trade.

- The registry, dispatch, setter and context stages produced a dated DUID registry, 57 months of hourly unit dispatch, 57 months of NEMDE setters and daily gas, monthly coal, quarterly LGC and 21 dated events. [`decisions.tsv`](decisions.tsv) records each acceptance.
- The analysis stage reconciles band cash to the settlement ledger and the swap = clipped + cap-cap identity in all 152 direction-quarters.
- The [report](../../reports/congestion_attribution_v1/report.html) now separates the exact swap identity from a unit hedge, measures concentration in paying intervals, attributes successive cash changes, and rebuilds the April–June sensitivity after leaving each delivery out. Source-linked tables carry counts, units and assumptions.
- `nemic/attribution/verify.py` checks the manifest, the offline page, anchors, links and cited evidence.
- Browser QA screenshots at 1440 px and 390 px sit in `data/congestion_attribution_v1/qa/`, which Git ignores.

## What the report concludes

- Cap-band intervals carry about half of QLDNSW and VICSA residue. VICNSW earns about 92% of its residue in the energy band outside 2022.
- The assumed fuel-cost merit order matches the NEMDE setter technology in 20% to 60% of mainland setter weight. Batteries became the most frequent setter in every mainland region by 2026Q2, and the stack has no battery tier.
- Day-blocks whose flow follows the regional cost ranking earn most of the NSW import residue even though the ranking explains the setter poorly.
- A 50% rise in NSW gas or cap evenings moves QLDNSW value mainly through the cap band and moves VICNSW little.
- Holding the unit and selling the destination-minus-origin cap spread pays the destination excess and receives the origin excess. The quarter chapter puts both legs in dollars at a specified MW per unit, including origin-only scarcity, joint scarcity and destination-only scarcity with little flow. No quoted premiums enter this settlement comparison.

## Where to pick up

- To change analysis prose or figures, edit the corresponding module under `nemic/attribution/chapters/`, then run `python -m nemic.attribution report` and `python -m nemic.attribution verify`. Do not rerun acquisition.
- To change an analysis table, edit the analysis modules, run `python -m nemic.attribution analysis --skip-bands`, then the report and verify stages.
- `nemic/attribution/chapters/__init__.py` sets chapter order. Exhibits and references are numbered when rendered. After changing downloadable evidence, refresh the inventory with `python -m nemic.attribution package --no-zip` while the original package record is present; the input archives have not changed.

## Open decisions

- Whether to download offer data. Offers would replace assumed costs, let the stack price batteries and hydro, and address the weakest result, evening setter agreement. [`BID_DATA_PLAN.md`](BID_DATA_PLAN.md) holds the gate.
- Whether to add an issue-time view of state frequencies. The report values states on realised conditions. A forward valuation needs frequencies from information available at the trade date.
- Whether to mark the energy-band and cap-cap values against ASX swap and cap prices. The repository holds no futures data.
- Whether the EnergyConnect loop period needs its own state classes once a full settled loop quarter exists.

[`DATA_EXTENSIONS.md`](DATA_EXTENSIONS.md) expands each open decision into the data it needs, the analysis it allows and the report exhibits it changes.
