"""Content-addressed, read-only ingestion of native NEMWEB price and unit files."""
from __future__ import annotations

import csv
from datetime import date, datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from . import sources

START, END = date(2026, 12, 5), date(2026, 12, 11)
ROOT = Path("data/pd_washouts")
OUT = Path("reports/pd_washouts/20261205_20261211")
CACHE = ROOT / "checkpoints"
FILES = {p.prefix: k for k, p in sources._PRODUCTS.items() if k != "fcas"}
PRICE_TABLES = {"prices": ("DREGION", ""), "pd": ("PREDISPATCH", "REGION_PRICES"),
                "p5": ("P5MIN", "REGIONSOLUTION")}
KEEP = {"REGIONID","SETTLEMENTDATE","DATETIME","PREDISPATCHSEQNO","RUNNO","INTERVENTION",
        "LASTCHANGED","RRP","APCFLAG","MARKETSUSPENDEDFLAG","DISPATCHINTERVAL",
        "RUN_DATETIME","INTERVAL_DATETIME","_source","_member","_version","_report","_table","_issued"}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    with tmp.open("wb") as f:
        if path.suffix == ".gz":
            with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=3, mtime=0) as g:
                g.write(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())
        else:
            f.write(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False).encode())
    tmp.replace(path)


def read(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def kind_for(name):
    name = canonical(name)
    match = re.fullmatch(r"PUBLIC_([A-Z0-9_]+?)_(202612\d{2})(\d{4})?(?:_\d+)?\.zip", name, re.I)
    if not match or match[1] not in FILES:
        return None
    kind = FILES[match[1]]
    label = match[2] + (match[3] or "")
    if kind == "pd":
        return kind if "202612041230" <= label <= "202612120400" else None
    if kind in ("p5", "dispatch") and match[3]:
        return kind if "202612110005" <= label <= "202612120400" else None
    return kind if "05" <= match[2][-2:] <= "11" else None


def canonical(name):
    return re.sub(r" \(\d+\)(?=\.zip$)", "", name)


def scan(folder):
    files = {}
    seen = {}
    for path in sorted(folder.glob("PUBLIC_*202612*.zip")):
        k = kind_for(path.name)
        if k and path.is_file() and not path.is_symlink():
            n = canonical(path.name)
            if n in seen:
                if sha(seen[n])!=sha(path):
                    raise ValueError(f"Conflicting source copies: {seen[n]}, {path}")
                if path.name!=n:
                    continue
                files.pop(seen[n].name)
            seen[n] = path
            files[path.name] = (k, path)
    return files


def members(z, prefix=""):
    for info in sources._members(z):
        name = prefix + info.filename
        if name.lower().endswith(".zip"):
            if prefix:
                raise ValueError("Too many ZIP levels")
            with ZipFile(io.BytesIO(z.read(info))) as inner:
                yield from members(inner, name + "!")
        elif name.lower().endswith(".csv"):
            yield name, z, info


def extract(path, kind, digest):
    """Only numeric native price tables use this line filter. Bid text always uses csv.reader."""
    dest = CACHE / "prices" / (key(digest, path.name, sha(Path(__file__)), sha(Path(sources.__file__))) + ".json.gz")
    if dest.exists():
        return dest
    report, table = PRICE_TABLES[kind]
    prefix = f",{report},{table},".encode()
    selected = (b"C,", b"I" + prefix, b"D" + prefix)
    result = []
    with ZipFile(path) as z:
        for member, container, info in members(z):
            lines = container.read(info).splitlines()
            filtered = (l.decode("latin1") for l in lines if l.startswith(selected))
            for row in sources._csv_rows(filtered, {table}, path.name, member):
                if row.get("REGIONID") in ("QLD1","NSW1"):
                    result.append({k:v for k,v in row.items() if k in KEEP})
    if not result:
        raise ValueError(f"No usable {kind} rows in {path}")
    dump(dest, result)
    return dest


def inspect_file(path):
    kind = kind_for(path.name)
    digest = sha(path)
    output = extract(path, kind, digest) if kind in PRICE_TABLES else None
    return path.name, digest, output


def inventory(folder, workers=3):
    from concurrent.futures import ProcessPoolExecutor
    files = scan(folder)
    paths = [p for kind,p in files.values()]
    manifest = []
    urls = ROOT / "nemweb_urls.txt"
    published = {s.split("/")[-1]:s for s in urls.read_text(encoding="utf8").splitlines()} if urls.exists() else {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(name, digest, output) in enumerate(pool.map(inspect_file, paths)):
            kind,path = files[name]
            stat = path.stat()
            directory = sources._PRODUCTS[kind].directory
            location = "ARCHIVE" if kind in ("p5","dispatch") and name.count("_")==2 else "CURRENT"
            url = published.get(canonical(name), f"https://nemweb.com.au/Reports/{location}/{directory}/{canonical(name)}")
            row = dict(kind=kind, filename=name, source=url, sha256=digest, bytes=stat.st_size,
                       status="local ZIP", historical_receipt_time=None,
                       local_modified_utc=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat())
            if output:
                rows = read(output)
                stamps = [r["_issued"] for r in rows if r["_issued"]]
                row.update(rows=len(rows), coverage_count=len({r["_member"] for r in rows}),
                           coverage_start=min(stamps,default=None), coverage_end=max(stamps,default=None),
                           extract=output.name, extract_sha256=sha(output))
            manifest.append(row)
            if i%50==0:
                print(i, name,flush=True)
    return manifest


def price_rows(manifest, kind):
    for rec in manifest:
        if rec["kind"]==kind:
            path = CACHE / "prices" / rec["extract"]
            if sha(path)!=rec["extract_sha256"]:
                raise ValueError(f"Damaged price extract {path}")
            yield from read(path)


if __name__=="__main__":
    import sys
    folder = Path(sys.argv[1])
    manifest = inventory(folder)
    dump(ROOT / "inventory.json", manifest)
    print("Inspected",len(manifest),"ZIP files")
