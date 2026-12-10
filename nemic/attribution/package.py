"""Stage package: zip the study data and its upstream inputs for a GitHub release, and write the data inventory.

The inventory is generated from the files themselves (rows, columns, coverage, size, SHA-256) plus the source
records the acquisition stages wrote, so it stays true when the data are rebuilt.
"""
import argparse
import csv
from functools import lru_cache
import importlib
import json
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from nemic.attribution.common import DATA, EVIDENCE, REPORT, ROOT, manifest_sha, sha, write_json

REPO = "wingfundie/cross_regional_forecast"
TAG = "congestion-attribution-v1-data"
RELEASE_URL = f"https://github.com/{REPO}/releases/tag/{TAG}"
OUT = ROOT / "data/release/congestion_attribution_v1"
DOCS = ROOT / "execution/congestion_attribution_v1"
STUDY_ZIP = "congestion_attribution_v1_study_data.zip"
UPSTREAM_ZIP = "congestion_attribution_v1_upstream_inputs.zip"
STORED = {".parquet", ".zip", ".png", ".xlsx"}

# One entry per dataset. pattern is relative to the repository root.
DATASETS = [
    # Study data written by this study's stages (release zip 1).
    dict(id="dispatch_hourly", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/dispatch/*.parquet",
         stage="python -m nemic.attribution dispatch",
         what="Hourly mean availability and cleared MW for every scheduled and semi-scheduled unit (DUID). One file per month. Pricing run only (INTERVENTION = 0); hour_start is interval end minus 5 minutes, floored to the hour, fixed UTC+10.",
         source="AEMO MMSDM DISPATCHLOAD monthly archives on NEMWEB. Each month's URL, bytes, SHA-256 and retrieval time are in the matching .json file and in data_sources.csv."),
    dict(id="dispatch_meta", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/dispatch/*.json",
         stage="python -m nemic.attribution dispatch",
         what="Per-month acquisition record for dispatch_hourly: source URL, bytes, SHA-256, rows in and out, missing hours, raw-file deletion.",
         source="Written by the dispatch stage."),
    dict(id="price_setter", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/price_setter/*.parquet",
         stage="python -m nemic.attribution setters",
         what="Every energy-market price-setting record per five-minute interval and region: setting unit, interconnector or constraint, participation factor (increase), band cost, regional price and dispatched market (energy offer or FCAS code). One file per month.",
         source="AEMO NEMDE NemPriceSetter daily XML files on NEMWEB (Data_Archive/Wholesale_Electricity/NEMDE). Per-day URLs and SHA-256 are in the matching .json file and in data_sources.csv."),
    dict(id="price_setter_meta", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/price_setter/*.json",
         stage="python -m nemic.attribution setters",
         what="Per-month acquisition record for price_setter: every daily source file with URL, bytes and SHA-256, missing days and coverage.",
         source="Written by the setters stage."),
    dict(id="unit_registry", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/reference/unit_registry.parquet",
         stage="python -m nemic.attribution registry",
         what="Dated unit registry: DUID, station, region, fuel class, dispatch type, registered MW, registered participant, trading portfolio, validity dates, equity owner note and mapping source. Committed copy: reports/congestion_attribution_v1/evidence/unit_registry.csv.",
         source="AEMO MMSDM standing tables DUDETAILSUMMARY, GENUNITS, DUALLOC and DUDETAIL, plus sourced trading arrangements (URL per row in the source column)."),
    dict(id="unit_registry_meta", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/reference/unit_registry.json",
         stage="python -m nemic.attribution registry",
         what="Registry build record: row counts, unknown fuels and SHA-256 of each input table.", source="Written by the registry stage."),
    dict(id="direction_blocks", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/panel/direction_blocks.parquet",
         stage="python -m nemic.attribution analysis",
         what="One row per direction, day and block (midday 10-15, evening 16-21, overnight). Residue split into energy band (both prices at or below A$300) and cap band, with frequency, severity, volume, lossless and settled cash, swap, clipped and cap-cap spreads and unit cash.",
         source="Derived from data/valuation_v2 five-minute prices, interconnector flows and the settled directional ledger."),
    dict(id="region_blocks", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/panel/region_blocks.parquet",
         stage="python -m nemic.attribution analysis",
         what="One row per hedge case, region, day and block: availability and output by fuel, reconstructed demand, assumed marginal technology and cost, A$300 margin, observed price and NEMDE setter shares.",
         source="Derived from dispatch_hourly, unit_registry, price_setter and the context cost series."),
    dict(id="pair_blocks", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/panel/pair_blocks.parquet",
         stage="python -m nemic.attribution analysis",
         what="One row per direction, day and block: origin and destination marginal technology and cost, natural flow sign, joint class, consistent or counter-natural label, joined to the residue bands.",
         source="Derived from region_blocks and direction_blocks."),
    dict(id="setter_confusion_before_minload", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/setter_confusion_before_minload.csv",
         stage="saved by hand before the coal minimum-load tier was added (decisions.tsv)",
         what="Assumed against observed marginal technology before the coal minimum-load tier, kept as the setter-agreement baseline.",
         source="Earlier output of the analysis stage."),
    dict(id="logs", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/logs/*.log",
         stage="stage runs", what="Console logs of the full acquisition and analysis runs.", source="Written during the runs."),
    dict(id="qa_screenshots", zip=STUDY_ZIP, pattern="data/congestion_attribution_v1/qa/*.png",
         stage="browser QA", what="Desktop and mobile screenshots of report.html taken during verification.", source="Headless Chromium."),
    # Upstream inputs produced by earlier studies (release zip 2).
    dict(id="valuation_prices", zip=UPSTREAM_ZIP, pattern="data/valuation_v2/panel/prices.parquet",
         stage="python -m nemic.valuation (interregional valuation v2; see execution/interregional_valuation_v2/)",
         what="Five-minute regional prices (RRP) and price flags for the five NEM regions, interval-end timestamps, October 2021 onward.",
         source="AEMO MMSDM DISPATCHPRICE via NEMWEB; download plan in data/valuation_v2/download_plan.json."),
    dict(id="valuation_interconnectors", zip=UPSTREAM_ZIP, pattern="data/valuation_v2/panel/interconnectors.parquet",
         stage="python -m nemic.valuation (interregional valuation v2; see execution/interregional_valuation_v2/)",
         what="Five-minute interconnector flows (target and metered), losses, marginal loss factors and limits for every physical link.",
         source="AEMO MMSDM DISPATCHINTERCONNECTORRES via NEMWEB."),
    dict(id="valuation_directional_ledger", zip=UPSTREAM_ZIP, pattern="data/valuation_v2/settlement/directional_5min.parquet",
         stage="python -m nemic.valuation (interregional valuation v2 settlement stage)",
         what="Five-minute settled residue by SRA direction (positive and negative parts) and pooled net flow per border.",
         source="AEMO settlement residue (SETIRSURPLUS) pooled by direction; see reports/interregional_valuation_research_v3."),
    dict(id="drivers_panel", zip=UPSTREAM_ZIP, pattern="data/processed/drivers.parquet",
         stage="original six-link pipeline, written by nemic/prepare.py (see run_pipeline.py)",
         what="Half-hourly regional demand, wind and solar availability and related drivers, September 2023 onward. Used only to check the demand reconstruction.",
         source="AEMO DISPATCHREGIONSUM and related tables via NEMWEB."),
    dict(id="constraint_features", zip=UPSTREAM_ZIP, pattern="data/constraint_*_2y/months/*/constraint_features_5min.parquet",
         stage="python -m nemic.constraint_longitudinal run --config configs/constraint_<link>_2y.json",
         what="Five-minute constraint state per link and month (which constraint sets each limit, headroom), September 2024 to August 2026. Used to pick constraint families.",
         source="AEMO DISPATCHCONSTRAINT and GENCONDATA via NEMWEB."),
    dict(id="constraint_unit_sensitivities", zip=UPSTREAM_ZIP, pattern="data/constraint_*_2y/months/*/unit_sensitivities.parquet",
         stage="python -m nemic.constraint_longitudinal run --config configs/constraint_<link>_2y.json",
         what="Unit coefficients in each constraint equation per month. Used for constraint co-ownership by portfolio.",
         source="AEMO SPDCONNECTIONPOINTCONSTRAINT via NEMWEB."),
    dict(id="dudetailsummary", zip=UPSTREAM_ZIP, pattern="data/constraint_*_2y/standing/DUDETAILSUMMARY.parquet",
         stage="constraint study standing-data ingest",
         what="AEMO unit registration history (participant, region, dispatch type, start and end dates) back to 1998.",
         source="AEMO MMSDM DUDETAILSUMMARY."),
    dict(id="standing_zips", zip=UPSTREAM_ZIP, pattern="data/raw/PUBLIC_ARCHIVE%23*%23FILE01%23202607010000.zip",
         stage="downloaded by the rebid study",
         what="AEMO standing tables GENUNITS (fuel), DUALLOC (unit to generator) and DUDETAIL (registered capacity), July 2026 snapshot.",
         source="NEMWEB MMSDM 2026-07 archive."),
]
UPSTREAM_ONLY = {"valuation_prices", "valuation_interconnectors", "valuation_directional_ledger", "drivers_panel",
                 "constraint_features", "constraint_unit_sensitivities", "dudetailsummary", "standing_zips"}
STANDING_NAMES = ("GENUNITS", "DUALLOC", "DUDETAIL")

EVIDENCE_NOTES = {
    "unit_registry.csv": "Committed copy of the dated unit registry.",
    "retail_shares.csv": "Residential electricity customer shares by gentailer, state and financial year (AER Schedule 2, ESC Victoria). Used to estimate retail load.",
    "residue_bands_quarterly.csv": "Quarterly residue by direction and band with frequency, severity, volume, losses and the swap, clipped and cap-cap spreads.",
    "stack_states_quarterly.csv": "Quarterly regional stack state per hedge case and block: availability and output by fuel, assumed marginal technology shares, observed setter shares, demand, prices.",
    "setter_confusion.csv": "Assumed against observed (NEMDE) marginal technology by region and block, with local-setter share.",
    "natural_flow_summary.csv": "Day-block and cash shares by joint class and by consistent, counter-natural or balanced flow, for all years, 2022 and excluding 2022. Rows with joint_class 'all' are subtotals.",
    "state_values.csv": "Per direction, season, block and joint class: day counts, frequency, energy and cap cash per unit and spreads with P10, P50 and P90, and a representative day.",
    "quarter_view_examples.csv": "Historical and shifted state-frequency quarter values for QLDNSW and VICNSW.",
    "portfolio_positions.csv": "Portfolio availability, output, retail load, sold swaps and caps and net position by region, quarter, block and hedge case.",
    "revealed_cover.csv": "Portfolio output in hours below A$50/MWh against estimated retail load.",
    "constraint_coownership.csv": "Two constraint families per direction with portfolio coefficient shares and each owner's net position in the destination.",
    "portfolio_flow_relation.csv": "Residue and counter-natural frequency by thirds of the destination gentailers' net position.",
    "prior_findings_check.csv": "Published figures from valuation v3 and the congestion-drivers report against this study's recomputation.",
    "demand_reconstruction.csv": "Reconstructed regional demand against the drivers panel by region and month.",
    "remote_setter_residue.csv": "Share of residue earned in intervals whose NSW price was set entirely outside NSW.",
    "context/gas_daily.csv": "Daily gas prices: STTM Sydney, Brisbane and Adelaide ex ante and the Victorian DWGM 6am price, A$/GJ.",
    "context/lgc_quarterly.csv": "Quarter-end LGC spot price, transcribed from Clean Energy Regulator Quarterly Carbon Market Reports.",
    "context/coal_newc_monthly.csv": "World Bank 'Coal, Australian' monthly price (US$/t) and AUDUSD (FRED EXUSAL).",
    "context/policy_events.csv": "Dated policy and plant events affecting coal, gas and the stack, one source URL each.",
    "context/sources.json": "Canonical and fetched URL, bytes, SHA-256 and retrieval date for every context source.",
    "context/basslink_loss_shares.csv": "Historical Basslink FROMREGIONLOSSSHARE. Select T-V-MNSP1 from MMSDM MARKET_CONFIG INTERCONNECTORCONSTRAINT (August 2026 FILE01 snapshot), retain highest VERSIONNO per EFFECTIVEDATE. SHA-256 of extracted source Parquet: a7013047239a41af220b223119a5945c0b62c9f4fdcee1892167c50aede539b6.",
}


def _files(pattern):
    return sorted(p for p in ROOT.glob(pattern) if p.is_file())


@lru_cache(maxsize=None)
def _profile(path):
    """Rows, column names and time coverage for one file; None where the format has no table."""
    if path.suffix == ".parquet":
        f = pq.ParquetFile(path)
        cols = [c for c in f.schema_arrow.names if not c.startswith("__index")]
        tcol = next((c for c in ("interval_end", "hour_start", "time", "day", "SETTLEMENTDATE") if c in cols), None)
        span = (None, None)
        if tcol:
            t = pd.to_datetime(pq.read_table(path, columns=[tcol]).column(0).to_pandas())
            span = (t.min(), t.max())
        elif f.schema_arrow.pandas_metadata and "time" in json.dumps(f.schema_arrow.pandas_metadata.get("index_columns", [])):
            t = pd.read_parquet(path, columns=[]).index
            span = (t.min(), t.max())
        return f.metadata.num_rows, cols, span
    if path.suffix == ".csv":
        with path.open(encoding="utf-8") as fh:
            reader = csv.reader(fh)
            cols = next(reader, [])
            return sum(1 for _ in reader), cols, (None, None)
    return None, [], (None, None)


def _fmt_span(lo, hi):
    if lo is None or pd.isna(lo):
        return ""
    return f"{pd.Timestamp(lo):%Y-%m-%d %H:%M} to {pd.Timestamp(hi):%Y-%m-%d %H:%M}"


def build_zip(name, members):
    """Write a deterministic zip with an INDEX.csv of every member's bytes and SHA-256."""
    OUT.mkdir(parents=True, exist_ok=True)
    target, tmp = OUT / name, OUT / (name + ".tmp")
    index = [("path", "bytes", "sha256")] + [(p.relative_to(ROOT).as_posix(), p.stat().st_size, sha(p)) for p in members]
    with zipfile.ZipFile(tmp, "w") as z:
        text = "\n".join(",".join(map(str, r)) for r in index) + "\n"
        z.writestr(zipfile.ZipInfo("INDEX.csv", date_time=(2026, 1, 1, 0, 0, 0)), text, compress_type=zipfile.ZIP_DEFLATED)
        for p in members:
            mode = zipfile.ZIP_STORED if p.suffix in STORED else zipfile.ZIP_DEFLATED
            z.write(p, p.relative_to(ROOT).as_posix(), compress_type=mode)
    tmp.replace(target)
    return {"name": name, "bytes": target.stat().st_size, "sha256": sha(target), "members": len(members),
            "member_bytes": sum(p.stat().st_size for p in members),
            "url": f"https://github.com/{REPO}/releases/download/{TAG}/{name}"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m nemic.attribution package")
    ap.add_argument("--no-zip", action="store_true", help="rewrite the inventory from an existing package record")
    args = ap.parse_args(argv)
    record_path = OUT / "package.json"
    if not args.no_zip and (DATA / "corridors").is_dir():
        ap.error("Use --no-zip for the corridor edition: the two existing release assets belong to the earlier study.")
    catalogue = []
    for d in DATASETS:
        files = _files(d["pattern"])
        if d["id"] == "standing_zips":
            files = [p for p in files if any(f"%23{n}%23" in p.name for n in STANDING_NAMES)]
        profiles = [_profile(p) for p in files]
        rows = [r for r, _, _ in profiles if r is not None]
        lows = [s[0] for _, _, s in profiles if s[0] is not None]
        highs = [s[1] for _, _, s in profiles if s[1] is not None]
        cols = profiles[0][1] if profiles else []
        catalogue.append({**d, "files": files, "n_files": len(files), "rows": sum(rows) if rows else None,
                          "columns": cols, "first": min(lows) if lows else None, "last": max(highs) if highs else None,
                          "bytes": sum(p.stat().st_size for p in files)})
    if args.no_zip:
        record = json.loads(record_path.read_text("utf-8"))
    else:
        zips = {}
        for name in (STUDY_ZIP, UPSTREAM_ZIP):
            members = [p for c in catalogue if c["zip"] == name for p in c["files"]]
            zips[name] = build_zip(name, members)
        record = {"tag": TAG, "release_url": RELEASE_URL, "zips": zips}
        write_json(record_path, record)
    write_inventory(catalogue, record)


def source_register():
    """Every raw external source the study read: URL, bytes, SHA-256, retrieval time."""
    rows = []
    for stage, table in (("dispatch", "AEMO MMSDM DISPATCHLOAD"), ("price_setter", "AEMO NEMDE NemPriceSetter")):
        for meta in sorted((DATA / stage).glob("*.json")):
            m = json.loads(meta.read_text("utf-8"))
            for s in m["sources"]:
                rows.append(dict(dataset=stage, table=table, period=s.get("day") or m["month"], url=s["url"],
                                 bytes=s.get("bytes"), sha256=s.get("sha256"), retrieved=s.get("retrieved_at")))
    for s in json.loads((EVIDENCE / "context/sources.json").read_text("utf-8")):
        rows.append(dict(dataset="context", table=Path(s["canonical_url"]).name, period=None, url=s["canonical_url"],
                         bytes=s.get("bytes"), sha256=s.get("sha256"), retrieved=s.get("retrieved"),
                         read_via=s.get("read_url")))
    for s in json.loads((DATA / "reference/unit_registry.json").read_text("utf-8"))["inputs"]:
        path = Path(s["path"].replace("\\", "/"))
        ref = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else (
            path.as_posix() if not path.is_absolute() and path.as_posix().startswith("data/") else path.name)
        rows.append(dict(dataset="registry", table=path.name, period=None, url=ref,
                         bytes=s.get("bytes"), sha256=s.get("sha256"), retrieved=None))
    return pd.DataFrame(rows)


def _released_members(record):
    """Do not assign a current file to a historic release by glob or name alone."""
    members = {}
    for name, info in record["zips"].items():
        archive = OUT / name
        if not archive.is_file():
            continue
        if sha(archive) != info["sha256"]:
            raise ValueError(f"{name}: archive differs from recorded release")
        with zipfile.ZipFile(archive) as z, z.open("INDEX.csv") as stream:
            from io import TextIOWrapper
            for row in csv.DictReader(TextIOWrapper(stream, encoding="utf-8")):
                members[(name, row["path"])] = row["sha256"]
    return members


def _public_artifacts():
    groups = {
        "report and evidence": [p for p in REPORT.rglob("*") if not {"qa", "__pycache__"}.intersection(p.relative_to(REPORT).parts)],
        "research and release code": (p for p in (ROOT / "nemic/attribution").rglob("*.py")
                                      if "v2" not in p.relative_to(ROOT / "nemic/attribution").parts),
        "research tests": [*(ROOT / "tests").glob("test_attribution*.py"), *(ROOT / "tests").glob("test_corridor_*.py")],
        "research protocol and source review": [ROOT / "GLOSSARY.md", *DOCS.glob("*.md")],
        "release checks and decisions": [DOCS / "check_corridor_layout.py", DOCS / "decisions.tsv"],
        "data inventories": [DOCS / "data_inventory.csv", DOCS / "data_sources.csv"],
    }
    for role, paths in groups.items():
        for path in sorted(p for p in paths if p.is_file()):
            yield dict(path=path.relative_to(ROOT).as_posix(), role=role, bytes=path.stat().st_size,
                       sha256=manifest_sha(path))


def write_inventory(catalogue, record):
    DOCS.mkdir(parents=True, exist_ok=True)
    rows = []
    released = _released_members(record)
    for c in catalogue:
        for p in c["files"]:
            n, cols, span = _profile(p)
            rel = p.relative_to(ROOT).as_posix()
            raw_hash = sha(p)
            available = released.get((c["zip"], rel)) == raw_hash
            rows.append(dict(dataset=c["id"], path=rel, bytes=p.stat().st_size, sha256=raw_hash,
                             rows=n, columns=len(cols) or None, first=span[0], last=span[1],
                             release_asset=c["zip"] if available else "local; archived bytes not verified",
                             produced_by=c["stage"]))
    for p in sorted(EVIDENCE.rglob("*")):
        if p.is_file():
            n, cols, _ = _profile(p)
            rows.append(dict(dataset="evidence", path=p.relative_to(ROOT).as_posix(), bytes=p.stat().st_size, sha256=sha(p),
                             rows=n, columns=len(cols) or None, first=None, last=None, release_asset="git",
                             produced_by="analysis, registry, context or report stage"))
    work = DATA / "corridors"
    if work.is_dir():
        provenance = pd.read_csv(EVIDENCE / "corridor_provenance.csv", keep_default_na=False)
        seen = {row["path"] for row in rows}
        for rec in provenance.itertuples():
            if rec.path in seen:
                continue
            # Only data and local derived inputs go in the data inventory; code
            # and reports have a separate LF-normalised publication inventory.
            if not rec.path.startswith(("data/", "local_exports/")):
                continue
            p = ROOT / rec.path
            rows.append(dict(dataset="corridor dependency", path=rec.path, bytes=p.stat().st_size if p.is_file() else None,
                             sha256=rec.sha256, release_asset="local; not supplied by the v1 archives",
                             produced_by="see corridor_sources.csv, corridor_supplement_sources.csv and corridor_provenance.csv"))
        seen.update(provenance.path)
        for p in sorted(work.rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and rel not in seen and p.suffix in (".json", ".parquet"):
                rows.append(dict(dataset="corridor cache", path=rel, bytes=p.stat().st_size, sha256=sha(p),
                                 release_asset="local; not supplied by the v1 archives",
                                 produced_by="python -m nemic.attribution corridors --step all"))
    pd.DataFrame(rows).to_csv(DOCS / "data_inventory.csv", index=False)
    sources = source_register()
    sources.to_csv(DOCS / "data_sources.csv", index=False)
    (DOCS / "DATA_INVENTORY.md").write_text(render(catalogue, record, sources), encoding="utf-8")
    if work.is_dir():
        pd.DataFrame(_public_artifacts()).to_csv(DOCS / "corridor_release_inventory.csv", index=False)


def _cols(cols, limit=14):
    shown = ", ".join(f"`{c}`" for c in cols[:limit])
    return shown + (f" and {len(cols) - limit} more" if len(cols) > limit else "")


def render(catalogue, record, sources):
    z = record["zips"]
    mb = lambda b: f"{b / 1e6:,.1f} MB"
    lines = [
        "# Data inventory for congestion attribution v1",
        "",
        "This file lists every dataset the study reads or writes: what it holds, where it came from, which command makes it, and where to get a copy. `python -m nemic.attribution package` regenerates it from the files themselves, so the counts, coverage and hashes below match the data on disk when it ran.",
        "",
        "## Where the data lives",
        "",
        "Git holds code, documents and compact evidence. Large data stays local. The two release assets below are snapshots of the earlier attribution edition, not a corridor data release.",
        "",
        "| Location | Holds | How to get it |",
        "| --- | --- | --- |",
        "| `reports/congestion_attribution_v1/evidence/` | Compact evidence and source registers | In Git |",
        f"| `{STUDY_ZIP}` ({mb(z[STUDY_ZIP]['bytes'])}, {z[STUDY_ZIP]['members']} files) | Earlier edition's listed dispatch, setters, registry, panels, logs and QA; excludes the corridor caches | [Release asset]({z[STUDY_ZIP]['url']}) |",
        f"| `{UPSTREAM_ZIP}` ({mb(z[UPSTREAM_ZIP]['bytes'])}, {z[UPSTREAM_ZIP]['members']} files) | The files from earlier studies that the analysis reads: five-minute prices, interconnector flows, the settled directional ledger, the drivers panel, constraint features and coefficients, AEMO standing tables | [Release asset]({z[UPSTREAM_ZIP]['url']}) |",
        "",
        f"Release page: [{record['tag']}]({record['release_url']}).",
        "",
        "| Zip | SHA-256 |",
        "| --- | --- |",
        *[f"| `{n}` | `{v['sha256']}` |" for n, v in z.items()],
        "",
        "## Restore the data",
        "",
        "1. Download both zips from the release page.",
        "2. From the repository root, extract them in place. Each zip stores paths relative to the root, so `data/...` lands where the code expects it:",
        "",
        "   ```powershell",
        f"   Expand-Archive {STUDY_ZIP} -DestinationPath . -Force",
        f"   Expand-Archive {UPSTREAM_ZIP} -DestinationPath . -Force",
        "   ```",
        "3. Check each file against the `INDEX.csv` in its own zip. `data_inventory.csv` names a release asset only where the local archive and member hash were verified. An unverified local file is not a promise about release contents.",
        "4. `python -m nemic.attribution analysis` rebuilds the earlier analysis; its archives alone do **not** reproduce the corridor edition.",
        "",
        "To rebuild the study data from AEMO instead, run the `dispatch`, `setters`, `registry` and `context` stages. `README.md` in this folder lists the commands.",
        "",
        "## Corridor edition: additional inputs and rebuild",
        "",
        "Start with the upstream data identified by repository-relative path and raw SHA-256 in `corridor_provenance.csv` under report evidence. Restore those inputs from the named source products and applicable upstream study workflows. `corridor_sources.csv` and `corridor_supplement_sources.csv` distinguish retained files from absent or denied requests. Do not replace unavailable records with zeros.",
        "",
        "Run `python -m nemic.attribution corridors --step sources` for the source register and targeted retrievals, `--step panel` for dependency-addressed monthly parquet checkpoints, then `--step compare` for frozen discovery, comparisons and accounting. `--step all` runs these stages in order. The local `data/congestion_attribution_v1/corridors/` manifests and caches are not in the legacy ZIPs. Rendering does not fetch them.",
        "",
        "Finish with `python -m nemic.attribution report`, `python -m nemic.attribution package --no-zip`, then `python -m nemic.attribution verify`. `corridor_release_inventory.csv` lists the public release artifacts with LF-normalised publication hashes (except itself, to avoid a self-hash); `data_inventory.csv` records raw-byte hashes. The report manifest commits its inputs and the comparison manifest commits the public comparison outputs.",
        "",
        "## Datasets",
        "",
        "Each row is one dataset. Monthly files are grouped. `data_inventory.csv` lists every file with its own rows, coverage and SHA-256.",
        "",
    ]
    for c in catalogue:
        lines += [
            f"### `{c['id']}`",
            "",
            f"- **Path:** `{c['pattern']}` ({c['n_files']} file{'s' if c['n_files'] != 1 else ''}, {mb(c['bytes'])})",
            f"- **Holds:** {c['what']}",
            f"- **Source:** {c['source']}",
            f"- **Made by:** {c['stage']}",
            f"- **Previous-edition archive family:** `{c['zip']}`; see each file's verified availability in `data_inventory.csv`.",
        ]
        if c["rows"] is not None:
            lines.append(f"- **Rows:** {c['rows']:,}")
        if c["first"] is not None:
            lines.append(f"- **Coverage:** {_fmt_span(c['first'], c['last'])} (time column as stored)")
        if c["columns"]:
            lines.append(f"- **Columns:** {_cols(c['columns'])}")
        lines.append("")
    lines += [
        "## Evidence tables in Git",
        "",
        "These files sit in `reports/congestion_attribution_v1/evidence/`. The report cites them by number. Files named `report_*.csv` are aggregates the report stage writes so that every number in the text has a file behind it.",
        "",
        "| File | Rows | Holds |",
        "| --- | ---: | --- |",
    ]
    from nemic.attribution.chapters import CHAPTERS
    from nemic.attribution.report import SOURCES

    labels = {href.removeprefix("evidence/"): label for module in CHAPTERS
              for _, label, href in importlib.import_module(f"nemic.attribution.chapters.{module}").SOURCES
              if href.startswith("evidence/")}
    labels.update({href.removeprefix("evidence/"): label for _, label, href in SOURCES if href.startswith("evidence/")})
    for p in sorted(EVIDENCE.rglob("*")):
        if p.is_file():
            rel = p.relative_to(EVIDENCE).as_posix()
            n, _, _ = _profile(p)
            note = EVIDENCE_NOTES.get(rel) or labels.get(rel, "")
            lines.append(f"| `{rel}` | {'' if n is None else f'{n:,}'} | {note} |")
    by = sources.groupby("dataset").agg(files=("url", "size"), bytes=("bytes", "sum")).reset_index() if len(sources) else pd.DataFrame()
    lines += [
        "",
        "## External sources",
        "",
        "`data_sources.csv` lists earlier-edition source records. For corridor material, consult the separate source and supplement registers in report evidence. A recorded hash identifies source bytes, not a guarantee that its publisher provides perpetual access.",
        "",
        "| Dataset | Source files | Bytes read |",
        "| --- | ---: | ---: |",
        *[f"| {r.dataset} | {r.files:,} | {'' if pd.isna(r.bytes) or not r.bytes else f'{int(r.bytes):,}'} |" for r in by.itertuples()],
        "",
        "| Publisher | What the study used | Where |",
        "| --- | --- | --- |",
        "| AEMO (NEMWEB MMSDM) | DISPATCHLOAD, DUDETAILSUMMARY, GENUNITS, DUALLOC, DUDETAIL, DISPATCHPRICE, DISPATCHINTERCONNECTORRES, settlement residue | https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/ |",
        "| AEMO (NEMWEB NEMDE) | NemPriceSetter daily files | https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/ |",
        "| AEMO gas markets | STTM price and withdrawals, DWGM prices and demand (read through Wayback Machine captures because aemo.com.au blocks scripts) | `context/sources.json` |",
        "| Clean Energy Regulator | Quarterly Carbon Market Reports, LGC spot | `context/lgc_quarterly.csv` source_url column |",
        "| World Bank, FRED | Pink Sheet 'Coal, Australian'; AUDUSD (EXUSAL) | `context/sources.json` |",
        "| AER, Essential Services Commission | Retail customer numbers and shares | `retail_shares.csv` source_url column |",
        "| Company and government pages | Unit trading arrangements, policy events | `unit_registry.csv` source column, `context/policy_events.csv` |",
        "",
    ]
    return "\n".join(lines)
