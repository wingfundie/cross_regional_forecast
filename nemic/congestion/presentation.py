"""Render the offline explorer and research companion from cached evidence."""
from __future__ import annotations

import base64
import csv
from hashlib import sha256
from html import escape
import io
import json
import math
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator, MaxNLocator
from reports.interregional_valuation_research_v3 import report_theme as theme
from plotly.offline import get_plotlyjs
from .interactive import as_plotly
from .macro_report import render_macro
from .common import CLOCK, GRIDS, LINKS, REPORT, ROOT


ASSETS = Path(__file__).parent
PRIOR = ROOT / "reports/interregional_valuation_research_v3/evidence"
INPUTS = {"day": "day_summary.json", "quarter": "quarter_summary.json", "replay": "replay_catalog.json"}


def render_explorer() -> str:
    """Use the same local browser application for file and HTTP entrypoints."""
    html = (ASSETS / "explorer.html").read_text("utf-8")
    for name in ("css", "js"):
        html = html.replace("/*INLINE_" + name.upper() + "*/", (ASSETS / f"explorer.{name}").read_text("utf-8"))
    return html


def _num(value, digits=0):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    return f"{number:,.{digits}f}" if math.isfinite(number) else "n/a"


def _csv(path):
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))
    return []


class _Document:
    """One body of findings and tables for both output formats."""

    def __init__(self, output_dir):
        self.figure_dir = output_dir / "figures"
        self.figure_dir.mkdir(parents=True, exist_ok=True)
        self.figure_number = 0
        self.html, self.md = [], []

    def section(self, anchor, title):
        self.html.append(f'<h2 id="{anchor}">{escape(title)}</h2>')
        self.md.append("## " + title)

    def paragraph(self, text):
        self.html.append("<p>" + escape(text) + "</p>")
        self.md.append(text)

    def table(self, headings, rows):
        if not rows:
            return
        rows = [[str(v) for v in row] for row in rows]
        html_rows = "".join("<tr>" + "".join("<td>" + escape(v) + "</td>" for v in row) + "</tr>" for row in rows)
        self.html.append('<div class="table-wrap" tabindex="0"><table><thead><tr>' +
                         "".join('<th scope="col">' + escape(h) + "</th>" for h in headings) +
                         "</tr></thead><tbody>" + html_rows + "</tbody></table></div>")
        self.md.append("\n".join("| " + " | ".join(v.replace("|", "\\|") for v in row) + " |"
                                 for row in [headings, ["---"] * len(headings), *rows]))

    def figure(self, fig, caption, note):
        for ax in fig.axes:
            ax.set_axisbelow(True)
            ax.grid(axis="y", color="#dce4e9", linewidth=.7)
            ax.set_facecolor("#ffffff")
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color("#a3a9b3")
            ax.tick_params(length=0, pad=5, labelsize=9, colors="#394952")
            if not isinstance(ax.yaxis.get_major_locator(), FixedLocator):
                ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        def source():
            img = io.BytesIO()
            FigureCanvasAgg(fig).print_png(img)
            return "data:image/png;base64," + base64.b64encode(img.getvalue()).decode("ascii")

        spec = as_plotly(fig).to_json().replace(chr(60), r'\u003c')
        desktop = source()
        fig.set_size_inches(4.6, 4.4 if len(fig.axes) > 1 else 3.6)
        for ax in fig.axes:
            if ax.get_legend():
                ax.legend(ncol=1, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, fontsize=8)
            ax.tick_params(labelsize=8)
        mobile = source()
        self.html.append(theme.figure_html(
            f'<div class="interactive-exhibit" role="group" aria-label="{escape(caption, quote=True)}"><script type="application/json">{spec}</script></div>'
            f'<picture><source media="(max-width:600px)" srcset="{mobile}"><img alt="{escape(caption, quote=True)}" src="{desktop}" style="border-top:2px solid #4c94df"></picture>', caption, note))
        self.figure_number += 1
        path=self.figure_dir/f"exhibit-{self.figure_number:02d}.png"
        path.write_bytes(base64.b64decode(desktop.split(",",1)[1]))
        self.md.append(f"![{caption}](figures/{path.name})\n\n*{caption}. {note}*")



def _daily(doc, day, example):
    doc.section("day", "From regional conditions to an operating day")
    doc.paragraph("A hot NSW evening can increase demand for imports while low Victorian wind reduces what the source can supply. An interconnector can also run below its reported limit because the two regions have little reason to trade. Compare the five regional price paths, signed flows, loss component, tightest directional headroom and reported setters for the same intervals. The spread is destination RRP less source RRP. Regional operational demand already reflects rooftop PV.")
    doc.paragraph("Each matched historical day carries its own linked prices, flows and settlements across the NEM. Compare an edited NSW demand ramp with the original holding the other input paths and selected outage family fixed. A difference in matched outcomes is a historical association. Use the dispatch replay to isolate a permitted unit intervention in a dated interval.")
    doc.paragraph("The QNI operating or test configuration is a separate condition from southern grid and settlement eras. Apply it to any chosen interconnector to inspect cross-border effects. Any QNI configuration pools available states. Unknown identifies unavailable coverage, and Mixed identifies a change within the day. An exact configuration comparison requires a homogeneous observed state. A dated input carries its observed state when the catalogue contains it.")
    doc.paragraph("The daily form accepts 48 values for operational demand, available wind, available grid solar, available generation and capital-city air temperature in NSW, Queensland, South Australia, Tasmania and Victoria. It also accepts named generation or electrical-group conditions with measured coverage. Compare days in the requested network era within 45 calendar days of the delivery date. Within the supported history, the explorer groups similar observed flow and spread shapes and returns a real day from each recurring group. Frequency requires at least 20 qualifying days and, for a specified outage, five linked episodes.")
    doc.paragraph("For each five-minute interval, the loss component equals source price multiplied by the marginal loss factor less one, expressed as source price × (MLF − 1). The remaining spread can include several simultaneous network or scarcity effects. Inspect the reported setters and their effective equations before attributing it to a particular asset. Negative source prices can change the sign of the loss contribution.")
    coverage = day.get("coverage", [])
    if isinstance(coverage, list):
        doc.table(["Configuration", "Complete operating days"], [[r.get("label", r.get("grid", "")), _num(r.get("days"))] for r in coverage if isinstance(r, dict)])
    if not example:
        return
    response = example.get("output", example.get("response", example))
    paths = response.get("paths", [])
    if not paths:
        return
    choice = example.get("illustration_rule") or response.get("illustration_rule")
    if choice:
        doc.paragraph(str(choice))
    first = paths[0]
    link = example.get("link", response.get("link", "VNI"))
    flow = first.get("flows", {}).get(link, [])
    spread = first.get("spread", [])
    if len(flow) != 48 or len(spread) != 48:
        return
    doc.table(["Observed shape", "Representative day", "Group members", "Share of closest supported days"],
              [[p.get("label", ""), p.get("date", ""), _num(len(p.get("member_dates", []))),
                _num(100 * p["frequency"], 1) + "%" if p.get("frequency") is not None else "Thin support"]
               for p in paths])
    peak = max((i for i, val in enumerate(spread) if val is not None), key=lambda i: abs(spread[i]), default=None)
    if peak is not None:
        pair = " to ".join(LINKS.get(link, (link,)))
        doc.paragraph(f"For the {response.get('date', '')} {link} input day, {response.get('matched_days', 0)} other days met the seasonal, configuration and numerical conditions. The representative trajectory comes from {first.get('date')}. Its largest absolute {pair} spread occurred at {CLOCK[peak]} NEM time. The signed spread was AUD {_num(spread[peak], 2)}/MWh and signed transfer was {_num(flow[peak])} MW in the same half-hour. Its reported forward and reverse setters were {first.get('setters', ['—'] * 48)[peak]}.")
    fig = Figure(figsize=(10, 4.8), dpi=105, layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    for ax, series, name, colour in zip(axes, [flow, spread], ["Flow (MW)", "Spread (AUD/MWh)"], ["#337f91", "#aa6d25"]):
        ax.plot(range(1, 49), [float("nan") if v is None else v for v in series], color=colour, lw=2)
        ax.set_ylabel(name, fontsize=9)
    axes[-1].set_xticks([1, 12, 24, 36, 48], ["00:30", "06:00", "12:00", "18:00", "24:00"])
    if len(paths)>1:
        other=paths[1]
        for ax,values in zip(axes,[other["flows"][link],other["spread"]]):
            ax.lines[0].set_label(first["date"])
            ax.plot(range(1,49),values,color="#7658c9",lw=1.5,linestyle="--",label=other["date"])
        axes[0].legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False)
    doc.figure(fig, f"{link} flow and spread across the matched operating shapes",
               "Each point uses the same six five-minute observations. Positive flow follows the displayed link orientation. The chart preserves the sign of both outcomes.")


def _driver_contrasts(doc, folder):
    rows = _csv(folder / "day_driver_comparisons.csv")
    if not rows:
        return
    doc.section("drivers", "What moves when conditions change across a border?")
    doc.paragraph("The high–low comparison pairs days without replacement within each network era, calendar quarter and weekday/weekend class. High and low days fall respectively in the top and bottom quartiles of a stated driver. Other regional conditions are matched on three-hour blocks. This limits variation in the observed controls while allowing generator commitment, offers or unmeasured network state to differ. Uncertainty bands resample high-side calendar weeks.")
    labels = {"sink_evening_residual": "Destination evening residual demand", "source_midday_vre": "Source midday available wind and solar",
              "third_region_evening_wind": "Third-region evening wind availability"}
    targets = [("VNI", "sink_evening_residual"), ("QNI", "source_midday_vre"), ("Heywood", "third_region_evening_wind")]
    examples = [r for key in targets for r in rows if (r["link"], r["driver"]) == key and int(r["pairs"]) > 0]
    for row in examples:
        a, b = LINKS[row["link"]]
        doc.paragraph(f"Across {row['pairs']} matched day-pairs on {row['link']}, {labels[row['driver']].lower()} in {row['treatment_region']} averaged {_num(row['difference_mw'])} MW higher in the high group. During {row['clock_window']} the signed {a} to {b} flow difference was {_num(row['flow_delta_mw'], 1)} MW, and the destination-minus-source price difference moved by AUD {_num(row['spread_delta_aud_mwh'], 2)}/MWh. The paired 95% interval for this spread change was {_num(row['spread_ci_lo'], 2)} to {_num(row['spread_ci_hi'], 2)} AUD/MWh.")
    doc.table(["Link", "Driver", "Region", "Paired days", "Change in flow (MW)", "Change in spread ($/MWh)", "Forward cash change ($/unit/day)", "Cash-covered pairs"],
              [[r["link"], labels.get(r["driver"], r["driver"]), r["treatment_region"], r["pairs"], _num(r.get("flow_delta_mw"), 1),
                _num(r.get("spread_delta_aud_mwh"), 2), _num(r.get("payout_delta_aud_per_unit"), 2), _num(r.get("settled_pairs"))] for r in rows])
    curves = _csv(folder / "day_driver_shapes.csv")
    selected = sorted((r for r in curves if (r["link"], r["driver"]) == targets[0]), key=lambda r: int(r["period"]))
    if len(selected) == 48:
        fig = Figure(figsize=(10, 5.4), dpi=105, layout="constrained")
        axes = fig.subplots(2, 1, sharex=True)
        for ax, metric, unit in zip(axes, ["flow", "spread"], ["VIC → NSW flow (MW)", "NSW less VIC (AUD/MWh)"]):
            for level, colour in zip(("high", "low"), ("#268a87", "#b3752a")):
                ax.plot(range(1, 49), [float(r[metric + "_" + level]) for r in selected], color=colour, lw=2, label=level.title() + " NSW evening residual demand")
            ax.axvspan(32, 42, color="#8599ba", alpha=.15)
            ax.set_ylabel(unit, fontsize=9)
        axes[0].legend(ncol=2, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, fontsize=9)
        axes[-1].set_xticks([1, 12, 24, 36, 48], ["00:30", "06:00", "12:00", "18:00", "24:00"])
        doc.figure(fig, "How VNI’s diurnal flow and spread differ on high and low NSW evening residual-demand days",
                   f"Means across {selected[0]['pairs']} matched day-pairs. Shading marks 16:00–21:00 NEM time. The two curves describe groups of observed days.")


def _clock_exhibits(doc, link, profiles, matched):
    rows=[r for r in profiles if r["link"]==link and r["group"]=="all"]
    if len(rows)!=48:
        return
    a,b=LINKS[link]
    x=[int(r["period"]) for r in rows]
    def chart():
        fig=Figure(figsize=(9,5),dpi=110,layout="constrained")
        axes=fig.subplots(2,1,sharex=True)
        for ax,label in zip(axes,("Flow (MW)","Spread (AUD/MWh)")):
            ax.set_ylabel(label)
            ax.axhline(0,color="#586772",lw=.8)
        axes[1].set_xticks([1,12,24,36,48],["00:30","06:00","12:00","18:00","24:00"])
        axes[1].set_xlabel("Half-hour ending · NEM time (UTC+10)")
        return fig,axes
    fig,axes=chart()
    for ax,key in zip(axes,("flow","spread")):
        ax.fill_between(x,[float(r[key+"_p10"]) for r in rows],[float(r[key+"_p90"]) for r in rows],color="#cbdfe9")
        ax.plot(x,[float(r[key+"_median"]) for r in rows],color="#164c71",lw=2)
    doc.figure(fig,f"{link} through the day · {a} to {b}",
               f"The blue line is the median and the shading spans the middle 80% of observations at each clock time. Positive flow runs towards {b}; positive spread means {b} is dearer. {rows[0]['days']} complete days, {rows[0]['first']} to {rows[0]['last']}. The bands describe history and pool the observed grid states.")
    midday,evening=rows[23],rows[37]
    def flow_words(row):
        value=float(row["flow_median"])
        if abs(value)<.5:
            return "less than 1 MW in either direction"
        direction=f"{a} to {b}" if value>0 else f"{b} to {a}"
        return f"{abs(value):,.0f} MW from {direction}"
    doc.paragraph(f"At the half-hour ending 12:00, median {link} transfer was {flow_words(midday)}. At 19:00 it was {flow_words(evening)}. The corresponding median {b} less {a} price spreads were {_num(midday['spread_median'],2)} and {_num(evening['spread_median'],2)} AUD/MWh. These are separate clock medians; multiplying them would discard the interval-level relationship that determines settlement income.")
    if link=="PEC":
        series=[("October · 31 days",[r for r in profiles if r["link"]==link and r["group"]=="pec_oct"]),
                ("November tests · 18 days",[r for r in profiles if r["link"]==link and r["group"]=="pec_testing"])]
        keys=["median","median"]
        caption="EnergyConnect across two commissioning periods"
        note="Clock medians for 1–31 October and 5–22 November 2026. Weather, offers and network state also changed between periods."
    else:
        kind={"QNI":"source_midday_vre","Directlink":"source_midday_vre","VNI":"third_region_evening_wind","Heywood":"sink_evening_residual","Murraylink":"sink_evening_residual","Basslink":"sink_evening_residual"}[link]
        group=[r for r in matched if r["link"]==link and r["driver"]==kind]
        if len(group)!=48:
            return
        driver={"source_midday_vre":f"{a} midday wind and solar","sink_evening_residual":f"{b} evening residual demand","third_region_evening_wind":"SA evening wind"}[kind]
        caption=f"{link} on high and low {driver} days"
        series=[("High group",group),("Low group",group)]
        keys=["high","low"]
        note=f"Means across {group[0]['pairs']} matched pairs from the operating-day panel. The vertical shading marks the driver measurement window. Differences outside it show how the two groups traded during the rest of the day."
    fig,axes=chart()
    for ax,metric in zip(axes,("flow","spread")):
        if link!="PEC":
            ax.axvspan(*( (20,30) if kind=="source_midday_vre" else (32,42)),color="#eeeeee")
        for (label,data),key,color,style in zip(series,keys,("#164c71","#ae6726"),("-","--")):
            ax.plot(x,[float(r[metric+"_"+key]) for r in data],color=color,ls=style,lw=2,label=label)
    axes[0].legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False)
    doc.figure(fig,caption,note)


def _link_chapters(doc, folder):
    rows=_csv(folder/"day_individual_drivers.csv")
    if not rows:
        return
    doc.section("border-method","Reading the seven physical interconnectors")
    doc.paragraph("The following chapters compare high and low operating days within the same grid era, calendar quarter and weekday class. For each driver, the other 24 regional paths enter the match in three-hour blocks. An evening contrast covers 16:00 to 21:00 NEM time and a midday contrast covers 10:00 to 15:00. The study requires at least 40 eligible days in a stratum and at least 25 MW between quartile thresholds, or 1°C for temperature. No pair means the effect is unestimated. [9]")
    doc.paragraph("Temperature is measured at the destination capital. Matching on regional demand removes part of the pathway through which heat affects the market, so the temperature row cannot estimate the total effect of a hot day. Available generation measures regional supply capability. It does not establish how much a specific unit offered at a competitive price. Wind and solar measure available grid-scale output. Operational demand already includes the effect of rooftop generation. Each row has its own matched sample. Adding rows would count overlapping conditions more than once. [9]")
    text={
      "QNI":("QNI carries much of the observed change in transfer between NSW and Queensland. On evenings of high Queensland residual demand, northbound QNI flow averaged 161 MW more than in the matched low group. With higher NSW midday wind and solar availability, northbound flow averaged 299 MW more. The first comparison starts from Queensland’s requirement for imports; the second starts from supply available on the NSW side. Both can increase northbound transfer. [1]",
             "The individual supply contrasts separate volume from price. Higher NSW wind coincided with 178 MW more northbound flow and a slightly narrower spread. Higher NSW solar coincided with 284 MW more and a wider spread. Victorian evening wind also distinguished high-transfer days on QNI. That association can include Victorian supply moving into NSW and common weather patterns. The documented northern operating families and the actual five-minute setters provide a check on which route was available. [1, 9]"),
      "Directlink":("Directlink faces the same NSW and Queensland reference prices as QNI, but its transfer changes by a different amount. High Queensland evening residual demand coincided with 7 MW more northbound Directlink flow, alongside 161 MW more on QNI. Higher NSW midday renewable availability added 27 MW on Directlink, alongside 299 MW on QNI. Multiplying the common spread by an assumed fixed split between the two links would miss both responses. [1]",
             "The hotter Queensland evening group makes the distinction especially clear. The spread widened by about $129/MWh on both links. Directlink transferred 9 MW more northward and QNI transferred 335 MW more. Higher Victorian evening wind likewise coincided with a 31 MW increase on Directlink and 383 MW on QNI. The forward settlement amount is a single NSW-to-Queensland pool. Its repetition beside each physical link must be counted once when valuing a unit. [1, 9]"),
      "VNI":("Victorian export availability and NSW import requirements leave different signatures on VNI. On days with higher Victorian evening generation availability, signed transfer towards NSW rose by 389 MW while the NSW premium narrowed by about $18/MWh. Higher NSW operational demand alone coincided with a wider premium and 47 MW less northbound flow. Operational demand and residual demand select different days because the latter subtracts available grid wind and solar. [1, 9]",
             "The renewable mix also matters. Higher Victorian midday wind coincided with 333 MW more northbound flow, whereas higher Victorian solar coincided with 130 MW less. Pooling wind and solar conceals that difference. Across the SA evening wind comparison, VNI carried 442 MW more northward. Victorian availability, SA conditions, NSW demand and the dated network equations all bear on whether the NSW premium can be earned on substantial transfer. [1, 9]"),
      "Heywood":("The largest measured Heywood response to the three combined drivers came during SA evening residual demand. With a 1,563 MW difference between high and low groups, westbound flow rose 362 MW and the SA premium rose $184.51/MWh. Forward pool income averaged $562 more per unit over the full day. These are means across 257 pairs and the payout covers the entire Victoria-to-SA settlement direction. [1]",
             "More available Victorian generation alone did little to raise evening westbound flow. The signed change was minus 10 MW. At midday, higher Victorian solar coincided with 120 MW more westbound flow, while higher Victorian wind coincided with only 5 MW more. On higher NSW evening wind days the SA premium widened despite a small decline in Heywood flow. Price separation provides limited evidence about Heywood utilisation without the simultaneous Victorian and NSW supply conditions. [1, 9]"),
      "Murraylink":("Murraylink provides a second physical observation of the Victoria to SA border. Higher SA evening residual demand coincided with 48 MW more westbound Murraylink flow against 362 MW more on Heywood. For SA operational demand alone the links even moved in different directions, with Murraylink down about 5 MW and Heywood up 83 MW. The same two regional prices can accompany materially different dispatch decisions on parallel routes. [1, 9]",
             "Murraylink’s midday change was larger in the Victorian solar comparison than in the wind comparison, at 64 MW and 8 MW respectively. Higher evening wind in NSW coincided with a modest 7 MW rise on Murraylink while Heywood moved slightly eastward. A unit holder receives the published share of pooled directional cash. Inferring an additional Murraylink entitlement from its distinct utilisation would overstate exposure. [1, 9]"),
      "Basslink":("Basslink links Tasmanian supply to the Victorian market. High Victorian evening residual demand coincided with 352 MW more flow towards Victoria and a $111.89/MWh wider Victorian premium. Higher SA wind produced the opposite association, with 286 MW less northbound flow and a roughly $95/MWh narrower premium. Mainland supply conditions can therefore distinguish Tasmanian export days even at the same season and southern grid configuration. [1]",
             "Available Tasmanian generation includes resources whose dispatch depends on offers and the value of stored energy. Higher aggregate availability coincided with 49 MW less northbound evening flow. The study cannot infer hydro release decisions from that association. The Tasmanian grid-solar comparison yielded no eligible pairs. Regulation also changes the meaning of cash observations. Only 17 of the 262 residual-demand pairs had matched forward settlement cash, so applying that cash difference to the merchant years would extend it beyond its evidence. [1, 9]"),
      "PEC":("Project EnergyConnect introduces a third path around NSW, Victoria and SA. NSW midday renewable availability can alter the incentive for westbound transfer, SA evening residual demand can draw on imports, and Victorian generation can change how the loop carries both. Commissioning limits changed over the 53 observed days. None of the eight driver comparisons produced eligible within-era pairs, including temperature and NSW generation availability. No empirical sensitivity per MW or degree can be inferred here. [1, 9]",
             "The observed clock profile still distinguishes operating states. In October, median midday NSW-to-SA flow was 15 MW and median evening flow was 56 MW in the reverse direction. Across the 18 testing days from 5 to 22 November, the corresponding medians were 232 MW westbound and 80 MW eastbound. These samples differ in dates, weather and commissioning state. Their difference cannot isolate a release of transfer capability. October settled income and the November loop-rule sensitivity retain separate accounting treatments. [5, 10]")}
    labels={"temperature":"Destination temperature","demand":"Destination operational demand","generation":"Source generation availability","wind":"Source wind availability","solar":"Source solar availability"}
    outages=_csv(ROOT/"reports/outage_risk_handbook_v2/evidence/nos_economic_effects.csv")
    units=_csv(ROOT/"reports/constraint_pressure_atlas_v2/evidence/duid_economic_influence.csv")
    profiles=_csv(folder/"link_clock_profiles.csv")
    matched=_csv(folder/"day_driver_shapes.csv")
    for link,(a,b) in LINKS.items():
        doc.section("link-"+link.lower(),f"{link} | {a} to {b}")
        doc.paragraph(text[link][0])
        if link=="PEC":
            windows=sorted(_csv(folder/"pec_commissioning_windows.csv"),key=lambda r:(r["first"],r["window"]!="Midday"))
            doc.table(["Operating window","Dates","Days","Median flow (MW)","Median SA less NSW ($/MWh)","Eastbound half-hours (%)"],
                      [[r["window"],r["first"]+" to "+r["last"],r["days"],_num(r["median_flow"],1),_num(r["median_spread"],2),_num(float(r["reverse_share"])*100,1)] for r in windows])
        else:
            doc.table(["Driver (high less low)","Window","Pairs","Driver change","Flow change (MW)","Spread change ($/MWh)","95% range for spread ($/MWh)"],
                      [[labels[r["driver"]],r["clock_window"],r["pairs"],_num(r["driver_difference"],1)+" "+r["driver_unit"] if int(r["pairs"]) else "n/a",_num(r["flow_delta_mw"],1),_num(r["spread_delta_aud_mwh"],2),(_num(r["spread_ci_lo"],2)+" to "+_num(r["spread_ci_hi"],2)) if int(r["pairs"]) else "n/a"] for r in rows if r["link"]==link])
        doc.paragraph(text[link][1])
        _clock_exhibits(doc,link,profiles,matched)
        families=[r for r in outages if r["link"]==link and r["direction"]=="forward" and r["tier"]=="supported"]
        if families:
            obs=max(families,key=lambda r:int(r["matched_hh"]))
            doc.paragraph(f"The earlier outage study supplies an independent network check. Its supported forward constraint family with the most matched half-hours was {obs['GENCONSETID']}, covering {_num(obs['matched_hh'])} half-hours across {obs['episodes']} episodes. The matched change in reported forward limit was {_num(obs['effect_capacity'],1)} MW and the spread difference was {_num(obs['spread_effect_aud'],2)} AUD/MWh. The limit measures the dispatch solution under the prevailing network conditions. The comparison includes other concurrent changes and cannot establish the price effect of removing the outage. [11]")
        ranked=[r for r in units if r["link"]==link and r["rank_rent_aud"]=="1"]
        if ranked:
            u=ranked[0]
            doc.paragraph(f"At unit level, {u['DUID']} ({u['tech']}) ranked first on this link in the constraint atlas when observed unit contributions were weighted by interregional rent. Its rank by total absolute MW contribution was {_num(u['rank_all_mw'])}. A unit can matter disproportionately when a network equation tightens during a valuable interval. This ranking identifies a generator to inspect in the dated equation and offer stack. It does not assign the unit a share of SRA income. [12]")


def _regional_reading(doc, folder, example):
    if not example or len(example.get("paths", [])) < 2:
        return
    doc.section("vni-case", "Two ways the same Victorian border can clear")
    paths=example["paths"][:2]
    doc.paragraph("The operating assumptions for 24 February 2025 admitted 82 historical matches. Of the 24 closest days, 16 formed the first group and eight the second. The table compares their representative days at identical clock times. Comparing the hours directly distinguishes a change in direction from a change in the timing of price separation. The example was selected after examining the historical groups. [7]")
    peaks=sorted({max(range(48),key=lambda k:abs(path["spread"][k])) for path in paths})
    doc.table(["Representative day","Interval ending (UTC+10)","VIC price ($/MWh)","NSW price ($/MWh)","NSW less VIC ($/MWh)","VIC to NSW flow (MW)"],
              [[path["date"],CLOCK[k],_num(path["prices"]["VIC"][k],2),_num(path["prices"]["NSW"][k],2),_num(path["spread"][k],2),_num(path["flows"]["VNI"][k])] for k in peaks for path in paths])
    doc.paragraph("At their respective peak absolute spreads, both representative days had southbound flow. The higher-priced region nevertheless changed sides between the two peaks. A signed half-hour flow and a signed half-hour spread are useful diagnostics, but the pair alone cannot identify a binding equation or establish which directional pool received cash. For that attribution, inspect the six native dispatch intervals, their setters and their settlement entries. [7]")
    doc.paragraph("The matched driver comparisons separate two commercially different Victorian export conditions. Higher NSW evening residual demand coincided with a wider evening spread and little extra transfer. Higher Victorian midday wind and solar availability coincided with about 318 MW more northbound transfer and $304 more forward cash per unit across the day. The estimated midday spread change was $20.45/MWh, with a paired 95% range from minus $38.78 to plus $58.89/MWh. In the second comparison the price response is uncertain even though the observed volume difference is large. Neither comparison holds offers and commitment fixed. [1]")
    rows={r["season"]:r for r in _csv(folder/"day_seasons.csv") if r["link"]=="VNI" and r["method"]=="network"}
    if rows:
        doc.section("seasons","The seasonal cost of getting the border wrong")
        doc.paragraph("A seasonal average can hide a change in which quantity is hardest to estimate. The table uses held-out VNI days and gives each day equal weight. The date bounds span the available observations for each season. Some seasons contain parts of two calendar years. [6]")
        order=[("MAM","Autumn"),("JJA","Winter"),("SON","Spring"),("DJF","Summer")]
        doc.table(["Australian season","Days","First evaluated","Last evaluated","Spread error ($/MWh)","Flow error (MW)","80% spread coverage (%)"],
                  [[name,r["days"],r["first_evaluation_day"],r["last_evaluation_day"],_num(r["spread_mae"],2),_num(r["flow_mae"]),_num(100*float(r["coverage"]),1)] for key,name in order if (r:=rows.get(key))])
        doc.paragraph("Summer had the largest spread error at $40.61/MWh, against $21.12/MWh in Autumn. Spring had the largest flow error at 348 MW, against 308 MW in Summer. The ranking depends on whether the decision requires the regional price difference or the volume available to earn it. The unequal counts and limited number of seasons prevent attributing the ranking to temperature alone. [6]")


def _quarter_reading(doc, folder):
    bridge=folder/"quarter_day_shape.json"
    if bridge.exists():
        bridge_values=json.loads(bridge.read_text("utf-8"))
        doc.section("quarter-bridge","From a conditional day to a quarter of unit income")
        doc.paragraph("A recurrent shape within a narrow set of operating conditions can still be rare across an entire quarter. For the first quarter of 2027, a separate QNI example identifies 24 historical member dates. Under neutral seasonal sampling they account for 5.70% of eligible days. Raising their assumed quarterly frequency to 11.40% changes which complete weeks enter the simulated quarter. The reweighting carries through the prices and flows in adjacent intervals and across the other regions. [8]")
        doc.paragraph("With the same eligible history and unit entitlements, estimated Queensland-to-NSW income rises from $17,296 to $20,608 per unit. The reverse direction falls from $23,326 to $22,239. The two changes have different magnitudes because the costly intervals, transferred volumes and directional entitlements differ. These are sensitivities to an assumed frequency. The historical auction test below measures how closely the model recovered realised payouts when that frequency was unknown. [3, 8]")


        supported=[r for r in bridge_values.get("directions",[]) if r.get("expected_aud_per_unit") is not None and r.get("same_support_neutral_aud_per_unit") is not None]
        if supported:
            fig=Figure(figsize=(8,3),dpi=110,layout="constrained")
            ax=fig.subplots()
            for j,row in enumerate(supported):
                for offset,key,color,label in [(-.18,"same_support_neutral_aud_per_unit","#a2bbc8","Historical weights"),(.18,"expected_aud_per_unit","#194f73","Higher QNI shape frequency")]:
                    value=float(row[key])
                    ax.barh(j+offset,value,height=.32,color=color,label=label if j==0 else None)
                    ax.text(value+350,j+offset,f"{value:,.0f}",va="center",fontsize=9)
            ax.set_yticks(range(len(supported)),[r["direction"][:3]+" to "+r["direction"][3:] for r in supported])
            ax.set_xlabel("Expected gross payout (AUD/unit)")
            ax.set_xlim(0,max(max(r["expected_aud_per_unit"],r["same_support_neutral_aud_per_unit"]) for r in supported)*1.22)
            ax.legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False)
            doc.figure(fig,"One QNI operating view changes the two unit values in opposite directions","First quarter of 2027 · same eligible historical blocks · assumed day-group frequency rises from 5.70% to 11.40%.")
    directions=[r for r in _csv(folder/"quarter_benchmark_scores.csv") if r["direction"]!="all" and r["baseline"]=="prior_tranche_clearing" and r["horizon"]=="all"]
    if directions:
        doc.section("unit-risk","Where the historical valuation missed")
        doc.paragraph("Repeated tranches for a delivery quarter ultimately settle against the same directional payout. The 438 observations therefore contain fewer independent outcomes than their count suggests. The scorecard below compares each direction with its own preceding tranche on the same observations. Mean signed error retains the direction of the miss. Mean absolute error measures its size. [3]")
        pair_names={a+b:f"{a} to {b}" for source,sink in LINKS.values() for a,b in ((source,sink),(sink,source))}
        doc.table(["Direction","Tranche observations","Model absolute error ($/unit)","Prior clearing absolute error ($/unit)","Model signed error ($/unit)","P10 to P90 coverage (%)"],
                  [[pair_names[r["direction"]],r["auctions"],_num(r["model_mae"]),_num(r["baseline_mae"]),_num(r["mean_error"]),_num(100*float(r["p10_p90_coverage"]),1)] for r in directions])
        fig=Figure(figsize=(9,3.8),dpi=110,layout="constrained")
        ax=fig.subplots()
        labels=[pair_names[r["direction"]] for r in directions]
        for j,r in enumerate(directions):
            values=[float(r["baseline_mae"]),float(r["model_mae"])]
            ax.plot(values,[j,j],color="#aebfc9",lw=2)
            for k,(value,color) in enumerate(zip(values,["#b38339","#244e78"])):
                ax.scatter(value,j,color=color,s=30,label=["Prior clearing","Historical model"][k] if j==0 else None)
        ax.set_yticks(range(len(labels)),labels)
        ax.set_xlabel("Mean absolute error (AUD/unit)")
        ax.legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False)
        ax.set_xlim(left=0)
        doc.figure(fig,"Valuation error by settlement direction","AUD per unit · 11 delivery quarters · matched tranche observations [3]")
        doc.paragraph("Across all directions, the model’s nominal 80% interval contained 34.5% of settled payouts. Drawing more paths from the same weeks would improve numerical precision under those weights. It would leave the historical range of scarcity events and network configurations unchanged. A scenario value can quantify the exposure to a specified operating view even when the probability assigned to that view remains poorly measured. [3, 8]")


def _daily_scores(doc, day):
    doc.section("validation", "How well do regional conditions explain later days?")
    doc.paragraph("Evaluate an operating day against earlier eligible history. The seasonal clock profile establishes how much the delivery period alone explains. A condition match earns its place when it improves on that reference on identical days, especially during separation or scarce supply. Accuracy on an ordinary afternoon carries little information about whether NSW can import through a high-price event.")
    rows = day.get("scores", [])
    if rows:
        interval = f" from {day['first_test_day']} to {day['last_test_day']}" if day.get("first_test_day") and day.get("last_test_day") else ""
        doc.paragraph(f"The daily panel covers {day.get('first_day', '')} through {day.get('last_day', '')}. The primary scorecard covers {_num(day.get('test_days'))} later evaluation days{interval}. It compares a seasonal clock reference, both border regions, all five regions and the five-region model with outage-set overlap. Candidate counts, interval adjustments and scarcity thresholds are fitted before evaluation. Boundary-crossing outage episodes are purged. The table scores pointwise summaries of each donor set. The explorer displays complete representative trajectories. The later-era transfer test is reported separately.")
        doc.table(["Physical link", "Method", "Days", "Spread MAE ($/MWh)", "Flow MAE (MW)", "Flow MAE in high spreads (MW)", "80% spread coverage (%)"],
                  [[r.get("link", ""), r.get("method", "").replace("_", " "), _num(r.get("days")), _num(r.get("spread_mae"), 2), _num(r.get("flow_mae"), 1), _num(r.get("flow_mae_high_spread"), 1),
                    _num(100 * r["coverage"], 1) if isinstance(r.get("coverage"), (int, float)) else "n/a"] for r in rows])
    comparisons = day.get("comparisons", [])
    if comparisons:
        clear_wins = [r["link"] for r in comparisons if r["p975"] < 0]
        clear_losses = [r["link"] for r in comparisons if r["p025"] > 0]
        doc.paragraph("The paired week-block bootstrap measures the change in spread MAE when all five regions enter the match. A negative number favours the full network. "
                      + ("The interval lies wholly below zero for " + ", ".join(clear_wins) + ". " if clear_wins else "No link has a paired interval wholly below zero. ")
                      + ("The interval lies wholly above zero for " + ", ".join(clear_losses) + "." if clear_losses else "No link has a paired interval wholly above zero."))
        doc.table(["Physical link", "Paired days", "Network less border MAE ($/MWh)", "95% paired interval ($/MWh)"],
                  [[r["link"], _num(r["days"]), _num(r["network_minus_border_spread_mae"], 2), _num(r["p025"], 2) + " to " + _num(r["p975"], 2)] for r in comparisons])
    changed = day.get("transfer", [])
    if changed:
        doc.paragraph("The commissioning-era check compares same-grid and older-grid donors on later dates where both are available. The test explicitly measures whether borrowing an old physical configuration changes the answer. The table focuses on VNI and PEC; the complete transfer scorecard covers the other links and directional limits.")
        doc.table(["Link", "Configuration", "Donor pool", "Days", "Flow MAE (MW)", "Spread MAE ($/MWh)"],
                  [[r["link"], GRIDS.get(r["grid"], r["grid"]), r["method"].replace("_", " "), _num(r["days"]), _num(r["flow_mae"], 1), _num(r["spread_mae"], 2)]
                   for r in changed if r["link"] in ("VNI", "PEC") and r["method"] in ("same_grid", "older_grid")])
    doc.paragraph("Future realised regional conditions enter this experiment as analyst inputs. A forecast made before delivery needs the contemporaneously issued input and its actual receipt time. The earlier six-link conditional study recorded zero complete historically receipt-verified rows. The results here describe retrospective conditional performance.")


def _benchmarks(doc, folder):
    summary = folder / "day_benchmarks.json"
    if not summary.is_file():
        return
    evidence = json.loads(summary.read_text("utf-8"))
    rows = _csv(folder / "day_benchmarks.csv")
    doc.section("operational-comparisons", "How do day shapes compare with persistence and AEMO predispatch?")
    doc.paragraph("The model gets the stated day’s realised fundamentals. The persistence reference repeats yesterday’s observed flow and price spread at the same 48 half-hour endings. The AEMO reference comes from the latest complete eligible predispatch run before midnight NEM time, identified by its original data-file creation time plus a one-minute publication proxy. One run supplies all regional prices and link flows. The last previous-day settlement interval also ends at midnight. Neither benchmark has measured historical receipt evidence.")
    doc.paragraph("An evaluation day contributes only when the compared series cover the same delivery intervals, 00:30 through 24:00. Flow and spread errors are scored against the same native five-minute observations aggregated to half-hours. The wider persistence sample and the smaller three-way sample answer different questions. A skill advantage for the conditional model measures the value of knowing the operating conditions as well as its modelling method.")
    doc.paragraph(f"The archive search covered {_num(evidence['evaluation_days'])} distinct evaluation days and {_num(evidence['evaluation_link_days'])} link-days. It returned a complete matching AEMO run for {_num(evidence['complete_aemo_days'])} days. The search found no earlier retained run on {_num(evidence.get('coverage_status', {}).get('no_retained_pre_origin_run', 0))} dates. The vintage audit lists each issue time, archive member, sequence and source hash.")
    broad = [r for r in rows if r["method"]=="network" and r["sample"]=="all_days_with_persistence" and r["benchmark"]=="previous_day"]
    if broad:
        flow_wins = [r["link"] for r in broad if float(r["flow_skill_pct"]) > 0]
        spread_wins = [r["link"] for r in broad if float(r["spread_skill_pct"]) > 0]
        doc.paragraph(f"Across the full prior-day comparison, the five-region model reduces spread MAE on {len(spread_wins)} of {len(broad)} links. It reduces signed-flow MAE on {', '.join(flow_wins) if flow_wins else 'no included link'}. The physical and price outcomes therefore warrant separate model choices.")
        doc.table(["Link", "Matching days", "First day", "Last day", "Flow MAE · model / prior day (MW)", "Spread MAE · model / prior day ($/MWh)"],
                  [[r["link"],_num(r["days"]),r["first_day"],r["last_day"],
                    _num(r["model_flow_mae_mw"],1)+" / "+_num(r["benchmark_flow_mae_mw"],1),
                    _num(r["model_spread_mae_aud_mwh"],2)+" / "+_num(r["benchmark_spread_mae_aud_mwh"],2)] for r in broad])
    tri = {}
    for r in rows:
        if r["sample"]=="same_days_all_three" and r["method"]=="network":
            tri.setdefault(r["link"],{})[r["benchmark"]] = r
    paired = [(link, group["previous_day"], group["aemo_predispatch"]) for link, group in tri.items() if group.keys() >= {"previous_day","aemo_predispatch"}]
    if paired:
        flow_wins = [link for link,_,a in paired if float(a["model_flow_mae_mw"])<float(a["benchmark_flow_mae_mw"])]
        spread_wins = [link for link,_,a in paired if float(a["model_spread_mae_aud_mwh"])<float(a["benchmark_spread_mae_aud_mwh"])]
        doc.paragraph(f"Across the {len(paired)} eligible physical links, the five-region model achieved lower flow MAE than AEMO on {len(flow_wins)} and lower spread MAE on {len(spread_wins)}. Parallel assets on the same border share the regional spread outcome. The count of links is descriptive and does not represent independent statistical tests.")
        doc.table(["Link", "Three-way dates", "Days / half-hours", "Flow MAE · model / prior day / AEMO (MW)", "Spread MAE · model / prior day / AEMO ($/MWh)"],
                  [[link, a["first_day"]+" to "+a["last_day"], _num(a["days"])+" / "+_num(a["half_hours"]),
                    " / ".join(_num(v,1) for v in [a["model_flow_mae_mw"],p["benchmark_flow_mae_mw"],a["benchmark_flow_mae_mw"]]),
                    " / ".join(_num(v,2) for v in [a["model_spread_mae_aud_mwh"],p["benchmark_spread_mae_aud_mwh"],a["benchmark_spread_mae_aud_mwh"]])]
                   for link,p,a in paired])
        fig=Figure(figsize=(9,5),dpi=110,layout="constrained")
        axes=fig.subplots(2,1)
        for ax,key,unit in zip(axes,("flow_mae_mw","spread_mae_aud_mwh"),("Flow error (MW)","Spread error (AUD/MWh)")):
            x=list(range(len(paired)))
            for offset,prefix,label,color in [(-.19,"model_","Conditional analogue","#164c71"),(.19,"benchmark_","AEMO predispatch","#ae6726")]:
                ax.bar([v+offset for v in x],[float(a[prefix+key]) for link,p,a in paired],width=.36,label=label,color=color)
            ax.set_xticks(x,[link for link,p,a in paired],rotation=25,ha="right")
            ax.set_ylabel(unit)
        axes[0].legend(loc="lower center",bbox_to_anchor=(.5,1),ncol=2,frameon=False)
        doc.figure(fig,"Which method had the smaller flow and spread errors?","121 matched delivery days · 2 March to 30 June 2026. Shorter bars indicate smaller mean absolute error. The analogue conditions on realised regional inputs.")
        example = next((r for r in paired if r[0]=="VNI"), paired[0])
        link,p,a = example
        doc.paragraph(f"On {a['days']} common {link} days, the five-region model had {_num(a['model_flow_mae_mw'],1)} MW flow MAE against {_num(a['benchmark_flow_mae_mw'],1)} MW for AEMO and {_num(p['benchmark_flow_mae_mw'],1)} MW for persistence. Its spread error was AUD {_num(a['model_spread_mae_aud_mwh'],2)}/MWh, compared with AUD {_num(a['benchmark_spread_mae_aud_mwh'],2)}/MWh for the same predispatch runs. These are matched historical delivery dates. Archived run availability limits seasonal generalisation.")
    else:
        doc.paragraph("The archived runs produced no eligible whole-day three-way comparison. The evidence records attempted coverage; the AEMO cells remain unavailable.")


def _northern(doc, folder):
    catalog_file = folder / "day_northern_catalog.json"
    days = _csv(folder / "day_northern_states.csv")
    measured = _csv(folder / "day_northern_transfer.csv")
    if not days and not measured:
        return
    doc.section("qni", "Does a QNI operating state transfer across southern grid changes?")
    if days:
        catalog = json.loads(catalog_file.read_text("utf-8")) if catalog_file.exists() else {}
        labels = {r["id"]:r["label"] for r in catalog.get("states", [])}
        by_state = {}
        for row in days:
            by_state.setdefault(row["state"], []).append(row)
        unknown = len(by_state.get("unknown", []))
        mixed = len(by_state.get("mixed", []))
        doc.paragraph(f"The northern-state register spans {min(r['date'] for r in days)} through {max(r['date'] for r in days)}. Among {_num(len(days))} calendar days, {_num(unknown)} have unknown coverage and {_num(mixed)} change configuration within the day. Exact-state comparisons require a homogeneous observed configuration. The state identifies the active test or operating equations in each direction. The MW number in a test name describes the control; actual transfer and AEMO’s reported dispatch limit can both differ.")
        doc.paragraph("QNI northbound and southbound controls can operate together. Treat the combined state as one observation when pairing donors across southern grid changes. The register uses retained invocation records and covered native intervals. An eq_ entry identifies an observed equation without complete dated evidence for its named set and coefficients. A zero marginal value can occur while an equation is active, so economic binding and activation carry separate meanings.")
        doc.table(["QNI operating state", "Coverage class", "First recorded day", "Last recorded day", "Days"],
                  [[labels.get(key, key), ", ".join(sorted({r["coverage_class"] for r in group})), min(r["date"] for r in group), max(r["date"] for r in group), _num(len(group))]
                   for key, group in sorted(by_state.items(), key=lambda item: -len(item[1]))])
        commissioning = [r for r in days if r["date"] >= "2026-10-01"]
        if commissioning:
            complete = sum(int(r["native_intervals"]) == 288 for r in commissioning)
            frequent = max((key for key in by_state if key not in {"unknown","mixed"}), key=lambda k:sum(r["state"]==k for r in commissioning), default="")
            count = sum(r["state"] == frequent for r in commissioning)
            mixed_recent = sum(r["state"] == "mixed" for r in commissioning)
            doc.paragraph(f"From {commissioning[0]['date']} to {commissioning[-1]['date']}, {complete} of {len(commissioning)} days have complete native dispatch-equation coverage. On {count} of these calendar days the homogeneous signature was {frequent}. On {mixed_recent} days the QNI state changed within the day. This distinction survives even when the southern link is in a single commissioning phase.")
    donors = _csv(folder / "day_northern_donors.csv")
    if donors:
        groups = {}
        for row in donors:
            if row["link"] == "QNI":
                groups.setdefault(row["grid"],[]).append(row)
        doc.paragraph("An older grid can have many seasonal donors yet very few days with the requested QNI controls. The eligibility counts below start from complete five-region days, require earlier observations within the seasonal window and count target dates with five donors in each specified class. The source-day screen is shared by QNI and Directlink. The subsequent evaluation also removes shared outage episodes for each physical link.")
        doc.table(["Southern configuration", "Target dates", "First target", "Last target", "≥5 older-grid donors, any QNI", "≥5 older-grid donors, same QNI", "≥5 in both grids, same QNI"],
                  [[GRIDS.get(grid,grid), _num(len(items)), min(r["date"] for r in items), max(r["date"] for r in items),
                    _num(sum(int(r["all_prior_other_grid_days"])>=5 for r in items)),
                    _num(sum(int(r["compatible_prior_other_grid_days"])>=5 for r in items)),
                    _num(sum(min(int(r["compatible_prior_other_grid_days"]),int(r["compatible_prior_same_grid_days"]))>=5 for r in items))]
                   for grid,items in groups.items()])
    if measured:
        doc.paragraph("Starting 1 July 2026, each QNI or Directlink target day must have at least five earlier donors in its own southern grid and at least five from earlier southern grids, all with the same known northern state. The evaluation day and shared outage episodes are excluded. All three methods then predict the same eligible days. Differences between same-grid methods measure the effect of requiring the northern state. Differences between same-north methods measure the cost or benefit of borrowing an earlier southern grid.")
        doc.table(["Physical link", "Southern configuration", "Donor method", "First evaluated", "Last evaluated", "Target days", "Flow MAE (MW)", "Spread MAE ($/MWh)"],
                  [[r["link"], GRIDS.get(r["grid"],r["grid"]), r["method"].replace("_", " "), r["first_day"], r["last_day"], _num(r["days"]), _num(r["flow_mae"],1), _num(r["spread_mae"],2)]
                   for r in measured])
        groups = {}
        for row in measured:
            groups.setdefault((row["link"],row["grid"]),{})[row["method"]] = row
        # The longest paired QNI configuration gives a stable, identifiable example.
        qni = [(grid, models) for (link,grid),models in groups.items() if link=="QNI" and
               {"same_grid_any_north","same_grid_same_north","older_grid_same_north"}.issubset(models)]
        if qni:
            grid, models = max(qni, key=lambda pair: int(pair[1]["same_grid_same_north"]["days"]))
            own = models["same_grid_same_north"]
            other, any_state = models["older_grid_same_north"], models["same_grid_any_north"]
            doc.paragraph(f"The largest paired QNI sample covers {own['days']} target days in {GRIDS.get(grid,grid)}. Flow MAE was {_num(any_state['flow_mae'],1)} MW with any northern state and {_num(own['flow_mae'],1)} MW when matching both configurations. Holding the northern state fixed while borrowing an earlier southern grid produced {_num(other['flow_mae'],1)} MW flow MAE and AUD {_num(other['spread_mae'],2)}/MWh spread MAE, against AUD {_num(own['spread_mae'],2)}/MWh on the same grid. Eligibility conditions restrict this result to dates with historical support on both sides of the change.")
    elif (folder / "day_northern_transfer.csv").is_file():
        doc.paragraph("No evaluation day had five earlier donors in both the chosen and an earlier southern grid with the same homogeneous QNI state after seasonal and outage-episode matching. A controlled transfer error could not be estimated.")


def _mechanics(doc, replay):
    doc.section("mechanics", "What changes when a unit becomes unavailable?")
    doc.paragraph("The historical replay varies generator availability, fixed dispatch or storage energy at a single five-minute interval. The solver holds the historical network case and bids as specified, recomputes feasible transfers and estimates changes in regional prices. Check its unedited case against observed prices and free-flow links before interpreting an intervention. A hypothetical NSW–SA allowance tests transfer sensitivity under the selected equations.")
    cases = replay.get("cases", [])
    if not cases:
        doc.paragraph("The cached report inputs contain no replay cases.")
        return
    if replay.get("limits"):
        doc.paragraph(str(replay["limits"]))
    doc.table(["Five-minute interval ending", "Active equations", "Maximum price error ($/MWh)", "Maximum free-flow error (MW)", "Baseline gate"],
              [[c.get("interval_end", c.get("case_id")), _num(c.get("active_equations")), _num(c.get("price_max_error"), 2), _num(c.get("flow_max_error"), 2),
                "Passed" if c.get("gate_pass") else "Failed"] for c in cases])
    candidates = [(c, s) for c in cases if c.get("gate_pass") for s in c.get("scenarios", [])
                  if s.get("controls") and s.get("status") == "conditional_replay" and s.get("delta_flows")]
    if candidates:
        case, result = max(candidates, key=lambda pair: max(abs(v) for v in pair[1]["delta_flows"].values()))
        doc.paragraph(f"Among the gate-passing unit interventions, the largest absolute change on a single link occurred for {result['label']} at {case['interval_end']}. The table gives the same solved change across every reported link. This comparison selects the example after observing its result.")
        doc.table(["Interconnector", "Scenario flow (MW)", "Change from replayed base (MW)"],
                  [[k, _num(result["flows"].get(k), 2), _num(v, 2)] for k, v in result["delta_flows"].items()])
    else:
        doc.paragraph("The available cases do not provide a gate-passing unit intervention with a solved flow response.")


def _diurnal(doc):
    rows = [r for r in _csv(PRIOR / "diurnal_regime_summary.csv") if r["season"] == "All seasons"]
    if not rows:
        return
    doc.section("clock", "When do directional residues accrue?")
    doc.paragraph("Trading direction and clock time change which intervals carry settlement dollars. The historical v3 ledger groups gross directional residues into three operating blocks. Their durations differ, so dollar shares describe contributions to the pool. Dollars per exposed hour would answer a separate question.")
    blocks = ["Solar Midday (09:00-15:00)", "Evening Ramp (16:00-21:00)", "Overnight & Shoulder (22:00-08:00)"]
    data = {code: {r["block"]: float(r["residue_share_pct"]) for r in rows if r["direction"] == code} for code in dict.fromkeys(r["direction"] for r in rows)}
    data = {d: v for d, v in data.items() if all(b in v for b in blocks)}
    if not data:
        return
    fig = Figure(figsize=(10, 3.7), dpi=105, layout="constrained")
    ax = fig.subplots()
    bottom = [0.] * len(data)
    for b, label, colour in zip(blocks, ["Solar midday", "Evening ramp", "Overnight and shoulder"], ["#d2a356", "#8370b4", "#5696b9"]):
        values = [group[b] for group in data.values()]
        ax.bar(list(data), values, bottom=bottom, color=colour, width=.62, label=label)
        bottom = [a + v for a, v in zip(bottom, values)]
    ax.set_ylim(0, 100)
    ax.set_ylabel("Share of pool (%)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, fontsize=9)
    doc.figure(fig, "Gross historical residue share by operating block and SRA direction",
               "Source: retained interregional valuation v3 diurnal ledger. Shares are calculated within each settlement direction.")
    doc.table(["Direction", "Solar midday (%)", "Evening ramp (%)", "Overnight and shoulder (%)"],
              [[d, *[_num(values[b], 1) for b in blocks]] for d, values in data.items()])


def _valuation(doc, quarter, folder):
    doc.section("valuation", "What the physical view changes per SRA unit")
    panel = quarter.get("source_panel", {})
    doc.paragraph(f"The settlement sample contains {_num(panel.get('complete_days'))} complete days between {panel.get('first_complete_day', 'unavailable')} and {panel.get('last_complete_day', 'unavailable')}. Reweighting coherent seven-day blocks changes the frequency of joint price, flow and scarcity outcomes. The paths preserve the observed relationship between flow and spread during expensive intervals. The applicable directional pool and unit proportion convert these outcomes into gross dollars per unit.")
    doc.paragraph("QNI and Directlink contribute to a shared NSW–Queensland settlement direction. Heywood and Murraylink do the same for Victoria–South Australia. A loss-adjusted price spread can coexist with tight headroom, reversed flow or scarcity at both ends. Settle the native five-minute observations before adding up dollars across the day and quarter.")
    records = _csv(folder / "quarter_scenarios.csv")
    samples = [r for r in records if r.get("direction") in ("VICNSW", "QLDNSW") and r.get("expected_aud_per_unit") and r.get("view")]
    if samples:
        doc.paragraph("The examples below compare the chosen view with neutral weights on exactly its available history. A view that requires a measured driver can have fewer source seasons than unconditional climatology. The same-support column isolates reweighting from that change in history.")
        doc.table(["Quarter", "Direction", "Operating view", "Source days", "Neutral on same support ($/unit)", "Scenario mean ($/unit)", "P10–P90 ($/unit)"],
                  [[r["quarter"], r["direction"], r["view"], r["source_days"], _num(r["same_support_neutral_aud_per_unit"]), _num(r["expected_aud_per_unit"]),
                    _num(r["p10"]) + " – " + _num(r["p90"])] for r in samples])
    benchmarks = [r for r in _csv(folder / "quarter_benchmark_scores.csv") if r["direction"] == r["horizon"] == "all"]
    if benchmarks:
        ref = next((r for r in benchmarks if r["baseline"] == "prior_tranche_clearing"), benchmarks[0])
        doc.paragraph(f"Across {_num(ref['auctions'])} matched auction-direction observations and {_num(ref['delivery_quarters'])} delivery quarters, the historical block model had mean absolute error of AUD {_num(ref['model_mae'])} per unit. The {ref['baseline'].replace('_',' ')} benchmark had error of AUD {_num(ref['baseline_mae'])}. Its nominal 80% model interval contained {_num(float(ref['p10_p90_coverage']) * 100, 1)}% of realised payouts. The interval missed more payouts than its nominal range implies.")
        doc.table(["Benchmark", "Matched observations", "Model MAE ($/unit)", "Benchmark MAE ($/unit)", "Skill (%)"],
                  [[r["baseline"].replace("_", " "), r["auctions"], _num(r["model_mae"]), _num(r["baseline_mae"]), _num(100 * float(r["mae_skill"]), 1)] for r in benchmarks])
    doc.paragraph("The prior tranche clearing price is available before the next auction. The current clearing price is an ex-post reference. Complete source quarters end at least 28 days before the valuation date, and the ledger contains the latest revised observations. Historical receipt times, market-implied base/cap calibration and a prospective trading evaluation remain open.")
    regulated = [r for r in _csv(folder / "quarter_regulated_q3_settlement.csv") if r.get("direction") in ("VICTAS", "TASVIC")]
    if regulated:
        doc.table(["First full regulated Basslink quarter", "Direction", "Settled intervals", "Gross settled AUD/unit"],
                  [[r["quarter"], r["direction"], _num(r["observed_intervals"]), _num(r["gross_settled_aud_per_unit"], 2)] for r in regulated])
    new_scores = [r for r in _csv(folder / "quarter_q3_auction_scores.csv") if r["direction"] == r["horizon"] == "all" and r["baseline"] == "prior_tranche_clearing"]
    if new_scores:
        r = new_scores[0]
        doc.paragraph(f"The separate 2026 Q3 replay added {_num(r['auctions'])} matched auction observations from one delivery quarter. Model MAE was AUD {_num(r['model_mae'])}/unit against AUD {_num(r['baseline_mae'])}/unit for the prior tranche clearing.")
    doc.paragraph("The southern loop, EnergyConnect commissioning and Basslink regulation change which historical periods support a settlement result. Unsupported directions retain their reason. Fixed-dispatch loop sensitivities hold historical price and flow assumptions fixed, including assumed PEC transfer. They describe a settlement rule counterfactual.")
    bridge = folder / "quarter_day_shape.json"
    if bridge.is_file():
        shape = json.loads(bridge.read_text("utf-8"))
        for group in shape.get("day_group_frequencies", []):
            doc.paragraph(f"The {shape.get('model_link', '')} bridge carries {int(group['eligible_members'])} observed member dates from the daily model into {shape['quarter']}. Those dates account for {_num(group['base_frequency']*100, 2)}% of eligible seasonal days under neutral weights. The analyst specifies {_num(group['target_frequency']*100, 2)}% and the block weighting achieves {_num(group['achieved_frequency']*100, 2)}%. The shape’s frequency among nearest neighbours answers a different question from its assumed quarter-wide frequency.")
        doc.table(["Direction", "Neutral on same history ($/unit)", "Selected shape weights ($/unit)", "P10–P90 ($/unit)"],
                  [[r["direction"], _num(r.get("same_support_neutral_aud_per_unit")), _num(r.get("expected_aud_per_unit")), _num(r.get("p10"))+" – "+_num(r.get("p90"))]
                   for r in shape.get("directions", []) if r.get("expected_aud_per_unit") is not None])
    native = folder / "quarter_commissioning_stress.json"
    if native.is_file():
        stress = json.loads(native.read_text("utf-8"))
        doc.paragraph(f"The separate commissioning stress repeats complete observed weeks from {stress.get('first_source_day')} through {stress.get('last_source_day')}. This covers {_num(stress.get('eligible_days'))} qualifying days and {_num(stress.get('blocks'))} overlapping blocks. Applying the observed prices, metered transfers and loss shares across {stress.get('quarter')} produces a conditional stress value for each eligible direction. The short sample and overlap can make its payout range narrow. The seasonal probability of this commissioning state remains unknown.")
        doc.table(["Direction", "Commissioning stress mean ($/unit)", "P10–P90 ($/unit)"],
                  [[r["direction"], _num(r.get("expected_aud_per_unit")), _num(r.get("p10"))+" – "+_num(r.get("p90"))]
                   for r in stress.get("directions",[])])


def render_reports(output_dir=REPORT, evidence=None):
    """Rebuild from cached evidence without collecting data, fitting models or running dispatch."""
    output_dir = Path(output_dir)
    folder = output_dir / "evidence"
    if evidence is None:
        evidence = {k: json.loads((folder / name).read_text("utf-8")) for k, name in INPUTS.items()}
    day, quarter, replay = (evidence.get(k, {}) for k in INPUTS)
    example = day.get("example")
    if not example and (folder / "day_example.json").is_file():
        example = json.loads((folder / "day_example.json").read_text("utf-8"))
    cases = replay.get("cases", [])
    doc = _Document(output_dir)
    title = "The conditions behind congestion"
    dek = "How regional fuel costs, offers and transfer conditions shape the cash earned by a quarterly settlement residue unit and its regional cap hedge."
    doc.html.append(f'<header class="masthead"><div class="brand"><strong>Interflow</strong><span>Electricity market research</span></div><div class="dateline">Australian National Electricity Market<br>8 December 2026</div></header>'
                    f'<header class="hero-band"><h1>{title}</h1><p>{dek}</p></header>')
    doc.md.extend(["# " + title, dek])
    doc.md.append('Read each direction in five steps. Regional offers and residual demand establish the incentive to exchange. Releasing a specified bound in a dated dispatch case estimates the incremental transfer. Signed limits and headroom describe the feasible dispatch. Directional setters and shadow prices identify economic pressure. Joint five-minute prices and flows determine the cash available to each instrument. For a delivery quarter, compare coherent scenarios and apply the dated entitlement to each pool. [Directional evidence and replication results](../nem_congestion_drivers_and_attribution_v2/NEM_Congestion_Drivers_and_SRA_Attribution_v2.md).')
    doc.html.append('<p>Read each direction in five steps. Regional offers and residual demand establish the incentive to exchange. Releasing a specified bound in a dated dispatch case estimates the incremental transfer. Signed limits and headroom describe the feasible dispatch. Directional setters and shadow prices identify economic pressure. Joint five-minute prices and flows determine the cash available to each instrument. For a delivery quarter, compare coherent scenarios and apply the dated entitlement to each pool. <a href="../nem_congestion_drivers_and_attribution_v2/NEM_Congestion_Drivers_and_SRA_Attribution_v2.html">Directional evidence and replication results</a>.</p>')
    metrics = [("Operating-day panel", _num(day.get("days")), "Complete five-region paths"), ("Replay checks passed", f"{sum(bool(c.get('gate_pass')) for c in cases)}/{len(cases)}", "Historical five-minute cases"), ("Quarterly market panel", _num(quarter.get("source_panel", {}).get("complete_days")), "Complete historical days"), ("Simulation length", _num(quarter.get("block_days")) + " days", "Joint historical blocks")]
    doc.html.append('<div class="metrics">' + "".join(theme.metric(*m) for m in metrics) + "</div>")
    doc.md.append(" · ".join(f"{m[0]} **{m[1]}**" for m in metrics))
    if example and folder.joinpath("quarter_benchmark_scores.csv").exists():
        findings = [
            "On 261 matched pairs of days, higher NSW evening residual demand coincided with an extra 30 MW flowing from Victoria to NSW and a $54.40/MWh wider evening spread. Forward unit income over the whole day fell by $11.55 on average. [1]",
            "On 121 matched days, VNI flow error averaged 238 MW for AEMO predispatch and 310 MW for the five-region analogue. Spread error averaged $20.55/MWh and $19.05/MWh respectively. The analogue had access to realised regional conditions. [2]",
            "Across 438 tranche-direction observations in 11 delivery quarters, the block model missed gross payout by $10,123 per unit on average. The preceding tranche price missed by $7,389. [3]",
        ]
        if (folder/"quarter_ahead_hedges.csv").exists():
            findings.extend([
                "NSW-only cap events earned 41.2% of Queensland-to-NSW residue and 11.2% of Victoria-to-NSW residue across 19 pre-loop quarters. [16]",
                "Across ten later quarters, the cap-difference hedge reduced mean absolute cash mismatch by A$3,588 per Queensland-to-NSW unit and increased it by A$3,143 per Victoria-to-NSW unit. [16]",
            ])
        doc.html.append('<section class="front"><div><h2>Principal findings</h2><ul>'+''.join('<li>'+escape(v)+'</li>' for v in findings)+'</ul></div><aside class="research-note"><h3>Measurement basis</h3><p>Five-minute dispatch and settlement. Half-hour operating profiles. Fixed UTC+10. All dollar amounts in Australian dollars.</p></aside></section>')
        doc.md.extend(["## Principal findings", "\n".join("- "+v for v in findings)])
    body_start=len(doc.html)
    doc.section("settlement-chain","The interval that earns the residue")
    doc.paragraph("An SRA unit gives its holder a share of settlement residue in a specified direction and delivery quarter. When NSW demand rises, Victorian generation can supply some of the increase if offers, losses and the active network equations permit it. The Victorian and NSW reference prices can separate as additional transfer becomes more costly or a constraint binds. The cash attached to that separation depends on how much energy crosses during those same five minutes. [4]")
    doc.paragraph("Consider a lossless illustration. In one five-minute interval, 600 MW flows towards the higher-priced region across a $10/MWh spread. In the next interval the spread rises to $100/MWh and transfer falls to 60 MW. Each interval contributes $500, for a total of $1,000. Multiplying the average transfer of 330 MW by the average spread of $55/MWh over ten minutes gives $3,025. The averaging discards the coincidence of restricted volume and high prices. In the historical analysis the settlement ledger supplies the actual directional cash, including the applicable loss and allocation treatment. [3, 4]")
    _daily(doc, day, example)
    _driver_contrasts(doc, folder)
    _link_chapters(doc, folder)
    _regional_reading(doc, folder, example)
    _daily_scores(doc, day)
    _benchmarks(doc, folder)
    _northern(doc, folder)
    _mechanics(doc, replay)
    _diurnal(doc)
    _valuation(doc, quarter, folder)
    _quarter_reading(doc, folder)
    if (folder/"quarter_ahead_hedges.csv").exists():
        render_macro(doc, folder)
    doc.section("sources", "Source records, methods and downloadable evidence")
    doc.paragraph("The operating-day panel combines retained AEMO regional dispatch solutions, five-minute prices and physical link records with regional weather. Physical intervention records and pricing-run observations follow their respective source conventions. Reported directional limits are dispatch-solution outputs. Negative directional limits can express a required flow in the opposite direction. A complete half-hour retains the six underlying five-minute intervals and fixed NEM clock.")
    doc.paragraph("Cross-regional analogues build on the six-link diurnal and conditional-regime studies. Dated equation evidence comes from the two-year constraint studies, NOS outage families and RHS replay work. The SRA ledger, directional unit mapping and cash benchmarks come from interregional valuation v3. The standalone report embeds its charts and tables. The evidence package alongside it contains the underlying machine-readable records.")
    official="https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction"
    published="https://github.com/wingfundie/cross_regional_forecast/blob/0deb81b8fc0c81c313a696713138a341a205fd3e/reports/"
    for label,href in [
        ("[13] Station procurement review, delivered coal cost scenarios and source register, September 2026", "../../station_modelling/README.md"),
        ("[14] AEMO, Quarterly Energy Dynamics Q1 2026, east coast wholesale gas prices", "https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q1-2026.pdf#page=50"),
        ("[15] Generation offer reconstruction and portfolio case evidence, 10 October 2026", "../../rebid_mistress/RESULTS_SUMMARY.md"),
        ("[16] Quarter-ahead attribution, hedge methods and reproduction handoff", "../../execution/congestion_drivers/HANDOFF.md"),
        ("[17] ASX Australian electricity contracts and regional cap specifications", "https://www.asx.com.au/markets/trade-our-derivatives-market/overview/commodity-derivatives/energy-derivatives/electricity"),
        ("[18] AEMO maximum number of units and proportions, 1 May 2026", "https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number-of-units-and-proportions/number-of-units-and-proportions-1-may-2026.pdf"),
        ("[11] Outage Risk Handbook v2, matched constraint-family effects",published+"outage_risk_handbook_v2/evidence/nos_economic_effects.csv"),
        ("[12] Constraint Pressure Atlas v2, unit-level economic influence",published+"constraint_pressure_atlas_v2/evidence/duid_economic_influence.csv"),
        ("[1] Matched high and low operating days, September 2023 to November 2026", "evidence/day_driver_comparisons.csv"),
        ("[2] AEMO original predispatch vintages and matched errors, March to June 2026", "evidence/day_benchmarks.csv"),
        ("[3] Directional auction payout benchmarks, 11 matched delivery quarters", "evidence/quarter_benchmark_scores.csv"),
        ("[4] AEMO, Guide to settlements residue auction, accessed 8 December 2026", official+"/guide-to-settlements-residue-auction"),
        ("[5] AEMO, Settlements residue auction rules, effective 7 August 2026", official+"/settlements-residue-auction-rules"),
        ("[6] Held-out performance by season and physical link", "evidence/day_seasons.csv"),
        ("[7] Observed paths and neighbours for the February 2025 VNI case", "evidence/day_example.json"),
        ("[9] Individual driver contrasts and matched settlement coverage", "evidence/day_individual_drivers.csv"),
        ("[10] EnergyConnect commissioning clock windows", "evidence/pec_commissioning_windows.csv"),
        ("[8] First-quarter 2027 valuation under a change in operating-day frequency", "evidence/quarter_day_shape.json"),
    ]:
        if href.startswith("https:") or (output_dir/href).exists():
            reference=label.split("]",1)[0][1:]
            doc.html.append(f'<p id="source-{reference}"><a href="{href}">{escape(label)}</a></p>')
            doc.md.append(f"[{label}]({href})")
    for label, path in [("Six-link joint-condition results", "reports/conditional_regimes_v1/limits.md"),
                        ("Named outage families and constraint mechanics", "execution/nos_constraint_binding_v1/RESULTS_SUMMARY.md"),
                        ("RHS and switch-state studies", "reports/rhs_branch_addon/report.md"),
                        ("Project EnergyConnect commissioning evidence", "reports/ic_forecasting_and_pec_v2/research_report.md"),
                        ("Valuation ledger, settlement regimes and hedge evidence", "reports/interregional_valuation_research_v3/README.md")]:
        if (ROOT / path).is_file():
            doc.html.append(f'<p class="small">{escape(label)} · <code>{escape(path)}</code></p>')
            doc.md.append(f"{label} · [{path}](../../{path})")
    for url in quarter.get("units_sources", []):
        doc.html.append(f'<p class="small"><a href="{escape(url, quote=True)}">AEMO schedule of directional units and proportions · {escape(url.split("/")[-1])}</a></p>')
        doc.md.append(f"[AEMO schedule of units and proportions]({url})")
    sources = [(INPUTS["day"], "Daily source coverage and conditional evaluation"), ("day_example.json", "Worked daily profile"), (INPUTS["replay"], "Dated replay gates and scenario outputs"), (INPUTS["quarter"], "Settlement coverage, sources and hashes"), ("quarter_scenarios.csv", "Conditional quarterly values by direction"), ("quarter_benchmark.csv", "Auction-level observations and benchmark matches"), ("quarter_benchmark_scores.csv", "Direction and horizon scorecards")]
    listed = {k for k, _ in sources}
    sources.extend((p.name, p.stem.replace("_", " ").capitalize()) for p in sorted(folder.glob("*.csv")) if p.name not in listed)
    sources.extend((p.name, p.stem.replace("_", " ").capitalize()) for p in sorted(folder.glob("*.json")) if p.name not in listed)
    links = [(k, name) for k, name in sources if (folder / k).is_file()]
    doc.html.append('<ul class="sources">' + "".join(f'<li><a href="evidence/{escape(k,quote=True)}" download>{escape(v)}</a></li>' for k, v in links) + "</ul>")
    doc.md.extend(f"- [{v}](evidence/{k})" for k, v in links)
    if links:
        doc.html.append("<details><summary>SHA-256 checksums of linked evidence</summary>")
        doc.table(["Evidence file", "SHA-256"], [[k, sha256((folder / k).read_bytes()).hexdigest()] for k, _ in links])
        doc.html.append("</details>")
    doc.html.append('<footer><a href="index.html">Open the congestion explorer</a></footer>')
    doc.md.append("[Open the congestion explorer](index.html)")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "index.html").write_text(render_explorer(), "utf-8")
    (output_dir / "report.md").write_text("\n\n".join(doc.md) + "\n", "utf-8")
    import re
    body="\n".join(doc.html[body_start:])
    headings=re.findall(r'<h2 id="([^"]+)">([^<]+)</h2>',body)
    rail='<aside class="research-rail"><h3>Contents</h3><nav class="toc">'+''.join(f'<a href="#{key}">{heading}</a>' for key,heading in headings)+'</nav></aside>'
    css=(PRIOR.parent/"institutional.css").read_text("utf-8")
    css+="figure img{display:block;width:100%;height:auto}.table-wrap{max-width:100%;overflow:auto}.research-body{min-width:0}.research-body figure{margin:24px 0}.figure-note{font-size:13px;color:#526373}.research-rail a{display:block}.research-body figcaption{color:#073c64;font-weight:600}.research-body table{font-variant-numeric:tabular-nums}.sources{overflow-wrap:anywhere}.research-body details{overflow-wrap:anywhere}"
    css+=".interactive-exhibit{width:100%;min-width:0}.interactive-exhibit:empty{display:none}.interactive-exhibit.ready+picture{display:none}.interactive-exhibit .modebar{touch-action:manipulation}"
    css+="@media(max-width:600px){.interactive-exhibit.ready{padding-top:28px}.interactive-exhibit .modebar-container{top:-26px!important}}"
    runtime=""
    if doc.figure_number:
        runtime="<script>"+get_plotlyjs()+"</script><script>"+(ASSETS/"report_charts.js").read_text("utf-8")+"</script>"
        body='<p>Hover or tap for values. Drag to zoom, use the toolbar to pan or fit the chart, and double-click to reset. Click a legend item to toggle its series.</p>'+body
    front="\n".join(doc.html[:body_start])
    page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title><style>{css}</style></head><body><main>{front}<div class="reading-layout"><article class="research-body">{body}</article>{rail}</div></main>{runtime}</body></html>'
    for number in range(1,19):
        if f'id="source-{number}"' in page:
            marker=f"[{number}]"
            front,register=page.split('<h2 id="sources">',1)
            front=front.replace(marker,f'<a href="#source-{number}">{marker}</a>')
            page=front+'<h2 id="sources">'+register
    (output_dir/"report.html").write_text(page,"utf-8")
