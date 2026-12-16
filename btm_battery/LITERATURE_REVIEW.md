# Literature and methods review: estimating behind-the-meter battery operation and DER demand response

## Scope and identification problem

Behind-the-meter (BTM) batteries sit on the customer side of the revenue meter. Distribution and transmission operators observe only net operational demand:

$$P_{\text{op}}(t) = P_{\text{gross load}}(t) - P_{\text{PV}}(t) + P_{\text{BTM, chg}}(t) - P_{\text{BTM, dis}}(t) + P_{\text{grid BESS, load}}(t) - P_{\text{WDR}}(t)$$

Separating BTM battery charge and discharge from underlying residential load, rooftop solar curtailment, utility-scale bidirectional battery units (BDU), and price-responsive commercial load is mathematically underdetermined from aggregate regional demand alone. Every research method in the literature resolves this underdetermination by introducing structural constraints: physical battery state-of-charge (SoC) dynamics, tariff and price optimisation rules, smart-meter exemplar panels, or natural-experiment capacity variation across time.

---

## Method families reviewed

### 1. Bottom-up fleet simulation (rule-based and tariff-driven)

Bottom-up engineering models simulate representative household and small-commercial load profiles paired with rooftop PV generation and battery control logic, then scale across installed regional capacity.

- **CSIRO and Green Energy Markets (GEM) for AEMO (2024, 2025, 2026).** AEMO's Electricity Statement of Opportunities (ESOO), Integrated System Plan (ISP), and Inputs, Assumptions and Scenarios Reports (IASR) rely on joint CSIRO and Green Energy Markets Consumer Energy Resources (CER) uptake and operating-profile projections. Non-aggregated profiles capture individual battery responses under flat, time-of-use (TOU), and solar-soak self-consumption tariffs using inverter kW/kWh ratios (historically near 0.40 kW/kWh, lengthening toward 3+ hours under larger post-2025 systems) and explicit round-trip efficiency losses. Aggregated profiles layer passive fleets with orchestrated VPP tranches to evaluate evening peak suppression and daytime minimum demand troughs.
- **Ratnam, Weller, Kellett, and Murray (2017).** *Residential load and rooftop PV generation: an Australian distribution network dataset*, International Journal of Sustainable Energy, 36(8), 787-806. Introduces the 300-customer Ausgrid Solar Home Electricity Dataset (30-minute separately metered general load, controlled load, and gross PV for 2010-2013 in NSW), the standard empirical basis for Australian household PV-battery rule and optimisation simulations.
- **UNSW CEEM and ACAP (Roberts et al., 2020-2023; CANVAS project).** Field analyses using South Australian VPP and Solar Analytics / Wattwatchers monitoring data (including the UNSW Energy Data Platform) quantify how residential batteries reduce evening peak imports, interact with low-voltage distribution over-voltage limits, and face export curtailment when networks apply static or dynamic operating envelopes.
- **ANU Battery Storage and Grid Integration Program (BSGIP; Shaw et al., 2021-2025).** Investigates consumer-centred VPP orchestration, CSIP-Aus smart-inverter standards, neighbourhood batteries, and the trade-off between customer backup reserve preferences (minimum SoC floors) and wholesale dispatch availability.

**Strengths:** Guarantees physical feasibility (energy conservation, SoC bounds, inverter power limits, round-trip losses), cleanly separates passive self-consumption from TOU and VPP dispatch, and extrapolates naturally as fleet capacity or P/E ratio changes.
**Weaknesses:** Sensitive to assumed household load shape, mode shares (passive vs TOU vs VPP), and unobservable consumer backup reserve settings.

### 2. Optimisation-based dispatch (linear and mixed-integer programming)

Optimisation models treat the price-exposed or VPP-aggregated sub-fleet as a rational dispatcher solving a receding-horizon or daily linear program (LP) to maximise wholesale energy arbitrage (plus optional FCAS headroom) subject to SoC continuity, efficiency, and cycle-degradation cost.

- **CSIRO and SA Power Networks (2021).** *Analysis of VPP Dynamic Network Management.* Models coordinated BTM battery dispatch under wholesale prices and dynamic distribution operating envelopes in South Australia.
- **AEMO ISP and ESOO Orchestrated CER Dispatch (2024-2025 IASR).** Co-optimises the orchestrated VPP share inside wholesale market dispatch models while leaving passive batteries on fixed solar-soak or retail-tariff rules.
- **Commercial aggregator orchestration (Tesla Autobidder, Amber SmartShift, Origin Loop, AGL VPP, Reposit).** Real-world NEM aggregators differ in objective function: wholesale-passthrough platforms (Amber SmartShift, Tesla Electric Dynamic) approximate rolling-horizon LP dispatch against live 5-minute spot prices and pre-dispatch forecasts, whereas retail event-dispatch VPPs (Origin Loop, AGL BYOB) dispatch primarily above price or peak-event triggers (for example, $300/MWh or capped annual event credits) rather than cycling on small intraday spreads.

**Strengths:** Captures anticipatory pre-charging before evening spikes, opportunistic negative-price midday charging, and SoC depletion across multi-hour heatwave events.
**Weaknesses:** Perfect-foresight LP overstates real-world capture rates because forecast errors, customer override/backup SoC floors, and retail VPP event caps dampen actual responsiveness. Rolling-horizon or forecast-damped LP with a cycle-cost hurdle corrects this upward bias.

### 3. Top-down and residual-inference methods (disaggregation and event studies)

Top-down statistical models infer hidden BTM operation from observable aggregate meter or regional operational demand traces after controlling for weather, calendar, and rooftop PV.

- **Shaker, Zareipour, and Wood (2016).** *A Data-Driven Approach for Estimating the Power Generation of Invisible Solar Sites*, IEEE Transactions on Smart Grid. Demonstrates using observable reference sites and weather covariates to infer invisible distributed generation.
- **Bu, Dehghanpour, Yuan, Wang, and Zhang (2021).** *Disaggregating Customer-Level Behind-the-Meter PV Generation Using Smart Meter Data and Solar Exemplars*, IEEE Transactions on Power Systems. Uses exemplar profiles to separate BTM generation from net load.
- **Wang et al. (2022).** *Joint Energy Disaggregation of Behind-the-Meter PV and Battery Storage: A Contextually Supervised Source Separation Approach*, IEEE Transactions on Industry Applications. Introduces physics-constrained source separation (CSSS) that couples battery SoC and efficiency constraints with weather-informed PV templates to disaggregate low-frequency smart meter net load.
- **Pan et al. (Applied Energy) and Lin, Ma, and Zhu (IEEE Transactions on Smart Grid).** Extend BTM disaggregation to unsupervised data-driven and privacy-preserving federated community-level estimation.
- **Regional demand-response event studies (NEM operational demand).** At the transmission-region level, regressing operational demand against weather (cooling and heating degree hours, humidity), calendar, rooftop PV, utility BDU load, and an interaction term between installed BTM fleet capacity and price/time-of-day tests whether evening demand drops and price-spike elasticity grow proportionally with fleet MW/MWh.

**Strengths:** Grounded directly in observed NEM operational demand; detects real behavioural shifts without imposing rigid household rules.
**Weaknesses:** Severe identification limits at regional scale. Before July 2025, BTM fleet power (0.9-1.4 GW across five regions) sat inside a 20-35 GW NEM load whose temperature noise and commercial demand response easily exceed BTM discharge. Even after the 2025-2026 Cheaper Home Batteries Program expanded NEM BTM capacity fivefold to ~5.8 GW / 20 GWh, top-down residuals can still conflate BTM battery discharge with industrial curtailment, air-conditioning saturation, and rooftop PV estimation error unless utility BDU load, WDR, and weather non-linearities are controlled explicitly.

### 4. Empirical VPP and smart-meter proxy benchmarks

Direct public telemetry at regional scale does not exist, so validation relies on published empirical benchmarks from field trials and regulator smart-meter studies.

- **AEMO NEM VPP Demonstrations Final Report (Knowledge Sharing Report #4, September 2021).** Across ~31 MW (~7,150 sites, mostly South Australia), VPPs delivered fast contingency FCAS (reaching ~3% SA market share by April 2021) and demonstrated real-time wholesale price response, but actual response during extreme price spikes and negative-price intervals was materially below nameplate MW because of SoC depletion, household load priority, and conservative contract limits.
- **AEMO Quarterly Energy Dynamics (QED) Q4 2025, Q1 2026, Q2 2026, and Q3 2026.** Using hundreds of thousands of smart meters across NEM regions, AEMO compared solar-plus-battery households against matched solar-only households during the 16:00-21:00 evening peak window. Battery households drew on average **0.7 kW less** from the grid (~73-74% reduction in net evening import), with regional averages of **0.9 kW in QLD1**, **0.7 kW in NSW1**, and **0.5 kW in VIC1 and SA1**.
- **Public interval datasets.** Ausgrid Solar Home Electricity Data (300 NSW households, 2010-2013, 30-min, public), Solar Analytics / UNSW Energy Data Platform (commercial/academic access), and AEMO VPP Demo aggregate summary profiles (published figures in KSR #1-#4).

---

## Suitability ranking given obtainable public data

| Rank | Method family | Physical consistency | Separates passive vs DR | Extrapolates to 2026-2028 fleet | Public data feasibility | Verdict for this project |
|---:|---|---|---|---|---|---|
| 1 | **M4 Calibrated hybrid** (physics bottom-up + top-down/proxy calibration) | High (exact SoC, power, efficiency) | High (explicit passive, TOU, VPP cohorts) | High (explicit capacity & P/E inputs) | High (CER + NEMWEB + Open-Meteo + AEMO QED proxies) | Primary candidate for production selection if out-of-sample tests confirm gains |
| 2 | **M2 Optimisation-based bottom-up** (damped LP for VPP + rule passive) | High (exact LP constraints) | High (explicit price-optimising VPP) | High | High | Strong benchmark for price-responsive VPP dispatch and pre-charging |
| 3 | **M1 Rule-based bottom-up** (solar-soak + TOU + threshold VPP) | High (exact step-by-step SoC) | High | High | High | Transparent, fast baseline; zero foresight leakage |
| 4 | **M3 Top-down statistical / event-study** (counterfactual demand residual x capacity) | Low (no native SoC conservation) | Partial (identifies price-spike slope, weak on passive midday soak) | Medium (linear capacity interaction) | High | Essential empirical identification check and calibration anchor, but too noisy as sole interval estimator |

---

## Verified reference list

1. Australian Energy Market Operator (AEMO), *NEM Virtual Power Plant (VPP) Demonstrations: Knowledge Sharing Report #4 (Final Report)*, September 2021.
2. Australian Energy Market Operator (AEMO), *Inputs, Assumptions and Scenarios Report (IASR) 2024 and 2025*, and *2025/2026 Electricity Statement of Opportunities (ESOO)*.
3. Australian Energy Market Operator (AEMO), *Quarterly Energy Dynamics (QED)*, Q4 2025, Q1 2026, Q2 2026, and Q3 2026 (residential solar-plus-battery smart-meter peak-reduction benchmarks and CHBP state rollups).
4. Australian Energy Market Operator (AEMO), *NEM Distributed Energy Resources (DER) Register Data Dashboard and Technical Compliance Reviews*, 2020-2026.
5. Clean Energy Regulator (CER), *Small-scale Installation Postcode Data: SGU Battery Capacity and Installations (Cheaper Home Batteries Program, July 2025-October 2026)* and *Historical Voluntary State Data for Battery Installations (2014-2025)*, cer.gov.au.
6. CSIRO and Green Energy Markets (GEM), *Small-Scale Technology Projections and DER Operating Profile Methodology Reports for AEMO*, 2024-2026; Graham, P. et al. (CSIRO), *GenCost 2024-25 / 2025-26*.
7. SunWiz, *Australian Battery Market Report 2024, 2025, and 2026*; Clean Energy Council (CEC), *Rooftop Solar and Storage Report 2025*.
8. Ratnam, E. L., Weller, S. R., Kellett, C. M., and Murray, A. T. (2017), "Residential load and rooftop PV generation: an Australian distribution network dataset," *International Journal of Sustainable Energy*, 36(8), 787-806.
9. Wang, F., et al. (2022), "Joint Energy Disaggregation of Behind-the-Meter PV and Battery Storage: A Contextually Supervised Source Separation Approach," *IEEE Transactions on Industry Applications*.
10. Bu, F., Dehghanpour, K., Yuan, Y., Wang, Z., and Zhang, Y. (2021), "Disaggregating Customer-Level Behind-the-Meter PV Generation Using Smart Meter Data and Solar Exemplars," *IEEE Transactions on Power Systems*.
11. Shaker, H., Zareipour, H., and Wood, D. (2016), "A Data-Driven Approach for Estimating the Power Generation of Invisible Solar Sites," *IEEE Transactions on Smart Grid*.
12. Lin, J., Ma, J., and Zhu, J., "A privacy-preserving federated learning method for probabilistic community-level behind-the-meter solar generation disaggregation," *IEEE Transactions on Smart Grid*.
13. Pan, K., et al., "An unsupervised data-driven approach for behind-the-meter photovoltaic power generation disaggregation," *Applied Energy*.
14. UNSW Collaboration on Energy and Environmental Markets (CEEM) / ACAP (Roberts, M. et al.), *Curtailment and Network Voltage Analysis Study (CANVAS)* and *Energy Data Platform (EDP)*, 2020-2024.
15. CSIRO and SA Power Networks (2021), *Analysis of VPP Dynamic Network Management*.
16. ANU Battery Storage and Grid Integration Program (BSGIP; Shaw, M. et al.), *Consumer-Centred VPP Frameworks and CSIP-Aus Integration*, 2021-2025.
