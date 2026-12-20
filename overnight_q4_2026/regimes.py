"""Evening-labelled blocks and price-only outcomes."""

import numpy as np
import pandas as pd

from . import analytics_config as ac
from .analytics_config import KEY, NIGHT, TIME
from .config import INTERVALS_PER_NIGHT, NEM, TARGET_REGIONS


def tag_intervals(frame):
    f = frame.copy()
    t = pd.to_datetime(f[TIME])
    if t.dt.tz is not None:
        t = t.dt.tz_convert(NEM).dt.tz_localize(None)
    f[TIME] = t.astype("datetime64[ns]")
    hhmm = t.dt.hour * 100 + t.dt.minute
    f["night_date"] = (f[TIME] - pd.Timedelta(hours=12)).dt.normalize()
    f["sub_block"] = np.select(
        [
            hhmm.between(a, b) if a < b else (hhmm >= a) | (hhmm <= b)
            for a, b in ac.SUB_BLOCKS.values()
        ],
        list(ac.SUB_BLOCKS),
        default="",
    )
    return f.loc[f.sub_block.ne("") & t.eq(t.dt.floor("5min"))].copy()


def overnight(frame):
    return frame.loc[frame.sub_block.ne("carryover_buffer")]


def price_regimes(intervals):
    f = overnight(intervals)
    if f.duplicated(KEY).any():
        raise ValueError("Duplicate regional price interval")
    r = f.RRP
    f = f.assign(
        **{
            k: v.where(r.notna()).astype(float)
            for k, v in {
                "pct_below_80": r < ac.LOW_MEAN_MAX,
                "pct_above_100": r > ac.HIGH_INTERVAL_PRICE,
                "pct_negative": r <= ac.NEG_PRICE_MAX,
                "pct_sub_lgc": r <= ac.LGC_FLOOR_MAX,
                "pct_above_300": r > 300,
            }.items()
        }
    )
    g = f.groupby(NIGHT, observed=True)
    out = g.RRP.agg(["mean", "median", "min", "max", "std"]).add_prefix("rrp_")
    out["n_intervals"] = g.RRP.count()
    out["is_complete_price"] = out.n_intervals.eq(INTERVALS_PER_NIGHT)
    out = out.join(
        g.RRP.quantile([0.1, 0.25, 0.75, 0.9])
        .unstack()
        .rename(columns=lambda x: f"rrp_p{int(x*100)}")
    )
    out = out.join(g[[c for c in f if c.startswith("pct_")]].mean())
    blocks = f.groupby(NIGHT + ["sub_block"], observed=True).RRP.mean().unstack()
    out = out.join(blocks.reindex(columns=list(ac.SUB_BLOCKS)[1:]).add_prefix("rrp_"))
    out["intranight_range"] = out.rrp_late_evening - out.rrp_deep_trough
    out["regime"] = np.select(
        [
            out.rrp_mean < ac.LOW_MEAN_MAX,
            (out.pct_above_100 >= ac.HIGH_INTERVAL_SHARE_MIN)
            & (out.rrp_mean > ac.HIGH_MEAN_MIN),
        ],
        ["Low", "High"],
        default="Neutral",
    )
    out.loc[~out.is_complete_price, "regime"] = None
    out["sub_85_flag"] = out.is_complete_price & out.rrp_mean.lt(ac.SUB_85_MAX)
    out["near_low_flag"] = out.sub_85_flag & out.rrp_mean.ge(ac.LOW_MEAN_MAX)
    out["spike_masked_flag"] = (out.rrp_mean >= ac.LOW_MEAN_MAX) & (
        out.rrp_median < ac.LOW_MEAN_MAX
    )
    return out.reset_index()


def cross_region_regimes(nights):
    def wide(col):
        return nights.pivot(index="night_date", columns="region", values=col).reindex(
            columns=TARGET_REGIONS
        )

    out = wide("regime")
    valid = out.notna().all(axis=1)
    sync = out.nunique(axis=1).eq(1)
    out["n_low"] = out.eq("Low").sum(axis=1)
    out["n_high"] = out.eq("High").sum(axis=1)
    out["synchronised"] = valid & sync
    out["decoupled"] = valid & ~sync
    prices = wide("rrp_mean")
    out["sub_85_regions"] = wide("sub_85_flag").eq(True).sum(axis=1)
    out["all_three_sub_85"] = out.sub_85_regions.eq(len(TARGET_REGIONS))
    out["qld_nsw_spread"] = prices.QLD1 - prices.NSW1
    out["nsw_vic_spread"] = prices.NSW1 - prices.VIC1
    return out.reset_index()
