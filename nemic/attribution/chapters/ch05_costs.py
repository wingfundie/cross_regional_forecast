"""Translate unlike fuel quotations into one explicitly assumed regional cost stack."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import (
    CAP_STRIKE,
    COAL_COST,
    COAL_MIN_LOAD,
    COAL_STRESS_2022,
    GAS_HEAT_RATE,
    HEDGE_CASES,
)
from nemic.attribution.report import RECENT, WINDOW, aud, pct
from nemic.attribution.stack import CAP_TIER_COST, HYDRO_COAL_ADDER, HYDRO_EVENING_GAS_FACTOR

SOURCES = [
    (f"ch05_{name}", label, f"evidence/report_ch05_{name}.csv")
    for name, label in (
        ("gas_months", "Daily gas-derived offer distributions by hub and month"),
        ("basis", "Matched daily regional hub basis to Victoria"),
        ("coal", "Monthly Newcastle coal in US and Australian dollars"),
        ("floors", "Quarterly certificate and assumed offer floors"),
        ("ladder", "Worked NSW evening: ranked offer tiers, megawatts and cumulative supply"),
    )
]
HUBS = {"STTM_SYD": "Sydney", "STTM_BRI": "Brisbane", "STTM_ADL": "Adelaide", "DWGM": "Victoria"}


def _axes(y):
    fig = Figure(figsize=(9, 4))
    ax = fig.subplots()
    ax.set_ylabel(y)
    return fig, ax


def _calendar(ax, labels, unit):
    step = max(1, len(labels) // 7)
    pos = np.arange(0, len(labels), step)
    ax.set_xticks(pos, [labels[i] for i in pos])
    ax.set_xlabel(unit)


def _legend(ax):
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncol=4)


def render(r, ev):
    daily = ev["gas"].pivot(index="date", columns="series", values="value").sort_index()
    gas = (daily * GAS_HEAT_RATE).rename_axis(columns="hub").stack().rename("cost").reset_index()
    g = gas.groupby([gas.date.str[:7].rename("month"), "hub"]).cost
    months = pd.concat(
        [
            g.count().rename("days"),
            g.mean().rename("mean"),
            g.quantile(0.1).rename("p10"),
            g.median().rename("p50"),
            g.quantile(0.9).rename("p90"),
        ],
        axis=1,
    ).reset_index()
    r.derive(months, "ch05_gas_months")
    diffs = (
        daily.sub(daily.DWGM, axis=0)
        .drop(columns="DWGM")
        .rename_axis(columns="hub")
        .stack()
        .rename("gap")
        .reset_index()
    )
    diffs["period"] = np.where(diffs.date.str[:4].eq("2022"), "2022", "Other years")
    g = diffs.groupby(["period", "hub"]).gap
    basis = pd.concat(
        [
            g.size().rename("days"),
            g.mean().rename("mean_gj"),
            g.quantile(0.1).rename("p10_gj"),
            g.median().rename("median_gj"),
            g.quantile(0.9).rename("p90_gj"),
        ],
        axis=1,
    )
    basis["mean_mwh"] = basis.mean_gj * GAS_HEAT_RATE
    r.derive(basis.reset_index(), "ch05_basis")
    coal = ev["coal"].pivot(index="period", columns="series", values="value").sort_index()
    coal["aud_t"] = coal.COAL_AUS_WB / coal.AUDUSD
    r.derive(coal.reset_index(), "ch05_coal")
    floors = (
        ev["lgc"][["period", "value"]]
        .sort_values("period")
        .rename(columns={"value": "certificate_aud"})
        .copy()
    )
    floors["vre_mwh"] = -floors.certificate_aud
    floors["min_coal_mwh"] = floors.vre_mwh - 1
    r.derive(floors, "ch05_floors")
    day = pd.Period(RECENT[0]).start_time
    b = ev["rb"]
    s = b.loc[b.case.eq("base") & b.region.eq("NSW") & b.day.eq(day) & b.block.eq("evening")].iloc[0]
    h = HEDGE_CASES["base"][1]
    c = s.avail_black_coal + s.avail_brown_coal
    ladder = pd.DataFrame(
        [
            ("Minimum-load coal", c * COAL_MIN_LOAD, s.cost_vre - 1),
            ("Wind and solar", s.avail_wind + s.avail_solar, s.cost_vre),
            ("Other", s.avail_other, 0.0),
            ("Remaining coal", c * (1 - COAL_MIN_LOAD), s.cost_coal),
            ("Covered hydro", s.avail_hydro * h, s.cost_hydro),
            ("Covered gas", s.avail_gas * h, s.cost_gas),
            (
                "Uncovered peakers and liquid",
                (s.avail_gas + s.avail_hydro) * (1 - h) + s.avail_liquid,
                CAP_TIER_COST,
            ),
        ],
        columns=["tier", "mw", "price"],
    )
    ladder = ladder.loc[ladder.mw.gt(0)].sort_values("price", kind="stable").reset_index(drop=True)
    ladder["cumulative_mw"] = ladder.mw.cumsum()
    ladder["stack_demand_mw"] = s.stack_demand_mw
    ladder["day"] = day
    ladder["region"] = s.region
    ladder["block"] = s.block
    ladder["gas_aud_gj"] = daily.loc[day.strftime("%Y-%m-%d"), "STTM_SYD"]
    r.derive(ladder, "ch05_ladder")
    cst = ev["costs"].set_index(["year", "region"])
    s22, s25 = (cst.loc[(k, "NSW")] for k in ("2022", "2025"))
    peak = coal.loc[coal.aud_t.idxmax()]
    high = floors.loc[floors.certificate_aud.idxmax()]
    low = floors.loc[floors.certificate_aud.idxmin()]
    bsy = basis.loc[("Other years", "STTM_SYD")]
    r.section("ch05-costs", "What a fuel price puts into the regional cost stack")
    r.bullets(
        [
            f"At the study heat rate of {GAS_HEAT_RATE:.0f} GJ/MWh, the Sydney gas tier averaged {aud(s22.gas_cost,1)}/MWh in 2022 and {aud(s25.gas_cost,1)}/MWh in 2025.",
            f"Outside 2022 the middle four fifths of the daily Sydney premium to Victoria ran from {aud(bsy.p10_gj,2)} to {aud(bsy.p90_gj,2)}/GJ. The corresponding mean gas-tier difference was {aud(bsy.mean_mwh,2)}/MWh.",
            f'The renewable offer proxy ranged from {aud(high.vre_mwh,2)} to {aud(low.vre_mwh,2)}/MWh. The NSW coal reference stayed at {aud(COAL_COST["NSW"])}/MWh in the base case.',
        ],
        "costs",
        "ch05_basis",
        "ch05_floors",
    )
    r.p(
        "A daily gas purchase, an export tonne of coal and a renewable certificate are not interchangeable quotations. The gas input can be translated directly into a running cost once the heat rate is specified. An export coal quotation still needs a domestic delivered price and a plant conversion rate. A certificate, in contrast, represents revenue attached to eligible renewable generation, so it enters the stylised offer with a negative sign.",
        "gas",
        "coal",
        "lgc",
        "spec",
    )
    r.callout(
        "MECHANISM",
        "Rank prices, accumulate available MW",
        "Put each non-empty tier on the same A$/MWh basis. Sort by the assumed offer and add the available megawatts until the sum covers demand after observed battery output. The price of that last tier is a regional, no-trade reference. Nothing in the calculation requires the actual regional reference price to equal it.",
        "spec",
        "ch05_ladder",
    )
    r.subsection("ch05-gas", "Gas: separate the common price move from the regional basis")
    fig, ax = _axes("Assumed gas tier (A$/MWh)")
    sy = months.loc[months.hub.eq("STTM_SYD")]
    x = np.arange(len(sy))
    ax.fill_between(
        x, sy.p10.to_numpy(), sy.p90.to_numpy(), color="#e7c99e", alpha=0.7, label="Sydney daily P10 to P90"
    )
    for hub, col in [("STTM_SYD", "#a26821"), ("DWGM", "#457a9b")]:
        t = months.loc[months.hub.eq(hub)]
        ax.plot(x, t.p50, color=col, label=f"{HUBS[hub]} median")
    _calendar(ax, sy.month.tolist(), "Delivery month")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Gas costs can move together across regions without giving either a large relative advantage",
        f"Daily A$/GJ × {GAS_HEAT_RATE:.0f} GJ/MWh, by month, {WINDOW}. Ribbon is within-month dispersion, not a forecast interval.",
        "ch05_gas_months",
        "gas",
    )
    r.p(
        f"The Sydney tier on the worked evening starts with {aud(ladder.gas_aud_gj.iat[0],4)}/GJ multiplied by {GAS_HEAT_RATE:.0f} GJ/MWh, or {aud(s.cost_gas,2)}/MWh before rounding. The daily observations are ex-ante hub prices for Sydney, Brisbane and Adelaide and the beginning-of-day Victorian gas price. Tasmania takes the Victorian reference by assumption. These are hub quotations, not evidence of what an individual unit paid for fuel, transport or a start.",
        "ch05_ladder",
        "gas",
        "costs",
    )
    r.table(
        "The regional gas basis is a matched-day difference, not a second outright gas price",
        f"Each hub less Victoria in A$/GJ; final column is the mean translated into A$/MWh. Matched days, {WINDOW}.",
        ["Period", "Hub less Victoria", "Days", "P10", "Median", "P90", "Mean A$/MWh"],
        [
            [
                period,
                HUBS[hub],
                f"{int(v.days):,}",
                f"{v.p10_gj:.2f}",
                f"{v.median_gj:.2f}",
                f"{v.p90_gj:.2f}",
                f"{v.mean_mwh:.2f}",
            ]
            for (period, hub), v in basis.iterrows()
        ],
        "ch05_basis",
        "gas",
    )
    r.p(
        f'If both regional gas tiers are marginal, their relative fuel cost is the daily hub difference times the common heat rate. If coal remains marginal on one side, the relevant comparison is gas against coal instead. In 2025 Sydney averaged {aud(s25.gas_gap_to_dwgm_aud_gj,2)}/GJ above Victoria, while Brisbane averaged {aud(cst.loc[("2025","QLD"),"gas_gap_to_dwgm_aud_gj"],2)}/GJ above. These are inputs to conditional rankings, not measured effects of gas basis on border flow.',
        "ch05_basis",
        "costs",
    )
    r.subsection(
        "ch05-coal", "Coal and certificates: two different reasons not to pass an index straight through"
    )
    fig, ax = _axes("Newcastle coal price per tonne")
    x = np.arange(len(coal))
    ax.plot(x, coal.COAL_AUS_WB, label="US$/t, FOB Newcastle", color="#566574")
    ax.plot(x, coal.aud_t, label="A$/t, converted", color="#ae7b44")
    _calendar(ax, list(coal.index), "Delivery month")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Currency conversion does not turn an export quotation into a domestic power-station cost",
        f"World Bank monthly Newcastle FOB coal; US$/t divided by US$/A$ at the monthly exchange rate, {WINDOW}.",
        "ch05_coal",
        "coal",
    )
    r.p(
        f'The Australian-dollar export high occurred in {pd.Period(peak.name,freq="M").strftime("%B %Y")}: US${peak.COAL_AUS_WB:,.2f}/t divided by {peak.AUDUSD:.4f} US$/A$ gives {aud(peak.aud_t)}/t. Domestic contracts and temporary price directions differ from the export basis. The base coal tier is therefore an assumption of {aud(COAL_COST["NSW"])}, {aud(COAL_COST["QLD"])} and {aud(COAL_COST["VIC"])}/MWh in NSW, Queensland and Victoria. A separate 2022 stress case uses {aud(COAL_STRESS_2022["NSW"])}, {aud(COAL_STRESS_2022["QLD"])} and {aud(COAL_STRESS_2022["VIC"])}/MWh respectively, not the export-price path.',
        "ch05_coal",
        "events",
        "costs",
    )
    fig, ax = _axes("Renewable tier (A$/MWh)")
    x = np.arange(len(floors))
    ax.plot(x, floors.vre_mwh, color="#268a87", marker="o", label="Minus LGC spot")
    _calendar(ax, floors.period.tolist(), "Delivery quarter")
    fig.tight_layout()
    r.figure(
        fig,
        "A lower certificate price moves the assumed renewable offer towards zero",
        f"Negative of quarter-end large-scale generation certificate spot price, {WINDOW}. One A$/certificate is mapped to one A$/MWh in the assumption.",
        "ch05_floors",
        "lgc",
    )
    r.p(
        f"The most negative renewable tier was {aud(high.vre_mwh,2)}/MWh in {high.period}. At the least negative observation, {low.period}, it was {aud(low.vre_mwh,2)}/MWh. The calculation assigns the same quarter-end certificate observation to the whole delivery quarter. It describes a historical incentive for generation, not an intraday bid floor, a vintage available at the start of each day or proof that any observed negative price was certificate-driven.",
        "ch05_floors",
        "lgc",
    )
    r.subsection("ch05-order", "A worked merit order: NSW evening supply in price order")
    rows = [[v.tier, aud(v.price, 2), f"{v.mw:,.0f}", f"{v.cumulative_mw:,.0f}"] for v in ladder.itertuples()]
    r.table(
        "How much local capacity is reached at each offer?",
        f"NSW, {day:%d %B %Y}, evening block mean MW, base hedge case. Non-empty tiers only. The final tier is a ranking convention, not a market price forecast.",
        ["Tier", "A$/MWh", "Available MW", "Cumulative MW"],
        rows,
        "ch05_ladder",
        "costs",
    )
    hit = ladder.loc[ladder.cumulative_mw.ge(s.stack_demand_mw)].iloc[0]
    r.p(
        f"At {s.stack_demand_mw:,.0f} MW of demand after batteries, the block-average ladder reaches {hit.tier.lower()} at {aud(hit.price,2)}/MWh. The first {COAL_MIN_LOAD:.0%} of available coal is placed one dollar below renewables to represent minimum stable running. The remaining coal is priced at fuel cost. Hydro in the evening is priced at {pct(HYDRO_EVENING_GAS_FACTOR,0)} of gas; outside the evening it is the regional coal reference plus {aud(HYDRO_COAL_ADDER)}/MWh, using Victoria as the reference for South Australia and Tasmania.",
        "ch05_ladder",
        "costs",
        "spec",
    )
    r.p(
        f"Only the assumed covered {pct(h,0)} of gas and hydro capacity enters at its reference cost. Uncovered peakers and liquid fuel enter the last tier at {aud(CAP_TIER_COST)}/MWh; a local shortfall is given the same label. That nominal price identifies a state, not the amount of a cap payout. Ranking the block means illustrates the arithmetic, whereas the underlying study ranks each hour separately before summarising it. An expensive hour can therefore affect the mean marginal cost without changing the most common technology.",
        "ch05_ladder",
        "spec",
    )
    r.subsection("ch05-valuation", "What the cost basis contributes to valuation")
    r.callout(
        "TAKEAWAY",
        "Keep the ranking separate from the payoff",
        f"The gas and certificate series put historical days on comparable input bases. For swaps compare the two observed regional prices; for cap-cap spreads compare only the excesses over {aud(CAP_STRIKE)}/MWh. For SRA units compare the actual directional cash as well as the ranking. A fixed NSW coal premium can make a northward flow look natural without identifying its cause or its value.",
        "costs",
        "natural",
        "bands",
        "sra",
    )
    r.p(
        "The rank excludes actual offer bands, start costs, water inventories, battery opportunity values and interconnector constraints. A quoted gas day and a quarter-end certificate are inputs at different frequencies, not a contemporaneous forward curve. No hedge size or fair auction price follows from this ladder alone.",
        "spec",
        "bidplan",
        "ch05_ladder",
    )
    r.finding(
        f"The assumed Sydney gas tier averaged {aud(s22.gas_cost,1)}/MWh in 2022 and {aud(s25.gas_cost,1)}/MWh in 2025. The mean 2025 Sydney premium to the Victorian gas tier was only {aud(s25.gas_gap_to_dwgm_aud_gj*GAS_HEAT_RATE,2)}/MWh at the common heat rate.",
        "costs",
        "gas",
    )
