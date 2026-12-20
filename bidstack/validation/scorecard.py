"""Matched panel scoring. One row per target interval and forecast path."""

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve
from bidstack.layer2.contracts import Q_COLS, nem_series
from bidstack.config import DIURNAL_BLOCKS


def crps(actual, ensemble):
    """Exact empirical CRPS, with the ensemble on the final axis."""
    x = np.sort(np.asarray(ensemble, float), axis=-1)
    n = x.shape[-1]
    return (
        abs(x - np.asarray(actual)[..., None]).mean(-1)
        - (x * (2 * np.arange(n) + 1 - n)).sum(-1) / n**2
    )


def paired_quarter_bootstrap(
    candidate, baseline, quarters, *, draws=2000, seed=0, confidence=0.95
):
    """Resample whole quarters jointly. Negative differences favour candidate."""
    a, b, q = (
        np.asarray(candidate, float),
        np.asarray(baseline, float),
        np.asarray(quarters),
    )
    if (
        a.shape != b.shape
        or q.shape != a.shape
        or not len(a)
        or not np.isfinite(a - b).all()
        or pd.isna(q).any()
    ):
        raise ValueError("paired finite observations and quarter IDs required")
    blocks = pd.Series(a - b).groupby(q).agg(["sum", "count"])
    idx = np.random.default_rng(seed).integers(len(blocks), size=(draws, len(blocks)))
    sample = blocks["sum"].to_numpy()[idx].sum(1) / blocks["count"].to_numpy()[idx].sum(
        1
    )
    lo, hi = np.quantile(sample, [(1 - confidence) / 2, (1 + confidence) / 2])
    return dict(
        delta=float((a - b).mean()),
        lower=float(lo),
        upper=float(hi),
        quarters=len(blocks),
        n=len(q),
    )


def _panel(actual, forecast, time, keys):
    index = [*keys, time]
    a = actual.copy()
    f = forecast.copy()
    a[time] = nem_series(a[time])
    f[time] = nem_series(f[time])
    if "path_id" not in f:
        f["path_id"] = 0
    a = a.set_index(index, verify_integrity=True).sort_index()
    if not len(a) or f.path_id.isna().any():
        raise ValueError("empty or invalid score panel")
    pred = f.set_index(index + ["path_id"], verify_integrity=True)
    target = pd.MultiIndex.from_frame(
        a.index.to_frame(index=False).merge(
            f[["path_id"]].drop_duplicates(), how="cross"
        )
    )
    if len(pred) != len(target) or not target.isin(pred.index).all():
        raise ValueError("unmatched paths or intervals")
    pred = pred.reindex(target)

    def matrices(cols):
        y = a[cols].to_numpy(float)
        z = pred[cols].to_numpy(float).reshape(len(a), -1, len(cols)).transpose(0, 2, 1)
        if not np.isfinite(y).all() or not np.isfinite(z).all():
            raise ValueError("missing score values")
        return y, z

    return a, matrices


def _mae(rows, label, a, err, columns, mask, tight_weight):
    m = a.coupled_margin_300.to_numpy(float)
    for c in columns:
        e = err[mask, Q_COLS.index(c)]
        if not len(e):
            continue
        capacity = a.maxavail_mw.to_numpy(float)[mask].mean()
        rows.append(
            dict(
                period=label,
                knot=c,
                n=len(e),
                mae_mw=e.mean(),
                normalized_mae=e.mean() / capacity if capacity > 0 else np.nan,
                weighted_mae_mw=np.average(
                    e, weights=np.where(m[mask] < 1000, tight_weight, 1.0)
                ),
            )
        )


def scorecard(
    actual_hourly,
    pred_hourly,
    actual_hh,
    pred_hh,
    *,
    keys=("region_id",),
    tight_weight=2.0,
    event_threshold=0.0
):
    """Score one region/lead/mode at a time. Inputs include coupled_margin_300
    (actual hourly, actual and predicted HH). Optional vre_mw_lgc_pegged is MW.
    Flat reference uses the same forecast's hourly block means.
    """
    a, h = _panel(actual_hourly, pred_hourly, "hour_start", keys)
    b, hh = _panel(actual_hh, pred_hh, "evening_hh_start", keys)
    times = a.index.get_level_values("hour_start")
    scan = b.index.get_level_values("evening_hh_start")
    if (
        not ((scan.hour >= 15) & (scan.hour < 21) & (scan.minute % 30 == 0)).all()
        or (times.minute != 0).any()
    ):
        raise ValueError("wrong grid")

    def day_keys(df, t):
        k = df.index.to_frame(index=False)[list(keys)]
        k["day"] = t.normalize()
        return pd.MultiIndex.from_frame(k)

    days, half_days = day_keys(a, times), day_keys(b, scan)
    if (
        not days.value_counts().eq(24).all()
        or not half_days.value_counts().eq(12).all()
        or set(days) != set(half_days)
    ):
        raise ValueError("complete matched days required")
    y, z = h(Q_COLS)
    yh, zh = hh(Q_COLS)
    if (
        not np.isfinite(a.coupled_margin_300).all()
        or not np.isfinite(a.maxavail_mw).all()
        or not np.isfinite(b.maxavail_mw).all()
    ):
        raise ValueError("missing margin or capacity")
    err = abs(y - np.median(z, axis=-1))
    hh_err = abs(yh - np.median(zh, axis=-1))
    actual_m, pred_m = hh(["coupled_margin_300"])
    margin = pd.Series(actual_m[:, 0])
    minima = margin.groupby(half_days).idxmin().to_numpy()
    tightest = np.zeros(len(b), bool)
    tightest[minima] = True
    rows = []
    peak = ["q_0", "q_100", "q_300"]
    solar = (times.hour >= 9) & (times.hour < 16)
    _mae(
        rows,
        "evening",
        a,
        err,
        peak,
        (times.hour >= 16) & (times.hour < 21),
        tight_weight,
    )
    _mae(rows, "tightest_hh", b, hh_err, peak, tightest, tight_weight)
    _mae(rows, "solar", a, err, ["q_neg50", "q_neg15", "q_0"], solar, tight_weight)
    _mae(rows, "overnight", a, err, ["q_75"], times.hour < 6, tight_weight)
    lgc = np.nan
    if "vre_mw_lgc_pegged" in a and "vre_mw_lgc_pegged" in pred_hourly:
        vy, vz = h(["vre_mw_lgc_pegged"])
        lgc = float(abs(vy - np.median(vz, axis=2))[solar].mean())
    p10, p50, p90 = np.quantile(z, [0.1, 0.5, 0.9], axis=-1)
    distribution = pd.DataFrame(
        dict(
            knot=Q_COLS,
            n=len(a),
            crps=crps(y, z).mean(0),
            p10=(y <= p10).mean(0),
            p50=(y <= p50).mean(0),
            p90=(y <= p90).mean(0),
            coverage80=((p10 <= y) & (y <= p90)).mean(0),
            width80=(p90 - p10).mean(0),
        )
    )
    block = np.select(
        [times.hour < end for _, _, end, _ in DIURNAL_BLOCKS], list(range(5))
    )
    flat = (
        pd.DataFrame(z.reshape(len(a), -1))
        .groupby([days, block])
        .transform("mean")
        .to_numpy()
        .reshape(z.shape)
    )
    shape = pd.DataFrame(
        {"mae_mw": err.mean(1), "flat_mae_mw": abs(y - np.median(flat, axis=2)).mean(1)}
    )
    shape = (
        shape.groupby([a.index.get_level_values(c) for c in keys]).mean().reset_index()
    )
    observed = margin.groupby(half_days).min().to_numpy() < event_threshold
    probability = (
        pd.DataFrame(pred_m[:, 0]).groupby(half_days).min().to_numpy() < event_threshold
    ).mean(axis=1)
    if observed.any():
        precision, recall, thresholds = precision_recall_curve(observed, probability)
    else:
        thresholds = np.unique(probability)
        precision = np.r_[np.zeros(len(thresholds)), 1.0]
        recall = np.full(len(precision), np.nan)
    events = dict(
        days=len(observed),
        observed=int(observed.sum()),
        expected=float(probability.sum()),
        count_bias=float(probability.sum() - observed.sum()),
        brier=float(((probability - observed) ** 2).mean()),
        pr=pd.DataFrame(
            dict(
                precision=precision, recall=recall, threshold=np.r_[thresholds, np.nan]
            )
        ),
    )
    return dict(
        point=pd.DataFrame(rows),
        distribution=distribution,
        shape=shape,
        lgc_mae_mw=lgc,
        events=events,
    )
