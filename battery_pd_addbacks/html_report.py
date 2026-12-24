"""The self-contained offline page: report text, the two interactive tools, inlined assets and evidence downloads."""
from __future__ import annotations

import base64
import csv
import io
import json
import math
import re
import struct
from collections.abc import Mapping
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd
from markdown import Markdown

from .config import (HORIZONS, REGIMES, SCENARIOS, SCOPES, STATUS_TITLES, STRATEGY_TITLES, WINDOWS, AnalysisBundle,
                     MissingInputError)
from .prose import (ANCHOR, BID_GATE, LATE, PEAK, REGION_NAMES, RUN, SCENARIO_TITLES, SECTIONS, SOURCES_SECTION,
                    TABLES_SECTION, Facts, clean_text, clock, headline, period_span, span_text, unit_name)

THEME = Path(__file__).with_name("theme")
SCENARIO_NOTES = {
    "measured": "Measured batteries only.",
    "low": "Adds the commissioning and provisional batteries in their Low group.",
    "central": "Adds the commissioning and provisional batteries in their Central group.",
    "high": "Adds the commissioning and provisional batteries in their High group.",
}
REGIME_TEXT = {
    "all": ("All intervals", "Every interval in the window."),
    "pd_le_300": ("Routine", f"The {RUN} forecast A$300/MWh or below."),
    "pd_gt_300_washout": ("Washout", f"The {RUN} forecast above A$300/MWh, and the price cleared at or below it. Known only after dispatch."),
    "pd_gt_300_spike": ("Spike", f"The {RUN} forecast above A$300/MWh, and the price also cleared above it. Known only after dispatch."),
}
EVIDENCE = {  # file name without its suffix -> card title and description
    "forward_pd_addbacks": ("Add-back lookup", "Every scenario, region, window, price regime and lead time."),
    "battery_horizon_register": ("Battery register", "Status, group, evidence, additions and offers for every battery."),
    "battery_unit_curves": ("Battery curves", "Availability and offers by price tier and lead time for every battery."),
    "commissioning_s0_assumptions": ("Scenario assumptions", "Groups, evidence and additions for batteries outside the measured group."),
    "regional_half_hour_addbacks": ("Half-hour profiles", "Offers and additions by half-hour of the evening."),
    "regional_strategy_horizons": ("Groups by region", "MW offered by group and region at each lead time."),
    "archetype_horizon_curves": ("Behavioural groups", "Share of rated MW offered by each group at each lead time."),
    "regional_washouts": ("Washouts and spikes", "Intervals and evenings forecast above A$300/MWh."),
    "fleet_summary": ("Fleet summary", "Units and rated MW by region, measured and scaled."),
    "input_sources": ("Source ledger", "Input files with size, digest and origin."),
}

ESTIMATOR = """
<section class="tool" id="estimator" aria-labelledby="estimator-title">
  <h2 id="estimator-title">Forward Predispatch MW Add-Back Estimator</h2>
  <p>Choose a region and a run to see the historical change in MW offered at or below A$300/MWh between that run and
  dispatch. Select a chart point or a table row to change the lead time.</p>
  <div class="controls">
    <label>Region<select id="est-region"></select></label>
    <label>Scenario<select id="est-scenario"></select></label>
    <label>Lead time<select id="est-lead"></select></label>
    <label>Window<select id="est-window"></select></label>
    <label>Price regime<select id="est-regime"></select></label>
  </div>
  <p class="hint" id="est-note" role="status"></p>
  <div class="split split-estimator">
    <div class="result" aria-live="polite">
      <p class="result-label">Mean still to arrive</p>
      <p class="result-value" id="est-mean"></p>
      <p id="est-sentence"></p>
      <dl class="facts" id="est-facts"></dl>
    </div>
    <figure class="plot">
      <div class="plot-title" id="est-title"></div>
      <div class="legend" id="est-legend"></div>
      <div class="plot-area" id="est-chart"></div>
    </figure>
  </div>
  <div class="table-head"><h3>All lead times</h3><button type="button" class="button" id="est-csv">Download CSV</button></div>
  <div class="table-scroll" role="region" aria-label="Estimates at all lead times" tabindex="0">
    <table id="est-table"></table>
  </div>
</section>
"""

EXPLORER = """
<section class="tool" id="explorer" aria-labelledby="explorer-title">
  <h2 id="explorer-title">Battery and Regional Fleet Horizon Explorer</h2>
  <p>Every registered battery and each regional fleet, with mean offers by price tier at each lead time. Commissioning and
  provisional batteries can be viewed under each scenario, or from their own partial records where those exist.</p>
  <div class="segmented" role="group" aria-label="Explorer view" id="exp-mode"></div>
  <div class="controls" id="exp-controls">
    <label data-units>Search<input type="search" id="exp-search" placeholder="Name or DUID" autocomplete="off"></label>
    <label data-units>Region<select id="exp-region"></select></label>
    <label data-units>Group<select id="exp-group"></select></label>
    <label data-units>Status<select id="exp-status"></select></label>
    <label data-units>Sort by<select id="exp-sort"></select></label>
    <label>Added since<select id="exp-since"></select></label>
  </div>
  <div class="split split-explorer">
    <div class="picker">
      <p class="hint" id="exp-count" role="status"></p>
      <div class="list-scroll" role="region" aria-label="Batteries and fleets" tabindex="0"><table id="exp-list"></table></div>
    </div>
    <div class="detail" id="exp-detail">
      <h3 id="exp-name"></h3>
      <p class="badges" id="exp-badges"></p>
      <p class="hint" id="exp-meta"></p>
      <div class="segmented" role="group" aria-label="Basis" id="exp-basis"></div>
      <p class="hint" id="exp-note" role="status"></p>
      <figure class="plot">
        <div class="plot-title" id="exp-title"></div>
        <div class="legend" id="exp-legend"></div>
        <div class="plot-area" id="exp-chart"></div>
      </figure>
      <div class="table-head"><h4>Mean MW by price tier</h4>
        <button type="button" class="button" id="exp-csv">Download CSV</button></div>
      <div class="table-scroll" role="region" aria-label="Offers by price tier and lead time" tabindex="0">
        <table id="exp-table"></table>
      </div>
    </div>
  </div>
</section>
"""


# --- data for the tools -------------------------------------------------------------------------------------

def _plain(value: Any) -> Any:
    """A JSON-safe copy: NumPy scalars unwrapped, missing and infinite values as None, floats to three decimals."""
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, float):
        return round(value, 3) + 0.0 if math.isfinite(value) else None
    return value


def _table(frame: pd.DataFrame) -> dict[str, Any]:
    return {"columns": list(frame.columns), "rows": [list(row) for row in frame.itertuples(index=False, name=None)]}


def _curves(frame: pd.DataFrame) -> dict[str, dict[str, dict[str, list[Any]]]]:
    """duid -> basis -> measure -> one value per horizon."""
    keys, measures = [h.key for h in HORIZONS], list(frame.columns[3:])
    found: dict[str, dict[str, dict[str, list[Any]]]] = {}
    for (duid, basis), rows in frame.groupby(["duid", "basis"], sort=False):
        rows = rows.set_index("horizon").reindex(keys)
        found.setdefault(duid, {})[basis] = {m: rows[m].tolist() for m in measures}
    return found


def _units(bundle: AnalysisBundle) -> list[dict[str, Any]]:
    curves, rows = _curves(bundle.unit_curves), []
    kept = ("duid", "region", "mw", "mwh", "hours", "status", "label", "label_basis", "open_slots", "open_share",
            "is_default", "assumed_low", "assumed_central", "assumed_high")
    for u in bundle.units.to_dict("records"):
        rows.append({**{k: u[k] for k in kept}, "name": unit_name(u["duid"], u["name"]), "group": u["archetype"],
                     **{k: clean_text(u[k]) for k in ("participant", "tier", "owner_note", "basis")},
                     "curves": curves.get(u["duid"], {})})
    return rows


def build_payload(bundle: AnalysisBundle) -> dict[str, Any]:
    """Everything the two tools read, as plain JSON types."""
    window = bundle.window
    windows = [{"key": k, "title": f"Ending {clock(5 * hi)}" if lo == hi else period_span(lo, hi)}
               for k, (lo, hi) in WINDOWS.items()]
    return _plain({
        "version": bundle.config.version,
        "window": {"first": window.first, "as_of": window.as_of, "days": len(window.days),
                   "span": span_text(window.first, window.as_of)},
        "anchor": ANCHOR, "late": LATE, "peak": PEAK,
        "horizons": [{"key": h.key, "label": h.label, "short": h.short, "desc": h.desc} for h in HORIZONS],
        "regions": [{"key": r, "name": REGION_NAMES[r]} for r in SCOPES],
        "scenarios": [{"key": s, "title": SCENARIO_TITLES[s], "note": SCENARIO_NOTES[s]} for s in SCENARIOS],
        "windows": windows,
        "regimes": [{"key": r, "title": REGIME_TEXT[r][0], "note": REGIME_TEXT[r][1]} for r in REGIMES],
        "groups": STRATEGY_TITLES, "statuses": STATUS_TITLES,
        "fleet": _table(bundle.fleet), "lookup": _table(Facts(bundle).lookup.drop(columns="horizon_label")),
        "units": _units(bundle),
    })


def _script_json(payload: Mapping[str, Any]) -> str:
    """Strict JSON for a script element. Escaping '<' covers both '</' and '<!--'."""
    return json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


# --- report text --------------------------------------------------------------------------------------------

def _data_uri(path: Path, mime: str) -> tuple[str, bytes]:
    data = Path(path).read_bytes()
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}", data


def _figures(html: str, charts: Mapping[str, Path]) -> str:
    files = {Path(p).name: Path(p) for p in charts.values()}

    def figure(match: re.Match[str]) -> str:
        name = match["src"].rsplit("/", 1)[-1]
        if name not in files or not files[name].is_file():
            raise MissingInputError(f"report image not found: {match['src']}")
        uri, data = _data_uri(files[name], "image/png")
        width, height = struct.unpack(">II", data[16:24])
        return (f'<figure class="chart"><div class="chart-scroll"><img src="{uri}" alt="{match["alt"]}" width="{width}" '
                f'height="{height}"></div><figcaption>{match["caption"] or match["alt"]}</figcaption></figure>')

    return re.sub(r'<p><img alt="(?P<alt>[^"]*)" src="(?P<src>[^"]+)"\s*/?></p>(?:\s*<p><em>(?P<caption>Figure .*?)</em></p>)?',
                  figure, html, flags=re.S)


def _tables(html: str) -> str:
    def table(match: re.Match[str]) -> str:
        caption = match["caption"] or "Table"
        rows, previous = [], None
        firsts = re.findall(r"<tr>\s*<td[^>]*>(.*?)</td>", match["table"], flags=re.S)
        grouped = len(set(firsts)) < len(firsts)
        for row in re.split(r"(?=<tr>)", match["table"]):
            first = re.match(r"<tr>\s*<td[^>]*>(.*?)</td>", row, flags=re.S)
            if grouped and first and first[1] != previous:
                row, previous = row.replace("<tr>", '<tr class="group-start">', 1), first[1]
            rows.append(row)
        label = escape(re.sub(r"<[^>]+>", "", caption).split(":")[0], quote=True)
        return (f'<figure class="table"><div class="table-scroll" role="region" aria-label="{label}" tabindex="0">'
                f'{"".join(rows)}</div><figcaption>{caption}</figcaption></figure>')

    return re.sub(r"(?P<table><table>.*?</table>)(?:\s*<p><em>(?P<caption>Table .*?)</em></p>)?", table, html, flags=re.S)


def _callouts(html: str) -> str:
    def callout(match: re.Match[str]) -> str:
        kind = match["kind"].lower()
        return (f'<aside class="callout callout-{kind}"><p class="callout-kind">{kind.capitalize()}</p>'
                f'<p class="callout-title">{match["title"]}</p><p>{match["text"].strip()}</p></aside>')

    return re.sub(r"<blockquote>\s*<p>\[!(?P<kind>[A-Z]+)\]\s*<strong>(?P<title>.*?)</strong>(?P<text>.*?)</p>\s*</blockquote>",
                  callout, html, flags=re.S)


def _citations(html: str) -> str:
    """Link citations to local source titles. Markdown retains the original web addresses."""
    known = set(re.findall(r"<li>\s*<strong>\[(\d+)\]</strong>", html))
    html = re.sub(r"(?<!<strong>)\[(\d+)\]", lambda m: f'<a class="cite" href="#source-{m[1]}">[{m[1]}]</a>'
                  if m[1] in known else m[0], html)
    html = re.sub(r"<li>\s*<strong>\[(\d+)\]</strong>", r'<li id="source-\1"><strong>[\1]</strong>', html)
    return re.sub(r' <a href="https?://[^"]+">[^<]+</a>(?=</li>)', "", html)


def _split_front(html: str) -> tuple[str, str, str, str]:
    """Title, subtitle, scope note and the rest. Parts that are absent come back empty."""
    title = subtitle = scope = ""
    if m := re.search(r"<h1[^>]*>(.*?)</h1>", html, flags=re.S):
        title, html = m[1], html.replace(m[0], "", 1)
        if m := re.match(r"\s*<p><em>(.*?)</em></p>", html, flags=re.S):
            subtitle, html = m[1], html[m.end():]
        if m := re.match(r"\s*<p>(<strong>[^<]*Note:</strong>.*?)</p>", html, flags=re.S):
            scope, html = m[1], html[m.end():]
    return title, subtitle, scope, html


def _chapters(html: str) -> tuple[list[str], list[tuple[str, str]]]:
    """Wrap each second-level heading and its text in a section, add the tools, and list the navigation links."""
    lead, *parts = re.split(r"(?=<h2\b)", html)
    short = dict(SECTIONS)
    chapters, links = [lead] if lead.strip() else [], []
    tools = {SECTIONS[TABLES_SECTION - 1][0]: (ESTIMATOR, ("estimator", "Estimator")),
             SECTIONS[SOURCES_SECTION - 1][0]: (EXPLORER, ("explorer", "Explorer"))}
    for part in parts:
        anchor, heading = re.match(r'<h2 id="([^"]+)">(.*?)</h2>', part, flags=re.S).groups()
        name = re.sub(r"^\d+\.\s*", "", heading)
        if name in tools:
            block, link = tools.pop(name)
            chapters.append(block)
            links.append(link)
        chapters.append(f'<section class="chapter" aria-labelledby="{anchor}">{part}</section>')
        links.append((anchor, short.get(name, name.removeprefix("Executive "))))
    for block, link in tools.values():
        chapters.append(block)
        links.append(link)
    return chapters, links


# --- page ---------------------------------------------------------------------------------------------------

def _size(n: int) -> str:
    return f"{n / 1024:,.0f} KB" if n >= 1024 else f"{n} bytes"


def _evidence(evidence: Mapping[str, Path]) -> str:
    cards = []
    for key, path in evidence.items():
        path = Path(path)
        title, text = EVIDENCE.get(key) or (path.stem.replace("_", " ").capitalize(), "Supporting table.")
        is_csv = path.suffix.lower() == ".csv"
        uri, data = _data_uri(path, "text/csv" if is_csv else "application/octet-stream")
        facts = _size(len(data))
        if is_csv:
            rows = sum(1 for _ in csv.reader(io.StringIO(data.decode("utf-8-sig")))) - 1
            facts = f"{max(rows, 0):,} row{'' if rows == 1 else 's'}, {facts}"
        cards.append(f'<li class="card"><h3>{escape(title)}</h3><p>{escape(text)}</p><p class="hint">{facts}</p>'
                     f'<a class="button" download="{escape(path.name, quote=True)}" href="{uri}">Download '
                     f'{escape(path.suffix.lstrip(".").upper() or "file")}<span class="visually-hidden">: {escape(title)}</span>'
                     "</a></li>")
    if not cards:
        return ""
    return ('<section class="tool" id="evidence" aria-labelledby="evidence-title"><h2 id="evidence-title">Evidence Downloads</h2>'
            f'<p>The tables behind this report, embedded in the page. The lookup covers every starting point. Additions in the '
            f'battery, group and half-hour files start at the {BID_GATE}.</p><ul class="cards">{"".join(cards)}</ul></section>')


def _asset(name: str) -> str:
    return (THEME / name).read_text(encoding="utf-8")


def render_html(bundle: AnalysisBundle, markdown: str, charts: Mapping[str, Path], evidence: Mapping[str, Path]) -> str:
    """Return one HTML document that works offline, with every asset, chart and evidence file embedded."""
    body = Markdown(extensions=["tables", "toc", "sane_lists"], output_format="html").convert(markdown)
    title, subtitle, scope, body = _split_front(_citations(_callouts(_tables(_figures(body, charts)))))
    chapters, links = _chapters(body)
    downloads = _evidence(evidence)
    if downloads:
        links.append(("evidence", "Evidence"))
    cards = "".join(f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd><dd class=\"hint\">{escape(note)}</dd></div>"
                    for label, value, note in headline(bundle))
    nav = "".join(f'<a href="#{anchor}">{escape(label)}</a>' for anchor, label in links)
    window = f"{len(bundle.window.days)} trading days, {span_text(bundle.window.first, bundle.window.as_of)}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="{escape(bundle.config.version, quote=True)}">
<title>{re.sub(r"<[^>]+>", "", title) or "Battery add-backs"}</title>
<style>
{_asset("report.css")}
</style>
</head>
<body>
<a class="skip" href="#report">Skip to the report</a>
<header class="masthead">
<p class="kicker">National Electricity Market <span aria-hidden="true">·</span> {escape(window)}</p>
<h1>{title}</h1>
<p class="subtitle">{subtitle}</p>
<dl class="headline">{cards}</dl>
<p class="scope">{scope}</p>
</header>
<nav class="contents" aria-label="Report sections"><div>{nav}</div></nav>
<main id="report">
<noscript><p class="callout">The estimator and explorer need JavaScript. The reference tables hold the same peak averages.</p></noscript>
{"".join(chapters)}
{downloads}
</main>
<footer><p>{escape(bundle.config.version)} <span aria-hidden="true">·</span> data to {escape(span_text(bundle.window.as_of, bundle.window.as_of))}</p></footer>
<script type="application/json" id="report-data">{_script_json(build_payload(bundle))}</script>
<script>
{_asset("report.js")}
</script>
</body>
</html>
"""
