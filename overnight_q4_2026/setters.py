"""Dispatch-band proxy and interval-matched validation against AEMO XML."""

import numpy as np
import pandas as pd

from .analytics_config import KEY, NIGHT, OFFICIAL, RECONSTRUCTED, TIME
from .offers import dated_units
from .regimes import overnight, tag_intervals


def reconstruct(units, prices, mw, bands):
    """Prefer the band containing partial dispatch, then closest active offer."""
    dispatch = units.TOTALCLEARED.to_numpy()
    partial = (dispatch > 0) & (dispatch < units.MAXAVAIL.to_numpy())
    cumulative = mw.cumsum(axis=1)
    contains = (dispatch[:, None] > cumulative - mw) & (
        dispatch[:, None] <= cumulative + 1e-6
    )
    valid = (mw > 0) & np.isfinite(prices)
    preferred = valid & partial[:, None] & contains
    dist = np.abs(prices - units.RRP.to_numpy()[:, None])
    chosen = np.where(
        np.where(preferred.any(axis=1)[:, None], preferred, valid), dist, np.inf
    ).argmin(axis=1)
    rows = np.arange(len(units))
    out = units[KEY + ["DUID", "station", "fuel"]].copy()
    out["band"] = pd.Series(bands[rows, chosen]).astype("string").to_numpy()
    out["rrn"] = prices[rows, chosen]
    out["distance"] = dist[rows, chosen]
    out["partial"] = preferred.any(axis=1)
    out = out[valid.any(axis=1) & out.distance.notna()]
    out = out.sort_values(
        ["partial", "distance", "DUID"], ascending=[False, True, True]
    )
    out = out.drop_duplicates(KEY).drop(columns=["partial", "distance"])
    return out.assign(weight=1.0, price_setter_source=RECONSTRUCTED)


def official_setters(xml, details):
    f = xml.rename(
        columns={
            "PeriodID": TIME,
            "RegionID": "price_region",
            "Unit": "DUID",
            "RRNBandPrice": "rrn",
            "BandNo": "band",
        }
    )
    f = f[f.Market.eq("Energy") & (f[TIME] <= pd.Timestamp("2026-12-01 04:00"))].copy()
    if f.empty:
        return pd.DataFrame(
            columns=KEY
            + [
                "DUID",
                "station",
                "fuel",
                "band",
                "rrn",
                "weight",
                "price_setter_source",
            ]
        )
    f = dated_units(f, details)
    f["region"] = f.price_region.astype(object)
    f["band"] = f["band"].where(f["band"].notna(), None).map(
        lambda v: None if v is None else str(v)
    )
    f["fuel"] = f.fuel.fillna("unknown")
    f["station"] = f.station.fillna(f.DUID)
    f["weight"] = f.Increase.abs().fillna(0)
    g = f.groupby(KEY, observed=True).weight
    f["weight"] = (f.weight / g.transform("sum")).fillna(1 / g.transform("size"))
    return f[KEY + ["DUID", "station", "fuel", "band", "rrn", "weight"]].assign(
        price_setter_source=OFFICIAL
    )


def aggregate_setters(f, keys):
    out = pd.DataFrame(index=f.groupby(keys, observed=True).size().index)
    for col, new in [
        ("fuel", "marginal_fuel_primary"),
        ("station", "marginal_station_top"),
        ("DUID", "marginal_duid_top"),
    ]:
        w = f.groupby(keys + [col], observed=True).weight.sum().reset_index()
        top = (
            w.sort_values(["weight", col], ascending=[False, True])
            .drop_duplicates(keys)
            .set_index(keys)
        )
        out[new] = top[col]
        if col == "fuel":
            shares = w.pivot(index=keys, columns=col, values="weight").fillna(0)
            out = out.join(
                shares.div(shares.sum(axis=1), axis=0).add_prefix("marginal_share_")
            )
    group = f.assign(
        value=f.rrn * f.weight,
        valid=f.weight.where(f.rrn.notna()),
        official=f.weight.where(f.price_setter_source.eq(OFFICIAL), 0),
    ).groupby(keys, observed=True)
    out["marginal_rrn_band_mean"] = group.value.sum() / group.valid.sum()
    out["official_share"] = group.official.sum() / group.weight.sum()
    out["price_setter_source"] = np.select(
        [np.isclose(out.official_share, 1), np.isclose(out.official_share, 0)],
        [OFFICIAL, RECONSTRUCTED],
        default="mixed",
    )
    out["setter_intervals"] = group[TIME].nunique()
    return out.reset_index()


def validation_metrics(f):
    valid = f[
        f.marginal_fuel_primary.ne("unknown")
        & f.fuel.ne("other")
        & f.marginal_fuel_primary.ne("other")
    ]
    paired = f.dropna(subset=["marginal_rrn_band_mean", "rrn"])
    x, y = paired.rrn, paired.marginal_rrn_band_mean
    return dict(
        matched_intervals=len(f),
        nights=int(f.night_date.nunique()),
        identified_fuel_pairs=len(valid),
        fuel_match_rate=float(valid.fuel.eq(valid.marginal_fuel_primary).mean())
        if len(valid)
        else None,
        band_pairs=len(x),
        band_price_mae=float((x - y).abs().mean()) if len(x) else None,
        band_price_correlation=float(x.corr(y))
        if x.nunique() > 1 and y.nunique() > 1
        else None,
    )


def hybrid_setters(official, proxy):
    missing = ~pd.MultiIndex.from_frame(proxy[KEY]).isin(
        pd.MultiIndex.from_frame(official[KEY])
    )
    hybrid = (
        pd.concat([official, proxy[missing]], ignore_index=True)
        if len(official)
        else proxy.copy()
    )
    night = aggregate_setters(overnight(tag_intervals(hybrid)), NIGHT)
    intervals = aggregate_setters(hybrid, KEY)
    paired = intervals[intervals.price_setter_source.eq(OFFICIAL)].merge(proxy, on=KEY)
    paired = overnight(tag_intervals(paired))
    metrics = validation_metrics(paired)
    metrics["official_overnight_intervals"] = len(
        overnight(tag_intervals(intervals[intervals.price_setter_source.eq(OFFICIAL)]))
    )
    metrics["expected_xml_nights"] = 61
    metrics["by_region"] = {
        k: validation_metrics(v) for k, v in paired.groupby("region", observed=True)
    }
    metrics["method"] = (
        "Matched overnight intervals only. Dominant absolute Increase fuel vs partial-dispatch proxy. Unidentified fuels excluded. RRN price compared with weighted XML mean."
    )
    for col in ("fuel_match_rate", "band_price_mae", "band_price_correlation"):
        scores = {k: v[col] for k, v in metrics["by_region"].items()}
        night["validation_" + col] = night.region.map(scores)
        intervals["validation_" + col] = intervals.region.map(scores)
    intervals = intervals.merge(
        proxy[KEY + ["DUID", "fuel", "station", "band", "rrn"]].rename(
            columns={
                c: "reconstructed_" + c.lower()
                for c in ("DUID", "fuel", "station", "band", "rrn")
            }
        ),
        on=KEY,
        how="left",
        validate="1:1",
    )
    return night, intervals, metrics
