## 3. Five-Region Cross-Regional Driver Matrix and Multivariate Dominance

The core analytical shortcoming of baseline v1 was univariate single-driver tunnel vision [R5]. Testing one isolated variable per direction on binary onset counts, while forcing exact matches on semicolon-concatenated topology strings, yielded zero replicated drivers across twelve routes, below-8% match rates on ten routes, and severe covariate imbalance (`max |SMD|` up to 2.72).

Flagship v2 replaces that brittle design with a unified four-layer cross-regional framework evaluated across all {{matrix_total_cells}} route-driver combinations (10 drivers by 12 directions) and four simultaneous market outcomes: hourly binding share (percentage points), transfer flow (MW), regional spot price spread (A$/MWh), and settled hourly pool cash (A$/hr). Structured NOS outage indicators replace exact topology strings, continuous contrasts compare within-block High ($\ge Q_{75}$) versus Low ($\le Q_{25}$) hours under calipered nearest-neighbour matching on pre-event controls, and every contrast is audited independently across Discovery (September 2024 to June 2025) and Replication (September 2025 to June 2026) using seven-day block bootstrap confidence intervals.

### Matching integrity and out-of-sample replication rate

The contrast between v1 and v2 statistical power is stark. Across all {{matrix_total_cells}} route-driver cells, median match rate reaches **{{matrix_med_match_pct}}**, median post-match maximum standardized mean difference drops to **{{matrix_med_smd}}** ({{matrix_balanced_cells}} of {{matrix_total_cells}} cells strictly at or below the 0.15 balance gate), and **{{matrix_replicated_cells}} of {{matrix_total_cells}}** route-driver effects replicate out-of-sample with consistent sign and non-zero seven-day block bootstrap 95% confidence intervals in both Discovery and Replication.

{{exhibit:e03}}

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

{{exhibit:e04}}

Three decisive conclusions emerge from the exogenous out-of-sample dominance split:

- **Cross-regional spillovers rival or exceed local drivers on meshed routes.** Third-region VRE, competing-border flows, and multi-region load coincidence account for 38.8% of out-of-sample binding variance on VNI (VIC to NSW), 47.3% on Murraylink (SA to VIC), 36.0% on Murraylink (VIC to SA), and 19.6% on both QNI (NSW to QLD) and Heywood (VIC to SA).
- **Direction flips invert the dominant layer completely.** On Heywood, westbound binding (VIC to SA) is 70.7% driven by South Australian destination demand and ramps, whereas eastbound binding (SA to VIC) is 84.7% driven by South Australian wind and solar exports.
- **Honest negative $R^2$ on Basslink reflects regime shifts, not model failure.** Exogenous mainland fundamentals yield negative chronological out-of-sample $R^2$ on Basslink (-0.53 northbound, -3.04 southbound) because Basslink operated as an MNSP bidding commercial spreads linked to multi-month Tasmanian hydro storage conditions that shifted structurally between 2024–25 and pre-regulated 2025–26.

### Non-linear compound stress surfaces

Linear additive rankings still understate tail risk because NEM congestion is strongly convex when two stressors align simultaneously. Three two-dimensional stress surfaces isolate these non-linear cliffs across the 22-month physical coverage window:

- **Evening ramp by pre-event headroom:** Entering the 15:00–20:00 ramp window with tight pre-event headroom (bottom tercile) transforms moderate ramps into binding scarcity cliffs across every mainland spine. On VNI VIC to NSW, binding jumps from 9.2% (ample margin, A$4,870/hr cash) to 87.3% (A$177.34/MWh spread, A$38,769/hr). On QNI QLD to NSW, hourly pool cash surges from A$4,002/hr to A$113,363/hr; on Heywood VIC to SA, steep evening ramps under tight pre-headroom multiply hourly cash 11-fold (A$5,435/hr to A$58,928/hr at 54.9% binding).
- **Midday solar by negative origin prices:** When high midday solar collides with sub-zero origin prices, Murraylink VIC to SA binds on **92.5%** of all hours (2.8 MW average headroom, -A$3,553/hr negative residues) versus 35.8% under low-solar positive-price hours, while Heywood SA to VIC jumps from 12.0% to 51.9% binding.
- **Coal availability deficit by NOS outage:** Concurrent thermal capacity loss and active transmission outage sets lift average spreads and hourly settlement cash nonlinearly above either stressor acting alone.

{{exhibit:e05}}

> [!CONTEXT] Why pre-event headroom and exogenous fundamentals serve complementary roles
> For short-horizon operational risk screens (1 to 4 hours ahead), pre-event corridor headroom and active NOS outage status carry the strongest predictive signal (out-of-sample $R^2$ of 0.51 to 0.80 across mainland routes). For structural valuation, seasonal SRA pricing, and portfolio hedging across quarters, however, the exogenous cross-regional drivers in Exhibit 3 and Exhibit 4 explain why headroom tightens in the first place.
