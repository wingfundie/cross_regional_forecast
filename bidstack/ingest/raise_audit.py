"""Stream only the missing dispatch enablement fields. Keep peak station hours."""

import json
import pandas as pd
import polars as pl
from bidstack.config import CONFIG_DIR, DATA_DIR
from bidstack.contracts.manifest import DiskGuard, sha256_file, write_json_manifest
from .http_stream import stream_zip_members_http

ROOT = DATA_DIR / "raise"
RAISE = ["RAISE1SEC", "RAISE6SEC", "RAISE60SEC", "RAISE5MIN", "RAISEREG"]


def acquire(meta):
    path = ROOT / (meta.stem + ".parquet")
    record = path.with_suffix(".json")
    if (
        record.exists()
        and path.exists()
        and sha256_file(path) == json.loads(record.read_text())["output_hash"]
    ):
        return
    DiskGuard().reserve(5_000_000)
    roster = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    ids = roster[roster.active_in_stage_a & roster.fuel.isin(["hydro", "battery"])][
        ["DUID", "model_entity"]
    ].drop_duplicates()
    mapping = pl.from_pandas(ids)
    source = next(
        v["url"]
        for v in json.loads(meta.read_text())["sources"].values()
        if "BIDDAYOFFER_D" in v["url"]
    )
    members, stats = stream_zip_members_http(
        source.replace("BIDDAYOFFER_D", "DISPATCHLOAD")
    )
    pieces = []
    for _, _, chunks in members:
        buf = bytearray()
        header = None
        for chunk in chunks:
            buf.extend(chunk)
            if len(buf) < 12_000_000:
                continue
            end = buf.rfind(b"\n") + 1
            data = bytes(buf[:end])
            del buf[:end]
            if not header:
                _, data = data.split(b"\nI,", 1)
                line, data = data.split(b"\n", 1)
                header = ("I," + line.decode().strip()).split(",")
                cols = ["DUID", "SETTLEMENTDATE", "INTERVENTION", *RAISE]
                indices = sorted(header.index(c) for c in cols)
            pieces.append(batch(data, indices, header, mapping))
        pieces.append(batch(bytes(buf), indices, header, mapping))
    x = pl.concat(pieces).group_by("model_entity", "t").agg(pl.col("raise_mw").sum())
    x = (
        x.with_columns(hour_start=pl.col("t").dt.truncate("1h"))
        .group_by("model_entity", "hour_start")
        .agg(raise_fcas_enabled=pl.col("raise_mw").mean(), n=pl.len())
        .filter(pl.col("n") == 12)
        .sort("model_entity", "hour_start")
    )
    if not len(x):
        raise ValueError("no FCAS")
    x.write_parquet(path)
    write_json_manifest(
        record, dict(**vars(stats), rows=len(x), output_hash=sha256_file(path))
    )
    print(meta.stem, len(x), flush=True)


def batch(data, indices, header, mapping):
    x = pl.read_csv(
        data.split(b"\nC,")[0],
        has_header=False,
        columns=indices,
        infer_schema=False,
        n_threads=2,
    )
    x.columns = [header[i] for i in indices]
    x = x.filter(pl.col("INTERVENTION") == "0").join(mapping, on="DUID", validate="m:1")
    x = x.with_columns(
        t=pl.col("SETTLEMENTDATE").str.to_datetime("%Y/%m/%d %H:%M:%S")
        - pl.duration(minutes=5)
    )
    return x.filter(pl.col("t").dt.hour().is_between(16, 20)).select(
        "model_entity",
        "t",
        raise_mw=pl.max_horizontal(pl.col(RAISE).cast(pl.Float64)).fill_null(0),
    )


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for meta in sorted((DATA_DIR / "stage_a/meta").glob("*.json")):
        acquire(meta)
