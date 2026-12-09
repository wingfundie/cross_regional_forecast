"""Use previous results as hurdles, not as forward prices."""

import numpy as np
from matplotlib.figure import Figure
from nemic.attribution.report import MAIN, aud, pct

SOURCES = []


def render(r, ev):
    pf = ev["prior_findings_check"]
    cq = ev["capq"]
    scores = ev["scores"]
    held = ev["hedges"]
    ratio = pf[pf.check.eq("realised / clearing ratio")].set_index("direction").reindex(MAIN).recomputed
    mae = (
        held.groupby(["direction", "method"])
        .residual_aud.apply(lambda a: a.abs().mean())
        .unstack()
        .reindex(MAIN)
    )
    bench = (
        scores[(scores.horizon == "all") & (scores.baseline == "prior_tranche_clearing")]
        .set_index("direction")
        .loc["all"]
    )
    r.section("ch02-prior", "What clearing prices, hedge errors and dispatch replays actually test")
    r.bullets(
        [
            f"Gross payout relative to the auction clearing price ranged from {ratio.min():.2f} to {ratio.max():.2f} across the six mainland directions. This comparison contains no price for taking delivery risk.",
            f'On QLDNSW, adding the cap difference changed the held-out absolute residual by {aud(mae.loc["QLDNSW","cap_difference"]-mae.loc["QLDNSW","cash_only"])} per unit. On VICNSW the change was {aud(mae.loc["VICNSW","cap_difference"]-mae.loc["VICNSW","cash_only"])}.',
            f"The nominal 80% block-model interval captured {pct(bench.p10_p90_coverage)} of settlements. Precision of the cash calculation did not carry through to precision of the bid range.",
        ],
        "prior",
        "qhedge",
        "qscores",
    )
    r.p(
        "Three comparisons in the earlier research answer different questions. A settled unit divided by its auction price measures an outcome for a buyer who held to delivery. A regression residual asks how closely two settlement legs move together. A dispatch replay asks whether a physical counterfactual starts from a credible reconstruction of the observed market. Passing one test cannot substitute for passing either of the others.",
        "v3",
        "drivers",
    )
    fig = Figure(figsize=(8, 3.6), layout="constrained")
    ax = fig.subplots()
    ax.bar(range(len(ratio)), ratio, color="#5696b9")
    ax.axhline(1, color="#4a4f57")
    ax.set_xticks(range(len(ratio)), ratio.index)
    ax.set_ylabel("Realised / clearing (ratio)")
    r.figure(
        fig,
        "A positive average purchase discount did not have the same size on each border",
        "Aggregated realised payout divided by aggregate clearing price on the matched auction rows, not the proportion of profitable units.",
        "prior",
    )
    r.p(
        f'The ratio was {ratio.max():.2f} on {ratio.idxmax()} and {ratio["VICNSW"]:.2f} on VICNSW. At the higher ratio, one dollar of purchase price corresponded to {ratio.max():.2f} dollars of eventual gross cash across the sample. It does not follow that the next tranche is cheap. Credit support ties up capital ahead of delivery; bidders can demand compensation for a payout concentrated in a few hours. Thin auction demand or a shared error about dispatch can produce the same ratio. Realised cash and clearing alone cannot separate these explanations.',
        "prior",
        "v3",
    )
    r.subsection("ch02-exposure", "Correlation identifies a candidate hedge, not its entry price")
    for col, title in [("clipped_spread", "Clipped energy"), ("capcap_spread", "Cap difference")]:
        fig = Figure(figsize=(8, 3.8), layout="constrained")
        ax = fig.subplots()
        for d, colour in [("QLDNSW", "#b5443b"), ("VICNSW", "#5696b9")]:
            g = cq[cq.direction == d]
            ax.scatter(g[col], g.unit_cash_aud / 1000, label=d, color=colour)
        ax.set(xlabel=f"{title} spread (A$/MWh)", ylabel="Quarterly cash (A$000/unit)")
        ax.legend()
        r.figure(
            fig,
            f"{title} and unit payout for the two NSW import pools",
            "Each point is one delivery quarter, not one observation per auction tranche.",
            "capq",
        )
        vals = {d: g[col].corr(g.unit_cash_aud) for d, g in cq.groupby("direction")}
        if col == "clipped_spread":
            r.p(
                f'The correlations with the clipped difference were {vals["VICNSW"]:.2f} for Victorian imports and {vals["QLDNSW"]:.2f} for Queensland imports. A low origin price can widen this leg even if NSW is nowhere near scarcity. Buying the NSW cap against such an exposure does nothing in those intervals: the relevant price movement happened below the strike.',
                "capq",
            )
        else:
            r.p(
                f'The same two correlations with the upper leg were {vals["VICNSW"]:.2f} and {vals["QLDNSW"]:.2f}. An NSW spike alone cannot explain the difference between the borders: both have the same destination cap. What differs is the origin cap and how much of each pool was backed by flow at that time. Each point also collapses an entire quarter; it does not tell a trader whether a weekly margin call was covered.',
                "capq",
                "decomp",
            )
    fig = Figure(figsize=(9, 4), layout="constrained")
    ax = fig.subplots()
    x = np.arange(len(mae))
    for i, (c, label) in enumerate(
        [
            ("cash_only", "Cash only"),
            ("destination_cap", "Destination cap"),
            ("cap_difference", "Cap difference"),
        ]
    ):
        ax.bar(x + (i - 1) * 0.26, mae[c] / 1000, width=0.26, label=label)
    ax.set_xticks(x, mae.index)
    ax.set_ylabel("Held-out absolute residual (A$000/unit)")
    ax.legend(ncol=3, fontsize=8)
    r.figure(
        fig,
        "A cap offset reduced errors on one NSW import route and increased them on the other",
        f"Average absolute residual; {held.quarter.nunique()} delivery quarters, {held.quarter.min()} to {held.quarter.max()}. Sizes and fitted cash intercept from preceding history.",
        "qhedge",
    )
    r.p(
        f'The cap-difference residual on QLDNSW fell from {aud(mae.loc["QLDNSW","cash_only"])} to {aud(mae.loc["QLDNSW","cap_difference"])} per unit. On VICNSW it rose from {aud(mae.loc["VICNSW","cash_only"])} to {aud(mae.loc["VICNSW","cap_difference"])}. Adding a volatile leg is not harmless when the pool usually earns its cash below the strike. The fitted intercept is not a tradeable asset, and these residuals exclude entry premiums. They test tracking, not executable returns.',
        "qhedge",
    )
    r.subsection("ch02-reconcile", "Reconcile the definitions before interpreting a difference")
    x = pf[pf.check.str.contains("v3 definition")]
    raw = pf[pf.check.str.startswith("v3 residue share") & ~pf.check.str.contains("v3 definition")]
    r.table(
        "Changing the loss-state boundary explains the apparent disagreement",
        "Maximum absolute difference from the published rounded residue shares; same cash ledger.",
        ["Boundary used for comparison", "Maximum gap (percentage points)"],
        [
            ["Two price bands; coupled intervals retained", f"{raw.difference.abs().max():.2f}"],
            ["Published v3 convention; separate coupled state", f"{x.difference.abs().max():.2f}"],
        ],
        "prior",
    )
    r.p(
        "The three-state v3 decomposition distinguishes loss-related separation from congestion. This study instead partitions time by whether either spot price exceeded the cap strike. Coupled intervals are not a third price band here. Moving their cash between buckets changes the reported share without changing a single dollar of unit settlement. Neither definition measures the marginal cash caused by a generator changing its bid.",
        "v3",
        "prior",
    )
    cases = ev["replay"]["cases"]
    passed = sum(bool(c.get("gate_pass")) for c in cases)
    r.callout(
        "CONTEXT",
        "Two limits on what can be carried forward",
        f"The block model’s nominal 80% range covered {pct(bench.p10_p90_coverage)} of outcomes over {int(bench.delivery_quarters)} delivery quarters. Its average error was {aud(bench.model_mae)} per unit versus {aud(bench.baseline_mae)} for the prior tranche. Only {passed} of {len(cases)} dispatch replays passed the price and flow gate. The first result argues against using the model as a calibrated bid range; the second argues against claiming a precise price response to removing a constraint.",
        "qscores",
        "replay",
    )
    by = (
        scores[(scores.horizon == "all") & (scores.baseline == "prior_tranche_clearing")]
        .set_index("direction")
        .loc[list(MAIN)]
    )
    r.table(
        "A model has to beat information already available at auction",
        "Matched observations by direction. Mean absolute error in A$ per unit; interval hit rate for nominal P10 to P90. Auction rows sharing a delivery quarter are not independent physical outcomes.",
        [
            "Direction",
            "Auction rows",
            "Delivery quarters",
            "Model error",
            "Prior tranche error",
            "Interval hit rate",
        ],
        [
            [
                d,
                int(v.auctions),
                int(v.delivery_quarters),
                aud(v.model_mae),
                aud(v.baseline_mae),
                pct(v.p10_p90_coverage),
            ]
            for d, v in by.iterrows()
        ],
        "qscores",
    )
    better = by.index[by.model_mae < by.baseline_mae].tolist()
    r.p(
        f"The block model reduced point error relative to the prior tranche on {len(better)} of the {len(by)} directions. Previous clearing prices embed other bidders’ information at an earlier date; they are not a physical measure of flow. Conversely, a stack model can describe why two regions separated without improving the auction price estimate. A new candidate needs the same auction rows and information cutoff, then a separate test of whether its intervals cover rare payouts.",
        "qscores",
        "drivers",
    )
    r.finding(
        f"The prior block model’s nominal 80% interval covered {pct(bench.p10_p90_coverage)} of held-out auction observations. The dispatch replay passed its price-and-flow gate in {passed} of {len(cases)} cases. Neither supports a precise forward bid or a causal reconstruction from this study.",
        "qscores",
        "replay",
    )
    r.p(
        "The remaining task is narrower and answerable: which observed states paid, how much transfer accompanied those prices, and which part of that cash survived a cap offset? Answering those questions on identical delivery intervals gives a quarter-ahead analyst comparable outcomes without treating realised conditions as forecasts."
    )
