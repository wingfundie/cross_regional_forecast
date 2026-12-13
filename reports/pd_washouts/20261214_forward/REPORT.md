# QLD and NSW · Forward PD washout

Monday 14 December 2026 · paired issue 2026-12-13 15:39:47 NEM · 2026121324

QLD’s implied cap exposure moves from $2,610 to $359 per MW under repricing and $1,793 under net available supply. In NSW the same two tests move $72,381 to $70,447 and $92,399 per MW.

[Open the self-contained interactive briefing](index.html) for half-hour contributors, MW scenarios and link flows.

Each case replays the median MW still to come at the same forecast lead on 2026-12-09, 2026-12-10, 2026-12-11. A measures repricing across $300. B includes availability changes and can be negative. They are alternative views of the same offers. Each region is shocked separately.

## Daily estimates

|Region|Case|Mean $/MWh|Peak $/MWh|Above $300|Cap $/MW|Cap change|Edge rows|
|---|---|---:|---:|---:|---:|---:|---:|
|QLD|Raw PD|$218.03|$5,000.00|4|$2,609.79|—|—|
|QLD|A · Repriced|$113.49|$821.10|4|$359.44|-2,250.3|4|
|QLD|B · Net available|$184.61|$3,396.02|4|$1,792.50|-817.3|7|
|NSW|Raw PD|$3,196.21|$23,200.00|17|$72,380.88|—|—|
|NSW|A · Repriced|$3,114.75|$23,200.00|17|$70,447.45|-1,933.4|0|
|NSW|B · Net available|$4,031.86|$23,200.00|17|$92,399.29|+20,018.4|0|

**QLD at 19:00** The two estimates differ most here. From $5,000.00/MWh, repricing +283.0 MW gives $821.10. The net change of +40.0 MW gives $3,396.02.

**NSW at 17:30** The two estimates differ most here. From $588.00/MWh, repricing +0.0 MW gives $588.00. The net change of -165.0 MW gives $16,912.21.

**The $300 threshold** Neither median replay takes a spike below $300. At the largest published easing of 500 MW, 11 of 21 regional spikes fall below $300.

## Queensland

Raw PD first reaches its peak of $5,000.00/MWh at 19:00. Across the 4 spike intervals, the largest average unit shifts are BRAEMAR7 (Braemar B) at +160.0 MW in case A and OAKEY1 (Oakey Power Station) at -155.0 MW in case B.

## New South Wales

Raw PD first reaches its peak of $23,200.00/MWh at 13:30. Across the 17 spike intervals, the largest average unit shifts are URANQ13 (Uranquinty) at +40.7 MW in case A and ER02 (Eraring) at -91.2 MW in case B.

## Run history

QLD moved from $14,549 to $2,610 per MW across the available pairs. NSW moved from $88,640 to $72,381 per MW across the available pairs.

On 2026-12-12 we used the first two reference days until the third day’s files were available. The check uses publication proxies and counts each run and delivery separately. Repeated deliveries are correlated. A lower mean absolute error (MAE) is better.

## Method

The sixth dispatch offer is the historical endpoint. Case A counts the minimum matched MW moved from strictly above $300 to below it. Case B measures the signed change in MW offered below $300 after each unit’s maximum availability. Batteries are excluded.

For each case, delivery and region we select the day with the middle regional total. If days tie we average their unit contributions. Counts and names refer to matched historical offers. They cannot establish what a participant will do tomorrow or allocate causal price effects.

One additional MW of cheap supply is approximated by one MW less local demand. AEMO solves network flows under each shock. Adding import movements again would double count them. Flows do not measure secure physical transfer capability.

We interpolate linearly between neighbouring published points. Relief beyond 500 MW and tightening beyond 1,000 MW use the last published point. The separate relief stress extends the final slope to at most 1,000 MW, bounded by −$1,000 and $23,200. Actual price changes may be discontinuous.

The cap is half the positive excess over $300 for each half-hour. A realised washout requires all six dispatch prices below $300. These three historical replays show possible outcomes. They cannot establish their likelihood.

Run 2026121324 · pricing run 1 · intervention 0. Paired header 2026-12-13 15:39:47 · local receipt 2026-12-13 15:45:10 · snapshot built 2026-12-13 16:03:59. All times are fixed NEM time, UTC+10. 0 missing slots, 1 pending pairs and 0 source errors.
