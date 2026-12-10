## 10. SRA Auction Bid Stacks, Hedging Limits, and Interactive Analytics Labs

Every physical bottleneck, third-region spillover, transmission outage, and battery price-setter shift documented in Parts I through III ultimately prices into AEMO's quarterly Settlement Residue Auctions (SRA) [S03, R3]. This closing chapter integrates all {{sra_bid_files}} previously unused local SRA auction bid-stack archives ({{sra_bid_rows}} source rows and {{unique_bids}} distinct bid records across {{sra_bid_auctions}} auctions and 264 quarterly contracts), absorbs the non-duplicate cap-strip and portfolio-exposure insights from the v1 appendices [R5], and embeds two offline interactive labs for direct desk exploration.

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

{{exhibit:e13}}

### Why SRAs are imperfect spread hedges and cannot be stripped cleanly with caps

Two commercial mechanics absorbed from the v1 appendices and Valuation v3 explain why inter-regional market participants demand steep risk discounts on SRA units [R3, R5]:

- **Volume-dependent curtailment destroys linear spread replication.** Across 256 weekly observations, SRA units eliminate 59% of weekly inter-regional spread variance on VIC to SA and 52% on QLD to NSW, but only 19% on VIC to NSW, 11% on NSW to VIC, and 6% on SA to VIC. When a transmission outage or NRM clamp cuts physical interconnector flow precisely as the regional price spread spikes, the SRA payout shrinks (or halts) right when the hedger needs protection most.
- **Cap strips remove the upper leg from a swap, not from an SRA.** Selling a matched A$300/MWh regional cap spread strips the scarcity leg cleanly from a fixed-volume inter-regional swap. It does NOT replicate or strip the same dollars from an SRA unit because an SRA's exposure to cap-band intervals above A$300/MWh scales with actual metered flow during those exact scarcity intervals, which varies with outage states, LHS hydro/BESS ramps, and marginal loss factors [R5].
- **Portfolio retail exposure confounding.** Major gentailer physical generation, retail load, and swap/cap books sit across multiple borders simultaneously. Observed bidding aggressiveness in SRA auctions reflects portfolio-level basis insurance against forced coal outages and retail load spikes rather than standalone expected-value arbitrage.

{{exhibit:e14}}

### ERC0386 loop settlement and structural transformation of the southern ring

Finally, forward SRA valuation cannot extrapolate historical Victorian pass-through residues without adjusting for Project EnergyConnect (PEC) under AEMC rule determination ERC0386 [S05, R4]. As PEC scales from its initial 150 MW commissioning stage through 350 MW toward full 800 MW transfer capability, audited PEC v2 loop-bridge simulations demonstrate that the new direct NSW–SA arms capture {{pec_share_350}} of total southern-ring net loop residues at 350 MW ({{pec_loop_350_m}} ring total) and {{pec_share_800}} at 800 MW ({{pec_loop_800_m}} ring total), while cutting negative net-loop residues by up to 85%. Portfolio managers holding legacy VIC to NSW and VIC to SA SRA units must therefore price explicit ring reallocation alongside the physical drivers audited in Part III.

> [!TAKEAWAY] Combining physical driver diagnostics with auction valuation discipline
> Profitable inter-regional risk management in the modern NEM requires tracking four coupled quantities simultaneously: the physical binding mechanism (flow-led versus NOS limit-led), the cross-regional competing-border buffer, the local marginal price-setter mix (BESS and hydro versus coal), and the structural discount or premium embedded in the top decile of the SRA auction bid stack.

### Interactive Lab 1: Cross-Regional Driver and Border Matrix Explorer

Use the client-side explorer below to inspect all {{matrix_total_cells}} calipered block-matched route-driver contrasts across every border, driver layer, verification gate, and outcome metric (binding share, transfer flow, regional spread, and settled hourly pool cash).

{{interactive:driverExplorer}}

### Interactive Lab 2: Five-Minute Event Replay Lab

Select any of the {{n_replay_episodes}} curated dated five-minute NEM episodes below to inspect synchronized physical flow, reported dispatch limit, parallel sibling and third-region transfers, origin and destination spot prices, five-minute pool cash, regional residual demand, origin wind and solar output, five-minute BESS net discharge, and active binding constraint equations across the six-hour window surrounding each episode peak.

{{interactive:replayLab}}
