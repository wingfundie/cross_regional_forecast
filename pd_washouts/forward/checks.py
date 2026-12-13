"""Small, issue-matched P5 and DUID availability checks for the offline replay."""

import csv
import io
import json
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import feed

CACHE = feed.ROOT / "checks"
CAPACITY = feed.CAPACITY
storage = feed.storage


def stamps(hold, refs):
    if hold:
        for j in range(1, 49):
            yield "P5_Reports", feed.start(hold) + (j - 2) * feed.HALF + feed.HALF / 3
    for day in refs:
        # DUID coverage starts on D+2. Last hourly snapshot prior to D-1.
        yield "STPASA_DUIDAvailability", feed.start(day) - 29 * feed.HOUR


def path_for(product, stamp):
    return CACHE / f"{product}_{stamp:%Y%m%d%H%M}.json"


def acquire(hold=feed.HOLD, refs=feed.DAYS, issues=None):
    todo = []
    for j, (k, t) in enumerate(stamps(hold, refs), 1):
        meta = path_for(k, t)
        if not meta.exists():
            todo.append((k, t))
        elif (
            k == "P5_Reports"
            and issues
            and json.loads(meta.read_bytes())["issue"] > issues.get(j, "")
        ):
            earlier = t - feed.HALF / 6
            if not path_for(k, earlier).exists():
                todo.append((k, earlier))
    if storage() + len(todo) * 2_001_024 > CAPACITY:
        raise ValueError("Insufficient study budget for supplemental inputs")
    listings = {}
    for k in sorted({k for k, t in todo}):
        page = feed.fetch(feed.SITE + "CURRENT/" + k + "/").decode()
        listings[k] = set(re.findall(r"(?i)PUBLIC_[A-Z0-9_]+\.zip", page))

    def get(pair):
        k, t = pair
        names = [s for s in listings[k] if feed.filetime(s) == t]
        if len(names) != 1:
            print("No unique archive", k, t)
            return
        name = names[0]
        url = feed.SITE + "CURRENT/" + k + "/" + name
        raw = feed.fetch(url)
        received = str(feed.now())
        if len(raw) > 2_000_000:
            raise ValueError("Unexpected file size " + name)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            with z.open(z.namelist()[0]) as src:
                issued = feed._header_time(
                    next(csv.reader([src.readline().decode("latin1")]))
                )
            if not issued or z.testzip():
                raise ValueError(name)
        feed.save(CACHE / name, raw)
        feed.save(
            path_for(k, t),
            dict(
                file=name,
                url=url,
                issue=issued,
                receipt=received,
                sha256=feed.sha(CACHE / name),
            ),
        )

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(get, todo))
    print("Study bytes", storage())


def records(path, table):
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as src:
        for row in csv.reader(io.TextIOWrapper(src, encoding="latin1")):
            if row[2:3] != [table]:
                continue
            if row[0] == "I":
                header = row
            if row[0] == "D":
                yield dict(zip(header, row))


def inputs(hold, refs, issues=None):
    p5, availability, sources = {}, {}, []
    for j, (k, t) in enumerate(stamps(hold, refs), 1):
        meta = path_for(k, t)
        if not meta.exists():
            continue
        rec = json.loads(meta.read_bytes())
        if k == "P5_Reports" and issues and rec["issue"] > issues.get(j, ""):
            t -= feed.HALF / 6
            if not path_for(k, t).exists():
                continue
            rec = json.loads(path_for(k, t).read_bytes())
            if rec["issue"] > issues.get(j, ""):
                continue
        path = CACHE / rec["file"]
        if feed.sha(path) != rec["sha256"] or feed.filetime(path.name) != t:
            raise ValueError(f"Archive mismatch {path.name}")
        sources.append(rec)
        if k == "P5_Reports":
            start = feed.start(hold) + (j - 1) * feed.HALF
            ends = [str(start + i * feed.HALF / 6) for i in range(1, 7)]
            prices = {}
            for r in records(path, "REGIONSOLUTION"):
                if r["INTERVENTION"] != "0" or r["RUN_DATETIME"].replace(
                    "/", "-"
                ) != str(t):
                    continue
                key = (r["REGIONID"], r["INTERVAL_DATETIME"].replace("/", "-"))
                if key in prices:
                    raise ValueError(f"Duplicate price {key}")
                prices[key] = float(r["RRP"]) if r["RRP"] else None
            for region in ("QLD1", "NSW1"):
                arr = [prices.get((region, end)) for end in ends]
                if None not in arr:
                    p5[f"{region}/{j}"] = dict(
                        issue=rec["issue"], receipt=rec["receipt"], prices=arr
                    )
        else:
            start = t + 29 * feed.HOUR
            day = str(start.date())
            for r in records(path, "DUIDAVAILABILITY"):
                dt = feed.datetime.fromisoformat(
                    r["INTERVAL_DATETIME"].replace("/", "-")
                )
                if not start < dt <= start + feed.DAY or r["RUN_DATETIME"].replace(
                    "/", "-"
                ) != str(t):
                    continue
                j = int((dt - start) / feed.HALF)
                if dt != start + j * feed.HALF:
                    raise ValueError("Off-grid STPASA interval")
                availability[f"{day}/{j}/{r['DUID']}"] = [
                    float(r[name]) if r[name] else None
                    for name in (
                        "GENERATION_MAX_AVAILABILITY",
                        "GENERATION_PASA_AVAILABILITY",
                    )
                ]
    return p5, availability, sources


def holdout_issues(data):
    if data.get("hold"):
        return {r["k"] + 2: r["issue"] for r in data["days"][data["hold"]]["runs"]}


if __name__ == "__main__":
    import gzip

    folder = Path(
        json.loads(Path("local_exports/pd_forward/latest.json").read_bytes())["folder"]
    )
    data = json.loads(gzip.decompress((folder / "evidence.json.gz").read_bytes()))
    args = (data.get("hold"), data["refs"], holdout_issues(data))
    acquire(*args)
    acquire(*args)
    print("P5 region-periods, STPASA observations, archives", *map(len, inputs(*args)))
