"""Historical class incidence, cash distributions and paired observations into NSW."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import CAP_STRIKE
from nemic.attribution.report import BAND_COLOURS, WINDOW, aud, pct, spread

ROUTES = ("QLDNSW", "VICNSW")
COLOURS = ("#268a87", "#8370b4")
SOURCES = [
    (f"ch08_{key}", title, f"evidence/report_ch08_{key}.csv")
    for key, title in (
        ("classes", "April to June evening class frequencies, conditional cash, quantiles and contributions"),
        ("years", "NSW import unit cash by band on April to June evenings, by year"),
        ("days", "Paired results on representative evenings for the leading classes"),
    )
]


def _label(cls):
    return cls.replace(">", " → ")


def _legend(ax):
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=4, frameon=False, fontsize=9)


def render(r, ev):
    sv = ev["state_values"]
    classes = sv[(sv.direction.isin(ROUTES)) & (sv.block == "evening") & (sv.season == "Q2 autumn")].copy()
    for band in ("energy", "cap", "cash"):
        classes[f"{band}_contribution"] = classes.frequency * classes[f"{band}_per_unit_aud_mean"]
    r.derive(classes, "ch08_classes")
    full = classes[classes.period == "all"].sort_values("cash_contribution", ascending=False)
    leaders = full.groupby("direction", sort=False).head(1).set_index("direction").loc[list(ROUTES)]
    top = (
        full.groupby("direction", sort=False)
        .head(3)
        .sort_values(["direction", "cash_contribution"], ascending=[True, False])
    )
    q, v = leaders.itertuples()
    tail = full[(full.direction == "QLDNSW") & (full.joint_class == "hydro>gas")].iloc[0]
    dest = ev["dv"]
    scarce = dest[(dest.block == "evening") & (dest.dest_marginal_tech == "cap")].set_index(
        ["period", "direction"]
    )
    nq, nv = (scarce.loc[("all", d)] for d in ROUTES)
    pb = ev["pb"]
    observations = pb[
        (pb.direction.isin(ROUTES)) & (pb.block == "evening") & (pb.day.dt.quarter == 2)
    ].assign(
        energy_unit=lambda x: x.energy_cash_aud * x.unit_proportion,
        cap_unit=lambda x: x.cap_cash_aud * x.unit_proportion,
    )
    years = r.derive(
        observations.groupby(["direction", "year"], as_index=False).agg(
            evenings=("day", "size"), energy_unit=("energy_unit", "sum"), cap_unit=("cap_unit", "sum")
        ),
        "ch08_years",
    )
    annual_q = years[years.direction == ROUTES[0]].set_index("year")
    peak = annual_q.nlargest(2, "cap_unit").sort_index()

    r.section("ch08-states", "What a regional state contributes to an SRA unit")
    r.bullets(
        [
            f"NSW reached the assumed scarcity tier on {pct(nq.share_of_block_days)} of evenings. Those evenings earned {pct(nq.share_of_direction_cash)} of all Queensland-to-NSW unit cash, against {pct(nv.share_of_direction_cash)} from Victoria into the same market.",
            f"On April to June evenings the largest Queensland contribution was gas at origin and scarcity in NSW: {q.days:,} evenings at {aud(q.cash_per_unit_aud_mean)} per unit, or {aud(q.cash_contribution)} averaged over every evening, including other states.",
            f"Queensland hydro against NSW gas earned {aud(tail.cash_per_unit_aud_mean)} per unit on average but only {aud(tail.cash_per_unit_aud_p50)} at the median. The mean describes accumulated cash, not a typical comparable evening.",
        ],
        "desttech",
        "ch08_classes",
    )
    r.p(
        "A destination with little spare capacity can pay a high price without generating much residue on a particular import path. The origin may also be short, or power may be leaving rather than entering the destination when the price separates. To keep those possibilities visible, each evening gets two labels: the assumed marginal technology at the origin and the assumed marginal technology at the destination. Cash is then measured independently from settlement, not imputed from the difference between two assumed fuel costs.",
        "states",
        "bands",
        "sra",
    )
    r.callout(
        "MECHANISM",
        "Count occurrences before valuing the class",
        f"For Queensland gas against NSW scarcity, {q.days:,} of {round(q.days / q.frequency):,} April to June evenings fell in the class. Multiplying {pct(q.frequency)} by its conditional mean of {aud(q.cash_per_unit_aud_mean)} gives {aud(q.cash_contribution)} per unit per calendar evening. Add that product across classes to recover the historical evening mean. The other classes are not zero-value days; they enter through their own products.",
        "ch08_classes",
    )
    r.subsection("ch08-same-sink", "The same NSW state did not pay the two import routes equally")
    dx = dest[(dest.period == "all") & dest.direction.isin(ROUTES) & (dest.block == "evening")]
    groups = ["black coal", "hydro", "gas", "cap"]
    fig = Figure(figsize=(9, 4.2))
    ax = fig.subplots()
    pos = np.arange(len(groups))
    for i, (d, colour) in enumerate(zip(ROUTES, COLOURS)):
        g = dx[dx.direction == d].set_index("dest_marginal_tech").loc[groups]
        ax.bar(
            pos + (i - 0.5) * 0.36, g.energy_unit_mean_aud + g.cap_unit_mean_aud, 0.36, color=colour, label=d
        )
    ax.set_xticks(pos, ["Black coal", "Hydro", "Gas", "Scarcity"])
    ax.set_xlabel("Assumed NSW evening margin")
    ax.set_ylabel("Conditional mean (A$/unit/evening)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Two import units face the same NSW evening",
        f"A$ per unit per evening, all seasons, {WINDOW}. Each pair uses identical dates; this is not pool cash.",
        "desttech",
    )
    r.p(
        f"On the identical {int(nq.day_blocks):,} scarcity evenings, the cap band contributed {aud(nq.cap_unit_mean_aud)} per Queensland unit and {aud(nv.cap_unit_mean_aud)} per Victorian unit. Excluding the crisis year, total conditional cash was {aud(scarce.loc[('ex_2022', ROUTES[0]), 'energy_unit_mean_aud'] + scarce.loc[('ex_2022', ROUTES[0]), 'cap_unit_mean_aud'])} and {aud(scarce.loc[('ex_2022', ROUTES[1]), 'energy_unit_mean_aud'] + scarce.loc[('ex_2022', ROUTES[1]), 'cap_unit_mean_aud'])}, respectively. The units have different proportions, origin prices and transfers. Neither the common demand centre nor the scarcity label fixes the difference between them.",
        "desttech",
        "bands",
    )

    r.subsection("ch08-class-mix", "Which pairs accounted for the evening mean?")
    labels = [f"{a}\n{_label(b)}" for a, b in zip(top.direction, top.joint_class)]
    ix = np.arange(len(top))
    fig = Figure(figsize=(10, 4.6))
    ax = fig.subplots()
    ax.bar(ix, top.energy_contribution, color=BAND_COLOURS["energy"], label="Energy band")
    ax.bar(
        ix, top.cap_contribution, bottom=top.energy_contribution, color=BAND_COLOURS["cap"], label="Cap band"
    )
    ax.set_xticks(ix, labels, fontsize=8)
    ax.set_xlabel("Route and assumed origin → NSW margin")
    ax.set_ylabel("Contribution (A$/unit/calendar evening)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Frequency changes the rank of the joint states",
        "April to June evenings. Three largest contributions per route; omitted classes remain in the denominator. All classes and both sample windows are downloadable.",
        "ch08_classes",
    )
    r.p(
        f"The leading Victorian pair, {_label(v.joint_class)}, contributed {aud(v.cash_contribution)} per calendar evening, of which {aud(v.energy_contribution)} came from the energy band. Queensland hydro against NSW gas paid more per occurrence than the Queensland leader, but occurred on only {pct(tail.frequency)} of evenings. Its contribution was therefore {aud(tail.cash_contribution)}, below the {aud(q.cash_contribution)} from Queensland gas against NSW scarcity. Ranking by the largest payment alone gives a different answer to the question of what supported the unit.",
        "ch08_classes",
    )

    fig = Figure(figsize=(10, 4.6))
    ax = fig.subplots()
    for quantile, marker, colour, name in (
        ("p10", "v", "#5696b9", "P10"),
        ("p50", "o", "#268a87", "Median"),
        ("p90", "^", "#8370b4", "P90"),
        ("mean", "D", "#b5443b", "Mean"),
    ):
        ax.scatter(ix, top[f"cash_per_unit_aud_{quantile}"], marker=marker, color=colour, label=name, s=40)
    ax.set_xticks(ix, labels, fontsize=8)
    ax.set_xlabel("Route and assumed origin → NSW margin")
    ax.set_ylabel("Conditional evening cash (A$/unit)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "A class mean can lie beyond its ninetieth percentile",
        "A$ per unit on observed class evenings, April to June. Percentiles describe the outcomes, not confidence intervals for the mean.",
        "ch08_classes",
    )
    r.p(
        f"For the {int(tail.days)} hydro-against-gas evenings from Queensland, the tenth to ninetieth percentile ran from {aud(tail.cash_per_unit_aud_p10)} to {aud(tail.cash_per_unit_aud_p90)}. A few larger observations are enough to put the arithmetic mean above the upper end of that range. The median describes an ordinary occurrence better, but replacing the mean with it in the attribution would discard real settlement receipts. Small classes can have a precise historical sum and still offer very little evidence about the next occurrence.",
        "ch08_classes",
    )

    fig = Figure(figsize=(9, 4.2))
    ax = fig.subplots()
    for route, colour in zip(ROUTES, COLOURS):
        y = years[years.direction == route]
        ax.plot(y.year, y.cap_unit / 1000, marker="o", color=colour, label=route)
    ax.set_xticks(annual_q.index)
    ax.set_xlabel("Calendar year, April to June only")
    ax.set_ylabel("Evening cap-band cash (A$ thousand/unit)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Similar calendar quarters contained very different scarcity evenings",
        "Sum of actual cap-band unit receipts on April to June evenings only. The rest of each quarter's receipts are excluded.",
        "ch08_years",
    )
    r.p(
        f"The Queensland evening cap band was not primarily a crisis-year result. {peak.index[0]} and {peak.index[1]} supplied {pct(peak.cap_unit.sum() / annual_q.cap_unit.sum())} of its April to June total, compared with {aud(annual_q.loc[2022, 'cap_unit'])} in 2022 and {aud(annual_q.iloc[-1].cap_unit)} in {annual_q.index[-1]}. For VICNSW the 2022 April to June evenings alone paid {aud(years.loc[(years.direction == 'VICNSW') & (years.year == 2022), 'cap_unit'].iloc[0])} in that band. Excluding 2022 is a useful check, but it does not remove concentration in other years.",
        "ch08_years",
    )

    r.subsection("ch08-comparables", "A representative day represents the physical class, not the payout")
    extracts = []
    for route, leader in leaders.iterrows():
        paired = observations[observations.day.eq(leader.representative_day)].copy()
        paired["selected_for"] = route
        extracts.append(paired)
    days = r.derive(pd.concat(extracts, ignore_index=True), "ch08_days")
    r.table(
        "Follow both import paths on the class-centre dates",
        "Representative evening of the largest frequency-weighted class on each route. Flow is the block mean, positive into NSW. Cash is the sum of interval receipts for one unit.",
        [
            "Selected for",
            "Evening",
            "Route",
            "Origin → NSW",
            "Flow MW",
            "Swap A$/MWh",
            "Cap-cap A$/MWh",
            "Cash A$/unit",
        ],
        [
            [
                a.selected_for,
                a.day.strftime("%d %b %Y"),
                a.direction,
                _label(a.joint_class),
                f"{a.mean_flow:,.0f}",
                spread(a.swap_spread),
                spread(a.capcap_spread),
                aud(a.cash_per_unit_aud, 2),
            ]
            for a in days.itertuples()
        ],
        "ch08_days",
        "states",
    )
    dq = days[(days.selected_for == ROUTES[0]) & (days.direction == ROUTES[0])].iloc[0]
    ds = days[(days.selected_for == ROUTES[1]) & (days.direction == ROUTES[1])].iloc[0]
    r.p(
        f"On {dq.day:%d %B %Y}, the evening closest to the Queensland class centre earned {aud(dq.cash_per_unit_aud, 2)}, against the class mean of {aud(q.cash_per_unit_aud_mean)}. The corresponding Victorian example on {ds.day:%d %B %Y} earned {aud(ds.cash_per_unit_aud, 2)}, against {aud(v.cash_per_unit_aud_mean)}. The selection minimises distance to the class centre on standardised regional spare margins, gas costs and demand. It uses neither payout nor trade direction, so a large gap between the selected day and the cash average is informative, not a failed match.",
        "ch08_days",
        "ch08_classes",
    )
    r.subsection("ch08-instruments", "Reading the state across an SRA unit, a swap and a cap-cap spread")
    r.p(
        f"The swap spread is the difference between regional prices averaged over the same hours, whether or not the border carries power. The cap-cap spread isolates destination excess above {aud(CAP_STRIKE)}/MWh less origin excess above that strike. On the representative Queensland evening the swap spread was {aud(dq.swap_spread, 2)}/MWh; removing the {aud(dq.capcap_spread, 2)}/MWh cap-cap component leaves {aud(dq.clipped_spread, 2)}/MWh. That arithmetic is exact for the price spread. It is not a subtraction of two per-unit SRA cash amounts.",
        "ch08_days",
        "bands",
    )
    r.callout(
        "TAKEAWAY",
        "Use the historical class for three different questions",
        "For an SRA unit, retain incidence, conditional cash and the distribution on each path. For a swap spread, retain signed prices in every interval, including reverse spreads. For a unit hedged by selling the cap-cap spread, the hedge pays the destination excess and receives the origin excess: a destination spike with little import flow can cost more on the hedge than the unit earns.",
        "states",
        "bands",
        "sra",
    )
    r.p(
        "These are classifications of realised days, not measurements of the actual marginal offer or probabilities assigned before delivery. Block averaging can hide a flow reversal in the precise interval that set the payout. Neither a representative day nor the spread of historical outcomes establishes an auction valuation, a hedge ratio or a future frequency.",
        "states",
        "ch08_days",
    )
    r.finding(
        f"The same {int(nq.day_blocks):,} NSW scarcity-tier evenings accounted for {pct(nq.share_of_direction_cash)} of all QLDNSW unit cash but {pct(nv.share_of_direction_cash)} of VICNSW cash. On these evenings the cap band paid {aud(nq.cap_unit_mean_aud)} versus {aud(nv.cap_unit_mean_aud)} per unit on average.",
        "desttech",
    )
