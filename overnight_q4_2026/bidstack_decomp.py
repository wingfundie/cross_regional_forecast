"""Counterfactual non-VRE supply at matched scheduled generation requirements.

Average MW at each exact price across observed intervals, then invert. The
reference is the pointwise median of complete neutral nights (complete Q4
fallback). At unsupported quantities we report the endpoint and flag it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .analytics_config import NIGHT

OPERATING_RANGE = (-100.0, 500.0)


@dataclass
class Curve:
    mw: np.ndarray
    price: np.ndarray

    def __call__(self, q):
        if not len(self.price):
            return np.full_like(q, np.nan, dtype=float)
        return self.price[np.searchsorted(self.mw, q).clip(max=len(self.price) - 1)]


@dataclass
class Stack:
    q: float
    offers: pd.DataFrame
    capacity: pd.Series
    curve: Curve


def merit_order(offers):
    levels = offers.loc[offers.mw > 0].groupby("price").mw.sum()
    return Curve(levels.cumsum().to_numpy(), levels.index.to_numpy())


def build_stack(units, prices, mw):
    """Input arrays have one row per matched non-VRE GEN unit and interval."""
    n = units.SETTLEMENTDATE.nunique()
    row, band = np.nonzero(mw > 0)
    raw = pd.DataFrame(
        {
            "DUID": units.DUID.to_numpy()[row],
            "price": prices[row, band],
            "mw": mw[row, band] / n,
        }
    )
    offers = raw.groupby(["DUID", "price"], as_index=False).mw.sum()
    cap = (
        units[["MAXAVAIL", "AVAILABILITY"]]
        .min(axis=1)
        .clip(lower=0)
        .fillna(pd.Series(mw.sum(axis=1), index=units.index))
    )
    capacity = cap.groupby(units.DUID, observed=True).sum() / n
    q = float(units.TOTALCLEARED.clip(lower=0).sum() / n)
    return Stack(q, offers, capacity, merit_order(offers))


def capacity_curve(ref, night):
    """Hold each reference DUID's capped offer shares and prices fixed.

    Change only mean min(MAXAVAIL, AVAILABILITY), preserving the fraction
    offered. Returning units without a reference ladder use their own
    observed shares, so the entire return is assigned to availability.
    """
    f = ref.offers.copy()
    ratio = night.capacity.reindex(
        ref.capacity.index, fill_value=0
    ) / ref.capacity.replace(0, np.nan)
    f["mw"] *= f.DUID.map(ratio)
    returning = night.offers[
        ~night.offers.DUID.isin(ref.capacity[ref.capacity > 0].index)
    ]
    return merit_order(pd.concat([f, returning], ignore_index=True))


def shapley(ref_ref, ref_t, t_ref, t_t):
    return {
        "delta_P_total": t_t - ref_ref,
        "quantity_effect_aud": 0.5 * ((ref_t - ref_ref) + (t_t - t_ref)),
        "stack_shift_effect_aud": 0.5 * ((t_ref - ref_ref) + (t_t - ref_t)),
    }


def reference_curves(refs, q):
    return np.median([s.curve(q) for s in refs], axis=0)


def decompose(nights, stacks):
    rows = []
    references = {}
    for region, group in nights.groupby("region", observed=True):
        valid = group[group.is_complete_price & group.is_complete_unit_bid]
        valid = valid[valid.night_date.map(lambda date: (region, date) in stacks)]
        selected = valid[valid.regime.eq("Neutral")]
        kind = "Neutral"
        if selected.empty:
            selected, kind = valid, "Q4"
        if selected.empty:
            continue
        refs = [stacks[region, date] for date in selected.night_date]
        references[region] = refs
        qr = np.median([s.q for s in refs])
        for r in group.itertuples():
            s = stacks.get((region, r.night_date))
            if s is None:
                continue
            q = np.array([qr, s.q])
            # Bound the evaluated corners only. Snapshots retain exact RRN prices.
            rr, rt = np.clip(reference_curves(refs, q), *OPERATING_RANGE)
            tr, tt = np.clip(s.curve(q), *OPERATING_RANGE)
            split = shapley(rr, rt, tr, tt)
            # Same symmetric Q weights as the outer split. Capacity changes first.
            hybrid = [capacity_curve(ref, s) for ref in refs]
            hybrid_prices = np.median([c(q) for c in hybrid], axis=0)
            avail = np.mean(np.clip(hybrid_prices, *OPERATING_RANGE) - [rr, rt])
            rows.append(
                dict(
                    region=region,
                    night_date=r.night_date,
                    q_t_mw=s.q,
                    q_ref_mw=qr,
                    reference_kind=kind,
                    reference_nights=len(refs),
                    p_ref_q_ref=rr,
                    p_ref_q_t=rt,
                    p_t_q_ref=tr,
                    p_t_q_t=tt,
                    residual_vs_actual_rrp=r.rrp_mean - tt,
                    endpoint_used=any(
                        not len(c.mw) or q.max() > c.mw[-1]
                        for c in [s.curve, *[a.curve for a in refs], *hybrid]
                    ),
                    **split,
                    availability_effect_aud=avail,
                    pure_offer_shift_aud=split["stack_shift_effect_aud"] - avail,
                )
            )
    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=NIGHT
        + [
            "stack_shift_effect_aud",
            "quantity_effect_aud",
            "availability_effect_aud",
            "pure_offer_shift_aud",
        ]
    ), references


def curve_snapshot(stack, refs):
    qr = np.median([s.q for s in refs])
    maximum = max(stack.curve.mw[-1], qr, stack.q)
    q = np.unique(
        np.r_[np.arange(0, maximum, 5.0), stack.curve.mw, qr, stack.q, maximum]
    )
    return pd.DataFrame(
        dict(
            q_mw=q,
            actual_rrn=stack.curve(q),
            reference_rrn=reference_curves(refs, q),
            q_t_mw=stack.q,
            q_ref_mw=qr,
            actual_exhausted=q > stack.curve.mw[-1],
            reference_curves_exhausted=np.sum(
                [q > s.curve.mw[-1] for s in refs], axis=0
            ),
        )
    )
