"""Shared model interfaces. Forecast a full horizon, then subset the result."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from .drivers import drivers
from .fleet import RESERVE, Scenario, cells, stocks_from_v2
from .physics import COLUMNS, predict, replay
from .storage import ROOT, REGIONS, hash_file
from .vintages import STEP, FIVE, check_grid, nem_time
from .jobs import config

MARKET = ROOT / "data/btm_battery/market"


def source_hashes(*extra):
    files = (
        "__init__",
        "storage",
        "vintages",
        "sources",
        "fleet",
        "physics",
        "drivers",
        "engine",
        "jobs",
        *extra,
    )
    return {f: hash_file(Path(__file__).with_name(f + ".py")) for f in files}


def initial_state(matrix, scenario):
    return np.clip(np.full(len(matrix), 0.35), matrix[:, RESERVE], scenario.max_soc)


def histories(catalog, indices, x, scenario, step=STEP, *, save_states=False):
    if (
        len(x) == 0
        or len(x) != len(indices)
        or x.shape[1] != 9
        or not np.isfinite(x).all()
    ):
        raise ValueError("Missing state drivers")
    if min(indices) < 0 or max(indices) >= len(catalog):
        raise ValueError("Unavailable as-of fleet")
    first = catalog[indices[0]]
    return replay(
        catalog,
        indices,
        x,
        scenario.max_soc,
        np.sqrt(scenario.round_trip_efficiency),
        step / pd.Timedelta(hours=1),
        initial_state(first, scenario),
        first,
        save_states,
    )


def forecast_batch(catalog, indices, x, state, scenario, *, incremental=True):
    if x.ndim != 3 or x.shape != (len(indices), config()["horizon_steps"], 9):
        raise ValueError("Plan the complete fixed forecast horizon before slicing")
    if (
        state.shape != (len(indices), catalog.shape[1])
        or not np.isfinite(state).all()
        or not np.isfinite(x).all()
        or min(indices) < 0
        or max(indices) >= len(catalog)
    ):
        raise ValueError("Invalid initial state, driver or fleet")
    return predict(
        catalog,
        indices,
        x,
        state,
        scenario.max_soc,
        np.sqrt(scenario.round_trip_efficiency),
        scenario.cycle_cost,
        scenario.terminal_value,
        incremental,
    )


def one_path(stock, mode, scenario, past, future):
    one = cells(stock, mode, scenario)[None]
    _, state = histories(one, np.zeros(len(past), dtype=np.int64), past, scenario)
    pred = forecast_batch(one, np.array([0]), future[None], state, scenario)
    return pd.DataFrame(pred[0], columns=COLUMNS)


def asof_indices(times, stocks, lag_days):
    # A reported month closes at the *end* of its last civil day.
    eligible = pd.DatetimeIndex([s.month_end for s in stocks]) + pd.Timedelta(
        days=1 + lag_days
    )
    if not eligible.is_monotonic_increasing or eligible.has_duplicates or lag_days < 0:
        raise ValueError("Invalid stock vintage order or lag")
    idx = np.searchsorted(eligible, pd.DatetimeIndex(times), side="right") - 1
    if (idx < 0).any():
        raise ValueError("No eligible earlier fleet")
    return idx


def historical_inputs(region, five=False):
    if region not in REGIONS:
        raise ValueError("Unknown region")
    filt = [("region", "=", region)]
    hh = (
        pd.read_parquet(
            MARKET / "nem_market_30min.parquet",
            filters=filt,
            columns=["time", "rrp", "rooftop", "temp_c", "n_5min_obs"],
        )
        .set_index("time")
        .sort_index()
    )
    if not five:
        return hh
    native = (
        pd.read_parquet(
            MARKET / "nem_market_5min_recent.parquet",
            filters=filt,
            columns=["time", "rrp"],
        )
        .set_index("time")
        .sort_index()
    )
    # An interval ending 13:05 belongs to the block ending 13:30. This join
    # is ONLY for observed historical reconstruction, never for forecast inputs.
    return native.join(
        hh[["rooftop", "temp_c", "n_5min_obs"]], on=native.index.ceil(STEP), how="left"
    ).drop(columns="key_0", errors="ignore")


def simulation(
    region,
    start,
    end,
    *,
    mode="passive",
    scenario=Scenario(),
    resolution="30min",
    lag_days=0,
):
    """Conditional historical estimate with an anchor fixed per contiguous data block."""
    if resolution not in ("30min", "5min"):
        raise ValueError("Unsupported resolution")
    a, b = nem_time(start), nem_time(end)
    five = resolution == "5min"
    step = FIVE if five else STEP
    d = historical_inputs(region, five)
    # Avoid selecting a new anchor after accidental internal data loss.
    anchor = pd.Timestamp("2023-09-01 00:30")
    if five:
        anchor = pd.Timestamp(
            "2025-12-01 00:05"
            if a >= pd.Timestamp("2025-12-01")
            else "2025-01-10 00:05"
        )
    if a < anchor or a > b:
        raise ValueError("Requested start is outside the model block")
    d = d.loc[anchor:b]
    check_grid(d.index, anchor, b, step, description="history and warm-up")
    check_grid(d.loc[a:b].index, a, b, step)
    if not (d.n_5min_obs == 6).all():
        raise ValueError("Incomplete native block")
    stocks = stocks_from_v2(region)
    idx = asof_indices(d.index - step, stocks, lag_days)
    catalog = np.stack([cells(s, mode, scenario) for s in stocks])
    dc = np.array([s.pv_dc_mw for s in stocks])[idx]
    x = drivers(d.index, region, d.temp_c, d.rooftop, dc, d.rrp, scenario, step=step)
    y, _ = histories(catalog, idx, x, scenario, step)
    out = pd.DataFrame(y, columns=COLUMNS, index=d.index)
    out["rrp"] = d.rrp
    out["region"] = region
    out["basis"] = "conditional_observed_replay"
    out["stock_month"] = pd.DatetimeIndex([s.month_end for s in stocks])[idx]
    return out.loc[a:b].copy()
