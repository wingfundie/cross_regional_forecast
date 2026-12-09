## 9. Bass Strait: Basslink and the Regulated Transition

Basslink (594 MW nominal northbound TAS to VIC, 478 MW southbound VIC to TAS) links Tasmania's multi-year hydroelectric storage reservoirs and wind fleet to mainland Victoria via a 370 km subsea HVDC cable. Unlike mainland AC interconnectors, Basslink operated historically as a Market Network Service Provider (MNSP) bidding directional transfer capacity into NEMDE rather than generating auctioned SRA pools, until the Australian Energy Regulator's prescribed-transmission conversion brought Basslink into the regulated SRA framework from 2026 Q3 [S04, R3].

### Step 1: Physical trigger and constraint anatomy

In v1, 85.0% of all Basslink five-minute intervals were discarded as unknown because Basslink's dominant setters are mainland and Tasmanian FCAS contingency constraints (`F_T++NIL_ML_L6`, `F_MAIN++NIL_MG_R6`, `V_T_NIL_FCSPS`), rate-of-change ramp constraints (`TVBL_ROC`, `VTBL_ROC`), and no-go-zone bid envelopes (`T_BLINK_VT_NGZ`) that sit outside standard AC standing factor tables. Flagship v2 reduces Basslink unknowns to 0.01% northbound (TAS to VIC) and 0.24% southbound (VIC to TAS).

Repaired telemetry shows Basslink binds on {{bl_victas_v2_bind}} of southbound intervals (VIC to TAS) versus {{bl_tasvic_v2_bind}} of northbound intervals (TAS to VIC). Roughly one-third of binding onsets in both directions are limit-led contractions (31.8% northbound, 32.4% southbound), driven primarily by FCAS contingency limits and Tasmanian frequency-control protection scheme (FCSPS) ceilings. Indeed, ROCOF/UFLS/FCAS equations account for **A$93.0m** of VIC to TAS notional binding cash and **A$16.8m** of TAS to VIC notional cash across September 2024 to June 2026, while mainland battery unit `MREHA3` (A$3.0m tight-headroom rent weight) tops Basslink's generator economic pressure register [R1].

### Step 2: Bidirectional hydro-wind arbitrage and third-region SA wind spillovers

Basslink operates as a giant bidirectional storage valve arbitrating mainland wind and solar surpluses against Tasmanian hydro water value. When Victorian and South Australian wind output surges, mainland spot prices drop below Tasmanian hydro shadow values, swinging Basslink southbound to charge Tasmanian reservoirs (while conserving hydro headwater). When mainland evening demand spikes or Victorian brown coal units trip, Basslink reverses northbound at up to 594 MW to capture Victorian scarcity prices.

Crucially, Basslink exhibits one of the cleanest third-region spillover chains in the NEM: South Australian wind surges push flow eastward across Heywood into Victoria, depress Victorian prices, and swing Basslink strongly southbound even when Tasmanian local demand has not moved.

{{exhibit:e12}}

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

Across the 22-month physical coverage window, Basslink generated {{bass_pos_22m}} in total notional positive residue (A$144.5m VIC to TAS and A$45.2m TAS to VIC; {{bass_pos_57m}} across all 19 quarters). Unlike mainland AC links, a substantially larger share of Basslink's historical notional residue occurred while non-binding on transmission equations (A$35.4m on VIC to TAS and A$23.4m on TAS to VIC) because MNSP commercial bid-band thresholds and HVDC subsea losses separated prices even when physical cable transfer limits were not binding.

As Basslink transitions into a regulated prescribed interconnector from 2026 Q3 [S04], two regime changes alter how these historical notional numbers translate into regulated SRA value: first, MNSP commercial bidding disappears, increasing physical utilisation and shifting value from unconstrained bid-band spreads into binding FCAS and cable-rating hours; second, inaugural SRA auction bids (2,876 bid rows across 12 contracts in the local archive) cleared TAS to VIC at A$6,565/unit and VIC to TAS at A$8,000/unit, pricing substantial forward value into both legs of the Bass Strait arbitrage.

### Step 5: Dated five-minute replay cases

Interactive Lab 2 includes four Bass Strait five-minute episodes:

- **Mainland winter scarcity and FCAS ceiling (26 June 2025, 20:45 NEM):** On the same eastern-seaboard winter scarcity evening that produced A$46.4m on QNI, Basslink northbound hit FCAS contingency constraint `F_T++NIL_ML_L6`, capturing A$11.99m of notional residue inside six hours (peak spread A$15,307/MWh).
- **Early-morning HVDC no-go-zone surge (3 December 2024, 06:30 NEM):** Southbound transfer bound against operational envelope `T_BLINK_TV_NGZ` during a A$12,042/MWh morning separation.
- **FCAS limit-led morning contraction (2 December 2024, 05:55 NEM):** `F_T++NIL_ML_L6` tightened northbound export limits ahead of the morning Victorian ramp.
- **Winter ramp-rate counter-price reversal (21 June 2026, 18:00 NEM):** Basslink's rate-of-change limit (`TVBL_ROC`) trapped flow during a sudden -A$20,123/MWh mainland price swing, producing -A$281.9k of negative notional residue inside six hours.
