"""Executive synthesis rendered after chapters so its findings carry their evidence citations."""

from html import escape
from reports.interregional_valuation_research_v3.report_theme import metric
from nemic.attribution.report import aud, pct


def render(r, ev):
    db = ev["db"]
    n = int(db.loc[db.direction == "VICNSW", "intervals"].sum())
    bd = ev["bd"].set_index(["direction", "period"])
    qt = ev["qt"].set_index(["direction", "season"])
    q = qt.loc["QLDNSW", "Q2 autumn"]
    v = qt.loc["VICNSW", "Q2 autumn"]
    title = "What backs an interregional price spread?"
    dek = "How generation, transfer and settlement divide a quarter between ordinary energy and scarcity above A$300/MWh in the Australian National Electricity Market."
    lead = (
        f'Consider two ways to own an NSW price rise: import from Queensland or import from Victoria. The destination price is identical. Yet {pct(bd.loc[("QLDNSW","all"),"cap_cash_share"])} of Queensland-to-NSW residue accrued when either region exceeded A$300/MWh, against {pct(bd.loc[("VICNSW","all"),"cap_cash_share"])} from Victoria. Which units set the two regional prices, and how much energy crossed while those prices differed, determined what backed the spread. '
        + r.cite("decomp")
    )
    application = (
        f"An April–June comparison puts that distinction in dollars. Increasing the historical frequency of NSW gas-or-cap evenings by half, without changing their conditional outcomes, adds {aud(q.shifted_unit_aud-q.historical_unit_aud)} per QLDNSW unit but only {aud(v.shifted_unit_aud-v.historical_unit_aud)} per VICNSW unit. The analysis below tests which quarters supplied that sensitivity and what a sold cap spread would have paid alongside the unit. It values a stated mix of past conditions, not a forward curve. "
        + r.cite("qtotals", "omitq")
    )
    metrics = [
        ("Window", "Oct 2021 to Jun 2026", f"{db.quarter.nunique()} delivery quarters"),
        ("Five-minute intervals", f"{n:,}", "Per direction, fixed NEM time"),
        ("Directions", str(db.direction.nunique()), "Six mainland; two Basslink notional"),
        ("Exhibits", str(r.exhibits), "Charts and tables with evidence"),
    ]
    html = [
        '<header class="masthead"><div class="brand"><strong>Interflow</strong><span>Electricity market research</span></div><div class="dateline">Australian National Electricity Market</div></header>',
        f'<header class="hero-band"><h1>{escape(title)}</h1><p>{escape(dek)}</p></header>',
        '<div class="metrics">' + "".join(metric(*m) for m in metrics) + "</div>",
        f'<section class="summary"><h2>Two import routes, two exposures</h2><p>{escape(lead)}</p><p>{escape(application)}</p></section>',
        '<section class="front"><div><h2>Principal findings</h2><ol>'
        + "".join("<li>" + escape(f) + "</li>" for f in r.findings)
        + '</ol></div><aside class="research-note"><h3>Reading the evidence</h3><p>A$ throughout. Regional spreads are destination less origin. Positive transfer means flow into the named destination. The cap band tags intervals; it does not isolate the incremental dollars above the strike.</p><p>No issued forecasts, futures quotes or private hedge positions are used. Basslink is notional in the study period.</p></aside></section>',
    ]
    md = [
        "# " + title,
        dek,
        " · ".join(f"{a} **{b}**" for a, b, _ in metrics),
        "## Two import routes, two exposures",
        lead,
        application,
        "## Principal findings",
        "\n".join(f"{i}. {f}" for i, f in enumerate(r.findings, 1)),
    ]
    return title, html, md
