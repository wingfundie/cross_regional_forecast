"""Chronological evaluation of demand value on the synchronized research panel."""

from __future__ import annotations
from collections import defaultdict
from pathlib import Path

import pandas as pd

from .correction import fit_region, apply_region
from .engine import source_hashes
from .jobs import config, stage, event
from .metrics import (
    peak_and_ramp,
    statistics,
    score_episodes,
    decide,
    price_diagnostic,
    paired_gain,
)
from .protocol import METHODS, categories
from .storage import DEFAULT, REGIONS, read, save, hash_file, key, now
from .walkforward import checked_paths


def summarize(region, d, bundle, eligible_count, cfg):
    tables = defaultdict(list)

    def append(tab, *, data, **keys):
        tables[tab].append(dict(region=region, **keys, **data))

    season, period = categories(d.delivery_end)
    d = d.assign(season=season, period=period)
    for band, g in d.groupby("band"):
        opts = bundle[band]
        records = []
        for method in METHODS:
            record = statistics(g, method)
            records.append(record)
            append("metrics", band=band, data=record)
            spec = opts["models"][method]
            append(
                "selection",
                band=band,
                method=method,
                data=dict(
                    selection_mae_mw=spec["selection_mae"],
                    interval_radius_mw=spec["radius"],
                    demand_threshold_mw=opts["event_threshold"],
                    alert_threshold_mw=spec["trigger"],
                    alert_tuned=spec["tuned"],
                    selected_baseline=method == opts["baseline"],
                    selected_battery=method == opts["candidate"],
                    **opts["sizes"],
                ),
            )
        paired = paired_gain(g, opts["baseline"], opts["candidate"], cfg)
        append("paired", band=band, data=paired)
        for model in ("single", "passive", "tariff", "vpp"):
            for ref in ("aemo", "control"):
                append(
                    "sensitivity_gains", band=band, data=paired_gain(g, ref, model, cfg)
                )
        append(
            "decisions",
            band=band,
            data=decide(
                records, opts, paired, g.origin.nunique() / eligible_count, cfg
            ),
        )
        append("price_events", band=band, data=price_diagnostic(g))
        for label in ("season", "period"):
            for name, block in g.groupby(label):
                for method in METHODS:
                    append(
                        "slices",
                        band=band,
                        dimension=label,
                        level=name,
                        data=statistics(block, method),
                    )
    for lead, g in d.groupby("lead"):
        for method in METHODS:
            append("by_lead", lead=lead, data=statistics(g, method))
            append(
                "demand_episodes",
                lead=lead,
                method=method,
                data=score_episodes(
                    g.delivery_end, g.truth >= g.event_threshold, g[method + "_alert"]
                ),
            )
        append(
            "spike_episodes",
            lead=lead,
            data=score_episodes(g.delivery_end, g.price_actual >= 300, g.price >= 300),
        )
    for method in (*METHODS, "baseline", "candidate"):
        append("paths", data=peak_and_ramp(d, method, cfg["horizon_steps"]))
        append("regional", data=statistics(d, method))
    return tables


def dependency(paths):
    return dict(
        paths=paths.name,
        manifest=hash_file(paths / "manifest.json"),
        config=config(),
        code=source_hashes("evaluate", "metrics", "protocol", "correction"),
    )


def verify_files(folder, m):
    if m["id"] != folder.name:
        raise ValueError("Wrong evaluation folder")
    for name, sig in m["files"].items():
        if hash_file(folder / name) != sig:
            raise ValueError("Changed evaluation artifact " + name)


def checked_evaluation(root=DEFAULT):
    root = Path(root)
    m = read(root / "evaluation/latest.json")
    dest = root / "evaluation" / m["id"]
    if m != read(dest / "manifest.json") or m["id"] != key(
        dependency(checked_paths(root))
    ):
        raise ValueError("Stale demand evaluation")
    verify_files(dest, m)
    return dest


def calculate(root=DEFAULT):
    root = Path(root)
    with stage(root, "evaluate") as result:
        paths = checked_paths(root)
        signature = dependency(paths)
        cfg = signature["config"]
        dest = root / "evaluation" / key(signature)
        dest.mkdir(parents=True, exist_ok=True)
        if (dest / "manifest.json").exists():
            m = read(dest / "manifest.json")
            verify_files(dest, m)
            save(root / "evaluation/latest.json", m)
            result.update(cached=dest.name)
            return dest
        flags = pd.read_parquet(paths / "origins.parquet")
        rows = []
        for name, g in flags.groupby("partition", sort=False):
            rows.append(
                dict(
                    partition=name,
                    start=g.index.min(),
                    last=g.index.max(),
                    scheduled=len(g),
                    matched=g.matched.sum(),
                    coverage=g.matched.mean(),
                    **{
                        "missing_" + k: int((~g[k]).sum())
                        for k in g
                        if k not in ("partition", "matched")
                    },
                )
            )
        eligible_count = int((flags.partition == "evaluation").sum())
        aggregate = defaultdict(list)
        aggregate["samples"] = rows
        files = []
        for r in REGIONS:
            event(root, "evaluate", "active", campaign=dest.name, region=r)
            d = pd.read_parquet(paths / (r + ".parquet"))
            bundle = fit_region(d, cfg)
            block = d.loc[d.partition == "evaluation"].copy()
            del d
            # Outcomes are kept out of every inference feature contract.
            y = block[["origin", "lead", "truth", "price_actual"]]
            pred = apply_region(
                block.drop(columns=["truth", "price_actual"]), bundle, cfg
            )
            scored = pred.merge(
                y, on=["origin", "lead"], how="left", validate="one_to_one"
            )
            if scored[["truth", "price_actual"]].isna().any().any():
                raise ValueError("Missing held-out labels")
            for tab, entries in summarize(
                r, scored, bundle, eligible_count, cfg
            ).items():
                aggregate[tab].extend(entries)
            save(dest / (r + "_coefficients.json"), bundle)
            scored.to_parquet(
                dest / (r + "_predictions.parquet"), compression="zstd", index=False
            )
            files.extend([r + "_coefficients.json", r + "_predictions.parquet"])
            print(r, len(scored), "evaluation rows", flush=True)
            del block, y, pred, scored
        for tab, entries in aggregate.items():
            name = tab + ".csv"
            pd.DataFrame(entries).to_csv(dest / name, index=False)
            files.append(name)
        if dependency(paths) != signature:
            raise ValueError("Implementation changed during scoring")
        m = dict(
            id=dest.name,
            signature=signature,
            completed=now(),
            files={f: hash_file(dest / f) for f in files},
            promoted=False,
            usage="retrospective proxy, research only",
        )
        save(dest / "manifest.json", m)
        save(root / "evaluation/latest.json", m)
        result.update(campaign=dest.name)
        return dest


if __name__ == "__main__":
    print(calculate())
