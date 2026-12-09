"""Stage analysis: residue bands, stack state, natural flow, comparable quarters, portfolios and prior checks.

Steps 1 and 6 use the existing valuation panels over the full window. Steps 2-5 run on the months whose
dispatch and price-setter parquet files exist (or the `--months` subset of them).
"""
import argparse
import time

import numpy as np
import pandas as pd

from nemic.attribution import bands, portfolios, stack, views
from nemic.attribution.common import (BLOCKS, DATA, DIRECTIONS, EVIDENCE, FIRST_INTERVAL_END, GAS_HUB, LAST_INTERVAL_END,
                                      NOTIONAL_BEFORE, REGIONS, ROOT, interval_start)

VALUATION = ROOT / "data/valuation_v2"
PANEL = DATA / "panel"
CONTEXT = EVIDENCE / "context"
DRIVERS = ROOT / "data/processed/drivers.parquet"
BASSLINK = "T-V-MNSP1"
MLF_ASSETS = ("VIC1-NSW1", "NSW1-QLD1", "V-SA")


def load_market():
    p = pd.read_parquet(VALUATION / "panel/prices.parquet", columns=["time", "REGIONID", "RRP"])
    p = p[(p.time >= FIRST_INTERVAL_END) & (p.time <= LAST_INTERVAL_END)]
    m = p.pivot(index="time", columns="REGIONID", values="RRP").sort_index()
    m.columns = [c.removesuffix("1") for c in m.columns]
    m = m[list(REGIONS)]
    expected = pd.date_range(FIRST_INTERVAL_END, LAST_INTERVAL_END, freq="5min")
    if not m.index.equals(expected) or m.isna().any().any():
        raise ValueError("Price panel does not cover every interval of the study window.")
    start = interval_start(m.index)
    m["day"] = start.normalize()
    m["hour"] = start.hour
    m["block"] = m.hour.map(BLOCKS)
    m["quarter"] = start.to_period("Q")
    return m


def load_interconnectors(index, assets):
    x = pd.read_parquet(VALUATION / "panel/interconnectors.parquet",
                        columns=["time", "INTERCONNECTORID", "MWFLOW", "METEREDMWFLOW", "MWLOSSES", "MARGINALLOSS"],
                        filters=[("INTERCONNECTORID", "in", list(assets))])
    return {k: g.set_index("time").reindex(index) for k, g in x.groupby("INTERCONNECTORID", observed=True)}


def load_ledger(market, basslink):
    """Settled directional ledger, with Basslink replaced by the notional metered-flow residue before 2026-07."""
    from nemic.valuation import settlement
    ledger = pd.read_parquet(VALUATION / "settlement/directional_5min.parquet").reindex(market.index)
    # Frozen effective dates from MMSDM, so the two release archives suffice for a report rebuild.
    dated = pd.read_csv(CONTEXT / "basslink_loss_shares.csv", parse_dates=["effective_date"])
    share = dated.set_index("effective_date").from_region_loss_share.reindex(market.index, method="ffill")
    if share.isna().any():
        raise ValueError("No effective Basslink loss share for part of the study window")
    prices = market[["TAS", "VIC"]].rename(columns={"TAS": "TAS1", "VIC": "VIC1"})
    residue = settlement.asset_residue(prices, basslink, "TAS1", "VIC1", share, "METEREDMWFLOW").fillna(0.0)
    flow = basslink.METEREDMWFLOW.fillna(0.0)
    netflow = f"{DIRECTIONS['TASVIC'][0]}_netflow"
    for d, cutoff in NOTIONAL_BEFORE.items():
        mask = interval_start(market.index) < pd.Timestamp(cutoff)
        towards = flow * DIRECTIONS[d][1] > 0
        ledger.loc[mask, f"{d}_pos"] = residue.where(towards, 0.0).clip(lower=0.0)[mask]
        ledger.loc[mask, netflow] = flow[mask]
    if ledger[[f"{d}_pos" for d in DIRECTIONS]].isna().any().any():
        raise ValueError("Directional ledger has gaps inside the study window.")
    return ledger


def write_csv(frame, name):
    path = EVIDENCE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, lineterminator="\n", float_format="%.10g")
    return path


def write_panel(frame, name):
    PANEL.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(PANEL / name, index=False)


def available_months(requested):
    """Months with a dispatch and a price-setter parquet plus meta JSON."""
    def done(stage):
        return {p.stem for p in (DATA / stage).glob("*.parquet") if p.with_suffix(".json").exists()}
    have = done("dispatch") & done("price_setter")
    return sorted(have & set(requested) if requested else have)


def read_months(stage, months):
    return pd.concat([pd.read_parquet(DATA / stage / f"{m}.parquet") for m in months], ignore_index=True)


def load_gas():
    g = pd.read_csv(CONTEXT / "gas_daily.csv", parse_dates=["date"])
    g = g.pivot_table(index="date", columns="series", values="value", aggfunc="mean")
    missing = set(GAS_HUB.values()) - set(g.columns)
    if missing:
        raise ValueError(f"gas_daily.csv lacks hub series {sorted(missing)}")
    return g[sorted(set(GAS_HUB.values()))]


def load_lgc():
    """Quarterly LGC spot; None (SPEC linear fallback) when the context stage found no citable series."""
    path = CONTEXT / "lgc_quarterly.csv"
    x = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["period", "series", "value"])
    x = x[x.series == "LGC_SPOT"]
    return pd.Series(x.value.to_numpy(float), index=pd.PeriodIndex(x.period, freq="Q")) if len(x) else None


def demand_check(hours):
    """Hourly reconstructed operational demand against drivers.parquet <R>1__demand (from 2023-09)."""
    d = pd.read_parquet(DRIVERS, columns=[f"{r}1__demand" for r in REGIONS])
    d = d.groupby((d.index - pd.Timedelta(minutes=30)).floor("h")).mean()
    d.columns = [c.split("1__")[0] for c in d.columns]
    ref = d.stack().rename("reference_demand_mw").rename_axis(["hour_start", "region"]).reset_index()
    x = hours[["region", "hour_start", "demand_mw"]].merge(ref, on=["region", "hour_start"], how="inner")
    if x.empty:
        return pd.DataFrame()
    x["month"] = x.hour_start.dt.to_period("M").astype(str)
    x["error"] = x.demand_mw - x.reference_demand_mw
    g = x.groupby(["month", "region"])
    out = pd.DataFrame({"hours": g.size(), "mean_reference_mw": g.reference_demand_mw.mean(),
                        "mean_reconstructed_mw": g.demand_mw.mean(), "bias_mw": g.error.mean(),
                        "mae_mw": g.error.apply(lambda e: e.abs().mean())})
    out["mae_pct"] = out.mae_mw / out.mean_reference_mw * 100
    return out.reset_index()


def interval_cash(market, ledger):
    cols = {}
    for d in DIRECTIONS:
        _, _, _, _, cash, band, _ = bands.interval_terms(market, ledger, d)
        cols[f"{d}_cash"] = cash
        cols[f"{d}_cap"] = band["cap"]
    return pd.DataFrame(cols, index=market.index)


def stack_steps(months, market, ics, blocks, ledger):
    registry = pd.read_parquet(DATA / "reference/unit_registry.parquet")
    parts = [stack.unit_hours(pd.read_parquet(DATA / "dispatch" / f"{m}.parquet"), registry) for m in months]
    units = pd.concat([u for u, _ in parts], ignore_index=True)
    missing = pd.concat([m for _, m in parts], ignore_index=True)
    units["DUID"] = units.DUID.astype("category")
    flows = pd.DataFrame({a: ics[a].MWFLOW for a in stack.IC_ASSETS})
    hours = stack.region_hours(units, stack.net_imports(flows))
    demand = demand_check(hours)
    write_csv(demand, "demand_reconstruction.csv")
    unmatched = missing.cleared_mw.abs().sum() / (units.cleared_mw.abs().sum() + missing.cleared_mw.abs().sum())
    worst = demand.sort_values("mae_pct").tail(3)
    print(f"step 2: {len(months)} months; {len(hours):,} region-hours; unmatched DUID energy share {unmatched:.3%}; "
          f"demand MAE {demand.mae_mw.sum() / demand.mean_reference_mw.sum():.2%} of mean demand; worst region-months: "
          + ", ".join(f"{r.region} {r.month} {r.mae_pct:.2f}%" for r in worst.itertuples()))
    hourly_price = (market[list(REGIONS)].groupby(interval_start(market.index).floor("h")).mean()
                    .stack().rename("price").rename_axis(["hour_start", "region"]).reset_index())
    retail = pd.read_csv(EVIDENCE / "retail_shares.csv")
    positions = portfolios.hourly_positions(units, hours, retail, hourly_price)
    write_csv(portfolios.portfolio_positions(positions), "portfolio_positions.csv")
    write_csv(portfolios.revealed_cover(positions), "revealed_cover.csv")
    cash = interval_cash(market, ledger)
    write_csv(portfolios.constraint_coownership(cash, registry), "constraint_coownership.csv")
    if not (CONTEXT / "gas_daily.csv").exists():
        print("BLOCKED: context/gas_daily.csv is missing; stack state, setter confusion, pair state, comparable "
              "quarters and the position-flow relation were not run.")
        return
    hours = stack.add_costs(hours, load_gas(), load_lgc())
    cases = stack.stack_cases(hours)
    setters = stack.setter_weights(read_months("price_setter", months), registry)
    rb = stack.region_blocks(cases, hours, market, setters)
    write_panel(rb, "region_blocks.parquet")
    write_csv(stack.stack_quarterly(rb), "stack_states_quarterly.csv")
    write_csv(stack.setter_confusion(cases, setters, market), "setter_confusion.csv")
    write_csv(stack.remote_setter_residue(setters, cash), "remote_setter_residue.csv")
    pb = stack.pair_blocks(rb, blocks)
    write_panel(pb.assign(quarter=pb.quarter.astype(str)), "pair_blocks.parquet")
    write_csv(stack.natural_flow_summary(pb), "natural_flow_summary.csv")
    write_csv(views.state_values(pb), "state_values.csv")
    write_csv(views.quarter_view_examples(pb), "quarter_view_examples.csv")
    write_csv(portfolios.position_flow_relation(positions, pb), "portfolio_flow_relation.csv")
    print(f"steps 3-5: {len(pb):,} direction day-blocks with pair state")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m nemic.attribution analysis")
    ap.add_argument("--months", nargs="*", help="YYYY-MM months for steps 2-5 (default: every month with inputs)")
    ap.add_argument("--skip-bands", action="store_true", help="Reuse the saved direction_blocks panel for steps 1 and 6")
    args = ap.parse_args(argv)
    t0 = time.time()
    market = load_market()
    ics = load_interconnectors(market.index, tuple(stack.IC_ASSETS))
    ledger = load_ledger(market, ics[BASSLINK])
    if args.skip_bands and (PANEL / "direction_blocks.parquet").exists():
        blocks = pd.read_parquet(PANEL / "direction_blocks.parquet")
        blocks["quarter"] = blocks.day.dt.to_period("Q")
    else:
        blocks = bands.residue_bands(market, ledger)
        write_panel(blocks.assign(quarter=blocks.quarter.astype(str)), "direction_blocks.parquet")
    quarterly = bands.quarterly_bands(blocks, market, ledger)
    write_csv(quarterly, "residue_bands_quarterly.csv")
    mlf = {a: ics[a].MARGINALLOSS for a in MLF_ASSETS}
    prior = bands.prior_findings(quarterly, blocks, market, ledger, mlf)
    write_csv(prior, "prior_findings_check.csv")
    checks = quarterly[quarterly.band == "all"]
    print(f"step 1: {len(blocks):,} direction day-blocks; {int(checks.reconciled.sum())}/{len(checks)} direction-quarters "
          f"reconciled; max |band sum - ledger| {checks.band_sum_minus_ledger_aud.abs().max():.3g} AUD; "
          f"max spread identity error {checks.spread_identity_max_abs_error.max():.3g}")
    print(f"step 6: {int(prior.flag.sum())}/{len(prior)} prior findings flagged")
    months = available_months(args.months)
    if months:
        stack_steps(months, market, ics, blocks, ledger)
    else:
        print("steps 2-5: no month has both dispatch and price-setter inputs yet")
    print(f"analysis: {time.time() - t0:.0f}s")
