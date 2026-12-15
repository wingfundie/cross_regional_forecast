"""Render the bid stack research proposal from the reviewed, compact snapshot."""
import base64
import csv
import hashlib
import io
import json
import re
from html import escape
from pathlib import Path

import bs4
import markdown
from bs4 import BeautifulSoup
from report_theme import report_theme as theme

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/bidstack_design"
SOURCE = OUT / "README.md"
DATA = OUT / "evidence.json"
STYLE = ROOT / "scripts/bidstack_design.css"
REPO = "https://github.com/wingfundie/cross_regional_forecast/blob/codex/nem-forecast-lab/"
CHAPTERS = [
    ("scenario", "The forward question"), ("observations", "Three days of offers"),
    ("architecture", "Five modelling steps"), ("gentailers", "Gentailers & retail"),
    ("conditions", "Market conditions"), ("models", "Model competition"),
    ("technologies", "Technology differences"), ("sample", "DUID testing universe"),
    ("sources", "Data & prior research"), ("storage", "Storage budget"),
    ("tests", "Evaluation plan"), ("timing", "Forward information"),
    ("interface", "Proposed interface"), ("roadmap", "Research sequence"),
    ("decisions", "Open decisions"), ("evidence", "Evidence & rebuild"),
]


def embed(mime, content):
    return f"data:{mime};base64," + base64.b64encode(content).decode("ascii")


def fragment(html):
    return BeautifulSoup(html, "html.parser")


def rows(table):
    return [[cell.get_text(strip=True) for cell in row.find_all("td")]
            for row in table.tbody.find_all("tr")]


def comparison(data, table):
    """Display three equal-scale bars for each unit, with the numeric values visible."""
    days = data["days"]
    examples = rows(table)
    csv_file = io.StringIO(newline="")
    writer = csv.writer(csv_file)
    writer.writerow(["trading_day", "interval_end_nem", "duid", "technology", *data["fields"]])
    for duid, technology, *values in examples:
        for day, expected in zip(days, values, strict=True):
            mw = day["gen_mw_1900"][duid]
            if mw[1] != int(expected) or sorted(mw) != mw:
                raise ValueError(f"Check {duid} on {day['day']}")
            writer.writerow([day["day"], "19:00", duid, technology, *mw])
    labels = ["≤ $0", "≤ $100", "≤ $300", "Max availability"]
    buttons, views = [], []
    for i, label in enumerate(labels):
        buttons.append(f'<button type="button" data-series="{i}" aria-controls="view{i}" '
                       f'aria-pressed="{str(i == 1).lower()}">{label}</button>')
        limit = max(max(d["gen_mw_1900"][u][i] for u, *_ in examples) for d in days)
        bars = []
        for duid, technology, *_ in examples:
            bars.append(f'<div class="unit">{duid}<small>{technology}</small></div>')
            for day in days:
                value = day["gen_mw_1900"][duid][i]
                bars.append(f'<div class="bar"><i style="width:{100*value/limit:.3f}%"></i>'
                            f'<b>{value:,}</b></div>')
        hide = "" if i == 1 else " hidden"
        views.append(f'<div id="view{i}" class="series"{hide}><div class="grid">'
                     f'<strong>MW</strong><strong>9 Dec</strong><strong>10 Dec</strong>'
                     f'<strong>11 Dec</strong>{"".join(bars)}</div>'
                     f'<div class="scale">Common scale for this view · 0 to {limit:,} MW</div></div>')
    control = ('<div class="controls" role="group" aria-label="Price threshold in dollars per MWh '
               'or declared maximum availability">' + "".join(buttons) + '</div>')
    chart = control + '<div aria-live="polite">' + "".join(views) + '</div>'
    graphic = theme.figure_html(
        chart, "Observed  /  Interval ending 19:00 NEM  ·  9–11 December 2026",
        "Select a nominal price ceiling ($/MWh) or maximum availability. Each bar shows MW. "
        "Source · AEMO BIDMOVE_COMPLETE, generation direction only.",
        embed("text/csv", csv_file.getvalue().encode()),
    )
    fig = fragment(graphic)
    fig.a["download"] = "bidstack-1900.csv"
    fig.a.string = "CSV ↓"
    return fig


def segmented(labels, names, matrix, total, caption, note):
    legend = "".join(f'<span><i class="fill{i}"></i>{escape(s)}</span>'
                     for i, s in enumerate(labels))
    lines = []
    for name, amounts in zip(names, matrix, strict=True):
        if sum(amounts) != total or min(amounts) < 0:
            raise ValueError(f"Invalid chart total for {name}")
        parts = []
        for i, v in enumerate(amounts):
            title = escape(f"{labels[i]} · {v:,}")
            parts.append(f'<div class="fill{i}" style="width:{100*v/total:.3f}%" '
                         f'title="{title}">{v:,}</div>')
        lines.append(f'<div class="stackline"><b>{name}</b><div>{"".join(parts)}</div></div>')
    return fragment(theme.figure_html(
        f'<div class="stacked"><div class="key">{legend}</div>{"".join(lines)}</div>',
        caption, note))


def enrich(s, data):
    text = s.get_text()
    for name in ("common_gen", "same_ladder", "same_ladder_moved_50mw_at_100_vs_day1"):
        if str(data[name]) not in s.select_one("#observations").get_text():
            raise ValueError("Reconcile headline count with evidence")
    for link in s.find_all("a", href=True):
        if link["href"].startswith("../../"):
            rel = link["href"][6:]
            if not (ROOT / rel).is_file():
                raise ValueError(rel)
            link["href"] = REPO + rel
        if link["href"] == "evidence.json":
            link["href"] = embed("application/json", DATA.read_bytes())
            link["download"] = "bidstack-evidence.json"
    observed = s.select_one("#observations table")
    observed.find_previous("h3").insert_before(comparison(data, observed))
    for p in s.find_all("p"):
        if p.get_text().startswith("Qᵢ"):
            p["class"] = "equation"
            p.clear()
            p.append(fragment('Q<sub>i,t</sub>(p) = min { A<sub>i,t</sub>, '
                              'Σ<sub>b=1…10</sub> V<sub>i,t,b</sub> × 1[P<sub>i,d,b</sub> ≤ p] }'))
    model = s.select_one("#architecture")
    model.h3.insert_before(fragment(
        '<div class="flow">' + ''.join(f'<span>{x}</span>' for x in
        ("Market inputs", "Similar days", "Unit offers", "Rebids", "Joint stacks")) + '</div>'))
    coal = model.table
    amounts = []
    for col in zip(*(r[1:] for r in rows(coal))):
        a, b, c, d = [int(col[j]) for j in (1, 3, 5, 7)]
        amounts.append([a, b-a, c-b, d-c])
    coal.insert_before(segmented(
        ["≤ $0", "> $0 to $100", "> $100 to $300", "> $300"],
        ["High VRE", "Normal", "Scarcity"], amounts, 700,
        "Illustration  /  Where the same 700 MW sits on the price ladder",
        "Segments show MW in distinct price ranges. The table below gives cumulative MW. "
        "These scenarios are hypothetical."))
    sizes, budget = s.select("#storage table")
    for day, row in zip(data["days"], rows(sizes), strict=True):
        expected = [f"{day[key]/1e6:.2f} MB" for key in ("archive_bytes", "energy_parquet_bytes")]
        if row[1:] != expected:
            raise ValueError("Size table differs from snapshot")
    measured = [day["energy_parquet_bytes"] * 730 / 1e9 for day in data["days"]]
    if f"{min(measured):.2f}–{max(measured):.2f} GB" not in text:
        raise ValueError("Recheck extrapolation")
    mb = [int(r[1].replace(",", "")) for r in rows(budget)]
    if mb[-1] != 5000 or sum(mb[:-1]) != 5000:
        raise ValueError("Budget must balance to 5 GB")
    budget.insert_before(segmented(
        ["Source tables", "Features & models", "Results & reports", "Scratch & reserve"],
        ["5,000 MB"], [[sum(mb[:7]), sum(mb[7:9]), sum(mb[9:11]), sum(mb[11:13])]], 5000,
        "Proposed allocation  /  Peak storage", "Decimal MB. Includes 600 MB of temporary "
        "space and 300 MB of unallocated contingency."))
    for table in s.find_all("table"):
        title = table.find_previous(["h2", "h3"]).get_text()
        table.wrap(s.new_tag("div", attrs={"class": "table-wrap", "tabindex": "0",
                                          "role": "region", "aria-label": title}))
        for th in table.find_all("th"):
            th["scope"] = "col"
        if table.th.get_text() in ("DUID", "Cumulative threshold", "Trading day",
                                   "Category", "Component", "Configuration"):
            table["class"] = "numeric"
        elif len(table.find_all("th")) == 3:
            table["class"] = "comparison"
            for row in table.tbody.find_all("tr"):
                for col, th in zip(row.find_all("td"), table.find_all("th"), strict=True):
                    col["data-label"] = th.get_text()


SCRIPT = """
const controls = document.querySelectorAll('[data-series]');
controls.forEach(button => button.addEventListener('click', () => {
  controls.forEach(el => {
    const chosen = el === button;
    el.setAttribute('aria-pressed', String(chosen));
    document.getElementById(el.getAttribute('aria-controls')).hidden = !chosen;
  });
}));
const links = [...document.querySelectorAll('.rail a')];
const chapters = [...document.querySelectorAll('section')];
function locate() {
  let active = chapters.findLastIndex(s => s.getBoundingClientRect().top < innerHeight * .33);
  if (innerHeight + scrollY >= document.documentElement.scrollHeight - 2) active = links.length - 1;
  links.forEach((a, i) => {
    if (active === i) a.setAttribute('aria-current', 'location');
    else a.removeAttribute('aria-current');
  });
  document.querySelector('.progress').style.width =
    (100 * scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight)) + '%';
}
addEventListener('scroll', locate, {passive:true});
addEventListener('resize', locate);
locate();
document.querySelector('.mobile').addEventListener('click', e => {
  if (e.target.closest('a')) document.querySelector('.mobile').open = false;
});
"""


def build():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    md = SOURCE.read_text(encoding="utf-8")
    front, *parts = re.split(r"^## ", md, flags=re.MULTILINE)
    heading, _, intro, scope = front.strip().split("\n\n")
    header = theme.hero(
        "INTERFLOW   /   NEM RESEARCH DESIGN", "Forecasting the NEM bid stack",
        "from forward conditions", intro, ["15 December 2026", "Intraday to 90 days",
                                           "Five-minute offers", "Research proposal"])
    metrics = [
        ("Generation DUIDs", data["common_gen"], "Present on all three days"),
        ("Unchanged ladders", data["same_ladder"], "All ten prices held across dates"),
        ("Moved at least 50 MW", data["same_ladder_moved_50mw_at_100_vs_day1"],
         "At or below $100 within the unchanged group"),
        ("Project storage limit", "5 GB", "Includes temporary files and models"),
    ]
    top = ('<div class="progress"></div><div id="top"></div>' + header +
           '<div class="snapshot">HISTORICAL CHECK &nbsp; / &nbsp; 9–11 DEC 2026 &nbsp; + &nbsp; DESIGN LIMIT</div>'
           '<div class="metrics">' + "".join(theme.metric(*row) for row in metrics) + '</div>'
           f'<p class="callout">{escape(scope)}</p>')
    links, content = [], []
    for n, ((key, short), part) in enumerate(zip(CHAPTERS, parts, strict=True), 1):
        title, body = part.split("\n", 1)
        title = title.removeprefix(f"{n}. ")
        tag = f"{n:02d}" if n <= 15 else "A"
        links.append(f'<a href="#{key}"><span>{tag}</span>{escape(short)}</a>')
        html = markdown.markdown(body, extensions=["tables"])
        content.append(f'<section id="{key}"><div class="section-kicker">{tag} &nbsp; / &nbsp; '
                       f'{escape(short.upper())}<a href="#contents">Contents ↑</a></div>'
                       f'<h2>{escape(title)}</h2>{html}</section>')
    doc = fragment("".join(content))
    enrich(doc, data)
    first = doc.select_one("#scenario ol")
    cards = (theme.finding(i, li.strong.get_text().rstrip("."),
                           li.get_text()[len(li.strong.get_text()):].strip())
             for i, li in enumerate(first.find_all("li"), 1))
    first.replace_with(fragment('<div class="findings">' + ''.join(cards) + '</div>'))
    links = "".join(links)
    nav = ('<details class="mobile" id="contents"><summary>Contents · 15 chapters and evidence</summary>'
           f'<nav>{links}</nav></details><div class="layout"><aside><nav class="rail">'
           f'<b>CONTENTS</b>{links}</nav></aside>')
    body = (top + nav + '<article>' + str(doc) + '</article></div>'
            '<footer>INTERFLOW · Research design &nbsp; / &nbsp; December 2026'
            '<a href="#top">Back to top ↑</a></footer><a class="up" href="#top" '
            'aria-label="Back to top">↑</a>')
    html = theme.render_page(heading[2:], body, plotly=False)
    html = html.replace("</style>", "\n" + STYLE.read_text(encoding="utf-8") + "</style>")
    html = html.replace("</body>", f"<script>{SCRIPT}</script></body>")
    output = OUT / "index.html"
    output.write_bytes((html + "\n").encode("utf-8"))
    inputs = [SOURCE, DATA, STYLE, Path(__file__).resolve(), Path(theme.__file__),
              Path(theme.__file__).with_name("report.css")]

    def fingerprint(path):
        return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()

    manifest = {
        "edition": "2026-12-15", "trading_days": [d["day"] for d in data["days"]],
        "rebuild": "python scripts/build_bidstack_design.py",
        "dependencies": {"Markdown": markdown.__version__, "beautifulsoup4": bs4.__version__},
        "sha256_utf8_lf": {p.relative_to(ROOT).as_posix(): fingerprint(p) for p in inputs + [output]},
    }
    (OUT / "manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
    print(f"Rendered {len(parts)-1} chapters and evidence to {output}")


if __name__ == "__main__":
    build()
