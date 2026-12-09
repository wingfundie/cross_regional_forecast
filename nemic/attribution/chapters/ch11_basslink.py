"""Distinguish a notional Basslink ledger, settled cash and fixed-dispatch loop allocation."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import CAP_STRIKE, NOTIONAL_BEFORE, ROOT
from nemic.attribution.report import BAND_COLOURS, BASSLINK, WINDOW, aud, interval_panel, pct

V3 = "interregional_valuation_research_v3/evidence/loop_attribution_waterfall.csv"
REGULATED = "congestion_drivers/evidence/quarter_regulated_q3_settlement.csv"
SOURCES = [
    (
        "ch11_hour",
        "Pre-regulation notional Basslink hourly cash, signed flow and regional spread",
        "evidence/report_ch11_hour.csv",
    ),
    (
        "ch11_regulated",
        "First full regulated Basslink quarter, gross settled pool and dated entitlement",
        "../" + REGULATED,
    ),
    (
        "ch11_waterfall",
        "Historical pre-loop baseline and fixed-dispatch allocation changes by quarter and category",
        "../" + V3,
    ),
    (
        "ch11_rules",
        "AEMO, final expedited consultation report on Basslink settlements residue auction arrangements",
        "https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/2026/final-report-expedited-consultation-for-the-nem-basslink-30-april-2026.pdf",
    ),
    (
        "ch11_allocation",
        "AEMC, interregional settlements residue arrangements for transmission loops, final determination",
        "https://www.aemc.gov.au/sites/default/files/2025-09/Final%20determination-%20ERC0386.pdf",
    ),
    (
        "ch11_cutover",
        "AEMO, Project EnergyConnect market integration settlements stakeholder reference paper",
        "https://www.aemo.com.au/-/media/files/initiatives/project-energyconnect/pec-mi-settlements---stakeholder-reference-paper.pdf",
    ),
]
COLOURS = ("#268a87", "#8370b4")
ERA = {
    "pec_oct": "October",
    "pec_nov_150": "Early November",
    "pec_cutover": "Cutover day",
    "pec_testing": "Testing",
}


def _legend(ax):
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=9)


def _hourly(units):
    x = interval_panel()
    h = x.hour
    days = x.day.groupby(h).nunique()
    n = h.value_counts()
    cap = (x.TAS > CAP_STRIKE) | (x.VIC > CAP_STRIKE)
    result = []
    for d in BASSLINK:
        pool = x[f"{d}_pos"]
        cap_cash = pool.where(cap, 0).groupby(h).sum()
        cash = pool.groupby(h).sum()
        result.append(
            pd.DataFrame(
                {
                    "direction": d,
                    "days": days,
                    "intervals": n,
                    "positive_intervals": (pool > 0).groupby(h).sum(),
                    "notional_units": units,
                    "total_unit_hour_aud": cash / (days * units),
                    "cap_unit_hour_aud": cap_cash / (days * units),
                    "energy_unit_hour_aud": (cash - cap_cash) / (days * units),
                    "mean_flow_mw": x[f"{d}_flow"].groupby(h).mean(),
                    "mean_spread_aud_mwh": (x[d[3:]] - x[d[:3]]).groupby(h).mean(),
                }
            )
            .rename_axis("hour")
            .reset_index()
        )
    return pd.concat(result, ignore_index=True)


def render(r, ev):
    bn = ev["bn"].sort_values(["year", "direction"])
    db = ev["db"]
    cut = pd.Timestamp(NOTIONAL_BEFORE["TASVIC"])
    n_units = round(1 / db.loc[db.direction == "TASVIC", "unit_proportion"].iloc[0])
    hours = r.derive(_hourly(n_units), "ch11_hour")
    peak = hours.loc[hours.groupby("direction").total_unit_hour_aud.idxmax()].set_index("direction")
    north, south = (peak.loc[d] for d in BASSLINK)
    cash22 = bn[bn.year == 2022].set_index("direction")
    t22, v22 = (cash22.loc[d] for d in BASSLINK)
    later = pd.read_csv(ROOT / "reports" / REGULATED).set_index("direction").loc[list(BASSLINK)]
    loop = pd.read_csv(ROOT / "reports" / V3)
    categories = ["VICNSW", "NSWVIC", "VICSA", "SAVIC", "NSWSA", "SANSW"]
    pool_cols = [
        "status_quo",
        "neg_netting_delta",
        "passthrough_reallocation_delta",
        "secondary_netting_delta",
        "loop_rule",
    ]
    totals = loop.groupby("direction")[pool_cols].sum().loc[categories] / 1e6
    vn = totals.loc["VICNSW"]
    qn = loop.quarter.nunique()
    w = ev["pec"]
    test = w[w.era == "pec_testing"].set_index("window")
    mid, eve = test.loc["Midday"], test.loc["Evening"]
    stress = ev["stress"]
    scenario = next(s for s in stress["directions"] if s["direction"] == "VICNSW")

    r.section("ch11-basslink", "When the physical interconnector and the settlement right change")
    r.bullets(
        [
            f"Pre-regulation Basslink had two different earning hours. Notional value into Victoria peaked at {int(north.hour):02d}:00 NEM time ({aud(north.total_unit_hour_aud, 2)} per unit-hour); into Tasmania it peaked at {int(south.hour):02d}:00 ({aud(south.total_unit_hour_aud, 2)}). Neither series was payable to an SRA holder.",
            f"In {int(t22.year)}, {pct(t22.cap_cash_share)} of notional Tasmania-to-Victoria cash fell in the cap band, against {pct(v22.cap_cash_share)} in the reverse direction. Positive directional cash need not follow the sign of the average spread.",
            f"Holding the old dispatch fixed, the loop calculation reduced the VICNSW pool from A${vn.status_quo:,.1f}m to A${vn.loop_rule:,.1f}m over {qn} quarters. The largest adjustment, A${abs(vn.passthrough_reallocation_delta):,.1f}m, reallocated pass-through trade; this was not a settled loss.",
        ],
        "ch11_hour",
        "basslink",
        "ch11_waterfall",
    )
    r.p(
        f"A physical transfer, a settlement surplus and a tradable claim are different records. Basslink has metered transfers and regional prices before {cut:%B %Y}, but the two regulated directional SRA categories had no delivery entitlement over those historical quarters. Project EnergyConnect presents a different break: physical commissioning on the NSW to South Australia path and a change in how the southern loop's surplus is allocated. Neither event changes what was actually paid under the rules in force in the earlier sample.",
        "ch11_rules",
        "ch11_cutover",
        "ch11_allocation",
    )
    r.callout(
        "MECHANISM",
        "Reconstruct an interval, then ask whether anyone owned the claim",
        f"For the pre-regulation Basslink calculation, value metered energy at the two regional prices with dated loss shares and marginal losses. Assign positive residue to the direction of actual flow; a negative amount makes no contribution to this positive-only comparison. Divide the accumulated notional pool by {n_units:,} illustrative units. A transfer at a quoted spread is neither that loss-adjusted pool nor evidence that a unit existed for delivery.",
        "bands",
        "spec",
        "ch11_rules",
        "sra",
    )
    r.subsection("ch11-clock", "Basslink reversed the time of day at which value was earned")
    fig = Figure(figsize=(9, 4.3))
    ax = fig.subplots()
    for d, colour in zip(BASSLINK, COLOURS):
        g = hours[hours.direction == d]
        ax.plot(g.hour, g.total_unit_hour_aud, marker="o", markersize=3, color=colour, label=f"{d} notional")
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("NEM hour starting (UTC+10)")
    ax.set_ylabel("Mean notional cash (A$/unit/hour)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "The midday peak into Tasmania and evening peak into Victoria occurred on the same cable",
        f"Notional A$ for one unit in each clock hour averaged over {int(north.days):,} days, including hours with no receipt, {WINDOW}.",
        "ch11_hour",
    )
    r.p(
        f"At the hour of the southbound peak, mean transfer towards Tasmania was {south.mean_flow_mw:,.0f} MW. At the northbound peak, mean transfer towards Victoria was only {north.mean_flow_mw:,.0f} MW, yet that hour earned {aud(north.total_unit_hour_aud, 2)} per notional unit. Mean signed flow nets imports against exports across dates, whereas the northbound ledger retains only positive northbound receipts. A few strongly separated intervals can therefore matter more for cash than many hours of moderate flow.",
        "ch11_hour",
    )

    h = hours[hours.direction == "TASVIC"]
    fig = Figure(figsize=(9, 4.2))
    ax = fig.subplots()
    ax.bar(h.hour, h.energy_unit_hour_aud, label="Energy band", color=BAND_COLOURS["energy"])
    ax.bar(
        h.hour,
        h.cap_unit_hour_aud,
        bottom=h.energy_unit_hour_aud,
        label="Cap band",
        color=BAND_COLOURS["cap"],
    )
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("NEM hour starting (UTC+10)")
    ax.set_ylabel("Northbound notional cash (A$/unit/hour)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "What the northbound notional evening peak was made of",
        f"A$ per notional unit per clock hour, {WINDOW}. Cap band means either endpoint exceeded {aud(CAP_STRIKE)}/MWh in that interval, not an incremental cap payout.",
        "ch11_hour",
        "bands",
    )
    r.p(
        f"At {int(north.hour):02d}:00, intervals above the strike at either endpoint contributed {aud(north.cap_unit_hour_aud, 2)} of the {aud(north.total_unit_hour_aud, 2)} northbound notional mean. The balance was positive residue from intervals in the energy band. This difference matters for hedging: a band records the entire receipt in the interval, whereas a cap contract settles only the excess of its own regional price above the strike. Even perfect knowledge of which hours paid would not make these interchangeable.",
        "ch11_hour",
        "bands",
    )

    x = np.arange(len(bn))
    fig = Figure(figsize=(10, 4.5))
    ax = fig.subplots()
    ax.bar(x, bn.energy_quarter_unit_aud / 1000, label="Energy band", color=BAND_COLOURS["energy"])
    ax.bar(
        x,
        bn.cap_quarter_unit_aud / 1000,
        bottom=bn.energy_quarter_unit_aud / 1000,
        label="Cap band",
        color=BAND_COLOURS["cap"],
    )
    ax.set_xticks(
        x,
        [f"{a.year}\n{'To VIC' if a.direction=='TASVIC' else 'To TAS'}" for a in bn.itertuples()],
        fontsize=8,
    )
    ax.set_xlabel("Year and receiving region")
    ax.set_ylabel("Notional A$ thousand/unit/quarter")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Year and direction change how much notional cash came from scarcity",
        f"Mean per sampled quarter within each year, {WINDOW}; first and last years are partial. These bars do not include regulated settlement.",
        "basslink",
    )
    rest = bn[(bn.direction == "TASVIC") & (bn.year != 2022)]
    ex = (rest.quarters * rest.cap_quarter_unit_aud).sum() / (rest.quarters * rest.quarter_unit_aud).sum()
    r.p(
        f"In {int(t22.year)} the northbound notional unit earned {aud(t22.energy_quarter_unit_aud)} in ordinary-price intervals plus {aud(t22.cap_quarter_unit_aud)} in cap-band intervals per quarter, or {aud(t22.quarter_unit_aud)} in total. The southbound notional unit earned {aud(v22.quarter_unit_aud)}, mostly outside the cap band. Excluding that year, the northbound cap share was {pct(ex)} when weighted by notional receipts rather than by year. It is unsafe to take either the crisis-year mix or the final partial year's average as representative of a complete trading history.",
        "basslink",
    )

    r.subsection("ch11-delivery", "What the first regulated quarter actually paid")
    r.table(
        "A separate delivery quarter supplies settled evidence for Basslink",
        "Gross positive pool divided using each dated entitlement; notional history is excluded, and no auction acquisition costs or fees are deducted.",
        [
            "Quarter",
            "Regulated category",
            "Settled intervals",
            "Gross settled pool",
            "Unit share",
            "Gross settled A$/unit",
        ],
        [
            [
                a.quarter,
                d,
                f"{int(a.observed_intervals):,}",
                aud(a.settled_pool_aud),
                pct(a.unit_proportion, 3),
                aud(a.gross_settled_aud_per_unit, 2),
            ]
            for d, a in later.iterrows()
        ],
        "ch11_regulated",
        "ch11_rules",
    )
    real = later.loc["TASVIC"]
    r.p(
        f"In {real.quarter} the regulated northbound pool was {aud(real.settled_pool_aud, 2)}. Applying the actual unit proportion of {pct(real.unit_proportion, 3)} yields {aud(real.gross_settled_aud_per_unit, 2)} per unit. This is gross settled cash, not a reconstructed price-times-flow proxy or a trading return. The entitlement happens to match the notional scaling in the earlier calculation; it does not turn the earlier values into a history of distributions.",
        "ch11_regulated",
        "ch11_rules",
        "basslink",
    )

    r.subsection("ch11-commission", "EnergyConnect commissioning changed the physical comparison")
    dates = w.drop_duplicates("era").sort_values("first").set_index("era")
    x = np.arange(len(dates))
    fig = Figure(figsize=(9, 4.4))
    ax = fig.subplots()
    for i, (window, colour) in enumerate(zip(("Midday", "Evening"), COLOURS)):
        g = w[w.window == window].set_index("era").loc[dates.index]
        ax.bar(x + (i - 0.5) * 0.36, g.median_flow, 0.36, label=window, color=colour)
    ax.set_xticks(
        x, [f"{ERA[e]}\n{pd.Timestamp(v['first']):%d %b} ({int(v.days)}d)" for e, v in dates.iterrows()]
    )
    ax.set_xlabel("Commissioning sample and elapsed days")
    ax.set_ylabel("Median flow, NSW to SA positive (MW)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Westbound midday and eastbound evening flow during commissioning",
        f"Half-hour medians, {dates['first'].min()} to {dates['last'].max()}. The windows have unequal lengths; the cutover observation is not a typical week.",
        "pec",
        "ch11_cutover",
    )
    r.p(
        f"During {int(mid.days)} testing days from {mid['first']} to {mid['last']}, median transfer was {mid.median_flow:,.0f} MW westbound at midday but {abs(eve.median_flow):,.0f} MW eastbound in the evening. Eastbound flow occurred in {pct(mid.reverse_share)} of midday observations and {pct(eve.reverse_share)} of evening observations. Median SA less NSW price was {aud(mid.median_spread, 2)}/MWh at midday, so the two midday medians cannot simply be multiplied into an observed cashflow. The change in release stage coincides with different weather and dispatch; it is not an isolated capacity experiment.",
        "pec",
        "drivers",
    )
    r.p(
        "Project EnergyConnect introduced a direct path alongside the route through Victoria. AEMO distinguished the October dispatch representation from the November loop settlement start; a later physical testing window is not the rule commencement date. A megawatt entering Victoria from SA and leaving Victoria for NSW is a trade between the net exporter and net importer to the extent that Victoria passes it through. Physical flow past Victoria does not, by itself, identify the SRA category that benefits under loop settlement.",
        "ch11_cutover",
        "ch11_allocation",
        "pec",
    )

    r.subsection("ch11-loop", "Changing the allocation while holding the dispatch record fixed")
    r.p(
        "The loop calculation starts with signed residue on the arms, not with a list of independently payable positive arms. If the loop has no positive net surplus there is nothing to distribute to its unit holders. If it does, net regional exports and imports determine provisional directional allocations, with losses reconciled and negative provisional allocations netted against positive amounts. The adjustment changes who receives the pool without requiring a change to either regional reference price.",
        "ch11_allocation",
        "ch11_cutover",
    )
    fig = Figure(figsize=(9.5, 4.2))
    ax = fig.subplots()
    x = np.arange(len(categories))
    ax.bar(x - 0.19, totals.status_quo, 0.38, color="#5696b9", label="Pre-loop baseline")
    ax.bar(x + 0.19, totals.loop_rule, 0.38, color="#8370b4", label="Fixed-dispatch loop calculation")
    ax.set_xticks(x, categories)
    ax.set_xlabel("Southern loop directional category")
    ax.set_ylabel("Positive directional pool (A$ million)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "The same dispatch record produces a different allocation by direction",
        f"Historical {qn}-quarter comparison, {WINDOW}. Main study period predates loop settlement; direct EnergyConnect transfer is held at zero. The loop bars are calculated, not settled.",
        "ch11_waterfall",
        "ch11_allocation",
        "v3",
    )
    change = loop.loc[loop.direction == "VICNSW", "pct_change"]
    r.p(
        f"On VICNSW the fixed-dispatch change was {pct(vn.loop_rule/vn.status_quo-1)} cumulatively, with individual-quarter changes from {pct(change.min())} to {pct(change.max())}. Negative-arm netting accounted for A${abs(vn.neg_netting_delta):,.1f}m of the reduction, pass-through reallocation for A${abs(vn.passthrough_reallocation_delta):,.1f}m, and secondary netting for A${abs(vn.secondary_netting_delta):,.1f}m. The new SA-to-NSW category received a calculated A${totals.loc['SANSW','loop_rule']:,.1f}m even with no direct physical transfer on EnergyConnect. Net trade can run between those regions via Victoria, which is precisely what a directional arm ledger misses.",
        "ch11_waterfall",
        "ch11_allocation",
    )
    r.p(
        f"Repeating the observed commissioning weeks is a different calculation again. The archived stress case used {stress['eligible_days']} days and {stress['blocks']} overlapping blocks of {stress['block_days']} days; its VICNSW result was {aud(scenario['expected_aud_per_unit'])} per unit with a tenth-to-ninetieth percentile range of {aud(scenario['p10'])} to {aud(scenario['p90'])}. It uses observed commissioning prices and metered dispatch proxies under loop allocation, not a complete settled loop quarter. Repeating a short sample can compress the range; it supplies neither the probability of that commissioning regime nor evidence of its long-run yield.",
        "stress",
        "pec",
    )
    r.subsection("ch11-hedge", "Keep the price hedge separate from the delivery regime")
    r.callout(
        "TAKEAWAY",
        "Match a cash claim to its settlement rules before comparing it with a spread",
        f"For a swap spread, removing destination excess above {aud(CAP_STRIKE)}/MWh less origin excess leaves a clipped regional spread on the same hours. For an SRA unit the positive directional allocation, dated entitlement and transfer all matter. Selling the cap-cap spread pays the destination excess and receives the origin excess; it cannot reverse a reallocation of surplus to another loop category. Keep pre-regulation Basslink notionals, regulated distributions and fixed-dispatch loop comparisons on separate lines.",
        "bands",
        "ch11_regulated",
        "ch11_allocation",
    )
    r.p(
        "The Basslink reconstruction does not identify merchant revenue or a pre-regulation holder return. The loop comparison cannot identify how bids, regional prices, losses or dispatch would have changed with a live parallel path. A settled post-change quarter and the appropriate auction cost are needed before interpreting a computed distribution as an investment return; neither an hourly price shape nor a commissioning stress replaces those records.",
        "ch11_rules",
        "ch11_waterfall",
        "stress",
    )
    r.finding(
        f"At fixed historical dispatch the loop rule reduced the VICNSW allocation by A${vn.status_quo-vn.loop_rule:,.1f}m over {qn} quarters. Pass-through reallocation accounted for A${abs(vn.passthrough_reallocation_delta):,.1f}m; these are counterfactual allocations, not settlement losses.",
        "ch11_waterfall",
        "ch11_allocation",
    )
