"""Quarter-ahead research chapters rendered from compact, independently rebuildable tables."""
import numpy as np
import pandas as pd
from matplotlib.figure import Figure


COLORS = ["#164c71", "#aa612a", "#438075", "#9c91ab"]
DIRECTIONS = ["QLDNSW", "VICNSW", "NSWQLD", "NSWVIC", "VICSA", "SAVIC"]
NAMES = ["QLD→NSW", "VIC→NSW", "NSW→QLD", "NSW→VIC", "VIC→SA", "SA→VIC"]


def axes(ylabel):
    fig = Figure(figsize=(9, 3.9), dpi=110, layout="constrained", facecolor="white")
    ax = fig.subplots()
    ax.set_ylabel(ylabel)
    return fig, ax


def legend(ax, columns):
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1), ncol=columns, frameon=False, fontsize=9)


def grouped(doc, frame, ylabel, caption, note):
    fig, ax = axes(ylabel)
    x = np.arange(len(frame))
    width = .78 / len(frame.columns)
    for i, (label, values) in enumerate(frame.items()):
        ax.bar(x + (i-(len(frame.columns)-1)/2)*width, values, width, label=label, color=COLORS[i])
    ax.set_xticks(x, frame.index)
    legend(ax, len(frame.columns))
    doc.figure(fig, caption, note)


def render_macro(doc, folder):
    def read(name):
        return pd.read_csv(folder / f"quarter_ahead_{name}.csv")

    doc.section("regional-costs", "Which megawatts set the price of an import?")
    doc.paragraph("A quarter-ahead view can start with the cost of replacing one regional megawatt. Apply a delivered fuel price and heat rate to each group of available plants. Place the resulting costs alongside the offers that met residual demand at similar times of day. A fuel differential matters most when one of the affected plants supplies the next increment and the border can carry some of its output.")
    coal = read("coal").set_index("STATE")
    doc.paragraph("Across the reviewed active stations, the median base coal assumption was A$5.25/GJ in NSW, A$2.30/GJ in Queensland and A$0.72/GJ in Victoria. At an illustrative common heat rate of 10 GJ/MWh, the NSW premium would add A$29.50/MWh of fuel cost against Queensland. The equal heat rate isolates the fuel assumption. Actual Victorian brown-coal units have their own efficiencies, and each region’s marginal unit depends on outages, mine arrangements and remaining headroom. [13]")
    grouped(doc, coal[["low", "base", "high"]].set_axis(["Low", "Base", "High"], axis=1),
            "Delivered coal (A$/GJ)", "Coal procurement assumptions by region",
            "Real June 2025 A$/GJ · evidence to 19 September 2026. Equal-weight station medians in each scenario. NSW has four active stations, Queensland eight and Victoria three. The cases describe analyst assumptions.")
    doc.paragraph("Gas affects a different part of the stack. The Sydney hub averaged A$12.82/GJ against A$12.02/GJ in Victoria in October–December 2025. By January–March 2026 the spread had narrowed to A$0.15/GJ, or A$1.50/MWh at the illustrative heat rate, down from A$8.00/MWh. For an evening when a gas unit might set price, add transport, contract basis and the cost of calling on limited gas. For an hour covered by renewables and coal, the same hub repricing may have little effect on the regional spread. [14]")
    doc.section("offered-supply", "How much supply is actually offered below the cap strike?")
    doc.paragraph("On the trading day beginning 10 October 2026, the Queensland coal, gas and battery cohort offered an average of 6,356 MW at or below A$300/MWh in the hour starting at noon. By 18:00 it offered 8,225 MW. The corresponding NSW volumes were 3,306 and 5,297 MW. Both regions added lower-priced supply into the evening. Whether Queensland could cover the next NSW megawatt still depended on regional demand, other technologies, dispatch constraints and transfer headroom. [15]")
    offers = read("offers")
    fig, ax = axes("Offered supply (MW)")
    for (region, frame), color in zip(offers.groupby("region"), COLORS):
        ax.plot(range(4,28), frame.mean_offer_mw, color=color, label=region[:-1], lw=2)
    ax.set_xticks([4,8,12,16,20,24,27], ["04:00","08:00","12:00","16:00","20:00","00:00","03:00"])
    ax.set_xlabel("Hour beginning · NEM time (UTC+10)")
    legend(ax, 3)
    doc.figure(fig, "The evening offer stack on one trading day",
               "MW · 04:00 on 10 October to 04:00 on 11 October 2026. Generation-side energy offers only. Each unit’s low-priced MW is capped at its declared maximum availability before aggregation. Hourly values average twelve dispatch-effective observations.")
    doc.paragraph("Mount Piper 1 illustrates the distinction between repricing and adding physical supply. Its 07:17:45 rebid cited the price event and moved existing MW into lower bands while declared maximum availability stayed unchanged. A portfolio short NSW caps can benefit from covering local scarcity with NSW generation. Queensland generation owned by the same group may earn a different price when exports bind. A constraint equation identifies which units can tighten or relieve the transfer. It does not disclose who sold the cap or why each unit rebid. Treat bidding rights, regional generation and observed offer changes as evidence, and vary private hedge cover as an assumption. [12] [15]")
    doc.section("scarcity-cash", "When regional scarcity reaches the auction pool")
    states = read("cap_attribution").pivot(index="direction", columns="price_state", values="gross_pool_share").loc[DIRECTIONS]
    doc.paragraph("Only 5,148 of the 499,392 five-minute intervals had NSW above A$300/MWh while Queensland remained at or below it. Those intervals supplied 41.2% of the Queensland-to-NSW gross positive pool. Against Victoria, 6,959 NSW-only exceedances supplied 11.2% of the Victorian import pool. The count of expensive intervals alone gives the opposite ranking. Median signed flow towards NSW during the respective events was 845 MW and 403 MW. The counterpart price, flow and settlement allocation determine the dollars that accrue. [16]")
    fig, ax = axes("Share of directional pool (%)")
    bottom = np.zeros(len(states))
    for key, label, color in zip(["neither", "destination_only", "both", "origin_only"],
                                  ["Neither", "Destination only", "Both", "Origin only"], COLORS):
        values = states[key].to_numpy()*100
        ax.bar(range(6), values, bottom=bottom, color=color, label=label, width=.65)
        bottom += values
    ax.set_xticks(range(6), NAMES)
    legend(ax, 4)
    doc.figure(fig, "Which side exceeded A$300/MWh when the pool earned cash?",
               "Share of positive settled residue · October 2021 to June 2026. Each direction sums to 100%. The Queensland border pools QNI and Directlink. The SA border pools Heywood and Murraylink.")
    doc.paragraph("Timing further distinguishes the two routes into NSW. The five hours from 16:00 to 21:00 accounted for 37.5% of Queensland-to-NSW residue and 21.9% of Victoria-to-NSW residue. Restrict those hours to NSW-only cap events and the shares fall to 21.8% and 5.0% of each route’s full-sample cash. A view on evening demand therefore needs both the probability of NSW-only scarcity and the distribution of import volume when that state occurs. [16]")
    hourly = read("hourly")
    fig, ax = axes("Share of all pool cash (%)")
    for d, label, color in zip(DIRECTIONS[:2], NAMES[:2], COLORS):
        frame = hourly.loc[hourly.direction.eq(d)]
        ax.plot(frame.hour_start, frame.gross_share_pct, label=label+" · all", color=color, lw=2)
        ax.plot(frame.hour_start, frame.destination_only_share_pct, label=label+" · NSW only", color=color, ls="--")
    ax.set_xlabel("Hour beginning · NEM time (UTC+10)")
    ax.set_xticks([0, 4, 8, 12, 16, 20, 23])
    legend(ax, 2)
    doc.figure(fig, "The hour in which an import earns its residue",
               "Share of full-period directional pool · October 2021 to June 2026. Dashed lines count NSW-only scarcity within the same hour and use the same denominator as the solid line for their route.")
    doc.section("quarter-hedges", "What remains after hedging the regional cap difference?")
    doc.paragraph("For each five-minute interval, split the destination-minus-origin spread into the difference between the two prices clipped at A$300/MWh and the difference between their excesses above A$300/MWh. These components add back to the base spread. In the first two quarters of 2026, the NSW-minus-Queensland base spread averaged A$8.08 and A$7.97/MWh respectively. The cap component moved from A$7.28/MWh to approximately zero. Gross Queensland-to-NSW unit cash moved from A$25,635 to A$12,667. Nearly identical base spreads concealed different scarcity and transfer outcomes. [16] [17]")
    cash = read("cash")
    last = cash.loc[cash.direction.eq("QLDNSW")].tail(4).set_index("quarter")
    grouped(doc, last[["base_spread_aud_mwh", "clipped_spread_aud_mwh", "cap_spread_aud_mwh"]].set_axis(
        ["Base spread", "Clipped energy", "Cap difference"], axis=1), "NSW less QLD (A$/MWh)",
        "Four quarters of the same regional price spread", "A$/MWh · July 2025 to June 2026. All three legs settle over identical delivery intervals. Hover for the two component values.")
    doc.paragraph("A second test asks how much of one SRA unit’s terminal cash a regional cap position could offset. Each quarter, fit a cash intercept and one hedge size in MW on earlier quarters, then hold both fixed for the test quarter. The destination-cap case uses one regional leg. The cap-difference case adds an equal and opposite origin leg. Each leg settles on realised excess price multiplied by delivery hours. The cash-only reference holds the historical mean payout. All three face the same ten delivery quarters, January 2024 through June 2026. [16] [17]")
    hedges = read("hedges")
    mae = hedges.assign(error=hedges.residual_aud.abs()).pivot_table(index="direction", columns="method", values="error").loc[DIRECTIONS]
    grouped(doc, mae[["cash_only","destination_cap","cap_difference"]].set_axis(
        ["Cash only","Destination cap","Cap difference"], axis=1).set_axis(NAMES),
        "Mean absolute residual (A$/unit)", "How much unit cash was left unexplained?",
        "Gross A$/unit · January 2024 to June 2026. Ten held-out quarters per direction. Initial fit uses eight quarters. The immediately preceding quarter is excluded at each refit. Smaller values indicate a closer terminal cash offset.")
    doc.paragraph("For Queensland-to-NSW the cap difference reduced the mean absolute residual from A$18,722 to A$15,134 per unit. The destination cap alone reduced it to A$14,543. For Victoria-to-NSW, adding the cap difference increased the residual from A$9,991 to A$13,134. In April–June 2024 the earlier Victorian fit assigned 0.435 MW of cap spread to each unit. Cash plus the realised cap leg came to A$71,988 against A$10,623 of gross unit income. A signed hedge size can amplify the mismatch when high NSW prices coincide with a small pool.")
    doc.paragraph("These residuals measure terminal co-movement in a pre-loop sample. The calculation uses revised settlements, gross positive pool cash and the published directional unit proportions, with one equal-weight observation per quarter. It omits hedge entry prices, auction costs, margin, and fees. The fitted cash intercept is a statistical reference. A trade evaluation needs the executable price of each leg and the resulting distribution of net cash. Cap cash uses unrounded interval payoffs. The short history leaves the fitted sizes sensitive to individual scarcity quarters. [5] [17] [18]")
    doc.section("forward-drivers", "From a regional view to a quarter-ahead valuation")
    doc.paragraph("Start with joint regional conditions for solar midday, evening demand and the remaining hours. Estimate their frequencies from comparable seasons. Shift those frequencies for a dated coal or gas cost change, regional availability and the observed depth of the offer stack near residual demand. Use contemporaneous regional conditions in the same draw so a common heat event can lift both cap legs together. Westward and eastward transfers can face different constraints under the same fuel assumptions.")
    doc.table(["At the auction date", "Change in the calculation", "Question for the payout"],
              [["Higher NSW delivered fuel cost", "Reprice exposed available MW at station heat rates", "Does the NSW marginal block change, and can imports reach it?"],
               ["Less southern transfer headroom", "Reweight restricted and reversed flow blocks for the dated topology", "How much NSW price separation occurs with little qualifying volume?"],
               ["A portfolio covers NSW exposure from Queensland", "Vary assumed contracted load and short caps, then stress the offer bands it can physically move", "Does local cover survive an export restriction or shared scarcity?"],
               ["More common eastern scarcity", "Raise the joint exceedance frequency while preserving paired five-minute cash", "How much of the long destination cap is offset by the short origin leg?"]])
    doc.paragraph("Carry the same sampled weeks into the base spread, cap spread and directional SRA. Reconcile the five-minute cash before aggregating to a quarter, then apply the unit entitlement and allocation regime in force for delivery. Compare the resulting range with the prior auction tranche and market quotes archived at the decision time. The pre-loop results favour testing the two NSW import routes separately. EnergyConnect loop allocation and regulated Basslink require their own evidence before transferring a hedge size. [3] [5] [17]")
