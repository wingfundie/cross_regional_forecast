> Independent audit of the first report draft (round 1). Every item was fixed afterwards; see `decisions.tsv`.

# Congestion attribution v1: audit of report numbers, framing and code

**Verdict: not ready for handback.** Every one of the 35 numbers I recomputed matches its evidence file. Two exact-equality claims are slightly off and one sentence about a remote setter has its direction backwards. The problems are in what the report says the numbers mean. One error in the hedge discussion blocks handback. Five material issues follow from a code bug, a false claim about remote setters, an undisclosed treatment of FCAS-linked setter records, a worked example that rests on two quarters, and causal language. I did not edit any file. All recomputation was done with Python scripts in the system temp folder against the evidence CSVs, the panels and the raw setter and dispatch parquet files. `python -m nemic.attribution verify` passes: 187 hashes …

## Blocking

**B1. The cap-cap hedge has the wrong sign for origin-only scarcity** (`report.md:584`, `:611`, `:617`)
- Line 584 sets the hedge as hold the SRA and sell the cap-cap spread, which is short the destination cap and long the origin cap.
- Line 611 then says that in origin-only intervals "the short origin cap pays out". Line 617 says that in an origin-scarcity quarter the hedge "moves the other way and adds to the loss".
- With the position the report itself describes, the hedger receives (P_origin − 300) in origin-only intervals. Origin scarcity is a gain on the hedge, not a risk or a loss. Example: QLDNSW 2022Q2–Q3 had negative cap-cap spreads (−30.3 and −19.4) while the SRA still earned A$14,767 and A$19,881 per unit in the cap band. Both legs were positive for this position.
- **Check:** worked the payoff algebra and read the quarter values from `report_cap_quarterly.csv`.
- **Why it blocks:** this section is the user's end use, stripping capacity risk from SRAs. As written it inverts the P&L sign of one of the three "residual risks". The fix is to restate origin-only scarcity as basis that favours the hedger, and to rewrite the last sentence of line 617.

## Material

**M1. Retail load is silently dropped where a portfolio has retail customers but no generation** (`nemic/attribution/portfolios.py:37-48`; affects `report.md:450` Exhibit 23, `:519-520` Exhibit 25, and Exhibit 26 / Finding 6)
- `hourly_positions` only builds rows for portfolio-region-hours that have units. Retail load is attached afterwards, so a portfolio with retail but no units in a region gets no retail load at all.
- Retail shares exist but positions are missing for Alinta NSW (2–3%), Alinta QLD (9–10%), Alinta SA (4–6.5%) and Snowy Hydro QLD (2–4%). I confirmed 0 position rows for Alinta QLD.
- That leaves out about 0.45 × 13% of Queensland demand, roughly 350 MW of short position, from the QLD gentailer total. NSW loses about 70 MW.
- EnergyAustralia QLD is counted in only 5,400 of 8,740 hours in the last four quarters. Its low-price-hours share of 32.0% (other QLD rows show 24.9%) is a symptom.
- Exhibit 25's "Alinta no position" in SA is wrong for the same reason.
- **Fix:** build positions on the grid of retail shares × region-hours and outer-join the units onto it.

**M2. A remote price setter does not mean the regions are coupled with no residue** (`report.md:213`, reused at `:354`)
- The report says a remote setter means "no residue accrues" and calls the local share "a direct measure of separation".
- In 2025, 46.7% of VICNSW residue and 44.6% of QLDNSW residue accrued in NSW intervals where the setter weight was 100% remote.
- NSW has two interconnectors. It can be coupled to Queensland while VNI is binding.
- **Check:** joined the NEMDE setter local weight to `directional_5min.parquet` for the 12 months of 2025.

**M3. FCAS-linked setter records are inside the battery share without disclosure** (`report.md:10`, `:217-219`; `stack.py:181`)
- About 30% of setter records carry an FCAS DispatchedMarket code (R6SE, L60S and similar). These are energy prices set through FCAS co-optimisation.
- They supply 2.2 of the 3.0 pp NSW battery share in 2021Q4, and 10.0 of the 50.4 pp in 2026Q2.
- The rise itself survives without them (details under check 4). The report should state the convention and give the energy-offer-only range.

**M4. Finding 7 and Exhibit 27 rest on two quarters** (`report.md:15`, `:548`, `:563`)
- QLDNSW Q2 cap-band unit cash by year: 2022Q2 A$14,767, 2023Q2 A$2,300, 2024Q2 A$55,810, 2025Q2 A$58,889, 2026Q2 A$13.
- In 2026Q2 only 10 of 91 NSW evenings were gas or cap, and they earned no cap cash.
- The +24% shifted value scales class means set almost entirely by 2024Q2 and 2025Q2. The principal finding shows no dispersion and no caveat.

**M5. Causal language goes beyond what the study shows**
- `:391` "the regional cost ranking therefore identifies the days that pay". This is partly mechanical: the fixed NSW coal cost of 80 against VIC 50 makes +1 the usual natural sign.
- `:524` "Its dispatch moves the limit, and the limit sets the price its retail load pays." This was not observed.
- `:266` "gas basis rarely decides which way a border flows." This was not tested.
- `:109` blames the low 2022 cap-band severity on the administered price cap. The cap was A$300 and applied only in June. Q3 2022 shows equally low severity with no cap: QLDNSW 75, VICNSW 91, VICSA 296. Prices held at exactly A$300 fall in the energy band under the ">300" rule anyway.

## Minor
1. **`:391` NSWVIC direction reversed.** It says flow "ran from Victoria to NSW" on counter-natural days. 23.8 of the 26.0 pp of NSWVIC counter-natural cash comes from days with natural sign −1 and flow towards Victoria, so it was NSW→VIC.
2. **`:223` "Gas is the marginal fuel of the evening stack".** This contradicts Exhibit 17, where the assumed NSW evening is hydro 41.7% against gas 22.6%. It also contradicts Exhibit 10's observed setters, where hydro exceeds gas everywhere.
3. **`:526` "mostly because demand is high".** This is verified for QLDNSW: within-season correlation of net position with demand is −0.82 to −0.90, and the pattern survives without 2022 (A$302,865 against A$1,008). For VICSA the terciles track time more than demand: correlation −0.32 to −0.66, the short third is 36% 2022 days, and the long third is 79% 2024–26 days.
4. **`:546` "equals the realised mean quarter".** Q3 differs by 0.27% (QLDNSW A$33,274 against A$33,184; VICNSW A$30,913 against A$30,829).
5. **`:11` "Evenings were weakest, with SA at 20.3%".** SA overnight, at 20.27%, is below SA evening at 20.34%. **`:306`** says evenings were "unchanged", but VIC evening moved +2.6 pp.
6. **`stack.py:179` and `:332` "constraint" label.** Unregistered DUIDs are labelled "constraint", including APD01, ASNENC1, VENUS1, ASTHYD1 and the DR* demand-response units. They are not generic constraints. The weight involved is 1–2.5%.
7. **`report.py:880` and `:522` selection wording.** The caption says "residue-weighted shadow rent from the constraint atlas". The code ranks by directional residue in intervals where the constraint sets the limit, using `data/constraint_*_2y`, and falls back to the next constraint when a constraint has no generator terms. Several picks are "not in atlas top list".
8. **`stack.py:126` SA coal label.** When stack demand is ≤ 0, the 0-MW coal tier is selected and labelled "black coal". This affects 228 weight units of SA setter confusion.
9. **`:46` and `:51` heading.** "Victorian routes track clipped" sits oddly with VICSA (clipped r 0.24, cap-cap r 0.82). "QLDNSW the reverse" overstates it: QLDNSW clipped r is 0.61, about the same as VICNSW's 0.60.
10. **`:609` "Origin-only intervals earn no cash by construction".** They earn 0.02% of QLDNSW cap cash. This is negligible.

## 1. Numeric claims recomputed (35, all match)
Sources are `residue_bands_quarterly.csv` (RBQ), the panels, the evidence CSVs and the raw setter parquet files.

| # | Claim | Recomputed |
|---|---|---|
| 1 | QLDNSW cap separation 2.61% (Finding 1) | 2.611% (RBQ) |
| 2 | QLDNSW cap share 54.1% | 54.13%. 99.9% of cap cash comes from separated intervals, so "those intervals" holds |
| 3 | VICSA cap share 59.1% | 59.13% |
| 4 | VICNSW 91.8% energy-band cash outside 2022 | 91.80% |
| 5 | NSW battery 3.0% → 50.4% (Finding 2) | 3.03% → 50.37% (also rebuilt from raw setters) |
| 6 | QLD battery 2.4% → 49.2% | 2.44% → 49.19% |
| 7 | Agreement 20.3–59.6% (Finding 3) | 20.27% (SA overnight) / 20.34% (SA evening) to 59.60% (QLD midday) |
| 8 | VICNSW consistent 71.1% / 93.8%, counter-natural 18.3% / 3.7% (Finding 4) | 71.15 / 93.83 / 18.33 / 3.67 (from `pair_blocks`) |
| 9 | QLDNSW NSW-cap evenings 6.9%, 17.3%, A$780 (Finding 5) | 6.87%, 17.32%, A$780.3; excluding 2022: 19.2%, A$907 |
| 10 | Finding 6: A$251,046 against A$820 | 251,046.44 / 820.05, rebuilt from dispatch |
| 11 | Finding 7: A$44,067 → A$54,748, 95.5% cap band; VICNSW A$29,245 → A$29,742 | Exact; 10,205 / 10,681 = 95.5% |
| 12 | Unit cash VICNSW A$25,642, TASVIC A$20,577, VICTAS A$35,301 | 25,641.6 / 20,577.0 / 35,300.8 |
| 13 | Realised ÷ clearing 1.04–1.77 | 1.036–1.774 |
| 14 | r: VICNSW 0.60 / 0.13, QLDNSW cap-cap 0.80, VICSA cap-cap 0.82 | 0.604 / 0.131 / 0.804 / 0.818 |
| 15 | Exhibit 3: QLDNSW 18,722 → 15,134, VICNSW 9,991 → 13,134, coverage 34.5%, 7,389 against 10,123, replay 2 of 12 | All exact |
| 16 | VICNSW excluding 2022: frequency 62.3%, severity 37.0; cap frequency 0.60% → 9.60%; cap share 26.8% | 62.27 / 37.00 / 0.60 / 9.60 / 26.80 |
| 17 | 2022 cap severity lower on every route | True on all six mainland directions |
| 18 | QLDNSW swap 3.42 = clipped 4.57 + cap-cap −1.14; NSW payout 18.91, QLD 20.05 | 3.424 / 4.565 / −1.141 / 18.91 / 20.05 |
| 19 | Identity 1.8e-12; reconciliation 152/152 | 1.82e-12; 152/152; band sum vs ledger 7.45e-9 |
| 20 | Demand error 0.45%; NSW bias 33.0, VIC bias 45.5 / MAE 0.98% | Pooled 0.463%; 33.0; 45.5 / 0.979% |
| 21 | Exhibit 10, NSW evening: hydro 35.8, battery 17.3, gas 15.4, local 39.2 | Exact |
| 22 | Exhibit 9: NSW evening battery 214, demand 9,094, margin 2,417; NSW midday 2022 coal 4,426 | Exact |
| 23 | Exhibit 16: QLD midday 34.5 → 59.6, VIC midday 23.9 → 44.0 | 34.49 → 59.60, 23.93 → 44.00 |
| 24 | Sydney gas cost 209.0 (2022) / 128.7 (2025); gaps 0.89 / 0.97 | Exact |
| 25 | Export coal peak A$646/t in 2022-09 | 430.8 / 0.6671 = 645.8 |
| 26 | LGC A$64.25 → A$2.90 | 2022Q3 peak → 2026Q1 trough; 2026Q2 is A$7.00 |
| 27 | QLDNSW joint 51.6% / 23.9%, origin-only 29.8%; VICNSW origin-only 13.4%; losses 14.2% / 8.5% | 51.55 / 23.86 / 29.79 / 13.44 / 14.19 / 8.48 |
| 28 | Cap cash vs cap-cap r: QLDNSW 0.72 / 0.87, VICNSW 0.48 / 0.65 | 0.725 / 0.866 / 0.479 / 0.645 |
| 29 | Exhibit 23 NSW base net: AGL −405, Origin −253, Snowy 255 | Exact, from `portfolio_positions.csv` |
| 30 | Revealed cover: AGL VIC 3.48, EA VIC 2.93, AGL NSW 2022 3.57 | Exact |
| 31 | Exhibit 25: V^^N_NIL_1 33.2%; Other 46%, Snowy 29%, AGL 13% | Exact |
| 32 | Basslink TASVIC 2022 A$21,618, cap share 67.4% | Exact |
| 33 | 57 DISPATCHLOAD archives, 5.6 GB; 1,735 setter files | 57 / 5.61 GB; 1,735 unique URLs |
| 34 | Exhibit 22 QLDNSW hydro>gas: 16 days, 3.5%, A$60 / A$1,715 | Exact |
| 35 | 499,392 intervals; 41,616 day-blocks | 499,392; 5,202 × 8 |

## 2. Framing checks
- **Associational language:** fails in places. See M2, M5 and minor items 1–3.
- **2022 shown separately:** passes. The band, spread, flow and cap-hedge tables split it out. I tested Findings 5 and 6 without 2022 and their conclusions hold. Finding 7 is not split by year, and the bigger problem there is that two quarters set the result (M4).
- **Basslink labelled notional:** passes everywhere it appears.
- **Hedge cases as sensitivities:** passes. Text and Exhibit 23 present low, base and full; Finding 6 says "base case".
- **No futures claims:** passes. The report says it uses no ASX or forward prices.

## 3. Code conventions
- **Day and block from interval end minus 5 minutes:** passes in `load_market`, the dispatch aggregation, `net_imports`, setters in `region_blocks` and `setter_confusion`, and the half-hourly demand check. Blocks are 10–14, 16–20 and everything else.
- **NEMDE PeriodID alignment:** passes. In 2024-01, price matches RRP within 0.01 in 99.996% of region-intervals at zero shift, against 18.5% at ±5 minutes. BandCost sums to price in 99.998%.
- **Demand reconstruction signs:** passes.
  - Loads are negated.
  - Bidirectional units are signed: ERB01 minimum −65.8 MW, WTAHB1 −354 MW.
  - Interconnector directions in `IC_ASSETS` are correct.
  - The bias is flat across the June 2024 single-DUID battery cutover (SA 4.5 → 5.4 MW, VIC 26.7 → 31.5 MW).
- **Natural-flow sign:** passes. It is sign(cost_dest − cost_origin) with a ≤ A$5 band, compared with the sign of flow towards the destination.
- **COAL_MIN_LOAD tier order:** passes. Minimum-load coal at −LGC − 1 sits below VRE, then other at 0, then coal, hydro and gas at cost, then the cap tier at 1000, sorted with a stable argsort. The only defect is minor item 8.
- **Revealed cover:** passes; it matches the SPEC. It inherits M1's partial hour coverage for EnergyAustralia QLD.
- **Constraint co-ownership:** direction mapping passes. The selection is described wrongly (minor item 7).

## 4. Is the battery setter share an artefact?
The rise is real.
- **Bidirectional units mapped correctly:** before June 2024, generator/load pairs (HPRG1/HPRL1, VBBG1/VBBL1, WALGRVG1/L1) both map to battery. After June 2024 the single-DUID batteries (ERB01, WTAHB1, SNB01 and others) map to battery.
- **No battery weight lost to unregistered DUIDs:** the "constraint" bucket is 0.4% of NSW weight in 2021Q4, made up of APD01, ASNENC1, VENUS1 and similar.
- **Most of the early NSW battery weight is remote:** in 2021Q4 it comes mainly from Hornsdale and the Victorian Big Battery.

| Region | Report method, 2021Q4 → 2026Q2 | Energy offers only, 2021Q4 → 2026Q2 |
|---|---|---|
| NSW | 3.0% → 50.4% | 1.0% → 45.7% |
| QLD | 2.4% → 49.2% | 0.7% → 45.0% |

The trend is not an artefact. The levels include undisclosed FCAS-linked records (M3), so the 2021Q4 starting share is about three times its energy-offer-only value. The claim that batteries became the largest setter in every mainland region by 2026Q2 also holds: NSW 50.4 against coal 30.5, QLD 49.2 against 32.2, SA 43.1 against VRE 20.0, VIC 41.5 against VRE 20.0.

## Checks that passed
- All 35 sampled numbers.
- Both reconciliation identities.
- The `verify` stage.
- Every code convention in section 3, apart from the minor labelling and edge-case items.
- Basslink labelling, hedge cases shown as sensitivities, and no futures claims.
- 2022 separation in the band, spread and flow tables.
- The battery-trend robustness check.

Not checked: whether filtering DISPATCHLOAD on `INTERVENTION==0` (the pricing run rather than physical dispatch) matters. I found no evidence it does.
