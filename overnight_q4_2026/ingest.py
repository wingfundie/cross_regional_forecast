"""Read one original at a time. All market timestamps are interval ends in fixed UTC+10."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import ExitStack, closing
from datetime import datetime, time as clock, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit
from zipfile import ZipFile

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from . import config as cfg
from .storage import (
    Budget,
    Manifest,
    enforce_storage_guard,
    parquet_writer,
    schema,
    write_json,
)


def nem_time(stamp):
    if stamp.tzinfo is not None:
        return stamp.astimezone(cfg.NEM).replace(tzinfo=None)
    return stamp


def evening_date(stamp, *, buffer=False):
    stamp = nem_time(stamp)
    start = cfg.BUFFER_START if buffer else cfg.OVERNIGHT_START
    if stamp.time() >= start:
        return stamp.date()
    if stamp.time() <= cfg.END:
        return stamp.date() - timedelta(days=1)
    return None


def retained(stamp):
    stamp = nem_time(stamp)
    return (
        cfg.INGEST_START <= stamp <= cfg.INGEST_END
        and evening_date(stamp, buffer=True) is not None
        and stamp.minute % 5 == stamp.second == stamp.microsecond == 0
    )


@lru_cache(maxsize=65536)
def timestamp(value):
    return nem_time(datetime.fromisoformat(value.replace("/", "-")))


@lru_cache(maxsize=65536)
def keep_time(value):
    return retained(timestamp(value))


def keep_inner_zip(name):
    match = re.search(r"PUBLIC_DISPATCHIS_(\d{12})(?:_|\.)", name, re.I)
    if not match:
        return False
    stamp = datetime.strptime(match[1], "%Y%m%d%H%M")
    return cfg.INGEST_START - timedelta(
        minutes=5
    ) <= stamp <= cfg.INGEST_END + timedelta(minutes=10) and (
        stamp.time() >= clock(21) or stamp.time() <= clock(6, 10)
    )


NATIVE = {
    ("DISPATCH", "PRICE"): "dispatch_price",
    ("DISPATCH", "REGIONSUM"): "dispatch_regionsum",
    ("DISPATCH", "INTERCONNECTORRES"): "dispatch_interconnector",
    ("DISPATCH", "CONSTRAINT"): "dispatch_constraint",
    ("DISPATCH", "CONSTRAINT_SOLUTION"): "dispatch_constraint",
    ("DISPATCH", "UNIT_SOLUTION"): "dispatch_load",
    ("BID", "BIDDAYOFFER_D"): "bid_day_offer",
    ("BID", "BIDPEROFFER_D"): "bid_per_offer",
    ("PARTICIPANT_REGISTRATION", "DUDETAILSUMMARY"): "dudetail_summary",
    ("GENCONDATA", "NULL"): "gencon_data",
    ("SPDICC", "NULL"): "spd_ic_constraint",
}
REQUIRED = {
    "dispatch_price": {"REGIONID", "RRP"},
    "dispatch_regionsum": {"REGIONID", "TOTALDEMAND"},
    "dispatch_interconnector": {"INTERCONNECTORID", "MWFLOW"},
    "dispatch_constraint": {"GENCONID", "RHS", "LHS", "MARGINALVALUE"},
    "dispatch_load": {"DUID", "TOTALCLEARED"},
    "bid_day_offer": {"DUID", "BIDTYPE", "DIRECTION", "OFFERDATE", "PRICEBAND1"},
    "bid_per_offer": {
        "DUID",
        "BIDTYPE",
        "DIRECTION",
        "OFFERDATE",
        "SETTLEMENTDATE",
        "BANDAVAIL1",
    },
    "dudetail_summary": {"DUID", "REGIONID", "TRANSMISSIONLOSSFACTOR"},
    "gencon_data": {"GENCONID", "VERSIONNO"},
    "spd_ic_constraint": {"GENCONID", "VERSIONNO", "INTERCONNECTORID", "FACTOR"},
}


def constraint_wanted(row, idx, ic_ids):
    marginal = row[idx["MARGINALVALUE"]]
    lhs, rhs = row[idx["LHS"]], row[idx["RHS"]]
    return (
        row[idx["GENCONID"]] in ic_ids
        or (marginal and abs(float(marginal)) > 1e-6)
        or (lhs and rhs and abs(float(rhs) - float(lhs)) <= 10)
    )


def mms_rows(stream, wanted, ic_ids=frozenset(), *, after=None, seen=None):
    """Project by header and version, skipping unwanted rows before building dictionaries."""
    headers = {}
    for row in csv.reader(stream):
        if len(row) < 4 or row[0] not in ("I", "D"):
            continue
        table = NATIVE.get((row[1], row[2]))
        if table not in wanted:
            continue
        key = (row[1], row[2], row[3])
        if row[0] == "I":
            idx = {c.strip().upper(): i for i, c in enumerate(row[4:], 4)}
            if table == "dispatch_constraint" and "CONSTRAINTID" in idx:
                idx["GENCONID"] = idx["CONSTRAINTID"]
            if table == "dudetail_summary" and "END_DATE" in idx:
                idx["END_DATE_RAW"] = idx["END_DATE"]
            required = REQUIRED[table] | {cfg.TIME_COLUMN[table]}
            if table.startswith("dispatch_"):
                required.add("INTERVENTION")
            if missing := required - idx.keys():
                raise ValueError(f"{key} missing {sorted(missing)}")
            if seen is not None:
                seen.add(table)
            projection = [(c, idx[c]) for c in cfg.COLUMNS[table] if c in idx]
            headers[key] = len(row), idx, projection
            continue
        if key not in headers or len(row) != headers[key][0]:
            raise ValueError(f"Missing header or wrong row length for {key}")
        _, idx, projection = headers[key]
        if "BIDTYPE" in idx and row[idx["BIDTYPE"]] != "ENERGY":
            continue
        if table.startswith("dispatch_") and row[idx["INTERVENTION"]] not in (
            "0",
            "0.0",
        ):
            continue
        if (
            table in ("dispatch_price", "dispatch_regionsum")
            and row[idx["REGIONID"]] not in cfg.REGIONS
        ):
            continue
        if table.startswith("dispatch_") or table == "bid_per_offer":
            value = row[idx[cfg.TIME_COLUMN[table]]]
            if not keep_time(value) or (
                after is not None and timestamp(value) <= after
            ):
                continue
        if table == "dispatch_constraint" and not constraint_wanted(row, idx, ic_ids):
            continue
        record = {c: row[i] or None for c, i in projection}
        if (record.get("END_DATE") or "").startswith("2999"):
            record["END_DATE"] = (
                None  # Out-of-range open end preserved in END_DATE_RAW.
            )
        yield table, record


def price_setter_rows(stream):
    for _, el in ET.iterparse(stream):
        if el.tag.rsplit("}", 1)[-1] == "PriceSetting":
            a = el.attrib
            if (
                a["Market"] == "Energy"
                and a["RegionID"] in cfg.REGIONS
                and keep_time(a["PeriodID"])
            ):
                yield {c: a.get(c) or None for c in cfg.COLUMNS[cfg.SETTERS]}
        el.clear()


def archive_rows(archive, wanted, ic_ids=frozenset(), *, after=None, seen=None):
    outer = seen is None
    if outer:
        seen = set()
    for member in archive.infolist():
        name = member.filename.lower()
        if name.endswith(".zip") and outer and keep_inner_zip(name):
            with ZipFile(io.BytesIO(archive.read(member))) as inner:
                yield from archive_rows(inner, wanted, ic_ids, after=after, seen=seen)
        elif name.endswith(".csv"):
            with archive.open(member) as raw, io.TextIOWrapper(
                raw, encoding="latin-1", newline=""
            ) as stream:
                yield from mms_rows(stream, wanted, ic_ids, after=after, seen=seen)
        elif name.endswith(".xml") and cfg.SETTERS in wanted:
            seen.add(cfg.SETTERS)
            with archive.open(member) as stream:
                for row in price_setter_rows(stream):
                    yield cfg.SETTERS, row
    if outer and (missing := set(wanted) - seen):
        raise ValueError(f"Missing source tables {sorted(missing)}")


def zip_rows(path, wanted, ic_ids, after):
    with ZipFile(path) as archive:
        yield from archive_rows(archive, wanted, ic_ids, after=after)


def as_table(table, rows, source_id):
    layout = schema(table)
    arrays = []
    for field in layout:
        values = (
            [source_id] * len(rows)
            if field.name == "SOURCE_ID"
            else [r.get(field.name) for r in rows]
        )
        if pa.types.is_timestamp(field.type):
            array = pa.array(
                [timestamp(v) if isinstance(v, str) else v for v in values],
                type=field.type,
            )
        elif pa.types.is_dictionary(field.type):
            array = pa.array(values, type=pa.string()).dictionary_encode()
        else:
            array = pa.array(values, from_pandas=True).cast(field.type)
        arrays.append(array)
    return pa.Table.from_arrays(arrays, schema=layout)


def extract(rows, paths, source_id, budget):
    """Memory bounded by one batch per selected table, even for monthly offers."""
    buffers = defaultdict(list)
    coverage = {t: dict(rows=0, min_timestamp=None, max_timestamp=None) for t in paths}
    with ExitStack() as stack:
        writers = {
            t: stack.enter_context(parquet_writer(p, t, budget))
            for t, p in paths.items()
        }

        def flush(t):
            if not buffers[t]:
                return
            batch = as_table(t, buffers[t], source_id)
            writers[t].write_table(batch)
            stats = coverage[t]
            stats["rows"] += batch.num_rows
            low, high = pc.min_max(batch[cfg.TIME_COLUMN[t]]).as_py().values()
            if low is None:
                raise ValueError(f"Missing timestamp for {t}")
            stats["min_timestamp"] = min(stats["min_timestamp"] or str(low), str(low))
            stats["max_timestamp"] = max(stats["max_timestamp"] or str(high), str(high))
            buffers[t].clear()

        for table, row in rows:
            buffers[table].append(row)
            if len(buffers[table]) >= 65536:
                flush(table)
        for table in paths:
            flush(table)
            if not coverage[table]["rows"] and table != "dispatch_constraint":
                raise ValueError(f"No matching rows for {table}")
    return coverage


def session():
    client = requests.Session()
    pem = cfg.ROOT / "certificates.pem"
    if pem.is_file():
        client.verify = str(pem)
    client.headers["User-Agent"] = "NEM-overnight-research/1.0"
    return client


def fetch(client, url, *, path=None, root=None, limit=cfg.MAX_BYTES):
    """Retry the whole stream on connection failures, including interrupted bodies."""
    for attempt in range(5):
        try:
            with client.get(url, stream=True, timeout=(20, 180)) as response:
                response.raise_for_status()
                if path is None:
                    return response.text
                digest = hashlib.sha256()
                with path.open("wb") as out:
                    budget = Budget(root, limit)
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        budget.reserve(len(chunk))
                        out.write(chunk)
                        digest.update(chunk)
                return digest.hexdigest()
        except requests.RequestException as exc:
            if attempt == 4 or (
                exc.response is not None
                and exc.response.status_code not in (408, 425, 429, 500, 502, 503, 504)
            ):
                raise
            time.sleep(2**attempt)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Ingest:
    def __init__(self, client, root=cfg.DATA, limit=cfg.MAX_BYTES):
        self.client = client
        self.root = Path(root)
        self.tmp = self.root / "tmp"
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.limit = limit
        self.manifest = Manifest(self.root, limit)
        self.ic_ids = set()
        self.sources = defaultdict(list)
        enforce_storage_guard(self.root, limit)

    def source(self, url, tables, *, local=None, reader=None, after=None):
        entry = self.manifest.entries.get(url, {})
        dependency = {}
        if "dispatch_constraint" in tables:
            dependency["ic_ids_sha256"] = hashlib.sha256(
                json.dumps(sorted(self.ic_ids)).encode()
            ).hexdigest()
        if local:
            dependency["local_sha256"] = file_hash(local)
        if after:
            dependency["after"] = str(after)
        if not (
            self.manifest.complete(url)
            and dependency == entry.get("dependencies")
            and set(entry["outputs"]) == set(tables)
        ):
            self._process(url, tables, local, reader, after, dependency)
        for table in tables:
            if url not in self.sources[table]:
                self.sources[table].append(url)
        return self.manifest.entries[url]

    def _process(self, url, tables, local, reader, after, dependency):
        filename = unquote(urlsplit(url).path.split("/")[-1])
        raw = local or self.tmp / ("source.json" if reader else "source.zip")
        source_id = hashlib.sha256(url.encode()).hexdigest()[:20]
        paths = {t: self.tmp / f"{source_id}_{t}.parquet" for t in tables}
        fields = dict(
            filename=filename,
            source_id=source_id,
            dependencies=dependency,
            raw_zip_pruned=False,
            raw_bytes=0,
            sha256=None,
            extracted_rows=0,
            min_timestamp=None,
            max_timestamp=None,
            outputs={},
        )
        print(f"Reading {filename} ({source_id})", flush=True)
        try:
            fields["sha256"] = (
                dependency["local_sha256"]
                if local
                else fetch(self.client, url, path=raw, root=self.root, limit=self.limit)
            )
            fields["raw_bytes"] = raw.stat().st_size
            fields["received_utc"] = datetime.now(timezone.utc).isoformat()
            rows = reader(raw) if reader else zip_rows(raw, tables, self.ic_ids, after)
            # Release the ZIP handle on Windows even if a Parquet write fails mid-stream.
            with closing(rows):
                stats = extract(rows, paths, source_id, Budget(self.root, self.limit))
            times = [
                x
                for s in stats.values()
                for x in (s["min_timestamp"], s["max_timestamp"])
                if x
            ]
            fields.update(
                coverage=stats,
                extracted_rows=sum(s["rows"] for s in stats.values()),
                min_timestamp=min(times, default=None),
                max_timestamp=max(times, default=None),
                outputs={
                    t: p.relative_to(self.root).as_posix() for t, p in paths.items()
                },
            )
            self.manifest.record(url, status="extracted", **fields)
        except Exception as exc:
            for path in paths.values():
                path.unlink(missing_ok=True)
            fields.update(error=str(exc), outputs={})
            if not local and raw.exists():
                try:
                    self.manifest.record(url, status="failed", **fields)
                finally:
                    raw.unlink()
                fields["raw_zip_pruned"] = reader is None
            self.manifest.record(url, status="failed", **fields)
            raise
        if not local:
            raw.unlink()
            fields["raw_zip_pruned"] = reader is None
        self.manifest.record(url, status="complete", **fields)

    def consolidate(self, table):
        """Keep previous completed sources when a new December publication arrives."""
        output = self.root / "tables" / f"{table}.parquet"
        entries = [self.manifest.entries[url] for url in self.sources[table]]
        if not entries:
            raise ValueError(f"No sources for {table}")
        by_path = defaultdict(set)
        for e in entries:
            by_path[self.root / e["outputs"][table]].add(e["source_id"])
        if set(by_path) == {output}:
            return output
        expected = sum(e["coverage"][table]["rows"] for e in entries)
        written = 0
        with parquet_writer(output, table, Budget(self.root, self.limit)) as writer:
            for path, ids in by_path.items():
                with pq.ParquetFile(path) as original:
                    for batch in original.iter_batches(batch_size=65536):
                        if path == output:
                            mask = pc.is_in(
                                batch.column("SOURCE_ID").cast(pa.string()),
                                value_set=pa.array(sorted(ids)),
                            )
                            batch = batch.filter(mask)
                        if batch.num_rows:
                            writer.write_batch(batch)
                            written += batch.num_rows
            if written != expected:
                raise ValueError(f"{table}: wrote {written}, expected {expected}")
        for e in entries:
            e["outputs"][table] = output.relative_to(self.root).as_posix()
        self.manifest.save()
        for path in by_path:
            if path.parent == self.tmp:
                path.unlink(missing_ok=True)
        return output


def monthly_url(month, table):
    filename = f"PUBLIC_ARCHIVE%23{cfg.MMSDM[table]}%23FILE01%23{month:%Y%m}010000.zip"
    return (
        f"{cfg.ARCHIVE}MMSDM/2026/MMSDM_{month:%Y_%m}/MMSDM_Historical_Data_SQLLoader/DATA/"
        + filename
    )


def setter_url(day):
    return (
        f"{cfg.ARCHIVE}NEMDE/2026/NEMDE_{day:%Y_%m}/NEMDE_Market_Data/NEMDE_Files/"
        f"NemPriceSetter_{day:%Y%m%d}_xml.zip"
    )


def current_files(job, folder, prefix, digits):
    base = f"{cfg.FEEDS}CURRENT/{folder}/"
    pattern = re.compile(rf"PUBLIC_{prefix}_(\d{{{digits}}})_(\d+)\.zip", re.I)
    urls = {}
    # Originals already processed may have rolled out of CURRENT.
    for url in job.manifest.entries:
        if url.startswith(base) and job.manifest.complete(url):
            if match := pattern.fullmatch(url[len(base) :]):
                urls[match[1]] = url
    for match in pattern.finditer(fetch(job.client, base)):
        urls[match[1]] = max(urls.get(match[1], ""), base + match[0])
    return urls


def december(job):
    for day in pd.date_range("2026-12-01", "2026-12-18"):
        job.source(
            f"{cfg.FEEDS}ARCHIVE/DispatchIS_Reports/PUBLIC_DISPATCHIS_{day:%Y%m%d}.zip",
            cfg.DISPATCH_IS,
        )
    dispatch = current_files(job, "DispatchIS_Reports", "DISPATCHIS", 12)
    for day in pd.date_range("2026-12-19", "2026-12-20"):
        slots = [
            s
            for s in pd.date_range(
                day + timedelta(minutes=5), day + timedelta(days=1), freq="5min"
            )
            if retained(s)
        ]
        if all(s.strftime("%Y%m%d%H%M") in dispatch for s in slots):
            for s in slots:
                job.source(dispatch[s.strftime("%Y%m%d%H%M")], cfg.DISPATCH_IS)
        else:
            # A day may have moved to ARCHIVE since this study was configured.
            job.source(
                f"{cfg.FEEDS}ARCHIVE/DispatchIS_Reports/PUBLIC_DISPATCHIS_{day:%Y%m%d}.zip",
                cfg.DISPATCH_IS,
            )
    missing = []
    for folder, tables in (
        ("Next_Day_Dispatch", ("dispatch_load",)),
        ("Bidmove_Complete", ("bid_day_offer", "bid_per_offer")),
    ):
        files = current_files(job, folder, folder.upper(), 8)
        if folder == "Next_Day_Dispatch":
            # MMSDM dispatch ends at 00:00, while the first December trading day starts at 04:05.
            last = max(
                job.manifest.entries[u]["coverage"]["dispatch_load"]["max_timestamp"]
                for u in job.sources["dispatch_load"]
            )
            if timestamp(last) < datetime(2026, 12, 1, 4):
                job.source(files["20261130"], tables, after=timestamp(last))
        for day in pd.date_range("2026-12-01", "2026-12-20"):
            key = day.strftime("%Y%m%d")
            if key in files:
                job.source(files[key], tables)
            elif key == "20261220":
                missing.append(folder)
            else:
                raise FileNotFoundError(f"Missing {folder} for {key} in CURRENT")
    return missing


WEATHER_FIELDS = dict(
    temperature_2m="temp_c",
    relative_humidity_2m="humidity_pct",
    cloud_cover="cloud_pct",
    wind_speed_100m="wind_100m",
)


def weather_rows(path, region=None, product="local_archive"):
    if region is None:
        frame = pd.read_parquet(path)
        frame = frame[
            frame.region.isin(cfg.TARGET_REGIONS)
            & (frame.time <= datetime(2026, 12, 1, 6))
        ]
    else:
        payload = json.loads(path.read_bytes())
        if (
            payload["utc_offset_seconds"] != 36000
            or payload["hourly_units"]["wind_speed_100m"] != "km/h"
        ):
            raise ValueError("Expected fixed UTC+10 and km/h")
        frame = pd.DataFrame(payload["hourly"]).rename(columns=WEATHER_FIELDS)
        frame["time"] = pd.to_datetime(frame.time)
        # Match the local archive's half-hour interpolation, without filling missing hours.
        frame = frame.set_index("time").sort_index()
        if not frame.index.to_series().diff().dropna().eq(pd.Timedelta(hours=1)).all():
            raise ValueError("Non-hourly weather response")
        frame = (
            frame.resample("30min")
            .interpolate(method="time", limit=1, limit_area="inside")
            .reset_index()
        )
        frame["region"] = region
        cut = datetime(2026, 12, 14)
        if product == "archive":
            frame = frame[
                (frame.time >= datetime(2026, 12, 1, 21)) & (frame.time < cut)
            ]
        else:
            frame = frame[frame.time >= cut]
    frame = frame[
        (frame.time >= datetime(2026, 10, 1, 21))
        & (frame.time <= cfg.INGEST_END)
        & ((frame.time.dt.hour >= 21) | (frame.time.dt.time <= cfg.END))
    ]
    if frame[list(WEATHER_FIELDS.values())].isna().any().any():
        raise ValueError(f"Missing overnight weather for {region} in {product}")
    for row in frame.assign(product=product).to_dict("records"):
        yield cfg.WEATHER, row


def weather(job):
    job.source(
        cfg.LOCAL_WEATHER.as_uri(),
        (cfg.WEATHER,),
        local=cfg.LOCAL_WEATHER,
        reader=weather_rows,
    )
    for region, (lat, lon) in cfg.CITIES.items():
        for product, host, start, end in (
            ("archive", "archive-api", "2026-12-01", "2026-12-14"),
            ("forecast", "api", "2026-12-14", "2026-12-20"),
        ):
            params = dict(
                latitude=lat,
                longitude=lon,
                start_date=start,
                end_date=end,
                hourly=",".join(WEATHER_FIELDS),
                timezone="Etc/GMT-10",
                wind_speed_unit="kmh",
            )
            url = f"https://{host}.open-meteo.com/v1/{product}?{urlencode(params)}"
            job.source(
                url,
                (cfg.WEATHER,),
                reader=lambda p, r=region, k=product: weather_rows(p, r, k),
            )


def summarize(path, table):
    column = cfg.TIME_COLUMN[table]
    with pq.ParquetFile(path) as parquet:
        stats = dict(
            rows=parquet.metadata.num_rows,
            bytes=path.stat().st_size,
            sha256=file_hash(path),
            columns=parquet.schema_arrow.names,
            types={f.name: str(f.type) for f in parquet.schema_arrow},
        )
        if table not in (
            *cfg.DISPATCH_IS,
            "dispatch_load",
            "bid_per_offer",
            cfg.SETTERS,
            cfg.WEATHER,
        ):
            return stats
        region = {
            "dispatch_price": "REGIONID",
            "dispatch_regionsum": "REGIONID",
            cfg.SETTERS: "RegionID",
            cfg.WEATHER: "region",
        }.get(table)
        seen = defaultdict(set)
        for batch in parquet.iter_batches(
            columns=[column, region] if region else [column]
        ):
            if region:
                for key, frame in batch.to_pandas().groupby(region, observed=True):
                    seen[key].update(frame[column].drop_duplicates())
            else:
                seen["all"].update(pc.unique(batch.column(column)).to_pylist())
    if table == cfg.WEATHER:
        expected = {
            t
            for t in pd.date_range("2026-10-01 21:00", cfg.INGEST_END, freq="30min")
            if t.hour >= 21 or t.time() <= cfg.END
        }
        keys = cfg.TARGET_REGIONS
    else:
        end = datetime(2026, 12, 1, 4) if table == cfg.SETTERS else cfg.INGEST_END
        expected = {
            t for t in pd.date_range(cfg.INGEST_START, end, freq="5min") if retained(t)
        }
        keys = cfg.REGIONS if region else ("all",)
    stats["expected_intervals_per_key"] = len(expected)
    stats["missing_intervals"] = {
        k: [str(t) for t in sorted(expected - seen[k])] for k in keys
    }
    return stats


def tail_metadata(tables, unpublished):
    start, end = "2026-12-20 04:05:00", "2026-12-20 06:00:00"
    missing = {}
    for name in (*cfg.DISPATCH_IS, "dispatch_load", "bid_per_offer"):
        gaps = {
            t
            for group in tables[name]["missing_intervals"].values()
            for t in group
            if start <= t <= end
        }
        if gaps:
            missing[name] = sorted(gaps)
    return dict(
        night=str(cfg.LAST_NIGHT),
        start=start,
        end=end,
        unpublished=unpublished,
        partial=bool(unpublished or missing),
        missing_intervals=missing,
    )


def run_ingest():
    with session() as client:
        job = Ingest(client)
        cfg.REPORTS.mkdir(parents=True, exist_ok=True)
        for table in cfg.MMSDM:
            for month in (datetime(2026, 10, 1), datetime(2026, 11, 1)):
                job.source(monthly_url(month, table), (table,))
            if table == "spd_ic_constraint":
                path = job.consolidate(table)
                job.ic_ids.update(
                    pq.read_table(path, columns=["GENCONID"])["GENCONID"].to_pylist()
                )
        for day in pd.date_range(cfg.FIRST_NIGHT, "2026-11-30"):
            job.source(setter_url(day), (cfg.SETTERS,))
        unpublished = december(job)
        weather(job)
        tables = {t: summarize(job.consolidate(t), t) for t in cfg.COLUMNS}
        summary = dict(
            tables=tables,
            tail=tail_metadata(tables, unpublished),
            timezone="fixed UTC+10 NEM interval ends",
            bid_scope="ENERGY effective _D offers only. No initial bid history.",
            setter_end="2026-12-01 04:00:00",
            weather="30-minute grid, hourly linear interpolation. Wind in km/h.",
        )
        write_json(job.root, job.root / "ingest_summary.json", summary)
        enforce_storage_guard(job.root, cfg.MAX_BYTES)
        return summary
