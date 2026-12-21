"""Optional evaluation of issued price and PV paths. Outcomes never feed a decision."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd

from .capture import stamp
from .metrics import event_scores
from .protocol import bands
from .sources import actuals
from .storage import REGIONS, fetch, listing, now, read, save
from .vintages import FIVE, STEP, nem_time


def target_keys(ends):
    """DISPATCHIS names delivery ends. Rooftop measurement filenames are half an hour later."""
    return dict(
        dispatch={end - i * FIVE for end in ends for i in range(6)},
        pv_actual={end + STEP for end in ends},
    )


def releases(root, ends, *, online=False):
    cache_file = Path(root) / "forward_outcomes" / "input_releases.json"
    cache = read(cache_file) if cache_file.exists() else {}
    wanted = target_keys(ends)
    if online and ends:
        queue = [
            (k, url)
            for k in wanted
            for url in listing(k)
            if stamp(url) in wanted[k] and url not in cache
        ]
        with ThreadPoolExecutor(max_workers=3) as workers:
            for record in workers.map(lambda x: fetch(root, *x), queue):
                cache[record["url"]] = record
                save(cache_file, cache)
    return [m for url, m in sorted(cache.items()) if stamp(url) in wanted[m["product"]]]


def measured_panel(root, sources, ends):
    """Use first complete releases across the five regions, preserving publication IDs."""
    native = []
    present = nem_time(now())
    grid = pd.DatetimeIndex(sorted(ends), name="delivery_end")
    if (
        not grid.floor(STEP).equals(grid)
        or grid.has_duplicates
        or (grid > present).any()
    ):
        raise ValueError("Invalid outcome grid")
    expected = target_keys(ends)
    for item in sources:
        k = item["product"]
        if k not in expected or stamp(item["url"]) not in expected[k]:
            raise ValueError("Unrequested input observation")
        d = actuals(root, item)
        target = stamp(item["url"]) - (STEP if k == "pv_actual" else pd.Timedelta(0))
        d = d[(d.time == target) & (d["product"] == k)].copy()
        if d.empty or (d.issued > present).any() or (d.receipt > present).any():
            raise ValueError("Input observation with wrong date or receipt")
        native.append(d)
    if native:
        raw = pd.concat(native, ignore_index=True)
        raw = raw[np.isfinite(raw[list(REGIONS)]).all(axis=1)].sort_values(
            ["product", "time", "issued", "receipt", "run_id"]
        )
        raw = raw.drop_duplicates(["product", "time"], keep="first")
    else:
        raw = pd.DataFrame(columns=["product", "time", *REGIONS])
    observed = raw.loc[raw["product"] == "dispatch"].set_index("time")
    dispatch = observed[list(REGIONS)].astype(float)
    native_grid = pd.DatetimeIndex(sorted(expected["dispatch"]))
    ticks = dispatch.reindex(native_grid).to_numpy().reshape(len(grid), 6, len(REGIONS))
    count = np.isfinite(ticks).all(axis=2).sum(axis=1)
    price = pd.DataFrame(ticks.mean(axis=1), columns=REGIONS, index=grid)
    price.loc[count != 6, :] = np.nan
    solar = (
        raw.loc[raw["product"] == "pv_actual"]
        .set_index("time")[list(REGIONS)]
        .astype(float)
    )
    solar = solar.reindex(grid)
    table = pd.concat(
        [
            pd.DataFrame(
                dict(
                    delivery_end=grid,
                    region=r,
                    native_ticks=count,
                    actual_price=price[r].to_numpy(),
                    actual_solar=solar[r].to_numpy(),
                )
            )
            for r in REGIONS
        ],
        ignore_index=True,
    )
    return table, raw


def score(physical, observations, cutoff):
    keys = ["region", "delivery_end"]
    if physical.duplicated(["origin", *keys]).any():
        raise ValueError("Duplicate prospective prediction")
    df = physical.merge(observations, on=keys, how="left", validate="many_to_one")
    if not (df.delivery_end == df.origin + df.lead * STEP).all():
        raise ValueError("Input evaluation on mismatched lead")
    df["band"] = bands(df.lead)
    result = []

    def record(s, region, band):
        d = s[s.delivery_end <= cutoff]
        known = d[d.actual_price.notna()]
        solar = d[d.actual_solar.notna()]
        active = solar[(solar.actual_solar > 1.0) | (solar.rooftop_mw > 1.0)]
        spikes = known.actual_price >= 300.0
        alarm = known.price_forecast >= 300.0
        action = known.detail_vpp_discharge_mw > 0.25 * known.detail_vpp_mw
        result.append(
            dict(
                region=region,
                band=band,
                scheduled=len(s),
                due=len(d),
                price_rows=len(known),
                distinct_price_ends=known.delivery_end.nunique(),
                incomplete_prices=len(d) - len(known),
                price_mae_aud_mwh=(known.price_forecast - known.actual_price)
                .abs()
                .mean(),
                price_bias_aud_mwh=(known.price_forecast - known.actual_price).mean(),
                **event_scores(spikes, alarm),
                simulated_action_on_spike=int((spikes & action).sum()),
                pv_rows=len(solar),
                distinct_pv_ends=solar.delivery_end.nunique(),
                pv_mae_mw=(solar.rooftop_mw - solar.actual_solar).abs().mean(),
                pv_active_rows=len(active),
                pv_active_mae_mw=(active.rooftop_mw - active.actual_solar).abs().mean(),
            )
        )

    for r in REGIONS:
        q = df.loc[df.region == r]
        record(q, r, "all")
        for band, sub in q.groupby("band", observed=True, sort=True):
            record(sub, r, band)
    return pd.DataFrame(result)


def evaluate(root, folders, cutoff, sources):
    cols = [
        "origin",
        "region",
        "delivery_end",
        "lead",
        "price_forecast",
        "rooftop_mw",
        "detail_vpp_discharge_mw",
        "detail_vpp_mw",
    ]
    d = pd.concat(
        [
            pd.read_csv(
                f / "forecast.csv", parse_dates=["delivery_end", "origin"], usecols=cols
            )
            for f in folders
        ],
        ignore_index=True,
    )
    ends = set(d.loc[d.delivery_end <= cutoff, "delivery_end"])
    panel, raw = measured_panel(root, sources, ends)
    return {
        "input_scores.csv": score(d, panel, cutoff),
        "input_actuals.csv": panel,
        "input_native.csv": raw,
    }
