"""Interval evidence, night aggregation and quarter-relative features."""

import numpy as np
import pandas as pd

from . import config as cfg
from .analytics_config import FUEL_GROUPS, KEY, LINKS, NIGHT, TIME
from .bidstack_decomp import build_stack
from .offers import UNIT, dated_units, dispatchable_ladders, join_offers, rrn_ladders
from .regimes import overnight
from .setters import reconstruct


def unit_metrics(f):
    coal = f.fuel.isin(FUEL_GROUPS["coal"])
    storage = f.fuel.isin(FUEL_GROUPS["bess"])
    thermal = coal | f.fuel.isin(FUEL_GROUPS["gas"])
    gen = f.TOTALCLEARED.clip(lower=0).where(~f.DISPATCHTYPE.eq("LOAD"), 0)
    charging = f.TOTALCLEARED.abs().where(
        f.DISPATCHTYPE.eq("LOAD"), (-f.TOTALCLEARED).clip(lower=0)
    )
    cap = f.MAXCAPACITY.fillna(f.REGISTEREDCAPACITY)
    avail = f.AVAILABILITY.fillna(f.dispatch_maxavail)
    online = coal & gen.gt(0)
    near = gen.le(f.MIN_GEN * 1.05 + 1)
    curtail = f.fuel.isin(FUEL_GROUPS["vre"]) & (f.SEMIDISPATCHCAP.eq(1) | f.RRP.le(0))
    change = f.TOTALCLEARED - f.INITIALMW
    # DISPATCHLOAD ramp rates are MW/hour. One dispatch step lasts 1/12 hour.
    ramp = (
        change.gt(0) & f.RAMPUPRATE.gt(0) & (change - f.RAMPUPRATE / 12).abs().le(0.1)
    ) | (
        change.lt(0)
        & f.RAMPDOWNRATE.gt(0)
        & (change + f.RAMPDOWNRATE / 12).abs().le(0.1)
    )
    values = f[KEY].assign(
        wind_mw=gen.where(f.fuel.eq("wind"), 0),
        solar_mw=gen.where(f.fuel.eq("utility_solar"), 0),
        vre_curtailment_mw=(f.UIGF - gen).clip(lower=0).where(curtail, 0),
        coal_avail_mw=avail.where(coal, 0),
        coal_outage_proxy_mw=(cap - avail).clip(lower=0).where(coal, 0),
        coal_online=online.astype(int),
        coal_locked=(online & (near | f.nonpositive_offer)).astype(int),
        ramp_limited=(ramp & (thermal | storage)).astype(int),
        bdu_load_mw=charging.where(storage, 0),
        bdu_gen_mw=gen.where(storage, 0),
        fcas_enabled_mw=f[cfg.FCAS]
        .sum(axis=1, min_count=1)
        .where(thermal | storage, 0),
        unit_records=1,
        unidentified_fuel_records=f.fuel.eq("other").astype(int),
        generation_mw=gen,
        unidentified_fuel_mw=gen.where(f.fuel.eq("other"), 0),
    )
    out = values.groupby(KEY, observed=True).sum(min_count=1)
    out["ramp_limited"] = out.ramp_limited.gt(0)
    out["bdu_net_mw"] = out.bdu_gen_mw - out.bdu_load_mw
    return out.reset_index()


def offer_metrics(f, prices, mw):
    cheap = np.where(prices < 80, mw, 0).sum(axis=1)
    negative = np.where(prices < 0, mw, 0).sum(axis=1)
    out = f[KEY].assign(
        mw_offered_lt_80=cheap,
        mw_offered_neg=negative,
        bid_records=1,
        fallback_tlf_records=(~f.TRANSMISSIONLOSSFACTOR.gt(0)).astype(int),
    )
    for group, fuels in FUEL_GROUPS.items():
        mask = f.fuel.isin(fuels)
        out[group + "_mw_lt_80"] = np.where(mask, cheap, 0)
        out[group + "_mw_neg"] = np.where(mask, negative, 0)
    for entry in ("REBID", "DAILY"):
        mask = f.ENTRYTYPE.eq(entry)
        out[entry.lower() + "_mw_lt_80"] = np.where(mask, cheap, 0)
        out[entry.lower() + "_entries"] = mask.astype(int)
    return out.groupby(KEY, observed=True).sum().reset_index()


def process_units(load, period, day, details, prices):
    f = dated_units(load.rename(columns={"MAXAVAIL": "dispatch_maxavail"}), details)
    f = f[f.region.isin(cfg.REGIONS) & ~f.DUID.str.startswith("DG_")].copy()
    f = f.merge(
        prices[KEY + ["RRP", "sub_block", "night_date"]], on=KEY, validate="m:1"
    )
    offers = join_offers(day, period)
    f = f.merge(offers, on=UNIT, how="left", validate="1:1", suffixes=("", "_offer"))
    ok = f.PRICEBAND1.notna() & f.BANDAVAIL1.notna() & ~f.DISPATCHTYPE.eq("LOAD")
    u = f.loc[ok].reset_index(drop=True)
    pr, mw, bands = rrn_ladders(u)
    f["nonpositive_offer"] = False
    f["missing_gen_offer"] = (
        ~ok & ~f.DISPATCHTYPE.eq("LOAD") & f.TOTALCLEARED.gt(0)
    ).astype(int)
    f.loc[ok, "nonpositive_offer"] = ((pr <= 0) & (mw > 0)).any(axis=1)
    units = unit_metrics(f)
    unmatched = f.groupby(KEY, observed=True).missing_gen_offer.sum()
    units = units.join(unmatched, on=KEY)
    bids = offer_metrics(u, pr, mw)
    proxy = reconstruct(u, pr, mw, bands)
    stacks = {}
    scheduled = ~u.fuel.isin(FUEL_GROUPS["vre"]) & u.region.isin(cfg.TARGET_REGIONS)
    eligible = u[scheduled]
    scheduled_prices = pr[scheduled]
    effective, stripped = dispatchable_ladders(eligible, scheduled_prices, mw[scheduled])
    removed = eligible[KEY].assign(constrained_off_mw=stripped)
    units = units.join(
        removed.groupby(KEY, observed=True).constrained_off_mw.sum(), on=KEY
    )
    eligible = eligible.reset_index(drop=True)
    for key, g in overnight(eligible).groupby(NIGHT, observed=True):
        s = build_stack(g, scheduled_prices[g.index], effective[g.index])
        if len(s.curve.mw):
            stacks[key] = s
    return units.merge(bids, on=KEY, how="left"), proxy, stacks


def top_ids(series):
    ids = series.dropna().str.split(",").explode().dropna()
    return ",".join(ids.value_counts().head(3).index) if len(ids) else ""


def timeline(prices, regions, unit_data, network, weather, setters):
    f = prices.copy()
    for side in ("raise", "lower"):
        f["fcas_" + side + "_rrp"] = f[
            [c + "RRP" for c in cfg.FCAS if c.startswith(side.upper())]
        ].mean(axis=1)
    demand = regions.rename(columns={"REGIONID": "region", "TOTALDEMAND": "demand_mw"})
    w = weather.rename(columns={"time": TIME})
    for data in (
        demand[KEY + ["demand_mw"]],
        unit_data,
        network,
        w[KEY + ["temp_c", "humidity_pct", "wind_100m", "product"]],
        setters,
    ):
        f = f.merge(data, on=KEY, how="left", validate="1:1")
    for col in ("forced_inflow", "trapped_surplus", "ramp_limited"):
        f[col] = f[col].astype(float)
    f["unit_bid"] = f.bid_records.gt(0) & f.unit_records.gt(0)
    f["source_feed"] = np.where(
        f[TIME] <= pd.Timestamp("2026-12-01"), "mmsdm", "daily_nemweb"
    )
    return f


def night_drivers(timeline, regimes):
    f = overnight(timeline)
    g = f.groupby(NIGHT, observed=True)
    cols = [
        "net_import_mw",
        "forced_inflow_mw",
        "neg_outflow_limit_share",
        "constrained_off_mw",
        "trapped_export_shadow_price",
        "sa_to_vic_mw",
        "tas_to_vic_mw",
        "sa_to_nsw_mw",
        "inflow_headroom_mw",
        "outflow_headroom_mw",
        "qni_directlink_mw",
        "heywood_murraylink_mw",
        "vre_curtailment_mw",
        "coal_avail_mw",
        "coal_outage_proxy_mw",
        "bdu_net_mw",
        "fcas_enabled_mw",
        "mw_offered_lt_80",
        "mw_offered_neg",
        "rebid_mw_lt_80",
        "daily_mw_lt_80",
    ]
    cols += [name + "_mw" for name, _, _ in LINKS.values()]
    cols += [
        fuel + "_mw_" + suffix for fuel in FUEL_GROUPS for suffix in ("lt_80", "neg")
    ]
    out = g[cols].mean()
    # Sum interval energy so partial nights retain their observed weight.
    for name in ("generation", "unidentified_fuel"):
        out[name + "_mwh"] = g[name + "_mw"].sum(min_count=1) / 12
    out = out.join(
        g.agg(
            demand_mean_mw=("demand_mw", "mean"),
            demand_min_mw=("demand_mw", "min"),
            wind_mean_mw=("wind_mw", "mean"),
            forced_inflow_share=("forced_inflow", "mean"),
            trapped_surplus_share=("trapped_surplus", "mean"),
            sa1_rrp_mean=("sa1_rrp", "mean"),
            tas1_rrp_mean=("tas1_rrp", "mean"),
            sa1_neg_share=("sa1_neg", "mean"),
            ramp_limited_share=("ramp_limited", "mean"),
            bdu_load_mean_mw=("bdu_load_mw", "mean"),
            bdu_gen_mean_mw=("bdu_gen_mw", "mean"),
            fcas_raise_rrp_mean=("fcas_raise_rrp", "mean"),
            fcas_lower_rrp_mean=("fcas_lower_rrp", "mean"),
            temp_c_mean=("temp_c", "mean"),
            humidity_pct_mean=("humidity_pct", "mean"),
            wind_100m_mean=("wind_100m", "mean"),
            n_unit_bid_intervals=("unit_bid", "sum"),
            fallback_tlf_records=("fallback_tlf_records", "sum"),
            unmatched_generating_records=("missing_gen_offer", "sum"),
            unidentified_fuel_records=("unidentified_fuel_records", "sum"),
            source_feed=("source_feed", "first"),
        )
    )
    out["is_complete_unit_bid"] = out.n_unit_bid_intervals.eq(cfg.INTERVALS_PER_NIGHT)
    out["coal_min_gen_share"] = g.coal_locked.sum() / g.coal_online.sum().replace(
        0, np.nan
    )
    out["rebid_entry_share"] = g.rebid_entries.sum() / (
        g.rebid_entries.sum() + g.daily_entries.sum()
    ).replace(0, np.nan)
    out["wind_share_demand"] = out.wind_mean_mw / out.demand_mean_mw.replace(0, np.nan)
    out["early_solar_0435_0600_mw"] = (
        f[f.sub_block.eq("early_ramp")].groupby(NIGHT, observed=True).solar_mw.mean()
    )
    out["carryover_demand_mw"] = (
        timeline[timeline.sub_block.eq("carryover_buffer")]
        .groupby(NIGHT, observed=True)
        .demand_mw.mean()
    )
    for flag in ("forced_inflow", "trapped_surplus"):
        out[flag + "_top_genconids"] = g[flag + "_ids"].agg(top_ids)
    out = regimes.merge(out.reset_index(), on=NIGHT)
    date = out.night_date.dt
    out["day_of_week"] = date.day_name()
    out["month"] = date.month
    out["is_weekend"] = date.dayofweek >= 5
    out["is_partial_tail"] = date.date.eq(cfg.LAST_NIGHT) & (
        ~out.is_complete_unit_bid | ~out.is_complete_price
    )
    return out


def relative_drivers(nights):
    parts = []
    for region, f in nights.groupby("region", observed=True):
        f = f.copy()
        complete = f[f.is_complete_price & f.is_complete_unit_bid]
        ref = complete[complete.regime.eq("Neutral")]
        if ref.empty:
            ref = complete
        for col, name in [
            ("demand_mean_mw", "demand_vs_q4_median_mw"),
            ("wind_mean_mw", "wind_vs_q4_median_mw"),
            ("coal_avail_mw", "coal_avail_vs_q4_median_mw"),
            ("net_import_mw", "net_import_vs_q4_median_mw"),
            ("temp_c_mean", "temp_vs_q4_median_c"),
        ]:
            f[name] = f[col] - complete[col].median()
        d = complete.demand_mean_mw
        f["demand_zscore"] = (
            (f.demand_mean_mw - d.mean()) / d.std() if d.std() > 0 else np.nan
        )
        f["demand_percentile"] = f.demand_mean_mw.rank(pct=True)
        for col in [c for c in f if c.endswith(("_mw_lt_80", "_mw_neg"))] + [
            "mw_offered_lt_80",
            "mw_offered_neg",
        ]:
            f[col + "_delta"] = f[col] - ref[col].median()
        f["delta_mw_lt_80_vs_ref"] = f.mw_offered_lt_80_delta
        # Attribute the change against the same median-volume night(s) so
        # signed DAILY, REBID and unclassified contributions reconcile.
        ordered = ref.dropna(subset=["mw_offered_lt_80"]).sort_values(
            ["mw_offered_lt_80", "night_date"]
        )
        n = len(ordered)
        midpoint = ordered.iloc[max(0, (n - 1) // 2) : n // 2 + 1]
        for entry in ("daily", "rebid"):
            col = entry + "_mw_lt_80"
            f[col + "_delta"] = f[col] - midpoint[col].mean()
            f[entry + "_shift_share"] = f[
                col + "_delta"
            ] / f.mw_offered_lt_80_delta.replace(0, np.nan)
        f["unclassified_mw_lt_80_delta"] = (
            f.mw_offered_lt_80_delta - f.rebid_mw_lt_80_delta - f.daily_mw_lt_80_delta
        )
        parts.append(f)
    return pd.concat(parts, ignore_index=True)
