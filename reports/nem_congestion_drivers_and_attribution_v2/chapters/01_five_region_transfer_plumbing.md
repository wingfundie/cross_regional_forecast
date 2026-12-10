## 1. Five-Region Transfer Plumbing and Settlement Mechanics

### Five questions for each direction and delivery quarter

1. **Incentive to exchange.** Compare the two regional offer stacks after losses. Demand net of wind and solar, fuel availability, storage opportunity costs and bids determine which side can supply the next MWh more cheaply. The observed regional price difference already incorporates the dispatch outcome.
2. **Desired exchange.** Estimate MW by re-solving the same dispatch with specified restrictions released, holding offers, demand and other controls fixed. At 04:05 NEM on 1 February 2026, releasing the N-BABU wind bound in a baseline-validated replay raised northbound VNI flow by 32.4 MW and NSW-to-QLD flow by 30.1 MW. Heywood and Murraylink moved in opposite directions, by +73.2 and -71.0 MW on their VIC-to-SA orientations. Each change is conditional on this one release. Unrestricted exchange for an entire quarter remains unidentified [R6].
3. **Feasible transfer.** For each five-minute interval, track the signed dispatch limit and the headroom to scheduled flow. A competing equation, an outage, a ramp limit or a generator dispatch change can move the limit. A secure transfer rating requires a separately specified security assessment.
4. **Economic binding.** Test whether the identified setter has a directional shadow price. Distinguish a flow increase into a stable limit from a falling limit at stable flow. Report named-setter evidence, discretionary clamps and incomplete parallel-border observations separately.
5. **Value of the joint outcome.** A regional swap spread pays on the price difference at contracted MW. A cap spread depends on each regional price above strike. A directional SRA unit receives its dated entitlement to the applicable pool. Price, eligible volume, losses and settlement rules must coincide in the same interval.

For a forward quarter, replay coherent five-region demand, VRE, availability, bid and outage scenarios available at the issue date. Preserve simultaneous prices and flows, aggregate each instrument within each path, then compare the distribution across paths. As a historical illustration, the seasonal-history VIC-to-NSW scenario issued on 15 March 2026 for 2026 Q2 had a mean gross payout of A$31,522 per unit and a P10 to P90 range of A$20,625 to A$44,317. Those are conditional historical scenarios before auction cost. The five-minute replay measures a different quantity and supplies no quarterly unrestricted-MW forecast.


Understanding why regional electricity prices separate across Australia's National Electricity Market (NEM) requires starting with physical transmission topology and settlement accounting rather than spot-price averages. Five mainland and island pricing regions (Queensland, New South Wales, Victoria, South Australia, and Tasmania) are linked by six legacy interconnectors organised across four shared borders, with Project EnergyConnect (PEC) progressively closing the southern electrical ring between South Australia and New South Wales [S01, R4]. Every five-minute dispatch interval, AEMO's National Electricity Market Dispatch Engine (NEMDE) solves a linear programme that minimises total offer cost subject to regional energy balances, frequency control ancillary services (FCAS), and thousands of generic linear network constraints [S02].

{{diagram:nemTopology}}

### Removing one restriction changes several transfers

The comparison holds case offers, regional balances, FCAS awards and the other network restrictions fixed. Positive MW follows the MMS link orientation. Basslink is held at cleared flow in this replay, so its zero change is imposed by the model.

{{release_table}}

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

{{diagram:driverHierarchy}}

To capture the full causal chain without omitting competing paths, this v2 edition evaluates congestion across four explicit layers: own-border demand, ramps, and coal availability (Layer 1); origin wind, utility solar, and repaired northwest Victorian inland solar (Layer 2); third-region renewable spillovers, competing-border flow substitution, and joint multi-region load coincidence (Layer 3); and transmission outages, equation switching, battery impulse dynamics, and NRM clamping (Layer 4). Every border deep dive in Part III applies the five-step verification protocol below so physical mechanisms, statistical contrasts, settlement dollars, and dated five-minute traces remain tightly linked.

{{diagram:explanationProtocol}}
