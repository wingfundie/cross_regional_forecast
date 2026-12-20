# What sets the depth of the NEM evening bid stack?

Stage A research report · Australian National Electricity Market · First Quarter 2027 outlook

## Executive takeaways

- An Eraring unit outage accounts for 687.17 MW of a simulated 700.83 MW decline in New South Wales evening supply offered at or below A$300 per MWh. Warmer weather contributes more to the increase in tight days, adding 0.520 days against 0.325 from the outage.
- South Australian mean offer depth barely moves, from 2,290.19 to 2,290.14 MW. Expected tight days rise from 6.355 to 8.035 across 200 paired Summer paths. The timing of demand and available imports matters even when quarterly supply changes little.
- Across three complete test quarters, seasonal evening error at ninety days rises from 492.16 MW with realised conditions to 905.07 MW with archive proxies. The difference in paired squared losses accounts for 65.76% of archive loss.
- The seasonal model retains four of five regions at ninety days. The shared analogue achieves the lowest pooled evening error, 853.46 MW, but fails regional selection. Its nominal 80% interval covers only 32.4% of observations.
- The corrected offer archive matches 101,532,054 rows. Historical issue and receipt checks still fail for fuel and renewable certificates. Stage A supports conditional comparisons. Live forecast accuracy remains unverified.

## Part I · How an offer enters the regional stack

### From a station bid to a comparable price

A generator can offer most of its available output and still contribute little supply at the price a buyer wants to examine. At Colongra, average evening offers totalled 654.39 MW from August 2024 to June 2026. Only 39.75 MW sat at or below A$300 per MWh. At Darling Downs, 417.93 MW of 421.66 MW qualified. A capacity inventory would give a different ordering of these stations from a comparison of moderately priced supply.

The Australian Energy Market Operator (AEMO) runs the National Electricity Market Dispatch Engine (NEMDE) to maximise the value of trade subject to constraints. Energy offers enter alongside load bids, network equations, operating limits and requirements for frequency control. A low offer can remain undispatched when export capability binds. An expensive unit can be needed locally while a cheaper generator elsewhere still has room to increase output. The [dispatch and loss schedules](#part-vi-sources-and-governance) establish the institutional basis for the comparison.

Stage A measures cumulative offer depth. At each price it asks how many megawatts a unit offered up to that threshold, subject to its available capacity. Dispatch and eventual production are separate quantities. A change in depth can precede a change in generation, or pass without any change in generation if demand remains below the affected part of the stack.

A participant submits a band price at its connection point. To compare that price with a regional threshold, divide it by the applicable transmission loss factor multiplied by the distribution loss factor. A missing distribution factor defaults to unity. For the charging side of a bidirectional unit, the secondary transmission factor takes precedence when available. The calculation uses the registration effective at the interval start.

This conversion matters on either side of zero. Dividing by a factor below unity raises a positive price and makes a negative price more negative. A band can therefore cross a reporting threshold without any change in the submitted price. Supply remains on a sent-out MW basis. Applying the price adjustment again to volume would change the physical balance.

The preliminary reconciliation covered 52,992 region-intervals in New South Wales and Queensland. The maximum absolute difference against regional dispatch demand was 0.0143 MW after accounting for scheduled and semi-scheduled generation, dispatchable load and interchange. That check establishes consistency with the dispatch accounts. Independent operational demand was unavailable in the local validation files.

### Why matching the submission time loses offers

The compact archive retains the energy offer effective for each five-minute dispatch interval. Daily records contain band prices. Interval records contain quantities and can carry a later rebid timestamp. A participant can move MW between existing bands without replacing the daily price ladder. Requiring the timestamps to match selectively removes observations precisely where quantities have changed.

In the two-region engineering sample, that requirement would discard 46.3578% of July 2026 rows, 45.6604% in August and 50.2886% in September. These rates describe the sample used to test the join. Extrapolating them to every region and month would assume a common pattern of rebidding across the fleet.

The corrected procedure joins on dispatch unit, trading date, bid type and direction. It requires a unique daily price ladder for each combination, isolates ambiguous ladders and retains both timestamps for audit. All 23 historical months achieved a 100% match on the available rows. Keeping direction in the key also separates charging from generation when both belong to one registration.

A complete join cannot restore missing source intervals. The archive records 14 gaps, including nine in September 2024. Market time remains fixed at UTC+10. The calculation assigns an interval to the block containing its start and recombines adjacent trading months before testing coverage. An hour requires at least eleven of twelve observations, an evening half-hour five of six, and a block 95% coverage. The evening block has 699 valid dates. The solar trough has 698, including flagged partial days.

This choice of archive defines the forecast target. The final effective ladder incorporates the outcome of revisions. It cannot reconstruct the sequence of information that caused a participant to rebid, or the offer visible to another participant earlier in the day. At a quarterly horizon the question is how supply is likely to be distributed across price levels under stated conditions. Predicting the timing of individual intraday revisions would require a different history and evaluation.

### Preserving the steps in the curve

For each unit, sum the quantities in bands whose adjusted prices are at or below the threshold and cap the result at that unit's availability. Apply the cap before adding stations. Otherwise spare capacity at one unit can conceal an infeasible offer at another. The same calculation over all bands gives total offered MW, including volume above the highest reporting price.

The ten fixed regional reference node prices are −100, −50, −15, 0, 50, 75, 100, 150, 300 and 1,000 Australian dollars per MWh. The overnight Queensland coal comparison motivated the separate A$75 observation. Interpolating between A$50 and A$100 implicitly spreads each intervening block evenly across the price range. A concentrated offer just above the midpoint can leave the true depth unchanged until that price is reached. Direct measurement removes that interpolation assumption.

Wind and solar require a second price reference. A large-scale generation certificate (LGC) can offset a negative energy price for eligible generation. The value retained by a generator depends on its contracts. Stage A therefore measures the volume around the negative of the prevailing certificate value separately, while retaining the fixed prices for comparison through time. Part II examines how this distinction changes the reading of renewable offers.

### Fleet coverage and reconciliation

The named fleet covers black coal, brown coal, hydro and gas stations belonging to AGL, Alinta, Snowy Hydro, EnergyAustralia and Origin, together with gas stations outside those portfolios. It comprises 52 stations, 110 unit registrations and 27,936 MW. The remaining 354 registrations contribute 56,185 MW across 25 regional pools. The inventory counts each registration active during the window once, including predecessors. The forward simulation uses the final dated cross-section.

![Regional registered capacity by portfolio, wind and solar, and remaining pools](figures/fig01_flagship_fleet_composition.png)

A station is a physical grouping. The party controlling an offer can change over time. Yabulu has separate controller identities in the history, which is why the analytical series can contain 53 flagship entities for 52 stations. At each price the station and pool quantities sum through 30 reporting buckets to five regions. The maximum difference after packing was zero MW.

The archive preserves changes to the original flagship ladders alongside smaller tables of hourly and evening half-hour depth. Regional sums use wider arithmetic than the stored half-megawatt increments. The complete local data footprint at export was 75,778,286 bytes, or 75.8 decimal MB, against a 5,000 MB ceiling. Reconstructing path detail from saved assumptions and random draws keeps repeated scenario analysis within that budget. The rolling repricing tests still use the compact price grid.

## Part II · What changed in observed offers

### Distinguishing volume from repricing

From the first to the second calendar quarter of 2026, Loy Yang A added evening depth while Eraring lost it. Both had a positive contribution from availability. The distinction turns on the fraction of capacity offered below the chosen price, which can change even when the physical fleet is unchanged.

Let A denote mean available MW and s the ratio of mean depth to mean availability for the same quarter and time block. Depth equals A × s. The volume contribution equals the change in A times the average of the two shares. The repricing contribution equals the change in s times the average of the two availability levels. Adding these terms recovers the exact change in depth because the interaction is divided equally between them.

If a unit enters or leaves with zero availability on one side, the observed share on the other side carries across the comparison. The entire movement then belongs to volume. Repricing here includes shifts in quantity between price bands and changes in the fraction offered. It cannot identify a contract position or establish why a participant changed an offer.

The following comparisons use 16:00 to 21:00 market time and a common A$100 per MWh ceiling. Positive values add depth. Components are calculated before rounding.

| Case and station or pool | Volume MW | Repricing MW | Change MW |
|---|---:|---:|---:|
| A · Bayswater | −181.10 | +178.58 | −2.52 |
| A · Loy Yang A | +170.40 | −8.54 | +161.86 |
| A · Yallourn comparator | +161.67 | −16.61 | +145.06 |
| B · Eraring | +89.15 | −126.94 | −37.79 |
| B · Darling Downs | +104.70 | −0.30 | +104.40 |
| B · Mortlake | −13.86 | +91.37 | +77.51 |
| C · Stanwell and Tarong | −223.58 | +278.09 | +54.52 |
| C · Kogan and Callide B | −63.60 | −8.62 | −72.22 |
| C · Gladstone | +87.41 | −119.12 | −31.71 |

### Case A · AGL across two coal regions

At Bayswater, a higher share below A$100 offset almost the entire fall attributable to availability. An observer looking only at the total could reasonably infer that very little had changed. The physical position was quite different. Maintaining depth required a substantially larger low-priced share of the remaining capacity.

In Victoria, the increase at Loy Yang A came largely from additional available MW. Yallourn, outside AGL, recorded a similar pattern. That comparison weakens an interpretation based solely on a change in AGL's portfolio policy. The company's disclosure of cost pressure as older Bayswater coal contracts expired provides context for a sensitivity test. Public offers cannot recover the extent or timing of its financial cover.

### Case B · Origin across coal and gas

Eraring's repricing contribution more than absorbed the gain from availability. At Darling Downs the increase was almost entirely physical, while Mortlake placed more volume below the threshold despite a small negative availability contribution. Aggregating those stations before decomposing the change would obscure which units could restore depth after an outage and which depended on a different offer distribution.

Origin's procurement disclosures describe coal supply and stock cover over a defined horizon. They leave the marginal cost of the next tonne uncertain. A change in an export benchmark therefore enters the scenario through station exposure assumptions. The observed Eraring movement alone cannot identify a pass-through coefficient. Pooled battery registrations also prevent a clean attribution of regional battery changes to a particular Origin project.

### Case C · Queensland's registered controllers

The Stanwell and Tarong grouping increased depth despite a negative volume contribution. Kogan and Callide B moved in the opposite direction, with both components negative. Gladstone adds another pattern, with improved availability outweighed by repricing. The result depends on respecting the registered bidding controller through time.

Common government ownership does not establish a common offer decision. The study separates the Stanwell and CS Energy groups, retains Gladstone separately and excludes the mixed Millmerran and Callide C pool from controller-specific comparisons. A planned return disclosed for a Callide unit is useful for constructing an outage scenario. It cannot establish the actual timing or price distribution of the returning MW.

### Case D · Tasmania's water inventory

Hydro generation draws down an inventory whose value depends on future inflows, future demand and access to the mainland. The same percentage full can imply different operating flexibility in Autumn and Spring. The weekly comparison subtracts the applicable monthly Prudent Storage Level from Hydro Tasmania's system storage percentage, using a consistent reservoir perimeter. Each offer observation takes the latest eligible weekly reading.

Across 101 weeks, the correlation between this storage surplus and depth at A$300 per MWh was 0.023. A simple linear relationship offers little explanatory power at this threshold. A change in the value of stored water could still move offers between lower bands without crossing A$300. Inflows and the ability to export through Basslink can also alter the value of preserving water at a given inventory.

The storage comparison and the renewable analysis below answer different questions from the station accounts. The available evidence gives a weekly association for hydro and a distribution of offered volume for renewables. It supplies no comparable pair of quarterly availability and repricing contributions for these cases.

### Case E · The moving certificate threshold

The Clean Energy Regulator series places the September 2023 close at A$51.75 per certificate. It fell to A$2.90 in March 2026 before recovering to A$7.00 in June. The offer history begins in August 2024. The earlier price gives context for the decline, while measured changes in bidding cover only the period in which the two series overlap.

For a certificate value L, the central band extends either side of −L by the smaller of A$5 and half of L, with an upper limit of zero. Offers at or below −A$100 per MWh form a separate deep negative group. The remaining groups comprise offers below the central band, offers above it through A$5, and higher positive offers. As L approaches zero the central window narrows. A fixed negative price can move from one category to another without a new bid.

![Quarterly certificate prices and the five categories of renewable offers](figures/fig02_lgc_collapse_and_vre_regimes.png)

| Share of offered volume | August 2024 to June 2025 | July 2025 to June 2026 |
|---|---:|---:|
| Deep negative | 46.30% | 40.81% |
| Below certificate band, excluding deep bids | 27.90% | 36.61% |
| Within certificate band | 17.70% | 15.25% |
| Near zero | 7.39% | 6.47% |
| Higher positive | 0.71% | 0.85% |

The nine active regional wind and solar pools receive weights proportional to offered MW and the number of contributing native intervals. The first period lacks July. Historical prices between quarterly observations are interpolated, and March and December 2024 use subsequent opening values. Such a series can describe past offers but would introduce future information if carried unchanged into an earlier forecast.

The central share continued to fall from 12.46% in January to March 2026 to 10.56% in April to June even as the certificate price recovered. The near-zero share rose from 5.15% to 11.24%. Changes in fleet composition, the moving classification boundary and actual repricing can all produce that combination. The compact history cannot estimate the precise dispersion of prices within the certificate band.

### Hourly flexibility and the persistence of errors

A station can retain its daily average while shifting low-priced volume into the evening. To measure stability, the study divides total depth at A$100 by total availability for each clock hour, compares matched August to June periods, then averages absolute hourly differences for each entity. The median change was 3.75 percentage points for black coal, 1.15 for brown coal, 2.77 for gas and 2.95 for hydro. Battery pools moved by 12.87 percentage points.

The distinction is material for a model that borrows last year's shape. A battery can move its offer across the day as the value of charging and discharging changes. Its pool can also acquire new units. The measured shift combines both effects. Even a stable hourly share for wind and solar says little about available MW when weather changes.

![Changes in hourly depth shares by technology and decay of evening residual correlation](figures/fig03_diurnal_flex_and_residual_decay.png)

A separate test asks how long a recent station deviation remains informative. Evening depth is compared with a trailing 91-day median. The median correlation of the resulting error with its lagged 28-day median was 0.315 at one day and −0.079 at ninety days. The estimates cover 48 entities, with 28,585 and 24,313 eligible pairs respectively. A slight negative long-lead estimate gives little basis for systematically reversing a recent move.

Frequency control ancillary services (FCAS) place a further claim on flexibility. Across 63,945 matched peak entity-hours, average Raise enablement was 122.25 MW per battery pool and 10.86 MW per hydro entity. The calculation takes the maximum concurrent Raise enablement for each unit before adding units, limiting double counting across services. The figures describe different portfolio scales. Subtracting those averages mechanically from every energy offer would ignore both actual enablement and the duration of the obligation.

## Part III · From regional conditions to a quarter of offers

### Layer 1 · Keeping a weather spell intact

Summer temperature, cooling demand, solar availability and wind output enter the same regional balance. Drawing them independently would change the frequency with which a hot afternoon gives way to an evening with little wind. Independent regional sampling could also make supply available for export on days when neighbouring systems would have faced the same pressure.

The weather archive contains 135,840 hour-ending observations from January 2011 through June 2026. This gives the simulation more than fifteen years of potential weather sequences while keeping the offer history confined to the modern market. The archive combines historical reanalysis and local observations across fifteen sites. Earlier electricity demand and renewable availability are modelled equivalents under a common fleet and trend basis. They are not observed bids from those years.

Ridge regressions translate weather and calendar conditions into regional demand and available wind and solar capacity factors. A capacity factor measures available MW per dated registered MW. The estimation check uses 16,056 training hours followed by 8,760 hours from July 2025 through June 2026. The final trace reconstruction refits the relationships and holds the time trend at June 2026. The following errors refer to the earlier held-out check.

| Region | Demand error MW | Demand R² | Wind error, fraction | Solar error, fraction |
|---|---:|---:|---:|---:|
| New South Wales | 363.05 | 0.896 | 0.1054 | 0.0329 |
| Queensland | 220.42 | 0.931 | 0.0752 | 0.0295 |
| Victoria | 280.95 | 0.886 | 0.0646 | 0.0431 |
| South Australia | 123.93 | 0.872 | 0.0671 | 0.0359 |
| Tasmania | 63.26 | 0.705 | 0.0987 | No registered capacity |

New South Wales has the largest absolute demand error and the largest wind availability error in this comparison. Tasmania has the smallest demand error in MW but the lowest proportion of variation explained. A comparison in MW alone favours smaller systems. The missing Tasmanian solar entry denotes an absent capacity denominator, which would make a zero error misleading.

The sampler draws consecutive spells of three to seven days, matching the starting weekday near the seasonal calendar date and minimising holiday and daylight-saving mismatches. Each spell carries the same historical dates across all five regions. The join between spells interrupts longer persistence, so the duration of a prolonged event deserves a separate sensitivity check.

A seasonal outlook can change the weight of whole paths. Starting from equal weights, the procedure minimises relative entropy subject to matching chosen seasonal means. For a path with moment vector x, its weight is proportional to exp(λ · x), where the common vector λ is chosen to match those means. Effective sample size is the reciprocal of the sum of squared normalised weights. The procedure rejects a target if matching it concentrates too much probability on too few paths.

An illustrative temperature test retained an effective 182.14 paths from 200 and 370.88 from 400, with zero holiday or daylight-saving mismatches. It verifies that the weighting procedure can accommodate those particular targets. The Summer comparison later in this report applies a prescribed temperature change to paired draws. It assigns no probability to that change and makes no claim to reproduce an issued seasonal outlook.

### Availability, network limits and demand

The calculation begins with a dated fleet. Commissioning assumptions can increase renewable capacity, while a planned outage can lower available MW at a station or unit. An eligible medium-term Projected Assessment of System Adequacy (PASA) run can inform that schedule when its issue and receipt records permit. The reference scenario instead uses indicative availability assumptions and a 4% unit forced-outage rate.

A Markov process gives an outage persistence across days. For a long-run unavailable fraction f and a daily repair probability r, a working unit fails with probability r × f divided by the available fraction. A failed unit returns with probability r. A separate station process can remove several units together. Heat then reduces available capacity on affected days. Paired cases retain the same random draws so a prescribed outage cannot inadvertently redraw the rest of the fleet.

The network calculation estimates paired forward and reverse bounds by month and time of day, with additional conditioning on the direction of active outage constraints where supported. Bounds must come from mutually feasible historical intervals. Sparse observations revert to the broader monthly group. A signed bound can require flow in a particular direction, even if the regional balance would favour the reverse.

AEMO's reported interconnector limits are outputs of a dispatch solution. They do not establish maximum secure physical transfer capability. A conditional check for June 2026 illustrates the scale of this distinction. With observed offers and realised renewable output, mean absolute flow error on the main Queensland to New South Wales link was 71.33 MW using reported limits and 188.49 MW using empirical envelopes. On the Victoria to New South Wales link the corresponding errors were 106.13 and 190.48 MW. The reported limits contain information from the same dispatch intervals being reconstructed.

Operational demand already reflects behind-the-meter generation and battery use. The scenario adjusts only the change from that embedded base. Inflexible scheduled load enters the requirement, while discretionary storage charging falls as the price rises from A$50 to A$100 per MWh. Counting all charging at A$300 would create an artificial requirement when the model assumes that charging would have stopped. Renewable supply must enter the balance once, either as eligible supply or as a deduction from demand.

### Layer 2a · Four explanations for a station curve

Each daily block has an availability ceiling A, an offered fraction o and eleven non-negative shares w that sum to unity. The MW in tranche k equal A × o × wₖ. Adding successive tranches produces cumulative depth at each price. The last tranche holds offers above A$1,000. The construction guarantees that moving up the price grid cannot reduce cumulative supply and that total offered MW cannot exceed availability.

**Persistence.** The simplest comparison takes the latest eligible offer from the same entity, block and day type. It carries forward the offered quantity subject to current capacity. A recent outage or unusual repricing can therefore persist into the forecast after its original cause has disappeared. This model supplies the comparison for skill.

**Availability-scaled seasonal model.** Estimate the offered fraction and tranche shares from historical medians for the same calendar quarter, block and weekday or weekend category, beginning with the preceding year. Where observations are sparse, widen the history and borrow from the regional fuel group. Apply the resulting distribution to scenario availability. This permits physical capacity to change without assuming that every price share changes with it.

**Joint-fleet analogue.** Compare delivery conditions with past days after standardising each available feature using training history. Keep region and block dimensions separate, filter for compatible day types and draw from nearby dates with greater weight on closer matches. One donor date supplies the fleet's offer pattern. Missing station evidence falls back to seasonal scaling. This preserves observed co-movement where histories overlap, including simultaneous changes that independent station draws can dilute.

For the analogue experiment, a common price shift moves eligible tranches together. Tiered repricing allows more movement around marginal fuel costs and less at the extremes. The model redistributes quantity between neighbouring grid prices while conserving the total. The comparison with unchanged offers tests how much accuracy comes from selecting a historical day and how much comes from altering its prices.

**Hierarchical structural model.** A station with few observations borrows more heavily from its portfolio, fuel and regional peers. Gas cost changes reflect delivered fuel costs multiplied by heat rate plus variable operating costs. Coal sensitivities depend on station procurement terms. A disclosed uncovered share at Eraring describes tonnes still to procure. It cannot by itself establish the sensitivity of delivered costs to Newcastle prices. The Tasmanian hydro alternative adds a water-value adjustment linked to storage relative to the prudent level.

Regularised boosted trees then estimate errors in the structural distribution. Within each training period, earlier observations fit the structural model and later observations supply its residuals. The target is the difference between observed and predicted centred log shares, with a small positive adjustment for empty cells. Bounded corrections multiply existing tranche quantities before renormalisation. The correction can redistribute offered MW without inventing extra capacity. Corporate releases remain scenario inputs, with no demonstrated incremental forecasting gain.

### Layer 2b · Distributing a block across the day

The five daily blocks cover overnight, morning, solar trough, evening peak and late evening. A block mean cannot locate the half-hour in which a decline in solar output coincides with the highest requirement. The shape library supports season, regional net-load groups and local clock or sunset-relative timing. The rolling test uses seasonal time slots with constant block ceilings. Its measured gain cannot be attributed separately to sunset alignment or net-load conditioning.

Iterative proportional fitting starts from a matrix of time slots by tranche. Column totals must equal the block mean MW in each tranche multiplied by the number of slots. Row totals cannot exceed the availability of that slot. Alternating proportional adjustments preserve the historical shape as far as those constraints allow. An empty target tranche stays empty. Spare capacity accommodates remaining volume without lifting another slot above its limit.

The resulting 24 hourly values preserve block means. A finer pass allocates evening hours across twelve half-hours from 15:00 to 21:00, including the final hour of the solar trough. The forward reconciliation recorded zero ceiling violation and maximum block and hourly mean discrepancies below a millionth of a MW. These are conservation checks. Whether the reconstructed shape improves prediction is an empirical question.

### Layer 2.5 · Two views of the regional balance

At A$100, A$150 and A$300 per MWh, the fast calculation subtracts local requirement from eligible supply to obtain the isolated margin. It honours forced flows first, then transfers surplus towards deficits along feasible paths, allowing for losses and remaining directional capacity. A receiving region gets less than the sending region exports. Across all nodes, net imports sum to the negative of transmission losses.

The second calculation uses linear merit-order dispatch. It minimises accepted offer costs and imbalance penalties subject to nodal balance, tranche bounds and interconnector limits. The sustained diagnostic groups nonpositive supply at zero to avoid rewarding loss-making circulation. It uses a pooled two-hour battery with an initial half charge and a discharge tranche at A$150 per MWh. Charging adds stored energy after efficiency losses. Discharging withdraws the delivered energy divided by efficiency.

State of charge carries across midnight. A battery that discharged during a prolonged evening cannot offer the same physical service again until enough energy has been restored. The fast screen leaves the static offer intact and omits chronological depletion and co-optimised frequency response. The separate storage calculation cannot identify the duration of individual batteries in a regional pool.

With inputs prepared, the fixed-price calculation took 0.40 seconds over 306,000 synthetic intervals. A separate warm dispatch benchmark with storage took 1.83 seconds across 200 paths, 90 days and 17 steps per day. The direct solver comparison without storage took 233.48 seconds. The faster timings apply to the batched calculations and exclude data preparation, fitting, report generation and the complete attribution exercise.

### Layer 3 · Counting days and allocating changes

For each region and threshold, take the minimum coupled margin across the twelve evening half-hours. A negative minimum counts once for that day, regardless of how many intervals were negative. Each path retains the count, largest deficit and longest consecutive run. A representative quarter is the observed simulation closest to the vector of standardised medians. A stress quarter is chosen near the ninetieth percentile of average standardised risk. Both retain actual sequences within the simulation.

The Shapley calculation compares five groups of assumptions over all 32 subsets, keeping the same weather draws and outage randomness. For each group, evaluate its marginal effect when added to each subset of the other groups. Give equal total weight to each possible number of preceding groups and divide that weight equally among subsets of that size. This averages over introduction orders and allocates interactions without counting them twice.

Depth and tight days require separate calculations. A unit can supply many MW on days when no margin is close to zero. A modest demand change can move many evenings across the threshold. The sum of contributions recovers the difference between cases for each measure, but the ranking of the contributors can reverse.

## Part IV · What survived the rolling backtest

### Information available at each origin

The initial history runs from August 2024 through September 2025. The July to September 2025 diagnostic has only partial prior-year support and contributes nothing to selection. For each subsequent quarter, training ends strictly before the applicable forecast origin, either ninety days or one day before the quarter begins. A one-day lead describes the time to the start of the quarter. The model does not acquire new observations every day during delivery.

Mode A supplies realised drivers including availability and regional net load, isolating the conditional offer problem on a single path. Mode B uses the last known fleet and five common seasonal donor draws per delivery day, with recent eligible fuel, certificate and hydro observations. That replay differs from the longer weather simulation used for the Summer study. It provides an archive proxy for missing issued conditions.

The seasonal model's regional mean absolute evening errors in MW trace the chronology. Each region receives equal weight within a quarter.

| Delivery period | Role | A, 90 days | B, 90 days | A, one day | B, one day |
|---|---|---:|---:|---:|---:|
| July to September 2025 | Diagnostic | 355.75 | 1,086.74 | 357.40 | 925.08 |
| October to December 2025 | Selection | 423.61 | 903.06 | 422.56 | 873.25 |
| January to March 2026 | Selection | 490.98 | 918.85 | 490.93 | 910.23 |
| April to June 2026 | Selection | 561.87 | 893.31 | 560.00 | 893.38 |

The conditional error rose through the three complete quarters while the archive measure stayed in a narrower range. Averaging across quarters hides this variation. Each season has limited independent repetition, and the final qualifying quarter also supplies model selection evidence. A later holdout is therefore important even though it covers fewer regions.

### Matched scorecard

Evening error averages the absolute difference between actual and median forecast depth at A$0, A$100 and A$300 per MWh from 16:00 to 21:00. The tightest half-hour uses the same prices at the day's minimum observed coupled margin in the wider evening scan. Solar error covers −A$50, −A$15 and zero from 09:00 to 16:00. Overnight error tests A$75 from midnight to 06:00.

The full-day measure averages hourly error across all ten prices. The continuous ranked probability score (CRPS) averages the absolute distance from observations across draws, less half the average distance between pairs of draws. Lower values indicate better distribution forecasts. All entries are in MW. Each comparison covers 15 region-quarters, 1,365 region-days and 8,190 overnight observations.

| Mode · lead days | Model | Evening | Tightest | Solar | Overnight | Full day | CRPS |
|---|---|---:|---:|---:|---:|---:|---:|
| A · 90 | Persistence | 942.54 | 932.77 | 1,043.40 | 655.45 | 865.11 | 865.11 |
| A · 90 | Seasonal | 492.16 | 481.32 | 666.03 | 313.57 | 493.65 | 493.65 |
| A · 90 | Analogue | 497.82 | 500.38 | 591.26 | 400.06 | 495.12 | 495.12 |
| A · 90 | Structural | 511.13 | 505.21 | 725.00 | 306.02 | 516.18 | 516.18 |
| A · 1 | Persistence | 743.51 | 744.33 | 852.39 | 481.04 | 674.97 | 674.97 |
| A · 1 | Seasonal | 491.16 | 478.59 | 665.90 | 313.36 | 491.72 | 491.72 |
| A · 1 | Analogue | 470.55 | 471.70 | 589.14 | 395.10 | 467.41 | 467.41 |
| A · 1 | Structural | 504.16 | 494.81 | 708.02 | 319.33 | 506.80 | 506.80 |
| B · 90 | Persistence | 1,478.71 | 1,521.48 | 1,213.09 | 1,141.17 | 1,234.66 | 1,164.31 |
| B · 90 | Seasonal | 905.07 | 945.20 | 594.64 | 810.49 | 769.99 | 661.67 |
| B · 90 | Analogue | 853.46 | 886.96 | 711.24 | 790.48 | 788.15 | 641.79 |
| B · 90 | Structural | 898.41 | 922.75 | 603.34 | 801.71 | 777.93 | 671.06 |
| B · 1 | Persistence | 1,493.87 | 1,543.97 | 1,234.48 | 1,096.45 | 1,252.97 | 1,148.11 |
| B · 1 | Seasonal | 892.29 | 930.67 | 590.55 | 792.14 | 757.40 | 641.56 |
| B · 1 | Analogue | 914.08 | 957.68 | 678.67 | 843.78 | 807.32 | 647.52 |
| B · 1 | Structural | 888.27 | 914.18 | 589.34 | 788.76 | 760.68 | 646.04 |

At ninety days the archive seasonal model improves on persistence by 38.79% for evening depth. The analogue improves by 42.28%, yet its solar trough error is 711.24 MW against 594.64 MW for seasonal scaling. At one day the structural model has the lowest pooled archive evening error. The exhibit labels persistence P0, seasonal scaling B1, the shared analogue B2 and the structural model C1.

![Evening errors across information sets and regional selections at both leads](figures/fig04_rolling_backtest_scorecard.png)

Hourly shaping improves the seasonal archive forecast from a flat 775.08 MW error to 769.99 MW at ninety days, and from 764.19 to 757.40 MW at one day. The corresponding conditional gains are 10.06 and 11.94 MW. A better shape helps less when the block itself is misplaced. Excluding 13 region-days affected by administered pricing or suspension leaves the ninety-day seasonal archive evening error at 901.46 MW.

### Where the extra loss enters

A paired calculation compares seasonal evening block errors across 4,095 matched region, date and price observations at each lead. Subtract conditional mean squared error from archive mean squared error and divide by archive mean squared error. At ninety days the two losses are 479,518.84 and 1,400,659.88 square MW. The resulting Layer 1 share is 65.76%, against 64.85% at one day.

This difference combines input error with its interaction with the bidding model. It cannot identify a causal share of variance attributable to weather alone. The result left the pre-specified complexity restriction inactive, retaining a maximum tree depth of four. The size of the gap still argues for improving the input history before expanding the residual model.

![Paired squared loss and the six combinations of analogue dependence and repricing](figures/fig05_variance_split_and_ablation.png)

Holding each donor design fixed across price treatments separates two decisions. Under tiered repricing, shared dates reduce ninety-day evening error from 873.60 to 853.46 MW. Keeping the shared date and removing repricing changes that result to 853.47 MW. The stronger difference is in how the fleet is sampled. At one day, shared tiered and independent tiered errors are 914.08 and 918.85 MW.

| Donor design | Price treatment | Evening, 90 days | Evening, one day | Solar, 90 days | Overnight, 90 days |
|---|---|---:|---:|---:|---:|
| Shared | None | 853.47 | 915.09 | 715.26 | 790.97 |
| Shared | Uniform | 853.71 | 914.01 | 711.15 | 790.46 |
| Shared | Tiered | 853.46 | 914.08 | 711.24 | 790.48 |
| Independent | None | 873.07 | 919.64 | 737.20 | 799.97 |
| Independent | Uniform | 874.05 | 918.82 | 724.29 | 799.67 |
| Independent | Tiered | 873.60 | 918.85 | 724.33 | 799.67 |

### Regional promotion and the cost of false alerts

Selection begins with seasonal scaling. A challenger must reduce the equally weighted average of evening and tightest half-hour error by more than 1%, with the upper end of a paired 95% quarter bootstrap below zero. Neither solar error nor CRPS can deteriorate by more than 2%. Overnight A$75 error is a reported diagnostic. Only the shared, tiered analogue enters selection from the six experimental combinations.

| Region | Ninety-day choice | Combined loss MW | One-day choice | Combined loss MW |
|---|---|---:|---|---:|
| New South Wales | Seasonal | 1,228.29 | Seasonal | 1,202.18 |
| Queensland | Structural | 1,316.86 | Structural | 1,326.21 |
| Victoria | Seasonal | 1,368.27 | Seasonal | 1,338.82 |
| South Australia | Seasonal | 391.99 | Seasonal | 387.21 |
| Tasmania | Seasonal | 232.62 | Structural | 224.27 |

Queensland's structural model reduced combined loss by 87.65 MW at ninety days and 70.63 MW at one day. Tasmania's longer-lead structural improvement had an upper bootstrap bound of +0.11 MW, while its short-lead bound was −1.76 MW. In New South Wales and South Australia, favourable average analogue results at ninety days failed the consistency test. Victoria's analogue passed that test but solar error rose from 751.25 to 829.77 MW. No region promoted the analogue.

The seasonal archive forecast at ninety days covered only 17.8% of outcomes within its nominal 80% interval, whose average width was 512.90 MW. The analogue widened the interval to 789.06 MW and achieved 32.4% coverage. At one day the respective coverages were 19.3% and 34.4%. The conditional path has zero width. Counting exact matches on that path has little calibration meaning.

An alert requires at least half the draws to indicate a negative evening margin at A$300. Among 31 observed tight region-days, seasonal scaling at ninety days identified eleven, missed twenty and raised 318 false alarms. Recall was 35.48% and precision 3.34%. The analogue identified four, missed 27 and raised 224 false alarms. Its lower Brier score of 0.1343 against 0.1781 coexisted with weaker recall. Neither result supports operational alerts.

The bias persists even before a probability threshold turns forecasts into alerts. Summing the simulated probabilities gives 433.2 expected tight region-days for seasonal scaling and 339.4 for the analogue. Relative to the observed count, the average overstatement per region-quarter is 26.81 and 20.56 days respectively. Raising the alert threshold could suppress false alarms while leaving that bias intact. Calibration needs to address the probability distribution itself.

Renewable offers provide a separate check. At ninety days the archive error in solar-period volume near the certificate price is 294.29 MW for seasonal scaling and 312.99 MW for the analogue. At one day the analogue error reaches 536.06 MW against 294.14 MW for seasonal scaling. A method chosen exclusively for evening depth would give this deterioration no weight.

### The reserved quarter

After selection, the frozen short-lead routes faced 92 daily evening blocks from July to September 2026. Mean absolute errors across the three evening prices were 1,395.47 MW in New South Wales and 1,552.77 MW in Queensland. At A$300 alone they reached 2,042.33 and 2,087.14 MW. The higher threshold deserves particular attention in the next evaluation.

This quarter was reserved from model fitting and selection, although its schema and joins had been examined earlier. Fitting through June makes the exercise a quarter-boundary archive check. It supplies neither independent ninety-day confirmation nor evidence for Victoria, South Australia or Tasmania. The daily block target also differs from the hourly rolling measure.

## Part V · First Quarter 2027 Summer simulation

### The conditions under comparison

The January to March 2027 reference uses the frozen ninety-day regional choices and 200 paths with seed 42. Indicative inputs include coal at US$110 per tonne, US$0.65 per Australian dollar, gas at A$12 per gigajoule and an LGC equivalent of A$10 per MWh. These are scenario assumptions. No market quote or outage schedule is inferred from them.

The combined case removes Eraring unit one for the quarter, raises temperature by 3 °C and lifts the certificate equivalent to A$25 per MWh. Network settings and hydro and portfolio assumptions remain fixed. The table pairs mean depth at A$300 from 15:00 to 21:00 with expected coupled tight days. The final column gives the stress distribution's tenth percentile, median and ninetieth percentile in days.

| Region | Reference MW | Stress MW | Reference days | Stress days | Stress percentiles |
|---|---:|---:|---:|---:|---|
| New South Wales | 13,729.91 | 13,029.09 | 0.225 | 1.070 | 0 / 1 / 3 |
| Queensland | 13,607.32 | 13,618.49 | 0.000 | 0.005 | 0 / 0 / 0 |
| Victoria | 10,073.54 | 10,061.36 | 0.445 | 1.300 | 0 / 1 / 3 |
| South Australia | 2,290.19 | 2,290.14 | 6.355 | 8.035 | 4 / 8 / 13 |
| Tasmania | 1,722.29 | 1,722.15 | 0.000 | 0.000 | 0 / 0 / 0 |

South Australia's reference median is six days. Under stress the median rises to eight and the longest simulated spell reaches seven days. Queensland demonstrates why a zero median need not imply an empty tail. Tasmania's zero count is conditional on the sampled weather, assumed water position and transfer bounds. No inference about all possible drought or cable outage conditions follows.

![Expected regional tight days and the Shapley waterfall for New South Wales offer depth](figures/fig06_q1_2027_risk_and_shapley.png)

### The outage changes MW while heat changes more days

| New South Wales contribution | Depth change MW | Change in expected days |
|---|---:|---:|
| Outages and fleet | −687.17 | +0.325 |
| Weather and demand | −13.66 | +0.520 |
| Fuel and certificates | 0.00 | 0.000 |
| Network limits | 0.00 | 0.000 |
| Hydro and portfolio assumptions | 0.00 | 0.000 |
| Combined change | −700.83 | +0.845 |

The outage removes supply on relatively comfortable days as well as constrained ones. Heat affects both demand and the remaining capacity on the days nearest the threshold. It therefore accounts for more additional tight days despite contributing just 13.66 MW of lost average depth. The waterfall uses unrounded inputs, so subtracting the displayed endpoints can differ in the last decimal place.

In Victoria the entire increase of 0.855 days falls to weather and demand. In South Australia that contribution is 1.705 days, partly offset by −0.025 days from fuel and certificates. Queensland gains 12.87 MW through the fuel and certificate component at A$300. A zero contribution in New South Wales at that threshold does not imply that the certificate assumption leaves negative offers unchanged.

### Portfolio and station exposure

The portfolio comparison starts at 16:00, an hour later than the risk scan. It sums simultaneously reporting stations before taking the hourly mean. Observed means combine seasons from August 2024 through June 2026. Forward means cover the Summer quarter across all paths. Changes between the two forward columns isolate the combined sensitivity more cleanly than comparisons against the full historical average.

| Flagship portfolio | Observed MW | Reference MW | Stress MW |
|---|---:|---:|---:|
| AGL | 4,471.94 | 5,049.60 | 5,044.20 |
| Alinta | 1,198.75 | 949.67 | 948.54 |
| Snowy Hydro | 1,964.64 | 2,455.94 | 2,453.26 |
| EnergyAustralia | 2,523.73 | 3,465.35 | 3,461.90 |
| Origin | 3,069.15 | 3,506.90 | 2,811.41 |
| Gas outside the named portfolios | 749.55 | 1,885.61 | 1,896.50 |

At A$300, Eraring falls from 2,743.17 to 2,052.26 MW across the paired cases. Origin's portfolio movement reflects this concentration. Darling Downs moves from 534.21 to 529.73 MW. For AGL, Bayswater moves from 2,382.33 to 2,379.91 MW, while Loy Yang A moves from 2,099.15 to 2,096.63 MW. The different time windows preclude treating these station changes as the regional Shapley contributions.

![Observed and Summer reference evening offers split by price band for portfolios and selected stations](figures/fig07_flagship_gentailer_profiles.png)

Alinta's reference depth at A$300 comes from Loy Yang B. Braemar 1 contributes zero at that threshold despite 477.81 MW of total reference offers. EnergyAustralia's Tallawarra has a similar distinction with 723.25 MW offered, while Mount Piper contributes 1,358.91 MW below or at the ceiling. Snowy Hydro's Tumut 3 contributes 478.58 MW against 1,431.74 MW in total offers.

Outside the named portfolios, Pelican Point moves from 437.53 to 437.45 MW and Swanbank from 365.02 to 365.19 MW at the same threshold. These station estimates warrant scrutiny where the model places all volume on one side of a price boundary. A regional model can score well while offsetting station errors conceal an implausibly sharp distribution. The comparisons describe modelled offers and give no assurance of dispatch.

### What additional history would resolve

The immediate priority is a prospective record of issued inputs, followed by independent evaluation of interval coverage and false alerts. Retain common paths across candidate models and reserve separate chronological periods for calibration and alert selection. Split battery duration where registrations and energy limits permit, and compare the static margin with sustained dispatch on the same sequence of evenings.

Stage B would add July 2023 through July 2024 if regional selection remains sensitive to a single quarter or prior-year coverage constrains a seasonal comparison. Stage C would reach back to October 2021 through June 2023 if testing fuel shocks or a different certificate regime becomes decisive. Each expansion requires a fresh check of registration changes and comparability. Longer offer history alone cannot recreate missing receipt records.

## Part VI · Sources and governance

### What each evidence class supports

| Evidence | Information admitted | Appropriate use |
|---|---|---|
| Mode A | Realised drivers and a conditional point path | Examine offer behaviour given known conditions |
| Mode B | Seasonal archive draws and eligible historical proxies | Compare forecasting methods on matched historical rows |
| Mode C | Issued products with independently recorded publication and receipt before origin | Prospective forecast verification, still outstanding |

Chronological fitting and the exclusion of same-day realised spot prices passed. The strict audit failed for missing fuel and LGC issue or publication times and actual receipt times. The archive comparison censors provisional certificate history, fixes the exchange-rate assumption and omits corporate, PASA and forward loss-factor vintages as predictors. Dated loss factors still determine observed price labels.

A future Mode C record needs the publisher, product, issue, run, delivery interval, actual receipt, age and content hash for each input. Regional observations must share a coherent vintage. The research freeze records the selected methods and permits replay. It conveys no operational approval.

### Institutional register

The research cut-off for fitting is June 2026. The separate confirmation ends in September 2026. The following publications establish definitions and source provenance. The accompanying Stage A evidence supplies model results, coverage, assumptions and calculations. Institutional pages were consulted on 20 December 2026.

- AEMO, [Dispatch information](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/dispatch-information) and [Market Management System data model](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data). NEMDE, compact daily and interval energy offers, unit dispatch, regional demand, interconnector solutions and Raise enablement.
- AEMO, [Loss factors and regional boundaries](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/loss-factors-and-regional-boundaries) and [PASA outputs](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/projected-assessment-of-system-adequacy-pasa). Annual schedules, dated unit details and availability publication framework.
- Clean Energy Regulator, Quarterly Carbon Market Reports from October 2021 to June 2026, including [September 2023](https://cer.gov.au/markets/reports-and-data/quarterly-carbon-market-reports/quarterly-carbon-market-report-september-quarter-2023/executive-summary), [March 2026](https://cer.gov.au/document/quarterly-carbon-market-report-march-quarter-2026) and [June 2026](https://cer.gov.au/document/quarterly-carbon-market-report-june-quarter-2026). The quarterly evidence carries the source for each close.
- Hydro Tasmania, weekly Energy in Storage history, and the Tasmanian Economic Regulator's [December 2025 energy security dashboard](https://www.economicregulator.tas.gov.au/Documents/25%204328%20Tasmanian%20Energy%20Security%20Monthly%20Dashboard%20-%20December%202025.PDF). Storage is measured against the monthly Prudent Storage Level on the regulator's reservoir basis.
- World Bank, [Commodity Markets Pink Sheet](https://www.worldbank.org/en/research/commodity-markets), and Federal Reserve, [historical Australian dollar rates](https://www.federalreserve.gov/Releases/h10/hist/dat00_al.htm). Monthly coal benchmarks and currency context accompany AEMO daily gas hub and Victorian market observations.
- Open-Meteo, [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), ERA5 reanalysis and local regional weather and electricity observations. The trace record preserves site requests, receipt times, source hashes and regional transfer errors.
- Company evidence includes [AGL results, August 2025](https://announcements.asx.com.au/asxpdf/20250813/pdf/06mtcw5jhkzf4t.pdf), [Origin quarterly report, April 2026](https://announcements.asx.com.au/asxpdf/20260427/pdf/06ywbyxms9scmn.pdf), [EnergyAustralia on Tallawarra, June 2024](https://www.energyaustralia.com.au/about-us/media/news/energyaustralias-tallawarra-b-gas-fired-power-station-enters-wholesale-market) and [Snowy Hydro on commissioning, July 2025](https://www.snowyhydro.com.au/news/kurri-kurri-fires-up-for-the-first-time/). The disclosure audit distinguishes document hashes from locator evidence.
- Queensland context comes from [Stanwell's December 2024 maintenance update](https://www.stanwell.com/info-hub/article/stanwell-ready-to-deliver-reliable-and-secure-energy-this-summer) and [CS Energy's July 2024 Callide update](https://www.csenergy.com.au/news/july12). The station coal register distinguishes dated contract terms from assumed exposure.

### Reproduction note

The offline edition includes the frozen research record and eight supporting tables. The rolling scores exclude the partial diagnostic. Recreate the exhibits from the saved tables and recompute the attribution by weighting the marginal changes in the stored subsets. The full precision values govern reconciliation throughout.

```powershell
python -B scripts/build_bidstack_research_report.py --html-only --browser-qa
```
