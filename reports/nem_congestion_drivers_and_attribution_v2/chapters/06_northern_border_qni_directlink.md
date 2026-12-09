## 6. Northern Border: QNI and Directlink

The Northern Border connects Queensland's coal and utility-solar surplus hub to New South Wales's evening load sink across two parallel interconnectors: the regulated 330 kV AC backbone (QNI, nominally ~1,078 MW southbound and ~600 MW northbound) and the parallel 107 MW HVDC link (Directlink). Because AEMO settles both links into unified NSW–QLD directional SRA pools, evaluating QNI without Directlink misstates both physical congestion states and settlement cash.

### Step 1: Physical trigger and constraint anatomy

Repaired five-minute binding classification eliminates the 67.3% (QNI southbound) to 93.5% (Directlink northbound) unknown rates that blinded v1. Across September 2024 to June 2026, QNI binds on {{qni_qldnsw_v2_bind}} of southbound intervals (QLD to NSW) and {{qni_nswqld_v2_bind}} of northbound intervals (NSW to QLD), while parallel Directlink binds on 21.4% southbound and 25.3% northbound.

On QNI southbound, 55.4% of all 4,222 binding onsets are flow-led surges into thermal and voltage ceilings, while 29.0% are limit-led contractions. Companion contraction decomposition confirms that fixed-equation RHS dynamic rating and system-strength shifts account for 43.5% of QNI southbound contraction MW, followed by equation switches (31.2%) and LHS generator ramps (25.3%) [R1]. On QNI northbound, the balance reverses toward equation switches (36.5%) and LHS generator ramps (33.5%). Economically, Snowy Hydro's `TUMUT3` tops tight-headroom generator rent influence across both links (A$82.4m on QNI and A$85.8m on Directlink), while thermal equations (A$75.1m), operational test and stability equations (A$73.4m), and FCAS/ROCOF constraints (A$37.4m) dominate QLD to NSW binding cash.

### Step 2: Cross-regional and parallel-corridor coupling

The Northern Border is tightly coupled to southern NEM meteorology via New South Wales. When Victoria and South Australia experience high wind output, northbound VNI imports flood into New South Wales, lowering NSW marginal prices and displacing southbound QNI transfer. Conversely, during southern wind lulls or NSW coal outages, NSW pulls simultaneously from both QNI southbound and VNI northbound. Parallel co-binding between QNI and Directlink is the rule rather than the exception: when QNI contracts sharply, Directlink co-contracts in 53.1% of episodes (1.86 times baseline) [R1].

{{exhibit:e09}}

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

Over the 22-month physical coverage window, complete contiguous QLD to NSW border spells total {{qldnsw_spells_v2}} episodes capturing {{qldnsw_spell_cash_v2}} (up from zero complete border spells in v1's strict divergence filter). Of total QLD to NSW positive cash, A$209.0m accumulates under simultaneous QNI and Directlink co-binding, A$23.7m under QNI-only binding, A$2.0m under Directlink-only binding, A$2.0m under NRM clamping, A$22.6m under unconstrained loss separation, A$31.5m under excluded intervention or violation runs, and **A$0.0m** in residual unknown. On the reverse NSW to QLD path, A$24.8m accrues during co-binding and A$4.2m under NRM clamping. In SRA auctions across 22 quarters, QLD to NSW clears at a persistent discount (1.43x realised-to-clearing overall, 1.41x ex-2022), whereas NSW to QLD clears close to ex-2022 fair value (0.97x ex-2022, 1.00x all quarters).

### Step 5: Dated five-minute replay cases

Four dated episodes embedded in Interactive Lab 2 anchor these mechanics in five-minute telemetry:

- **Winter eastern-seaboard scarcity peak (26 June 2025, 17:45 NEM):** QNI southbound bound under operational raise-contingency control (`QN+RAISE_NIL`) while parallel Directlink diverged, generating A$46.42m of positive QLD to NSW pool cash inside six hours (peak spread A$6,215/MWh) on the exact same winter evening that Basslink recorded its peak A$11.99m scarcity spike.
- **Voltage-stability evening peak (15 March 2025, 18:05 NEM):** QNI bound southbound on `Q^^N_NIL_SRAR` (Armidale–Sapphire voltage stability), pushing peak spreads to A$17,289/MWh and generating A$9.69m inside six hours.
- **Summer northbound transient-stability surge (15 January 2026, 18:55 NEM):** Queensland summer evening scarcity pulled QNI northbound into `N::Q_8C8J_KC_N-2` (peak spread A$19,648/MWh, A$1.57m in six hours).
- **Counter-price NRM clamping reversal (11 November 2024, 18:05 NEM):** An inverted spread (-A$14,192/MWh) triggered `NRM_QLD1_NSW1`, incurring -A$538.5k in negative residue inside six hours.
