# Predispatch Battery Supply Add-Backs Across the National Electricity Market

*How much battery supply reaches A$300/MWh or below after each Predispatch run, by region, lead time and price regime*

**Analytical Scope Note:** Measurements cover 50 trading days in the mainland National Electricity Market (NEM), 1 November to 20 December 2026, in fixed NEM time (UTC+10). The register holds 75 scheduled batteries rated at 11,732 MW of export capacity. Of these, 59 (9,115 MW) have enough history to be measured directly. The remaining 16 batteries (2,617 MW) appear only in the Low, Central and High scenarios. Offers come from AEMO's accepted bid files, replayed at 12 lead times from the 12:30 bid gate on the previous day to dispatch. All figures for added supply measure offered export capacity. Dispatch volumes and stored energy are separate quantities.

## Executive Takeaways

- **The 13:00 day-ahead run is missing an average of 3,382 MW of evening battery supply.** When that run was made, the 59 measured batteries offered 2,739 MW at or below A$300/MWh for the 17:00 to 20:00 peak, out of 7,283 MW declared available. In dispatch they offered 6,121 MW. The median addition was 3,454 MW, with a 10th to 90th percentile range of 2,457 to 4,148 MW.
- **Lower offers account for most of the net increase.** Between the 12:30 bid gate and dispatch, declared availability changed by +65 MW, while volume at or below A$300/MWh changed by +3,373 MW.
- **Timing differs by region.** Queensland has the highest share of its addition in place 30 minutes before dispatch, at 79%. Victoria has the lowest, at 40%. Across the mainland, 1,458 MW arrives inside the final 30 minutes, too late for any run issued before then.
- **Of the peak intervals forecast above A$300/MWh, 97% cleared at or below it.** The count is 1,981 of 2,046, summed over the four regions. The other 65 cleared above it, and batteries added less in them than in the washed-out intervals of the same region (New South Wales, Victoria and South Australia).
- **The 16 batteries still outside the measured group would take the addition to 4,186 MW.** That is the Central scenario, 804 MW above the measured fleet. The Low and High scenarios give 3,690 and 5,080 MW. All of them are commissioning, so their behaviour is assumed.

## 1. How Predispatch Treats Battery Offers

Scheduled participants submit energy offers for each trading day before 12:30 on the previous day [1], [2]. A trading day runs from 04:00 to 04:00 in NEM time. Each offer sets ten price bands for the whole day. After the gate, a participant can still rebid the volume in each band and the declared maximum availability, but not the band prices [1].

The replay follows each battery's export offer through 12 lead times. Band volumes are added from the lowest price upward and capped at declared maximum availability [1], [3]. AEMO publishes unit-level offers after the trading day ends, so anyone watching a live run sees the regional price but not which batteries are holding capacity in their highest bands [4].

> [!MECHANISM]
> **Why an early run can signal scarcity without an outage.**
> At the 12:30 gate, the measured fleet declared 8,193 MW for the 17:00 to 20:00 peak and priced 4,545 MW of it (55%) above A$1,000/MWh. A Predispatch run uses that capacity only if its forecast price reaches those bands. When the same megawatts are later moved to A$300/MWh or below, supply at moderate prices rises with no change in plant or demand.

Comparing the gate with dispatch separates repricing from new availability. Declared availability went from 8,193 to 8,258 MW. Volume at or below A$300/MWh went from 2,748 to 6,121 MW, and volume above A$300/MWh went from 5,445 to 2,138 MW. Repricing of capacity that was already declared explains nearly all of the net change.

Availability is not steady in between. It fell from 8,193 MW at 12:30 to 7,283 MW at 13:00, then stood at 8,029 MW by T-6h and 8,263 MW by T-30m. Part of the addition measured from the 13:00 run is therefore availability restored after a post-gate trim. Volume at or below A$300/MWh rose between those two snapshots in Queensland (+125 MW) and fell in New South Wales (−16 MW), Victoria (−76 MW) and South Australia (−41 MW), so the starting point matters.

Results are measured from the 13:00 run unless stated otherwise, because that run's forecast price also defines the price regimes in section 4. AEMO labels a run by the end of the first half-hour it forecasts, so its files call this one the 13:30 run. Lead times from T-24h to T-5m count back from the start of each five-minute dispatch interval. The 12:30 and 13:00 snapshots are fixed times on the previous day, so their distance from delivery grows through the evening.

## 2. Two Waves of Added Supply

Added supply arrives in two parts. Wave 1 is the change between the chosen run and 30 minutes before the interval (T-30m). Wave 2 is the change from that point to the offer applied in dispatch. The split matters because later Predispatch runs pick up Wave 1 as it arrives, whereas no run issued more than 30 minutes ahead can include Wave 2.

Across the measured fleet, Wave 1 supplies 1,923 MW (57%) and Wave 2 supplies 1,458 MW (43%). Of Wave 2, 1,318 MW arrives in the last 5 minutes.

![Battery offers by price tier and lead time in the four mainland regions](charts/regional_horizon_grid.png)

*Figure 1: Battery offers by price tier at each lead time, with declared maximum availability. Measured fleet, mean MW, 17:00 to 20:00, 1 November to 20 December 2026.*

| Region | Rated MW | D-1 12:30 | D-1 13:00 | T-12h | T-6h | T-30m | Dispatch | Added after 13:00 | Wave 1 | Wave 2 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| New South Wales | 3,150 | 956 | 940 | 1,442 | 1,523 | 1,694 | 2,406 | +1,467 | +755 | +712 |
| Queensland | 2,570 | 823 | 948 | 1,399 | 1,471 | 1,603 | 1,781 | +833 | +655 | +178 |
| Victoria | 2,255 | 707 | 631 | 760 | 773 | 945 | 1,426 | +795 | +314 | +480 |
| South Australia | 1,140 | 261 | 220 | 294 | 309 | 420 | 507 | +287 | +200 | +87 |
| Mainland NEM | 9,115 | 2,748 | 2,739 | 3,896 | 4,076 | 4,662 | 6,121 | +3,382 | +1,923 | +1,458 |

*Table 1: Mean MW offered at or below A$300/MWh, 17:00 to 20:00, 1 November to 20 December 2026. Measured fleet. The last three columns are measured from the 13:00 run.*

Batteries fall into 5 behavioural groups taken from the companion rebidding study [5]. Each report reassigns them from up to 90 days of history. The tests run in the order listed below, and the first one met decides the group.

| Group | Test | Units | Rated MW | D-1 12:30 | T-12h | T-30m | Dispatch |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| FCAS-active (S4) | Largest enabled FCAS service averages at least 35% of rated MW | 10 | 705 | 20% | 38% | 54% | 66% |
| Late release (S2) | Large late releases in at least 25% of comparable evening slots | 11 | 2,244 | 1% | 26% | 34% | 90% |
| Early supply (S1) | At least 70% of its declared availability is at or below A$300/MWh by T-30m | 16 | 2,271 | 72% | 71% | 78% | 79% |
| Higher offers (S3) | At most 40% of its evening offer is at or below A$300/MWh in dispatch | 7 | 1,004 | 19% | 21% | 20% | 22% |
| Mixed offers (S5) | None of the other tests is met | 15 | 2,891 | 27% | 43% | 53% | 56% |

*Table 2: Behavioural groups in the measured fleet, and the share of rated MW each offered at or below A$300/MWh, 17:00 to 20:00, 1 November to 20 December 2026.*

The late release (S2) batteries supply most of Wave 2, 1,257 MW of 1,458 MW. They offered 1% of rated capacity at or below A$300/MWh at the 12:30 gate, 34% at T-30m and 90% in dispatch. The mixed offers (S5) batteries contribute the most between the gate and T-30m, at 761 MW. The early supply (S1) batteries had 72% in place at the gate, so they add only 7 percentage points afterwards. The higher offers (S3) batteries offer the smallest share in dispatch, at 22%.

## 3. Regional Results and Unit Concentration

A single percentage adjustment would not fit every region, because each has a different mix of batteries and relies on a few sites to a different degree. Site figures are means for the 17:00 to 20:00 peak measured from the 13:00 run, and they sum to the regional totals. Gross additions count only the sites that add supply, before netting off those that withdraw it.

### New South Wales

The 16 measured batteries (3,150 MW) add 1,467 MW after the 13:00 run, the largest addition. The 10th to 90th percentile range is 933 to 1,926 MW. The addition is split fairly evenly, with 755 MW in Wave 1 and 712 MW in Wave 2. Waratah Super Battery (WTAHB1) adds 738 MW, Orana BESS (ORABESS1) 365 MW and Liddell BESS (LDBESS1) 74 MW, together 80% of gross additions. The first of these is also the largest late mover, with 529 MW arriving after T-30m, 74% of the region's Wave 2. With 50% of gross additions at one site, an outage or a change of bidding there would remove much of the expected supply. Another 8 batteries (991 MW) are covered in section 5.

### Queensland

The 13 measured batteries (2,570 MW) add 833 MW after the 13:00 run, the second largest addition. The 10th to 90th percentile range is 508 to 1,149 MW. Wave 1 accounts for 79% of the addition, so later Predispatch runs pick up most of it. Western Downs BESS (WDBESS1 and WDBESS2) adds 193 MW, Brendale BESS (BRNDBES1) 189 MW and Ulinda Park BESS (ULPBESS1) 147 MW, together 61% of gross additions. Another 3 batteries (582 MW) are covered in section 5.

### Victoria

The 15 measured batteries (2,255 MW) add 795 MW after the 13:00 run, the third largest addition. The 10th to 90th percentile range is 425 to 1,175 MW. Wave 2 accounts for 60% of the addition, so afternoon runs still leave most of it out. Mornington BESS (MRNBESS1) adds 224 MW, Hazelwood BESS (HBESS1) 138 MW and Terang BESS (TRGBESS1) 98 MW, together 56% of gross additions. The first of these is also the largest late mover, with 167 MW arriving after T-30m, 35% of the region's Wave 2. The addition is spread widely enough that no single site decides it. Another 2 batteries (600 MW) are covered in section 5.

### South Australia

The 15 measured batteries (1,140 MW) add 287 MW after the 13:00 run, the smallest addition. The 10th to 90th percentile range is 26 to 527 MW. Wave 1 accounts for 70% of the addition, so later Predispatch runs pick up most of it. Bungama BESS (BUNGAMB1) adds 125 MW, Clements Gap BESS (CGBESS01) 44 MW and Tailem Bend 2 Hybrid Renewable Power Station (TB2B1) 25 MW, together 67% of gross additions. With 43% of gross additions at one site, an outage or a change of bidding there would remove much of the expected supply. In dispatch, 48% of the region's offered volume is still priced above A$300/MWh. Another 3 batteries (444 MW) are covered in section 5.

![Added battery supply by half-hour of the evening in four regions](charts/half_hour_evening_profiles.png)

*Figure 2: Supply added after the 12:30 gate by half-hour, split into Wave 1 and Wave 2, with the 10th to 90th percentile range of the total. Measured fleet, mean MW, 1 November to 20 December 2026.*

The addition also varies within the evening. Measured from the 12:30 gate, the mainland total is highest in the half-hour starting 20:00 (3,658 MW) and lowest at 16:00 (3,021 MW). Wave 2 ranges from 1,158 MW at 19:00 to 1,883 MW at 16:30, so a single 17:00 to 20:00 average hides part of the timing risk. The regional peaks fall at 16:30 in New South Wales (1,615 MW), 18:30 in Queensland (1,067 MW), 20:00 in Victoria (915 MW) and 19:30 in South Australia (326 MW).

## 4. Price Tiers and High-Price Forecasts

Most of the added supply is priced between A$100 and A$300/MWh. Of the 3,382 MW added after the 13:00 run, 2,188 MW (65%) lands in that middle tier and 1,194 MW at or below A$100/MWh. The middle-tier share runs from 50% in Victoria to 74% in South Australia.

![Offer share by behavioural group, and the price tier of added supply by region](charts/archetypes_and_price_tiers.png)

*Figure 3: Left: share of rated MW offered at or below A$300/MWh by group. Right: price tier of the supply added after the 13:00 run. Measured fleet, 17:00 to 20:00, 1 November to 20 December 2026.*

### Washouts and Spikes

Regimes compare two prices for every five-minute interval in the peak: the half-hourly forecast from the 13:00 run and the price that cleared in dispatch. A washout is a forecast above A$300/MWh that cleared at or below it. A spike is a forecast above A$300/MWh that also cleared above it. All other intervals are routine.

| Region | Forecast above A$300 | Evenings | Washouts | Washout rate | Spikes | Spike evenings |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| New South Wales | 504 | 20 | 480 | 95% | 24 | 1 |
| Queensland | 510 | 24 | 510 | 100% | 0 | 0 |
| Victoria | 366 | 21 | 353 | 96% | 13 | 2 |
| South Australia | 666 | 32 | 638 | 96% | 28 | 3 |

*Table 3: Five-minute intervals forecast above A$300/MWh, 17:00 to 20:00, 1 November to 20 December 2026.*

> [!CONTEXT]
> **How often high forecasts held.**
> Across the four regions, 1,981 of 2,046 intervals forecast above A$300/MWh washed out (97%). Intervals on the same evening move together, so the number of evenings is the better guide to sample size: New South Wales 20, Queensland 24, Victoria 21 and South Australia 32.

- **New South Wales**: The average addition is +1,469 MW in routine intervals, +1,506 MW in washouts and +551 MW in spikes. The median washout was forecast at A$1,178/MWh and cleared at A$156/MWh.
- **Queensland**: The average addition is +783 MW in routine intervals and +961 MW in washouts. The median washout was forecast at A$673/MWh and cleared at A$158/MWh.
- **Victoria**: The average addition is +770 MW in routine intervals, +927 MW in washouts and −45 MW in spikes. The median washout was forecast at A$691/MWh and cleared at A$128/MWh.
- **South Australia**: The average addition is +249 MW in routine intervals, +369 MW in washouts and −23 MW in spikes. The median washout was forecast at A$1,001/MWh and cleared at A$135/MWh.

![Battery offers at or below A$300/MWh by price regime in four regions](charts/regime_washout_vs_spike.png)

*Figure 4: MW offered at or below A$300/MWh at each lead time, by price regime. Measured fleet, mean MW, 17:00 to 20:00, 1 November to 20 December 2026.*

Wave 1 is larger in washouts than in routine intervals in every region that has both. That is consistent with batteries moving offers below A$300/MWh earlier when the forecast is high, although offers alone cannot show intent. Spikes had a smaller addition than washouts in every region that had any: New South Wales (+551 MW against +1,506 MW), Victoria (−45 MW against +927 MW) and South Australia (−23 MW against +369 MW). The spike sample is 6 regional evenings (1 in New South Wales, 2 in Victoria and 3 in South Australia), too few to support a separate adjustment.

> [!TAKEAWAY]
> **Reading a run that is still above A$300/MWh.**
> Later runs can already include some of the earlier additions. Use the estimate for the time remaining. Only the cleared price identifies a washout or a spike, so those two samples describe past outcomes. Neither can be selected in advance from a high forecast alone. In this window, the intervals that did clear above A$300/MWh had smaller additions than the washouts.

## 5. Commissioning and Provisional Batteries

The register lists 16 batteries outside the measured group, with 2,617 MW of rated capacity and 8,243 MWh of storage. A commissioning battery has no usable group label yet, so its Low, Central and High groups are analyst-supplied assumptions stored in the pipeline configuration rather than verified contractual disclosures.

Each of these units is scaled by its rated MW, using the offers per MW of the measured batteries in its assigned group, interval by interval. The scenario percentiles therefore keep the day-to-day variation of the measured fleet.

| Battery | Region | Status | Low / Central / High | Evidence | Rated MW | Storage MWh | Central add |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| Wellington BESS (WEBESS1) | New South Wales | Commissioning | S1 / S5 / S2 | Commercial Structure. AMPYR Australia (Bulabul / Wellington). Capacity is split between a virtual offtake, a swap and optimiser-led trading. | 300 | 600 | +77 |
| Eraring BESS 2 (ERB02) | New South Wales | Commissioning | S1 / S1 / S1 | Observed + Sister. Origin Energy (Eraring Stage 2). Shares a site and operator with ERB01, the behavioural reference. | 240 | 1,390 | +26 |
| Maryvale Solar And Energy Storage (MVSES1) | New South Wales | Commissioning | S1 / S5 / S2 | Hybrid / Peer Mix. Maryvale Solar and Energy Storage. Solar-battery hybrid with no sister battery in the register. | 172 | 409 | +44 |
| Calala BESS A2 (CABESSA2) | New South Wales | Commissioning | S5 / S2 / S2 | Commercial Structure. Equis Australia (Calala BESS A2). Merchant block using algorithmic bidding. | 150 | 300 | +133 |
| Calala BESS A1 (CABESSA1) | New South Wales | Commissioning | S1 / S1 / S5 | Commercial Structure. Equis Australia (Calala BESS A1). Backed by a long-term offtake. | 100 | 200 | +11 |
| Quorn Park Solar Hybrid (QPSFB2) | New South Wales | Commissioning | S1 / S5 / S2 | Observed Partial. Quorn Park Solar Hybrid. Small solar hybrid that sets availability close to dispatch. | 19 | 40 | +4.9 |
| LGI Mugga Lane Renewable Hybrid (MUGGALB1) | New South Wales | Commissioning | S1 / S1 / S5 | Observed Partial. LGI Mugga Lane Renewable Hybrid 1. Test volume was offered before the bid gate. | 5 | 12 | +0.5 |
| LGI Mugga Lane Renewable Hybrid (MUGGALB2) | New South Wales | Commissioning | S1 / S1 / S5 | Observed Partial. LGI Mugga Lane Renewable Hybrid 2. Test volume was offered before the bid gate. | 5 | 12 | +0.5 |
| Stanwell BESS (STABESS1) | Queensland | Commissioning | S3 / S5 / S2 | Sister Utility Portfolio. Stanwell Corporation (Stanwell BESS). Four-hour utility asset; TARBESS1 is the reference for the low case. | 300 | 1,200 | +77 |
| Woolooga BESS (WOOLES1) | Queensland | Commissioning | S5 / S2 / S2 | Observed Partial. Lightsource bp (Woolooga BESS). Commissioning volume arrived mostly inside the final 30 minutes. | 222 | 593 | +198 |
| Bluegrass Hybrid (BLUEGB1) | Queensland | Commissioning | S1 / S5 / S2 | Hybrid / Peer Mix. X-Elio (Bluegrass Hybrid). Solar-battery hybrid with no peer battery in the register. | 60 | 120 | +15 |
| Wooreen BESS (WOORB1) | Victoria | Commissioning | S1 / S1 / S5 | Observed + Commercial Structure. EnergyAustralia / Banpu JV (Wooreen BESS). Four-hour gentailer hedge backed by the Capacity Investment Scheme. | 350 | 1,400 | +38 |
| Pine Lodge BESS (PLBESS1) | Victoria | Commissioning | S1 / S5 / S2 | Observed + Commercial Structure. Valent Energy (Pine Lodge BESS). Merchant wholesale asset. | 250 | 600 | +64 |
| Tailem Bend 3 BESS (TB3B1) | South Australia | Commissioning | S3 / S5 / S2 | Sister Site. Vena Energy (Tailem Bend 3 BESS). Adjacent unit TB2B1 is the reference for the central case. | 204 | 408 | +52 |
| Summerfield BESS1 (SMFBESS1) | South Australia | Commissioning | S1 / S5 / S5 | Observed Partial. CIP / Canadian Solar (Summerfield BESS 1). Commissioning volume firmed before the final 30 minutes. | 120 | 480 | +31 |
| Summerfield BESS2 (SMFBESS2) | South Australia | Commissioning | S1 / S5 / S5 | Observed Partial. CIP / Canadian Solar (Summerfield BESS 2). Commissioning volume firmed before the final 30 minutes. | 120 | 480 | +31 |

*Table 4: Batteries outside the measured group, with the group assigned in each scenario. The Central addition is the mean MW added after the 13:00 run, 17:00 to 20:00, 1 November to 20 December 2026.*

Partial records already exist for 10 of these units. They describe only the peak intervals in which the unit was available. Quorn Park Solar Hybrid (QPSFB2) was available in 1,385 intervals and offered 0 MW at or below A$300/MWh at the 12:30 gate, 0.4 MW at T-30m and 16 MW in dispatch. Woolooga BESS (WOOLES1) was available in 497 intervals and offered 0 MW at or below A$300/MWh at the 12:30 gate, 87 MW at T-30m and 171 MW in dispatch. Bluegrass Hybrid (BLUEGB1) was available in 423 intervals but offered nothing at or below A$300/MWh.

![Added supply by region and scenario, and the largest unit contributions](charts/commissioning_scenario_impact.png)

*Figure 5: Top: mean addition after the 13:00 run by region and scenario. Bottom: Central contribution of each battery outside the measured group, with its Low to High range. MW, 17:00 to 20:00, 1 November to 20 December 2026.*

With these units included, the Central addition across the mainland is 4,186 MW, 804 MW above the measured fleet. The Low scenario gives 3,690 MW and the High scenario 5,080 MW. By region, the Central change is +298 MW in New South Wales, +290 MW in Queensland, +114 MW in South Australia and +102 MW in Victoria. Stanwell BESS (STABESS1) has the widest range of any single unit, from +14 to +267 MW. Scenario labels reflect full-peak mainland additions and do not guarantee ordered Low, Central and High values at every individual region, shorter lead time or sparse price regime.

## 6. Forward Predispatch MW Add-Back Reference Tables

Match the region and lead time of the run on screen to a row below. The row gives the supply still to arrive at or below A$300/MWh before dispatch. Later rows already exclude supply that has entered earlier runs, so rows must not be added together.

The percentiles describe single five-minute intervals in this window. They are not forecast intervals, and an evening average will usually vary less. Downloadable unit-level registers anchor additions at the 12:30 gate, whereas the headline tables below lead with the 13:00 run.

![Battery supply still to arrive at each lead time in four regions](charts/remaining_addback_curves.png)

*Figure 6: Supply still to arrive at or below A$300/MWh before dispatch, by lead time. Shaded bands are the measured fleet's P10 to P90 and P25 to P75. MW, 17:00 to 20:00, 1 November to 20 December 2026.*

### Measured Fleet

| Region | Lead time | Offered now | P10 | P50 | Mean | P90 | Wave 1 left | Wave 2 left |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| New South Wales | D-1 13:00 | 940 | +933 | +1,525 | +1,467 | +1,926 | +755 | +712 |
| New South Wales | T-24h | 1,048 | +866 | +1,403 | +1,358 | +1,807 | +646 | +712 |
| New South Wales | T-12h | 1,442 | +276 | +1,018 | +964 | +1,544 | +252 | +712 |
| New South Wales | T-6h | 1,523 | +248 | +943 | +883 | +1,439 | +171 | +712 |
| New South Wales | T-3h | 1,599 | +221 | +852 | +807 | +1,326 | +95 | +712 |
| New South Wales | T-30m | 1,694 | +113 | +740 | +712 | +1,283 | 0 | +712 |
| Queensland | D-1 13:00 | 948 | +508 | +850 | +833 | +1,149 | +655 | +178 |
| Queensland | T-24h | 1,008 | +500 | +788 | +774 | +1,056 | +595 | +178 |
| Queensland | T-12h | 1,399 | +98 | +387 | +383 | +649 | +204 | +178 |
| Queensland | T-6h | 1,471 | +42 | +318 | +310 | +578 | +132 | +178 |
| Queensland | T-3h | 1,500 | +16 | +288 | +281 | +548 | +103 | +178 |
| Queensland | T-30m | 1,603 | −13 | +180 | +178 | +371 | 0 | +178 |
| Victoria | D-1 13:00 | 631 | +425 | +802 | +795 | +1,175 | +314 | +480 |
| Victoria | T-24h | 622 | +433 | +806 | +804 | +1,161 | +323 | +480 |
| Victoria | T-12h | 760 | +300 | +662 | +666 | +1,054 | +185 | +480 |
| Victoria | T-6h | 773 | +267 | +664 | +653 | +1,030 | +173 | +480 |
| Victoria | T-3h | 788 | +261 | +641 | +638 | +985 | +157 | +480 |
| Victoria | T-30m | 945 | +158 | +499 | +480 | +737 | 0 | +480 |
| South Australia | D-1 13:00 | 220 | +26 | +295 | +287 | +527 | +200 | +87 |
| South Australia | T-24h | 246 | +56 | +271 | +261 | +448 | +173 | +87 |
| South Australia | T-12h | 294 | −11 | +234 | +213 | +404 | +125 | +87 |
| South Australia | T-6h | 309 | −1 | +210 | +198 | +372 | +110 | +87 |
| South Australia | T-3h | 326 | +7 | +190 | +181 | +344 | +93 | +87 |
| South Australia | T-30m | 420 | −17 | +70 | +87 | +222 | 0 | +87 |
| Mainland NEM | D-1 13:00 | 2,739 | +2,457 | +3,454 | +3,382 | +4,148 | +1,923 | +1,458 |
| Mainland NEM | T-24h | 2,924 | +2,365 | +3,218 | +3,196 | +3,920 | +1,738 | +1,458 |
| Mainland NEM | T-12h | 3,896 | +1,241 | +2,290 | +2,225 | +3,162 | +766 | +1,458 |
| Mainland NEM | T-6h | 4,076 | +1,083 | +2,067 | +2,044 | +2,946 | +586 | +1,458 |
| Mainland NEM | T-3h | 4,214 | +1,022 | +1,962 | +1,907 | +2,687 | +448 | +1,458 |
| Mainland NEM | T-30m | 4,662 | +662 | +1,479 | +1,458 | +2,235 | 0 | +1,458 |

*Table 5: Measured fleet of 59 batteries (9,115 MW). MW still to arrive at or below A$300/MWh, 17:00 to 20:00, 1 November to 20 December 2026.*

### Central Scenario

| Region | Lead time | Offered now | P10 | P50 | Mean | P90 | Low to High mean | Wave 2 left |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| New South Wales | D-1 13:00 | 1,328 | +1,159 | +1,810 | +1,764 | +2,305 | +1,596 to +2,091 | +813 |
| New South Wales | T-24h | 1,460 | +1,095 | +1,668 | +1,633 | +2,155 | +1,459 to +1,973 | +813 |
| New South Wales | T-12h | 1,938 | +366 | +1,203 | +1,155 | +1,826 | +1,052 to +1,408 | +813 |
| New South Wales | T-6h | 2,044 | +342 | +1,103 | +1,048 | +1,657 | +925 to +1,300 | +813 |
| New South Wales | T-3h | 2,134 | +302 | +1,004 | +959 | +1,547 | +840 to +1,205 | +813 |
| New South Wales | T-30m | 2,280 | +170 | +838 | +813 | +1,429 | +719 to +1,075 | +813 |
| Queensland | D-1 13:00 | 1,060 | +785 | +1,126 | +1,123 | +1,481 | +911 to +1,351 | +315 |
| Queensland | T-24h | 1,129 | +767 | +1,051 | +1,054 | +1,367 | +838 to +1,292 | +315 |
| Queensland | T-12h | 1,610 | +259 | +586 | +573 | +876 | +422 to +754 | +315 |
| Queensland | T-6h | 1,689 | +180 | +511 | +494 | +790 | +348 to +671 | +315 |
| Queensland | T-3h | 1,729 | +141 | +463 | +454 | +754 | +316 to +627 | +315 |
| Queensland | T-30m | 1,869 | +69 | +313 | +315 | +575 | +191 to +504 | +315 |
| Victoria | D-1 13:00 | 945 | +496 | +902 | +897 | +1,351 | +860 to +1,107 | +489 |
| Victoria | T-24h | 953 | +474 | +886 | +889 | +1,294 | +851 to +1,107 | +489 |
| Victoria | T-12h | 1,114 | +319 | +734 | +728 | +1,138 | +714 to +873 | +489 |
| Victoria | T-6h | 1,147 | +270 | +718 | +695 | +1,121 | +669 to +853 | +489 |
| Victoria | T-3h | 1,169 | +285 | +683 | +673 | +1,039 | +649 to +826 | +489 |
| Victoria | T-30m | 1,353 | +169 | +510 | +489 | +756 | +482 to +632 | +489 |
| South Australia | D-1 13:00 | 356 | +116 | +415 | +401 | +652 | +323 to +530 | +102 |
| South Australia | T-24h | 393 | +136 | +374 | +363 | +576 | +285 to +498 | +102 |
| South Australia | T-12h | 484 | +40 | +291 | +273 | +474 | +235 to +375 | +102 |
| South Australia | T-6h | 502 | +39 | +270 | +255 | +449 | +209 to +355 | +102 |
| South Australia | T-3h | 526 | +30 | +242 | +231 | +403 | +191 to +329 | +102 |
| South Australia | T-30m | 655 | −12 | +90 | +102 | +244 | +92 to +209 | +102 |
| Mainland NEM | D-1 13:00 | 3,689 | +2,989 | +4,263 | +4,186 | +5,209 | +3,690 to +5,080 | +1,719 |
| Mainland NEM | T-24h | 3,935 | +2,868 | +3,965 | +3,939 | +4,909 | +3,433 to +4,869 | +1,719 |
| Mainland NEM | T-12h | 5,147 | +1,507 | +2,806 | +2,728 | +3,914 | +2,423 to +3,410 | +1,719 |
| Mainland NEM | T-6h | 5,383 | +1,326 | +2,516 | +2,492 | +3,623 | +2,151 to +3,179 | +1,719 |
| Mainland NEM | T-3h | 5,557 | +1,255 | +2,389 | +2,317 | +3,296 | +1,997 to +2,987 | +1,719 |
| Mainland NEM | T-30m | 6,156 | +786 | +1,736 | +1,719 | +2,630 | +1,483 to +2,421 | +1,719 |

*Table 6: Central scenario for all 75 batteries (11,732 MW). MW still to arrive at or below A$300/MWh, 17:00 to 20:00, 1 November to 20 December 2026.*

## 7. Boundaries, Verification and Sources

These limits apply to every figure in the report.

1. **Offered, not dispatched**: Every figure is export capacity offered at or below a price. It is not dispatched output, and it says nothing about stored energy. A battery can offer its full rating and still run short of charge.
2. **Rolling labels are descriptive**: The study applies the groups assigned on 20 December 2026 to the whole window. A battery can retain an earlier label when current evidence is thin. Group averages do not show what a forecaster would have known on each earlier day.
3. **Network screening of label days**: Labels use up to 90 trading days, 22 September to 20 December 2026. On all of them, intervals affected by network constraints were removed before the behavioural tests.
4. **No price impact**: The replay does not clear the market again. Turning megawatts into a price change also needs the regional supply curve, interconnector limits and demand revisions.
5. **Averages can double count**: Live unit offers are not public. If a large battery has already repriced, an average add-back counts that supply twice.
6. **Season coverage**: The 50 days fall in Spring and Summer. The window holds no evenings from Autumn and Winter.
7. **Scenarios are assumptions**: Low, Central and High show what the added batteries would offer if they behaved like the measured batteries in their assigned groups. Commissioning brackets and commercial notes are analyst-supplied configuration entries rather than audited counterparty filings. They are sensitivities, not forecasts, and scenario names do not guarantee ordered values at every region, lead time or sparse price regime.

### Verification

The replay covers 177,000 unit-intervals for the measured fleet, 16:00 to 21:00, and every one has a resolved offer at all 12 lead times. Across 210,480 unit-intervals with both replayed and dispatch availability across all registered batteries, declared availability matches the dispatch record with zero mismatches. A further 3,180 unit-intervals had availability on only one side and was excluded from the availability cross-check. Where the companion study's offer tables overlap the window, the largest difference in volume at or below A$300/MWh is 0.000 MW for the offer applied in dispatch and 0.000 MW for the offer at T-30m. The group labels match the companion study's published labels for 75 of 75 units. The source ledger lists 179 input files with size and SHA-256 digest.

### Sources

- **[1]** Australian Energy Market Operator (AEMO). *Energy and FCAS Bid Validation and Band Ordering*, Markets Portal Help. <https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/Bid_convexity_and_monotonically_increasing_validation.htm>
- **[2]** Australian Energy Market Operator (AEMO). *Rebid Explanations and the 12:30 Cut-Off*, Markets Portal Help. <https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/RebidExplanation.htm>
- **[3]** Australian Energy Market Operator (AEMO). *EMMS Technical Specification: Data Model v5.3*. <https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf>
- **[4]** Australian Energy Market Operator (AEMO). *NEMWEB offer, dispatch and Predispatch files*, 22 September to 20 December 2026. <https://nemweb.com.au/Reports/CURRENT/>
- **[5]** IC Flow Forecasting. *Battery Rebidding in the NEM*, the companion study that defines the behavioural groups. Local repository.
