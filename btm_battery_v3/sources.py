"""Read the original NEMWEB products and Open-Meteo single-run temperature.

No extraction to filesystem. Retain the raw, compressed delivery artifact as
well as the content hash of the child bulletin inside each weekly archive.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
import csv
import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .storage import REGIONS, SITES, digest
from .vintages import Book, STEP

REG_IDX = {r: i for i, r in enumerate(REGIONS)}
_KEEP = 52  # 24 h plus allowance for release lag
_HALF = timedelta(minutes=30)


@lru_cache(maxsize=16384)
def stamp(s):
    return datetime.fromisoformat(str(s).strip('"').replace("/", "-"))


def checked_bytes(root, meta):
    path = Path(root) / meta["raw"]
    if path.resolve() != (Path(root) / "raw" / "objects" / meta["sha256"]).resolve():
        raise ValueError("Unrecognised content path")
    blob = path.read_bytes()
    if len(blob) != meta["bytes"] or digest(blob) != meta["sha256"]:
        raise ValueError("Bad source hash " + meta["url"])
    return blob


def bulletins(source):
    with ZipFile(io.BytesIO(source)) as z:
        for member in z.infolist():
            if member.is_dir():
                continue
            if member.file_size > 160_000_000:
                raise ValueError("Unexpectedly large archive member")
            blob = z.read(member)
            if member.filename.lower().endswith(".zip"):
                with ZipFile(io.BytesIO(blob)) as inner:
                    items = inner.infolist()
                    if len(items) != 1 or items[0].file_size > 30_000_000:
                        raise ValueError("Unexpected nested bulletin")
                    yield member.filename, digest(blob), inner.read(items[0])
            elif member.filename.lower().endswith(".csv"):
                yield member.filename, digest(blob), blob
            else:
                raise ValueError("Unexpected non-CSV archive payload")


def header(line):
    fields = next(csv.reader([line.decode("latin1")]))
    if fields[0] != "C" or fields[3] != "AEMO":
        raise ValueError("Invalid AEMO header")
    raw = " ".join(fields[5:7])
    return raw, stamp(raw), fields[7]


def provenance(meta, member, child_hash, run, raw, issue, version, first, proxy, basis):
    return dict(
        product=meta["product"],
        source=meta["url"],
        member=member,
        sha256=meta["sha256"],
        member_hash=child_hash,
        run_id=str(run),
        raw_issue=str(raw),
        issued=issue,
        receipt=stamp(meta["receipt_time"]),
        version=str(version),
        first_end=first,
        proxy_ready=proxy,
        issue_basis=basis,
    )


def forecast_csv(blob, member, child_hash, meta, buffer):
    """Numeric AEMO rooftop / demand fields. Reject mixed internal versions."""
    lines = blob.decode("latin1").splitlines()
    raw, issue, run = header(lines[0].encode("latin1"))
    head = lines[1].split(",")
    pv = meta["product"] == "pv"
    if head[:3] != ["I", "ROOFTOP" if pv else "OPERATIONAL_DEMAND", "FORECAST"]:
        raise ValueError("Incorrect data section in " + member)
    r = head.index("REGIONID")
    v = head.index("VERSION_DATETIME" if pv else "LOAD_DATE")
    t = head.index("INTERVAL_DATETIME")
    x = head.index("POWERPOE50" if pv else "OPERATIONAL_DEMAND_POE50")
    # Explicit delivery offsets, never file order. Some late evening bulletins
    # legitimately start at the following midnight plus thirty minutes.
    first = (
        issue.replace(minute=issue.minute // 30 * 30, second=0, microsecond=0) + _HALF
    )
    values = np.full((_KEEP, 5), np.nan)
    versions = set()
    seen = set()
    last = (first + _KEEP * _HALF).strftime("%Y/%m/%d %H:%M:%S")
    for line in lines[2:]:
        if not line.startswith("D,"):
            continue
        fields = line.split(",", x + 1)
        when = fields[t].strip('"')
        if when >= last:
            continue
        region = fields[r].strip('"')
        if region not in REG_IDX:
            continue
        dt = stamp(when)
        offset, rem = divmod(dt - first, _HALF)
        if rem:
            raise ValueError("Off-grid AEMO data " + member)
        if offset < 0 or offset >= _KEEP:
            continue
        versions.add(fields[v].strip('"'))
        cell = (offset, REG_IDX[region])
        if cell in seen:
            raise ValueError("Duplicate AEMO value in " + member)
        seen.add(cell)
        values[cell] = float(fields[x].strip('"') or "nan")
    if len(versions) != 1:
        # Quarantine this issue alone. It must never be spliced into a complete
        # run, and one corrupt bulletin must not erase the rest of its week.
        record = provenance(
            meta,
            member,
            child_hash,
            run,
            raw,
            issue,
            "rejected:" + ",".join(sorted(versions)),
            first,
            issue + buffer,
            "mixed or absent version",
        )
        return record, np.full_like(values, np.nan)
    version = next(iter(versions))
    actual_issue = max(issue, stamp(version))
    return (
        provenance(
            meta,
            member,
            child_hash,
            run,
            raw,
            actual_issue,
            version,
            first,
            actual_issue + buffer,
            "AEMO header",
        ),
        values,
    )


def pd_runs(blob, member, child_hash, meta, buffer):
    monthly = "PREDISP_ALL_DATA" in meta["url"]
    first_line = blob.split(b"\n", 1)[0]
    raw, published, number = header(first_line)
    cols = [
        "PREDISPATCHSEQNO",
        "RUNNO",
        "REGIONID",
        "INTERVENTION",
        "PERIODID",
        "DATETIME",
        "RRP",
        "LASTCHANGED",
    ]
    if monthly:
        d = pd.read_csv(
            io.BytesIO(blob), skiprows=1, usecols=cols, dtype=str, encoding="latin1"
        )
    else:
        lines = blob.splitlines()
        section = b"".join(
            row + b"\n"
            for row in lines
            if row.startswith(
                (b"I,PREDISPATCH,REGION_PRICES,", b"D,PREDISPATCH,REGION_PRICES,")
            )
        )
        d = pd.read_csv(io.BytesIO(section), usecols=cols, dtype=str, encoding="latin1")
    d = d.loc[d.INTERVENTION.eq("0") & d.REGIONID.isin(REGIONS)].copy()
    d["step"] = pd.to_numeric(d.PERIODID, errors="raise").astype(int) - 1
    d = d[d.step.between(0, _KEEP - 1)]
    if d.empty:
        raise ValueError("No price rows in " + member)
    seq = d.PREDISPATCHSEQNO
    if (
        not seq.str.fullmatch(r"\d{10}").all()
        or not seq.str[-2:].astype(int).between(1, 48).all()
    ):
        raise ValueError("Invalid pre-dispatch identifier")
    d["nominal"] = pd.to_datetime(seq.str[:8], format="%Y%m%d") + pd.to_timedelta(
        (seq.str[-2:].astype(int) + 7) * 30, unit="min"
    )
    d["when"] = pd.to_datetime(d.DATETIME, format="%Y/%m/%d %H:%M:%S")
    if not d.when.eq(d.nominal + pd.to_timedelta((d.step + 1) * 30, unit="min")).all():
        raise ValueError("PD sequence, period and delivery disagree in " + member)
    d["last"] = pd.to_datetime(d.LASTCHANGED, format="%Y/%m/%d %H:%M:%S")
    if d["last"].isna().any():
        raise ValueError("Missing PD modification time")
    d["key"] = d.PREDISPATCHSEQNO + "-" + d.RUNNO
    d["idx"] = d.REGIONID.map(REG_IDX)
    if d.duplicated(["key", "step", "idx"]).any():
        raise ValueError("Duplicate price row " + member)
    g = d.groupby("key", sort=True).agg(
        nominal=("nominal", "first"), changed=("last", "max")
    )
    if not monthly and len(g) != 1:
        raise ValueError("Mixed PD versions")
    values = np.full((len(g), _KEEP, 5), np.nan)
    values[g.index.get_indexer(d.key), d.step.to_numpy(), d.idx.to_numpy()] = (
        d.RRP.astype(float)
    )
    for i, (run, r) in enumerate(g.iterrows()):
        # For archive rows LASTCHANGED is a *proxy*. The monthly ZIP was
        # published much later. The measured mode always enforces true receipt.
        effective = max(r.nominal, r.changed) if monthly else max(published, r.changed)
        source = provenance(
            meta,
            member,
            child_hash,
            run,
            str(r.changed) if monthly else raw,
            effective,
            run,
            r.nominal + STEP,
            effective + buffer,
            "LASTCHANGED proxy" if monthly else "AEMO header",
        )
        source["archive_created"] = raw
        source["nominal_issue"] = r.nominal
        yield source, values[i]


def weather(blob, meta, weather_lag):
    args = parse_qs(urlparse(meta["url"]).query)
    if (
        args.get("models") != ["ecmwf_ifs"]
        or args.get("timezone") != ["UTC"]
        or len(args.get("run", [])) != 1
    ):
        raise ValueError("Require a single explicit IFS initialization")
    run = args["run"][0]
    init = stamp(run)
    w = json.loads(blob)
    if len(w) != len(REGIONS):
        raise ValueError("Incomplete weather cohort")
    temperatures = []
    for row, (lat, lon) in zip(w, SITES):
        if (
            abs(row["latitude"] - lat) > 0.5
            or abs(row["longitude"] - lon) > 0.5
            or row["utc_offset_seconds"] != 0
            or row["hourly_units"]["temperature_2m"] != "°C"
        ):
            raise ValueError("Weather region order, units or timescale mismatch")
        hourly = row["hourly"]
        t = pd.DatetimeIndex(hourly["time"])
        if not t.equals(pd.date_range(init, periods=len(t), freq="h")):
            raise ValueError("Weather timeline differs from requested initialization")
        y = np.asarray(hourly["temperature_2m"], dtype=float)
        if len(t) != len(y) or len(t) < 2:
            raise ValueError("Incomplete weather hours")
        out = np.empty(2 * len(y) - 1)
        out[::2] = y
        out[1::2] = 0.5 * (y[:-1] + y[1:])
        temperatures.append(out)
    when = init + timedelta(hours=10)
    return provenance(
        meta,
        "IFS HRES",
        meta["sha256"],
        run + "Z",
        run + "Z",
        when,
        "ecmwf_ifs",
        when,
        when + weather_lag,
        "ECMWF initialisation",
    ), np.column_stack(temperatures)


def parse_book(root, meta, h):
    blob = checked_bytes(root, meta)
    kind = meta["product"]
    margin = timedelta(minutes=h["issue_buffer_minutes"])
    if kind == "weather":
        runs = [weather(blob, meta, timedelta(hours=h["weather_lag_hours"]))]
    else:
        runs = []
        for member, child_hash, data in bulletins(blob):
            if kind == "pd":
                runs.extend(pd_runs(data, member, child_hash, meta, margin))
            elif kind in ("pv", "demand"):
                runs.append(forecast_csv(data, member, child_hash, meta, margin))
            else:
                raise ValueError("Unknown forecast product " + kind)
    if not runs:
        raise ValueError(f"Empty archive {meta['url']}")
    return Book(
        kind, pd.DataFrame([r[0] for r in runs]), np.stack([r[1] for r in runs])
    )


def actuals(root, meta):
    """Return delivery rows with true source provenance, across all five regions."""
    kind = meta["product"]
    sections = {
        "demand_actual": (
            "OPERATIONAL_DEMAND",
            "ACTUAL",
            "INTERVAL_DATETIME",
            "OPERATIONAL_DEMAND",
        ),
        "od_day": (
            "OPERATIONAL_DEMAND",
            "ACTUAL",
            "INTERVAL_DATETIME",
            "OPERATIONAL_DEMAND",
        ),
        "pv_actual": ("ROOFTOP", "ACTUAL", "INTERVAL_DATETIME", "POWER"),
        "rrp_actual": ("DREGION", "", "SETTLEMENTDATE", "RRP"),
        "dispatch": ("DISPATCH", "PRICE", "SETTLEMENTDATE", "RRP"),
    }
    category, label, t_name, x_name = sections[kind]
    rows = []
    for member, child_hash, blob in bulletins(checked_bytes(root, meta)):
        stream = csv.reader(io.StringIO(blob.decode("latin1")))
        c = next(stream)
        raw_issue = " ".join(c[5:7])
        if c[0] != "C" or c[3] != "AEMO":
            raise ValueError("Bad observation header")
        issued = stamp(raw_issue)
        seen = {}
        for row in stream:
            if row[1:3] != [category, label]:
                continue
            if row[0] == "I":
                t = row.index(t_name, 4)
                r = row.index("REGIONID", 4)
                x = row.index(x_name, 4)
                j = row.index("INTERVENTION", 4) if "INTERVENTION" in row else None
            elif row[0] == "D" and row[r] in REG_IDX and (j is None or row[j] == "0"):
                if row[x] == "":
                    continue
                at = stamp(row[t])
                vals = seen.setdefault(at, [np.nan] * len(REGIONS))
                k = REG_IDX[row[r]]
                value = float(row[x])
                if np.isfinite(vals[k]) and vals[k] != value:
                    raise ValueError("Conflicting observations: " + member)
                vals[k] = value
        for when, vals in seen.items():
            if when.second or when.minute % (
                5 if kind in ("rrp_actual", "dispatch") else 30
            ):
                raise ValueError("Off-grid observation")
            rows.append(
                [
                    when,
                    issued,
                    stamp(meta["receipt_time"]),
                    raw_issue,
                    c[7],
                    kind,
                    meta["url"],
                    meta["sha256"],
                    child_hash,
                    member,
                    *vals,
                ]
            )
    if not rows:
        raise ValueError("No observations in " + meta["url"])
    return pd.DataFrame(
        rows,
        columns=[
            "time",
            "issued",
            "receipt",
            "raw_issue",
            "run_id",
            "product",
            "source",
            "sha256",
            "member_hash",
            "member",
            *REGIONS,
        ],
    )
