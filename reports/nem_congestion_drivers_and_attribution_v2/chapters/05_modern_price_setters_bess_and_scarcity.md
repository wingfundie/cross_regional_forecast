## 5. Modern Price-Setters, Storage Dynamics, and Scarcity Concentration

Physical transfer constraints only translate into SRA settlement dollars when the marginal price-setting offer curves on the two sides of a border diverge. A critical institutional finding absorbed from the v1 appendices and integrated natively into this v2 synthesis is that NEM price formation underwent a structural regime shift between late 2021 and mid-2026 [R5]. Explaining today's inter-regional spreads with a traditional coal-versus-gas merit-order model misidentifies the actual marginal unit in more than half of all intervals.

### The battery energy storage transition at the margin

Quarterly price-setter tracking from 2021 Q4 to 2026 Q2 documents the rapid ascent of utility-scale battery energy storage systems (BESS) as the dominant marginal price-setting technology across mainland NEM regions [R5]. In New South Wales, BESS marginal price-setter weight rose from {{bess_nsw_start}} in 2021 Q4 to {{bess_nsw_end}} by 2026 Q2, displacing black coal (which declined from 52.4% over the same span) as the primary price-setter across both shoulder and evening intervals.

Two physical properties distinguish battery price setting from thermal price setting:

1. **Five-minute impulse speed.** Unlike coal boilers or open-cycle gas turbines that ramp over 15 to 60 minutes, utility batteries swing from full charging to full discharging across a single five-minute dispatch interval. Companion five-minute ramp audits confirm that BESS impulse signatures operate on a five-minute clock whereas solar and hydro ramps dominate the 30-minute horizon [R1].
2. **State-of-charge opportunity cost rather than fuel heat rate.** Battery bids reflect expected intraday arbitrage between midday negative-price charging windows and evening peak discharging windows, plus FCAS co-optimisation opportunity costs. Consequently, daily regional gas hub spreads explain far less of short-term evening spread variance today than during the 2022 thermal crisis.

### Hydro mis-classification inside traditional gas-era benchmarks

A second structural distortion uncovered in the baseline audit concerns hydro opportunity-cost bidding [R5]. During evening peak intervals in New South Wales where simple merit-order heuristics infer that open-cycle gas sets the regional price, AEMO's published price-setter records show that hydro generation (primarily Snowy Hydro) actually sets the marginal price in 41.3% of "gas-classified" evenings. Because hydro dispatch is governed by multi-month water storage shadow values and physical headwater constraints rather than daily Sydney STTM gas quotes, regional gas-price basis differentials act as a soft reference anchor rather than a tight ceiling on evening inter-regional spreads.

{{exhibit:e08}}

### Extreme tail concentration and deliverability versus offers

Across all nineteen quarters outside the 2022 winter crisis, SRA settlement cash is intensely skewed toward a tiny fraction of scarcity intervals. Roughly 2.0% of ex-2022 five-minute intervals clear above the A$300/MWh cap strike in at least one region, yet those cap-band intervals generate 37.3% of all positive SRA pool cash (reaching 45.1% on NSW to QLD and exceeding 50% in peak scarcity quarters) [R5]. Within those cap-band intervals, single-sided destination scarcity (where only the importing region breaches A$300/MWh while the exporting region stays below A$300/MWh) drives roughly 70% of cap-band settlement cash.

> [!MECHANISM] Why deliverability constraints and marginal offer stacks must be read jointly
> A binding transmission constraint separates regional prices ONLY by the gap between the exporting region's marginal offer and the importing region's marginal offer. If both regions are simultaneously abundant in midday solar or wind, even a zero-headroom constraint clears near A$0/MWh. Conversely, during an evening peak when destination coal availability is short and local BESS or hydro units bid into the A$300 to A$17,500/MWh scarcity bands, a 150 MW NOS limit contraction on VNI or QNI instantly converts physical congestion into millions of dollars of hourly SRA pool cash.

### Local versus remote price setting

When an interconnector is unconstrained, a single marginal generator in one NEM region can set spot prices across multiple neighbouring states simultaneously, scaled only by inter-regional marginal loss factors. Once a border binds (either through a thermal/voltage constraint or an MNSP ramp lock), the importing region must climb its own local offer stack. In New South Wales, local price-setter share sits near 52% overall but jumps sharply whenever both QNI southbound and VNI northbound bind simultaneously, leaving NSW reliant on local black coal, Snowy hydro, peaker gas, and grid-scale batteries to clear evening demand ramps.
