"""Quarterly risk from complete, simultaneous regional evening stacks."""

import numpy as np
from bidstack.config import NEM_REGIONS
from bidstack.layer25.fast_margin import KNOTS


def daily_minima(margins):
    """[path, day, 12 interval ends, price, region] -> one minimum per day."""
    a = np.asarray(margins)
    if a.ndim != 5 or a.shape[2:] != (12, 3, 5) or not np.isfinite(a).all():
        raise ValueError("expected complete 12-half-hour, 3-price, 5-region panels")
    return a.min(axis=2)


def path_metrics(daily):
    tight = daily < 0
    runs = np.zeros_like(tight[:, 0], dtype=int)
    longest = runs.copy()
    for active in tight.swapaxes(0, 1):
        runs = (runs + 1) * active
        np.maximum(longest, runs, out=longest)
    return dict(
        tight_days=tight.sum(axis=1),
        worst_deficit_mw=np.maximum(0.0, -daily.min(axis=1)),
        longest_spell=longest,
    )


def select_paths(metrics):
    """Nearest scaled median vector and nearest P90 of equal-weight scaled risk."""
    x = np.column_stack([v.reshape(len(v), -1) for v in metrics.values()])
    scale = x.std(axis=0)
    z = (x - np.median(x, axis=0)) / np.where(scale > 0, scale, 1.0)
    risk = z.mean(axis=1)
    return {
        "representative": int(np.argmin((z * z).sum(axis=1))),
        "p90": int(np.argmin(abs(risk - np.quantile(risk, 0.9)))),
    }


def summarize_risk(coupled, isolated):
    rows = []
    paths = {}
    for mode, values in [("coupled", coupled), ("isolated", isolated)]:
        daily = daily_minima(values)
        metrics = path_metrics(daily)
        if mode == "coupled":
            paths = select_paths(metrics)
        counts = metrics["tight_days"]
        q = np.quantile(counts, [0.1, 0.5, 0.9], axis=0)
        for i, price in enumerate(KNOTS):
            for j, region in enumerate(NEM_REGIONS):
                rows.append(
                    dict(
                        region_id=region,
                        price=price,
                        mode=mode,
                        mean=float(counts[:, i, j].mean()),
                        p10=float(q[0, i, j]),
                        p50=float(q[1, i, j]),
                        p90=float(q[2, i, j]),
                        worst_deficit_mw=float(
                            metrics["worst_deficit_mw"][:, i, j].max()
                        ),
                        longest_spell=int(metrics["longest_spell"][:, i, j].max()),
                    )
                )
    return rows, paths
