"""Frequency, price severity and volume at the same instant; concentration and timing."""

import calendar
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from nemic.attribution.common import DIRECTIONS
from nemic.attribution.report import MAIN, aud, interval_panel, pct

SOURCES = [
    (
        "tails",
        "Concentration of interval cash within each direction and period",
        "evidence/report_interval_concentration.csv",
    ),
    ("clock", "Monthly and hourly cash, hours and separation counts", "evidence/report_cash_clock.csv"),
    ("change", "Sequential quarter-to-quarter cash bridge by band", "evidence/report_cash_change.csv"),
]


def distributions(m):
    tails, clocks = [], []
    for d, (_, _, o, k) in DIRECTIONS.items():
        cash = m[d + "_pos"]
        spread = m[k] - m[o]
        cap = m[[k, o]].max(axis=1) > 300
        sep = (spread > 1) & (m[d + "_flow"] > 0)
        for period, x in [
            ("All", cash),
            ("2022", cash[m.day.dt.year == 2022]),
            ("Outside 2022", cash[m.day.dt.year != 2022]),
        ]:
            s = np.sort(x.to_numpy())[::-1].cumsum()
            for fraction in (0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1):
                n = int(np.ceil(fraction * len(s)))
                tails.append((d, period, fraction, n, len(s), s[n - 1] / s[-1]))
        x = pd.DataFrame(
            dict(month=m.day.dt.month, hour=m.hour, cash=cash, cap_sep=cap & sep, energy_sep=~cap & sep)
        )
        clocks.append(
            x.groupby(["month", "hour"])
            .agg(
                cash=("cash", "sum"),
                cap_hits=("cap_sep", "sum"),
                energy_hits=("energy_sep", "sum"),
                intervals=("cash", "size"),
            )
            .reset_index()
            .assign(direction=d)
        )
    return pd.DataFrame(
        tails, columns=["direction", "period", "fraction", "selected", "intervals", "cash_share"]
    ), pd.concat(clocks, ignore_index=True)


def cash_change(bands):
    rows = []
    for (d, band), g in bands[bands.band.isin(["cap", "energy"]) & bands.substate.eq("all")].groupby(
        ["direction", "band"]
    ):
        # C = H × frequency × severity × volume + residual. Hold later factors at their previous values.
        prev = None
        for v in g.sort_values("quarter").itertuples():
            factors = np.array([v.quarter_intervals / 12, v.frequency, v.severity, v.volume])
            factors = np.nan_to_num(factors, nan=0.0)
            proxy = factors.prod()
            residual = v.cash_aud - proxy
            if prev is not None:
                old, rest, old_cash = prev
                terms = [(factors[i] - old[i]) * factors[:i].prod() * old[i + 1 :].prod() for i in range(4)]
                rows.append((d, band, v.quarter, *terms, residual - rest, v.cash_aud - old_cash))
            prev = factors, residual, v.cash_aud
    return pd.DataFrame(
        rows,
        columns=[
            "direction",
            "band",
            "quarter",
            "duration",
            "frequency",
            "severity",
            "volume",
            "pairing_and_settlement",
            "change",
        ],
    )


def render(r, ev):
    r.section("ch03-anatomy", "Which five minutes paid for the quarter?")
    r.p(
        "There are two clocks in a directional unit. The calendar clock counts every settlement interval. The paying clock counts intervals when a price difference coincides with transfer into the expensive region. A small number of intervals on the second clock can outweigh months on the first. Their dates, direction and flow matter more than the quarter’s average spot price.",
        "bands",
    )
    bd = ev["bd"]
    x = bd[bd.period.eq("all")].set_index("direction")
    non = bd[bd.period.eq("ex_2022")].set_index("direction")
    tails, clock = distributions(interval_panel())
    r.derive(tails, "interval_concentration")
    r.derive(clock, "cash_clock")
    r.table(
        "How often prices separated and what crossed then",
        "Separation: forward net flow and destination premium above A$1/MWh. Frequency uses all intervals; severity and volume are means on qualifying intervals. Positive pool cash includes losses and intervals outside that screen.",
        [
            "Direction",
            "Energy freq.",
            "Energy spread (A$/MWh)",
            "Energy flow (MW)",
            "Cap freq.",
            "Cap spread (A$/MWh)",
            "Cap flow (MW)",
            "Cap share of cash",
        ],
        [
            [
                d,
                pct(v.energy_frequency),
                f"{v.energy_severity:.0f}",
                f"{v.energy_volume:.0f}",
                pct(v.cap_frequency, 2),
                f"{v.cap_severity:.0f}",
                f"{v.cap_volume:.0f}",
                pct(v.cap_cash_share),
            ]
            for d, v in x.loc[list(MAIN)].iterrows()
        ],
        "decomp",
    )
    q = x.loc["QLDNSW"]
    v = x.loc["VICNSW"]
    r.p(
        f'On QLDNSW, forward cap-band separation occupied {pct(q.cap_frequency,2)} of the calendar. Conditional on separation, the destination premium averaged {aud(q.cap_severity)} per MWh and {q.cap_volume:,.0f} MW crossed into NSW. Cap-band intervals as a whole earned {pct(q.cap_cash_share)} of the pool. On VICNSW their share was {pct(v.cap_cash_share)}, falling to {pct(non.loc["VICNSW","cap_cash_share"])} outside 2022. An analyst who substitutes one NSW scarcity frequency for both units loses the volume and origin-price conditions.',
        "decomp",
    )
    cq = ev["capq"]
    fig = Figure(figsize=(9, 5.7), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    for ax, route in zip(axes, ["QLDNSW", "VICNSW"]):
        h = cq[cq.direction == route].sort_values("quarter")
        i = np.arange(len(h))
        ax.bar(i, h.energy_unit_aud / 1000, label="Energy band", color="#5696b9")
        ax.bar(i, h.cap_unit_aud / 1000, bottom=h.energy_unit_aud / 1000, label="Cap band", color="#b5443b")
        ax.set_ylabel(route + " (A$000/unit)")
    axes[0].legend(ncol=2)
    axes[-1].set_xticks(i[::2], h.quarter.iloc[::2], rotation=30)
    r.figure(
        fig,
        "Which band paid each NSW import unit in each delivery quarter?",
        "Stacked gross cash per unit, with the applicable quarter’s unit share. The two panels use different vertical scales.",
        "capq",
        "bands",
    )
    r.subsection("ch03-concentration", "How many independent observations support a high payout?")
    z = tails[tails.period == "All"]
    fig = Figure(figsize=(8, 3.8), layout="constrained")
    ax = fig.subplots()
    for d in MAIN:
        h = z[(z.direction == d) & (z.fraction <= 0.1)]
        ax.plot(100 * h.fraction, 100 * h.cash_share, label=d)
    ax.set(xlabel="Highest-paying intervals (% of all intervals)", ylabel="Cumulative share of pool cash (%)")
    ax.legend(ncol=3, fontsize=8)
    r.figure(
        fig,
        "The most valuable tenth of the clock is not an average tenth",
        "Ranked independently by positive directional cash, with zero-cash intervals retained in the denominator.",
        "tails",
    )
    t = tails.set_index(["direction", "period", "fraction"]).cash_share
    r.table(
        "Concentration with and without the crisis year",
        "Share of each period’s pool earned by its highest-paying intervals. A separate ranking is made within each period.",
        ["Direction", "Top 0.1%", "Top 1%", "Top 5%", "Top 1%, 2022", "Top 1%, outside 2022"],
        [
            [
                d,
                *[pct(t[d, "All", f]) for f in (0.001, 0.01, 0.05)],
                pct(t[d, "2022", 0.01]),
                pct(t[d, "Outside 2022", 0.01]),
            ]
            for d in MAIN
        ],
        "tails",
    )
    r.p(
        f'One interval in a hundred accounted for {pct(t["QLDNSW","All",.01])} of Queensland-to-NSW cash, against {pct(t["VICNSW","All",.01])} from Victoria. Five-minute rows in the same heatwave, unit trip or network outage do not represent independent experiments. Resampling those intervals separately would let the same event count as many unrelated observations. For a forward judgement, inspect whole event days and test the range after removing an influential quarter.',
        "tails",
    )
    r.subsection("ch03-clock", "When the price and the transfer overlap")
    fig = Figure(figsize=(9, 6.5), layout="constrained")
    axes = fig.subplots(3, 1)
    routes = ("QLDNSW", "VICNSW", "VICSA")
    for ax, d in zip(axes, routes):
        h = clock[clock.direction == d].copy()
        h["rate"] = h.cash / h.intervals * 12 / 1000
        grid = h.pivot(index="month", columns="hour", values="rate")
        im = ax.imshow(grid, aspect="auto", origin="lower", cmap="Blues", interpolation="nearest")
        fig.colorbar(im, ax=ax, label="A$000/hour")
        ax.set_yticks([0, 3, 6, 9], ["Jan", "Apr", "Jul", "Oct"])
        ax.set_xticks(range(0, 24, 3))
        ax.set_ylabel(d)
    axes[-1].set_xlabel("Interval-start hour, NEM time")
    r.figure(
        fig,
        "The paying hours differ by border even within the same month",
        "Mean positive pool cash per observed hour, not cumulative monthly cash. Each panel has its own scale.",
        "clock",
    )
    for d in routes:
        h = clock[clock.direction == d]
        hit = h.loc[(h.cash / h.intervals).idxmax()]
        r.p(
            f"{d} had its highest historical cash rate in the {int(hit.hour):02d}:00 hour in {calendar.month_name[int(hit.month)]}: {aud(hit.cash*12/hit.intervals)} per observed hour. That cell includes all matching intervals, not just positive ones. It locates the exposure; it does not make the same month and hour a reliable prediction.",
            "clock",
        )
    fig = Figure(figsize=(9, 4.8), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    for d in routes:
        h = clock[clock.direction == d].groupby("hour").sum(numeric_only=True)
        for ax, col in zip(axes, ["energy_hits", "cap_hits"]):
            ax.plot(h.index, 100 * h[col] / h.intervals, label=d)
    axes[0].set_ylabel("Energy separation (%)")
    axes[1].set_ylabel("Cap separation (%)")
    axes[1].set_xlabel("Interval-start hour")
    axes[0].legend(ncol=3)
    r.figure(
        fig,
        "Frequency measures the clock, not the dollars",
        "Qualifying intervals divided by all intervals at that hour. Neither series is conditional on already being in its price band.",
        "clock",
    )
    r.p(
        "A high-frequency hour can earn little if its spreads stay narrow. Conversely a rare dispatch interval can dominate the cash heatmap without moving hourly frequency much. This distinction matters when shifting the generation mix: adding low-priced midday supply can increase ordinary separation without creating any cap payout.",
        "clock",
        "decomp",
    )
    r.subsection("ch03-changes", "What changed between two adjacent quarters?")
    a = r.derive(cash_change(ev["residue_bands_quarterly"]), "cash_change")
    fig = Figure(figsize=(9, 5.2), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    for ax, d in zip(axes, routes[:2]):
        h = a[(a.direction == d) & (a.band == "cap")]
        i = np.arange(len(h))
        ax.plot(i, h.change / 1e6, label="Total change", color="#202b36")
        ax.plot(i, h.frequency / 1e6, label="Frequency")
        ax.plot(i, h.severity / 1e6, label="Severity")
        ax.set_ylabel(d + " (A$m)")
    axes[0].legend(ncol=3)
    axes[-1].set_xticks(i[::3], h.quarter.iloc[::3])
    axes[-1].set_xlabel("Delivery quarter relative to preceding quarter")
    r.figure(
        fig,
        "A change in extreme spreads need not be a change in their frequency",
        "Cap-band positive pool; full duration, frequency, severity, volume and joint settlement bridge in the download.",
        "change",
    )
    h = a[(a.direction == "QLDNSW") & (a.band == "cap")]
    row = h.loc[h.change.abs().idxmax()]
    r.p(
        f"The largest adjacent cap-band move for QLDNSW was {aud(row.change/1e6,1)} million in {row.quarter}. Starting at the previous quarter and replacing calendar hours, then separation frequency, then mean spread, then mean qualifying flow gives contributions of {aud(row.duration/1e6,1)}, {aud(row.frequency/1e6,1)}, {aud(row.severity/1e6,1)} and {aud(row.volume/1e6,1)} million respectively. The remaining {aud(row.pairing_and_settlement/1e6,1)} million reconciles the product of separate conditional means to settled cash. It includes within-band price–volume covariance and settlement adjustments. The bridge adds up, but a different replacement order allocates interactions differently; these are accounting contributions, not independent causes.",
        "change",
    )
    r.finding(
        f'The highest-paying 1% of five-minute intervals earned {pct(t["QLDNSW","All",.01])} of Queensland-to-NSW positive residue and {pct(t["VICNSW","All",.01])} of Victoria-to-NSW residue. Excluding 2022 the shares were {pct(t["QLDNSW","Outside 2022",.01])} and {pct(t["VICNSW","Outside 2022",.01])}.',
        "tails",
    )
