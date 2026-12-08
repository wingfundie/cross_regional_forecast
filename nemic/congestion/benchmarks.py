"""Matched whole-day persistence and original AEMO predispatch benchmarks."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
import csv
import hashlib
import io
import re
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .common import DATA, EVIDENCE, IDS, LINKS, REGIONS, ROOT, records, sha, write_json

RUN = re.compile(r"^PUBLIC_PREDISPATCHIS_\d{12}_(\d{14})\.zip$", re.I)
WEEK = re.compile(r"^PUBLIC_PREDISPATCHIS_(\d{8})_(\d{8})\.zip$", re.I)
NATIVE_TABLES = {"REGION_PRICES": ("REGIONID", "RRP"), "INTERCONNECTOR_SOLN": ("INTERCONNECTORID", "MWFLOW")}
BUFFER = pd.Timedelta(minutes=1)


@dataclass(frozen=True)
class IssuedRun:
    created: pd.Timestamp
    archive: Path
    member: str | None


def _runs(days):
    wanted = {prefix for d in days for prefix in ((d - pd.Timedelta(days=1)).date(), d.date())}
    roots = [ROOT / "data/raw", ROOT / "data/pec_limits_v1/issued"]
    by_name = {}
    for source in roots:
        for p in sorted(source.glob("PUBLIC_PREDISPATCHIS_*.zip")):
            week = WEEK.fullmatch(p.name)
            if week:
                first, last = [datetime.strptime(x, "%Y%m%d").date() for x in week.groups()]
                if not any(first <= d <= last for d in wanted):
                    continue
                with ZipFile(p) as z:
                    contained = z.namelist()
            else:
                contained = [p.name]
            for name in contained:
                m = RUN.fullmatch(Path(name).name)
                if m:
                    creation = pd.Timestamp(datetime.strptime(m.group(1), "%Y%m%d%H%M%S"))
                    if creation.date() in wanted:
                        by_name.setdefault(name, IssuedRun(creation, p, name if week else None))
    by_day = defaultdict(list)
    for v in by_name.values():
        # Select candidates at the upcoming midnight cutoff. An exact 00:00 creation
        # cannot qualify for that same midnight with the one-minute buffer.
        origin = v.created.normalize() + pd.Timedelta(days=1)
        if v.created + BUFFER <= origin:
            by_day[origin].append(v)
    return {d: sorted(candidates, key=lambda v: v.created, reverse=True) for d, candidates in by_day.items()}


def _payload(v):
    if v.member:
        with ZipFile(v.archive) as outer:
            archived = outer.read(v.member)
        source = io.BytesIO(archived)
    else:
        source = v.archive
    with ZipFile(source) as inner:
        files = [n for n in inner.namelist() if n.lower().endswith(".csv")]
        if len(files) != 1:
            raise ValueError("An original predispatch run must contain exactly one CSV")
        return inner.read(files[0])


def _clock(day):
    return pd.date_range(day + pd.Timedelta(minutes=30), periods=48, freq="30min")


def _parse(payload, created, day, links):
    """Read both tables from the same archival file; reject ambiguity and partial paths."""
    headers, rows = {}, []
    prefixes = tuple(prefix + b",PREDISPATCH," + table.encode() + b"," for table in NATIVE_TABLES for prefix in (b"I", b"D"))
    lines = payload.splitlines()
    first = next(csv.reader([lines[0].decode("utf-8-sig")]))
    metatime = pd.Timestamp(first[5] + " " + first[6])
    if first[:3] != ["C", "NEMP.WORLD", "PREDISPATCHIS"] or metatime != created:
        raise ValueError("Predispatch member name disagrees with the original creation timestamp")
    for line in lines:
        if not line.startswith(prefixes):
            continue
        fields = next(csv.reader([line.decode("utf-8-sig")]))
        typ, table = fields[0], fields[2]
        if typ == "I":
            names = ["PREDISPATCHSEQNO", "RUNNO", "INTERVENTION", "DATETIME", *NATIVE_TABLES[table]]
            headers[table] = [fields.index(n) for n in names]
        else:
            seq, run, intervention, time, identifier, value = [fields[i] for i in headers[table]]
            if run == "1" and intervention == "0":
                rows.append((seq, time, table, identifier, value))
    if not rows:
        return None
    frame = pd.DataFrame(rows, columns=["seq", "time", "table", "id", "value"])
    if frame.seq.nunique() != 1:
        return None
    sequence = frame.seq.iloc[0]
    frame["time"] = pd.to_datetime(frame.time, errors="raise")
    frame["value"] = pd.to_numeric(frame.value, errors="coerce")
    clock = _clock(day)
    names = {("REGION_PRICES", r + "1"): r + ".price" for r in REGIONS}
    names.update({("INTERCONNECTOR_SOLN", IDS[k]): k + ".flow" for k in links})
    frame["series"] = [names.get((t, i)) for t, i in zip(frame.table, frame.id)]
    frame = frame.loc[frame.series.notna() & frame.time.isin(clock)]
    if frame.duplicated(["time", "series"]).any():
        return None
    wide = frame.pivot(index="time", columns="series", values="value").reindex(index=clock, columns=list(names.values()))
    if not np.isfinite(wide.to_numpy()).all():
        return None
    return wide, sequence


def _errors(obs, predictions, links):
    rows = []
    for link in links:
        src, sink = LINKS[link]
        spread_col = [sink + ".price", src + ".price"]
        pred = predictions[link + ".flow"].to_numpy(dtype=float)
        actual = obs[link + ".flow"].to_numpy(dtype=float)
        price, pp = (f[spread_col].to_numpy(dtype=float) for f in (obs, predictions))
        if all(np.isfinite(v).all() for v in (pred, actual, price, pp)) and len(pred) == 48:
            rows.append(dict(link=link, flow_error=np.mean(np.abs(pred - actual)),
                             spread_error=np.mean(np.abs((pp[:, 0] - pp[:, 1]) - (price[:, 0] - price[:, 1])))))
    return rows


def _matched_scores(primary, controls):
    all_rows = []
    for baseline, common_only in (("previous_day", False), ("previous_day", True), ("aemo_predispatch", True)):
        comparison = controls.loc[controls.benchmark.eq(baseline)].copy()
        if common_only:
            count = controls.groupby(["date", "link"]).benchmark.nunique()
            keys = count[count.eq(2)].index
            comparison = comparison.set_index(["date", "link"]).loc[lambda f: f.index.isin(keys)].reset_index()
        matched = primary.merge(comparison, on=["date", "link"], validate="many_to_one")
        matched["sample"] = "same_days_all_three" if common_only else "all_days_with_persistence"
        all_rows.append(matched)
    pairs = pd.concat(all_rows, ignore_index=True)
    out = pairs.groupby(["sample", "benchmark", "link", "method"], as_index=False).agg(
        days=("date", "size"), first_day=("date", "min"), last_day=("date", "max"),
        model_flow_mae_mw=("flow_mae", "mean"), benchmark_flow_mae_mw=("flow_error", "mean"),
        model_spread_mae_aud_mwh=("spread_mae", "mean"), benchmark_spread_mae_aud_mwh=("spread_error", "mean"))
    out["half_hours"] = 48 * out.days
    for target, unit in (("flow", "mw"), ("spread", "aud_mwh")):
        b = out[f"benchmark_{target}_mae_{unit}"]
        out[f"{target}_skill_pct"] = (1 - out[f"model_{target}_mae_{unit}"] / b.where(b.ne(0))) * 100
    return out, pairs


def build():
    data = DATA / "daily_errors.parquet"
    panel_path = DATA / "half_hour.parquet"
    primary = pd.read_parquet(data, columns=["date", "link", "method", "flow_mae", "spread_mae"])
    if primary.duplicated(["date", "link", "method"]).any():
        raise ValueError("Each previously evaluated method, date and link must be unique")
    panel = pd.read_parquet(panel_path, columns=[r + ".price" for r in REGIONS] + [k + ".flow" for k in LINKS])
    if not panel.index.is_unique:
        raise ValueError("Duplicate native half-hour targets")
    days = sorted(pd.to_datetime(primary.date.unique()))
    vintages = _runs(days)
    audits, controls = [], []
    for date, group in primary.groupby("date"):
        day = pd.Timestamp(date)
        links = sorted(group.link.unique())
        clock = _clock(day)
        obs = panel.reindex(clock)
        prev = panel.reindex(clock - pd.Timedelta(days=1))
        for record in _errors(obs, prev, links):
            controls.append(dict(date=date, benchmark="previous_day", **record))
        audit = dict(date=date, comparison_links="|".join(links), candidates=len(vintages.get(day, [])), files_examined=0,
                     status="no_retained_pre_origin_run", measured_receipt=False)
        for v in vintages.get(day, []):
            raw = _payload(v)
            audit["files_examined"] += 1
            # Require all contemporaneous regulated and merchant links, including links
            # without eligible analogue predictions for this particular calendar day.
            active_links = list(IDS) if day >= pd.Timestamp("2026-10-01") else [k for k in IDS if k != "PEC"]
            result = _parse(raw, v.created, day, active_links)
            if result is None:
                audit["status"] = "no_complete_coherent_48_interval_run"
                continue
            forecast, seq = result
            for record in _errors(obs, forecast, links):
                controls.append(dict(date=date, benchmark="aemo_predispatch", **record))
            audit.update(status="complete", issued=v.created.isoformat(), proxy_available=(v.created + BUFFER).isoformat(),
                         sequence=seq, runno=1, intervention=0, archive=v.archive.relative_to(ROOT).as_posix(),
                         member=v.member or v.archive.name, member_csv_sha256=hashlib.sha256(raw).hexdigest(),
                         first_delivery=clock[0].isoformat(), last_delivery=clock[-1].isoformat(),
                         actual_origin_lag_minutes=(day - v.created).total_seconds() / 60)
            break
        audits.append(audit)
    scores, pairs = _matched_scores(primary, pd.DataFrame(controls))
    DATA.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    pairs.to_parquet(DATA / "day_benchmarks_paired.parquet", index=False)
    audit = pd.DataFrame(audits)
    scores.to_csv(EVIDENCE / "day_benchmarks.csv", index=False)
    audit.to_csv(EVIDENCE / "day_benchmarks_vintages.csv", index=False)
    summary = dict(evaluation_days=len(days), evaluation_link_days=len(primary[["date", "link"]].drop_duplicates()),
                   complete_aemo_days=int(audit.status.eq("complete").sum()), coverage_status=audit.status.value_counts().to_dict(),
                   scores=records(scores), sources={"daily_errors": sha(data), "half_hours": sha(panel_path)},
                   protocol="Delivery day in fixed NEM time, 48 interval endings from 00:30 to 24:00. MAE averages absolute interval errors within each day, then weights days equally. Spread is sink RRP minus source RRP in AUD/MWh. Flow follows signed dispatch orientation in MW. Actuals are the study's complete half-hour means of native dispatch and prices.",
                   persistence="Preceding calendar day's corresponding 48 half-hour values. The last prior target ends at the nominal 00:00 origin; its actual receipt time is unverified.",
                   comparison="The previous-day score uses its full eligible history. The three-way score uses the common date and connector for analogue, previous-day and AEMO, requiring all 48 target slots for each. All four analogue methods are conditional on realised operating inputs.",
                   vintage="For each 00:00 delivery-day cutoff, search the preceding NEM calendar day's original files, newest first. Require original CSV header creation plus a one-minute buffer at or before cutoff, one sequence, run 1, intervention 0, five regional prices and all active links from that same report. Compare original half-hour issued RRP and MWFLOW to half-hour realised averages. Delivery leads relative to cutoff are 0.5–24 h. File creation plus the one-minute buffer is a publication proxy; no measured historical receipt is established.")
    write_json(EVIDENCE / "day_benchmarks.json", summary)
    return summary


if __name__ == "__main__":
    summary = build()
    print(f"{summary['complete_aemo_days']} complete original predispatch days across {summary['evaluation_days']} evaluation dates.")
