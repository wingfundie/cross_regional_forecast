# QLD and NSW · Half-hourly PD washout

Monday 14 December 2026 · paired issue 2026-12-13 17:39:39 NEM · 2026121328

Each date shows the offer shift observed from the matching historical PD run to the sixth dispatch interval. The adjusted price applies those MW to the selected day's sensitivity curve. Tomorrow’s generator actions remain unknown.

[Open the self-contained interactive briefing](index.html) for half-hour contributors, MW scenarios and link flows.

Each case replays the median MW still to come at the same forecast lead on 2026-12-09, 2026-12-10, 2026-12-11. A measures repricing across $300. B includes availability changes and can be negative. They are alternative views of the same offers. Each region is shocked separately.

## Daily estimates

|Region|Case|Mean $/MWh|Peak $/MWh|Above $300|Cap $/MWh|Δ cap $/MWh|Edge rows|
|---|---|---:|---:|---:|---:|---:|---:|
|QLD|Raw PD|$377.43|$12,000.00|5|$254.03|—|—|
|QLD|A · Repriced|$128.20|$856.34|4|$17.61|-236.42|4|
|QLD|B · Net available|$322.57|$9,620.00|5|$204.15|-49.88|6|
|NSW|Raw PD|$1,575.64|$16,849.62|16|$1,384.23|—|—|
|NSW|A · Repriced|$1,517.00|$16,848.59|16|$1,328.91|-55.32|0|
|NSW|B · Net available|$2,587.00|$20,916.67|18|$2,394.55|+1,010.31|0|

**QLD at 19:00** The two estimates differ most here. From $12,000.00/MWh, repricing +283.0 MW gives $856.34. The net change of +34.0 MW gives $9,620.00.

**NSW at 14:30** The two estimates differ most here. From $1,620.74/MWh, repricing +2.0 MW gives $1,605.16. The net change of -107.0 MW gives $16,855.12.

**The $300 threshold** Case A takes 1 below the strike and case B takes 0. At the largest published easing of 500 MW, 11 of 21 regional spikes fall below $300.

## Queensland

Raw PD first reaches its peak of $12,000.00/MWh at 19:00.

### Historical shifts at the raw PD peak

|Stack|Measure|Shift MW|Adjusted $/MWh|Change $/MWh|Main unit shifts (MW)|
|---|---|---:|---:|---:|---|
|2026-12-09|A|+390.0|$683.96|-11,316.04|SWAN_E +360.0, TARONG#3 +30.0|
|2026-12-10|A|+283.0|$856.34|-11,143.66|BRAEMAR7 +160.0, BRAEMAR1 +56.0, BARCALDN +37.0|
|2026-12-11|A|+179.0|$1,832.14|-10,167.86|BRAEMAR1 +56.0, STAN-2 +56.0, BARCALDN +37.0|
|2026-12-09|B|+944.0|$506.75|-11,493.25|KPP_1 +400.0, SWAN_E +335.0, DDPS1 +227.0|
|2026-12-10|B|+34.0|$9,620.00|-2,380.00|OAKEY2 -154.0, BRAEMAR7 +147.0, BRAEMAR1 +56.0|
|2026-12-11|B|-2.0|$12,164.24|+164.24|OAKEY1 -155.0, DDPS1 +145.0, GSTONE1 -70.0|

## New South Wales

Raw PD first reaches its peak of $16,849.62/MWh at 15:00.

### Historical shifts at the raw PD peak

|Stack|Measure|Shift MW|Adjusted $/MWh|Change $/MWh|Main unit shifts (MW)|
|---|---|---:|---:|---:|---|
|2026-12-09|A|+172.0|$16,845.84|-3.78|ER04 +122.0, BW04 +35.0, ER02 +9.0|
|2026-12-10|A|+60.0|$16,848.59|-1.03|ER03 +60.0|
|2026-12-11|A|+0.0|$16,849.62|+0.00|No shift|
|2026-12-09|B|+54.0|$16,848.69|-0.93|BW04 +35.0, ER04 +31.0, ER02 -20.0|
|2026-12-10|B|+11.0|$16,849.43|-0.19|TUMUT3 -105.0, ER03 +60.0, BLOWERNG +56.0|
|2026-12-11|B|-190.0|$16,855.12|+5.50|ER04 -100.0, ER02 -70.0, ER03 -20.0|

## Run history

QLD raw PD cap moved from $606.19 to $254.03/MWh across the available pairs. NSW raw PD cap moved from $3,693.33 to $1,384.23/MWh across the available pairs.

On 2026-12-12 we used the first two reference days until the third day’s files were available. The check uses publication proxies and counts each run and delivery separately. Repeated deliveries are correlated. A lower mean absolute error (MAE) is better.

## Method

The sixth dispatch offer is the historical endpoint. Case A counts the minimum matched MW moved from strictly above $300 to below it. Case B measures the signed change in MW offered below $300 after each unit’s maximum availability. Batteries are excluded.

For each case, delivery and region we select the day with the middle regional total. If days tie we average their unit contributions. Counts and names refer to matched historical offers. They cannot establish what a participant will do tomorrow or allocate causal price effects.

One additional MW of cheap supply is approximated by one MW less local demand. AEMO solves network flows under each shock. Adding import movements again would double count them. Flows do not measure secure physical transfer capability.

We interpolate linearly between neighbouring published points. Relief beyond 500 MW and tightening beyond 1,000 MW use the last published point. The separate relief stress extends the final slope to at most 1,000 MW, bounded by −$1,000 and $23,200. Actual price changes may be discontinuous.

Interval cap in $/MWh is the price above $300/MWh, floored at zero. Daily cap averages all 48 interval caps. Realised half-hour cap averages the six five-minute caps after applying the strike to each price. A realised washout requires all six dispatch prices below $300. These three historical replays show possible outcomes. They cannot establish their likelihood.

Run 2026121328 · pricing run 1 · intervention 0. Paired header 2026-12-13 17:39:39 · local receipt 2026-12-13 17:47:04 · snapshot built 2026-12-13 17:59:18. All times are fixed NEM time, UTC+10. 0 missing slots, 0 pending pairs and 0 source errors.
