"""Optional independent validation against aggregate meter or VPP observations.

No automatic extrapolation from a panel to a region. No per-household IDs or
meter traces are required. Observations never become model training inputs.
"""

from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

from .jobs import stage
from .metrics import event_scores, score_episodes
from .prospective import original_issues, read_issue
from .storage import REGIONS, hash_file, key, save, now
from .vintages import STEP, nem_time

SCOPES = {"fleet", "fleet_sample", "enrolled_vpp", "vpp_sample"}
REQUIRED = (
    "region",
    "delivery_end",
    "received",
    "scope",
    "source",
    "net_mw",
    "rated_mw",
    "sites",
)


def observations(raw, asof):
    if raw.empty or not set(REQUIRED) <= set(raw):
        raise ValueError("Incomplete telemetry contract")
    d = raw[
        list(REQUIRED)
        + [k for k in ("dispatch_confirmed", "opening_soc_frac") if k in raw]
    ].copy()
    d["delivery_end"] = d.delivery_end.map(nem_time)
    d["received"] = d.received.map(nem_time)
    if (
        d[list(REQUIRED)].isna().any().any()
        or d.source.astype(str).str.strip().eq("").any()
    ):
        raise ValueError("Missing telemetry source or value")
    d = d.loc[d.received <= nem_time(asof)].copy()
    if (
        d.empty
        or not d.delivery_end.dt.floor(STEP).eq(d.delivery_end).all()
        or (d.received < d.delivery_end).any()
        or not d.region.isin(REGIONS).all()
        or not d.scope.isin(SCOPES).all()
    ):
        raise ValueError("Missing, premature or invalid telemetry")
    if d.duplicated(["region", "delivery_end", "scope", "source"]).any():
        raise ValueError("Select one observed revision per source, scope and interval")
    for k in ("net_mw", "rated_mw", "sites"):
        d[k] = pd.to_numeric(d[k], errors="raise")
    if (
        not np.isfinite(d[["net_mw", "rated_mw", "sites"]]).all().all()
        or (d.rated_mw <= 0).any()
        or (d.sites < 1).any()
        or (d.sites % 1 != 0).any()
        or (d.net_mw.abs() > d.rated_mw + 1.0e-6).any()
    ):
        raise ValueError("Nonphysical telemetry")
    if (
        "dispatch_confirmed" in d
        and not d.dispatch_confirmed.dropna().isin([0, 1]).all()
    ):
        raise ValueError("Dispatch confirmation must be binary or missing")
    if "opening_soc_frac" in d and not d.opening_soc_frac.dropna().between(0, 1).all():
        raise ValueError("Invalid observed SOC")
    return d


def assess(pred, obs):
    """Compare AC power, and optionally independent VPP dispatch events or SOC."""
    if pred.duplicated(["region", "origin", "delivery_end"]).any():
        raise ValueError("Duplicate issue")
    rows = []
    events = []
    for (region, source, scope), g in obs.groupby(["region", "source", "scope"]):
        scenario = pred[pred.region == region]
        matched = scenario.merge(
            g, on=["region", "delivery_end"], validate="many_to_one", how="left"
        )
        for lead, b in matched.groupby("lead"):
            valid = b.dropna(subset=["net_mw"]).sort_values("delivery_end")
            vpp = scope in ("enrolled_vpp", "vpp_sample")
            models = (
                {"enrolled": "detail_vpp_net_mw"}
                if vpp
                else {m: m + "_net_mw" for m in ("single", "passive", "tariff", "vpp")}
            )
            for method, column in models.items():
                metrics = dict(
                    region=region,
                    source=source,
                    scope=scope,
                    lead=lead,
                    model=method,
                    eligible=len(b),
                    matched=len(valid),
                    sample_only=scope.endswith("_sample"),
                )
                if len(valid):
                    fleet_mw = valid["detail_vpp_mw" if vpp else "detail_fleet_mw"]
                    if (fleet_mw <= 0).any():
                        raise ValueError("No modelled comparison capacity")
                    change = valid[column] - valid.net_mw
                    metrics.update(
                        min_observed_sites=int(valid.sites.min()),
                        max_observed_sites=int(valid.sites.max()),
                        measured_to_model_capacity=(valid.rated_mw / fleet_mw).mean(),
                        per_unit_mae=(
                            valid[column] / fleet_mw - valid.net_mw / valid.rated_mw
                        )
                        .abs()
                        .mean(),
                    )
                    if not metrics["sample_only"]:
                        metrics.update(
                            mae_mw=change.abs().mean(),
                            bias_mw=change.mean(),
                            rmse_mw=np.sqrt((change**2).mean()),
                        )
                    if vpp and "opening_soc_frac" in valid:
                        err = (
                            valid.detail_vpp_soc_start_frac - valid.opening_soc_frac
                        ).dropna()
                        metrics.update(soc_samples=len(err), soc_mae=err.abs().mean())
                rows.append(metrics)
            if vpp and "dispatch_confirmed" in valid:
                known = valid.dropna(subset=["dispatch_confirmed"])
                if len(known):
                    alert = known.detail_vpp_discharge_mw > 0.25 * known.detail_vpp_mw
                    truth = known.dispatch_confirmed.astype(bool)
                    events.append(
                        dict(
                            region=region,
                            source=source,
                            scope=scope,
                            lead=lead,
                            rows=len(known),
                            **event_scores(truth, alert),
                            **score_episodes(known.delivery_end, truth, alert),
                        )
                    )
    if not any(r["matched"] for r in rows):
        raise ValueError("No independent observations match issued forecasts")
    return pd.DataFrame(rows), pd.DataFrame(events)


def run(root, path):
    root = Path(root)
    path = Path(path)
    with stage(root, "telemetry") as result:
        available = now()
        digest = hash_file(path)
        data = observations(pd.read_csv(path), available)
        if digest != hash_file(path):
            raise ValueError("Telemetry changed during scoring")
        picked, _ = original_issues(root)
        if not picked:
            raise ValueError("No eligible prospective forecasts")
        pred = pd.concat(
            [read_issue(folder)[0] for folder in picked.values()], ignore_index=True
        )
        scores, events = assess(pred, data)
        manifest = dict(
            input_sha256=digest,
            observations=key(data.fillna("").to_dict("records")),
            issues={p.name: hash_file(p / "manifest.json") for p in picked.values()},
            code=hash_file(Path(__file__)),
            promoted=False,
        )
        dest = root / "telemetry" / key(manifest)
        dest.mkdir(parents=True, exist_ok=True)
        scores.to_csv(dest / "meter.csv", index=False)
        events.to_csv(dest / "confirmed_events.csv", index=False)
        save(
            dest / "manifest.json",
            dict(
                identity=manifest,
                asof=available,
                files={
                    p: hash_file(dest / p)
                    for p in ("meter.csv", "confirmed_events.csv")
                },
            ),
        )
        result.update(job=dest.name)
        return dest
