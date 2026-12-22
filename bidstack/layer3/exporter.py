"""On-demand single-realization exports. Nothing is written by the HTTP path."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from bidstack.contracts.manifest import sha256_file
from bidstack.layer1.network_envelopes import EDGES
from .engine import (
    BLOCKS,
    HOUR_BLOCK,
    KNOTS,
    META,
    MW,
    RISK,
    algebraic_margin,
    as_pack,
    export_grid,
    guarded_write,
    read_manifest,
    restore,
)
from .trained import SEGMENTS, _reduce_slots, check_curves, reconcile_entity_to_regional


def path_number(manifest, path_id):
    if path_id in manifest["paths"]:
        return manifest["paths"][path_id]["path_id"]
    i = int(path_id)
    if not 0 <= i < manifest["n_paths"]:
        raise ValueError("unknown path")
    return i


def export_frames(
    manifest_path,
    *,
    resolution="block",
    path_id="representative",
    predictor=None,
    vre_supply_mode="clip",
):
    """Round once per entity, then sum exactly. Network bounds stay at native HH.

    For v2 clipped supply the regional download also carries the unrounded
    Q_screen and local margin at each risk knot. They use the exact quantities
    behind the alerts, independently of the quantized reporting hierarchy.
    """
    manifest = read_manifest(manifest_path)
    pack = as_pack(manifest["assumption_pack"])
    dated = pack.schema_version == "2.0"
    if vre_supply_mode not in ("submitted", "clip", "scale"):
        raise ValueError("unknown vre_supply_mode")
    i = path_number(manifest, path_id)
    if resolution not in SEGMENTS:
        raise ValueError("resolution must be block, evening, hour or hh")
    starts, ends = np.asarray(SEGMENTS[resolution]).T * 30
    fleet = restore(manifest, predictor)
    raw = fleet.path(i, resolution, vre_supply_mode=vre_supply_mode)
    d, t, n, _ = raw.shape
    entities = fleet.draws.entities.loc[:, list(META)]
    data = entities.iloc[np.tile(np.arange(n), d * t)].reset_index(drop=True)
    data["path_id"] = i
    data["calendar_date"] = np.repeat(manifest["dates"], n * t)
    data["block_id"] = np.tile(
        np.repeat([BLOCKS[HOUR_BLOCK[s // 60]] for s in starts], n), d
    )
    midnight = pd.DatetimeIndex(manifest["dates"], tz="Etc/GMT-10")
    stamps = midnight.repeat(t) + pd.to_timedelta(np.tile(ends, d), unit="min")
    labels = stamps.strftime("%Y-%m-%dT%H:%M:%S+10:00")
    data["interval_end_nem"] = np.repeat(labels, n)
    keys = ["path_id", "calendar_date", "block_id", "interval_end_nem", "region_id"]
    # 1/1024 MW is exactly representable in both IEEE-754 and decimal CSV.
    data[list(MW)] = export_grid(raw).reshape(-1, len(MW))

    def rollup(frame, by):
        grouped = frame.groupby(by, sort=True, as_index=False)[list(MW)].sum()
        check_curves(grouped[list(MW)].to_numpy())
        return grouped

    buckets = rollup(data, keys + ["reporting_bucket"])
    region = rollup(buckets, keys)
    pd.testing.assert_frame_equal(rollup(data, keys), region, check_exact=True)
    count = len(entities[["region_id", "reporting_bucket"]].drop_duplicates())
    if len(buckets) != d * t * count or len(region) != d * t * len(manifest["regions"]):
        raise ValueError("incomplete reporting hierarchy")
    frames = dict(entity=data, bucket=buckets, region=region)
    if dated:
        frames["fuel"] = rollup(data, keys + ["fuel"])
        pd.testing.assert_frame_equal(
            rollup(frames["fuel"], keys), region, check_exact=True
        )
        if vre_supply_mode == "clip":
            supply = reconcile_entity_to_regional(raw, fleet.draws.reg, columns=RISK)
            demand = _reduce_slots(fleet.x.requirement[i, ..., None], resolution)[
                ..., 0
            ]
            margins = algebraic_margin(supply, demand)
            # Groupby sorts region names, which differs from NEM_REGIONS order.
            slot = labels.get_indexer(region.interval_end_nem)
            area = pd.Index(manifest["regions"]).get_indexer(region.region_id)
            if (slot < 0).any() or (area < 0).any():
                raise ValueError("unmatched interval or region in margin export")
            region["net_requirement_mw"] = demand.reshape(d * t, -1)[slot, area]
            for k, price in enumerate(KNOTS):
                region[f"q_screen_{price}_mw"] = supply[:, :, k].reshape(d * t, -1)[
                    slot, area
                ]
                region[f"algebraic_margin_{price}_mw"] = margins[:, :, k].reshape(
                    d * t, -1
                )[slot, area]
        bounds, losses = fleet.draws.slot_limits(pack)
        names = manifest["links"]
        width = len(names)
        if width != bounds.shape[-1] or width != losses.shape[-1]:
            raise ValueError("network schedule does not match manifest links")
        network_ends = fleet.draws.slot_starts + pd.Timedelta(minutes=30)
        frames["network"] = pd.DataFrame(
            dict(
                path_id=i,
                interval_end_nem=np.repeat(
                    network_ends.strftime("%Y-%m-%dT%H:%M:%S+10:00"), width
                ),
                link=np.tile(names, d * 48),
                from_region=np.tile(
                    [manifest["regions"][a] for a, _ in EDGES[:width]], d * 48
                ),
                to_region=np.tile(
                    [manifest["regions"][b] for _, b in EDGES[:width]], d * 48
                ),
                lower_mw=bounds[:, :, 0].ravel(),
                upper_mw=bounds[:, :, 1].ravel(),
                loss=losses.ravel(),
            )
        )
    run_id = sha256_file(manifest_path)
    for level, frame in frames.items():
        if level != "network":
            frame["vre_supply_mode"] = vre_supply_mode
            frame["open_tail_mw"] = frame.offered_mw - frame.q_1000
        frame["lp_dispatch_enabled"] = fleet.include_lp_dispatch
        frame["margin_mode"] = manifest["margin_mode"]
        if dated:
            frame["schema_version"] = pack.schema_version
            frame["run_id"] = run_id
            frame["reference_manifest_sha256"] = (
                manifest.get("reference_manifest_sha256") or run_id
            )
            frame["reference_pack_sha256"] = manifest["reference_pack_sha256"]
            frame["scenario_pack_sha256"] = manifest["scenario_pack_sha256"]
            frame["schedule_sha256"] = manifest["schedule_sha256"]
    return frames


def serialize(frame, fmt):
    if fmt == "csv":
        return frame.to_csv(index=False, lineterminator="\n").encode()
    if fmt == "parquet":
        buf = BytesIO()
        frame.to_parquet(buf, index=False, compression="zstd")
        return buf.getvalue()
    raise ValueError("expected csv or parquet")


def export_run(
    manifest_path,
    output_dir,
    *,
    resolution="block",
    path_id="representative",
    fmt="csv",
    predictor=None,
    guard=None,
    vre_supply_mode="clip",
):
    frames = export_frames(
        manifest_path,
        resolution=resolution,
        path_id=path_id,
        predictor=predictor,
        vre_supply_mode=vre_supply_mode,
    )
    suffix = "" if vre_supply_mode == "clip" else "_" + vre_supply_mode
    return {
        level: guarded_write(
            Path(output_dir)
            / f"{level}_{'hh' if level == 'network' else resolution}_{path_id}{suffix}.{fmt}",
            serialize(data, fmt),
            guard,
        )
        for level, data in frames.items()
    }
