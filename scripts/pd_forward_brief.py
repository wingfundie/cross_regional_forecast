"""Build a small, shareable day-ahead briefing from a verified monitor snapshot."""

import argparse
from collections import defaultdict
import csv
from datetime import date
import gzip
from html import escape
import json
from math import isclose
from pathlib import Path
import platform
from statistics import median

from pd_washouts.forward.feed import sha, save, pack
from scripts.report_theme import report_theme as theme

HERE = Path(__file__).parent
SHARED = HERE.parent / "pd_washouts" / "forward"
REGIONS = ["QLD1", "NSW1"]
CASES = ["A", "B"]
GRID = [-1000, -500, -200, -100, 0, 100, 200, 500]
IDS = [[35, 33, 31, 29, 0, 30, 32, 34], [7, 5, 3, 1, 0, 2, 4, 6]]


def dollars(x, places=0):
    return "—" if x is None else f"\u0024{x:,.{places}f}"


def signed(x):
    return f"{x:+,.1f}"


def cap_rate(row):
    """Convert earlier monitor cash totals using the hours in the covered profile."""
    if row.get("cap_unit") == "$/MWh":
        return float(row["cap"])
    if "cap_unit" in row:
        raise ValueError("Unknown cap unit")
    return float(row["cap"]) / (0.5 * int(row.get("n", 1)))


def compose_shift(history, key, case):
    """Decompose the median regional sum. Never take a separate median per unit."""
    profiles = {d: h["series"][key] for d, h in history.items()}
    values = [x[case] for x in profiles.values()]
    if len(values) != 3:
        raise ValueError("The briefing requires three complete reference stacks")
    amount = median(values)
    dates = [d for d, x in profiles.items() if x[case] == amount]
    moves = defaultdict(float)
    for d in dates:
        for u, _, _, a, b in profiles[d]["units"]:
            moves[u] += (a if case == "A" else b) / len(dates)
    if not isclose(sum(moves.values()), amount, abs_tol=1e-6):
        raise ValueError(f"Unreconciled MW at {key}")
    return dates, {u: round(m, 6) for u, m in moves.items() if m}, amount


def read_rows(folder, name):
    with (folder / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def observed_stack(day, profile):
    """Preserve offsetting units, even when a region's net movement is zero."""
    units = [[u, a, b] for u, _, _, a, b in profile["units"] if a or b]
    for i, m in enumerate(CASES, 1):
        if not isclose(sum(u[i] for u in units), profile[m], abs_tol=1e-6):
            raise ValueError(f"Unreconciled {m} generator contributions on {day}")
    return dict(
        date=day,
        seq=profile["seq"],
        matched=len(profile["units"]),
        units=units,
        A=profile["A"],
        B=profile["B"],
    )


def assemble(folder):
    man = json.loads((folder / "manifest.json").read_bytes())
    inputs = {
        name: sha(folder / name)
        for name in ["latest.csv", "runs.csv", "scores.csv", "evidence.json.gz"]
    }
    if any(man["outputs"][name] != digest for name, digest in inputs.items()):
        raise ValueError("Snapshot digest mismatch")
    data = json.loads(gzip.decompress((folder / "evidence.json.gz").read_bytes()))
    day = data["target"]
    runs = data["days"][day]["runs"]
    run = runs[-1]
    if run["seq"] != man["seq"] or any(
        [x["j"] for x in u["points"]] != list(range(1, 49)) for u in runs
    ):
        raise ValueError(
            "Select a complete day-ahead snapshot with 48 future deliveries"
        )
    ids = {n: i + 1 for i, n in enumerate(data["ids"])}
    ids[0] = 0
    latest = {
        (x["region"], int(x["period"]), x["measure"], x["reference"]): x
        for x in read_rows(folder, "latest.csv")
        if x["mode"] == "Remaining"
    }
    join = " / ".join(data["refs"])
    records = []
    for i, reg in enumerate(REGIONS):
        for point in run["points"]:
            j = point["j"]
            base = point["z"][0][i]
            key = f"{reg}/{j}/{run['k']}"
            out = dict(
                region=reg,
                j=j,
                base=base,
                curve=[point["z"][ids[n]] for n in IDS[i]],
                observed=[
                    observed_stack(d, data["history"][d]["series"][key])
                    for d in data["refs"]
                ],
            )
            for c in CASES:
                x = latest[reg, j, c, join]
                dates, contrib, amount = compose_shift(data["history"], key, c)
                if (
                    x["seq"] != run["seq"]
                    or x["run"] != run["run"]
                    or not isclose(float(x["mw"]), amount, abs_tol=1e-6)
                    or abs(float(x["base"]) - base) > 1e-6
                ):
                    raise ValueError("Inconsistent issue or profile")
                out["end"] = x["end"]
                out["need"] = float(x["required_300"]) if x["required_300"] else None
                profiles = []
                for stack in out["observed"]:
                    d = stack["date"]
                    row = latest[reg, j, c, d]
                    if (
                        row["seq"] != run["seq"]
                        or row["run"] != run["run"]
                        or not isclose(float(row["mw"]), stack[c], abs_tol=1e-6)
                        or not isclose(float(row["base"]), base, abs_tol=1e-6)
                    ):
                        raise ValueError(f"Historical replay mismatch at {key} on {d}")
                    profiles.append(
                        [float(row["mw"]), float(row["price"]), row["kind"]]
                    )
                out[c] = dict(
                    mw=amount,
                    price=float(x["price"]),
                    cap=cap_rate(x),
                    kind=x["kind"],
                    stress=float(x["stress"]) if x["stress"] else None,
                    matched=[
                        len(data["history"][d]["series"][key]["units"]) for d in dates
                    ],
                    dates=dates,
                    parts=contrib,
                    profiles=profiles,
                    flows=[
                        float(x[k])
                        for k in ["QNI", "Directlink", "VNI", "EnergyConnect"]
                    ],
                    other=float(x["other_region_price"]),
                )
            out["path"] = [
                [round(u["points"][j - 1]["z"][ids[n]][i], 5) for n in IDS[i]]
                for u in runs
            ]
            records.append(out)
    sums = [
        x
        for x in read_rows(folder, "runs.csv")
        if x["day"] == day and x["mode"] == "Remaining"
    ]
    summary = {(x["seq"], x["issued"], x["region"], x["measure"]): x for x in sums}
    if len(summary) != len(sums):
        raise ValueError("Ambiguous issue in daily summaries")
    vintages = []
    for u in runs:
        entry = dict(issue=u["issue"], seq=u["seq"], pd=u["pd"], sens=u["sens"])
        for r in REGIONS:
            entry[r] = [
                cap_rate(summary[u["seq"], u["issue"], r, m]) for m in ["PD", *CASES]
            ]
        vintages.append(entry)
    for r in REGIONS:
        for i, m in enumerate(["PD", *CASES]):
            prices = [
                x["base"] if m == "PD" else x[m]["price"]
                for x in records
                if x["region"] == r
            ]
            calc = sum(max(p - 300, 0) for p in prices) / len(prices)
            if abs(vintages[-1][r][i] - calc) > 0.0001:
                raise ValueError("Daily cap rates do not reconcile")
    scores = [
        x
        for x in read_rows(folder, "scores.csv")
        if x["day"] == data["hold"]
        and x["mode"] == "Remaining"
        and x["group"] == "All"
        and x["range"] == "All"
    ]
    units = data["history"][data["refs"][0]]["units"]
    used = {u for x in records for stack in x["observed"] for u, _, _ in stack["units"]}
    return (
        dict(
            day=day,
            issue=run["issue"],
            receipt=run["receipt"],
            seq=run["seq"],
            run=run["run"],
            refs=data["refs"],
            rows=records,
            units={u: units[u][:3] for u in sorted(used)},
            grid=GRID,
            vintages=vintages,
            hold=data["hold"],
            scores=scores,
            gaps=data["days"][day]["gaps"],
            pending=data["days"][day]["pending"],
            errors=len(data["errors"]),
        ),
        man,
        inputs,
    )


def table(head, rows):
    return (
        '<div class="table-wrap" tabindex="0"><table><thead><tr>'
        + "".join(f"<th>{escape(s)}</th>" for s in head)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table></div>"
    )


def price_chart(rows):
    """Draw a linear, interval-ending step profile with all three cases on a shared scale."""
    sets = [[x["base"] for x in rows]] + [[x[m]["price"] for x in rows] for m in CASES]
    high = max(300, max(map(max, sets)))
    step = next(
        s
        for s in [
            50,
            100,
            200,
            250,
            500,
            1000,
            1500,
            2000,
            3000,
            4000,
            5000,
            6000,
            10000,
        ]
        if high <= s * 5
    )
    lo = min(0, min(map(min, sets)))
    bottom = (lo // step) * step

    def x(j):
        return 80 + 21 * j

    def y(v):
        return 252 - 222 * (v - bottom) / (5 * step - bottom)

    svg = [
        '<svg class="price" viewBox="0 0 1130 300" role="img" aria-label="Raw and shifted half-hour PD prices"><rect x="80" y="30" width="1008" height="222" fill="#ececf3"/>'
    ]
    for v in range(int(bottom), step * 5 + 1, step):
        svg.append(
            f'<path d="M80 {y(v)}H1088" stroke="white"/><text x="70" y="{y(v)+4}" text-anchor="end">{v:,}</text>'
        )
    for j in range(0, 49, 4):
        svg.append(
            f'<path d="M{x(j)} 30V252" stroke="white"/><text class="{"minor" if j % 12 else "major"}" x="{x(j)}" y="277" text-anchor="middle">{(4+j//2)%24:02d}:00</text>'
        )
    svg.append(f'<path d="M80 {y(300)}H1088" stroke="#505361" stroke-dasharray="3 5"/>')
    for n, values in enumerate(sets):
        path = (
            "M80 "
            + str(y(values[0]))
            + "".join(f"V{y(v):.2f}H{x(j+1)}" for j, v in enumerate(values))
        )
        svg.append(f'<path d="{path}" class="s{n}" fill="none" stroke-width="{5-n}"/>')
    for j, row in enumerate(rows):
        title = (
            row["end"] + " · " + " / ".join(dollars(series[j], 2) for series in sets)
        )
        svg.append(
            f'<rect data-go="{row["region"]}-{j+1}" x="{x(j)}" y="30" width="21" height="222" class="hit"><title>{title}</title></rect>'
        )
    return (
        '<div class="key"><b>Raw PD</b><b>A · repriced</b><b>B · net available</b><span>··· $300 strike</span></div>'
        + "".join(svg)
        + "</svg>"
    )


def unit_summary(stack, measure):
    i = CASES.index(measure) + 1
    ranked = sorted(
        (u for u in stack["units"] if u[i]), key=lambda u: (-abs(u[i]), u[0])
    )
    return ", ".join(f"{u[0]} {signed(u[i])}" for u in ranked[:3]) or "No shift"


def findings(b):
    result = []
    for reg in REGIONS:
        spikes = [x for x in b["rows"] if x["region"] == reg and x["base"] > 300]
        if not spikes:
            result.append(
                (
                    reg[:3] + " has no current exposure",
                    "No current half-hour exceeds $300/MWh. Check signed reductions in supply for new spikes.",
                )
            )
            continue
        x = max(spikes, key=lambda x: abs(x["A"]["price"] - x["B"]["price"]))
        result.append(
            (
                f"{reg[:3]} at {x['end']}",
                f"The two estimates differ most here. From {dollars(x['base'],2)}/MWh, repricing {signed(x['A']['mw'])} MW gives {dollars(x['A']['price'],2)}. The net change of {signed(x['B']['mw'])} MW gives {dollars(x['B']['price'],2)}.",
            )
        )
    spike = [x for x in b["rows"] if x["base"] > 300]
    count = sum(x["curve"][-1][REGIONS.index(x["region"])] < 300 for x in spike)
    a, net = [sum(x[m]["price"] < 300 for x in spike) for m in CASES]
    crossing = (
        f"Case A takes {a} below the strike and case B takes {net}."
        if a or net
        else "Neither median replay takes a spike below $300."
    )
    result.append(
        (
            "The $300 threshold",
            f"{crossing} At the largest published easing of 500 MW, {count} of {len(spike)} regional spikes fall below $300."
            if spike
            else "All regional PD prices are at or below $300.",
        )
    )
    return result


def render(b, man):
    current = b["vintages"][-1]
    day = date.fromisoformat(b["day"]).strftime("%A %d %B %Y")
    names = {r: r[:3] for r in REGIONS}
    title = "QLD and NSW · Half-hourly PD washout"
    dek = (
        "Each date shows the offer shift observed from the matching historical PD run to the sixth dispatch interval. "
        "The adjusted price applies those MW to the selected day's sensitivity curve. Tomorrow’s generator actions remain unknown."
    )
    parts = [
        theme.hero(
            "INTERFLOW    /    NEM ELECTRICITY    /    DAY AHEAD",
            "Half-hourly MW shifts",
            "QLD and NSW",
            dek,
            [
                day,
                "Issued " + b["issue"] + " NEM",
                "Run " + b["seq"],
                str(len(b["vintages"])) + " vintages",
                "48 half-hours per region",
                *(
                    [f"{len(b['pending'])} awaiting a complete pair"]
                    if b["pending"]
                    else []
                ),
            ],
        )
    ]
    md = [
        f"# {title}",
        day + " · paired issue " + b["issue"] + " NEM · " + b["seq"],
        dek,
        "[Open the self-contained interactive briefing](index.html) for half-hour contributors, MW scenarios and link flows.",
    ]
    parts.append(
        "<nav>"
        + "".join(
            f'<a href="#{name}">{text}</a>'
            for name, text in [
                ("periods", "Unit shifts"),
                ("overview", "Day totals"),
                ("QLD1", "Queensland"),
                ("NSW1", "New South Wales"),
                ("inspect", "Interval explorer"),
                ("runs", "Run history"),
                ("methods", "Evidence & methods"),
            ]
        )
        + "</nav>"
    )
    group = {r: [x for x in b["rows"] if x["region"] == r] for r in REGIONS}
    comparison = []
    for r, rows in group.items():
        for i, m in enumerate(["PD", "A", "B"]):
            prices = [x["base"] if i == 0 else x[m]["price"] for x in rows]
            avg = sum(prices) / 48
            name = ["Raw PD", "A · Repriced", "B · Net available"][i]
            comparison.append(
                [
                    names[r],
                    name,
                    dollars(avg, 2),
                    dollars(max(prices), 2),
                    sum(x > 300 for x in prices),
                    dollars(current[r][i], 2),
                    f"{current[r][i] - current[r][0]:+,.2f}" if i else "—",
                    sum(x[m]["kind"] == "edge" for x in rows) if i else "—",
                ]
            )
    parts.append(
        '<div id="periods"><noscript>Enable JavaScript for the individual historical stacks and generator details. The tables below show the median cases.</noscript></div>'
    )
    parts.append('<section id="overview"><h2>Median scenarios and daily totals</h2>')
    intro = (
        "Each case replays the median MW still to come at the same forecast lead on "
        + ", ".join(b["refs"])
        + ". A measures repricing across $300. B includes availability changes and can be negative. They are alternative views of the same offers. Each region is shocked separately."
    )
    parts.append('<p class="callout">' + intro + "</p>")
    md.extend(
        [
            intro,
            "## Daily estimates",
            "|Region|Case|Mean $/MWh|Peak $/MWh|Above $300|Cap $/MWh|Δ cap $/MWh|Edge rows|\n|---|---|---:|---:|---:|---:|---:|---:|\n"
            + "\n".join("|" + "|".join(map(str, x)) + "|" for x in comparison),
        ]
    )
    items = findings(b)
    parts.append(
        '<div class="findings">'
        + "".join(theme.finding(i, *f) for i, f in enumerate(items, 1))
        + "</div>"
    )
    md.extend(f"**{title}** {copy}" for title, copy in items)
    parts.append(
        table(
            [
                "Region",
                "Case",
                "Mean $/MWh",
                "Peak $/MWh",
                "Above $300",
                "Cap $/MWh",
                "Δ cap $/MWh",
                "Edge rows",
            ],
            comparison,
        )
        + '<p class="note">Edge rows use the final published sensitivity when the shift exceeds the grid. The interval explorer separates the additional extrapolated stress. Daily cap is the average of all 48 interval caps, including zeros, before premiums and costs.</p></section>'
    )
    for i, (r, rows) in enumerate(group.items()):
        spikes = [x for x in rows if x["base"] > 300]
        window = spikes or rows
        name = ["Queensland", "New South Wales"][i]
        summary = f"{len(spikes)} half-hours above $300"
        top = max(rows, key=lambda x: x["base"])
        text = f"Raw PD first reaches its peak of {dollars(top['base'],2)}/MWh at {top['end']}."
        parts.append(
            f'<section id="{r}"><div class="section-kicker">0{i+1} &nbsp; / &nbsp; {summary.upper()}</div><h2>{name}</h2><p>{escape(text)}</p>'
        )
        md.extend([f"## {name}", text])
        parts.append(
            theme.figure_html(
                price_chart(rows),
                f"{name} · $/MWh, NEM time",
                "Select any half-hour on the chart to inspect its curve and contributors. The labels mark the time axis. Each step ends at the interval timestamp.",
            )
        )
        md.extend(
            [
                "### Historical shifts at the raw PD peak",
                "|Stack|Measure|Shift MW|Adjusted $/MWh|Change $/MWh|Main unit shifts (MW)|\n|---|---|---:|---:|---:|---|\n"
                + "\n".join(
                    f"|{stack['date']}|{m}|{signed(stack[m])}|{dollars(x[1],2)}|{x[1]-top['base']:+,.2f}|{unit_summary(stack,m)}|"
                    for m in CASES
                    for stack, x in zip(top["observed"], top[m]["profiles"])
                ),
            ]
        )
        parts.append(
            "<h3>Median shifts and easing sensitivities</h3>"
            + table(
                [
                    "End",
                    "PD",
                    "A MW",
                    "A price",
                    "B MW",
                    "B price",
                    "+100 MW",
                    "+200 MW",
                    "+500 MW",
                    "MW to $300",
                ],
                [
                    [
                        x["end"],
                        dollars(x["base"], 2),
                        signed(x["A"]["mw"]),
                        dollars(x["A"]["price"], 2),
                        signed(x["B"]["mw"]),
                        dollars(x["B"]["price"], 2),
                        *[dollars(v[i], 2) for v in x["curve"][5:]],
                        "No cross" if x["need"] is None else f"{x['need']:.1f}",
                    ]
                    for x in window
                ],
            )
            + '<p class="small">Prices in $/MWh. The final column estimates equality with $300 by interpolation. A full washout requires a lower price. No cross means no published relief point through +500 MW fell below $300.</p></section>'
        )
    parts.append("""<section id="inspect"><div class="section-kicker">03 &nbsp; / &nbsp; ALL 96 DELIVERIES</div>
    <h2>Median cases and curve history</h2>
    <p>Choose the region receiving the supply shift. The other region’s price and all four link flows come from the same shock.</p>
    <div class="tools"><label>Region <select id="reg"><option>QLD1</option><option>NSW1</option></select></label>
    <label>Interval ending <select id="end"></select></label><button id="prev">Previous</button><button id="next">Next</button>
    <button id="save">Download all intervals ↓</button><button id="units">Download contributors ↓</button></div>
    <div id="focus" aria-live="polite"></div><noscript>Enable JavaScript for interval selection and CSV downloads. The regional summaries and price tables above work without it.</noscript></section>""")
    parts.append(
        '<section id="runs"><div class="section-kicker">04 &nbsp; / &nbsp; MATCHED VINTAGES</div><h2>How the full-day cap estimate changed</h2>'
    )
    evolution = []
    for r in REGIONS:
        first = b["vintages"][0][r][0]
        latest = current[r][0]
        evolution.append(
            f"{names[r]} raw PD cap moved from {dollars(first,2)} to {dollars(latest,2)}/MWh across the available pairs."
        )
    md.extend(["## Run history", " ".join(evolution)])
    parts.append(
        "<p>"
        + " ".join(evolution)
        + "</p>"
        + table(
            ["Issued NEM", "QLD raw", "QLD A", "QLD B", "NSW raw", "NSW A", "NSW B"],
            [
                [v["issue"][11:], *[dollars(n, 2) for r in REGIONS for n in v[r]]]
                for v in b["vintages"]
            ],
        )
        + '<p class="small">AUD/MWh, all 48 deliveries held fixed. Historical shifts are recalculated at the matching lead for every run.</p></section>'
    )
    parts.append(
        '<section id="methods"><div class="section-kicker">05 &nbsp; / &nbsp; CHECKS &amp; LIMITATIONS</div><h2>How much weight to give the replay</h2>'
    )
    if b["scores"]:
        line = (
            f"On {b['hold']} we used the first two reference days until the third day’s files were available. "
            "The check uses publication proxies and counts each run and delivery separately. Repeated deliveries are correlated. A lower mean absolute error (MAE) is better."
        )
        parts.append(
            "<p>"
            + line
            + "</p>"
            + table(
                [
                    "Region",
                    "Case",
                    "Pairs",
                    "Raw MAE",
                    "Adjusted MAE",
                    "False washouts",
                ],
                [
                    [
                        x["region"],
                        x["type"],
                        x["n"],
                        dollars(float(x["rawMAE"]), 2),
                        dollars(float(x["mae"]), 2),
                        x["falseAlerts"],
                    ]
                    for x in b["scores"]
                ],
            )
        )
        md.append(line)
    method = [
        "The sixth dispatch offer is the historical endpoint. Case A counts the minimum matched MW moved from strictly above $300 to below it. Case B measures the signed change in MW offered below $300 after each unit’s maximum availability. Batteries are excluded.",
        "For each case, delivery and region we select the day with the middle regional total. If days tie we average their unit contributions. Counts and names refer to matched historical offers. They cannot establish what a participant will do tomorrow or allocate causal price effects.",
        "One additional MW of cheap supply is approximated by one MW less local demand. AEMO solves network flows under each shock. Adding import movements again would double count them. Flows do not measure secure physical transfer capability.",
        "We interpolate linearly between neighbouring published points. Relief beyond 500 MW and tightening beyond 1,000 MW use the last published point. The separate relief stress extends the final slope to at most 1,000 MW, bounded by −$1,000 and $23,200. Actual price changes may be discontinuous.",
        "Interval cap in $/MWh is the price above $300/MWh, floored at zero. Daily cap averages all 48 interval caps. Realised half-hour cap averages the six five-minute caps after applying the strike to each price. A realised washout requires all six dispatch prices below $300. These three historical replays show possible outcomes. They cannot establish their likelihood.",
    ]
    md.extend(["## Method", *method])
    parts.append(
        '<div class="method">' + "".join("<p>" + s + "</p>" for s in method) + "</div>"
    )
    provenance = (
        f"Run {b['seq']} · pricing run {b['run']} · intervention 0. Paired header {b['issue']} · local receipt {b['receipt']} · snapshot built {man['asof']}. "
        f"All times are fixed NEM time, UTC+10. {len(b['gaps'])} missing slots, {len(b['pending'])} pending pairs and {b['errors']} source errors."
    )
    md.append(provenance)
    parts.append(
        "<footer>"
        + provenance
        + '<p>Source files · <a href="https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/">AEMO base PD</a> · <a href="https://nemweb.com.au/Reports/CURRENT/Predispatch_Sensitivities/">Sensitivity archive</a> · <a href="https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4">Demand scenarios</a> · <a href="https://nemweb.com.au/Reports/CURRENT/Next_Day_Offer_Energy_SPARSE/">Historical offers</a></p></footer></section>'
    )
    css = HERE / "pd_brief.css"
    script = HERE / "pd_brief.js"
    html = theme.render_page(title, "".join(parts), plotly=False).replace(
        "</style>",
        css.read_text(encoding="utf8")
        + (SHARED / "intervals.css").read_text(encoding="utf8")
        + "</style>",
        1,
    )
    payload = pack(b).decode().replace("<", r"\u003c")
    html = html.replace(
        "</body>",
        '<script type="application/json" id="data">'
        + payload
        + "</script><script>"
        + (SHARED / "engine.js").read_text(encoding="utf8")
        + (SHARED / "intervals.js").read_text(encoding="utf8")
        + "\n"
        + script.read_text(encoding="utf8")
        + "</script></body>",
    )
    return html, "\n\n".join(md) + "\n"


def build(folder, out):
    b, man, inputs = assemble(folder)
    archives = {v[k] for v in b["vintages"] for k in ("pd", "sens")}
    paired = [s for s in man["sources"] if s["file"] in archives]
    if {s["file"] for s in paired} != archives:
        raise ValueError("A paired source is missing from the snapshot manifest")
    html, md = render(b, man)
    save(out / "index.html", html.encode())
    save(out / "REPORT.md", md.encode())
    files = [
        Path(__file__),
        HERE / "pd_brief.css",
        HERE / "pd_brief.js",
        SHARED / "engine.js",
        SHARED / "intervals.js",
        SHARED / "intervals.css",
        Path(theme.__file__),
        Path(theme.__file__).with_name("report.css"),
    ]
    save(
        out / "manifest.json",
        (
            json.dumps(
                dict(
                    target=b["day"],
                    cap_unit="$/MWh",
                    seq=b["seq"],
                    header=b["issue"],
                    receipt=b["receipt"],
                    asof=man["asof"],
                    references=b["refs"],
                    paired_runs=len(b["vintages"]),
                    pending_sequences=b["pending"],
                    missing_slots=b["gaps"],
                    source_count=len(man["sources"]),
                    paired_sources=paired,
                    unit_map_sha256=next(
                        v
                        for k, v in man["code"].items()
                        if k.endswith("reference_units.csv")
                    ),
                    snapshot=folder.name,
                    snapshot_manifest_sha256=sha(folder / "manifest.json"),
                    inputs=inputs,
                    generator={p.name: sha(p) for p in files},
                    theme=theme.VERSION,
                    python=platform.python_version(),
                    rebuild=f"python -m scripts.pd_forward_brief --snapshot local_exports/pd_forward/{b['day']}/{folder.name}",
                    outputs={
                        name: sha(out / name) for name in ("index.html", "REPORT.md")
                    },
                ),
                indent=2,
            )
            + "\n"
        ).encode(),
    )
    print(out / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    folder = args.snapshot or Path(
        json.loads(Path("local_exports/pd_forward/latest.json").read_bytes())["folder"]
    )
    target = json.loads((folder / "manifest.json").read_bytes())["target"]
    build(
        folder,
        args.out
        or Path("reports/pd_washouts") / (target.replace("-", "") + "_forward"),
    )
