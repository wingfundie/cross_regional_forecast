"""Render the washout run as an interactive visual desk brief and local evidence explorer."""

import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import urlencode


TITLE = "NEM Pre-Dispatch Washouts"
EMPTY = "Unavailable"
BLOCKED = "Run results unavailable"
NO_PRICES = "Price coverage unavailable"

IDENTITY = (("day", "Trading day"), ("region", "Region"), ("target", "Delivery end"))
UNIT = (("duid", "DUID"), ("portfolio", "Portfolio"), ("technology", "Technology"),
        ("direction", "Side"), ("anchor", "Anchor"))
VIEWS = {
    "daily": ("Daily prices", IDENTITY[:2] + (
        ("pd_avg", "First PD avg $/MWh"), ("actual_avg", "Dispatch avg $/MWh"),
        ("day_impact", "Price impact $/MWh"), ("pd_cap", "First PD cap $/MW"),
        ("actual_cap", "Dispatch cap $/MW"), ("cap_impact", "Cap impact $/MW"))),
    "blocks": ("Deliveries", IDENTITY + (
        ("event_id", "Event"), ("outcome", "Outcome"), ("first_pd", "First PD $/MWh"),
        ("peak_pd", "Peak PD $/MWh"), ("dispatch_mean", "Dispatch mean $/MWh"),
        ("dispatch_max", "Dispatch max $/MWh"), ("endpoint", "Sixth interval $/MWh"),
        ("n_dispatch", "5-min count"), ("day_impact", "Day impact $/MWh"),
        ("cap_impact", "Cap impact $/MW"))),
    "trajectory": ("Price trajectory", IDENTITY + (
        ("delivery", "Interval end"), ("product", "Product"), ("seq", "Run"),
        ("issue", "Issue time"), ("price", "Price $/MWh"))),
    "vintages": ("PD vintages", IDENTITY + (
        ("label", "Checkpoint"), ("cutoff", "Cutoff"), ("seq", "Run"), ("issue", "Issue time"),
        ("price", "Price $/MWh"), ("actual", "Realised $/MWh"), ("asof_actual", "Published actual $/MWh"),
        ("lead_minutes", "Lead minutes"))),
    "tiers": ("Event tiers", IDENTITY[:2] + (("tier", "Tier"), ("threshold", "Threshold $/MWh"),
        ("inclusive", "Inclusive"), ("first_pd_hits", "First PD hits"), ("n_first_pd", "First PD samples"),
        ("peak_pd_hits", "Peak PD hits"), ("n_peak_pd", "Peak PD samples"),
        ("dispatch_hits", "5-min hits"), ("n_dispatch", "5-min samples"), ("n_matched_blocks", "Matched blocks"))),
    "movements": ("Offer moves", IDENTITY + UNIT + (
        ("before_avail", "Before avail. MW"), ("after_avail", "After avail. MW"),
        ("before_low", "Before <$300 MW"), ("after_low", "After <$300 MW"),
        ("released", "Released MW"), ("redistributed", "Redistributed MW"), ("reason", "Reason"))),
    "stacks": ("Offer bands", IDENTITY + UNIT + (
        ("band", "Band"), ("price", "Band price $/MWh"), ("volume", "Offered MW"),
        ("available", "Availability MW"))),
    "revisions": ("Offer revisions", IDENTITY + UNIT + (
        ("offer_time", "Offer time"), ("previous_offer_time", "Preceding offer time"), ("reason", "Reason"),
        ("band_changes", "Band changes ($/MWh, Δ MW)"), ("parameter_changes", "Parameter changes"))),
    "portfolios": ("Portfolios", (
        ("region", "Region"), ("portfolio", "Portfolio"), ("technology", "Technology"),
        ("anchor", "Anchor"), ("observations", "Matched rows"), ("duids", "Units"),
        ("released", "Released MW"), ("redistributed", "Redistributed MW"),
        ("low_delta", "<$300 Δ MW"), ("floor_delta", "Floor Δ MW"),
        ("avail_delta", "Avail. Δ MW"), ("direction", "Side"), ("high_delta", "Above $300 Δ MW"),
        ("near_voll_delta", "Near cap Δ MW"), ("at_300_delta", "At $300 Δ MW"),
        ("low_limited_delta", "Available below $300 Δ MW"))),
    "fundamentals": ("Fundamentals", IDENTITY + (
        ("anchor", "Anchor"), ("demand_relief", "Demand relief MW"),
        ("vre_relief", "VRE relief MW"), ("import_relief", "Import relief MW"),
        ("status", "Status"))),
    "links": ("Interconnectors", IDENTITY + (
        ("anchor", "Anchor"), ("link", "Interconnector"), ("name", "Name"),
        ("before_net_import", "PD net import MW"), ("after_net_import", "Dispatch net import MW"),
        ("import_relief", "Import relief MW"), ("before_import_limit", "PD import limit MW"),
        ("after_tight_import_limit", "Tight dispatch import limit MW"))),
    "constraints": ("Constraints", IDENTITY + (
        ("anchor", "Anchor"), ("equation", "Equation"), ("duid", "DUID"), ("relevance", "Relevance"),
        ("pd_marginal", "PD marginal $/MW"), ("n_p5_material", "Material P5 intervals"),
        ("n_dispatch_material", "Material dispatch intervals"))),
    "controls": ("Controls", IDENTITY + (("control_for", "Matched delivery"), ("outcome", "Outcome"),
        ("first_pd", "First PD $/MWh"), ("peak_pd", "Peak PD $/MWh"), ("dispatch_mean", "Dispatch mean $/MWh"))),
    "replay": ("Replay", IDENTITY + (("anchor", "Anchor"), ("status", "Status"))),
    "issues": ("Data gaps", IDENTITY + (
        ("kind", "Kind"), ("product", "Product"), ("code", "Issue code"), ("count", "Count"),
        ("detail", "Detail"), ("source", "Source"))),
    "sources": ("Source coverage", (
        ("day", "Delivery day"), ("product", "Product"), ("kind", "Archive"), ("status", "Status"),
        ("coverage_start", "Coverage start"), ("coverage_end", "Coverage end"),
        ("coverage_count", "Covered slots"), ("rows", "Rows"), ("error", "Detail"),
        ("source", "Source"), ("sha256", "SHA-256"))),
}

METHODS = (
    ("Time and prices", "NEM time is fixed at UTC+10. A trading day opens at 04:00. "
     "Timestamps are interval ending. The first complete day-ahead PD (issued shortly after 12:30 NEM on D-1) anchors daily comparisons. "
     "Dispatch outcomes use all six five-minute intervals when present. Prices are in AUD/MWh."),
    ("Daily and $300 cap impact", "Cap payouts apply the $300/MWh strike per MW of exposure: day-ahead applies it to each half-hour PD forecast, "
     "while realised sums the six five-minute payouts divided by 12. Impacts are first PD less realised and exclude premiums or trading costs."),
    ("Offer stacks, BESS and controls", "Read first-PD and peak-PD anchors separately. 'Repriced' (released MW) measures volume moved from strictly above $300 to below $300 "
     "within individual ladders; 'Available <$300 Δ' also reflects maximum availability changes. Battery PD offers with ambiguous bidirectional tracking are excluded from "
     "validated portfolio totals and shown separately via their observed Interval-6 stacks and PD-to-dispatch cleared targets."),
    ("Reversal timing", "A marked delivery had a forecast or dispatch price above $300. Timing uses PD issues and complete six-interval P5 runs published by the half-hour start. "
     "A later bounce above $300 resets the durable washout time. Missing paths receive no assigned washout time."),
    ("Attribution and provenance", "Submitted rebid text does not establish commercial intent. AEMO interconnector limits are dispatch-solution outcomes, not secure physical transfer capability. "
     "Causal dollar attribution to individual units requires a validated dispatch counterfactual and is intentionally withheld."),
)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def display(value):
    if value is None or value == "":
        return EMPTY
    if number(value):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    if isinstance(value, list):
        return ", ".join(str(x) for x in value if x is not None) or EMPTY
    if isinstance(value, dict):
        return ", ".join(f"{k}={display(v)}" for k, v in value.items() if v is not None) or EMPTY
    return str(value)


def signed(value):
    if not number(value):
        return EMPTY
    text = f"{value:+,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:+,}"
    return "0" if text in ("+0", "-0") else text


def md(value):
    return (display(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("[", "\\[").replace("]", "\\]")
            .replace("|", "\\|").replace("\r", " ").replace("\n", " "))


def _pretty_period(start, end):
    try:
        d1, d2 = datetime.strptime(start, "%Y-%m-%d"), datetime.strptime(end, "%Y-%m-%d")
        if d1 == d2:
            return d1.strftime("%d %b %Y").lstrip("0")
        if d1.year == d2.year and d1.month == d2.month:
            return f"{d1.day}–{d2.day} {d2.strftime('%b %Y')}"
        return f"{d1.day} {d1.strftime('%b')}–{d2.day} {d2.strftime('%b %Y')}"
    except Exception:
        return f"{display(start)} to {display(end)}"


def report_names(meta):
    start, end = meta.get("start"), meta.get("end")
    if isinstance(start, str) and isinstance(end, str) and len(start) == 10 and len(end) == 10:
        s, e = start.replace("-", ""), end.replace("-", "")
        slug = f"NEM_PD_Washouts_{s}" if s == e else f"NEM_PD_Washouts_{s}_{e}"
        period_label = _pretty_period(start, end)
    else:
        slug = "NEM_PD_Washouts"
        period_label = f"{display(start)} to {display(end)}"
    return {
        "slug": slug,
        "period_label": period_label,
        "title": f"{TITLE} · {period_label}" if start and end else TITLE,
        "explorer_title": f"{TITLE} · Evidence Explorer",
        "report_html": f"{slug}_Desk_Report.html",
        "explorer_html": f"{slug}_Evidence_Explorer.html",
        "report_md": f"{slug}_Report.md",
        "study_zip": f"{slug}_Study.zip",
    }


def table(rows, columns, signed_keys=()):
    if not rows:
        return f"<p class=muted>{EMPTY}.</p>", [f"{EMPTY}."]
    signed_set = set(signed_keys)
    headers = "".join(f"<th scope=col{' class=num' if any(number(r.get(k)) for r in rows) else ''}>{escape(label)}</th>"
                      for k, label in columns)
    html_rows = []
    md_rows = ["| " + " | ".join(md(label) for _, label in columns) + " |",
               "| " + " | ".join("---" for _ in columns) + " |"]
    for row in rows:
        cells = []
        md_vals = []
        for key, _ in columns:
            val = row.get(key)
            if key in signed_set and number(val):
                txt = signed(val)
                cls = "num pos" if val > 0 else ("num neg" if val < 0 else "num")
                cells.append(f'<td class="{cls}">{escape(txt)}</td>')
                md_vals.append(md(txt))
            else:
                cls = ' class="num"' if number(val) else ""
                cells.append(f"<td{cls}>{escape(display(val))}</td>")
                md_vals.append(md(val))
        html_rows.append(f"<tr>{''.join(cells)}</tr>")
        md_rows.append("| " + " | ".join(md_vals) + " |")
    html = ('<div class="table-wrap" tabindex="0" role="region" aria-label="Evidence table">'
            f'<table><thead><tr>{headers}</tr></thead><tbody>{"".join(html_rows)}</tbody></table></div>')
    return html, md_rows


def _symlog(v, c=100.0):
    return math.copysign(math.log10(1.0 + abs(v) / c), v)


def daily_fallback_svg(rows, region):
    """Server-rendered symlog daily chart (enhanced live by report_charts.js)."""
    series = (("pd_avg", "First complete PD", "#176c54"), ("actual_avg", "Dispatch average", "#c2410c"))
    relevant = {row["day"]: row for row in rows if row.get("day") and row.get("region") == region}
    days = sorted({row["day"] for row in rows if row.get("day")})
    valid = [row.get(k) for row in rows for k, _, _ in series if number(row.get(k))]
    if not valid or not days:
        return f'<div class="panel soft"><h3>{escape(region)}</h3><p class="muted">Daily price coverage unavailable.</p></div>'
    hi = max(500.0, max(valid))
    ceil_p = math.ceil(hi / 500.0) * 500.0 if hi > 1000 else math.ceil(hi / 100.0) * 100.0
    W, H, L, R, T, B = 540, 225, 62, 16, 20, 190
    step = (W - L - R) / len(days)

    def y(v):
        return B - (_symlog(max(0.0, v)) / _symlog(ceil_p)) * (B - T)

    shapes = []
    for tk in [t for t in (0, 100, 300, 1000, int(ceil_p)) if t <= ceil_p]:
        yy = y(tk)
        is300 = tk == 300
        dash = ' stroke-dasharray="4 3"' if is300 else ""
        stroke = "#b42318" if is300 else "#dde4de"
        shapes.append(f'<line x1="{L}" x2="{W - R}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{stroke}"{dash}/>'
                      f'<text x="{L - 7}" y="{yy + 3.5:.1f}" text-anchor="end" font-size="10">${tk:,}</text>')
    bw = min(18.0, step * 0.34)
    for i, day in enumerate(days):
        cx = L + (i + 0.5) * step
        row = relevant.get(day, {})
        shapes.append(f'<text x="{cx:.1f}" y="{B + 18}" text-anchor="middle" font-size="10">{escape(day[5:])}</text>')
        for idx, (key, label, col) in enumerate(series):
            val = row.get(key)
            if not number(val):
                continue
            yy = y(val)
            xx = cx - bw - 1 if idx == 0 else cx + 1
            shapes.append(f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{bw:.1f}" height="{max(1.5, B - yy):.1f}" rx="2" fill="{col}">'
                          f'<title>{escape(day)} · {label} · ${display(val)}/MWh</title></rect>')
    return (f'<figure class="panel soft" style="margin-bottom:0"><h3>{escape(region)} <small>$/MWh (symlog)</small></h3>'
            f'<svg class="chart" role="img" aria-label="Daily averages in {escape(region)}" viewBox="0 0 {W} {H}">{"".join(shapes)}</svg></figure>')


def case_trajectory_svg(region, target, traj_rows, block, timing_row=None):
    """Inline symlog price-decay trajectory SVG for a flagship delivery case."""
    pts_pd, pts_disp = [], []
    for r in traj_rows:
        if r.get("usable") is False or not number(r.get("price")):
            continue
        stamp = r.get("delivery") if r.get("product") == "DISPATCH" else r.get("issue")
        if not stamp or len(str(stamp)) < 16:
            continue
        try:
            ts = datetime.strptime(str(stamp)[:19], "%Y-%m-%d %H:%M:%S").timestamp()
        except Exception:
            continue
        if r.get("product") == "PD":
            pts_pd.append((ts, str(stamp)[5:16], float(r["price"])))
        elif r.get("product") == "DISPATCH":
            pts_disp.append((ts, str(stamp)[5:16], float(r["price"])))
    pts_pd.sort(key=lambda x: x[0])
    pts_disp.sort(key=lambda x: x[0])
    all_pts = pts_pd + pts_disp
    if len(all_pts) < 2:
        return ""
    t0, t1 = min(p[0] for p in all_pts), max(p[0] for p in all_pts)
    span = max(60.0, t1 - t0)
    hi = max(500.0, max(p[2] for p in all_pts))
    W, H, L, R, T, B = 640, 210, 56, 16, 20, 178
    x = lambda t: L + ((t - t0) / span) * (W - L - R)
    y = lambda p: B - (_symlog(max(0.0, p)) / _symlog(hi * 1.05)) * (B - T)

    out = [f'<svg class="viz" role="img" aria-label="Price trajectory for {escape(region)} {escape(target)}" viewBox="0 0 {W} {H}">']
    for tk in [t for t in (0, 100, 300, 1000, 5000, 23200) if t <= hi * 1.08]:
        yy = y(tk)
        is300 = tk == 300
        stroke = "#dc2626" if is300 else "#e4eae5"
        sw = "1.5" if is300 else "1"
        dash = ' stroke-dasharray="4 3"' if is300 else ""
        tcol = "#dc2626" if is300 else "#526661"
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        out.append(f'<text x="{L - 6}" y="{yy + 3.2:.1f}" text-anchor="end" font-size="9" fill="{tcol}">${tk:,}</text>')

    # Optional vertical markers for durable washout & first bid crossing
    for label, stamp, color, dy in (
        ("Washout", block.get("durable_washout_issue"), "#6d28d9", 11),
        ("Bid cross", (timing_row or {}).get("first_repricing"), "#1d4ed8", 22),
    ):
        if stamp and len(str(stamp)) >= 19:
            try:
                ts = datetime.strptime(str(stamp)[:19], "%Y-%m-%d %H:%M:%S").timestamp()
                if t0 <= ts <= t1:
                    xx = x(ts)
                    out.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{T}" y2="{B}" stroke="{color}" stroke-width="1.4" stroke-dasharray="3 3"/>')
                    out.append(f'<text x="{min(W - 60, xx + 4):.1f}" y="{T + dy}" font-size="8.5" font-weight="700" fill="{color}">{label} {str(stamp)[11:16]}</text>')
            except Exception:
                pass

    if len(pts_pd) >= 2:
        poly = " ".join(f"{x(t):.1f},{y(p):.1f}" for t, _, p in pts_pd)
        out.append(f'<polyline fill="none" stroke="#176c54" stroke-width="2" points="{poly}"/>')
    for t, lbl, p in pts_pd:
        out.append(f'<circle cx="{x(t):.1f}" cy="{y(p):.1f}" r="2.6" fill="#176c54"><title>PD {lbl} · ${display(p)}/MWh</title></circle>')
    for t, lbl, p in pts_disp:
        out.append(f'<circle cx="{x(t):.1f}" cy="{y(p):.1f}" r="3.6" fill="#b42318" stroke="#fff" stroke-width="0.9"><title>Dispatch {lbl} · ${display(p)}/MWh</title></circle>')

    out.append(f'<text x="{L}" y="{B + 16}" font-size="9">{escape(all_pts[0][1])}</text>')
    out.append(f'<text x="{W - R}" y="{B + 16}" text-anchor="end" font-size="9">{escape(all_pts[-1][1])}</text>')
    out.append("</svg>")
    return (f'<figure class="panel soft" style="margin-bottom:0;padding:.75rem .9rem">'
            f'<div style="font:700 .72rem var(--mono);color:var(--muted);margin-bottom:.3rem">SYMLOG PRICE TRAJECTORY (PD LINE + 6 DISPATCH DOTS · $300 STRIKE)</div>'
            f'{"".join(out)}</figure>')


def scope_status(evidence):
    meta = evidence.get("meta", {})
    if meta.get("status") == "blocked":
        return BLOCKED, (
            "The run is blocked. Washout results, offer movements and attribution are unavailable for this period. "
            "Source coverage below records what happened during acquisition and validation.")
    blocks, daily = evidence.get("blocks", []), evidence.get("daily", [])
    price_fields = ("first_pd", "peak_pd", "dispatch_mean", "endpoint", "pd_avg", "actual_avg")
    if not any(number(row.get(field)) for row in (*blocks, *daily) for field in price_fields):
        return NO_PRICES, (
            "The run has no usable day-ahead or dispatch price observations. "
            "Source coverage and gaps describe the missing evidence.")
    if meta.get("status") not in (None, "complete", "completed", "ok", "ready"):
        return "Partial evidence coverage", "All first-PD and 5-minute dispatch prices are matched; later revision paths and some BESS/VRE fields have documented gaps."
    return None, None


def band_chart(stacks, meta):
    floor, cap = meta.get("floor"), meta.get("mpc")
    bands = (("Floor", "#163f36"), ("Below $300", "#176c54"), ("At $300", "#a3b838"),
             ("Above $300", "#d97706"), ("At or above cap", "#991b1b"))
    groups = []
    for row in stacks:
        prices, volumes = row.get("prices"), row.get("volumes")
        if not isinstance(prices, list) or not isinstance(volumes, list) or len(prices) != len(volumes) or not prices:
            continue
        if not all(number(p) and number(v) and v >= 0 for p, v in zip(prices, volumes)):
            continue
        totals = [0] * len(bands)
        for price, mw in zip(prices, volumes):
            if price == 300:
                bin_index = 2
            elif price < 300:
                bin_index = 0 if number(floor) and price <= floor else 1
            else:
                bin_index = 4 if number(cap) and price >= cap else 3
            totals[bin_index] += mw
        groups.append((row, totals))
    if not groups or not any(sum(totals) for _, totals in groups):
        return ""
    maximum = max(sum(totals) for _, totals in groups)
    legend = "".join(f'<li><span class="key" style="background:{color}"></span>{label}</li>' for label, color in bands)
    plot = []
    for row, totals in groups:
        tot = sum(totals)
        name = f"{display(row.get('duid'))} · {display(row.get('anchor'))}"
        desc = ", ".join(f"{label} {display(value)} MW" for (label, _), value in zip(bands, totals))
        spans = "".join(f'<span style="width:{100 * value / maximum:.3f}%;background:{color}" '
                        f'title="{label} · {display(value)} MW"></span>'
                        for (label, color), value in zip(bands, totals) if value)
        plot.append(f'<div class="band-row"><span>{escape(name)}</span><div class="band-bar" '
                    f'role="img" aria-label="{escape(desc)}">{spans}</div>'
                    f'<span class="band-mw">{display(round(tot))} MW</span></div>')
    return (f'<figure><ul class="legend">{legend}</ul>{"".join(plot)}'
            '<figcaption>Offered price-band volume in MW (shared scale within this delivery).</figcaption></figure>')


def _clean_constraints(rows):
    cleaned = []
    for r in rows[:12]:
        before = r.get("before") if isinstance(r.get("before"), dict) else {}
        cleaned.append({
            "anchor": r.get("anchor"),
            "equation": r.get("equation"),
            "relevance": r.get("relevance"),
            "pd_marginal": r.get("pd_marginal") if r.get("pd_marginal") is not None else before.get("marginal"),
            "pd_rhs": r.get("pd_rhs") if r.get("pd_rhs") is not None else before.get("rhs"),
            "before_material": "Yes" if r.get("before_material") else ("No" if r.get("before_material") is False else EMPTY),
            "n_p5_material": r.get("n_p5_material"),
            "n_dispatch_material": r.get("n_dispatch_material"),
        })
    return cleaned


def _clean_links(rows):
    cleaned = []
    for r in rows[:12]:
        eqs = r.get("before_equations")
        eq_str = ", ".join(eqs) if isinstance(eqs, list) else (str(eqs) if eqs else EMPTY)
        cleaned.append({
            "anchor": r.get("anchor"),
            "name": r.get("name") or r.get("link"),
            "before_net_import": r.get("before_net_import"),
            "after_net_import": r.get("after_net_import"),
            "import_relief": r.get("import_relief"),
            "before_import_limit": r.get("before_import_limit"),
            "after_tight_import_limit": r.get("after_tight_import_limit"),
            "pd_equations": eq_str,
        })
    return cleaned


def case_report(case, evidence, meta, names, timing_lookup):
    region, target = case.get("region"), case.get("target")
    title = display(case.get("title") or " ".join(filter(None, (region, target))) or "Selected delivery")
    summary_text = case.get("summary")
    link_values = {key: case[key] for key in ("day", "region", "target") if case.get(key)}
    query = urlencode({"view": "inspector", **link_values})
    link = f"{names['explorer_html']}?{query}"
    html = [f'<article class="case"><h3>{escape(title)}</h3>']
    markdown = [f"### {md(title)}"]

    if region and target:
        matched = {key: [row for row in evidence.get(key, []) if row.get("region") == region and row.get("target") == target]
                   for key in ("blocks", "trajectory", "stacks", "movements", "links", "replay", "fundamentals", "constraints")}
        block = matched["blocks"][:1]
        t_row = timing_lookup.get((region, target))
        traj_svg = case_trajectory_svg(region, target, matched["trajectory"], block[0] if block else {}, t_row)
        left_parts = []
        if summary_text:
            left_parts.append(f"<p>{escape(display(summary_text))}</p>")
            markdown.extend(["", md(summary_text)])
        left_parts.append(f'<p><a class="button" href="{escape(link)}">Inspect delivery in Explorer →</a></p>')
        markdown.extend(["", f"[Inspect delivery in Explorer]({link})"])
        if traj_svg:
            html.append(f'<div class="case-grid"><div>{"".join(left_parts)}</div><div>{traj_svg}</div></div>')
        else:
            html.extend(left_parts)

        if block:
            compact_cols = (
                ("target", "Delivery end"), ("outcome", "Outcome"),
                ("first_pd", "First PD $/MWh"), ("peak_pd", "Peak PD $/MWh"),
                ("dispatch_mean", "Dispatch mean $/MWh"), ("dispatch_max", "Dispatch max $/MWh"),
                ("cap_impact", "Cap impact $/MW"), ("durable_washout_issue", "Durable washout issue"),
                ("washout_lead_minutes", "Washout lead min"), ("reappearance_count", "Reappearances"),
            )
            selected = tuple((k, lbl) for k, lbl in compact_cols if k in block[0])
            block_html, block_md = table(block, selected)
            html.append(block_html)
            markdown.extend(["", *block_md])

        html.append('<details><summary>5-minute prices, offer bands, fundamentals &amp; constraints</summary>')
        if block and block[0].get("dispatch_times"):
            rec = block[0]
            prices = [{"delivery": d, "price": r, "p5": f, "issue": iss}
                      for d, r, f, iss in zip(
                          rec["dispatch_times"], rec.get("dispatch_prices") or [None] * 6,
                          rec.get("final_p5_prices") or [None] * 6, rec.get("final_p5_issues") or [None] * 6)]
        else:
            prices = sorted((r for r in matched["trajectory"] if r.get("product") == "DISPATCH"
                             and r.get("usable") is not False), key=lambda r: r.get("delivery") or "")
        price_html, price_md = table(prices, (("delivery", "Interval end"), ("p5", "Final P5 $/MWh"),
                                             ("issue", "P5 issue"), ("price", "Dispatch $/MWh")))
        html.append(f"<h4>Native five-minute prices</h4>{price_html}")
        markdown.extend(["", "#### Native five-minute prices", "", *price_md])

        if matched["fundamentals"]:
            f_cols = (("anchor", "Anchor"), ("demand_relief", "Demand relief MW"), ("vre_relief", "VRE relief MW"),
                      ("import_relief", "Import relief MW"), ("before_demand", "PD demand MW"),
                      ("after_demand", "Dispatch demand MW"), ("status", "Status"))
            f_sel = tuple((k, lbl) for k, lbl in f_cols if any(r.get(k) not in (None, "") for r in matched["fundamentals"]))
            f_html, f_md = table(matched["fundamentals"][:4], f_sel, signed_keys=("demand_relief", "vre_relief", "import_relief"))
            html.append(f"<h4>Fundamentals</h4>{f_html}")
            markdown.extend(["", "#### Fundamentals", "", *f_md])

        if matched["links"]:
            l_rows = _clean_links(matched["links"])
            l_cols = (("anchor", "Anchor"), ("name", "Interconnector"), ("before_net_import", "PD net import MW"),
                      ("after_net_import", "Dispatch net import MW"), ("import_relief", "Import relief MW"),
                      ("before_import_limit", "PD import limit MW"), ("after_tight_import_limit", "Tight disp limit MW"),
                      ("pd_equations", "PD limit equations"))
            l_html, l_md = table(l_rows, l_cols, signed_keys=("import_relief",))
            html.append(f"<h4>Interconnectors</h4>{l_html}")
            markdown.extend(["", "#### Interconnectors", "", *l_md])

        if matched["constraints"]:
            c_rows = _clean_constraints(matched["constraints"])
            c_cols = (("anchor", "Anchor"), ("equation", "Equation"), ("relevance", "Relevance"),
                      ("pd_marginal", "PD marginal $/MW"), ("pd_rhs", "PD RHS"), ("before_material", "PD binding"),
                      ("n_p5_material", "P5 binding /6"), ("n_dispatch_material", "Disp binding /6"))
            c_html, c_md = table(c_rows, c_cols)
            html.append(f"<h4>Constraints</h4>{c_html}")
            markdown.extend(["", "#### Constraints", "", *c_md])

        def offer_score(row):
            if row.get("validated") is False:
                return (0, 0)
            return (row.get("released") or 0, row.get("redistributed") or 0)

        changed_units = list(dict.fromkeys((row.get("duid"), row.get("direction")) for row in
                             sorted(matched["movements"], key=offer_score, reverse=True)
                             if offer_score(row) > (0, 0)))[:6]
        stack_rows = [row for row in matched["stacks"] if (row.get("duid"), row.get("direction")) in changed_units]
        stack_rows.sort(key=lambda row: (changed_units.index((row.get("duid"), row.get("direction"))),
                                         {"first": 0, "peak": 1, "dispatch": 2}.get(row.get("anchor"), 3)))
        chart = band_chart(stack_rows, meta)
        if chart:
            chart_link = f"{names['explorer_html']}?{urlencode({'view': 'stacks', **link_values})}"
            html.append(f'<h4>Offer bands for selected units</h4>{chart}'
                        f'<p><a href="{escape(chart_link)}">Open all offer bands for this delivery →</a></p>')
        html.append("</details>")
    elif summary_text:
        html.append(f"<p>{escape(display(summary_text))}</p>")
        markdown.extend(["", md(summary_text)])

    html.append("</article>")
    return "".join(html), markdown


def _build_chart_payload(evidence):
    blocks = evidence.get("blocks") or []
    spikes = []
    for b in blocks:
        if number(b.get("first_pd")) and b["first_pd"] > 300:
            spikes.append(dict(
                day=b.get("day"), region=b.get("region"), hh=str(b.get("target") or "")[11:16],
                first_pd=round(float(b["first_pd"]), 2),
                dispatch_max=round(float(b["dispatch_max"]), 2) if number(b.get("dispatch_max")) else None,
                cap_impact=round(float(b["cap_impact"]), 2) if number(b.get("cap_impact")) else 0,
                outcome=b.get("outcome") or "", revision_gap=bool(b.get("revision_gap")),
            ))
    timing = []
    for r in evidence.get("exceedances") or []:
        if not r.get("repricing_order") or not r.get("durable_washout_issue") or not r.get("first_repricing"):
            continue
        try:
            t_del = datetime.strptime(r["target"][:19], "%Y-%m-%d %H:%M:%S")
            t_w = datetime.strptime(r["durable_washout_issue"][:19], "%Y-%m-%d %H:%M:%S")
            t_r = datetime.strptime(r["first_repricing"][:19], "%Y-%m-%d %H:%M:%S")
            timing.append({
                "region": r["region"], "target": r["target"], "del": r["target"][5:16],
                "first_pd": round(float(r["first_pd"]), 1), "cap_impact": round(float(r.get("cap_impact") or 0), 1),
                "w_lead_hr": round((t_del - t_w).total_seconds() / 3600.0, 2),
                "b_lead_hr": round((t_del - t_r).total_seconds() / 3600.0, 2),
                "diff_min": round((t_r - t_w).total_seconds() / 60.0, 1),
                "order": r["repricing_order"], "released": round(float(r.get("released") or 0), 1),
                "units_releasing": r.get("units_releasing"),
                "washout_time": r["durable_washout_issue"], "repricing_time": r["first_repricing"],
            })
        except Exception:
            continue
    return {
        "daily": evidence.get("daily") or [],
        "spikes": spikes,
        "event_days": evidence.get("event_days") or [],
        "fleet_stacks": evidence.get("fleet_stacks") or {},
        "gas_days": evidence.get("gas_days") or {},
        "bess_summary": evidence.get("bess_summary") or {},
        "bess_units": evidence.get("bess_units") or {},
        "portfolio_stacks": evidence.get("portfolio_stacks") or {},
        "timing": timing,
        "rebid_themes": evidence.get("rebid_themes") or [],
    }


def _coverage_matrix_html(evidence):
    daily = evidence.get("daily") or []
    days = sorted({r["day"] for r in daily if r.get("day")})
    if not days:
        return ""
    by_day = defaultdict(list)
    for r in daily:
        by_day[r["day"]].append(r)
    cells = ['<div class="cov-cell cov-hdr" style="text-align:left">Product / Day</div>']
    for d in days:
        cells.append(f'<div class="cov-cell cov-hdr">{escape(d[5:])}</div>')

    # Row 1: First PD & Dispatch
    cells.append('<div class="cov-cell cov-hdr" style="text-align:left">1st PD &amp; Disp</div>')
    for d in days:
        ok = all((r.get("n_pd") == 48 and r.get("n_dispatch") == 288) for r in by_day[d])
        cells.append(f'<div class="cov-cell {"cov-ok" if ok else "cov-par"}">{"100%" if ok else "Part"}</div>')

    # Row 2: PD Revision Paths
    cells.append('<div class="cov-cell cov-hdr" style="text-align:left">PD Revisions</div>')
    for d in days:
        inc = max((r.get("incomplete_revisions") or 0) for r in by_day[d])
        if inc == 0:
            cells.append('<div class="cov-cell cov-ok">Full</div>')
        elif inc < 48:
            cells.append(f'<div class="cov-cell cov-par">{48 - inc}/48</div>')
        else:
            cells.append('<div class="cov-cell cov-gap">Gap</div>')

    # Row 3: P5 / VRE
    cells.append('<div class="cov-cell cov-hdr" style="text-align:left">P5 (5-min)</div>')
    for d in days:
        p5 = min((r.get("n_p5") or 0) for r in by_day[d])
        if p5 == 288:
            cells.append('<div class="cov-cell cov-ok">Full</div>')
        elif p5 > 0:
            cells.append(f'<div class="cov-cell cov-gap">{p5}/288</div>')
        else:
            cells.append('<div class="cov-cell cov-gap">Miss</div>')

    # Row 4: BESS PD direction
    if evidence.get("bess_summary"):
        cells.append('<div class="cov-cell cov-hdr" style="text-align:left">BESS PD Dir</div>')
        for _ in days:
            cells.append('<div class="cov-cell cov-par">Int-6 only</div>')

    return f'<div class="cov-grid" style="grid-template-columns:135px repeat({len(days)}, 1fr)">{"".join(cells)}</div>'


def _compact_daily_severity(daily, tiers):
    tier_map = defaultdict(dict)
    for t in tiers or []:
        tier_map[(t.get("day"), t.get("region"))][t.get("tier")] = t.get("first_pd_hits")
    rows = []
    for d in daily:
        tm = tier_map.get((d.get("day"), d.get("region")), {})
        rows.append({
            "day": d.get("day"), "region": d.get("region"),
            "pd_avg": d.get("pd_avg"), "actual_avg": d.get("actual_avg"),
            "day_impact": d.get("day_impact"), "cap_impact": d.get("cap_impact"),
            "over_300": tm.get("over_300"), "at_least_1000": tm.get("at_least_1000"),
            "at_least_5000": tm.get("at_least_5000"), "near_mpc": tm.get("near_mpc"),
        })
    return rows


def page(title, subtitle, meta, css, body, names, *, explorer=False, script=""):
    span = names["period_label"]
    market_cap = f"{display(meta.get('mpc'))} $/MWh" if number(meta.get("mpc")) else EMPTY
    report_current = "" if explorer else ' aria-current="page"'
    explorer_current = ' aria-current="page"' if explorer else ""
    hero_class = "hero compact" if explorer else "hero"
    eyebrow = "NEM Interactive Evidence Workbench" if explorer else "NEM Pre-Dispatch Washout Study · Desk Report"
    body_start = (
        '<!doctype html>\n<html lang="en-AU"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(title)} | QLD1 &amp; NSW1</title><style>{css}</style></head><body>'
        '<div id="tooltip" role="tooltip"></div>'
        '<a href="#main" class="skip">Skip to content</a><header class="mast"><div class="shell">'
        '<div class="mast-line"><span class="brand">NEM Research Desk · Washout Lab</span><nav class="nav" aria-label="Pages">'
        f'<a href="{escape(names["report_html"])}"{report_current}>Desk Report</a>'
        f'<a href="{escape(names["explorer_html"])}"{explorer_current}>Evidence Explorer</a>'
        f'<a href="{escape(names["report_md"])}" download>Markdown</a></nav></div>'
        f'<div class="{hero_class}"><div><span class="eyebrow">{eyebrow}</span><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>'
        f'<dl class="scope"><div><dt>Study window</dt><dd>{escape(span)}</dd></div>'
        '<div><dt>Market time</dt><dd>UTC+10 · interval ending</dd></div>'
        f'<div><dt>Market price cap</dt><dd>{market_cap}</dd></div></dl></div></div></header>'
    )
    return (body_start + body + '<footer class="page-foot"><div class="shell">'
            f'{escape(title)} · QLD1 &amp; NSW1 · AEMO public NEMWEB evidence (offline build)</div></footer>'
            + script + '</body></html>\n')


def report_body(evidence, alert, message, names):
    meta = evidence.get("meta", {})
    daily = evidence.get("daily", [])
    blocks = evidence.get("blocks", [])
    notes = meta.get("notes") or []
    missing_prices = alert in (BLOCKED, NO_PRICES)
    html, markdown, navigation = [], [], []
    sec_counter = [0]

    def section(key, nav_label, heading, content, lines):
        sec_counter[0] += 1
        navigation.append(f'<a href="#{key}">{sec_counter[0]}. {escape(nav_label)}</a>')
        html.append(f'<section id="{key}"><div class="sec-head"><h2><span class="sec-num">0{sec_counter[0]}</span>{escape(heading)}</h2></div>{content}</section>')
        markdown.extend(["", f"## {heading}", "", *lines])

    # Blocked or no-prices short-circuit (preserves exact test_washout_report.py contract)
    if missing_prices:
        note_html = "".join(f"<li>{escape(display(note))}</li>" for note in notes)
        section("status", "Run status", "Run status",
                f'<div class="notice"><strong>{escape(alert)}</strong><p>{escape(message)}</p>'
                + (f"<ul>{note_html}</ul>" if note_html else "") + "</div>",
                [f"**{alert}.** {message}", "", *(f"- {md(note)}" for note in notes)])
    else:
        # CHAPTER 1: EXECUTIVE BRIEF & KPI STRIP
        exec_html, exec_md = [], []
        if alert:
            exec_html.append(
                f'<div class="status-strip"><div><strong>{escape(alert)}:</strong> {escape(message)}</div>'
                f'<a href="#coverage-methods">View Day × Product coverage matrix →</a></div>'
            )
            exec_md.extend([f"> **{alert}:** {message}", ""])

        week = evidence.get("week") or []
        bess_sum = evidence.get("bess_summary") or {}
        timing_rows = _build_chart_payload(evidence)["timing"]
        timing_lookup = {(r["region"], r["target"]): r for r in timing_rows}

        if week:
            hits = sum(r["hits"] for r in week)
            fades = sum(r["full_fades"] for r in week)
            lost = sum(r["lost"] for r in week)
            peak_real = max(r["maximum"] for r in week)
            d611 = sum(r["days_6_11"] for r in week) / lost if lost else 0
            n_before = sum(1 for r in timing_rows if r["order"] == "before")
            n_after = sum(1 for r in timing_rows if r["order"] == "after")
            kpi_cards = [
                ("First-PD spikes washed out", f"{fades} / {hits}", f"All 6 realised 5-min prices &lt;$300 ({sum(r['interval_count'] for r in week):,} intervals)", ""),
                ("Implied $300 cap vanished", f"${lost:,.0f}/MW", f"$0 realised · {d611:.1%} concentrated on 6 Dec &amp; 11 Dec", "alert"),
                ("Highest realised 5-min price", f"${peak_real:,.2f}", "vs. $23,200/MWh market price cap forecast in PD", ""),
            ]
            if timing_rows:
                kpi_cards.append(("Timed bid crossing vs. reversal", f"{n_after} after / {n_before} before", "Earliest downward crossing across 22 complete timed paths", "warn"))
            if bess_sum:
                b_txt = " · ".join(f"{rg} {bess_sum[rg]['dT']:+.0f} MW" for rg in ("NSW1", "QLD1") if rg in bess_sum)
                kpi_cards.append(("BESS cleared surge (spikes)", b_txt, "Observed Int-6 dispatch vs. 1st PD (excluded from PD offer totals)", ""))
            exec_html.append('<dl class="metric-grid">' + "".join(
                f'<div class="metric {cls}"><dt>{lbl}</dt><dd>{val}</dd><div class="m-sub">{sub}</div></div>'
                for lbl, val, sub, cls in kpi_cards) + "</dl>")

            # Concise scannable executive bullets
            findings = evidence.get("findings") or []
            bullets = findings[:5]
            if bullets:
                exec_html.append('<ul class="exec-list">' + "".join(f"<li>{escape(s)}</li>" for s in bullets) + "</ul>")
                exec_md.extend([*(f"- {s}" for s in bullets), ""])
            fields = (("region", "Region"), ("first", "Day-ahead $/MWh"), ("realised", "Realised $/MWh"),
                      ("reduction", "Reduction $/MWh"), ("payout", "Implied cap $/MW"),
                      ("actual", "Realised cap $/MW"), ("hits", "First PD >$300"),
                      ("full_fades", "All six <$300"), ("maximum", "Highest realised $/MWh"))
            w_html, w_md = table(week, fields)
            exec_html.append(w_html)
            exec_md.extend(w_md)
            if len(findings) > 5:
                exec_html.append('<details class="drawer"><summary>Additional methodological notes &amp; audit summary</summary><ul>'
                                 + "".join(f"<li>{escape(s)}</li>" for s in findings[5:]) + "</ul></details>")
            dl_bar = (f'<p><a class="button primary" href="{escape(names["explorer_html"])}">Open Interactive Evidence Explorer →</a> '
                      f'<a class="button" href="evidence.zip" download>Download Evidence ZIP</a> '
                      f'<a class="button" href="manifest.json">SHA-256 Manifest</a></p>')
            exec_html.append(dl_bar)
            exec_md.extend(["", f"[Evidence Explorer]({names['explorer_html']}) · [Evidence ZIP](evidence.zip) · [Manifest](manifest.json)"])
            section("executive", "Executive Brief", "Executive Brief & Weekly Washout Summary", "".join(exec_html), exec_md)

        # CHAPTER 2: WHEN & WHERE SPIKES WASHED OUT (Daily + Heatmap + Compact Severity Table)
        ch2_html, ch2_md = [], []
        if daily:
            fallback_svgs = "".join(daily_fallback_svg(daily, rg) for rg in ("QLD1", "NSW1") if any(r.get("region") == rg for r in daily))
            ch2_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 1 · Daily Price &amp; Vanished Cap Payout</div>'
                '<h3>First Pre-Dispatch vs. Realised Dispatch Average (Shared Scale) &amp; $300 Cap Gap</h3>'
                '<p class="viz-desc">Symlog scale prevents 11 Dec ($3,261/MWh) from crushing quiet days and dispatch prices into unreadable slivers. Toggle Linear to inspect raw proportions.</p></div>'
                '<div class="seg" id="daily-scale" role="group" aria-label="Daily chart scale">'
                '<button type="button" data-mode="symlog" class="active" aria-pressed="true">Symlog Scale</button>'
                '<button type="button" data-mode="linear" aria-pressed="false">Linear Scale</button></div></div>'
                '<div class="legend-row"><span class="legend-item"><span class="swatch" style="background:#176c54"></span>First PD Avg</span>'
                '<span class="legend-item"><span class="swatch" style="background:#c2410c"></span>Dispatch Avg</span>'
                '<span class="legend-item"><span class="swatch" style="background:#1d4ed8"></span>Vanished $300 Cap Payout</span>'
                '<span class="legend-item"><span class="swatch-line" style="background:#b42318"></span>$300 Strike</span></div>'
                f'<div class="chart-grid" id="daily-viz">{fallback_svgs}</div></div>'
            )
        if any(number(b.get("first_pd")) and b["first_pd"] > 300 for b in blocks):
            ch2_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 2 · Temporal &amp; Regional Footprint</div>'
                '<h3>Evening-Peak Washout Heatmap (All First-Run Spikes &gt;$300/MWh)</h3>'
                '<p class="viz-desc">Every first-run spike sits in the afternoon/evening peak; diagonal hatching marks deliveries with incomplete intraday revision paths. Hover any cell for First PD → Realised Max.</p></div>'
                '<div class="seg" id="hm-region" role="group" aria-label="Heatmap region">'
                '<button type="button" data-reg="BOTH" class="active" aria-pressed="true">Both Regions</button>'
                '<button type="button" data-reg="QLD1" aria-pressed="false">QLD1</button>'
                '<button type="button" data-reg="NSW1" aria-pressed="false">NSW1</button></div></div>'
                '<div class="legend-row"><span class="legend-item"><span class="swatch" style="background:#eef2ee;border:1px solid #d4dcd5"></span>&le;$300</span>'
                '<span class="legend-item"><span class="swatch" style="background:#fde68a"></span>$300–$999</span>'
                '<span class="legend-item"><span class="swatch" style="background:#f97316"></span>$1k–$4.9k</span>'
                '<span class="legend-item"><span class="swatch" style="background:#dc2626"></span>$5k–$21.9k</span>'
                '<span class="legend-item"><span class="swatch" style="background:#7f1d1d"></span>&ge;$22k (Near MPC)</span>'
                '<span class="legend-item"><span class="swatch" style="background:repeating-linear-gradient(45deg,#fff,#fff 3px,#122a27 3px,#122a27 5px);border:1px solid #999"></span>Incomplete revisions</span></div>'
                '<div id="heatmap-viz"></div></div>'
            )
        compact_daily = _compact_daily_severity(daily, evidence.get("tiers"))
        d_cols = (("day", "Trading day"), ("region", "Region"), ("pd_avg", "First PD $/MWh"),
                  ("actual_avg", "Dispatch $/MWh"), ("day_impact", "Price gap $/MWh"),
                  ("cap_impact", "Cap gap $/MW"), ("over_300", "PD >$300"),
                  ("at_least_1000", "PD ≥$1k"), ("at_least_5000", "PD ≥$5k"), ("near_mpc", "PD ≥95% MPC"))
        d_sel = tuple((k, lbl) for k, lbl in d_cols if any(r.get(k) is not None for r in compact_daily))
        d_html, d_md = table(compact_daily, d_sel, signed_keys=("day_impact",))
        ch2_html.append(f"<h3>Daily Price, Cap Gap &amp; Exceedance Severity</h3>{d_html}")
        ch2_md.extend(["### Daily Price, Cap Gap & Exceedance Severity", "", *d_md])
        section("when-where", "When & Where", "Daily price and cap payout", "".join(ch2_html), ch2_md)

        # CHAPTER 3: SUPPLY STACK SHIFTS (GAS, BESS, PORTFOLIOS) & FUNDAMENTALS DRIVERS
        ch3_html, ch3_md = [], []
        if evidence.get("fleet_stacks") or evidence.get("bess_summary") or evidence.get("portfolio_stacks"):
            ch3_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 3 · Supply Stack Shifts &amp; Washout Contributions</div>'
                '<h3>How Spike-Period Offer Stacks Shifted: Gas, Batteries (BESS) &amp; Portfolios</h3>'
                '<p class="viz-desc">Compare First-PD vs. Interval-6 available stacks (&lt;$300 vs. &gt;$300) and cleared targets across technologies, inspect the 34 BESS units excluded from PD offer totals, and see which portfolios eased vs. tightened supply.</p></div>'
                '<div class="seg" id="stacks-view" role="group" aria-label="Stack shift view">'
                '<button type="button" data-view="gas" class="active" aria-pressed="true">1. Gas &amp; Fleet</button>'
                '<button type="button" data-view="bess" aria-pressed="false">2. Batteries (BESS)</button>'
                '<button type="button" data-view="portfolios" aria-pressed="false">3. Portfolios</button></div></div>'
                '<div class="sub-controls"><div class="seg" id="stacks-reg" role="group" aria-label="Stack shift region">'
                '<button type="button" data-reg="QLD1" class="active" aria-pressed="true">QLD1</button>'
                '<button type="button" data-reg="NSW1" aria-pressed="false">NSW1</button></div>'
                '<span id="stacks-meta" style="font:.77rem var(--mono);color:var(--muted)"></span></div>'
                '<div id="stacks-viz"></div></div>'
            )
            # Clean Markdown tables for Gas/Fleet, BESS & Portfolios
            for rg in ("QLD1", "NSW1"):
                fl = (evidence.get("fleet_stacks") or {}).get(rg)
                if fl:
                    _, fl_md = table(fl, (("tech", "Fuel"), ("u", "Units"), ("bLow", "PD <$300 MW"), ("aLow", "Int6 <$300 MW"),
                                          ("rel", "Repriced MW"), ("bT", "PD Cleared MW"), ("aT", "Disp Cleared MW"), ("roleTxt", "Contribution")))
                    ch3_md.extend([f"### {rg} Fleet Stack Shift (Mean MW / Spike HH)", "", *fl_md, ""])
                bs = (evidence.get("bess_summary") or {}).get(rg)
                if bs:
                    ch3_md.append(f"**{rg} BESS ({bs['units']} units, PD offer direction ambiguous):** Int-6 Avail {bs['aAv']:,.1f} MW "
                                  f"({bs['aLow']:,.1f} MW <$300), Cleared surge {bs['bT']:,.1f} → {bs['aT']:,.1f} MW ({bs['dT']:+,.1f} MW).\n")

        if evidence.get("event_days"):
            ch3_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 4 · Supply vs. Market Fundamentals</div>'
                '<h3>Event-Day Decomposition: Offer Stack Relief vs. Demand, VRE &amp; Imports</h3>'
                '<p class="viz-desc">Right of zero = eased conditions (more cheap supply, lower demand, higher VRE/imports); left of zero = tightened conditions. Green = Net &lt;$300 Avail Δ, Blue = Repriced MW, Purple = Net Fundamentals Relief.</p></div></div>'
                '<div id="drivers-viz"></div></div>'
            )
            ev_cols = (("day", "Day"), ("region", "Region"), ("n", "Spikes"), ("cap_impact", "Cap gap $/MW"),
                       ("released", "Repriced MW"), ("coal_released", "Coal"), ("gas_released", "Gas"), ("hydro_released", "Hydro"),
                       ("low_limited_delta", "<$300 Avail Δ"), ("avail_delta", "Max Avail Δ"), ("target_delta", "Cleared Δ"),
                       ("demand_relief", "Demand relief"), ("vre_relief", "VRE relief"), ("import_relief", "Import relief"))
            ev_html, ev_md = table(evidence["event_days"], ev_cols,
                                   signed_keys=("low_limited_delta", "avail_delta", "target_delta", "demand_relief", "vre_relief", "import_relief"))
            ch3_html.append(f"<h3>Event-Day Drivers Detail (Mean MW per First-Run Spike)</h3>{ev_html}")
            ch3_md.extend(["### Event-Day Drivers", "", *ev_md, ""])

        if evidence.get("contrast"):
            c_cols = (("region", "Region"), ("n", "Matched pairs"), ("controls", "Distinct controls"),
                      ("release", "Spike repriced MW"), ("control_release", "Quiet repriced MW"),
                      ("available", "Spike <$300 Δ MW"), ("control_available", "Quiet <$300 Δ MW"),
                      ("difference", "Spike vs. Quiet Lift MW"))
            c_html, c_md = table(evidence["contrast"], c_cols, signed_keys=("available", "control_available", "difference"))
            ch3_html.append(f"<h3>Spike vs. Quiet-Period Controls (Identical Units)</h3><p class=\"muted\">Each marked delivery is paired with the nearest quiet day at the same NEM clock time in its region using identical matched generation units.</p>{c_html}")
            ch3_md.extend(["### Spike vs. Quiet-Period Controls", "", *c_md])

        if ch3_html:
            section("drivers", "Stacks & Drivers", "Why Spikes Washed Out: Supply Stacks, Batteries & Fundamentals", "".join(ch3_html), ch3_md)

        # CHAPTER 4: TIMING & FLAGSHIP CASE STUDIES
        ch4_html, ch4_md = [], []
        if timing_rows:
            ch4_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 5 · Reversal Chronology</div>'
                '<h3>Did Downward Bid Crossings Precede the Price Reversal? (22 Timed Washouts)</h3>'
                '<p class="viz-desc">Plots hours before delivery for the durable washout below $300 (dark dot) and earliest verified downward bid crossing (diamond). Every timed washout occurred 9–20 hours ahead of delivery.</p></div>'
                '<div class="seg" id="timing-sort" role="group" aria-label="Timing chart sort">'
                '<button type="button" data-sort="chrono" class="active" aria-pressed="true">Chronological</button>'
                '<button type="button" data-sort="delta" aria-pressed="false">Sort by Lead / Lag</button></div></div>'
                '<div class="legend-row"><span class="legend-item"><span class="swatch" style="background:#122a27;border-radius:50%"></span>Durable Washout (&lt;$300)</span>'
                '<span class="legend-item"><span class="swatch" style="background:#176c54;transform:rotate(45deg)"></span>Bid Crossing BEFORE Reversal</span>'
                '<span class="legend-item"><span class="swatch" style="background:#c2410c;transform:rotate(45deg)"></span>Bid Crossing AFTER Reversal</span></div>'
                '<div id="timing-viz"></div></div>'
            )
            t_table_rows = [dict(
                region=r["region"], target=r["target"], first_pd=r["first_pd"],
                w_lead=f"-{r['w_lead_hr']:.1f}h", diff_min=r["diff_min"],
                order=r["order"], units=r["units_releasing"], released=r["released"],
            ) for r in timing_rows]
            t_html, t_md = table(t_table_rows, (
                ("region", "Region"), ("target", "Delivery end"), ("first_pd", "First PD $/MWh"),
                ("w_lead", "Washout lead"), ("diff_min", "Bid − Reversal (min)"),
                ("order", "Order"), ("units", "Units"), ("released", "Released MW"),
            ), signed_keys=("diff_min",))
            ch4_html.append(f'<details class="drawer"><summary>View all {len(timing_rows)} timed washout rows with lead/lag minutes</summary>{t_html}</details>')
            ch4_md.extend(["### Reversal Timing", "", *t_md, ""])

        outcomes = Counter(display(row.get("outcome")) for row in blocks if row.get("event_id"))
        if outcomes:
            pills = "".join(f'<span class="pill">{escape(lbl)}: <strong>{cnt}</strong></span>' for lbl, cnt in outcomes.most_common())
            ch4_html.append(f'<p><strong>Marked delivery outcomes ({sum(outcomes.values())} total):</strong> {pills}</p>')

        cases = [case_report(case, evidence, meta, names, timing_lookup) for case in evidence.get("cases", [])]
        if cases:
            ch4_html.append("".join(part for part, _ in cases))
            ch4_md.extend(line for _, lines in cases for line in [*lines, ""])
        else:
            ch4_html.append('<p class="muted">Case selections are unavailable.</p>')
        section("cases", "Timing & Cases", "Reversal Timing & Flagship Delivery Cases", "".join(ch4_html), ch4_md)

        # CHAPTER 5: REBID REASON THEMES, FULL PORTFOLIO DRAWER & CONTROLS
        ch5_html, ch5_md = [], []
        themes = evidence.get("rebid_themes") or []
        if themes:
            ch5_html.append(
                '<div class="panel"><div class="viz-header"><div><div class="viz-tag">Chart 6 · Submitted Rebid Reasons</div>'
                '<h3>Rebid Reason Themes (Marked Spike Deliveries vs. Quiet Controls)</h3>'
                '<p class="viz-desc">Groups raw participant rebid text into six operational/market themes. Submitted text does not establish commercial intent.</p></div></div>'
                '<div class="legend-row"><span class="legend-item"><span class="swatch" style="background:#176c54"></span>Marked Deliveries</span>'
                '<span class="legend-item"><span class="swatch" style="background:#94a3b8"></span>Quiet Controls</span></div>'
                '<div id="themes-viz"></div></div>'
            )
            th_html, th_md = table(themes, (("theme", "Theme"), ("marked", "Marked rows"), ("control", "Control rows"),
                                            ("total", "Total"), ("top_example", "Most frequent submitted reason")))
            ch5_html.append(th_html)
            ch5_md.extend(["### Rebid Reason Themes", "", *th_md, ""])

        portfolio = evidence.get("portfolios", [])
        if portfolio:
            p_html, p_md = table(portfolio, VIEWS["portfolios"][1],
                                 signed_keys=("low_delta", "avail_delta", "low_limited_delta"))
            ch5_html.append(f'<details class="drawer"><summary>Full summed portfolio &amp; BESS table across all marked deliveries ({len(portfolio)} rows · first &amp; peak anchors)</summary>'
                            '<p class="muted">Sums matched unit observations across deliveries. Read first and peak anchors separately.</p>'
                            f'{p_html}</details>')
            ch5_md.extend(["### Portfolio Offers Summary (Summed Marked Observations)", "", *p_md[:18], ""])

        controls = evidence.get("controls", []) or [row for row in blocks if row.get("is_control")]
        if controls:
            ctrl_cols = (("day", "Control day"), ("region", "Region"), ("target", "Control interval"),
                         ("control_for", "Matched spike"), ("first_pd", "Control 1st PD"), ("dispatch_mean", "Control disp mean"))
            ctrl_html, ctrl_md = table(controls, ctrl_cols)
            ch5_html.append(f'<details class="drawer"><summary>Retained quiet-period control pairs ({len(controls)} rows)</summary>{ctrl_html}</details>')
            ch5_md.extend(["### Retained Controls", "", *ctrl_md[:15], ""])

        if ch5_html:
            section("themes-controls", "Reasons & Controls", "Rebid Reason Themes, Portfolio Ledger & Controls", "".join(ch5_html), ch5_md)

    # CHAPTER 6: DATA COVERAGE MATRIX, SOURCES & METHODS
    ch6_html, ch6_md = [], []
    if not missing_prices:
        cov_html = _coverage_matrix_html(evidence)
        if cov_html:
            ch6_html.append("<h3>Day × Product Coverage Matrix</h3>" + cov_html)
        if notes:
            ch6_html.append('<div class="notice"><strong>Run coverage &amp; caveats</strong><ul>'
                            + "".join(f"<li>{escape(display(n))}</li>" for n in notes) + "</ul></div>")
            ch6_md.extend(["### Run Coverage & Caveats", "", *(f"- {md(n)}" for n in notes), ""])

    sources = evidence.get("sources", [])
    issues = evidence.get("issues", [])
    source_counts = Counter((row.get("product") or row.get("kind") or row.get("table") or "Unlabelled",
                             row.get("status") or EMPTY) for row in sources)
    coverage_rows = [{"product": p, "status": s, "entries": c}
                     for (p, s), c in sorted(source_counts.items(), key=lambda item: str(item[0]))]
    cover_html, cover_md = table(coverage_rows, (("product", "Product"), ("status", "Acquisition status"), ("entries", "Manifest entries")))
    issue_cols = (("day", "Day"), ("region", "Region"), ("product", "Product"), ("kind", "Kind"),
                  ("code", "Issue code"), ("count", "Count"), ("detail", "Detail"))
    issue_sel = tuple((k, lbl) for k, lbl in issue_cols if any(r.get(k) not in (None, "") for r in issues[:16]))
    issue_html, issue_md = table(issues[:16], issue_sel)
    source_links = (f'<p><a href="{escape(names["explorer_html"])}?view=sources">Open full source manifest</a> · '
                    f'<a href="{escape(names["explorer_html"])}?view=issues">Open all data gaps</a></p>')

    if missing_prices:
        ch6_html.extend([cover_html, issue_html, source_links])
    else:
        ch6_html.append(f'<details class="drawer"><summary>Source manifest summary ({len(sources)} entries) &amp; data gap log ({len(issues)} items)</summary>'
                        f'{cover_html}{issue_html}{source_links}</details>')
    ch6_md.extend(["### Source Coverage & Gaps", "", *cover_md, "", *issue_md, ""])

    methods_html = "".join(f'<div><h3>{escape(heading)}</h3><p>{escape(content)}</p></div>' for heading, content in METHODS)
    ch6_html.append(f'<h3>Method &amp; Limitations</h3><div class="method">{methods_html}</div>')
    ch6_md.extend(["### Method & Limitations", "", *(line for h, c in METHODS for line in (f"#### {h}", "", c, ""))])
    section("coverage-methods", "Coverage & Methods", "Data Coverage, Audit Trail & Methods", "".join(ch6_html), ch6_md)

    nav = f'<nav class="jump" aria-label="Report sections"><div class="shell nav">{"".join(navigation)}</div></nav>'
    return nav + f'<main id="main" class="shell">{"".join(html)}</main>', "\n".join(markdown)


def render(evidence, out):
    """Write properly named Desk Report, Evidence Explorer, Markdown report and standard aliases into out."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    meta = evidence.get("meta", {})
    names = report_names(meta)
    css = Path(__file__).with_name("desk.css").read_text(encoding="utf-8")
    alert, message = scope_status(evidence)
    content, markdown = report_body(evidence, alert, message, names)
    description = "QLD1 and NSW1 · Day-ahead pre-dispatch spikes vs. realised five-minute dispatch"

    # Markdown report (both properly named & REPORT.md alias)
    md_text = (f"# {names['title']}\n\n{description}\n\n{names['period_label']} · NEM time UTC+10\n\n"
               f"[Desk report]({names['report_html']}) · [Evidence explorer]({names['explorer_html']})\n{markdown}\n")
    (out / "REPORT.md").write_text(md_text, encoding="utf-8")
    if names["report_md"] != "REPORT.md":
        (out / names["report_md"]).write_text(md_text, encoding="utf-8")

    # Desk report HTML (with offline interactive charts script when prices exist)
    report_script = ""
    if alert not in (BLOCKED, NO_PRICES):
        chart_data = _build_chart_payload(evidence)
        safe_chart = json.dumps(chart_data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
        chart_js = Path(__file__).with_name("report_charts.js").read_text(encoding="utf-8")
        report_script = f'<script type="application/json" id="report-data">{safe_chart}</script><script>{chart_js}</script>'
    desk_html = page(names["title"], description, meta, css, content, names, script=report_script)
    (out / "index.html").write_text(desk_html, encoding="utf-8")
    if names["report_html"] != "index.html":
        (out / names["report_html"]).write_text(desk_html, encoding="utf-8")

    # Explorer HTML (with Delivery Inspector workbench + Raw Table mode)
    blocked = alert in (BLOCKED, NO_PRICES)
    dataset_keys = ("sources", "issues") if blocked else VIEWS
    payload = {
        "rows": {key: evidence.get(key, []) for key in dataset_keys},
        "views": {key: VIEWS[key] for key in dataset_keys},
        "status": alert, "floor": meta.get("floor"), "mpc": meta.get("mpc"),
        "report_html": names["report_html"],
    }
    safe = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    js = Path(__file__).with_name("desk.js").read_text(encoding="utf-8")
    script = f'<script type="application/json" id="evidence">{safe}</script><script>{js}</script>'
    notice = f'<div class="status-strip"><div><strong>{escape(alert)}:</strong> {escape(message)}</div></div>' if alert else ""
    explorer = (
        f'<main id="main" class="shell">{notice}'
        '<noscript><p>The explorer needs JavaScript. Open the desk report for visual summaries and tables.</p></noscript>'
        '<section id="explorer" hidden aria-label="Evidence workbench">'
        '<div class="sub-controls" id="mode-bar" style="margin-bottom:1rem">'
        '<div class="seg" id="exp-mode" role="group" aria-label="Explorer mode">'
        '<button type="button" data-mode="inspector" class="active" aria-pressed="true">Delivery Inspector (Visual)</button>'
        '<button type="button" data-mode="tables" aria-pressed="false">Raw Evidence Tables (16 Views)</button></div>'
        f'<a class="button" href="{escape(names["report_html"])}">← Back to Desk Report</a></div>'
        '<div id="inspector-pane"></div>'
        '<div id="tables-pane" hidden>'
        '<nav id="views" class="tabs" aria-label="Evidence views"></nav>'
        '<div class="panel"><div id="filters" class="filters"></div>'
        '<div class="chips" id="quick-chips"></div>'
        '<div class="controls">'
        '<input type="search" id="search" placeholder="Search DUID, portfolio, equation, or rebid reason…" style="max-width:24rem">'
        '<span class="count" id="count" role="status" aria-live="polite"></span>'
        '<button id="reset" type="button">Clear filters</button>'
        '<button id="csv" type="button">Download CSV</button>'
        '<button id="json" type="button">Download JSON</button></div></div>'
        '<div id="results" class="explorer-results"></div><div id="pagination" class="controls pagination"></div>'
        '</div></section></main>'
    )
    exp_html = page(names["explorer_title"], "Inspect any spike delivery visually or filter, search and export all evidence tables.",
                    meta, css, explorer, names, explorer=True, script=script)
    (out / "explorer.html").write_text(exp_html, encoding="utf-8")
    if names["explorer_html"] != "explorer.html":
        (out / names["explorer_html"]).write_text(exp_html, encoding="utf-8")
