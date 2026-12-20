"""Single-writer, bounded staging and atomic publication."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from . import config as cfg


class StorageBudgetExceeded(RuntimeError):
    pass


def directory_size(root_dir):
    return sum(p.stat().st_size for p in Path(root_dir).rglob("*") if p.is_file())


def enforce_storage_guard(root_dir, max_bytes=cfg.MAX_BYTES):
    size = directory_size(root_dir)
    if size > max_bytes:
        raise StorageBudgetExceeded(
            f"{size:,} bytes exceeds the {max_bytes:,} byte study budget"
        )
    return size


class Budget:
    """Share remaining space across simultaneous Parquet sinks for one archive."""

    def __init__(self, root, limit=cfg.MAX_BYTES):
        self.remaining = limit - enforce_storage_guard(root, limit)

    def reserve(self, n):
        if n > self.remaining:
            raise StorageBudgetExceeded(
                f"Write of {n:,} bytes exceeds {self.remaining:,} remaining"
            )
        self.remaining -= n


class BoundedSink:
    def __init__(self, file, budget):
        self.file = file
        self.budget = budget

    @property
    def closed(self):
        return self.file.closed

    def tell(self):
        return self.file.tell()

    def write(self, data):
        self.budget.reserve(len(data))
        return self.file.write(data)

    def flush(self):
        self.file.flush()


@contextmanager
def atomic_sink(path, budget):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    try:
        with partial.open("wb") as f:
            yield BoundedSink(f, budget)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def write_json(root, path, data, limit=cfg.MAX_BYTES):
    with atomic_sink(path, Budget(root, limit)) as sink:
        sink.write(json.dumps(data, indent=2, allow_nan=False).encode("utf-8"))


class Manifest:
    def __init__(self, root=cfg.DATA, limit=cfg.MAX_BYTES):
        self.root = Path(root)
        self.limit = limit
        self.path = self.root / cfg.MANIFEST.name
        self.entries = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if self.path.exists()
            else {}
        )

    def save(self):
        write_json(self.root, self.path, self.entries, self.limit)

    def record(self, url, **fields):
        self.entries[url] = dict(
            url=url, timestamp_utc=datetime.now(timezone.utc).isoformat(), **fields
        )
        self.save()

    def complete(self, url):
        entry = self.entries.get(url, {})
        outputs = entry.get("outputs", {})
        return (
            entry.get("status") == "complete"
            and bool(outputs)
            and all((self.root / p).is_file() for p in outputs.values())
        )


_TIMES = set(cfg.TIME_COLUMN.values()) | {
    "END_DATE",
    "OFFERDATE",
    "BIDSETTLEMENTDATE",
    "GENCONID_EFFECTIVEDATE",
}
_INTS = set(
    "INTERVENTION VERSIONNO GENCONID_VERSIONNO PERIODID SEMIDISPATCHCAP".split()
)
_STRINGS = set(
    "DESCRIPTION REBIDEXPLANATION REBID_EVENT_TIME END_DATE_RAW BandNo".split()
)
_CATEGORIES = set(
    (
        "REGIONID DUID INTERCONNECTORID GENCONID EXPORTGENCONID IMPORTGENCONID BIDTYPE DIRECTION "
        "ENTRYTYPE STATIONID FUEL_SOURCE DISPATCHTYPE CONSTRAINTTYPE LIMITTYPE "
        "RegionID Unit Market DispatchedMarket region product SOURCE_ID"
    ).split()
)
# Preserve economic thresholds, prices, loss factors and signed dispatch boundaries in double precision.
_FLOAT32 = (
    set(cfg.FCAS)
    | set(
        (
            "INITIALMW TOTALCLEARED RAMPDOWNRATE RAMPUPRATE AVAILABILITY MAXAVAIL UIGF ROCUP ROCDOWN "
            "INITIAL_ENERGY_STORAGE ENERGY_STORAGE temp_c humidity_pct cloud_pct wind_100m"
        ).split()
    )
    | {f"BANDAVAIL{i}" for i in range(1, 11)}
)


def column_type(name):
    if name in _TIMES:
        return pa.timestamp("ns")
    if name in _INTS:
        return pa.int32()
    if name in _CATEGORIES:
        return pa.dictionary(pa.int32(), pa.string())
    if name in _STRINGS:
        return pa.string()
    return pa.float32() if name in _FLOAT32 else pa.float64()


def schema(table):
    return pa.schema([(c, column_type(c)) for c in [*cfg.COLUMNS[table], "SOURCE_ID"]])


@contextmanager
def parquet_writer(path, table, budget):
    with atomic_sink(path, budget) as sink:
        with pq.ParquetWriter(
            sink,
            schema(table),
            compression="zstd",
            compression_level=6,
            use_dictionary=True,
            version="2.6",
        ) as writer:
            yield writer
