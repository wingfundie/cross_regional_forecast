# Stream-filter-and-prune ingest for Q4 2026 overnight analysis

For the Q4 2026 overnight price study, we stream-download NEMWEB monthly MMSDM archives (Oct–Nov 2026) and daily CURRENT/ARCHIVE feeds (Dec 2026) one file at a time, filter five-minute bid, dispatch, and constraint tables on ingest to 21:05–06:00 NEM time, write ZSTD-compressed Parquet, and delete each raw ZIP immediately after recording its SHA-256 hash and coverage metadata in a manifest. This enforces a hard 3 GB study storage ceiling (with a 2.5 GB automated guard), keeping peak disk around 450–650 MB and resting disk around 180–350 MB.

## Considered Options

- **Retain full raw ZIPs and 24-hour extracted tables:** Rejected because uncompressed/intermediate multi-month `BIDPEROFFER_D`, `DISPATCHLOAD`, and `DISPATCHCONSTRAINT` files would exceed the 3 GB cap.
- **Stop at complete MMSDM months (Oct–Nov 2026):** Rejected because excluding 1–18 Dec 2026 would omit the early-summer December nights most relevant to recent Q4 2026 pricing.

## Consequences

- The overnight dataset (`21:05–06:00` NEM time, preserving a 1-hour evening carryover buffer before `22:05`) remains 100% reproducible locally, with full source provenance hashes.
- Daytime intervals (`06:05–21:00`) are not retained locally; any future daytime analysis of Q4 2026 will re-download the required NEMWEB files.
