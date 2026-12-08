"""Rebuild pre-loop cap and residue attribution from the retained five-minute ledger."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter
from nemic.congestion.quarter import unit_terms


ROOT = Path(__file__).resolve().parents[2]
DIRECTIONS = {
    "VICNSW": ("VIC-NSW", 1), "NSWVIC": ("VIC-NSW", -1),
    "NSWQLD": ("NSW-QLD", 1), "QLDNSW": ("NSW-QLD", -1),
    "VICSA": ("VIC-SA", 1), "SAVIC": ("VIC-SA", -1),
}
OUTPUT = ROOT / "reports/congestion_drivers/evidence"


def hedge_replays(quarters):
    """Fit terminal cash offsets on completed quarters, skipping the adjacent quarter."""
    rows = []
    for direction, history in quarters.groupby("direction"):
        history = history.sort_values("quarter")
        for i in range(9, len(history)):
            train, test = history.iloc[:i-1], history.iloc[i]
            for name, leg in [("cash_only", None), ("destination_cap", "destination_cap_cash"),
                              ("cap_difference", "cap_spread_cash")]:
                ratio = 0.
                intercept = train.unit_cash.mean()
                offset = intercept
                if leg:
                    ratio = train[leg].cov(train.unit_cash) / train[leg].var()
                    intercept -= ratio * train[leg].mean()
                    offset = intercept + ratio * test[leg]
                rows.append(dict(direction=direction, quarter=test.quarter, method=name,
                                 train_end=train.quarter.iloc[-1], train_quarters=len(train),
                                 hedge_mw_per_unit=ratio, cash_intercept_aud=intercept,
                                 gross_unit_cash_aud=test.unit_cash, offset_aud=offset,
                                 residual_aud=test.unit_cash-offset))
    return pd.DataFrame(rows)


def case_offers(effective, units):
    bids = pd.read_parquet(effective, columns=["DUID", "direction", "delivery", "le300", "maxavail"])
    bids = bids.loc[bids.direction.eq("GEN")].merge(
        pd.read_parquet(units, columns=["DUID", "region"]), on="DUID", how="left", validate="many_to_one")
    if bids.duplicated(["DUID", "delivery"]).any() or bids.isna().any().any():
        raise ValueError("Incomplete generation offer coverage")
    bids["low_mw"] = bids[["le300", "maxavail"]].min(axis=1)
    panel = bids.groupby(["region", "delivery"]).agg(offered_mw=("low_mw", "sum"), units=("DUID", "size")).reset_index()
    clock = pd.date_range("2026-10-10 04:05", periods=288, freq="5min")
    for _, region in panel.groupby("region"):
        if not region.delivery.reset_index(drop=True).equals(pd.Series(clock)) or region.units.nunique() != 1:
            raise ValueError("Expected a complete trading day with a fixed unit cohort")
    panel["hour_start"] = (panel.delivery - pd.Timedelta(minutes=5)).dt.floor("h")
    return panel.groupby(["region", "hour_start"], as_index=False).agg(
        mean_offer_mw=("offered_mw", "mean"), generation_duids=("units", "first"))


def main():
    source = ROOT / "data/valuation_v2"
    prices = pd.read_parquet(source / "panel/prices.parquet", columns=["time", "REGIONID", "RRP"])
    prices = prices.pivot(index="time", columns="REGIONID", values="RRP")
    ledger = pd.read_parquet(source / "settlement/directional_5min.parquet")
    panel = prices.join(ledger, how="inner", validate="one_to_one")
    start, end = "2021-10-01 00:05", "2026-07-01 00:00"
    panel = panel.loc[start:end]
    if not panel.index.equals(pd.date_range(start, end, freq="5min")):
        raise ValueError("Expected complete five-minute observations on the fixed NEM clock")
    interval_start = panel.index - pd.Timedelta(minutes=5)
    quarter = interval_start.to_period("Q")
    clock_rows, quarter_rows = [], []
    rows = []
    for direction, (border, sign) in DIRECTIONS.items():
        regions = border.split("-")[::sign]
        origin, destination = (panel[region + "1"] for region in regions)
        flow = panel[border + "_netflow"] * sign
        gross = panel[direction + "_pos"]
        cap = (destination - 300).clip(lower=0) - (origin - 300).clip(lower=0)
        if pd.concat([origin, destination, flow, gross], axis=1).isna().any().any():
            raise ValueError(f"Missing price, flow or settlement for {direction}")
        quarterly_cap = cap.groupby(quarter).mean()
        quarterly_gross = gross.groupby(quarter).sum()
        destination_cap = (destination - 300).clip(lower=0)
        clipped = destination.clip(upper=300) - origin.clip(upper=300)
        if not np.allclose(destination-origin, clipped+cap):
            raise ValueError("Energy and cap components must reconcile")
        proportions = [unit_terms(q, q.start_time, direction)[1] for q in quarterly_gross.index]
        quarter_rows.append(pd.DataFrame(dict(direction=direction, quarter=quarterly_gross.index.astype(str),
            gross_pool_aud=quarterly_gross.values, unit_cash=quarterly_gross.values*proportions,
            base_spread_aud_mwh=(destination-origin).groupby(quarter).mean().values,
            clipped_spread_aud_mwh=clipped.groupby(quarter).mean().values,
            cap_spread_aud_mwh=quarterly_cap.values, cap_spread_cash=cap.groupby(quarter).sum().values/12,
            destination_cap_cash=destination_cap.groupby(quarter).sum().values/12)))
        clock = pd.DataFrame(dict(gross=gross, destination_only=gross.where((destination>300)&(origin<=300), 0)))
        clock = clock.groupby(interval_start.hour).sum().rename_axis("hour_start").reset_index()
        clock["direction"] = direction
        clock["gross_share_pct"] = 100 * clock.gross / gross.sum()
        clock["destination_only_share_pct"] = 100 * clock.destination_only / gross.sum()
        clock_rows.append(clock)
        states = {
            "destination_only": (destination > 300) & (origin <= 300),
            "both": (destination > 300) & (origin > 300),
            "origin_only": (origin > 300) & (destination <= 300),
            "neither": (destination <= 300) & (origin <= 300),
        }
        for state, mask in states.items():
            rows.append(dict(direction=direction, price_state=state, intervals=int(mask.sum()),
                             sample_intervals=len(panel), sample_quarters=len(quarterly_cap),
                             forward_net_flow_share=(flow[mask] > 0).mean(),
                             median_signed_net_flow_mw=flow[mask].median(),
                             gross_pool_aud=gross[mask].sum(), gross_pool_share=gross[mask].sum()/gross.sum(),
                             contribution_to_cap_spread_aud_mwh=cap[mask].sum()/len(panel),
                             cap_gross_pool_quarterly_correlation=quarterly_cap.corr(quarterly_gross)))
    evidence = pd.DataFrame(rows)
    evidence.to_csv(OUTPUT / "quarter_ahead_cap_attribution.csv", index=False)
    pd.concat(clock_rows).to_csv(OUTPUT / "quarter_ahead_hourly.csv", index=False)
    quarters = pd.concat(quarter_rows, ignore_index=True)
    quarters.to_csv(OUTPUT / "quarter_ahead_cash.csv", index=False)
    hedge_replays(quarters).to_csv(OUTPUT / "quarter_ahead_hedges.csv", index=False)
    case = ROOT / "rebid_mistress/data/results"
    case_offers(case / "effective.parquet", case / "units.parquet").to_csv(OUTPUT / "quarter_ahead_offers.csv", index=False)
    plants = ROOT / "station_modelling/nem_coal_prices_reviewed.csv"
    coal = pd.read_csv(plants).dropna(subset=["BASE_AUD_GJ"])
    coal.groupby("STATE").agg(stations=("PLANT", "count"), low=("LOW_AUD_GJ", "median"),
        base=("BASE_AUD_GJ", "median"), high=("HIGH_AUD_GJ", "median")).to_csv(OUTPUT / "quarter_ahead_coal.csv")
    inputs = [source / "panel/prices.parquet", source / "settlement/directional_5min.parquet",
              case / "effective.parquet", case / "units.parquet", plants]
    hashes = {}
    for path in inputs:
        with path.open("rb") as stream:
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    (OUTPUT / "quarter_ahead_inputs.json").write_text(json.dumps(hashes, indent=2)+"\n", encoding="utf-8")
    shares = evidence.pivot(index="direction", columns="price_state", values="gross_pool_share")
    order = ["VICNSW", "QLDNSW", "NSWQLD", "NSWVIC", "VICSA", "SAVIC"]
    states = ["neither", "destination_only", "both", "origin_only"]
    fig = Figure(figsize=(9, 4.2), layout="constrained", facecolor="white")
    ax = fig.subplots()
    shares.loc[order, states].plot.barh(ax=ax, stacked=True, width=.6,
                                      color=["#b1c9d6", "#194f73", "#9a6435", "#b9a6cc"])
    names = []
    for direction in order:
        border, sign = DIRECTIONS[direction]
        a, b = border.split("-")[::sign]
        names.append(f"{a} to {b}")
    ax.set_yticks(range(len(order)), names)
    ax.invert_yaxis()
    ax.set_ylabel("")
    ax.set_xlabel("Share of gross directional residue")
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(["Neither above $300", "Destination only", "Both", "Origin only"],
              loc="lower center", bbox_to_anchor=(.5, 1.02), ncols=2, frameon=False)
    fig.savefig(Path(__file__).with_name("quarter_ahead_cap_attribution.png"), dpi=140)


if __name__ == "__main__":
    main()
