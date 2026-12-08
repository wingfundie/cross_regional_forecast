"""Render the offline explorer and research companion from cached evidence."""
from __future__ import annotations

import base64
import csv
from datetime import date
from hashlib import sha256
from html import escape
import io
import json
import math
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from reports.interregional_valuation_research_v3 import report_theme as theme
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
        return "—"
    return f"{number:,.{digits}f}" if math.isfinite(number) else "—"


def _csv(path):
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))
    return []


class _Document:
    """One body of findings and tables for both output formats."""

    def __init__(self):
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
            ax.grid(axis="y", color="white", linewidth=1.1)
            ax.set_facecolor("#ececf3")
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color("#a3a9b3")
            ax.tick_params(length=0, pad=5, labelsize=9, colors="#394952")
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        def source():
            img = io.BytesIO()
            FigureCanvasAgg(fig).print_png(img)
            return "data:image/png;base64," + base64.b64encode(img.getvalue()).decode("ascii")

        desktop = source()
        fig.set_size_inches(4.6, 4.4 if len(fig.axes) > 1 else 3.6)
        for ax in fig.axes:
            if ax.get_legend():
                ax.legend(ncol=1, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, fontsize=8)
            ax.tick_params(labelsize=8)
        mobile = source()
        self.html.append(theme.figure_html(
            f'<picture><source media="(max-width:600px)" srcset="{mobile}"><img alt="{escape(caption, quote=True)}" src="{desktop}" style="border-top:2px solid #4c94df"></picture>', caption, note))
        self.md.append(f"*{caption}. {note} The illustrated edition includes the chart.*")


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
    doc.figure(fig, f"{link} flow and spread on matched day {first.get('date', '')}",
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


def _daily_scores(doc, day):
    doc.section("validation", "How well do regional conditions explain later days?")
    doc.paragraph("Evaluate an operating day against earlier eligible history. The seasonal clock profile establishes how much the delivery period alone explains. A condition match earns its place when it improves on that reference on identical days, especially during separation or scarce supply. Accuracy on an ordinary afternoon carries little information about whether NSW can import through a high-price event.")
    rows = day.get("scores", [])
    if rows:
        interval = f" from {day['first_test_day']} to {day['last_test_day']}" if day.get("first_test_day") and day.get("last_test_day") else ""
        doc.paragraph(f"The daily panel covers {day.get('first_day', '')} through {day.get('last_day', '')}. The primary scorecard covers {_num(day.get('test_days'))} later evaluation days{interval}. It compares a seasonal clock reference, both border regions, all five regions and the five-region model with outage-set overlap. Candidate counts, interval adjustments and scarcity thresholds are fitted before evaluation. Boundary-crossing outage episodes are purged. The table scores pointwise summaries of each donor set. The explorer displays complete representative trajectories. The later-era transfer test is reported separately.")
        doc.table(["Physical link", "Method", "Days", "Spread MAE ($/MWh)", "Flow MAE (MW)", "Flow MAE in high spreads (MW)", "80% spread coverage (%)"],
                  [[r.get("link", ""), r.get("method", "").replace("_", " "), _num(r.get("days")), _num(r.get("spread_mae"), 2), _num(r.get("flow_mae"), 1), _num(r.get("flow_mae_high_spread"), 1),
                    _num(100 * r["coverage"], 1) if isinstance(r.get("coverage"), (int, float)) else "—"] for r in rows])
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
    doc = _Document()
    title = "The conditions behind congestion"
    dek = "Five-region operating days, dated dispatch interventions and the cash flow of a directional settlement residue auction unit."
    doc.html.append(theme.hero("INTERFLOW  /  NEM TRANSMISSION RESEARCH", title, "From dispatch to SRA value", dek,
                               ["Fixed NEM time · UTC+10", "Conditional research", "Rendered " + date.today().isoformat()]))
    doc.md.extend(["# " + title, "## From dispatch to SRA value", dek])
    nav = [("day", "Operating conditions"), ("validation", "Daily performance"), ("mechanics", "Dispatch replay"), ("valuation", "Quarterly valuation"), ("sources", "Sources and data")]
    doc.html.append("<nav>" + "".join(f'<a href="#{k}">{v}</a>' for k, v in nav) + "</nav>")
    metrics = [("Operating-day panel", _num(day.get("days")), "Complete five-region paths"), ("Replay checks passed", f"{sum(bool(c.get('gate_pass')) for c in cases)}/{len(cases)}", "Historical five-minute cases"), ("Quarterly market panel", _num(quarter.get("source_panel", {}).get("complete_days")), "Complete historical days"), ("Simulation length", _num(quarter.get("block_days")) + " days", "Joint historical blocks")]
    doc.html.append('<div class="metrics">' + "".join(theme.metric(*m) for m in metrics) + "</div>")
    doc.md.append(" · ".join(f"{m[0]} **{m[1]}**" for m in metrics))
    doc.paragraph("The physical question is how much clears across a particular link when one region needs power and another can supply it. The valuation question is how much eligible flow survives in the five-minute intervals when regional prices separate. A high spread can carry little residue if a binding equation cuts transfer at the same time. Regional demand, available generation and congestion therefore enter the same market trajectory.")
    _daily(doc, day, example)
    _driver_contrasts(doc, folder)
    _daily_scores(doc, day)
    _benchmarks(doc, folder)
    _northern(doc, folder)
    _mechanics(doc, replay)
    _diurnal(doc)
    _valuation(doc, quarter, folder)
    doc.section("sources", "Source records, methods and downloadable evidence")
    doc.paragraph("The operating-day panel combines retained AEMO regional dispatch solutions, five-minute prices and physical link records with regional weather. Physical intervention records and pricing-run observations follow their respective source conventions. Reported directional limits are dispatch-solution outputs. Negative directional limits can express a required flow in the opposite direction. A complete half-hour retains the six underlying five-minute intervals and fixed NEM clock.")
    doc.paragraph("Cross-regional analogues build on the six-link diurnal and conditional-regime studies. Dated equation evidence comes from the two-year constraint studies, NOS outage families and RHS replay work. The SRA ledger, directional unit mapping and cash benchmarks come from interregional valuation v3. The standalone report embeds its charts and tables. The evidence package alongside it contains the underlying machine-readable records.")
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
    (output_dir / "report.html").write_text(theme.render_page(title, "\n".join(doc.html), plotly=False), "utf-8")
