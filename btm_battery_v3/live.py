"""Finite as-of forecast with immutable inputs, outputs and a decision audit."""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
from pathlib import Path
import numpy as np
import pandas as pd

from .acquire import freeze
from .accounting import validate
from .engine import one_path, source_hashes
from .drivers import drivers
from .fleet import Scenario, live_stocks
from .jobs import config, stage
from .sources import actuals, parse_book
from .storage import DEFAULT, REGIONS, atomic, key, read, save, hash_file, now
from .vintages import (
    ARCHIVE,
    MEASURED,
    PRODUCTS,
    Book,
    STEP,
    FIVE,
    check_grid,
    decisions,
    half_hours,
    nem_time,
)


def read_snapshot(root, snapshot=None):
    folder = Path(root) / "live" / "snapshots"
    if snapshot is None:
        path = max(folder.glob("*.json"), key=lambda f: read(f)["ready_time"])
    else:
        path = folder / (Path(snapshot).stem + ".json")
    s = read(path)
    if key(s) != path.stem:
        raise ValueError("Snapshot identity failed")
    ready = nem_time(s["ready_time"])
    if s["frozen_v2"] != freeze(root) or nem_time(s["frozen_v2"]["received"]) > ready:
        raise ValueError("Unverified legacy reference")
    for meta in [
        *s["history"],
        *s["sources"].values(),
        *s.get("fallbacks", []),
        *s["stock"]["sources"].values(),
    ]:
        if nem_time(meta["receipt_time"]) > ready:
            raise ValueError("Snapshot includes a later receipt")
        if read(Path(root) / "raw/receipts" / (key(meta) + ".json")) != meta:
            raise ValueError("Unrecognised receipt")
    return s


def available_books(root, s, h, ready):
    books = {}
    for product in PRODUCTS:
        candidates = [s["sources"][product]] + [
            m for m in s.get("fallbacks", []) if m["product"] == product
        ]
        parsed = [parse_book(root, m, h) for m in candidates]
        if any(b.product != product for b in parsed):
            raise ValueError("Mixed live products")
        index = pd.concat([b.index for b in parsed], ignore_index=True)
        data = np.concatenate([b.paths for b in parsed])
        allowed = ((index.issued <= ready) & (index.receipt <= ready)).to_numpy()
        if not allowed.any():
            raise ValueError("No issued and received " + product)
        books[product] = Book(product, index[allowed], data[allowed])
    return books


def observed(root, metas, until):
    """Keep each observation intact across regions, with latest available revision."""
    d = pd.concat([actuals(root, m) for m in metas], ignore_index=True)
    d = d[(d.time <= until) & (d.issued <= until) & (d.receipt <= until)]
    return (
        d.dropna(subset=list(REGIONS))
        .sort_values(["time", "issued", "receipt", "run_id"])
        .drop_duplicates("time", keep="last")
        .set_index("time")
    )


def prepare(root, s):
    h = config()["historical"]
    steps = config()["horizon_steps"]
    ready = nem_time(s["ready_time"])
    origin = ready.ceil(STEP)
    anchor = nem_time(s["anchor"])
    past = pd.date_range(anchor + STEP, origin, freq=STEP)
    future = pd.date_range(origin + STEP, periods=steps, freq=STEP)
    books = available_books(root, s, h, ready)
    sel = decisions(books, [origin], steps, mode=MEASURED)
    for product, item in sel.items():
        item.index["prior_bulletin"] = item.index.sha256.ne(
            s["sources"][product]["sha256"]
        )
        if item.index.eligible_at.iat[0] > ready:
            raise ValueError("Post-cutoff forecast information")
    history = {k: [] for k in ["pd", "pv", "weather", "demand"]}
    groups = {
        "rrp_actual": "pd",
        "dispatch": "pd",
        "pv_actual": "pv",
        "weather": "weather",
        "demand_actual": "demand",
        "od_day": "demand",
    }
    for row in s["history"]:
        history[groups[row["product"]]].append(row)
    wx = [parse_book(root, r, h) for r in history["weather"]]
    w = Book(
        "weather",
        pd.concat([b.index for b in wx]),
        np.concatenate([b.paths for b in wx]),
    )
    if (w.index.issued > ready).any() or (w.index.receipt > ready).any():
        raise ValueError("Weather received after state cutoff")
    # For earlier state intervals choose an IFS run by its assumed publication
    # lag. All the bytes must already have arrived by this forecast's cutoff.
    temp = w.select(past - STEP, 1, mode=ARCHIVE)
    hist = {"weather": temp.values[:, 0, :]}
    bridge = {}
    observed_audit = []
    for kind in ("pd", "pv"):
        d = observed(
            root,
            history[kind] + ([s["sources"]["pv_actual"]] if kind == "pv" else []),
            ready,
        )
        step = FIVE if kind == "pd" else STEP
        d = d.loc[anchor + step : ready.floor(STEP)]
        if d.empty:
            raise ValueError("No state measurements for " + kind)
        end = d.index[-1].floor(STEP)
        d = d.loc[:end]
        check_grid(
            d.index, anchor + step, end, step, description=kind + " observed history"
        )
        observed_audit.append(d.reset_index())
        q = half_hours(d, list(REGIONS)) if kind == "pd" else d[list(REGIONS)]
        # Allow only a small tail after the last complete measurement. Use the
        # matching issued path at the boundary, carry the last observation
        # through an earlier unpublished interval. Never fill a historical hole.
        n = len(past) - len(q)
        if n < 0 or n > 3:
            raise ValueError("State input too stale for " + kind)
        values = q.reindex(past).to_numpy(copy=True)
        if n:
            values[-n:] = values[-n - 1]
            # Use the very same bulletin as the path. Do not splice in a
            # newer but incomplete run for the boundary transition.
            b = books[kind].select([origin], steps + 1, first_offset=0, strict=False)
            if (
                b.ok[0]
                and b.index.eligible_at.iat[0] <= ready
                and b.index.member_hash.iat[0] == sel[kind].index.member_hash.iat[0]
                and b.index.run_id.iat[0] == sel[kind].index.run_id.iat[0]
            ):
                values[-1] = b.values[0, 0]
                method = "issued"
            else:
                method = "persistence"
        else:
            method = "observed"
        if not np.isfinite(values).all():
            raise ValueError("Incomplete " + kind)
        hist[kind] = values
        bridge[kind] = dict(
            measured_through=end,
            carry_steps=max(0, n - int(method == "issued")),
            boundary=method,
        )
    return (
        past,
        future,
        sel,
        hist,
        bridge,
        pd.concat(observed_audit, ignore_index=True),
        temp.index,
    )


def build(root, snapshot=None, *, scenario=Scenario(), completion=False):
    s = read_snapshot(root, snapshot)
    stocks, _ = live_stocks(root, s["stock"], s["ready_time"], completion=completion)
    past, future, sel, hist, bridge, observed_rows, wx = prepare(root, s)
    rows = []
    for j, region in enumerate(REGIONS):
        stock = stocks[region]
        xp = drivers(
            past,
            region,
            hist["weather"][:, j],
            hist["pv"][:, j],
            stock.pv_dc_mw,
            hist["pd"][:, j],
            scenario,
        )
        current = {k: item.values[0, :, j] for k, item in sel.items()}
        xf = drivers(
            future,
            region,
            current["weather"],
            current["pv"],
            stock.pv_dc_mw,
            current["pd"],
            scenario,
        )
        info = pd.DataFrame(
            dict(
                region=region,
                origin=past[-1],
                delivery_end=future,
                lead=np.arange(1, len(future) + 1),
                stock_month=stock.month_end,
                aemo_mw=current["demand"],
                price_forecast=current["pd"],
                rooftop_mw=current["pv"],
                temperature_c=current["weather"],
            )
        )
        for mode in config()["regimes"]:
            pred = one_path(stock, mode, scenario, xp, xf)
            validate(pred, efficiency=scenario.round_trip_efficiency, continuous=True)
            for c in ["net_mw", "demand_reduction_mw", "soc_mwh", "soc_frac"]:
                info[mode + "_" + c] = pred[c]
            if mode == "vpp":
                detail = pred.drop(
                    columns=["net_mw", "demand_reduction_mw", "soc_mwh", "soc_frac"]
                )
                detail = detail.add_prefix("detail_")
                info = pd.concat([info, detail], axis=1, verify_integrity=True)
        # No challenger has met the forward-evidence gate.
        info["demand_mw"] = info.aemo_mw
        rows.append(info)
    df = pd.concat(rows, ignore_index=True)
    if not df.columns.is_unique or df.duplicated(["region", "delivery_end"]).any():
        raise ValueError("Non-unique forecast keys or columns")
    meta = dict(
        schema="btm-forecast/3.0",
        snapshot=key(s),
        input_cutoff=s["ready_time"],
        origin=past[-1],
        start=future[0],
        end=future[-1],
        stock_receipt=s["stock"]["received"],
        stock_completion=completion,
        scenario=asdict(scenario),
        inputs=MEASURED,
        delivery_convention="interval ending UTC+10",
        anchor=s["anchor"],
        state_bridge=bridge,
        state_model="fixed anchor, current stock, measured history, earlier IFS with 10h delay and causal policy",
        demand_model="unadjusted AEMO operational demand POE50",
        promoted=False,
        protocol=config(),
        code=source_hashes("live", "acquire", "capture", "accounting"),
    )
    runs = pd.concat([item.index for item in sel.values()], ignore_index=True)
    return df, meta, runs, observed_rows, wx


def verify_forecast(folder):
    folder = Path(folder)
    m = read(folder / "manifest.json")
    identity = m["identity"]
    if key(identity) != folder.name:
        raise ValueError("Forecast identifier changed")
    if set(m["files"]) != {
        "vintages.csv",
        "forecast.csv",
        "observations.csv",
        "state_weather.csv",
    }:
        raise ValueError("Incomplete issue")
    for f, sig in m["files"].items():
        if hash_file(folder / f) != sig:
            raise ValueError("Modified forecast contents " + f)
    if m["prospective"] != (
        nem_time(m["written_at"]) <= nem_time(m["identity"]["origin"])
    ):
        raise ValueError("Incorrect issue classification")
    cutoff = nem_time(identity["input_cutoff"])
    origin = nem_time(identity["origin"])
    if (
        cutoff > nem_time(m["written_at"])
        or cutoff.ceil(STEP) != origin
        or nem_time(identity["stock_receipt"]) > cutoff
    ):
        raise ValueError("Invalid information cutoff")
    if identity.get("schema") != "btm-forecast/3.0":
        raise ValueError("Unversioned prototype. Retain for audit only.")
    with (folder / "forecast.csv").open(encoding="utf8") as f:
        header = next(csv.reader(f))
    if len(set(header)) != len(header):
        raise ValueError("Ambiguous forecast headings")
    q = pd.read_csv(folder / "forecast.csv", parse_dates=["origin", "delivery_end"])
    h = identity["protocol"]["horizon_steps"]
    if (
        len(q) != len(REGIONS) * h
        or set(q.region) != set(REGIONS)
        or q.duplicated(["region", "lead"]).any()
        or not q.lead.isin(range(1, h + 1)).all()
        or not q.origin.eq(origin).all()
        or not q.delivery_end.eq(origin + q.lead * STEP).all()
        or not np.isfinite(q.select_dtypes("number")).all().all()
        or not q.demand_mw.eq(q.aemo_mw).all()
    ):
        raise ValueError("Incomplete path or unauthorized demand adjustment")
    v = pd.read_csv(
        folder / "vintages.csv",
        parse_dates=["issued", "receipt", "origin", "first_delivery", "last_delivery"],
    )
    if (
        len(v) != len(PRODUCTS)
        or set(v["product"]) != set(PRODUCTS)
        or not v.decision_mode.eq(MEASURED).all()
        or not v.origin.eq(origin).all()
        or not v.first_delivery.eq(origin + STEP).all()
        or not v.last_delivery.eq(origin + h * STEP).all()
        or not v.issued.le(cutoff).all()
        or not v.receipt.le(cutoff).all()
    ):
        raise ValueError("Invalid live input lineage")
    return m


def issue(root=DEFAULT, snapshot=None, *, scenario=Scenario(), completion=False):
    root = Path(root)
    with stage(root, "forecast") as result:
        df, meta, runs, history, wx = build(
            root, snapshot, scenario=scenario, completion=completion
        )
        output = root / "forecasts" / key(meta)
        if (output / "manifest.json").exists():
            verify_forecast(output)
            result.update(unchanged=output.name)
            return output
        output.mkdir(exist_ok=True, parents=True)
        files = {}
        for name, d in (
            ("forecast.csv", df),
            ("vintages.csv", runs),
            ("observations.csv", history),
            ("state_weather.csv", wx),
        ):
            atomic(output / name, d.to_csv(index=False, lineterminator="\n").encode())
            files[name] = hash_file(output / name)
        written = now()
        if written < nem_time(meta["input_cutoff"]):
            raise ValueError("Future snapshot")
        save(
            output / "manifest.json",
            dict(
                identity=meta,
                files=files,
                written_at=written,
                prospective=written <= meta["origin"],
            ),
        )
        m = verify_forecast(output)
        result.update(
            forecast=output.name, prospective=m["prospective"], written_at=written
        )
        return output


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot")
    print(issue(snapshot=p.parse_args().snapshot))
