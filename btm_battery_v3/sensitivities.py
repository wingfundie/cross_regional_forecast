"""Controlled one-at-a-time scenario changes on fixed, outcome-blind dates."""

from __future__ import annotations
from pathlib import Path

import numpy as np
import pandas as pd

from .accounting import validate
from .drivers import drivers
from .engine import (
    asof_indices,
    histories,
    historical_inputs,
    forecast_batch,
    source_hashes,
)
from .fleet import Scenario, live_stocks, cells, stocks_from_v2
from .jobs import config, event, stage
from .live import read_snapshot, prepare
from .physics import IX, PRICE
from .storage import REGIONS, DEFAULT, key, save, read, hash_file
from .vintages import STEP, check_grid
from .walkforward import advance, checked_paths, timeline

SCENARIOS = {
    "reference": {},
    "capacity_plus_5pct": {"capacity_multiplier": 1.05},
    "no_commercial": {"commercial_energy_share": 0.0},
    "load_plus_15pct": {"load_multiplier": 1.15},
    "pv_minus_15pct": {"pv_multiplier": 0.85},
    "reserve_plus_10pp": {"reserve_addition": 0.10},
    "zero_export": {"export_cap_kw": 0.0},
    "midday_off": {"midday_adoption": 0.0},
    "midday_all_eligible": {"midday_adoption": 1.0},
    "vpp_unavailable": {"vpp_availability": 0.0},
    "vpp_full_availability": {"vpp_availability": 1.0},
    "flat_price_path": {},
    "forecast_spikes_removed": {},
    "double_settlement": {"settlement_price_multiplier": 2.0},
    "no_terminal_value": {"terminal_value": 0.0},
    "round_trip_80pct": {"round_trip_efficiency": 0.80},
}


def sample(frame):
    """Every 37th eligible origin plus one per day with an issued price spike."""
    dates = frame.loc[frame.partition.eq("evaluation")]
    times = pd.DatetimeIndex(dates.origin.unique()).sort_values()
    clock = np.arange(len(times))
    # 37 is coprime to 48. This gives all times of day without selecting on outcomes.
    systematic = times[clock % 37 == 0]
    prices = dates.groupby("origin").price.max()
    predicted = prices[prices >= 300]
    high = predicted.groupby(predicted.index.normalize()).idxmax()
    return systematic.union(pd.DatetimeIndex(high)).sort_values(), systematic


def inputs(frame, origins):
    index = frame.set_index(["origin", "lead"]).sort_index()

    def get(when, steps):
        grid = pd.MultiIndex.from_product(
            [when, range(1, steps + 1)], names=["origin", "lead"]
        )
        return index.reindex(grid)

    planned = get(origins, 12)
    trailing = get(origins - 2 * STEP, 2)
    if planned.price.isna().any() or trailing.price.isna().any():
        raise ValueError("Missing earlier state window")
    return planned, trailing


def run_cases(paths, region):
    cfg = config()
    h = cfg["historical"]
    fields = [
        "origin",
        "lead",
        "partition",
        "price",
        "temperature",
        "rooftop",
        "vpp_demand_reduction_mw",
    ]
    panel = pd.read_parquet(paths / (region + ".parquet"), columns=fields)
    chosen, regular = sample(panel)
    # Partition boundaries may exclude the earlier two-step forecast. Never
    # replace it by a later vintage to keep one of these diagnostic cases.
    chosen = chosen[(chosen - 2 * STEP).isin(panel.origin)]
    planned, trailing = inputs(panel, chosen)
    market = historical_inputs(region).loc[h["history_start"] : chosen[-1]]
    check_grid(market.index, h["history_start"], chosen[-1])
    stocks = stocks_from_v2(region)
    idx = asof_indices(market.index, stocks, h["fleet_lag_days"])
    dc = np.array([s.pv_dc_mw for s in stocks])[idx]
    pos = market.index.get_indexer(chosen)
    rows = []
    ref = None
    for name, params in SCENARIOS.items():
        sc = Scenario(**params)
        cat = np.stack([cells(s, "vpp", sc) for s in stocks])
        past = drivers(
            market.index, region, market.temp_c, market.rooftop, dc, market.rrp, sc
        )
        _, states = histories(cat, idx, past, sc, save_states=True)
        gap = drivers(
            timeline(chosen - 2 * STEP, 2),
            region,
            trailing.temperature.to_numpy(),
            trailing.rooftop.to_numpy(),
            dc[np.column_stack([pos - 1, pos]).ravel()],
            trailing.price.to_numpy(),
            sc,
        ).reshape(-1, 2, 9)
        initial = advance(
            cat, idx, states, pos, gap, sc.max_soc, np.sqrt(sc.round_trip_efficiency)
        )
        del states
        path = drivers(
            timeline(chosen, 12),
            region,
            planned.temperature.to_numpy(),
            planned.rooftop.to_numpy(),
            dc[pos].repeat(12),
            planned.price.to_numpy(),
            sc,
        ).reshape(-1, 12, 9)
        if name == "flat_price_path":
            path[:, :, PRICE] = 80.0
        if name == "forecast_spikes_removed":
            path[:, :, PRICE] = np.where(
                path[:, :, PRICE] >= 300, 80.0, path[:, :, PRICE]
            )
        y = forecast_batch(cat, idx[pos], path, initial, sc, incremental=False)
        validate(y, efficiency=sc.round_trip_efficiency)
        signal = y[:, :, IX["demand_reduction_mw"]]
        if ref is None:
            ref = y.copy()
            if not np.allclose(
                signal.ravel(), planned.vpp_demand_reduction_mw, atol=1e-7, rtol=0
            ):
                raise ValueError(
                    "Sensitivity reference did not reproduce frozen forecast"
                )
        delta = signal - ref[:, :, IX["demand_reduction_mw"]]
        if name == "double_settlement" and np.abs(delta).max() > 1.0e-9:
            raise ValueError("Settlement-only shock changed dispatch")
        masks = {
            "systematic": np.repeat(chosen.isin(regular)[:, None], 12, axis=1),
            "issued_price_ge300": (planned.price.to_numpy() >= 300).reshape(-1, 12),
        }
        for label, mask in masks.items():
            if not mask.any():
                continue
            meter = (
                y[:, :, IX["vpp_meter_saving_aud"]]
                - ref[:, :, IX["vpp_meter_saving_aud"]]
            )
            v = delta[mask]
            rows.append(
                dict(
                    region=region,
                    case=name,
                    window=label,
                    origins=int(mask.any(axis=1).sum()),
                    rows=len(v),
                    avg_shift_mw=v.mean(),
                    mean_abs_shift_mw=np.mean(np.abs(v)),
                    max_abs_shift_mw=np.max(np.abs(v)),
                    avg_simulated_meter_change_aud=meter[mask].mean(),
                )
            )
    return pd.DataFrame(rows)


def revision_case(root, s):
    base, r = live_stocks(root, s["stock"], s["ready_time"])
    high, _ = live_stocks(root, s["stock"], s["ready_time"], completion=True)
    past, future, sel, hist, _, _, _ = prepare(root, s)
    rows = []
    for j, region in enumerate(REGIONS):
        signals = []
        for case in (base, high):
            stock = case[region]
            catalog = cells(stock, "vpp")[None]
            xp = drivers(
                past,
                region,
                hist["weather"][:, j],
                hist["pv"][:, j],
                stock.pv_dc_mw,
                hist["pd"][:, j],
            )
            _, state = histories(catalog, np.zeros(len(xp), dtype=int), xp, Scenario())
            projected = {k: item.values[0, :, j] for k, item in sel.items()}
            xf = drivers(
                future,
                region,
                projected["weather"],
                projected["pv"],
                stock.pv_dc_mw,
                projected["pd"],
            )
            y = forecast_batch(catalog, np.array([0]), xf[None], state, Scenario())
            validate(y)
            signals.append(y[0, :, IX["demand_reduction_mw"]])
        diff = signals[1] - signals[0]
        n, e, p = base[region].totals
        u, a, b = high[region].totals
        rows.append(
            dict(
                region=region,
                month=base[region].month_end,
                reference_units=n,
                reference_mwh=e,
                reference_mw=p,
                completion_units=u,
                completion_mwh=a,
                completion_mw=b,
                change_mwh=a - e,
                relative_change=a / e - 1,
                mean_abs_shift_mw=np.mean(np.abs(diff)),
                max_abs_shift_mw=np.max(np.abs(diff)),
                origin=past[-1],
            )
        )
    return pd.DataFrame(rows), r


def dependency(paths, snap):
    return dict(
        code=source_hashes(
            "sensitivities", "live", "capture", "accounting", "walkforward"
        ),
        campaign=paths.name,
        snapshot=snap,
        cases=SCENARIOS,
    )


def run(root=DEFAULT):
    root = Path(root)
    with stage(root, "sensitivities") as result:
        paths = checked_paths(root)
        snapshots = root / "live/snapshots"
        anchor = min(snapshots.glob("*.json"), key=lambda f: read(f)["ready_time"])
        s = read_snapshot(root, anchor)
        dep = dependency(paths, anchor.stem)
        dest = root / "sensitivities" / key(dep)
        dest.mkdir(parents=True, exist_ok=True)
        parts = []
        for r in REGIONS:
            data = dest / (r + ".csv")
            m = dest / (r + ".json")
            if not (
                m.exists()
                and data.exists()
                and read(m) == dict(job=dest.name, sha256=hash_file(data))
            ):
                event(root, "sensitivities", "active", job=dest.name, region=r)
                run_cases(paths, r).to_csv(data, index=False)
                save(m, dict(job=dest.name, sha256=hash_file(data)))
                print(r, "stress cases complete", flush=True)
            parts.append(pd.read_csv(data))
        pd.concat(parts, ignore_index=True).to_csv(
            dest / "sensitivities.csv", index=False
        )
        changes, revisions = revision_case(root, s)
        changes.to_csv(dest / "stock_scenarios.csv", index=False)
        revisions.to_csv(dest / "registration_revisions.csv", index=False)
        if dependency(paths, anchor.stem) != dep:
            raise ValueError("Scenario implementation changed")
        files = {
            f: hash_file(dest / f)
            for f in (
                "sensitivities.csv",
                "stock_scenarios.csv",
                "registration_revisions.csv",
            )
        }
        manifest = dict(id=dest.name, files=files, dependency=dep)
        save(dest / "manifest.json", manifest)
        save(root / "sensitivities/latest.json", manifest)
        result.update(job=dest.name)
        return dest


def checked(root, paths):
    root = Path(root)
    m = read(root / "sensitivities/latest.json")
    dest = root / "sensitivities" / m["id"]
    if (
        m != read(dest / "manifest.json")
        or key(dependency(paths, m["dependency"]["snapshot"])) != dest.name
    ):
        raise ValueError("Stale sensitivity artifacts")
    for f, sha in m["files"].items():
        if hash_file(dest / f) != sha:
            raise ValueError("Corrupt sensitivity data")
    return dest


if __name__ == "__main__":
    print(run())
