## Appendix B. Data Lineage, Relocated Schemas, and Reproducibility

To keep body chapters focused on physical and financial mechanics, technical table layouts, repository boundaries, and rebuild commands are consolidated here. All raw archives and fitted local datasets remain outside version control; compact aggregate evidence tables, source code, tests, manifests, and deliverables are committed cleanly.

### B.1 Repository architecture and baseline preservation

Flagship v2 is engineered as a standalone analytical package and report directory. The frozen v1 baseline report and its source modules remain completely untouched so historical audit trails and regression tests stay reproducible.

```text
nemic/attribution/v2/
  __init__.py          Shared route order, four-border map, Discovery/Replication splits
  binding_repair.py    U1 standing-table union, two-tier binding recovery, exact cash recon
  cross_regional.py    U2/U3/U5 5-region hourly panel, fixed inland solar, calipered engine, permutation importance
  sra_and_replays.py   U4/U6/U7 215,908 SRA bid stack aggregation, cross-report merge, 20 replays
  runner.py            End-to-end analytics runner writing compact evidence CSVs + JSONs

reports/nem_congestion_drivers_and_attribution_v2/
  NEM_Congestion_Drivers_and_SRA_Attribution_v2.html   Named self-contained offline flagship HTML
  NEM_Congestion_Drivers_and_SRA_Attribution_v2.md     Named clean companion Markdown report
  charts.py                                            14 pure-Plotly white-canvas exhibits
  explorers.py                                         Inline SVG map + Interactive Labs 1 and 2
  build_html.py                                        Virtual Barrels HTML/KaTeX/manifest builder
  qa_report.cjs                                        Offline Playwright desktop/mobile QA gate
  report_manifest.json                                 SHA-256 hashes of deliverables, CSVs, and code
  evidence/                                            Compact audited CSVs and headline numbers
```

### B.2 Primary AEMO MMS and local laboratory data sources

```text
1. Five-Minute Interconnector & Constraint Telemetry (Sep 2024 - Jun 2026, 22 months):
   - Source tables: DISPATCHINTERCONNECTORRES, DISPATCHCONSTRAINT, DISPATCHPRICE, DISPATCHLOAD
   - Standing union: SPDINTERCONNECTORCONSTRAINT + GENCONDATA across all 7 local standing stores
   - Sample size: 192,384 five-minute intervals x 12 directional routes = 2,308,608 rows

2. Inter-Regional Settlement Residue Pools (Oct 2021 - Jun 2026, 57 months / 19 quarters):
   - Source tables: SETIRSURPLUS / directional metered pool ledgers across 8 directions
   - Reconciliation: 152 direction-quarters matched to machine precision (max diff 4.47e-08 AUD)

3. SRA Auction Bid Stacks (22 auctions, 264 contracts, 215,908 bid rows):
   - Source archive: data/valuation_v2/tables/RESIDUE_PRICE_FUNDS_BID/ (21 monthly/archive parquets)
   - Joined against: reports/interregional_valuation_research_v3/evidence/auction_panel.csv

4. Audited Sibling Flagship Evidence Integrated Locally:
   - reports/congestion_drivers/evidence/day_individual_drivers.csv
   - reports/constraint_pressure_atlas_v2/evidence/ (LHS/RHS/switch, DUID rent, 6x6 cascades, NRM)
   - reports/outage_risk_handbook_v2/evidence/ (697 NOS families, 109 N-1-1 pairs, calibration)
   - reports/interregional_valuation_research_v3/evidence/ (hedge effectiveness, auction panel)
   - reports/ic_forecasting_and_pec_v2/evidence/ (PEC coupling & ERC0386 loop settlement bridge)
   - reports/congestion_attribution_v1/evidence/ (BESS/hydro setters, scarcity bands, cap strips)
```

### B.3 Reproducible build and verification commands

```powershell
# 1. Recompute all v2 analytics, cross-regional contrasts, SRA bid stacks, and 20 replays
python -m nemic.attribution.v2.runner

# 2. Rebuild named Flagship v2 HTML, Markdown, and SHA-256 manifest from cached evidence
python reports/nem_congestion_drivers_and_attribution_v2/build_html.py

# 3. Enforce Virtual Barrels editorial prose standard (strict zero em-dash mode)
python .agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py `
  reports/nem_congestion_drivers_and_attribution_v2/chapters `
  reports/nem_congestion_drivers_and_attribution_v2/appendices --strict-emdash

# 4. Run offline Chromium Playwright QA (desktop 1440px, mobile 390px, Lab 1 & Lab 2 interaction)
node reports/nem_congestion_drivers_and_attribution_v2/qa_report.cjs

# 5. Execute repository unit and regression test suite
python -m pytest -q
```

### B.4 Model-stack governance and permitted claims

Consistent with laboratory governance, this report documents **retrospective physical attribution and historical SRA settlement valuation**. It does not claim to be a live operational dispatch forecast or an issue-time trading signal. Forward-looking congestion forecasting experiments remain strictly separated in the issue-time forecasting and EnergyConnect evaluation stack [R4], where every feature must satisfy verifiable issue-time and receipt-time availability.
