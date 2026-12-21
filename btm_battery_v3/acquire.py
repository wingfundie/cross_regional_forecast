"""Bounded one-time acquisition of the BTM v3 historical replay."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

from .jobs import config, event, stage
from .storage import (
    DEFAULT,
    ROOT,
    fetch,
    hash_file,
    listing,
    now,
    read,
    save,
    weather_url,
    key,
)


def pd_url(d):
    return (
        f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{d:%Y}/"
        f"MMSDM_{d:%Y_%m}/MMSDM_Historical_Data_SQLLoader/PREDISP_ALL_DATA/"
        f"PUBLIC_ARCHIVE%23PREDISPATCHPRICE%23ALL%23FILE01%23{d:%Y%m}010000.zip"
    )


def plan(h):
    first = datetime.fromisoformat(h["history_start"])
    end = datetime.fromisoformat(h["last_target"])
    urls = []
    for kind in ("demand_actual", "demand", "pv"):
        # Each weekly file starts on the date in the name, in NEM time.
        weeks = listing(kind, "ARCHIVE")
        for url in weeks:
            date = datetime.strptime(url[-12:-4], "%Y%m%d")
            start = first - timedelta(days=3) if kind == "demand_actual" else first
            if date <= end + timedelta(minutes=30) and date + timedelta(days=7) > start:
                urls.append([kind, url])
    date = first.replace(day=1)
    while date <= end:
        urls.append(["pd", pd_url(date)])
        date = (date + timedelta(days=32)).replace(day=1)
    # One explicit IFS HRES initialization per day. 72 h supports a stale-run check.
    date = (first - timedelta(days=2)).replace(hour=12)
    while date < end - timedelta(hours=10 + h["weather_lag_hours"]):
        urls.append(["weather", weather_url(date, days=3)])
        date += timedelta(days=1)
    return urls


def inventory_v2():
    r = ROOT / "reports/btm_battery"
    v = read(r / "manifest.json")
    if hash_file(ROOT / v["report_file"]) != v["report_sha256"]:
        raise RuntimeError("v2 report differs from its manifest")
    for name, meta in v["evidence_csvs"].items():
        if hash_file(r / "evidence" / name) != meta["sha256"]:
            raise RuntimeError("v2 evidence changed: " + name)
    paths = [r / "manifest.json", *sorted((ROOT / "btm_battery").rglob("*.py"))]
    d = ROOT / "data/btm_battery"
    paths += [
        d / "market" / f"nem_market_{suffix}.parquet"
        for suffix in ("30min", "5min_recent")
    ]
    paths += sorted((d / "fleet").glob("*.parquet"))
    paths += [d / "models/test_m1_rule_30min.parquet"]
    return {p.relative_to(ROOT).as_posix(): hash_file(p) for p in paths}


def freeze(root=DEFAULT):
    root = Path(root)
    path = root / "frozen_v2.json"
    sources = inventory_v2()
    if path.exists():
        if read(path)["inputs"] != sources:
            raise RuntimeError("v2 evidence changed. Establish a new review root.")
    else:
        save(path, dict(received=now(), inputs=sources))
    return read(path)


def acquire(root=DEFAULT):
    root = Path(root)
    with stage(root, "acquire") as result:
        freeze(root)
        h = config()["historical"]
        plan_path = root / "jobs/acquire/sources.json"
        if plan_path.exists() and read(plan_path)["period"] == h:
            todo = read(plan_path)["urls"]
        else:
            todo = plan(h)
            save(plan_path, dict(period=h, urls=todo))
        print("Requested", Counter(k for k, _ in todo), flush=True)

        def download(pair):
            kind, url = pair
            return fetch(root, kind, url)

        done = []
        errors = []
        # Limit cold single-run queries to two workers, separate from the NEMWEB reader.
        with ThreadPoolExecutor(2) as weather, ThreadPoolExecutor(2) as nem:
            futures = {
                (weather if item[0] == "weather" else nem).submit(download, item): item
                for item in todo
            }
            for n, f in enumerate(as_completed(futures), 1):
                product, url = futures[f]
                try:
                    done.append(f.result())
                except Exception as exc:
                    errors.append(dict(product=product, url=url, error=str(exc)))
                    save(root / "jobs/acquire/missing.json", errors)
                    print("Missing", product, url[-88:], str(exc), flush=True)
                if n % 10 == 0 or n == len(todo):
                    values = dict(
                        requested=len(todo),
                        received=len(done),
                        errors=len(errors),
                        downloaded_bytes=sum(x["bytes"] for x in done),
                        remaining=len(todo) - n,
                    )
                    event(root, "acquire", "active", **values)
                    print(n, values, flush=True)
        done.sort(key=lambda r: r["url"])
        result.update(values)
        save(root / "jobs/acquire/missing.json", errors)
        inv = dict(period=h, sources=done, missing=errors)
        save(root / "archive" / (key(inv) + ".json"), inv)
        save(root / "archive/latest.json", inv)
        if errors:
            raise RuntimeError(
                "Archive incomplete. See jobs/acquire/missing.json and resume this command."
            )
        return inv


if __name__ == "__main__":
    acquire()
