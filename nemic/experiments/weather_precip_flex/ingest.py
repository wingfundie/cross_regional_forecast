"""Resumable ingestion of research snapshots, with explicit fixed-offset market time."""
import csv
import hashlib
import io
import json
import time
import zipfile
from collections import Counter
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import requests

from nemic.common import DATA, session
from . import config as c


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, default=str, indent=2, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def retry_seconds(value):
    if not value:
        return 0
    try:
        return float(value)
    except ValueError:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time())


class Client:
    """Serial HTTP with persistent per-attempt accounting across restarts."""
    ledger = c.HOME / "http.jsonl"

    def __init__(self):
        c.CACHE.mkdir(parents=True, exist_ok=True)
        self.http = session()
        self.sources = {}
        self.events = [json.loads(s) for s in self.ledger.read_text().splitlines()] if self.ledger.exists() else []
        audit = json.loads((c.HOME / "phase0_data_audit.json").read_text(encoding="utf8"))
        self.prior = [
            dict(at=datetime.fromisoformat(e["requested"]).timestamp() + e.get("seconds", 0),
                 units=float(e["headers"]["X-RateLimit-Cost"]))
            for e in audit["evidence"] if "X-RateLimit-Cost" in e.get("headers", {})
        ]

    def pace(self, estimate):
        if self.events:
            time.sleep(max(0, self.events[-1]["at"] + 1.25 - time.time()))
        if not estimate:
            return
        for window, limit in [(60, 600), (3600, 5000), (86400, 10000)]:
            now = time.time()
            running = estimate
            for event in sorted(self.prior + self.events, key=lambda row: -row["at"]):
                if event["at"] + window <= now:
                    break
                running += event["units"]
                if running > limit:
                    wait = event["at"] + window - now + 1
                    print(f"Quota {window}s: waiting {wait:.1f}s", flush=True)
                    time.sleep(wait)
                    break

    def fetch(self, url, params, estimate=0):
        request = dict(url=url, params=params)
        cache_key = getattr(self, "cache_namespace", "") + json.dumps(request, sort_keys=True)
        key = hashlib.sha256(cache_key.encode()).hexdigest()
        path = c.CACHE / (key + (".json" if estimate else ".csv"))
        meta = c.CACHE / (key + ".meta.json")
        if meta.exists() and path.exists():
            record = json.loads(meta.read_text(encoding="utf8"))
            if (record["url"] == url and record["params"] == params
                    and digest(path) == record["sha256"]):
                self.sources[key] = record
                return path
        for attempt in range(7):
            self.pace(estimate)
            print(url.split("/")[2], params.get("models", ""), params.get("start_date", ""),
                  f"estimate={estimate:.1f}", flush=True)
            status, headers = 0, {}
            try:
                response = self.http.get(url, params=params, timeout=(25, 420))
                status, headers = response.status_code, response.headers
                response.raise_for_status()
                if estimate:
                    verify_payload(response.json(), params)
                if not response.content or response.content.lstrip().startswith((b"<", b"ERROR")):
                    raise ValueError("Unexpected HTTP payload")
                error = None
            except (requests.RequestException, ValueError) as exc:
                error = exc
            event = dict(key=key, at=time.time(), status=status, attempt=attempt+1,
                         estimate=estimate, units=float(headers.get("X-RateLimit-Cost", estimate)),
                         retry_after=headers.get("Retry-After"), error=str(error) if error else None)
            self.events.append(event)
            with self.ledger.open("a") as log:
                print(json.dumps(event), file=log)
            print(status, "units", event["units"], "total", round(sum(e["units"] for e in self.events), 2), flush=True)
            if error is None:
                tmp = path.with_suffix(".part")
                tmp.write_bytes(response.content)
                tmp.replace(path)
                record = dict(**request, sha256=digest(path), bytes=path.stat().st_size,
                              retrieved_utc=datetime.now(timezone.utc), headers=dict(headers))
                save(meta, record)
                self.sources[key] = record
                return path
            if attempt == 6 or (400 <= status < 500 and status not in (408, 429)):
                if status:
                    print(response.text[:300], flush=True)
                raise error
            wait = max(2 ** (attempt+1), retry_seconds(event["retry_after"]))
            if status == 429:
                msg = response.text.lower()
                wait = max(wait, 86400 if "daily" in msg else 3600 if "hourly" in msg else 65)
            print("Retry", str(error)[:120], wait, flush=True)
            time.sleep(wait)


def verify_payload(payload, params):
    if not isinstance(payload, list) or len(payload) != len(params["latitude"].split(",")):
        raise ValueError("Incomplete multi-location payload")
    grid = hourly(date.fromisoformat(params["start_date"]), date.fromisoformat(params["end_date"])+c.DAY)
    fields = {"time", *params["hourly"].split(",")}
    for i, loc in enumerate(payload):
        if loc.get("location_id", 0) != i or loc.get("utc_offset_seconds") != 0:
            raise ValueError("Location order or timezone mismatch")
        values = loc.get("hourly", {})
        if (set(values) != fields or any(len(v) != len(grid) for v in values.values())
                or not pd.to_datetime(values["time"], utc=True).equals(grid)):
            raise ValueError(f"Unexpected hourly grid or fields for location {i}")


def weather_chunks(client, p):
    start = p.start
    while start <= p.end:
        end = min(p.end, start + (p.days - 1) * c.DAY)
        params = dict(latitude=",".join(str(s.lat) for s in p.sites.values()),
                      longitude=",".join(str(s.lon) for s in p.sites.values()),
                      hourly=",".join(p.fields), timezone="UTC", models=p.model,
                      start_date=str(start), end_date=str(end))
        if p.name == "doorstep":
            params["cell_selection"] = "nearest"
        estimate = len(p.sites) * max(1, len(p.fields)/10) * max(1, ((end-start).days+1)/14)
        path = client.fetch(c.ARCHIVE if p.name == "era5" else c.PREVIOUS, params, estimate)
        yield start, end, path
        start = end + c.DAY


REGIONS = tuple(s.region for s in c.METROS.values())
MARKET_FORMAT = "%Y/%m/%d %H:%M:%S"


def market_time(values):
    return pd.to_datetime(values, format=MARKET_FORMAT).dt.tz_localize(c.AEST)


def times(frame, utc):
    frame["valid_time_utc"] = utc
    local = frame.valid_time_utc.dt.tz_convert(c.AEST)
    frame["valid_time_aest"] = local
    frame["valid_date_aest"] = local.dt.date
    frame["hour_aest"] = local.dt.hour.astype("int8")
    return frame


def members(archive):
    for name in archive.namelist():
        if name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(archive.read(name))) as nested:
                yield from members(nested)
        elif name.lower().endswith(".csv"):
            yield name, archive


def regional_rows(stream, st):
    prefix = b",STPASA,REGIONSOLUTION," if st else b",PREDISPATCH,REGION_SOLUTION,"
    fields = (["REGIONID", "INTERVAL_DATETIME", "RUN_DATETIME", "RUNTYPE",
               "DEMAND10", "DEMAND50", "DEMAND90"] if st else
              ["REGIONID", "DATETIME", "PREDISPATCHSEQNO", "RUNNO", "TOTALDEMAND", "INTERVENTION"])
    header = next(csv.reader([stream.readline().decode()]))
    created = " ".join(header[5:7])
    # Regional records are one contiguous table in each MMS report.
    indices = None
    rows = []
    for line in stream:
        if line.startswith(b"I" + prefix):
            names = line.decode().strip().split(",")
            indices = [names.index(f) for f in fields]
        elif line.startswith(b"D" + prefix):
            tokens = line.split(b",", max(indices)+1)
            values = [tokens[i].strip(b'"\r\n').decode() for i in indices]
            if values[0] in REGIONS and (st or values.pop() == "0"):
                rows.append([created, *values])
        elif indices is not None and line.startswith((b"I,", b"C,")):
            break
    if not rows:
        raise ValueError(f"Missing regional rows for {header}")
    return rows


def extract_zip(path):
    st = path.name.startswith("PUBLIC_STPASA_")
    checksum = digest(path)
    target = c.CACHE / f"regional_v1_{checksum}.parquet"
    if not target.exists():
        rows = []
        with zipfile.ZipFile(path) as archive:
            for name, source in members(archive):
                with source.open(name) as stream:
                    rows.extend([name, *row] for row in regional_rows(stream, st))
        fields = ["RUN_DATETIME", "RUNTYPE", "DEMAND10", "DEMAND50", "DEMAND90"] if st else [
            "PREDISPATCHSEQNO", "RUNNO", "TOTALDEMAND"]
        frame = pd.DataFrame(rows, columns=["source_member", "report_created_aest", "region", "delivery", *fields])
        if frame.empty:
            raise ValueError(path)
        tmp = target.with_suffix(".part")
        frame.to_parquet(tmp, index=False, compression="zstd")
        tmp.replace(target)
    return target, checksum


def forecast_archives(st):
    from concurrent.futures import ProcessPoolExecutor
    kind = "STPASA" if st else "PREDISPATCHIS"
    for folder in (["pec_limits_v1/issued"] if st else ["raw", "pec_limits_v1/issued", "pd_forward/raw"]):
        paths = sorted((DATA / folder).glob(f"PUBLIC_{kind}_*.zip"))
        if not paths:
            continue
        print("Reading", kind, folder, len(paths), flush=True)
        with ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(extract_zip, paths))
        yield folder + "/" + kind, paths, results


def metar_chunks(client):
    yield from metar_range(client, c.START, c.END)


def metar_range(client, first, last):
    for year in range(first.year, last.year+1):
        start = max(first, date(year, 1, 1))
        stop = min(last+c.DAY, date(year+1, 1, 1))
        params = dict(station=list(c.STATIONS), data="tmpc dwpc drct sknt wxcodes skyc1 p01m".split(),
                      year1=start.year, month1=start.month, day1=start.day, year2=stop.year,
                      month2=stop.month, day2=stop.day, tz="Etc/UTC", format="onlycomma",
                      latlon="no", elev="no", missing="M", trace="T", direct="no", report_type=[3, 4])
        yield start, stop, client.fetch(c.IEM, params)


def hourly(start, stop):
    return pd.date_range(start, stop, freq="h", inclusive="left", tz="UTC")


def metar(client, manifest):
    return parse_metar(metar_chunks(client), manifest)


def parse_metar(chunks, manifest):
    frames = []
    manifest["metar_raw"] = {}
    for start, stop, path in chunks:
        raw = pd.read_csv(path, na_values=["M"], comment="#", low_memory=False)
        manifest["metar_raw"][path.stem] = dict(
            rows=len(raw), zero_p01m=int((pd.to_numeric(raw.p01m, errors="coerce") == 0).sum()),
            missing_p01m=int(raw.p01m.isna().sum()))
        raw["obs"] = pd.to_datetime(raw.valid, utc=True)
        raw["hour"] = raw.obs.dt.floor("h")
        grid = hourly(start, stop)
        if not raw.hour.isin(grid).all() or set(raw.station) != set(c.STATIONS):
            raise ValueError(f"Unexpected METAR coverage {path}")
        for station, site in c.STATIONS.items():
            block = raw[raw.station == station].sort_values("obs")
            if block.hour.min().date() != start or block.hour.max().date() != stop-c.DAY:
                raise ValueError(f"Check METAR boundary {station} {start} {stop}")
            cols = {"tmpc": "metar_temp_c", "dwpc": "metar_dewpoint_c",
                    "drct": "metar_wind_dir", "sknt": "metar_wind_kt"}
            numeric = block[list(cols)].apply(pd.to_numeric, errors="coerce").rename(columns=cols)
            numeric["metar_rain_wx"] = block.wxcodes.astype("string").str.contains("RA|DZ|TS", na=False).astype("int8")
            numeric["last_observation_utc"] = block.obs
            grouped = numeric.groupby(block.hour)
            frame = grouped.last().reindex(grid)
            frame["metar_rain_wx"] = grouped.metar_rain_wx.max().reindex(grid).astype("Int8")
            frame["reports"] = grouped.size().reindex(grid, fill_value=0)
            frame["station"], frame["site"] = station, site
            frames.append(times(frame, grid))
    manifest["metar_method"] = (
        "UTC clock hour [h,h+1), last non-null reading per field, any RA/DZ/TS code including "
        "SHRA/TSRA within the hour. Zero means no such code in reports. Absent hours are null. "
        "Airport proxies only. Australian p01m zero/unreported, never used as quantitative mm.")
    panel = pd.concat(frames, ignore_index=True)
    if panel.reports.sum() != sum(v["rows"] for v in manifest["metar_raw"].values()):
        raise ValueError("Unaccounted METAR reports")
    return panel


def climate(client):
    soi_file = client.fetch(c.SOI, {})
    aao_file = client.fetch(c.AAO, {})
    rows = []
    for line in soi_file.read_text().splitlines():
        if len(line) >= 7 and line[:6].isdigit() and line[6] == ",":
            rows.append((line[:6], float(line.split(",")[1])))
    soi = pd.DataFrame(rows, columns=["month", "soi"])
    soi.index = pd.to_datetime(soi.month, format="%Y%m").dt.to_period("M")
    aao = pd.read_csv(aao_file)
    aao.index = pd.to_datetime(aao[["year", "month", "day"]])
    aao = aao.loc["1979":"2026"].sort_index()
    if (aao.index.min() != pd.Timestamp("1979-01-01") or aao.index.max().date() < c.END
            or soi.index.max() < pd.Period("2026-11") or soi.index.has_duplicates
            or not aao.index.equals(pd.date_range(aao.index.min(), aao.index.max()))):
        raise ValueError("Check climate source boundaries or duplicates")
    months = aao.index.to_period("M")
    panel = pd.DataFrame({"aao": aao.aao_index_cdas, "aao_lag1d": aao.aao_index_cdas.shift(),
                          "soi": soi.soi.reindex(months).to_numpy(),
                          "soi_lag1m": soi.soi.reindex(months - 1).to_numpy(),
                          "soi_period": months.astype(str), "aao_period": aao.index.date})
    if panel.loc[months <= soi.index.max(), "soi"].isna().any():
        raise ValueError("Unexpected missing SOI months")
    for field in ("published_utc", "historical_receipt_utc"):
        panel[field] = pd.Series(pd.NaT, index=panel.index, dtype="datetime64[ns, UTC]")
    panel["ex_ante_verified"] = False
    return times(panel, panel.index.tz_localize(c.AEST).tz_convert("UTC")).reset_index(drop=True)


def demand_forecasts(st, manifest):
    frames = []
    audit = json.loads((c.HOME / "phase0_data_audit.json").read_text(encoding="utf8"))
    for key, paths, results in forecast_archives(st):
        frames_for_source = []
        for path, (cache, checksum) in zip(paths, results):
            relative = path.relative_to(DATA).as_posix()
            manifest["local_sha256"][relative] = checksum
            frames_for_source.append(pd.read_parquet(cache).assign(source_archive=relative))
        data = pd.concat(frames_for_source, ignore_index=True)
        # One delivery per region per report. Retain separately created reissues.
        unique = ["source_member", "region", "delivery"]
        duplicates = data.duplicated(unique)
        if duplicates.any():
            comp = data.loc[data.duplicated(unique, keep=False)].drop(columns="source_archive").drop_duplicates()
            if comp.duplicated(unique).any():
                raise ValueError(f"Conflicting duplicate reports in {key}")
            data = data.loc[~duplicates].copy()
        baseline = audit["local"]["archives"][key]
        counts = data.region.value_counts().to_dict()
        manifest["forecast_sources"][key] = dict(archives=len(paths), members=data.source_member.nunique(),
                                                  duplicate_rows=int(duplicates.sum()), rows=counts)
        for region in REGIONS:
            if counts.get(region, 0) < baseline["by_region"][region]["rows"]:
                raise ValueError(f"Below Phase 0 coverage for {key} {region}: {counts}")
        frames.append(data)
    if not frames:
        return None
    data = pd.concat(frames, ignore_index=True)
    data["report_created_aest"] = market_time(data.report_created_aest)
    data["report_created_utc"] = data.report_created_aest.dt.tz_convert("UTC")
    data["historical_receipt_utc"] = pd.Series(pd.NaT, index=data.index, dtype="datetime64[ns, UTC]")
    if st:
        data["run_time_aest"] = market_time(data.pop("RUN_DATETIME"))
        data["run_time_utc"] = data.run_time_aest.dt.tz_convert("UTC")
    for field in (["DEMAND10", "DEMAND50", "DEMAND90"] if st else ["TOTALDEMAND"]):
        data[field] = pd.to_numeric(data[field])
    times(data, market_time(data.pop("delivery")).dt.tz_convert("UTC"))
    data["hours_from_creation"] = (data.valid_time_utc-data.report_created_utc).dt.total_seconds()/3600
    return data


def actual(manifest):
    base = DATA / "tables"
    q4 = DATA / "q4_2026_overnight" / "tables"
    paths = {
        "TOTALDEMAND": sorted((base/"DISPATCHREGIONSUM").glob("*.parquet")) +
            [DATA/"pec_limits_v1"/"dispatch_regionsum.parquet", q4/"dispatch_regionsum.parquet"],
        "RRP": sorted((base/"DISPATCHPRICE").glob("*.parquet")) + [q4/"dispatch_price.parquet"],
    }
    aggregates = []
    for field, sources in paths.items():
        frames = []
        for path in sources:
            manifest["local_sha256"][path.relative_to(DATA).as_posix()] = digest(path)
            df = pd.read_parquet(path, columns=["SETTLEMENTDATE", "REGIONID", "INTERVENTION", field])
            df = df.loc[df.REGIONID.isin(REGIONS) & (pd.to_numeric(df.INTERVENTION) == 0)].copy()
            df["stamp"] = market_time(df.SETTLEMENTDATE)
            df[field] = pd.to_numeric(df[field])
            frames.append(df[["REGIONID", "stamp", field]])
        native = pd.concat(frames, ignore_index=True).rename(columns={"REGIONID": "region"})
        if not native.stamp.dt.floor("5min").equals(native.stamp):
            raise ValueError("Off-grid dispatch observations")
        keys = ["region", "stamp"]
        dup = native.loc[native.duplicated(keys, keep=False)]
        manifest["dispatch"][field] = dict(duplicate_rows=int(native.duplicated(keys).sum()),
            conflicting_slots=int((dup.groupby(keys)[field].nunique() > 1).sum()))
        native = native.drop_duplicates(keys, keep="first")
        agg = native.groupby(["region", native.stamp.dt.ceil("30min")])[field].agg(["mean", "count"])
        agg.loc[agg["count"] != 6, "mean"] = np.nan
        aggregates.append(agg.rename(columns={"mean": field, "count": f"n5_{field}"}))
    data = aggregates[0].join(aggregates[1], how="left").reset_index()
    data["n5_RRP"] = data.n5_RRP.fillna(0).astype("int8")
    return times(data, data.pop("stamp").dt.tz_convert("UTC"))


def weather(client, p, manifest):
    frames = []
    for start, end, path in weather_chunks(client, p):
        grid = hourly(start, end+c.DAY)
        payload = json.loads(path.read_bytes())
        verify_payload(payload, client.sources[path.stem]["params"])
        grids = {}
        for (site, spec), loc in zip(p.sites.items(), payload, strict=True):
            values = loc["hourly"]
            units = manifest["units"].setdefault(p.model, {})
            for field, unit in loc["hourly_units"].items():
                if units.setdefault(field, unit) != unit:
                    raise ValueError(f"Changed units for {field}")
            grids[site] = {k: loc[k] for k in ("latitude", "longitude", "elevation")}
            df = pd.DataFrame({f: values[f] for f in p.fields}, index=grid, dtype="float32")
            df["site"], df["model"], df["request_id"] = site, p.model, path.stem
            df["state"], df["region"], df["role"] = spec.state, spec.region, spec.role
            frames.append(times(df, grid))
        manifest["returned_grids"][path.stem] = grids
    return pd.concat(frames, ignore_index=True)


def ranges(index, interval):
    """Inclusive runs of missing times, with no interpolation across gaps."""
    if index.empty:
        return []
    split = np.flatnonzero(np.diff(index.asi8) != pd.Timedelta(interval).value) + 1
    return [[str(index[a]), str(index[b-1]), int(b-a)]
            for a, b in zip([0, *split], [*split, len(index)])]


def profile(frame):
    counts = frame.count()
    return dict(rows=len(frame), start_utc=str(frame.valid_time_utc.min()),
                end_utc=str(frame.valid_time_utc.max()), start_aest=str(frame.valid_time_aest.min()),
                end_aest=str(frame.valid_time_aest.max()), missing=(len(frame)-counts).to_dict(),
                non_null_pct=(100*counts/len(frame)).round(6).to_dict())


def write_table(manifest, name, data, keys, period=None, expected=None):
    if data is None:
        return
    keys = list(keys)
    sort = keys + ["valid_time_utc"]
    data = data.sort_values(sort, ignore_index=True)
    if data.duplicated(sort).any() or data.valid_time_utc.isna().any():
        raise ValueError(f"Duplicate keys or null times in {name}")
    path = c.OUT / f"{name}.parquet"
    tmp = path.with_suffix(".part")
    data.to_parquet(tmp, compression="zstd", index=False)
    if pq.ParquetFile(tmp).metadata.num_rows != len(data):
        raise ValueError(f"Write verification failed for {name}")
    details = profile(data)
    if "model" in data:
        details["by_model"] = {k: profile(v) for k, v in data.groupby("model")}
        for model, coverage in details["by_model"].items():
            # Separate unrequested columns from observational gaps in the union schema.
            if name == "vintages_core_2024_2026":
                requested = next(p.fields for p in c.PRODUCTS if p.name == "core" and p.model == model)
                coverage["unrequested"] = sorted(set(c.PRODUCTS[0].fields) - set(requested))
    if period:
        groups = data.groupby(keys) if keys else [(("all",), data)]
        details["groups"] = {}
        for ident, block in groups:
            label = "/".join(ident if isinstance(ident, tuple) else [ident])
            idx = pd.DatetimeIndex(block.valid_time_utc)
            grid = expected if expected is not None else pd.date_range(idx.min(), idx.max(), freq=period)
            if expected is not None and not idx.equals(grid):
                raise ValueError(f"Incomplete grid in {name} {label}")
            specs = profile(block)
            specs["absent_intervals_utc"] = ranges(grid.difference(idx), period)
            specs["missing_ranges_utc"] = {
                col: ranges(idx[block[col].isna()], period) for col in block
                if block[col].isna().any() and (not block[col].isna().all() or "model" not in block
                    or any(col in p.fields for p in c.PRODUCTS if p.model == block.model.iloc[0]))
            }
            details["groups"][label] = specs
    elif "source_member" in data:
        details["reports"] = data.source_member.nunique()
        details["regions"] = {k: profile(v) for k, v in data.groupby("region")}
        details["creation_span_aest"] = [str(data.report_created_aest.min()), str(data.report_created_aest.max())]
        if "PREDISPATCHSEQNO" in data:
            filenames = pd.Series(data.source_member.unique())
            slots = pd.to_datetime(filenames.str.extract(r"_(\d{12})_", expand=False),
                                   format="%Y%m%d%H%M").dt.tz_localize(c.AEST)
            freq = "30min"
        else:
            slots = data.run_time_aest
            freq = "1h"
        grid = pd.date_range(slots.min(), slots.max(), freq=freq)
        details["absent_nominal_slots_aest"] = ranges(grid.difference(slots.unique()), freq)
    tmp.replace(path)
    details.update(sha256=digest(path), bytes=path.stat().st_size)
    manifest["outputs"][path.name] = details
    print(path.name, len(data), details["start_utc"], details["end_utc"], flush=True)
    save(c.HOME / "ingest_manifest.json", manifest)


def init_manifest():
    c.OUT.mkdir(parents=True, exist_ok=True)
    return dict(status="in_progress", started_utc=datetime.now(timezone.utc), outputs={},
                local_sha256={}, dispatch={}, forecast_sources={}, returned_grids={}, units={},
                sites={k: v._asdict() for k, v in {**c.CORE, **c.RING}.items()},
                audit_sha256=digest(c.HOME / "phase0_data_audit.json"),
                notes=[
                    "Fixed UTC+10, no DST. Time ranges in gap lists are inclusive [first,last,count].",
                    "Open-Meteo D0 unsuffixed, _previous_dayN fixed day offsets can stitch cycles. "
                    "No verified run identity, issue or historical receipt. Preserve preceding-hour precipitation "
                    "and shortwave accumulation windows. ERA5 is ex-post gridded reanalysis.",
                    "Wide core union. IFS excludes CAPE. ICON has temperature, precipitation and cloud only. "
                    "Unrequested fields are structural nulls. Grid coordinates/elevation keyed by request_id.",
                    "Revised climate snapshots. Source calendar labels mapped to AEST midnight. "
                    "Same-month SOI and same-day AAO are ex post. Lag columns shift by one calendar month/day "
                    "only, with no verified publication or receipt. Exclude from forecast-valid models until verified.",
                    "AEMO interval ending. Phase 0 intervention=0 series. Source priority base, PEC, overnight. "
                    "Only average six distinct readings. Demand dates follow specified local tables. "
                    "RRP from matching local DISPATCHPRICE and overnight dispatch_price.",
                    "AEMO report creation and nominal filename slots do not establish receipt or publication. "
                    "STPASA 10/50/90 are native labels. Nominal run gaps are archive coverage, not proof of outages.",
                ])


def auxiliary(client, manifest):
    write_table(manifest, "climate_indices", climate(client), [], "1D")
    write_table(manifest, "metar_hourly_2021_2026", metar(client, manifest), ["station"], "1h",
                hourly(c.START, c.END+c.DAY))
    write_table(manifest, "nem_actual_demand_30min", actual(manifest), ["region"], "30min")
    for st in (True, False):
        name = "stpasa" if st else "predispatch"
        write_table(manifest, f"nem_{name}_demand", demand_forecasts(st, manifest), ["region", "source_member"])


def weather_tables(client, manifest):
    core = pd.concat([weather(client, p, manifest) for p in c.PRODUCTS if p.name == "core"], ignore_index=True)
    common = hourly(c.COMMON, c.END+c.DAY)
    full = hourly(c.START, c.END+c.DAY)
    keys = ["model", "site"]
    write_table(manifest, "vintages_core_2024_2026", core, keys, "1h", common)
    for p in c.PRODUCTS:
        if p.name == "core":
            continue
        block = weather(client, p, manifest)
        if p.name == "early":
            block = pd.concat([block, core.loc[core.model == c.GFS, block.columns]], ignore_index=True)
            write_table(manifest, "vintages_gfs_temp_2021_2026", block, keys, "1h", full)
        elif p.name == "doorstep":
            write_table(manifest, "vintages_doorstep_2024_2026", block, keys, "1h", common)
        else:
            write_table(manifest, "era5_hourly_2021_2026", block, keys, "1h", full)


def accounting(client, manifest):
    events = [json.loads(s) for s in client.ledger.read_text().splitlines()] if client.ledger.exists() else []
    manifest["requests"] = client.sources
    manifest["http"] = dict(
        scope="Stage 1 cache acquisition, including earlier attempts and resumed downloads",
        total_requests=len(events), status_counts=dict(Counter(e["status"] for e in events)),
        rate_limit_responses=sum(e["status"] == 429 for e in events),
        retries=sum(e["attempt"] > 1 for e in events),
        estimated_units=sum(e["estimate"] for e in events),
        reported_or_estimated_units=sum(e["units"] for e in events),
        ledger_sha256=digest(client.ledger) if client.ledger.exists() else None,
    )


def run():
    client = Client()
    manifest = init_manifest()
    try:
        auxiliary(client, manifest)
        weather_tables(client, manifest)
        for name, details in manifest["outputs"].items():
            path = c.OUT / name
            if digest(path) != details["sha256"] or pq.ParquetFile(path).metadata.num_rows != details["rows"]:
                raise ValueError(f"Output failed final verification: {name}")
        manifest.update(status="complete", finished_utc=datetime.now(timezone.utc))
    except Exception as exc:
        manifest.update(status="failed", error=str(exc))
        raise
    finally:
        accounting(client, manifest)
        save(c.HOME / "ingest_manifest.json", manifest)
    print(manifest["http"])

