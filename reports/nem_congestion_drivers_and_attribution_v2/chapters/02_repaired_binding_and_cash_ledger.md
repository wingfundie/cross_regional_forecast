## 2. Repaired Five-Minute Binding Identification and Exact Cash Reconciliation

Before attributing congestion to market drivers, the measurement layer itself had to be repaired. An audit of the baseline v1 attribution pipeline revealed that although AEMO's monthly pricing-run constraint archives were 100% complete across all 22 physical-coverage months (September 2024 to June 2026), {{v1_unknown_pct}} of all {{total_5m_directional_rows}} five-minute directional intervals were classified as unknown [R5]. Unknown rates reached {{dl_nswqld_v1_unk}} on Directlink (NSW to QLD), 85.0% on Basslink, {{qni_qldnsw_v1_unk}} on QNI (QLD to NSW), and 65.4% on Murraylink.

### Root-cause diagnosis of the v1 unknown-state failure

Forensic inspection of the v1 constraint-extraction logic isolated three compounding software defects rather than missing AEMO market data:

1. **Single-snapshot standing metadata.** The baseline loader read interconnector constraint factors solely from one NOS standing directory rather than unifying standing definitions across all six interconnector archives and supplement tables. Roughly half of the missing setter equations existed in other local standing snapshots or under adjacent effective versions whose directional sign was invariant across 99.98% of all standing pairs (87,104 sign-consistent pairs versus 15 sign-changing pairs).
2. **Cross-direction version poisoning.** Whenever any active constraint in the candidate universe lacked a matching standing version row, the v1 loop flagged missing-version status on both forward and reverse directions simultaneously, contaminating verified non-binding intervals on the opposite direction.
3. **Unrecognised AEMO-named operational setters.** On MNSPs and frequency-constrained borders, AEMO's dispatch engine explicitly names rate-of-change ramp constraints, MNSP zero-bid envelopes, and FCAS contingency equations directly in the directional export and import limit setter fields. Because those operational equations do not appear in standard AC thermal factor tables, v1 discarded both their binding intervals (where the published shadow price was strictly non-zero and headroom was zero) and their slack intervals (where the published shadow price was identically zero).

### Two-tier auditable binding classification

The first tier combines observed directional equation counts and positive-direction standing matches for named setters, including a consistent-sign fallback across available versions. The second tier requires a published directional setter with a nonzero shadow price and headroom at or below 5 MW. Negative-residue management is a separate operational category. A zero named-setter dual or a missing named setter with more than 50 MW of headroom can support the non-binding classification when a pricing run and headroom are present. These rules classify evidence of different strengths.

{{exhibit:e01}}

Across {{total_5m_directional_rows}} directional observations, the unknown share falls from {{v1_unknown_pct}} to {{v2_unknown_pct}}. The combined binding measure includes {{v2_tier1_pct}} of all intervals from tier one, {{v2_tier2_pct}} from tier two and {{v2_nrm_pct}} from clamps. All {{v2_unknown_rows}} remaining unknown observations occur on Basslink.

### From link classifications to border cash

October 2021 to August 2024 contributes settlement history only. From September 2024 through June 2026, the six regulated directions earned {{reg_pos_22m}} in positive cash. A parallel border with only one classifiable link receives an incomplete-border label. A family assigned to a co-binding interval describes the primary setter under the allocation rule. It cannot identify the marginal dollars caused by that equation. The maximum absolute difference against the frozen cash ledger is {{max_recon_diff_aud}} across 152 direction-quarters.

{{exhibit:e02}}

A complete spell begins after a known non-binding interval and ends before another known non-binding interval, five minutes apart at each boundary. Both parallel legs must be classified throughout. Runs continue across calendar months. Unknown intervals, exclusions, gaps and sample edges censor runs. Both versions use their own binding labels under this common rule. Cash below is positive pool cash observed during complete spells, with Basslink shown on a notional basis.

{{spell_table}}
