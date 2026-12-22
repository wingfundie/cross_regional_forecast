# NEM quarterly probabilistic bid stacks — v2.5 assessment and remediation master plan

**Pass 2 · 21 December 2026 · Research only · Inspected baseline e5c719b**

This plan incorporates the independent gpt-6.3-astra (persistent) verdict **revise before approval**. The evidence combines frozen Stage A outputs, Pass 1 substitutions and the reviewer's read-only diagnostics. Proposed experiments, thresholds, resource limits and implementation tests still require a frozen protocol. No new campaign, corrected scorecard, receipt service or promotion is claimed.

## 1. Executive forensic diagnosis

**Repair the targets and execution path before selecting a forecast.** Four failures determine the order of work.

|Critical finding|Consequence and release block|
|---|---|
|1 · BDU loss factors are reversed|51 DUIDs have unequal directional factors. The June intersection represents 10,563 registered MW. Re-stream affected Stage A bids at 0B before measuring corrected skill.|
|2 · Rolling and forward supply disagree|A trained probe found 9,900 nonfinite Q300 cells and up to 254.43 MW difference between two VRE treatments. Require one reconciled 48-half-hour path at 0C.|
|3 · Historical selection admits future information|An April 2026 coal assumption reached earlier origins. Freeze v1 and start independent receipt capture at 0A. Rebuild every outer and inner eligibility decision before comparison.|
|4 · A valid BDU revision has two energy sides|A tracker parent can require both GEN and LOAD. Stage 3A must prove revision and side cardinality before expanding history.|

With the same realised demand, renewable ceilings and network on both sides, the legacy seasonal model produces 222 tight region-days against 31. Substituting the realised battery, hydro and gas curves together leaves 33. That is a useful localization of the error. Those realised curves cannot be features. Separately, the definition of a tight day needs a verified balance and an independent historical reference.

Keep `bidstack/` standalone. The original conditional six-link backtest, QNI/VNI experiments and provider-neutral production scaffold in `nemic` supply no interchangeable features, bundles or performance claims. AEMO reported interconnector limits are dispatch-solution outputs, not maximum secure physical transfer capability.

* **Mode A** is conditional research with realised drivers. Realised bid swaps localize error only.
* **Mode B** is historical simulation with incomplete receipt evidence. Reanalysis and retrospective archive extensions remain research.
* **Mode C** requires independently logged receipt before origin, a sealed forecast and separately verified outcomes. No current historical fold qualifies.

### Evidence and scope

Paths in code citations are relative to `bidstack/` unless another root is shown. Lines refer to the inspected revision. Evidence names below resolve under `execution/bidstack_v1/`. The executed [Stage A summary](../reports/bidstack_v1/STAGE_A_RESULTS_SUMMARY.md), [operator guide](BIDSTACK_RUN_GUIDE.md) and [master metrics](../reports/bidstack_v1/research_report/evidence/master_metrics.json) supersede the proposal status in the repository map for this standalone engine.

* [Phase 2](../execution/bidstack_v1/phase2_analytics_summary.json) and `stage_a_ingest_summary.json` record 23 months, 101,532,054 matched rows, 14 native gaps, 265,340 blocks, 52 flagship stations (53 historical controller entities), 25 pools including nine VRE and four battery pools. Yabulu changes controller. The forward cross-section has 77 entities and 30 reporting buckets. Keep dated identities distinct.
* [Phase 4](../execution/bidstack_v1/phase4_backtest_summary.json) equals `master_metrics.phase4`. All 16 fold digests and three locked input digests match `stage_a_freeze.json`. [Rolling scores](../execution/bidstack_v1/rolling_scores.csv) has 540 rows, three scored quarters × two modes × two leads × five regions × nine models. The master's 320 fold scores cover four primary models including diagnostic FY26Q1. Use the full fold JSON for ablations. Example `folds/FY26Q2_90_B.json` has 174,800 rows, five paths, origin 2025-07-03, train last 2025-07-02 and latest sampled driver 2025-02-23. Its A partner has one path. Scored FY26Q2–Q4 span October 2025 through June 2026, 273 days.
* Stage A bundle `8b28f96a1d8bc919bf404f65a6a8f5e870aa69ea3ce0714912170347b7a494da` and `q3_2026_confirmation.json` stay frozen. The [decision ledger](../execution/bidstack_v1/decisions.tsv) prohibits tuning on July–September 2026. `pipeline.py:318–352` reuses the freeze, and `promotion.py:231–264` pins exactly 16 folds. Do not repoint these paths.
* Impact below means measured difference, diagnostic substitution or distance to a proposed gate. A substitution can exceed a feasible forecast improvement. No additive attribution across correlated groups or forecast return is assumed.

|Defect and measured exposure|Executed mechanism and location|Magnitude and decision|
|---|---|---|
|A. Excess tight days, B1/B2/C1 bias A +9.9 to +13.3, B +20.6 to +27.1 per region-quarter|`validation/campaign.py:334–426,505–576` uses the same margin closure, but only the prediction goes through `benchmarks.py:93–127,149–184` and `layer2/dense.py:8–58`. Componentwise median shares and a seasonal shape stand in for responsive half-hour offers.|A B1 T−1 +12.73 falls to +1.73 with actual blocks through the same lift, +0.13 with actual battery/hydro/gas half-hours. Separate composition, lift and physical alignment on verified targets.|
|B. B1/B2/C1 nominal 80% covers 17.3–34.4% in B, roughly 0.2% in A|`validation/campaign.py:44,58–113,457–488` supplies 1 or 5 draws. `layer2/error_blocks.py:12–64` has no caller in `evaluate` or `layer3/trained.py:135–244`. Scenario fuel/LGC/storage inputs stay constant within a Mode B run. Donor prices and offer curves vary. P0 Mode B coverage is about 6.05% at T−1 and 7.88% at T−90.|B1 T−90 needs +54.2 percentage points just to reach 72%. A single draw has zero width. The 200-path forward example supplies no calibration evidence.|
|C. B2 buys evening skill at a solar cost|`layer2/analogues.py:96–143`, `validation/campaign.py:47–55,234–293,545–553`, `layer2/benchmarks.py:103–120` use a single donor's shares, sometimes censored. Solar scores are whole-region errors.|B T−90 vs B1 evening −51.6 MW, tightest −58.2, CRPS −19.9, bias −6.25 days, solar +116.6 MW. T−1 LGC +241.9 MW. No B2 region passed all gates.|
|D. Exact retained prices unused|`validation/campaign.py:221–231,276–293` passes no bands and bypasses `layer2/analogues.py:175–181`. `layer2/structural.py:58–77` interpolates mass at representatives.|5,621,675 bytes already available. B T−90 shared none 853.47 vs tiered 853.46 MW evening. Exact repricing gain unknown. Test the A$50/75/100 crossings directly.|
|E. Operational scenarios and risk have different granularity|`contracts/assumptions.py:20–85`, `layer3/engine.py:159–253,548–646`, `ingest/raise_audit.py:56–61,82–91`. Fixed unit caps, six edges, a separate aggregate two-hour storage simulation, no Raise input to the screen.|63,945 matched peak entity-hours, mean enabled Raise 122.25 MW per battery pool and 10.86 per hydro entity. These are exposures, never automatic MW deductions. ER01/+3°C/LGC25 moves NSW1 0.23 to 1.07 days jointly in the forward example.|
|F. Archive driver error and fleet drift|`validation/campaign.py:72–113,116–159`, `validation/variance_split.py:6–24`. Historical absolute MW copied onto the latest entity list. No unit schedule or weather transfer model in rolling B.|B1 T−90 block MSE 1,400,659.88 vs 479,518.84 MW², gap 921,141.03 or 65.76% of B. T−1 64.85%. This is a paired loss comparison including interactions.|
|G. Thin history, unverified receipts|`validation/folds.py:31–52`, `promotion.py:60–77`, `pipeline.py:98–131`, `validation/leakage_audit.py:9–71`, `contracts/local_mounts.py:61–92`. Quarter closes, daily and monthly observations lack origin-safe publication and actual receipt metadata.|Three scored quarters, zero strict receipt passes across 16 folds. Six retrospective quarters possible after Stage B. No historical Mode C claim.|
|H. Q3 2026 apparent spike|`promotion.py:182–227` compares two regional daily block forecasts at the quarter boundary. `validation/campaign.py:73–106` imports older battery and VRE ceilings.|At A$300 signed errors −2,039.2 NSW1 and −2,087.1 QLD1 MW. Regional mix, aggregation and outdated pool volumes matter. See §3.2.|
|I. Evidence and reproducibility|`pipeline.py:326–350,359–395`, `validation/campaign.py:180–200,613–636`, `tests/bidstack/test_end_to_end_integration.py:150–154`. Cache inputs incomplete and checkout changes bytes.|209 CRLF sequences explain the local workbook digest failure. The dense lift source remains unresolved. Two timing bounds fail under load. Preserve the 545-pass recorded run as historical evidence.|

## 2. Execution roadmap and release contract

Every row is a checkpoint. Preserve its accepted predecessor and the unchanged frozen legacy comparator. Record rejected treatments, hashes, matched populations, failed gates and reasons in `decisions.tsv`. On failure restore the predecessor pointer and invalidate dependent results. If the underlying target, provenance or execution is invalid, block dependent use entirely. A legacy result remains a historical comparator only. Keep target migration separate from model gains.

|Stage|Single change and required exit evidence|Rollback if the gate fails|
|---|---|---|
|0A · Freeze and receipt capture|§3.0 read-only integrity, drift disposition, origin audit and independent append-only collection|Quarantine drift, keep receipts flowing, skip unsealed origins|
|0B · Targets and registration|§3.1a–b paired Stage A labels, dated masks, directional curves and verified demand ledger|Retain v1 evidence, withhold corrected scores|
|0C · Shared execution|§3.1c `forecast_replay_parity` on all grids and transformations|Block rolling-to-forward claims and selection|
|1A · B1 composition and lift|§3.1d seven controls, two time windows, recall and false alarms|Keep last passing estimator and lift separately|
|1B · C1 components|§3.1e incremental value on eligible inner folds|Drop failed component, retain eligible simpler route|
|1C · B2 guardrails|§3.4a VRE then coal, individual knots and boundary risk|Restore accepted donor and VRE policy|
|1D · Exact ten-band pricing|§3.4b matched reconstruction, anchors and LF sensitivity|Use accepted proxy, disclose unsupported MW|
|2A · Driver centre|§3.2 and §3.6 fleet, PASA, weather, then network|Revert only failed driver and rerun descendants|
|2B · Uncertainty|§3.3 complete law, paths, innovations, calibration and events|Retain point route, withhold failed distribution or risk|
|2C · Storage and network reference|§3.5a chronological feasible policy and cycle tests|Disable unverified sustained or coupled output|
|2D · Scenarios and exports|§3.5b ten interface checks and updated guide|Keep prior read-only outputs, reject stale runs|
|3A · Tracked history pilot|§3.7a–b July 2024, transition, crash and resource proof|Quarantine incomplete month, stop expansion|
|3B · Historical expansion|§3.7c eligibility matrix and frozen comparisons|Publish only supported cells, abstain elsewhere|
|3C · Prospective evaluation|§3.7d sealed origins, receipts, outcomes and independent sign-off|Downgrade affected rows and withhold promotion|

**Implementation boundaries.** Keep shared evaluation in `validation/{campaign,scorecard}.py` and promotion decisions in `promotion.py`. Isolate hybrid routing and ladder reconstruction in proposed `layer2/{hybrid,ladders}.py`, using `layer2/{dense,lift,benchmarks,analogues,structural,residual_gbdt,error_blocks,contracts}.py` and `layer3/trained.py` for shared inference. Version changes to `contracts/{assumptions,roster,local_mounts,manifest,vintages}.py`, `ingest/{tracked_full,receipts}.py`, `validation/{folds,leakage_audit}.py`, `config.py`, `pipeline.py` and `__main__.py` together with their consuming stages. Preserve §3.5 explorer, engine and exporter parity.

**Pilot allocations.** Use one writer, registered seeds, up to four CPU threads, fold and path batching and the strict concurrent limits in §3.7b. Proposed additional disk and elapsed stops are 120 MB/60 min for local diagnostic work, 350 MB/2 h for a local one-lead, one-fold 50-path model pilot and 450 MB/3 h for local driver and scenario work. Rebudget the necessary Stage A re-stream explicitly under the same guard before acquisition. These are limits, not measured throughput. Allow 4 h per tracked pilot month. Measure rate × remaining bytes against a declared window before expansion. Count all retained outputs together.

Use separate `data/bidstack_v25/<protocol_hash>/`, `execution/bidstack_v25/<id>/` and report roots under the same guard. Preserve failed gates. Never backdate a receipt. The technical sections retain the A–I evidence groupings for comparison. This table and §4 determine execution order.

## 3. Detailed technical designs

### 3.0 Stage 0A — Evidence, drift and origin safety

**Freeze.** Add read-only `validation/replay_audit.py` and a separate v2.5 CLI namespace. Protect canonical resolved paths, aliases and temporary destinations. Deny writes, refresh, promotion, cache repair or automatic regeneration in v1, including `pipeline.py:318–352, 359–397` and `promotion.py:231–264`. A missing frozen file fails closed. Recheck the 16 fold and three input hashes, exact integral counts, masks, donors, 540 reductions within 1e−6 and all historical labels before migration.

**Four verification levels** (`phase5_forward_summary.json:7–16`, published reference manifest `data/bidstack_v1/runs/6b3b81a1cf63c00474ea4dfbc5f2a6a11a1ac49bf79bb9180665bbe0563f2d86/manifest.json:1`, `layer3/engine.py:91–108, 734–745`).

|Level|Evidence and remaining obligation|
|---|---|
|1 · Published integrity|Stored score reduction passes, 540 rows / 4,860 fields within 4.55 × 10⁻¹³. This establishes agreement with stored folds.|
|2 · Exact source and runtime|Unresolved. Both published forward manifests have 30 source differences. LF restoration explains 29. The single reachable Git blob for `layer2/dense.py` fails to match. SHA-256 prefixes are published `33a91fb95385`, checkout `f6c87160ab12`, checkout with LF `806ecc27c947`. Recover the archived source and runtime or formally record byte-identical v1 replay unavailable.|
|3 · Numerical reproduction|Partial diagnostic replays support specific calculations. Verify implementation, environment, absolute tolerances, exact event counts and supported rows independently before extending that claim.|
|4 · New v2.5 execution|Pending. Require separate manifests, validated inputs, tests, scorecards and sign-off. Never change the published hashes.|

Some recorded engine and configuration sources require existing CRLF bytes. Repository-wide conversion cannot recreate this environment. The workbook's 209 CRLFs are a separate, explained mismatch (§3.8).

**Lookahead.** `configs/bidstack/coal_priors.csv:4` contains the Eraring FY27 assumption disclosed in April 2026. `configs/bidstack/corporate_ledger.csv:3` dates availability to 28 April 2026 and marks it `scenario_only`. `layer2/structural.py:11–19, 44–49` reads the first station row without an origin filter. Quarantine this value at every scored Stage A origin. Attribute no causal skill change until paired replay. The outer-outcome complexity flag in `validation/campaign.py:116–159, 652–653` happened to be false, but violates chronological selection. `layer2/residual_gbdt.py:64–109` carries outer categorical encodings and unsliced availability conditions into inner folds. `validation/campaign.py:47–55` and `validation/leakage_audit.py:9, 21–71` cannot establish complete receipt or consumed-input provenance.

At every simulated issue rebuild all eligibility, masks, encoders, conditions, transforms, priors and selection from eligible data. Trace each consumed feature and training label to source, effective period, delivery, product, vintage, issue, publication, receipt, age, transformation and hashes. Undefined effective dates are ineligible. Missing receipt evidence bars strict use. Forbid spot-price circularity, future cleared generation, contemporaneous dispatch prices and same-interval realised network activity as forecast predictors. A simulated price response needs an independent model and historical OOF inputs.

**Start independent append-only collection immediately at 0A** under §3.7d, decoupled from model development, replay and historical backfill. Record failures and missed origins. Continue logging even if another stage stops.

### 3.1a Stage 0B — Correct the target and the population

**Directional loss factors.** `configs/bidstack/v2_4_locked.json:20–25`, `ingest/dudetail_mlf.py:36–53, 129–135`, `ingest/compact_d.py:115–137, 217–219, 274–287` and `tests/bidstack/test_phase0_foundation.py:103–139` encode primary TLF for GEN and secondary for LOAD. [AEMO EMMS Bidding and Dispatch](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMS_June2024/Bidding_and_Dispatch.htm) and [Electricity Data Model 5.3, SECONDARY_TLF](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/Electricity_Data_Model_5.3.htm) assign BDU consumption to primary TLF and generation to secondary when populated.

```text
LF_GEN  = DLF * (SECONDARY_TLF if BDU with a valid secondary factor else TLF)
LF_LOAD = DLF * TLF
```

Resolve dated registration at native intervals. Reject corrupt, nonfinite or nonpositive factors before applying the genuine missing-secondary fallback. Preserve raw factors, direction and reason. Convert prices only. For LOAD construct demand willingness at price p from eligible bands willing to pay at least p, capped in consumption merit order. Check effective GEN/LOAD joint convexity and ties (§3.5a).

Of 1,010 overlapping BDU registration slices in 23 monthly tables, 809 have unequal factors across **51 distinct DUIDs**. The June 2026 end-active roster intersection is **10,563 registered MW**. This measures registration exposure. Exact misclassified bid MW remains unknown. For QPSFB2 (`configs/bidstack/station_roster.csv:129`), TLF 1.019, SECONDARY_TLF 0.9176 and DLF 0.9993 turn an illustrative submitted GEN A$290/MWh into about A$284.79/MWh under v1 versus A$316.26/MWh corrected, crossing the A$300 knot.

Inventory affected Stage A months, DUIDs, raw source versions and hashes. Retained flagship ladders cannot recover residual batteries. Re-stream affected native bids before optional Stage B acquisition, retaining both sides and unit-level provenance. Build separate parser/target IDs `v1_legacy` and `v2_corrected`. Reconstruct legacy first. Rebuild affected labels, tables, references, error libraries, backtests and reports under the corrected dependency graph. Publish paired results on identical observations with signed knot migration, MW, event flips, anti-joins and excluded coverage. Separate LF-only, registration, completeness and balance changes. Keep the original v1 metrics immutable. No selection on a partially migrated basis.

**Population.** `configs/bidstack/station_roster.csv:45–51, 117–118, 492–493`, `ingest/compact_d.py:248–256` and `contracts/roster.py:97–103, 128–182` expose several distinct hazards.

* YABULU (160 MW) and YABULU2 (82 MW) pass from SOUTHHYD until 10 October 2023 to QPMENGY until 29 October 2025 and RATCHTOW thereafter. FY26Q2 Mode B retains the old identity all 92 days against the observed 28/64 split.
* KIDSPHG1 and KIDSPHG2 (KIDSPHES, 126 MW each) registered 18 November 2025 add 44 observed days in FY26Q2, giving 1,748 forecast versus 1,792 observed QLD B4 entity-days. Both offered zero across all 225 available B4 calendar days through June 2026. A 252 MW operating assumption has no support from registration alone.
* CAPBES1 has overlapping legacy/BDU registration. ERB02 is absent from the Stage A roster and enters only by the Q3 sandbox exception. The existing TAS residual mapping can send new solar and batteries into wind.

Build a physical-unit ↔ DUID ↔ controller ↔ reporting-entity registry with independent `known_at` and half-open `delivery_validity` intervals. Materialize the origin-known forecast fleet and the actual reconciliation fleet independently. Require dated masks and seven tests covering (1) exclusive capacity across legacy and successor IDs, (2) both Yabulu DUIDs across three periods, (3) entry, ramps and unknown availability, (4) forecast versus actual population deltas, (5) mixed pools without first-member ownership, (6) previously absent region/fuel classes and (7) stable reporting IDs across extensions. Stage 2A uses a documented commissioning prior fitted on eligible comparable entries, with explicit uncertain ramp scenarios or abstention when unsupported. Never default to full registered MW.

### 3.1b Stage 0B — Separate offer errors from balance errors

**Executed calculation.** `pipeline.py:47–83` decodes half-MW values and shifts regional interval ends back 30 minutes. `nemic/prepare.py:78–104` checks distinct timestamps but pandas means can skip field nulls. Require six distinct valid non-null native observations per required quantity per half-hour and twelve per hour. The legacy calculation uses mean TOTALDEMAND, residual demand as demand minus cleared wind and solar, and availability from UIGF. `validation/campaign.py:334–371,373–426` builds 24 hourly slots and 12 separate half-hour slots starting 15:00 through 20:30 NEM. The screen is evaluated on those half-hours, including the last hour of B3. For each regional slot,

```text
Qscreen = Q300 − max(Qwind,300 − wind_available, 0) − max(Qsolar,300 − solar_available, 0)
Miso = Qscreen − demand
Mcoup = Miso + delivered imports − sent exports
event(d,r) = 1[min over 12 Mcoup < 0], after |M| < 1e−7 MW is set to zero
bias = sum_d mean_path(event_pred) − sum_d event_observed
```

`layer25/fast_margin.py:45–108,111–130` starts at the feasible flow nearest zero, accounts for losses, then augments simple residual paths in increasing loss order until deficits or paths run out. Imports can leave an importing node exactly at zero. This is a deficit screen, with many ties. `campaign.py:413–424` repeats Q300 three times and reads column zero, not a calculation of three different prices. `validation.campaign.summarize` (`campaign.py:429–498`) reduces the rolling scores, importing only CRPS from `validation/scorecard.py:10–17`. The latter's `scorecard` at 104–231 has stronger completeness checks. `argmin` takes the first minimum even on tied zero days. Report tie frequency and an all-minima sensitivity.

**Stage 0B audit contract.** Implement `validation/margin_audit.py` and `margin_audit --protocol legacy --fold ... --lead ... --mode ...` with immutable keys (protocol, fold, origin, path, interval_end_nem, region, price, cell). Persist compact counts, signed MW quantiles, matched-day hashes and sampled false alarms. Include per-fuel offered, tail, available, screened and curtailed MW, demand components, SOC, Raise, both signed limits, flows, losses, binding flags, isolated and coupled margins, minimum index and all ties. Preserve raw time and point to native evidence. Verify 24 unique hours, 12 unique evening half-hours (48 in the shared grid) and five simultaneous regions before reshaping. Compare flag-free and all rows. Require identity substitution to reproduce 31 events with zero differences.

1. Reconcile actual dispatch independently before interpreting `TOTALDEMAND`. `phase0_sandbox_manifest.json.balance_basis` closes 52,992 NSW/QLD region-intervals to 0.0143 MW maximum using signed scheduled targets + semi-scheduled cleared MW − (dispatchable load − BDU cleared load) − net interchange − TOTALDEMAND. That does not verify independent operational demand or Stage A-wide closure. Repeat on available five-region history. With gross generation use `Dfixed = TOTALDEMAND + (dispatchable_load − flexible_storage_load)` only after validating the signed-to-gross bridge, including pumps and BDU transitions. Restore explicitly modelled charging once. If using net signed dispatch, remove its already netted charging from the demand side. Keep unmatched terms unknown. Never substitute load bids for cleared consumption.
2. `layer1/load_split.py:6–31` is unused here. Implement mutually exclusive basis enums with component flags. Use historical embedded rooftop and nonscheduled treatment once, subtract only incremental BTM changes. Gross VRE supply requires no second subtraction. The alternative residual basis removes the same VRE from both sides. Test algebraic equivalence. `ingest/compact_d.py:335–338` stores only regional hourly LOAD offers. It cannot identify actual half-hour BDU charging. Require native cleared-load provenance or mark the extra screen unsupported. `flexible_load` gives zero at A$300, a scenario assumption.
3. Compare one change at a time under fixed labels, then recompute both sides under each new definition. Include raw versus clipped VRE, full versus strict complete 6/6 HH and 12/12 hour, dispatch load bridge, actual versus forecast bounds, no transfers, fast versus a same-price minimum-deficit LP, Raise and SOC separately. For the reference use full native contemporaneous dispatch limits and flows only as diagnostics. Compute a parallel native five-minute screen where supply exists. Never synthesize native observations from hourly pools. Distinguish mean of native screens, worst native slot and screen of half-hour averages. Keep v1 ≥5/6 and ≥11/12 flagged for exact reproduction (`config.py:33–36`). Report unsupported dates and crossed bounds.
4. Compare feasible matched interval identities with max nodal and loss errors ≤1e−6 MW in solver arithmetic, dispatch reconciliation within 0.1 MW after documented source rounding and zero unexplained ≥1% residuals. Verify signed import headroom in each false alarm and which swap changes the day. If greedy allocation differs from the equal-priority LP, log total deficit and region allocation separately, tie-break deterministically and use a versioned LP reference on disagreements. The economic `CoupledLP.clear` with open tail is a different objective.

**Gross/net identity** (`__main__.py:88–130, 247–261`, `layer1/load_split.py:6–31`). With T = TOTALDEMAND, SS = semi-scheduled cleared output, DL = dispatchable load and net in the stored interchange convention, verify both forms on charging BDU, legacy load DUID, pumped hydro and rooftop fixtures.

```text
T = G_signed + SS - (DL - BDU_load) - net
G_gross = G_signed + BDU_load
G_gross + SS - net = T + DL
Dfixed = T + DL - C_flexible
```

The last equality is conditional on tracing each flexible load or pump into DL and removing exactly what the policy reinserts. Report five-region gaps explicitly. Hourly LOAD offers never establish consumption.

### 3.1c Stage 0C — forecast_replay_parity

A read-only in-memory trained 2027Q1 probe (existing bundle, seed 42, one path) exposes failures beyond export rounding. See `layer3/trained.py:135–174, 177–230, 233–324`, `layer3/engine.py:425–471, 548–646`, `validation/campaign.py:296–331, 373–426` and `tests/bidstack/test_end_to_end_integration.py:123–146`.

|Comparison|Observed discrepancy|
|---|---:|
|Raw evening regional supply versus entity sum|5.46 × 10⁻¹² MW|
|Rounded evening export versus regional supply|0.00355 MW|
|Hourly region versus entity sum at −A$15|29.39 MW|
|Hourly region versus entity sum at A$300|0.906 MW|
|Regional request for all 48 HH|9,900 nonfinite Q300 values|
|SA1 evening maximum at A$300, clipping versus CF multiplication|254.43 MW|

1. `TrainedFleet.path` and `regional` mix the product of means and the mean of products. Apply capacity, shape and offer transformations per slot before averaging.
2. Non-evening single-slot segments can give empty `a//2:b//2` and incorrect VRE `a-6` indexing. Resolve explicit interval IDs on a complete grid.
3. `min(Q, A*CF)` and `Q*CF` estimate different supply. Preserve submitted offers untouched, use clipping once for resource-limited supply with an explicit available-MW basis and keep CF scaling as a separately named sensitivity. Never derate a ceiling twice.
4. Historical B draws daily analogues with absolute block capacities. Forward execution uses weather blocks, dated scenario assumptions, daily fleet capacity, simulated outages, another shape library and different net-load features. Pin drivers and feature definitions on a common path ledger (§3.3), then change each driver independently.

Use one rolling/forward kernel with identical dated capacity, path, donor, override and slot semantics. Require exact pre-rounding equality in canonical reduction order across all 48 HH, 24 hours, five blocks, ten knots, offered MW, MaxAvail, open tail and VRE regimes at entity, bucket, fuel, region and system. Check independent sums to arithmetic precision and round only at export. Reconcile weighted HH→hour→block energy against direct aggregation. Never invent historical native targets where evidence is missing. Exercise fast paths, dynamic B2/C1 overrides, scenario overlays and chronological storage paths as introduced. Audit finiteness, masks, monotonicity, headroom, locked mass and conservation after **every** transform, lift, overlay, aggregation and export. Publish separate submitted offer, resource-limited supply, instantaneous margin and sustained deliverability series.

### 3.1d Stage 1A — B1 estimator, behaviour and within-day lift

**Read-only reproduction.** For FY26Q2/3/4 T−1 A, use the already saved B1 tables inherited by the C1 cache entries beginning `4094`, `9553`, `c2ae` respectively. Verify train last equals origin minus one day, use the B1 prediction method only, `campaign.shapes` and `dense_lift`, then the same `environment` for both panels. Aggregate predicted events over 273 days per region. In each swap replace exactly the named entities' Q300 half-hour series with decoded actuals before aggregating, rebuilding both renewable subtotals. For the block control feed measured block knots and ceilings through the identical lift. Each column below is a count, not MW.

|Input|NSW1|QLD1|VIC1|SA1|TAS1|Total|Bias / 15|
|---|---:|---:|---:|---:|---:|---:|---:|
|Actual half-hours under legacy screen|13|0|0|11|7|31|0|
|B1|22|18|31|79|72|222|+12.73|
|Measured blocks through forecast lift|13|3|2|21|18|57|+1.73|
|Actual wind and solar|22|18|31|79|72|222|+12.73|
|Actual black and brown coal|24|16|33|77|72|222|+12.73|
|Actual battery|17|9|20|46|72|164|+8.87|
|Actual gas|3|4|14|48|70|139|+7.20|
|Actual hydro|36|16|15|69|6|142|+7.40|
|Actual battery and hydro|26|9|9|41|6|91|+4.00|
|Actual battery, hydro and gas|11|1|1|13|7|33|+0.13|

B1 has 23 hits, eight misses and 199 false alarms. SA1 and TAS1 account for 133 of 191 net excess events. Realised inputs in Mode A mean block ceilings and drivers, not realised bidding or native trajectories. `layer2/benchmarks.py:59–83, 93–100, 133–184` builds marginal medians by prior year/quarter, entity, block and day type, with pooling. `layer2/contracts.py:46–121` renormalizes the 11 increments. A median of each tranche need not preserve the median cumulative depth. B1 has no demand-conditioned hydro, gas or battery response. For example, mean TAS hydro Q300 errors over the scan are −92, −266 and −101 MW in chronological order, SA battery −202, −87 and −188 MW. `campaign.py:296–331` uses historical seasonal slot means, `dense.py:8–58` holds the parent cap fixed. Restoring true blocks removes 165 excess events by this ordering. The remaining 26 implicate within-block shape/aggregation. Changes are nonlinear and the near-zero aggregate in the last row still conceals geographic misses.

**What is ruled out.** All 265,340 stored block rows have offered MW equal to MaxAvail. Unoffered MW is distinct from the high-price tail and cannot explain this block discrepancy. Wind and solar are screened. The same network and demand enter actual and forecast in A. Changing them can move the threshold and interact with supply errors, but a common omitted component cannot create a difference with identical stacks. `layer1/network_envelopes.py:42–94` actually prefers the jointly inactive reverse/forward cell when `active=()` and support ≥10, with month/evening medians as fallback. Treating missing status as known inactive is a defect. Actual limits are absent from both sides. There is no proof from these labels alone that import clipping caused the bias.

The same stored equality holds for 503,352 hourly and 251,676 scored evening-HH rows. There are 46,116 zero-offer blocks, 75 partial blocks overall and zero partial blocks in the scored quarters. Directional price conversion and within-block ceiling trajectories remain open.

**Exploratory T−1 Mode A on inspected quarters.** These diagnostic controls cannot select a route. Changing the estimator alone sacrifices recall.

|Control|Predicted|Hits|False alarms|
|---|---:|---:|---:|
|Legacy B1|222|23|199|
|Seasonal median of cumulative Q300 shares|164|21|143|
|Seasonal mean shares|137|20|117|
|Trailing 90-day mean shares|140|21|119|
|All actual blocks through forecast lift|57|27|30|
|Actual battery/hydro/gas half-hours|33|29|4|
|Actual observations|31|31|0|

|Matched positive-capacity B4, capacity-weighted Q300/A|B1|Historical cumulative median|Historical mean|Observed|
|---|---:|---:|---:|---:|
|SA1 battery|24.9%|27.7%|28.4%|44.0%|
|NSW1 battery|37.4%|41.2%|41.9%|73.7%|
|QLD1 battery|33.6%|34.0%|34.9%|67.6%|
|TAS1 hydro|67.9%|72.0%|70.6%|74.5%|
|SA1 gas|43.8%|45.6%|42.6%|42.1%|

SA gas has masses at zero and full participation. VIC gas is 72.7% zero. Across low to high net-load quartiles FY26Q4 B4 TAS hydro rises 71.4%→90.2% against B1 77.8%→78.2%. The battery gaps persist under historical means, implicating behaviour drift as well as the estimator.

**Boundary and ties.** Of 222 B1 events, the first worst HH falls in 15:00–16:00 on 114 days and the event exists exclusively there on 67 (observed 5 and 4). Swapping battery/hydro/gas only in B3 gives 158 events, only in B4 gives 147. Among 1,365 observed region-days, 241 minima equal zero and 187 are tied (`validation/campaign.py:334–426, 429–498`). Keep first-argmin for replay. For each false alarm compare signed Q300 at predicted and actual minima, averaging all ties within each day with equal day weight. Report first-minimum sensitivity. Full-evening means can reverse signs.

|At forecast worst HH on false alarms|Observations|B1 MW|Actual blocks through lift MW|
|---|---:|---:|---:|
|SA1 gas|68|−333.2|−93.3|
|SA1 battery|68|−209.9|−42.4|
|TAS1 hydro|65|−595.2|−54.1|
|NSW1 gas|17|−968.7|−140.9|
|QLD1 gas|18|−740.5|−338.4|

**Locked seven-step sequence.** Hold common labels, driver availability and the original lift through step 6. At each step apply §4.2 separately for 15:00–16:00 and 16:00–21:00, with recall, precision, false alarms, availability error and covered active MW protected against deterioration. A veto blocks advancement of that treatment.

1. Reproduce legacy normalized tranche medians.
2. Estimate cumulative seasonal medians directly, difference back to increments.
3. Use seasonal means on identical support.
4. Use recent means with fixed prior 90 eligible calendar days and predeclared seasonal fallback.
5. Estimate conditional zero/full/partial Q300 participation, retaining the conditional interior allocation.
6. Model the joint vector within each state.
7. Change only the cap-aware within-day lift on fixed block vectors. Repeat against the legacy vectors to isolate interaction.

**Forecast repair at steps 6 and 7.** Predict the conditional joint tranches for battery, hydro and gas using pre-origin neighbours on simulated net-load percentile, ramp, availability fraction, calendar/sunset, lagged storage and fuel. For step 6 start with a shrinkage mean of complete donor vectors, weight `n_eff/(n_eff+20)` against seasonal mean vectors, or sample whole donors for ensembles. Compare separately with medians. At step 7 build slot ceilings from dated availability and within-block forecast profiles normalized to block means. Use `layer2/lift.py:16–81,84–129,132–197` with HH pair caps applied before hourly projection. Reject infeasible block totals explicitly. Score the offer curve unchanged by SOC. Validate the additional deliverability screen separately. No fixed MW padding or retrospective day-count subtraction.

**Mode B amplification.** Across the same 15 B1 cells, T−1 gives 422.6 expected versus 31 observed, 11 hits, 20 misses and 317 false alarms at probability ≥0.5. T−90 gives 433.2 versus 31, 11 hits, 20 misses and 318 false alarms. Expected counts are sums of probabilities, so false alarms minus misses need not equal count bias in B. Relative to the A totals of 222 and 215 this adds 200.6 and 218.2 expected region-days. Split the incremental effect on identical simulated paths by separately replacing the availability vector, the demand/VRE environment and the fuel vector in a diagnostic bridge. Hold the observed event labels fixed, test the reverse order and report interaction residuals. This separates stale absolute capacity, within-day co-movement and bid response from the five-path sampling effect.

### 3.1e Stage 1B — C1 structural and learned components

Four regions failed promotion at T−90 Mode B. Only VIC1 and SA1 had worse mean primary point loss. The reconstruction agrees with stored B1/C1 losses within about 0.0012 MW (`phase4_backtest_summary.json:750–875`, `promotion.py:60–90`, `layer2/structural.py:88–137`, `layer2/residual_gbdt.py:34–155`).

|Region, ΔL versus B1 in MW, L = (evening + tightest)/2|Parent|Structural + repricing|Full C1|Published paired upper bound|
|---|---:|---:|---:|---:|
|NSW1|−59.29|−60.13|−12.25|+99.98|
|QLD1|−134.27|−133.62|−87.65|−36.95|
|VIC1|+7.23|+6.72|+15.38|+41.10|
|SA1|+14.68|+14.81|+17.12|+41.23|
|TAS1|+0.04|−5.44|−5.39|+0.11|

The learned residual erodes structural performance in all five regions, removing about 47.9 MW of NSW and 46.0 MW of QLD gain. NSW solar MAE rises from about 884.9 to 959.2 MW (B1 884.1). NSW improves only about 0.997% overall and fails solar, CRPS and statistical controls. QLD qualifies under the published rule. These comparisons do not clear the prior leakage.

**Independent family.** Run B1 → leave-one-station-out parent → structural fuel → TAS water → learned residual → conditional hurdle residual. Offer structural-only directly for selection. Require independent incremental gains for each learned addition. Retain the last passing simpler route. Keep eligible cost and water assumptions fixed when comparing residuals.

|Observed weakness|Required control|
|---|---|
|Child included in parent, heterogeneous Other|Exclude the entire station and split by supported technology or fall back to B1|
|Count-based shrinkage|Calibrate on distinct informative dates and measured parent stability in inner training|
|Integer codes used as floats|Fit categorical handling per inner fold with an explicit unknown level|
|Ramp/outage features absent or zero gain|Audit feature presence, availability and gain, test additions singly|
|Log ratios on positive flagship rows only|Report support and separate participation from allocation, with explicit pool fallback|
|Multiplication cannot populate zero anchors|Use a hurdle for eligible sample zeros while preserving structural exclusions|
|FY26Q2 T−90 first inner training slice only 1–22 August 2024, 22 days|Require §4.1 minimum eligible history and rebuild all inner conditions, otherwise abstain|
|Missing net-load percentile, fleet growth and robust lag state|Add separately with origin-local histories, missingness flags and OOF validation|

### 3.2 H — Q3 2026 forensic bridge

`promotion.confirmation` runs `scenario` with June 30 included, using the short-lead routes, then sums within path, takes the median and scores a daily 16:00–21:00 block against the mean of hourly observations at 0/100/300. `campaign.summarize:465–480` normally scores five hourly absolute errors. Q3 is a boundary check, neither exact T−1 nor T−90. The five-region B1/C1 T−1 means 892.3/888.3 MW are poor comparators. The same regional routes' prior hourly means are 1,172.9/1,294.2 MW. Replaying prior T−1 cached models on block targets gives the following.

|Region and route|FY26Q2, Q3, Q4 block MAE MW|Prior mean|Jul–Sep 2026 MAE|Q0 / Q100 / Q300 signed mean MW|
|---|---|---:|---:|---|
|NSW1 B1|928.9, 1,249.9, 1,227.2|1,135.3|1,395.5 (+22.9%)|+755.2 / −1,180.2 / −2,039.2|
|QLD1 C1 short|1,670.0, 1,129.5, 1,059.2|1,286.2|1,552.8 (+20.7%)|−795.6 / −1,670.9 / −2,087.1|

**Mechanism verified by frozen inference.** Each region has 460 hourly delivery slots and matching forecast/observed entity sets. The 460 common path-days draw 167 days from 2024, 273 from 2025 and only 20 from 2026. `campaign.scenario:72–110` copies donor absolute MaxAvail even within fast-growing pools. B1/C1 scale shares against that ceiling. Forecast versus observed mean battery MaxAvail is 328.2 vs 1,964.6 MW NSW and 563.7 vs 2,381.5 MW QLD. The Q300 battery differences are −1,482.3 and −1,374.6 MW, NSW solar −941.2, QLD wind −831.3 and solar −587.6. These are additive path-mean differences before median aggregation. Gas offsets +356/+471 MW. NSW black coal adds about +1,361 MW at zero. `ingest/compact_d.py:248–256` explicitly admits post-roster ERB02 to NSW actuals from August 11. That single unit does not establish how much of the combined fleet shift is commissioning.

Repeat the aggregation after replacing only battery pool curves by same-day actual block curves in every path. MAE becomes 763.3/883.3 MW. Replacing only VRE gives 1,176.4/548.0 MW. Error cancellation explains why improvements do not add. Do not use these outcomes to tune. Test the fleet repair solely on eligible rolling history. Use both decomposition orders below. Predict capacity fractions of the contemporaneous active fleet, then multiply by the issued delivery fleet. Keep submitted VRE offer depth separate from UIGF-limited deliverability. `layer3/trained.py:150–154,241–249` currently scales VRE offers by CF in forward output while historical Q labels are uncapped by weather. Publish both measures and compare like with like.

**Permanently quarantined diagnostic** (`promotion.py:182–227`, `q3_2026_confirmation.json:2–30`, `decisions.tsv:5`). No use for training, calibration, selection or confirmation. Every new loader, training path and calibration/error library must reject the 308 entity-hour rows dated 1 July 2026 00:00–03:00 in the June trading-month partition by NEM delivery calendar. Test boundary leakage independently of filenames.

|Battery Q300 forecast minus observed MW|Total|Capacity first, cap|Capacity first, share|Share first, cap|Share first, share|
|---|---:|---:|---:|---:|---:|
|NSW1|−1,482.28|−810.95|−671.34|−1,364.33|−117.96|
|QLD1|−1,374.59|−910.91|−463.68|−1,263.93|−110.65|

Rounded components can differ by 0.01 MW. For positive capacity A and share s = Q/A, f forecast and y observed, capacity-first uses observed share then forecast capacity, share-first uses observed capacity then forecast share. Publish their symmetric average `ΔQ_A = (A_f − A_y)(s_f + s_y)/2` and `ΔQ_s = (s_f − s_y)(A_f + A_y)/2`. Report entry/exit and zero-capacity cases separately. Commissioning alone remains unproven.

### 3.3 Stage 2B — Build a calibrated distribution without hiding point bias

**Why the interval misses.** `campaign.scenario:58–113` uses path 0 in A. In B seed 472 samples with replacement from 35 nearest dates by circular day-of-year plus a 60-day weekday-class penalty. It samples afresh each day, jointly across entities, so weather spells and unit persistence break at midnight. A fleet-wide five-block day check does not guarantee entity coverage. Missing caps become entity medians. Fuel, LGC and storage are the final forward-filled observations. B1 repeats deterministic fractions and shapes. C1's `layer2/residual_gbdt.py:75–129,132–155` fits 11 bounded log-ratio corrections on positive flagship rows, then deterministically multiplies increments by exp(shift). No stochastic conditional bid process is invoked. B2 adds a random neighbour. The five-value linear P10 and P90 are 60/40 mixtures of the two lowest and two highest observations respectively. Even the full range covers only 4/6 in expectation for five independent continuous exchangeable draws. Real ties, bias and dependence matter. More draws alone cannot fix missing variation. B1 B T−90 mean widths by region in canonical order are 857.4, 697.2, 671.6, 272.6 and 65.8 MW across all hours/knots. A width is zero and CRPS equals absolute error.

**Mandatory B1 law.** Enumerate the uniform 35-date support on every T−90 delivery date with the same deterministic seasonal fractions and lift (`validation/campaign.py:58–113, 457–498`, `validation/scorecard.py:10–17`, `layer2/error_blocks.py:12–64`).

|T−90 Mode B, all hourly knots|P10–P90 coverage|Entire range coverage|
|---|---:|---:|
|Original five paths|17.80%|22.76%|
|Full 35-donor law|26.90%|39.67%|

Under the full law 57.51% lie above P90 and 15.60% below P10. This asymmetry implicates centre bias, stale capacity and missing conditional bidding variation. The separate FY26Q4 diagnostic keeps the first five draws and appends common seeded draws.

|FY26Q4 T−90 paths|Coverage|CRPS|
|---|---:|---:|
|5|20.09%|650.46|
|50|28.97%|613.07|
|200|30.03%|611.48|
|400|30.15%|610.86|
|Full discrete support|30.51%|610.80|

The 200→400 coverage change passes the convergence tolerance while coverage still fails. Estimate finite sampling against enumeration, driver bias against Stage 2A, missing historical support against full ranges, conditional bidding errors against OOF controls and calibration on its own split. Forbid blanket spread multipliers before fixing the centre.

**Proposed implementation.**

1. Add `PathPlan` with (protocol, fold, origin, lead, path, date, weather_day, outage_uniform_id, network_state_id, bid_donor, error_start, RNG_version). Derive independent counter-based substreams keyed by immutable identifiers and random purpose. Seed once per paired design. Keep original five-draw control. Compare 5→50→200 draws from the unchanged law, then separate 3–7 day coherent blocks, preserving same weekdays, seasons, cross-region demand/VRE and calendar flags. Use 400 draws on a fixed subset to measure Monte Carlo error. Never take regional medians before summing concurrent entities. Batch 4–8 paths, retain regional paths for one fold only and aggregate CRPS by day chunks. Persist donor IDs, counts, quantiles, seed and hashes.
2. Retain A-point. Add A-conditional and B-stochastic separately. For every route, lead and inner simulated origin generate rolling **out-of-fold (OOF)** A curves on realised availability for bid innovations. A conditional predictor may see real drivers only in this labelled experiment. Exclude all holdouts and calibration/evaluation outcomes. Require unique keys (origin, lead, model, day, region, entity, block), matching ceilings and `train_end < inner_origin ≤ delivery − lead`, label availability and block end strictly before outer origin. Reapply `eligible` at each inner cutoff. `residual_gbdt.py:82–109` currently slices the outer-prepared history without repeating the month/quarter censor, and uses test-row observed drivers. These corrections are conditional. A B-driver error library would count Layer 1 twice.

3. `error_blocks.conditional_errors:12–29` checks only train end before delivery and matching availability. Extend it with origin, data hash and release gates. On normalized free shares of active rows store `e = clr(v_actual+ε) − clr(v_A_OOF+ε)`, where clr subtracts the mean log, ε=1e−4 as in `residual_gbdt.log_ratio:10–12`. Store availability-normalized offered fraction residual separately only if variable. Legacy rows all have fraction one at positive capacity. Distinguish structural zero from a sample zero. `apply_errors:61–64` preserves every zero even if mass should migrate. Use the constrained transform below.
4. Sample consecutive 3-day complete vectors together across the fleet, keyed to pre-origin season, day class, simulated net-load tercile and availability regime. Require ≥20 distinct starts, back off regime then season, log support and circular block boundaries. `sample_error_blocks:32–58` counts the union of historical keys. Replace that with a dated roster mask and explicit entry/exit mapping, so controller changes cannot eliminate all blocks. No arbitrary per-entity date shuffling. For a stochastic analogue, estimate innovations against its conditional central curve and model only the residual dispersion beyond donor variability. Run λ=0 and predeclared 0.5/1 controls on inner data to guard against double counting. Share one implementation between `campaign.evaluate` and `TrainedFleet.fitted_blocks/units/regional`, including the B1 fast path.
5. Use a later untouched inner calibration period. For region × lead × period × knot, compute `s=max(P90−P10, floor)` with a positive pre-fit scale floor, and `u=max((P10−y)/s,(y−P90)/s)`. Choose the ascending rank `ceil(0.8(n+1))` on held-out calibration scores, pool sparse cells under a fixed hierarchy, never estimate a tail with fewer than 30 distinct days. Apply `[P10−q s,P90+q s]`, cap contraction at the median and project lower/upper onto monotone knot bounds. Recheck coverage after projection. Use day blocks for uncertainty and a separate simultaneous daily-max score if that guarantee is requested. Serial dependence precludes a blanket finite-sample exchangeability claim. Compare against a simple pre-origin seasonal empirical residual interval.
6. Label corrected marginal bands separately from ensemble quantiles. Event probabilities and CRPS must use the actual regenerated coherent paths. Marginal corrections alone cannot pass ensemble gates. Calibrate λ and path spread before the final interval check. For daily event probabilities evaluate a pooled monotone reliability map only with enough previous positive and negative days, otherwise keep raw and flag sparse. Store raw/calibrated Brier and count bias separately. Never backsolve for a desired event count.

**Identity-preserving innovation.** Adding epsilon to every bin and exponentially tilting before simple normalization changes weights even at zero intensity and leaks mass into excluded zeros. Use these seven operations.

1. Freeze structurally excluded and fixed bins, including protected anchors.
2. Compute free mass `M = 1 − sum(locked weights)`. Reject infeasible locks. Return the fixed vector for no free mass.
3. For m unlocked bins normalize `v = w_free/M` to sum one. Distinguish movable sample zeros from forbidden bins.
4. Compute the centred log-ratio innovation on that common free support. Estimate group mean μ only on eligible OOF history. Test conditional mean correction separately.
5. Compute `s = softmax(log(v + eps) + lambda * clip(e - mu, -5, 5))` and `v' = Pi_Delta((1 + m*eps)*s - eps)`, with Euclidean projection onto the probability simplex.
6. For `lambda == 0` bypass all numerical operations, including offered-fraction changes, and return the original exactly.
7. Restore locks, assign `M*v'` to free bins, reconstruct increments, open tail and cumulative curves. Innovate VRE in five-regime space before LGC projection.

Use `O' = A * clip(f', 0, 1)` and `Q'_k = O' * sum_{j<=k} w'_j`. Require `0 <= Q'_1 <= ... <= Q'_10 <= O' <= A` and exact `Q'_10 + tail = O'` after every transform, lift, overlay and aggregation. Zero capacity gives zero MW. Keep zero offers zero unless a separately eligible participation draw opens them. New entries use the dated prior with a supported donor or abstain. Preserve lower ≤ median ≤ upper using only origin-known physical bounds, never future realised availability. Marginal conformal corrections cannot change ensemble CRPS or event probabilities.

### 3.4a Stage 1C — B2 guardrails and analogue matching

**Donor evidence.** `layer2/analogues.py:11–18,69–76,96–143` intersects available features, standardizes region × block dimensions, computes Euclidean distance divided by √dimension, restricts to matching day type and distance ≤3, then draws one of five nearest with weights proportional to exp(−distance²/2). Executed inputs contain net load, gas, coal and LGC. Ramp and outage features are absent. One shared day preserves contemporaneous bids. On B T−90 the independent tiered cell scored 873.60 MW evening and 912.82 tightest against shared 853.46 and 886.96. Shared none, uniform, tiered scored 853.47/853.71/853.46. CRPS was 638.56/641.60/641.79. The observed advantage is associated with donor selection. It provides no evidence of a large tiered pricing gain. A T−1 B2 won evening at 470.5 vs B1 491.2 and C1 504.2 MW. In B T−1 B2 lost 914.1 vs 892.3 and 888.3.

**Why solar and peg fail differently.** `campaign.candidates:271–293` already calls `vre_weights` for tiered B2. It uses the donor, while B1 uses pooled seasonal reference shares. `eligible:49–54` correctly censors unfinished interpolated quarters. The fallback at 274–275 checks only `frac`. When regime support vanishes, `benchmarks.vre_weights:105–119` skips projection, leaving old knot weights, and the nested `peg` helper in `validation.campaign.candidates` (lines 240–241) converts missing shares to zero. A missing label is not a zero bid. Replaying `_match` at seed 42 on five common paths found the following percentages with zero summed regime support across nine B3 VRE pools. The B1 seasonal references had 0% missing in these cells.

|B lead|FY26Q2, 4,140 rows|FY26Q3, 4,050|FY26Q4, 4,095|
|---|---:|---:|---:|
|T−1|3,735/4,140 (90.22%)|288/4,050 (7.11%)|3,501/4,095 (85.49%)|
|T−90|0%|0%|0%|

The T−90 solar problem survives complete regime support. `campaign.summarize:475–480` compares **all** offers at −50, −15 and 0 from 09:00–16:00, whereas peg MAE measures projected VRE MW. Replaying the same B inputs, matched donors and dense profiles, replacing only wind/solar predictions and peg shares with B1 before aggregation gives the following equal-quarter/region means. These are diagnostic substitutions, with no exact thermal shifts or tuning.

|Lead|B2 solar|VRE swap solar|Seasonal VRE + coal solar|B1 solar|B2 LGC|VRE swap / B1 LGC|
|---|---:|---:|---:|---:|---:|---:|
|T−90|711.24|666.06|601.24|594.64|313.0|294.3|
|T−1|678.67|648.69|600.58|590.55|536.1|294.1|

The remaining T−90 difference is 71.41 MW from unrounded inputs (displayed operands 666.06 and 594.64 MW). FY26Q3 alone scores 732.6 vs 590.8 after the swap. Dispatchable negative/zero offers and their covariance with renewable MW still matter. `promotion.choose:60–90` selects by region and lead in B using `L=(evening+tightest)/2`, strictly >1% improvement, negative paired upper bound, solar and CRPS ratios ≤1.02. **LGC is not an existing gate.** Nine of ten B2 comparisons have nonnegative upper bounds. VIC1 T−90 has upper −8.1 MW but solar +10.5%. A pooled win cannot select it.

**Coal explains most of the remaining solar gap.** T−90 seasonal gas, hydro or battery added individually to seasonal VRE gives 665.93, 662.15 or 666.95 MW respectively. FY26Q4 T−1 VRE substitution alone worsens about 550.34→552.18 MW. With coal added, A$0 improves 705.49→549.41 and −A$15 improves 646.65→576.26 MW, while −A$50 worsens 646.03→678.04 MW. Require individual ≤2% deterioration gates at −A$50, −A$15 and A$0 against B1 and incumbent alongside aggregate solar, peg and both evening-event windows. Test seasonal VRE first, then change only B3 coal on that fixed VRE control. Include standalone seasonal-coal-only B3 against the original router before broader blends.

* Repeated daily fuel prices across regions and blocks can dominate standardized distance. FY26Q2 T−90 shared matching selected just 16 distinct dates over 460 path-days despite mean effective neighbour support near 4.98. Normalize within each feature group by dimension, count a daily price once, freeze group weights and remove or reweight one group at a time. Audit unique dates, frequency, largest share, concentration (sum of squared shares), effective support and fallback by fold.
* `none` projects dynamic VRE only on fallback rows. `uniform` and `tiered` project all VRE. Synchronize VRE treatment, LGC and matched donors across all three before comparing thermal price shifts.
* Of 31,428 positive-offer VRE blocks, 5,374 have raw regime totals differing from packed offered MW by >10⁻⁴ MW, maximum 0.2222 MW. Reconcile native totals first. For demonstrated packing error ≤0.25 MW rescale supported positive regime totals pro rata to packed MW before normalization. Log the correction and fail on unexplained, negative, missing or larger discrepancies.

**Implement `B2_hybrid`.** Use one predictor and return typed donor diagnostics for both rolling and forward code. Remove the parallel hand-coded decision path in `campaign.candidates` only after parity tests. Register route ID, feature version, ladder index hash, repricing configuration and fallback map in `promotion.fit_bundle:139–168` and `trained.py:143–174,203–223`. The current full-fleet switch tests literal `name == "B2"`. Match once over the whole fleet even for a one-region winner. Avoid batch-dependent seed changes at line 214.

* Route flagship dispatchables and residual thermal/hydro to the same donor. From Stage 1D use exact ladders only for evidenced flagship coverage. Keep residual hydro on donor weights with zero automatic fuel shift, test TAS water value separately. Use documented exposure-weighted proxies on mixed residual coal only when as-of station weights exist. Keep battery/liquid treatment fixed to the declared control for each comparison, with a separate battery model cell. Handle missing dispatchables via seasonal fallback. Never silently combine unrelated donor dates.
* Force all nine VRE pools through a supported seasonal five-regime reference, independent of donor `frac`, W and R. Use B1 fractions, shares and peg output for the first cell. Require finite positive total support, back off entity-season to region/fuel/block then fuel/block on completed eligible labels, fail closed if none. Project at scenario LGC, with no thermal repricing. `ingest/transform.py:172–229,373–417` uses deep ≤−100, sub-peg, peg around −L with δ=min(5,L/2), zero through +5 and positive. `project_vre_regimes_to_knots:234–279` says triangular but implements a uniform CDF, places positive mass only at 1,000, and `benchmarks.py:111` defaults σ to 3. Keep legacy kernel for parity. Test a separately versioned truncated triangular CDF and calibrated positive tail only with eligible evidence. Phase 2 shows 17.70%→15.25% pegged and no within-band σ. Do not claim a measured σ.
* Preserve the pure router even if it fails. Separate challenger `B2_hybrid_B3` uses seasonal dispatchable B3 vectors, or a predeclared convex blend of donor and seasonal **incremental** vectors (0, 0.5, 1), before lift. Keep the evening donor. Validate 15:00–16:00 HH consistency and whole-region solar gates. Report knots by fuel and simultaneous sums. Changes to fuel shifts above zero alone cannot repair the negative knots.

### 3.4b Stage 1D — Exact ten-band repricing

**Exact ladder adapter.** `ingest/compact_d.py:292–315` and `ingest/stage_a_runner.py:254–259,320–344` produce 23 daily/change pairs under `data/bidstack_v1/stage_a/flagship_10band/` totalling 5,621,675 bytes, representing 21,733,684 DUID intervals in 1,078,055 change runs. There are 75,687 DUID/day/LF triples versus 75,473 DUID/day pairs (+214 dated LF shifts). Daily schema is DUID, SETTLEMENTDATE, PRICEBAND1…10, effective_lf. Changes carry DUID, interval_start, SETTLEMENTDATE, MAXAVAIL, BANDAVAIL1…10, effective_lf, interval_count. The August 2024 pair contains 3,286 daily and 49,270 run rows. `B2JointDonorAnalogueModel.fit` in `layer2/analogues.py:69–94` can consume flattened bands but its check on matched totals cannot establish complete key coverage. `_ladder_weights:21–46` interpolates price sensitivities and bins actual prices without enforcing anchor order.

1. Join runs many-to-one on (DUID, SETTLEMENTDATE, effective_lf), including midnight LF changes. Require positive LF, nonoverlapping runs and no gap fill. Split [start,start+5 min × count) at calendar midnight, registration/controller, block, hour, HH, partition and eligibility boundaries. Retain trading-day identity. Combine adjacent months at 04:00 NEM. Map DUID with dated roster validity. Preserve excluded hours and denominator of each **entity** block. Never divide by summed DUID counts.
2. For each interval stable-sort submitted prices divided by dated generator LF. Using `transform.compute_interval_rrn_curves:108–143`, `v_i=min(A,Σ_{j≤i}max(0,b_j))−min(A,Σ_{j<i}max(0,b_j))`. Never scale MW by LF. Weight each segment by its included interval count divided by the retained entity-block interval count. Output donor_date, entity, block, DUID, station, run ID, band index, submitted and old RRN prices, capped weighted MW, anchor flags, LF and source hash. Stream just selected donor dates. Reproduce offered MW and every knot with `rtol=0` within 0.251 MW per packed entity aggregate, zero duplicate or unaccounted keys. If partial, fall back for the **whole** entity-block and report missed MW.
3. Retain both submitted and RRN prices. With gas `C=(hub+transport)×heat_rate+VOM` using dated heat rates or labelled 8.0 CCGT / 11.5 other GJ/MWh proxies. With coal `C=(USD/t ÷ USD/AUD)×tonnes/MWh` using 0.4 only as declared fallback. Use the predeclared price basis below for economic bands. Coal β comes once from eligible `configs/bidstack/coal_priors.csv` center with low/high scenarios, gas default β=1 as a sensitivity. `structural.fuel_shift:26–55` already includes coal β, so refactor to return unscaled costs or consume that result once. `structural.coal_priors()` (`layer2/structural.py:11–19`) takes first row, whereas `engine.py:175–185` changes illustrative priors by quarter. Require explicit published regime periods. Unknown cost or basis means logged no shift. Hydro needs a separate water-value function.
4. Initial economic mask 0 < old RRN price < 300 excluding explicit market floor/cap and must-run/strategic anchors. Freeze mask before scoring and compare a separate tiered band specification. Keep other prices and all volumes fixed. Project each free run onto nondecreasing prices bounded by adjacent fixed anchors and applicable dated market limits using MW-weighted isotonic regression. Reject inconsistent fixed bounds. Collapse only afterwards with `Q(k)=Σv_i 1[p'_i≤k]` at −100, −50, −15, 0, 50, 75, 100, 150, 300, 1,000 plus open tail. Normalize and rescale using the active-unit rules below. Preserve raw and projected adjustments and crossing volumes.
5. Compare no shift, interpolated representative proxy, representative-price hard-bin control, actual ladder hard bins with identical interpolated factors, then exact economic-mask shifts. Keep donors, β, hub, VRE kernel and support fixed until each isolated change. Report all-station and matched-only error, signed and absolute crossings at 50/75/100, unsupported shares and prices by fuel.

**LF changes.** Freeze the RRN-anchored margin as primary before testing. Retain the submitted-price-anchored response as sensitivity. Here C is station-basis cost, 0 donor and 1 delivery (`layer2/structural.py:26–77`, `ingest/transform.py:373–417`).

```text
Primary       p'_i = p_sub_i0/LF_0 + beta_i*(C_1/LF_1 - C_0/LF_0)
Sensitivity   p'_i = (p_sub_i0 + beta_i*(C_1 - C_0))/LF_1
```

Test zero shock with identical LF and costs, then LF-only changes. Preserve band IDs and stable ordering including zero-volume bands. Enforce applicable regulatory floor, cap and tick rules in the submitted basis with an explicit round trip to RRN. Protect excluded negative and zero anchors from crossings by economic bands, including after rounding. Verify support by two-way anti-joins of expected and actual effective keys, runs, bands and entity-blocks before comparing totals. Retain separate unchanged donor reconstruction. For scenario volume changes determine active units and availability weights first. Remove retired/offline units, redistribute only over eligible supported units within native caps using scenario availability × offered fraction and their donor increments. Log unsupported or infeasible residuals and apply whole-block fallback. Never apply LF to MW or β twice.

### 3.5a Stage 2C — Storage and network optimization reference

**Duration and FCAS.** `contracts/roster.py:108–143,164–217` pools residual batteries. `reports/congestion_attribution_v1/evidence/unit_registry.csv` contains registered MW, validity, dispatch type and owner but no MWh. `layer3/engine.Fleet.dispatch:567–646` currently excludes storage, reinserts all offered MW at A$150 and uses the maximum across time **and paths** as regional power, capacity twice that and 50% initial SOC. This couples a path's capacity to unrelated draws. `Fleet.screen:548–565` ignores dispatch results. `layer25/bess_soc.clear_storage:70–125` assumes one pool per node. `coupled_lp.py:147–165,217–259` fixes five node rows and 11 tranches plus charge segments.

1. Add a signed, dated registry keyed by physical battery ID, paired GEN/LOAD/BDU identifiers, region, registered charge/discharge MW, usable MWh, efficiencies, commissioning trajectory, source/issue/receipt/hash. Verify against dated AEMO Generation Information or station evidence before assigning 1h/2h/4h. Use actual continuous MWh for SOC, record other/unknown explicitly, no imputed duration in verified results. Crosswalk legacy transitions using `compact_d._transition_rows:183–223`. A new roster cannot unmix historical pooled offers. A zero-download sensitivity allocates pooled tranches by eligible online MW with sum conservation. Label proxies. Real class-level evaluation requires a separately budgeted re-stream preserving unit/class GEN, LOAD and Raise before aggregation. Keep existing parent IDs for v1 exports.
2. `ingest/raise_audit.py:24–28, 56–62, 82–91` takes the maximum of RAISE1SEC, 6SEC, 60SEC, 5MIN and REG per DUID per five minutes, then `acquire:56–62` sums units and retains complete hours starting 16–20. The 15:00 hour and HH detail are missing. Audit filled gaps and product durations. Use the retained maximum as a proxy, compare matched peak hours only, report missing cells rather than zero. Extend capture to all 48 HH with product-specific flags, no double-count of concurrent services. Distinguish Raise delivered by backing off charging. Train conditional enabled-headroom distributions on pre-origin rows. Realised enablement is diagnostic only. Preserve a separate uncorrected observed offer series.
3. Maintain [path, physical unit] state. With step h hours, charge C, discharge D, energy E and discharge reserve sustained for τ hours, enforce the following alongside power, energy and bid bounds. For hydro cap at `min(Qhydro(p),max(0,available−R))` without duplicate deductions. Extend `layer25/bess_soc.py:34–125, 150–175` in the slow reference first, then duration-indexed HiGHS and batch solvers with path-specific fallback.
4. Run one causal chronological policy with known path information only, all 48 HH as reference and 17 nonoverlapping steps as speed challenger. Exclude storage from raw firm supply, build each unit's incremental capped bids, use **start-of-slot** energy to screen 100/150/300 independently and advance once per realised policy decision. No perfect foresight or triple discharge. Use `requirement = Dfixed + scheduled policy charging` only when charging is committed, else let flexible demand clear once. Include any mandatory signed flows. Keep unconstrained offered MW, instantaneous margin and sustained deliverability as separate targets.
5. Extend `risk_metrics.py:8–69` and `shapley.py:16–45,58–108` with explicitly labelled screens, five explicit groups and 32 coalitions. Put storage changes in outages/fleet, hub/FX in fuel, edge state in network. Keep the same draw universe when toggling edges or commissioning. Validate `static_report.py:33–50` against both metrics. Display VRE shares weighted by actual forecast MW and period instead of the unweighted unique-type average in `trained.seasonal:120–128`. Supply DUID membership separately. Only publish standalone DUID curves where reconstructed or modelled at that granularity.

```text
0 <= C <= min(P_charge, LOAD_willing(p), (E_max - E)/(eta_c*h))
0 <= D <= Q_battery(p)
D + R_dis <= P_dis
h*D + tau*R_dis <= eta_d * E
0 <= R_backoff <= C
C*D = 0
E_{t+1} = E_t + h*(eta_c * C - D/eta_d)
0 <= E_{t+1} <= E_max
```

`ingest/compact_d.py:335–338` applies ascending GEN prefixes to LOAD. That cannot represent charge willingness at positive prices. Apply §3.1a using the [AEMO Guide to Scheduled Loads](https://www.aemo.com.au/-/media/files/stakeholder_consultation/consultations/nem-consultations/2019/5ms-dispatch-non-rules-procedures/guide-to-scheduled-loads---marked-up.pdf) and [BDU joint convexity rules](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMS_June2024/Bidding_and_Dispatch.htm). Strip storage supply and flexible charging from base balance before reinsertion. Use per-unit binary direction (`C ≤ z P_charge`, `D ≤ (1−z) P_dis`) or an independently verified directional policy. Independent LP charge and discharge variables fail at negative prices. Different physical units in a class may run concurrently.

Bind nonnegative reserve to product-specific support, activation duration and feasible direction. Backing off consumption differs from additional discharge. Keep missing FCAS support unknown and ban realised enablement from issue-time inputs. Freeze initial energy from eligible telemetry or declared scenarios and a terminal floor or salvage policy before simulation. Initialize new entrants once, retire energy explicitly, preserve energy through temporary unavailability with power zero, and carry state across midnight and path batches. Forbid cross-path maximum capacity. In `layer3/engine.py:594–634` pass dynamic battery predictor outputs into every price and dispatch path. Verify perturbing predicted battery bids propagates through the former static seasonal bypass.

**Network counterexamples.** `layer25/fast_margin.py:18–42, 45–108` terminates on the EnergyConnect triangle but can miss the minimum. With canonical net balances `[100, -100, 100, -100, -150]`, symmetric capacities `[150, 0, 100, 150, 50, 100, 100]` and losses `[0.1, 0.04, 0.1, 0.08, 0.05, 0.075, 0.07]`, greedy total deficit is **164.55645 MW** against scalar identical-price LP **164.31579 MW**.

In `layer25/coupled_lp.py:130–165, 198–215, 235–259`, 100 MW negative-price NSW supply, zero demand and 10% losses permit NSW→SA 100, SA→VIC 90 and VIC→NSW 81 MW. Net dispatch of **27.1 MW** serves only losses. Opposing QNI/Directlink can absorb 19 MW. `layer3/engine.py:618–622` grouped nonpositive supply at zero in the published sustained diagnostic. The exposed solver and future configurations are at risk. This fixture does not establish circulation in the published run.

Implement deterministic identical-price optimization minimizing shortage first, then unnecessary transfer, with stable regional tie-breaking. Explicitly prohibit avoidable cycles and opposing parallel flows in both reference and economic paths, including negative-cost zero-demand cases. Separate mandatory signed flows and retain legitimate forced transfers. Check regional allocation, total deficit and loss balance. Recompute topology, loss-dependent paths, bases, tensor dimensions, exporters and cache identities at every change. Label results **transport approximation (not AC / Kirchhoff loop-flow feasible)**.

### 3.5b Stage 2D — Dated assumptions, explorer and exports

**Interface.** `contracts/assumptions.py:16–73,76–85,105–151` admits strict 1.0 scalars and whole maps. `explorer/server.py:59–112` accepts a complete JSON pack up to 65,536 bytes, without the duplicate-key hook of `load_pack:94–102` or the issued-product resolver. `pipeline.forward:359–395` can regenerate published research outputs when the reference matches. `static_report.workbook_data:28–98` uses model shares and active edges, `layer3/engine.py:700–722` substitutes the shipped comparison pack's quarter. Implement a discriminated 1.0/2.0 reader. Keep v1 defaults, hashes and routing. Exact replay is conditional on §3.0 level 2. Add strict typed list/map overrides, a shared parser and a separate explicit v2-only report-refresh command. Reject duplicate keys, unknown names, stale manifest IDs, invalid dates or crossed inherited limits. Store raw pack, resolved schedule, provenance, source hashes, actual reference ID, route applicability, path IDs and solver version. UI, CLI, API, workbook and CSV/Parquet must round-trip the same changes. Use manifest references for bulky schedules. Keep loopback, host/origin, size and stale-run protections. Offline remains read-only.

|Proposed v2 field and unit|Resolution and acceptance|
|---|---|
|`outages.windows[] = {scope,id,start_nem,end_exclusive_nem,remaining_mw}`|Use ER01 from 2027-02-01 00:00 to **2027-02-22** 00:00 +10 for 21 days. Validate unit membership, registration and quarter overlap. Resolve vintage, then DUID cap, station cap and entity cap in that order, scaling remaining positive unit MW pro rata. Reject conflicting duplicate windows at one priority. Cap only downwards. `Draws.availability:226–253` currently broadcasts one vector. Replace with [day,unit], apply forced chain and heat once. Preserve same uniforms on unchanged days and permit recovery. Require exact equality outside the window for direct availability, track later SOC effects separately.|
|`fleet.events[]`, `vre.commissioning[]`, `weather.windows[]`, `vre.cf_windows[]`|Record known-at, commission, retirement exclusive, registered MW, ramp days, region, entity, duration and adoption source. Replace the last-valid-to snapshot (`engine.py:159–174`) with dated membership. Add case-specific region/date °C, demand factor, wind/solar factors and signed incremental PV/BTM MW. Keep no TAS solar unless commissioned with an explicit new identity. Compute local covariates from `layer1/calendar.py:19–44,66–84`. Test heat confined to NSW/QLD/SA and unchanged other regions before coupling.|
|`fuel.gas_by_region_aud_gj`, `fuel.fx_curve[]`, `fuel.coal_curve[]`, `fuel.lgc_curve[]`, `fuel.mlf_by_duid[]`|`pipeline.build_blocks:111–130` collapses all gas hubs to a daily median and divides monthly coal by 0.65. `trained.inputs:27–40` already uses forward pack FX and scalar gas. Resolve QLD1 STTM_BRI, NSW1 STTM_SYD, VIC1 DWGM, SA1 STTM_ADL from the four observed series, preserving methodology and units. TAS1 requires explicit quote or flagged delivered proxy. Test QLD 18 and southern 20 A$/GJ simultaneously. Resolve strictly positive USD per AUD at donor and delivery, no future interpolation. Use published MLF vintage per DUID and direction. Keep global factor as scenario sensitivity only. Publish unaffected B1 thermal routes explicitly.|
|`network.windows[] = {link,start,end,lower_mw,upper_mw,loss,enabled}`|`network_envelopes.py:7–17,78–104` supports edge seven (0,3), NSW1→SA1, but `engine.Draws.limits:193–224` rejects it and `campaign.environment:407–409` hardcodes six. Derive width from edge registry. Require both signed bounds and 0≤loss<1 on activation. Off means absent or [0,0] for paired seven-edge tensors. Validate inherited sides per interval, including forced flow. Rebuild loss-dependent paths and LP bases. Test six-link parity and reversed transfers.|
|`priors.hydro_by_station`, `priors.portfolio_curves[]`, `storage.units[]`|Replace the single `100×storage_fraction−35` proxy only with dated storage/PSL, Snowy inflow or separately labelled user sensitivity. Phase 2 TAS storage correlation 0.02255 over 101 weeks is weak. Keep unobserved hedge, portfolio and transport assumptions explicit scenarios. `trained.overlays:43–69` currently uses entity→station→portfolio. Never apply first-unit ownership to an entire mixed pool. Require dated membership and publish applied keys, no-effect counts and excluded MW.|

**Completion matrix.** Use the same schema and resolver for CLI, API, editable workbook and exported results. `explorer/server.py:59–112` must verify the actual reference-manifest hash and reject stale run IDs on POST (409) before computing or writing. In `explorer/templates/workbook.html:175–201` preserve raw JSON until duplicate-aware validation. Reject blank numeric fields before conversion. Never let client parsing discard duplicate keys or turn empty input into zero.

|#|Acceptance demonstration|
|---|---|
|1|Edit half-open schedules and display resolved coverage on a timeline, including conflicts and gaps.|
|2|Apply exactly 21 ER01 outage days from 2027-02-01 to 2027-02-22 exclusive and demonstrate recovery.|
|3|Resolve concurrent regional gas, FX, coal, LGC and directional LF assumptions without cross-region overwrite.|
|4|Edit dated additions, retirements and commissioning ramps with physical IDs and dated membership.|
|5|Expose storage duration, efficiency, initial SOC and reserve policy with unit validation.|
|6|Edit signed link bounds, topology and loss schedules, including forced flow and the seventh edge.|
|7|Report applied, unsupported and ineffective levers by affected MW and reason, including routes insensitive to fuel.|
|8|Persist immutable reference and scenario IDs, raw pack, resolved schedule and hashes for every download. Reject stale links.|
|9|Separate offer depth, instantaneous screens and sustained results with explicit units, basis, support and limitations.|
|10|Verify offline read-only reports, desktop and mobile layouts, and identical CLI/API/UI results and errors.|

Replace fixed scenarios and grouping in `explorer/static_report.py:28–98`, compute period-specific VRE regime shares as summed regime MW divided by summed offered MW in `layer3/trained.py:120–128` (undefined at zero support), and derive reporting dimensions dynamically in `layer3/exporter.py:22–64`. Update `docs/BIDSTACK_RUN_GUIDE.md:18–99` for entry points, schema and references, `103–157` for dated levers and precedence, `177–292` for reproducible recipes, exports and interpretation, and `294–432` for replay, CLI, refresh, resource gates and operational qualifications. Execute each recipe against its declared version.

### 3.6 Stage 2A — Explain and reduce the Layer 1 loss gap

`campaign.variance:116–159` squares differences of regional B1 median B4 totals at 0/100/300 on 4,095 matched region-day-knots per lead. `variance_split.py:6–24` returns `(MSE_B−MSE_A)/MSE_B`. At T−1 the two MSEs are 1,360,851.26 and 478,403.91 MW². The 75% T−90 complexity cap did not fire. Crucially, `benchmarks.B1SeasonalModel.predict:178–184` uses capacity, calendar and projected VRE regimes. It ignores gas, hydro, net load and NOS as direct thermal predictors. A network-only change cannot lower this **offer** MSE. `campaign.run_folds:652–653` passes a cap computed on all outer outcomes back into earlier models. Freeze complexity ex ante or estimate inside each origin. Evaluate absolute B loss beside the ratio to prevent credit for degrading A.

**F1. Availability.** `layer1/outages.py:11–50` selects latest run across files without ensuring full delivery support. `schedule:34–50` treats missing plans as infinite caps and `simulate:53–101` applies persistent unit and station chains. The actual rolling `scenario` calls none of these. The local `data/forecast_experiments/qni_vni_fundamentals_v3/sources/mtpasa/` contains 13 Parquet/JSON pairs, 2,437,382 rows, 1,285 runs from 2025-08-01 09:00 to 2026-09-17 15:00 NEM. All retrieved 2026-09-17 UTC. The overall delivery span through 2029-09-16 is misleading.

|Coverage by available_at before origin, union unless specified|FY26Q2|FY26Q3|FY26Q4|
|---|---:|---:|---:|
|T−90 delivery days|0|0|0|
|T−1 delivery days|9|9|9|
|T−1 matching records before run selection|27,904|29,025|29,440|
|Receipt-eligible days at either lead|0|0|0|
|Latest single eligible T−1 run, days|5|6|5|
|Latest single eligible T−1 run, rows|1,090|1,350|1,150|

First test dated fleet rescaling with §3.1a cold starts against copied absolute MW. Then isolate matched PASA. The nine-day unions are unavailable as one coherent release. Distinguish absent product, uncovered dates, uncovered units and missing expected records, with explicit denominators for each. All files were acquired in September 2026, so no earlier strict receipts exist.

Select one coherent run with issue and availability before cutoff, plus actual receipt for strict mode. Parse `run_id` as NEM, normalize `day`, deduplicate (run,day,DUID) and retain unit_state, recall_hours, latest_offer, carryover, source_hash and provenance. Reject conflicts, show coverage by date and MW after selection. Missing days explicitly revert to a whole coherent pre-origin baseline, never a mixture of runs within a fleet row. Require a new historical long-horizon release inventory for full T−90 replay. Start with calendar-conditioned availability fractions on a dated fleet. Apply planned unit MW as an upper bound, estimate forced transitions only on residual unplanned losses, with entry `repair × rate/(1−rate)` and persistent common shocks. Avoid multiplying donor outage losses by a second independent outage. Score unit availability MW, outages, fleet entry, pool bias and region Q separately.

Validate `0 ≤ repair ≤ 1`, `0 ≤ rate < 1` and `repair * rate / (1 - rate) <= 1`. Declare the timestep and initial state distribution or eligible last state. Test failure persistence, repair, changing step lengths and common shocks. Compare weather and tails next, holding the accepted fleet and outage process fixed. Introduce network states last.

**F2. Weather and VRE.** `ingest/weather_spine.py:121–173,176–257` fits ridge transfers, tests 8,760 hours per active series then refits on all valid outcomes and freezes demand trend at June 2026. `layer1_layer25_manifest.json.weather.metrics` gives NSW demand MAE 363.05 MW, wind CF 0.1054 and solar CF 0.0329. QLD values are 220.42, 0.0752 and 0.0295. TAS solar has zero registered support. These are conditional transfer tests. `layer1/weather_sim.py:57–121` samples 3–7 day weather blocks for forward `Draws`, while `ScenarioInputs:259–288` uses 1.8% per degree change in distance from 20°C and 1% daily heat derating per degree above 38°C. `weather_sim.tilt:22–46` is available but not called in this path.

Use only raw eligible weather columns from the 135,840-hour spine. Refit transfers, trend, roster denominators and residual distributions inside each origin, with an independent rolling calibration segment. Never feed full-refit traces into folds. Compare old calendar donors, weather blocks, trend normalization, block-correlated transfer residuals and hot/cold tail calibration separately. Include heating/cooling lags, regional weekday, holiday, local sunset and daily maximum. Re-evaluate simulated weather on the target calendar, enforce night solar zero and bounded CF, preserve joint heat/wind drought spells and hourly energy under HH disaggregation. Tilt only to eligible outlook moments with effective sample ≥40% of candidates. Report held-out P90/P95 demand pinball, hottest/coldest decile error, CF bias, ramp MAE, cross-region correlation and spell lengths. Demand/CF influence offer forecasts through availability, B2 matching and C1 features, and margins through requirement and screening. Do not double count derating.

Refit all consumption and generation denominators, capacity histories, coefficients, calibrators and residuals at each origin. Mutating any post-origin weather outcome, fitted coefficient, roster snapshot or NOS family label must leave earlier predictions bit-identical. Historical reanalysis remains conditional research. Require issued forecast-valid weather vintages with receipts for Mode C claims.

**F3. Networks.** `data/nos_binding_v1/capacity_30min.parquet` has 420,480 directional records from 2024-09-01 00:30 to 2026-09-01 00:00. `data/nos_regime_v1/family_leading_30min.parquet` has 92,292 rows with GENCONSETID and lead_intervals. `invocation_spells.parquet` has start/end and invocation IDs. These describe realised states. `reference/conditional_regimes_v1/README.md:1–10` dates its six-link snapshot to 2026-10-25, 33,825 cells, 14,184 supported. Use it for method and schema comparison only. Neither that bundle nor final binding families can enter earlier origins. `layer1_layer25_manifest.json.historical` reports 7,366 retained of 8,640 native intervals, 1,226 crossed and 48 missing-offer intervals. On that conditional June comparison QNI flow MAE is 71.3 vs empirical 188.5 MW, VNI 106.1 vs 190.5. No forecast interpretation.

**Measured aggregation** (`layer1/network_envelopes.py:22–47, 78–116`, `AGENTS.md:14–18`). This is a directional mean product. With physical intervention rows retained, 384,768 complete directional rows match six-native-observation means within 4.55 × 10⁻¹³ MW. On 27 November 2024, 36 complete directional rows over three HH had only 3/0/3 normal observations, completed by physical interventions. 355,845 rows differ from the tight minimum by >0.001 MW. There are 7,559 crossed paired means and 27,079 crossed pairs of independent directional minima. AEMO reported limits are dispatch-solution outputs, not maximum secure physical transfer capability. Preserve native signed pairs and score directional tight minima separately. Independent minima need not form a simultaneously feasible envelope.

* Build a fold-local join on (ic,direction,interval_end) with complete paired support. Preserve raw IMPORTLIMIT and EXPORTLIMIT. When reading directional capacity, lower = −reverse, upper = forward, including forced flow. Require native provenance and identical intervention policy for envelopes and loss fitting. Quarantine crossed pairs. Estimate loss through zero on eligible physical rows, with a separately matched normal-only sensitivity, as `Σ|F|loss/ΣF²`, check finite [0,1), require support.
* Fit a distribution of joint states from **issued** NOS bookings where available or historical seasonal blocks conditional on simulated net load, outage class and weather. Predict family activity from fold-local history, sampling contemporaneous vectors across links and contiguous HH. Use explicit unknown state and unconditioned pooled fallback, never equate unknown with inactive. Condition on month/slot and joint family/direction state, shrink with <30 distinct donor days and log fallback. Sample paired bounds, then apply dated overrides. No future flow or binding features. Use `network_envelopes.imports:108–116` for auditing.
* Replace hardcoded `through` and nearest-month behavior (`network_envelopes.py:22–30`, `campaign.py:390–400`, `engine.py:86–88`) only in the new namespace with explicit clipped history and a holdout exclusion list. At the earliest Stage B T−90 origins the NOS history is short. Require a prespecified pooled fallback on supported links or mark coupled metrics unavailable. Report direction-specific bound MAE, bind recall/precision, flow error, sign failures, interval calibration and changes in risk, while keeping Q forecasts fixed.

### 3.7a Stage 3A — Tracked history and market-rule boundaries

`config.py:72–75,103–125`, `contracts/local_mounts.load_stage_a_offer_inventory:48–58`, `pipeline.py:26–51` and `ingest/stage_a_runner.run_stage_a_ingest:416–466` hard-code the compact window and two-file assumptions. `ingest/compact_d.py:34,55–103` safely joins compact day prices to period volumes on DUID, settlement day, type and direction, keeping different offer timestamps. Applying that key alone to multiple historical revisions creates ambiguous ladders. Conversely, imposing common OFFERDATE on compact data reintroduces the documented 56.1% miss. Keep these parsers separate.

**Measured inventory.** `local_exports/bidstack_design/_review/evidence/offer-archive-inventory.csv:39–166` lists 52 files totalling 66,999,105,424 bytes for July 2023–July 2024 and 76 files, 52,298,908,990 bytes for October 2021–June 2023, before ancillary tables and retries. Pilot all four July 2024 archives, 7,782,393,602 bytes in total.

|July 2024 file|Compressed bytes|Treatment|
|---|---:|---|
|DISPATCHOFFERTRK|100,768,366|Stream first, index effective keys|
|BIDDAYOFFER|161,334,049|Resolve referenced price ladders|
|BIDPEROFFER1|3,565,067,029|Stream volume chunks, carry unmatched tracker rows|
|BIDPEROFFER2|3,955,224,158|Finish both parts, reconcile before committing|

**New `ingest/tracked_full.py` contract.**

1. Freeze manifests for delivery months, table parts, listing hashes, bytes, accepted header versions, source clocks, time units, parser and roster versions. Implement `inspect_headers`, `build_tracker_index`, `resolve_ladders`, `stream_period_matches`, `finalize_month`. Validate every MMSDM I/D prefix, version and footer. Detect aliases from actual pilot headers. The local inventory proves file identity and size, not column spellings. Stop on unknown revision fields. Retain a compact signed sample showing the exact source-to-canonical mapping. Resolve the tracker-indicated dispatch-effective ENERGY revision, never the last submission preceding the clock.
2. [AEMO DISPATCHOFFERTRK](https://visualisations.aemo.com.au/aemo/nemweb/MMSDataModelReport/Electricity/MMS%20Data%20Model%20Report_files/MMS_129.htm) identifies a parent by (dispatch interval, DUID, bid type). It supplies no complete side/run key. Resolve the selected revision first, then expand by dated registration, bid type and source version. [IESS bidding rules](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMS_June2024/Bidding_and_Dispatch.htm) require one eligible BDU ENERGY parent to yield exactly two children, one GEN and one LOAD. Require the registered single side on ordinary ENERGY DUIDs. Verify other products independently. Source normal/intervention status from a verified keyed run source or abstain. `ingest/compact_d.py:55–92` cannot establish these relationships.
3. In DuckDB, dictionary-code DUID, dates, direction and revision IDs. Materialize only effective rows with canonical (dispatch_end, DUID, BIDTYPE, direction, intervention/run, bid_settlement_day, bid_offer_timestamp, version_if_provided, price_revision_if_distinct, source_row). Retain normal runs only in scored data. Verify precision, timezone and mapping for settlement, trading, offer and dispatch stamps including intraday revisions. Derive period interval from exact timestamp or trading day 04:00 plus five minutes × one-based period ID. Retain original stamps. Use dispatch end for matching, start = end−5 min for aggregation. Handle prior trading day and following calendar morning.
4. Before the 3 June 2024 IESS transition use `COALESCE(NULLIF(TRIM(DIRECTION),''),'GEN')` on the legacy generation side only, preserving explicit directions. Check dated dispatch type, keep legacy load DUIDs out of generation and quarantine ambiguity. June and July join explicitly on direction across all available sides, including the June boundary. Verify the transition interval from versioned records, never infer after-midnight direction from file month alone. Apply §3.1a to each resolved side. Test pre-IESS legacy pairs, transitional DUIDs, June and July 2024 BDUs, multiple intraday price revisions, 04:00 NEM and adjacent partitions.
5. Enforce a unique index on (dispatch end, DUID, bid type, verified run, direction) after revision selection. Hash-partition referenced revisions by trading day and DUID. Semi-join daily prices on tracker-selected price identity, period records on selected bid identity **and dispatch end**, with direction and any required source version in both. Keep multiple revisions until disambiguated. Track consumed bitmap across both period files and adjacent boundary partitions. Fail on conflicting duplicate records, orphan required prices, unintended Cartesian multiplication, duplicate children, missing mandatory sides, conflicting revisions, unmatched effective keys or incompatible revision semantics. Ignore nonselected rebids with counts. Do not force the resulting multiple daily ladders through `compact_d._indexed_join`. Share the dated mapping, LF, native curve, coverage, quantization and rollup functions downstream of resolution. Extend daily and run keys by price revision ID where needed.
6. `stage_a_runner.parse_mmsdm_csv_stream:117–160` accumulates batches before concatenation. Replace this with bounded 16–24 MB decompressed chunks preserving multiline CSV state. Use `iter_resumable_http_bytes` (`ingest/http_stream.py:37–116`, including final digest computation, and the ZIP wrapper draining the central directory and trailer at `147–154`). Check the final digest against the expected archive identity only after exhaustion. Require contiguous 206 ranges, a stable strong validator across resumes, complete archive length, ZIP directory, member CRC, MMSDM footer and final digest. Without a strong validator disable range reuse and restart from byte zero. A rejected Range on proven unchanged content rolls back the chunk transaction. A changed or unprovable archive identity invalidates every staged descendant, including index, matched parts and dependent rollups. Restart only at a verified decompression boundary with verified prefix state or byte zero. Reconcile both period parts and adjacent partitions before idempotent commit. Record coverage, retries, hashes, DUID exceptions and spill peaks before releasing owned temporary material. Never delete source mounts, freezes or previous evidence.

**Earlier regime.** [AEMO's 7 August 2023 change](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/operational-forecasting/solar-and-wind-energy-forecasting/updates-and-initiatives/enablement-of-bid-max-avail-for-semi-scheduled-generators) enabled semi-scheduled bid MaxAvail in dispatch. UIGF already existed. Isolate 1 July–6 August 2023 inclusive (37 days), verify the exact first effective dispatch interval and test both sides. Keep submitted MaxAvail, UIGF and deliverability distinct. The September 2023 regional-driver start blocks full July–August comparisons absent another eligible source.

### 3.7b Stage 3A — Resource proof across all stages

Set **three separate simultaneous hard caps**, each strictly **<5,000,000,000 bytes**, for physical workspace disk including reserve, aggregate process-tree RSS and aggregate process-tree committed memory. Count descendants and transient peaks, enforce hard limits and fail closed on unavailable telemetry. `config.py:14–16` and `contracts/manifest.py:34–84` need concurrent enforcement. A 2 GB DuckDB setting cannot bound process-tree memory.

Make `contracts/manifest.DiskGuard:34–83` fail closed on unreadable paths and add a single-writer reservation ledger covering DuckDB WAL, temp, partially written files, receipts, atomic replacement overlap and any external staging. Current snapshots are non-atomic and skip stat errors. Check actual free bytes too. Locked cap 5,000,000,000, reserve 450,000,000, inspected resting 75,778,286, leaving 4,474,221,714 pending at that instant. Recalculate before every allocation. Proposed streaming pilot limits are 1,200 MB index/WAL, 1,500 MB spill, 350 MB intermediates, 100 MB compact output and 100 MB control/receipts. Together with inspected resting and reserve this is 3,775.78 MB. Set DuckDB memory limit 2 GB, two threads, dedicated capped temp directory, bounded transactions and no expanded CSV. If current rest reaches 1,300 MB, shrink the plan or stop. Preflight **all** pending bytes under the same lock.

|Concurrent arithmetic in decimal bytes|Projected total|Headroom to ceiling|
|---|---:|---:|
|75,778,286 resting + 450 MB reserve + 3,250 MB streaming|3,775,778,286|1,224,221,714|
|Rest + reserve + largest ZIP (3,955,224,158) + 400 MB other writes|4,881,002,444|118,997,556|
|Previous ZIP case + 13 × 5 MB compact outputs|4,946,002,444|53,997,556|
|Base ZIP case with 400 MB other writes + 120 MB retained Stage 0 material, excluding the 65 MB above|**5,001,002,444**|**−1,002,444**|

**ZIP fallback disabled by default.** The largest ZIP at the inspected rest plus reserve leaves a gap of 518,997,556 bytes to the ceiling. All other writes and retained work must total strictly less than that gap. Never stage both parts. No fallback authorization until a full worst-month July 2024 pilot proves the proposed mode's measured physical disk, RSS, committed memory and crash/resume compliance. Include all retained Stage 0–2 artifacts, sidecars, receipts, external staging, WAL, spill, temporary files and atomic replacement. Kill and resume at each critical boundary. Require identical outputs with no orphan allocation, double reservation or peak breach. Compare actual bytes against inventory, require externally trusted digest where available and record first-seen digest otherwise. Release temporary pilot material only after validation. Require 8,928 July native positions, 8,640 June positions or explicitly adjudicated source gaps, complete five-region accounting, no ambiguous effective rows, ≤0.25 MW quantization, exact packed rollups, source/output digests, monthly compact target <5 MB excluding separately declared sidecars, deterministic restart. Run transition fixtures and compare tracked versus compact extraction on a common verified sample if available.

### 3.7c Stage 3B — Expand historical evaluation

Add 12 remaining months after July, checking June first. Build a separate 36-month roster with valid-from **and** valid-to and historical owner versions. `contracts/roster.py:128–150` currently tags overlap by end alone. `data/processed/regional_30min.parquet` starts 2023-09-01 00:30, so July–August 2023 lack this feature source. Verify or acquire only required regional data, mark UIGF convention boundaries, or limit those months to supported offer diagnostics. Do not fill with future means. `validation/folds.rolling_folds(stage_b=True):31–52` already enumerates calendar 2025Q1–2026Q2 (FY25Q3–FY26Q4). Parameterize `campaign.variance/run_folds`, `pipeline.MONTHS`, `promotion.choose/promote` and report counts by protocol. FY26Q1 is included in the enumeration subject to eligibility. Distinguish extra training on the same original three quarters from the change in quarter mix.

**Preflight before fitting.** At T−90 the strict minimum is `180 + 60 + 45 + 30 + 3(90) = 585 days` before release delays, gaps and further label embargoes. The three inspected Stage A origins have roughly 336 / 428 / 518 preceding days. The three additional historical origins under Stage B have roughly 460 / 550 / 641, the last falling to about 579 if July–August 2023 lack regional drivers. Enumerating 24 mode/lead folds does not guarantee 24 trained or qualified folds.

Publish a matrix keyed by quarter, lead, mode, component, route and region. Count eligible dates, missing products, embargo losses, positive and negative days, usable MW and fallback rows. Give separate totals for enumerated, runnable baseline, qualified learned, calibrated, alert-qualified and receipt-qualified folds. Freeze decisions and defaults before opening outcomes. Use prespecified simple baselines, uncalibrated labels or abstention for unsupported components. Never borrow another outer quarter. The 31 legacy events split 13 / 0 / 0 / 11 / 7 in NSW/QLD/VIC/SA/TAS. No individual region reaches 20 positives on this scored sample.

Separate the three previously inspected FY26Q2–Q4 quarters from FY25Q3, FY25Q4 and FY26Q1. Disclose prior diagnostic use of FY26Q1. Compare history lengths on identical original test rows, then publish additional-quarter and pooled results separately. Do not label the six as untouched.

Optional Stage C means 21 historical stress months, independent of forecast Mode C. Only after Stage B, justify by sparse high-price, outage or weather strata with a predeclared diagnostic. Validate one-part and split-period layouts, dated market rules, fuel/LGC availability and structural breaks. Fit a separately weighted stress challenger on eligible earlier history. Preserve the same evaluation windows and ordinary-season gates. Do not pool incomparable labels, or count extra training years as new test quarters.

### 3.7d Stage 3C — Prospective evaluation using receipts collected from 0A

**Cause.** `pipeline.build_blocks:111–130` strips publication and retrieval columns, `contracts/local_mounts.load_daily_lgc_series:75–92` maps closes to quarter ends and uses forward and backward fill, and `campaign.scenario:60–71,111–113` retains numeric drivers alone. End-of-period is not publication. Censoring the unfinished coal month and interpolated VRE labels in `eligible` does not resolve late releases. `audit_leakage:21–71` identifies gas/coal/FX as fuel and LGC by prefix. Phase 4 records exactly `fuel missing issue or publication time`, `missing fuel_received_at`, `lgc missing issue or publication time`, `missing lgc_received_at`. `evaluate:508–512` disables raising. `promotion.py:271–279` records failure without blocking research routes. A chronology pass is necessary and insufficient. `assumptions.resolve:116–128` permits equality at origin and skips missing fields, while the leakage audit requires strict precedence and rejects receipt before issue. Align the new contract to the stricter rule.

* Implement `ingest/receipts.py collect --as-of-clock system` as a small daily idempotent pull after releases, with pre-cutoff catch-up where required. Use authenticated permitted feeds or timestamped inbound files. Do not fabricate ASX/OTC histories. Store immutable raw bytes or an auditable licensed content reference plus SHA-256, exact URL/source, product, instrument, region/hub, currency, unit, delivery start/end, contract period, bid/ask/settlement or observation kind, run/vintage, revision, issue, publication, actual receipt UTC, ingestion time, timezone, source age, retrieval status, parser hash and payload path. Distinguish reference scenarios from issued quotes. Capture errors and no-change checks. First receipt never moves backwards. Revisions append, never mutate. Hash-chain the receipt log and verify bytes before parsing. Do not persist credentials. Reserve daily bytes, deduplicate by hash and retain coverage manifests.
* Include ASX regional electricity forwards and OTC marks as separately tested signals, regional gas/transport, coal USD/t, FX USD per AUD, LGC AUD/certificate with declared conversion, MT PASA DUID availability, NOS booking snapshots, weather outlook, hydro, dated MLF, fleet, filings and all consumed training-label vintages. Define product-specific freshness and delivery coverage before collecting. Exact contract tenor first, otherwise documented origin-known calendar weights, no blending future settlements or backfilling before first release. `contracts/vintages.py` assembles a coherent run per source/product across all regions and intervals, with a single as-of snapshot ID for the join. Distinct markets can have distinct issue clocks. Pin required products from the actual feature contract including NOS/weather, beyond `leakage_audit.PRODUCTS:9`.
* Require issue/publication evidence, all applicable issue/publication times ≤ receipt < origin, available_at < origin, digest, permitted use, coherent vintage and eligible delivery. Preserve original UTC and NEM times. Missing, stale, mixed, manual or late essential inputs downgrade the whole affected row to research with reason. No hidden fallback in verified mode. Normalize audit fields per product, never falsely use one receipt for every fuel. Save the resolved snapshot, route, seed, code and immutable predictions **before** opening outcomes. Hash, timestamp and later verify outcomes independently. Audit availability of bid data used to fit the model as well.
* `layer1/calendar.origins:19–23` puts 2027Q1 T−90 at **2026-10-03 00:00** and T−1 at **2026-12-31 00:00** NEM. As of this audit T−90 has passed. Without pre-existing independent receipts and a sealed forecast it cannot be recovered. T−1 can qualify only if all gates and sealing finish in time. Next quarterly T−90 is 2027-01-01 00:00 NEM for April 1. Report eligible origins, late products, matched baselines and actual post-delivery skill separately. Receipt infrastructure alone earns no skill designation.

Require an independent review of actual receipt logs, pre-origin snapshot hashes, sealed predictions, independently acquired realised outcomes, all exclusions and promotion gates. Record named sign-off and remaining limitations. No automatic promotion.

### 3.8 Additional failure modes to close before comparison

* `campaign.evaluate:513–536` verifies uniqueness but not completeness. Missing entity-block cells remain zeros. `actual:353–369` accepts a shape without checking exact slot identities. `scorecard._panel:52–80` enforces path membership but `scorecard:118–139` checks counts rather than the exact expected slot set. Materialize the expected dated grid first, distinguish unregistered, zero and missing, and enforce equality for each candidate. APC/suspension flags calculated in `campaign.run_folds:601–612` enter `summarize` but not the feature audit. Publish the true flagged-day denominator for every metric.
* `campaign.fit_c1:180–200` hashes layer2 code and two files, omitting eligibility code and protocol. `run_folds:613–636` omits the direct coal prior and pipeline/config code. `pipeline.phase4:326–350` keys variance by block hash alone. `stage_a_runner:182–188` checks output digests without full declared dependency checks. Include feature schema, training mask, source manifests and verified file hashes, calendar/roster, code, prior publication dates, selected products, package versions, sampling plan and scorer in a dependency DAG. Separate report-only cache keys. Content-address each committed output and reject unverified joblib loads.
* `promotion.fit_bundle:142–162` fits against END, and `engine.Draws:145–164` can select weather or a roster later than an arbitrary requested origin. Require explicit origin and bundle training cutoff, vintage and source maxima on every v2 forecast. `engine._sources:91–108,restore:734–745` hashes source bytes, so seek the original runtime and preserve pinned data. `stage_a_verification.json` records 86 focused and 545 full tests passed with 12 warnings. Local `.pytest_cache` names `test_offline_workbook`. The workbook's current hash starts `5e39c958`, expected `b3fd1a04`. Converting its 209 CRLFs to LF **in memory** reproduces the full expected digest. The master source hashes for `configs/bidstack/corporate_ledger.csv` and `v2_4_locked.json` also match after LF restoration. For new outputs specify byte-stable checkout attributes and deterministic UTF-8 LF generation for signed text, test fresh checkout and enforce original byte hashes. Do not normalize untrusted inputs at verification or rewrite expected hashes.

## 4. Experimental protocol, evaluation scorecard and rollback rules

### 4.1 Freeze the comparison before scoring

1. Create immutable `protocol.json`, `dependencies.json`, `path_plan`, `fold_manifest`, `scorecard`, `gates` and `decisions.tsv` per campaign. Include baseline digest, estimand (offer, legacy screen, balanced screen or sustained), target definitions, expected row keys, exclusions, seeds, hyperparameter grid, primary loss and tester version. Use fixed UTC+10, interval ends externally and documented starts internally. Verify data through each exclusive cutoff. No use of Q3 2026 for training, tuning, selection or repeat confirmation.
2. For each outer start and lead, train on eligible history only. Within that history generate expanding-window OOF predictions with the same lead embargo. Use earliest history for training, then chronological inner selection, then a later calibration segment, then alert-threshold tuning, ending before the outer origin. Require at least 180 initial eligible training days and consecutive 60/45/30 eligible days for selection/calibration/alerts, separated by lead-aware prediction cutoffs. Use previously issued or correctly emulated OOF series. For strict sequential freeze of decisions, embargo each decision until all contributing labels have arrived before the next issue. If support is insufficient, use prespecified simple defaults and mark that learned component unvalidated. Never consume an outer outcome to fill a fold. Recompute every seasonal table, threshold, donor index, weather transfer, loss factor, quantile adjustment and route inside cutoffs.
3. Pair controls by exact origin, history policy, path/day IDs, eligible scenario drivers, region, expected masks and price grid. Change one factor per edge in the experiment table. Fix exogenous random draws across models. When a law changes, share random uniforms and record the resulting donor differences. Keep batch and path-order invariance. Use common support for primary comparisons and report full-population coverage and exclusions. For MT PASA include matched-only days, a fallback-only control on those same days and an all-day deployable fallback run.
4. Maintain P0, P0 capacity-scaled, seasonal B1, six original B2 combinations and C1, plus matched official vintages where target-equivalent. Never score an AEMO demand forecast as an offer forecast. Freeze the legacy route and compare each challenger against both B1 and the incumbent on identical rows. Compare B2_hybrid directly with C1 even where B1 wins. Keep model selection, calibration qualification and verified operational status separate.

|Experiment|Required paired comparisons|Primary falsification|
|---|---|---|
|0A–0C|Frozen replay → paired target migration → shared path execution|Hash, lineage, missing slots and supply discrepancies|
|1A|Identity and isolated bid swaps, then seven steps in §3.1d|Tight counts, recall, false alarms and signed Q300 by fuel. Actual swaps are forbidden candidates.|
|1B|Parent, structural fuel, TAS water, learned and hurdle additions|Reject incremental loss or lookahead even if full C1 beats B1|
|1C|Shared tiered → synchronized VRE → VRE-only router → coal-only B3 → optional broader control or blend|Solar, peg, individual knots, 15:00 HH and evening losses|
|1D|Same donors and VRE → proxy, hard bins, exact factors, economic mask and dated exposure|Matched crossings and full-route utility. Reject a gain driven by exclusion.|
|2A|Original MW → dated scaling → PASA → weather → tail → NOS|B1 matched MSE, driver accuracy and network risk separately|
|2B|5/50/200/400 and full support → coherent days → OOF blocks → spread → marginal check|Raw CRPS, coverage, width, interval score and event reliability on fixed scenario levels|
|2C–2D|Duration → reserve → SOC → unit solver → individual dated levers|Response direction, conservation, qualified events and independent speed|
|3A–3C|Tracked pilot → longer training on original three → three additional quarters → stress sensitivity → sealed future evaluation|Separate history, composition, robustness and prospective performance|

The arrows describe order. Use the previous accepted control plus a direct legacy comparison. Keep rejected variants out of the next control. Verify interactions in a final combined run only after reporting individual effects.

**Decision procedure.** Freeze one primary challenger and exact eligible incumbent artifact per region, lead, route and target basis before any score inspection. Primary comparison is paired Mode B ΔL versus that incumbent, with B1 as required co-control. If absent, predeclare B1 as incumbent where eligible or abstain. The confirmatory family comprises all declared region × lead × route superiority tests on a target basis. Apply Holm correction at one-sided 5% to paired quarter sign tests, counting ties as non-wins. Report adjusted results even if power is inadequate. Require the effect and control gates below as well. Three-quarter bootstrap bounds largely reflect the worst quarter and are descriptive. Discovery, reused and diagnostic quarters cannot establish independent confirmation. Freeze a fresh confirmation window before release.

Require 100% accounting of expected population, including explicit unsupported and fallback rows, and identical keys on the paired intersection. A matched-only gain licenses only that stratum. Full-route claims require predictions or predeclared fallback on every eligible active key and passing all-population gates. Report both row and MW coverage. Proposed minimums for stratum claims are 30 distinct days per temperature tail, 20 positive and 20 negative days per event assessment, and 30 distinct calibration days per marginal family. Publish denominators even on failure. Back off knot to fixed knot family then region/lead for intervals, use declared pooled event groups or raw unqualified probabilities for sparse events, and withhold unsupported tail claims. Log point, distribution, event-risk and operational eligibility independently. No downstream eligibility bypasses a required upstream gate.

### 4.2 Metrics and proposed pass/fail gates

* **Weighting.** Compute within path and simultaneous interval, sum entities first, take ensemble medians then absolute error. Report equal-weight region-quarter means as in `promotion.py:20–51,91–108`, plus row-weighted sensitivities. Publish counts, signed bias, MAE, RMSE, normalized error, tight-weighted MAE (2× where observed margin <1,000 MW), skill `1−loss_candidate/loss_control`, and support by entity, fuel, region, quarter, lead, season, day type, temperature tail and slot. Include B4 16:00–21:00 at 0/100/300, tightest actual HH from 15:00–21:00, B3 09:00–16:00 at −50/−15/0, peg MW, overnight 75, 50/75/100 thermal and all ten hourly knots versus flat lift. Use exact signed limits and flag-free sensitivity.
* **Point promotion.** Preserve strict >1% reduction of L, paired 95% upper difference <0, solar and CRPS degradation ≤2% per region and lead. Add an independent ≤2% peg degradation gate against B1 and incumbent, plus no >2% degradation on evening or tightest individually. Reject a zero-denominator comparison unless absolute loss is also zero. `validation/scorecard.paired_quarter_bootstrap:20–49` uses 2,000 seed-0 whole-quarter resamples. Reproduce that, show individual quarter differences, leave-one-quarter-out stability and exact resampling of three quarters as a sensitivity. With three independent quarters even a unanimous sign test has one-sided p=1/8. With six, report multiplicity-adjusted evidence for predeclared comparisons and effect sizes. No discovery claims from scanning many routes. Reserve subsequent untouched quarters for confirmation.
* **Distribution.** Score `CRPS = mean|X−y| − ½ mean|X−X'|` on the empirical ensemble (`scorecard.py:10–17`), P10/P50/P90 exceedance with tie-aware intervals, rank histograms, pinball, width and `IS80=(u−l)+10(l−y)₊+10(y−u)₊`. Raw Mode B 80% coverage must be 72–88% per promoted region/lead and pooled, with separate evening, solar and knot-family checks. Report bands for zero-inflated/offline rows separately. Require CRPS ≤1.02× incumbent and B1, interval score no worse than calibrated seasonal benchmark, and width ≤1.10× that **calibrated** benchmark on identical rows. Do not constrain to the severely underdispersed five-path width. Reject trivial [0,nameplate] bands, median degradation >2%, or marginal-only success. For 200 vs 400 paths require aggregate coverage change ≤2 percentage points and expected tight days change ≤1 day on fixed pilot cells, otherwise increase within approved budget or mark unstable.
* **Event gate.** Compare against frozen actual legacy screen first, then against an independently reconciled realised historical screen on the exact same supported rows. Target signed bias within ±1 day averaged over region-quarters at each lead in A and B, mean absolute cell bias ≤3 days and each region's mean bias within ±3. Report observed/expected, Brier, reliability, PR curve, hits, misses, false alerts per quarter, precision, recall, longest spell, deficit magnitude and expected count interval coverage. Compare threshold 0.5 and a threshold fixed on inner tuning data. Require no Brier or false-alert deterioration and no precision/recall loss versus incumbent at matched operating point. For zero-event cells report undefined recall, false-positive rate and counts. Require ≥20 positive days for a stand-alone learned threshold, otherwise pool predeclared groups or abstain. Count cancellation alone never passes. Risk eligibility remains withheld if the required historical reference is missing.
* **Layer 1.** Proposed minimum 5% B1 B block MSE reduction at each lead on identical three-quarter support with A held fixed, and no deterioration of MSE or evening MAE in the expanded confirmation set. On the legacy reference scale at T−90 this means ≤1,330,626.89 MW². Recompute the relative gate independently on corrected targets. Keep Mode A inputs byte-identical. Require no deterioration versus matched incumbent in availability MW MAE, weather demand and CF errors, tail pinball and network sign failures for the affected drivers. Check joint dependencies separately. Cancelling driver errors cannot earn promotion. Do not demand that a risk-only fix move offer MAE.
* **Release discipline.** Label the three reused quarters exploratory. The six include previously inspected quarters and cannot serve as six untouched confirmations. Archive results remain research-only irrespective of numerical passes. Mode C additionally needs 100% receipt, snapshot, model, release and scoring integrity for every eligible row. No auto-promotion, deployment or live-service claim.

**Stop and rollback.** Any hash drift, unsupported vintage, duplicated target, missing active key, lookahead, bad LF, crossed inherited bound, solver failure, unmatched effective bid, unexplained nonadditivity or guard breach stops that stage before publication. Quarantine the failed candidate, keep its ledger and prior checkpoint, rerun only after correcting and rehashing the affected descendants. A valid negative result is retained as such. Revert the routing pointer to the last eligible baseline or report no qualified model. Never overwrite the frozen bundle, change a target post hoc, rerun the sandbox for selection, or relax a threshold to accept a candidate.

## 5. Automated test plan and verification matrix

Proposed additions under `tests/bidstack/` use tiny deterministic fixtures by default. Separate mounted-data replay and machine-specific performance runs. No test may acquire data or rewrite Stage A in ordinary CI.

|Test module or case|Fixtures and required assertions|
|---|---|
|`test_bdu_targets.py`|Assert §3.1a equations including QPSFB2 crossing, equal factors, genuinely absent secondary, corrupt factor rejection, dated side switch, positive-price charging and joint convexity. Compare identical v1/v2 native keys, separate parser hashes and downstream invalidation.|
|`test_fleet_history.py`|Run all seven §3.1a registry tests including CAPBES1, Yabulu, zero KIDSPHES offers, absent ERB02 and new TAS classes.|
|`test_forecast_replay_parity.py`|Reproduce §3.1c failures on the legacy probe, then require zero nonfinite values and exact shared unrounded reductions at every level and grid. Test each one-slot segment, changing CF and caps, clipping, dynamic B2/C1, battery perturbation and post-transform invariants.|
|`test_origin_lineage.py`|Reject future Eraring prior, unknown effective date, missing lineage and circular prices. Mutate outer outcomes, future categories, availability, weather fits, rosters and NOS labels. Earlier predictions stay byte-identical. Exercise 22-day abstention and Q3 spillover exclusion in every loader, fit and calibrator.|
|`test_frozen_namespace.py`|Attempt write, refresh, missing-cache rebuild and promotion via both guarded entry points and aliases. Fail closed with unchanged v1 tree. Verify both explained line endings and unresolved dense source drift.|
|`test_margin_audit.py`|Identity gives zero bias. Observed versus B1 counts 31/222, actual blocks 57, three-fuel swap 33. Simultaneous regional sums, signed exchanges, positive lower/negative upper, loss refund, greedy vs LP disagreements, all-zero ties, ±1e−7 boundary, no duplicate VRE/rooftop/storage or lost load.|
|`test_grid_and_score_parity.py`|One missing entity, repeated slot, wrong timezone, 04:00 boundary, 15:00 split, DST/local holiday, APC and suspension. Compare tensor and tabular scores to 1e−6. Distinguish partial 5/6 and 11/12 legacy from strict field-valid complete and 95% block checks. Preserve all 14 known gaps.|
|`test_dated_ladders.py`|Unsorted and equal prices, >MaxAvail bands, idle donor, open tail, exact knot equality, midnight LF split, gap, multiple DUIDs, two price revisions and controller change. Stable tie order, noncrossing economic shifts, fixed floor/cap, β applied once, no-shock equality within quantization and full fallback accounting. Test both sides of signed int16 overflow near 16.38 GW and the actual unsigned 32,767.5 MW packed limit (`config.py:52–55`). Upcast before summing, reject overflow without wrap. Two-way anti-joins and `rtol=0` for reconstruction.|
|`test_hybrid_routes.py`|52 historical station names, 53 controller entities, 25 residual pools, nine VRE. Censored R with valid frac must fall back, never convert missing peg to zero. Test LGC 0/10/25 and σ=0. Shared donor invariant across regions and batches, no exact residual fabrication, B3 and B4 independence, logged support and rolling/forward equality on identical inputs.|
|`test_bid_innovations.py`|Reject in-sample, late labels, wrong lead, mismatched availability, duplicate/incomplete blocks and mixed regimes. Preserve correlated three-day vectors, structural zeros, finite normalized weights and λ=0 identity. No A error added twice to B. Compare reference CRPS on ties and one draw.|
|`test_calibration.py`|Known finite-sample ranks, scale floor, sparse fallback, block bootstrap, constant/offline rows, monotone bands, no calibration overlap. Deliberately too-wide, narrow and biased ensembles must fail the appropriate gates. Test MC convergence and no promotion from corrected intervals alone.|
|`test_scenario_v2.py`|Legacy pack, unknown/duplicate keys across CLI/server, 21 ER01 days only, overlaps, recovery, simultaneous regional hubs, FX conversion, unchanged B1 diagnostics, conditional corporate ownership, new unit ramp, seventh edge disabled/enabled/reversed and scenario pair reproducibility.|
|`test_storage_classes.py`|1/2/4h batteries at equal power with different exhaustion, SOC carry over midnight, reserve-only constraint, charge recovery, no simultaneous charge/discharge, class rollup, no future-path maxima. Scalar HiGHS vs batch on seeded cases including forced-flow fallback. Energy and nodal error ≤1e−6 and nonnegative bounded SOC.|
|`test_layer1_asof.py`|No T−90 MT PASA support locally, nine-day T−1 union versus 5/6/5 coherent days, zero strict. Late revision, duplicate DUID, unknown state, no target day, partial vintage. Future weather mutation leaves earlier transfers unchanged. NOS absent vs inactive, forced signs, complete paired bounds, disallow final reference snapshots.|
|`test_tracked_full.py`|Mock MMSDM versions, legacy null direction, 37-day pre-enablement regime, first effective interval, June cutover, July BDU parent with exactly two sides, reject duplicate, missing or Cartesian children, verified run bridge, separate volume and price revisions, split ZIP parts, multiline text, prior-day offer, corrupt footer/CRC, missing or changed validator, descendant invalidation, duplicate tracker, 206 mismatch and restart. Exact matched counts, digest, calendar continuity and idempotent finish.|
|`test_disk_and_receipts.py`|Byte cap ±1, WAL/spill/rename overlap, concurrent reservation, free-space shortfall and crash resume. Reject receipt before issue, equality at origin, stale quote, same-day RRP, invalid SHA, mixed run, missing required product, hidden manual override or changed sealed forecast.|
|`test_protocol_v25.py`|16 preserved v1 folds, 24 enumerated Stage B folds with no FY27Q1, exact train cutoffs, invalidation when only code, priors or masks change. No holdout read during selection. Correct region-lead bootstrap, CRPS, LGC and event vetoes, missing cells and rollback.|
|`test_end_to_end_integration.py` plus explorer tests|Pinned v1 byte replay only with recovered sources, otherwise explicit unavailable status, fresh per-file byte checkout, v2 hashed replay and changed-input rejection. Assert paths and aggregate risk agree, 32 Shapley subsets reconcile below 1e−6 MW/days, unchanged pillars zero. Live and offline exports conserve totals. Check self-contained HTML, anchors, hashes, run-ID 409, stale links and layouts at 390/1440 px.|
|`test_estimator_ablation.py`|Reproduce seven diagnostic rows, full C1 component deltas, both evening windows and tied extrema. Reject recall loss, unsupported participation, donor concentration omissions and any failed individual negative knot.|
|`test_distribution_controls.py`|Enumerate all 35 donors, exercise 5/50/200/400 convergence with poor coverage, locked and free sample zeros, no free mass, entry, offered fraction and exact tail conservation. Reject future calibration caps.|
|`test_storage_network_reference.py`|Reproduce both §3.5a counterexamples including parallel losses. Prohibit discretionary circulation and simultaneous unit C/D. Preserve forced signs, class concurrency, charge backoff, product duration, entry/exit and path-order independence. Compare deterministic regional deficits.|
|`test_resource_pilot.py`|Check all three caps below, at and above the limit. Include subprocess spikes, retained work, fault injection, WAL, external staging and July restart evidence. Reject an unproven ZIP path.|
|Explorer acceptance|Exercise all ten §3.5b rows, blank fields, raw duplicate keys, stale POST manifests, weighted shares, dynamic edges and identical downloaded hashes across clients.|

### 5.1 Compute and memory feasibility

`validation/campaign.py:97–113, 513–545` and `layer3/shapley.py:16–22, 58–100` expose the scale. At 200 paths × 92 days × 77 entities the 13-column block tensor alone takes 736.7 MB, the regional tensor 370.9 MB and simultaneous entity dense lifts 4.896 GB before DataFrames, model matrices, weather paths, copies or solver state. Stream by path batch and date chunk, preserving chronology, paired randomness, exact CRPS reductions and global quantiles. Shrink batches under measured §3.7b limits or stop.

A single B1 fold took about 102 s for preparation and 35-member construction with about 964 MB peak RSS. After precomputation 200 paths took 3.1 s and 400 took 8.2 s. This gives no throughput guarantee for C1, B2 matching, OOF errors, 24-fold training or storage dispatch. Full sustained Shapley at 32 subsets × 200 paths × 90 days × 48 HH means **27,648,000 dispatch time steps**. The published three-group stress had only eight distinct semantic configurations among 32 masks.

Measure cold, warm, peak process-tree RSS and committed memory per trained route, solver, sustained policy and exact full-coalition workload with all five groups varying. Use common randomness and dependency-keyed resolved scenario caching. Whenever grouping changes update definitions, pack assembly, attribution, exports, tests and cache identities together. Verify every coalition and unchanged-group zero effects.

### 5.2 Timing and verification

`tests/bidstack/test_layer1_layer25.py:49–82, 352–355` has `test_speed` with one fast <0.5 s and batch LP <10 s assertion. `tests/bidstack/test_layer3_explorer.py:50–66, 113–134` has `test_exact_shapley_200_paths` with a single <15 s bound including sampling and 32 coalitions using the illustrative predictor. These are the two identified timing hazards. The checked-in verification records a pass and does not provide failure latencies for the reported flakes. The separate local workbook mismatch has a reproducible byte cause.

**Four distinct observations.** `stage_a_verification.json:2–10` records 545 historical passes. A current loaded-host reproduction (CPU up to 100%, four threads, prewarmed) gave `test_speed` fast margin **2.2171 s** against <0.5 s, batched LP **5.987 s** against <10 s, and `test_exact_shapley_200_paths` **37.065 s** against <15 s. There were zero fallbacks, maximum nodal error 2.23 × 10⁻¹¹ and Shapley efficiency errors 2.27 × 10⁻¹³ MW / 3.55 × 10⁻¹⁵ days. This cannot prove the original flake cause. Exact-byte replay fails the source check in §3.0. Numerical reduction of stored scores succeeds independently.

`layer1_layer25_manifest.json:2–24` records 306,000 intervals, fast 0.4035 s and batch LP 1.8817 s, zero direct fallback rows in that benchmark. Direct HiGHS on all rows took 233.48 s. The storage benchmark took 1.826 s with 3.41e−13 MWh maximum error. Do not mix these workloads. Retain deterministic correctness, workload counts, fallback rates and numerical checks in ordinary pytest. Move wall time to a marked, isolated benchmark on a named fixed host with recorded CPU, power mode, package versions, thread counts and seeds. Pin BLAS/Numba threads before import, prewarm JIT and caches on equivalent shapes, time seven identical full runs, report median, p90, dispersion and cold start separately. Preserve the original limits on the warm median on the reference host. Require two independent failing batches for a performance regression, classify high host contention as inconclusive and rerun on a quiet worker. Also flag >20% median drift against a same-host baseline. Never skip numerical tests.

**Pass 1 verification.** All 540 scored rows were joined to their source fold by quarter, lead, mode, model and region. Recomputing the six point fields, mean knot CRPS, mean knot coverage and event bias reproduced all 4,860 values within 4.55e−13. This verifies the reduction from stored folds to the CSV. The input substitutions above are separate, partial numerical replays. They do not validate new forecasts.

**Implementation verification order.** Run targeted unit tests, then `python -m pytest -q tests/bidstack`, then `python -m pytest -q` and the dedicated benchmark job. Run the new mounted replay in its own output namespace, verify fold/route/input/output digests, inspect the failure ledger, then perform offline workbook and browser QA if presentation changes. Record the exact environment, passed/failed/skipped tests, runtime, coverage, unresolved support and sign-off in the new campaign manifest. This pass specifies those checks. It did not run the model campaign, the full suite or visual QA.

## 6. Adversarial review audit log — gpt-6.3-astra (persistent)

**Verdict received — revise before approval.** These entries close specification gaps. Implementation, empirical validation, approval and deployment remain separate decisions. Section numbers identify the operative requirements. §2 replaces the former roadmap with 14 stages, and §5 defines future verification.

### 6.1 Findings

|Review ID|Resolution|Pass 1 correction or replacement|
|---|---|---|
|CRITICAL 1|§3.1a, §5|Reverse the erroneous BDU mapping and reconstruct Stage A on a separate basis.|
|CRITICAL 2|§3.1c, §5|Replace assumed equivalence with measured discrepancies and one finite execution path.|
|CRITICAL 3|§3.0, §3.1e, §3.7d, §5|Quarantine future priors, rebuild inner lineage and start collection at 0A.|
|CRITICAL 4|§3.7a, §5|Replace blanket fan-out rejection with verified parent and side cardinalities.|
|HIGH 1|§3.1d|Separate estimator distortion, behaviour drift and slot lift.|
|HIGH 2|§3.1d, §4.2|Expose final B3 hour, false-alarm minima and ties.|
|HIGH 3|§3.1e|Separate promotion failures from mean losses and admit structural-only C1.|
|HIGH 4|§3.4a|Isolate coal, donor concentration, projection and negative knots.|
|HIGH 5|§3.3|Replace draw-count sufficiency with full-support and convergence controls.|
|HIGH 6|§3.3|Replace smoothed normalization with locked free-simplex projection and exact bypass.|
|HIGH 7|§3.2|Replace one-order attribution with both orders, symmetric effects and calendar exclusion.|
|HIGH 8|§3.4b|Freeze LF basis, anchors, volume routing, hard bins and support checks.|
|HIGH 9|§3.5a|Add cycle and loss-only dispatch counterexamples and a constrained reference.|
|HIGH 10|§3.6|Identify physical mean envelopes and isolate directional tight targets.|
|HIGH 11|§3.1a, §3.5a|Replace ascending charge prefixes and relaxed concurrency with unit-level constraints.|
|HIGH 12|§3.1a, §3.6|Replace static identity assumptions with dated migration and cold starts.|
|HIGH 13|§3.7c, §4.1|Replace assumed fold qualification with history and event support arithmetic.|
|HIGH 14|§3.7b|Remove oversized resident allowance and disable unproven ZIP fallback.|
|HIGH 15|§5.1|Replace implicit throughput assumptions with measured batching and full coalition costs.|
|HIGH 16|§5.2|Separate loaded-host failures, numerical tests and controlled timing.|
|HIGH 17|§3.0, §3.8|Replace workbook-only diagnosis with source drift and four verification levels.|
|MEDIUM 1|§3.6|Separate coherent PASA releases from unions and bound Markov transitions.|
|MEDIUM 2|§3.7a|Separate pre-enablement MaxAvail regime from UIGF history.|
|MEDIUM 3|§3.6, §5|Require fold-local weather and NOS mutation invariance.|
|MEDIUM 4|§3.1b|Condition gross demand adjustment on verified component membership.|
|MEDIUM 5|§3.5b|Specify ten interface checks, server guards and guide edits.|
|MEDIUM 6|§3.7a|Require complete archive validation and transitive invalidation on identity changes.|
|MEDIUM 7|§4.1–4.2|Prespecify family, incumbent, support, component gates and rollback.|
|LOW 1|§1 table A–B|Scope ranges to B1/B2/C1 and disclose P0 coverage.|
|LOW 2|§1 table B, §3.3|Limit constant-input claim to scenario fuel, LGC and storage.|
|LOW 3|§3.1b|Replace timestamp-only completeness with field-valid observations.|
|LOW 4|§3.1b|Identify the rolling reducer separately from scorecard.|
|LOW 5|§3.4a|Identify the nested peg helper.|
|LOW 6|§3.4a|Use the 71.41 MW unrounded solar gap.|
|LOW 7|§3.4b|Cite the B2 fit method by class.|
|LOW 8|§3.0, §3.4b|Distinguish coal prior loader and CSV.|
|LOW 9|§3.7a|Name the resumable iterator and final digest check.|
|LOW 10|§5 dated ladders|Test signed and actual unsigned packing limits.|
|LOW 11|§5.2|Distinguish historical tests, loaded timings, byte drift and numerical replay.|

### 6.2 Prioritized checklist

|Item in review order|Operative sections|Requirement incorporated|
|---|---|---|
|P0.1|§2 0B, §3.1a|Correct directional LF and rebuild paired Stage A labels.|
|P0.2|§2 0C, §3.1c|Measure and gate shared finite 48-HH execution.|
|P0.3|§3.0, §3.1e, §3.7d|Quarantine priors, rebuild inner eligibility and decouple receipt capture.|
|P0.4|§3.7a, §5|Verify tracker children and IESS/MaxAvail/UIGF boundaries.|
|P0.5|§3.7b, §5|Apply simultaneous disk and memory caps and block ZIP fallback.|
|P0.6|§3.0, §5.2|Disclose dense source drift and separate replay levels.|
|P1.1|§3.1d|Compare medians, means, recency, hurdle states and the 15:00 boundary.|
|P1.2|§3.1e|Expose structural and residual deltas and standalone candidacy.|
|P1.3|§3.4a|Test B3 coal, concentration, knot protection and identical VRE treatment.|
|P1.4|§3.3|Enumerate the donor law, asymmetric misses and seeded convergence trials.|
|P1.5|§3.3|Preserve locks and exact identity on the free simplex.|
|P1.6|§3.2|Report both orders and permanently exclude Q3.|
|P1.7|§3.4b|Specify repricing, hard bins, anchors, active MW and exact support.|
|P1.8|§3.1a, §3.5a, §3.6|Cover fleet transitions, charging, FCAS, circulation and NOS aggregation.|
|P2.1|§3.6, §3.7c|Publish coherent PASA denominators and fold eligibility.|
|P2.2|§3.5b|Require editors, stale-reference rejection, exports and guide parity.|
|P2.3|§2, §4.1–4.2|Freeze multiplicity, support, abstention, component decisions and rollback.|
|P2.4|§5.1–5.2|Preserve numerical tests and measure trained, storage and full-coalition workloads.|
|P2.5|§1, §3.1b, §3.4a–b, §3.7a, §5, §6.1 LOW 1–11|Correct model ranges, citation precision, numerical boundaries and replay status.|
