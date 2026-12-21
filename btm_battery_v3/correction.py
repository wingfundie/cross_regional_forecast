"""Transparent, frozen corrections to issued AEMO demand. No fleet subtraction.

All scale parameters and weights use training origins only. Control and
battery variants have exactly the same non-battery inputs. Each nested
variant adds the signed demand impact of one physical model, its interaction
with delivery time and its change from the first forecast interval.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .protocol import BASELINES, BATTERY, METHODS, SIMPLE, SPLITS, bands
from .vintages import STEP

RIDGE = 0.01


def features(d, method):
    if method not in ("control", *BATTERY):
        raise ValueError("Not a fitted correction")
    mid = pd.DatetimeIndex(d.delivery_end) - STEP / 2
    a = 2 * np.pi * (mid.hour.to_numpy() + mid.minute.to_numpy() / 60) / 24.0
    z = {
        "aemo": d.aemo,
        "lead": d.lead,
        "price_asinh": np.arcsinh(d.price / 100.0),
        "negative_price": d.price < 0,
        "spike": d.price >= 300,
        "temperature": d.temperature,
        "cooling": (d.temperature - 22.0).clip(lower=0),
        "heating": (15.5 - d.temperature).clip(lower=0),
        "rooftop": d.rooftop,
        "weekend": mid.weekday >= 5,
    }
    for k in range(1, 4):
        z[f"sin{k}"] = np.sin(k * a)
        z[f"cos{k}"] = np.cos(k * a)
    for label in ("persistence", "yesterday", "week"):
        z[label + "_gap"] = d[label] - d.aemo
    if method in BATTERY:
        v = d[method + "_demand_reduction_mw"]
        z.update(
            impact=v,
            impact_evening=v * ((mid.hour >= 16) & (mid.hour < 21)),
            impact_solar=v * ((mid.hour >= 10) & (mid.hour < 16)),
            impact_delta=v - d[method + "_initial_mw"],
        )
    x = pd.DataFrame(z, index=d.index).astype(float)
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("Nonfinite correction feature")
    return x


def with_initial(d, cfg):
    d = d.copy()
    if (
        d.origin.nunique() * cfg["horizon_steps"] != len(d)
        or d.duplicated(["origin", "lead"]).any()
    ):
        raise ValueError("Expected one full path per origin and region")
    if "region" in d and d.region.nunique() != 1:
        raise ValueError("Fit one region at a time")
    if not (
        d.delivery_end == d.origin + pd.to_timedelta(d.lead * 30, unit="min")
    ).all():
        raise ValueError("Delivery timestamp does not match origin and lead")
    first = d.loc[d.lead == 1].set_index("origin")
    d["band"] = bands(d.lead, cfg)
    for m in BATTERY:
        d[m + "_initial_mw"] = d.origin.map(first[m + "_demand_reduction_mw"])
        if d[m + "_initial_mw"].isna().any():
            raise ValueError("Initial battery action missing")
    return d


def fit_ridge(x, y, penalty=RIDGE):
    a = x.to_numpy(dtype=float)
    y = np.asarray(y, dtype=float)
    if (
        len(y) < 2
        or len(a) != len(y)
        or not np.isfinite(y).all()
        or not np.isfinite(a).all()
    ):
        raise ValueError("Incomplete training rows")
    centre = a.mean(axis=0)
    scale = a.std(axis=0)
    scale[scale < 1.0e-9] = 1.0
    u = (a - centre) / scale
    intercept = float(y.mean())
    beta = np.linalg.solve(
        u.T @ u / len(a) + penalty * np.eye(a.shape[1]), u.T @ (y - intercept) / len(a)
    )
    return dict(
        names=list(x.columns),
        n=len(a),
        penalty=penalty,
        mean=centre.tolist(),
        std=scale.tolist(),
        weights=beta.tolist(),
        intercept=intercept,
    )


def predict_residual(x, model):
    if list(x.columns) != model["names"]:
        raise ValueError("Feature contract changed")
    return ((x.to_numpy(dtype=float) - model["mean"]) / model["std"]) @ np.array(
        model["weights"]
    ) + model["intercept"]


def radius(errors, nominal):
    """Finite-sample order statistic. Dependent time series require validation."""
    e = np.abs(np.asarray(errors, dtype=float))
    if not np.isfinite(e).all() or not 0 < nominal < 1:
        raise ValueError("Bad calibration data")
    rank = int(np.ceil((len(e) + 1) * nominal))
    if not len(e) or rank > len(e):
        raise ValueError("Insufficient calibration history")
    return float(np.partition(e, rank - 1)[rank - 1])


def tune_alert(point, outcome, level, scale, max_fpr):
    truth = np.asarray(outcome) >= level
    if not truth.any() or truth.all():
        return dict(trigger=float(level), tuned=False)
    # Fixed grid. Prefer higher F1, then fewer false alarms, then smaller shift.
    choices = []
    for shift in np.linspace(-1.5, 1.5, 31):
        threshold = float(level + scale * shift)
        alert = np.asarray(point) >= threshold
        tp = int(np.sum(truth & alert))
        fp = int(np.sum(~truth & alert))
        if fp / (~truth).sum() > max_fpr:
            continue
        f1 = 2 * tp / (int(truth.sum()) + tp + fp)
        choices.append((f1, -fp, -abs(shift), threshold))
    if not choices:
        return dict(trigger=float(level), tuned=False)
    return dict(trigger=max(choices)[-1], tuned=True)


def mae(truth, y):
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(truth))))


def fit_band(d, cfg):
    """Fit once and score later chronological origins. Evaluation is never read."""
    train = d[d.partition == "train"]
    selection = d[d.partition == "selection"]
    calibration = d[d.partition == "calibration"]
    tuning = d[d.partition == "alert"]
    phases = [train, selection, calibration, tuning]
    if any(not len(p) for p in phases) or any(
        a.delivery_end.max() >= b.origin.min() for a, b in zip(phases, phases[1:])
    ):
        raise ValueError("Empty or overlapping evidence partitions")
    event = float(train.truth.quantile(cfg["event_threshold_quantile"]))
    bundle = dict(
        event_threshold=event,
        models={},
        sizes={p.partition.iat[0]: len(p) for p in phases},
    )
    for method in METHODS:
        if method in SIMPLE:
            spec = {}
        else:
            spec = fit_ridge(features(train, method), train.truth - train.aemo)
        sel = point(selection, method, spec)
        centre = point(calibration, method, spec)
        bound = radius(centre - calibration.truth, cfg["nominal_coverage"])
        trigger = tune_alert(
            point(tuning, method, spec),
            tuning.truth,
            event,
            bound,
            cfg["max_false_positive_rate"],
        )
        bundle["models"][method] = dict(
            spec=spec, selection_mae=mae(selection.truth, sel), radius=bound, **trigger
        )

    def best(names):
        return min(names, key=lambda m: bundle["models"][m]["selection_mae"])

    bundle.update(baseline=best(BASELINES), candidate=best(BATTERY))
    return bundle


def point(d, method, spec):
    if method in SIMPLE:
        return d[method].to_numpy(dtype=float)
    return d.aemo.to_numpy(dtype=float) + predict_residual(features(d, method), spec)


def fit_region(d, cfg):
    work = with_initial(d, cfg)
    if set(work.partition) != set(SPLITS):
        raise ValueError("Incorrect partitions")
    combined = {}
    for band, block in work.groupby("band", sort=True):
        past = block[block.partition != "evaluation"]
        if (
            past.delivery_end.max()
            >= block.loc[block.partition == "evaluation", "origin"].min()
        ):
            raise ValueError("Training evidence overlaps evaluation")
        combined[band] = fit_band(past, cfg)
    return combined


def apply_region(d, bundle, cfg):
    """Inference has no dependency on observed demand or on realised prices."""
    out = with_initial(d, cfg)
    if set(bundle) != set(out.band):
        raise ValueError("Incomplete band bundle")
    parts = []
    for band, block in out.groupby("band", sort=False):
        block = block.copy()
        entry = bundle[band]
        for method, spec in entry["models"].items():
            y = point(block, method, spec["spec"])
            block[method] = y
            block[method + "_radius"] = spec["radius"]
            block[method + "_alert"] = y >= spec["trigger"]
        block["event_threshold"] = entry["event_threshold"]
        for role in ("baseline", "candidate"):
            method = entry[role]
            block[role + "_name"] = method
            for suffix in ("", "_radius", "_alert"):
                block[role + suffix] = block[method + suffix]
        parts.append(block)
    result = pd.concat(parts).sort_values(["origin", "lead"]).reset_index(drop=True)
    if not np.isfinite(result[list(METHODS)].to_numpy()).all():
        raise ValueError("Invalid demand forecast")
    return result
