## 1. Five-Region Transfer Plumbing and Settlement Mechanics

Understanding why regional electricity prices separate across Australia's National Electricity Market (NEM) requires starting with physical transmission topology and settlement accounting rather than spot-price averages. Five mainland and island pricing regions (Queensland, New South Wales, Victoria, South Australia, and Tasmania) are linked by six legacy interconnectors organised across four shared borders, with Project EnergyConnect (PEC) progressively closing the southern electrical ring between South Australia and New South Wales [S01, R4]. Every five-minute dispatch interval, AEMO's National Electricity Market Dispatch Engine (NEMDE) solves a linear programme that minimises total offer cost subject to regional energy balances, frequency control ancillary services (FCAS), and thousands of generic linear network constraints [S02].

{{diagram:nemTopology}}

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

Prior attribution work tested single isolated variables (such as one region's evening demand or one solar cluster) against binary onset counts on individual interconnectors [R5]. On a five-region meshed spine, that approach confounds physical causes because an evening transfer bottleneck on QNI or VNI is rarely a single-region event. A coal unit outage in New South Wales only binds QNI southbound if Victorian and South Australian wind cannot fill the gap via VNI, or if an active Network Outage Schedule (NOS) constraint simultaneously lowers the transfer ceiling.

{{diagram:driverHierarchy}}

To capture the full causal chain without omitting competing paths, this v2 edition evaluates congestion across four explicit layers: own-border demand, ramps, and coal availability (Layer 1); origin wind, utility solar, and repaired northwest Victorian inland solar (Layer 2); third-region renewable spillovers, competing-border flow substitution, and joint multi-region load coincidence (Layer 3); and transmission outages, equation switching, battery impulse dynamics, and NRM clamping (Layer 4). Every border deep dive in Part III applies the five-step verification protocol below so physical mechanisms, statistical contrasts, settlement dollars, and dated five-minute traces remain tightly linked.

{{diagram:explanationProtocol}}
