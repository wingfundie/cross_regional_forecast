# QLD and NSW PD washout

Use the [offline charts](index.html) to see which generators moved MW and how the published price tests respond for Monday 14 December 2026.

Paired run 2026121331 issued 2026-12-13 19:09:45, received 2026-12-13 19:17:49 NEM (UTC+10). At capture, 14 complete pairs and 0 pending.

|Region|PD above $300|Peak end|Peak $/MWh|Quarter add $/MWh|At $0.88 per spike|
|---|---:|---:|---:|---:|---:|
|QLD|4/48|19:00|553.50|0.1540|0.1568|
|NSW|16/48|14:30|16,855.12|16.1115|16.4045|

The Q4 2026 cap column is the payout contributed by these deliveries. Each five-minute price adds its positive excess above $300 divided by 26,496. The optional shortcut scales each full spike to $0.88. [ASX cap specifications](https://www.asx.com.au/content/dam/asx/markets/trade-our-derivatives-market/derivatives-market-overview/energy-derivatives/australian-electricity-fact-sheet.pdf#page=12).

QLD has 2 high PD periods still at or above $300/MWh in the +500 MW local relief test. These end at 19:00 and 19:30 NEM. The projected quarter contribution moved from $4.0447 at 18:39 to $0.1540/MWh at 19:09.
NSW has 5 high PD periods still at or above $300/MWh in the +500 MW local relief test. These end at 15:30, 18:30, 19:00, 19:30 and 20:00 NEM. The projected quarter contribution moved from $19.5881 at 18:39 to $16.1115/MWh at 19:09.

## Peak intervals across the three separate days

A measures minimum repricing across $300. B measures the change in available generation offered below $300. Both use the final five-minute offer only. Positive MW is relief. Read the two cases separately.

|Region|End|Reference|Case|Shift MW|Test MW|Published $/MWh|Quarter add $/MWh|Excess MW|Largest unit changes (MW)|
|---|---|---|---|---:|---|---|---|---:|---|
|QLD|19:00|2026-12-09|A|+390|200.00 / 500.00|499.79 / 303.90|0.04524 / 0.00088|+0|SWAN_E +360, TARONG#3 +30|
|QLD|19:00|2026-12-09|B|+834|500.00|303.90|0.00088|+334|KPP_1 +400, SWAN_E +335, DDPS1 +227|
|QLD|19:00|2026-12-10|A|+326|200.00 / 500.00|499.79 / 303.90|0.04524 / 0.00088|+0|BRAEMAR7 +160, BRAEMAR1 +56, OAKEY1 +43|
|QLD|19:00|2026-12-10|B|+82|0.00 / 100.00|553.50 / 523.96|0.05740 / 0.05072|+0|BRAEMAR7 +147, OAKEY2 -130, BRAEMAR1 +56|
|QLD|19:00|2026-12-11|A|+179|100.00 / 200.00|523.96 / 499.79|0.05072 / 0.04524|+0|BRAEMAR1 +56, STAN-2 +56, BARCALDN +37|
|QLD|19:00|2026-12-11|B|-2|-100.00 / 0.00|604.31 / 553.50|0.06891 / 0.05740|+0|OAKEY1 -155, DDPS1 +145, GSTONE1 -70|
|NSW|14:30|2026-12-09|A|+197|100.00 / 200.00|15,000.00 / 844.03|3.32881 / 0.12320|+0|ER04 +100, ER02 +44, ER03 +28|
|NSW|14:30|2026-12-09|B|+131|100.00 / 200.00|15,000.00 / 844.03|3.32881 / 0.12320|+0|ER04 +82, ER03 +28, BW04 +25|
|NSW|14:30|2026-12-10|A|+2|0.00 / 100.00|16,855.12 / 15,000.00|3.74889 / 3.32881|+0|ER04 +2|
|NSW|14:30|2026-12-10|B|-82|-100.00 / 0.00|16,860.26 / 16,855.12|3.75006 / 3.74889|+0|ER02 -90, BLOWERNG +56, TUMUT3 -50|
|NSW|14:30|2026-12-11|A|+0|0.00|16,855.12|3.74889|+0|No matched move|
|NSW|14:30|2026-12-11|B|-190|-200.00 / -100.00|16,860.25 / 16,860.26|3.75006 / 3.75006|+0|ER04 -100, ER02 -70, ER03 -20|

Prices are discrete AEMO demand-offset tests. The exact intermediate response and the effect of any excess MW are unknown. Each PD price represents six five-minute slots. Actuals use each dispatch price separately. The day adds its interval contributions to the quarter.

Earlier five-minute B shifts differ from the sixth interval in 201 of 288 historical region-periods. In 29 at least one had the opposite sign.

Across 288 historical region-periods, 11,808 of 17,856 mapped non-battery observations matched. 4,608 of 5,040 battery observations had verified bid pairs. The diagnostic residual includes zero on 37 of 162 supported rows. In 125 supported rows the residual excludes zero. For 126 rows the inverse or subtotal is unavailable.

## Validation

- QLD keeps 10 of 250 high PD issue-deliveries on the common grid. Distinct periods with realised spikes total 1. 48 periods support a matched P5 comparison.
- NSW keeps 221 of 262 high PD issue-deliveries on the common grid. Distinct periods with realised spikes total 1. 48 periods support a matched P5 comparison.

The holdout uses publication times as proxies. One day cannot establish calibration. Verified base and sensitivity re-solves, price-setter files, portfolio contracts and net positions are missing. Generator MW do not establish who caused a price move.

[AEMO scenario definitions](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4) and the [input and output hashes](manifest.json) document the evidence.
