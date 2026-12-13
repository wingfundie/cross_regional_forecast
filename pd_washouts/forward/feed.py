"""NEMWEB catalogue and verified local acquisition. Only fetch slots in scope."""

import csv
import hashlib
import io
import json
import os
import re
import time
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import urlopen

from ..prices import NEM
from ..sources import _PRODUCTS, _header_time

ROOT = Path("data/pd_forward")
STUDY_ROOTS = (ROOT, Path("local_exports/pd_forward"), Path("reports/pd_washouts"))
CAPACITY = 2_000_000_000
_writer = threading.Lock()
RAW = ROOT / "raw"
DAYS = ("2026-12-09", "2026-12-10", "2026-12-11")
HOLD = "2026-12-12"
MON = "2026-12-14"
HOUR = timedelta(hours=1)
HALF = HOUR / 2
DAY = 24 * HOUR
SITE = "https://nemweb.com.au/Reports/"
STACKS = ("offers", "bidmove", "pd_units", "units")


def now():
    return datetime.now(NEM).replace(tzinfo=None, microsecond=0)


def start(day):
    return datetime.fromisoformat(day) + 4 * HOUR


def tomorrow():
    return ((now() - 4 * HOUR).date() + DAY).isoformat()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(*args):
    return hashlib.sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()


def pack(obj):
    return json.dumps(
        obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def storage():
    return sum(
        entry.stat().st_size
        for root in STUDY_ROOTS
        for base, _, _ in os.walk(root)
        for entry in os.scandir(base)
        if entry.is_file()
    )


def save(path, data):
    payload = data if isinstance(data, bytes) else pack(data)
    with _writer:
        # The previous file still exists while the replacement is written.
        if storage() + len(payload) > CAPACITY:
            raise ValueError("2 GB study limit reached. Last complete snapshot retained.")
        path.parent.mkdir(exist_ok=True, parents=True)
        tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
        tmp.write_bytes(payload)
        tmp.replace(path)


def fetch(url):
    for i in range(3):
        try:
            with urlopen(url, timeout=28) as response:
                return response.read()
        except OSError:
            if i == 2:
                raise
            time.sleep(1 + i)


def listing(product, archive=False):
    folder = (
        "Predispatch_Sensitivities"
        if product == "sens"
        else _PRODUCTS[product].directory
    )
    url = SITE + ("ARCHIVE/" if archive else "CURRENT/") + folder + "/"
    html = fetch(url).decode("utf8", "ignore")
    names = sorted(set(re.findall(r"(?i)PUBLIC_[A-Z0-9_]+\.zip", html)))
    if not names:
        raise ValueError("Empty listing " + url)
    return [(product, n, url + n) for n in names]


def filetime(name):
    stamp = re.search(r"_(20\d{6}(?:\d{4}(?:\d{2})?)?)(?:_|\.)", name)[1]
    return datetime.strptime(
        stamp, {8: "%Y%m%d", 12: "%Y%m%d%H%M", 14: "%Y%m%d%H%M%S"}[len(stamp)]
    )


def acquire(item):
    product, name, url = item
    path = RAW / name
    meta = path.with_suffix(".json")
    if path.exists() and meta.exists():
        old = json.loads(meta.read_bytes())
        if old["sha256"] == sha(path):
            return old
    stems = [
        Path.home() / "Downloads",
        Path("local_exports/pd_washout_sensitivities_20261205_20261211/raw"),
    ]
    local = next(
        (
            q
            for d in stems
            for q in d.glob(path.stem + "*.zip")
            if re.sub(r" \(\d+\)(?=\.zip$)", "", q.name) == name
        ),
        None,
    )
    data = local.read_bytes() if local else fetch(url)
    receipt = str(now())
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip() is not None:
            raise ValueError("Bad ZIP " + name)
        with z.open(z.namelist()[0]) as first:
            issued = (
                None
                if first.name.lower().endswith(".zip")
                else _header_time(next(csv.reader([first.readline().decode("latin1")])))
            )
    digest = hashlib.sha256(data).hexdigest()
    rec = dict(
        kind=product,
        file=name,
        url=url,
        sha256=digest,
        issue=issued,
        receipt=receipt,
        origin="local import" if local else "NEMWEB",
    )
    save(path, data)
    save(meta, rec)
    return rec


def in_scope(product, name, targets, references):
    dt = filetime(name)
    if product in STACKS:
        return str(dt.date()) in references
    if product == "dispatch":
        daily = len(name.split("_")) == 3
        return any(
            (start(d) < dt + DAY and dt < start(d) + DAY)
            if daily
            else (start(d) < dt <= start(d) + DAY)
            for d in targets
        )
    if product == "prices":
        return str(dt.date()) in targets
    # PD filenames name the next boundary. Sensitivity filenames name the release.
    at = dt - HALF if product == "pd" else dt
    return any(start(d) - 31 * HALF <= at < start(d) + DAY for d in targets)


def sync(targets, references, log=print):
    RAW.mkdir(parents=True, exist_ok=True)
    products = ["pd", "sens"]
    historical = any(start(d) < now() for d in targets)
    if historical:
        products.extend(["prices", "dispatch"])
    products.extend(STACKS)
    errors = []

    def catalogue(spec):
        try:
            return listing(*spec)
        except Exception as exc:
            errors.append(f"Listing {spec}: {exc}")
            return []

    def retrieve(item):
        try:
            return acquire(item)
        except Exception as exc:
            errors.append(f"{item[1]}: {exc}")

    with ThreadPoolExecutor(3) as pool:
        specs = [(k,) for k in products] + ([("dispatch", True)] if historical else [])
        entries = [
            item
            for page in pool.map(catalogue, specs)
            for item in page
            if in_scope(item[0], item[1], targets, references)
        ]
        days = {
            filetime(n).date()
            for k, n, _ in entries
            if k == "dispatch" and len(n.split("_")) == 3
        }
        queue = [
            (k, n, u)
            for k, n, u in entries
            if not (
                k == "dispatch"
                and len(n.split("_")) > 3
                and (filetime(n) - HALF / 6).date() in days
            )
        ]
        queue.sort(key=lambda x: (x[0] not in STACKS, -filetime(x[1]).timestamp()))
        log(
            f"Checking {len(queue)} files, {sum(not (RAW/n).exists() for _,n,_ in queue)} new"
        )
        for i, _ in enumerate(pool.map(retrieve, queue), 1):
            if i % 100 == 0:
                log(f"Verified {i}/{len(queue)}")
    log(f"{len(errors)} source errors. " + " ".join(errors[:2]))
    return errors


def inventory(targets, refs):
    result = []
    for path in sorted(RAW.glob("*.json")):
        row = json.loads(path.read_bytes())
        if in_scope(row["kind"], row["file"], targets, refs):
            if sha(RAW / row["file"]) != row["sha256"]:
                raise ValueError("Digest mismatch " + row["file"])
            result.append(row)
    return result


if __name__ == "__main__":
    sync((*DAYS, HOLD, MON), DAYS)
