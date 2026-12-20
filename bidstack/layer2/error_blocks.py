"""Resample conditional bid innovations, with a single date vector for the fleet."""

import numpy as np
import pandas as pd
from .contracts import incremental_mw, nem_series, nem_time, normalize
from .residual_gbdt import log_ratio

ERROR_COLS = [f"clr_error_{i}" for i in range(11)]
KEY = ["calendar_date", "region_id", "model_entity", "block_id"]


def conditional_errors(actual, oof):
    """Both curves must be evaluated on realised availability in Mode A."""
    if (
        not oof["mode"].eq("A").all()
        or not (nem_series(oof.train_end) < nem_series(oof.calendar_date)).all()
    ):
        raise ValueError("conditional OOF predictions required")
    a = actual.set_index(KEY, verify_integrity=True)
    b = oof.set_index(KEY, verify_integrity=True).reindex(a.index)
    if not np.allclose(a.maxavail_mw, b.maxavail_mw):
        raise ValueError("unmatched conditional availability")
    active = (a.offered_mw > 0) & (b.offered_mw > 0)
    errors = log_ratio(incremental_mw(a)) - log_ratio(incremental_mw(b))
    errors[~active.to_numpy()] = 0
    result = pd.DataFrame(errors, index=a.index, columns=ERROR_COLS)
    if "regime" in a:
        result["regime"] = a.regime
    return result.reset_index()


def sample_error_blocks(errors, dates, origin, block_days=3, seed=0, regime=None):
    """Draw complete consecutive blocks from one optional historical regime."""
    if block_days < 1:
        raise ValueError("positive block length required")
    x = errors.copy()
    x["calendar_date"] = nem_series(x.calendar_date)
    x = x[x.calendar_date < nem_time(origin)]
    if regime is not None:
        x = x[x.regime == regime]
    if x.empty or x.duplicated(KEY).any() or not np.isfinite(x[ERROR_COLS]).all().all():
        raise ValueError("invalid conditional errors")
    all_keys = len(x[KEY[1:]].drop_duplicates())
    n = x.groupby("calendar_date").size()
    days = n[n == all_keys].index
    starts = [d for d in days if pd.date_range(d, periods=block_days).isin(days).all()]
    if not starts:
        raise ValueError("no complete donor block")
    target = pd.DatetimeIndex(dates)
    rng = np.random.default_rng(seed)
    chosen = rng.choice(len(starts), size=(len(target) + block_days - 1) // block_days)
    source = [s for i in chosen for s in pd.date_range(starts[i], periods=block_days)][
        : len(target)
    ]
    mapping = pd.DataFrame({"calendar_date": target, "donor_date": source})
    return mapping.merge(
        x.rename(columns={"calendar_date": "donor_date"}), on="donor_date"
    )


def apply_errors(weights, errors):
    return normalize(
        np.asarray(weights) * np.exp(errors[ERROR_COLS].to_numpy().clip(-5, 5))
    )
