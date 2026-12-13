"""Publish reproducible local snapshots. File changes are visible only after completion."""

import base64
import gzip
import json
from pathlib import Path
import subprocess

from plotly.offline import get_plotlyjs
from .. import bids, prices, sources
from . import feed, history, market
from .cap import quarter
from .feed import DAYS, HOLD, MON, inventory, key, now, pack, save, sha, sync, start

HERE = Path(__file__).parent
OUT = Path("local_exports/pd_forward")
LATEST = OUT / "latest.json"


def code_hashes():
    paths = [
        *HERE.glob("*.py"),
        *HERE.glob("*.js"),
        *HERE.glob("*.css"),
        *HERE.glob("*.html"),
        *(Path(m.__file__) for m in (bids, sources, prices)),
        history.UNIT_MAP,
    ]
    return {str(p.resolve().relative_to(Path.cwd())): sha(p) for p in paths}


def prepare(target, refs, offline, log):
    refs = sorted(refs)
    if len(set(refs)) != 3 or any(start(x) >= start(target) for x in refs):
        raise ValueError(
            "Pick three different historical trading dates before the target."
        )
    if start(target) > start(feed.tomorrow()):
        raise ValueError("Choose a published NEM trading day.")
    hold = HOLD if tuple(refs) == DAYS and target > HOLD else None
    # Continue collecting the original Monday's actuals after the target rolls.
    follow = [MON] if tuple(refs) == DAYS and target > MON else []
    today = str(start(feed.tomorrow()).date() - feed.DAY)
    if (
        target == feed.tomorrow()
        and max(refs) < today
        and today not in [*follow, hold]
        and target > MON
    ):
        follow.append(today)
    targets = [*refs, *([hold] if hold else []), *follow, target]
    errors = [] if offline else sync(targets, refs, log)
    records = inventory(targets, refs)
    profiles = {d: history.history(d, records, log) for d in refs}
    days, conflicts = market.market(targets, records, log)
    if not days[target]["runs"] and today in follow and start(target) > now():
        days.pop(target)
        target = today
    for day, obj in days.items():
        if not obj["runs"]:
            raise ValueError(
                f"No complete paired price and flow run for {day}. Check publication or the cached date range."
            )
    return dict(
        target=target,
        refs=refs,
        hold=hold,
        history=profiles,
        days=days,
        limits=[-1000, 23200],
        ids=market.IDS,
        errors=errors,
        conflicts=conflicts,
        sources=records,
    )


def page(folder):
    template = (HERE / "desk.html").read_text(encoding="utf8")
    assets = {
        "STYLE": (HERE / "desk.css").read_text(encoding="utf8")
        + (HERE / "intervals.css").read_text(encoding="utf8"),
        "INPUT": base64.b64encode((folder / "evidence.json.gz").read_bytes()).decode(),
        "ENGINE": (HERE / "engine.js").read_text(encoding="utf8"),
        "SCRIPT": (HERE / "intervals.js").read_text(encoding="utf8")
        + "\n"
        + (HERE / "desk.js").read_text(encoding="utf8"),
        "PLOTLY": get_plotlyjs(),
    }
    for marker, body in assets.items():
        template = template.replace("{{" + marker + "}}", body)
    save(folder / "index.html", template.encode())


def publish(target=MON, refs=DAYS, offline=False, log=print):
    data = prepare(target, refs, offline, log)
    target = data["target"]
    code = code_hashes()
    latest = data["days"][target]["runs"][-1]
    token = key(
        target,
        refs,
        data["sources"],
        code,
        data["errors"],
        data["days"][target]["gaps"],
    )
    folder = OUT / target / (latest["seq"] + "-" + token[:14])
    manifest = folder / "manifest.json"
    if not manifest.exists() or any(
        not (folder / f).exists() or sha(folder / f) != digest
        for f, digest in json.loads(manifest.read_bytes())["outputs"].items()
    ):
        log("Calculating scenarios and validating outcomes")
        save(
            folder / "evidence.json.gz",
            gzip.compress(pack(data), compresslevel=3, mtime=0),
        )
        available = feed.CAPACITY - feed.storage()
        subprocess.run(
            ["node", str(HERE / "export.js"), str(folder), str(available)], check=True
        )
        page(folder)
        outputs = {
            p.name: sha(p) for p in folder.iterdir() if p.is_file() and p != manifest
        }
        save(
            manifest,
            dict(
                asof=str(now()),
                target=target,
                refs=refs,
                seq=latest["seq"],
                run=latest["run"],
                time="NEM UTC+10",
                cap_unit="$/MWh",
                cap_contract=quarter(target).metadata(),
                native_scenarios=market.IDS,
                coverage={
                    d: dict(pairs=len(v["runs"]), pending=v["pending"], gaps=v["gaps"])
                    for d, v in data["days"].items()
                },
                conflicts=data["conflicts"],
                code=code,
                outputs=outputs,
                sources=data["sources"],
                errors=data["errors"],
            ),
        )
    pointer = dict(
        target=target,
        refs=sorted(refs),
        folder=str(folder),
        seq=latest["seq"],
        issue=latest["issue"],
        receipt=latest["receipt"],
        pending=len(data["days"][target]["pending"]),
        errors=len(data["errors"]),
    )
    save(OUT / target / "latest.json", pointer)
    save(LATEST, pointer)
    log(f"Saved {folder/'index.html'}")
    return pointer
