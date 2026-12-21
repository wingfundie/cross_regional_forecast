"""Reconstruct synchronized historical paths. Always label this as proxy timing.

No contemporaneous outcome is passed into the battery controller. State
measurements are cut one hour before each origin, then advanced using
earlier issued forecasts. Historical input latency and stock remain inferred.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import time

from numba import njit
import numpy as np
import pandas as pd

from .accounting import validate
from .acquire import freeze
from .archive import matrix
from .drivers import drivers
from .engine import (
    asof_indices,
    historical_inputs,
    forecast_batch,
    histories,
    source_hashes,
)
from .fleet import Scenario, cells, stocks_from_v2, ENERGY, COUNT, COMMERCIAL, LOAD, PV
from .jobs import config, stage, event
from .physics import rule, transfer, HOUSE, SME, SUN, IX
from .protocol import assign_partitions
from .storage import DEFAULT, REGIONS, hash_file, read, save, key
from .vintages import STEP, ARCHIVE, PRODUCTS, check_grid

KEEP = ("net_mw", "demand_reduction_mw", "soc_frac")
DETAIL = (
    "vpp_mw",
    "vpp_mwh",
    "vpp_available_mw",
    "vpp_headroom_mwh",
    "vpp_soc_start_frac",
    "vpp_discharge_mw",
    "vpp_charge_mw",
    "vpp_net_mw",
    "incremental_dr_mw",
    "vpp_meter_saving_aud",
    "vpp_avoided_import_mw",
    "vpp_incremental_export_mw",
    "fleet_mwh",
    "grid_charge_mw",
    "solar_charge_mw",
    "curtail_mw",
)


@njit(cache=True)
def advance(catalog, idx, observed, positions, bridge, top, eta):
    """Warm start just the unobserved trailing hour for each independent path."""
    n = positions.shape[0]
    result = np.empty((n, catalog.shape[1]))
    for i in range(n):
        pos = positions[i]
        for j in range(catalog.shape[1]):
            frac = observed[pos - 2, j]
            for k in range(2):
                at = pos - 1 + k
                row = catalog[idx[at], j]
                if idx[at] != idx[at - 1]:
                    frac, _ = transfer(catalog[idx[at - 1], j], row, frac, top)
                if row[COUNT] == 0.0:
                    continue
                e = frac * row[ENERGY]
                x = bridge[i, k]
                net = (
                    x[SME if row[COMMERCIAL] > 0.5 else HOUSE] * row[LOAD]
                    - x[SUN] * row[PV]
                )
                a = rule(row, x, e, top * row[ENERGY], eta, 0.5, net)
                frac = (e + 0.5 * (max(-a, 0.0) * eta - max(a, 0.0) / eta)) / row[
                    ENERGY
                ]
            result[i, j] = frac
    return result


def timeline(origins, steps):
    return pd.DatetimeIndex(
        origins.repeat(steps)
        + pd.to_timedelta(
            np.tile(np.arange(1, steps + 1), len(origins)) * 30, unit="min"
        )
    )


def observation_paths(obs, origins, steps, buffer_minutes):
    """A common observation set across all regions. Latency is a proxy here."""
    if not obs.index.is_monotonic_increasing or obs.index.has_duplicates:
        raise ValueError("Unordered or duplicated demand observation")
    ends = timeline(origins, steps)
    lag = pd.Timedelta(minutes=buffer_minutes)
    last = obs.index.get_indexer(origins - STEP)
    sequences = {
        "truth": obs.index.get_indexer(ends),
        "persistence": last.repeat(steps),
        "yesterday": obs.index.get_indexer(ends - pd.Timedelta(days=1)),
        "week": obs.index.get_indexer(ends - pd.Timedelta(days=7)),
    }
    result = {}
    masks = {}
    vals = obs[list(REGIONS)].to_numpy()
    for label, pos in sequences.items():
        idx = np.maximum(0, pos)
        ok = (pos >= 0) & np.isfinite(vals[idx]).all(axis=1)
        if label != "truth":
            issued = pd.DatetimeIndex(obs.issued.iloc[idx])
            ok &= (issued + lag <= origins.repeat(steps)) & (
                obs.index[idx] < origins.repeat(steps)
            )
        masks[label] = ok.reshape(-1, steps).all(axis=1)
        result[label] = pos
    return result, masks


def eligible(selected, obs, cfg):
    if set(selected) != set(PRODUCTS):
        raise ValueError("Missing forecast book")
    t = selected["pd"].origins
    check_grid(t, t[0], t[-1])
    if not all(s.origins.equals(t) and s.regime == ARCHIVE for s in selected.values()):
        raise ValueError("Mismatched historical origin set or availability regime")
    steps = cfg["horizon_steps"]
    refs, ok = observation_paths(
        obs, t, steps, cfg["historical"]["issue_buffer_minutes"]
    )
    flags = pd.DataFrame(ok, index=t)
    for name, s in selected.items():
        flags[name] = s.ok
        if name != "demand":
            flags[name + "_state"] = flags[name].shift(2, fill_value=False)
    flags["matched"] = flags.all(axis=1)
    flags["partition"] = assign_partitions(t, cfg)
    flags.index.name = "origin"
    mask = flags.matched & flags.partition.ne("buffer")
    pos = np.flatnonzero(mask)
    if not len(pos) or pos.min() < 2:
        raise ValueError("No matched observations or absent state history")
    return pos, refs, flags


def regional_data(region, selected, obs, pos, refs, flags, cfg, scenario):
    j = REGIONS.index(region)
    horizon = cfg["horizon_steps"]
    h = cfg["historical"]
    t = flags.index
    origins = t[pos]
    ends = timeline(origins, horizon)
    ordered = historical_inputs(region).loc[t[0] : h["last_target"]]
    check_grid(ordered.index, t[0], h["last_target"])
    if not (ordered.n_5min_obs == 6).all():
        raise ValueError("Incomplete observed state history")
    stocks = stocks_from_v2(region)
    stock_idx = asof_indices(t, stocks, h["fleet_lag_days"])
    dc = np.array([s.pv_dc_mw for s in stocks])[stock_idx]
    # Only the observed prefix ending at pos-2 can reach its corresponding forecast.
    history = ordered.loc[t]
    xp = drivers(t, region, history.temp_c, history.rooftop, dc, history.rrp, scenario)

    def path(product):
        return selected[product].values[pos, :, j].ravel()

    def trailing(product):
        return selected[product].values[pos - 2, :2, j].ravel()

    bridge = drivers(
        timeline(origins - 2 * STEP, 2),
        region,
        trailing("weather"),
        trailing("pv"),
        dc[np.column_stack([pos - 1, pos]).ravel()],
        trailing("pd"),
        scenario,
    ).reshape(-1, 2, 9)
    predicted = drivers(
        ends,
        region,
        path("weather"),
        path("pv"),
        dc[pos].repeat(horizon),
        path("pd"),
        scenario,
    ).reshape(-1, horizon, 9)
    fields = dict(
        origin=origins.repeat(horizon),
        delivery_end=ends,
        lead=np.tile(np.arange(1, horizon + 1), len(pos)),
        partition=flags.partition.iloc[pos].to_numpy().repeat(horizon),
        stock_month=pd.DatetimeIndex([s.month_end for s in stocks])[
            stock_idx[pos]
        ].repeat(horizon),
        aemo=path("demand"),
        temperature=path("weather"),
        rooftop=path("pv"),
        price=path("pd"),
        price_actual=ordered.rrp.loc[ends].to_numpy(),
    )
    for label, idx in refs.items():
        fields[label] = obs[region].to_numpy()[idx.reshape(-1, horizon)[pos].ravel()]
    if not np.isfinite(pd.DataFrame(fields).select_dtypes("number").to_numpy()).all():
        raise ValueError("Nonfinite exogenous feature, endpoint or baseline")
    return fields, stocks, stock_idx, xp, bridge, predicted


def simulate_paths(
    region,
    selected,
    obs,
    pos,
    refs,
    flags,
    cfg,
    *,
    scenario=Scenario(),
    chunk=384,
    progress=None,
):
    fields, stocks, idx, xp, trailing, x = regional_data(
        region, selected, obs, pos, refs, flags, cfg, scenario
    )
    metrics = []
    for mode in cfg["regimes"]:
        tic = time.monotonic()
        catalog = np.stack([cells(s, mode, scenario) for s in stocks])
        past, states = histories(catalog, idx, xp, scenario, save_states=True)
        checks = validate(
            past, efficiency=scenario.round_trip_efficiency, continuous=True
        )
        metrics.append(
            dict(
                region=region, model=mode, scope="past_state", rows=len(past), **checks
            )
        )
        opening = advance(
            catalog,
            idx,
            states,
            pos,
            trailing,
            scenario.max_soc,
            np.sqrt(scenario.round_trip_efficiency),
        )
        del states, past
        outputs = {mode + "_" + name: name for name in KEEP}
        if mode == "vpp":
            outputs.update({"detail_" + name: name for name in DETAIL})
        for k in outputs:
            fields[k] = np.empty(len(x) * cfg["horizon_steps"])
        residuals = {}
        h = cfg["horizon_steps"]
        for start in range(0, len(x), chunk):
            stop = min(len(x), start + chunk)
            rows = slice(start, stop)
            y = forecast_batch(
                catalog, idx[pos[rows]], x[rows], opening[rows], scenario
            )
            for v, val in validate(
                y, efficiency=scenario.round_trip_efficiency
            ).items():
                residuals[v] = max(residuals.get(v, 0.0), val)
            for field, name in outputs.items():
                fields[field][start * h : stop * h] = y[:, :, IX[name]].ravel()
            if progress is not None and (stop == len(x) or (start // chunk) % 5 == 0):
                progress(region, mode, stop, len(x))
        metrics.append(
            dict(
                region=region,
                model=mode,
                scope="issued_path",
                rows=len(x) * h,
                **residuals,
            )
        )
        print(
            region,
            mode,
            len(x),
            "origins",
            round(time.monotonic() - tic, 1),
            "seconds",
            flush=True,
        )
    return pd.DataFrame(fields), pd.DataFrame(metrics)


def identity(root, scenario):
    return dict(
        config=config(),
        books=key(read(root / "books/latest.json")),
        legacy=key(freeze(root)),
        scenario=asdict(scenario),
        timing=ARCHIVE,
        code=source_hashes(
            "accounting", "archive", "acquire", "walkforward", "protocol"
        ),
    )


def verify_region(folder, region):
    record = read(folder / (region + ".json"))
    if (
        record["campaign"] != folder.name
        or record["region"] != region
        or set(record["files"]) != {region + ".parquet", region + "_physics.csv"}
    ):
        raise ValueError("Invalid region cache")
    for name, sig in record["files"].items():
        if hash_file(folder / name) != sig:
            raise ValueError("Damaged simulation cache " + name)
    return record


def verify_manifest(folder, meta):
    if (
        folder.name != meta["campaign"]
        or set(meta["regions"]) != set(REGIONS)
        or set(meta["files"])
        != {"origins.parquet", "target_vintages.parquet", "protocol.json"}
        or key(read(folder / "protocol.json")) != folder.name
    ):
        raise ValueError("Invalid historical campaign")
    for region in REGIONS:
        if verify_region(folder, region) != meta["regions"][region]:
            raise ValueError("Wrong region manifest")
    for name, sig in meta["files"].items():
        if hash_file(folder / name) != sig:
            raise ValueError("Modified campaign file " + name)


def run(root=DEFAULT, *, scenario=Scenario()):
    root = Path(root)
    with stage(root, "walkforward") as result:
        signature = identity(root, scenario)
        dest = root / "paths" / key(signature)
        dest.mkdir(exist_ok=True, parents=True)
        if (dest / "manifest.json").exists():
            meta = read(dest / "manifest.json")
            verify_manifest(dest, meta)
            if scenario == Scenario():
                save(root / "paths/latest.json", meta)
            result.update(cached=dest.name, regions=list(REGIONS))
            return dest
        save(dest / "protocol.json", signature)
        complete = {}
        for r in REGIONS:
            if (dest / (r + ".json")).exists():
                complete[r] = verify_region(dest, r)
        if (
            len(complete) < len(REGIONS)
            or not (dest / "origins.parquet").exists()
            or not (dest / "target_vintages.parquet").exists()
        ):
            selected, obs = matrix(root)
            pos, refs, flags = eligible(selected, obs, config())
            print(
                flags.groupby("partition", sort=False).matched.agg(["sum", "size"]),
                flush=True,
            )
            flags.to_parquet(dest / "origins.parquet", compression="zstd")
            obs.to_parquet(dest / "target_vintages.parquet", compression="zstd")

            def progress(region, mode, done, total):
                event(
                    root,
                    "walkforward",
                    "active",
                    campaign=dest.name,
                    region=region,
                    mode=mode,
                    completed=list(complete),
                    origins=done,
                    total=total,
                )

            for r in REGIONS:
                if r in complete:
                    continue
                d, e = simulate_paths(
                    r,
                    selected,
                    obs,
                    pos,
                    refs,
                    flags,
                    config(),
                    scenario=scenario,
                    progress=progress,
                )
                y = dest / (r + ".parquet")
                z = dest / (r + "_physics.csv")
                d.to_parquet(y, compression="zstd", index=False)
                e.to_csv(z, index=False)
                complete[r] = dict(
                    campaign=dest.name,
                    region=r,
                    rows=len(d),
                    files={y.name: hash_file(y), z.name: hash_file(z)},
                )
                save(dest / (r + ".json"), complete[r])
                del d, e
        if signature != identity(root, scenario):
            raise ValueError("Inputs, source or protocol changed during run")
        meta = dict(
            campaign=dest.name,
            regions=complete,
            files={
                k: hash_file(dest / k)
                for k in ("origins.parquet", "target_vintages.parquet", "protocol.json")
            },
        )
        save(dest / "manifest.json", meta)
        if scenario == Scenario():
            save(root / "paths/latest.json", meta)
        result.update(campaign=dest.name, regions=list(complete))
        return dest


def checked_paths(root=DEFAULT):
    root = Path(root)
    meta = read(root / "paths/latest.json")
    folder = root / "paths" / meta["campaign"]
    if (
        meta != read(folder / "manifest.json")
        or key(identity(root, Scenario())) != folder.name
    ):
        raise ValueError("Stale historical paths")
    verify_manifest(folder, meta)
    return folder


if __name__ == "__main__":
    print(run())
