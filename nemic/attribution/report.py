"""Stage report: render the congestion attribution study from cached evidence and the analysis panel.

Report-only aggregates are written to `reports/congestion_attribution_v1/evidence/report_*.csv` so every
number in the text traces to a committed file. Nothing here fits a model or downloads data.
"""
import argparse
import base64
import functools
import hashlib
import importlib
import io
import json
import re
from html import escape

import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.container import BarContainer
from matplotlib.ticker import FixedLocator
from plotly.offline import get_plotlyjs

from nemic.attribution.common import (COAL_COST, COAL_STRESS_2022, DATA, DIRECTIONS, EVIDENCE,
                                      GAS_HEAT_RATE, GAS_HUB, REPORT, ROOT, manifest_sha, sha, write_json)
from nemic.attribution.stack import HYDRO_COAL_ADDER, HYDRO_EVENING_GAS_FACTOR
from nemic.attribution.views import SHIFT
from nemic.congestion.presentation import ASSETS, PRIOR, _Document, _num
from reports.interregional_valuation_research_v3 import report_theme as theme

PANEL = DATA / "panel"
CONTEXT = EVIDENCE / "context"
DRIVERS = ROOT / "reports/congestion_drivers/evidence"
QUARTERS = [str(q) for q in pd.period_range("2021Q4", "2026Q2", freq="Q")]
MAIN = ("VICNSW", "NSWVIC", "QLDNSW", "NSWQLD", "VICSA", "SAVIC")
BASSLINK = ("TASVIC", "VICTAS")
BANDS = ("energy", "cap")
SUBSTATES = ("dest_only", "both", "origin_only")
SPREADS = ("swap_spread", "clipped_spread", "capcap_spread", "dest_cap_payout")
BLOCK_HOURS = {"midday": 5, "evening": 5, "overnight": 14}
PERIOD_NAMES = {"all": "Full window", "2022": "2022 only", "ex_2022": "Excluding 2022"}
TECH_COLOURS = {"black coal": "#4a4f57", "brown coal": "#8a6a4f", "gas": "#ce9a48", "hydro": "#5696b9",
                "VRE": "#268a87", "cap": "#b5443b", "battery": "#8370b4", "wind": "#268a87", "solar": "#e0c341",
                "black_coal": "#4a4f57", "brown_coal": "#8a6a4f"}
BAND_COLOURS = {"energy": "#5696b9", "cap": "#b5443b"}
RECENT = QUARTERS[-4:]
WINDOW = "October 2021 to June 2026"

SOURCES = [
    ("bands", "Residue bands by direction, quarter and band, with reconciliation checks", "evidence/residue_bands_quarterly.csv"),
    ("prior", "Earlier published figures recomputed on this panel, with flagged differences", "evidence/prior_findings_check.csv"),
    ("v3", "Interregional valuation research v3, report and evidence", "../interregional_valuation_research_v3/README.md"),
    ("drivers", "The conditions behind congestion, congestion-drivers report, December 2026", "../congestion_drivers/report.md"),
    ("qcash", "Quarter-ahead unit cash and spread legs", "../congestion_drivers/evidence/quarter_ahead_cash.csv"),
    ("qhedge", "Held-out quarterly cap hedge residuals", "../congestion_drivers/evidence/quarter_ahead_hedges.csv"),
    ("qscores", "Block-model auction benchmark scores", "../congestion_drivers/evidence/quarter_benchmark_scores.csv"),
    ("replay", "Dispatch replay cases and gate results", "../congestion_drivers/evidence/replay_catalog.json"),
    ("decomp", "Band decomposition by direction and period", "evidence/report_band_decomposition.csv"),
    ("capq", "Quarterly unit cash and spread legs by direction", "evidence/report_cap_quarterly.csv"),
    ("stack", "Regional stack states by quarter, block and hedge case", "evidence/stack_states_quarterly.csv"),
    ("setterq", "Observed NEMDE setter shares by region and quarter", "evidence/report_setter_quarterly.csv"),
    ("confusion", "Assumed against observed marginal technology by region and block", "evidence/setter_confusion.csv"),
    ("remote", "Residue earned in intervals whose destination setter weight was entirely remote, by direction and year",
     "evidence/remote_setter_residue.csv"),
    ("agreement", "Setter agreement before and after the coal minimum-load tier", "evidence/report_setter_agreement.csv"),
    ("gas", "Daily STTM and DWGM gas prices", "evidence/context/gas_daily.csv"),
    ("coal", "Newcastle coal export price and the AUD exchange rate", "evidence/context/coal_newc_monthly.csv"),
    ("lgc", "LGC quarter-end spot prices reported by the Clean Energy Regulator", "evidence/context/lgc_quarterly.csv"),
    ("events", "Dated coal, gas, closure and market events", "evidence/context/policy_events.csv"),
    ("costs", "Regional offer costs used by the assumed stack, by year", "evidence/report_marginal_costs.csv"),
    ("ctxsrc", "Context source files with bytes and SHA-256", "evidence/context/sources.json"),
    ("natural", "Natural against observed flow by direction, joint class and relation", "evidence/natural_flow_summary.csv"),
    ("states", "Day-block values by direction, season, block and joint class", "evidence/state_values.csv"),
    ("desttech", "Day-block values by destination marginal technology", "evidence/report_dest_state_values.csv"),
    ("positions", "Portfolio positions by region, quarter and block", "evidence/portfolio_positions.csv"),
    ("possum", "Portfolio positions summarised for 2022 and the last four quarters", "evidence/report_position_summary.csv"),
    ("cover", "Revealed cover by portfolio, region and quarter", "evidence/revealed_cover.csv"),
    ("coown", "Constraint co-ownership by direction and band", "evidence/constraint_coownership.csv"),
    ("pflow", "Destination gentailer position against flow and residue", "evidence/portfolio_flow_relation.csv"),
    ("retail", "Retail small-customer shares by portfolio, region and year", "evidence/retail_shares.csv"),
    ("registry", "Dated DUID registry with portfolio and fuel", "evidence/unit_registry.csv"),
    ("qview", "Quarter view worked examples for QLDNSW and VICNSW", "evidence/quarter_view_examples.csv"),
    ("qtotals", "Quarter view totals by band and spread leg", "evidence/report_quarter_view_totals.csv"),
    ("basslink", "Basslink notional residue by year", "evidence/report_basslink_notional.csv"),
    ("pec", "EnergyConnect commissioning windows", "../congestion_drivers/evidence/pec_commissioning_windows.csv"),
    ("stress", "Commissioning stress quarter, 2027Q1", "../congestion_drivers/evidence/quarter_commissioning_stress.json"),
    ("demand", "Operational demand reconstruction against the drivers panel", "evidence/demand_reconstruction.csv"),
    ("archives", "AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256", "evidence/report_source_archives.csv"),
    ("spec", "Congestion attribution v1 study specification", "../../execution/congestion_attribution_v1/SPEC.md"),
    ("bidplan", "Offer data plan and decision gate", "../../execution/congestion_attribution_v1/BID_DATA_PLAN.md"),
    ("sra", "AEMO, Guide to settlements residue auction",
     "https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/guide-to-settlements-residue-auction"),
]
SOURCE_HREF = {key: (label, href) for key, label, href in SOURCES}


def pct(value, digits=1):
    return "n/a" if pd.isna(value) else f"{100 * value:.{digits}f}%"


def aud(value, digits=0):
    if pd.isna(value):
        return "n/a"
    return ("-" if value < 0 else "") + "A$" + _num(abs(value), digits)


def spread(value):
    return "n/a" if pd.isna(value) else f"{value:,.2f}"


def periods(frame, year):
    yield "all", frame
    yield "2022", frame[year == 2022]
    yield "ex_2022", frame[year != 2022]


def quarter_ticks(ax, labels):
    ax.set_xticks(range(len(labels)), labels, rotation=90)


class Report:
    """Exhibit numbering, citations and derived evidence on top of the congestion report document."""

    def __init__(self, output_dir):
        self.doc = _Document(output_dir)
        self.evidence_dir = output_dir / "evidence"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.exhibits = 0
        self.findings = []
        self.numbers = {}

    def cite(self, *keys):
        """Number sources in order of first citation."""
        for k in keys:
            self.numbers.setdefault(k, len(self.numbers) + 1)
        return " ".join(f"[{self.numbers[k]}]" for k in keys)

    def section(self, anchor, title):
        if anchor.startswith("corridor-"):
            self.doc.md.append(f'<a id="{escape(anchor, quote=True)}"></a>')
        self.doc.section(anchor, ("Appendix: " if anchor.startswith("ch") else "") + title)

    def p(self, text, *keys):
        self.doc.paragraph(text + (" " + self.cite(*keys) if keys else ""))

    def downloads(self, *keys):
        entries = [SOURCE_HREF[key] for key in keys]
        self.doc.html.append('<p class="downloads">Download evidence: ' + ' · '.join(
            f'<a href="{escape(href, quote=True)}" download>{escape(label)}</a>' for label, href in entries) + '</p>')
        self.doc.md.append("Download evidence: " + " · ".join(f"[{label}]({href})" for label, href in entries))

    def derive(self, frame, name):
        path = self.evidence_dir / f"report_{name}.csv"
        frame.to_csv(path, index=False, float_format="%.9g", lineterminator="\n")
        return frame

    def table(self, caption, note, headings, rows, *keys, supporting=False):
        self.exhibits += 1
        title = f"Exhibit {self.exhibits}. {caption}"
        note = note + " " + self.cite(*keys)
        if supporting:
            opening = f'<details class="supporting-evidence" id="exhibit-{self.exhibits}"><summary>{escape(title)}</summary>'
            self.doc.html.append(opening)
            self.doc.md.append(f'<details><summary>{escape(title)}</summary>')
        else:
            self.doc.html.append(f'<p class="exhibit-title" id="exhibit-{self.exhibits}"><strong>{escape(title)}</strong></p>')
            self.doc.md.append(f"**{title}**")
        self.doc.table(headings, rows)
        self.doc.html.append(f'<p class="figure-note">{escape(note)}</p>')
        self.doc.md.append(f"*{note}*")
        if supporting:
            self.doc.html.append('</details>')
            self.doc.md.append('</details>')

    def figure(self, fig, caption, note, *keys, hover=None):
        """Interactive Plotly chart with a PNG fallback; charts Plotly cannot convert (heatmaps, images) stay static."""
        self.exhibits += 1
        caption, note = f"Exhibit {self.exhibits}. {caption}", note + " " + self.cite(*keys)
        # Keep the original labels, transforms and horizontal units when the shared line/bar converter cannot.
        def static_axis(ax):
            if (ax.images or ax.texts or ax.get_title() or ax.get_xscale() != "linear" or
                    ax.get_yscale() != "linear" or ax.get_subplotspec().get_gridspec().ncols != 1):
                return True
            for line in ax.lines:
                if line.get_drawstyle() != "default" or line.get_transform() is ax.get_xaxis_transform():
                    return True
            for bars in ax.containers:
                if isinstance(bars, BarContainer) and (
                    bars.orientation == "horizontal" or not isinstance(ax.xaxis.get_major_locator(), FixedLocator)
                    or len(ax.get_xticklabels()) != len(bars.patches)
                ):
                    return True
            return False

        if any(static_axis(ax) for ax in fig.axes):
            self._static(fig, caption, note)
            return
        try:
            self.doc.figure(fig, caption, note)
        except ValueError as exc:
            if not str(exc).startswith("Unsupported report"):
                raise
            self._static(fig, caption, note)
            return
        if hover is not None:
            self._relabel(hover)

    def _static(self, fig, caption, note):
        buffer = io.BytesIO()
        FigureCanvasAgg(fig).print_png(buffer)
        data = buffer.getvalue()
        self.doc.figure_number += 1
        path = self.doc.figure_dir / f"exhibit-{self.doc.figure_number:02d}.png"
        path.write_bytes(data)
        src = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        ident = f'plot-{self.doc.figure_number}'
        image = (f'<div class="static-plot"><input class="figure-zoom" type="checkbox" id="{ident}-zoom" aria-controls="{ident}">'
                 f'<label for="{ident}-zoom">Enlarge chart labels; swipe to pan</label>'
                 f'<div id="{ident}" class="plot-frame" tabindex="0" role="region" aria-label="{escape(caption, quote=True)}">'
                 f'<img alt="{escape(caption, quote=True)}" src="{src}" style="border-top:2px solid #4c94df"></div></div>')
        self.doc.html.append(theme.figure_html(image, caption, note))
        self.doc.md.append(f"![{caption}](figures/{path.name})\n\n*{caption}. {note}*")

    def subsection(self, anchor, title):
        self.doc.html.append(f'<h3 id="{anchor}">{escape(title)}</h3>')
        self.doc.md.append("### " + title)

    def callout(self, kind, title, text, *keys):
        """Restrained boxed note. kind is MECHANISM, CONTEXT or TAKEAWAY."""
        text = text + (" " + self.cite(*keys) if keys else "")
        self.doc.html.append(f'<aside class="callout callout-{kind.lower()}"><p class="callout-title">{escape(title)}</p>'
                             f'<p>{escape(text)}</p></aside>')
        self.doc.md.append(f"> [!{kind.upper()}] **{title}**\n>\n> {text}")

    def bullets(self, items, *keys):
        items = [i + (" " + self.cite(*keys) if keys and n == len(items) - 1 else "") for n, i in enumerate(items)]
        self.doc.html.append("<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>")
        self.doc.md.append("\n".join(f"- {i}" for i in items))

    def finding(self, text, *keys):
        """A principal finding for the front page, listed in chapter order."""
        self.findings.append(text + (" " + self.cite(*keys) if keys else ""))

    def _relabel(self, labels):
        """Hover text for charts whose x axis is an integer day or month index with sparse tick labels."""
        html = self.doc.html[-1]
        match = re.search(r'<script type="application/json">(.*?)</script>', html, re.S)
        spec = json.loads(match.group(1))
        for trace in spec["data"]:
            if trace.get("type") == "scatter" and isinstance(trace.get("x"), list):
                trace["customdata"] = [labels[int(round(x))] for x in trace["x"]]
        text = json.dumps(spec, separators=(",", ":")).replace("<", r"\u003c")
        self.doc.html[-1] = html[:match.start(1)] + text + html[match.end(1):]


@functools.cache
def interval_panel():
    """Five-minute study panel indexed by interval end: regional prices, and for each direction the flow towards
    its destination (MW) and positive settled residue (A$, Basslink notional before July 2026), plus day, hour,
    block and quarter from interval end minus five minutes. Shared by chapters; built once per report run."""
    from nemic.attribution import analysis
    market = analysis.load_market()
    links = analysis.load_interconnectors(market.index, [analysis.BASSLINK])
    ledger = analysis.load_ledger(market, links[analysis.BASSLINK])
    out = market
    for d, (border, sign, _, _) in DIRECTIONS.items():
        out[f"{d}_flow"] = ledger[f"{border}_netflow"] * sign
        out[f"{d}_pos"] = ledger[f"{d}_pos"]
    return out


def load():
    from nemic.attribution.chapters.corridor_network import EVIDENCE as corridor_tables

    comparison = DATA / "corridors/comparison.json"
    if not comparison.is_file():
        raise FileNotFoundError("Missing corridor comparison manifest. Run python -m nemic.attribution corridors --step all before rendering.")
    outputs = json.loads(comparison.read_text("utf-8"))["outputs"]
    required = set(corridor_tables) | {"case_unit_terms", "equation_allocation_coverage", "offer_cases", "sources",
                                       "supplement_sources", "discovery_days", "discovery_trace", "persistence_pressure", "case_plants"}
    paths = {name: EVIDENCE / f"corridor_{name}.csv" for name in required}
    missing = [name for name, path in paths.items() if path.relative_to(ROOT).as_posix() not in outputs]
    if missing:
        raise ValueError("Incomplete corridor comparison; rebuild before rendering: " + ", ".join(sorted(missing)))
    for name, expected in outputs.items():
        path = ROOT / name
        if not path.is_file() or manifest_sha(path) != expected:
            raise ValueError(f"Corridor evidence does not match the completed comparison: {name}")
    # The route essays interpret specific cases and cohorts. Do not silently publish
    # them beside revised measurements. Acquisition metadata alone is not a finding.
    evidence = "\n".join(f"{k} {v}" for k,v in sorted(outputs.items())
                         if not k.endswith(("provenance.csv", "sources.csv", "evidence_hashes.csv")))
    if hashlib.sha256(evidence.encode()).hexdigest() != "d9fc5690110e6cb2a758010478821d10fb2ed16bd05cb4f46e03a2c2dde6b0bc":
        raise ValueError("Analytical evidence changed. Review the authored corridor interpretations against the new measurements before publication.")
    # Large download-only provenance and trace registers need a checksum, not a second in-memory copy.
    display = required - {"evidence_hashes", "provenance", "sources", "supplement_sources",
                          "offer_cases", "balance", "thresholds", "cash_tracking", "episode_day_concentration",
                          "pool_monthly", "asset_cash_quarterly", "pool_reconciliation"}
    ev = {p.stem: pd.read_csv(p) for p in EVIDENCE.glob("*.csv") if not p.stem.startswith(("report_", "corridor_"))}
    ev.update({paths[name].stem: pd.read_csv(paths[name]) for name in sorted(display)})
    ev["db"] = pd.read_parquet(PANEL / "direction_blocks.parquet")
    ev["pb"] = pd.read_parquet(PANEL / "pair_blocks.parquet")
    for key in ("db", "pb"):
        ev[key]["direction"] = ev[key].direction.astype(str)
        ev[key]["quarter"] = ev[key].quarter.astype(str)
        ev[key]["year"] = ev[key].day.dt.year
    ev["rb"] = pd.read_parquet(PANEL / "region_blocks.parquet")
    return ev


# ---------------------------------------------------------------- derived evidence

def band_decomposition(db):
    rows = []
    for d, g in db.groupby("direction"):
        for period, x in periods(g, g.year):
            n, q = x.intervals.sum(), x.quarter.nunique()
            row = {"direction": d, "period": period, "quarters": q, "day_blocks": len(x), "intervals": n,
                   "notional": bool(x.notional.any())}
            for b in BANDS:
                sep = x[f"{b}_sep_intervals"].sum()
                lossless, cash = x[f"{b}_lossless_aud"].sum(), x[f"{b}_cash_aud"].sum()
                row.update({
                    f"{b}_intervals": x[f"{b}_intervals"].sum(), f"{b}_sep_intervals": sep,
                    f"{b}_frequency": sep / n,
                    f"{b}_severity": (x[f"{b}_severity"].fillna(0) * x[f"{b}_sep_intervals"]).sum() / sep if sep else np.nan,
                    f"{b}_volume": (x[f"{b}_volume"].fillna(0) * x[f"{b}_sep_intervals"]).sum() / sep if sep else np.nan,
                    f"{b}_lossless_aud": lossless, f"{b}_cash_aud": cash,
                    f"{b}_loss_share": 1 - cash / lossless if lossless else np.nan,
                    f"{b}_quarter_unit_aud": (x[f"{b}_cash_aud"] * x.unit_proportion).sum() / q})
            row["cap_cash_share"] = row["cap_cash_aud"] / (row["cap_cash_aud"] + row["energy_cash_aud"])
            row["quarter_unit_aud"] = x.cash_per_unit_aud.sum() / q
            for s in SPREADS:
                row[s] = (x[s] * x.intervals).sum() / n
            row["origin_cap_payout"] = row["dest_cap_payout"] - row["capcap_spread"]
            cap_n = row["cap_intervals"]
            for sub in SUBSTATES:
                row[f"cap_{sub}_interval_share"] = x[f"cap_{sub}_intervals"].sum() / cap_n if cap_n else np.nan
                row[f"cap_{sub}_cash_share"] = (x[f"cap_{sub}_cash_aud"].sum() / row["cap_cash_aud"]
                                                if row["cap_cash_aud"] else np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


def cap_quarterly(bands):
    a = bands[(bands.band == "all")].set_index(["direction", "quarter"])
    def leg(band):
        return bands[(bands.band == band) & (bands.substate == "all")].set_index(["direction", "quarter"]).cash_per_unit_aud
    out = pd.DataFrame({"unit_cash_aud": a.cash_per_unit_aud, "energy_unit_aud": leg("energy"), "cap_unit_aud": leg("cap"),
                        "swap_spread": a.swap_spread, "clipped_spread": a.clipped_spread,
                        "capcap_spread": a.capcap_spread, "dest_cap_payout": a.dest_cap_payout,
                        "notional": a.notional}).reset_index()
    out["year_2022"] = out.quarter.str.startswith("2022")
    return out


def corr(x, y):
    return float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 else np.nan


def setter_quarterly(stack):
    s = stack[stack.case == "base"].copy()
    s["w"] = s.day_blocks * s.block.map(BLOCK_HOURS)
    cols = [c for c in s.columns if c.startswith("setter_share_") or c.startswith("avail_") or c.startswith("cleared_")]
    out = s.groupby(["region", "quarter"]).apply(
        lambda g: pd.Series({c: np.average(g[c], weights=g.w) for c in cols}), include_groups=False)
    return out.reset_index()


def setter_agreement(after, before):
    def agree(x):
        x = x.assign(match=(x.assumed_tech == x.observed_tech) * x.weight_intervals)
        return x.groupby(["region", "block"]).apply(lambda g: g.match.sum() / g.weight_intervals.sum(), include_groups=False)
    out = pd.DataFrame({"agreement_after": agree(after), "agreement_before": agree(before)}).reset_index()
    out["change"] = out.agreement_after - out.agreement_before
    return out


def marginal_costs(gas, lgc):
    g = gas.assign(year=gas.date.str[:4]).pivot_table(index="year", columns="series", values="value", aggfunc="mean")
    q = lgc.assign(year=lgc.period.str[:4]).groupby("year").value.mean()
    rows = []
    for year in g.index:
        for region in ("NSW", "QLD", "VIC", "SA", "TAS"):
            hub = GAS_HUB[region]
            gas_cost = GAS_HEAT_RATE * g.loc[year, hub]
            coal_region = region if region in COAL_COST else "VIC"
            rows.append({"year": year, "region": region, "gas_hub": hub, "gas_aud_gj": g.loc[year, hub],
                         "gas_gap_to_dwgm_aud_gj": g.loc[year, hub] - g.loc[year, "DWGM"],
                         "gas_cost": gas_cost, "hydro_evening_cost": HYDRO_EVENING_GAS_FACTOR * gas_cost,
                         "hydro_other_cost": COAL_COST[coal_region] + HYDRO_COAL_ADDER,
                         "coal_cost": COAL_COST.get(region, np.nan),
                         "coal_cost_2022_stress": COAL_STRESS_2022.get(region, np.nan) if year == "2022" else np.nan,
                         "vre_cost": -q.get(year, np.nan), "coal_min_load_cost": -q.get(year, np.nan) - 1.0})
    return pd.DataFrame(rows)


def dest_state_values(pb):
    pb = pb[pb.direction.isin(MAIN)].assign(
        energy_unit=lambda x: x.energy_cash_aud * x.unit_proportion, cap_unit=lambda x: x.cap_cash_aud * x.unit_proportion)
    rows = []
    for period, x in (("all", pb), ("ex_2022", pb[~pb.year_2022])):
        total = x.groupby("direction").cash_per_unit_aud.sum()
        block_n = x.groupby(["direction", "block"], observed=True).size()
        for (d, b, t), g in x.groupby(["direction", "block", "dest_marginal_tech"], observed=True):
            rows.append({"period": period, "direction": d, "block": b, "dest_marginal_tech": t, "day_blocks": len(g),
                         "share_of_block_days": len(g) / block_n[(d, b)],
                         "energy_unit_mean_aud": g.energy_unit.mean(), "cap_unit_mean_aud": g.cap_unit.mean(),
                         "cash_unit_p10_aud": g.cash_per_unit_aud.quantile(.1), "cash_unit_p90_aud": g.cash_per_unit_aud.quantile(.9),
                         "share_of_direction_cash": g.cash_per_unit_aud.sum() / total[d],
                         "swap_spread_mean": g.swap_spread.mean(), "clipped_spread_mean": g.clipped_spread.mean(),
                         "capcap_spread_mean": g.capcap_spread.mean()})
    return pd.DataFrame(rows)


def position_summary(pp):
    cols = ["available_mw", "cleared_mw", "retail_load_mw", "swaps_base_mw", "caps_base_mw",
            "net_low_mw", "net_base_mw", "net_full_mw"]
    rows = []
    for label, quarters in (("2022", [q for q in QUARTERS if q.startswith("2022")]), ("last four quarters", RECENT)):
        x = pp[pp.quarter.isin(quarters)]
        for (r, p), g in x.groupby(["region", "portfolio"]):
            rows.append({"period": label, "region": r, "portfolio": p,
                         **{c: np.average(g[c], weights=g.hours) for c in cols}})
    return pd.DataFrame(rows)


def quarter_view_totals(qv):
    rows = []
    x = qv[qv.joint_class != "total"]
    totals = qv[qv.joint_class == "total"].set_index(["direction", "season"])
    for (d, s), g in x.groupby(["direction", "season"]):
        t = totals.loc[(d, s)]
        row = {"direction": d, "season": s, "view": SHIFT["name"], "quarters": t.quarters, "days_in_quarter": t.days_in_quarter,
               "realised_mean_quarter_per_unit_aud": t.realised_mean_quarter_per_unit_aud}
        hours = g.block.map(BLOCK_HOURS) / 24
        for view in ("historical", "shifted"):
            f = g[f"{view}_frequency"]
            row[f"{view}_energy_unit_aud"] = (f * g.mean_energy_per_unit_aud).sum() * t.days_in_quarter
            row[f"{view}_cap_unit_aud"] = (f * g.mean_cap_per_unit_aud).sum() * t.days_in_quarter
            row[f"{view}_unit_aud"] = t[f"{view}_quarter_value_per_unit_aud"]
            for leg in ("swap", "clipped", "capcap"):
                row[f"{view}_{leg}_spread"] = (f * g[f"mean_{leg}_spread"] * hours).sum()
        rows.append(row)
    return pd.DataFrame(rows)


def basslink_notional(db):
    rows = []
    x = db[db.direction.isin(BASSLINK)]
    for (d, y), g in x.groupby(["direction", "year"]):
        q = g.quarter.nunique()
        rows.append({"direction": d, "year": y, "quarters": q, "notional": bool(g.notional.all()),
                     "quarter_unit_aud": g.cash_per_unit_aud.sum() / q,
                     "energy_quarter_unit_aud": (g.energy_cash_aud * g.unit_proportion).sum() / q,
                     "cap_quarter_unit_aud": (g.cap_cash_aud * g.unit_proportion).sum() / q,
                     "cap_cash_share": g.cap_cash_aud.sum() / g.cash_aud.sum(),
                     "mean_flow_mw": (g.mean_flow * g.intervals).sum() / g.intervals.sum(),
                     "swap_spread": (g.swap_spread * g.intervals).sum() / g.intervals.sum()})
    return pd.DataFrame(rows)


def source_archives():
    rows = []
    for stage in ("dispatch", "price_setter"):
        for meta in sorted((DATA / stage).glob("*.json")):
            m = json.loads(meta.read_text("utf-8"))
            for s in m.get("sources", []):
                rows.append({"stage": stage, "month": m["month"], "day": s.get("day", ""), "url": s["url"],
                             "bytes": s["bytes"], "sha256": s["sha256"], "retrieved_at": s["retrieved_at"],
                             "hours_missing_in_month": len(m.get("hours_missing", [])), "meta_sha256": sha(meta)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- chapters

REBUILD = """python -m nemic.attribution registry
python -m nemic.attribution dispatch
python -m nemic.attribution setters
python -m nemic.attribution context
python -m nemic.attribution analysis
python -m nemic.attribution corridors --step all
python -m nemic.attribution report
python -m nemic.attribution package --no-zip
python -m nemic.attribution verify"""



def link_citations(html):
    return re.sub(r"\[(\d+)\]", lambda m: f'<a href="#source-{m.group(1)}">[{m.group(1)}]</a>', html)


def render(output_dir=REPORT):
    ev = load()
    with (DRIVERS / "replay_catalog.json").open(encoding="utf-8") as stream:
        ev["replay"] = json.load(stream)
    ev["stress"] = json.loads((DRIVERS / "quarter_commissioning_stress.json").read_text("utf-8"))
    ev["hedges"] = pd.read_csv(DRIVERS / "quarter_ahead_hedges.csv")
    ev["scores"] = pd.read_csv(DRIVERS / "quarter_benchmark_scores.csv")
    ev["pec"] = pd.read_csv(DRIVERS / "pec_commissioning_windows.csv")
    ev["gas"] = pd.read_csv(CONTEXT / "gas_daily.csv")
    ev["coal"] = pd.read_csv(CONTEXT / "coal_newc_monthly.csv")
    ev["lgc"] = pd.read_csv(CONTEXT / "lgc_quarterly.csv")
    ev["policy_events"] = pd.read_csv(CONTEXT / "policy_events.csv")
    r = Report(output_dir)
    for old in [*r.doc.figure_dir.glob("exhibit-*.png"), *r.evidence_dir.glob("report_*.csv")]:
        old.unlink()
    ev["bd"] = r.derive(band_decomposition(ev["db"]), "band_decomposition")
    ev["capq"] = r.derive(cap_quarterly(ev["residue_bands_quarterly"]), "cap_quarterly")
    ev["sq"] = r.derive(setter_quarterly(ev["stack_states_quarterly"]), "setter_quarterly")
    ev["agree"] = r.derive(setter_agreement(ev["setter_confusion"], pd.read_csv(DATA / "setter_confusion_before_minload.csv")),
                           "setter_agreement")
    ev["costs"] = r.derive(marginal_costs(ev["gas"], ev["lgc"]), "marginal_costs")
    ev["dv"] = r.derive(dest_state_values(ev["pb"]), "dest_state_values")
    ev["ps"] = r.derive(position_summary(ev["portfolio_positions"]), "position_summary")
    ev["qt"] = r.derive(quarter_view_totals(ev["quarter_view_examples"]), "quarter_view_totals")
    ev["bn"] = r.derive(basslink_notional(ev["db"]), "basslink_notional")
    ev["archives"] = r.derive(source_archives(), "source_archives")
    ev["evidence_dir"] = output_dir / "evidence"

    from nemic.attribution.chapters import CHAPTERS
    for name in CHAPTERS:
        chapter = importlib.import_module(f"nemic.attribution.chapters.{name}")
        for key, label, href in getattr(chapter, "SOURCES", []):
            if SOURCE_HREF.setdefault(key, (label, href)) != (label, href):
                raise ValueError(f"Source key {key} is defined twice with different targets")
        chapter.render(r, ev)

    title, front_html, front_md = importlib.import_module("nemic.attribution.chapters.front").render(r, ev)
    front_md.insert(1, 'The six corridor chapters preserve the original classification. For revised binding frequencies, complete spells, inland solar comparisons and cash on partially observed borders, use the corrected congestion attribution study. The historical settlement totals and contract definitions remain applicable. [Read the revised analysis](../nem_congestion_drivers_and_attribution_v2/NEM_Congestion_Drivers_and_SRA_Attribution_v2.md).')
    front_html.append('<p>The six corridor chapters preserve the original classification. For revised binding frequencies, complete spells, inland solar comparisons and cash on partially observed borders, use the corrected congestion attribution study. The historical settlement totals and contract definitions remain applicable. <a href="../nem_congestion_drivers_and_attribution_v2/NEM_Congestion_Drivers_and_SRA_Attribution_v2.html">Read the revised analysis</a>.</p>')
    sources_section(r)
    doc = r.doc
    (output_dir / "report.md").write_text("\n\n".join(front_md + doc.md) + "\n", "utf-8")
    body = "\n".join(link_citations(h) if not h.startswith(("<figure", '<h2 id="sources"', '<p id="source-'))
                     else re.sub(r'(<p class="figure-note">)(.*?)(</p>)', lambda m: m.group(1) + link_citations(m.group(2)) + m.group(3), h)
                     for h in doc.html)
    headings = re.findall(r'<h2 id="([^"]+)">([^<]+)</h2>', body)
    nav = '<nav class="toc" aria-label="Report chapters">' + "".join(f'<a href="#{k}">{h}</a>' for k, h in headings) + "</nav>"
    rail = '<aside class="research-rail"><h3>Contents</h3>' + nav + "</aside>"
    front_html.insert(2, '<details class="mobile-contents"><summary>Jump to a chapter</summary>' + nav + '</details>')
    front = "\n".join(link_citations(h) for h in front_html)
    css = (PRIOR.parent / "institutional.css").read_text("utf-8") + EXTRA_CSS
    runtime = "<script>" + get_plotlyjs() + "</script><script>" + (ASSETS / "report_charts.js").read_text("utf-8") + "</script>"
    intro = '<p class="reader-key">The charts sit alongside the analysis. Open a numbered supporting table for the underlying comparisons; the evidence downloads retain the individual observations.</p>'
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>{escape(title)}</title><style>{css}</style></head><body><main>{front}'
            f'<div class="reading-layout"><article class="research-body">{intro}{body}</article>{rail}</div></main>{runtime}</body></html>')
    (output_dir / "report.html").write_text(page, "utf-8")
    return r


EXTRA_CSS = (
    "figure img{display:block;width:100%;height:auto}.table-wrap{max-width:100%;overflow:auto}.research-body{min-width:0}"
    ".research-body figure{margin:24px 0}.figure-note{font-size:13px;color:#526373}.research-rail a{display:block}"
    ".research-body figcaption{color:#073c64;font-weight:600}.research-body table{font-variant-numeric:tabular-nums}"
    ".sources{overflow-wrap:anywhere}.research-body details{overflow-wrap:anywhere}.exhibit-title{color:#073c64;margin:26px 0 6px}"
    ".supporting-evidence{margin:10px 0;padding:7px 12px;border-left:2px solid #b8c9d1}"
    ".supporting-evidence summary{color:#274d62;cursor:pointer}.supporting-evidence[open] summary{margin-bottom:8px}"
    ".research-body pre{overflow:auto;background:#f6f9fb;padding:12px}.front ol{padding-left:20px}.front li{margin:0 0 10px}"
    ".interactive-exhibit{width:100%;min-width:0}.interactive-exhibit:empty{display:none}.interactive-exhibit.ready+picture{display:none}"
    ".interactive-exhibit .modebar{touch-action:manipulation}"
    ".callout{border-left:3px solid #4c94df;background:#f6f9fb;padding:10px 14px;margin:18px 0}"
    ".figure-zoom,.figure-zoom+label{display:none}.plot-frame{max-width:100%;overflow-x:auto}"
    "@media(max-width:600px){.static-plot .figure-zoom{display:inline-block}.figure-zoom+label{display:inline-block;padding:6px;font-size:14px;cursor:pointer}.figure-zoom:checked~.plot-frame img{width:900px;max-width:none}}"
    ".callout-takeaway{border-left-color:#438075}.callout-context{border-left-color:#a3a9b3}"
    ".callout-title{font-weight:600;color:#073c64;margin:0 0 4px}.callout p:last-child{margin-bottom:0}"
    ".research-body h3{color:#073c64;margin:28px 0 8px;font-size:1.05em}"
    ".mobile-contents{display:none}.mobile-contents summary{cursor:pointer;color:#073c64;font-weight:600}"
    "@media(max-width:760px){.mobile-contents{display:block;margin:12px 0;padding:12px 0;border-bottom:1px solid #c7d1d9}.mobile-contents .toc a{display:block;padding:5px 0}.research-rail{display:none}}"
    "@media(max-width:600px){.interactive-exhibit.ready{padding-top:28px}.interactive-exhibit .modebar-container{top:-26px!important}}"
)


def sources_section(r):
    doc = r.doc
    doc.section("sources", "Sources and downloadable evidence")
    for key, n in sorted(r.numbers.items(), key=lambda item: item[1]):
        label, href = SOURCE_HREF[key]
        doc.html.append(f'<p id="source-{n}"><a href="{escape(href, quote=True)}">[{n}] {escape(label)}</a></p>')
        doc.md.append(f"[{n}] [{label}]({href})")
    doc.html.append('<p><a href="manifest.json" download>Download the report manifest and evidence checksums</a></p>')
    doc.md.append("[Download the report manifest and evidence checksums](manifest.json)")


def write_manifest(output_dir=REPORT):
    files = {p.relative_to(ROOT).as_posix(): manifest_sha(p) for p in sorted(output_dir.rglob("*"))
             if p.is_file() and p.name != "manifest.json" and "qa" not in p.parts}
    inputs = [*sorted((ROOT / "nemic/attribution").rglob("*.py")),
              ROOT / "nemic/congestion/presentation.py", ROOT / "nemic/congestion/interactive.py",
              ASSETS / "report_charts.js", PRIOR.parent / "institutional.css", PRIOR.parent / "report_theme.py",
              ROOT / "nemic/valuation/settlement.py", ROOT / "data/valuation_v2/panel/prices.parquet",
              ROOT / "data/valuation_v2/panel/interconnectors.parquet", ROOT / "data/valuation_v2/settlement/directional_5min.parquet",
              ROOT / "execution/congestion_attribution_v1/SPEC.md", ROOT / "execution/congestion_attribution_v1/BID_DATA_PLAN.md",
              *sorted(PANEL.glob("*.parquet")), DATA / "setter_confusion_before_minload.csv",
              DATA / "reference/unit_registry.parquet", *sorted((DATA / "dispatch").glob("*.json")),
              ROOT / "data/constraint_vni_2y/months" / str(pd.Period(RECENT[-1]).asfreq("M", "end")) / "unit_sensitivities.parquet",
              ROOT / "reports/interregional_valuation_research_v3/evidence/loop_attribution_waterfall.csv",
              DRIVERS / "quarter_regulated_q3_settlement.csv",
              ROOT / "GLOSSARY.md", ROOT / "execution/congestion_attribution_v1/CORRIDOR_PROTOCOL.md",
              ROOT / "execution/congestion_attribution_v1/CORRIDOR_SOURCE_REVIEW.md", DATA / "corridors/comparison.json",
              *(DATA / "dispatch" / f"{month}.parquet" for month in pd.period_range(
                  pd.Period(RECENT[0]).asfreq("M", "start"), pd.Period(RECENT[-1]).asfreq("M", "end"), freq="M")),
              *sorted((DATA / "price_setter").glob("*.json")),
              *(DRIVERS / n for n in ("quarter_ahead_cash.csv", "quarter_ahead_hedges.csv", "quarter_benchmark_scores.csv",
                                      "replay_catalog.json", "pec_commissioning_windows.csv", "quarter_commissioning_stress.json"))]
    files.update({p.relative_to(ROOT).as_posix(): manifest_sha(p) for p in inputs})
    write_json(output_dir / "manifest.json", {"sha256": files, "text_newlines": "LF", "render": "python -m nemic.attribution report",
                                              "verify": "python -m nemic.attribution verify",
                                              "rebuild": REBUILD.splitlines()})
    return files


def main(argv=None):
    argparse.ArgumentParser(prog="python -m nemic.attribution report", description=__doc__).parse_args(argv)
    r = render()
    files = write_manifest()
    print(f"report: {r.exhibits} exhibits, {len(r.findings)} findings, {len(files)} hashed files")
