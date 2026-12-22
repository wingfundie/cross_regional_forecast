"""Render the read-only Stage 0B evidence using only Python and the local theme."""

import base64
import csv
import hashlib
import json
import platform
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import report_theme as ui

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
REPO = OUT.parents[1]
NAME = "target_migration_readout"
SOURCE = OUT / "target_migration_audit.json"
DATA = OUT / "target_migration_by_region_quarter.csv"
SCREEN = OUT / "stage_0b_legacy_screen_check.json"
MANIFEST = OUT / "stage_0b_manifest.json"
PERIOD, FULL = "FY26Q2-Q4", "full_23_months"
REGIONS = ("NSW1", "QLD1", "SA1", "VIC1", "TAS1", "ALL")
LEVELS = ("blocks", "entity_evening_hh")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def put(ext, text):
    path = OUT / f"{NAME}.{ext}"
    if path.resolve() != path or (path.exists() and path.stat().st_nlink != 1):
        raise ValueError("Linked report destination")
    path.write_bytes(text.encode("utf-8"))
    return path


def inputs():
    man, screen, audit = [json.loads(p.read_bytes()) for p in (MANIFEST, SCREEN, SOURCE)]
    if digest(MANIFEST) != MANIFEST.with_suffix(".sha256").read_text().split()[0]:
        raise ValueError("Reconstruction manifest digest differs")
    if screen["verified_manifest_sha256"] != digest(MANIFEST):
        raise ValueError("The archived solver check is stale")
    for p in (SOURCE, DATA):
        if digest(p) != man["outputs"][p.relative_to(REPO).as_posix()]["sha256"]:
            raise ValueError(f"Unexpected audit input {p}")
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            record = audit[row["level"]]["migration"][row["period"]][row["region"]]
            for k, n in record["knots"][row["knot"]].items():
                if (float(row[k]) if row[k] else None) != n:
                    raise ValueError("CSV and JSON disagree")
    return audit, screen


def table(cols, rows, label):
    th = "".join(f'<th scope="col">{escape(c)}</th>' for c in cols)
    cells = "".join("<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in r) + "</tr>" for r in rows)
    return (
        f'<div class="table-wrap" role="region" aria-label="{label}" tabindex="0">'
        f"<table><thead><tr>{th}</tr></thead><tbody>{cells}</tbody></table></div>"
    )


def md_table(columns, rows):
    return "\n".join(
        "| " + " | ".join(map(str, row)) + " |" for row in [columns, ["---"] * len(columns), *rows]
    )


def download(src, text):
    mime = "text/csv" if src == DATA else "application/json"
    link = base64.b64encode(src.read_bytes()).decode()
    return f'<a download="{src.name}" href="data:{mime};base64,{link}">{text} ↓</a>'


def select(label, name, pairs, start):
    choices = "".join(
        f'<option value="{k}"{" selected" if k == start else ""}>{escape(v)}</option>' for k, v in pairs
    )
    return f'<label>{label}<select id="{name}">{choices}</select></label>'


def explore(a):
    data = a["blocks"]["migration"]
    periods = [(FULL, "Full Stage A"), (PERIOD, "FY26Q2–Q4")]
    periods += [(q, q) for q in sorted(data) if q.startswith("FY") and q != PERIOD]
    knots = sorted(data[FULL]["ALL"]["knots"], key=int)
    controls = [
        select("Resolution", "level", [(LEVELS[1], "Evening half-hour"), (LEVELS[0], "Block")], LEVELS[1]),
        select("Period", "period", periods, FULL),
        select("Price in A$/MWh", "price", [(k, k) for k in knots], "300"),
    ]
    chart = (
        '<div class="chart" aria-live="polite"><div class="bar keys"><span>Region</span>'
        "<span>Mean absolute change</span><span>Signed mean</span><span>Rows changed</span></div>"
        '<div id="bars"></div></div>'
    )
    region = select("Region", "region", [(r, "All regions" if r == "ALL" else r) for r in REGIONS], "ALL")
    frame = ui.figure_html(
        chart,
        "Regional battery supply at the selected price · MW per matched row",
        "Bars use the largest regional mean absolute change as the scale. A dash indicates no battery rows. "
        "Calculated from the paired block and evening files.",
    )
    return (
        '<section id="migration"><h2>Where did supply move?</h2><div class="filters">'
        + "".join(controls)
        + "</div>"
        + frame
        + '<div class="subheading"><h3>All price knots</h3>'
        + region
        + '</div><p id="population" aria-live="polite" class="small"></p>'
        '<div class="table-wrap" tabindex="0" role="region" aria-label="Knot migration"><table>'
        "<thead><tr><th>Price (A$/MWh)</th><th>Signed sum (MW)</th><th>Absolute sum (MW)</th>"
        "<th>Signed mean (MW)</th><th>Max absolute (MW)</th><th>Rows changed</th></tr></thead>"
        '<tbody id="knots"></tbody></table></div>'
        '<p class="small">Changes are corrected minus legacy. The sums add MW differences across observations '
        "without duration weighting. Use the mean for a typical row. These sums cannot be read as MWh.</p></section>"
    )


SCRIPT = """
const el = id => document.getElementById(id);
const data = JSON.parse(el("series").textContent);
const fmt = (x,d=2) => {
  if(x===null)return "—";
  if(d && x && Math.abs(x)<0.005)d=4;
  return x.toLocaleString("en-AU",{minimumFractionDigits:d,maximumFractionDigits:d});
};
const signed = x => x > 0 ? "+"+fmt(x) : fmt(x);
function draw(){
  const slice = data[el("level").value][el("period").value];
  const k = el("price").value, region = el("region").value;
  const selected = slice[region], n = selected.matched_battery_cells;
  const regions = ["NSW1","QLD1","SA1","VIC1","TAS1"];
  const scale = Math.max(1e-12,...regions.map(r=>slice[r].knots[k].absolute_mean_mw || 0));
  el("bars").innerHTML = regions.map(r=>{
    const row = slice[r], stats=row.knots[k], mean=stats.absolute_mean_mw;
    const width=100*(mean||0)/scale;
    return '<div class="bar"><b>'+r+'</b><div class="track"><span><i style="width:'+width+'%"></i></span>'+
      '<strong>'+fmt(mean)+'</strong></div><span>'+signed(stats.signed_mean_mw)+'</span><span>'+
      (row.matched_battery_cells ? fmt(stats.changed_cells,0) : "—")+'</span></div>';
  }).join("");
  el("population").textContent = (region==="ALL" ? "All regions" : region)+" · "+
    el("period").selectedOptions[0].text+" · "+el("level").selectedOptions[0].text+" · "+
    fmt(n,0)+" matched battery rows";
  el("knots").innerHTML = Object.keys(selected.knots).sort((x,y)=>Number(x)-Number(y)).map(p=>{
    const z = selected.knots[p];
    const fields = n ? [signed(z.signed_sum_mw),fmt(z.absolute_sum_mw),signed(z.signed_mean_mw),
      fmt(z.max_abs_mw),fmt(z.changed_cells,0)] : ["—","—","—","—","—"];
    return '<tr class="'+(p===k?"selected":"")+'"><td>'+fmt(Number(p),0)+'</td><td>'+
      fields.join("</td><td>")+'</td></tr>';
  }).join("");
}
document.querySelectorAll("select").forEach(s=>s.addEventListener("change",draw));
draw();
"""


def region_summary(a, period):
    rows = []
    for r in REGIONS:
        fields = [r]
        for level in LEVELS:
            row = a[level]["migration"][period][r]
            z = row["knots"]["300"]
            fields += (
                [f'{z["signed_sum_mw"]:,.2f}', f'{z["absolute_sum_mw"]:,.2f}']
                if row["matched_battery_cells"]
                else ["—", "—"]
            )
        rows.append(fields)
    return md_table(
        ["Region", "Block signed", "Block absolute", "Evening signed", "Evening absolute"], rows
    )


def main():
    a, trace = inputs()
    stage, reg, native = a["stage_a"], a["registration"], a["native_bdu"]
    hist = a["tight_days"]["protocols"]
    t1, t90 = [hist["legacy_t_minus_" + lead][PERIOD] for lead in ("1", "90")]
    retro = hist["retrospective_full_calendar"]["all_days"]
    flips = [x for x in trace["flips"] if x["protocol"] == "legacy_t_minus_1"]
    if len(flips) != 1 or t1["added"] != 1 or t1["flipped"] != 1 or t90["flipped"]:
        raise ValueError("Review narrative for a different tight-day outcome")
    flip = flips[0]
    date = datetime.fromisoformat(flip["minimum_start_nem"])
    units = " and ".join(u["duid"] for u in flip["duids"])
    loss = -flip["stack_delta_mw"][flip["region"]]
    old, new = "v1_legacy", "v2_corrected"
    title = "Battery bids at A$300"
    accent = f'One extra tight day in {flip["region"].removesuffix("1")}'
    dek = (
        f"At {date:%H:%M} NEM on {date.day} {date:%B %Y}, the corrected loss factors moved bids from "
        f"{units} above A$300/MWh. Eligible supply fell by {loss:.1f} MW. With the network calibrated "
        f'one day before the quarter, the regional margin fell from zero to {flip["corrected_min_mw"]:.3f} MW.'
    )
    coverage = (
        f'{stage["sources_verified"]} NEMWEB archives matched their recorded SHA-256 digests. '
        f'The legacy replay matched all {stage["matched_native_energy_rows_before_clipping"]:,} '
        f'energy rows before calendar clipping. Both bases retain the same {stage["missing_intervals"]} native gaps.'
    )
    zero = max(a[k]["non_bdu_max_abs_mw"] for k in LEVELS)
    matches = sum(a[k]["non_bdu_rows"] for k in LEVELS)
    mask = a["fleet"]["qld_fy26q2_b4_entity_days"]
    qps = reg["qpsfb2_example"]
    facts = [
        (
            "Registration exposure",
            f'{reg["affected_slices"]:,} of {reg["bdu_registration_slices"]:,} monthly BDU '
            f"slices had different primary and secondary factors. At least one price knot shifted in "
            f'{native["GEN"]["changed_rows"]:,} of {native["GEN"]["native_rows"]:,} five-minute GEN rows.',
        ),
        (
            "Why the price moves",
            f'For QPSFB2, an illustrative A$290/MWh becomes A${qps["v1_legacy_rrn"]:.2f} '
            f'under the old rule and A${qps["v2_corrected_rrn"]:.2f} with the corrected generation factor. '
            "The underlying MW stay fixed.",
        ),
        (
            "Original population retained",
            f'The comparison matches {a["blocks"]["rows"]:,} block rows and '
            f'{a["entity_evening_hh"]["rows"]:,} evening rows by time, region and entity, with no unmatched keys. '
            "The dated registry is a separate reconciliation.",
        ),
    ]
    event_cols = ["Network calibration", "Region-days", "Legacy", "Corrected", "Added", "Removed"]
    events = [
        [label, f'{row["region_days"]:,}', row[old], row[new], row["added"], row["removed"]]
        for label, row in [
            ("FY26Q2–Q4 · T−1", t1),
            ("FY26Q2–Q4 · T−90", t90),
            ("Full calendar · retrospective", retro),
        ]
    ]
    note = (
        "A tight day means the lowest of 12 coupled half-hour margins is below zero. Both historical leads "
        "use the original network calibration for each fold. The first 11 months have no published fold. "
        "The full-calendar sensitivity uses a single envelope fitted through 1 July 2026 and must be read separately."
    )
    cols = ["DUID", "Band", "Submitted", "Legacy RRN", "Corrected RRN", "Δ at A$300 (MW)"]
    bids = [
        [
            u["duid"],
            b["band"],
            f'{b["submitted_aud_per_mwh"]:.2f}',
            f'{b["legacy_rrn"]:.2f}',
            f'{b["corrected_rrn"]:.2f}',
            f'{u["delta_mw"]:+,.2f}',
        ]
        for u in flip["duids"]
        for b in u["knot_crossings"]
    ]
    kid = a["fleet"]["kidston"]
    guide = [
        "Bidirectional unit (BDU) generation uses the distribution loss factor times the secondary transmission loss "
        "factor when present. Genuinely missing secondary values fall back to the primary. LOAD uses the primary and "
        "counts bands willing to pay at least the price, capped in descending order. Bids do not measure cleared charging.",
        f'The grid runs from {stage["first_target_start_nem"]} to {stage["last_target_start_nem"]} in NEM time. '
        f'The first trading day starts at 04:00. The {stage["excluded_end_slots"]} July spillover slots were removed. '
        "Legacy completeness flags remain in place. Each basis rounds individual entity targets to 0.5 MW before block aggregation.",
        "The evening screen uses observed supply at A$300, wind and solar availability caps, TOTALDEMAND and "
        "the legacy signed, lossy interconnector calculation. Dispatch-solution limits provide conditional network proxies. "
        "The archived solver reproduced every minimum and tie count. This exercise estimates no forecast performance.",
        f'The QLD evening population was {mask["origin_known"]:,} origin-known and {mask["observed"]:,} observed '
        "entity-days in FY26Q2. Yabulu changed controllers while the two units retained 242 MW together. "
        f'Both Kidston units offered zero across {kid["by_duid"]["KIDSPHG1"]["days"]} days. Registered capacity was '
        f'{kid["june_registered_mw"]:g} MW and historical support was {kid["june_supported_mw"]:g} MW. '
        "The default prior caps pre-origin peak offers at registered MW. Effective dates stand in for missing receipt times.",
        f'The NSW and QLD evaluation set uses {a["q3_2026_eval"]["sources_verified"]} hash-verified regional extracts '
        "from July–September 2026. It remains outside training, model choice, block reconstruction and event counts.",
    ]
    html = ui.hero(
        "NEM · BID STACK RESEARCH / STAGE 0B",
        title,
        accent,
        dek,
        [
            "1 Aug 2024 – 30 Jun 2026",
            f'{stage["month_count"]} months',
            "NEM time · UTC+10",
            "Observed offers",
        ],
    )
    html += (
        '<nav><a href="#migration">Knot migration</a><a href="#events">Tight days</a>'
        '<a href="#methods">Methods and limits</a><a href="#evidence">Evidence</a></nav>'
    )
    html += (
        '<div class="metrics">'
        + "".join(
            [
                ui.metric(
                    "Exposed capacity", f'{reg["june_registered_mw"]:,g} MW', "Registered on 30 June 2026"
                ),
                ui.metric(
                    "DUIDs with a GEN shift",
                    f'{native["actual_changed_gen_duids"]} of {reg["affected_duids"]}',
                    "Exposed units crossing a price knot",
                ),
                ui.metric("Largest non-battery change", f"{zero:.1f} MW", f"{matches:,} paired rows"),
                ui.metric("Tight region-days", f"{t1[old]} → {t1[new]}", "FY26Q2–Q4 · One-day lead"),
            ]
        )
        + "</div>"
    )
    html += f'<div class="callout">{coverage}</div><div class="findings">'
    html += "".join(ui.finding(i, *f) for i, f in enumerate(facts, 1)) + "</div>" + explore(a)
    html += '<section id="events"><h2>Tight days under the legacy screen</h2>' + table(
        event_cols, events, "Tight days"
    )
    html += f'<p>{note}</p><h3>{flip["region"]} · {date.day} {date:%B %Y at %H:%M} NEM</h3>'
    html += table(cols, bids, "Crossing bids") + (
        '<p class="small">Prices are in A$/MWh. The signed differences average the six native observations in '
        "the affected half-hour. The coupled margin also reflects transfers and losses.</p></section>"
    )
    html += '<section id="methods"><h2>Methods and limits</h2><div class="method"><ol>'
    html += "".join(f"<li>{p}</li>" for p in guide) + "</ol></div></section>"
    html += (
        '<section id="evidence"><h2>Evidence and sources</h2><div class="downloads">'
        + download(DATA, "All knot changes · CSV")
        + download(SOURCE, "Migration audit · JSON")
        + download(SCREEN, "Solver replay · JSON")
        + download(MANIFEST, "SHA-256 manifest · JSON")
        + "</div>"
    )
    html += (
        f'<p class="sources">The direction convention follows <a href="{escape(a["reference"])}">AEMO EMMS bidding '
        f'and dispatch</a> and <a href="{escape(a["edm_5_3"])}">Electricity Data Model 5.3</a>. '
        "All charts and downloads are embedded. The AEMO pages require internet access.</p></section>"
    )
    html += (
        f'<footer>Target audit dated {a["created_utc"][:10]} UTC · '
        f"Manifest SHA-256 <code>{digest(MANIFEST)}</code></footer>"
    )
    series = {name: a[name]["migration"] for name in LEVELS}
    html += (
        '<script type="application/json" id="series">'
        + json.dumps(series, separators=(",", ":"))
        + "</script>"
    )
    html += "<script>" + SCRIPT + "</script>"
    html_path = put("html", ui.render_page(title, html, plotly=False))
    md = [
        f"# {title} · {accent}",
        dek,
        coverage,
        f'Of {reg["affected_duids"]} exposed DUIDs ({reg["june_registered_mw"]:,g} MW), '
        f'{native["actual_changed_gen_duids"]} changed a generation knot. Maximum non-battery movement across '
        f"{matches:,} paired rows was {zero:.1f} MW.",
        "## Tight days",
        md_table(event_cols, events),
        note,
        "## Bids in the affected half-hour",
        md_table(cols, bids),
        "Prices are A$/MWh. Each MW change averages six five-minute observations.",
        "## Q300 changes",
        "Corrected minus legacy, summed across matched rows in MW. The sums are unweighted by duration. "
        "A dash denotes no battery rows.",
        "### Full Stage A",
        region_summary(a, FULL),
        "### FY26Q2–Q4",
        region_summary(a, PERIOD),
    ]
    md += [
        "## Methods and limits",
        *guide,
        "## Sources and evidence",
        f'[AEMO EMMS]({a["reference"]}) and [Electricity Data Model 5.3]({a["edm_5_3"]}) define the direction convention.',
        f"[Interactive readout]({html_path.name}) · [CSV]({DATA.name}) · [Audit]({SOURCE.name}) · "
        f"[Solver check]({SCREEN.name}) · [Manifest]({MANIFEST.name})",
    ]
    md_path = put("md", "\n\n".join(md) + "\n")
    files = (
        SOURCE,
        DATA,
        SCREEN,
        MANIFEST,
        HERE / "report_theme.py",
        HERE / "report.css",
        HERE / "replay_screen.py",
        Path(__file__).resolve(),
        html_path,
        md_path,
    )
    recorded = dict(
        presentation_utc=datetime.now(timezone.utc).isoformat(),
        data_cutoff_nem=stage["last_target_start_nem"],
        command="python execution/bidstack_v25_lean/stage_0b_readout/render.py",
        solver_check="python execution/bidstack_v25_lean/stage_0b_readout/replay_screen.py",
        fresh_receipt="python execution/bidstack_v25_lean/stage_0b_readout/replay_screen.py --write",
        python=platform.python_version(),
        theme=ui.VERSION,
        sha256={p.relative_to(REPO).as_posix(): digest(p) for p in files},
    )
    put("json", json.dumps(recorded, indent=2) + "\n")
    print("Verified inputs and rendered", html_path.name, md_path.name)


if __name__ == "__main__":
    main()
