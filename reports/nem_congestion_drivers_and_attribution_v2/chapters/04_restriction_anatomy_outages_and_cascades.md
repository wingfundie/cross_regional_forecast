## 4. Anatomy of a Restriction: Flow Surges, Limit Switches, Outages, and Multi-Link Cascades

Identifying which macroeconomic or meteorological driver shifted across a region answers only half the physical question. Two hours with identical destination residual demand can produce completely different regional spreads depending on whether an interconnector binds because flow surged into a stable ceiling or because an equation switch, local generator ramp, or transmission outage abruptly cut the transfer limit underneath existing flow.

### Flow-led surges versus limit-led contractions

Separating binding onsets across all 22 physical-coverage months using the 30-minute pre-onset window reveals a clear structural split between backbone AC corridors and parallel HVDC or stability-constrained corridors. On QNI southbound (QLD to NSW), 55.4% of all 4,222 binding onsets are flow-led surges where transfer rises into a relatively steady ceiling, while 29.0% are limit-led contractions where the dispatch ceiling falls by more than 25 MW faster than flow climbs. VNI displays a similar north-south pattern (54.3% flow-led versus 34.8% limit-led northbound; 50.6% flow-led versus 37.8% limit-led southbound). By contrast, Heywood (32.8% to 37.2% limit-led), Murraylink (32.7% to 37.4% limit-led), and Basslink (31.8% to 32.4% limit-led) experience a substantially larger share of limit-led restrictions driven by dynamic stability, ROCOF, and ramp-envelope equations.

Decomposing all {{atlas_contractions}} sharp 30-minute limit contractions across the six interconnectors in the companion Constraint Pressure Atlas [R1] shows what physically happens inside those limit-led episodes:

- **Discrete equation switches account for {{atlas_switch_pct}} of all contraction MW.** When an active leader switches to a tighter outage constraint or ramp lock over a 30-minute window (49.7% of VNI northbound contraction MW and 53.0% of VNI southbound contraction MW), no single-generator ramp caused the drop.
- **Fixed-equation RHS and dynamic system-strength shifts explain {{atlas_rhs_pct}} of contraction MW.** On QNI southbound, RHS shifts reach 43.5% of contraction MW as ambient thermal ratings, inertia, and voltage-stability terms move beneath a fixed constraint ID.
- **Fixed-equation LHS generator ramps account for {{atlas_lhs_pct}} of contraction MW.** On VNI northbound (37.3%) and QNI northbound (33.5%), dispatchable generators sitting directly on the left-hand side of active thermal and voltage equations crowd out interconnector transfer headroom.

{{exhibit:e06}}

### Cross-corridor contagion and the six-by-six cascade matrix

Restrictions rarely stay confined to one border. When an electrical disturbance or wind-solar swing contracts one interconnector, NEMDE re-dispatches generation across adjacent regions and drives simultaneous contractions across neighbouring corridors [R1]. Across the six-link parity window, a sharp contraction on QNI coincides with a contraction on parallel Directlink in 53.1% of episodes (1.86 times baseline frequency). Across distinct borders, a contraction on VNI triggers a simultaneous Heywood contraction in 46.8% of episodes (1.60 times baseline) and a QNI contraction in 44.8% of episodes (1.55 times baseline), while a Heywood contraction spills into Murraylink in 44.9% of episodes (1.63 times baseline). Treating interconnectors as independent univariate links systematically understates portfolio congestion correlation.

### Constraint families and rent-weighted generator pressure

Attributing every dollar of September 2024 to June 2026 positive pool cash directly to its active physical constraint family clarifies where market risk actually concentrates. Voltage stability and thermal equations dominate QLD to NSW and VIC to NSW settlement residues, whereas transient stability, thermal, and ROCOF/UFLS frequency limits dominate VIC to SA. On MNSP links (Directlink, Murraylink, and Basslink), rate-of-change ramp constraints and bid-envelope equations account for a substantial share of binding intervals but a smaller fraction of extreme scarcity dollars relative to co-binding AC voltage and thermal constraints.

Ranking generators by raw five-minute mechanical MW exposure misleads trading desks because benign midday slack ramps carry zero price separation. Weighting every five-minute generator LHS move exclusively during tight-headroom intervals ($\le 50$ MW) by the concurrent regional price spread reshuffles the generator hierarchy across every corridor [R1]:

- **Snowy Hydro (`TUMUT3` and `UPPTUMUT`):** Ranks first economically across three distinct corridors: A$103.7m tight-headroom rent weight on VNI, A$82.4m on QNI, and A$85.8m on Directlink, with 63.0% of `TUMUT3` pressure concentrated in evening peak hours.
- **Grid-scale batteries (`KESSB1` and `MREHA3`):** Emerge as the single highest rent-weighted units on Heywood (A$6.0m, climbing four places over mechanical rank) and Basslink (A$3.0m), demonstrating how fast-ramping BESS units located near border substations tighten or relieve local stability margins during scarcity intervals.
- **Northwest Victorian solar (`LIMOSF11`):** Leads Murraylink's economic influence register at A$5.8m, confirming the physical link between midday Sunraysia solar generation and Murraylink transfer constraints.

{{exhibit:e07}}

{{interactive:duidDirectory}}

### Transmission outages, N-1-1 compounding, and NRM negative-residue clamping

Network Outage Schedule (NOS) transmission outages act as discrete step-changes in corridor transfer ceilings. Across {{outage_families}} supported NOS family-directions audited in the Outage Risk Handbook [R2], {{outage_spread_sig}} produce statistically significant regional spread shifts and {{outage_sra_sig}} produce significant daily SRA cash shifts. Crucially, transmission outages are non-additive: across 338 concurrent outage pairs tested, {{outage_n11_pairs}} exhibit statistically verified N-1-1 super-additivity where simultaneous outages strip far more transfer capability than the sum of their isolated effects (peaking at {{outage_n11_worst_mw}} of extra compounding loss on VNI under concurrent `N-BABU` and `N-X_03+4_WG_CLOSE` outages) [R2]. While raw NOS outage booking feeds over-predict binding risk, chronological Empirical-Bayes and isotonic calibration improves outlook skill across {{outage_cal_skilful}} corridor-horizon cells and reduces Brier error by 28.4%.

> [!RISK] Negative Residue Management (NRM) turns counter-price loops into forced clamps
> When regional prices invert against physical power flow (typically during midday Victorian and South Australian solar surpluses flowing into a higher-priced or negative-priced neighbour), AEMO's NRM procedure clamps interconnector flow to halt negative residue accumulation. On VNI, forced counter-price intervals account for 82.7% of counter-price exposure and generate A$98.5m of negative residues (of which A$97.4m occurs during forced-limit intervals) [R1]. Under the v2 binding audit, NRM and discretionary clamping accounts for {{vni_nswvic_nrm_pct}} of all VNI southbound intervals and 2.92% of Heywood westbound intervals.

{{interactive:nosDirectory}}
