## Appendix C. Audited Source Register and Future Extension Roadmap

All external institutional references (`[S01]`–`[S07]`) and companion laboratory flagship reports (`[R1]`–`[R5]`) cited across this report are registered below.

### C.1 Institutional and regulatory sources

[S01] Australian Energy Market Operator (AEMO), National Electricity Market Market Management System (MMS) Data Model and Historical Archive (`DISPATCHINTERCONNECTORRES`, `DISPATCHCONSTRAINT`, `DISPATCHPRICE`, `DISPATCHLOAD`, `GENCONDATA`, `SPDINTERCONNECTORCONSTRAINT`), October 2021 to June 2026.

[S02] AEMO, Constraint Formulation Guidelines and NEMDE Linear Programme Dispatch Documentation, detailing generic constraint LHS/RHS architecture, interconnector coefficients, and operational ramp/FCAS constraint conventions.

[S03] AEMO, Settlement Residue Auction (SRA) Rules, Auction Information Pack, and Negative Residue Management (NRM) Procedure, covering directional residue pooling, auction tranches, and counter-price clamping triggers.

[S04] Australian Energy Regulator (AER), Basslink Conversion to a Prescribed Transmission Service (Regulated Interconnector Determination), governing the transition of Basslink into the regulated transmission framework from 2026 Q3.

[S05] Australian Energy Market Commission (AEMC), Final Determination ERC0386: Inter-Regional Settlement Residue Arrangements for Looped Transmission Networks, establishing the settlement allocation bridge for Project EnergyConnect across the SA–VIC–NSW ring.

[S06] AEMO, Gas Bulletin Board (GBB) and Short Term Trading Market (STTM) / Declared Wholesale Gas Market (DWGM) Daily Reference Prices, Wallumbilla, Sydney, Victoria, and Adelaide hubs, October 2021 to June 2026.

[S07] AEMO, Network Outage Schedule (NOS) Historical Bookings and Transmission Equipment Outage Ledger, September 2024 to June 2026.

### C.2 Companion IC Flow Forecasting laboratory studies

[R1] IC Flow Forecasting, Constraint Pressure, Generator Influence and Contraction Atlas (v2), six-link 24-month parity audit (`1,284,417` binding equation-intervals, `44,185` sharp contractions, `446` DUIDs, LHS/RHS/switch decomposition, `6x6` cascades, and NRM clamping attribution).

[R2] IC Flow Forecasting, Transmission Outage Risk Handbook (v2), econometric evaluation of `697` NOS outage family-directions, `109` compounding N-1-1 concurrent outage pairs, and calibrated live outage binding outlooks.

[R3] IC Flow Forecasting, Inter-Regional SRA Valuation Research (v3), nineteen-quarter settlement residue accounting, auction clearing premiums, walk-forward forecasting benchmarks, and weekly spread hedging effectiveness.

[R4] IC Flow Forecasting, Interconnector Limit Forecasting and Project EnergyConnect Ring-Closure Analysis (v2), commissioning telemetry, Southern Ring coupling, and ERC0386 settlement bridge modelling across 150 MW, 350 MW, and 800 MW transfer stages.

[R5] IC Flow Forecasting, NEM Congestion Attribution Baseline (v1, frozen baseline), original nineteen-quarter price-setter fuel tracking, scarcity band decomposition, gentailer portfolio exposure, and cap-strip hedging diagnostics.

### C.3 Tier B future extension roadmap

Four targeted extensions sit beyond the scope of Flagship v2 and are staged for subsequent research releases:

1. **Historical five-minute dual backfill (2021 Q4 to 2024 Q3):** Extending the repaired two-tier binding classifier backward across the 35-month pre-coverage historical window would enable direct physical-state comparison between the 2022 winter energy crisis and the 2024–2026 battery-transition era.
2. **Issue-time driver-to-forecast bridge:** Converting the top replicated cross-regional drivers (third-region wind forecasts, NOS booking calendars, and competing-border predispatch headroom) into strictly leak-free issue-time vintage features for formal out-of-sample challenger evaluation against AEMO predispatch.
3. **Granular five-minute generator offer-band attribution:** Separating physical network deliverability restrictions from generator re-bidding into high price bands during the top 2% scarcity intervals using bid-stack replay across major coal, hydro, and BESS portfolios.
4. **Dynamic multi-border portfolio Value-at-Risk simulator:** Coupling SRA auction bid curves, cap-strip basis risk, and EnergyConnect ERC0386 loop weights into a quarterly hedging frontier for inter-regional gentailers and standalone battery developers.

[R6] IC Flow Forecasting, The conditions behind congestion. Historical five-minute dispatch replay catalog and quarter-ahead scenario evidence.
