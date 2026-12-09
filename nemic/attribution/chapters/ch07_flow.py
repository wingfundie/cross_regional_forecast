"""The natural sign describes the cost ranking, not the payable direction of every interval."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import CAP_STRIKE, COAL_COST
from nemic.attribution.report import MAIN, WINDOW, aud, interval_panel, pct
from nemic.attribution.stack import NATURAL_DEADBAND

SOURCES = [
    (f"ch07_{name}", label, f"evidence/report_ch07_{name}.csv")
    for name, label in (
        ("gaps", "Signed cost-gap bins and flow quantiles on matched mainland day-blocks"),
        ("relations", "Day-block frequencies and positive directional cash by sign and year sample"),
        ("case", "NSW-to-Victoria worked evening, local assumed costs, flow and hedge legs"),
        ("intervals", "Worked evening: signed five-minute flow, regional prices and positive pool cash"),
    )
]
NAMES = {
    "VICNSW": "VIC to NSW",
    "NSWVIC": "NSW to VIC",
    "QLDNSW": "QLD to NSW",
    "NSWQLD": "NSW to QLD",
    "VICSA": "VIC to SA",
    "SAVIC": "SA to VIC",
}


def _axes(label):
    fig = Figure(figsize=(9, 4))
    ax = fig.subplots()
    ax.set_ylabel(label)
    return fig, ax


def _legend(ax):
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncol=3)


def render(r, ev):
    p = ev["pb"].loc[ev["pb"].direction.isin(MAIN)]
    gap = p.dest_marginal_cost - p.origin_marginal_cost
    d = NATURAL_DEADBAND
    labels = [
        "<−250",
        "−250 to <−50",
        f"−50 to <−{d:g}",
        f"−{d:g} to +{d:g}",
        f">{d:g} to 50",
        ">50 to 250",
        ">250",
    ]
    bin_id = np.select(
        [gap < -250, gap < -50, gap < -d, gap <= d, gap <= 50, gap <= 250], np.arange(6), default=6
    )
    x = p[["direction", "mean_flow"]].assign(gap=gap, bin_id=bin_id, towards=p.mean_flow.gt(0))
    g = x.groupby(["direction", "bin_id"])
    bins = g.agg(
        blocks=("gap", "size"),
        mean_gap=("gap", "mean"),
        towards_share=("towards", "mean"),
        median_flow_mw=("mean_flow", "median"),
    )
    bins["p10_flow_mw"] = g.mean_flow.quantile(0.1)
    bins["p90_flow_mw"] = g.mean_flow.quantile(0.9)
    bins["cost_gap_bin"] = bins.index.get_level_values("bin_id").map(dict(enumerate(labels)))
    r.derive(bins.reset_index(), "ch07_gaps")
    t = ev["natural_flow_summary"]
    t = t.loc[t.joint_class.eq("all") & t.direction.isin(MAIN)].drop(columns="joint_class")
    r.derive(t, "ch07_relations")
    t = t.set_index(["period", "direction", "relation"])
    v = t.loc[("all", "VICNSW", "consistent")]
    counter = t.loc[("all", "VICNSW", "counter-natural")]
    reverse = t.loc[("all", "NSWVIC", "counter-natural")]
    # Middle positive-cash observation in this sign configuration; neither a zero nor a deliberately selected tail.
    subset = p.loc[
        p.direction.eq("NSWVIC")
        & ~p.year_2022
        & p.block.eq("evening")
        & p.natural_sign.eq(-1)
        & p.mean_flow.gt(0)
        & p.cash_aud.gt(0)
    ].sort_values(["cash_aud", "day"])
    case = subset.iloc[[len(subset) // 2]].copy()
    case["selection_count"] = len(subset)
    case["selection_rank"] = len(subset) // 2 + 1
    case["cost_gap"] = case.dest_marginal_cost - case.origin_marginal_cost
    r.derive(case, "ch07_case")
    c = case.iloc[0]
    panel = interval_panel()
    it = (
        panel.loc[panel.day.eq(c.day) & panel.block.eq(c.block), ["NSW", "VIC", "NSWVIC_flow", "NSWVIC_pos"]]
        .rename_axis("interval_end")
        .copy()
    )
    it["spread"] = it.VIC - it.NSW
    it["clipped_spread"] = it.VIC.clip(upper=CAP_STRIKE) - it.NSW.clip(upper=CAP_STRIKE)
    it["capcap_spread"] = it.spread - it.clipped_spread
    it["unit_cash"] = it.NSWVIC_pos * c.unit_proportion
    r.derive(it.reset_index(), "ch07_intervals")
    peak = it.loc[it.NSWVIC_pos.idxmax()]
    high, moderate = (bins.loc[("VICNSW", i)] for i in (5, 4))
    v22 = t.loc[("2022", "VICNSW", "consistent")]
    vout = t.loc[("ex_2022", "VICNSW", "consistent")]
    r.section("ch07-flow", "Natural against observed flow: a signed test at the border")
    r.bullets(
        [
            f"On the Victoria-to-NSW route the cost ranking and mean flow agreed in {pct(v.share_of_day_blocks)} of day-blocks. Those blocks accounted for {pct(v.share_of_cash)} of positive directional residue.",
            f"A positive NSW cost premium of more than A$5 and up to A$50/MWh coincided with median flow of {moderate.median_flow_mw:,.0f} MW towards NSW. The middle four fifths ranged from {moderate.p10_flow_mw:,.0f} to {moderate.p90_flow_mw:,.0f} MW.",
            f"In the reverse pool, NSW to Victoria, {pct(reverse.share_of_cash)} of positive cash accrued on counter-natural blocks. The same physical classification therefore carries different financial weight in each direction.",
        ],
        "ch07_gaps",
        "ch07_relations",
    )
    r.p(
        "A local offer ladder gives each region a reference cost without interchange. Subtract the origin reference from the destination reference: a positive result favours imports to the named destination, while a negative result favours exports from it. The observed side of the comparison is mean signed transfer across the border, not a regional price spread or an interconnector limit. Both the costs and the flow refer to the same operating block.",
        "spec",
        "natural",
    )
    r.callout(
        "MECHANISM",
        "A balanced cost comparison can still have substantial flow",
        f"Within ±{aud(d)}/MWh the study assigns no natural direction. Outside this band the label is consistent if the signs of the cost difference and observed flow agree; a different sign is counter-natural. Reversing the route reverses both signs and leaves agreement unchanged. It does not preserve cash, because each direction has its own settlement pool.",
        "spec",
        "natural",
        "sra",
    )
    r.subsection("ch07-gaps", "How does signed transfer vary with the size of the cost difference?")
    fig, ax = _axes("Signed mean flow (MW)")
    xx = np.arange(len(labels))
    vg = bins.loc["VICNSW"].reindex(xx)
    ax.fill_between(
        xx,
        vg.p10_flow_mw.to_numpy(),
        vg.p90_flow_mw.to_numpy(),
        alpha=0.3,
        color="#7199af",
        label="VIC to NSW, P10 to P90",
    )
    ax.plot(xx, vg.median_flow_mw, color="#326d8f", marker="o", label="VIC to NSW, median")
    ax.plot(xx, np.zeros(len(xx)), color="#7b8085", linewidth=0.8)
    ax.set_xticks(xx, labels, rotation=15)
    ax.set_xlabel("Assumed NSW less Victorian marginal cost (A$/MWh)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "Larger positive NSW cost gaps tend to coincide with northbound flow, but the ranges overlap",
        f"Complete Victoria and NSW day-blocks, {WINDOW}. P10, median and P90 of signed block-mean flow; bins have unequal widths and equal visual spacing.",
        "ch07_gaps",
    )
    r.p(
        f"For the {int(high.blocks):,} blocks with NSW dearer by more than A$50 through A$250/MWh, median northbound flow was {high.median_flow_mw:,.0f} MW. That was not an export capability: the middle four fifths ran from {high.p10_flow_mw:,.0f} to {high.p90_flow_mw:,.0f} MW. In the smaller positive-premium bin the lower decile was already southbound. The same sign of regional cost difference can coexist with different constraint sets, neighbouring trades and storage decisions.",
        "ch07_gaps",
        "spec",
    )
    r.table(
        "The same cost bins have different transfer implications on different paths",
        f"Complete day-blocks, {WINDOW}. Each cell gives count and percentage with positive mean flow towards the named destination. Reverse directions are not independent observations.",
        [
            "Cost gap (A$/MWh)",
            "VIC to NSW: n / positive",
            "QLD to NSW: n / positive",
            "VIC to SA: n / positive",
        ],
        [
            [
                label,
                *[
                    f"{int(row.blocks):,} / {pct(row.towards_share)}" if pd.notna(row.blocks) else "No blocks"
                    for row in (bins.loc[dr].reindex(xx).loc[i] for dr in ("VICNSW", "QLDNSW", "VICSA"))
                ],
            ]
            for i, label in enumerate(labels)
        ],
        "ch07_gaps",
    )
    bal = bins.loc[("VICNSW", 3)]
    r.p(
        f"The balanced category is a cost convention and not a zero-flow prediction. Of {int(bal.blocks):,} balanced Victoria-to-NSW blocks, {pct(bal.towards_share)} had positive mean flow towards NSW. Conversely, a strongly positive cost gap can reflect an arbitrary local scarcity-tier price rather than a proportionately strong transmission opportunity. Nothing in this ranking clears a network or imposes its operating limits.",
        "ch07_gaps",
        "spec",
    )
    r.subsection("ch07-income", "Why frequency and directional cash give different answers")
    fig, ax = _axes("Share on counter-natural blocks (%)")
    xx = np.arange(len(MAIN))
    for off, col, attr, label in [
        (-0.19, "#87959e", "share_of_day_blocks", "Day-block count"),
        (0.19, "#b17648", "share_of_cash", "Directional cash"),
    ]:
        ax.bar(
            xx + off,
            [100 * t.loc[("all", dr, "counter-natural"), attr] for dr in MAIN],
            0.38,
            label=label,
            color=col,
        )
    ax.set_xticks(xx, [NAMES[dr] for dr in MAIN], rotation=15)
    ax.set_xlabel("Directional settlement pool")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "The reverse pools earn a different share on the same counter-natural blocks",
        f"Mainland, {WINDOW}. Block share weights each block once; cash share weights it by its positive five-minute directional residue.",
        "ch07_relations",
    )
    r.p(
        f'On the Victoria-to-NSW pool the {int(counter.day_blocks):,} counter-natural blocks carried {pct(counter.share_of_cash)} of cash. Seen from the NSW-to-Victoria pool, the same blocks carried {pct(reverse.share_of_cash)}. Part of the asymmetry is built into the local cost comparison: NSW coal is fixed at {aud(COAL_COST["NSW"])}/MWh against {aud(COAL_COST["VIC"])}/MWh in Victoria. A ranking that often points towards NSW can agree with profitable northbound trade while missing profitable southbound intervals.',
        "ch07_relations",
        "costs",
        "natural",
    )
    r.table(
        "Does agreement still concentrate cash after separating 2022?",
        f"Complete mainland blocks, {WINDOW}. Consistent cash is a share of all cash in that direction and year sample, not just cash on active-flow days.",
        [
            "Direction",
            "2022: consistent blocks",
            "2022: consistent cash",
            "Other: consistent blocks",
            "Other: consistent cash",
        ],
        [
            [
                NAMES[dr],
                pct(a.share_of_day_blocks),
                pct(a.share_of_cash),
                pct(b.share_of_day_blocks),
                pct(b.share_of_cash),
            ]
            for dr in MAIN
            for a, b in [(t.loc[("2022", dr, "consistent")], t.loc[("ex_2022", dr, "consistent")])]
        ],
        "ch07_relations",
    )
    rq = t.loc[("ex_2022", "NSWVIC", "counter-natural")]
    ry = t.loc[("2022", "NSWVIC", "counter-natural")]
    r.p(
        f"On the northbound Victorian pool the share of cash on consistent blocks was {pct(v22.share_of_cash)} in 2022 and {pct(vout.share_of_cash)} outside it. On the reverse pool, counter-natural cash represented {pct(ry.share_of_cash)} in 2022 against {pct(rq.share_of_cash)} otherwise. The stress year changes the magnitude but does not create the entire reverse-direction exposure. These are separate historical denominators, not two estimates of a fixed trading probability.",
        "ch07_relations",
    )
    r.subsection("ch07-worked", "A counter-natural evening that still paid the southbound pool")
    r.p(
        f"The example is the middle positive-cash observation among {int(c.selection_count):,} non-2022 evenings where the cost ranking pointed towards NSW and mean flow ran towards Victoria. On {c.day:%d %B %Y}, Victoria’s mean assumed marginal cost was {aud(c.dest_marginal_cost,2)}/MWh against {aud(c.origin_marginal_cost,2)}/MWh in NSW. The destination-minus-origin gap was {aud(c.cost_gap,2)}/MWh, outside the balanced band. Even so, mean flow was {c.mean_flow:,.0f} MW from NSW into Victoria.",
        "ch07_case",
    )
    fig = Figure(figsize=(9, 5.3))
    a1, a2 = fig.subplots(2, 1, sharex=True)
    xx = np.arange(len(it))
    a1.plot(xx, it.NSW, color="#416985", label="NSW")
    a1.plot(xx, it.VIC, color="#ab7445", label="Victoria")
    a1.set_ylabel("Price (A$/MWh)")
    _legend(a1)
    a2.plot(xx, it.NSWVIC_flow, color="#268a87")
    a2.plot(xx, np.zeros(len(xx)), color="#7b8085", linewidth=0.8)
    a2.set_ylabel("Flow to Victoria (MW)")
    step = max(1, len(xx) // 6)
    ticks = np.unique(np.append(xx[::step], xx[-1]))
    a2.set_xticks(ticks, it.index[ticks].strftime("%H:%M"))
    a2.set_xlabel("Five-minute interval ending (NEM time, UTC+10)")
    fig.tight_layout()
    r.figure(
        fig,
        "Within a counter-natural evening, neither price separation nor signed flow was constant",
        f"NSW and Victorian prices and signed flow to Victoria, {c.day:%d %B %Y}. Negative MW is flow towards NSW. The download includes the cash in each interval.",
        "ch07_intervals",
        "ch07_case",
    )
    duration = len(it) / 12
    r.p(
        f"At {peak.name:%H:%M} NEM time, the highest-cash interval, NSW cleared at {aud(peak.NSW,2)}/MWh and Victoria at {aud(peak.VIC,2)}/MWh. Flow towards Victoria was {peak.NSWVIC_flow:,.0f} MW, and the ledger credited {aud(peak.NSWVIC_pos,2)} to the southbound pool. The evening average spread was {aud(c.swap_spread,2)}/MWh. Averaging prices first discards which intervals paid and how much volume moved then.",
        "ch07_intervals",
        "ch07_case",
    )
    r.table(
        "One evening, three different units of account",
        f"NSW to Victoria, {c.day:%d %B %Y}, {duration:g} hours. A long spread receives the Victorian leg and pays NSW. Unit cash is before auction cost or fees.",
        ["Position or ledger", "Calculation basis", "Evening amount"],
        [
            ["Directional pool", "Sum of positive interval cash", aud(c.cash_aud, 2)],
            ["One SRA unit", f"{pct(c.unit_proportion,5)} of the pool", aud(c.cash_per_unit_aud, 2)],
            [
                "Long 1 MW swap spread",
                "Signed price difference × interval hours",
                aud(c.swap_spread * duration, 2),
            ],
            [
                "Long 1 MW cap-cap",
                "Signed excess difference × interval hours",
                aud(c.capcap_spread * duration, 2),
            ],
        ],
        "ch07_case",
        "ch07_intervals",
        "sra",
    )
    r.p(
        f"The SRA unit earned {aud(c.cash_per_unit_aud,2)} while the fixed-MW swap spread returned {aud(c.swap_spread*duration,2)} over the same evening. The cap-cap leg contributed {aud(c.capcap_spread*duration,2)}: it only compares the two price excesses, not the volume crossing the border. This is a deliberately conditional example, not the return of an unselected evening or the cost of putting on either hedge.",
        "ch07_case",
        "ch07_intervals",
    )
    r.subsection("ch07-valuation", "Using a directional ranking without mistaking it for a hedge")
    r.callout(
        "TAKEAWAY",
        "Keep three signs on the blotter",
        "Record the sign of the assumed cost gap, the sign of actual flow and the sign of the traded price difference separately. The swap spread follows the third; the cap-cap spread follows the difference of the two excesses, which can be zero even with substantial transfer. The long SRA depends on the paying direction and interval cash. Selling the destination-minus-origin cap-cap receives the origin excess and pays the destination excess, not the other way round.",
        "natural",
        "bands",
        "sra",
        "ch07_case",
    )
    r.p(
        "The natural sign uses the mean of hourly local stack costs, not the observed difference in regional prices or a secure physical transfer capability. A mean flow can conceal reversals within the block, and the extreme cost bins can include the nominal scarcity tier. Nothing here identifies an individual binding equation, actual fuel offer or counterfactual dispatch. The counts and the 2022 split describe the sample; neither is a forecast.",
        "natural",
        "spec",
        "ch07_gaps",
    )
    r.finding(
        f"Flow followed the assumed cost ranking in {pct(v.share_of_day_blocks)} of Victoria-to-NSW day-blocks, accounting for {pct(v.share_of_cash)} of northbound cash. The reverse pool still earned {pct(reverse.share_of_cash)} of its cash on counter-natural blocks. The ranking partly reflects fixed regional coal costs.",
        "ch07_relations",
        "costs",
    )
