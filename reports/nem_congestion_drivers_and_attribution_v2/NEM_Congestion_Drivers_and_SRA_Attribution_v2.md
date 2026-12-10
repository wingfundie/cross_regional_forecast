# NEM Interconnector Congestion Drivers and Settlement Residue Attribution (v2)

This research report establishes a mechanics-first, cross-regional attribution framework connecting physical five-minute transfer limits across all six National Electricity Market (NEM) interconnectors to settled inter-regional Settlement Residue Auction (SRA) cash flows from October 2021 through June 2026 [S01, S02]. Every figure, contrast, and dollar total is bound directly to audited local datasets and cross-checked against four companion flagship studies across this laboratory [R1–R4].

## 1. Five-Region Transfer Plumbing and Settlement Mechanics

### Five questions for each direction and delivery quarter

1. **Incentive to exchange.** Compare the two regional offer stacks after losses. Demand net of wind and solar, fuel availability, storage opportunity costs and bids determine which side can supply the next MWh more cheaply. The observed regional price difference already incorporates the dispatch outcome.
2. **Desired exchange.** Estimate MW by re-solving the same dispatch with specified restrictions released, holding offers, demand and other controls fixed. At 04:05 NEM on 1 February 2026, releasing the N-BABU wind bound in a baseline-validated replay raised northbound VNI flow by 32.4 MW and NSW-to-QLD flow by 30.1 MW. Heywood and Murraylink moved in opposite directions, by +73.2 and -71.0 MW on their VIC-to-SA orientations. Each change is conditional on this one release. Unrestricted exchange for an entire quarter remains unidentified [R6].
3. **Feasible transfer.** For each five-minute interval, track the signed dispatch limit and the headroom to scheduled flow. A competing equation, an outage, a ramp limit or a generator dispatch change can move the limit. A secure transfer rating requires a separately specified security assessment.
4. **Economic binding.** Test whether the identified setter has a directional shadow price. Distinguish a flow increase into a stable limit from a falling limit at stable flow. Report named-setter evidence, discretionary clamps and incomplete parallel-border observations separately.
5. **Value of the joint outcome.** A regional swap spread pays on the price difference at contracted MW. A cap spread depends on each regional price above strike. A directional SRA unit receives its dated entitlement to the applicable pool. Price, eligible volume, losses and settlement rules must coincide in the same interval.

For a forward quarter, replay coherent five-region demand, VRE, availability, bid and outage scenarios available at the issue date. Preserve simultaneous prices and flows, aggregate each instrument within each path, then compare the distribution across paths. As a historical illustration, the seasonal-history VIC-to-NSW scenario issued on 15 March 2026 for 2026 Q2 had a mean gross payout of A$31,522 per unit and a P10 to P90 range of A$20,625 to A$44,317. Those are conditional historical scenarios before auction cost. The five-minute replay measures a different quantity and supplies no quarterly unrestricted-MW forecast.

Understanding why regional electricity prices separate across Australia's National Electricity Market (NEM) requires starting with physical transmission topology and settlement accounting rather than spot-price averages. Five mainland and island pricing regions (Queensland, New South Wales, Victoria, South Australia, and Tasmania) are linked by six legacy interconnectors organised across four shared borders, with Project EnergyConnect (PEC) progressively closing the southern electrical ring between South Australia and New South Wales [S01, R4]. Every five-minute dispatch interval, AEMO's National Electricity Market Dispatch Engine (NEMDE) solves a linear programme that minimises total offer cost subject to regional energy balances, frequency control ancillary services (FCAS), and thousands of generic linear network constraints [S02].

### Removing one restriction changes several transfers

The comparison holds case offers, regional balances, FCAS awards and the other network restrictions fixed. Positive MW follows the MMS link orientation. Basslink is held at cleared flow in this replay, so its zero change is imposed by the model.

| Signed MMS link | Observed MW | Replay baseline MW | Released MW | Change MW |
| --- | --- | --- | --- | --- |
| N-Q-MNSP1 | 0.00 | -0.00 | -0.00 | 0.00 |
| NSW1-QLD1 | -54.70 | -54.70 | -24.60 | 30.10 |
| T-V-MNSP1 | -60.00 | -60.00 | -60.00 | 0.00 |
| V-S-MNSP1 | -45.00 | -44.99 | -116.00 | -71.00 |
| V-SA | 9.54 | 9.54 | 82.70 | 73.16 |
| VIC1-NSW1 | 964.01 | 964.01 | 996.42 | 32.41 |

### A forward quarter with limited historical support

For 2027 Q1, the 8 December 2026 seasonal scenario supported the two NSW–Queensland settlement directions. The full quarter evidence download includes all available views, issue dates, intervals of uncertainty and reasons for withholding a value [R6].

| Direction | Mean signed settled MW | Mean destination less source (A$/MWh) | Gross P10 to P90 (A$/unit) |
| --- | ---: | ---: | ---: |
| NSW to QLD | -129 | 18.72 | 10,244 to 40,687 |
| QLD to NSW | 129 | -18.72 | 6,882 to 28,876 |

The mean spread favours northbound exchange while mean settled volume points south. Each directional payout distribution depends on the hours when paid volume and price separation coincide. The companion scenario study withheld southern-loop valuations without validated settled analogues and reported Basslink separately under its changed settlement regime. Each direction's status and reason are retained in the download. The route-quarter observations cover both directions of all six links from September 2024 through June 2026. September alone supplies the 2024 Q3 physical comparison.

### Linear-programme limits versus physical transfer capability

An essential engineering distinction governs every statistic in this report. AEMO's published interconnector limits (`IMPORTLIMIT` and `EXPORTLIMIT`) are dispatch-solution outputs rather than fixed physical thermal ratings [S02, R1]. At each five-minute interval $t$, every active generic constraint equation $k$ constrains a weighted linear combination of interconnector flow $F_{\ell,t}$, local generator dispatch $P_{i,t}$, and dynamic system terms $Z_{k,t}$ against a right-hand-side bound $\text{RHS}_{k,t}$:

$$
a_{k,\ell} F_{\ell,t} + \sum_{i \in \mathcal{G}_k} b_{k,i} P_{i,t} + Z_{k,t} \;\le\; \text{RHS}_{k,t}
$$

When an interconnector coefficient $a_{k,\ell}$ is strictly positive (after orienting inequality sense to $\le$), the equation caps forward flow; when $a_{k,\ell}$ is strictly negative, it caps reverse flow (or forces positive flow when the effective directional bound turns negative). Solving equation $k$ for the conditional interconnector bound yields the dispatch-conditional ceiling:

$$
\bar{F}_{\ell,t}^{(k)} \;=\; F_{\ell,t} + \frac{\text{RHS}_{k,t} - \text{LHS}_{k,t}}{a_{k,\ell}}
$$

Because $P_{i,t}$ and $Z_{k,t}$ vary continuously across five-minute intervals, an interconnector's published transfer ceiling can contract sharply even when zero transmission lines trip. A local hydro unit ramping up on the left-hand side (LHS), a dynamic thermal or inertia shift on the right-hand side (RHS), or a discrete switch to a tighter outage equation can each compress headroom $\text{HR}_{\ell,t} = \bar{F}_{\ell,t} - F_{\ell,t}$ to zero [R1, R2].

> [!MECHANISM] Dispatch limits are co-optimised linear bounds, not static line ratings
> Two corridors with identical nominal ratings behave very differently under dispatch stress. Regulated AC links (QNI, VNI, and Heywood) carry synchronous system-strength, voltage-stability, transient-stability, and rate-of-change-of-frequency (ROCOF) limits whose ceilings move with generation dispatch and transmission outages. Parallel high-voltage direct-current (HVDC) links (Directlink, Murraylink, and Basslink) add rate-of-change (ROC) ramp limits, bid envelopes, and negative-residue controls on top of shared AC network constraints.

### Inter-regional settlement residue and parallel-link pooling

Whenever regional prices diverge across a border, AEMO collects the inter-regional settlement residue (IRSR) between the exporting region $o$ and importing region $d$ [S03]. Because NEM settlement accounts for marginal electrical losses along the transmission path, the five-minute signed residue $R_{b,t}$ on directional border $b = (o \to d)$ equals metered destination energy priced at the destination reference price minus metered origin energy priced at the origin reference price:

$$
R_{b,t} \;=\; \frac{1}{12} \sum_{\ell \in b} \left[ M_{\ell,t}^{\text{dest}} \cdot P_{d,t} \;-\; M_{\ell,t}^{\text{orig}} \cdot P_{o,t} \right]
$$

Positive intervals ($R_{b,t} > 0$) accumulate into the directional SRA pool distributed quarterly to auction unit holders, while negative intervals ($R_{b,t} < 0$) occur during counter-price flows and must be recovered from positive residues or clamped by AEMO's Negative Residue Management (NRM) procedure [S03, R3]. Crucially, on the Northern Border (QNI and Directlink) and the Southern Ring (Heywood and Murraylink), AEMO pools the regulated AC backbone and parallel HVDC interconnector into a single directional SRA residue bucket. Analysing only the AC interconnector in isolation therefore misses parallel co-binding and MNSP-only congestion regimes.

### Four-layer cross-regional driver architecture

An NSW supply shortfall may pull imports from Queensland or Victoria. Both paths respond to common demand and offers. A coincident flow on the other border is therefore a description of dispatch as well as a possible substitute for a local transfer.

To capture the full causal chain without omitting competing paths, this v2 edition evaluates congestion across four explicit layers: own-border demand, ramps, and coal availability (Layer 1); origin wind, utility solar, and repaired northwest Victorian inland solar (Layer 2); third-region renewable spillovers, competing-border flow substitution, and joint multi-region load coincidence (Layer 3); and transmission outages, equation switching, battery impulse dynamics, and NRM clamping (Layer 4). Every border deep dive in Part III applies the five-step verification protocol below so physical mechanisms, statistical contrasts, settlement dollars, and dated five-minute traces remain tightly linked.

## 2. Repaired Five-Minute Binding Identification and Exact Cash Reconciliation

Before attributing congestion to market drivers, the measurement layer itself had to be repaired. An audit of the baseline v1 attribution pipeline revealed that although AEMO's monthly pricing-run constraint archives were 100% complete across all 22 physical-coverage months (September 2024 to June 2026), 56.83% of all 2,308,608 five-minute directional intervals were classified as unknown [R5]. Unknown rates reached 93.5% on Directlink (NSW to QLD), 85.0% on Basslink, 67.3% on QNI (QLD to NSW), and 65.4% on Murraylink.

### Root-cause diagnosis of the v1 unknown-state failure

Forensic inspection of the v1 constraint-extraction logic isolated three compounding software defects rather than missing AEMO market data:

1. **Single-snapshot standing metadata.** The baseline loader read interconnector constraint factors solely from one NOS standing directory rather than unifying standing definitions across all six interconnector archives and supplement tables. Roughly half of the missing setter equations existed in other local standing snapshots or under adjacent effective versions whose directional sign was invariant across 99.98% of all standing pairs (87,104 sign-consistent pairs versus 15 sign-changing pairs).
2. **Cross-direction version poisoning.** Whenever any active constraint in the candidate universe lacked a matching standing version row, the v1 loop flagged missing-version status on both forward and reverse directions simultaneously, contaminating verified non-binding intervals on the opposite direction.
3. **Unrecognised AEMO-named operational setters.** On MNSPs and frequency-constrained borders, AEMO's dispatch engine explicitly names rate-of-change ramp constraints, MNSP zero-bid envelopes, and FCAS contingency equations directly in the directional export and import limit setter fields. Because those operational equations do not appear in standard AC thermal factor tables, v1 discarded both their binding intervals (where the published shadow price was strictly non-zero and headroom was zero) and their slack intervals (where the published shadow price was identically zero).

### Two-tier auditable binding classification

The first tier combines observed directional equation counts and positive-direction standing matches for named setters, including a consistent-sign fallback across available versions. The second tier requires a published directional setter with a nonzero shadow price and headroom at or below 5 MW. Negative-residue management is a separate operational category. A zero named-setter dual or a missing named setter with more than 50 MW of headroom can support the non-binding classification when a pricing run and headroom are present. These rules classify evidence of different strengths.

Across 2,308,608 directional observations, the unknown share falls from 56.83% to 0.02%. The combined binding measure includes 17.79% of all intervals from tier one, 9.00% from tier two and 1.25% from clamps. All 470 remaining unknown observations occur on Basslink.

### From link classifications to border cash

October 2021 to August 2024 contributes settlement history only. From September 2024 through June 2026, the six regulated directions earned A$772.2m in positive cash. A parallel border with only one classifiable link receives an incomplete-border label. A family assigned to a co-binding interval describes the primary setter under the allocation rule. It cannot identify the marginal dollars caused by that equation. The maximum absolute difference against the frozen cash ledger is A$4.47e-08 across 152 direction-quarters.

A complete spell begins after a known non-binding interval and ends before another known non-binding interval, five minutes apart at each boundary. Both parallel legs must be classified throughout. Runs continue across calendar months. Unknown intervals, exclusions, gaps and sample edges censor runs. Both versions use their own binding labels under this common rule. Cash below is positive pool cash observed during complete spells, with Basslink shown on a notional basis.

| Pool | V1 spells | Revised spells | Positive cash during revised spells (A$m) |
| --- | --- | --- | --- |
| TASVIC | 645 | 5687 | 17.02 |
| VICTAS | 433 | 8777 | 91.81 |
| NSWVIC | 2442 | 3922 | 31.75 |
| VICNSW | 3524 | 4589 | 170.78 |
| NSWQLD | 116 | 5814 | 29.19 |
| QLDNSW | 222 | 4915 | 216.49 |
| SAVIC | 227 | 5931 | 15.50 |
| VICSA | 652 | 6430 | 100.94 |

## 3. Which drivers distinguish binding, flow, spread and cash?

Each cell compares high and low driver hours under matched seasonal and operating conditions. The exposure cutoffs are recalculated within each sample. Consequently the chronological comparison tests a repeated historical association. Contemporaneous competing-border flow and battery dispatch are themselves market outcomes.

A cell qualifies only when the full sample and both chronological splits each retain at least 40 matches, match at least half of treated hours and have a maximum absolute standardized difference at or below 0.15. For each outcome separately, the seven-day block interval must exclude zero with the same sign in discovery and replication. 81 out of 120 cells meet these criteria for at least one outcome. The downloadable matrix reports split-specific counts, balance, estimates and intervals. These are exploratory comparisons across many cells.

| Outcome | Qualifying driver-route cells out of 120 |
| --- | --- |
| binding | 46 |
| flow | 59 |
| spread | 39 |
| cash | 48 |

### What held-out importance measures

The models permute each feature separately on the later sample, truncate negative mean importance to zero, sum within groups and normalize to 100%. The result is a relative importance score. Correlated features can substitute for one another. Four of twelve binding models score below zero on held-out R², including both Basslink directions. Their rankings offer little support for mechanism claims.

### Joint operating conditions

Crossing price and solar regimes or ramp and initial headroom produces descriptive conditional means. Shared weather, outages and dispatch can contribute to each contrast.

## 4. Anatomy of a Restriction: Flow Surges, Limit Switches, Outages, and Multi-Link Cascades

Identifying which macroeconomic or meteorological driver shifted across a region answers only half the physical question. Two hours with identical destination residual demand can produce completely different regional spreads depending on whether an interconnector binds because flow surged into a stable ceiling or because an equation switch, local generator ramp, or transmission outage abruptly cut the transfer limit underneath existing flow.

### Flow-led surges versus limit-led contractions

Separating binding onsets across all 22 physical-coverage months using the 30-minute pre-onset window reveals a clear structural split between backbone AC corridors and parallel HVDC or stability-constrained corridors. On QNI southbound (QLD to NSW), 55.4% of all 4,222 binding onsets are flow-led surges where transfer rises into a relatively steady ceiling, while 29.0% are limit-led contractions where the dispatch ceiling falls by more than 25 MW faster than flow climbs. VNI displays a similar north-south pattern (54.3% flow-led versus 34.8% limit-led northbound; 50.6% flow-led versus 37.8% limit-led southbound). By contrast, Heywood (32.8% to 37.2% limit-led), Murraylink (32.7% to 37.4% limit-led), and Basslink (31.8% to 32.4% limit-led) experience a substantially larger share of limit-led restrictions driven by dynamic stability, ROCOF, and ramp-envelope equations.

Decomposing all 44,185 sharp 30-minute limit contractions across the six interconnectors in the companion Constraint Pressure Atlas [R1] shows what physically happens inside those limit-led episodes:

- **Discrete equation switches account for 43.5% of all contraction MW.** When an active leader switches to a tighter outage constraint or ramp lock over a 30-minute window (49.7% of VNI northbound contraction MW and 53.0% of VNI southbound contraction MW), no single-generator ramp caused the drop.
- **Fixed-equation RHS and dynamic system-strength shifts explain 32.3% of contraction MW.** On QNI southbound, RHS shifts reach 43.5% of contraction MW as ambient thermal ratings, inertia, and voltage-stability terms move beneath a fixed constraint ID.
- **Fixed-equation LHS generator ramps account for 24.3% of contraction MW.** On VNI northbound (37.3%) and QNI northbound (33.5%), dispatchable generators sitting directly on the left-hand side of active thermal and voltage equations crowd out interconnector transfer headroom.

### Cross-corridor contagion and the six-by-six cascade matrix

Restrictions rarely stay confined to one border. When an electrical disturbance or wind-solar swing contracts one interconnector, NEMDE re-dispatches generation across adjacent regions and drives simultaneous contractions across neighbouring corridors [R1]. Across the six-link parity window, a sharp contraction on QNI coincides with a contraction on parallel Directlink in 53.1% of episodes (1.86 times baseline frequency). Across distinct borders, a contraction on VNI triggers a simultaneous Heywood contraction in 46.8% of episodes (1.60 times baseline) and a QNI contraction in 44.8% of episodes (1.55 times baseline), while a Heywood contraction spills into Murraylink in 44.9% of episodes (1.63 times baseline). Treating interconnectors as independent univariate links systematically understates portfolio congestion correlation.

### Constraint families and rent-weighted generator pressure

Attributing every dollar of September 2024 to June 2026 positive pool cash directly to its active physical constraint family clarifies where market risk actually concentrates. Voltage stability and thermal equations dominate QLD to NSW and VIC to NSW settlement residues, whereas transient stability, thermal, and ROCOF/UFLS frequency limits dominate VIC to SA. On MNSP links (Directlink, Murraylink, and Basslink), rate-of-change ramp constraints and bid-envelope equations account for a substantial share of binding intervals but a smaller fraction of extreme scarcity dollars relative to co-binding AC voltage and thermal constraints.

Ranking generators by raw five-minute mechanical MW exposure misleads trading desks because benign midday slack ramps carry zero price separation. Weighting every five-minute generator LHS move exclusively during tight-headroom intervals ($\le 50$ MW) by the concurrent regional price spread reshuffles the generator hierarchy across every corridor [R1]:

- **Snowy Hydro (`TUMUT3` and `UPPTUMUT`):** Ranks first economically across three distinct corridors: A$103.7m tight-headroom rent weight on VNI, A$82.4m on QNI, and A$85.8m on Directlink, with 63.0% of `TUMUT3` pressure concentrated in evening peak hours.
- **Grid-scale batteries (`KESSB1` and `MREHA3`):** Emerge as the single highest rent-weighted units on Heywood (A$6.0m, climbing four places over mechanical rank) and Basslink (A$3.0m), demonstrating how fast-ramping BESS units located near border substations tighten or relieve local stability margins during scarcity intervals.
- **NSW-registered solar (`LIMOSF11`):** Leads Murraylink's economic influence register at A$5.8m, consistent with a link between midday Sunraysia solar generation and Murraylink transfer constraints.

### Transmission outages, N-1-1 compounding, and NRM negative-residue clamping

Network Outage Schedule (NOS) transmission outages act as discrete step-changes in corridor transfer ceilings. Across 697 supported NOS family-directions audited in the Outage Risk Handbook [R2], 384 produce statistically significant regional spread shifts and 367 produce significant daily SRA cash shifts. Crucially, transmission outages are non-additive: across 338 concurrent outage pairs tested, 109 exhibit statistically verified N-1-1 super-additivity where simultaneous outages strip far more transfer capability than the sum of their isolated effects (peaking at -776 MW of extra compounding loss on VNI under concurrent `N-BABU` and `N-X_03+4_WG_CLOSE` outages) [R2]. While raw NOS outage booking feeds over-predict binding risk, chronological Empirical-Bayes and isotonic calibration improves outlook skill across 55/96 corridor-horizon cells and reduces Brier error by 28.4%.

> [!RISK] Negative Residue Management (NRM) turns counter-price loops into forced clamps
> When regional prices invert against physical power flow (typically during midday Victorian and South Australian solar surpluses flowing into a higher-priced or negative-priced neighbour), AEMO's NRM procedure clamps interconnector flow to halt negative residue accumulation. On VNI, forced counter-price intervals account for 82.7% of counter-price exposure and generate A$98.5m of negative residues (of which A$97.4m occurs during forced-limit intervals) [R1]. Under the v2 binding audit, NRM and discretionary clamping accounts for 4.32% of all VNI southbound intervals and 2.92% of Heywood westbound intervals.

## 5. Modern Price-Setters, Storage Dynamics, and Scarcity Concentration

Physical transfer constraints only translate into SRA settlement dollars when the marginal price-setting offer curves on the two sides of a border diverge. A critical institutional finding absorbed from the v1 appendices and integrated natively into this v2 synthesis is that NEM price formation underwent a structural regime shift between late 2021 and mid-2026 [R5]. Explaining today's inter-regional spreads with a traditional coal-versus-gas merit-order model misidentifies the actual marginal unit in more than half of all intervals.

### The battery energy storage transition at the margin

Quarterly price-setter tracking from 2021 Q4 to 2026 Q2 documents the rapid ascent of utility-scale battery energy storage systems (BESS) as the dominant marginal price-setting technology across mainland NEM regions [R5]. In New South Wales, BESS marginal price-setter weight rose from 3.0% in 2021 Q4 to 50.4% by 2026 Q2, displacing black coal (which declined from 52.4% over the same span) as the primary price-setter across both shoulder and evening intervals.

Two physical properties distinguish battery price setting from thermal price setting:

1. **Five-minute impulse speed.** Unlike coal boilers or open-cycle gas turbines that ramp over 15 to 60 minutes, utility batteries swing from full charging to full discharging across a single five-minute dispatch interval. Companion five-minute ramp audits confirm that BESS impulse signatures operate on a five-minute clock whereas solar and hydro ramps dominate the 30-minute horizon [R1].
2. **State-of-charge opportunity cost rather than fuel heat rate.** Battery bids reflect expected intraday arbitrage between midday negative-price charging windows and evening peak discharging windows, plus FCAS co-optimisation opportunity costs. Consequently, daily regional gas hub spreads explain far less of short-term evening spread variance today than during the 2022 thermal crisis.

### Hydro mis-classification inside traditional gas-era benchmarks

A second structural distortion uncovered in the baseline audit concerns hydro opportunity-cost bidding [R5]. During evening peak intervals in New South Wales where simple merit-order heuristics infer that open-cycle gas sets the regional price, AEMO's published price-setter records show that hydro generation (primarily Snowy Hydro) actually sets the marginal price in 41.3% of "gas-classified" evenings. Because hydro dispatch is governed by multi-month water storage shadow values and physical headwater constraints rather than daily Sydney STTM gas quotes, regional gas-price basis differentials act as a soft reference anchor rather than a tight ceiling on evening inter-regional spreads.

### Extreme tail concentration and deliverability versus offers

Across all nineteen quarters outside the 2022 winter crisis, SRA settlement cash is intensely skewed toward a tiny fraction of scarcity intervals. Roughly 2.0% of ex-2022 five-minute intervals clear above the A$300/MWh cap strike in at least one region, yet those cap-band intervals generate 37.3% of all positive SRA pool cash (reaching 45.1% on NSW to QLD and exceeding 50% in peak scarcity quarters) [R5]. Within those cap-band intervals, single-sided destination scarcity (where only the importing region breaches A$300/MWh while the exporting region stays below A$300/MWh) drives roughly 70% of cap-band settlement cash.

> [!MECHANISM] Why deliverability constraints and marginal offer stacks must be read jointly
> A binding transmission constraint separates regional prices ONLY by the gap between the exporting region's marginal offer and the importing region's marginal offer. If both regions are simultaneously abundant in midday solar or wind, even a zero-headroom constraint clears near A$0/MWh. Conversely, during an evening peak when destination coal availability is short and local BESS or hydro units bid into the A$300 to A$17,500/MWh scarcity bands, a 150 MW NOS limit contraction on VNI or QNI instantly converts physical congestion into millions of dollars of hourly SRA pool cash.

### Local versus remote price setting

When an interconnector is unconstrained, a single marginal generator in one NEM region can set spot prices across multiple neighbouring states simultaneously, scaled only by inter-regional marginal loss factors. Once a border binds (either through a thermal/voltage constraint or an MNSP ramp lock), the importing region must climb its own local offer stack. In New South Wales, local price-setter share sits near 52% overall but jumps sharply whenever both QNI southbound and VNI northbound bind simultaneously, leaving NSW reliant on local black coal, Snowy hydro, peaker gas, and grid-scale batteries to clear evening demand ramps.

## 6. Northern Border: QNI and Directlink

QNI and Directlink share one directional pool. Demand and supply conditions in NSW can encourage southbound trade while Victorian imports into NSW alter the same incentive. The physical routes can respond differently. Count the pool once.

### Directional transfer and pricing evidence

| Link | Direction | Mean flow (MW) | Mean dispatch limit (MW) | Binding incl. clamps (%) | Spread while binding (A$/MWh) | Spread while slack (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| QNI | QLDNSW | 245.58 | 815.71 | 26.61 | 100.20 | -6.48 |
| QNI | NSWQLD | -245.58 | 457.32 | 10.45 | 51.58 | -21.11 |
| Directlink | QLDNSW | 15.41 | 71.39 | 21.41 | 85.26 | -4.22 |
| Directlink | NSWQLD | -15.41 | 32.64 | 25.26 | 11.95 | -22.52 |

The chart compares matched historical hours. A large spread can coexist with little additional transfer when a directional limit tightens. The driver matrix reports the outcome-specific replication gates.

### Step 5: Dated five-minute replay cases

Four dated episodes embedded in Interactive Lab 2 anchor these mechanics in five-minute telemetry:

- **Winter eastern-seaboard scarcity peak (26 June 2025, 17:45 NEM):** QNI southbound bound under operational raise-contingency control (`QN+RAISE_NIL`) while parallel Directlink diverged, coinciding with A$46.42m of positive QLD to NSW pool cash inside six hours (peak spread A$6,215/MWh) on the exact same winter evening that Basslink recorded its peak A$11.99m scarcity spike.
- **Voltage-stability evening peak (15 March 2025, 18:05 NEM):** QNI bound southbound on `Q^^N_NIL_SRAR` (Armidale–Sapphire voltage stability), pushing peak spreads to A$17,289/MWh and coinciding with A$9.69m inside six hours.
- **Summer northbound transient-stability surge (15 January 2026, 18:55 NEM):** Queensland summer evening scarcity pulled QNI northbound into `N::Q_8C8J_KC_N-2` (peak spread A$19,648/MWh, A$1.57m in six hours).
- **Counter-price NRM clamping reversal (11 November 2024, 18:05 NEM):** An inverted spread (-A$14,192/MWh) triggered `NRM_QLD1_NSW1`, incurring -A$538.5k in negative residue inside six hours.

## 7. Central Spine: Victoria to New South Wales (VNI)

VNI connects Victorian generation with NSW demand. A NSW evening ramp can increase the incentive to import while a different binding equation reduces the reported northbound limit. Southbound negative-residue management is classified separately from a scarcity-driven restriction.

### Directional transfer and pricing evidence

| Link | Direction | Mean flow (MW) | Mean dispatch limit (MW) | Binding incl. clamps (%) | Spread while binding (A$/MWh) | Spread while slack (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| VNI | VICNSW | 260.43 | 640.05 | 39.92 | 87.25 | -3.57 |
| VNI | NSWVIC | -260.43 | 460.75 | 15.64 | -37.38 | -33.18 |

The chart compares matched historical hours. A large spread can coexist with little additional transfer when a directional limit tightens. The driver matrix reports the outcome-specific replication gates.

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four distinct VNI five-minute episodes:

- **Late-spring NSW evening thermal peak (26 November 2024, 17:40 NEM):** VNI northbound bound on thermal constraint `N>>NIL_998_18` while QNI simultaneously poured power southward into NSW, driving a A$17,320/MWh spread and A$3.67m of pool cash in six hours.
- **Summer Victorian heatwave reverse surge (3 February 2025, 19:05 NEM):** Extreme southern evening demand reversed VNI southbound into voltage-stability limit `N^^V_CTMN_1` (peak spread A$11,070/MWh, A$1.84m cash in six hours).
- **Limit-led transient-stability contraction (15 March 2025, 16:30 NEM):** Constraint `N::N_CTMN_2` stepped down northbound capacity ahead of the same evening peak that later bound QNI southbound.
- **Midday counter-price reversal (6 November 2024, 14:10 NEM):** Voltage-stability equation `V^^N_NIL_1` trapped flow against a -A$622/MWh spread, burning -A$118.7k in negative residue inside six hours.

## 8. Southern Ring: Heywood, Murraylink, and Project EnergyConnect

Heywood and Murraylink share directional settlement. Local solar availability can coincide with a tight Murraylink envelope while Heywood still has headroom. PEC commissioning changes the network and loop settlement assumptions for a forward quarter. Carry its capacity scenario separately from observed historical transfer.

### Directional transfer and pricing evidence

| Link | Direction | Mean flow (MW) | Mean dispatch limit (MW) | Binding incl. clamps (%) | Spread while binding (A$/MWh) | Spread while slack (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Heywood | VICSA | 70.09 | 348.10 | 24.94 | 74.60 | -5.67 |
| Heywood | SAVIC | -70.09 | 303.93 | 19.82 | 30.87 | -29.52 |
| Murraylink | VICSA | 43.75 | 76.56 | 49.77 | 24.60 | 6.81 |
| Murraylink | SAVIC | -43.75 | -2.71 | 46.53 | -8.55 | -23.54 |

The chart compares matched historical hours. A large spread can coexist with little additional transfer when a directional limit tightens. The driver matrix reports the outcome-specific replication gates.

### Inland solar sensitivity

Seven of twelve candidate units supplied availability across 4,669 of 4,676 midday hours. Two observed units are registered in NSW. The binding association persists under Victorian-only definitions, but the later sample misses the 0.15 balance threshold in every specification.

| Solar units | Binding difference (pp) | 95% lower | 95% upper | Max standardized difference |
| --- | --- | --- | --- | --- |
| Seven observed units | 17.29 | 7.73 | 24.37 | 0.34 |
| Three core units | 17.72 | 9.22 | 25.88 | 0.26 |
| Five Victorian units | 21.80 | 13.16 | 30.59 | 0.33 |

### Step 5: Dated five-minute replay cases

Interactive Lab 2 captures four Southern Ring five-minute episodes:

- **Summer SA evening scarcity spike (6 January 2026, 19:40 NEM):** Heywood bound westbound on dynamic stability constraint `VS_600_TEST` during an Adelaide heatwave evening, driving a A$20,049/MWh spread and A$6.57m of VIC to SA pool cash in six hours.
- **Morning parallel divergence between Heywood and Murraylink (6 September 2024, 09:55 NEM):** Heywood bound on thermal equation `S>>NIL_TBTU_TBTU_1` while Murraylink remained unconstrained, producing a A$17,491/MWh spread and A$1.68m inside six hours.
- **Ten-minute evening heatwave polarity flip (27 January 2026, 17:40–17:50 NEM):** Counter-price flow on Heywood VIC to SA (-A$1,703/MWh, -A$270.7k negative residue) inverted within ten minutes into eastbound SA to VIC thermal binding (`V>>NIL_MLGT_MLGT`, A$2,891/MWh spread).
- **Late-evening transient-stability limit contraction (21 October 2025, 21:25 NEM):** `V::N_NIL_V1` stepped down westbound transfer limit during a Victorian wind shift, illustrating cross-corridor coupling between VNI and Heywood equations.

## 9. Bass Strait: Basslink and the Regulated Transition

Basslink combines water opportunity cost, wind and mainland prices with an HVDC bid envelope and frequency constraints. The historical replay holds merchant Basslink flow fixed. A release on another border therefore supplies no estimate of unrestricted Basslink demand. Through June 2026 historical residue is notional. Regulated quarterly settlement begins in the subsequent delivery quarter.

### Directional transfer and pricing evidence

| Link | Direction | Mean flow (MW) | Mean dispatch limit (MW) | Binding incl. clamps (%) | Spread while binding (A$/MWh) | Spread while slack (A$/MWh) |
| --- | --- | --- | --- | --- | --- | --- |
| Basslink | TASVIC | -116.56 | 5.84 | 16.98 | -5.42 | -25.89 |
| Basslink | VICTAS | 116.56 | 195.19 | 39.16 | 35.64 | 4.68 |

The chart compares matched historical hours. A large spread can coexist with little additional transfer when a directional limit tightens. The driver matrix reports the outcome-specific replication gates.

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four Bass Strait five-minute episodes:

- **Mainland winter scarcity and FCAS ceiling (26 June 2025, 20:45 NEM):** On the same eastern-seaboard winter scarcity evening that produced A$46.4m on QNI, Basslink northbound hit FCAS contingency constraint `F_T++NIL_ML_L6`, capturing A$11.99m of notional residue inside six hours (peak spread A$15,307/MWh).
- **Early-morning HVDC no-go-zone surge (3 December 2024, 06:30 NEM):** Southbound transfer bound against operational envelope `T_BLINK_TV_NGZ` during a A$12,042/MWh morning separation.
- **FCAS limit-led morning contraction (2 December 2024, 05:55 NEM):** `F_T++NIL_ML_L6` tightened northbound export limits ahead of the morning Victorian ramp.
- **Winter ramp-rate counter-price reversal (21 June 2026, 18:00 NEM):** Basslink's rate-of-change limit (`TVBL_ROC`) trapped flow during a sudden -A$20,123/MWh mainland price swing, producing -A$281.9k of negative notional residue inside six hours.

## 10. SRA Auction Bid Stacks, Hedging Limits, and Interactive Analytics Labs

Every physical bottleneck, third-region spillover, transmission outage, and battery price-setter shift documented in Parts I through III ultimately prices into AEMO's quarterly Settlement Residue Auctions (SRA) [S03, R3]. This closing chapter integrates all 21 previously unused local SRA auction bid-stack archives (215,908 source rows and 199,204 distinct bid records across 22 auctions and 264 quarterly contracts), absorbs the non-duplicate cap-strip and portfolio-exposure insights from the v1 appendices [R5], and embeds two offline interactive labs for direct desk exploration.

### SRA auction bid-stack depth and persistent clearing discounts

Aggregating the full historical bid stack alongside auction clearing prices and settled quarterly payouts per unit reveals a pronounced structural split between directions with different historical payout-to-clearing ratios:

| Border | Direction | Bid Rows | Mean Units Bid / Tranche | Median Bid P50 (A$/unit) | Top-Decile Bid P90 (A$/unit) | Mean Clearing (A$/unit) | Mean Realised (A$/unit) | Realised / Clearing (All) | Realised / Clearing (Ex-2022) | Realised / Clearing (2022) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Northern Border | QLD to NSW | 36,474 | 850 | A$11,756 | A$22,116 | A$22,496 | A$32,195 | **1.43x** | 1.41x | 3.08x |
| Southern Ring | VIC to SA | 30,151 | 620 | A$6,104 | A$14,016 | A$16,254 | A$22,173 | **1.36x** | 1.33x | 3.17x |
| Central Spine | NSW to VIC | 34,107 | 991 | A$856 | A$2,423 | A$2,522 | A$4,388 | **1.74x** | 1.72x | 3.53x |
| Central Spine | VIC to NSW | 39,792 | 1,070 | A$9,506 | A$18,406 | A$21,222 | A$21,608 | **1.02x** | 0.98x | 2.28x |
| Northern Border | NSW to QLD | 27,062 | 501 | A$2,731 | A$6,641 | A$8,965 | A$8,971 | **1.00x** | 0.97x | 2.96x |
| Southern Ring | SA to VIC | 28,742 | 602 | A$2,003 | A$5,093 | A$5,263 | A$5,279 | **1.00x** | 0.96x | 2.28x |
| Bass Strait | TAS to VIC (1st reg.) | 1,472 | 778 | A$1,787 | A$7,776 | A$6,565 | A$3,296 | 0.50x | 0.50x | N/A |
| Bass Strait | VIC to TAS (1st reg.) | 1,404 | 903 | A$2,075 | A$12,961 | A$8,000 | A$899 | 0.11x | 0.11x | N/A |

Three institutional features stand out across these bid stacks:

1. **Gross payout relative to entry.** Excluding the two 2022 crisis quarters, realised payouts divided by clearing prices were 1.41 on QLD to NSW, 1.33 on VIC to SA and 1.72 on NSW to VIC. These retrospective ratios condition on realised prices and eligible volumes. They do not establish the fair price at the auction date.
2. **Bid depth.** The anonymous archive supports price and quantity comparisons. The data do not identify a bidder's hedge book or motive.
3. **Inaugural regulated Basslink auction pricing.** The first regulated Basslink auction records 2,876 bid rows across 12 contracts, with bidders clearing TAS to VIC at A$6,565/unit (P90 A$7,776) and VIC to TAS at A$8,000/unit (P90 A$12,961), reflecting early valuation uncertainty during Basslink's transition into the prescribed transmission framework [S04].

### Why SRAs are imperfect spread hedges and cannot be stripped cleanly with caps

Two commercial mechanics absorbed from the v1 appendices and Valuation v3 explain why inter-regional market participants demand steep risk discounts on SRA units [R3, R5]:

- **Volume-dependent curtailment destroys linear spread replication.** Across 256 weekly observations, SRA units eliminate 59% of weekly inter-regional spread variance on VIC to SA and 52% on QLD to NSW, but only 19% on VIC to NSW, 11% on NSW to VIC, and 6% on SA to VIC. When a transmission outage or NRM clamp cuts physical interconnector flow precisely as the regional price spread spikes, the SRA payout shrinks (or halts) right when the hedger needs protection most.
- **Cap strips remove the upper leg from a swap, not from an SRA.** Selling a matched A$300/MWh regional cap spread strips the scarcity leg cleanly from a fixed-volume inter-regional swap. It does NOT replicate or strip the same dollars from an SRA unit because an SRA's exposure to cap-band intervals above A$300/MWh scales with actual metered flow during those exact scarcity intervals, which varies with outage states, LHS hydro/BESS ramps, and marginal loss factors [R5].
- **Portfolio retail exposure confounding.** Major gentailer physical generation, retail load, and swap/cap books sit across multiple borders simultaneously. Observed bidding aggressiveness in SRA auctions reflects portfolio-level basis insurance against forced coal outages and retail load spikes rather than standalone expected-value arbitrage.

### ERC0386 loop settlement and structural transformation of the southern ring

Finally, forward SRA valuation cannot extrapolate historical Victorian pass-through residues without adjusting for Project EnergyConnect (PEC) under AEMC rule determination ERC0386 [S05, R4]. As PEC scales from its initial 150 MW commissioning stage through 350 MW toward full 800 MW transfer capability, audited PEC v2 loop-bridge simulations demonstrate that the new direct NSW–SA arms capture 40.8% of total southern-ring net loop residues at 350 MW (A$814.4m ring total) and 58.2% at 800 MW (A$1244.9m ring total), while cutting negative net-loop residues by up to 85%. Portfolio managers holding legacy VIC to NSW and VIC to SA SRA units must therefore price explicit ring reallocation alongside the physical drivers audited in Part III.

> [!TAKEAWAY] Combining physical driver diagnostics with auction valuation discipline
> Profitable inter-regional risk management in the modern NEM requires tracking four coupled quantities simultaneously: the physical binding mechanism (flow-led versus NOS limit-led), the cross-regional competing-border buffer, the local marginal price-setter mix (BESS and hydro versus coal), and the structural discount or premium embedded in the top decile of the SRA auction bid stack.

### Interactive Lab 1: Cross-Regional Driver and Border Matrix Explorer

Use the client-side explorer below to inspect all 120 calipered block-matched route-driver contrasts across every border, driver layer, verification gate, and outcome metric (binding share, transfer flow, regional spread, and settled hourly pool cash).

### Interactive Lab 2: Five-Minute Event Replay Lab

Select any of the 20 curated dated five-minute NEM episodes below to inspect synchronized physical flow, reported dispatch limit, parallel sibling and third-region transfers, origin and destination spot prices, five-minute pool cash, regional residual demand, origin wind and solar output, five-minute BESS net discharge, and active binding constraint equations across the six-hour window surrounding each episode peak.

## Appendix A. Mathematical Identities and Methodological Gates

This appendix consolidates the formal equations, matching balance standards, and verification gates governing Flagship v2. All timestamps align to fixed NEM market time (UTC+10, no daylight saving) using interval-ending conventions; hourly binding shares use classified five-minute observations.

### A.1 Linear-programme constraints and conditional limit reconstruction

At five-minute dispatch interval $t$, each active generic constraint equation $k$ constrains interconnector flow $F_{\ell,t}$, participating unit dispatch $P_{i,t}$, and dynamic system terms $Z_{k,t}$ under inequality orientation $\sigma_k \in \{+1,-1\}$ ($\le$ mapped to $+1$, $\ge$ mapped to $-1$):

$$
a_{k,\ell} = \sigma_k \cdot \text{FACTOR}_{k,\ell}, \qquad a_{k,\ell} F_{\ell,t} + \sum_{i \in \mathcal{G}_k} b_{k,i} P_{i,t} + Z_{k,t} \;\le\; \sigma_k \cdot \text{RHS}_{k,t}
$$

An equation constrains forward flow when $a_{k,\ell} > 0$ and reverse flow when $a_{k,\ell} < 0$. The unit transfer sensitivity of generator $i$ on interconnector $\ell$ under equation $k$ is $s_{k,i,\ell} = -b_{k,i} / a_{k,\ell}$. Across a 30-minute contraction window ($t-6$ to $t$), a sharp limit drop $\Delta \bar{F}_{\ell,t} = \bar{F}_{\ell,t-6} - \bar{F}_{\ell,t} > 0$ decomposes cleanly into three mutually exclusive channels [R1]:

$$
\Delta \bar{F}_{\ell,t} \;=\; \underbrace{\mathbf{1}\{k_t \ne k_{t-6}\}\,\Delta \bar{F}_{\ell,t}}_{\text{Equation Switch}} \;+\; \underbrace{\mathbf{1}\{k_t = k_{t-6}\}\sum_{i \in \mathcal{G}_{k_t}} s_{k_t,i,\ell}\,\Delta P_{i,t}}_{\text{Fixed-Equation LHS Unit Ramp}} \;+\; \underbrace{\mathbf{1}\{k_t = k_{t-6}\}\,\Delta \text{RHS}^*_{k_t,t}}_{\text{Fixed-Equation RHS / Z-Term Shift}}
$$

### A.2 Two-tier five-minute binding classification

Let $v_{\ell,d,t}$ denote the published NEMDE shadow price (`MARGINALVALUE`) of the AEMO-named directional setter (`EXPORTGENCONID` for $d=+1$, `IMPORTGENCONID` for $d=-1$), and let $\mathcal{B}_{\ell,d,t}$ denote the count of standing-verified directional equations with $|v| > 10^{-9}$ and zero violation. Excluding intervention, administered-pricing, and violation intervals:

$$
\text{State}_{\ell,d,t} = \begin{cases}
\text{NRM / Discretionary Clamp}, & \text{if setter is NRM or ramp-lock and active}, \\
\text{Tier 1 Directional Dual}, & \text{if } \mathcal{B}_{\ell,d,t} > 0 \text{ or (standing-verified setter and } |v_{\ell,d,t}| > 10^{-9}\text{)}, \\
\text{Tier 2 Named Setter Tight}, & \text{if AEMO-named setter has } |v_{\ell,d,t}| > 10^{-9} \text{ and } \text{HR}_{\ell,d,t} \le 5\text{ MW}, \\
\text{Verified Non-Binding}, & \text{if complete run and } (|v_{\ell,d,t}| \le 10^{-9} \text{ or } \text{HR}_{\ell,d,t} > 50\text{ MW}), \\
\text{Unknown}, & \text{otherwise.}
\end{cases}
$$

Across all 2,308,608 five-minute directional rows in September 2024 to June 2026, zero intervals triggered an ambiguous slack dual ($|v| > 10^{-9}$ with headroom above 5 MW), confirming 100% physical consistency between Tier 2 duals and tight dispatch headroom.

### A.3 Calipered block-matched contrasts and 7-day block bootstrap

For each continuous driver $X$ on route $(\ell, d)$, hours are partitioned within `(season, operating_block)` strata into High ($X \ge Q_{75}$) and Low ($X \le Q_{25}$) regimes (or binary active versus system-normal for NOS outages). Treated hours are matched 1-to-1 within exact `(season, block, weekend, nos_outage)` strata to the nearest control hour in standardized control space $\mathbf{z}$ subject to caliper $\|\mathbf{z}_i - \mathbf{z}_j\|_2 / \sqrt{p} \le 0.80$. Post-match balance is audited via standardized mean difference:

$$
\text{SMD}_c \;=\; \frac{|\bar{x}_{c,\text{high}} - \bar{x}_{c,\text{low}}|}{\sqrt{\tfrac{1}{2}(s^2_{c,\text{high}} + s^2_{c,\text{low}})}} \;\le\; 0.15
$$

Because five-minute and hourly weather, coal outages, and NOS bookings exhibit multi-day serial autocorrelation, 95% confidence intervals are estimated by resampling 7-day calendar blocks ($B = 300$ replications). A contrast is marked out-of-sample replicated only when its point estimate keeps the same sign and its 7-day block bootstrap 95% CI excludes zero independently in both Discovery (September 2024 to June 2025) and Replication (September 2025 to June 2026).

### A.4 Inter-regional settlement residue, auction multiple, and ERC0386 loop bridge

Directional pool cash reconciles to AEMO settlement runs via metered export and import energy adjusted for inter-regional loss factors:

$$
R_{b,t}^{+} = \max(R_{b,t}, 0), \qquad R_{b,t}^{-} = \min(R_{b,t}, 0), \qquad \text{Realised Multiple}_{b,q} = \frac{\text{Realised Unit Payout}_{b,q}}{\text{Auction Clearing Price}_{b,q}}
$$

Under the AEMC ERC0386 loop-flow settlement framework, closing the SA-VIC-NSW ring through Project EnergyConnect reallocates residue proportional to directional net transfer across the three ring borders ($\text{VIC}\leftrightarrow\text{NSW}$, $\text{VIC}\leftrightarrow\text{SA}$, and $\text{NSW}\leftrightarrow\text{SA}$) rather than crediting pass-through flows exclusively to Victorian links [S05, R4].

### A.5 Replication and reconciliation

Chapter 3 reports outcome-specific replication with balance and support assessed separately in each split. Accounting uses all pool intervals. Spells require observed entry and release with continuous five-minute coverage.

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
