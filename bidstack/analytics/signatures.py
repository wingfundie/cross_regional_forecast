"""Model-free quarterly summaries of decoded RRN stacks."""

import numpy as np
import pandas as pd
from bidstack.layer2.contracts import decode_panel, nem_series, Q_COLS
from bidstack.config import RRN_PRICE_KNOTS


def stack_signatures(panel, by=("model_entity",)):
    """Group totals within each time slot first. Missing denominators stay missing.

    Bulk prices are offer-weighted summaries of supplied exact interval prices.
    If only knots survive, report the first reaching knot (upper bound), with
    unidentified >1000 prices left missing.
    """
    df = decode_panel(panel)
    df["quarter"] = nem_series(df.calendar_date).dt.to_period("Q-JUN")
    keys = [*by, "quarter"]
    time = next(
        (t for t in ("interval_start", "evening_hh_start", "hour_start") if t in df),
        "calendar_date",
    )
    index = keys + [time, "block_id"]
    bulk = ["bulk_p50_rrn", "bulk_p75_rrn"]
    cols = ["maxavail_mw", "offered_mw", *Q_COLS]
    g = df.groupby(index, observed=True)
    slots = g[cols].sum(min_count=1)
    summary = slots.groupby(level=keys).sum(min_count=1)
    out = summary[["maxavail_mw", "offered_mw"]].copy()
    for c in ("q_0", "q_neg15"):
        out[c + "_share"] = summary[c] / summary.maxavail_mw.replace(0, np.nan)
    for name, f in zip(bulk, (0.5, 0.75)):
        if name in df:
            p = df[name]
            w = df.offered_mw.where(p.notna())
            out[name] = (p * w).groupby([df[k] for k in keys]).sum() / w.groupby(
                [df[k] for k in keys]
            ).sum().replace(0, np.nan)
        else:
            hit = slots[Q_COLS].to_numpy() >= slots.offered_mw.to_numpy()[:, None] * f
            prices = pd.Series(
                np.asarray(RRN_PRICE_KNOTS)[hit.argmax(1)], index=slots.index
            ).where(hit.any(1))
            mw = slots.offered_mw.where(prices.notna())
            out[name] = (prices * mw).groupby(level=keys).sum() / mw.groupby(
                level=keys
            ).sum().replace(0, np.nan)
    out["bulk_basis"] = "interval_rrn" if set(bulk) <= set(df) else "knot_upper_bound"

    def block(prefix):
        return (
            slots[slots.index.get_level_values("block_id").str.startswith(prefix)]
            .groupby(level=keys)
            .mean()
        )

    peak, solar = block("B4"), block("B3")
    out["evening_q_300_share"] = peak.q_300 / peak.maxavail_mw.replace(0, np.nan)
    out["diurnal_flex_mw"] = peak.q_100 - solar.q_100
    return out.reset_index()
