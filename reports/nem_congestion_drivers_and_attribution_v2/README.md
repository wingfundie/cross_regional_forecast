# NEM Interconnector Congestion Drivers and Settlement Residue Attribution (Flagship v2)

Self-contained institutional research report and interactive analytics suite examining physical congestion drivers, five-region cross-border coupling, constraint mechanics, battery-era price formation, and Settlement Residue Auction (SRA) valuation across all six NEM interconnectors and Project EnergyConnect (2021 Q4 to 2026 Q2).

## Primary Deliverables

- **Interactive Offline Flagship Report:** [`NEM_Congestion_Drivers_and_SRA_Attribution_v2.html`](./NEM_Congestion_Drivers_and_SRA_Attribution_v2.html) (pure Plotly + server-side KaTeX + inline SVG schematic + 2 client-side interactive labs, `< 8 MB`, zero external network dependencies)
- **Clean Companion Markdown:** [`NEM_Congestion_Drivers_and_SRA_Attribution_v2.md`](./NEM_Congestion_Drivers_and_SRA_Attribution_v2.md)
- **Provenance & SHA-256 Manifest:** [`report_manifest.json`](./report_manifest.json)
- **Audited Evidence Tables:** [`evidence/`](./evidence/)

## Key Upgrades Delivered Over Frozen Baseline v1

1. **U1 · Eliminated Unknown-State Poisoning:** Unifies standing constraint metadata across all seven local standing repositories, eliminates cross-direction version poisoning, and recognises AEMO-named operational setters (ROC, FCAS, MNSP envelopes with headroom <= 5 MW). Overall five-minute unknown intervals fall from **56.83%** in v1 to **0.02%** in v2 (0.00% on 10 of 12 routes, zero slack dual false positives), residual unknown cash across all six regulated SRA directions drops to **A$0.0m**, and all 152 direction-quarters reconcile to machine precision (`< A$0.01`).
2. **U2 · Repaired Inland Solar & Calipered Matching:** Replaces the setter-filtered NW VIC solar routine (18 usable hours in v1) with unconditional unit availability telemetry across the NW VIC solar cluster and replaces exact topology-string matching with structured NOS outage indicators and calipered block matching audited for post-match balance (`max |SMD| <= 0.15`) and 7-day block bootstrap 95% CIs.
3. **U3–U5 · Four-Layer Cross-Regional Driver Engine & Shapley Dominance:** Evaluates 10 drivers across 12 routes and 4 unified outcomes (binding share, flow, regional spread, settled pool cash) with strict chronological Discovery (`Sep 2024–Jun 2025`) versus Replication (`Sep 2025–Jun 2026`) verification, out-of-sample multivariate permutation dominance, and 2D joint-regime stress surfaces.
4. **U6–U7 · Cross-Report Integration & SRA Bid Stacks:** Integrates audited evidence from Congestion Drivers, Constraint Pressure Atlas v2, Outage Risk Handbook v2, Inter-Regional Valuation v3, and PEC v2, absorbs non-duplicate insights from v1 appendices (BESS/hydro price setters, scarcity bands, cap-strip hedging, ERC0386 loop), and aggregates all 21 local SRA auction bid-stack archives (215,908 bid rows across 22 auctions).
5. **U8–U11 · Named Virtual Barrels HTML & Two Client-Side Interactive Labs:** Organised into four shared borders (Northern Border, Central Spine, Southern Ring + EnergyConnect, Bass Strait) with 14 pure-Plotly exhibits, Lab 1 (Cross-Regional Driver Matrix Explorer), and Lab 2 (Five-Minute Event Replay Lab across 20 dated NEM episodes).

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
