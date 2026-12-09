"""Available MW, dispatched MW and price scarcity are three different observations."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import CAP_STRIKE, DATA, FUELS
from nemic.attribution.report import RECENT, TECH_COLOURS, WINDOW, pct
from nemic.attribution.stack import unit_hours

SOURCES = [
    (f"ch04_{k}", label, f"evidence/report_ch04_{k}.csv")
    for k, label in (
        ("clock", "NSW hourly fuel availability and signed output by clock hour"),
        ("blocks", "Regional fuel balances for 2022 and the last four quarters"),
        ("margin", "Below-strike margin bins, evening counts and observed price exceedances"),
        ("evening", "NSW evening demand and margin calculation on the first day of the recent window"),
    )
]


def _clock():
    registry = pd.read_parquet(DATA / "reference/unit_registry.parquet")
    ids = registry.loc[registry.region.eq("NSW"), "DUID"].unique().tolist()
    months = pd.period_range(
        pd.Period(RECENT[0]).asfreq("M", "start"), pd.Period(RECENT[-1]).asfreq("M", "end"), freq="M"
    )
    sums, counts = [], []
    for month in months:
        dispatch = pd.read_parquet(DATA / "dispatch" / f"{month}.parquet", filters=[("DUID", "in", ids)])
        u, _ = unit_hours(dispatch, registry)
        u = u.loc[u.region.eq("NSW")]
        hour = u.hour_start.dt.hour.rename("hour")
        sums.append(u.groupby([hour, "fuel"], observed=True)[["available_mw", "net_mw"]].sum())
        counts.append(u.hour_start.drop_duplicates().dt.hour.value_counts())
    n = pd.concat(counts, axis=1).sum(axis=1)
    x = (
        pd.concat(sums)
        .groupby(level=["hour", "fuel"])
        .sum()
        .reindex(pd.MultiIndex.from_product([range(24), FUELS], names=["hour", "fuel"]), fill_value=0)
    )
    x = x.div(n, axis=0, level="hour").reset_index()
    x["observed_hours"] = x.hour.map(n)
    return x


def _figure(r, frame, col, fuels, caption, note):
    fig = Figure(figsize=(9, 4))
    ax = fig.subplots()
    for fuel in fuels:
        g = frame.loc[frame.fuel.eq(fuel)]
        ax.plot(g.hour, g[col], label=fuel.replace("_", " ").capitalize(), color=TECH_COLOURS[fuel])
    ax.set(
        xlabel="Clock hour starting (NEM time, UTC+10)",
        ylabel="Available MW" if col == "available_mw" else "Net dispatched MW",
        xticks=range(0, 24, 2),
    )
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), frameon=False, ncol=len(fuels))
    fig.tight_layout()
    r.figure(fig, caption, note, "ch04_clock", "archives", "registry")


def render(r, ev):
    base = ev["rb"].loc[ev["rb"].case.eq("base")]
    clock = r.derive(_clock(), "ch04_clock")
    recent = base.day.dt.to_period("Q").astype(str).isin(RECENT)
    sel = base.loc[recent | base.day.dt.year.eq(2022)]
    cols = [c for c in base if c.startswith(("avail_", "cleared_"))] + [
        "net_import_mw",
        "demand_mw",
        "stack_demand_mw",
        "margin_300_mw",
    ]
    g = sel.groupby([np.where(sel.day.dt.year.eq(2022), "2022", "Recent"), "region", "block"], observed=True)
    balances = g[cols].mean().assign(blocks=g.size()).rename_axis(["sample", "region", "block"])
    r.derive(balances.reset_index(), "ch04_blocks")
    e = base.loc[base.block.eq("evening")].copy()
    bins = ["Below 0", "0 to <500", "500 to <1,500", "1,500 to <3,000", "3,000 or more"]
    e["bin"] = pd.cut(e.margin_300_mw, [-np.inf, 0, 500, 1500, 3000, np.inf], labels=bins, right=False)
    e["period"] = np.where(e.day.dt.year.eq(2022), "2022", "Other years")
    e["intervals"] = e.hours * 12
    e["above"] = (e.share_above_300 * e.intervals).round().astype(int)
    m = e.groupby(["region", "period", "bin"], observed=True).agg(
        evenings=("day", "size"), intervals=("intervals", "sum"), above=("above", "sum")
    )
    m["frequency"] = m.above / m.intervals
    r.derive(m.reset_index(), "ch04_margin")
    first = pd.Period(RECENT[0]).start_time
    example = base.loc[
        base.day.eq(first) & base.region.eq("NSW") & base.block.eq("evening"),
        [
            "day",
            "region",
            "block",
            "hours",
            "demand_mw",
            "battery_net_mw",
            "stack_demand_mw",
            "margin_300_mw",
            "margin_300_min_mw",
            "share_above_300",
        ],
    ].copy()
    example["below_strike_mw"] = example.stack_demand_mw + example.margin_300_mw
    r.derive(example, "ch04_evening")
    ex = example.iloc[0]
    old, new = (balances.loc[(k, "NSW")] for k in ("2022", "Recent"))
    mid, eve = new.loc["midday"], new.loc["evening"]
    nsw = m.loc["NSW"]
    thin, thick = nsw.loc[("Other years", bins[0])], nsw.loc[("Other years", bins[-1])]
    strike = f"A${CAP_STRIKE:.0f}/MWh"
    window = f"{RECENT[0]} to {RECENT[-1]}"
    r.section(
        "ch04-stack",
        "The regional stack: what was available, what ran and when prices cleared above the strike",
    )
    r.bullets(
        [
            f"NSW grid solar delivered {mid.cleared_solar:,.0f} MW at midday in {window}, against {eve.cleared_solar:,.0f} MW in the evening.",
            f"NSW batteries absorbed a net {-mid.cleared_battery:,.0f} MW at midday and supplied {eve.cleared_battery:,.0f} MW in the evening over the same period.",
            f"Outside 2022, NSW prices exceeded {strike} in {pct(thin.frequency)} of intervals on negative-margin evenings, against {pct(thick.frequency)} in the highest margin bin.",
        ],
        "ch04_blocks",
        "ch04_margin",
    )
    r.p(
        "The quantity a plant makes available and the quantity it clears answer different questions. The first describes capacity at that time, not how long it can run or the price at which its owner offers it. The second is the dispatch outcome in a connected market. A coal unit can remain available as its output falls; a battery can remain available to discharge while the fleet as a whole is charging.",
        "archives",
        "stack",
    )
    r.callout(
        "MECHANISM",
        "Subtract the battery once",
        "The regional balance starts with signed local dispatch plus net imports. Subtract observed net battery output to find the demand facing the non-battery stack: discharge reduces that demand, charging increases it. The margin compares this demand with local MW placed strictly below the cap strike under the base assumptions. It is not a physical reserve or an inventory of actual offers.",
        "spec",
        "stack",
    )
    _figure(
        r,
        clock,
        "available_mw",
        ["black_coal", "solar", "wind", "hydro", "battery"],
        "Availability is a clock-hour quantity, not nameplate capacity",
        f"NSW, mean MW by hour of day, {window}. Selected fuels; battery is discharge availability. Observed region-hours only.",
    )
    r.p(
        "Solar adds available megawatts when the sun is up, but cannot carry that availability into the evening. The thermal fleet has a different profile: its aggregate availability varies much less with the clock than its actual loading does. The lines are averages across days, so an evening with unusually weak wind need not have access to the wind quantity on this curve.",
        "ch04_clock",
    )
    _figure(
        r,
        clock,
        "net_mw",
        ["black_coal", "solar", "wind", "hydro", "gas", "battery"],
        "Cleared energy changes hands between technologies over the day",
        f"NSW, selected fuels, mean signed dispatched MW by clock hour, {window}. Negative battery or hydro output denotes net load.",
    )
    r.p(
        f"At midday, a charging fleet is a buyer even when some individual batteries discharge. Across complete NSW midday blocks the net purchase was {-mid.cleared_battery:,.0f} MW. By evening the change in net battery supply was {eve.cleared_battery-mid.cleared_battery:,.0f} MW; that is the change between two block means, not the volume of a single discharge cycle. Neither the charging source nor the stored energy remaining can be inferred from these net MW.",
        "ch04_blocks",
        "ch04_clock",
    )
    rows = []
    for reg in ("NSW", "QLD", "VIC", "SA", "TAS"):
        for b in ("midday", "evening"):
            s = balances.loc[("Recent", reg, b)]
            rows.append(
                [
                    reg,
                    b,
                    *(
                        f"{v:,.0f}"
                        for v in (
                            s.cleared_black_coal + s.cleared_brown_coal,
                            s.cleared_wind + s.cleared_solar,
                            s.cleared_gas,
                            s.cleared_hydro,
                            s.cleared_battery,
                            s.net_import_mw,
                            s.demand_mw,
                        )
                    ),
                ]
            )
    r.table(
        "The local fuel mix does not have to cover regional demand",
        f"Mean MW by complete block, {window}. Positive imports supply demand. Liquid and other resources are included in demand but not shown separately. The download includes all fuels, other hours and 2022.",
        ["Region", "Block", "Coal", "Wind + solar", "Gas", "Hydro", "Battery", "Net imports", "Demand"],
        rows,
        "ch04_blocks",
    )
    r.p(
        f'The timing changed as well as the mix. In NSW, midday black coal averaged {old.loc["midday", "cleared_black_coal"]:,.0f} MW in 2022 and {mid.cleared_black_coal:,.0f} MW in the recent window. Over the same comparison grid solar moved from {old.loc["midday", "cleared_solar"]:,.0f} to {mid.cleared_solar:,.0f} MW. The changes need not offset: wind, demand, storage and interchange also moved. Tasmania illustrates why a mainland coal-and-solar template cannot simply be applied to every region.',
        "ch04_blocks",
    )
    r.subsection("ch04-margin", "What does a thin local margin actually tell us?")
    r.table(
        f"A worked NSW evening: a positive average can contain a short hour",
        f"{ex.day:%d %B %Y}, {int(ex.hours)} evening hours; mean MW except where stated.",
        ["Local balance item", "MW"],
        [
            [k, f"{v:,.0f}"]
            for k, v in [
                ("Regional demand", ex.demand_mw),
                ("Battery net discharge", ex.battery_net_mw),
                ("Demand after battery", ex.stack_demand_mw),
                ("Assumed supply below strike", ex.below_strike_mw),
                ("Mean margin", ex.margin_300_mw),
                ("Smallest hourly margin", ex.margin_300_min_mw),
            ]
        ],
        "ch04_evening",
    )
    r.p(
        f"The arithmetic on {ex.day:%d %B %Y} is {ex.below_strike_mw:,.0f} MW below strike less {ex.stack_demand_mw:,.0f} MW of demand after battery output, leaving roughly {ex.margin_300_mw:,.0f} MW. In the tightest hour the same balance was {ex.margin_300_min_mw:,.0f} MW. NSW actually cleared above the strike in {pct(ex.share_above_300)} of that evening’s intervals. It would be wrong to read the average buffer as insurance for every dispatch interval.",
        "ch04_evening",
    )
    fig = Figure(figsize=(9, 4))
    ax = fig.subplots()
    x = np.arange(len(bins))
    for offset, period, color in [(-0.19, "2022", "#be8248"), (0.19, "Other years", "#32778a")]:
        v = nsw.loc[period].reindex(bins)
        ax.bar(x + offset, 100 * v.frequency, 0.38, label=period, color=color)
    ax.set_xticks(x, bins)
    ax.set(xlabel="Mean evening margin below strike (MW)", ylabel="Intervals above strike (%)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncol=2, frameon=False)
    fig.tight_layout()
    r.figure(
        fig,
        "Thin margins coincided with scarcity, but the frequency depended on the year",
        f"NSW evening, {WINDOW}. Five-minute prices strictly above {strike}; grouped by the evening mean local margin.",
        "ch04_margin",
    )
    r.p(
        f"A negative buffer was neither necessary nor sufficient for a cap payout. Outside 2022 the negative bin contained {int(thin.evenings):,} evenings, including {int(thin.intervals-thin.above):,} five-minute intervals at or below strike. Even the highest bin recorded {int(thick.above):,} above-strike intervals. The gap between years at a common margin can reflect changes in offers, imports or the timing of tight hours; this comparison does not separate them.",
        "ch04_margin",
    )
    r.table(
        "How much history sits behind each margin comparison?",
        f"NSW, {WINDOW}. Numerator counts five-minute prices above the strike; denominator counts observed evening intervals. Each evening falls in one bin.",
        ["Mean margin (MW)", "2022 evenings", "2022 above / total", "Other evenings", "Other above / total"],
        [
            [
                band,
                int(a.evenings),
                f"{int(a.above):,} / {int(a.intervals):,}",
                int(b.evenings),
                f"{int(b.above):,} / {int(b.intervals):,}",
            ]
            for band in bins
            for a, b in [(nsw.loc[("2022", band)], nsw.loc[("Other years", band)])]
        ],
        "ch04_margin",
    )
    r.p(
        "Several above-strike prices can belong to the same evening. The interval denominator is appropriate for measuring time spent above the strike; it does not give that many independent scarcity events. Retaining the evening count prevents a short run of stressed days from being mistaken for a well-populated operating state.",
        "ch04_margin",
    )
    r.subsection("ch04-valuation", "Reading the stack for swaps, caps and SRA units")
    r.callout(
        "TAKEAWAY",
        "Compare both ends of the transfer",
        "A thin NSW evening margin is a reason to examine the destination price tail on comparable days. A swap spread needs the origin price as well; a cap-cap spread pays only the difference between the two excesses. An SRA unit additionally needs directional settlement cash, so a thin destination alongside a constrained import path can be a poor substitute for a fixed-MW spread.",
        "ch04_margin",
        "bands",
        "sra",
    )
    r.p(
        "The reconstructed load is not a demand forecast, dispatch availability is not a firm energy budget, and the assumed below-strike supply is not the bid stack that NEMDE cleared. The comparison conditions on realised batteries, availability and load. It neither identifies a particular outage as the cause of scarcity nor measures the price effect of removing a battery.",
        "demand",
        "spec",
        "ch04_margin",
    )
    r.finding(
        f"Outside 2022, NSW evening prices exceeded {strike} in {pct(thin.frequency)} of intervals on the {int(thin.evenings)} negative-margin evenings, against {pct(thick.frequency,2)} on the {int(thick.evenings)} evenings with at least 3,000 MW of assumed local margin.",
        "ch04_margin",
    )
