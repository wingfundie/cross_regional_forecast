"""Content-addressed local store. Receipt is recorded only after the last byte."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

NEM = timezone(timedelta(hours=10))
ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "data" / "btm_battery_v3"
FOLDERS = {
    "pd": "PredispatchIS_Reports",
    "pv": "ROOFTOP_PV/FORECAST",
    "pv_actual": "ROOFTOP_PV/ACTUAL",
    "demand": "Operational_Demand/FORECAST_HH",
    "demand_actual": "Operational_Demand/ACTUAL_HH",
    "od_day": "Operational_Demand/ACTUAL_DAILY",
    "rrp_actual": "Public_Prices",
    "dispatch": "DispatchIS_Reports",
}
BASE = "https://nemweb.com.au/Reports/"
# Order matches AEMO factor matrices throughout the v3 package.
REGIONS = ("NSW1", "QLD1", "VIC1", "SA1", "TAS1")
SITES = (
    (-33.8688, 151.2093),
    (-27.4698, 153.0251),
    (-37.8136, 144.9631),
    (-34.9285, 138.6007),
    (-42.8821, 147.3272),
)


def now():
    return datetime.now(NEM).replace(tzinfo=None)


def digest(x: bytes):
    return hashlib.sha256(x).hexdigest()


def hash_file(f: Path):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str
    ).encode()


def key(obj):
    return digest(canonical(obj))


def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, obj):
    atomic(
        path,
        json.dumps(
            obj, indent=2, sort_keys=True, allow_nan=False, default=str
        ).encode(),
    )


def read(path):
    return json.loads(Path(path).read_bytes())


def get(url, limit=100_000_000):
    if not url.startswith(
        (
            "https://nemweb.com.au/",
            "https://single-runs-api.open-meteo.com/",
            "https://api.open-meteo.com/",
            "https://previous-runs-api.open-meteo.com/",
            "https://cer.gov.au/",
            "https://www.cer.gov.au/",
        )
    ):
        raise ValueError("Unrecognised supply URL")
    for i in range(3):
        try:
            with urlopen(
                Request(url, headers={"User-Agent": "BTM-Fleet-Research/3.0"}),
                timeout=65,
            ) as r:
                data = r.read(limit + 1)
                receipt = now().isoformat(" ")
                if not data or len(data) > limit:
                    raise ValueError("Empty response or download limit exceeded")
                return data, dict(
                    receipt_time=receipt,
                    http_date=r.headers.get("Date"),
                    http_last_modified=r.headers.get("Last-Modified"),
                    url=url,
                    sha256=digest(data),
                    bytes=len(data),
                )
        except OSError as ex:
            if getattr(ex, "code", None) in (400, 401, 403, 404, 429) or i == 2:
                raise
            time.sleep(1.5**i)


def listing(product, mode="CURRENT"):
    url = BASE + mode + "/" + FOLDERS[product] + "/"
    page = get(url, limit=8_000_000)[0].decode("latin1")
    names = sorted(set(re.findall(r"(?i)>((?:PUBLIC_)[A-Z0-9_]+\.zip)<", page)))
    if product == "pv_actual":
        names = [n for n in names if "_MEASUREMENT_" in n]
    if not names:
        raise ValueError("No usable products at " + url)
    return [url + n for n in names]


def fetch(root, product, url, *, refresh=False):
    root = Path(root)
    idx = root / "raw" / "by_url" / (key(url) + ".json")
    if idx.exists() and not refresh:
        meta = read(idx)
        if (
            meta["url"] != url
            or meta["product"] != product
            or hash_file(root / meta["raw"]) != meta["sha256"]
        ):
            raise ValueError("Damaged cached source " + url)
        return meta
    body, meta = get(url)
    if url.lower().endswith(".zip"):
        with ZipFile(io.BytesIO(body)) as z:
            if not z.namelist():
                raise ValueError("Empty archive")
    elif product == "weather":
        json.loads(body)
    raw = "raw/objects/" + meta["sha256"]
    meta.update(product=product, raw=raw)
    if not (root / raw).exists():
        atomic(root / raw, body)
    if hash_file(root / raw) != meta["sha256"]:
        raise ValueError("Bad content hash")
    # Retain earlier receipts, including changed bytes for the same public URL.
    save(root / "raw" / "receipts" / (key(meta) + ".json"), meta)
    save(idx, meta)
    return meta


def weather_url(run, *, days=2):
    """Explicit UTC initialization, never a model blended over different runs."""
    lat = ",".join(str(a) for a, _ in SITES)
    lon = ",".join(str(b) for _, b in SITES)
    return (
        "https://single-runs-api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}&hourly=temperature_2m"
        f"&models=ecmwf_ifs&run={run:%Y-%m-%dT%H}:00&forecast_days={days}&timezone=UTC"
    )


def capture_raw(root=DEFAULT):
    """Retrieve one available bulletin per product and keep the original receipt."""
    start = now()
    utc = start - timedelta(hours=10 + 10)
    run = utc.replace(hour=12, minute=0, second=0, microsecond=0)
    if run > utc:
        run -= timedelta(days=1)
    rec = {}
    for product in ["pd", "pv", "demand", "demand_actual", "pv_actual", "weather"]:
        url = weather_url(run, days=3) if product == "weather" else listing(product)[-1]
        rec[product] = fetch(root, product, url)
    snapshot = dict(started=start, finished=now(), sources=rec)
    dest = Path(root) / "captures" / (start.strftime("%Y%m%dT%H%M%S%f") + ".json")
    save(dest, snapshot)
    return dest
