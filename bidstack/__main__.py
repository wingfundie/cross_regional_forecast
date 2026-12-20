"""CLI entrypoints for the standalone NEM Quarterly Bid Stack Engine."""

from __future__ import annotations

import argparse
import json
import time

import polars as pl

from bidstack.config import CONFIG_DIR, DATA_DIR, EXECUTION_DIR, LOCAL_MOUNTS
from bidstack.contracts.local_mounts import (
    audit_local_mounts,
    load_daily_lgc_series,
    load_stage_a_offer_inventory,
)
from bidstack.contracts.manifest import DiskGuard, sha256_file, write_json_manifest
from bidstack.contracts.roster import write_roster_artifacts
from bidstack.ingest.compact_d import process_compact_d_month
from bidstack.ingest.dudetail_mlf import load_dudetailsummary_parquet
from bidstack.ingest.stage_a_runner import PER_KEEP_COLS, run_stage_a_ingest


def _read_local_per(path):
    """Decode repeated AEMO date strings once per Parquet dictionary entry."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    dates = ["OFFERDATE", "INTERVAL_DATETIME", "SETTLEMENTDATE"]
    keys = ["DUID", "BIDTYPE", "DIRECTION"]
    table = pq.read_table(
        path, columns=list(PER_KEEP_COLS), read_dictionary=dates + keys
    )
    out = {}
    for name in table.column_names:
        column = table[name]
        if name in dates:
            encoded = column.combine_chunks()
            parsed = pc.strptime(
                encoded.dictionary, format="%Y/%m/%d %H:%M:%S", unit="us"
            )
            column = pc.take(parsed, encoded.indices)
        out[name] = pl.from_arrow(column)
    return pl.DataFrame(out)


def _regional_dispatch():
    """Read precisely the local 5-minute regional summaries spanning Q3 trading days."""
    import pandas as pd

    base = DATA_DIR.parent / "tables" / "DISPATCHREGIONSUM"
    ext = (
        DATA_DIR.parent
        / "forecast_experiments"
        / "conditional_regimes_v1"
        / "extension"
        / "DISPATCHREGIONSUM"
    )
    files = [
        base / "PUBLIC_ARCHIVE#DISPATCHREGIONSUM#FILE01#202607010000.parquet",
        *sorted(base.glob("PUBLIC_DISPATCHIS_202608??.parquet")),
        ext / "PUBLIC_ARCHIVE#DISPATCHREGIONSUM#FILE01#202609010000.parquet",
        ext / "PUBLIC_DISPATCHIS_20261001.parquet",
    ]
    cols = [
        "SETTLEMENTDATE",
        "REGIONID",
        "INTERVENTION",
        "TOTALDEMAND",
        "NETINTERCHANGE",
        "DISPATCHABLEGENERATION",
        "DISPATCHABLELOAD",
        "SEMISCHEDULE_CLEAREDMW",
        "BDU_CLEAREDMW_LOAD",
    ]
    df = pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True)
    df = df[
        df.REGIONID.isin(["NSW1", "QLD1"]) & df.INTERVENTION.astype(int).eq(0)
    ].copy()
    df["SETTLEMENTDATE"] = pd.to_datetime(df.SETTLEMENTDATE)
    df = df.set_index(["REGIONID", "SETTLEMENTDATE"], verify_integrity=True)
    for c in cols[3:]:
        df[c] = pd.to_numeric(df[c])
    df["BDU_CLEAREDMW_LOAD"] = df.BDU_CLEAREDMW_LOAD.fillna(0)
    return df, {str(f.relative_to(DATA_DIR.parent)): sha256_file(f) for f in files}


def _balance_audit(path, regional):
    """The local targets are signed scheduled output, including battery charging."""
    import pandas as pd
    import numpy as np

    frame = pd.read_parquet(path)
    grid = pd.Timestamp("2026-07-01 04:05") + pd.to_timedelta(
        frame.index * 5, unit="min"
    )
    audit = {
        "balance_file": path.name,
        "sha256": sha256_file(path),
        "first_end": str(grid.min()),
        "last_end": str(grid.max()),
        "regions": {},
    }
    for region, prefix in (("NSW1", "n"), ("QLD1", "q")):
        r = regional.loc[region].reindex(grid)
        if r.isna().any().any() or not grid.is_unique:
            raise ValueError(
                f"Incomplete regional dispatch data for {path.name}, {region}"
            )
        scheduled = frame[prefix + "_target"].to_numpy()
        net = (
            scheduled
            + r.SEMISCHEDULE_CLEAREDMW
            - (r.DISPATCHABLELOAD - r.BDU_CLEAREDMW_LOAD)
        )
        residual = net - r.NETINTERCHANGE - r.TOTALDEMAND
        absolute_pct = 100 * residual.abs() / r.TOTALDEMAND
        if not np.isfinite(absolute_pct).all():
            raise ValueError("Nonfinite balance residual")
        audit["regions"][region] = dict(
            intervals=len(grid),
            mean_error_mw=float(residual.mean()),
            mae_mw=float(residual.abs().mean()),
            max_abs_error_mw=float(residual.abs().max()),
            max_abs_error_pct=float(absolute_pct.max()),
            worst_interval_end=str(absolute_pct.idxmax()),
            at_or_above_one_pct=int((absolute_pct >= 1).sum()),
            max_abs_net_generation_error_mw=float(
                (net - r.DISPATCHABLEGENERATION + r.DISPATCHABLELOAD).abs().max()
            ),
            demand_mwh=float(r.TOTALDEMAND.sum() / 12),
            supply_after_interchange_mwh=float((net - r.NETINTERCHANGE).sum() / 12),
        )
    return audit


def run_phase0_sandbox() -> dict:
    """Zero-download Phase 0 verification on local data/q3_dispatch_2026/ (Jul-Sep 2026)."""
    import pandas as pd

    mounts = audit_local_mounts()
    missing_mounts = [k for k, v in mounts.items() if not v["exists"]]
    if missing_mounts:
        raise FileNotFoundError(
            f"Missing required read-only local mounts: {missing_mounts}"
        )

    roster_df = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    active = (
        roster_df[roster_df.active_in_stage_a]
        .sort_values("valid_to")
        .drop_duplicates("DUID", keep="last")
    )
    flag = active[active.cohort_tier == "flagship"]
    residual = active[active.cohort_tier == "residual"]
    roster_summary = dict(
        roster_rows=len(roster_df),
        active_duids_total=len(active),
        flagship_duids=len(flag),
        flagship_stations=flag.station.nunique(),
        flagship_model_entities=flag.model_entity.nunique(),
        flagship_mw=float(flag.registered_mw.sum()),
        reporting_buckets=active.reporting_bucket.nunique(),
        residual_duids=len(residual),
        residual_pools=residual.model_entity.nunique(),
        residual_mw=float(residual.registered_mw.sum()),
        stage_a_start="2024_08",
        coal_prior_rows=len(pd.read_csv(CONFIG_DIR / "coal_priors.csv")),
    )
    regional, sources = _regional_dispatch()
    lgc_df = load_daily_lgc_series()
    inv_stage_a = load_stage_a_offer_inventory()

    guard = DiskGuard()
    reserve_check = guard.reserve(
        pending_bytes=50_000_000, label="phase0_sandbox_verify"
    )

    sandbox_dir = LOCAL_MOUNTS.q3_2026_sandbox_dir
    month_audits = {}
    out_dir = DATA_DIR / "phase0_sandbox_audit"
    out_dir.mkdir(parents=True, exist_ok=True)

    for ym in ("202607", "202608", "202609"):
        start = time.perf_counter()
        day_df = pd.read_parquet(sandbox_dir / f"BIDDAYOFFER_D_{ym}.parquet")
        per_df = _read_local_per(sandbox_dir / f"BIDPEROFFER_D_{ym}.parquet")
        dud_df = load_dudetailsummary_parquet(
            sandbox_dir / f"DUDETAILSUMMARY_{ym}.parquet"
        )

        res = process_compact_d_month(
            day_df=day_df,
            per_df=per_df,
            dudetail_df=dud_df,
            roster_df=roster_df,
            lgc_daily_df=lgc_df,
            keep_10band_flagship=True,
        )

        del per_df
        tables = {
            "entity_hourly": res.entity_hourly_gen,
            "entity_evening_hh": res.entity_evening_hh_gen,
            "flagship_10band_daily": res.flagship_10band_daily,
            "flagship_10band_changes": res.flagship_10band_changes,
            "vre_lgc_hourly": res.vre_lgc_hourly,
            "load_hourly": res.load_hourly,
        }
        res.audit["output_bytes"] = {}
        res.audit["output_sha256"] = {}
        for name, df in tables.items():
            path = out_dir / f"{name}_{ym}.parquet"
            df.to_parquet(path, compression="zstd", compression_level=9, index=False)
            res.audit["output_bytes"][path.name] = path.stat().st_size
            res.audit["output_sha256"][path.name] = sha256_file(path)
        res.audit["parquet_bytes_zstd9"] = {
            name.split("_" + ym)[0] + "_kb": size / 1000
            for name, size in res.audit["output_bytes"].items()
        }
        res.audit["balance"] = _balance_audit(
            sandbox_dir / f"balance{int(ym[-2:])}.parquet", regional
        )
        for region in res.audit["balance"]["regions"].values():
            if (
                region["intervals"] != res.audit["native_intervals"]
                or region["at_or_above_one_pct"]
            ):
                raise ValueError(f"Failed regional dispatch balance for {ym}")
        if (
            res.audit["regions"] != ["NSW1", "QLD1"]
            or res.audit["join"]["unmatched_rows"]
            or res.audit["join"]["quarantined_multi_ladder_keys"]
            or res.audit["missing_lf_rows"]
            or res.audit["unregistered_gen_rows"]
        ):
            raise ValueError(f"Failed sandbox registration or join validation for {ym}")
        res.audit["source_sha256"] = {
            f.name: sha256_file(f)
            for f in sandbox_dir.glob(f"*_{ym}.parquet")
            if f.name.startswith(("BIDDAY", "BIDPER", "DUDETAIL"))
        }
        res.audit["elapsed_seconds"] = round(time.perf_counter() - start, 6)
        month_audits[ym] = res.audit

    balances = [
        r for a in month_audits.values() for r in a["balance"]["regions"].values()
    ]
    summary = {
        "balance_summary": {
            "region_intervals": sum(r["intervals"] for r in balances),
            "max_abs_error_mw": max(r["max_abs_error_mw"] for r in balances),
            "max_abs_error_pct": max(r["max_abs_error_pct"] for r in balances),
            "dispatch_balance_below_one_pct": all(
                r["at_or_above_one_pct"] == 0 for r in balances
            ),
            "independent_operational_demand_verified": False,
        },
        "phase": "phase0_sandbox",
        "coverage": "NSW1 and QLD1 only. Q3 2026 is reserved for prospective confirmation.",
        "balance_basis": "balance*.parquet signed scheduled target + SEMISCHEDULE_CLEAREDMW - (DISPATCHABLELOAD - BDU_CLEAREDMW_LOAD) - NETINTERCHANGE - TOTALDEMAND. NEM interval ends, non-intervention dispatch. No volume LF scaling. DISPATCHREGIONSUM TOTALDEMAND is a dispatch demand proxy. The local files contain no independent OPERATIONAL_DEMAND series.",
        "regional_dispatch_hashes": sources,
        "timing_scope": "Monthly local reads, transformation, six Zstd-9 writes, balance and input hashes. Shared mount and regional data setup excluded.",
        "stage_a_inventory_files": int(len(inv_stage_a)),
        "stage_a_inventory_months": int(inv_stage_a["month"].nunique()),
        "stage_a_transfer_gb": round(float(inv_stage_a["bytes"].sum()) / 1e9, 3),
        "roster": roster_summary,
        "disk_guard": reserve_check,
        "sandbox_months": month_audits,
    }
    write_json_manifest(EXECUTION_DIR / "phase0_sandbox_manifest.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="NEM Quarterly Bid Stack Engine CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audit-mounts", help="Audit all read-only local repository mounts")
    sub.add_parser("roster", help="Regenerate flagship cohort roster and coal priors")
    sub.add_parser(
        "phase0-sandbox",
        help="Run zero-download Phase 0 validation on Q3 2026 local data",
    )
    p_pil = sub.add_parser(
        "pilot-a", help="Run Phase 1 Pilot A (2024_08 and 2026_06 compact _D streaming)"
    )
    p_pil.add_argument("--force", action="store_true", help="Re-ingest even if cached")
    p_sa = sub.add_parser(
        "ingest-stage-a",
        help="Stream-ingest Stage A compact _D months (2024_08..2026_06)",
    )
    p_sa.add_argument(
        "--months", nargs="*", default=None, help="Optional subset of YYYY_MM months"
    )
    p_sa.add_argument(
        "--no-10band",
        action="store_true",
        help="Skip flagship change-encoded 10-band store",
    )
    p_sa.add_argument("--force", action="store_true", help="Re-ingest even if cached")

    sub.add_parser("weather-spine", help="Build hourly weather and calibrated traces")
    sub.add_parser("run-phase2", help="Stage A historical diagnostics")
    sub.add_parser("run-phase4", help="Rolling proxy evaluation and model selection")
    for command in ("run-forecast", "serve", "export-html"):
        cli = sub.add_parser(command)
        if command == "export-html":
            cli.add_argument("--manifest")
            cli.add_argument("--output")
        else:
            cli.add_argument(
                "--pack",
                default=str(
                    CONFIG_DIR / "assumption_packs/2027_q1_summer_reference.json"
                ),
            )
            cli.add_argument("--seed", type=int, default=42)
            cli.add_argument("--paths", type=int, default=200)
            cli.add_argument("--lead", type=int, choices=(1, 90), default=90)
            cli.add_argument("--illustrative", action="store_true")
            if command == "serve":
                cli.add_argument("--port", type=int, default=8070)
    args = parser.parse_args()
    if args.cmd == "weather-spine":
        from bidstack.ingest.weather_spine import build

        return build()
    if args.cmd in {"run-phase2", "run-phase4", "run-forecast", "serve", "export-html"}:
        from bidstack import pipeline

        if args.cmd == "run-phase2":
            result = pipeline.phase2()
        elif args.cmd == "run-phase4":
            result = pipeline.phase4()
        else:
            result = pipeline.forward(args)
        print(json.dumps(result, indent=2, default=str))
        return
    if args.cmd == "audit-mounts":
        print(json.dumps(audit_local_mounts(), indent=2))
    elif args.cmd == "roster":
        print(json.dumps(write_roster_artifacts(), indent=2))
    elif args.cmd == "phase0-sandbox":
        print(json.dumps(run_phase0_sandbox(), indent=2))
    elif args.cmd == "pilot-a":
        print(
            json.dumps(
                run_stage_a_ingest(months=["2024_08", "2026_06"], force=args.force),
                indent=2,
            )
        )
    elif args.cmd == "ingest-stage-a":
        print(
            json.dumps(
                run_stage_a_ingest(
                    months=args.months,
                    keep_10band_flagship=not args.no_10band,
                    force=args.force,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
