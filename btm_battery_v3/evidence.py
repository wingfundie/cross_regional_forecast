"""Copy only compact checked research outputs to the offline evidence package."""

from __future__ import annotations
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import platform
import shutil

import numpy as np
import pandas as pd

from . import diagnostics, sensitivities
from .acquire import freeze
from .accounting import TOL
from .evaluate import checked_evaluation
from .jobs import config
from .prospective import original_issues, read_issue, shadow_index, verified_shadow
from .storage import ROOT, REGIONS, hash_file, key, read, save
from .walkforward import checked_paths

OUTPUT = ROOT / "reports/btm_battery_v3"
EVAL_TABLES = (
    "metrics",
    "selection",
    "paired",
    "sensitivity_gains",
    "decisions",
    "slices",
    "by_lead",
    "demand_episodes",
    "spike_episodes",
    "paths",
    "regional",
    "price_events",
    "samples",
)
ANALYSIS_TABLES = (
    "accounting",
    "qed",
    "qed_nem",
    "resolution",
    "query_invariance",
    "spike_summary",
    "spike_details",
)
CASE_TABLES = ("registration_revisions", "stock_scenarios", "sensitivities")


def read_csv(folder, name):
    return pd.read_csv(folder / (name + ".csv"))


def legacy_sa(dest, diagnostic):
    """Matched prior simulated actions. Only use a verified archived comparison."""
    old = ROOT / "data/btm_battery"
    review = old / "review_20261221/evidence"
    m2 = old / "models/test_m2_issue_time_mpc_30min.parquet"
    trace = review / "sa_starts.csv"
    if not (m2.exists() and trace.exists() and (review / "inputs.json").exists()):
        return None
    expected = read(review / "inputs.json")[m2.relative_to(ROOT).as_posix()]
    if hash_file(m2) != expected:
        raise ValueError("Prior diagnostic input changed")
    d = pd.read_parquet(
        m2,
        columns=["region", "time", "rrp", "vpp_discharge_mw", "fleet_vpp_mw"],
        filters=[("region", "=", "SA1")],
    )
    d = d[(d.time > diagnostics.WARM) & (d.time <= diagnostics.END) & (d.rrp >= 300.0)]
    first = pd.read_csv(trace, parse_dates=["time"])
    first = first[(first.time > diagnostics.WARM) & (first.time <= diagnostics.END)]
    v3 = read_csv(diagnostic, "spike_summary").set_index("region").loc["SA1"]
    starts = read_csv(diagnostic, "spike_details")
    times = pd.DatetimeIndex(starts.loc[starts.region == "SA1", "start"])
    if (
        len(d) != v3.high_price_steps
        or not times.equals(pd.DatetimeIndex(first.time))
        or not (first.time.isin(d.time)).all()
    ):
        raise ValueError("SA event universes differ")
    table = pd.DataFrame(
        [
            dict(
                model="v2 retrospective controller",
                high_price_steps=len(d),
                above_quarter=int((d.vpp_discharge_mw > 0.25 * d.fleet_vpp_mw).sum()),
                episodes=len(first),
                below_20pct_soc=int((first.vpp_soc_start < 0.20).sum()),
            ),
            dict(
                model="v3 causal state replay",
                **{
                    k: int(v3[k])
                    for k in (
                        "high_price_steps",
                        "above_quarter",
                        "episodes",
                        "below_20pct_soc",
                    )
                },
            ),
        ]
    )
    table.to_csv(dest / "sa_replay.csv", index=False)
    return {
        p.relative_to(ROOT).as_posix(): hash_file(p)
        for p in (m2, trace, review / "inputs.json")
    }


def copy_csv(source, dest, name):
    file = source / (name + ".csv")
    shutil.copyfile(file, dest / file.name)
    if hash_file(file) != hash_file(dest / file.name):
        raise ValueError("Evidence copy failed")


def forward_by_origin(root, eligible, shadows, matched, cutoff):
    """Show the original issue, bundle and support of every forward comparison."""
    rows = []
    for origin, physical in sorted(eligible.items()):
        issued, manifest = read_issue(physical)
        folder = shadows.get(physical.name)
        shadow = verified_shadow(folder) if folder else None
        paired = matched[matched.forecast_id == physical.name]
        d = paired.loc[paired.shadow_id.notna()]
        bundle_id = shadow["identity"]["model"] if shadow else ""
        digest = ""
        if bundle_id:
            bundle = root / "evaluation" / bundle_id
            spec = read(bundle / "manifest.json")
            if key(spec["signature"]) != bundle_id:
                raise ValueError("Wrong recorded forward bundle")
            coefficients = {
                r: hash_file(bundle / (r + "_coefficients.json")) for r in REGIONS
            }
            if any(
                coefficients[r] != spec["files"][r + "_coefficients.json"]
                for r in REGIONS
            ):
                raise ValueError("Modified forward coefficients")
            digest = key(coefficients)
        if len(d) and (not folder or not d.shadow_id.eq(folder.name).all()):
            raise ValueError("Mismatched shadow and physical issues")
        rows.append(
            dict(
                origin=origin,
                forecast_id=physical.name,
                written_at=manifest["written_at"],
                snapshot=manifest["identity"]["snapshot"],
                code=key(manifest["identity"]["code"]),
                correction_code=(
                    key(shadow["identity"].get("code", {})) if shadow else ""
                ),
                protocol=key(manifest["identity"]["protocol"]),
                input_cutoff=manifest["identity"]["input_cutoff"],
                scheduled=len(issued),
                due=int((issued.delivery_end <= cutoff).sum()),
                matched=len(paired),
                paired=len(d),
                shadow_id=folder.name if shadow else "",
                shadow_written=shadow["written_at"] if shadow else "",
                model=bundle_id,
                coefficients=digest,
                mean_nem_rooftop_mw=issued.rooftop_mw.sum() / issued.lead.nunique(),
                mean_nem_passive_mw=issued.passive_demand_reduction_mw.sum()
                / issued.lead.nunique(),
                mean_nem_tariff_mw=issued.tariff_demand_reduction_mw.sum()
                / issued.lead.nunique(),
                mean_nem_vpp_mw=issued.vpp_demand_reduction_mw.sum()
                / issued.lead.nunique(),
                aemo_mae_mw=(d.aemo - d.truth).abs().mean() if len(d) else np.nan,
                control_mae_mw=(d.control - d.truth).abs().mean() if len(d) else np.nan,
                candidate_mae_mw=(
                    (d.candidate - d.truth).abs().mean() if len(d) else np.nan
                ),
                interval_coverage=(
                    d.truth.between(d.shadow_low_mw, d.shadow_high_mw).mean()
                    if len(d)
                    else np.nan
                ),
            )
        )
    return pd.DataFrame(rows)


def check_windows(plan, ledger, through):
    """Do not replace a missed decision with an easier origin or a later fit."""
    declared = pd.Timestamp(plan["declared_nem"])
    fixed = pd.DataFrame(plan["conditions"])
    fixed["origin"] = pd.to_datetime(fixed.origin)
    n = len(plan["regions"]) * plan["leads"]
    if (
        fixed.origin.duplicated().any()
        or fixed.origin.le(declared).any()
        or list(REGIONS) != plan["regions"]
        or plan["leads"] != config()["horizon_steps"]
    ):
        raise ValueError("Invalid forward check plan")
    rows = []
    for slot in fixed.itertuples():
        row = dict(
            origin=slot.origin,
            period=slot.period,
            planned=n,
            eligible=0,
            pairs=0,
            state="Pending" if slot.origin > through else "Missed",
        )
        record = ledger[ledger.origin == slot.origin]
        if len(record) > 1:
            raise ValueError("Repeated issue in forward check")
        if len(record):
            choice = record.iloc[0]
            row["state"] = "Ineligible"
            if (
                choice.code == plan["physical_code"]
                and choice.protocol == plan["protocol"]
                and choice.correction_code == plan["correction_code"]
                and choice.model == plan["model"]
                and choice.coefficients == plan["coefficients"]
                and choice.scheduled == n
                and declared
                <= pd.Timestamp(choice.input_cutoff)
                <= pd.Timestamp(choice.written_at)
                <= pd.Timestamp(choice.shadow_written)
                <= slot.origin
            ):
                if not 0 <= choice.paired <= choice.due <= n:
                    raise ValueError("Invalid paired count")
                row.update(
                    eligible=n,
                    pairs=int(choice.paired),
                    state=(
                        "Complete" if choice.paired == n else "Waiting for observations"
                    ),
                    **{
                        col: choice[col]
                        for col in (
                            "forecast_id",
                            "shadow_id",
                            "mean_nem_rooftop_mw",
                            "mean_nem_passive_mw",
                            "mean_nem_tariff_mw",
                            "mean_nem_vpp_mw",
                            "aemo_mae_mw",
                            "control_mae_mw",
                            "candidate_mae_mw",
                            "interval_coverage",
                        )
                    },
                )
        rows.append(row)
    return pd.DataFrame(rows)


# Keep the three original battery paths available when the latest issue changes.
# Total regional demand and the fitted demand correction belong in separate files.
BATTERY_FIELDS = {
    "region": "region",
    "origin": "origin",
    "delivery_end": "delivery_end",
    "lead": "lead",
    "vpp_net_mw": "net_discharge_mw",
    "detail_solar_charge_mw": "solar_charge_mw",
    "detail_grid_charge_mw": "grid_charge_mw",
    "detail_discharge_mw": "gross_discharge_mw",
    "vpp_soc_mwh": "stored_mwh",
    "vpp_soc_frac": "charge_fraction",
    "vpp_demand_reduction_mw": "demand_reduction_mw",
    "detail_vpp_net_mw": "vpp_segment_net_mw",
    "passive_net_mw": "passive_net_mw",
    "tariff_net_mw": "tariff_net_mw",
    "rooftop_mw": "issued_rooftop_mw",
}


def forward_check(root, ledger, through, dest):
    """The optional finite test belongs only to the store in which it was declared."""
    path = root / "jobs/forward_check"
    if not path.is_dir():
        return None
    plan = read(ROOT / "configs/btm_battery_v3_forward_check.json")
    token = key(plan)
    if read(path / (token + ".json")) != plan:
        raise ValueError("Forward check specification changed")
    rows = check_windows(plan, ledger, through)
    rows.to_csv(dest / "forward_check.csv", index=False)
    save(dest / "forward_check.json", plan)
    paths = []
    for slot in rows.loc[rows.eligible > 0].itertuples():
        issued, _ = read_issue(root / "forecasts" / slot.forecast_id)
        if not issued.origin.eq(slot.origin).all() or len(issued) != slot.eligible:
            raise ValueError("Battery path does not match the planned decision")
        part = issued[list(BATTERY_FIELDS)].rename(columns=BATTERY_FIELDS)
        part.insert(0, "period", slot.period)
        part["forecast_id"] = slot.forecast_id
        paths.append(part)
    if paths:
        pd.concat(paths, ignore_index=True).to_csv(
            dest / "forward_batteries.csv", index=False
        )
    return dict(
        plan=token,
        requested=int(rows.planned.sum()),
        eligible=int(rows.eligible.sum()),
        matched=int(rows.pairs.sum()),
    )


def forward_example(eligible, shadows, matched, dest):
    """Keep one issued horizon in the brief, even as the local history grows."""
    paired = [shadows[d.name] for _, d in sorted(eligible.items()) if d.name in shadows]
    if not paired:
        return None
    path = paired[-1]
    model = verified_shadow(path)
    ident = model["identity"]
    cols = [
        "region",
        "origin",
        "lead",
        "delivery_end",
        "aemo",
        "candidate_name",
        "candidate",
        "shadow_adjustment_mw",
        "shadow_low_mw",
        "shadow_high_mw",
        "baseline_name",
        "baseline",
        "control",
    ]
    example = pd.read_csv(
        path / "shadow.csv", usecols=cols, parse_dates=["origin", "delivery_end"]
    )[cols]
    pairs = matched.loc[matched.shadow_id.notna()]
    current = pairs.loc[pairs.shadow_id == path.name]
    observed = ["truth", "issued", "receipt", "member_hash"]
    if len(current):
        by = ["origin", "lead", "region", "delivery_end"]
        example = example.merge(
            current[by + observed], how="left", on=by, validate="one_to_one"
        )
        if example.truth.count() != len(current):
            raise ValueError("Unmatched forward truth in example")
    else:
        for col in observed:
            example[col] = pd.NA
    example.rename(
        columns={
            "truth": "actual_mw",
            "issued": "actual_issued",
            "receipt": "actual_received",
            "member_hash": "actual_member_hash",
            "aemo": "aemo_mw",
            "candidate": "candidate_mw",
            "baseline": "baseline_mw",
            "control": "control_mw",
        }
    ).to_csv(dest / "forward_example.csv", index=False)
    return dict(
        origin=ident["origin"],
        model=ident["model"],
        model_ready=ident["model_ready"],
        source=ident["physical_issue"],
        shadow=path.name,
        issued=model["written_at"],
        example_matches=len(current),
        pairs=len(pairs),
        origins=pairs.origin.nunique(),
        deliveries=pairs.delivery_end.nunique(),
        aemo_mae_mw=(pairs.aemo - pairs.truth).abs().mean() if len(pairs) else None,
        shadow_mae_mw=(
            (pairs.candidate - pairs.truth).abs().mean() if len(pairs) else None
        ),
    )


def forward(root, dest):
    root = Path(root)
    m = read(root / "forward_scores/latest.json")
    directory = root / "forward_scores" / m["id"]
    if m != read(directory / "manifest.json") or key(m["signature"]) != directory.name:
        raise ValueError("Wrong forward evaluation")
    for k, sig in m["files"].items():
        if hash_file(directory / k) != sig:
            raise ValueError("Changed forward outcomes")
    eligible, audit = original_issues(root)
    shadows = shadow_index(root)
    sources = [
        [
            d.name,
            hash_file(d / "manifest.json"),
            hash_file(shadows[d.name] / "manifest.json") if d.name in shadows else None,
        ]
        for _, d in sorted(eligible.items())
    ]
    if sources != m["signature"]["issues"] or m["signature"]["audit"] != key(
        audit.to_dict("records")
    ):
        raise ValueError(
            "Forward issues have changed. Rerun score before gathering evidence."
        )
    for tab in ("issues", "forward", "shadow"):
        if (directory / (tab + ".csv")).stat().st_size > 3:
            copy_csv(directory, dest, tab)
    have_inputs = "input_scores.csv" in m["files"]
    if have_inputs:
        copy_csv(directory, dest, "input_scores")
    matched = pd.read_csv(
        directory / "matched.csv", parse_dates=["origin", "delivery_end"]
    )
    ledger = forward_by_origin(
        root, eligible, shadows, matched, pd.Timestamp(m["signature"]["asof"])
    )
    ledger.to_csv(dest / "forward_origins.csv", index=False)
    most_recent = eligible[max(eligible)]
    d, f = read_issue(most_recent)
    columns = [
        "region",
        "origin",
        "delivery_end",
        "lead",
        "aemo_mw",
        "demand_mw",
        "price_forecast",
        "rooftop_mw",
        "temperature_c",
        "stock_month",
        "detail_fleet_mw",
        "detail_fleet_mwh",
        "detail_opening_mwh",
        "detail_charge_mw",
        "detail_solar_charge_mw",
        "detail_grid_charge_mw",
        "detail_discharge_mw",
        "detail_loss_mwh",
        "detail_vpp_mw",
        "detail_vpp_net_mw",
        "detail_vpp_charge_mw",
        "detail_vpp_soc_start_frac",
        "detail_vpp_discharge_mw",
        "detail_incremental_dr_mw",
        "detail_balance_residual_mwh",
    ]
    d[
        columns
        + [
            model + suffix
            for model in ("single", "passive", "tariff", "vpp")
            for suffix in ("_net_mw", "_demand_reduction_mw", "_soc_mwh", "_soc_frac")
        ]
    ].to_csv(dest / "latest_issue.csv", index=False)
    v = pd.read_csv(most_recent / "vintages.csv", dtype=str)
    v.to_csv(dest / "latest_vintages.csv", index=False)
    return dict(
        score_id=m["id"],
        input_scores=have_inputs,
        validation=forward_check(
            root, ledger, pd.Timestamp(m["signature"]["asof"]), dest
        ),
        shadow=forward_example(eligible, shadows, matched, dest),
        scored=m["scored"],
        scheduled=m["scheduled"],
        issues=m["eligible_issues"],
        last_cutoff=m["signature"]["asof"],
        forecast_id=most_recent.name,
        written_at=f["written_at"],
        input_cutoff=f["identity"]["input_cutoff"],
        start=f["identity"]["start"],
        origin=f["identity"]["origin"],
        end=f["identity"]["end"],
        bridge=f["identity"]["state_bridge"],
        forecast_manifest=hash_file(most_recent / "manifest.json"),
    )


def tree(root):
    """Coherent cache identities. None of the calculations below train a model."""
    root = Path(root)
    paths = checked_paths(root)
    return (
        paths,
        checked_evaluation(root),
        diagnostics.checked(root),
        sensitivities.checked(root, paths),
    )


def aggregate_paths(paths, eval_dir, dest):
    audits = []
    scores = []
    for r in REGIONS:
        audits.append(read_csv(paths, r + "_physics"))
        q = pd.read_parquet(
            eval_dir / (r + "_predictions.parquet"),
            columns=[
                "origin",
                "lead",
                "truth",
                "candidate",
                "aemo",
                "baseline",
                "control",
                "delivery_end",
            ],
        )
        q = q.sort_values(["origin", "lead"])
        if q.duplicated(["origin", "lead"]).any():
            raise ValueError("Duplicate score rows")
        # Aggregating by lead band is reported separately. Here the unique
        # half-hour target count exposes the overlap across repeated forecasts.
        scores.append(
            dict(
                region=r,
                targets=q.delivery_end.nunique(),
                origins=q.origin.nunique(),
                rows=len(q),
                first_delivery=q.delivery_end.min(),
                last_delivery=q.delivery_end.max(),
                **{
                    k + "_mae_mw": (q[k] - q.truth).abs().mean()
                    for k in ("aemo", "control", "candidate", "baseline")
                },
            )
        )
    pd.concat(audits, ignore_index=True).to_csv(
        dest / "forecast_physics.csv", index=False
    )
    pd.DataFrame(scores).to_csv(dest / "demand_summary.csv", index=False)


def timing_tables(root, dest):
    """Count fallback to an older issue across the warm-up and decision grid."""
    manifest = read(root / "books/latest.json")
    selected = pd.read_parquet(root / "coverage/selected_runs.parquet")
    table = []
    quarantine = []
    for product in ("pd", "pv", "demand", "weather"):
        rows = []
        for f in manifest["files"]:
            if f["product"] != product:
                continue
            p = root / "shards" / f["shard"] / "runs.parquet"
            if hash_file(p) != f["contents"][p.name]:
                raise ValueError("Modified vintage index")
            rows.append(
                pd.read_parquet(
                    p,
                    columns=[
                        "issued",
                        "proxy_ready",
                        "run_id",
                        "version",
                        "member",
                        "member_hash",
                        "product",
                    ],
                )
            )
        index = pd.concat(rows, ignore_index=True)
        bad = index.version.str.startswith("rejected:")
        quarantine.append(index.loc[bad])
        index["ready"] = index[["issued", "proxy_ready"]].max(axis=1)
        index = index.sort_values("ready")
        index["newest"] = index.issued.cummax()
        eligible = selected[
            (selected["product"] == product) & selected.run_id.notna()
        ].sort_values("origin")
        q = pd.merge_asof(
            eligible[["origin", "issued", "age_minutes"]],
            index[["ready", "newest"]],
            left_on="origin",
            right_on="ready",
            direction="backward",
        )
        if q.newest.isna().any() or (q.issued > q.newest).any():
            raise ValueError("Invalid issue availability")
        table.append(
            dict(
                product=product,
                paths=len(q),
                quarantined=int(bad.sum()),
                earlier_complete_issue=int(q.issued.lt(q.newest).sum()),
                median_age_min=q.age_minutes.median(),
                p95_age_min=q.age_minutes.quantile(0.95),
                max_age_min=q.age_minutes.max(),
            )
        )
    pd.DataFrame(table).to_csv(dest / "timing.csv", index=False)
    pd.concat(quarantine, ignore_index=True).to_csv(
        dest / "quarantine.csv", index=False
    )


def import_ranges(regional, studies):
    """Bound the implied group means if the published gap and ratio are rounded.

    These are arithmetic rounding bounds, not sampling intervals. The study
    and model have different populations. No inferred value enters the model.
    """
    result = []
    for row in studies.itertuples():
        d = regional[(regional.study == row.study) & (regional.model == row.model)]
        if (
            len(d) != len(REGIONS)
            or set(d.region) != set(REGIONS)
            or not (d.proxy_units > 0).all()
        ):
            raise ValueError("Incomplete study cohort")
        without, with_battery = np.average(
            d[["no_battery_signed_kw", "with_battery_signed_kw"]],
            axis=0,
            weights=d.proxy_units,
        )
        gap = without - with_battery
        if not (
            np.isclose(gap, row.weighted_gap_kw)
            and without > 0
            and np.isclose(100 * gap / without, row.weighted_percent)
        ):
            raise ValueError("Unreconciled household means")
        small, large = row.reference_kw - 0.05, row.reference_kw + 0.05
        low, high = (row.reference_percent - 0.5) / 100, (
            row.reference_percent + 0.5
        ) / 100
        if small <= 0 or not 0 < low < high < 1:
            raise ValueError("Invalid rounded household benchmark")
        result.append(
            dict(
                study=row.study,
                model=row.model,
                model_pv_kw=without,
                model_battery_kw=with_battery,
                reported_gap_kw=row.reference_kw,
                reported_share_pct=row.reference_percent,
                pv_low_kw=small / high,
                pv_high_kw=large / low,
                battery_low_kw=small / high - small,
                battery_high_kw=large / low - large,
            )
        )
    return pd.DataFrame(result)


def collect(root, output=OUTPUT):
    """Freeze report inputs before rendering. Never copy raw observations or fitted models."""
    root = Path(root)
    output = Path(output)
    paths, eval_dir, diag, case = tree(root)
    dest = output / "evidence"
    dest.mkdir(exist_ok=True, parents=True)
    for f, names in (
        (eval_dir, EVAL_TABLES),
        (diag, ANALYSIS_TABLES),
        (case, CASE_TABLES),
    ):
        for name in names:
            copy_csv(f, dest, name)
    copy_csv(root / "coverage", dest, "input_coverage")
    import_ranges(read_csv(dest, "qed"), read_csv(dest, "qed_nem")).to_csv(
        dest / "household_ranges.csv", index=False
    )
    timing_tables(root, dest)
    aggregate_paths(paths, eval_dir, dest)
    model_ref = legacy_sa(dest, diag)
    latest = forward(root, dest)
    cfg = config()
    raw = read(root / "archive/latest.json")
    from collections import Counter

    raw_types = Counter(e["product"] for e in raw["sources"])
    summary = dict(
        protocol=cfg,
        version="btm-3.0",
        annual_paths=paths.name,
        annual_evaluation=eval_dir.name,
        diagnostics=diag.name,
        stress=case.name,
        legacy_baseline=key(freeze(root)),
        legacy_sa=model_ref,
        sample_end=cfg["historical"]["last_target"],
        annual_timing="archive_proxy",
        input_counts=dict(raw_types),
        acquired_bytes=sum(e["bytes"] for e in raw["sources"]),
        source_manifest=key(raw),
        input_cache=key(read(root / "books/latest.json")),
        forward=latest,
        physics_tolerance=TOL,
        receipts_verified_for_history=False,
        production_enabled=False,
        output_manifests={
            f.name: hash_file(f / "manifest.json")
            for f in (paths, eval_dir, diag, case)
        },
        runtime=dict(
            python=platform.python_version(),
            **{
                p: version(p)
                for p in (
                    "numpy",
                    "pandas",
                    "pyarrow",
                    "numba",
                    "plotly",
                    "Markdown",
                    "tzdata",
                )
            },
        ),
    )
    save(dest / "research.json", summary)
    # Only the declared tables can enter the public evidence package.
    names = ["research.json"] + [
        n + ".csv"
        for n in (
            *EVAL_TABLES,
            *ANALYSIS_TABLES,
            *CASE_TABLES,
            "issues",
            "forward",
            "forward_origins",
            "latest_issue",
            "latest_vintages",
            "input_coverage",
            "demand_summary",
            "forecast_physics",
            "household_ranges",
            "timing",
            "quarantine",
        )
    ]
    if model_ref:
        names.append("sa_replay.csv")
    if latest["shadow"]:
        names.append("forward_example.csv")
    if latest["input_scores"]:
        names.append("input_scores.csv")
    if latest["validation"]:
        names.extend(["forward_check.csv", "forward_check.json"])
        if latest["validation"]["eligible"]:
            names.append("forward_batteries.csv")
    if (read_csv(dest, "forward").shadow_rows > 0).any():
        names.append("shadow.csv")
    save(output / "evidence.json", {n: hash_file(dest / n) for n in sorted(names)})
    return dest


def checked_evidence(output=OUTPUT):
    output = Path(output)
    index = read(output / "evidence.json")
    for file, checksum in index.items():
        if Path(file).name != file or hash_file(output / "evidence" / file) != checksum:
            raise ValueError("Invalid compact evidence file " + file)
    return output / "evidence", index


def pack(output=OUTPUT):
    output = Path(output)
    folder, index = checked_evidence(output)
    with ZipFile(
        output / "evidence.zip", "w", compression=ZIP_DEFLATED, compresslevel=9
    ) as z:
        for name in sorted(index):
            item = ZipInfo("evidence/" + name, date_time=(2026, 1, 1, 0, 0, 0))
            z.writestr(item, (folder / name).read_bytes(), compress_type=ZIP_DEFLATED)
        z.writestr(
            ZipInfo("evidence.json", date_time=(2026, 1, 1, 0, 0, 0)),
            (output / "evidence.json").read_bytes(),
        )
    return output / "evidence.zip"
