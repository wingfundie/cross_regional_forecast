## 8. Southern Ring: Heywood, Murraylink, and Project EnergyConnect

The Southern Ring is the most operationally complex border in the NEM and the region undergoing the largest structural transformation through 2027. Historically, South Australia connected to Victoria solely via the 275 kV AC Heywood interconnector (~600 MW nominal) and the parallel 220 MW HVDC Murraylink interconnector, both pooled into unified VIC–SA directional SRA buckets. The staged commissioning of Project EnergyConnect (PEC, `NSW1-SA1`) closes the SA–VIC–NSW electrical loop for the first time, redirecting parallel flows and triggering the AEMC ERC0386 loop-settlement regime [S05, R4].

### Step 1: Physical trigger and constraint anatomy

Eliminating v1's unknown-state poisoning (which had left 67.3% of Murraylink VIC to SA and 20.1% of Heywood VIC to SA unattributed) reveals why the Southern Ring binds more frequently than any other border. Across September 2024 to June 2026, Murraylink binds on {{ml_vicsa_v2_bind}} of westbound (VIC to SA) intervals and {{ml_savic_v2_bind}} of eastbound (SA to VIC) intervals, while Heywood binds on {{hey_vicsa_v2_bind}} westbound and {{hey_savic_v2_bind}} eastbound.

Limit-led contractions play an outsized role on both links: 32.8% to 37.2% of Heywood onsets and 32.7% to 37.4% of Murraylink onsets are limit-led. Physically, Heywood is governed by synchronous stability, system-strength, ROCOF/UFLS contingency limits (protecting South Australia against separation events), and dynamic test limits (A$66.2m operational/stability test limits, A$28.2m stability/system strength, and A$16.9m transient stability cash on VIC to SA). Economically, battery storage (`KESSB1`, A$6.0m rent weight) leads Heywood's generator pressure register while northwest Victorian utility solar (`LIMOSF11`, A$5.8m) leads Murraylink [R1].

### Step 2: Repaired NW VIC inland solar, third-region VRE, and parallel divergence

Restoring unconditional hourly solar availability across the 12-plant northwest Victorian and Murray River solar cluster (from {{inland_v1_hours}} usable hours in v1 to {{inland_v2_hours}} midday hours in v2, averaging {{inland_v2_mean_mw}} MW) finally unlocks Murraylink's daytime bottleneck. When NW VIC solar surges during negative-price midday hours, Murraylink westbound binding climbs to **92.5%** (average headroom just 2.8 MW, generating -A$3,553/hr of negative residues) versus 35.8% during low-solar positive-price midday hours. Parallel co-binding between Heywood and Murraylink is tightly coupled: a Heywood contraction coincides with a Murraylink contraction in 44.9% of episodes (1.63 times baseline), and both links co-bind across 86.5% to 87.2% of tight-headroom hours [R1].

{{exhibit:e11}}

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

Repairing unknown states restores {{vicsa_spells_v2}} complete VIC to SA border spells capturing {{vicsa_spell_cash_v2}} during September 2024 to June 2026 (compared with just two spells totaling A$89.70 in v1's divergence filter). Co-binding between Heywood and Murraylink generates A$119.9m (80% of binding VIC to SA cash), Heywood-only binding adds A$15.2m, Murraylink-only binding adds A$5.9m, NRM clamping accounts for A$8.3m, unconstrained loss separation accounts for A$7.1m, excluded runs account for A$10.6m, and residual unknown stands at **A$0.0m**. Across 22 SRA auctions, VIC to SA clears at a persistent discount (1.36x realised-to-clearing overall, 1.33x ex-2022) while offering the highest weekly spread hedge effectiveness in the NEM (59% variance reduction) [R3].

Looking forward, observed commissioning telemetry across 15,264 five-minute intervals in companion report PEC v2 confirms that EnergyConnect (`NSW1-SA1`) already reached 350 MW staged transfer with 31.2% VNI reverse ring coupling and 12.8% Heywood forward ring coupling [R4]. Under AEMC's ERC0386 looped-network settlement rule, scaling EnergyConnect from 150 MW to 350 MW and 800 MW expands total southern-ring net positive loop residues from A$519.1m (pre-PEC baseline) to {{pec_loop_350_m}} (350 MW) and {{pec_loop_800_m}} (800 MW), shifting {{pec_share_350}} to {{pec_share_800}} of loop cash directly onto the new SA–NSW arms while reallocating A$164.7m of historical VIC to NSW pass-through residue toward direct SA to NSW settlement [R4, R5].

### Step 5: Dated five-minute replay cases

Interactive Lab 2 captures four Southern Ring five-minute episodes:

- **Summer SA evening scarcity spike (6 January 2026, 19:40 NEM):** Heywood bound westbound on dynamic stability constraint `VS_600_TEST` during an Adelaide heatwave evening, driving a A$20,049/MWh spread and A$6.57m of VIC to SA pool cash in six hours.
- **Morning parallel divergence between Heywood and Murraylink (6 September 2024, 09:55 NEM):** Heywood bound on thermal equation `S>>NIL_TBTU_TBTU_1` while Murraylink remained unconstrained, producing a A$17,491/MWh spread and A$1.68m inside six hours.
- **Ten-minute evening heatwave polarity flip (27 January 2026, 17:40–17:50 NEM):** Counter-price flow on Heywood VIC to SA (-A$1,703/MWh, -A$270.7k negative residue) inverted within ten minutes into eastbound SA to VIC thermal binding (`V>>NIL_MLGT_MLGT`, A$2,891/MWh spread).
- **Late-evening transient-stability limit contraction (21 October 2025, 21:25 NEM):** `V::N_NIL_V1` stepped down westbound transfer limit during a Victorian wind shift, illustrating cross-corridor coupling between VNI and Heywood equations.
