# NEM Interconnector Congestion Drivers and Settlement Residue Attribution (Flagship v2)

Self-contained institutional research report and interactive analytics suite examining physical congestion drivers, five-region cross-border coupling, constraint mechanics, battery-era price formation, and Settlement Residue Auction (SRA) valuation across all six NEM interconnectors and Project EnergyConnect (2021 Q4 to 2026 Q2).

## Primary Deliverables

- **Interactive Offline Flagship Report:** [`NEM_Congestion_Drivers_and_SRA_Attribution_v2.html`](./NEM_Congestion_Drivers_and_SRA_Attribution_v2.html) (pure Plotly + server-side KaTeX + inline SVG schematic + 2 client-side interactive labs, `< 8 MB`, zero external network dependencies)
- **Clean Companion Markdown:** [`NEM_Congestion_Drivers_and_SRA_Attribution_v2.md`](./NEM_Congestion_Drivers_and_SRA_Attribution_v2.md)
- **Provenance & SHA-256 Manifest:** [`report_manifest.json`](./report_manifest.json)
- **Audited Evidence Tables:** [`evidence/`](./evidence/)

## Key Upgrades Delivered Over Frozen Baseline v1

The report follows the incentive to exchange power through conditional restriction-release replays, signed dispatch limits, directional binding and the joint price-volume distribution that pays each instrument. The route-quarter table covers observed physical intervals from September 2024, so 2024 Q3 is partial. The fiscal evidence distinguishes settlement history, complete spells, partially classified borders and historical notional Basslink cash.

The matrix requires balance and support in both chronological samples and the pooled comparison. Outcome-specific gates cover binding, flow, spread and cash. The importance table contains normalized held-out permutation scores. Solar sensitivity uses three geographic definitions. Auction evidence distinguishes source and deduplicated records.

## Rebuild and Verification

```powershell
# Recompute v2 analytics and compact evidence CSVs
python -m nemic.attribution.v2.runner

# Rebuild named HTML, Markdown, and SHA-256 manifest from cached evidence
python reports/nem_congestion_drivers_and_attribution_v2/build_html.py

# Virtual Barrels prose linter (strict zero em-dash mode)
python .agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py `
  reports/nem_congestion_drivers_and_attribution_v2/chapters `
  reports/nem_congestion_drivers_and_attribution_v2/appendices --strict-emdash

# Offline Chromium Playwright QA (desktop 1440px, mobile 390px, Lab 1 & Lab 2 interaction)
node reports/nem_congestion_drivers_and_attribution_v2/qa_report.cjs
```
