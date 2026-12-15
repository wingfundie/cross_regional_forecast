# Forecasting the NEM bid stack from forward conditions

**Research design · 15 December 2026 · Australian National Electricity Market**

How much capacity will a generator offer, at which prices, and how might those volumes move before dispatch? Start with the generator’s own bidding history. Test how much more we can explain with demand, renewables, fuel costs, network limits and the position of the wider portfolio.

This is a proposal for a conditional, probabilistic model. The only measured results are a three-day inspection of historical offers and a storage test. No model has been trained or evaluated. The starting assumption is that we want the final energy offers used in dispatch, including effective rebids. Opening offers and later revisions are separate targets. All times use fixed NEM time (UTC+10). Prices are Australian dollars per MWh unless specified.

## 1. What the forecast would answer

Imagine a hot February weekday. You have a view on renewables, demand, fuel and outages. You want to know how much low-priced supply might remain available across the evening peak, and which generators could change that picture.

### A February weekday scenario

| Forward assumption | Illustrative input |
|---|---|
| NSW peak demand | 13,500 MW |
| Queensland peak demand | 10,200 MW |
| NSW midday solar | 5,500 MW |
| NSW evening wind | 650 MW |
| Queensland gas | A$16/GJ |
| Newcastle coal | US$135/t |
| NSW coal outages | 1,400 MW |
| QNI southbound import assumption | 600 MW |
| VNI northbound import assumption | 900 MW |
| Origin retail exposure | High |
| AGL portfolio availability | Reduced |
| NSW maximum temperature | 39°C |

These values describe one hypothetical day. A full query would supply time profiles or an explicit rule for constructing them. The two interconnector assumptions describe the scenario. AEMO’s reported dispatch limits depend on the solution and cannot establish maximum secure transfer capability.

Start with Eraring Unit 2, identified by its dispatchable unit identifier (DUID). Inspect its expected offers, then switch to NSW black coal, Origin’s NSW portfolio or the entire regional supply curve. Trace how those curves change over 288 five-minute intervals. Which generators could shift the most MW? How much capacity sits above $300? What changes if another 700 MW coal unit becomes unavailable?

### Three outputs for each query

1. **Historical analogues.** Show actual dates, the observed stacks and why those days match. Highlight any forward assumption outside the historical range.
2. **Modelled bid stack.** Give a representative ten-band configuration for each unit and interval, plus curves by station, fuel, bidding portfolio and region.
3. **Distribution of possible stacks.** Supply coherent alternative paths, ranges for MW at selected prices and probabilities of material changes. For a future month or quarter, show typical days, stress days and their frequency rather than relying on a single average day.

## 2. What three days of offers reveal

**Observed · 9–11 December 2026.** Across the 491 generation DUIDs present on all three days, 444 kept the same ten prices. Among those 444, 124 still moved at least 50 MW at or below $100 in at least one matched interval. The comparison uses 9 December as the reference and checks each of the next two days at the same time.

### Available MW offered at or below $100/MWh

| DUID | Technology | 9 Dec | 10 Dec | 11 Dec |
|---|---|---:|---:|---:|
| BW02 | Coal | 685 | 685 | 685 |
| MP1 | Coal | 400 | 400 | 650 |
| KPP_1 | Coal | 720 | 320 | 320 |
| STAN-1 | Coal | 325 | 325 | 325 |
| DDPS1 | Gas | 442 | 453 | 595 |
| BRAEMAR1 | Gas | 0 | 138 | 110 |
| TUMUT3 | Hydro | 500 | 500 | 750 |
| WTAHB1 | Battery discharge | 200 | 0 | 0 |

The table uses the interval ending at 19:00. Each entry sums generation MW offered at nominal prices up to and including the threshold, capped by that unit’s declared maximum availability. This measures offered supply. Dispatch, actual production and a financial position are different quantities.

**Mount Piper 1 (MP1).** Maximum availability held at 730 MW. All ten prices were unchanged. Between 9 and 11 December, volume at or below $100 rose from 400 to 650 MW. The unit moved MW between existing bands.

**Kogan Creek (KPP_1).** At the same delivery time, all ten prices and all raw band volumes stayed the same. Maximum availability fell from 720 to 320 MW. This alone cut the available volume at or below $100 by 400 MW.

A forecast that only tracks prices would miss both movements. These three dates motivate a test across seasons and operating conditions. They are too few to estimate how often each pattern occurs over a year.

The distinction also follows the market timetable. Prices for the next trading day lock at 12:30 NEM time on the preceding day. Later rebids can change quantities and other permitted parameters. A locked price need not be public at the forecast origin. See the [AEMO spot market operations timetable](https://www.aemo.com.au/-/media/files/electricity/nem/market-operations/dispatch-information/spot-market-operations-timetable.pdf).

## 3. Five connected modelling problems

Combine forward fundamentals, network conditions and portfolio information to find comparable days. For each DUID, estimate availability, the daily ladder, MW by band and the likely path of revisions. Carry common shocks through the units before aggregating their curves. Portfolio conditions inform each step.

### 3.1 Availability and operating state

First classify a unit as unavailable, partly derated or available. Estimate the probability of starting, shutting down or remaining near minimum load. Conditional on that state, predict maximum available MW and ramp capability. An availability reduction alone cannot establish the technical cause.

Inputs would include short- and medium-term projected assessment of system adequacy (ST PASA and MT PASA), planned outages, recent availability, ambient temperature, the previous operating state and outages at the same station. [AEMO PASA outputs](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/projected-assessment-of-system-adequacy-pasa) include daily scheduled-unit MT PASA availability over roughly two years. Treat it as an input with its own vintage. Actual bid availability can differ.

### 3.2 Daily price ladder

Measure how many distinct ten-price ladders each DUID uses, how often individual bands change and how long a ladder persists. Investigate gradual changes and large resets, concurrent shifts across sister units, fuel prices, contract periods and market conditions.

Start by estimating the probability that the most recently observable ladder persists. If it changes, choose the most plausible historical alternative and test adjustments to economically relevant bands. Give particular attention to bands that usually carry volume.

**Simplified thermal cost in A$/MWh** = delivered fuel price in A$/GJ × heat rate in GJ/MWh + variable operating and maintenance cost in A$/MWh.

At a heat rate of 10 GJ/MWh, a $3/GJ gas increase adds $30/MWh to the fuel-cost estimate. Measure how much passes through to each active price band and how long it takes. For coal, test domestic contract terms, mine ownership, coal quality, freight and inventory where observable. A Newcastle benchmark is only a proxy for an individual station’s delivered cost.

### 3.3 Allocation of MW across bands

For a generation unit, sum the quantities in every band priced at or below a threshold. Preserve that raw sum. For the availability-limited curve, take the smaller of the sum and declared maximum availability.

**Qᵢ,ₜ(p) = min { Aᵢ,ₜ, Σᵦ Vᵢ,ₜ,ᵦ × 𝟙[Pᵢ,𝒹,ᵦ ≤ p] }**, with b running from 1 to 10.

Here i identifies the DUID, t the interval ending, d the trading day and b the band. A is declared maximum availability, V the band volume, P its daily price and p the chosen threshold. The indicator counts only qualifying bands. This lets two generators be compared even when they use different prices.

### One 700 MW coal unit under three illustrative conditions

| Cumulative threshold | High VRE | Normal | Scarcity |
|---|---:|---:|---:|
| ≤ −$500 | 300 | 340 | 350 |
| ≤ $0 | 300 | 340 | 350 |
| ≤ $50 | 350 | 450 | 350 |
| ≤ $100 | 400 | 550 | 400 |
| ≤ $150 | 450 | 600 | 450 |
| ≤ $300 | 550 | 650 | 500 |
| ≤ $1,000 | 650 | 700 | 550 |
| All available MW | 700 | 700 | 700 |

These are hypothetical MW. At $100, both the high variable renewable energy (VRE) and scarcity examples have 400 MW. At $300 they differ by 50 MW. Evaluating the curve at several prices exposes differences a single threshold would hide.

Predict cumulative quantities on a common grid and compare them with direct forecasts of the ten volumes. Enforce increasing prices, non-negative band volumes and non-decreasing cumulative supply. When mapping a curve back to ten bands, use an observed ladder as a starting point and report the reconstruction error. Thresholds alone cannot uniquely identify the original bands. Keep uncapped offers separate from availability-limited quantities.

### 3.4 Rebid behaviour

If we include full submission histories, establish an opening snapshot at a fixed cut-off. Link accepted revisions for the same delivery to the offer actually used in dispatch. A later revision can replace an earlier submission before either becomes effective.

Predict the probability and timing of a material rebid, MW shifted higher or lower, changes in declared availability, persistence of the revised configuration and the chance that other units in the same portfolio respond. Separate movements between bands from added or removed volume.

Candidate triggers include predispatch (PD) revisions, demand surprises, wind and solar changes, interconnector constraints, unexpected outages, output shortfalls at related generators, battery state of charge and regional price separation. This extends the PD washout study, which replays historical offer changes against published price sensitivities.

### 3.5 Portfolio behaviour

A unit can face the same fuel cost and an entirely different need for replacement generation. Measure how the rest of the bidding portfolio is positioned before estimating the unit’s response. Test this information against a model that sees only the unit and the wider market.

## 4. Gentailers and retail exposure

Consider a gentailer that owns generation and serves electricity customers in NSW. Would it tend to place more of the same gas unit below $300 when outages elsewhere in the portfolio leave less capacity to cover the evening peak?

### Illustrative NSW position at 18:00

| Component | Scenario A | Scenario B |
|---|---:|---:|
| Forecast retail load | 3,500 MW | 3,500 MW |
| Available coal | 3,000 MW | 2,200 MW |
| Expected renewable production | 500 MW | 200 MW |
| Available gas | 600 MW | 600 MW |
| Available battery discharge | 300 MW | 300 MW |
| Potential generation less retail load | +900 MW | −200 MW |

The difference is 1,100 MW. This simplified physical comparison ignores dispatch uncertainty, network restrictions, battery duration and hedge contracts. Neither case reveals the firm’s net financial position.

### What to measure for each portfolio

| Feature | Proposed measure |
|---|---|
| Availability ratio | Available MW relative to the portfolio’s normal capacity |
| Retail coverage ratio | Expected generation divided by estimated retail demand |
| Other-unit outages | Unavailable MW elsewhere in the same portfolio |
| Replacement capacity | Gas, hydro and storage potentially available over the shortfall window |
| Regional concentration | Dependence on generation or customers in one region |
| Cross-regional exposure | Regional imbalances in potential generation and estimated load, with transfer assumptions |
| Renewable shortfall | Expected wind and solar relative to seasonal expectations |
| Storage coverage | Discharge energy available relative to the expected peak energy requirement |
| Flexibility | MW that could change output over the relevant period |
| Competitor outages | Availability changes outside the portfolio |
| Residual supply index | Supply from all other portfolios relative to demand |

Compute the features with and without the target DUID. Excluding it helps isolate the position of the other assets. Compare the effect of losing capacity at a sister station with an otherwise comparable outage at a competitor. Similar patterns can have several explanations, so interpret the result as a predictive association.

### Three levels of evidence

| Level | Examples | Use |
|---|---|---|
| Observed | Dated customer counts, financial disclosures, registered participants and generating assets | Keep source, period, publication time and effective dates |
| Estimated | Retail MW profiles, expected generation, physical coverage | Carry error ranges and test alternative demand shapes |
| Assumed | Undisclosed power purchase agreements, swap and cap volumes, internal fuel contracts | Let the user specify scenarios and compare sensitivities |

Start with [AER retail reporting](https://www.aer.gov.au/reporting), Victorian Essential Services Commission data, [AEMO historical load profiles](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/metering-data/load-profiles) and company disclosures. Customer shares alone do not give a retailer’s five-minute consumption. Separate residential, small business and larger customer assumptions where possible, and use only publications available at the origin.

Maintain separate records for equity ownership, registered participant, actual bidding control and contractual rights to generation. Leave uncertain control relationships unresolved. Retain estimated retail exposure as a core predictor only if it improves out-of-sample performance. Otherwise keep it as a scenario input.

## 5. Conditions worth testing

| Group | Candidate variables | Initial priority |
|---|---|---|
| Demand | Regional load, daily peak, ramps, forecast revisions, temperature sensitivity | Very high |
| Renewables | Wind, utility solar, rooftop PV, past forecast errors, penetration, curtailment risk | Very high |
| Generator state | Availability, minimum load, previous output, ramps, hours running, station outages | Very high |
| Market balance | Residual demand, reserve margin, competing supply, expected scarcity duration | Very high |
| Network | Transfer forecasts, directional restrictions, outages, constraint exposure and price separation | Very high |
| Portfolio | Retail coverage, related outages, replacement generation, competitor availability | High |
| Fuel and economics | Gas, coal, exchange rates, heat rates, fuel availability and certificate prices | High |
| Calendar and history | Time, weekday, holiday, season, recent bidding, financial quarter | High |

### Residual demand and the path into the peak

Subtract the relevant utility wind and solar contribution from a consistent operational demand forecast. Rooftop PV already affects operational demand, so subtracting it again would understate the requirement. Reconcile significant non-scheduled generation across products using [AEMO’s demand definitions](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/operational-demand-data).

Measure current residual demand, the maximum over the next six hours, the daytime minimum, evening ramp, swing from minimum to peak and expected durations of negative prices and scarcity. Two identical evening peaks can follow quite different midday operating conditions.

### Imports and competing supply

**Local residual requirement = residual demand − expected net imports.** Compare NSW with strong import support from Queensland and Victoria against the same demand profile with restricted transfers. Use historical out-of-fold interconnector predictions, genuine forward forecasts or explicit scenarios. Keep the assumptions for links and regions consistent.

Remove the target DUID, then its station, then its whole bidding portfolio. Ask how tight the remaining regional supply would be in each case. Test whether the observed bidding pattern changes as the asset becomes more important to meeting demand.

### Opportunity cost and uncertainty

For hydro and storage, compare current conditions with the expected evening peak and the next 24–72 hours of prices, scarcity and renewable generation. Include reservoir inflows, initial state of charge and potential frequency control ancillary services (FCAS) opportunities. Energy preserved now may have more value later.

Also test disagreement between demand forecasts, wind and solar dispersion, recent revisions, temperature uncertainty, uncertain outage return dates and the published regional price response to an extra 100–500 MW. Short-horizon PD sensitivities could identify intervals where small changes to supply matter most.

## 6. Which models should compete?

| Method | Purpose | Order |
|---|---|---|
| Persistence | Carry forward the latest public configuration | Benchmark |
| Seasonal median | Typical curve for the DUID, season and time | Benchmark |
| K-nearest neighbours | Retrieve comparable historical days | First |
| K-medoids clustering | Choose recurring configurations represented by actual observations | First |
| CatBoost or LightGBM | Predict availability, configuration probabilities and volume adjustments | First |
| Quantile regression | Estimate conditional ranges for offered MW | High |
| Hierarchical regression | Share information across similar units, stations and portfolios | High |
| Hidden Markov models | Estimate transitions between persistent operating and bidding states | Medium |
| Functional principal components or low-rank models | Represent curves with a few shape components | Medium |
| Transformer or temporal neural network | Learn sequences of market and bidding behaviour | Later |
| Agent-based optimisation | Explore how bidding incentives might respond to structural changes | Later |

### Recommended first experiment

1. **Build a historical library.** Retain the full day of 288 five-minute observations for each unit, including the daily ladder, band volumes, maximum availability and changes of state.
2. **Identify recurring profiles.** Cluster historical curves within eligible training data. Inspect representative days before assigning labels such as minimum-load protection, normal daytime operation, high renewables, evening ramp, elevated scarcity pricing, partial availability or return from outage. Treat interpretations of intent as hypotheses.
3. **Match the forward day.** Compare residual load and VRE trajectories, fuel costs, outages, network and portfolio conditions. Learn the scaling and weights on earlier data. Display distances and flag cases with few credible matches.
4. **Estimate probabilities.** A CatBoost classifier could predict the likelihood of each recurring profile, with calibration assessed on a later, separate period.
5. **Adjust matched configurations.** Test regressions for availability, active prices and volumes. Compare this hybrid with unadjusted matching and a model that predicts the curve directly.
6. **Sample complete paths.** Preserve common shocks and dependencies across consecutive intervals, sister units, stations and portfolios. Add unit curves within each sampled path before taking percentiles. Independent draws can understate simultaneous changes.

### Example classifier output

| Configuration | Illustrative probability |
|---|---:|
| Normal operation | 15% |
| High evening demand | 35% |
| Scarcity positioning | 30% |
| Portfolio replacement | 15% |
| Derated operation | 5% |

These weights illustrate a possible output only. Class definitions would need to be mutually exclusive for this calculation. A later challenger could combine low-rank representations with sequence forecasting, following [Tang et al., Applied Energy, 2024](https://doi.org/10.1016/j.apenergy.2024.123053), who evaluated individual bid forecasts using Australian market data.

## 7. How behaviour may differ by technology

| Technology | Behaviour to investigate | Extra information |
|---|---|---|
| Black coal | Minimum load, capacity repositioning, fuel economics, outages, portfolio coverage | Station availability, coal costs and operating history |
| Brown coal | Minimum-load protection, negative pricing, limited operating flexibility | Mine and station conditions, outages |
| Combined-cycle gas (CCGT) | Commitment and sustained running | Delivered gas costs, starts, heat rates |
| Open-cycle gas (OCGT) | Starting, brief peaks and scarcity response | Gas availability and expected peak duration |
| Hydro | Water value, energy conservation and regional substitution | Reservoirs, inflows and future opportunity cost |
| Pumped hydro | Pumping opportunities, energy limits, peak discharge | Storage conditions and expected price spreads |
| Batteries | Charge and discharge thresholds, state of charge and FCAS | Energy capacity, initial charge and ancillary prices |
| Wind | Negative prices, congestion and physical availability | Wind forecasts, constraint risk and certificates |
| Solar | Negative prices, midday congestion and curtailment | Irradiance, solar forecasts and certificates |

For storage, distinguish charging willingness from discharge offers. Use separate load and generation curves with a common energy trajectory, including direction, efficiency and duration. For semi-scheduled wind and solar, retain separate observations of the offer, available resource and actual dispatch.

## 8. Which generators should we test?

Start in NSW and Queensland, then use selected Victorian units to test differences in technology. Audit dated registration, fuel, bidding control, operating status and data completeness before freezing the sample.

| Group | Initial candidates | Comparison |
|---|---|---|
| NSW coal | BW01, BW02, ER01, ER02, MP1, VP5 | Different portfolios and operating patterns |
| Queensland coal | KPP_1, STAN-1, GSTONE5, TARONG#2, CALL_B_1 | Station structures and regional conditions |
| Victorian brown coal | LOYYB1 and active Loy Yang A and Yallourn units | Low-cost units with limited flexibility |
| Gas | DDPS1, BRAEMAR1, CG1, URANQ14, SWAN_E | Different technologies and start patterns |
| Hydro | TUMUT3, UPPTUMUT, SHGEN | Water value and opportunity cost across regions |
| Batteries | WTAHB1, BHB1, TARBESS1, SWANBBF1 | Storage and volatility |
| Wind | Three large farms with different constraint exposures | Resource availability and congestion |
| Solar | Three large farms with different constraint exposures | Negative pricing and curtailment |

Score four levels separately. **DUID** tests whether the specific generator’s offers are predictable. **Station** tests whether errors offset across sister units. **Fuel type** measures total regional supply for each technology. **Portfolio** measures collective positioning under verified bidding control.

For each fuel, compare the sum of individual DUID predictions with a model trained directly on the aggregate curve. The latter may predict total MW well even when the identity of the unit supplying them is uncertain. Use identical membership and delivery intervals in the comparison.

## 9. Data sources and existing research

| Source | What it contributes |
|---|---|
| [AEMO bid data](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/yesterdays-bid) and MMSDM | `BIDDAYOFFER_D` for dispatch-effective daily prices, `BIDPEROFFER_D` for interval volumes, availability and ramps |
| Full `NEM_BIDS` submissions | Reconstruct opening snapshots and accepted revisions, then reconcile the offer used in dispatch |
| [AEMO dispatch](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/dispatch) | `DISPATCHLOAD` for unit conditions, `DISPATCHPRICE` for prices and `DISPATCHREGIONSUM` for regional balance |
| [Predispatch and P5MIN](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/pre-dispatch) | Issued prices, demand, regional conditions and transfer forecasts at eligible horizons |
| [ST PASA and MT PASA](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/market-management-system-mms-data/projected-assessment-of-system-adequacy-pasa) | Forward supply conditions and scheduled-unit availability where published |
| AEMO operational forecasts and scenario inputs | Regional demand, wind, utility solar, rooftop PV and weather assumptions, with forecast vintages |
| Interconnector forecasts, network outage schedules (NOS) and constraints | Import and export conditions, restrictions and outage exposure |
| Dated AEMO registration and corporate sources | Map DUIDs to fuel, station, market participant, controller and portfolio |
| [AEMO short-term trading market](https://www.aemo.com.au/energy-systems/gas/short-term-trading-market-sttm/data-sttm/daily-sttm-reports) and Victorian DWGM | Historical domestic gas conditions and hub price proxies |
| [World Bank commodity series](https://www.worldbank.org/en/research/commodity-markets) and exchange rates | Newcastle coal cost proxy and currency conversion |
| AER, Victorian ESC, AEMO load profiles and company reports | Customer shares, historical profiles and disclosed generation and retail context |
| User-supplied or licensed forward quotes | Forward fuel and electricity curves with delivery period and observation time |

### Work already available in this repository

| Research | What to reuse |
|---|---|
| [Rebid Mistress](../../rebid_mistress/README.md) | Accepted offers, same-delivery revisions and dispatch-effective reconciliation |
| [PD washout monitor](../../execution/pd_washouts/FORWARD.md) | Historical offer comparisons, supply shifts and sensitivities |
| [Congestion attribution](../../execution/congestion_attribution_v1/README.md) | Unit registry, fuel price history and retail share estimates |
| [Bid acquisition plan](../../execution/congestion_attribution_v1/BID_DATA_PLAN.md) | Archive layouts and bounded extraction, retaining native intervals for this study |
| [Conditional regimes](../../execution/conditional_regimes_v1/README.md) | Historical matching, joint conditions and warnings for extrapolation |
| [Long-range forecasting](../../execution/qni_vni_longrange_v1/README.md) | Forecast vintage handling and MT PASA history |

Keep this research separate from the existing interconnector models. Reuse validated inputs and utilities through a versioned feature contract. Earlier results do not establish that a particular bidding model or live forecast feed will work.

## 10. Fitting the study into 5 GB

**Measured in memory.** Three cached NEM-wide daily BIDMOVE archives were filtered to energy offers. Daily prices, interval volumes, availability, ramps and identifiers were retained across directions. The test omitted free-text rebid explanations. Each daily and interval table was encoded separately as Parquet using string columns and Zstandard compression at level 4 with PyArrow 21.0.0.

| Trading day | Original compressed archive | Filtered Parquet |
|---|---:|---:|
| 9 December 2026 | 9.68 MB | 0.67 MB |
| 10 December 2026 | 9.60 MB | 0.41 MB |
| 11 December 2026 | 9.66 MB | 0.43 MB |

Multiplying the smallest and largest unrounded daily sizes by 730 gives **0.30–0.49 GB** for two years of dispatch-effective energy offers. Three days provide a preliminary sizing check. Full rebid histories, supporting forecasts, models and temporary files need their own allowances. Start with about 24 months and consider three or more years only after measuring actual peak storage.

### Proposed allocation in decimal MB

| Category | Maximum MB |
|---|---:|
| Historical dispatch-effective bid stacks | 900 |
| Full rebid histories for selected dates and units | 400 |
| Generator dispatch and operating conditions | 450 |
| Regional demand, VRE and prices | 250 |
| Forward forecast vintages and availability | 550 |
| Network and constraint features | 250 |
| Fuel, portfolio and retail data | 100 |
| Engineered features | 400 |
| Fitted models | 300 |
| Backtest predictions and diagnostics | 350 |
| Reports and evidence | 150 |
| Temporary download and processing space | 600 |
| Unallocated contingency | 300 |
| Total hard limit | 5,000 |

Apply the 5,000,000,000-byte limit to the entire new project at peak usage. Stream one archive at a time, read compressed members in chunks, select required columns and avoid full CSV extraction. Preserve five-minute timing while encoding repeated configurations compactly. Before each write, reserve enough space for both existing files and the pending operation. Stop before a breach. Verify coverage, hashes and provenance before removing temporary files. Keep large data, fitted models and interval predictions local.

## 11. How to test forecast skill

Use chronological training, model selection, probability calibration, alert tuning and evaluation periods. Refit on expanding or rolling windows. Fit clusters, seasonal references, transformations and event thresholds only on eligible earlier observations. Freeze the rules before the final evaluation and retain out-of-sample predictions.

### Horizons and questions

| Forecast horizon | Test |
|---|---|
| Intraday | How do existing offers evolve towards dispatch? |
| Day ahead | What configuration will generators use tomorrow? |
| 2–7 days | How does the forecast respond to near-term fundamentals? |
| 8–14 days | What remains predictable beyond immediate operational forecasts? |
| 15–30 days | Which configurations recur under monthly assumptions? |
| 31–90 days | What distribution of daily patterns and extreme outcomes should we expect? |

For a calendar month, freeze an origin before the month starts. Compare distributions of complete daily profiles, peak-period depth, the number of stressed days and the duration of tight supply. Keep the monthly test separate from a sequence of newly issued day-ahead predictions.

### Benchmarks and scorecard

Compare the last publicly observable stack, the previous comparable weekday, rolling seven- and 28-day medians, a seasonal median, historical analogue matching and a simple fuel-cost rule. Include comparable AEMO forecast vintages where the same quantity is available. Public bid data arrive after the trading day, so enforce actual availability at each historical origin. See the [AEMO electricity data model](https://di-help.docs.public.aemo.com.au/Content/Data_Model/Electricity_Data_Model_Report_57.pdf#page=58).

| Metric | What to learn |
|---|---|
| Availability mean absolute error (MAE) | Was available capacity estimated accurately? |
| MW MAE at or below $0, $100 and $300 | Was negative, ordinary and elevated-price supply depth predictable? |
| MW MAE above $1,000 | Was the high-price tail correctly positioned? |
| Whole-curve distance | What is the average absolute MW error across a fixed price grid, including economically important ranges? |
| Active price-band error | Were prices carrying meaningful MW forecast correctly? |
| Configuration accuracy | Did the forecast identify the observed pattern? |
| Rebid precision, recall and false alerts | Did alerts identify material shifts without excessive false alarms? |
| Probability calibration | Did outcomes occur as often as predicted? |
| Interval coverage and width | Did forecast ranges cover the intended proportion while remaining useful? |

Report MW and share of registered capacity, sample sizes, missing observations and skill relative to the best simple benchmark on the same rows. Break results down by DUID, station, fuel, portfolio, region, horizon, season and delivery period. Select separately where evidence warrants it. Treat repeated intervals on one day as correlated. Good average errors cannot override poor tail performance, calibration or provenance.

### Difficult conditions and transfer to unseen units

Evaluate high VRE with low demand, high demand with weak wind, extreme heat or cold, coal outages, gas shocks, negative prices, elevated PD prices, QNI or VNI restrictions, regional price separation and portfolio shortfalls. Also check weekends, public holidays and structural market changes. Hold out whole units and stations to test whether fuel models generalise.

### Which features earn their place?

| Experiment | Added information |
|---|---|
| M0 | Bidding history and calendar |
| M1 | Demand and VRE |
| M2 | Generator availability and operating state |
| M3 | Fuel costs |
| M4 | Cross-regional market and network conditions |
| M5 | Physical gentailer portfolio |
| M6 | Estimated retail exposure |
| M7 | Forward prices and forecast revisions |
| M8 | All eligible inputs and their interactions |

Measure improvements as each group enters. Then remove one group at a time from the combined model. Compare on the same rows and horizons to avoid rewarding a model simply because its inputs are available on easier days.

## 12. Scenario analysis and genuine forecasts

**Conditional analysis.** Supply assumed demand, VRE, fuel prices, availability and network conditions. This estimates the shape of offers if those conditions occur. Historical runs using realised forward inputs belong in this category. Use them to study sensitivity and market structure.

**Forward evaluation.** Restrict each historical prediction to information issued and published or received by the forecast origin. Save source, product, run, issue, receipt, delivery interval, age and hashes. Use consistent vintages across regions. If historical receipt times cannot be verified, disclose the proxy and reserve live reliability claims for a prospective test. Never substitute a later actual for a missing issued forecast.

### Electricity prices create a circular dependency

Offers help determine realised prices. A model using the eventual settlement price to explain the same interval’s bid stack would have information unavailable at forecast time. Valid candidates include lagged prices, eligible PD forecasts, dated forward prices and independently generated out-of-sample price forecasts. Label explicit price assumptions as scenarios.

For a longer-term extension, predict offers, run a separately validated market-clearing model, update expected price signals and estimate the next bidding response. Check convergence and sensitivity. A regional supply curve alone cannot reproduce dispatch constraints, ramps, losses or FCAS co-optimisation.

## 13. A proposed interface

| View | What a user could do |
|---|---|
| Scenario builder | Specify forward demand, renewables, outages, fuel, transfers and portfolio assumptions |
| Bid stack explorer | Compare historical and predicted curves by DUID, station, fuel, portfolio and region |
| Historical analogues | Inspect matched dates, the differences between them and the relevance of each condition |
| Portfolio analysis | Explore generation, estimated retail coverage and replacement behaviour |
| Model laboratory | Compare benchmarks, forecast skill, uncertainty and the contribution of feature groups |

> Remove one Eraring unit, reduce NSW wind by 500 MW and restrict QNI imports by 300 MW. How do NSW coal, gas, hydro and battery offers change between 16:00 and 21:00?

Run the original day and the stressed day with common scenario draws. Change one assumption at a time, then apply all three. Display the DUIDs that account for the difference, separating the availability effect from shifts across prices and showing the interaction between assumptions. This is a proposed workflow. The figures in this document use fixed historical or illustrative values.

## 14. Research sequence

| Phase | Question and useful output |
|---|---|
| 1. Bid stack anatomy | Measure persistence in prices, volumes and availability for every DUID. Identify units where a simple baseline is hard to beat. |
| 2. Historical configurations | Catalogue recurring profiles and the market conditions associated with them. |
| 3. Historical analogues | Retrieve comparable days for forward assumptions and flag unsupported conditions. |
| 4. Predictive models | Compare statistical and machine learning candidates with the benchmarks on held-out dates. |
| 5. Portfolio research | Test whether physical portfolio information and estimated retail load improve accuracy. |
| 6. Rebid forecasting | Estimate the change from a frozen opening offer to the dispatch-effective stack. |
| 7. Forward simulation | Produce coherent daily, monthly and quarterly scenarios with uncertainty. |
| 8. Market integration | Investigate prices, regional spreads and interconnectors using a validated market-clearing model. |

Each phase should produce evidence that informs the next decision. For example, if observed configurations are highly persistent but volume shifts remain hard to predict, direct the next experiment toward availability, ramps and portfolio conditions.

## 15. Decisions before building

### Which horizon matters most?

Choose between tomorrow and the next week, a particular month in the next quarter, a season or quarter one to two years ahead, or a combination. The proposed initial scorecard runs through 90 days. Longer horizons would require an additional evaluation design and explicit forward assumptions.

### Which commercial question should lead?

- What will a particular generator offer, and is the target its opening position, final offer or the change between them?
- How much capacity will sit below selected prices?
- How tight will the supply curve be relative to demand?
- How will gentailers position their portfolios?
- What prices and regional spreads might those configurations produce?

### How explicitly should we model commercial incentives?

Start with observed behaviour. Later, test whether modelling generation costs, retail obligations, risk preferences, opportunity costs and assumed contract positions improves the forecast. Unobserved contracts and motives remain uncertain even when a scenario reproduces a historical stack.

**Recommended first question.** How predictable is each unit’s bid stack from its own observable history, and which additional inputs help on the days when it changes materially?

## Evidence and reproduction

The December check uses three local AEMO `PUBLIC_BIDMOVE_COMPLETE` files. Match daily and interval energy records by trading day, DUID, service and direction. Select GEN records, verify 288 unique interval endings from 04:05 to the following 04:00, and compare each daily vector of ten prices exactly. For units with unchanged ladders, check whether the absolute change in availability-limited MW at or below $100 reaches 50 MW in any matched interval versus 9 December. Count each qualifying unit once. The 19:00 table is an eight-unit illustration of the broader check.

The [compact evidence](evidence.json) contains the three source archive names, SHA-256 digests, file issue times, local import times, measured sizes, sample counts and selected interval values. The files were imported on 13 December. Import times cannot establish historical first receipt. No raw archives, private positions or trained models are included.

Rebuild the offline edition from the repository root with `python scripts/build_bidstack_design.py` using the repository requirements. The renderer reads this Markdown and the compact evidence, and writes the HTML and its companion manifest without downloading market data. External sources and linked repository guides require a connection. The text, charts and evidence downloads work offline.
