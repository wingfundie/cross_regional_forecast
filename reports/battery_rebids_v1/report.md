# Battery rebidding in the NEM

## When supply arrives

11 batteries with 2,244 MW of export capacity routinely shifted supply into lower price bands just before delivery. On ordinary evenings from 22 September to 20 December, they offered 31.6% of available MW at or below A$300/MWh half an hour out and 94.8% by dispatch. Availability and band prices stayed fixed across all revisions for these 35,016 unit-intervals.

Australia · Four mainland regions · 1 July to 20 December 2026 · Five-minute intervals · UTC+10 · Historical study · Built 21 December 2026

- **DUIDs with a supported pattern**  59 / 75 · 48 meet the higher stability test
- **Rated export covered**  9,115 MW · 77.7% of the study register
- **Late additions at 18:00**  1,545 MW · Median net change for S2 over 21 days
- **Spike starts flagged at T−30**  7 / 76 · Regional price above A$300/MWh

> Historical market research. A DUID is a dispatchable unit identifier. These groups describe observed offers and submission patterns. They cannot identify private contracts, software, motive or conduct. Cash estimates exclude contracts, costs and price feedback.

### The distinction persisted

With September labels fixed, the median late-release unit (S2) made a large price-band shift in 73.8% of comparable evening intervals. The early-supply group (S1) recorded 3.2%.

### Most releases came in the final five minutes

Across 25,838 sustained S2 increases with unchanged capacity and prices, 86.4% arrived in the last five minutes. The median lead was 88 seconds before the interval began.

### Waiting cost more than it earned

Holding back up to 20% of energy capacity for a price warning reduced average simulated energy value by A$1.13 per MW-day in the evening and A$21.89 over a full trading day.

[DUID register](duid_groups.csv) · [Excel workbook](../../outputs/battery-rebids-20261221-090734/Battery_rebidding.xlsx) · [Evidence and methods](evidence.zip)

The register contains the latest assessment and the earlier labels used for testing. The workbook includes regional and group supply estimates for each evening interval. All three downloads are embedded in the HTML edition.

## Keep the two layers and test the commercial story separately

The proposal gets an important distinction right. A bid submission has a timestamp and a set of offers. Two operators can submit at almost the same second while offering very different quantities. Another pair can reach the same final price distribution through different sequences of revisions. A useful classification preserves both distinctions. [Modeling and Segmenting NEM Battery Bidding Groups](https://share.gemini.google/5UYRUGaSx3ET)

For a bidirectional unit, a positive target calls for export and a negative target calls for charging. Price bands give the quantities offered at each price, subject to the declared maximum. The market operator also considers availability, ramps, frequency services and network limits. The price bands alone cannot tell us how much a battery supplied. [Energy and FCAS bid validation and band ordering](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/Bid_convexity_and_monotonically_increasing_validation.htm) [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85) [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq) [Frequency control ancillary services in the dispatch engine](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30)

| Proposal | Where the inference fails | Change used here |
| --- | --- | --- |
| Identify the algorithm | Common clocks, shared connections and reporting templates can coincide across operators. | Estimate submission families independently. Check them against historical affiliations and shifted dates. Keep names out of the labels. |
| Separate commercial and compliance rebids | A reason can mention storage while the offer also changes price-band quantities. The text cannot establish a legal purpose. | Compare accepted versions for the same delivery. Count availability, technical and band changes separately and retain overlap. |
| Classify from the final stack | A low applied price can hide a higher offer just before dispatch. A lower quantity can reflect less available MW. | Replay T−60, T−30, T−15 and the version used. Trace intermediate changes on matched deliveries. |
| Combine capture and retention into one index | The proposed score uses spike outcomes to identify the units later tested on those spikes. Near-zero or negative cash can destabilise the ratio. | Use four routine-day ranks. Test later starting storage, discharge and cash on common opportunities. Keep missing ranks unassigned. |
| Assume five distinct commercial types | Duration, region and service obligations can move offers together. A cluster cannot reveal a hedge or system protection contract. | Use observable thresholds for the register. Test soft groupings, alternative cluster counts, resamples and changes over time. |
| Validate with a classifier | Explaining a label built from the same inputs is circular. A switch can reflect commissioning or seasonality. | Measure later offers and price events. Compare against recent unit history and check errors after removing group information. |
| Turn the replay into a bid rule | Revised forecasts and the final bid are unavailable at many decision times. Holding energy has an opportunity cost. | Use dated forecast runs, constrain the energy path, and compare with both the original schedule and the same delay without a warning. |

The supplied study uses a June 2026 event as an illustration. The systematic bid replay here begins in July. June contributes prior activity for the eligibility screen only. The October cases were known when this research began. The earlier label cut prevents mechanical leakage, although the exercise remains retrospective. [Modeling and Segmenting NEM Battery Bidding Groups](https://share.gemini.google/5UYRUGaSx3ET)

The public NEMPulse catalogue supports a monthly cross-check. I could not verify a documented public endpoint giving the proposed strategy labels, private score or contract categories. The thresholds below are study choices. The analysis uses published bid rules and the regulator’s guidance to interpret changes without making compliance findings. [Rebid explanations and the 12:30 cut-off](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/RebidExplanation.htm) [Rebidding and technical parameters guidelines, October 2024](https://www.aer.gov.au/system/files/2024-10/AER%20-%20Rebidding%20and%20Technical%20Parameters%20Guidelines%20-%20updated%20October%202024_0.pdf#page=13) [Public market data API and attribution terms](https://nempulse.com.au/api) [Documented battery performance fields](https://nempulse.com.au/openapi.json)

> **Decision.** Use offer timing to identify likely revisions and recent same-time history to estimate MW. The price warnings do not justify a standing reserve. Moving a later sale forward after a warning looks better, but a single battery-day with network pressure accounts for about 91% of the apparent gain.

## The final offer hides when the volume moved

The latest register covers 22 September to 20 December 2026. S1 and S2 finish with similar shares at or below A$300/MWh. S1 generally gets there earlier. S2 often shifts quantity across the threshold during the final half-hour, while leaving the declared maximum and the price ladder unchanged at the two endpoints.

A large release means that the MW offered at or below the threshold increased by at least 20% of the matched positive maximum for the same delivery. The release rate divides those changes by comparable evening slots. T−30 means 30 minutes before the five-minute interval starts. The applied offer is the version AEMO records as used for that interval. [Tracking the offer used in dispatch](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_129.htm)

| Pattern | DUIDs | Export MW | MWh | Stable | T−30 | Applied | Releases | Cycles/day | FCAS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 Early supply | 16 | 2,271 | 6,312 | 14 | 90.0% | 90.9% | 2.0% | 0.75 | 0.0% |
| S2 Late release | 11 | 2,244 | 5,673 | 10 | 23.4% | 94.2% | 75.8% | 0.72 | 4.9% |
| S3 Higher offers | 7 | 1,004 | 1,648 | 7 | 20.1% | 23.1% | 5.6% | 0.85 | 6.5% |
| S4 FCAS-active | 10 | 705 | 1,732 | 9 | 48.3% | 53.8% | 8.8% | 0.84 | 44.8% |
| S5 Mixed offers | 15 | 2,891 | 5,583 | 8 | 60.3% | 61.9% | 7.4% | 0.74 | 4.5% |
| S0 Limited evidence | 16 | 2,617 | 8,243 | 0 | n.a. | n.a. | n.a. | n.a. | n.a. |

Capacity is summed. Operating measures are medians across units on qualifying routine days. T−30 uses the earlier declared maximum, applied uses total clipped offered MW, and releases require a matched pair. FCAS means frequency control ancillary services. Its intensity is the daily average of the largest enabled service relative to rated export MW. Missing values are shown as n.a.

The opening comparison asks a different question. It counts each available MW on deliveries where the maximum and price ladder stayed fixed through every revision. This removes changes in availability from the comparison and gives more weight to larger batteries. The timing section reports both endpoints on that common basis.

![Figure 1  ·  Evening supply before and at dispatch](charts/offer_timing.png)

AEMO offer versions and dispatch tracking for 16:00 to 21:00. Each DUID gets one vote in its group median. [Figure data](evidence/group_guide.csv)

### How the codes are assigned

After the evidence gate, apply the rules in the order below. A unit may satisfy more than one condition. The register retains the separate flags. Read the primary code with the continuous measures.

| Order | Observed condition | How to use the group |
| --- | --- | --- |
| S4 · FCAS-active | The largest enabled service averages at least 35% of rated MW. | Check service direction, energy headroom and enablement before attributing small energy offers to price expectations. |
| S2 · Late release | Large releases in at least 25% of comparable evening slots. | Use a positive late revision scenario. Check persistence through the most recent weeks and allow for unavailable MW. |
| S1 · Early supply | At least 70% of earlier maximum MW is offered at or below A$300/MWh at T−30. | Use the recent applied profile as the central estimate. Test reductions in maximum MW and low storage separately. |
| S3 · Higher offers | At most 40% of the clipped evening stack is at or below A$300/MWh at dispatch. | Run a higher-price supply scenario. Check whether price, storage and transmission constraints could explain the lower output. |
| S5 · Mixed offers | Other supported units. | Use the individual curve. The group contains units close to several different thresholds. |
| S0 · Limited evidence | One or more evidence requirements fail. | Leave out of peer estimates. Check the reason in the register before using an individual observation. |

| Code | DUIDs on 20 December | NSW | QLD | SA | VIC |
| --- | --- | --- | --- | --- | --- |
| S1 | BALB1 BBATTERY1 CHBESS1 DPNTB1 ERB01 GANNB1 KESSB1 MANNUMB1 NESBESS1 RANGEB1 RESS1 RIVNB2 SNB02 SWANBBF1 TEMPB1 WILLBES1 | 6 | 4 | 2 | 4 |
| S2 | BRNDBES1 CGBESS01 HBESS1 LGAPBS1 LIMBESS1 MRNBESS1 ORABESS1 QBYNB1 TRGBESS1 ULPBESS1 WTAHB1 | 4 | 2 | 2 | 3 |
| S3 | BLYTHB1 BOWWBA1 CAPBES1 CBWWBA1 HPR1 TARBESS1 TIB1 | 1 | 1 | 5 | 0 |
| S4 | ADPBA1 BUNGAMB1 HVWWBA1 LBB1 LVES1 MREHA3 PIBESS1 SMTHBES1 WALGRV1 WANDB1 | 2 | 1 | 4 | 3 |
| S5 | BHB1 BRDDBES1 BULBES1 DALNTH1 GREENB1 LDBESS1 MLB01 MREHA1 MREHA2 NESBESS2 SNB01 TB2B1 VBB1 WDBESS1 WDBESS2 | 3 | 5 | 2 | 5 |
| S0 | BLUEGB1 CABESSA1 CABESSA2 ERB02 MUGGALB1 MUGGALB2 MVSES1 PLBESS1 QPSFB2 SMFBESS1 SMFBESS2 STABESS1 TB3B1 WEBESS1 WOOLES1 WOORB1 | 8 | 3 | 3 | 2 |

S0 covers eight units still below the prior activity requirement, three with no open day, three with short histories and one each with thin daytime load or matched revision data. A new or little-used battery can enter this category even if its first few days look distinctive.

[Group membership by region](evidence/region_groups.csv) · [Unit eligibility and storage checks](evidence/unit_coverage.csv)

### Price bands, charging and energy use

The five export bands separate offers up to A$100/MWh, the next A$200, the next A$700, the remaining higher prices and the top tier. The top tier starts at the greater of A$15,000/MWh and 90% of the highest price in the unit’s own ladder. This definition avoids treating a modest maximum bid as a market ceiling. It does not establish that a high offer is unavailable.

![Figure 2  ·  Composition of the clipped evening stack](charts/price_bands.png)

AEMO energy offers. Each band is an equal-unit mean of within-unit volume shares. A group mean can differ from the median applied share above. [Figure data](evidence/strategy_membership.csv)

| Group | Buy ≥ $50 | Daytime charge | Evening export | Storage at 16:00 | At 20:00 | Storage sample | Late removals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 14.4% | 65.8% | 73.4% | 76.7% | 30.0% | 13 / 16 | 1.7% |
| S2 | 21.9% | 61.8% | 48.5% | 81.3% | 45.2% | 8 / 11 | 0.3% |
| S3 | 5.9% | 58.1% | 54.0% | 81.7% | 52.6% | 5 / 7 | 4.4% |
| S4 | 13.5% | 63.9% | 40.4% | 79.0% | 45.8% | 6 / 10 | 3.3% |
| S5 | 15.2% | 67.4% | 60.3% | 85.4% | 53.0% | 12 / 15 | 2.1% |

The buy measure uses MW bid at A$50/MWh or more from 10:00 to 15:00, divided by rated charging MW. Daytime charge and evening export are fractions of estimated daily energy in the corresponding window. A late removal is the reverse of a release. Storage medians use only supported traces.

![Figure 3  ·  How charging and export differ across the day](charts/day_clock.png)

Matched five-minute offers and dispatch records grouped into half-hours starting at the displayed time. Averages use nameplate MW and include open and closed periods where the directional screen permits them. [Figure data](evidence/group_half_hours.csv)

The median S3 battery cycled 0.85 times per routine day, compared with 0.75 in S1. High evening offers can coexist with substantial daily discharge. The group has 5 of its 7 units in South Australia, which makes geographic matching important.

[Daily profiles by DUID](evidence/duid_half_hours.csv) · [Detailed latest profiles](evidence/current_profiles.csv)

## Check the individual battery behind each group

Search by DUID, site or participant and select a row to inspect the unit. The headline measures use the latest 90 days. The event comparison uses the 30 September label. Switch the chart between the September sample, the later test and the latest 90 days. Timing families beginning with E are estimated separately from the offer codes.

The [offline explorer](index.html#units) shows bids, available MW, discharge, storage quality and the evidence behind each DUID. The tables below list the same memberships.

Stability measures how often a classification survives resampling and alternative rule choices within its own window. A stable December label can differ from a stable September label. For S0, any measured values are descriptive and carry no primary classification.

### View the original membership used to evaluate later outcomes

| Group | DUIDs on 30 September | MW |
| --- | --- | --- |
| S1 | CHBESS1 DPNTB1 ERB01 GREENB1 KESSB1 LIMBESS1 MANNUMB1 MLB01 MREHA1 MREHA2 MREHA3 NESBESS1 NESBESS2 RANGEB1 RESS1 RIVNB2 SNB01 SNB02 SWANBBF1 | 3,315 |
| S2 | BBATTERY1 BRNDBES1 CGBESS01 HBESS1 ORABESS1 PIBESS1 TRGBESS1 ULPBESS1 WTAHB1 | 1,990 |
| S3 | BLYTHB1 BOWWBA1 CAPBES1 CBWWBA1 DALNTH1 HPR1 TARBESS1 VBB1 WDBESS1 WDBESS2 | 1,594 |
| S4 | ADPBA1 BULBES1 BUNGAMB1 HVWWBA1 LBB1 LVES1 QBYNB1 SMTHBES1 TB2B1 WALGRV1 WANDB1 | 571 |
| S5 | BALB1 BHB1 BRDDBES1 GANNB1 LDBESS1 TIB1 | 1,035 |
| S0 | ERB02 LGAPBS1 MRNBESS1 PLBESS1 QPSFB2 SMFBESS1 SMFBESS2 STABESS1 TB3B1 TEMPB1 WILLBES1 WOOLES1 WOORB1 | 2,435 |

[Group transitions](evidence/transitions.csv) · [Weekly label history](evidence/membership_persistence.csv) · [Rolling unit measures](evidence/strategy_history.csv)

## Use a distribution for late supply

In the interval ending at 18:00 from 30 November to 20 December, the 11 S2 units added a median 1,545 MW at or below A$300/MWh between T−30 and dispatch. The 10th and 90th percentiles were 663 and 2,001 MW. This is a historical distribution over 21 days. Availability changes, closures and offsets between units are included.

| At 18:00 | DUIDs | Rated MW | T−30 median | Applied median | Net P10 | Net P50 | Net P90 | Mean net |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NSW1 | 16 | 3,150 | 1,435 | 2,412 | 159 | 858 | 1,323 | 788 |
| QLD1 | 13 | 2,570 | 1,490 | 1,629 | −63 | 191 | 391 | 185 |
| SA1 | 15 | 1,140 | 264 | 389 | −19 | 66 | 224 | 97 |
| VIC1 | 15 | 2,255 | 690 | 1,186 | 255 | 496 | 760 | 531 |
| S1 | 16 | 2,271 | 1,777 | 1,699 | −90 | 0 | 44 | −9 |
| S2 | 11 | 2,244 | 410 | 2,169 | 663 | 1,545 | 2,001 | 1,410 |
| S3 | 7 | 1,004 | 130 | 120 | −20 | 0 | 9 | −1 |
| S4 | 10 | 705 | 311 | 370 | −48 | 50 | 217 | 81 |
| S5 | 15 | 2,891 | 1,260 | 1,375 | −124 | 137 | 377 | 119 |

All volume columns are MW. Each row sums the units within that region or pattern on each date before the percentiles are calculated. The first four rows and last five describe the same fleet. The median of the daily changes can differ from the difference between the two medians.

![Figure 4  ·  Distribution of late changes in offered MW](charts/late_supply.png)

AEMO offer history for the 59 supported units. These are five-minute interval ends. Each band spans the middle 80% of the 21 daily changes. A negative value means volume left the price range. [Figure data](evidence/supply_reference.csv)

For a historical scenario, choose one region and delivery interval and use its daily distribution. If the starting value already contains the typical applied amount, adding the late movement again double counts it. A public user generally sees unit-level revisions after delivery. The earlier stack in this replay measures historical behaviour. It was unavailable as a live competitor feed. [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/) [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/)

### How much depends on two NSW batteries?

WTAHB1 and ORABESS1 are the two largest S2 units by rated export MW. They contributed 777 MW of the group’s 1,410 MW average net increase at 18:00, or 55.1%. Across all 60 evening slots their combined share was 51.1%.

![Figure 5  ·  Each day’s late addition with and without the two largest units](charts/supply_concentration.png)

AEMO energy offers. The vertical distance measures the combined contribution of WTAHB1 and ORABESS1. On 3 December they removed 140 MW from the price range. On 4 December their net change was zero. [Figure data](evidence/s2_changes.csv)

| Omitted at 18:00 | DUIDs left | Rated MW left | Mean net | Net P10 | Net P50 | Net P90 | Std. dev. |
| --- | --- | --- | --- | --- | --- | --- | --- |
| None | 11 | 2,244 | 1,410 | 663 | 1,545 | 2,001 | 553 |
| WTAHB1 | 10 | 1,394 | 880 | 477 | 901 | 1,232 | 262 |
| ORABESS1 | 10 | 1,829 | 1,162 | 486 | 1,306 | 1,648 | 450 |
| Both | 9 | 979 | 632 | 457 | 675 | 817 | 148 |

Summing the other nine batteries on each of the same 21 days gave a median increase of 675 MW. The middle 80% ran from 457 to 817 MW. For an evening supply estimate, model the two large units separately and add the remaining units only once. These totals hold all other offers fixed. They cannot predict how the market would have responded to an outage.

All changes and sample standard deviations are in MW. The downloads repeat these calculations at every evening interval and omit each of the 11 units in turn.

[Supply without selected units](evidence/s2_sensitivity.csv) · [Five-minute unit medians and quartiles](evidence/evening_reference.csv)

## Measure the revision that persisted

AEMO records both directions for a bidirectional unit. Pairing the two directions gave 3,287,159 distinct energy submissions. Of these, 2,064,085 were rebids during the trading day. The analysis compares each accepted version with the preceding one across deliveries that were still in the future, including versions later superseded. [Energy and FCAS bid validation and band ordering](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/Bid_convexity_and_monotonically_increasing_validation.htm) [Rebid explanations and the 12:30 cut-off](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/RebidExplanation.htm) [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/)

| What changed | Messages | Share | Mentioned storage | Mentioned price | Used in dispatch |
| --- | --- | --- | --- | --- | --- |
| Bands plus other | 1,109,840 | 53.8% | 463,488 | 447,487 | 1,106,503 |
| Bands only | 391,819 | 19.0% | 110,374 | 209,358 | 383,621 |
| Availability only | 271,596 | 13.2% | 132,933 | 5,263 | 266,484 |
| Availability and technical | 140,969 | 6.8% | 90,118 | 3,285 | 125,112 |
| No forward change | 139,164 | 6.7% | 109,964 | 3,232 | 138,060 |
| Technical only | 10,697 | 0.5% | 7,244 | 88 | 10,221 |

Of 391,819 band-only messages, 110,374 mentioned storage and 209,358 mentioned price. One message can mention both. A pure quantity change can reflect physical limits. The free text and a category code cannot by themselves establish a commercial or compliance reason. [Rebidding and technical parameters guidelines, October 2024](https://www.aer.gov.au/system/files/2024-10/AER%20-%20Rebidding%20and%20Technical%20Parameters%20Guidelines%20-%20updated%20October%202024_0.pdf#page=13)

875,114 intraday messages moved at least 20% of the same positive maximum across A$300/MWh in either export direction on at least one forthcoming delivery. 563,822 touched a delivery starting less than 30 minutes later. Those counts are messages. One message can change many deliveries, and repeated messages can change a single delivery.

[Revision anatomy](evidence/message_types.csv) · [Arrival relative to the gate](evidence/arrival_counts.csv) · [Message counts by unit](evidence/unit_message_counts.csv)

### Every intervening version matters

The within-interval check expands 504,602 matched paths across all evening slots and high-price intervals in the study. It starts at T−30 and follows accepted versions up to the version AEMO actually used. If the increase was reversed, time runs from the final crossing that remained above the 20% threshold. A later unrelated update leaves that crossing time unchanged.

| Group | Matched | Constant throughout | Releases | Release rate | Median lead | Last 5 min | Last 1 min | Reversed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 47,871 | 47,348 | 1,443 | 3.0% | 10:41 | 32.5% | 1.1% | 472 |
| S2 | 35,690 | 35,016 | 25,838 | 73.8% | 1:28 | 86.4% | 3.1% | 149 |
| S3 | 22,534 | 22,470 | 1,548 | 6.9% | 7:36 | 43.2% | 0.3% | 994 |
| S4 | 35,019 | 34,497 | 7,883 | 22.9% | 1:27 | 78.0% | 3.7% | 955 |
| S5 | 52,337 | 51,812 | 4,624 | 8.9% | 8:03 | 40.6% | 0.8% | 1,186 |

Latest routine evenings. These rates pool deliveries, so busy units have more weight than in the group medians. The stricter test requires the same positive maximum and price ladder throughout. Lead is minutes and seconds before interval start. Reversed counts paths that crossed the threshold and finished below it. The two final time windows overlap.

| Group | Latest T−30 | Applied | Change, points | Later matches | T−30 | Applied | Change, points |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 87.9% | 88.5% | +0.6 | 58,722 | 76.2% | 78.3% | +2.1 |
| S2 | 31.6% | 94.8% | +63.2 | 28,470 | 31.2% | 94.2% | +63.0 |
| S3 | 27.1% | 28.2% | +1.1 | 29,803 | 39.8% | 41.1% | +1.3 |
| S4 | 56.8% | 72.9% | +16.1 | 30,400 | 50.3% | 71.2% | +20.9 |
| S5 | 59.6% | 61.9% | +2.3 | 13,718 | 50.1% | 51.5% | +1.3 |

Both shares divide the sum of offers at or below A$300/MWh by exactly the same sum of available MW. The second comparison gives counts of matched deliveries over 1 October to 20 December using the original September labels. Both windows include small shifts and reductions as well as large releases.

For S2, 674 paths passed the endpoint test but had an intervening availability or ladder change. Excluding those paths barely changed the pooled release rate, from 73.82% to 73.79%. Half the surviving increases became persistent with 88 seconds or less to go. An additional update followed the sustained increase in 13.5% of cases.

![Figure 6  ·  When a large increase became persistent](charts/release_clock.png)

Each curve includes only sustained releases on routine evenings with no change in the price ladder or declared maximum. The steps use 30-second bins. The table uses exact seconds and includes the window boundary. S1 has far fewer releases than S2. [Figure data](evidence/release_distribution.csv)

| S2 DUID | Region | MW | Clean matches | Releases | Rate | Lead P25 | Median | P75 | Last 5 min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QBYNB1 | NSW1 | 10 | 1,494 | 1,279 | 85.6% | 1:08 | 1:16 | 1:22 | 93.0% |
| BRNDBES1 | QLD1 | 205 | 3,525 | 2,495 | 70.8% | 1:10 | 1:18 | 1:26 | 82.0% |
| HBESS1 | VIC1 | 150 | 3,982 | 3,552 | 89.2% | 1:16 | 1:23 | 1:28 | 93.2% |
| ORABESS1 | NSW1 | 415 | 3,891 | 2,608 | 67.0% | 1:19 | 1:26 | 1:35 | 80.1% |
| LIMBESS1 | NSW1 | 50 | 3,027 | 1,096 | 36.2% | 1:20 | 1:27 | 6:28 | 69.3% |
| CGBESS01 | SA1 | 60 | 2,979 | 2,259 | 75.8% | 1:21 | 1:27 | 1:33 | 90.7% |
| ULPBESS1 | QLD1 | 155 | 3,891 | 2,743 | 70.5% | 1:23 | 1:31 | 1:38 | 83.1% |
| TRGBESS1 | VIC1 | 100 | 3,832 | 3,062 | 79.9% | 1:25 | 1:31 | 1:37 | 89.7% |
| WTAHB1 | NSW1 | 850 | 4,131 | 3,339 | 80.8% | 1:26 | 1:32 | 1:38 | 86.3% |
| LGAPBS1 | SA1 | 9 | 1,199 | 1,120 | 93.4% | 1:28 | 1:34 | 1:37 | 97.8% |
| MRNBESS1 | VIC1 | 240 | 3,065 | 2,285 | 74.6% | 1:30 | 1:35 | 1:41 | 82.5% |

A lead of 1:30 means 90 seconds before delivery. Quartiles describe the observed timing of completed increases. Visibility in the later market archive does not make an individual bidder’s action visible to others at that time.

[Release timing by DUID](evidence/release_units.csv) · [All-version sensitivity](evidence/release_summary.csv) · [Lead distribution in 30-second bins](evidence/release_distribution.csv) · [Reconstruction checks](evidence/release_audit.csv)

## The labels survive a later test, but individual units change

The first 90-day window ran from 3 July to 30 September. Removing each region’s days above A$300/MWh left 55 units with sufficient history. The next table keeps those original groups fixed and recalculates the same measures on ordinary days from 1 October to 20 December. Every one of the 55 again met the evidence requirements.

| 30 Sep group | Units | Earlier releases | Later releases | Later T−30 | Later applied | Later FCAS | Later cycles/day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 19 | 1.4% | 3.2% | 77.1% | 78.6% | 0.3% | 0.77 |
| S2 | 9 | 68.5% | 73.8% | 22.6% | 95.2% | 6.5% | 0.85 |
| S3 | 10 | 7.1% | 6.0% | 30.7% | 32.4% | 2.8% | 0.84 |
| S4 | 11 | 11.6% | 8.7% | 47.1% | 54.8% | 43.6% | 0.80 |
| S5 | 6 | 3.3% | 1.3% | 60.3% | 61.8% | 2.3% | 0.74 |

The late-release median remained high even after shifting the measurement window. S2’s middle half ranged from 71.2% to 79.3%. For S1 the same range was 1.9% to 9.3%. This supports the distinction between earlier and later offering.

[Retest by original group](evidence/assignment_retest.csv) · [Retest by original DUID](evidence/assignment_retest_units.csv)

Reapplying the rules on 20 December returned the same label for 35 of the original 55 and a different label for 20. Four more units gained enough history. LGAPBS1, LIMBESS1, MRNBESS1, QBYNB1 entered S2. BBATTERY1 moved from S2 to S1 and PIBESS1 from S2 to S4.

Mornington, MRNBESS1, moved from 0.0% to 78.5% releases around the week of 9 October. Its pre-change history was too thin for a primary September label. BBATTERY1 moved from 88.9% to 9.5% around 7 August. A rolling 90-day label responds more slowly than an abrupt change in weekly behaviour.

![Figure 7  ·  Contrasting changes in weekly offer timing](charts/week_changes.png)

Weekly routine observations from the reconstructed energy offers. Changes are fitted retrospectively. A line break reflects missing support. A date does not identify a vendor switch or a contract rollover. [Figure data](evidence/weekly.csv)

A penalised search identified 40 offer changes and 19 submission changes. Of these, 23 and 12 respectively persisted under the alternative penalties. The search minimises within-segment variation in weekly measures with at least three weeks per segment. These are candidate changes. Overlapping windows, commissioning and seasonal shifts can all contribute.

### Stability inside a window

At the latest cut, 48 units were stable, 5 moderate and 6 sensitive. The sensitive names are DALNTH1, GREENB1, NESBESS2, SNB01, TB2B1, WILLBES1. Stable requires at least 45 qualifying days, the same assignment in 85% of 100 circular week-block resamples and 80% agreement across 15 rule variations. Moderate requires at least 65% on each agreement measure.

Lowering the early-supply threshold from 70% to 60% retained 86.4% of the codes. Moving the earlier snapshot to 60 minutes retained 91.5%. Changing the large-move threshold from 20% to either 10% or 30% left every latest primary code intact.

[Potential breaks and before-and-after measures](evidence/change_candidates.csv) · [Rule and lead sensitivity](evidence/sensitivity.csv) · [Resampling frequencies](evidence/group_resampling.csv)

## Most spikes began without a 30-minute warning

Across the four mainland regions from 1 October to 20 December 2026, 503 regional five-minute prices exceeded A$300/MWh on 31 trading dates. Group successive exceedances in each region until the gap exceeds an hour. That leaves 76 episode starts. A price forecast above the same threshold flags a start. An unwarned start can still be anticipated by a participant using other information.

| Region or interval start | Slots > $300 | Dates | Starts | No T−30 flag | Mapped starts | Slots > $1,000 | Peak $/MWh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mainland | 503 | 31 | 76 | 69 | 55 | 28 | 23,200.00 |
| NSW1 | 123 | 7 | 13 | 12 | 11 | 13 | 23,200.00 |
| QLD1 | 21 | 3 | 6 | 5 | 6 | 0 | 860.05 |
| SA1 | 301 | 26 | 43 | 39 | 27 | 14 | 23,200.00 |
| VIC1 | 58 | 11 | 14 | 13 | 11 | 1 | 11,195.54 |
| 04-10 | 96 | 20 | 25 | 21 | 19 | 11 | 23,200.00 |
| 10-16 | 154 | 15 | 17 | 17 | 10 | 15 | 23,107.00 |
| 16-21 | 135 | 10 | 15 | 13 | 11 | 0 | 989.09 |
| 21-04 | 118 | 9 | 19 | 18 | 15 | 2 | 11,195.54 |

Each region and time slice is a separate cut of the same observations. Dates and episodes overlap across rows. Mapped means that every marginal constraint has a known equation version for that time. Each DUID must still pass the export-direction screen.

The forecast tests count missed starts and false positives on all 93,312 regional intervals. Predispatch supplies a day-ahead half-hour price. P5 supplies a five-minute price for the same delivery at each later cut. A signal can be useful during an episode and still arrive too late to anticipate its start.

| Threshold | Forecast | Alerts | Correct | False | Missed | Recall | Precision | Starts warned |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A$300 | Day ahead | 10,788 | 211 | 10,577 | 292 | 41.9% | 2.0% | 18 / 76 |
| A$300 | T−30 | 649 | 236 | 413 | 267 | 46.9% | 36.4% | 7 / 76 |
| A$300 | T−15 | 649 | 258 | 391 | 245 | 51.3% | 39.8% | 12 / 76 |
| A$300 | T−5 | 611 | 288 | 323 | 215 | 57.3% | 47.1% | 16 / 76 |
| A$1,000 | Day ahead | 3,924 | 3 | 3,921 | 25 | 10.7% | 0.1% | 0 / 11 |
| A$1,000 | T−30 | 74 | 7 | 67 | 21 | 25.0% | 9.5% | 0 / 11 |
| A$1,000 | T−15 | 58 | 10 | 48 | 18 | 35.7% | 17.2% | 0 / 11 |
| A$1,000 | T−5 | 47 | 9 | 38 | 19 | 32.1% | 19.1% | 0 / 11 |

At T−30, 236 exceedances were correctly flagged, but only 7 were episode starts. 413 signals were false positives. No forecast cut flagged the first interval of any of the 11 episodes above A$1,000/MWh at that higher threshold. A lower threshold could still give some warning. No interval in the 16:00 to 21:00 window exceeded A$1,000/MWh.

The network screen removes every unit when an equation cannot be resolved at an interval. It leaves 292 of 503 spike intervals and 49 of 69 unwarned starts before unit-specific exclusions. December contributes all the unresolved equations. The resulting sample underrepresents South Australia and some very high prices. [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq)

[Support and exclusions](evidence/event_support.csv) · [Forecast accuracy by region and lead](evidence/warning_full.csv) · [All episode starts](evidence/onset_warnings.csv) · [All high-price intervals](evidence/event_warnings.csv)

## Higher routine offers did not predict more output at surprise starts

The proposal predicts that a battery saving energy for unexpected prices will enter spikes with more stored energy and earn a premium. A single interval cannot tell us the operator’s objective. We can test whether these units held more energy, supplied more at the start and earned enough over the day to cover ordinary losses. At unwarned starts, the dispatch estimate for S3 was 12.9 percentage points below S1 on 18 matched dates.

These comparisons use the September classifications. First average within group at each common region, date and five-minute delivery. Then average matched differences within region and trading date, giving each region-date one vote. The duration check also requires a common duration band below 1.5 hours, 1.5 to below 3 hours, or at least 3 hours.

![Figure 8  ·  Discharge relative to early-supply units](charts/matched_output.png)

AEMO dispatch replay. Differences use the first price above A$300/MWh without a T−30 warning. Bars are 95% intervals from 3,000 resamples of complete trading dates, retaining all regions on each draw. [Figure data](evidence/matched_event_tests.csv)

| Contrast | Dates | Output | 95% range | Days matched by h | Output by h | 95% range | Entry storage | SOC dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S2 vs S1 | 19 | −7.6 | −17.6 to +2.4 | 19 | −4.9 | −16.4 to +6.4 | −11.3 | 13 |
| S3 vs S1 | 18 | −12.9 | −21.6 to −4.8 | 16 | −13.6 | −25.4 to −2.7 | +4.4 | 16 |
| S4 vs S1 | 21 | −4.1 | −10.2 to +2.5 | 19 | +0.4 | −6.8 to +7.7 | −1.9 | 21 |
| S5 vs S1 | 21 | −19.5 | −28.1 to −12.2 | 10 | −4.9 | −12.2 to +1.4 | −11.3 | 18 |

All differences are percentage points. Output is estimated export MWh divided by rated MW times one twelfth of an hour. Entry storage is the initial state of charge (SOC) divided by energy capacity. Storage requires its own quality screen. The duration comparison can change both the matched sample and the estimate.

The duration check leaves the dispatch estimate for S3 negative. That result is sensitive to which units have complete four-second measurements, as the next section shows. The S5 difference shrinks sharply and its range crosses zero. At prices above A$1,000/MWh, S3 and S1 have just 4 common dates. Results at that level are descriptive. No interval is shown for fewer than eight distinct dates, and the many contrasts are exploratory.

### A high price per exported MWh can coexist with low output

| Group | Unit slots | Dates | Discharge | Entry SOC | T−30 / MW | Applied / MW | A$ / export MWh | A$ / exposed MWh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 649 | 25 | 12.8% | 42.6% | 17.3% | 13.9% | 1,123.8 | 144.2 |
| S2 | 460 | 22 | 9.3% | 25.7% | 10.2% | 11.2% | 1,469.8 | 137.0 |
| S3 | 684 | 22 | 6.3% | 33.1% | 4.1% | 6.3% | 314.6 | 19.7 |
| S4 | 918 | 26 | 16.0% | 47.0% | 10.9% | 11.8% | 767.1 | 122.7 |
| S5 | 312 | 25 | 8.1% | 28.1% | 5.9% | 5.0% | 848.0 | 69.1 |

This table pools screened observations above A$300/MWh, including later intervals. Each group faces a different mix of prices. The two values divide the same estimated net spot cash, including charging, by estimated discharge MWh or all rated exposure MWh. A large number in the first column can reflect very little energy sold. Neither measure is a realised sale price.

The same battery also supplies a control. At unwarned starts, estimated output averaged 15.1% against 5.9% for the same unit and time on earlier ordinary days. Requiring the same 25-point starting storage band at T−30 gave 13.0% against 4.2% across 369 observations. Each reference needs 12 earlier examples. The fleet can respond to a spike even when higher-offer units do not outperform their peers.

[Screened, mapped and unrestricted results](evidence/event_group_results.csv) · [Same-unit controls](evidence/clock_control_tests.csv) · [Profiles around the first interval](evidence/event_paths.csv) · [DUID event evidence](evidence/event_observations.csv)

## Check the discharge estimate against four-second readings

A five-minute dispatch target can overstate or understate power through the interval. AEMO publishes four-second measurements for Frequency Performance Payments (FPP) on the following day. The check covers all 31 high-price dates in the later sample. The measurements play no part in assigning the groups, setting thresholds or choosing a forecast. [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85) [Four-second FPP measurements and quality flags, electricity data model 5.5](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM55_Apr2025/EMMS_DMv5.5_Apr25.pdf#page=60) [Next-day frequency performance data, including unit MW](https://nemweb.com.au/Reports/CURRENT/FPPDAILY/) [Archived next-day frequency performance files](https://nemweb.com.au/Reports/ARCHIVE/FPPDAILY/)

Of 9,045 unit-intervals, 6,848 had matching identifiers and all 75 readings in good condition. The comparison requires the same DUID and participant, the latest available version, a distinct reading every four seconds from second 4 through second 300, and a good quality flag on every reading. No incomplete five-minute average is used. At unwarned starts, 86.7% of the screened observations with September labels passed.

On 25 November AEMO reported an FPP interruption from 13:00 and a return to normal operation from 19:55. The two next-day files lack 14 relevant interval ends, affecting 252 unit-intervals. The first file matched its weekly archive member by name, size and checksum. Elsewhere 111 unit-intervals lacked a direct match and 1,834 failed the power or quality test. No further rows were lost to participant mismatches or incomplete sets of timestamps. [Market notice 146658, interruption to the FPP system on 25 November](https://nemweb.com.au/Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146658) [Market notice 146659, restoration of FPP processing](https://nemweb.com.au/Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146659)

| Sample | Passed / slots | Coverage | Dates | Ramp export | Measured export | Mean abs. gap |
| --- | --- | --- | --- | --- | --- | --- |
| All registrations | 6,848 / 9,045 | 75.7% | 31 | 12.1% | 12.4% | 1.25 |
| Screened, fixed labels | 2,499 / 3,023 | 82.7% | 26 | 10.4% | 10.7% | 1.26 |
| Unwarned starts | 484 / 558 | 86.7% | 21 | 11.8% | 12.1% | 1.26 |
| Above A$1,000 | 154 / 171 | 90.1% | 7 | 11.5% | 12.3% | 2.48 |

The last two rows are subsets of the screened September cohort. For each reading, positive MW times four seconds estimates export, and negative MW gives charging separately. Divide the sums by 3,600 to obtain MWh. Both export columns use the same complete observations and the same total rated energy exposure. The last column is the mean absolute difference in percentage points across unit-intervals. These are operational measurements. They cannot establish metered settlement or the reason for an individual deviation. [Four-second FPP measurements and quality flags, electricity data model 5.5](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM55_Apr2025/EMMS_DMv5.5_Apr25.pdf#page=60)

### Did the way we measured output change the comparison?

| Unwarned starts | Dates | Matches | Full ramp | Paired ramp | Measured | 95% range | Missing stress |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S2 vs S1 | 16 | 36 | −7.6 | −7.5 | −7.9 | −16.9 to +1.4 | −18.4 to +7.9 |
| S3 vs S1 | 16 | 37 | −12.9 | −13.3 | −13.1 | −20.5 to −5.4 | −20.8 to −4.6 |
| S3 vs S1, duration | 13 | 25 | −13.6 | −0.7 | 0.0 | −5.3 to +7.1 | −20.2 to +11.1 |
| S4 vs S1 | 19 | 41 | −4.1 | −6.3 | −6.5 | −14.1 to +1.3 | −16.1 to +12.4 |
| S5 vs S1 | 17 | 33 | −19.5 | −17.5 | −17.0 | −27.5 to −7.5 | −25.7 to +4.6 |
| High vs low retention | 13 | 25 | −17.9 | −19.1 | −19.0 | −28.8 to −10.6 | −26.3 to −10.8 |

All differences use percentage points of rated export. Full ramp includes the entire screened sample. Paired ramp and measured compare the same batteries on each side where readings are complete. Matches count common region-intervals, split by duration where indicated. Ranges resample trading dates. In the stress calculation, only missing exports are assigned zero on one side and rated output on the other, then the assignments are reversed. These two scenarios are deliberately extreme. They are separate from the measured series.

For S3 relative to S1 the comparable ramp estimate is −13.3 points and the measured difference is −13.1. Even the missing-data scenario most favourable to S3 leaves a negative point estimate without matching duration. The estimate for S2 spans zero in the measured sample.

> **Matching duration changes the conclusion.** Requiring a comparable number of storage hours gives −13.6 points in the full dispatch replay. Restricting that same calculation to units with complete measurements gives −0.7 points. Substituting the four-second readings gives +0.03 points, with a 95% range of −5.3 to +7.1. Most of the shift comes from which batteries and dates remain. There is no reliable evidence here that S3 has an inherent advantage or disadvantage for otherwise comparable batteries.

[Coverage and energy](evidence/telemetry_summary.csv) · [Measurements by DUID](evidence/telemetry_units.csv) · [Output sensitivities](evidence/telemetry_matches.csv) · [Missing event times](evidence/telemetry_gaps.csv)

### What survives a weekly refresh?

Each weekly update uses the last completed 90-day window and omits regional event days. Only windows ending before the delivery day qualify. To isolate reassignment, the comparison uses the same supported battery pool and keeps only deliveries where both groups appear under both sets of labels. Units can switch sides. All rows below use complete four-second observations at unwarned starts.

| Output gap | Dates | Matches | September | Weekly | Weekly 95% | Change | Change 95% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S2 vs S1 | 16 | 36 | −7.9 | −5.2 | −14.9 to +4.8 | +2.7 | +0.6 to +5.4 |
| S3 vs S1 | 16 | 30 | −12.6 | −12.7 | −22.5 to −4.0 | −0.1 | −2.5 to +2.1 |
| S3 vs S1, duration | 7 | 12 | −3.4 | −2.9 | n.a. | +0.5 | n.a. |
| S4 vs S1 | 19 | 41 | −6.5 | −0.9 | −10.3 to +7.8 | +5.6 | +0.8 to +10.1 |
| S5 vs S1 | 13 | 24 | −8.5 | +0.7 | −7.3 to +8.9 | +9.3 | +2.5 to +17.9 |

All differences are percentage points. Change is the weekly gap less the fixed gap on the same opportunities. The date resampling keeps both estimates together. A missing range indicates fewer than eight dates. The S5 result is especially sensitive to reassignment.

The S3 gap persists under weekly labels on common deliveries. With duration matched as well, only 7 dates remain. Under weekly labels, initial storage was +1.2 points higher in S3, with a range of −4.7 to +7.4. The estimated spot value of measured power differed by −A$3.94 per rated MW at the start. This compares the first five minutes. Other sales or contracts could change the daily outcome.

[Fixed and weekly comparisons](evidence/trailing_tests.csv) · [Common regional dates](evidence/trailing_cells.csv)

## The expected reward for conserving energy was missing

The proposal’s arbitrage versus spike index combines a ratio of event and ordinary capture, an offer share and an idle storage measure. The first component depends on the outcomes being tested. Extreme prices and a weak or negative ordinary denominator can dominate the result. The replacement ranks each battery on four earlier routine measures with equal weight. [Modeling and Segmenting NEM Battery Bidding Groups](https://share.gemini.google/5UYRUGaSx3ET)

A high rank means fewer discharge cycles, more evening intervals at 60% charge or above, and smaller quantities at or below A$300/MWh when at least half charged, measured separately at T−30 and dispatch. Each component uses its September empirical percentile. A missing component leaves the score blank. The ranks describe behaviour. A bidder’s private value of stored energy remains unknown.

| Rank | DUIDs | MW | NSW | QLD | SA | VIC | Members |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Upper | 10 | 1,505 | 2 | 2 | 5 | 1 | BLYTHB1 CAPBES1 DALNTH1 HPR1 LBB1 TARBESS1 TIB1 VBB1 WALGRV1 WANDB1 |
| Middle | 25 | 3,810 | 9 | 7 | 1 | 8 | BALB1 BBATTERY1 BRDDBES1 BULBES1 CHBESS1 DPNTB1 GANNB1 GREENB1 KESSB1 LIMBESS1 LVES1 MANNUMB1 MREHA1 MREHA2 NESBESS1 ORABESS1 PIBESS1 QBYNB1 RESS1 RIVNB2 SMTHBES1 SNB01 SNB02 WDBESS2 WTAHB1 |
| Lower | 7 | 1,670 | 2 | 3 | 0 | 2 | BRNDBES1 ERB01 MLB01 MREHA3 NESBESS2 SWANBBF1 ULPBESS1 |
| Unknown | 13 | 1,520 | 2 | 1 | 7 | 3 | ADPBA1 BHB1 BOWWBA1 BUNGAMB1 CBWWBA1 CGBESS01 HBESS1 HVWWBA1 LDBESS1 RANGEB1 TB2B1 TRGBESS1 WDBESS1 |

Upper begins at two thirds and lower ends at one third. Averaging four ranks means the bands need not be equal in size. Seven South Australian batteries lack complete storage support, and no South Australian battery qualifies for the lower band. Direct upper-versus-lower estimates therefore come from the other three regions.

| Upper less lower | Units | Dates | Difference | 95% range | Dates by h | By duration | 95% range |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ordinary energy | A$ / MW-day | 80 | −63.84 | −75.49 to −51.84 | 80 | −22.74 | −31.04 to −14.59 |
| Ordinary total | A$ / MW-day | 80 | −63.36 | −75.00 to −51.31 | 80 | −21.25 | −29.05 to −13.25 |
| Initial SOC | points | 13 | +4.38 | −9.73 to +17.77 | 10 | +5.73 | −4.52 to +18.46 |
| Discharge | points | 13 | −17.89 | −26.67 to −10.56 | 11 | −6.00 | −14.35 to +0.52 |
| Net energy value | A$ / MW per slot | 13 | −55.01 | −166.21 to −4.73 | 11 | −2.57 | −5.37 to −0.17 |

The last three rows use the first unwarned interval of each episode. Initial storage was slightly higher on the point estimate, with a range spanning zero. The upper band gave up ordinary energy value and supplied less at the initial spike. Matching duration narrows the discharge gap and its range then crosses zero. The data do not establish compensation for the routine cost.

This score also loses overlap as the fleet changes. Holding the September percentile reference fixed, only three units were in the lower band on 20 December. Requiring both bands to appear under both fixed and updated ranks leaves three dates for initial storage at unwarned starts and just one with comparable four-second output. This is too little evidence to treat the rank as a durable trading signal.

The storage inference is sensitive to the network screen. The unrestricted difference is +10.5 points. Applying known directional flags while retaining dates with incomplete equations gives +6.8 points. The stricter mapped sample above gives a smaller estimate. None of these screens identifies the commercial reason for holding energy.

A separate test examined the first high-price interval from noon to 17:00. Only 14 supported unit-days on 6 dates combined at least 60% storage with an absolute target under 5% of rating. In 8 of them, the unit exported at least 0.2 MWh per rated MW from 17:00 to 21:00. A later spike occurred in 10. There is too little independent evidence to infer a hedge obligation.

[Retention contrasts and sensitivities](evidence/retention_tests.csv) · [Rank support](evidence/retention_coverage.csv) · [Later export checks](evidence/afternoon_checks.csv) · [Afternoon observations](evidence/afternoon_opportunities.csv)

## Stored energy can coexist with zero export availability

The October New South Wales case illustrates the distinction between charge, availability, offered MW and the dispatch solution. The regulator’s review provides the regional context. The unit-level comparisons below come from the reconstructed AEMO records, including S0 and constrained units for this physical description. [Price responsive offers in 2026, including 12 October](https://www.aer.gov.au/system/files/2026-12/AER%20price%20responsive%20report%202026.pdf#page=9) [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/) [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/)

| Interval end | Region | Price | P5 T−30 | Available | ≤ $300 | Export target | Est. export | SOC < 25% | Mapped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9 Oct 07:20 | SA1 | 3,210.98 | −4.34 | 290 | 58 | 90.9 | 170.8 | 10 / 14 | Yes |
| 10 Oct 07:20 | NSW1 | 23,200.00 | 129.69 | 191 | 116 | 116.0 | 174.1 | 17 / 18 | Yes |
| 12 Oct 14:20 | NSW1 | 23,107.00 | 612.01 | 1,635 | 227 | 487.0 | 426.3 | 4 / 16 | Yes |
| 12 Oct 14:30 | NSW1 | 23,107.00 | 701.57 | 2,651 | 460 | 661.2 | 551.9 | 4 / 16 | Yes |
| 15 Dec 06:35 | SA1 | 23,200.00 | 98.00 | 547 | 264 | 527.7 | 364.4 | 12 / 14 | No |
| 15 Dec 06:40 | SA1 | 23,200.00 | 97.35 | 350 | 262 | 313.2 | 387.9 | 13 / 14 | No |

Selected regional maxima and tied intervals in 2026. Prices are A$/MWh. All four quantity columns are MW. Positive targets exclude charging loads. Estimated export is the average positive MW along a linear ramp from initial power to target. The low-storage count uses valid readings only.

On 12 October, the interval ending 14:10 settled at A$1,341.98/MWh against a T−30 price of A$21.15. At 14:20 NSW reached A$23,107/MWh. The corresponding T−30 warning was already A$612.01/MWh. The surprise at the beginning and the later high-price intervals were different forecasting problems.

![Figure 9  ·  New South Wales on 12 October](charts/october_day.png)

AEMO five-minute prices, bid versions, dispatch targets and screened initial storage. All registered bidirectional units are included in the physical totals. The T−30 estimate is for the same delivery. [Figure data](evidence/case_fleet.csv)

At 14:20 the fleet declared 1,635 MW available for export and offered 227 MW at or below A$300/MWh. Positive targets totalled 487 MW. A price far above the threshold can dispatch higher bands. More MW in a high band cannot by itself be read as a refusal to generate.

| DUID | Interval end | Sep group | Initial SOC | Available MW | ≤ $300 MW | Signed target MW | Export flag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ERB02 | 12 Oct 14:20 | S0 | 0.0% | 0 | 0 | 0.0 | None mapped |
| ERB02 | 12 Oct 14:30 | S0 | 6.7% | 0 | 0 | 0.0 | None mapped |
| NESBESS1 | 12 Oct 14:20 | S1 | n.a. | 100 | 0 | 100.0 | Other |
| NESBESS1 | 12 Oct 14:30 | S1 | n.a. | 100 | 0 | 100.0 | Other |
| ORABESS1 | 12 Oct 14:20 | S2 | 18.5% | 76 | 76 | 76.0 | None mapped |
| ORABESS1 | 12 Oct 14:30 | S2 | 17.7% | 76 | 76 | 76.0 | None mapped |
| WTAHB1 | 12 Oct 14:20 | S2 | 71.0% | 0 | 0 | −10.0 | None mapped |
| WTAHB1 | 12 Oct 14:30 | S2 | 71.1% | 836 | 5 | 155.0 | None mapped |

Waratah, WTAHB1, had 71.0% initial storage, zero declared export MW and a −10 MW target at 14:20. Ten minutes later it declared 836 MW with a 155 MW target. Orana, ORABESS1, received its full 76 MW declared export target at both times despite starting below 20% charge. Both had the same S2 label on 30 September.

![Figure 10  ·  Two batteries during the October episode](charts/measured_power.png)

AEMO four-second power for the complete half-hour, with the estimated linear path for each five-minute interval. The panels use different MW scales. The dashed line is a research estimate of the path from initial MW to the target. [Figure data](evidence/telemetry_october.csv)

During the interval ending at 14:20, Waratah’s measured power ranged from −19.2 to 33.5 MW. Average net export was 0.34 MW. At 14:30 its target was 155 MW, the linear path averaged 88.0 MW, and measured power averaged 66.2 MW. The target is for the end of the interval. Regulation, frequency response and ramp behaviour can all affect the path. [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85) [Four-second FPP measurements and quality flags, electricity data model 5.5](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM55_Apr2025/EMMS_DMv5.5_Apr25.pdf#page=60) [Archived next-day frequency performance files](https://nemweb.com.au/Reports/ARCHIVE/FPPDAILY/)

The network equation N::N_CNCW_2 was marginal at 14:20. The directional screen flagged 9 NSW units for network pressure and 2 for other constraints. The signed VIC1-NSW1 dispatch flow was −1,031 MW and the Victorian price was −A$44.54/MWh. AEMO’s interconnector flows and reported limits are part of the dispatch solution. They do not measure the maximum secure physical transfer capacity or prove the cause of a particular unit’s target. [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq) [Price responsive offers in 2026, including 12 October](https://www.aer.gov.au/system/files/2026-12/AER%20price%20responsive%20report%202026.pdf#page=9)

The morning cases show a different constraint. At 07:20 on 10 October, 17 of 18 valid NSW storage readings were below one quarter. At 06:35 on 15 December, 12 of 14 valid South Australian readings were below one quarter. The latter interval has an unresolved equation, so it appears in the physical replay and the sensitivity analysis only.

[Individual units at regional peaks](evidence/case_units.csv) · [Full case timelines](evidence/case_intervals.csv) · [NSW and Victoria flows](evidence/october_interconnector.csv) · [Marginal equation terms](evidence/event_constraints.csv)

## More active frequency service participation need not mean more cash

The operating replay covers every registered day for the 55 September units during the following 81 days, including closures. It estimates energy value from the signed power path and the regional price. FCAS value adds enabled MW times the service price times five minutes for each of the ten services. A large enabled quantity earns little on a low-price service day. [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85) [Connection point and loss factor definitions](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_159.htm) [Frequency control ancillary services in the dispatch engine](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30)

| Group | Ordinary days¹ | Energy | FCAS | Combined | D−1 energy | Perfect energy | Event days¹ | Event energy | Event FCAS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 1,383 | 143.99 | 1.61 | 145.60 | 148.02 | 282.57 | 156 | 453.22 | 2.26 |
| S2 | 647 | 120.25 | 6.26 | 126.51 | 124.00 | 248.44 | 82 | 253.84 | 7.25 |
| S3 | 653 | 109.98 | 3.55 | 113.53 | 102.62 | 227.02 | 157 | 128.62 | 2.71 |
| S4 | 715 | 104.20 | 6.58 | 110.78 | 110.25 | 248.91 | 176 | 256.27 | 4.45 |
| S5 | 421 | 67.82 | 1.66 | 69.47 | 89.94 | 197.20 | 65 | 96.31 | 2.18 |

¹ Counts are unit-days. Values are average A$ per rated export MW per trading day with equal unit-day weights. Ordinary means no regional interval above A$300/MWh. Event-day values include the full day, including charging. The two energy benchmarks omit services and assume nameplate access.

| Contrast | Regions | Dates | Energy gap | 95% range | Combined gap | 95% range |
| --- | --- | --- | --- | --- | --- | --- |
| S2 vs S1 | 4 | 80 | −12.54 | −22.51 to −2.67 | −8.89 | −18.48 to +0.80 |
| S3 vs S1 | 4 | 80 | −29.58 | −38.82 to −20.49 | −28.54 | −38.60 to −19.34 |
| S4 vs S1 | 4 | 80 | −40.62 | −48.28 to −33.63 | −35.95 | −44.16 to −28.29 |
| S5 vs S1 | 3 | 80 | −23.52 | −31.98 to −15.49 | −22.84 | −30.96 to −15.20 |

These are matched ordinary dates and duration bands, in the same A$ per MW-day units. S2’s energy disadvantage narrows when services are included and the combined interval crosses zero. The two estimates still mix different sites, owners, outages, starting inventories and contracts. They cannot rank the returns from running an asset under a different bidding policy.

[Value by group and sample](evidence/operating_results.csv) · [Matched daily comparisons](evidence/matched_ordinary_tests.csv) · [Season splits](evidence/season_economics.csv) · [Regional splits](evidence/region_economics.csv) · [Unit-month totals](evidence/monthly_economics.csv)

### Energy schedules provide a consistent reference

Each of the 11,712 unit-days has two price-taking energy schedules. The day-ahead schedule uses the earlier predispatch run in 48 half-hours and holds MW constant for the six five-minute settlements. The second uses all 288 realised prices. Both start and end half full, apply 86% round-trip efficiency split equally between directions, respect rated charge and discharge MW, and limit internal discharge to 1.5 times energy capacity.

At non-positive model prices the energy-only solver bars discharge. It avoids a simultaneous charge and discharge artefact, but the forecast and hindsight optimisers then have different feasible sets. The forecast plan beat this restricted hindsight value on 2 unit-days. A relaxed time-sharing calculation contained both values on all days. The fast inventory solver agreed within a cent with 144 separate HiGHS linear-program checks.

These benchmarks impose daily inventories and omit actual unit outages, ramps, network dispatch, withheld technical information, warranty limits and bid effects on market prices. The calculated cash on a historical unit can sit above or below the model reference. Calling every difference an avoidable loss would overstate what the operator could have captured.

[Energy optimiser reconciliation](evidence/solver_checks.csv) · [Restricted-model exceptions](evidence/benchmark_exceptions.csv) · [Relaxed bound checks](evidence/bound_checks.csv)

### A separate test values the ability to offer services

The joint comparison covers 1,316 unit-days across all 12 dates with mainland prices above A$1,000/MWh in the full July to December sample and seven additional comparison dates. 759 unit-days included positive FCAS availability. The exercise uses the actual offered energy limits and FCAS enablement curves. Those future conditions would be unknown to a day-ahead forecaster. [Frequency control ancillary services in the dispatch engine](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30)

| Region-day sample | Unit-days | Proxy total | D−1 joint | Perfect energy | Perfect joint | Service increment | 64 to 128 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All selected | 1,316 | 148.55 | 141.84 | 303.41 | 346.05 | 42.64 | 6.40 |
| Ordinary | 896 | 94.67 | 120.20 | 130.62 | 172.77 | 42.15 | 1.59 |
| Other events | 174 | 121.26 | 149.58 | 244.03 | 279.29 | 35.26 | 4.27 |
| Above $1,000 | 246 | 479.92 | 255.88 | 1,337.43 | 1,390.36 | 52.93 | 35.66 |
| FCAS available | 759 | 188.46 | 203.80 | 380.18 | 455.80 | 75.62 | 9.96 |
| No service offered | 557 | 96.94 | 61.73 | 204.14 | 204.14 | 0.00 | 1.80 |

A$ per MW-day, weighted by rated MW. The last two rows split the same selected sample by service offers. Perfect energy here uses the same half-hour power limits as the joint model. The service increment subtracts that matched energy-only optimum from the joint optimum. It measures an opportunity under the model. Actual service payments can differ.

The dynamic program chooses half-hour energy and five-minute service volumes. It respects the observed trapezia, shared directional headroom, charge limits and the cycle budget. Regulation is tested in quarter increments of available capability. Contingency products each share headroom with regulation rather than assuming all contingency services are activated at once. Actual activation energy, dispatch pricing and network reclearing are outside this model.

Dividing the energy store into 32, 64 and 128 steps gave hindsight values of A$322.21, A$339.65 and A$346.05 per MW-day. The last refinement added A$6.40 overall and A$35.66 on severe region-days. Observed proxies exceeded even the finest hindsight comparison on 197 unit-days. The discretisation and fixed terminal conditions matter most at the extremes.

[Joint model by sample](evidence/joint_summary.csv) · [Unit-day solutions at three resolutions](evidence/matched_optimisation.csv)

### External reconciliation

Across 199 comparable unit-months, the monthly rank correlation between the reconstructed combined proxy and NEMPulse’s reported actual value ranged from 0.995 to 0.998. Median absolute monthly gaps ranged from A$6,928 to A$15,626. The check requires comparable status, no commissioning flag, matching day counts and power and energy ratings within 5%. [Public market data API and attribution terms](https://nempulse.com.au/api) [Documented battery performance fields](https://nempulse.com.au/openapi.json)

A high rank correlation partly reflects the size of the assets. The provider’s accounting, calendar cut, loss factors, telemetry and optimisation assumptions can differ. A midnight-boundary comparison is included where the previous trading day is available. December is a partial month in both comparisons.

[Monthly cross-check](evidence/external_summary.csv) · [Comparison by DUID and month](evidence/external_comparison.csv)

## A high-price warning did not pay for a standing reserve

The commercial hypothesis needs a decision rule with a measurable cost. This test starts with the same feasible day-ahead energy schedule for each of 55 batteries on 81 dates. It defers planned export until a price warning or a mandatory release time. It asks whether that timing adjustment adds gross energy value at unchanged market prices.

| Step | Evening test | Full trading-day test |
| --- | --- | --- |
| Start holding | 16:00 | 04:00 |
| Stop new deferrals | 19:00 | 02:00 the next day |
| Begin mandatory release | 20:00 | 03:00 the next day |
| Clear deferred inventory by | 21:00 | 04:00 the next day |
| Main price trigger | P5 above A$300/MWh at T−30 | Same forecast and threshold |
| Maximum extra inventory | 20% of rated MWh above the original plan | Same limit subject to storage and export headroom |

For each delivery, the rule can use only its own forecast and the earlier plan. It keeps all original charging, total exported energy and terminal charge fixed. It only releases into non-charging slots with positive day-ahead prices and spare export capacity. A backwards feasibility check limits the amount carried so later charging can still fit. An alert can stop a new deferral or release energy already held.

The clock-only comparison uses the same storage limit, delivery window and feasibility constraints with no price trigger. The test excludes service revenue, bidding restrictions, physical ramping, availability outages and any movement in clearing prices from changing supply. The full-day version was added after observing that every severe interval in the assessment fell outside the evening window.

| Signal | Limit | Evening Δ | 95% range | Full day Δ | 95% range | Day vs clock |
| --- | --- | --- | --- | --- | --- | --- |
| Clock only | 20% | −0.98 | −2.34 to +0.46 | −26.76 | −37.62 to −17.33 | 0.00 |
| 30 min | 20% | −1.13 | −1.95 to −0.40 | −21.89 | −27.91 to −15.16 | +4.88 |
| 15 min | 20% | −1.17 | −2.12 to −0.28 | −21.50 | −27.73 to −14.49 | +5.27 |
| 5 min | 20% | −0.88 | −1.89 to +0.29 | −22.71 | −32.56 to −13.31 | +4.05 |
| 30 min, $1,000 | 20% | −0.95 | −2.36 to +0.50 | −23.43 | −30.89 to −15.57 | +3.34 |
| 30 min | 10% | −0.43 | −0.87 to −0.03 | −12.83 | −15.04 to −10.77 | +3.86 |
| 30 min | 30% | −1.82 | −2.89 to −0.78 | −28.69 | −38.56 to −15.70 | +5.67 |

Mean change in A$ per MW-day from the original energy plan, A$123.78 per MW-day. Except where specified the price threshold is A$300/MWh. Every row has 4,455 unit-days in each window. Both the 10% and 30% clock controls are included in the downloads.

![Figure 11  ·  How waiting changes estimated energy value](charts/timing_test.png)

AEMO vintage prices and the fixed-throughput schedule replay. Each point compares both schedules on identical unit-days. Bars resample complete trading dates and show 95% ranges. [Figure data](evidence/policy_full.csv)

The evening T−30 rule changed 2,272 schedules. It earned more on 853, less on 1,412, and had an average effect of −A$1.13 per MW-day. The full-day rule earned more on 600 unit-days but lost on 3,850. It improved on clock-only timing by A$4.88 and still fell short of the unmodified plan by A$21.89.

The full-day gain was A$98.01 on 148 unit-days above A$1,000/MWh, spread over only 10 dates. The interval runs from −A$3.07 to A$202.47. On 3,819 ordinary unit-days the same rule lost A$23.93. Selecting only the severe days reverses the impression of the strategy.

Across the full fleet, evening deferral helped on 29 dates and full-day deferral on 6. A seven-day block resample put the evening change between −A$1.95 and −A$0.37 and the full-day change between −A$26.68 and −A$17.04 per MW-day. Removing 12 October left the full-day result at −A$21.95.

The full-day reserve reduced average value for each of the 55 batteries. In the evening trial, only the 13 South Australian units showed a positive average. Their regional change of A$0.58 per MW-day has a range of −A$0.53 to A$1.89. The gains on 30 October and 16 December together exceeded the entire region’s net gain. The 13 units shared those prices, so they offer little independent confirmation.

> **Strategy implication.** Use the original energy schedule as the benchmark for this test. Do not adopt an automatic 20% reserve on the strength of these warnings. A battery with a contracted obligation, different efficiency, extra operating limits or a better forecast requires its own replay. This result does not test every possible value of flexibility.

[Main rule by DUID](evidence/policy_units.csv) · [Region and date evidence](evidence/policy_days.csv) · [Contiguous-day uncertainty](evidence/date_blocks.csv) · [Original October and November trial](evidence/timing_policy.csv)

## One battery on one day drove the gain from earlier sales

Could a battery keep the day-ahead schedule and move a sale forward only when an attractive price comes into view? This follow-up came after the reserve test. It uses the same 55 units and 81 trading days. It provides an exploratory comparison, with no new holdout period.

At T−30, if the five-minute forecast exceeds A$300/MWh, look for a later planned export with a lower day-ahead price. Move the cheapest feasible sale first, taking the earlier one in a tie. Require a positive day-ahead price now, spare export capacity and no planned charging in this interval. Draw at most 20% of rated MWh below the original storage path. Recheck every intermediate energy balance, preserve daily throughput and finish at the original charge. Future warnings and actual prices play no role in the edit.

The rule changed 197 of 4,455 schedules. 103 earned more, 93 earned less and one broke even to the tolerance used. Of 523 net increases in scheduled export, 135 coincided with prices over A$300/MWh. The additions were worth A$3.72 per MW-day. Reducing later sales cost A$1.53, leaving A$2.19.

| Trigger | Edits¹ | Dates ahead | Change | 95% range | Ex 12 Oct | 95% range |
| --- | --- | --- | --- | --- | --- | --- |
| Day-ahead only | 0 | 0 | 0.00 | 0.00 to 0.00 | 0.00 | 0.00 to 0.00 |
| T−30 | 197 | 10 | +2.19 | −0.02 to +6.39 | +0.20 | −0.07 to +0.57 |
| T−15 | 184 | 13 | +1.89 | +0.04 to +5.36 | +0.32 | −0.03 to +0.77 |
| T−5 | 177 | 12 | +2.29 | +0.06 to +6.40 | +0.30 | −0.02 to +0.66 |
| T−30, $1,000 | 59 | 4 | +0.90 | −0.01 to +2.56 | +0.10 | −0.03 to +0.30 |
| T−30, 10% draw | 197 | 10 | +2.14 | −0.01 to +6.25 | +0.15 | −0.05 to +0.46 |
| T−30, 30% draw | 197 | 11 | +2.21 | −0.01 to +6.34 | +0.23 | −0.06 to +0.63 |
| T−30, evening | 27 | 0 | −0.02 | −0.06 to 0.00 | −0.02 | −0.06 to 0.00 |

¹ Edits count battery-days. Dates ahead count trading days with a positive mean. Changes from the day-ahead schedule are in A$ per MW-day. Each row includes unchanged schedules. The final two columns remove 12 October. The day-ahead control feeds the original price forecast back into the rule. The evening variant moves sales only within 16:00 to 21:00.

One simulated battery-day accounted for 90.8% of the main rule’s total gain under equal unit weights. Removing 12 October lowered the gain to A$0.20 per MW-day. Removing the three strongest trading dates gave −A$0.02. From November onwards the estimate was A$0.16 with a range of −A$0.07 to A$0.48. These tests describe concentration. They are unsuitable as rules for choosing dates.

![Figure 12  ·  What the model assumed for LIMBESS1 on 12 October](charts/warning_sale.png)

The original schedule had zero export in these eight intervals. Bars show the hypothetical average MW. Diamonds show the historical end target and circles show the mean of 75 good four-second readings. The 14:30 reading failed the quality screen. RRP is the regional reference price. [Figure data](evidence/response_limits.csv)

The rule moved 33.3 MWh from late evening into eight high-price intervals at LIMBESS1. The model used the full 50 MW in every one. The site had enough declared MW, yet every addition coincided with a network term opposing export. The historical target was zero in 6 of the eight. This casts doubt on access to those prices. The original dispatch cannot tell us what a different bid would have cleared. [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq)

### How much survives a check against the dispatch record?

| Retrospective check | Kept days¹ | Dates | Adds | Cuts | Equal units | 95% range | MW weighted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| No check | 197 | 18 | 523 | 708 | +2.185 | −0.021 to +6.393 | +0.745 |
| No known export pressure on increases | 178 | 15 | 456 | 626 | +0.198 | −0.065 to +0.560 | +0.105 |
| Every changed interval mapped | 143 | 16 | 386 | 521 | +2.095 | −0.057 to +6.215 | +0.699 |
| Both schedules within declared limits | 70 | 16 | 180 | 253 | +2.037 | −0.012 to +6.057 | +0.674 |
| Limits and direction on increases | 45 | 9 | 94 | 144 | −0.003 | −0.024 to +0.017 | −0.006 |
| Limits and direction on every change | 37 | 9 | 74 | 115 | +0.001 | −0.016 to +0.019 | −0.003 |

¹ Battery-days with an edit. These checks are separate. A failed check removes every change on the unit-day, including the offsetting sale. That day reverts to the original plan and remains in the denominator. Mean differences use A$ per MW-day. Weighting by rated MW uses the rating recorded on that day. The date ranges refer to the equal-unit result.

The limits check requires the larger of original and edited export MW to fit both the declared maximum and dispatch availability at the changed delivery. The directional check requires complete marginal equation coverage, no intervention and no opposing flag for that movement. A reduction requires room to move in the opposite direction. The known-pressure check allows unresolved equations. The published quantities and constraints were observed after the decision. These checks cannot be applied prospectively as written.

> **Keep the warning rule experimental.** Only 37 of 197 edited battery-days passed the check on every change. The remaining average gain was below one cent per MW-day. This diagnostic cannot establish a tradable return. A forward test would need timely forecasts, plant limits, executable offers, dispatch and price feedback.

### The same decisions by September offer group

| Group | Units | Days¹ | Original | Evening hold | Day hold | Advance | Edits¹ | Kept¹ | Checked Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 19 | 1,539 | 152.36 | −1.51 | −26.94 | +5.83 | 51 | 11 | +0.001 |
| S2 | 9 | 729 | 127.22 | −1.60 | −24.55 | +0.11 | 29 | 3 | −0.003 |
| S3 | 10 | 810 | 100.85 | −0.79 | −18.79 | +0.21 | 51 | 8 | +0.004 |
| S4 | 11 | 891 | 108.79 | −0.42 | −16.26 | +0.42 | 50 | 14 | +0.002 |
| S5 | 6 | 486 | 93.75 | −1.08 | −17.36 | +0.27 | 16 | 1 | −0.002 |
| all | 55 | 4,455 | 123.78 | −1.13 | −21.89 | +2.19 | 197 | 37 | +0.001 |

¹ Unit-days. Original is the plan’s simulated value. Remaining dollar columns are changes in A$ per rated MW-day with equal unit weights. All use a 20% limit and the same T−30 trigger. Checked Δ restores the original plan on unit-days that fail any changed-delivery check. Site size, region, duration and exposure differ across groups. These are alternative schedules for the registered batteries. They do not reveal the owners’ actual trading decisions.

Weighting by rated export MW gives −A$1.52 for the evening hold, −A$26.47 for the full-day hold and A$0.75 for advancing sales before the limits check. The large change in the last estimate reflects the influence of a single 50 MW unit under equal weights.

[Trigger comparisons](evidence/response_tests.csv) · [Results by DUID](evidence/response_units.csv) · [Date uncertainty](evidence/response_blocks.csv) · [Limits checks](evidence/response_stress.csv) · [Capacity weights](evidence/response_weights.csv) · [Schedule changes](evidence/response_changes.csv)

## Recent unit history is a stronger starting point than the group alone

The target is the applied export offer at or below A$300/MWh as a share of rated export MW. Every evening slot counts, including closures. All predictive comparisons use the 55 supported September DUIDs. A unit’s lag history stops two trading days before delivery. No contemporaneous bid, storage reading, target, constraint flag or actual price enters those predictors.

An initial fixed-profile test from 15 October to 30 November scored 155,100 observations. Absolute error was 31.13 percentage points for the group clock and 25.80 for the September unit profile. Using the unit’s own two-day lag gave 23.09. Giving the diagnostic access to its private T−30 stack reduced error to 17.49 points. That last result is unavailable to a public forecaster.

The next test expanded the recent history and added predispatch price, P5 price, residual demand and revisions available at each nominal cut. Gradient-boosted trees were fitted on 1 to 12 October, selected on 13 to 18 October, calibrated for an 80% interval on 19 to 25 October and tuned for an alert on 26 to 31 October. November supplies 30 evaluation dates. This follow-up reused the period for a different comparison, so it remains exploratory.

![Figure 13  ·  Absolute error in the final offer](charts/forecast_comparison.png)

Each method uses the same 99,000 evening unit-intervals. A lower error is better. Forecast-vintage models are historical simulations with unverified receipt times. [Figure data](evidence/adaptive_results.csv)

| Model | MAE, points | MAE, MW | Skill vs D−2 | Coverage | Width, points | Recall | Precision | False alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Two days earlier | 23.04 | 32.3 | 0.0% | 81.1% | 59.9 | 82.9% | 78.6% | 13,535 |
| One week earlier | 24.68 | 36.7 | −7.1% | 83.3% | 74.8 | 85.3% | 74.1% | 17,883 |
| 7-day median | 21.09 | 31.1 | 8.4% | 83.5% | 61.0 | 87.8% | 77.9% | 14,942 |
| 21-day median | 20.48 | 29.4 | 11.1% | 84.1% | 60.3 | 89.7% | 78.2% | 15,011 |
| Day ahead + group | 22.79 | 35.5 | 1.1% | 81.2% | 64.6 | 94.4% | 74.9% | 18,991 |
| T−30 without group | 22.79 | 35.5 | 1.1% | 81.0% | 65.1 | 93.3% | 76.8% | 16,920 |
| T−30 + group | 22.67 | 35.3 | 1.6% | 81.2% | 65.0 | 93.5% | 76.5% | 17,243 |
| T−15 + group | 22.80 | 35.7 | 1.0% | 81.1% | 65.0 | 93.4% | 76.8% | 16,902 |

MAE is mean absolute error per unit-interval. Skill is one minus the ratio of MAEs. An alert here predicts at least half of rated MW in the price range. Each model has its own October threshold selected for the best harmonic mean of precision and recall. These alerts address offered volume. The price warnings above address a separate target.

The 21-day median cut error by 11.1% relative to the two-day lag. Adding the September offer code to the T−30 tree helped by 0.127 points, with a date resampling range of 0.047 to 0.210 points. The simpler 21-day median still beat that tree by 2.19 points.

### Check November performance by group, region and delivery time

| 21-day median | Slice | Slots | MAE, points | Skill vs D−2 | Coverage | Width, points |
| --- | --- | --- | --- | --- | --- | --- |
| Strategy | S1 | 34,200 | 23.81 | 11.6% | 82.3% | 61.5 |
| Strategy | S2 | 16,200 | 13.53 | 17.8% | 89.5% | 53.0 |
| Strategy | S3 | 18,000 | 11.87 | 8.2% | 93.7% | 63.3 |
| Strategy | S4 | 19,800 | 26.28 | 2.3% | 75.2% | 59.3 |
| Strategy | S5 | 10,800 | 24.08 | 20.5% | 82.4% | 64.4 |
| Region | NSW1 | 27,000 | 25.09 | 10.2% | 78.4% | 61.1 |
| Region | QLD1 | 23,400 | 20.01 | 5.2% | 86.2% | 64.8 |
| Region | SA1 | 23,400 | 12.75 | 22.4% | 90.1% | 54.7 |
| Region | VIC1 | 25,200 | 23.15 | 10.0% | 82.9% | 60.5 |
| Delivery | 16-18 | 39,600 | 18.81 | 12.4% | 85.9% | 59.6 |
| Delivery | 18-20 | 39,600 | 20.63 | 9.7% | 84.2% | 61.1 |
| Delivery | 20-21 | 19,800 | 23.51 | 11.5% | 80.5% | 60.2 |

The 80% interval is wide. S4 reached only 75.2% coverage in November, and the late evening had the largest error. Marginal coverage averaged across batteries does not guarantee useful uncertainty bounds for a particular site or high-price interval.

### The quantity and the chance of a revision need different estimates

A second test measures 165,000 unit-intervals from 1 November to 20 December. It also asks how many MW cross the threshold from T−30 to dispatch and whether a large release occurs. The net change includes availability moves. For the binary target every slot counts and a release requires matched positive availability and price ladder. This denominator differs from the conditional release rates used for classification.

| Estimate | Offer MAE | Move MAE | Region offer MW | Region move MW | Brier score | Recall | Precision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Two days earlier | 24.21 | 16.49 | 268.9 | 215.7 | 0.1654 | 55.0% | 55.7% |
| One week earlier | 26.18 | 16.77 | 290.4 | 226.3 | 0.1688 | 54.1% | 54.8% |
| 21-day median | 21.68 | 11.64 | 247.2 | 170.1 | 0.1208 | 60.7% | 70.4% |
| 21-day mean | 24.50 | 14.58 | 224.7 | 170.8 | 0.0936 | 67.9% | 65.3% |
| Region peers | 37.32 | 25.68 | 270.3 | 223.1 | 0.1600 | 99.3% | 18.5% |
| Offer-group peers | 31.82 | 17.75 | 271.8 | 180.4 | 0.1146 | 55.8% | 63.5% |
| Own mean + peers | 25.16 | 14.71 | 224.4 | 169.7 | 0.0926 | 67.6% | 66.3% |

The first two errors use percentage points of rated MW for individual DUIDs. Regional errors are mean absolute MW errors after summing the 55 covered units within each region and interval. A Brier score is the mean squared error of a binary probability. Lower is better. Peer averages exclude the unit itself and use only same-time history through D−2. The blend gives 21 parts to the unit and three to its September offer group.

At the unit level the 21-day median had the lowest error for both the final offer and the change. It also improved on the two-day lag by 9.6% in December alone. At regional scale, summing recent means gave 224.7 MW error against 247.2 MW for summed medians. Errors can offset between batteries, so the best individual estimator need not give the best aggregate.

Adding a small group weight to the unit mean lowered release probability error by 0.0010 on a Brier basis, with a date resampling range of 0.0006 to 0.0015. At a 35% alert threshold, it identified 20,798 releases, missed 9,958 and raised 10,593 false alerts. The benefit is modest. A group average alone performed worse than the unit’s recent frequency.

For a practical research baseline, use recent same-time medians for individual offered MW and check the regional sum of means separately. Keep the peer blend as a challenger for the probability of a large move. Validate it on later dates with measured data arrival times before operational use. No issue-time service or bid submission has been set up.

[Later individual tests](evidence/later_results.csv) · [Regional errors](evidence/later_regional.csv) · [DUID errors](evidence/later_units.csv) · [Initial comparison](evidence/offer_transfer.csv) · [October model selection](evidence/adaptive_selection.csv)

## Similar submission times can accompany different offers

Of 61 units with sufficient submission history, 55 linked to 13 timing families in the latest window. E01 contained nine late-release units, two FCAS-active units and one mixed unit. E02 split evenly between FCAS-active and mixed units. 10 of the 13 families contained multiple supported offer patterns.

![Figure 14  ·  Submission phase and offer group by family](charts/execution_clocks.png)

AEMO acceptance times grouped into five-second bins. Each row is one family, and the counts at right describe its members. Similarity measures observed execution only. [Figure data](evidence/execution_density.csv)

### View all submission families and their DUID members

| Family | Units | Participants | Regions | S1 | S2 | S3 | S4 | S5 | S0 | DUIDs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | 12 | 12 | 4 | 0 | 9 | 0 | 2 | 1 | 0 | CGBESS01 HBESS1 LGAPBS1 LIMBESS1 LVES1 MRNBESS1 ORABESS1 PIBESS1 TB2B1 TRGBESS1 ULPBESS1 WTAHB1 |
| E02 | 8 | 8 | 4 | 0 | 0 | 0 | 4 | 4 | 0 | BRDDBES1 BULBES1 LBB1 MREHA1 MREHA2 MREHA3 SMTHBES1 WALGRV1 |
| E03 | 5 | 5 | 3 | 0 | 0 | 1 | 1 | 3 | 0 | BHB1 DALNTH1 LDBESS1 TIB1 WANDB1 |
| E04 | 4 | 1 | 1 | 0 | 0 | 2 | 2 | 0 | 0 | ADPBA1 BOWWBA1 CBWWBA1 HVWWBA1 |
| E05 | 3 | 2 | 2 | 2 | 0 | 0 | 0 | 1 | 0 | ERB01 SNB01 SNB02 |
| E06 | 3 | 3 | 2 | 3 | 0 | 0 | 0 | 0 | 0 | KESSB1 RANGEB1 RESS1 |
| E07 | 4 | 3 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | BALB1 DPNTB1 GANNB1 RIVNB2 |
| E08 | 2 | 2 | 2 | 0 | 0 | 1 | 0 | 1 | 0 | BLYTHB1 WDBESS2 |
| E09 | 2 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | CHBESS1 GREENB1 |
| E11 | 5 | 5 | 4 | 1 | 0 | 1 | 0 | 2 | 1 | BBATTERY1 HPR1 QPSFB2 VBB1 WDBESS1 |
| E12 | 3 | 3 | 3 | 0 | 2 | 0 | 1 | 0 | 0 | BRNDBES1 BUNGAMB1 QBYNB1 |
| E13 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | MANNUMB1 WILLBES1 |
| E14 | 2 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | NESBESS1 NESBESS2 |
| EU | 6 | 6 | 4 | 2 | 0 | 2 | 0 | 1 | 1 | CAPBES1 MLB01 SWANBBF1 TARBESS1 TEMPB1 WOOLES1 |
| E0 | 14 | 12 | 4 | 0 | 0 | 0 | 0 | 0 | 14 | BLUEGB1 CABESSA1 CABESSA2 ERB02 MUGGALB1 MUGGALB2 MVSES1 PLBESS1 SMFBESS1 SMFBESS2 STABESS1 TB3B1 WEBESS1 WOORB1 |

EU means enough history but no retained community. E0 means limited history. The code numbers are aligned between windows by overlapping members, so gaps in numbering are possible. A DUID needs 21 routine dates, at least 150 intraday rebids, and messages on 15 dates. The profile records the second within a repeating five-minute cycle.

The graph assigns 38% weight to circular timing similarity, 27% to the eight most common normalised explanation templates, 7% to reference format, 18% to excess coincidence within three seconds, and 10% to residual co-movement in offered MW. Coincidence is compared with shifts of one to four weeks in either direction. Residuals remove time-of-day averages and account for forecast revisions, residual demand, storage and capacity. That component uses complete forecast coverage through November.

An edge requires reciprocal membership in the six nearest neighbours and a score of at least 0.36. Leiden community detection groups connected units. Repeating the analysis without text, with timing alone, and with different edge thresholds checks whether the pattern survives routine design choices.

### Historical affiliations are an imperfect check

The reference is a published historical affiliation table for a subset of units. Only the 30 matched DUIDs with supported historical assignments enter the pair check. A pair counts as a predicted match only if the units are in the same linked community. Affiliations can change and several operators can use similar workflows. [Shared Bidding Algorithms and Competition, historical affiliations in Table B12](https://arxiv.org/pdf/2607.13002#page=55)

| Window end | Similarity | DUIDs | Correct / linked | Precision | Found / known | Recall | Adjusted Rand |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-09-30 | Full | 30 | 49 / 81 | 60.5% | 49 / 85 | 57.6% | 0.494 |
| 2026-09-30 | Timing only | 30 | 33 / 60 | 55.0% | 33 / 85 | 38.8% | 0.350 |
| 2026-09-30 | Without text | 30 | 37 / 58 | 63.8% | 37 / 85 | 43.5% | 0.427 |
| 2026-12-20 | Full | 30 | 30 / 49 | 61.2% | 30 / 85 | 35.3% | 0.356 |
| 2026-12-20 | Timing only | 30 | 30 / 49 | 61.2% | 30 / 85 | 35.3% | 0.356 |
| 2026-12-20 | Without text | 30 | 27 / 46 | 58.7% | 27 / 85 | 31.8% | 0.319 |

The timing and offer partitions are associated. For 54 common linked units, normalised mutual information was 0.472 compared with a within-region permutation median of 0.260 over 4,999 shuffles. The permutation probability was 0.0002. Shared dispatch times and operating conditions can produce association. The match rates are too weak for identifying a current vendor, coordinated behaviour or a change of provider.

[Family membership at both dates](evidence/timing_guide.csv) · [Pair scores and edge decisions](evidence/execution_pairs.csv) · [Historical affiliation tests](evidence/execution_validation.csv) · [Graph sensitivity](evidence/execution_sensitivity.csv) · [Within-region permutations](evidence/cross_layer_tests.csv)

## Offer patterns overlap in a continuous feature space

The independent statistical check fitted only the 55 supported September units. It adjusted for region and duration and combined six groups of inputs. Supply and operating use each received 23% weight, revisions 18%, price-curve shape 15%, services 13% and charging 8%. These weights are design choices. Removing each block in turn tests dependence on that choice.

The curve comparison uses cumulative export and import bids at common price points. Prices observed more often in the earlier market receive more weight in the absolute-distance calculation. A convex archetype model expresses each unit as a mixture of extreme profiles. The weights measure resemblance. They carry no probability of a particular commercial objective.

| Archetypes | Smallest group | Explained | Silhouette | Refit agreement | Refit Rand | Rand vs rules | Selection score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 18 | 21.8% | 0.113 | 87.5% | 0.531 | 0.032 | n.a. |
| 3 | 12 | 35.7% | 0.125 | 81.0% | 0.584 | 0.066 | 0.424 |
| 4 | 10 | 46.1% | 0.130 | 77.3% | 0.503 | 0.187 | 0.402 |
| 5 | 4 | 52.9% | 0.142 | 77.4% | 0.524 | 0.125 | 0.430 |
| 6 | 4 | 57.6% | 0.136 | 66.8% | 0.409 | 0.238 | 0.374 |

For eligible models the score weights agreement across 32 refits at 55%, silhouette separation at 25% and explained variation at 20%. The five-profile fit narrowly leads. Its silhouette is only 0.142 and its adjusted Rand agreement with the observable codes is 0.125. A score near zero on the latter means little extra agreement beyond chance. The model cannot establish five natural types.

Alternative fits included k-means, Gaussian mixtures on principal components and density clustering. The density method left 19 of the 55 units outside its clusters. The register therefore uses transparent operating rules. The soft weights, the gap between the two largest weights and alternative assignments remain available for readers who want to test a different partition.

[All competing partitions](evidence/model_selection.csv) · [Unit assignments by model](evidence/partition_comparisons.csv) · [Soft membership weights](evidence/archetype_weights.csv) · [Price-curve weights](evidence/market_curve_weights.csv)

## What was observed and where the evidence runs out

The study covers 173 complete NEM trading days from 1 July to 20 December 2026. The register contains 75 scheduled bidirectional DUIDs with 11,732 MW of rated export and 29,191.1 MWh of storage at the latest cut. There are 11,712 registered unit-days and 3,373,056 five-minute unit observations. The data contain Queensland, New South Wales, Victoria and South Australia. Tasmanian prices were retained for market checks but there was no corresponding eligible unit in the study register. [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/) [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/) [Monthly market data and standing data for 2026](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/)

| Question | Definition and consequence |
| --- | --- |
| Which units count? | Use the scheduled bidirectional register effective at 04:00 each day. Of the 75 DUIDs, 74 have a battery fuel entry. MVSES1 has a solar entry and registered storage. It is in S0. Non-scheduled KEPBG1, KEPBL1 and MOORABS1 are outside the study. |
| What changed in December? | The November standing-data issue includes some forward-effective records. December uses those records and daily cross-checks. A later registration, capacity revision or new equation absent from that issue may be missed. |
| Which clock? | All times use fixed UTC+10. A trading day runs from 04:00 to 04:00. The first interval ends at 04:05 and the last ends the next morning at 04:00. Hours refer to interval starts unless an end is shown. Delivery times retain all five-minute observations. |
| Which version? | Link each energy direction to the accepted header and its complete sparse delivery ranges. Use the dispatch tracking record for the applied version. Reconstruct the earlier snapshot from the last accepted version at or before each cut. A previous trading-day default is flagged separately. |
| How are bands clipped? | Retain the cheapest export bands first and the highest willingness to pay for import first. Stop at the declared maximum. Keep nominal band prices for classification. A second check applies directional loss factors at the regional price threshold. |
| What counts as routine? | Exclude the entire trading day for the DUID’s region if any price exceeds A$300/MWh. Use 90 calendar days at each primary cut, with the same definitions for rolling updates. The price and value tests retain the omitted event days. |
| When is past activity adequate? | A prior day must have met both one equivalent discharge cycle over seven days and four over 28 days. The test uses a 3 June warm-up and takes effect the following day. A prior crossing remains valid. The date indicates data eligibility. The start of commercial operation may differ. |
| Which records qualify? | Require a complete, intervention-free day with at least 12 open intervals. A group needs at least 21 qualifying routine days, 300 usable evening supply slots, 300 daytime charging offer slots and 300 matched T−30 slots. |
| How is charge treated? | Initial stored MWh divided by registered capacity. Omit missing, negative or above 105% readings and flat runs of 12 or more slots with at least six material power readings. Require 90% usable storage and at least ten good days. The high-charge offer measures also need 60 qualifying slots. |
| How is the grid handled? | Match marginal equations by ID, effective date and version to their connection-point energy coefficients. A positive factor under an upper bound or a negative factor under a lower bound flags possible export pressure. Reverse the signs for import. Equality can affect both. Local signals without an assigned sign are screened conservatively. |

The direction checks describe a possible constraint on movement. The absence of a mapped directional term does not prove the unit could dispatch freely. The study does not reconstruct every power-system constraint or run an alternative market clearing. A timestamp shared by two units gives no evidence by itself of improper conduct. [Rebidding and technical parameters guidelines, October 2024](https://www.aer.gov.au/system/files/2024-10/AER%20-%20Rebidding%20and%20Technical%20Parameters%20Guidelines%20-%20updated%20October%202024_0.pdf#page=13) [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq)

### From the target to the cash proxy

For each interval, integrate the positive and negative portions of a linear path from initial MW to the signed dispatch target. If power crosses zero, integrate both triangles. Equivalent cycles divide estimated export MWh by registered storage MWh. The activity gate uses the positive part of interval-average MW for continuity with the warm-up data. The main discharge estimate integrates the sign crossing exactly. [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85)

The spot proxy multiplies the regional price by export MWh times the export loss factor less import MWh times the import loss factor. The export calculation uses the secondary transmission factor where present and otherwise the primary factor. Imports use the primary factor. Both include the distribution factor. Enabled MW can earn separate FCAS payments across services, while the intensity indicator uses the maximum to avoid counting simultaneous services as distinct blocks of power. [Connection point and loss factor definitions](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_159.htm) [Frequency control ancillary services in the dispatch engine](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30)

Initial power and target MW do not give actual metered settlement. State estimates can be revised. Unseen charging efficiency, control error, ancillary activation, station auxiliaries, local obligations, co-location, contracts, degradation and funding costs can all change value. These cash figures are estimates of gross market exposure.

### Price runs and availability

The D−1 benchmark uses the previous day’s 13:30-labelled predispatch file for each of 173 trading days. It contains 48 subsequent half-hours per region and follows the 12:30 day-ahead cut-off. It is a possible later adjustment reference. It cannot represent the information available at the original gate. A five-minute forecast at T−30 uses a nominal run 35 minutes before the interval end. [Rebid explanations and the 12:30 cut-off](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/RebidExplanation.htm) [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/) [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/)

Monthly forecast records cover July through November. The December extension processed 5,807 complete five-region runs. Two nominal releases had later file-generation times. The affected 40 region and horizon records used earlier coherent runs for the same target. The extension independently reconciled all 251 files previously selected for December spike checks. The complete denominator is used for warning accuracy and the timing simulation.

The source register distinguishes the forecast run, recorded processing or report generation, archive modification and the date fetched for this study. The actual historical publication and receipt timestamp at a participant is unavailable. The archive replay is conditional on timely receipt. It supplies no verified operational forecast or executable pre-dispatch order.

### Checks and exclusions

| Control | Coverage | Result |
| --- | --- | --- |
| Accepted version pairs | 6,574,318 headers | 264,110,591 sparse ranges, with no duplicated GEN and LOAD counting |
| Dispatch tracking | 3,373,056 unit intervals | 40,723 carried intervals. No missing same-day version match |
| Effective offer files | 758,016 directions | 19 dates including every severe mainland date |
| Additional band check | 199,872 directions | 0 differences across matched ten-band records |
| Regional dispatch prices | 249,120 region intervals | 0 price mismatches in the independent comparison |
| Marginal equations | 1,000,628 observations | 992,141 resolved and 8,487 unresolved |
| Conservative screen | 3,079 times | 228,087 unit observations excluded where equation coverage was incomplete |
| Initial storage | 3,084,441 usable | 91.4% of interval records. Quality failures can overlap |
| Activity support | 9,618 days | 7,672 valid days with sufficient storage readings |
| Price extension | 21 source records | 5,807 five-minute forecast runs with retained hashes |

### Where the execution differs from the proposal

| Proposed method | What was run and why |
| --- | --- |
| Hawkes model for submission times | Compare near-simultaneous submissions with shifted weeks and residual changes in offered MW. A shared response to a published dispatch cycle can look like one unit triggering another. The analysis estimates excess coincidence without attributing influence. |
| Classifier with SHAP explanations | Predict later applied offers with and without the earlier group indicator. Explaining the fitted labels can describe a partition. The later test measures how much the label helps someone estimating supply. |
| Optimise energy and FCAS together | Use full-sample energy schedules and a separate joint calculation on 19 dates with matched energy limits. The joint grid and observed service offers limit its interpretation. It cannot provide a fleet-wide estimate of lost profit. |
| PELT and daily Bayesian change alerts | Solve the penalised weekly segmentation exactly over the short history and vary the penalty. The exercise identifies dates to review. There is too little subsequent history to calibrate a daily alarm for a change in contract or software. |
| Reclear the market after changing bids | Keep prices fixed in the timing experiment. Alternative market prices would require a validated dispatch model, complete equation coverage and assumptions about how other bidders would respond. The study makes no price-impact estimate. |

The sample covers Winter, Spring and part of Summer. It cannot establish full-season persistence or an annual return. Distinct delivery periods within a price episode share a common shock. Matched tests resample dates together across regions, and the alternative one-, seven- and fourteen-day blocks test serial dependence for daily contrasts. Bootstrap ranges are descriptive and do not correct for searching across many groups.

The study runs independently of interconnector forecasting models. No model bundle, DUID classification or historical input has been promoted to live use. A credible follow-up requires a new seasonal sample, actual receipt logs and the battery’s verified operating constraints.

[Daily joins and file digests](evidence/daily_reconciliation.csv) · [Equation support](evidence/constraint_coverage.csv) · [Unresolved versions](evidence/unmapped_versions.csv) · [Storage quality by unit](evidence/storage_checks.csv) · [Forecast coverage by lead](evidence/vintage_coverage.csv)

## Sources, attribution and reusable evidence

The complete evidence download at the top includes the table catalogue, the DUID field dictionary, the study protocol, reproducing code and checksums. It excludes the raw NEMWEB archives and large local calculations. The single HTML file includes the charts, the explorer and all its downloads. Source links require a connection.

AEMO data are drawn from NEMWEB and the monthly market archive. Individual source URLs, original archive members, collection times and SHA-256 hashes are in the evidence register. Some current-release URLs rotate. The original digests identify the actual inputs used here. [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/) [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/) [Monthly market data and standing data for 2026](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/)

The monthly comparison uses NEMPulse data derived from AEMO under CC BY 4.0. The study matched units, filtered coverage and calculated differences and correlations. All classifications, scenarios, charts and interpretations are independent research. [Public market data API and attribution terms](https://nempulse.com.au/api) [Documented battery performance fields](https://nempulse.com.au/openapi.json) [Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)

[Table catalogue](evidence/catalog.csv) · [Register definitions](evidence/register_fields.csv) · [Primary source register](evidence/sources.csv) · [December archive register](evidence/extension_archives.csv) · [Forecast file digests](evidence/extension_runs.csv) · [Four-second file digests](evidence/telemetry_sources.csv)

1. Proposal supplied for review · [Modeling and Segmenting NEM Battery Bidding Groups](https://share.gemini.google/5UYRUGaSx3ET)
2. AEMO · [Energy and FCAS bid validation and band ordering](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/Bid_convexity_and_monotonically_increasing_validation.htm)
3. AEMO · [Rebid explanations and the 12:30 cut-off](https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS/RebidExplanation.htm)
4. Australian Energy Regulator · [Rebidding and technical parameters guidelines, October 2024](https://www.aer.gov.au/system/files/2024-10/AER%20-%20Rebidding%20and%20Technical%20Parameters%20Guidelines%20-%20updated%20October%202024_0.pdf#page=13)
5. AEMO · [Data model 5.3, initial energy, target MW and bidirectional units](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf#page=85)
6. AEMO · [Tracking the offer used in dispatch](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_129.htm)
7. AEMO · [Connection point and loss factor definitions](https://visualisations.aemo.com.au/aemo/nemweb/mmsdatamodelreport/electricity/mms%20data%20model%20report_files/MMS_159.htm)
8. AEMO · [Reading constraint equations, factors and marginal values](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/system-operations/congestion-information-resource/constraint-faq)
9. AEMO · [Frequency control ancillary services in the dispatch engine](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/fcas-model-in-nemde.pdf#page=30)
10. Australian Energy Regulator · [Price responsive offers in 2026, including 12 October](https://www.aer.gov.au/system/files/2026-12/AER%20price%20responsive%20report%202026.pdf#page=9)
11. NEMPulse · [Public market data API and attribution terms](https://nempulse.com.au/api)
12. NEMPulse · [Documented battery performance fields](https://nempulse.com.au/openapi.json)
13. Eschenbaum · [Shared Bidding Algorithms and Competition, historical affiliations in Table B12](https://arxiv.org/pdf/2607.13002#page=55)
14. AEMO, NEMWEB · [Current release directories, offers, dispatch and price forecasts](https://nemweb.com.au/Reports/CURRENT/)
15. AEMO, NEMWEB · [Archive release directories](https://nemweb.com.au/Reports/ARCHIVE/)
16. AEMO, NEMWEB · [Monthly market data and standing data for 2026](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/)
17. Creative Commons · [Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)
18. AEMO · [Four-second FPP measurements and quality flags, electricity data model 5.5](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM55_Apr2025/EMMS_DMv5.5_Apr25.pdf#page=60)
19. AEMO, NEMWEB · [Next-day frequency performance data, including unit MW](https://nemweb.com.au/Reports/CURRENT/FPPDAILY/)
20. AEMO, NEMWEB · [Archived next-day frequency performance files](https://nemweb.com.au/Reports/ARCHIVE/FPPDAILY/)
21. AEMO · [Market notice 146658, interruption to the FPP system on 25 November](https://nemweb.com.au/Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146658)
22. AEMO · [Market notice 146659, restoration of FPP processing](https://nemweb.com.au/Reports/CURRENT/Market_Notice/NEMITWEB1_MKTNOTICE_20261125.R146659)
