## 7. Central Spine: Victoria to New South Wales (VNI)

VNI is the electrical and financial backbone of the National Electricity Market. Sitting between Victorian brown coal, wind, and Snowy hydro generation in the south and Australia's largest evening demand sink in New South Wales to the north, VNI links the northern and southern halves of the grid and generates the single largest cumulative positive SRA pool (A$730.9m across 19 quarters) alongside the largest negative-residue exposure (-A$169.8m on NSW to VIC) [R3].

### Step 1: Physical trigger and constraint anatomy

With standing metadata unified and cross-direction poisoning removed, VNI achieves 0.00% unknown intervals in both directions across all 192,384 five-minute observations. Binding asymmetry is stark: VNI northbound (VIC to NSW) binds on {{vni_vicnsw_v2_bind}} of all five-minute intervals (almost entirely Tier 1 exact duals at 39.6%), whereas VNI southbound (NSW to VIC) binds on {{vni_nswvic_v2_bind}} of intervals, of which {{vni_nswvic_nrm_pct}} (more than a quarter of all southbound binding) is AEMO NRM or discretionary clamping rather than ordinary thermal congestion.

Onset anatomy shows that 54.3% of VNI northbound binding starts are flow-led surges and 34.8% are limit-led contractions (50.6% flow-led versus 37.8% limit-led southbound). Across all 7,484 sharp 30-minute limit contractions audited in Constraint Pressure Atlas v2 [R1], discrete equation switches account for 49.7% of northbound and 53.0% of southbound contraction MW, while LHS generator ramps explain 37.3% northbound and 28.5% southbound. Snowy Hydro's `TUMUT3` (A$103.7m tight-headroom rent weight) and `UPPTUMUT` (A$34.8m) dominate VNI's LHS economic pressure, while voltage stability (A$116.6m), transient stability (A$51.8m), and thermal limits (A$39.3m) account for 99% of northbound binding cash.

### Step 2: Cross-regional and multi-border coupling

VNI acts as the NEM's primary shock absorber between South Australian/Victorian wind and Queensland/NSW thermal balance. High South Australian wind pushes exports eastward across Heywood into Victoria, depressing Victorian spot prices and driving VNI northbound toward its ceiling. Conversely, high southbound flows on QNI into New South Wales relieve northbound VNI transfer pressure by competing for the same NSW load sink. VNI is also the hub of cross-corridor contagion: a sharp VNI contraction coincides with a simultaneous Heywood contraction in 46.8% of episodes (1.60 times baseline) and a QNI contraction in 44.8% of episodes (1.55 times baseline) [R1].

{{exhibit:e10}}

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

During September 2024 to June 2026, VNI northbound generated A$207.7m in primary-link binding cash across {{vicnsw_spells_v2}} complete spells, plus A$13.6m in unconstrained loss residue, A$1.5m under NRM clamping, A$4.7m under excluded runs, and A$0.0m unknown. Southbound NSW to VIC earned A$30.6m in primary binding cash (dominated by A$29.5m voltage stability) while accumulating severe negative residues (-A$41.6m during unconstrained loss inversions and -A$34.9m during NRM clamping across the 22-month window, matching the A$98.5m 24-month forced counter-price exposure in Atlas v2) [R1]. Because VNI northbound is the deepest SRA market in Australia (39,792 bid rows, 1,070 units bid per tranche), ex-2022 auction clearing prices sit almost exactly at realised payouts (0.98x ex-2022, 1.02x all quarters), whereas thinner NSW to VIC clears at a steep 1.72x ex-2022 discount due to negative-residue dilution risk and low weekly hedge effectiveness (11% variance reduction) [R3].

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four distinct VNI five-minute episodes:

- **Late-spring NSW evening thermal peak (26 November 2024, 17:40 NEM):** VNI northbound bound on thermal constraint `N>>NIL_998_18` while QNI simultaneously poured power southward into NSW, driving a A$17,320/MWh spread and A$3.67m of pool cash in six hours.
- **Summer Victorian heatwave reverse surge (3 February 2025, 19:05 NEM):** Extreme southern evening demand reversed VNI southbound into voltage-stability limit `N^^V_CTMN_1` (peak spread A$11,070/MWh, A$1.84m cash in six hours).
- **Limit-led transient-stability contraction (15 March 2025, 16:30 NEM):** Constraint `N::N_CTMN_2` stepped down northbound capacity ahead of the same evening peak that later bound QNI southbound.
- **Midday counter-price reversal (6 November 2024, 14:10 NEM):** Voltage-stability equation `V^^N_NIL_1` trapped flow against a -A$622/MWh spread, burning -A$118.7k in negative residue inside six hours.
