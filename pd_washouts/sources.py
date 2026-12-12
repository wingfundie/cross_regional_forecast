"""Read and acquire original NEMWeb archives for a scoped market-day window."""

import calendar
import csv
import hashlib
import io
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile, ZipInfo
from zlib import error as ZlibError

_BASE = "https://nemweb.com.au/Reports/"
_HOSTS = {"nemweb.com.au", "www.nemweb.com.au"}
_ARCHIVE_NAME = re.compile(r"PUBLIC_[A-Z0-9_]+\.ZIP", re.IGNORECASE)
_LOCAL_DATE = re.compile(r"(?<!\d)(20\d{2}-?\d{2}-?\d{2})(?!\d)")
_CHUNK = 1024 * 1024
_TRANSFER_ERRORS = (OSError, HTTPException, BadZipFile, ZlibError, ValueError, RuntimeError)


@dataclass(frozen=True)
class _Product:
    directory: str
    prefix: str
    minutes: int = 0
    first_offset: int = 0
    archive_period: str = "month"


_PRODUCTS = {
    "prices": _Product("Public_Prices", "PRICES"),
    "pd": _Product("PredispatchIS_Reports", "PREDISPATCHIS", 30, -900, "week"),
    "p5": _Product("P5_Reports", "P5MIN", 5, -60, "day"),
    "dispatch": _Product("DispatchIS_Reports", "DISPATCHIS", 5, 5, "day"),
    "pd_units": _Product("Next_Day_PreDispatch", "NEXT_DAY_PREDISPATCH"),
    "units": _Product("Next_Day_Dispatch", "NEXT_DAY_DISPATCH"),
    "offers": _Product("Next_Day_Offer_Energy_SPARSE", "NEXT_DAY_OFFER_ENERGY_SPARSE"),
    "bidmove": _Product("Bidmove_Complete", "BIDMOVE_COMPLETE"),
    "fcas": _Product("Next_Day_Offer_FCAS_SPARSE", "NEXT_DAY_OFFER_FCAS_SPARSE"),
}


def _members(archive: ZipFile) -> Iterator[ZipInfo]:
    for member in archive.infolist():
        name = member.filename
        posix = PurePosixPath(name)
        windows = PureWindowsPath(name)
        if (
            not name
            or posix.is_absolute()
            or windows.drive
            or windows.root
            or ".." in windows.parts
            or ":" in name
        ):
            raise ValueError(f"Unsafe ZIP member name {name!r}")
        if not member.is_dir():
            yield member


def _header_time(fields: list[str]) -> str | None:
    try:
        return datetime.strptime(" ".join(fields[5:7]), "%Y/%m/%d %H:%M:%S").isoformat(" ")
    except ValueError:
        return None


def _text(value: str) -> str:
    if value.isascii():
        return value
    data = value.encode("latin-1")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


class Selection(set):
    """Restrict native records using exact values, before allocating wide dictionaries."""

    def __init__(self, tables, **filters):
        super().__init__(tables)
        self.filters = filters


def _csv_rows(
    stream: io.TextIOBase, tables: set[str] | None, source: str, member: str
) -> Iterator[dict[str, str | None]]:
    headers = {}
    filters = getattr(tables, "filters", {})
    indices = {}
    issued = None
    for fields in csv.reader(stream):
        if not fields:
            continue
        fields[0] = fields[0].removeprefix("ï»¿")
        if fields[0] == "C" and len(fields) >= 7:
            issued = _header_time(fields)
            headers.clear()
        elif len(fields) >= 4 and (tables is None or fields[2] in tables):
            key = tuple(fields[1:4])
            if fields[0] == "I":
                headers[key] = fields[4:]
                indices[key] = [(i,filters[c]) for i,c in enumerate(fields) if i>=4 and c in filters]
            elif fields[0] == "D":
                columns = headers.get(key)
                if columns is None or len(columns) != len(fields) - 4:
                    raise ValueError(f"Invalid native row for {key} in {source}!{member}")
                if any(fields[i] not in allowed for i,allowed in indices[key]):
                    continue
                yield {
                    **(dict(zip(columns, fields[4:])) if all(map(str.isascii, fields))
                       else {column: _text(value) for column, value in zip(columns, fields[4:])}),
                    "_report": fields[1],
                    "_table": fields[2],
                    "_version": fields[3],
                    "_member": member,
                    "_issued": issued,
                    "_source": source,
                }


def _zip_rows(
    archive: ZipFile, tables: set[str] | None, source: str, parent: str = ""
) -> Iterator[dict[str, str | None]]:
    for info in _members(archive):
        member = f"{parent}{info.filename}"
        suffix = PurePosixPath(info.filename).suffix.lower()
        if suffix == ".csv":
            with archive.open(info) as binary:
                with io.TextIOWrapper(binary, encoding="latin-1", newline="") as stream:
                    yield from _csv_rows(stream, tables, source, member)
        elif suffix == ".zip":
            if parent:
                raise ValueError("NEMWeb archive has more than one nested ZIP layer")
            with io.BytesIO(archive.read(info)) as binary, ZipFile(binary) as nested:
                yield from _zip_rows(nested, tables, source, f"{member}!")


def rows(
    paths: Iterable[Path], tables: set[str] | None = None
) -> Iterator[dict[str, str | None]]:
    """Yield native rows from supplied ZIPs and their inner ZIPs in archive order."""
    for path in paths:
        with ZipFile(path) as archive:
            yield from _zip_rows(archive, tables, str(path))


def _slots(product: _Product, start: date, end: date) -> set[datetime]:
    if product.minutes:
        market_open = datetime.combine(start, time(4))
        first = market_open + timedelta(minutes=product.first_offset)
        last = datetime.combine(end + timedelta(days=1), time(4))
        step = timedelta(minutes=product.minutes)
    else:
        first, last = datetime.combine(start, time()), datetime.combine(end, time())
        step = timedelta(days=1)
    return {first + i * step for i in range((last - first) // step + 1)}


def _native_name(product: _Product, name: str) -> re.Match | None:
    return re.fullmatch(
        rf"PUBLIC_{product.prefix}_(\d{{8}})(\d{{4}})?(?:_(\d+))?\.(?:ZIP|CSV)",
        PurePosixPath(name).name,
        re.IGNORECASE,
    )


def _candidate(
    product: _Product, name: str, required: set[datetime], archive: bool
) -> set[datetime]:
    match = _native_name(product, name)
    if not match:
        return set()
    label, clock, suffix = match.groups()
    try:
        first = datetime.strptime(label + (clock or "0000"), "%Y%m%d%H%M")
        if not archive:
            if product.minutes and not clock:
                return set()
            return required & {first}
        if product.archive_period == "week" and suffix and len(suffix) == 8:
            last = datetime.strptime(suffix, "%Y%m%d").date()
        elif product.archive_period == "month" and not suffix and not clock:
            first = first.replace(day=1)
            last = first.replace(day=calendar.monthrange(first.year, first.month)[1]).date()
        elif product.archive_period == "day" and not suffix and not clock:
            last = first.date()
        else:
            return set()
    except ValueError:
        return set()
    return {slot for slot in required if first.date() <= slot.date() <= last}


def _member_names(archive: ZipFile, verify: bool, nested: bool = False) -> list[str]:
    names = []
    for info in _members(archive):
        suffix = PurePosixPath(info.filename).suffix.lower()
        if suffix == ".csv":
            names.append(info.filename)
        elif suffix == ".zip":
            if nested:
                raise ValueError("NEMWeb archive has more than one nested ZIP layer")
            with archive.open(info) as stream, ZipFile(stream) as inner:
                names.extend(_member_names(inner, verify, nested=True))
    if verify and (bad_member := archive.testzip()) is not None:
        raise BadZipFile(f"Failed CRC verification for {bad_member}")
    return names


def _coverage(
    path: Path, filename: str, product: _Product, required: set[datetime], verify: bool
) -> set[datetime]:
    with ZipFile(path) as archive:
        names = _member_names(archive, verify)
    if not names:
        raise ValueError("ZIP contains no native CSV members")
    native = [name for name in names if _native_name(product, name)]
    if native:
        return set().union(*(_candidate(product, name, required, False) for name in native))
    explicit = _candidate(product, filename, required, False)
    if explicit or product.minutes or filename.upper().startswith("PUBLIC_"):
        return explicit
    match = _LOCAL_DATE.search(filename)
    if match:
        return {slot for slot in required if slot.strftime("%Y%m%d") == match[1].replace("-", "")}
    return set()


def _checked_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc.lower() not in _HOSTS:
        raise ValueError(f"Expected an HTTPS NEMWeb URL, got {url!r}")
    return url


class _SecureRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, _checked_url(newurl))


def _open(url: str):
    request = Request(_checked_url(url), headers={"User-Agent": "IC-Flow-Forecasting/1"})
    return build_opener(_SecureRedirect()).open(request, timeout=8)


class _Links(HTMLParser):
    def __init__(self, folder: str):
        super().__init__()
        self.folder = folder
        self.names = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        link = urlsplit(urljoin(self.folder, href))
        name = unquote(link.path.rsplit("/", 1)[-1])
        if (
            _ARCHIVE_NAME.fullmatch(name)
            and link.scheme == "https"
            and link.netloc.lower() in _HOSTS
            and link.path == f"{urlsplit(self.folder).path}{name}"
            and not link.query
            and not link.fragment
        ):
            self.names.add(name)


def _index(folder: str) -> set[str]:
    with _open(folder) as response:
        content = response.read(16 * _CHUNK + 1)
        if len(content) > 16 * _CHUNK:
            raise ValueError("NEMWeb index exceeds 16 MiB")
    links = _Links(folder)
    links.feed(content.decode("utf-8", errors="replace"))
    return links.names


def _fingerprint(path: Path) -> tuple[str, int]:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest(), path.stat().st_size


def _saved_receipt(path: Path, digest: str, size: int) -> dict:
    receipt = path.with_suffix(".zip.json")
    if receipt.is_symlink():
        raise ValueError("Cache receipt is a symbolic link")
    try:
        metadata = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(metadata, dict):
        return {}
    if metadata.get("sha256") == digest and metadata.get("bytes") == size:
        return metadata
    raise ValueError("Supplied ZIP differs from its recorded SHA-256 or byte size")


def _download(url: str, path: Path, product: _Product, required: set[datetime]):
    for attempt in range(2):
        temporary = receipt = None
        try:
            with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as output:
                temporary = Path(output.name)
                with _open(url) as response:
                    headers = response.headers
                    retrieved_from = _checked_url(response.geturl())
                    while chunk := response.read(_CHUNK):
                        output.write(chunk)
            digest, size = _fingerprint(temporary)
            length = headers.get("Content-Length")
            if length is not None and int(length) != size:
                raise ValueError(f"Incomplete download, received {size} of {length} bytes")
            covered = _coverage(temporary, path.name, product, required, verify=True)
            if not covered:
                raise ValueError("ZIP contains no native reports covering the requested dates")
            metadata = {
                "url": retrieved_from,
                "sha256": digest,
                "bytes": size,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                "http_last_modified": headers.get("Last-Modified"),
                "historical_receipt_time": None,
            }
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, suffix=".part", delete=False
            ) as output:
                receipt = Path(output.name)
                json.dump(metadata, output, indent=2)
                output.write("\n")
            temporary.replace(path)
            receipt.replace(path.with_suffix(".zip.json"))
            return metadata, covered
        except HTTPError as error:
            if attempt or error.code not in {429, 500, 502, 503, 504}:
                raise
        except (URLError, TimeoutError, ConnectionError, HTTPException):
            if attempt:
                raise
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            if receipt is not None:
                receipt.unlink(missing_ok=True)


def _entry(kind: str, path: Path, metadata: dict, covered: set[datetime], status: str) -> dict:
    return {
        "kind": kind,
        "path": str(path),
        "source": metadata.get("url") or path.resolve().as_uri(),
        "url": metadata.get("url"),
        "sha256": metadata["sha256"],
        "bytes": metadata["bytes"],
        "retrieved_utc": metadata.get("retrieved_utc"),
        "http_last_modified": metadata.get("http_last_modified"),
        "historical_receipt_time": metadata.get("historical_receipt_time"),
        "coverage_start": min(covered).isoformat(" "),
        "coverage_end": max(covered).isoformat(" "),
        "coverage_count": len(covered),
        "status": status,
    }


def acquire(
    kind: str, start: date, end: date, root: Path, offline: bool = False
) -> tuple[list[Path], list[dict], list[dict]]:
    """Find, validate and cache report ZIPs for inclusive NEM market days."""
    product = _PRODUCTS[kind]
    if end < start:
        raise ValueError("End market day precedes start market day")
    required = _slots(product, start, end)
    remaining = set(required)
    directory = root / kind
    if directory.is_symlink() or not directory.resolve().is_relative_to(root.resolve()):
        raise ValueError("Source cache directory must stay inside its root")
    paths, manifest, issues = [], [], []

    def issue(code: str, source: str, detail: str, **extra):
        issues.append({"kind": kind, "code": code, "source": source, "detail": detail, **extra})

    def keep(path: Path, metadata: dict, covered: set[datetime], status: str):
        paths.append(path)
        manifest.append(_entry(kind, path, metadata, covered, status))
        remaining.difference_update(covered)

    for path in sorted(directory.glob("*")):
        if path.suffix.lower() != ".zip" or not path.is_file():
            continue
        if _native_name(product, path.name) and not (
            _candidate(product, path.name, required, False)
            or _candidate(product, path.name, required, True)
        ):
            continue
        if not path.name.upper().startswith("PUBLIC_") and (label := _LOCAL_DATE.search(path.name)):
            if all(slot.strftime("%Y%m%d") != label[1].replace("-", "") for slot in required):
                continue
        try:
            if not path.resolve().is_relative_to(directory.resolve()) or path.is_symlink():
                raise ValueError("ZIP is linked outside the private cache")
            digest, size = _fingerprint(path)
            metadata = _saved_receipt(path, digest, size)
            covered = _coverage(path, path.name, product, required, verify=not metadata)
            if covered:
                keep(path, {**metadata, "sha256": digest, "bytes": size}, covered, "cache")
        except _TRANSFER_ERRORS as error:
            issue("invalid_cache", str(path), str(error))

    locations = ("ARCHIVE", "CURRENT") if product.minutes else ("CURRENT", "ARCHIVE")
    for location in locations:
        if offline or not remaining:
            break
        folder = f"{_BASE}{location}/{product.directory}/"
        try:
            names = _index(folder)
        except _TRANSFER_ERRORS as error:
            issue("source_index_unavailable", folder, str(error))
            if isinstance(error, URLError) and not isinstance(error, HTTPError):
                break
            continue
        candidates = [
            name for name in sorted(names)
            if _candidate(product, name, remaining, archive=location == "ARCHIVE")
        ]
        if candidates:
            directory.mkdir(parents=True, exist_ok=True)
        for name in candidates:
            path = directory / name
            if path in paths:
                continue
            url = f"{folder}{name}"
            try:
                metadata, covered = _download(url, path, product, required)
                keep(path, metadata, covered, "download")
            except _TRANSFER_ERRORS as error:
                issue("source_zip_unavailable", url, str(error))
                if isinstance(error, HTTPError) and (error.code in {401, 403, 429} or error.code >= 500):
                    break
                if isinstance(error, (URLError, PermissionError)) and not isinstance(error, HTTPError):
                    break

    missing = {}
    for slot in sorted(remaining):
        missing.setdefault(slot.date(), []).append(slot)
    for day, slots in missing.items():
        issue(
            "source_coverage_missing", str(directory),
            f"{len(slots)} expected report slot(s) unavailable",
            day=day.isoformat(), missing_count=len(slots),
            first_missing=slots[0].isoformat(" "), last_missing=slots[-1].isoformat(" "),
        )
    return paths, manifest, issues
