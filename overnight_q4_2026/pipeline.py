"""Offline Stage 3 analysis over consolidated Stage 2 tables only."""

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from . import config as cfg
from .analytics_config import LINKS, NIGHT, SPOTLIGHT_DATES, TIME
from .attribution import select_deep_dives, separation, tag_drivers
from .bidstack_decomp import curve_snapshot, decompose
from .drivers import night_drivers, process_units, relative_drivers, timeline
from .network import binding_equations, link_states, network_intervals
from .offers import prepare_details
from .regimes import cross_region_regimes, price_regimes, tag_intervals
from .setters import hybrid_setters, official_setters
from .storage import Budget, atomic_sink, enforce_storage_guard, write_json


def analyse_units(read, prices, details):
    """Bound the ten-band matrices to one week. Never split a night."""
    days = read("bid_day_offer")
    dates = sorted(prices.night_date.unique())
    metrics, proxies, stacks = [], [], {}
    for i in range(0, len(dates), 7):
        batch = dates[i : i + 7]
        start = pd.Timestamp(batch[0]) + pd.Timedelta(hours=21)
        end = pd.Timestamp(batch[-1]) + pd.Timedelta(days=1, hours=6)

        def window(table):
            col = cfg.TIME_COLUMN[table]
            return read(table, filters=[(col, ">", start), (col, "<=", end)])

        units, proxy, curves = process_units(
            window("dispatch_load"),
            window("bid_per_offer"),
            days,
            details,
            prices[prices.night_date.isin(batch)],
        )
        metrics.append(units)
        proxies.append(proxy)
        stacks.update(curves)
    return (
        pd.concat(metrics, ignore_index=True),
        pd.concat(proxies, ignore_index=True),
        stacks,
    )


def select_spotlights(ledger):
    """Use matched triads only. Partial studies explicitly list missing dates."""
    picks, missing = [], []
    for day in SPOTLIGHT_DATES:
        triad = ledger[
            ledger.night_date.eq(day) & ledger.sub_85_flag & ledger.is_complete_unit_bid
        ].set_index("region")
        if not set(cfg.TARGET_REGIONS).issubset(triad.index):
            missing.append(day)
            continue
        for region in cfg.TARGET_REGIONS:
            row = triad.loc[region]
            picks.append(
                dict(
                    region=region,
                    night_date=day,
                    regime=row.regime,
                    near_low=bool(row.near_low_flag),
                    rrp_mean=float(row.rrp_mean),
                    primary_driver=row.primary_driver,
                    n_unit_bid_intervals=int(row.n_unit_bid_intervals),
                    folder=f"sub_85_spotlights/{region}_{day.replace('-', '')}",
                )
            )
    return picks, missing


def run_analysis(root=cfg.DATA, *, limit=cfg.MAX_BYTES):
    root = Path(root)
    out = root / "analytics"
    enforce_storage_guard(root, limit)

    def read(name, **kwargs):
        return pd.read_parquet(root / "tables" / (name + ".parquet"), **kwargs)

    def save(name, frame, csv=False):
        with atomic_sink(out / (name + ".parquet"), Budget(root, limit)) as sink:
            pq.write_table(
                pa.Table.from_pandas(frame, preserve_index=False),
                sink,
                compression="zstd",
            )
        if csv:
            with atomic_sink(out / (name + ".csv"), Budget(root, limit)) as sink:
                sink.write(frame.to_csv(index=False).encode("utf-8"))

    prices = tag_intervals(
        read("dispatch_price").rename(columns={"REGIONID": "region"})
    )
    regimes = price_regimes(prices)
    cross = cross_region_regimes(regimes)
    bindings = binding_equations(
        read("dispatch_constraint"), read("spd_ic_constraint"), read("gencon_data")
    )
    states = link_states(read("dispatch_interconnector"), prices, bindings)
    network = network_intervals(states, prices)
    details = prepare_details(read("dudetail_summary"))
    units, proxy, stacks = analyse_units(read, prices, details)
    official = official_setters(read(cfg.SETTERS), details)
    setters, setter_intervals, validation = hybrid_setters(official, proxy)
    intervals = timeline(
        prices,
        read("dispatch_regionsum"),
        units,
        network,
        read(cfg.WEATHER),
        setter_intervals,
    )
    nights = relative_drivers(night_drivers(intervals, regimes))
    effects, refs = decompose(nights, stacks)
    ledger = nights.merge(effects, on=NIGHT, how="left").merge(
        setters, on=NIGHT, how="left"
    )
    ledger = tag_drivers(ledger[ledger.region.isin(cfg.TARGET_REGIONS)]).sort_values(
        NIGHT
    )
    separation_rows, summary = separation(ledger)
    picks = select_deep_dives(ledger, stacks)
    spotlights, missing_spotlights = select_spotlights(ledger)
    soft = ledger[ledger.sub_85_flag]
    soft_summary = dict(
        total=len(soft),
        near_low=int(soft.near_low_flag.sum()),
        all_three_dates=cross.loc[cross.all_three_sub_85, "night_date"]
        .dt.strftime("%Y-%m-%d")
        .tolist(),
        by_region={
            region: dict(
                low=int(g.regime.eq("Low").sum()),
                near_low=int(g.near_low_flag.sum()),
                total=len(g),
                primary_drivers=g.loc[g.is_complete_unit_bid, "primary_driver"]
                .value_counts()
                .to_dict(),
            )
            for region, g in soft.groupby("region", observed=True)
        },
    )
    save("regional_regimes", nights)
    save("cross_region_regimes", cross)
    save("binding_equations", bindings)
    save("directional_link_states", states)
    save("price_setter_intervals", setter_intervals)
    save("night_ledger", ledger, True)
    save("regime_separation", separation_rows)
    write_json(root, out / "price_setter_validation.json", validation, limit)
    write_json(root, out / "separation_summary.json", summary, limit)
    for pick in picks:
        pick["folder"] = (
            f"deep_dives/{pick['region']}_{pick['regime']}_{pd.Timestamp(pick['night_date']):%Y%m%d}"
        )
    for pick in picks + spotlights:
        region, date = pick["region"], pd.Timestamp(pick["night_date"])
        if region not in refs:
            raise ValueError(f"No complete reference for {region}")
        folder = pick["folder"]
        sample = intervals[
            (intervals.region == region) & intervals.night_date.eq(date)
        ].sort_values(TIME)
        if pick in spotlights:
            expected = pd.date_range(
                pd.Timestamp.combine(date.date(), cfg.BUFFER_START),
                periods=108,
                freq="5min",
            )
            if (
                not expected.equals(pd.DatetimeIndex(sample[TIME]))
                or sample.RRP.isna().any()
                or not sample.unit_bid.all()
            ):
                raise ValueError(f"Incomplete five-minute spotlight: {folder}")
            # Include all incident equations, even when neither flow flag fired.
            links = [ic for ic, (_, a, b) in LINKS.items() if region in (a, b)]
            ids = bindings.loc[
                bindings.INTERCONNECTORID.isin(links) & bindings[TIME].isin(expected)
            ]
            sample["incident_equations"] = sample[TIME].map(
                ids.groupby(TIME).GENCONID.agg(lambda g: ",".join(sorted(set(g))))
            )
        pick["timeline_intervals"] = len(sample)
        save(folder + "/timeline", sample, True)
        save(
            folder + "/offer_curve",
            curve_snapshot(stacks[region, date], refs[region]),
            True,
        )
    generation = ledger.generation_mwh.sum()
    unresolved = ledger.unidentified_fuel_mwh.sum()
    result = dict(
        night_rows=len(ledger),
        nights=int(ledger.night_date.nunique()),
        complete_price=int(ledger.is_complete_price.sum()),
        complete_unit_bid=int(ledger.is_complete_unit_bid.sum()),
        partial_tail=int(ledger.is_partial_tail.sum()),
        unmatched_generating_records=int(ledger.unmatched_generating_records.sum()),
        fallback_tlf_records=int(ledger.fallback_tlf_records.sum()),
        unidentified_fuel_records=int(ledger.unidentified_fuel_records.sum()),
        unidentified_fuel_generation_share=(
            float(unresolved / generation) if generation > 0 else None
        ),
        missing_deep_dives=[
            f"{region} {label}"
            for region in cfg.TARGET_REGIONS
            for label in ("Low", "High")
            if not any(p["region"] == region and p["regime"] == label for p in picks)
        ],
        deep_dives=picks,
        sub_85_summary=soft_summary,
        sub_85_spotlights=spotlights,
        missing_sub_85_spotlights=missing_spotlights,
        regime_counts=ledger.groupby("region", observed=True)
        .regime.value_counts()
        .unstack(fill_value=0)
        .to_dict("index"),
        limitations=[
            "Observed dispatch limits are solution outputs. Minimum incident headrooms are not transfer capabilities.",
            "Non-VRE generation stack. Capped MW averaged at exact RRN prices. Median complete Neutral reference or complete quarter fallback. Endpoint flag marks exhausted supply.",
            "In-merit offers more than $1/MWh below spot are capped at nonnegative cleared MW per unit and interval. Constrained-off MW is a proxy. Cheap-offer totals and setter matching retain the original availability-capped ladder.",
            "Shapley and availability counterfactual prices are bounded to [-100.0, 500.0] $/MWh. Spot less model uses the bounded model price. Offer curve snapshots retain unbounded RRN prices.",
            "Availability changes first at fixed DUID shares. Pure offers are the residual. Rebid contributions compare effective entries, not initial bid history.",
            "Unit/bid completeness measures temporal coverage. Unmatched generating records and loss-factor substitutions are counted separately.",
            "Partial nights retain observed statistics and are excluded from complete-night references and separation.",
            "Setter reconstruction is a proxy. See matched XML validation and interval source labels.",
            "Descriptive within-quarter associations only. FCAS prices average available services per side.",
        ],
    )
    write_json(root, out / "analysis_summary.json", result, limit)
    enforce_storage_guard(root, limit)
    return result
