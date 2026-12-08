# Quarter-ahead congestion and SRA valuation

The model needs to forecast how often regional prices separate, which direction power is flowing during those intervals, and how much residue reaches each auction pool. A regional fuel spread can shift the cost of serving the next megawatt. A planned outage, a change in offers or a common scarcity event can change the cash earned by the same price spread. The forecasting inputs can be quarterly or weekly while the settlement calculations continue to use five-minute prices and volumes.

Explore the [interactive charts and held-out hedge results in the report](../../reports/congestion_drivers/report.html#regional-costs). The [research handoff](HANDOFF.md) records the calculations, inputs and open valuation work.

## Principal findings

- NSW-only cap events accounted for 41.2% of historical Queensland-to-NSW positive residue and 11.2% of Victoria-to-NSW residue. During those events, median signed import flow into NSW was 845 MW on the Queensland border and 403 MW on the Victorian border. [1]
- The historical block model missed gross unit payout by $10,123 per unit across 438 tranche-direction observations in 11 delivery quarters. The prior auction tranche missed by $7,389. This is the hurdle for adding a macro overlay. [2]
- The fuel inputs should use delivered marginal costs by station or technology group. The retained 16-station coal file provides low, base and high assumptions with sources. It contains no verified current station invoice prices. [3]
- Use observable offer behaviour to model how portfolio supply changes. Carry contracted load, short caps and cross-regional positions as scenario assumptions when attribution is unavailable. The repo's one-day rebid reconstruction can verify which offers changed, when they became effective and how output responded. It cannot recover those portfolios' private hedge books. [4]

## Why the cap hedge varies by corridor

The diagnostic below uses 499,392 complete five-minute intervals from October 2021 through June 2026, a total of 19 delivery quarters. It uses positive settled pool dollars before applying the dated entitlement per unit. The Queensland border combines QNI and Directlink, and the South Australian border combines Heywood and Murraylink. EnergyConnect and the new loop treatment require separate evaluation. [1, 5]

![Share of gross directional residue by regional scarcity state](quarter_ahead_cap_attribution.png)

*Share of gross directional residue · October 2021 to June 2026 · $300/MWh threshold. [1]*

| SRA direction | Destination-only cap intervals | Median net MW towards destination in those intervals | Gross residue earned in those intervals | Gross residue when both prices were at or below $300 | Quarterly correlation of cap spread and gross pool |
| --- | ---: | ---: | ---: | ---: | ---: |
| VIC to NSW | 6,959 | 403 | 11.2% | 85.8% | 0.13 |
| QLD to NSW | 5,148 | 845 | 41.2% | 45.9% | 0.80 |
| NSW to QLD | 8,220 | 42 | 39.4% | 46.6% | 0.68 |
| VIC to SA | 11,131 | 301 | 53.5% | 40.9% | 0.82 |
| SA to VIC | 1,819 | 222 | 10.2% | 81.1% | -0.46 |
| NSW to VIC | 3,007 | 210 | 29.6% | 66.5% | -0.07 |

“Destination-only” means destination price above $300/MWh and origin price at or below $300/MWh. The quarterly correlation is descriptive on 19 observations and uses gross pool cash. The four-state breakdown also covers simultaneous exceedances and origin-only scarcity. For QLD to NSW, simultaneous exceedances supplied another 12.9% of gross pool dollars even though those intervals contributed minus $1.77/MWh to the sample-wide NSW-minus-QLD cap spread. A hedge ratio fitted to the cap difference can miss SRA cash accrued in common scarcity. Valuation v3 separately found that the VIC-to-NSW unit explained about 39% of weekly capped-energy spread variation and 5% of weekly cap spread variation. [1, 5]

## A small model of regional supply

Start with three delivery blocks within each week. Use solar midday, evening peak and remaining hours. For each region and block, estimate the probability of four conditions. Ordinary thermal dispatch, a peaker setting the marginal price, local scarcity, and scarcity shared with another region. Track renewable surplus and negative prices within ordinary dispatch using a separate observed block class if it improves calibration. Keep the five regional states joint. Queensland heat and coastal NSW heat can occur together, while Victorian baseload availability can shift both the NSW and SA balances.

| Input | First usable measure | Where it enters |
| --- | --- | --- |
| Coal | Effective-dated delivered A$/GJ range by station, heat rate, procurement structure and available capacity | Variable cost of the coal offer segment and MW available below the next technology |
| Gas | Plant fuel scenario built from the relevant hub, transport, contract basis and interruption terms | Cost and usable MW of flexible supply when gas is marginal |
| Offers | MW offered below selected cost bands including $300/MWh, local stack slope near residual demand, and top portfolio share of remaining headroom | Region and time-block price response conditional on the competing supply |
| Demand, weather and storage | Seasonal residual-load profiles, scenarios for regional co-movement, hydro energy and battery duration | Required dispatch, scarcity clustering and flexibility |
| Network | Published availability and planned topology by effective date, plus directional derating and reversal frequencies from matched history | Transfer volume available during each price state and how pool cash is allocated |
| Portfolio | Effective-dated ownership and bidding rights, alternative output by region, observed changes in offers relative to fuel cost | Conditional offer shifts under alternative physical and financial exposures |

Convert station inputs to variable cost using heat rate in GJ/MWh multiplied by delivered fuel cost in A$/GJ, then add variable operating costs. A $1/GJ delivered-cost increase raises the fuel cost of a 10 GJ/MWh unit by $10/MWh. Its effect on the regional stack depends on how many of the affected megawatts sit near the block's residual demand. Export coal prices enter only through exposed tonnes or demonstrated contract indexation. Convert all costs to one price basis before comparison. The repo's reviewed coal assumptions are real June 2025 dollars.

Gas hub differences are informative as boundary conditions. AEMO's published Sydney STTM average was $12.82/GJ in 2025 Q4 versus $12.02/GJ in the Victorian DWGM. In 2026 Q1 the respective averages were $10.65 and $10.50/GJ. At the same illustrative heat rate of 10 GJ/MWh, the implied hub-only cost gap narrowed from $8.00 to $1.50/MWh. The hub observations do not establish what a specific generator paid or whether it could increase gas offtake. Transport rights, take-or-pay terms and competing winter demand belong in the plant scenario. [6]

Build the quarterly stack from historical effective offers grouped by region, technology and portfolio, with availability shifted using vintages of AEMO's medium-term adequacy data. A simple indicator such as expected evening residual demand less MW historically offered under $300 can be more useful for cap settlement than the difference between two average regional fuel costs. Track the shape of the stack near that margin. Include both region-specific costs and common fuel shocks so the model can produce source-only, destination-only and simultaneous scarcity. [7]

## Portfolio incentives and network constraints

Use net regional spot exposure at delivery. For a generator-retailer, the local cash sensitivity is approximately generation minus retail load minus net sold fixed-price hedge MW, with sold cap MW subtracting further exposure above the strike. Apply each leg in its settlement region. A seller of NSW caps backed by Queensland generation remains exposed to a NSW-only spike even if its Queensland station is running. A constraint that restricts exports during those conditions can weaken the physical offset. Different ownership, trading rights and hedge combinations can change the incentive to make capacity available below the strike. Technical limitations and the cost of replacing output elsewhere still govern what the portfolio can supply.

Classify recurring constraint families by the direction they restrict and the portfolios or units that materially affect the equation. Preserve co-exposure to the same unit or outage across borders. At this horizon it is enough to model the probability and severity of restricted and reversed transfer under each operating class. Effective offer histories and dated rebid examples can estimate how much MW moved between price bands. Public futures prices, volumes and open interest can measure market conditions; firm-specific signed positions, OTC terms and their link to individual offers require disclosure or scenario assumptions. Begin with three transparent cases for the relevant delivery region, broadly covered, short local scarcity and covered through generation in another region. Compare case sensitivity before adding a fitted behavioural response. [4, 8]

## Value the three legs on the same simulated quarter

For each draw, use quarterly drivers to reweight historical weeks or sample short blocks within compatible operating classes. Preserve the native five-minute paths or precompute their native cash totals by block. Shift fuel and availability through state probabilities and plausible offer-stack changes. Avoid mechanically multiplying a simulated average spread by average MW. Carry the same weather, outages and common scarcity draw through all regions and return three outputs from that draw. [5, 9]

- The **base spread** is the quarter average of destination price less origin price in AUD/MWh.
- The **cap-cap spread** is the quarter average of destination positive excess over $300 less origin positive excess over $300. Its two legs are a long destination cap and a short origin cap, each at the same MW before any hedge-ratio adjustment.
- The **SRA** pays the directional unit share of the allocated residue in AUD per unit. Apply the effective unit registry and settlement regime, including the loop rule where relevant. Multiply futures spreads by matched MW and delivery hours before comparing them with SRA cash. Separate exchange quotes and auction costs from gross terminal settlement.

Subtracting the same-size cap spread from the base spread leaves the difference of prices clipped above $300. This strips the excess-over-$300 part of the price payoff. Residual scarcity effects below the strike and lost transfer volume remain. A cap spread also embeds the short origin leg, which loses money when origin prices spike. Compare the cap-cap hedge with a destination-only cap and with separately sized regional cap legs. Size the alternatives against a stated underlying exposure and assess the remaining loss in destination-only, joint-scarcity and forced-flow weeks. A cap contract is a price option. The SRA payout also requires qualifying flow and favourable settlement allocation. [5, 9, 10]

## First research build

Use QLD–NSW and VIC–NSW as contrasting pilots. Both meet the same NSW scarcity price, while the public history differs materially in simultaneous flow and residue. Estimate seasonal state frequencies with partial pooling across issues, add the macro drivers in groups, and walk forward at the actual quarter or auction origin. Freeze issue-time fuel marks, offer summaries, availability vintages and market quotes. Recent bids may inform the forecast; realised bids from the future delivery quarter cannot. Include published prior-tranche prices and the existing seasonal block model. Compare models with and without electricity forward quotes so their incremental information is visible.

Evaluate cap and base errors in AUD/MWh, SRA payout errors in AUD/unit, and hedge errors in cash per MW-quarter. Check distribution coverage and stress losses by corridor and hold out delivery quarters as blocks rather than treating repeated auction tranches as independent. Keep the post-loop regime separate for transfer learning and report where modern observations are too limited for a reliable hedge ratio. The first product should be a quarterly sheet with gross SRA fair-value ranges, the underlying state probabilities, the corresponding cap-cap and clipped spreads, and residual loss under each portfolio and transfer scenario. This work establishes the research specification and the historical diagnostic. A calibrated live quarterly model, timestamped forward quotes and firm-level hedge positions are still unverified.

## Sources and evidence

- [1] [Six-direction attribution from retained AEMO dispatch prices and settled directional residue, October 2021 to June 2026](../../reports/congestion_drivers/evidence/quarter_ahead_cap_attribution.csv) and [rebuild script](build_quarter_ahead_evidence.py).
- [2] [Matched auction backtest by horizon and direction](../../reports/congestion_drivers/evidence/quarter_benchmark_scores.csv).
- [3] [Station-level coal assumptions and procurement sources](../../station_modelling/README.md).
- [4] [Rebid Mistress, physical portfolio evidence for 10 October 2026](../../rebid_mistress/RESULTS_SUMMARY.md).
- [5] [Interregional Valuation Research v3, joint hedging and loop treatment](../../reports/interregional_valuation_research_v3/chapters/08_hedging_sra_loop_and_cap_mixes.md).
- [6] [AEMO, Quarterly Energy Dynamics Q1 2026, east coast wholesale gas prices](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q1-2026.pdf#page=50).
- [7] [AEMO, Projected Assessment of System Adequacy and medium-term availability](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/nem-forecasting-and-planning/forecasting-and-reliability/projected-assessment-of-system-adequacy).
- [8] [AER, Wholesale electricity market performance report 2026](https://www.aer.gov.au/publications/reports/performance/wholesale-electricity-market-performance-report-2026).
- [9] [ASX 24 contract specifications, Australian quarterly electricity cap futures](https://www.asx.com.au/content/dam/asx/participants/derivatives-market/ird/asx24-contract-specifications.pdf#page=28).
- [10] [AEMO, Settlements Residue Auction rules and EnergyConnect unit changes](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/settlements-residue-auction-rules).
