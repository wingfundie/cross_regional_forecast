"""Regional stack state from dispatch and registry (step 2) and pair state with natural flow (step 3)."""
import numpy as np
import pandas as pd

from nemic.attribution.common import (BLOCKS, CAP_STRIKE, COAL_COST, COAL_MIN_LOAD, COAL_STRESS_2022, DIRECTIONS, FUELS,
                                      GAS_HEAT_RATE, GAS_HUB, HEDGE_CASES, REGIONS)

COAL_TECH = {"VIC": "brown coal", "NSW": "black coal", "QLD": "black coal"}
# Regions without a coal price reference borrow VIC's for the off-evening hydro rule.
HYDRO_COAL_REGION = {"TAS": "VIC", "SA": "VIC"}
HYDRO_EVENING_GAS_FACTOR = 0.9
HYDRO_COAL_ADDER = 10.0
# Unhedged peakers, liquid fuel and shortfall offer above A$300; one nominal price orders them last.
CAP_TIER_COST = 1000.0
NATURAL_DEADBAND = 5.0
LGC_PATH = (pd.Timestamp("2021-10-01"), -20.0, pd.Timestamp("2026-06-30"), -5.0)
TECHS = ("VRE", "other", "brown coal", "black coal", "hydro", "gas", "cap")
BLOCK_HOURS = pd.Series(BLOCKS).value_counts().to_dict()
CASES = {**{name: (swap, cap, False) for name, (swap, cap) in HEDGE_CASES.items()},
         "base_coal_stress_2022": (*HEDGE_CASES["base"], True)}
IC_ASSETS = {"VIC1-NSW1": ("VIC", "NSW"), "NSW1-QLD1": ("NSW", "QLD"), "N-Q-MNSP1": ("NSW", "QLD"),
             "V-SA": ("VIC", "SA"), "V-S-MNSP1": ("VIC", "SA"), "T-V-MNSP1": ("TAS", "VIC")}
OBSERVED = {"wind": "VRE", "solar": "VRE", "brown_coal": "brown coal", "black_coal": "black coal", "gas": "gas",
            "hydro": "hydro", "battery": "battery", "liquid": "liquid", "other": "other"}
# NEMDE DispatchedMarket codes. Energy offers (generator, load, bidirectional, demand response); generic-constraint and
# deficit records are constraint violations. Every other code is an FCAS market co-optimised with energy.
ENERGY_MARKETS = ("ENOF", "LDOF", "BDOF", "DROF")
GENERIC_MARKETS = ("GenericConstraint", "DeficitProduct")


def as_of(units, registry):
    """Attach the registry row valid at each unit-hour; unmatched DUIDs are returned separately."""
    reg = registry[["DUID", "region", "fuel", "dispatch_type", "portfolio", "valid_from", "valid_to"]].copy()
    reg["DUID"] = reg.DUID.astype(str)
    reg["valid_to"] = reg.valid_to.fillna(pd.Timestamp.max)
    x = units.assign(DUID=units.DUID.astype(str)).merge(reg, on="DUID", how="left")
    ok = (x.hour_start >= x.valid_from) & (x.hour_start < x.valid_to)
    matched = x[ok].drop(columns=["valid_from", "valid_to"])
    keys = ["DUID", "hour_start"]
    missing = units.assign(DUID=units.DUID.astype(str)).merge(matched[keys], on=keys, how="left", indicator=True)
    return matched, missing[missing._merge == "left_only"].drop(columns="_merge")


def unit_hours(dispatch, registry):
    """Hour-mean MW per DUID with registry attributes. Partial hours count missing intervals as zero."""
    d = dispatch.copy()
    scale = d.intervals.astype(float) / 12
    d["available_mw"] = d.availability_mw * scale
    d["cleared_mw"] = d.cleared_mw * scale
    units, missing = as_of(d[["DUID", "hour_start", "available_mw", "cleared_mw"]], registry)
    load = units.dispatch_type.eq("LOAD")
    units["net_mw"] = np.where(load, -units.cleared_mw, units.cleared_mw)
    units["available_mw"] = np.where(load, 0.0, units.available_mw)
    return units, missing


def net_imports(flows):
    """Hour-mean net import per region from five-minute interconnector MWFLOW (interval-end indexed)."""
    hour = (flows.index - pd.Timedelta(minutes=5)).floor("h")
    rows = {}
    for asset, (fr, to) in IC_ASSETS.items():
        f = flows[asset]
        rows.setdefault(to, 0.0)
        rows.setdefault(fr, 0.0)
        rows[to] = rows[to] + f
        rows[fr] = rows[fr] - f
    return pd.DataFrame(rows).groupby(hour).mean()[list(REGIONS)].rename_axis("hour_start")


def region_hours(units, imports):
    """Region-hour supply panel: availability and cleared MW by fuel, demand and stack demand."""
    avail = units.pivot_table(index=["region", "hour_start"], columns="fuel", values="available_mw", aggfunc="sum",
                              fill_value=0.0, observed=True)
    net = units.pivot_table(index=["region", "hour_start"], columns="fuel", values="net_mw", aggfunc="sum",
                            fill_value=0.0, observed=True)
    avail = avail.reindex(columns=list(FUELS), fill_value=0.0).add_prefix("avail_")
    net = net.reindex(columns=list(FUELS), fill_value=0.0).add_prefix("cleared_")
    h = avail.join(net, how="outer").fillna(0.0).reset_index()
    imp = imports.stack().rename("net_import_mw").rename_axis(["hour_start", "region"]).reset_index()
    h = h.merge(imp, on=["region", "hour_start"], how="left")
    h["demand_mw"] = h[[f"cleared_{f}" for f in FUELS]].sum(axis=1) + h.net_import_mw
    h["battery_net_mw"] = h.cleared_battery
    h["stack_demand_mw"] = h.demand_mw - h.battery_net_mw
    h["day"] = h.hour_start.dt.normalize()
    h["block"] = h.hour_start.dt.hour.map(BLOCKS)
    return h


def lgc_cost(days, lgc):
    """Wind and solar offer at minus the LGC spot price; linear path from -20 to -5 if no series exists."""
    if lgc is not None:
        q = pd.PeriodIndex(days, freq="Q")
        return -q.map(lgc).to_numpy(float)
    t0, v0, t1, v1 = LGC_PATH
    frac = np.clip(np.asarray((days - t0) / (t1 - t0), float), 0, 1)
    return np.asarray(v0 + (v1 - v0) * frac, float)


def add_costs(hours, gas, lgc):
    """Offer costs per region-hour. gas: daily A$/GJ indexed by date with one column per hub."""
    h = hours
    day = h.day
    long = gas.stack().rename("gas_gj").rename_axis(["day", "hub"]).reset_index()
    key = pd.DataFrame({"day": day, "hub": h.region.map(GAS_HUB)})
    h["cost_gas"] = GAS_HEAT_RATE * key.merge(long, on=["day", "hub"], how="left").gas_gj.to_numpy()
    h["cost_vre"] = lgc_cost(pd.DatetimeIndex(day), lgc)
    coal_region = h.region.map(lambda r: r if r in COAL_COST else HYDRO_COAL_REGION[r])
    stress = (day.dt.year == 2022).to_numpy()
    h["cost_coal"] = h.region.map(COAL_COST).astype(float)
    h["cost_coal_stress"] = np.where(stress, h.region.map(COAL_STRESS_2022).astype(float), h.cost_coal)
    for col, table in (("hydro_coal_ref", COAL_COST), ("hydro_coal_ref_stress", None)):
        ref = coal_region.map(COAL_COST).astype(float)
        if table is None:
            ref = np.where(stress, coal_region.map(COAL_STRESS_2022).astype(float), ref)
        h[col] = ref
    evening = h.block.eq("evening").to_numpy()
    h["cost_hydro"] = np.where(evening, HYDRO_EVENING_GAS_FACTOR * h.cost_gas, h.hydro_coal_ref + HYDRO_COAL_ADDER)
    h["cost_hydro_stress"] = np.where(evening, h.cost_hydro, h.hydro_coal_ref_stress + HYDRO_COAL_ADDER)
    return h.drop(columns=["hydro_coal_ref", "hydro_coal_ref_stress"])


def marginal_stack(hours, cap_cover, coal_cost="cost_coal", hydro_cost="cost_hydro"):
    """Merit order per region-hour: the first technology whose cumulative availability meets stack demand.

    Coal at minimum stable load (COAL_MIN_LOAD of availability) offers just below wind and solar, so a
    renewable surplus makes VRE marginal rather than coal. Hedged peaker capacity (gas and hydro x cap_cover)
    offers at cost; the unhedged rest, liquid fuel and any shortfall sit in the cap band above A$300.
    """
    n = len(hours)
    coal_label = hours.region.map(COAL_TECH).fillna("black coal").to_numpy()
    peaker = hours.avail_gas.to_numpy() + hours.avail_hydro.to_numpy()
    coal = hours.avail_brown_coal + hours.avail_black_coal
    tiers = [
        ("coal", coal * COAL_MIN_LOAD, hours.cost_vre - 1.0),
        ("VRE", hours.avail_wind + hours.avail_solar, hours.cost_vre),
        ("other", hours.avail_other, 0.0),
        ("coal", coal * (1 - COAL_MIN_LOAD), hours[coal_cost].fillna(0.0)),
        ("hydro", hours.avail_hydro * cap_cover, hours[hydro_cost]),
        ("gas", hours.avail_gas * cap_cover, hours.cost_gas),
        ("cap", peaker * (1 - cap_cover) + hours.avail_liquid.to_numpy(), CAP_TIER_COST),
    ]
    mw = np.column_stack([np.broadcast_to(np.asarray(t[1], float), n) for t in tiers])
    cost = np.column_stack([np.broadcast_to(np.asarray(t[2], float), n) for t in tiers])
    if np.isnan(cost).any():
        raise ValueError("Missing offer cost (gas or LGC) for some region-hours.")
    order = np.argsort(cost, axis=1, kind="stable")
    sorted_mw = np.take_along_axis(mw, order, axis=1)
    cum = np.cumsum(sorted_mw, axis=1)
    demand = hours.stack_demand_mw.to_numpy(float)
    # An empty tier cannot set the price; without this, demand <= 0 picks the 0-MW coal tier first in cost order.
    meets = (cum >= demand[:, None]) & (sorted_mw > 0)
    rows = np.arange(n)
    cap_tier = len(tiers) - 1
    tier = np.where(meets.any(axis=1), order[rows, meets.argmax(axis=1)], cap_tier)
    labels = np.array([t[0] for t in tiers], dtype=object)[tier]
    tech = np.where(labels == "coal", coal_label, labels)
    below = (mw * (cost < CAP_STRIKE)).sum(axis=1)
    return pd.DataFrame({"marginal_tech": tech, "marginal_cost": cost[rows, tier],
                         "margin_300_mw": below - demand}, index=hours.index)


def stack_cases(hours):
    """Long region-hour panel of stack outcomes for every hedge case."""
    out = []
    for case, (_, cap_cover, stress) in CASES.items():
        m = marginal_stack(hours, cap_cover, *(("cost_coal_stress", "cost_hydro_stress") if stress else ()))
        out.append(pd.concat([hours[["region", "hour_start", "day", "block"]], m], axis=1).assign(case=case))
    return pd.concat(out, ignore_index=True)


def _modal(series):
    counts = series.value_counts()
    return counts.index[0] if len(counts) else None


def setter_weights(setters, registry):
    """Per region-interval observed marginal technology weights, normalised to one per interval.

    `local` marks setters registered in the priced region. A remote setter means the priced region was coupled to at
    least one neighbour; residue can still accrue on another of its interconnectors. `energy_offer` marks records
    whose DispatchedMarket is an energy offer; the rest are energy prices set through FCAS co-optimisation.
    """
    latest = registry.drop_duplicates("DUID", keep="last").set_index("DUID")
    s = setters[["interval_end", "region", "DUID", "increase", "price", "dispatched_market"]].copy()
    market = s.dispatched_market.astype(str)
    fuel = s.DUID.map(latest.fuel)
    mnsp = s.DUID.str.contains(",", regex=False)
    generic = market.str.startswith(GENERIC_MARKETS)
    s["observed_tech"] = np.select([mnsp, fuel.notna(), generic], ["import", fuel.map(OBSERVED), "constraint"],
                                   "unregistered")
    s["energy_offer"] = market.str.split(",").str[0].isin(ENERGY_MARKETS)
    s["weight"] = s.increase.abs()
    s["weight"] = s.weight / s.groupby(["interval_end", "region"], observed=True).weight.transform("sum")
    s["weight"] = s.weight.fillna(0.0)
    s["region"] = s.region.astype(str)
    s["local"] = s.DUID.map(latest.region).eq(s.region)
    return s.drop(columns="dispatched_market")


def remote_setter_residue(setters, interval_cash):
    """Share of each direction's residue earned in intervals whose destination price had no local setter weight."""
    local = setters.assign(w_local=setters.weight * setters.local).groupby(["interval_end", "region"]).w_local.sum()
    rows = []
    for d, (_, _, _, dest) in DIRECTIONS.items():
        if f"{d}_cash" not in interval_cash:
            continue
        cash = interval_cash[f"{d}_cash"]
        remote = local.xs(dest, level="region").reindex(cash.index).eq(0)
        for year, c in cash.groupby(cash.index.year):
            r = remote.loc[c.index]
            rows.append({"direction": d, "destination": dest, "year": year, "residue_aud": c.sum(),
                         "remote_interval_share": r.mean(), "remote_residue_aud": c[r].sum(),
                         "remote_residue_share": c[r].sum() / c.sum() if c.sum() else np.nan})
    return pd.DataFrame(rows)


def region_blocks(cases, hours, market, setters):
    """Region day-block state per case: supply means, stack outcome summaries and observed price/setters."""
    keys = ["region", "day", "block"]
    supply_cols = [c for c in hours.columns if c.startswith(("avail_", "cleared_"))] + [
        "net_import_mw", "demand_mw", "battery_net_mw", "stack_demand_mw", "cost_gas", "cost_vre", "cost_coal", "cost_hydro"]
    supply = hours.groupby(keys)[supply_cols].mean()
    g = cases.groupby(["case", *keys])
    stack = pd.DataFrame({"hours": g.size(), "marginal_tech": g.marginal_tech.agg(_modal),
                          "marginal_cost": g.marginal_cost.mean(), "margin_300_mw": g.margin_300_mw.mean(),
                          "margin_300_min_mw": g.margin_300_mw.min()})
    # A day-block missing dispatch hours (e.g. 2025-09 archive gaps) has no reconstructable demand; drop it.
    stack = stack[stack.hours.to_numpy() == stack.index.get_level_values("block").map(BLOCK_HOURS).to_numpy()]
    shares = pd.crosstab([cases.case, cases.region, cases.day, cases.block], cases.marginal_tech, normalize="index")
    stack = stack.join(shares.reindex(columns=list(TECHS), fill_value=0.0).add_prefix("hours_share_"))
    obs = []
    for r in REGIONS:
        p = market[r]
        obs.append(pd.DataFrame({"region": r, "day": market.day, "block": market.block, "price": p,
                                 "above_300": p > CAP_STRIKE}))
    obs = pd.concat(obs).groupby(keys).agg(mean_price=("price", "mean"), share_above_300=("above_300", "mean"))
    w = setters.assign(day=(setters.interval_end - pd.Timedelta(minutes=5)).dt.normalize(),
                       block=(setters.interval_end - pd.Timedelta(minutes=5)).dt.hour.map(BLOCKS))
    sw = w.pivot_table(index=keys, columns="observed_tech", values="weight", aggfunc="sum", fill_value=0.0)
    sw = sw.div(sw.sum(axis=1), axis=0).add_prefix("setter_share_")
    local = w.assign(w_local=w.weight * w.local).groupby(keys)[["w_local", "weight"]].sum()
    sw["setter_share_local"] = local.w_local / local.weight
    e = w[w.energy_offer].assign(w_battery=lambda x: x.weight * x.observed_tech.eq("battery"))
    e = e.groupby(keys)[["w_battery", "weight"]].sum()
    sw["setter_share_battery_energy_offer"] = (e.w_battery / e.weight.replace(0, np.nan)).reindex(sw.index).fillna(0.0)
    out = stack.reset_index().merge(supply.reset_index(), on=keys, how="left")
    out = out.merge(obs.reset_index(), on=keys, how="left").merge(sw.reset_index(), on=keys, how="left")
    return out


def setter_confusion(cases, setters, market):
    """Assumed (base-case hourly stack) against observed (NEMDE setter, |increase|-weighted) marginal technology."""
    base = cases[cases.case == "base"][["region", "hour_start", "block", "marginal_tech"]]
    s = setters.assign(hour_start=(setters.interval_end - pd.Timedelta(minutes=5)).dt.floor("h"))
    x = s.merge(base, on=["region", "hour_start"], how="inner")
    x["above_300"] = x.price > CAP_STRIKE
    x["w_local"] = x.weight * x.local
    g = x.groupby(["region", "block", "marginal_tech", "observed_tech"])
    out = pd.DataFrame({"weight_intervals": g.weight.sum(),
                        "local_share": g.w_local.sum() / g.weight.sum(),
                        "mean_price": g.apply(lambda d: np.average(d.price, weights=d.weight) if d.weight.sum() else np.nan,
                                              include_groups=False),
                        "share_above_300": g.apply(lambda d: np.average(d.above_300, weights=d.weight) if d.weight.sum() else np.nan,
                                                   include_groups=False)}).reset_index()
    out = out.rename(columns={"marginal_tech": "assumed_tech"})
    out["share_of_assumed"] = out.weight_intervals / out.groupby(["region", "block", "assumed_tech"]).weight_intervals.transform("sum")
    return out


def stack_quarterly(rb):
    """Quarterly region-block summary per case, weighting day-blocks by hours."""
    rb = rb.assign(quarter=pd.PeriodIndex(rb.day, freq="Q").astype(str))
    keys = ["case", "region", "quarter", "block"]
    mean_cols = [c for c in rb.columns if c.startswith(("avail_", "cleared_", "hours_share_", "setter_share_"))] + [
        "demand_mw", "stack_demand_mw", "battery_net_mw", "net_import_mw", "marginal_cost", "margin_300_mw",
        "mean_price", "share_above_300", "cost_gas", "cost_vre"]
    g = rb.groupby(keys)
    out = g[mean_cols].mean()
    out["day_blocks"] = g.size()
    out["modal_marginal_tech"] = g.marginal_tech.agg(_modal)
    return out.reset_index()


def pair_blocks(rb, db):
    """Direction day-block pair state: marginal technologies, natural flow sign and its relation to observed flow."""
    base = rb[rb.case == "base"].set_index(["region", "day", "block"])
    rows = []
    for d, (_, _, origin, dest) in DIRECTIONS.items():
        x = db[db.direction == d][["direction", "day", "block", "quarter", "mean_flow", "swap_spread", "clipped_spread",
                                     "capcap_spread", "dest_cap_payout", "energy_cash_aud", "cap_cash_aud", "cash_aud",
                                     "cash_per_unit_aud", "unit_proportion", "energy_frequency", "cap_frequency",
                                     "notional"]].astype({"direction": str, "block": str})
        for side, region in (("origin", origin), ("dest", dest)):
            b = base.xs(region, level="region")[["marginal_tech", "marginal_cost", "margin_300_mw", "demand_mw", "cost_gas"]]
            b = b.add_prefix(f"{side}_").reset_index()
            x = x.merge(b, on=["day", "block"], how="inner")
        diff = x.dest_marginal_cost - x.origin_marginal_cost
        x["natural_sign"] = np.where(diff.abs() <= NATURAL_DEADBAND, 0, np.sign(diff)).astype(int)
        x["joint_class"] = x.origin_marginal_tech + ">" + x.dest_marginal_tech
        observed = np.sign(x.mean_flow)
        x["relation"] = np.select([x.natural_sign == 0, observed == x.natural_sign], ["balanced", "consistent"],
                                  "counter-natural")
        rows.append(x)
    out = pd.concat(rows, ignore_index=True)
    out["year_2022"] = out.day.dt.year == 2022
    return out


def natural_flow_summary(pb):
    """Frequency, residue bands and spreads by joint class and relation, for all days, ex-2022 and 2022."""
    out = []
    periods = {"all": pb, "ex_2022": pb[~pb.year_2022], "2022": pb[pb.year_2022]}
    for period, x in periods.items():
        if x.empty:
            continue
        for keys in (["direction", "joint_class", "relation"], ["direction", "relation"], ["direction", "joint_class"]):
            g = x.groupby(keys)
            s = pd.DataFrame({"day_blocks": g.size(), "energy_cash_aud": g.energy_cash_aud.sum(),
                              "cap_cash_aud": g.cap_cash_aud.sum(), "cash_per_unit_aud": g.cash_per_unit_aud.sum(),
                              "mean_flow_mw": g.mean_flow.mean(), "swap_spread": g.swap_spread.mean(),
                              "clipped_spread": g.clipped_spread.mean(), "capcap_spread": g.capcap_spread.mean(),
                              "energy_frequency": g.energy_frequency.mean(), "cap_frequency": g.cap_frequency.mean()})
            s = s.reset_index()
            total = x.groupby("direction").size()
            cash = x.groupby("direction").cash_aud.sum()
            s["share_of_day_blocks"] = s.day_blocks / s.direction.map(total)
            s["share_of_cash"] = (s.energy_cash_aud + s.cap_cash_aud) / s.direction.map(cash).replace(0, np.nan)
            for k in ("joint_class", "relation"):
                if k not in s:
                    s[k] = "all"
            out.append(s.assign(period=period))
    cols = ["period", "direction", "joint_class", "relation"]
    res = pd.concat(out, ignore_index=True)
    return res[cols + [c for c in res.columns if c not in cols]]
