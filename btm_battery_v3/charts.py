"""Offline charts for the physical and demand experiments. No model imports."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .theme.report_theme import style_plotly, figure_html, PALETTE

NAMES = {"NSW1": "NSW", "QLD1": "QLD", "VIC1": "VIC", "SA1": "SA", "TAS1": "TAS"}
LABELS = {
    "aemo": "AEMO",
    "control": "Control",
    "single": "Single site",
    "passive": "Passive",
    "tariff": "Tariffs",
    "vpp": "VPP",
    "candidate": "Selected battery",
    "baseline": "Selected baseline",
}
BANDS = {"01-02": "0.5–1 h", "03-06": "1.5–3 h", "07-12": "3.5–6 h"}

# Use the same data and traces at every screen width. Keep the region
# control above a wrapped legend and the full six hours visible on phones.
RESPONSIVE = """
(() => {
  const p=document.getElementById('{plot_id}');
  const small=window.matchMedia('(max-width: 760px)');
  const kind=p.id.slice(4);
  const menu=['leads','forecast'].includes(kind);
  const bars=kind==='households';
  const original=JSON.parse(JSON.stringify(p.layout));
  const shortTitle={
    benefit:'MAE improvement vs baseline (%)',
    forecast:'Interval end (NEM time)',
    rebound:'Extra reduction during event (MWh)'
  };
  async function adapt() {
    const compact=small.matches;
    const update={
      'margin.l': compact ? (kind==='benefit'?42:57) : original.margin.l,
      'margin.r': compact ? 15 : original.margin.r,
      'margin.t': compact ? (menu?148:74) : original.margin.t,
      'margin.b': compact ? (bars?108:57) : original.margin.b,
      height: compact ? (menu?500:445) : original.height,
      'legend.font.size':compact?11:12,
      'legend.entrywidthmode':compact?'fraction':'pixels',
      'legend.entrywidth':compact?(kind==='rebound'?1:.49):0,
      'legend.y':compact?1.025:1.04,
      'yaxis.fixedrange':compact,
      'xaxis.fixedrange':compact,
      'xaxis.tickfont.size':compact?11:12,
      'yaxis.tickfont.size':compact?11:12,
      'xaxis.title.font.size':compact?12:14,
      'yaxis.title.font.size':compact?12:14
    };
    if (shortTitle[kind]) {
      update['xaxis.title.text']=compact?shortTitle[kind]:original.xaxis.title.text;
    }
    if (menu) update['updatemenus[0].y']=compact?1.44:1.19;
    if (kind==='forecast') {
      for (const key of ['tickvals','ticktext']) {
        const full=original.xaxis[key];
        update['xaxis.'+key]=compact?full.filter((_,i)=>[0,2,4,6,8,11].includes(i)):full;
      }
    }
    if (kind==='leads') update['xaxis.dtick']=compact?1:0.5;
    if (bars) {
      update['xaxis.tickangle']=compact?-63:-16;
      await Plotly.restyle(p, {textposition:compact?'inside':'outside',
          textangle:compact?-90:0, 'textfont.size':compact?11:12});
    }
    p.style.height=update.height+'px';
    await Plotly.relayout(p,update);
    p.dataset.adapted='true';
  }
  small.addEventListener('change',adapt);
  if(small.matches) adapt(); else p.dataset.adapted='true';
})();
"""


def frame(fig, ident, caption, note, *, height=440, space=56):
    style_plotly(fig, "", height=height)
    fig.update_layout(
        margin=dict(t=space, b=56, l=95, r=35),
        title=None,
        legend=dict(y=1.04, x=0, yanchor="bottom", xanchor="left", font=dict(size=12)),
        hoverlabel=dict(bgcolor="white", font_size=13),
        hovermode="closest",
    )
    html = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        include_mathjax=False,
        div_id="btm-" + ident,
        post_script=RESPONSIVE,
        config={"displayModeBar": False, "responsive": True, "scrollZoom": False},
    )
    return figure_html(html, caption, note).replace(
        'class="chart-scroll"',
        'class="chart-scroll" tabindex="0" role="group" aria-label="Scrollable chart"',
    )


def paired(data):
    fig = go.Figure()
    for i, (band, g) in enumerate(data.groupby("band", sort=True)):
        group = g.set_index("region").reindex(list(NAMES))
        values = (group.gain_vs_selected * 100).to_numpy()
        hi = group.gain_high.to_numpy() * 100
        lo = group.gain_low.to_numpy() * 100
        y = np.arange(5) + (i - 1) * 0.23
        fig.add_trace(
            go.Scatter(
                x=values,
                y=y,
                mode="markers",
                name=BANDS[band],
                marker=dict(size=10, color=PALETTE[i]),
                customdata=np.column_stack(
                    [
                        group.candidate.map(LABELS),
                        group.baseline.map(LABELS),
                        lo,
                        hi,
                        list(NAMES.values()),
                    ]
                ),
                error_x=dict(
                    type="data",
                    symmetric=False,
                    array=np.maximum(0.0, hi - values),
                    arrayminus=np.maximum(0.0, values - lo),
                    color=PALETTE[i],
                    width=3,
                    thickness=1.8,
                ),
                hovertemplate="<b>%{customdata[4]}</b> · %{customdata[0]} vs %{customdata[1]}<br>Gain %{x:.2f}%<br>95% interval %{customdata[2]:.2f}% to %{customdata[3]:.2f}%<extra>%{fullData.name}</extra>",
            )
        )
    fig.add_vline(x=0, line_width=1.5, line_color="#646b78")
    fig.add_vline(x=1.0, line_dash="dot", line_width=1.5, line_color="#268a87")
    fig.update_xaxes(
        title_text="Reduction in MAE relative to the selected baseline (%) · higher is better",
        ticksuffix="%",
    )
    fig.update_yaxes(
        tickmode="array",
        tickvals=np.arange(5),
        ticktext=list(NAMES.values()),
        range=[4.5, -0.5],
        zeroline=False,
    )
    return frame(
        fig,
        "benefit",
        "01    ·    Is the improvement distinguishable from zero?",
        "Each dot is a preselected battery model. Whiskers show the middle 95% of seven-day paired bootstrap gains. The dotted line marks the 1% materiality threshold. The test also considers simpler alternatives.",
        height=485,
    )


def leads(data):
    fig = go.Figure()
    active = 0
    regions = list(NAMES)
    colours = ["#243451", PALETTE[4], PALETTE[3], *PALETTE[:3]]
    for j, r in enumerate(regions):
        sub = data[data.region == r]
        for i, m in enumerate(
            ("aemo", "control", "single", "passive", "tariff", "vpp")
        ):
            v = sub[sub.method == m].sort_values("lead")
            fig.add_trace(
                go.Scatter(
                    x=v.lead * 0.5,
                    y=v.mae_mw,
                    name=LABELS[m],
                    mode="lines+markers",
                    line=dict(
                        color=colours[i],
                        width=2.8 if m == "aemo" else 2,
                        dash="dot" if m == "single" else "solid",
                    ),
                    marker_size=6,
                    visible=j == active,
                    hovertemplate="%{x:.1f} h · %{y:,.1f} MW<extra>%{fullData.name}</extra>",
                )
            )
    buttons = [
        dict(
            label=NAMES[r],
            method="update",
            args=[
                dict(visible=[j == i for j in range(len(regions)) for _ in range(6)])
            ],
        )
        for i, r in enumerate(regions)
    ]
    fig.update_layout(
        updatemenus=[
            dict(
                buttons=buttons,
                active=active,
                direction="down",
                x=1.0,
                xanchor="right",
                y=1.19,
                yanchor="top",
                pad=dict(t=0, b=0),
                font_size=12,
            )
        ]
    )
    fig.update_xaxes(title_text="Hours to delivery end", dtick=0.5)
    fig.update_yaxes(title_text="Demand MAE (MW)", rangemode="tozero")
    return frame(
        fig,
        "leads",
        "02    ·    Demand error at each half-hour lead",
        "Select a region in the upper right. All methods use the same targets and decisions. The control includes the common non-battery inputs. Lower error is better.",
        space=90,
    )


def issue(data):
    fig = go.Figure()
    regions = list(NAMES)
    active = regions.index("SA1")
    for j, r in enumerate(regions):
        b = data[data.region == r].sort_values("lead")
        for i, m in enumerate(("single", "passive", "tariff", "vpp")):
            f = m + "_demand_reduction_mw"
            fig.add_trace(
                go.Scatter(
                    x=b.lead,
                    y=b[f],
                    customdata=b[m + "_soc_frac"] * 100,
                    line=dict(
                        width=3 if m == "vpp" else 2,
                        color=PALETTE[[3, 0, 1, 2][i]],
                        dash="dot" if m == "single" else "solid",
                    ),
                    name=LABELS[m],
                    mode="lines+markers",
                    visible=j == active,
                    hovertemplate="Lead %{x}<br>Impact %{y:,.1f} MW<br>Closing SOC %{customdata:.1f}%<extra>%{fullData.name}</extra>",
                )
            )
    ticks = pd.to_datetime(
        data[data.region == regions[0]].sort_values("lead").delivery_end, format="mixed"
    ).dt.strftime("%H:%M")
    fig.update_layout(
        updatemenus=[
            dict(
                active=active,
                x=1.0,
                xanchor="right",
                y=1.19,
                yanchor="top",
                buttons=[
                    dict(
                        label=NAMES[r],
                        method="update",
                        args=[
                            dict(
                                visible=[
                                    i == j
                                    for j in range(len(regions))
                                    for _ in range(4)
                                ]
                            )
                        ],
                    )
                    for i, r in enumerate(regions)
                ],
                font_size=12,
            )
        ]
    )
    fig.update_xaxes(
        tickmode="array",
        tickvals=list(range(1, 13)),
        ticktext=ticks,
        title_text="Interval ending in fixed NEM time",
    )
    fig.update_yaxes(title_text="Reduction in grid demand (MW)", rangemode="tozero")
    return frame(
        fig,
        "forecast",
        "03    ·    The same six hours under four behavioural assumptions",
        "Positive means lower demand than at an identical site without a battery. Negative means higher demand. Select a region or hide a line using the legend. Each path represents a behavioural scenario.",
        space=90,
    )


def household(data):
    q = data.copy()
    q["label"] = q.study + " · " + q.model.map(LABELS)
    fig = go.Figure()
    for name, field, c in (
        ("Model", "weighted_percent", "#5696b9"),
        ("AEMO study", "reference_percent", "#ce9a48"),
    ):
        fig.add_trace(
            go.Bar(
                name=name,
                x=q.label,
                y=q[field],
                marker_color=c,
                text=[f"{v:.0f}%" for v in q[field]],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{x}<br>%{y:.1f}%<extra>%{fullData.name}</extra>",
            )
        )
    fig.update_yaxes(
        title_text="Reduction in evening net import", ticksuffix="%", range=[0, 110]
    )
    fig.update_xaxes(tickangle=-16)
    fig.update_layout(bargap=0.24, bargroupgap=0.06)
    return frame(
        fig,
        "households",
        "04    ·    The evening share saved is too high in the household simulation",
        "The two AEMO studies use different populations. The model fixes household load and solar when it removes the battery. Its regional weights come from modelled residential stocks.",
        height=425,
    )


def events(d):
    sa = d[d.region == "SA1"].copy()
    fig = go.Figure()
    for value, name, col in [
        (False, "No further spike within 24 h", PALETTE[0]),
        (True, "Further spike within 24 h", PALETTE[1]),
    ]:
        g = sa[sa.later_event_within_24h == value].dropna(subset=["rebound_24h_mwh"])
        if g.empty:
            continue
        fig.add_trace(
            go.Scatter(
                mode="markers",
                name=name,
                x=g.incremental_mwh,
                y=g.rebound_24h_mwh,
                customdata=g[["start", "duration_minutes", "price_max"]].to_numpy(),
                marker=dict(
                    size=10, color=col, opacity=0.85, line_color="white", line_width=0.7
                ),
                hovertemplate="%{customdata[0]}<br>Duration %{customdata[1]} minutes<br>Peak $%{customdata[2]:,.0f}/MWh<br>During %{x:.1f} MWh<br>After %{y:.1f} MWh<extra></extra>",
            )
        )
    bound = 1.04 * max(sa.incremental_mwh.max(), sa.rebound_24h_mwh.max())
    fig.add_shape(
        type="line",
        x0=0,
        x1=bound,
        y0=0,
        y1=bound,
        line=dict(width=1.4, color="#66717e", dash="dot"),
    )
    fig.update_xaxes(title_text="Extra demand reduction during episode (MWh)")
    fig.update_yaxes(title_text="Demand added back in 24 h (MWh)")
    return frame(
        fig,
        "rebound",
        "05    ·    South Australia’s post-event demand",
        "Dots are separate replay interventions. The counterfactual replaces only that episode’s trigger price with $80/MWh. The dotted line marks full recovery. Overlapping recovery windows are not independent energy savings.",
        height=455,
    )
