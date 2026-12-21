"""Matched evaluation on observable demand and separate simulated diagnostics."""

from __future__ import annotations
import numpy as np
import pandas as pd

from .protocol import BASELINES, BATTERY
from .vintages import STEP


def divide(x, y):
    return float(x) / float(y) if y > 0 else np.nan


def event_scores(actual, alert):
    a = np.asarray(actual, dtype=bool)
    b = np.asarray(alert, dtype=bool)
    tp = int((a & b).sum())
    fp = int((~a & b).sum())
    return dict(
        events=int(a.sum()),
        alerts=int(b.sum()),
        hits=tp,
        false_alerts=fp,
        missed_events=int(a.sum()) - tp,
        precision=divide(tp, b.sum()),
        recall=divide(tp, a.sum()),
        false_positive_rate=divide(fp, (~a).sum()),
        f1=divide(2 * tp, a.sum() + b.sum()),
    )


def statistics(d, method):
    y = d.truth.to_numpy()
    p = d[method].to_numpy()
    e = p - y
    ab = np.abs(e)
    radius = d[method + "_radius"].to_numpy()
    if not np.isfinite(np.stack([y, p, radius])).all() or (radius < 0).any():
        raise ValueError("Nonfinite or invalid scoring input")
    flag = y >= d.event_threshold.to_numpy()
    base = np.abs(d.aemo.to_numpy() - y).mean()
    mae = ab.mean()
    return dict(
        method=method,
        rows=len(d),
        origins=d.origin.nunique(),
        days=d.origin.dt.normalize().nunique(),
        mae_mw=mae,
        bias_mw=e.mean(),
        rmse_mw=np.sqrt(np.mean(e**2)),
        p95_abs_mw=np.quantile(ab, 0.95),
        skill_vs_aemo=1.0 - divide(mae, base),
        peak_mae_mw=divide(ab[flag].sum(), flag.sum()),
        coverage=np.mean(ab <= radius),
        width_mw=2 * radius.mean(),
        **event_scores(flag, d[method + "_alert"]),
    )


def peak_and_ramp(d, method, horizon=12):
    if d.origin.nunique() * horizon != len(d) or not d.origin.is_monotonic_increasing:
        raise ValueError("Peak and ramp metrics require complete ordered paths")
    a = d.truth.to_numpy().reshape(-1, horizon)
    b = d[method].to_numpy().reshape(-1, horizon)
    if not np.all(d.lead.to_numpy().reshape(-1, horizon) == np.arange(1, horizon + 1)):
        raise ValueError("Unsorted or incomplete leads")
    ramp = np.diff(b, axis=1) - np.diff(a, axis=1)
    return dict(
        method=method,
        origins=len(a),
        peak_mw_mae=np.abs(b.max(axis=1) - a.max(axis=1)).mean(),
        trough_mw_mae=np.abs(b.min(axis=1) - a.min(axis=1)).mean(),
        peak_timing_mae_minutes=30 * np.abs(b.argmax(axis=1) - a.argmax(axis=1)).mean(),
        trough_timing_mae_minutes=30
        * np.abs(b.argmin(axis=1) - a.argmin(axis=1)).mean(),
        half_hour_ramp_mae_mw=np.abs(ramp).mean(),
        half_hour_ramp_bias_mw=ramp.mean(),
    )


def episodes(times, flag):
    """Return inclusive boundaries. Never bridge an unobserved interval."""
    t = pd.DatetimeIndex(times)
    if not t.is_monotonic_increasing or t.has_duplicates:
        raise ValueError("Score one ordered forecast lead per delivery")
    z = np.asarray(flag, dtype=bool)
    if z.shape != (len(t),):
        raise ValueError("Event shape mismatch")
    idx = np.flatnonzero(z)
    if not len(idx):
        return np.empty((0, 2), dtype=int)
    br = np.flatnonzero((np.diff(idx) > 1) | (np.diff(t[idx].asi8) != STEP.value)) + 1
    return np.column_stack([idx[np.r_[0, br]], idx[np.r_[br - 1, len(idx) - 1]]])


def score_episodes(times, actual, alert):
    """Greedy one-to-one temporal overlap. A long alarm earns at most one hit."""
    a = episodes(times, actual)
    b = episodes(times, alert)
    pairs = []
    i = j = 0
    t = pd.DatetimeIndex(times)
    while i < len(a) and j < len(b):
        if a[i, 1] < b[j, 0]:
            i += 1
            continue
        if b[j, 1] < a[i, 0]:
            j += 1
            continue
        start = (t[b[j, 0]] - t[a[i, 0]]) / pd.Timedelta(minutes=1)
        duration = (b[j, 1] - b[j, 0] - a[i, 1] + a[i, 0]) * 30
        pairs.append((start, duration))
        i += 1
        j += 1
    k = len(pairs)
    return dict(
        observed_episodes=len(a),
        alert_episodes=len(b),
        matched_episodes=k,
        false_episodes=len(b) - k,
        episode_recall=divide(k, len(a)),
        episode_precision=divide(k, len(b)),
        onset_mae_min=np.mean([abs(p[0]) for p in pairs]) if k else np.nan,
        onset_bias_min=np.mean([p[0] for p in pairs]) if k else np.nan,
        duration_mae_min=np.mean([abs(p[1]) for p in pairs]) if k else np.nan,
    )


def paired_gain(d, reference, candidate, cfg):
    """Circular moving blocks of consecutive NEM origin dates, preserving counts."""
    days = d.origin.dt.normalize()
    frame = pd.DataFrame(
        dict(
            ref=np.abs(d[reference] - d.truth),
            new=np.abs(d[candidate] - d.truth),
            count=1,
            day=days,
        )
    )
    daily = frame.groupby("day")[["ref", "new", "count"]].sum()
    daily = daily.reindex(
        pd.date_range(days.min(), days.max()), fill_value=0
    ).to_numpy()
    n = len(daily)
    block = cfg["bootstrap_block_days"]
    if n < block:
        raise ValueError("Insufficient origin days for bootstrap")
    rng = np.random.default_rng(cfg["seed"])
    starts = rng.integers(n, size=(cfg["bootstrap_draws"], int(np.ceil(n / block))))
    ids = ((starts[:, :, None] + np.arange(block)) % n).reshape(len(starts), -1)[:, :n]
    draws = daily[ids].sum(axis=1)
    usable = (draws[:, 0] > 0) & (draws[:, 2] > 0)
    if not usable.any():
        raise ValueError("No positive reference error for bootstrap")
    sample = 1.0 - draws[usable, 1] / draws[usable, 0]
    lower, upper = np.quantile(sample, [0.025, 0.975])
    return dict(
        reference=reference,
        challenger=candidate,
        draws=int(usable.sum()),
        block_days=block,
        gain=1.0 - divide(daily[:, 1].sum(), daily[:, 0].sum()),
        gain_low=lower,
        gain_high=upper,
    )


def decide(metrics, bundle, boot, matched, cfg):
    """Require evidence beyond the selected comparator and all simpler models."""
    table = {m["method"]: m for m in metrics}
    b = bundle["baseline"]
    c = bundle["candidate"]
    simpler = (*BASELINES, *BATTERY[: BATTERY.index(c)])
    toughest = min(simpler, key=lambda k: table[k]["mae_mw"])
    ref = table[toughest]
    row = table[c]
    if boot["reference"] != b or boot["challenger"] != c:
        raise ValueError("Mismatched paired test")
    gain = 1.0 - divide(row["mae_mw"], ref["mae_mw"])
    checks = dict(
        days=row["days"] >= cfg["min_eval_days"],
        matched=matched >= cfg["min_matched_coverage"],
        gain=gain >= cfg["minimum_relative_gain"],
        confidence=boot["gain_low"] > 0,
        peak=row["peak_mae_mw"] <= ref["peak_mae_mw"] * (1 + cfg["peak_mae_tolerance"]),
        calibration=abs(row["coverage"] - cfg["nominal_coverage"])
        <= cfg["coverage_tolerance"],
        width=row["width_mw"]
        <= ref["width_mw"] * (1 + cfg["interval_width_tolerance"]),
        recall=row["recall"] >= cfg["minimum_event_recall"],
        false_positive_rate=row["false_positive_rate"]
        <= cfg["max_false_positive_rate"],
    )
    return dict(
        baseline=b,
        candidate=c,
        guardrail=toughest,
        matched_share=matched,
        eval_days=row["days"],
        eval_rows=row["rows"],
        baseline_mae_mw=table[b]["mae_mw"],
        candidate_mae_mw=row["mae_mw"],
        aemo_mae_mw=table["aemo"]["mae_mw"],
        control_mae_mw=table["control"]["mae_mw"],
        gain_vs_selected=boot["gain"],
        gain_low=boot["gain_low"],
        gain_high=boot["gain_high"],
        gain_vs_strongest_simpler=gain,
        coverage=row["coverage"],
        width_mw=row["width_mw"],
        peak_mae_mw=row["peak_mae_mw"],
        recall=row["recall"],
        false_positive_rate=row["false_positive_rate"],
        failed_checks=",".join(k for k, v in checks.items() if not v) or "none",
        proxy_statistical_pass=all(checks.values()),
        verified_historical_receipts=False,
        independent_evaluation=False,
        promoted=False,
        retained="aemo",
    )


def price_diagnostic(d):
    """Forecast availability, not a claim of actual VPP response."""
    a = d.price_actual.to_numpy() >= 300.0
    p = d.price.to_numpy() >= 300.0
    action = d.detail_vpp_discharge_mw.to_numpy() > 0.25 * d.detail_vpp_mw.to_numpy()
    energy = d.detail_vpp_headroom_mwh.to_numpy() >= 0.125 * d.detail_vpp_mw.to_numpy()
    joined = p & a
    return dict(
        rows=len(d),
        **event_scores(a, p),
        action_on_spikes=int((a & action).sum()),
        action_rate=divide((a & action).sum(), a.sum()),
        action_when_seen=divide((joined & action).sum(), joined.sum()),
        missed_forecast_no_action=int((a & ~p & ~action).sum()),
        low_energy_seen_no_action=int((joined & ~action & ~energy).sum()),
        enough_energy_seen_no_action=int((joined & ~action & energy).sum()),
        available_share=divide(d.detail_vpp_available_mw.sum(), d.detail_vpp_mw.sum()),
        incremental_mw_when_seen=divide(
            d.detail_incremental_dr_mw.to_numpy()[joined].sum(), joined.sum()
        ),
    )
