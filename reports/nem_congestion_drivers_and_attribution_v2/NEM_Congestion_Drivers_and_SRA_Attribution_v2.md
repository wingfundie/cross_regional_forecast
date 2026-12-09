# NEM Interconnector Congestion Drivers and Settlement Residue Attribution (v2)

This research report establishes a mechanics-first, cross-regional attribution framework connecting physical five-minute transfer limits across all six National Electricity Market (NEM) interconnectors to settled inter-regional Settlement Residue Auction (SRA) cash flows from October 2021 through June 2026 [S01, S02]. Every figure, contrast, and dollar total is bound directly to audited local datasets and cross-checked against four companion flagship studies across this laboratory [R1–R4].

## 1. Five-Region Transfer Plumbing and Settlement Mechanics

Understanding why regional electricity prices separate across Australia's National Electricity Market (NEM) requires starting with physical transmission topology and settlement accounting rather than spot-price averages. Five mainland and island pricing regions (Queensland, New South Wales, Victoria, South Australia, and Tasmania) are linked by six legacy interconnectors organised across four shared borders, with Project EnergyConnect (PEC) progressively closing the southern electrical ring between South Australia and New South Wales [S01, R4]. Every five-minute dispatch interval, AEMO's National Electricity Market Dispatch Engine (NEMDE) solves a linear programme that minimises total offer cost subject to regional energy balances, frequency control ancillary services (FCAS), and thousands of generic linear network constraints [S02].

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

To capture the full causal chain without omitting competing paths, this v2 edition evaluates congestion across four explicit layers: own-border demand, ramps, and coal availability (Layer 1); origin wind, utility solar, and repaired northwest Victorian inland solar (Layer 2); third-region renewable spillovers, competing-border flow substitution, and joint multi-region load coincidence (Layer 3); and transmission outages, equation switching, battery impulse dynamics, and NRM clamping (Layer 4). Every border deep dive in Part III applies the five-step verification protocol below so physical mechanisms, statistical contrasts, settlement dollars, and dated five-minute traces remain tightly linked.

## 2. Repaired Five-Minute Binding Identification and Exact Cash Reconciliation

Before attributing congestion to market drivers, the measurement layer itself had to be repaired. An audit of the baseline v1 attribution pipeline revealed that although AEMO's monthly pricing-run constraint archives were 100% complete across all 22 physical-coverage months (September 2024 to June 2026), 56.83% of all 2,308,608 five-minute directional intervals were classified as unknown [R5]. Unknown rates reached 93.5% on Directlink (NSW to QLD), 85.0% on Basslink, 67.3% on QNI (QLD to NSW), and 65.4% on Murraylink.

### Root-cause diagnosis of the v1 unknown-state failure

Forensic inspection of the v1 constraint-extraction logic isolated three compounding software defects rather than missing AEMO market data:

1. **Single-snapshot standing metadata.** The baseline loader read interconnector constraint factors solely from one NOS standing directory rather than unifying standing definitions across all six interconnector archives and supplement tables. Roughly half of the missing setter equations existed in other local standing snapshots or under adjacent effective versions whose directional sign was invariant across 99.98% of all standing pairs (87,104 sign-consistent pairs versus 15 sign-changing pairs).
2. **Cross-direction version poisoning.** Whenever any active constraint in the candidate universe lacked a matching standing version row, the v1 loop flagged missing-version status on both forward and reverse directions simultaneously, contaminating verified non-binding intervals on the opposite direction.
3. **Unrecognised AEMO-named operational setters.** On MNSPs and frequency-constrained borders, AEMO's dispatch engine explicitly names rate-of-change ramp constraints, MNSP zero-bid envelopes, and FCAS contingency equations directly in the directional export and import limit setter fields. Because those operational equations do not appear in standard AC thermal factor tables, v1 discarded both their binding intervals (where the published shadow price was strictly non-zero and headroom was zero) and their slack intervals (where the published shadow price was identically zero).

### Two-tier auditable binding classification

Flagship v2 eliminates all three defects without introducing heuristic guesses. Standing constraint metadata is unified across all seven local standing repositories, missing versions are scoped strictly per direction, and every five-minute directional observation is assigned to an explicit, auditable physical state:

- **Tier 1 exact directional dual (17.79% of all intervals):** Binding verified directly through either a standing-confirmed directional constraint equation with non-zero marginal value or an exact standing-matched named setter with non-zero marginal value.
- **Tier 2 AEMO-named operational setter at tight headroom (9.00%):** An equation explicitly published by AEMO in the directional export or import setter field with a strictly non-zero NEMDE shadow price ($|\text{MV}| > 10^{-9}$) AND verified tight directional headroom ($\text{HR}_{\ell,t} \le 5\text{ MW}$). Across all 2,308,608 observations, the count of intervals where an AEMO-named setter carried a non-zero shadow price while directional headroom exceeded 5 MW was **0** (0.00% false-positive rate).
- **NRM and discretionary clamping (1.25%):** Negative-residue management and discretionary ramp locks tracked explicitly as a distinct operational state rather than discarded into opaque exclusions.
- **Verified non-binding (71.77%):** Complete pricing-run coverage with zero binding duals and either a published directional setter carrying zero marginal value or clearly slack headroom exceeding 50 MW.

Overall unknown intervals collapse from 56.83% in v1 to 0.02% (470 intervals out of 2,308,608), reaching 0.00% on QNI, Directlink, VNI, Heywood, and Murraylink and 0.01% to 0.24% on Basslink. Repaired five-minute binding frequencies reveal the true structural congestion hierarchy of the NEM: Murraylink binds on 49.8% (VIC to SA) and 46.5% (SA to VIC) of all intervals; VNI binds on 39.9% northbound (VIC to NSW) versus 15.6% southbound (including 4.32% under NRM clamping); Basslink binds on 39.2% southbound (VIC to TAS) versus 17.0% northbound; QNI binds on 26.6% southbound versus 10.5% northbound; and Heywood binds on 24.9% westbound versus 19.8% eastbound.

### Two-era ledger separation and exact quarterly reconciliation

A second methodological error in v1 was pooling 35 months of pre-coverage historical settlement cash (October 2021 to August 2024, where five-minute dual panels were not compiled) into the same grey unknown bucket as unattributed intervals during the 22-month physical coverage window (September 2024 to June 2026). Separating the two eras cleanly establishes exact accounting across all 19 quarters (152 direction-quarters, maximum absolute discrepancy A$4.47e-08 against AEMO settlement pools):

| Ledger Window | Regulated 6-Direction Positive Cash | Regulated 6-Direction Negative Cash | Basslink Notional Positive Cash | Residual Unknown Cash (Regulated) |
| :--- | ---: | ---: | ---: | ---: |
| Pre-Coverage History (Oct 2021–Aug 2024, 35m) | A$1,289.7m | Included in 57m total | Pre-coverage notional | Not applicable (no 5m dual panel) |
| Physical Coverage Window (Sep 2024–Jun 2026, 22m) | A$772.2m | -A$130.4m | A$189.7m | **A$0.0m** |
| **Full 19-Quarter Audit (2021 Q4–2026 Q2, 57m)** | **A$2,061.9m** | **-A$251.5m** | **A$530.8m** | **0.0% in physical window** |

During the 22-month physical coverage window, residual unknown positive pool cash across all six regulated SRA directions drops to exactly **A$0.0m**. Border-level spell reconstruction is simultaneously restored: on QLD to NSW, complete contiguous border spells rise from zero in v1's strict divergence filter to 5,122 spells capturing A$236.6m (of which A$209.0m occurs under simultaneous QNI and Directlink co-binding); on VIC to SA, complete border spells rise from two spells totaling A$89.70 in v1 to 6,713 spells capturing A$149.3m (A$119.9m under Heywood and Murraylink co-binding).

> [!TAKEAWAY] Parallel AC and HVDC co-binding governs pooled SRA borders
> On both multi-link SRA borders (Northern Border and Southern Ring), more than 80% of binding positive pool cash accumulates when the regulated AC link and its parallel HVDC link bind simultaneously. Single-link attribution models that examine QNI without Directlink, or Heywood without Murraylink, mis-specify the settlement residue base.

### Restoring northwest Victorian inland solar telemetry

Alongside the unknown-state repair, v2 fixes the broken inland solar exposure filter that left v1 with only 18 usable midday hours on Murraylink. Rather than intersecting three generator DUIDs onto active constraint setters and requiring all 12 five-minute intervals in an hour to match, v2 aggregates hourly availability directly from unit dispatch telemetry across the northwest Victorian and Murray River solar cluster unconditionally. Midday coverage expands from 18 hours to 4,669 observed midday hours (out of 4,676 total midday hours, mean cluster availability 465 MW), unlocking full statistical power on Murraylink's solar-driven daytime bottlenecks.

## 3. Five-Region Cross-Regional Driver Matrix and Multivariate Dominance

The core analytical shortcoming of baseline v1 was univariate single-driver tunnel vision [R5]. Testing one isolated variable per direction on binary onset counts, while forcing exact matches on semicolon-concatenated topology strings, yielded zero replicated drivers across twelve routes, below-8% match rates on ten routes, and severe covariate imbalance (`max |SMD|` up to 2.72).

Flagship v2 replaces that brittle design with a unified four-layer cross-regional framework evaluated across all 120 route-driver combinations (10 drivers by 12 directions) and four simultaneous market outcomes: hourly binding share (percentage points), transfer flow (MW), regional spot price spread (A$/MWh), and settled hourly pool cash (A$/hr). Structured NOS outage indicators replace exact topology strings, continuous contrasts compare within-block High ($\ge Q_{75}$) versus Low ($\le Q_{25}$) hours under calipered nearest-neighbour matching on pre-event controls, and every contrast is audited independently across Discovery (September 2024 to June 2025) and Replication (September 2025 to June 2026) using seven-day block bootstrap confidence intervals.

### Matching integrity and out-of-sample replication rate

The contrast between v1 and v2 statistical power is stark. Across all 120 route-driver cells, median match rate reaches **98.8%**, median post-match maximum standardized mean difference drops to **0.032** (109 of 120 cells strictly at or below the 0.15 balance gate), and **92 of 120** route-driver effects replicate out-of-sample with consistent sign and non-zero seven-day block bootstrap 95% confidence intervals in both Discovery and Replication.

### Three structural cross-regional findings across the five-region matrix

Reading the 10-by-12 matrix horizontally across borders exposes three fundamental properties of NEM congestion that single-link analyses systematically miss:

1. **Third-region renewable spillovers re-route flows across non-adjacent borders.** High Victorian and South Australian wind availability does not merely bind VNI northbound (+28.8 pp on VIC wind, +17.1 pp on third-region VRE); it simultaneously floods New South Wales with southern imports, cutting southbound QNI binding by -5.8 pp (-169 MW, -A$21.07/MWh, -A$8,883/hr) while pushing northbound QNI binding up by +7.7 pp (+160 MW, +A$34.26/MWh). At the southern tip of the NEM, South Australian wind surges swing Basslink flow by +96 MW southbound (+A$29.20/MWh VIC to TAS) and -115 MW northbound (-A$34.26/MWh TAS to VIC).
2. **Competing-border flow substitution links QNI, VNI, Heywood, and Basslink into one coupled balance.** High northbound transfer on VNI into New South Wales pushes QNI northward (+6.3 pp binding, +133 MW, +A$24.35/MWh), while high southbound QNI flow into New South Wales directly relieves northbound VNI binding (-5.0 pp, -145 MW). Because New South Wales sits as the central evening demand sink between Queensland and Victoria, the marginal congestion state of either northern or central spine depends on the unused headroom of the other.
3. **Binding frequency and settlement cash often diverge sharply across drivers.** Origin wind and utility solar drive the largest mechanical jumps in binding share (for example, +28.8 pp on VNI VIC to NSW under VIC wind, +22.9 pp on Murraylink VIC to SA under repaired NW VIC inland solar, +21.7 pp on QNI QLD to NSW under QLD solar), yet destination residual demand and joint multi-region load coincidence drive the largest regional price-spread and dollar-per-hour expansions (+A$51.88/MWh on VNI VIC to NSW; +A$81.94/MWh and +A$28,442/hr on VIC to SA under multi-region load coincidence; +A$72.86/MWh on Basslink TAS to VIC under Victorian residual demand).

### Exogenous multivariate out-of-sample dominance

To move beyond pairwise contrasts and quantify how much out-of-sample binding variance belongs to local versus cross-regional drivers jointly, gradient-boosted additive models are trained strictly on Discovery (September 2024 to June 2025) and scored out-of-sample on Replication (September 2025 to June 2026). Lagged pre-event headroom is intentionally excluded from the exogenous driver decomposition (when included, one-hour headroom persistence lifts out-of-sample $R^2$ to 0.51–0.80 across mainland routes by absorbing autoregressive state persistence, masking the underlying causal drivers).

| Border | Route | Exogenous OOS $R^2$ | Own-Dest Demand & Ramp | Thermal Coal Deficit | Own-Origin VRE | Third-Region & Competing-Border | NOS Outage | BESS & Gas |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Northern Border | QNI (QLD to NSW) | 0.043 | 38.6% | 0.0% | **54.6%** | 2.5% | 2.9% | 1.3% |
| Northern Border | QNI (NSW to QLD) | 0.150 | **54.1%** | 4.0% | 12.7% | **19.6%** | 7.7% | 2.0% |
| Northern Border | Directlink (QLD to NSW) | 0.357 | 8.9% | 0.3% | **86.6%** | 3.7% | 0.0% | 0.6% |
| Central Spine | VNI (VIC to NSW) | **0.450** | 24.8% | 0.0% | 34.3% | **38.8%** | 0.2% | 1.9% |
| Southern Ring | Heywood (VIC to SA) | 0.162 | **70.7%** | 1.5% | 7.3% | **19.6%** | 0.2% | 0.8% |
| Southern Ring | Heywood (SA to VIC) | 0.305 | 3.5% | 1.9% | **84.7%** | 5.2% | 2.7% | 2.0% |
| Southern Ring | Murraylink (VIC to SA) | 0.320 | 10.2% | 0.7% | **52.5%** | **36.0%** | 0.0% | 0.6% |
| Southern Ring | Murraylink (SA to VIC) | **0.464** | 6.7% | 0.3% | 44.8% | **47.3%** | 0.9% | 0.0% |

Three decisive conclusions emerge from the exogenous out-of-sample dominance split:

- **Cross-regional spillovers rival or exceed local drivers on meshed routes.** Third-region VRE, competing-border flows, and multi-region load coincidence account for 38.8% of out-of-sample binding variance on VNI (VIC to NSW), 47.3% on Murraylink (SA to VIC), 36.0% on Murraylink (VIC to SA), and 19.6% on both QNI (NSW to QLD) and Heywood (VIC to SA).
- **Direction flips invert the dominant layer completely.** On Heywood, westbound binding (VIC to SA) is 70.7% driven by South Australian destination demand and ramps, whereas eastbound binding (SA to VIC) is 84.7% driven by South Australian wind and solar exports.
- **Honest negative $R^2$ on Basslink reflects regime shifts, not model failure.** Exogenous mainland fundamentals yield negative chronological out-of-sample $R^2$ on Basslink (-0.53 northbound, -3.04 southbound) because Basslink operated as an MNSP bidding commercial spreads linked to multi-month Tasmanian hydro storage conditions that shifted structurally between 2024–25 and pre-regulated 2025–26.

### Non-linear compound stress surfaces

Linear additive rankings still understate tail risk because NEM congestion is strongly convex when two stressors align simultaneously. Three two-dimensional stress surfaces isolate these non-linear cliffs across the 22-month physical coverage window:

- **Evening ramp by pre-event headroom:** Entering the 15:00–20:00 ramp window with tight pre-event headroom (bottom tercile) transforms moderate ramps into binding scarcity cliffs across every mainland spine. On VNI VIC to NSW, binding jumps from 9.2% (ample margin, A$4,870/hr cash) to 87.3% (A$177.34/MWh spread, A$38,769/hr). On QNI QLD to NSW, hourly pool cash surges from A$4,002/hr to A$113,363/hr; on Heywood VIC to SA, steep evening ramps under tight pre-headroom multiply hourly cash 11-fold (A$5,435/hr to A$58,928/hr at 54.9% binding).
- **Midday solar by negative origin prices:** When high midday solar collides with sub-zero origin prices, Murraylink VIC to SA binds on **92.5%** of all hours (2.8 MW average headroom, -A$3,553/hr negative residues) versus 35.8% under low-solar positive-price hours, while Heywood SA to VIC jumps from 12.0% to 51.9% binding.
- **Coal availability deficit by NOS outage:** Concurrent thermal capacity loss and active transmission outage sets lift average spreads and hourly settlement cash nonlinearly above either stressor acting alone.

> [!CONTEXT] Why pre-event headroom and exogenous fundamentals serve complementary roles
> For short-horizon operational risk screens (1 to 4 hours ahead), pre-event corridor headroom and active NOS outage status carry the strongest predictive signal (out-of-sample $R^2$ of 0.51 to 0.80 across mainland routes). For structural valuation, seasonal SRA pricing, and portfolio hedging across quarters, however, the exogenous cross-regional drivers in Exhibit 3 and Exhibit 4 explain why headroom tightens in the first place.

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
- **Northwest Victorian solar (`LIMOSF11`):** Leads Murraylink's economic influence register at A$5.8m, confirming the physical link between midday Sunraysia solar generation and Murraylink transfer constraints.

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

The Northern Border connects Queensland's coal and utility-solar surplus hub to New South Wales's evening load sink across two parallel interconnectors: the regulated 330 kV AC backbone (QNI, nominally ~1,078 MW southbound and ~600 MW northbound) and the parallel 107 MW HVDC link (Directlink). Because AEMO settles both links into unified NSW–QLD directional SRA pools, evaluating QNI without Directlink misstates both physical congestion states and settlement cash.

### Step 1: Physical trigger and constraint anatomy

Repaired five-minute binding classification eliminates the 67.3% (QNI southbound) to 93.5% (Directlink northbound) unknown rates that blinded v1. Across September 2024 to June 2026, QNI binds on 26.6% of southbound intervals (QLD to NSW) and 10.5% of northbound intervals (NSW to QLD), while parallel Directlink binds on 21.4% southbound and 25.3% northbound.

On QNI southbound, 55.4% of all 4,222 binding onsets are flow-led surges into thermal and voltage ceilings, while 29.0% are limit-led contractions. Companion contraction decomposition confirms that fixed-equation RHS dynamic rating and system-strength shifts account for 43.5% of QNI southbound contraction MW, followed by equation switches (31.2%) and LHS generator ramps (25.3%) [R1]. On QNI northbound, the balance reverses toward equation switches (36.5%) and LHS generator ramps (33.5%). Economically, Snowy Hydro's `TUMUT3` tops tight-headroom generator rent influence across both links (A$82.4m on QNI and A$85.8m on Directlink), while thermal equations (A$75.1m), operational test and stability equations (A$73.4m), and FCAS/ROCOF constraints (A$37.4m) dominate QLD to NSW binding cash.

### Step 2: Cross-regional and parallel-corridor coupling

The Northern Border is tightly coupled to southern NEM meteorology via New South Wales. When Victoria and South Australia experience high wind output, northbound VNI imports flood into New South Wales, lowering NSW marginal prices and displacing southbound QNI transfer. Conversely, during southern wind lulls or NSW coal outages, NSW pulls simultaneously from both QNI southbound and VNI northbound. Parallel co-binding between QNI and Directlink is the rule rather than the exception: when QNI contracts sharply, Directlink co-contracts in 53.1% of episodes (1.86 times baseline) [R1].

### Step 3: Calipered out-of-sample cross-regional evidence

Across 29 replicated route-driver cells on the Northern Border (all verified independently in Discovery and Replication with median `|SMD|` below 0.06), four distinct cross-regional mechanisms stand out:

| Route | Cross-Regional Driver | Matched Hours (Rate) | Max \|SMD\| | Bind Δ (pp) | Flow Δ (MW) | Spread Δ (A$/MWh) | Pool Cash Δ (A$/hr) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| QNI (QLD to NSW) | Origin Solar (QLD) | 1,628 (97.4%) | 0.157 | **+21.7** | +169 | +11.65 | +A$5,918 |
| Directlink (QLD to NSW) | Origin Solar (QLD) | 1,572 (94.0%) | 0.133 | **+24.1** | +3 | -15.48 | -A$19,430 |
| QNI (QLD to NSW) | Third-Region VRE (VIC+SA Wind) | 3,924 (97.9%) | 0.092 | **-5.8** | -169 | -21.07 | -A$8,883 |
| QNI (NSW to QLD) | Third-Region VRE (VIC+SA Wind) | 3,968 (99.0%) | 0.059 | **+7.7** | +160 | +34.26 | +A$2,479 |
| QNI (NSW to QLD) | Competing-Border Flow (VNI to NSW) | 3,967 (98.9%) | 0.057 | **+6.3** | +133 | +24.35 | +A$1,108 |
| QNI (NSW to QLD) | Origin Wind (NSW) | 3,986 (99.4%) | 0.027 | **+5.9** | +180 | +19.64 | +A$1,786 |
| Directlink (QLD to NSW) | Joint Multi-Region Load Coincidence | 3,999 (99.7%) | 0.001 | -7.2 | +19 | **+41.37** | **+A$43,826** |

These hourly contrasts corroborate the companion Congestion Drivers matched day-pair study (264–267 day-pairs), which independently measured that high Queensland evening temperatures shift QNI transfer by +335.0 MW and +A$128.97/MWh, high NSW thermal generation deficits shift QNI by +225.5 MW and +A$101.63/MWh, and Victorian evening wind surges swing QNI by +382.5 MW and +A$133.34/MWh across the NSW–QLD border. Furthermore, evening ramp stress interacts sharply with pre-event margin: when QNI southbound enters evening hours with tight pre-event headroom (bottom tercile), binding jumps from 1.1% to 58.8%, spreads flip from -A$21.61/MWh to +A$98.33/MWh, and hourly pool cash rises 28-fold (A$4,002/hr to A$113,363/hr).

### Step 4: Settlement residue ledger and auction pricing

Over the 22-month physical coverage window, complete contiguous QLD to NSW border spells total 5,122 episodes capturing A$236.6m (up from zero complete border spells in v1's strict divergence filter). Of total QLD to NSW positive cash, A$209.0m accumulates under simultaneous QNI and Directlink co-binding, A$23.7m under QNI-only binding, A$2.0m under Directlink-only binding, A$2.0m under NRM clamping, A$22.6m under unconstrained loss separation, A$31.5m under excluded intervention or violation runs, and **A$0.0m** in residual unknown. On the reverse NSW to QLD path, A$24.8m accrues during co-binding and A$4.2m under NRM clamping. In SRA auctions across 22 quarters, QLD to NSW clears at a persistent discount (1.43x realised-to-clearing overall, 1.41x ex-2022), whereas NSW to QLD clears close to ex-2022 fair value (0.97x ex-2022, 1.00x all quarters).

### Step 5: Dated five-minute replay cases

Four dated episodes embedded in Interactive Lab 2 anchor these mechanics in five-minute telemetry:

- **Winter eastern-seaboard scarcity peak (26 June 2025, 17:45 NEM):** QNI southbound bound under operational raise-contingency control (`QN+RAISE_NIL`) while parallel Directlink diverged, generating A$46.42m of positive QLD to NSW pool cash inside six hours (peak spread A$6,215/MWh) on the exact same winter evening that Basslink recorded its peak A$11.99m scarcity spike.
- **Voltage-stability evening peak (15 March 2025, 18:05 NEM):** QNI bound southbound on `Q^^N_NIL_SRAR` (Armidale–Sapphire voltage stability), pushing peak spreads to A$17,289/MWh and generating A$9.69m inside six hours.
- **Summer northbound transient-stability surge (15 January 2026, 18:55 NEM):** Queensland summer evening scarcity pulled QNI northbound into `N::Q_8C8J_KC_N-2` (peak spread A$19,648/MWh, A$1.57m in six hours).
- **Counter-price NRM clamping reversal (11 November 2024, 18:05 NEM):** An inverted spread (-A$14,192/MWh) triggered `NRM_QLD1_NSW1`, incurring -A$538.5k in negative residue inside six hours.

## 7. Central Spine: Victoria to New South Wales (VNI)

VNI is the electrical and financial backbone of the National Electricity Market. Sitting between Victorian brown coal, wind, and Snowy hydro generation in the south and Australia's largest evening demand sink in New South Wales to the north, VNI links the northern and southern halves of the grid and generates the single largest cumulative positive SRA pool (A$730.9m across 19 quarters) alongside the largest negative-residue exposure (-A$169.8m on NSW to VIC) [R3].

### Step 1: Physical trigger and constraint anatomy

With standing metadata unified and cross-direction poisoning removed, VNI achieves 0.00% unknown intervals in both directions across all 192,384 five-minute observations. Binding asymmetry is stark: VNI northbound (VIC to NSW) binds on 39.9% of all five-minute intervals (almost entirely Tier 1 exact duals at 39.6%), whereas VNI southbound (NSW to VIC) binds on 15.6% of intervals, of which 4.32% (more than a quarter of all southbound binding) is AEMO NRM or discretionary clamping rather than ordinary thermal congestion.

Onset anatomy shows that 54.3% of VNI northbound binding starts are flow-led surges and 34.8% are limit-led contractions (50.6% flow-led versus 37.8% limit-led southbound). Across all 7,484 sharp 30-minute limit contractions audited in Constraint Pressure Atlas v2 [R1], discrete equation switches account for 49.7% of northbound and 53.0% of southbound contraction MW, while LHS generator ramps explain 37.3% northbound and 28.5% southbound. Snowy Hydro's `TUMUT3` (A$103.7m tight-headroom rent weight) and `UPPTUMUT` (A$34.8m) dominate VNI's LHS economic pressure, while voltage stability (A$116.6m), transient stability (A$51.8m), and thermal limits (A$39.3m) account for 99% of northbound binding cash.

### Step 2: Cross-regional and multi-border coupling

VNI acts as the NEM's primary shock absorber between South Australian/Victorian wind and Queensland/NSW thermal balance. High South Australian wind pushes exports eastward across Heywood into Victoria, depressing Victorian spot prices and driving VNI northbound toward its ceiling. Conversely, high southbound flows on QNI into New South Wales relieve northbound VNI transfer pressure by competing for the same NSW load sink. VNI is also the hub of cross-corridor contagion: a sharp VNI contraction coincides with a simultaneous Heywood contraction in 46.8% of episodes (1.60 times baseline) and a QNI contraction in 44.8% of episodes (1.55 times baseline) [R1].

### Step 3: Calipered out-of-sample cross-regional evidence

All 18 replicated VNI route-driver cells pass strict balance (`|SMD|` from 0.003 to 0.130, match rates 95.2% to 99.8%):

| Route | Cross-Regional Driver | Matched Hours (Rate) | Max \|SMD\| | Bind Δ (pp) | Flow Δ (MW) | Spread Δ (A$/MWh) | Pool Cash Δ (A$/hr) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| VNI (VIC to NSW) | Origin Wind (VIC) | 3,967 (98.9%) | 0.130 | **+28.8** | +501 | -3.89 | **+A$27,392** |
| VNI (VIC to NSW) | Third-Region VRE (SA Wind + QLD Solar) | 3,851 (96.0%) | 0.079 | **+17.1** | -220 | +10.24 | +A$823 |
| VNI (VIC to NSW) | Destination Residual Demand (NSW) | 3,987 (99.4%) | 0.014 | -5.7 | **+381** | **+51.88** | **+A$13,211** |
| VNI (VIC to NSW) | Joint Multi-Region Load Coincidence | 3,901 (97.3%) | 0.035 | -9.7 | +285 | +42.82 | +A$7,452 |
| VNI (VIC to NSW) | Competing-Border Flow (QNI to NSW) | 3,816 (95.2%) | 0.080 | **-5.0** | -145 | +10.42 | -A$444 |
| VNI (VIC to NSW) | BESS Net Discharge Differential | 3,937 (98.2%) | 0.061 | **-10.6** | +35 | **-28.64** | **-A$8,145** |
| VNI (NSW to VIC) | Third-Region VRE (SA Wind + QLD Solar) | 3,847 (95.9%) | 0.077 | **+8.3** | +81 | -25.44 | +A$288 |
| VNI (NSW to VIC) | Active NOS Transmission Outage | 7,879 (99.8%) | 0.003 | **+6.3** | +78 | -16.22 | +A$710 |

Two subtle physical relationships stand out in this table. First, Victorian wind availability is the single largest mechanical driver of VNI northbound binding (+28.8 pp binding, +501 MW flow, +A$27,392/hr positive pool cash because higher volume offsets a modest -A$3.89/MWh spread change), whereas NSW residual demand drives the largest price-spread expansion (+A$51.88/MWh and +381 MW flow). Second, the BESS net discharge differential exhibits a replicated negative contrast (-10.6 pp binding, -A$28.64/MWh spread, -A$8,145/hr cash): when New South Wales utility batteries discharge aggressively relative to Victoria during evening peaks, they shave the NSW price spike and relieve VNI northbound congestion.

Non-linear compound stress is most acute on VNI during evening transitions: entering the 15:00–20:00 window with tight pre-event headroom lifts VNI northbound binding from 9.2% (ample margin, A$2.94/MWh spread, A$4,870/hr cash) to 87.3% (A$177.34/MWh spread, A$38,769/hr cash). On the network-topology axis, Outage Risk Handbook v2 records VNI's single worst N-1-1 concurrent outage penalty in the NEM (-776 MW super-additive transfer loss under simultaneous `N-BABU` and `N-X_03+4_WG_CLOSE` outages) [R2].

### Step 4: Settlement residue ledger, NRM clamping, and auction efficiency

During September 2024 to June 2026, VNI northbound generated A$207.7m in primary-link binding cash across 4,781 complete spells, plus A$13.6m in unconstrained loss residue, A$1.5m under NRM clamping, A$4.7m under excluded runs, and A$0.0m unknown. Southbound NSW to VIC earned A$30.6m in primary binding cash (dominated by A$29.5m voltage stability) while accumulating severe negative residues (-A$41.6m during unconstrained loss inversions and -A$34.9m during NRM clamping across the 22-month window, matching the A$98.5m 24-month forced counter-price exposure in Atlas v2) [R1]. Because VNI northbound is the deepest SRA market in Australia (39,792 bid rows, 1,070 units bid per tranche), ex-2022 auction clearing prices sit almost exactly at realised payouts (0.98x ex-2022, 1.02x all quarters), whereas thinner NSW to VIC clears at a steep 1.72x ex-2022 discount due to negative-residue dilution risk and low weekly hedge effectiveness (11% variance reduction) [R3].

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four distinct VNI five-minute episodes:

- **Late-spring NSW evening thermal peak (26 November 2024, 17:40 NEM):** VNI northbound bound on thermal constraint `N>>NIL_998_18` while QNI simultaneously poured power southward into NSW, driving a A$17,320/MWh spread and A$3.67m of pool cash in six hours.
- **Summer Victorian heatwave reverse surge (3 February 2025, 19:05 NEM):** Extreme southern evening demand reversed VNI southbound into voltage-stability limit `N^^V_CTMN_1` (peak spread A$11,070/MWh, A$1.84m cash in six hours).
- **Limit-led transient-stability contraction (15 March 2025, 16:30 NEM):** Constraint `N::N_CTMN_2` stepped down northbound capacity ahead of the same evening peak that later bound QNI southbound.
- **Midday counter-price reversal (6 November 2024, 14:10 NEM):** Voltage-stability equation `V^^N_NIL_1` trapped flow against a -A$622/MWh spread, burning -A$118.7k in negative residue inside six hours.

## 8. Southern Ring: Heywood, Murraylink, and Project EnergyConnect

The Southern Ring is the most operationally complex border in the NEM and the region undergoing the largest structural transformation through 2027. Historically, South Australia connected to Victoria solely via the 275 kV AC Heywood interconnector (~600 MW nominal) and the parallel 220 MW HVDC Murraylink interconnector, both pooled into unified VIC–SA directional SRA buckets. The staged commissioning of Project EnergyConnect (PEC, `NSW1-SA1`) closes the SA–VIC–NSW electrical loop for the first time, redirecting parallel flows and triggering the AEMC ERC0386 loop-settlement regime [S05, R4].

### Step 1: Physical trigger and constraint anatomy

Eliminating v1's unknown-state poisoning (which had left 67.3% of Murraylink VIC to SA and 20.1% of Heywood VIC to SA unattributed) reveals why the Southern Ring binds more frequently than any other border. Across September 2024 to June 2026, Murraylink binds on 49.8% of westbound (VIC to SA) intervals and 46.5% of eastbound (SA to VIC) intervals, while Heywood binds on 24.9% westbound and 19.8% eastbound.

Limit-led contractions play an outsized role on both links: 32.8% to 37.2% of Heywood onsets and 32.7% to 37.4% of Murraylink onsets are limit-led. Physically, Heywood is governed by synchronous stability, system-strength, ROCOF/UFLS contingency limits (protecting South Australia against separation events), and dynamic test limits (A$66.2m operational/stability test limits, A$28.2m stability/system strength, and A$16.9m transient stability cash on VIC to SA). Economically, battery storage (`KESSB1`, A$6.0m rent weight) leads Heywood's generator pressure register while northwest Victorian utility solar (`LIMOSF11`, A$5.8m) leads Murraylink [R1].

### Step 2: Repaired NW VIC inland solar, third-region VRE, and parallel divergence

Restoring unconditional hourly solar availability across the 12-plant northwest Victorian and Murray River solar cluster (from 18 usable hours in v1 to 4,669 midday hours in v2, averaging 465 MW) finally unlocks Murraylink's daytime bottleneck. When NW VIC solar surges during negative-price midday hours, Murraylink westbound binding climbs to **92.5%** (average headroom just 2.8 MW, generating -A$3,553/hr of negative residues) versus 35.8% during low-solar positive-price midday hours. Parallel co-binding between Heywood and Murraylink is tightly coupled: a Heywood contraction coincides with a Murraylink contraction in 44.9% of episodes (1.63 times baseline), and both links co-bind across 86.5% to 87.2% of tight-headroom hours [R1].

### Step 3: Calipered out-of-sample cross-regional evidence

Across 31 replicated Southern Ring route-driver cells, distinct westbound scarcity and eastbound renewable-export regimes emerge cleanly:

| Route | Cross-Regional Driver | Matched Hours (Rate) | Max \|SMD\| | Bind Δ (pp) | Flow Δ (MW) | Spread Δ (A$/MWh) | Pool Cash Δ (A$/hr) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Murraylink (VIC to SA) | NW VIC Inland Solar (Repaired U2) | 1,604 (95.9%) | 0.161 | **+22.9** | +76 | -0.85 | +A$41 |
| Murraylink (VIC to SA) | Origin Wind (VIC) | 3,983 (99.3%) | 0.017 | **+21.5** | -38 | -60.17 | -A$12,421 |
| Heywood (SA to VIC) | Origin Wind (SA) | 3,944 (98.4%) | 0.101 | **+17.4** | **+298** | **+59.27** | +A$2,139 |
| Murraylink (SA to VIC) | Third-Region VRE (NSW+QLD VRE) | 3,483 (86.9%) | 0.268 | **+17.6** | -75 | +0.16 | -A$475 |
| Heywood (SA to VIC) | Third-Region VRE (NSW+QLD VRE) | 3,484 (86.9%) | 0.257 | **+15.0** | +11 | +1.81 | -A$495 |
| Murraylink (VIC to SA) | Joint Multi-Region Load Coincidence | 4,005 (99.9%) | 0.000 | -16.3 | +52 | **+81.94** | **+A$28,442** |

These findings align closely with the Congestion Drivers matched day-pair audit, where South Australian evening residual demand expanded Heywood transfer by +362.0 MW, regional spread by +A$184.51/MWh, and daily SRA payout by +A$561.52/unit/day. Evening ramp sensitivity is highly non-linear on Heywood VIC to SA: steep evening ramps combined with tight pre-event headroom push binding from 7.1% (A$5,435/hr cash) to **54.9%** (mean spread A$132.36/MWh, mean cash **A$58,928/hr**, an 11-fold surge).

### Step 4: Settlement ledger and Project EnergyConnect (ERC0386) ring closure

Repairing unknown states restores 6,713 complete VIC to SA border spells capturing A$149.3m during September 2024 to June 2026 (compared with just two spells totaling A$89.70 in v1's divergence filter). Co-binding between Heywood and Murraylink generates A$119.9m (80% of binding VIC to SA cash), Heywood-only binding adds A$15.2m, Murraylink-only binding adds A$5.9m, NRM clamping accounts for A$8.3m, unconstrained loss separation accounts for A$7.1m, excluded runs account for A$10.6m, and residual unknown stands at **A$0.0m**. Across 22 SRA auctions, VIC to SA clears at a persistent discount (1.36x realised-to-clearing overall, 1.33x ex-2022) while offering the highest weekly spread hedge effectiveness in the NEM (59% variance reduction) [R3].

Looking forward, observed commissioning telemetry across 15,264 five-minute intervals in companion report PEC v2 confirms that EnergyConnect (`NSW1-SA1`) already reached 350 MW staged transfer with 31.2% VNI reverse ring coupling and 12.8% Heywood forward ring coupling [R4]. Under AEMC's ERC0386 looped-network settlement rule, scaling EnergyConnect from 150 MW to 350 MW and 800 MW expands total southern-ring net positive loop residues from A$519.1m (pre-PEC baseline) to A$814.4m (350 MW) and A,244.9m (800 MW), shifting 40.8% to 58.2% of loop cash directly onto the new SA–NSW arms while reallocating A$164.7m of historical VIC to NSW pass-through residue toward direct SA to NSW settlement [R4, R5].

### Step 5: Dated five-minute replay cases

Interactive Lab 2 captures four Southern Ring five-minute episodes:

- **Summer SA evening scarcity spike (6 January 2026, 19:40 NEM):** Heywood bound westbound on dynamic stability constraint `VS_600_TEST` during an Adelaide heatwave evening, driving a A$20,049/MWh spread and A$6.57m of VIC to SA pool cash in six hours.
- **Morning parallel divergence between Heywood and Murraylink (6 September 2024, 09:55 NEM):** Heywood bound on thermal equation `S>>NIL_TBTU_TBTU_1` while Murraylink remained unconstrained, producing a A$17,491/MWh spread and A$1.68m inside six hours.
- **Ten-minute evening heatwave polarity flip (27 January 2026, 17:40–17:50 NEM):** Counter-price flow on Heywood VIC to SA (-A$1,703/MWh, -A$270.7k negative residue) inverted within ten minutes into eastbound SA to VIC thermal binding (`V>>NIL_MLGT_MLGT`, A$2,891/MWh spread).
- **Late-evening transient-stability limit contraction (21 October 2025, 21:25 NEM):** `V::N_NIL_V1` stepped down westbound transfer limit during a Victorian wind shift, illustrating cross-corridor coupling between VNI and Heywood equations.

## 9. Bass Strait: Basslink and the Regulated Transition

Basslink (594 MW nominal northbound TAS to VIC, 478 MW southbound VIC to TAS) links Tasmania's multi-year hydroelectric storage reservoirs and wind fleet to mainland Victoria via a 370 km subsea HVDC cable. Unlike mainland AC interconnectors, Basslink operated historically as a Market Network Service Provider (MNSP) bidding directional transfer capacity into NEMDE rather than generating auctioned SRA pools, until the Australian Energy Regulator's prescribed-transmission conversion brought Basslink into the regulated SRA framework from 2026 Q3 [S04, R3].

### Step 1: Physical trigger and constraint anatomy

In v1, 85.0% of all Basslink five-minute intervals were discarded as unknown because Basslink's dominant setters are mainland and Tasmanian FCAS contingency constraints (`F_T++NIL_ML_L6`, `F_MAIN++NIL_MG_R6`, `V_T_NIL_FCSPS`), rate-of-change ramp constraints (`TVBL_ROC`, `VTBL_ROC`), and no-go-zone bid envelopes (`T_BLINK_VT_NGZ`) that sit outside standard AC standing factor tables. Flagship v2 reduces Basslink unknowns to 0.01% northbound (TAS to VIC) and 0.24% southbound (VIC to TAS).

Repaired telemetry shows Basslink binds on 39.2% of southbound intervals (VIC to TAS) versus 17.0% of northbound intervals (TAS to VIC). Roughly one-third of binding onsets in both directions are limit-led contractions (31.8% northbound, 32.4% southbound), driven primarily by FCAS contingency limits and Tasmanian frequency-control protection scheme (FCSPS) ceilings. Indeed, ROCOF/UFLS/FCAS equations account for **A$93.0m** of VIC to TAS notional binding cash and **A$16.8m** of TAS to VIC notional cash across September 2024 to June 2026, while mainland battery unit `MREHA3` (A$3.0m tight-headroom rent weight) tops Basslink's generator economic pressure register [R1].

### Step 2: Bidirectional hydro-wind arbitrage and third-region SA wind spillovers

Basslink operates as a giant bidirectional storage valve arbitrating mainland wind and solar surpluses against Tasmanian hydro water value. When Victorian and South Australian wind output surges, mainland spot prices drop below Tasmanian hydro shadow values, swinging Basslink southbound to charge Tasmanian reservoirs (while conserving hydro headwater). When mainland evening demand spikes or Victorian brown coal units trip, Basslink reverses northbound at up to 594 MW to capture Victorian scarcity prices.

Crucially, Basslink exhibits one of the cleanest third-region spillover chains in the NEM: South Australian wind surges push flow eastward across Heywood into Victoria, depress Victorian prices, and swing Basslink strongly southbound even when Tasmanian local demand has not moved.

### Step 3: Calipered out-of-sample cross-regional evidence

Fourteen Bass Strait route-driver cells replicate out-of-sample with tight balance (`|SMD|` 0.001 to 0.100 on 13 of 14 cells):

| Route | Cross-Regional Driver | Matched Hours (Rate) | Max \|SMD\| | Bind Δ (pp) | Flow Δ (MW) | Spread Δ (A$/MWh) | Notional Cash Δ (A$/hr) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Basslink (VIC to TAS) | Origin Wind (VIC) | 3,962 (98.9%) | 0.022 | **+6.2** | +91 | +32.41 | +A$3,793 |
| Basslink (VIC to TAS) | Third-Region VRE (SA+NSW Wind) | 3,965 (98.9%) | 0.033 | **+4.8** | **+96** | **+29.20** | +A$3,274 |
| Basslink (VIC to TAS) | Origin Solar (VIC) | 1,641 (98.1%) | 0.100 | -5.1 | +57 | +30.23 | +A$6,601 |
| Basslink (VIC to TAS) | Competing-Border Flow (Heywood to VIC) | 3,958 (98.7%) | 0.036 | -0.3 | +60 | +5.97 | +A$2,812 |
| Basslink (TAS to VIC) | Destination Residual Demand (VIC) | 3,955 (98.7%) | 0.001 | -1.1 | **+219** | **+72.86** | **+A$9,362** |
| Basslink (TAS to VIC) | Joint Multi-Region Load Coincidence | 3,984 (99.4%) | 0.003 | -1.2 | +171 | +55.25 | +A$8,455 |
| Basslink (TAS to VIC) | Thermal Coal Deficit (VIC) | 3,970 (99.0%) | 0.009 | +1.1 | +64 | +15.06 | +A$2,715 |
| Basslink (TAS to VIC) | Third-Region VRE (SA+NSW Wind) | 3,951 (98.6%) | 0.025 | +0.4 | **-115** | **-34.26** | **-A$4,700** |

The bidirectional symmetry across South Australian and Victorian wind is exact: high third-region VRE swings Basslink flow by +96 MW southbound (+A$29.20/MWh VIC to TAS spread) and -115 MW northbound (-A$34.26/MWh TAS to VIC spread), confirming the Congestion Drivers day-pair finding that SA evening wind shifts Basslink by -285.7 MW and -A$94.98/MWh.

### Step 4: Notional residue ledger and 2026 Q3 regulated conversion

Across the 22-month physical coverage window, Basslink generated A$189.7m in total notional positive residue (A$144.5m VIC to TAS and A$45.2m TAS to VIC; A$530.8m across all 19 quarters). Unlike mainland AC links, a substantially larger share of Basslink's historical notional residue occurred while non-binding on transmission equations (A$35.4m on VIC to TAS and A$23.4m on TAS to VIC) because MNSP commercial bid-band thresholds and HVDC subsea losses separated prices even when physical cable transfer limits were not binding.

As Basslink transitions into a regulated prescribed interconnector from 2026 Q3 [S04], two regime changes alter how these historical notional numbers translate into regulated SRA value: first, MNSP commercial bidding disappears, increasing physical utilisation and shifting value from unconstrained bid-band spreads into binding FCAS and cable-rating hours; second, inaugural SRA auction bids (2,876 bid rows across 12 contracts in the local archive) cleared TAS to VIC at A$6,565/unit and VIC to TAS at A$8,000/unit, pricing substantial forward value into both legs of the Bass Strait arbitrage.

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four Bass Strait five-minute episodes:

- **Mainland winter scarcity and FCAS ceiling (26 June 2025, 20:45 NEM):** On the same eastern-seaboard winter scarcity evening that produced A$46.4m on QNI, Basslink northbound hit FCAS contingency constraint `F_T++NIL_ML_L6`, capturing A$11.99m of notional residue inside six hours (peak spread A$15,307/MWh).
- **Early-morning HVDC no-go-zone surge (3 December 2024, 06:30 NEM):** Southbound transfer bound against operational envelope `T_BLINK_TV_NGZ` during a A$12,042/MWh morning separation.
- **FCAS limit-led morning contraction (2 December 2024, 05:55 NEM):** `F_T++NIL_ML_L6` tightened northbound export limits ahead of the morning Victorian ramp.
- **Winter ramp-rate counter-price reversal (21 June 2026, 18:00 NEM):** Basslink's rate-of-change limit (`TVBL_ROC`) trapped flow during a sudden -A$20,123/MWh mainland price swing, producing -A$281.9k of negative notional residue inside six hours.

## 10. SRA Auction Bid Stacks, Hedging Limits, and Interactive Analytics Labs

Every physical bottleneck, third-region spillover, transmission outage, and battery price-setter shift documented in Parts I through III ultimately prices into AEMO's quarterly Settlement Residue Auctions (SRA) [S03, R3]. This closing chapter integrates all 21 previously unused local SRA auction bid-stack archives (199,204 deduplicated bids across 22 auctions and 264 quarterly contracts), absorbs the non-duplicate cap-strip and portfolio-exposure insights from the v1 appendices [R5], and embeds two offline interactive labs for direct desk exploration.

### SRA auction bid-stack depth and persistent clearing discounts

Aggregating the full historical bid stack alongside auction clearing prices and settled quarterly payouts per unit reveals a pronounced structural split between chronically under-cleared directional corridors and nearly fairly priced corridors:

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

1. **Structural clearing discounts concentrate on high-volatility scarcity paths.** Even after stripping out the 2022 winter crisis (where realised multiples reached 2.28x to 3.53x), auction clearing prices lag realised payouts by 1.41x on QLD to NSW, 1.33x on VIC to SA, and 1.72x on NSW to VIC. By contrast, heavily traded VIC to NSW (1,070 units bid per tranche, 0.98x ex-2022), NSW to QLD (0.97x ex-2022), and SA to VIC (0.96x ex-2022) clear within three percentage points of realised ex-2022 payouts, demonstrating that the overall 1.51x system-wide auction ratio reported in Valuation v3 [R3] is driven jointly by extreme 2022 convexity and persistent risk discounts on QLD to NSW and VIC to SA.
2. **Tight top-of-book competition masks steep lower-stack falloff.** Across all six legacy regulated directions, the MW-weighted top-decile bid price (P90) sits just 1.04x to 1.11x above the auction clearing price, while the median bid (P50) sits 45% to 66% below clearing. A deep wall of opportunistic low-priced bids sits below clearing, ensuring high headline bid-to-offer coverage (5.8x) while leaving clearing prices highly sensitive to the top decile of gentailer and trading-desk bids.
3. **Inaugural regulated Basslink auction pricing.** The first regulated Basslink auction records 2,876 bid rows across 12 contracts, with bidders clearing TAS to VIC at A$6,565/unit (P90 A$7,776) and VIC to TAS at A$8,000/unit (P90 A$12,961), reflecting early valuation uncertainty during Basslink's transition into the prescribed transmission framework [S04].

### Why SRAs are imperfect spread hedges and cannot be stripped cleanly with caps

Two commercial mechanics absorbed from the v1 appendices and Valuation v3 explain why inter-regional market participants demand steep risk discounts on SRA units [R3, R5]:

- **Volume-dependent curtailment destroys linear spread replication.** Across 256 weekly observations, SRA units eliminate 59% of weekly inter-regional spread variance on VIC to SA and 52% on QLD to NSW, but only 19% on VIC to NSW, 11% on NSW to VIC, and 6% on SA to VIC. When a transmission outage or NRM clamp cuts physical interconnector flow precisely as the regional price spread spikes, the SRA payout shrinks (or halts) right when the hedger needs protection most.
- **Cap strips remove the upper leg from a swap, not from an SRA.** Selling a matched A$300/MWh regional cap spread strips the scarcity leg cleanly from a fixed-volume inter-regional swap. It does NOT replicate or strip the same dollars from an SRA unit because an SRA's exposure to cap-band intervals above A$300/MWh scales with actual metered flow during those exact scarcity intervals, which varies with outage states, LHS hydro/BESS ramps, and marginal loss factors [R5].
- **Portfolio retail exposure confounding.** Major gentailer physical generation, retail load, and swap/cap books sit across multiple borders simultaneously. Observed bidding aggressiveness in SRA auctions reflects portfolio-level basis insurance against forced coal outages and retail load spikes rather than standalone expected-value arbitrage.

### ERC0386 loop settlement and structural transformation of the southern ring

Finally, forward SRA valuation cannot extrapolate historical Victorian pass-through residues without adjusting for Project EnergyConnect (PEC) under AEMC rule determination ERC0386 [S05, R4]. As PEC scales from its initial 150 MW commissioning stage through 350 MW toward full 800 MW transfer capability, audited PEC v2 loop-bridge simulations demonstrate that the new direct NSW–SA arms capture 40.8% of total southern-ring net loop residues at 350 MW (A$814.4m ring total) and 58.2% at 800 MW (A,244.9m ring total), while cutting negative net-loop residues by up to 85%. Portfolio managers holding legacy VIC to NSW and VIC to SA SRA units must therefore price explicit ring reallocation alongside the physical drivers audited in Part III.

> [!TAKEAWAY] Combining physical driver diagnostics with auction valuation discipline
> Profitable inter-regional risk management in the modern NEM requires tracking four coupled quantities simultaneously: the physical binding mechanism (flow-led versus NOS limit-led), the cross-regional competing-border buffer, the local marginal price-setter mix (BESS and hydro versus coal), and the structural discount or premium embedded in the top decile of the SRA auction bid stack.

### Interactive Lab 1: Cross-Regional Driver and Border Matrix Explorer

Use the client-side explorer below to inspect all 120 calipered block-matched route-driver contrasts across every border, driver layer, verification gate, and outcome metric (binding share, transfer flow, regional spread, and settled hourly pool cash).

### Interactive Lab 2: Five-Minute Event Replay Lab

Select any of the 20 curated dated five-minute NEM episodes below to inspect synchronized physical flow, reported dispatch limit, parallel sibling and third-region transfers, origin and destination spot prices, five-minute pool cash, regional residual demand, origin wind and solar output, five-minute BESS net discharge, and active binding constraint equations across the six-hour window surrounding each episode peak.

## Appendix A. Mathematical Identities and Methodological Gates

This appendix consolidates the formal equations, matching balance standards, and verification gates governing Flagship v2. All timestamps align to fixed NEM market time (UTC+10, no daylight saving) using interval-ending conventions; hourly aggregates require complete 12-interval coverage unless explicitly noted.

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
\text{Tier 1 Exact Dual}, & \text{if } \mathcal{B}_{\ell,d,t} > 0 \text{ or (standing-verified setter and } |v_{\ell,d,t}| > 10^{-9}\text{)}, \\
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

### A.5 Verification gates enforced on Flagship v2

| Gate | Specification | Observed v2 Outcome | Status |
| :--- | :--- | :--- | :--- |
| Coverage Repair (U1) | Unknown 5-min intervals below 5.0% on every corridor | 0.02% overall (0.00% on 10/12 routes) | Passed |
| Tier 2 False-Positive Check | Zero named setters with non-zero dual and headroom > 5 MW | 0 intervals across 2,308,608 rows | Passed |
| Exact Cash Reconciliation | Max absolute diff <= A$0.01 across all 152 direction-quarters | A$4.47e-08 | Passed |
| Matching Balance (U2/U3) | Median max |SMD| <= 0.15 and match rate >= 50% | Median |SMD| 0.032, match 98.8% | Passed |
| Editorial Standard | Zero em-dashes, zero hype, zero raw filenames in prose | Verified by automated prose linter | Passed |
| Offline HTML Integrity | Self-contained < 8 MB, zero external HTTP, desktop & mobile QA | Verified via headless Chromium Playwright QA | Passed |

## Appendix B. Data Lineage, Relocated Schemas, and Reproducibility

To keep body chapters focused on physical and financial mechanics, technical table layouts, repository boundaries, and rebuild commands are consolidated here. All raw archives and fitted local datasets remain outside version control; compact aggregate evidence tables, source code, tests, manifests, and deliverables are committed cleanly.

### B.1 Repository architecture and baseline preservation

Flagship v2 is engineered as a standalone analytical package and report directory. The frozen v1 baseline report and its source modules remain completely untouched so historical audit trails and regression tests stay reproducible.

```text
nemic/attribution/v2/
  __init__.py          Shared route order, four-border map, Discovery/Replication splits
  binding_repair.py    U1 standing-table union, two-tier binding recovery, exact cash recon
  cross_regional.py    U2/U3/U5 5-region hourly panel, fixed inland solar, calipered engine, Shapley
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
