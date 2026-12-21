"""Build caches by source hash. Reuse only completed, verified shards."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

from .jobs import config, event, stage
from .sources import actuals, parse_book
from .storage import DEFAULT, key, hash_file, read, save, REGIONS
from .vintages import PRODUCTS, ARCHIVE, MEASURED, Book, STEP, CONTRACT, decisions


def parser_id():
    return key(
        {
            f: hash_file(Path(__file__).with_name(f + ".py"))
            for f in ("storage", "vintages", "sources")
        }
    )


def token(meta, h, parser):
    return key([parser, meta, h["issue_buffer_minutes"], h["weather_lag_hours"]])


def shard(root, meta, h, parser):
    base = Path(root) / "shards" / token(meta, h, parser)
    kind = meta["product"]
    if (
        read(Path(root) / "raw/receipts" / (key(meta) + ".json")) != meta
        or hash_file(Path(root) / "raw/objects" / meta["sha256"]) != meta["sha256"]
    ):
        raise ValueError("Bad archive source or missing receipt")
    if (base / "ready.json").exists():
        manifest = read(base / "ready.json")
        for name, checksum in manifest["contents"].items():
            if not (base / name).exists() or hash_file(base / name) != checksum:
                break
        else:
            return manifest
    base.mkdir(exist_ok=True, parents=True)
    if kind in PRODUCTS:
        b = parse_book(root, meta, h)
        b.write(base)
        names = ["book.json", "paths.npy", "runs.parquet"]
        count = len(b.index)
        first = b.index.first_end.min()
        last = b.index.first_end.max()
    elif kind == "demand_actual":
        d = actuals(root, meta)
        d.to_parquet(base / "actual.parquet", compression="zstd", index=False)
        count = len(d)
        first = d.time.min()
        last = d.time.max()
        names = ["actual.parquet"]
    else:
        raise ValueError("Undeclared product")
    record = dict(
        shard=base.name,
        product=kind,
        source=meta["url"],
        sha256=meta["sha256"],
        count=count,
        first=first,
        last=last,
        contents={n: hash_file(base / n) for n in names},
    )
    save(base / "ready.json", record)
    return record


def prime(root=DEFAULT, *, partial=False):
    root = Path(root)
    h = config()["historical"]
    parser = parser_id()
    with stage(root, "parse") as result:
        if partial:
            sources = read(root / "jobs/acquire/sources.json")
            raw = root / "raw/by_url"
            metas = [
                read(raw / (key(u) + ".json"))
                for k, u in sources["urls"]
                if (raw / (key(u) + ".json")).exists()
            ]
        else:
            inv = read(root / "archive/latest.json")
            if inv["period"] != h or inv["missing"]:
                raise ValueError("Incomplete or stale acquisition")
            metas = inv["sources"]
        rows = []
        rejects = []
        for i, meta in enumerate(metas, 1):
            try:
                rows.append(shard(root, meta, h, parser))
            except Exception as e:
                rejects.append(dict(url=meta["url"], error=repr(e)))
                save(root / "jobs/parse/errors.json", rejects)
                print(meta["url"][-65:], repr(e)[:300], flush=True)
            if i % 10 == 0 or i == len(metas):
                event(
                    root,
                    "parse",
                    "active",
                    processed=i,
                    total=len(metas),
                    rejected=len(rejects),
                )
                print(f"{i}/{len(metas)} parsed, {len(rejects)} rejected", flush=True)
        save(root / "jobs/parse/errors.json", rejects)
        result.update(shards=len(rows), rejected=len(rejects), partial=partial)
        if rejects:
            raise ValueError("Parse errors. See jobs/parse/errors.json")
        if partial:
            return
        manifest = dict(
            parser=parser, contract=CONTRACT, period=h, archive=key(inv), files=rows
        )
        save(root / "books" / (key(manifest) + ".json"), manifest)
        save(root / "books/latest.json", manifest)


def load_books(root=DEFAULT):
    root = Path(root)
    manifest = read(root / "books/latest.json")
    archive = read(root / "archive/latest.json")
    if (
        manifest["period"] != config()["historical"]
        or manifest["parser"] != parser_id()
        or manifest["contract"] != CONTRACT
        or manifest["archive"] != key(archive)
        or manifest != read(root / "books" / (key(manifest) + ".json"))
    ):
        raise ValueError("Input contract changed. Run the parse stage.")
    expected = [
        token(x, manifest["period"], manifest["parser"]) for x in archive["sources"]
    ]
    if expected != [row["shard"] for row in manifest["files"]] or len(
        set(expected)
    ) != len(expected):
        raise ValueError("Wrong set of source shards")
    for row in manifest["files"]:
        folder = root / "shards" / row["shard"]
        if read(folder / "ready.json") != row or any(
            hash_file(folder / file) != sig for file, sig in row["contents"].items()
        ):
            raise ValueError("Invalid cached shard " + folder.name)
    books = {}
    for kind in (*PRODUCTS, "demand_actual"):
        dirs = [
            root / "shards" / r["shard"]
            for r in manifest["files"]
            if r["product"] == kind
        ]
        if not dirs:
            raise ValueError("Missing " + kind)
        if kind == "demand_actual":
            parts = []
            for folder in dirs:
                p = folder / "actual.parquet"
                if hash_file(p) != read(folder / "ready.json")["contents"][p.name]:
                    raise ValueError("Damaged observation cache")
                parts.append(pd.read_parquet(p))
            d = pd.concat(parts, ignore_index=True).sort_values(
                ["time", "issued", "run_id"]
            )
            # Select a single complete bulletin for all five regions.
            d = (
                d.dropna(subset=list(REGIONS))
                .drop_duplicates("time", keep="first")
                .set_index("time")
            )
        else:
            chunks = [Book.load(folder) for folder in dirs]
            length = max(x.paths.shape[1] for x in chunks)
            arr = np.concatenate(
                [
                    np.pad(
                        x.paths,
                        ((0, 0), (0, length - x.paths.shape[1]), (0, 0)),
                        constant_values=np.nan,
                    )
                    for x in chunks
                ]
            )
            books[kind] = Book(
                kind, pd.concat([b.index for b in chunks], ignore_index=True), arr
            )
            del chunks
    return books, d


def matrix(root=DEFAULT):
    """Join forecast runs on a common clock. Return targets separately."""
    cfg = config()
    h = cfg["historical"]
    books, obs = load_books(root)
    count = cfg["horizon_steps"]
    origins = pd.date_range(
        h["history_start"], pd.Timestamp(h["last_target"]) - count * STEP, freq=STEP
    )
    selected = decisions(books, origins, count, mode=ARCHIVE, strict=False)
    output = Path(root) / "coverage"
    output.mkdir(exist_ok=True, parents=True)
    records = []
    for product, b in books.items():
        sel = selected[product]
        verified = b.select(origins, count, mode=MEASURED, strict=False)
        record = dict(
            product=product,
            runs=len(b.index),
            first_issue=b.index.issued.min(),
            last_issue=b.index.issued.max(),
            origins=len(origins),
            matched=int(sel.ok.sum()),
            missing=int((~sel.ok).sum()),
            historic_measured=int(verified.ok.sum()),
            max_age_minutes=sel.index.age_minutes.max(),
        )
        records.append(record)
        if not sel.ok.all():
            print(product, "gaps", origins[~sel.ok][:4], flush=True)
    pd.DataFrame(records).to_csv(output / "input_coverage.csv", index=False)
    pd.concat([s.index for s in selected.values()], ignore_index=True).to_parquet(
        output / "selected_runs.parquet", compression="zstd", index=False
    )
    return selected, obs


if __name__ == "__main__":
    prime(partial="--prime" in sys.argv)
    if "--prime" not in sys.argv:
        selected, obs = matrix()
        print(
            pd.read_csv(DEFAULT / "coverage/input_coverage.csv").to_string(index=False)
        )
        print("Observed operational demand", len(obs), obs.index.min(), obs.index.max())
