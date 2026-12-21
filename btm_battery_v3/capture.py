"""One finite capture. Nothing is scheduled or published by this module."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
import re
from .acquire import freeze
from .fleet import release_frames, stock_receipt
from .jobs import stage, event
from .storage import (
    DEFAULT,
    capture_raw,
    fetch,
    listing,
    now,
    weather_url,
    save,
    read,
    key,
)

CER = "https://cer.gov.au/document/sgu-"
CER_KINDS = ("battery-capacity", "battery-installations", "solar-capacity")


def stamp(url):
    raw = re.search(r"_(20\d{6}(?:\d{4}(?:\d{2})?)?)(?:_|\.)", url.split("/")[-1])[1]
    return datetime.strptime(
        raw, {8: "%Y%m%d", 12: "%Y%m%d%H%M", 14: "%Y%m%d%H%M%S"}[len(raw)]
    )


def forecast_day(t):
    """Latest daily IFS run considered available at 08:00 fixed NEM time."""
    return (t - timedelta(hours=8)).replace(
        hour=12, minute=0, second=0, microsecond=0
    ) - timedelta(days=1)


def fresh_stock(root, refresh=False):
    path = root / "stock" / "sources.json"
    latest = read(path) if path.exists() else {}
    if latest and read(path.with_name(key(latest) + ".json")) != latest:
        raise ValueError("Unverified previous CER release")
    if (
        not refresh
        and latest
        and (now() - datetime.fromisoformat(latest["received"])).days < 1
    ):
        return latest
    rows = {
        k: fetch(
            root,
            "cer",
            CER + k + "-2011-to-present-and-totals",
            refresh=refresh or bool(latest),
        )
        for k in CER_KINDS
    }
    snap = dict(sources=rows, received=max(x["receipt_time"] for x in rows.values()))
    month = release_frames(root, snap)["pv_month"]
    if latest:
        previous_month = release_frames(root, latest)["pv_month"]
        if month < previous_month or stock_receipt(snap) < stock_receipt(latest):
            raise ValueError("CER publication moved backwards")
        if month > previous_month:
            snap["previous_release"] = key(latest)
        elif "previous_release" in latest:
            # A refresh of the same installation month cannot become its
            # own age-zero comparison, even if the published counts changed.
            snap["previous_release"] = latest["previous_release"]
    save(root / "stock" / (key(snap) + ".json"), snap)
    save(path, snap)
    return snap


def history_plan(start, cutoff):
    """Only the measurements necessary to infer the battery state before launch."""
    # The last complete published trading day covers intervals up to 04:00.
    today = (cutoff - timedelta(hours=4)).replace(
        hour=4, minute=0, second=0, microsecond=0
    )
    plan = []
    daily_end = start
    observed_end = start
    for product in ("rrp_actual", "od_day", "pv_actual", "dispatch", "demand_actual"):
        urls = listing(product)
        for url in urls:
            t = stamp(url)
            if product in ("rrp_actual", "od_day"):
                if start <= t + timedelta(hours=4) < today:
                    plan.append((product, url))
                    if product == "rrp_actual":
                        daily_end = max(daily_end, t + timedelta(hours=28))
                    else:
                        observed_end = max(observed_end, t + timedelta(hours=28))
            elif product == "dispatch":
                if daily_end < t <= cutoff:
                    plan.append((product, url))
            elif product == "demand_actual":
                if observed_end < t <= cutoff:
                    plan.append((product, url))
            elif start < t - timedelta(minutes=30) <= cutoff:
                plan.append((product, url))
    run = forecast_day(start)
    while run <= forecast_day(cutoff):
        plan.append(("weather", weather_url(run, days=3)))
        run += timedelta(days=1)
    return plan


def capture(root=DEFAULT, *, refresh_stock=False):
    """Save all bytes, stock and a snapshot of exactly which data had arrived."""
    root = Path(root)
    with stage(root, "capture") as result:
        identity = freeze(root)
        stock = fresh_stock(root, refresh_stock)
        dates = root / "live" / "anchor.json"
        if not dates.exists():
            # Include the complete previous-week comparator even for a
            # capture between midnight and the 04:00 trading-day change.
            anchor = (now() - timedelta(days=7, hours=4)).replace(
                hour=4, minute=0, second=0, microsecond=0
            )
            save(dates, {"start": anchor})
        start = datetime.fromisoformat(read(dates)["start"])
        existing = root / "live" / "history.json"
        history = read(existing) if existing.exists() else {}
        # Reuse cached observations for earlier trading days when listings roll.
        # During a long first capture top up the last half hour before publication.
        for attempt in range(2):
            t = now()
            cutoff = t.replace(minute=t.minute // 30 * 30, second=0, microsecond=0)
            wanted = history_plan(start, cutoff)
            new = [(kind, url) for kind, url in wanted if url not in history]
            if not new:
                break
            with ThreadPoolExecutor(3) as pool:
                futures = [pool.submit(fetch, root, k, u) for k, u in new]
                for i, fut in enumerate(as_completed(futures), 1):
                    meta = fut.result()
                    history[meta["url"]] = meta
                    if i % 50 == 0:
                        save(existing, history)
                        event(root, "capture", "active", received=i, requested=len(new))
                        print(i, "of", len(new), "recent inputs", flush=True)
            save(existing, history)
            if now() - t < timedelta(minutes=2):
                break
        latest = read(capture_raw(root))
        # A complete older bulletin may be usable if the new one is partial.
        # Keep the actual receipts of the few recent cached issues. The
        # selector still checks age, horizon and every region independently.
        previous = sorted(
            (root / "live/snapshots").glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )[:6]
        latest["fallbacks"] = []
        seen = {m["sha256"] for m in latest["sources"].values()}
        for past in previous:
            record = read(past)
            if key(record) != past.stem:
                raise ValueError("Corrupt prior snapshot")
            for kind in ("pd", "demand", "pv", "weather"):
                meta = record["sources"][kind]
                if meta["sha256"] not in seen:
                    latest["fallbacks"].append(meta)
                    seen.add(meta["sha256"])
        latest["stock"] = stock
        latest["frozen_v2"] = identity
        latest["anchor"] = start
        latest["history"] = sorted(history.values(), key=lambda v: v["url"])
        latest["ready_time"] = now().isoformat(" ")
        path = root / "live" / "snapshots" / (key(latest) + ".json")
        save(path, latest)
        result.update(snapshot=path.name, ready_time=latest["ready_time"])
        return path


if __name__ == "__main__":
    print(capture())
