# Data budget and download ledger

Hard limit: **5,000 MB (5.0 GB)** total newly downloaded AND stored on disk across the entire BTM battery project (`data/btm_battery/` plus any temporary raw downloads).
Stop-and-replan threshold: **4,000 MB (4.0 GB)** (1.0 GB headroom reserved).

## Pre-existing local workspace assets reused (0 MB newly downloaded)

These files already existed in the workspace before this task started and are read in place without copying raw archives:

- `data/processed/regional_30min.parquet` (19.0 MB). Five NEM regions, 30-minute demand, rooftop PV, wind, solar, dispatchable load, non-scheduled generation (`2023-09-01` to `2026-09-01`).
- `data/processed/prices.parquet` (3.0 MB). Five NEM regions, 30-minute RRP (`2023-09-01` to `2026-09-01`).
- `data/processed/weather_30min.parquet` (5.1 MB). Fifteen NEM weather points, 30-minute temperature, shortwave radiation, cloud cover, wind, humidity (`2023-08-31` to `2026-09-02`).
- `data/tables/DISPATCHPRICE/`, `data/tables/DISPATCHREGIONSUM/`, `data/tables/ROOFTOP_PV_ACTUAL/`. Extracted 5-minute NEMWEB tables already cached locally.

## Download ledger (newly fetched for BTM project)

| # | Timestamp (UTC) | Source | URL or asset | Est. size (MB) | Actual downloaded (MB) | On-disk retained (MB) | Cumulative downloaded (MB) | Status |
|---|---|---|---|---:|---:|---:|---:|---|
| 1 | 2026-12-15T17:21:00Z | CER SRES Postcode | `sgu-battery-capacity-2011-to-present-and-totals` | 0.351 | 0.351 | 0.193 | 0.351 | OK (parquet, raw deleted) |
| 2 | 2026-12-15T17:21:03Z | CER SRES Postcode | `sgu-battery-installations-2011-to-present-and-totals` | 0.120 | 0.120 | 0.057 | 0.471 | OK (parquet, raw deleted) |
| 3 | 2026-12-15T17:21:05Z | CER Voluntary Hist | `historical-voluntary-state-data-battery-installation-small-scale-systems` | 0.001 | 0.001 | 0.006 | 0.472 | OK (parquet, raw deleted) |
| 4 | 2026-12-15T17:21:07Z | CER Voluntary Hist XLSX | `historical-voluntary-state-data-battery-installation-small-scale-systems-0` | 0.013 | 0.013 | 0.007 | 0.485 | OK (parquet, raw deleted) |
| 5 | 2026-12-15T17:21:12Z | CER SRES Solar PV | `sgu-solar-capacity-2011-to-present-and-totals` | 3.664 | 3.664 | 1.780 | 4.149 | OK (parquet, raw deleted) |
| 6 | 2026-12-15T17:26:00Z | NEMWEB MMSDM 2026_09 | `DISPATCHREGIONSUM`, `DISPATCHPRICE`, `ROOFTOP_PV_ACTUAL` | 8.340 | 8.340 | Merged | 12.489 | OK (streamed, zips discarded) |
| 7 | 2026-12-15T17:26:15Z | NEMWEB MMSDM 2026_10 | `DISPATCHREGIONSUM`, `DISPATCHPRICE`, `ROOFTOP_PV_ACTUAL` | 8.730 | 8.730 | Merged | 21.219 | OK (streamed, zips discarded) |
| 8 | 2026-12-15T17:26:33Z | NEMWEB MMSDM 2026_11 | `DISPATCHREGIONSUM`, `DISPATCHPRICE`, `ROOFTOP_PV_ACTUAL` | 8.310 | 8.310 | 104.040 (30m+5m unified) | 29.529 | OK (streamed, zips discarded) |
| 9 | 2026-12-15T17:26:40Z | Open-Meteo Archive | 5 NEM capital weather points (`2026-09-01` to `2026-12-01`) | 0.440 | 0.440 | 0.190 | 29.969 | OK (merged into 30m/5m) |
| 10 | 2026-12-15T17:31:49Z | NEMWEB MMSDM 2023-2024 | `PUBLIC_DVD_MARKETNOTICEDATA` (LOR1/2/3 extraction) | 0.940 | 0.940 | 0.076 | 30.909 | OK (897 LOR notices extracted; Aug 2024+ absent in archive table) |
| 11 | 2026-12-15T22:47:00Z | NEMWEB MMSDM 2025_12 to 2026_11 | `PUBLIC_DVD_PREDISPATCHPRICE` (`REGION_PRICES`, 12 monthly ZIPs) | 1.250 | 1.201 | 1.056 | 32.110 | OK (87,600 as-of vintages, `receipt_time < delivery_time`, zips discarded) |

## Final totals (verified from v2.0 `manifest.json`)

- **Total newly downloaded:** `32.12 MB` (`0.64%` of 5,000 MB hard limit; summed across all five JSON pull ledgers in `data/btm_battery/`).
- **Total on-disk cache (`data/btm_battery/`):** `249.67 MB` (`4.99%` of 5,000 MB hard limit; includes unified 30-minute and 5-minute market panels, reconciled fleet tables, predispatch price vintages, and v2 backtest outputs, excluding `archive_v1/`; all raw ZIPs and temporary CSVs deleted).
- **Combined downloaded plus on-disk:** `281.79 MB` (`5.64%` of the 5,000 MB budget; `4,718.21 MB` headroom remaining).
