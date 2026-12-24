"""Inputs for the add-back study: NEMWEB archives, the battery register and daily tables.

Only ``ingest`` uses the network, and everything it writes goes under ``cfg.paths.data``. Trading days
prepared by the earlier battery study are read in place from ``cfg.paths.legacy`` and never changed.

Trading day D runs from 04:00 on D to 04:00 on D+1, market time (UTC+10). Its 288 five-minute periods
are numbered from 1 and named by their end.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.message import Message
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import pandas as pd
import polars as pl

from .config import REGIONS, Config, IngestResult, IntegrityError, MissingInputError, PipelineError

HOST = "https://nemweb.com.au"
USER_AGENT = "python-urllib (public data research)"
FEEDS = {"offers": "Next_Day_Offer_Energy_SPARSE", "dispatch": "Next_Day_Dispatch",
         "prices": "Public_Prices", "pd": "PredispatchIS_Reports"}
REGISTRATION = ("DUDETAILSUMMARY", "DUDETAIL", "STATION")  # monthly register tables
SERVICES = tuple(side + speed for side in ("RAISE", "LOWER") for speed in ("REG", "1SEC", "6SEC", "60SEC", "5MIN"))
STAMP = "%Y/%m/%d %H:%M:%S"
TABLES_VERSION = 1  # raise when a daily table is derived differently, so ``ingest`` rebuilds it
ATTEMPTS = 4


# --- trading days -------------------------------------------------------------------------------------------

def parse_day(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise PipelineError(f"not an ISO date: {value!r}") from None


def shift(day: str, days: int) -> str:
    return (pd.Timestamp(day) + pd.Timedelta(days=days)).strftime("%Y-%m-%d")


def trading_days(first: str, last: str) -> list[str]:
    return pd.date_range(first, last).strftime("%Y-%m-%d").tolist()


def day_start(day: str) -> pd.Timestamp:
    return pd.Timestamp(day) + pd.Timedelta(hours=4)


def compact(day: str) -> str:
    return day.replace("-", "")


def _iso(stamp: str) -> str:
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"


# --- files and cached tables --------------------------------------------------------------------------------

@contextmanager
def atomic(path: Path) -> Iterator[Path]:
    """Yield a temporary sibling that replaces ``path`` only if the block succeeds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_text(path: Path, text: str) -> None:
    with atomic(path) as temporary:
        temporary.write_text(text, encoding="utf-8", newline="\n")


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def digest(value: Any) -> str:
    """Stable hash of any JSON-compatible value."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def store_table(path: Path, frame: pd.DataFrame, inputs: Mapping[str, Any], facts: Mapping[str, Any] | None = None) -> None:
    """Write a table and then the sidecar that vouches for it. A table without a sidecar is never reused."""
    sidecar = path.with_suffix(".json")
    sidecar.unlink(missing_ok=True)
    with atomic(path) as temporary:
        frame.to_parquet(temporary, index=False, compression="zstd")
    record = {"inputs": inputs, "sha256": file_sha256(path), "rows": len(frame), "facts": facts or {}}
    write_text(sidecar, json.dumps(record, indent=1, sort_keys=True) + "\n")


def cached_facts(path: Path, inputs: Mapping[str, Any]) -> dict[str, Any] | None:
    """Facts stored with a table, or None if it is absent, altered or built from other inputs."""
    try:
        record = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if not isinstance(record, dict) or not isinstance(record.get("facts"), dict):
            return None
        if record["inputs"] == inputs and record["sha256"] == file_sha256(path):
            return record["facts"]
    except (OSError, ValueError, KeyError):
        pass
    return None


# --- AEMO report files --------------------------------------------------------------------------------------

_HEADER = re.compile(rb"\nI,([A-Z0-9_]+),([A-Z0-9_]*),(\d+),")
_BLOCK = 64 << 20


class Report:
    """One AEMO CSV report. ``I`` lines name a table and its columns, and the ``D`` lines below are its rows."""

    def __init__(self, raw: bytes, name: str) -> None:
        end = raw.rfind(b'\nC,"END OF REPORT"')
        headers = list(_HEADER.finditer(raw))
        if not headers or end < headers[-1].start():
            raise IntegrityError(f"{name}: not a complete AEMO report")
        self.name, self._raw = name, raw
        stops = [h.start() + 1 for h in headers[1:]] + [end + 1]
        self._tables = [(h, stop) for h, stop in zip(headers, stops)]

    @property
    def generated(self) -> pd.Timestamp:
        """When AEMO produced the report, from its first line."""
        line = self._raw[:self._raw.find(b"\n")].decode()
        fields = next(csv.reader([line]))
        return pd.Timestamp(f"{fields[5]} {fields[6]}")

    def table(self, name: str, text: Sequence[str], numbers: Sequence[str] = (), *, version: str | None = None,
              duids: Collection[str] | None = None, optional: bool = False) -> pl.DataFrame:
        """Read the named columns of one table, keeping only ``duids`` when given.

        A table AEMO leaves unnamed goes by its product name.
        """
        columns = [*text, *numbers]
        types = {c: pl.Float64 if c in numbers else pl.String for c in columns}
        found = [(h, stop) for h, stop in self._tables
                 if (h[2] or h[1]).decode() == name and version in (None, h[3].decode())]
        if not found and optional:
            return pl.DataFrame(schema=types)
        if len(found) != 1:
            raise IntegrityError(f"{self.name}: expected one {name} table, found {len(found)}")
        header, stop = found[0]
        at = self._raw.find(b"\n", header.end()) + 1
        names = ["row", "product", "table", "version", *self._raw[header.end():at].decode().strip().split(",")]
        if missing := set(columns) - set(names):
            raise IntegrityError(f"{self.name}: {name} has no column {', '.join(sorted(missing))}")
        schema = {c: types.get(c, pl.String) for c in names}
        wanted = sorted(names.index(c) for c in columns)
        row = b"\nD,%s,%s," % (header[1], header[2])  # cut blocks here, never at a newline inside quoted text
        blocks = [pl.DataFrame(schema=types)]
        while at < stop:
            cut = self._raw.find(row, at + _BLOCK, stop) + 1 or stop
            block = pl.read_csv(self._raw[at:cut], has_header=False, schema=schema, columns=wanted)
            if duids is not None:
                block = block.filter(pl.col("DUID").is_in(list(duids)))
            blocks.append(block.select(columns))
            at = cut
        return pl.concat(blocks)


# --- recorded archives --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Source:
    """One recorded archive. ``token`` picks the day's file out of a monthly bundle."""

    key: str
    kind: str
    day: str  # ISO day, or YYYY-MM for a monthly file
    url: str
    path: Path
    bytes: int
    sha256: str
    origin: str  # "package" or "legacy"
    token: str = ""


def find_source(cfg: Config, key: str, kind: str, day: str, token: str = "") -> Source | None:
    """Look up a recorded archive, or None if it is unrecorded, gone or a different size."""
    for origin, base in (("package", cfg.paths.data), ("legacy", cfg.paths.legacy)):
        try:
            record = json.loads((base / "state" / "sources" / f"{key}.json").read_text(encoding="utf-8"))
            path = cfg.paths.root / record["path"]
            if path.stat().st_size == record["bytes"]:
                return Source(key, kind, day, record["url"], path, record["bytes"], record["sha256"], origin, token)
        except FileNotFoundError:
            continue
    return None


@lru_cache(maxsize=None)
def _archive_sha256(path: Path, size: int, modified_ns: int) -> str:
    return file_sha256(path)


def read_report(source: Source) -> Report:
    """Open an archive after checking it against its recorded hash."""
    stat = source.path.stat()
    if _archive_sha256(source.path, stat.st_size, stat.st_mtime_ns) != source.sha256:
        raise IntegrityError(f"{source.key}: archive differs from its recorded hash")
    return Report(_csv_bytes(source.path, source.token), source.key)


def _csv_bytes(archive: Path | io.BytesIO, token: str) -> bytes:
    with zipfile.ZipFile(archive) as bundle:
        names = sorted(bundle.namelist())
        reports = [n for n in names if n.lower().endswith(".csv")]
        if len(reports) == 1:
            return bundle.read(reports[0])
        nested = [n for n in names if token and token in n]
        if not nested:
            raise IntegrityError(f"archive holds no report for {token or 'its day'}")
        return _csv_bytes(io.BytesIO(bundle.read(nested[-1])), "")  # the last name is the latest issue


def _feed_token(kind: str, day: str) -> str:
    """The part of a feed's file name that identifies a trading day."""
    if kind == "pd":  # the 13:30 run on D-1
        return f"_{compact(shift(day, -1))}1330_"
    return f"_{compact(day)}0000_" if kind == "prices" else f"_{compact(day)}_"


def _feed_source(cfg: Config, kind: str, day: str) -> Source | None:
    """The recorded archive that covers a feed's trading day: a daily file, or else a monthly bundle."""
    token = _feed_token(kind, day)
    return (find_source(cfg, f"{kind}_{token[1:9]}", kind, day)
            or find_source(cfg, f"{kind}_{token[1:7]}", kind, day[:7], token))


# --- one trading day ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class DayInputs:
    """Where one trading day's inputs are. ``legacy_offers`` is the earlier study's replay, used to audit ours."""

    day: str
    offers: Source
    dispatch: Source
    prices: Source
    predispatch: Source
    dispatch_table: Path
    legacy_offers: Path | None

    @property
    def sources(self) -> tuple[Source, ...]:
        return self.offers, self.dispatch, self.prices, self.predispatch


def _legacy_days(cfg: Config) -> set[str]:
    return {_iso(p.parent.name) for p in (cfg.paths.legacy / "daily").glob("*/dispatch.parquet")}


def available_days(cfg: Config) -> tuple[str, ...]:
    """Trading days whose tables are complete on disk, in order. No network, no writes."""
    own = {_iso(p.parent.name) for p in (cfg.paths.data / "daily").glob("*/dispatch.json")
           if all(p.with_name(name).is_file() for name in ("dispatch.parquet", "prices.parquet", "prices.json"))}
    return tuple(sorted(own | _legacy_days(cfg)))


def resolve_day(cfg: Config, day: str) -> DayInputs:
    """Locate one trading day's inputs, using the earlier study's tables where it covers the day."""
    legacy = cfg.paths.legacy / "daily" / compact(day)
    table = legacy / "dispatch.parquet"
    if not table.is_file():
        table = cfg.paths.data / "daily" / compact(day) / "dispatch.parquet"
    found = {kind: _feed_source(cfg, kind, day) for kind in FEEDS}
    # Before December 2026 the earlier study took prices from the monthly dispatch price table.
    found["prices"] = found["prices"] or find_source(cfg, f"DISPATCHPRICE_{compact(day)[:6]}", "prices", day[:7])
    absent = [kind for kind, source in found.items() if source is None]
    if not table.is_file():
        absent.append("dispatch table")
    if absent:
        raise MissingInputError(f"{day}: missing {', '.join(absent)}; run ingest")
    replay = legacy / "offers.parquet"
    return DayInputs(day, found["offers"], found["dispatch"], found["prices"], found["pd"], table,
                     replay if replay.is_file() else None)


def load_prices(cfg: Config, days: Sequence[str]) -> pd.DataFrame:
    """Five-minute mainland prices beside the D-1 13:30 forecast for the same half hour.

    Columns: day, period, region, rrp, pd_rrp, suspended.
    """
    columns = ["day", "period", "region", "rrp", "pd_rrp", "suspended"]
    wanted, frames = set(days), []
    legacy = cfg.paths.legacy / "opportunities.parquet"
    if legacy.is_file():
        table = pd.read_parquet(legacy, columns=["day", "period", "region", "RRP", "pd_rrp", "MARKETSUSPENDEDFLAG"])
        table = table[table.day.isin(wanted) & table.region.isin(REGIONS)]
        frames.append(table.assign(rrp=table.RRP, suspended=table.MARKETSUSPENDEDFLAG == "1")[columns])
        wanted -= set(table.day)
    for day in sorted(wanted):
        path = cfg.paths.data / "daily" / compact(day) / "prices.parquet"
        if not path.is_file():
            raise MissingInputError(f"{day}: missing prices; run ingest")
        frames.append(pd.read_parquet(path)[columns])
    prices = pd.concat(frames, ignore_index=True).astype({"period": "int16"})
    rows = prices.dropna().groupby(["day", "region"]).period.nunique()
    if len(rows) != len(set(days)) * len(REGIONS) or not rows.eq(288).all() or len(prices) != rows.sum():
        raise IntegrityError("prices: a day and region does not have exactly 288 complete periods")
    return prices.sort_values(["day", "region", "period"], ignore_index=True)


# --- battery register ---------------------------------------------------------------------------------------

def load_registry(cfg: Config, day: str) -> pd.DataFrame:
    """Scheduled mainland batteries registered at 04:00 on ``day``, indexed by DUID.

    Columns: region, participant, name, mw (export), mwh.
    """
    columns = ["region", "participant", "name", "mw", "mwh"]
    legacy = cfg.paths.legacy / "registry.parquet"
    if legacy.is_file():
        table = pd.read_parquet(legacy, columns=["day", "duid", *columns])
        table = table[(table.day == day) & table.region.isin(REGIONS)]
        if len(table):
            return _checked_registry(table.set_index("duid")[columns], day)
    units, ratings, stations = _registration_tables(*registration_sources(cfg, day))
    at = day_start(day).strftime(STAMP)
    units = units.filter(pl.col("START_DATE") <= at, pl.col("END_DATE") > at)
    units = units.sort("START_DATE", "LASTCHANGED").unique("DUID", keep="last").filter(
        pl.col("DISPATCHTYPE") == "BIDIRECTIONAL", pl.col("SCHEDULE_TYPE") == "SCHEDULED",
        pl.col("REGIONID").is_in(REGIONS))
    ratings = ratings.filter(pl.col("EFFECTIVEDATE") <= at).sort("EFFECTIVEDATE", "VERSIONNO", "LASTCHANGED")
    ratings = ratings.unique("DUID", keep="last").select("DUID", "MAXCAPACITY", "MAXSTORAGECAPACITY")
    stations = stations.sort("LASTCHANGED").unique("STATIONID", keep="last").select("STATIONID", "STATIONNAME")
    table = units.join(ratings, on="DUID", how="left").join(stations, on="STATIONID", how="left").select(
        duid="DUID", region="REGIONID", participant="PARTICIPANTID", name="STATIONNAME",
        mw="MAXCAPACITY", mwh="MAXSTORAGECAPACITY")
    return _checked_registry(table.to_pandas().set_index("duid"), day)


def _checked_registry(table: pd.DataFrame, day: str) -> pd.DataFrame:
    table = table.astype({"mw": float, "mwh": float}).sort_index()
    if table.empty or table.index.has_duplicates or not (table.mw > 0).all():
        raise IntegrityError(f"{day}: the register is empty, repeats a unit or lacks an export rating")
    return table


def registration_sources(cfg: Config, day: str) -> tuple[Source, ...]:
    """The newest register tables held, no later than the month of ``day``.

    AEMO publishes a month's tables about two weeks after it ends, so recent days use an earlier month.
    """
    held = {p.stem[-6:] for base in (cfg.paths.data, cfg.paths.legacy)
            for p in (base / "state" / "sources").glob(f"{REGISTRATION[0]}_*.json")}
    for month in sorted((m for m in held if m <= compact(day)[:6]), reverse=True):
        found = [find_source(cfg, f"{table}_{month}", "register", f"{month[:4]}-{month[4:]}") for table in REGISTRATION]
        if all(found):
            return tuple(found)
    raise MissingInputError(f"{day}: missing register tables; run ingest")


@lru_cache(maxsize=4)
def _registration_tables(units: Source, ratings: Source, stations: Source) -> tuple[pl.DataFrame, ...]:
    return (
        read_report(units).table("DUDETAILSUMMARY", ["DUID", "START_DATE", "END_DATE", "DISPATCHTYPE", "REGIONID",
                                                     "STATIONID", "PARTICIPANTID", "SCHEDULE_TYPE", "LASTCHANGED"]),
        read_report(ratings).table("DUDETAIL", ["DUID", "EFFECTIVEDATE", "LASTCHANGED"],
                                   ["VERSIONNO", "MAXCAPACITY", "MAXSTORAGECAPACITY"]),
        read_report(stations).table("STATION", ["STATIONID", "STATIONNAME", "LASTCHANGED"]),
    )


# --- daily tables -------------------------------------------------------------------------------------------

def _elapsed(column: str, day: str, seconds: int) -> pl.Expr:
    """How many steps of ``seconds`` a market timestamp lies after 04:00 on the trading day."""
    since = pl.col(column).str.to_datetime(STAMP) - day_start(day).to_pydatetime()
    return (since.dt.total_seconds() // seconds).cast(pl.Int16)


def _dispatch_table(day: str, report: Report) -> pd.DataFrame:
    """Every unit's dispatch and the offer each interval used. An intervention run replaces the base run."""
    keys = ["SETTLEMENTDATE", "DUID"]
    figures = {"initial": "INITIALMW", "target": "TOTALCLEARED", "avail": "AVAILABILITY", "min_avail": "MIN_AVAILABILITY"}
    solved = report.table("UNIT_SOLUTION", [*keys, "INTERVENTION"], [*figures.values(), *SERVICES])
    solved = solved.sort("INTERVENTION").unique(keys, keep="last")
    used = report.table("OFFERTRK", [*keys, "BIDTYPE", "BIDSETTLEMENTDATE", "BIDOFFERDATE"])
    used = used.filter(pl.col("BIDTYPE") == "ENERGY").drop("BIDTYPE")
    local = report.table("LOCAL_PRICE", keys, ["LOCALLY_CONSTRAINED"], optional=True)
    table = solved.join(used, on=keys, how="left", validate="1:1").join(local, on=keys, how="left", validate="1:1")
    table = table.select(
        duid="DUID", period=_elapsed("SETTLEMENTDATE", day, 300),
        applied=pl.col("BIDOFFERDATE").str.to_datetime(STAMP),
        bid_day=pl.col("BIDSETTLEMENTDATE").str.to_datetime(STAMP).dt.strftime("%Y%m%d"),
        intervention=pl.col("INTERVENTION") == "1",
        local_code=pl.col("LOCALLY_CONSTRAINED").fill_null(0).cast(pl.Int8),
        **figures, **{s: s for s in SERVICES})
    if table["period"].n_unique() != 288 or not table["period"].is_between(1, 288).all():
        raise IntegrityError(f"{report.name}: dispatch does not cover the 288 periods of {day}")
    return table.sort("duid", "period").to_pandas()


def _price_table(day: str, prices: Report, predispatch: Report) -> pd.DataFrame:
    """Mainland prices, each with the forecast that the D-1 13:30 run gave for its half hour."""
    if predispatch.generated >= day_start(day):
        raise IntegrityError(f"{predispatch.name}: the forecast was issued after {day} began")
    actual = prices.table("DREGION", ["SETTLEMENTDATE", "REGIONID", "INTERVENTION", "MARKETSUSPENDEDFLAG"], ["RRP"],
                          version="3")
    actual = actual.filter(pl.col("INTERVENTION") == "0", pl.col("REGIONID").is_in(REGIONS)).select(
        day=pl.lit(day), period=_elapsed("SETTLEMENTDATE", day, 300), region="REGIONID", rrp="RRP",
        suspended=pl.col("MARKETSUSPENDEDFLAG") == "1")
    forecast = predispatch.table("REGION_PRICES", ["REGIONID", "DATETIME", "INTERVENTION"], ["RRP"])
    forecast = forecast.filter(pl.col("INTERVENTION") == "0").select(
        region="REGIONID", half_hour=_elapsed("DATETIME", day, 1800), pd_rrp="RRP")
    table = actual.with_columns(half_hour=(pl.col("period") + 5) // 6).join(
        forecast, on=["region", "half_hour"], how="left", validate="m:1").drop("half_hour")
    table = table.filter(pl.col("period").is_between(1, 288)).drop_nulls()
    if len(table) != 288 * len(REGIONS) or table.select("region", "period").is_duplicated().any():
        raise IntegrityError(f"{day}: actual and forecast prices do not cover every mainland period once")
    return table.sort("region", "period").to_pandas()


_TABLES: dict[str, tuple[Callable[..., pd.DataFrame], tuple[str, ...]]] = {
    "dispatch": (_dispatch_table, ("dispatch",)), "prices": (_price_table, ("prices", "pd"))}


def _prepare_day(cfg: Config, day: str) -> None:
    """Derive a day's tables from its recorded archives, unless they are already current."""
    for name, (derive, kinds) in _TABLES.items():
        sources = [_feed_source(cfg, kind, day) for kind in kinds]
        path = cfg.paths.data / "daily" / compact(day) / f"{name}.parquet"
        inputs = {"tables_version": TABLES_VERSION, **{s.kind: s.sha256 for s in sources}}
        if cached_facts(path, inputs) is None:
            store_table(path, derive(day, *map(read_report, sources)), inputs)


# --- NEMWEB -------------------------------------------------------------------------------------------------

class _DownloadError(PipelineError):
    """A file could not be fetched. Other days are still worth fetching."""


class _NotPublished(_DownloadError):
    """AEMO has no file at the address."""


def _fetch(url: str, **headers: str) -> tuple[bytes, Message]:
    """The package's only network call. Certificates are verified; temporary failures are retried."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    problem: Exception | None = None
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(2 ** attempt)
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read(), response.headers
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise _NotPublished(f"{url}: not published") from None
            if error.code < 500 and error.code != 429:
                raise _DownloadError(f"{url}: HTTP {error.code}") from None
            problem = error
        except (OSError, HTTPException) as error:
            problem = error
    raise _DownloadError(f"{url}: {problem}")


class _RemoteFile(io.RawIOBase):
    """Seekable view of a remote file through byte ranges, so one day can be read out of a large bundle."""

    def __init__(self, url: str) -> None:
        self._url, self._at, self._size = url, 0, 0
        self._range(0, 0)

    def _range(self, first: int, last: int) -> bytes:
        data, headers = _fetch(self._url, Range=f"bytes={first}-{last}")
        span = headers.get("Content-Range") or ""
        if not span.startswith(f"bytes {first}-"):
            raise _DownloadError(f"{self._url}: the server ignored a byte range")
        self._size = int(span.rsplit("/", 1)[1])
        return data

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self._at = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self._at, io.SEEK_END: self._size}[whence]
        return self._at

    def readinto(self, buffer: memoryview) -> int:
        last = min(self._at + len(buffer), self._size) - 1
        if last < self._at:
            return 0
        data = self._range(self._at, last)
        buffer[:len(data)] = data
        self._at += len(data)
        return len(data)


@dataclass(frozen=True)
class _Remote:
    """A published archive: a file of its own, or the member matching ``token`` in an ARCHIVE bundle."""

    url: str
    token: str = ""

    def read(self) -> bytes:
        if not self.token:
            return _fetch(self.url)[0]
        with zipfile.ZipFile(io.BufferedReader(_RemoteFile(self.url), 1 << 20)) as bundle:
            members = sorted(n for n in bundle.namelist() if self.token in n)
            if not members:
                raise _NotPublished(f"{self.url}: no member for {self.token.strip('_')}")
            return bundle.read(members[-1])


class _Listings:
    """NEMWEB's feed folders, each listed at most once per run."""

    def __init__(self) -> None:
        self._links: dict[str, list[str]] = {}

    def links(self, era: str, kind: str) -> list[str]:
        url = f"{HOST}/Reports/{era}/{FEEDS[kind]}/"
        if url not in self._links:
            page = _fetch(url)[0].decode("utf-8", "replace")
            self._links[url] = sorted(urljoin(url, link) for link in re.findall(r'(?i)href="([^"]+\.zip)"', page))
            if not self._links[url]:
                raise PipelineError(f"{url}: no files listed")
        return self._links[url]

    def latest_day(self) -> str:
        """The newest trading day with published offers."""
        return _iso(_name_dates(self.links("CURRENT", "offers")[-1])[0])

    def locate(self, kind: str, day: str) -> _Remote | None:
        """The newest file for a feed's trading day. CURRENT keeps days or weeks, so older days use ARCHIVE."""
        token = _feed_token(kind, day)
        current = self.links("CURRENT", kind)
        if named := [url for url in current if token in url]:
            return _Remote(named[-1])
        stamp = token[1:9]
        if stamp > _name_dates(current[0])[0]:
            return None
        try:
            bundles = self.links("ARCHIVE", kind)
        except _NotPublished:
            return None
        return next((_Remote(url, token) for url in bundles if _covers(_name_dates(url), stamp)), None)


def _name_dates(url: str) -> list[str]:
    return re.findall(r"_(\d{8})", url.rsplit("/", 1)[1])


def _covers(dates: Sequence[str], stamp: str) -> bool:
    """Whether a bundle named by a first and last day, or by the first of a month, holds ``stamp``."""
    return dates[0] <= stamp <= dates[1] if len(dates) > 1 else dates[0][:6] == stamp[:6]


def _save(cfg: Config, key: str, remote: _Remote) -> int:
    """Download one archive, check it and record where it came from. Returns its size."""
    try:
        data = remote.read()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            damaged = archive.testzip() is not None
    except zipfile.BadZipFile:
        damaged = True
    if damaged:
        raise _DownloadError(f"{remote.url}: damaged archive")
    path = cfg.paths.data / "source" / "archives" / f"{key}.zip"
    with atomic(path) as temporary:
        temporary.write_bytes(data)
    record = {"key": key, "url": remote.url, "path": recorded_path(cfg, path), "bytes": len(data),
              "sha256": hashlib.sha256(data).hexdigest(),
              "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_text(cfg.paths.data / "state" / "sources" / f"{key}.json", json.dumps(record, indent=1) + "\n")
    return len(data)


def recorded_path(cfg: Config, path: Path) -> str:
    """A path as written to records: relative to the repository when it lies inside."""
    return (path.relative_to(cfg.paths.root) if path.is_relative_to(cfg.paths.root) else path).as_posix()


def _update_registration(cfg: Config, days: Iterable[str]) -> int:
    """Fetch the register tables not yet held for the months of ``days`` and the month before them."""
    months = sorted({compact(d)[:6] for d in days})
    if not months:
        return 0
    size = 0
    before = compact(shift(_iso(months[0] + "01"), -1))[:6]
    for month in [before, *months]:
        folder = f"MMSDM_{month[:4]}_{month[4:]}/MMSDM_Historical_Data_SQLLoader/DATA"
        for table in REGISTRATION:
            key = f"{table}_{month}"
            if find_source(cfg, key, "register", month):
                continue
            name = f"PUBLIC_ARCHIVE%23{table}%23FILE01%23{month}010000.zip"
            try:
                size += _save(cfg, key, _Remote(
                    f"{HOST}/Data_Archive/Wholesale_Electricity/MMSDM/{month[:4]}/{folder}/{name}"))
            except _NotPublished:
                break
    return size


def _add_day(cfg: Config, day: str, files: Mapping[str, _Remote]) -> int:
    size = sum(_save(cfg, f"{kind}_{_feed_token(kind, day)[1:9]}", remote) for kind, remote in files.items())
    _prepare_day(cfg, day)
    return size


def ingest(cfg: Config, *, through: str | None = None, workers: int | None = None) -> IngestResult:
    """Download and prepare every trading day not yet held, up to ``through``.

    ``through`` defaults to the newest day AEMO has published. A day is added only when all four feeds are
    available, so a repeat call fills gaps and otherwise does nothing.
    """
    listings = _Listings()
    last = parse_day(through) if through else listings.latest_day()
    held = available_days(cfg)
    warmup_days = 0 if (cfg.paths.legacy / "warmup.parquet").is_file() else cfg.rules.screen_warmup_days
    required = shift(last, 1 - max(cfg.label_days + warmup_days, cfg.horizon_days))
    first = min(held[0], required) if held else required
    legacy = _legacy_days(cfg)
    days = [d for d in trading_days(first, last) if d not in legacy]
    size = _update_registration(cfg, days)
    plans: dict[str, dict[str, _Remote]] = {}
    unavailable: list[str] = []
    for day in days:
        files = {kind: listings.locate(kind, day) for kind in FEEDS if _feed_source(cfg, kind, day) is None}
        absent = [kind for kind, remote in files.items() if remote is None]
        if absent:
            unavailable += [f"{kind} {day}: not published" for kind in absent]
        else:
            plans[day] = files
    with ThreadPoolExecutor(workers or cfg.workers) as pool:
        jobs = {day: pool.submit(_add_day, cfg, day, files) for day, files in plans.items()}
    for day, job in jobs.items():
        try:
            size += job.result()
        except _DownloadError as error:
            unavailable.append(f"{day}: {error}")
    now = available_days(cfg)
    return IngestResult(tuple(d for d in now if d not in held), now[-1] if now else "", size, tuple(unavailable))
