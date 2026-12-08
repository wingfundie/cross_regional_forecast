# How to add generator offer data to the attribution study

The v1 study builds each regional stack from unit availability and assumed fuel costs. Offer data replaces those assumptions with what each portfolio actually offered. Follow this guide when you are ready to add it. Offer data adds four things the v1 study cannot measure:

- **Offer-revealed fuel cost.** The price at which each coal and gas unit offers its bulk capacity, by day. It replaces the fixed coal costs (NSW A$80, QLD A$70, VIC A$50/MWh) and the 10 GJ/MWh gas proxy.
- **Offered depth below A$300.** The MW each region offers at or below A$300/MWh, capped at unit availability, against residual demand. It replaces the availability-based A$300 margin.
- **Revealed hedge cover.** The share of a portfolio's capacity offered near the market floor, compared with its retail load. It replaces the dispatched-output proxy.
- **Repricing against new supply.** Rebids that move existing MW between price bands, distinguished from changes in declared availability, as in the one-day case in `rebid_mistress/RESULTS_SUMMARY.md`.

## Know the source files before you download

AEMO's MMSDM archive changed format in August 2024. Sizes are compressed bytes read from the NEMWEB directory listings on 8 December 2026.

| Months | Files | Size per month |
|---|---|---|
| 2021-10 to 2024-07 | `PUBLIC_DVD_BIDPEROFFER` (in two parts from at least 2022-06) and `PUBLIC_DVD_BIDDAYOFFER` | 1.5 GB (2021-11) to 7.5 GB (2024-07) for BIDPEROFFER. 47 to 64 MB for BIDDAYOFFER. |
| 2024-08 onward | `PUBLIC_ARCHIVE#BIDPEROFFER_D#FILE01` and `PUBLIC_ARCHIVE#BIDDAYOFFER_D#FILE01` | About 140 to 175 MB and 2 MB |

The `_D` tables hold the offer in effect for each dispatch interval. The older full tables hold every rebid, so you have to select the offer that was effective for each interval yourself. In the full tables the effective offer is the latest `OFFERDATE` at or before the interval, within the trading day.

Band prices (`PRICEBAND1` to `PRICEBAND10`) live in BIDDAYOFFER, one row per unit per trading day and offer. Band volumes (`BANDAVAIL1` to `BANDAVAIL10`) and `MAXAVAIL` live in BIDPEROFFER, one row per unit per interval.

## Stay inside the 5 GB storage cap

`data/congestion_attribution_v1/` must stay under 5 GB in total, including scratch files. Check with `nemic.attribution.common.reserve` before each download.

1. Download one archive part at a time to `data/congestion_attribution_v1/scratch/`. The largest single part is 3.96 GB, so check that the reserve covers it before you start.
2. Read the CSV member straight from the zip with `zipfile.ZipFile.open` and `pandas.read_csv(..., chunksize=...)`. Do not extract it. The existing parser in `nemic/experiments/line_outages/offers.py` copies each member to an uncompressed scratch CSV, so it does not fit the cap. Rewrite that step before you reuse it.
3. Keep only `BIDTYPE == "ENERGY"` rows.
4. Aggregate each chunk to the output grain below and append it to the month's parquet file.
5. Record the URL, bytes, SHA-256 and retrieval time in the month's meta JSON, then delete the archive part.

## Aggregate to one compact table per month

Write `data/congestion_attribution_v1/offers/YYYY-MM.parquet` with one row per unit and hour:

| Column | Meaning |
|---|---|
| `DUID` | Unit |
| `hour_start` | Interval end minus five minutes, floored to the hour, fixed UTC+10 |
| `maxavail_mw` | Mean `MAXAVAIL` |
| `mw_le_0`, `mw_le_50`, `mw_le_100`, `mw_le_150`, `mw_le_300` | Mean MW offered at or below each price, capped at `MAXAVAIL` |
| `bulk_price` | Price of the band that holds the 50th percentile of the unit's offered MW |
| `rebids` | Count of new offers that took effect in the hour |

The registry in `data/congestion_attribution_v1/reference/unit_registry.parquet` adds fuel, region and portfolio at analysis time. At this grain one month is about 500 units × 720 hours, or 360,000 rows. That is a few megabytes per month.

## Run the work in two phases

1. **Compact files first.** Process 2024-08 to 2026-06 from the `_D` tables. That is 23 months and about 3.5 GB of downloads, held one month at a time. Expect each month to take minutes.
2. **Decide on the backfill.** Compare the offer-based A$300 margin with the availability-based margin from v1 over 2024-08 to 2026-06. The test is whether the offer-based margin separates days with and without cap-band residue more cleanly, measured as the difference in cap-band frequency between the lowest and highest margin quartiles of comparable days.
3. **Backfill only if it helps.** If the offer-based margin wins, process 2021-10 to 2024-07 from the full tables. That is about 100 to 150 GB of downloads, held one part at a time. Expect it to take several days on a home connection. If it does not win, stop and record the result in `execution/congestion_attribution_v1/decisions.tsv`.

## Plug the offers into the analysis

Add an `offers` stage module under `nemic/attribution/` and register it in `nemic/attribution/__main__.py`. Then change three inputs in the analysis stage:

- In the regional stack, replace the fixed coal cost and the gas proxy with the MW-weighted `bulk_price` of the region's coal and gas units for each day and block.
- Replace availability below A$300 with `mw_le_300` summed by region.
- Replace the revealed-cover proxy with each portfolio's `mw_le_0` against its estimated retail load.

Keep the v1 assumption-based columns next to the offer-based ones. The report should show both, so a reader can see how much the assumptions moved each conclusion.

## Add the price-setter detail if you need it

The v1 study already reads AEMO's daily `NemPriceSetter` files to check which technology set price. If you need the band and offer behind each price setter, join the setter's DUID and interval to the offers table and read the band price that it cleared in.
