"""Append UTC observations to an audited Stage 1 snapshot, never truncate it."""

from datetime import date, datetime, timezone
import json

import pandas as pd

from . import config as c, events, ingest as i

CORE = "vintages_core_2024_2026"
LONG = "vintages_gfs_temp_2021_2026"
RING = "vintages_doorstep_2024_2026"
ERA = "era5_hourly_2021_2026"
METAR = "metar_hourly_2021_2026"
CLIMATE = "climate_indices"
TABLES = (CORE, LONG, RING, ERA, METAR, CLIMATE)


def window(last, end):
    return (last + c.DAY, end) if last < end else None


def coverage(manifest):
    result = {}
    for name in TABLES:
        path = c.OUT / (name + ".parquet")
        ref = manifest["outputs"][path.name]
        if i.digest(path) != ref["sha256"]:
            raise ValueError(f"Stage 1 hash mismatch for {name}")
        times = pd.read_parquet(path, columns=["valid_time_utc"]).valid_time_utc
        if len(times) != ref["rows"] or times.max() != pd.Timestamp(ref["end_utc"]):
            raise ValueError(f"Stage 1 coverage mismatch for {name}")
        if name != CLIMATE and times.max().hour != 23:
            raise ValueError(f"Partial UTC day in {name}")
        result[name] = (times.max().tz_convert(c.AEST) if name == CLIMATE else times.max()).date()
    return result


def climate_update(client, old, end):
    # These endpoints publish complete, mutable series only. Keep each snapshot's hash.
    soi_path = client.fetch(c.SOI, {})
    aao_path = client.fetch(c.AAO, {})
    soi = {}
    for line in soi_path.read_text().splitlines():
        if len(line) >= 7 and line[:6].isdigit() and line[6] == ",":
            key = pd.Period(line[:6], freq="M")
            if key in soi:
                raise ValueError("Duplicate SOI month")
            soi[key] = float(line.split(",")[1])
    raw = pd.read_csv(aao_path)
    aao = pd.Series(raw.aao_index_cdas.to_numpy(), index=pd.to_datetime(raw[["year", "month", "day"]]))
    if not soi or aao.index.has_duplicates:
        raise ValueError("Unexpected climate series")
    last = old.aao_period.max()
    idx = pd.date_range(pd.Timestamp(last) + c.DAY, min(pd.Timestamp(end), aao.last_valid_index()))
    if aao.reindex(idx).isna().any():
        raise ValueError("AAO gap")
    months = idx.to_period("M")
    new = pd.DataFrame(
        dict(
            aao=aao.reindex(idx),
            soi=months.map(soi),
            soi_lag1m=(months - 1).map(soi),
            soi_period=months.astype(str),
            aao_period=idx.date,
            ex_ante_verified=False,
        )
    )
    for field in ("published_utc", "historical_receipt_utc"):
        new[field] = pd.Series(pd.NaT, index=idx, dtype="datetime64[ns, UTC]")
    new = i.times(new, idx.tz_localize(c.AEST).tz_convert("UTC"))
    out = pd.concat([old, new], ignore_index=True)
    out["aao_lag1d"] = out.aao.shift()
    # Complete previously unpublished months without revising observed history.
    month = pd.PeriodIndex(out.soi_period, freq="M")
    for col, offset in (("soi", 0), ("soi_lag1m", 1)):
        out[col] = out[col].fillna(pd.Series((month - offset).map(soi)))
    return out


def era_complete(block, first):
    counts = block.groupby(block.valid_time_utc.dt.date)[list(c.ERA)].count()
    stop = first
    while stop in counts.index and counts.loc[stop].eq(24 * len(c.CORE)).all():
        stop += c.DAY
    return block[block.valid_time_utc < pd.Timestamp(stop, tz="UTC")]


def local_growth(manifest):
    known = manifest["local_sha256"]
    patterns = {
        "actual": [
            "tables/DISPATCHREGIONSUM/*.parquet",
            "tables/DISPATCHPRICE/*.parquet",
            "pec_limits_v1/dispatch_regionsum.parquet",
            "q4_2026_overnight/tables/dispatch_regionsum.parquet",
            "q4_2026_overnight/tables/dispatch_price.parquet",
        ],
        "stpasa": ["pec_limits_v1/issued/PUBLIC_STPASA_*.zip"],
        "predispatch": [
            folder + "/PUBLIC_PREDISPATCHIS_*.zip"
            for folder in ("raw", "pec_limits_v1/issued", "pd_forward/raw")
        ],
    }
    for kind, globs in patterns.items():
        for pattern in globs:
            for path in i.DATA.glob(pattern):
                key = path.relative_to(i.DATA).as_posix()
                if key not in known or (kind == "actual" and known[key] != i.digest(path)):
                    yield kind
                    break
            else:
                continue
            break


def panel_end(dates):
    climate = pd.read_parquet(c.OUT / (CLIMATE + ".parquet"))
    limit = min(dates.values())
    unavailable = climate.loc[
        (climate.valid_date_aest >= c.START) & climate[["soi_lag1m", "aao_lag1d"]].isna().any(axis=1)
    ]
    if len(unavailable):
        limit = min(limit, unavailable.valid_date_aest.min() - c.DAY)
    return limit


def run(end_date: date | None = None, rebuild_panels: bool = True, *, force_panels=False):
    start = datetime.now(timezone.utc)
    end = end_date or start.date() - 6 * c.DAY
    if end >= start.date():
        raise ValueError("Historical end date must be a finished UTC day")
    path = c.HOME / "ingest_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf8"))
    if manifest["status"] != "complete":
        raise ValueError("Complete Stage 1 ingestion first")
    before = coverage(manifest)
    after = before.copy()
    client = i.Client()
    client.sources.update(manifest["requests"])
    initial = len(client.events)
    changes = {}
    log = dict(
        started_utc=start,
        requested_end_utc=end,
        previous_max_date=before,
        new_max_date=after,
        tables=changes,
        panels_rebuilt=False,
        status="running",
    )

    def read(name):
        return pd.read_parquet(c.OUT / (name + ".parquet"))

    def write(name, data, keys, interval="1h"):
        old = manifest["outputs"][name + ".parquet"]
        if len(data) < old["rows"]:
            raise ValueError(f"Refresh would truncate {name}")
        previous = pd.Timestamp(old["end_utc"])
        current = data.valid_time_utc.max()
        if current < previous:
            raise ValueError(f"Refresh would regress {name}")
        if name == CLIMATE:
            previous, current = previous.tz_convert(c.AEST), current.tz_convert(c.AEST)
        changes[name] = dict(
            previous_max_date=previous.date(),
            new_max_date=current.date(),
            rows_added=len(data) - old["rows"],
            previous_sha256=old["sha256"],
        )
        if name in TABLES:
            after[name] = current.date()
        i.accounting(client, manifest)
        i.write_table(manifest, name, data, keys, interval)
        changes[name]["sha256"] = manifest["outputs"][name + ".parquet"]["sha256"]

    try:
        for group, name in (("core", CORE), ("doorstep", RING), ("era5", ERA)):
            span = window(before[name], end)
            if not span:
                continue
            # A lagged ERA response is retryable on the next UTC date, even for a fixed end.
            client.cache_namespace = str(start.date()) if name == ERA else ""
            new = pd.concat(
                [
                    i.weather(client, p._replace(start=span[0], end=end), manifest)
                    for p in c.PRODUCTS
                    if p.name == group
                ],
                ignore_index=True,
            )
            if name == ERA:
                new = era_complete(new, span[0])
            if len(new):
                write(name, pd.concat([read(name), new], ignore_index=True), ["model", "site"])
        if before[LONG] < after[CORE]:
            old, core = read(LONG), read(CORE)
            new = core.loc[
                core.model.eq(c.GFS) & (core.valid_time_utc > old.valid_time_utc.max()), old.columns
            ]
            write(LONG, pd.concat([old, new], ignore_index=True), ["model", "site"])
        client.cache_namespace = ""
        if span := window(before[METAR], end):
            metadata = {}
            new = i.parse_metar(i.metar_range(client, *span), metadata)
            manifest["metar_raw"].update(metadata["metar_raw"])
            write(METAR, pd.concat([read(METAR), new], ignore_index=True), ["station"])
        if before[CLIMATE] < end or panel_end(after) < min(after.values()):
            client.cache_namespace = str(start.date())
            old = read(CLIMATE)
            data = climate_update(client, old, end)
            if (
                len(data) > len(old)
                or data.soi.count() > old.soi.count()
                or data.soi_lag1m.count() > old.soi_lag1m.count()
            ):
                write(CLIMATE, data, [], "1D")
        for kind in local_growth(manifest):
            if kind == "actual":
                write("nem_actual_demand_30min", i.actual(manifest), ["region"], "30min")
            else:
                write(
                    f"nem_{kind}_demand",
                    i.demand_forecasts(kind == "stpasa", manifest),
                    ["region", "source_member"],
                    None,
                )
        limit = panel_end(after)
        log.update(
            panel_end_aest=limit, no_op=not changes and len(client.events) == initial and not force_panels
        )
        if changes or len(client.events) != initial:
            manifest.update(refreshed_utc=datetime.now(timezone.utc), panel_end_aest=limit)
            i.accounting(client, manifest)
            i.save(path, manifest)
        report = events.RESULTS / "phase1_events_and_trends.json"
        stale = not report.exists() or json.loads(report.read_text())["panels"][
            "daily_event_panel_2024_2026"
        ]["last"] != str(limit)
        if force_panels or (rebuild_panels and (changes or stale)):
            # Keep the original historical campaign's default cutoff isolated.
            previous, methods = events.END, events.METHODS
            try:
                events.END = limit
                month = (pd.Period(limit, freq="M") - 1).strftime("%b %Y")
                events.METHODS = {
                    key: value.replace("Dec 15 2026", limit.strftime("%b %d %Y")).replace(
                        "Apr 2021-Nov 2026", "Apr 2021-" + month
                    )
                    if isinstance(value, str)
                    else value
                    for key, value in methods.items()
                }
                events.run()
            finally:
                events.END, events.METHODS = previous, methods
            log.update(panels_rebuilt=True, no_op=False)
        log["status"] = "complete"
    except Exception as exc:
        log.update(status="failed", error=str(exc))
        raise
    finally:
        for name in TABLES:
            changes.setdefault(
                name, dict(previous_max_date=before[name], new_max_date=after[name], rows_added=0)
            )
        log.update(
            finished_utc=datetime.now(timezone.utc),
            http_calls=len(client.events) - initial,
            http_attempts=client.events[initial:],
            rows_added=sum(v["rows_added"] for v in changes.values()),
        )
        i.save(c.HOME / "refresh_manifest.json", log)
    print(
        "Refresh",
        log["status"],
        "no-op",
        log["no_op"],
        "rows added",
        log["rows_added"],
        "HTTP calls",
        log["http_calls"],
        "panel cutoff",
        limit,
    )
    return log
