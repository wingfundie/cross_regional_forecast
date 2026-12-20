"""On-demand single-realization exports. Nothing is written by the HTTP path."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from bidstack.config import DIURNAL_BLOCKS
from .engine import BLOCKS, HOUR_BLOCK, META, MW, guarded_write, read_manifest, restore


def path_number(manifest, path_id):
    if path_id in manifest["paths"]:
        return manifest["paths"][path_id]["path_id"]
    i = int(path_id)
    if not 0 <= i < manifest["n_paths"]:
        raise ValueError("unknown path")
    return i


def export_frames(
    manifest_path, *, resolution="block", path_id="representative", predictor=None
):
    """Emit all three levels on the same binary MW grid for exact arithmetic."""
    manifest = read_manifest(manifest_path)
    i = path_number(manifest, path_id)
    if resolution == "block":
        starts = [a * 60 for _, a, _, _ in DIURNAL_BLOCKS]
        ends = [b * 60 for _, _, b, _ in DIURNAL_BLOCKS]
    elif resolution in ("evening", "hour"):
        step = 30 if resolution == "evening" else 60
        starts = list(
            range(900, 1260, 30) if resolution == "evening" else range(0, 1440, 60)
        )
        ends = [a + step for a in starts]
    else:
        raise ValueError("resolution must be block, evening or hour")
    fleet = restore(manifest, predictor)
    cube = fleet.path(i, resolution)
    d, t, n, _ = cube.shape
    entities = fleet.draws.entities.loc[:, list(META)]
    data = entities.iloc[np.tile(np.arange(n), d * t)].reset_index(drop=True)
    data["path_id"] = i
    data["calendar_date"] = np.repeat(manifest["dates"], n * t)
    data["block_id"] = np.tile(
        np.repeat([BLOCKS[HOUR_BLOCK[s // 60]] for s in starts], n), d
    )
    midnight = pd.DatetimeIndex(manifest["dates"], tz="Etc/GMT-10")
    stamps = midnight.repeat(t) + pd.to_timedelta(np.tile(ends, d), unit="min")
    data["interval_end_nem"] = np.repeat(stamps.strftime("%Y-%m-%dT%H:%M:%S+10:00"), n)
    keys = ["path_id", "calendar_date", "block_id", "interval_end_nem", "region_id"]
    # 1/1024 MW is exactly representable in both IEEE-754 and decimal CSV.
    data[list(MW)] = cube.reshape(-1, len(MW))

    def rollup(frame, by):
        return frame.groupby(by, sort=True, as_index=False)[list(MW)].sum()

    buckets = rollup(data, keys + ["reporting_bucket"])
    region = rollup(buckets, keys)
    pd.testing.assert_frame_equal(rollup(data, keys), region, check_exact=True)
    if len(buckets) != d * t * 30 or len(region) != d * t * 5:
        raise ValueError("incomplete reporting hierarchy")
    return dict(entity=data, bucket=buckets, region=region)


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
):
    frames = export_frames(
        manifest_path, resolution=resolution, path_id=path_id, predictor=predictor
    )
    return {
        level: guarded_write(
            Path(output_dir) / f"{level}_{resolution}_{path_id}.{fmt}",
            serialize(data, fmt),
            guard,
        )
        for level, data in frames.items()
    }
