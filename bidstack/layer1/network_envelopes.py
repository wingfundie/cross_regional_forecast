"""Conditional empirical dispatch limits, not secure physical transfer ratings."""

import numpy as np
import pandas as pd
from bidstack.config import LOCAL_MOUNTS as M

LINKS = (
    "QNI",
    "Directlink",
    "VNI",
    "Heywood",
    "Murraylink",
    "Basslink",
    "EnergyConnect",
)
IDS = ("NSW1-QLD1", "N-Q-MNSP1", "VIC1-NSW1", "V-SA", "V-S-MNSP1", "T-V-MNSP1")
EDGES = np.array([(0, 1), (0, 1), (2, 0), (2, 3), (2, 3), (4, 2), (0, 3)], np.int32)
CAPACITY = M.nos_binding_dir / "capacity_30min.parquet"
LEADING = M.nos_regime_dir / "family_leading_30min.parquet"


def calibrate(through="2026-06-01"):
    """Fit nonnegative marginal loss proxies through zero and median signed limits.

    Regimes partition on month, evening and active leading constraint families.
    Use supplied scenario regimes at inference, never future realized bindings.
    """
    end = pd.Timestamp(through)
    if end > pd.Timestamp("2026-07-01"):
        raise ValueError("prospective holdout is locked")
    df = pd.read_parquet(
        M.interconnectors_5min_parquet,
        columns=["time", "INTERCONNECTORID", "MWFLOW", "MWLOSSES", "INTERVENTION"],
        filters=[("time", "<=", end)],
    )
    df = df[df.INTERVENTION == 0].dropna()
    loss = []
    for ic in IDS:
        d = df[df.INTERCONNECTORID == ic]
        x = abs(d.MWFLOW.values)
        loss.append(max(0, float(x @ d.MWLOSSES.values / (x @ x))))
    cap = pd.read_parquet(CAPACITY)
    cap = cap[(cap.time <= end) & cap.complete]
    leading = pd.read_parquet(LEADING).rename(columns={"time30": "time"})
    key = ["ic", "time", "direction"]
    cap["active"] = pd.MultiIndex.from_frame(cap[key]).isin(
        pd.MultiIndex.from_frame(leading[key])
    )
    # Both directional medians must come from the same set of feasible
    # intervals. Separately conditioning each tail can produce crossed bounds.
    paired = cap.set_index(key)[["capacity", "active"]].unstack("direction")
    pair = (
        pd.DataFrame(
            {
                "lower": -paired["capacity", "reverse"],
                "upper": paired["capacity", "forward"],
                "reverse": paired["active", "reverse"],
                "forward": paired["active", "forward"],
            }
        )
        .dropna()
        .reset_index()
    )
    pair = pair.loc[pair.lower <= pair.upper].copy()
    start = pair.time - pd.Timedelta(minutes=30)
    pair["month"] = start.dt.month
    pair["evening"] = start.dt.hour.between(15, 20)
    group = ["ic", "month", "evening"]

    def med(keys):
        return pair.groupby(keys).agg(
            lower=("lower", "median"), upper=("upper", "median"), size=("lower", "size")
        )

    return med(group + ["reverse", "forward"]), med(group), np.array(loss)


def envelope(model, month, evening, active=(), energy_connect=None):
    """active contains (name, direction) pairs. Optional link needs explicit lo, hi, loss."""
    conditional, baseline, loss = model
    bounds = []
    for ic, name in zip(IDS, LINKS):
        key = (ic, month, evening)
        full = (*key, (name, "reverse") in active, (name, "forward") in active)
        row = conditional.loc[full] if full in conditional.index else baseline.loc[key]
        if row["size"] < 10:
            row = baseline.loc[key]
        bounds.append((row.lower, row.upper))
    if energy_connect is not None:
        bounds.append(energy_connect[:2])
        loss = np.append(loss, energy_connect[2])
    lo, hi = np.array(bounds).T
    validate_links(lo, hi, loss)
    return lo, hi, loss


def validate_links(lo, hi, loss):
    if (
        len(loss) not in (6, 7)
        or lo.shape != hi.shape
        or lo.shape[-1] != len(loss)
        or not np.all(np.isfinite(lo) & np.isfinite(hi) & (lo <= hi))
        or not np.all((loss >= 0) & (loss < 1))
    ):
        raise ValueError("invalid link envelope")


def imports(flow, loss):
    """Sender pays sent MW. Receiver gets delivered MW."""
    flow = np.asarray(flow)
    net = np.zeros((*flow.shape[:-1], 5))
    for j, (a, b) in enumerate(EDGES[: len(loss)]):
        f = flow[..., j]
        net[..., a] -= f + loss[j] * np.maximum(-f, 0)
        net[..., b] += f - loss[j] * np.maximum(f, 0)
    return net
