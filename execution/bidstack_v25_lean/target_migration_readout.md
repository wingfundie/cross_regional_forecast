# Battery bids at A$300 · One extra tight day in SA

At 18:30 NEM on 18 January 2026, the corrected loss factors moved bids from MANNUMB1 and TEMPB1 above A$300/MWh. Eligible supply fell by 64.5 MW. With the network calibrated one day before the quarter, the regional margin fell from zero to -1.035 MW.

69 NEMWEB archives matched their recorded SHA-256 digests. The legacy replay matched all 101,532,054 energy rows before calendar clipping. Both bases retain the same 14 native gaps.

Of 51 exposed DUIDs (10,563 MW), 29 changed a generation knot. Maximum non-battery movement across 855,176 paired rows was 0.0 MW.

## Tight days

| Network calibration | Region-days | Legacy | Corrected | Added | Removed |
| --- | --- | --- | --- | --- | --- |
| FY26Q2–Q4 · T−1 | 1,365 | 31 | 32 | 1 | 0 |
| FY26Q2–Q4 · T−90 | 1,365 | 31 | 31 | 0 | 0 |
| Full calendar · retrospective | 3,495 | 322 | 327 | 5 | 0 |

A tight day means the lowest of 12 coupled half-hour margins is below zero. Both historical leads use the original network calibration for each fold. The first 11 months have no published fold. The full-calendar sensitivity uses a single envelope fitted through 1 July 2026 and must be read separately.

## Bids in the affected half-hour

| DUID | Band | Submitted | Legacy RRN | Corrected RRN | Δ at A$300 (MW) |
| --- | --- | --- | --- | --- | --- |
| MANNUMB1 | 7 | 296.80 | 288.32 | 305.00 | -33.67 |
| TEMPB1 | 7 | 296.42 | 292.15 | 300.75 | -30.83 |

Prices are A$/MWh. Each MW change averages six five-minute observations.

## Q300 changes

Corrected minus legacy, summed across matched rows in MW. The sums are unweighted by duration. A dash denotes no battery rows.

### Full Stage A

| Region | Block signed | Block absolute | Evening signed | Evening absolute |
| --- | --- | --- | --- | --- |
| NSW1 | -4,722.13 | 4,945.51 | -13,348.00 | 14,715.00 |
| QLD1 | -1,180.78 | 1,180.78 | -2,356.00 | 2,356.00 |
| SA1 | -31,158.43 | 31,158.43 | -85,489.50 | 85,489.50 |
| VIC1 | -9,726.80 | 10,334.43 | -19,930.00 | 23,039.00 |
| TAS1 | — | — | — | — |
| ALL | -46,788.15 | 47,619.15 | -121,123.50 | 125,599.50 |

### FY26Q2–Q4

| Region | Block signed | Block absolute | Evening signed | Evening absolute |
| --- | --- | --- | --- | --- |
| NSW1 | -4,794.43 | 4,794.43 | -13,821.50 | 13,821.50 |
| QLD1 | -1,180.78 | 1,180.78 | -2,356.00 | 2,356.00 |
| SA1 | -30,964.21 | 30,964.21 | -84,879.50 | 84,879.50 |
| VIC1 | -5,130.87 | 5,302.46 | -8,937.00 | 10,375.00 |
| TAS1 | — | — | — | — |
| ALL | -42,070.30 | 42,241.88 | -109,994.00 | 111,432.00 |

## Methods and limits

Bidirectional unit (BDU) generation uses the distribution loss factor times the secondary transmission loss factor when present. Genuinely missing secondary values fall back to the primary. LOAD uses the primary and counts bands willing to pay at least the price, capped in descending order. Bids do not measure cleared charging.

The grid runs from 2024-08-01 04:00:00 to 2026-06-30 23:55:00 in NEM time. The first trading day starts at 04:00. The 48 July spillover slots were removed. Legacy completeness flags remain in place. Each basis rounds individual entity targets to 0.5 MW before block aggregation.

The evening screen uses observed supply at A$300, wind and solar availability caps, TOTALDEMAND and the legacy signed, lossy interconnector calculation. Dispatch-solution limits provide conditional network proxies. The archived solver reproduced every minimum and tie count. This exercise estimates no forecast performance.

The QLD evening population was 1,748 origin-known and 1,792 observed entity-days in FY26Q2. Yabulu changed controllers while the two units retained 242 MW together. Both Kidston units offered zero across 225 days. Registered capacity was 252 MW and historical support was 0 MW. The default prior caps pre-origin peak offers at registered MW. Effective dates stand in for missing receipt times.

The NSW and QLD evaluation set uses 9 hash-verified regional extracts from July–September 2026. It remains outside training, model choice, block reconstruction and event counts.

## Sources and evidence

[AEMO EMMS](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMS_June2024/Bidding_and_Dispatch.htm) and [Electricity Data Model 5.3](https://aemo.com.au/-/media/files/market-it-systems/der-guides/emms/emms-technical-specification-data-model-v53-april-2024.pdf?la=en#page=78) define the direction convention.

[Interactive readout](target_migration_readout.html) · [CSV](target_migration_by_region_quarter.csv) · [Audit](target_migration_audit.json) · [Solver check](stage_0b_legacy_screen_check.json) · [Manifest](stage_0b_manifest.json)
