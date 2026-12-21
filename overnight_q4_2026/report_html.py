"""Offline typesetting and Plotly exhibits for the overnight study."""

from html import escape
import json

import markdown
import pandas as pd
from plotly.offline import get_plotlyjs
from plotly.utils import PlotlyJSONEncoder

from .analytics_config import TIME

REGIONS = dict(
    QLD1="Queensland", NSW1="New South Wales", VIC1="Victoria", pooled="Pooled"
)
SHORT = dict(QLD1="QLD", NSW1="NSW", VIC1="VIC")
REGIMES = ["Low", "Neutral", "High"]
PALETTE = [
    "#116874",
    "#bb4c29",
    "#5363a7",
    "#987530",
    "#963974",
    "#438851",
    "#25619b",
    "#a55353",
    "#684584",
    "#647980",
    "#925e29",
    "#259891",
    "#444444",
]
STRIP = dict(
    Low="#118174", Neutral="#aebcc6", High="#c34b28", **{"Spike-masked": "#9061ad"}
)
BLOCKS = ["rrp_late_evening", "rrp_deep_trough", "rrp_early_ramp"]
CONDITIONS = {
    "wind_top_quartile": "Top regional wind quartile",
    "wind_bottom_quartile": "Bottom regional wind quartile",
    "demand_bottom_quartile": "Bottom regional demand quartile",
    "demand_top_quartile": "Top regional demand quartile",
    "stack_down_10": "Stack below −$10",
    "stack_up_10": "Stack above $10",
    "forced_inflow_10pct": "Forced inflow ≥10%",
    "trapped_surplus_10pct": "Trapped share ≥10%",
    "coal_above_median": "Coal above regional median",
    "coal_below_median": "Coal below regional median",
    "hot_night": "Above 22°C",
}
FUELS = {
    "bess_bdu": "Battery",
    "gas_ccgt": "Combined-cycle gas",
    "gas_ocgt": "Open-cycle gas",
    "gas_steam": "Gas steam",
}


def fuel(x):
    return (
        FUELS.get(x, str(x).replace("_", " ").capitalize())
        if pd.notna(x)
        else "Unavailable"
    )


def date(x):
    return f"{x.day} {x:%B %Y}"


def number(x, spec=",.1f"):
    return format(x, spec) if pd.notna(x) else "n/a"


def panel(title, subtitle, traces, *, keys=None, **options):
    """Keep titles and wrapping legend keys in normal document flow."""
    layout = dict(
        height=310,
        showlegend=False,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="Arial, sans-serif", color="#374c61", size=11),
        margin=dict(l=45, r=18, b=45, t=15),
        colorway=PALETTE,
        hoverlabel=dict(bgcolor="white", namelength=-1),
    )
    layout.update(options)
    for axis in ["xaxis", "yaxis"] + (["yaxis2"] if "yaxis2" in layout else []):
        defaults = dict(
            automargin=True, gridcolor="#e9edef", zerolinecolor="#a0adb4", nticks=5
        )
        layout[axis] = defaults | layout.get(axis, {})
    spec = json.dumps(
        dict(data=traces, layout=layout), cls=PlotlyJSONEncoder, separators=(",", ":")
    ).replace("<", r"\u003c")
    if keys is None:
        keys = {t["name"]: PALETTE[i % len(PALETTE)] for i, t in enumerate(traces)}
    legend = "".join(
        f'<span><i style="background:{color}"></i>{escape(k)}</span>'
        for k, color in keys.items()
    )
    return f"""<figure><figcaption>{escape(title)}</figcaption><small>{escape(subtitle)}</small>
    <div class="keys">{legend}</div><div class="chart" aria-label="{escape(title)}"></div>
    <script type="application/json">{spec}</script></figure>"""


def pair(*items):
    return '<div class="pair">' + "".join(items) + "</div>"


def timeline(nights):
    traces = []
    keys = {}
    for i, region in enumerate(SHORT):
        g = nights[nights.region.eq(region)].sort_values("night_date")
        x = g.night_date.dt.strftime("%Y-%m-%d").tolist()
        states = g.regime.mask(g.spike_masked_flag, "Spike-masked")
        keys[REGIONS[region]] = PALETTE[i]
        hover = [
            f"{r.regime}{' · Spike-masked' if r.spike_masked_flag else ''}<br>"
            f"Median {r.rrp_median:.2f} $/MWh<br>{escape(r.primary_driver)}"
            for r in g.itertuples()
        ]
        base = dict(name=REGIONS[region], x=x, text=hover)
        # Leave gaps for unobserved evenings instead of interpolating across them.
        daily = g.set_index("night_date").asfreq("D")
        traces.append(
            dict(
                name=REGIONS[region],
                x=daily.index.strftime("%Y-%m-%d").tolist(),
                text=pd.Series(hover, index=g.night_date)
                .reindex(daily.index)
                .fillna("")
                .tolist(),
                type="scatter",
                mode="lines+markers",
                y=daily.rrp_mean.tolist(),
                line=dict(color=PALETTE[i], width=1.6),
                marker=dict(size=5),
                hovertemplate="%{x|%d %b} · $%{y:.2f}<br>%{text}",
            )
        )
        traces.append(
            dict(
                **base,
                type="bar",
                y=[1] * len(x),
                base=[2 - i] * len(x),
                yaxis="y2",
                width=86400000,
                marker=dict(color=states.map(STRIP).tolist()),
                hovertemplate="%{x|%d %b}<br>%{text}",
            )
        )
    return panel(
        "Exhibit 1 · Overnight prices and regimes",
        "Mean $/MWh · Guides at $80 and $100",
        traces,
        keys=keys | STRIP,
        height=415,
        barmode="overlay",
        xaxis=dict(type="date", tickformat="%d %b", anchor="y2"),
        yaxis=dict(domain=[0.26, 1]),
        yaxis2=dict(
            domain=[0, 0.18], tickvals=[2.5, 1.5, 0.5], ticktext=list(SHORT.values())
        ),
        shapes=[
            dict(
                type="line",
                xref="paper",
                x0=0,
                x1=1,
                y0=v,
                y1=v,
                line=dict(color="#747f8a", dash="dot", width=1),
            )
            for v in (80, 100)
        ],
    )


def grouped(frame, cols):
    g = frame.groupby(["region", "regime"], observed=True)[cols].mean()
    order = [(r, k) for r in SHORT for k in REGIMES if (r, k) in g.index]
    g = g.reindex(pd.MultiIndex.from_tuples(order, names=["region", "regime"]))
    g.index = [SHORT[r] + " " + k for r, k in g.index]
    return g


def bars(frame, columns, title, subtitle, **layout):
    g = grouped(frame, list(columns))
    traces = [
        dict(type="bar", name=name, x=g.index.tolist(), y=g[col].tolist())
        for col, name in columns.items()
    ]
    return panel(
        title,
        subtitle,
        traces,
        xaxis=dict(type="category", tickangle=-55, tickmode="linear"),
        **layout,
    )


def profile(nights, cross):
    labels = list(SHORT.values())
    values = cross[list(SHORT)].dropna()
    z = [[int(values[a].eq(values[b]).sum()) for a in SHORT] for b in SHORT]
    return pair(
        bars(
            nights,
            dict(zip(BLOCKS, ["22:05–23:30", "23:35–04:30", "04:35–06:00"])),
            "Exhibit 2a · Intra-night profile",
            "$/MWh · Regional block means",
        ),
        panel(
            "2b · Coincidence across regions",
            "Nights · Matching classifications",
            [
                dict(
                    type="heatmap",
                    x=labels,
                    y=labels,
                    z=z,
                    zmin=0,
                    zmax=max(len(values), 1),
                    colorscale=[[0, "#eff7f5"], [1, "#12677a"]],
                    showscale=False,
                    texttemplate="%{z}",
                    hovertemplate="%{x} and %{y} · %{z} nights<extra></extra>",
                )
            ],
            keys={},
            yaxis=dict(autorange="reversed"),
        ),
    )


def decomposition(sample):
    outer = {"stack_shift_effect_aud": "Stack", "quantity_effect_aud": "Quantity"}
    inner = {
        "availability_effect_aud": "Availability",
        "pure_offer_shift_aud": "Pure offer",
    }
    return pair(
        bars(
            sample,
            outer,
            "Exhibit 3a · Modelled price change",
            "$/MWh · Mean contributions",
        ),
        bars(
            sample,
            inner,
            "3b · Inside the stack shift",
            "$/MWh · Capacity changes first",
        ),
    )


def mix(sample):
    cols = {
        c: fuel(c.removeprefix("marginal_share_"))
        for c in sample
        if c.startswith("marginal_share_")
    }
    return bars(
        sample,
        cols,
        "3c · Marginal fuel mix",
        "Share · Equal weight per covered night",
        barmode="stack",
        yaxis=dict(tickformat=".0%"),
    )


def network(sample):
    flags = {
        "forced_inflow_share": "Forced inflow",
        "trapped_surplus_share": "Trapped surplus",
    }
    flows = {
        "sa_to_vic_mw": "SA to VIC",
        "tas_to_vic_mw": "TAS to VIC",
        "sa_to_nsw_mw": "SA to NSW",
    }
    return pair(
        bars(
            sample,
            flags,
            "Exhibit 4a · Directional restrictions",
            "Share · Overnight intervals",
            yaxis=dict(tickformat=".1%", rangemode="tozero"),
        ),
        bars(
            sample,
            flows,
            "4b · Neighbour spillover",
            "MW · Positive towards destination",
        ),
    )


def lift(rows, label):
    f = [r for r in rows if r["regime"] == label]
    names = [CONDITIONS[r["condition"]] for r in f]
    traces = [
        dict(
            type="bar",
            orientation="h",
            name=name,
            y=names,
            x=[r[col] for r in f],
            text=["Lift " + number(r["lift"], ".2f") for r in f],
            textposition="none",
            hovertemplate="%{y}<br>%{x:.1%} · %{text}",
        )
        for col, name in [
            ("necessity", "Condition given regime"),
            ("sufficiency", "Regime given condition"),
        ]
    ]
    return panel(
        "Exhibit 5 · " + label + " nights",
        "Probability · Pooled region-nights",
        traces,
        height=490,
        yaxis=dict(type="category", autorange="reversed", tickmode="linear"),
        xaxis=dict(tickformat=".0%", range=[0, 1], nticks=4),
    )


def soft_comparison(prices, soft):
    def counts(series, title, subtitle, order=None):
        frame = pd.crosstab(series.index, series.values).reindex(
            list(SHORT), fill_value=0
        )
        if order:
            frame = frame.reindex(columns=order, fill_value=0)
        return panel(
            title,
            subtitle,
            [
                dict(
                    type="bar",
                    name=label,
                    x=list(SHORT.values()),
                    y=frame[label].tolist(),
                    hovertemplate="%{x} · %{y} nights",
                )
                for label in frame
            ],
            barmode="stack",
            yaxis=dict(rangemode="tozero"),
        )

    band = prices.set_index("region")
    classes = band.regime.replace(
        {"Low": "Low < $80", "Neutral": "Neutral ≥ $85"}
    ).mask(band.near_low_flag, "Near-low $80–$85")
    return pair(
        counts(
            classes,
            "Exhibit 7a · Overnight price groups",
            "Nights · Complete price records",
            ["Low < $80", "Near-low $80–$85", "Neutral ≥ $85", "High"],
        ),
        counts(
            soft.set_index("region").primary_driver,
            "7b · Leading downward indicators",
            "Nights · Means below $85/MWh",
        ),
    )


def case_charts(t, curve, n, *, spotlight=None):
    names = {
        "RRP": "Spot price",
        "demand_mw": "Demand",
        "wind_mw": "Wind",
        "solar_mw": "Solar",
        "net_import_mw": "Net imports",
    }
    x = t[TIME].dt.strftime("%Y-%m-%dT%H:%M:%S").tolist()
    series = [
        dict(
            name=name,
            type="scatter",
            mode="lines",
            x=x,
            y=t[col].tolist(),
            yaxis="y" if col == "RRP" else "y2",
            hovertemplate="%{x|%H:%M} · %{y:,.2f}",
        )
        for col, name in names.items()
    ]
    price = panel(
        (
            f"Exhibit 7.{n} · {spotlight}"
            if spotlight
            else f"Exhibit 6.{n} · Dispatch path"
        ),
        "$/MWh above · MW below",
        series,
        height=410,
        xaxis=dict(
            type="date",
            tickformat="%H:%M",
            tickvals=[
                x[0],
                *[v for v in x if v.endswith(("T00:00:00", "T03:00:00"))],
                x[-1],
            ],
            anchor="y2",
        ),
        yaxis=dict(domain=[0.56, 1]),
        yaxis2=dict(domain=[0, 0.44]),
        hovermode="x unified",
    )
    curves = [
        dict(
            name=name,
            type="scatter",
            mode="lines",
            line=dict(shape="vh", dash=dash),
            x=curve.q_mw.tolist(),
            y=curve[col].tolist(),
            hovertemplate="%{x:,.1f} MW · $%{y:.2f}",
        )
        for col, name, dash in [
            ("actual_rrn", "Actual", "solid"),
            ("reference_rrn", "Reference", "dash"),
        ]
    ]
    view = {}
    if spotlight:
        # Centre the initial view on the clearing quantities. Keep the raw
        # extreme bands available to pan or autoscale and in the evidence.
        q = [curve.q_t_mw.iloc[0], curve.q_ref_mw.iloc[0]]
        view = dict(
            xaxis=dict(range=[max(0, min(q) - 400), max(q) + 400]),
            yaxis=dict(range=[-20, 160]),
        )
    stack = panel(
        "Regional reference node offers" if spotlight else "Regional offer stack",
        "$/MWh · Cumulative MW",
        curves,
        height=410,
        shapes=[
            dict(
                type="line",
                yref="paper",
                y0=0,
                y1=1,
                x0=q,
                x1=q,
                line=dict(color=PALETTE[i], dash="dot", width=1),
            )
            for i, q in enumerate([curve.q_t_mw.iloc[0], curve.q_ref_mw.iloc[0]])
        ],
        **view,
    )
    return pair(price, stack)


def ledger(nights):
    def select(name, choices):
        options = "".join(
            f'<option value="{key}">{escape(label)}</option>'
            for key, label in choices.items()
        )
        return f'<label>{name} <select id="{name.lower()}"><option value="">All</option>{options}</select></label>'

    filters = select("Region", SHORT) + select(
        "Regime",
        {
            **{k: k for k in STRIP},
            "Sub85": "Sub-$85 (< $85)",
            "Near-low": "Near-low ($80–$85)",
        },
    )
    rows = []
    for r in nights.sort_values(["night_date", "region"]).itertuples():
        flag = r.is_complete_price and r.spike_masked_flag
        label = r.regime if r.is_complete_price else "Incomplete"
        cells = [
            date(r.night_date),
            SHORT[r.region],
            label
            + (" · Near-low" if r.near_low_flag else "")
            + (" · Spike-masked" if flag else ""),
            str(r.n_intervals),
            str(r.n_unit_bid_intervals),
            number(r.rrp_mean, ".2f"),
            number(r.rrp_median, ".2f"),
            escape(r.primary_driver),
        ]
        tags = label + (" Spike-masked" if flag else "")
        if r.sub_85_flag:
            tags += " Sub85"
        if r.near_low_flag:
            tags += " Near-low"
        rows.append(
            f'<tr data-region="{r.region}" data-tags="{tags}"><td>'
            + "</td><td>".join(cells)
            + "</td></tr>"
        )
    return f"""<div class="filters">{filters}<output id="count" aria-live="polite"></output></div>
    <div class="scroll ledger" tabindex="0"><table id="ledger"><thead><tr><th>Evening</th><th>Region</th>
    <th>Regime</th><th>Prices</th><th>Unit bids</th><th>Mean $/MWh</th><th>Median $/MWh</th>
    <th>Leading indicator</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>"""


CSS = """
*{box-sizing:border-box}body{margin:0;background:#ffffff;color:#1a3044;font:17px/1.65 Georgia,serif}
main,header,nav div{width:min(1110px,92%);margin:auto}header{padding:54px 0 28px;border-top:5px solid #126874}
h1,h2,h3{font-weight:normal;line-height:1.16;letter-spacing:-.025em}h1{font-size:clamp(39px,5vw,68px);margin:15px 0}
h2{font-size:clamp(30px,4vw,44px);max-width:880px;margin:0 0 22px}h3{margin:36px 0 12px;font-size:26px}
h4{font:normal 23px/1.25 Georgia,serif;color:#116874;margin:34px 0 12px}
nav,small,table,figcaption,.keys,.filters,.downloads,header div{font:14px/1.5 Arial,sans-serif}
nav{position:sticky;top:0;background:white;z-index:20;border-block:1px solid #cdd8dc}
nav div,.filters,.keys{display:flex;align-items:center;gap:18px}nav div{overflow:auto;white-space:nowrap;padding:13px 0}
a{color:#086977;text-underline-offset:3px}nav a{text-decoration:none;font-weight:bold}nav a:hover{text-decoration:underline}
section{padding:42px 0;border-bottom:1px solid #cdd8dc;scroll-margin-top:68px}
p,ul{max-width:810px;margin:14px 0}li{margin-bottom:8px}header div{color:#116874;font-weight:bold;letter-spacing:.09em}
.callout{--ink:#116874;max-width:810px;margin:26px 0;padding:16px 22px;border-left:3px solid var(--ink);background:#f1f7f6;break-inside:avoid}
.callout.context{--ink:#3d547c;background:#f4f6fa}.callout.takeaway{--ink:#835119;background:#fcf7ee}
.callout span{color:var(--ink);font:700 12px/1.5 Arial,sans-serif;letter-spacing:.12em;text-transform:uppercase}
.callout p{margin:5px 0 0;line-height:1.55}
.scroll{overflow:auto;margin:24px 0}table{width:100%;border-collapse:separate;border-spacing:0;font-variant-numeric:tabular-nums}
td,th{text-align:right;white-space:nowrap;padding:9px 12px;border-bottom:1px solid #dee6e9}
td:first-child,th:first-child{text-align:left}th{position:sticky;top:0;background:#eaf3f3}
.ledger{max-height:490px}tbody tr:hover{background:#f6f9fa}.filters,.keys{flex-wrap:wrap;gap:8px 16px}
select{padding:7px;border:1px solid #9cabb0;border-radius:3px;background:white;color:inherit}
.pair,.downloads{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}
@media(min-width:821px){.pair figure{display:flex;flex-direction:column}.pair .chart{margin-top:auto}}
figure{margin:24px 0 10px;min-width:0;border-top:2px solid #156975;padding-top:12px}
figcaption{font-weight:bold;font-size:17px}small,.keys{display:block;color:#526271;margin:4px 0 10px}
.keys{display:flex;font-size:12px;min-height:18px}.keys i{display:inline-block;width:10px;height:10px;margin-right:5px}
.downloads{gap:10px;margin:24px 0}#opening li{padding:5px 0}#opening li::marker{color:#116874}
@media(max-width:820px){.pair,.downloads{grid-template-columns:100%;gap:4px}section{padding:28px 0}
header{padding:28px 0 18px}body{font-size:16px}td,th{padding:8px}ul{padding-left:20px}}
@media print{nav,.filters{display:none}figure{break-inside:avoid}.ledger{max-height:none}}
"""
JS = """
const region=document.getElementById("region"), regime=document.getElementById("regime");
function filterLedger(){
  let n=0;
  for (const row of document.querySelectorAll("#ledger tbody tr")){
    row.hidden=(region.value && row.dataset.region!==region.value) ||
      (regime.value && !row.dataset.tags.split(" ").includes(regime.value));
    if(!row.hidden) n++;
  }
  document.getElementById("count").textContent=n+" region-nights";
}
region.onchange=regime.onchange=filterLedger;
filterLedger();
for(const chart of document.querySelectorAll(".chart")){
  const spec=JSON.parse(chart.nextElementSibling.textContent);
  Plotly.newPlot(chart,spec.data,spec.layout,{responsive:true,displayModeBar:false,scrollZoom:false});
}
"""


class Document:
    def __init__(self, title, period):
        self.title = title
        self.period = period
        self.md = ["# " + title, period]
        self.body = []
        self.nav = []

    def section(self, key, label, title):
        if self.nav:
            self.body.append("</section>")
        self.nav.append(f'<a href="#{key}">{label}</a>')
        self.body.append(f'<section id="{key}">')
        self.add("## " + title)

    def add(self, text, exhibit=""):
        self.md.append(text)
        html = markdown.markdown(text, extensions=["tables"])
        self.body.append(
            html.replace("<table>", '<div class="scroll" tabindex="0"><table>').replace(
                "</table>", "</table></div>"
            )
            + exhibit
        )

    def callout(self, kind, text):
        self.md.append(f"> [!{kind}]\n> {text}")
        label = kind.title()
        self.body.append(
            f'<aside class="callout {kind.lower()}" aria-label="{label}">'
            f"<span>{label}</span><p>{escape(text)}</p></aside>"
        )

    def render(self):
        return (
            "\n\n".join(self.md) + "\n",
            f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{self.title}</title><style>{CSS}</style></head><body>
<header><div>NATIONAL ELECTRICITY MARKET &nbsp; / &nbsp; RESEARCH</div>
<h1>{self.title}</h1>{self.period}</header><nav><div>{"".join(self.nav)}</div></nav>
<main>{"".join(self.body)}</section></main>
<script>{get_plotlyjs()}</script><script>{JS}</script></body></html>""",
        )
