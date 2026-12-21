"""Read-only research API. It never captures data, fits models or publishes issues."""

from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .engine import simulation
from .fleet import Scenario
from .jobs import config
from .prospective import forecast_slice, verified_shadow, verify_association
from .protocol import bands
from .storage import DEFAULT, REGIONS, read
from .vintages import STEP, nem_time
from .walkforward import checked_paths


@dataclass(frozen=True)
class Result:
    intervals: pd.DataFrame
    provenance: dict


def estimate_btm(
    region,
    start,
    end,
    *,
    mode="passive",
    resolution="30min",
    scenario=Scenario(),
    lag_days=0,
):
    """Inclusive observed historical replay. Never substitute this for an issued forecast."""
    d = simulation(
        region,
        start,
        end,
        mode=mode,
        resolution=resolution,
        scenario=scenario,
        lag_days=lag_days,
    )
    return Result(
        d.reset_index(),
        dict(
            classification="conditional_observed_replay",
            region=region,
            mode=mode,
            resolution=resolution,
            scenario=asdict(scenario),
            fleet_lag_days=lag_days,
            promoted=False,
        ),
    )


def issued_btm(
    region, origin, *, asof=None, first=1, last=12, include_shadow=False, root=DEFAULT
):
    """Read the latest complete default issue written by min(asof, origin).

    A shadow is optional. If explicitly requested, require it to have been
    issued in time for the same physical forecast. Never silently backfill.
    """
    root = Path(root)
    t = nem_time(origin)
    if t.floor(STEP) != t:
        raise ValueError("Origin must be a full NEM half-hour boundary")
    deadline = min(t, nem_time(asof)) if asof is not None else t
    options = []
    for path in (root / "forecasts").glob("*/manifest.json"):
        m = read(path)
        ident = m["identity"]
        when = nem_time(m["written_at"])
        if (
            when <= deadline
            and nem_time(ident["origin"]) == t
            and m["prospective"]
            and ident.get("schema") == "btm-forecast/3.0"
            and not ident["stock_completion"]
            and ident["scenario"] == asdict(Scenario())
            and ident["protocol"] == config()
        ):
            options.append((when, path.parent))
    if not options:
        raise ValueError("No matching on-time forecast at this cutoff")
    written, folder = max(options)
    d = forecast_slice(folder, region, first, last)
    m = read(folder / "manifest.json")
    result = dict(
        classification="measured_receipt",
        forecast=folder.name,
        origin=t,
        issue_time=written,
        receipt_cutoff=m["identity"]["input_cutoff"],
        snapshot=m["identity"]["snapshot"],
        model=m["identity"]["code"],
        promoted=False,
    )
    if include_shadow:
        choices = []
        for path in (root / "shadows").glob("*/manifest.json"):
            extra = read(path)
            if (
                extra["identity"]["physical_issue"] == folder.name
                and extra["prospective"]
                and nem_time(extra["written_at"]) <= deadline
            ):
                choices.append((nem_time(extra["written_at"]), path.parent))
        if not choices:
            raise ValueError("No on-time shadow for this forecast and cutoff")
        shadow_at, shadow = max(choices)
        spec = verified_shadow(shadow)
        verify_association(spec, folder)
        more = pd.read_csv(
            shadow / "shadow.csv", parse_dates=["origin", "delivery_end"]
        )
        by = ["region", "origin", "delivery_end", "lead"]
        cols = [
            "candidate_name",
            "candidate",
            "baseline_name",
            "baseline",
            "candidate_alert",
            "shadow_low_mw",
            "shadow_high_mw",
            "shadow_adjustment_mw",
        ]
        d = d.merge(more[by + cols], on=by, how="left", validate="one_to_one")
        if d[cols].isna().any().any():
            raise ValueError("Incomplete shadow output")
        result.update(
            shadow=shadow.name,
            shadow_written=shadow_at,
            bundle=spec["identity"]["model"],
        )
    return Result(d.reset_index(drop=True), result)


def demand_response_curve(region, *, root=DEFAULT):
    """Conditional response by predicted price, lead and projected opening charge.

    Uses evaluation origins only. Every bin reports support. No inference of
    actual household dispatch, supply offers or a causal price elasticity.
    """
    if region not in REGIONS:
        raise ValueError("Unknown region")
    paths = checked_paths(root)
    d = pd.read_parquet(
        paths / (region + ".parquet"),
        filters=[("partition", "=", "evaluation")],
        columns=[
            "origin",
            "delivery_end",
            "price",
            "lead",
            "detail_vpp_soc_start_frac",
            "detail_vpp_net_mw",
            "detail_incremental_dr_mw",
            "vpp_demand_reduction_mw",
        ],
    )
    d["band"] = bands(d.lead)
    d["forecast_price"] = pd.cut(
        d.price, [-np.inf, 0, 100, 300, 1000, np.inf], right=False
    )
    d["opening_soc"] = pd.cut(
        d.detail_vpp_soc_start_frac,
        [0, 0.2, 0.5, 0.8, 1.000001],
        right=False,
        labels=["0-20%", "20-50%", "50-80%", "80-100%"],
    )
    d["hour"] = (d.delivery_end - STEP).dt.hour
    rows = (
        d.groupby(["band", "hour", "forecast_price", "opening_soc"], observed=True)
        .agg(
            rows=("origin", "size"),
            origins=("origin", "nunique"),
            deliveries=("delivery_end", "nunique"),
            enrolled_net_mw=("detail_vpp_net_mw", "mean"),
            incremental_dr_mw=("detail_incremental_dr_mw", "mean"),
            regional_demand_reduction_mw=("vpp_demand_reduction_mw", "mean"),
        )
        .reset_index()
    )
    if rows.rows.sum() != len(d):
        raise ValueError("Unclassified outcomes")
    return Result(
        rows,
        dict(
            region=region,
            classification="archive_proxy",
            campaign=paths.name,
            price_unit="AUD/MWh",
            time_zone="fixed NEM",
            promoted=False,
        ),
    )
