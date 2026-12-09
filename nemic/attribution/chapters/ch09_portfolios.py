"""Separate observed generation, assumed books and signed constraint sensitivity."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import GENTAILERS, HEDGE_CASES, ROOT
from nemic.attribution.portfolios import LOW_PRICE, MASS_MARKET_FRACTION
from nemic.attribution.report import RECENT, WINDOW, aud, pct

SOURCES = [
    (f"ch09_{key}", label, f"evidence/report_ch09_{key}.csv")
    for key, label in (
        ("cheap", "Cleared output, estimated retail and quarter-level cover distribution in low-price hours"),
        ("terms", "Signed unit sensitivities on the leading northbound Victorian energy-band constraint"),
        ("demand", "Independent demand-third comparison of evening NSW import residue by period"),
    )
]


def _legend(ax):
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=9)


def _mw(v):
    return f"{v:,.0f}"


def _cheap_hours(cover):
    rows = []
    for period, g in (
        ("2022", cover[cover.quarter.str.startswith("2022")]),
        ("Outside 2022", cover[~cover.quarter.str.startswith("2022")]),
    ):
        for (region, portfolio), book in g.groupby(["region", "portfolio"]):
            h = book.low_price_hours
            out, load = (np.average(book[c], weights=h) for c in ("cleared_mw", "retail_load_mw"))
            rows.append(
                dict(
                    period=period,
                    region=region,
                    portfolio=portfolio,
                    quarters=len(book),
                    cheap_hours=h.sum(),
                    cleared_mw=out,
                    retail_mw=load,
                    pooled_cover=out / load if load > 0 else np.nan,
                    p10=book.revealed_cover.quantile(0.1),
                    median=book.revealed_cover.median(),
                    p90=book.revealed_cover.quantile(0.9),
                )
            )
    return pd.DataFrame(rows)


def _signed_terms(ev, equation, month):
    # Snapshot of the published equation, not a reconstructed realised dispatch change.
    terms = pd.read_parquet(
        ROOT / "data/constraint_vni_2y/months" / month / "unit_sensitivities.parquet",
        filters=[("GENCONID", "==", equation)],
    )
    stamp = str(pd.Period(month, freq="M").end_time.date())
    reg = ev["unit_registry"]
    active = (
        reg[(reg.valid_from <= stamp) & (reg.valid_to > stamp)]
        .sort_values("valid_from")
        .drop_duplicates("DUID", keep="last")
    )
    terms = terms.merge(
        active[["DUID", "portfolio", "registered_mw"]], how="left", on="DUID", validate="many_to_one"
    )
    return terms.assign(month=month, signed_nameplate_mw=terms.sensitivity * terms.registered_mw)


def _by_demand(pb):
    x = pb[(pb.direction == "QLDNSW") & (pb.block == "evening")]
    parts = []
    for name, g in (("2022", x[x.year == 2022]), ("Outside 2022", x[x.year != 2022])):
        thirds = g.groupby(g.day.dt.quarter).dest_demand_mw.transform(
            lambda s: pd.qcut(s.rank(method="first"), 3, labels=False)
        )
        parts.append(
            g.groupby(thirds)
            .agg(
                days=("day", "size"),
                demand_mw=("dest_demand_mw", "mean"),
                mean_cap_cash_aud=("cap_cash_aud", "mean"),
            )
            .rename_axis("demand_third")
            .reset_index()
            .assign(period=name)
        )
    return pd.concat(parts, ignore_index=True)


def render(r, ev):
    ps = ev["ps"]
    now = ps[ps.period == "last four quarters"].set_index(["region", "portfolio"])
    a = now.loc["NSW", "AGL"]
    retail_only = now.loc["QLD", "Alinta"]
    cheap = r.derive(_cheap_hours(ev["revealed_cover"]), "ch09_cheap").set_index(
        ["period", "region", "portfolio"]
    )
    pf = ev["portfolio_flow_relation"]
    pf = pf[pf.block == "evening"].set_index(["direction", "position_tercile"])
    short, long = (pf.loc["QLDNSW", t] for t in ("short", "long"))
    sa_s, sa_l = (pf.loc["VICSA", t] for t in ("short", "long"))
    crisis = str(2022)
    latest = f"{RECENT[0]} to {RECENT[-1]}"
    r.section("ch09-portfolios", "Who carries the exposure when an import path earns residue?")
    r.bullets(
        [
            f"NSW AGL had {_mw(a.available_mw)} MW available against {_mw(a.retail_load_mw)} MW of estimated retail. After assumed swaps and caps its residual moved from {_mw(a.net_low_mw)} MW under low cover to {_mw(a.net_full_mw)} MW under full cover; neither endpoint is an observed trading position.",
            f"Outside {crisis}, Victorian AGL generated {cheap.loc[('Outside 2022','VIC','AGL'),'pooled_cover']:.2f} times its estimated retail load during cheap hours. NSW Snowy Hydro's corresponding ratio was {cheap.loc[('Outside 2022','NSW','Snowy Hydro'),'pooled_cover']:.2f}, reflecting net consumption rather than generation in those hours.",
            f"QLDNSW evening cap-band residue averaged {aud(short.mean_cap_cash_aud)} for the shortest third of NSW positions and {aud(long.mean_cap_cash_aud)} for the longest. These are whole-pool amounts; the longest third was still net short at {_mw(long.mean_dest_gentailer_net_mw)} MW.",
        ],
        "possum",
        "ch09_cheap",
        "pflow",
    )
    r.p(
        "A retailer owes its customers electricity at their contracted terms while buying load at the regional spot price. Generation in the same region can offset some of that price exposure, but capacity that could run is not necessarily energy that did run. The dispatch record gives available and cleared megawatts for each unit. It does not identify the customer book, swaps, caps, bilateral power purchases or SRA units belonging to its registered participant.",
        "positions",
        "registry",
        "retail",
    )
    r.callout(
        "MECHANISM",
        "Build the residual in megawatts, not dollars",
        f"Start with available generation, subtract estimated retail, then subtract assumed coal-backed swaps and gas- or hydro-backed caps sold. For AGL in NSW the base case gives approximately {_mw(a.available_mw)} − {_mw(a.retail_load_mw)} − {_mw(a.swaps_base_mw)} − {_mw(a.caps_base_mw)} = {_mw(a.net_base_mw)} MW, before rounding. This is capacity left after assumed obligations, not spot P&L: a sold cap only pays out above its strike.",
        "possum",
        "positions",
    )
    r.subsection("ch09-book", "How much of the position is observed?")
    r.p(
        f"Retail megawatts are estimated from each portfolio's small-customer share times {pct(MASS_MARKET_FRACTION, 0)} of regional demand. Where financial-year shares are unavailable the nearest published year is used; customer counts are not metered customer consumption. A retail-only book remains in the calculation: Alinta in Queensland had {_mw(retail_only.cleared_mw)} MW of mean cleared generation against {_mw(retail_only.retail_load_mw)} MW of estimated demand. Dropping it because no local generator ran would understate the region's short exposure.",
        "retail",
        "possum",
        "positions",
    )
    book = now.loc["NSW"].loc[list(GENTAILERS)]
    idx = np.arange(len(book))
    fig = Figure(figsize=(9, 4.3))
    ax = fig.subplots()
    for i, (name, colour) in enumerate(zip(HEDGE_CASES, ("#5696b9", "#8370b4", "#b5443b"))):
        ax.bar(idx + (i - 1) * 0.25, book[f"net_{name}_mw"], 0.25, label=name.title(), color=colour)
    ax.set_xticks(idx, book.index)
    ax.set_xlabel("Registered NSW portfolio")
    ax.set_ylabel("Residual available position (MW)")
    _legend(ax)
    fig.tight_layout()
    cases = "; ".join(f"{k} {pct(s, 0)} / {pct(c, 0)}" for k, (s, c) in HEDGE_CASES.items())
    r.figure(
        fig,
        "The sign of a regional book can change under alternative hedge assumptions",
        f"Hour-weighted NSW means, {latest}. Assumed swap / cap cover of eligible availability: {cases}. Negative is short.",
        "possum",
        "positions",
    )
    snowy = book.loc["Snowy Hydro"]
    alinta = book.loc["Alinta"]
    r.p(
        f"Raising assumed cover does not change either the plant or the load. For Snowy Hydro in NSW, the residual falls from {_mw(snowy.net_low_mw)} MW in the low case to {_mw(snowy.net_full_mw)} MW in the full case because hydro capacity is assigned to sold caps. Alinta in the same region stays at {_mw(alinta.net_base_mw)} MW: without an eligible local plant there is no assumed hedge to scale. The cases isolate this dependence on hedge assumptions; they are not probabilities, confidence bounds or evidence that a particular contract was sold.",
        "possum",
        "positions",
    )

    r.subsection("ch09-output", "Cleared generation provides an independent physical comparison")
    sample = [
        ("NSW", "AGL"),
        ("NSW", "Snowy Hydro"),
        ("QLD", "Alinta"),
        ("QLD", "Origin"),
        ("VIC", "AGL"),
        ("VIC", "EnergyAustralia"),
    ]
    g = cheap.loc["Outside 2022"].loc[sample]
    x = np.arange(len(g))
    fig = Figure(figsize=(9.5, 4.3))
    ax = fig.subplots()
    ax.bar(x - 0.2, g.cleared_mw, 0.4, label="Cleared net output", color="#268a87")
    ax.bar(x + 0.2, g.retail_mw, 0.4, label="Estimated retail load", color="#ce9a48")
    ax.set_xticks(x, [f"{reg}\n{p}" for reg, p in sample])
    ax.set_xlabel("Portfolio and region")
    ax.set_ylabel("Mean in low-price hours (MW)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Who generated more than their estimated retail load when prices were low?",
        f"Mean MW in matched hours below {aud(LOW_PRICE)}/MWh outside {crisis}, {WINDOW}. Signed cleared dispatch includes charging and pumping. Selected contrasting books; all books are downloadable.",
        "ch09_cheap",
        "cover",
    )
    ag = g.loc["VIC", "AGL"]
    sh = g.loc["NSW", "Snowy Hydro"]
    r.p(
        f"During cheap hours outside {crisis}, AGL's Victorian units cleared {_mw(ag.cleared_mw)} MW against estimated retail of {_mw(ag.retail_mw)} MW. Snowy Hydro in NSW cleared {_mw(sh.cleared_mw)} MW net against {_mw(sh.retail_mw)} MW of estimated retail: pumping adds to the portfolio's physical purchase rather than covering customer load. A low ratio therefore need not indicate a failed hedge. It may describe a storage portfolio buying energy in cheap hours, a retailer with few local plants, or contracts outside this record.",
        "ch09_cheap",
        "cover",
    )
    display = []
    for reg, p in sample:
        old = cheap.loc[crisis, reg, p]
        rest = g.loc[reg, p]
        display.append(
            [
                reg,
                p,
                f"{old.pooled_cover:.2f}",
                f"{rest.pooled_cover:.2f}",
                f"{rest.p10:.2f} to {rest.p90:.2f}",
                f"{int(rest.cheap_hours):,}",
            ]
        )
    r.table(
        "A pooled output ratio and a typical quarter answer different questions",
        f"Cleared output divided by estimated retail load in hours below {aud(LOW_PRICE)}/MWh. Pooled ratios use matched hours; percentile range is across quarterly ratios outside {crisis}.",
        [
            "Region",
            "Portfolio",
            f"{crisis} pooled",
            "Other years pooled",
            "Quarter P10 to P90",
            "Other years, cheap hours",
        ],
        display,
        "ch09_cheap",
    )
    r.p(
        f"Pooling the hours answers how much load the output covered in aggregate; each quarter's contribution depends on how many qualifying hours and megawatts of retail load it contained. Giving each quarter an equal place in the distribution instead puts the middle range for Victorian AGL at {ag.p10:.2f} to {ag.p90:.2f} times its retail estimate. Neither calculation identifies the bought or sold contracts. In particular, the gap between output and retail in cheap hours says little about dispatch during a destination price spike.",
        "ch09_cheap",
    )

    r.subsection("ch09-equations", "Participation in a binding equation has a direction")
    co = ev["constraint_coownership"]
    c = co[(co.level == "constraint") & (co.band == "energy") & (co["rank"] == 1)]
    vn = c[c.direction == "VICNSW"].set_index("portfolio")
    eq = vn.constraint.iloc[0]
    qn = c[c.direction == "QLDNSW"].iloc[0]
    month = str(pd.Period(RECENT[-1], freq="Q").asfreq("M", "end"))
    terms = r.derive(_signed_terms(ev, eq, month), "ch09_terms")
    signed = (
        terms.assign(
            raises=terms.signed_nameplate_mw.clip(lower=0), lowers=terms.signed_nameplate_mw.clip(upper=0)
        )
        .groupby("portfolio")[["raises", "lowers"]]
        .sum()
    )
    r.p(
        f"The northbound Victorian voltage-stability equation ranked first in the energy band: {pct(vn.residue_share.iloc[0])} of the direction's energy-band residue coincided with it setting the limit in the constraint window. AGL accounted for {pct(vn.loc['AGL','share'])} of the equation's absolute generator weight, not that share of the money. The ranking counts directional residue when an equation sets the bound, not shadow rent; if the leader has no generator terms the study retains it and examines the next equation. On QLDNSW the leading frequency equation contained no generator terms but coincided with {pct(qn.residue_share)} of energy-band cash.",
        "coown",
    )
    fig = Figure(figsize=(9, 4.4))
    ax = fig.subplots()
    x = np.arange(len(signed))
    ax.bar(x, signed.raises, label="Raises northbound bound", color="#268a87")
    ax.bar(x, signed.lowers, label="Lowers northbound bound", color="#b5443b")
    ax.set_xticks(x, signed.index, fontsize=9)
    ax.set_xlabel("Portfolio on selected voltage-stability equation")
    ax.set_ylabel("Signed coefficient × registered capacity (MW)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Absolute involvement conceals opposing effects on the same transfer bound",
        f"{month} published northbound Victorian equation, signed sensitivity times registered unit MW, grouped by participant. Scale only: not actual dispatch, simultaneous feasible movements or a change in the reported limit.",
        "ch09_terms",
        "registry",
        "coown",
    )
    m = terms[terms.DUID == "MURRAY"].iloc[0]
    neg = terms.loc[terms.signed_nameplate_mw.idxmin()]
    r.p(
        f"Solving the equation for northbound flow gives a local slope equal to minus the unit coefficient divided by the interconnector coefficient. Holding all other terms fixed, an additional MW from Murray raises this particular bound by {m.sensitivity:.3f} MW, while an additional MW from the largest negatively weighted unit lowers it by {abs(neg.sensitivity):.3f} MW. AGL had both signs: {_mw(signed.loc['AGL','raises'])} MW of positive nameplate-weighted involvement and {_mw(signed.loc['AGL','lowers'])} MW of negative involvement. Another equation can become limiting before either movement is realised; absolute weights alone say nothing about the sign of a dispatch change.",
        "ch09_terms",
        "coown",
    )

    r.subsection("ch09-thirds", "Shorter destination books coincide with, but do not explain, scarcity")
    terciles = ["short", "middle", "long"]
    x = np.arange(len(terciles))
    fig = Figure(figsize=(9, 4.3))
    ax = fig.subplots()
    for i, (route, colour) in enumerate(
        zip(("QLDNSW", "VICNSW", "VICSA"), ("#268a87", "#8370b4", "#ce9a48"))
    ):
        ax.bar(
            x + (i - 1) * 0.25,
            pf.loc[route].loc[terciles].mean_cap_cash_aud / 1000,
            0.25,
            label=route,
            color=colour,
        )
    ax.set_xticks(x, ["Shortest", "Middle", "Longest"])
    ax.set_xlabel("Destination base position, ranked within calendar quarter of year and block")
    ax.set_ylabel("Mean cap-band pool cash (A$ thousand/evening)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Ranking evenings by the destination book also ranks cap-band receipts",
        f"Whole directional pools, not unit cash, {WINDOW}. Within-season ranks are pooled across years. Both NSW import routes share the same NSW rankings.",
        "pflow",
    )
    r.p(
        f"The shortest NSW third averaged {_mw(short.mean_dest_gentailer_net_mw)} MW, compared with {_mw(long.mean_dest_gentailer_net_mw)} MW for the longest. QLDNSW cap-band separation occurred in {pct(short.mean_cap_separation_frequency)} of the intervals in the short group but {pct(long.mean_cap_separation_frequency, 2)} in the long group. A different composition matters in SA: {pct(sa_s.share_2022)} of short evenings came from {crisis}, whereas {pct(sa_l.share_2024_on)} of long evenings came from 2024 onward. Ranking within season controls for the calendar quarter, not for changing plant ownership, availability, demand or year.",
        "pflow",
        "positions",
    )
    demand = r.derive(_by_demand(ev["pb"]), "ch09_demand").set_index(["period", "demand_third"])
    r.table(
        "A rank based only on NSW demand also separates QLDNSW evening receipts",
        "Independent demand thirds within calendar quarter of year, calculated separately in each sample. These are not the same memberships as the position thirds. Total directional cap-band A$ per evening.",
        ["Sample", "Demand third", "Evenings", "Mean demand MW", "Mean cap-band pool A$"],
        [
            [p, ["Lower", "Middle", "Upper"][int(t)], int(g.days), _mw(g.demand_mw), aud(g.mean_cap_cash_aud)]
            for (p, t), g in demand.iterrows()
        ],
        "ch09_demand",
    )
    d = demand.loc["Outside 2022"]
    r.p(
        f"Retail load enters the residual with a minus sign, so a high-demand evening makes an unchanged generation and contract book look shorter. Outside {crisis}, sorting on demand alone puts average QLDNSW cap-band pool cash at {aud(d.loc[2,'mean_cap_cash_aud'])} in the highest third and {aud(d.loc[0,'mean_cap_cash_aud'])} in the lowest. This alternative sort is not an estimate of the effect of the book after controlling for demand. It demonstrates why the position gradient cannot by itself distinguish a commercial decision from common exposure to system conditions.",
        "ch09_demand",
        "positions",
    )
    r.subsection("ch09-hedging", "Match the hedge to the obligation, not to the portfolio name")
    r.callout(
        "TAKEAWAY",
        "Separate regional price risk from transfer risk",
        "A retail short in NSW is exposed to the NSW price. A swap spread buys a regional price difference for contracted megawatts, not the NSW price alone. An import SRA unit pays for a share of positive directional residue and can earn little precisely when imports are constrained. Selling the destination-minus-origin cap-cap leg against the unit pays destination excess and receives origin excess: the retail position and the sold destination cap can both require cash in the same event.",
        "sra",
        "pflow",
        "bands",
    )
    r.p(
        "No disclosed portfolio holdings link these calculated positions to a specific auction, cap trade, swap trade or dispatch decision. The participant registry is not ultimate equity ownership; registered MW need not be available, and available MW need not clear. The constraint overlap identifies an exposure worth examining, not control of the dispatch solution, evidence of strategic behaviour or a realised hedge return.",
        "registry",
        "positions",
        "coown",
    )
    r.finding(
        f"QLDNSW cap-band receipts averaged {aud(short.mean_cap_cash_aud)} per evening in the shortest third of assumed NSW gentailer positions, against {aud(long.mean_cap_cash_aud)} in the longest. Estimated retail rises with demand, so this association is not a measured portfolio effect.",
        "pflow",
        "ch09_demand",
    )
