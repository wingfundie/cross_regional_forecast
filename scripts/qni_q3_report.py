"""Publish the fixed Q3 research cut and embed its CSV evidence for offline use."""

import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

import markdown
import pandas as pd
from qni_q3_study import OUT, LINKS, save

names = dict(zip(LINKS, ["QNI", "Terranora", "VNI"]))
r = pd.read_csv(OUT / "rankings.csv")
m = pd.read_csv(OUT / "monthly_p90.csv")
a = pd.read_csv(OUT / "setters.csv")
h = pd.read_csv(OUT / "contractions.csv")
t = pd.read_csv(OUT / "setter_nos_proxy.csv")
q = r[r.target.isin(["export", "import_magnitude", "flow"])].copy()
yoy = pd.read_csv(OUT / "yoy.csv")
sept = yoy[(yoy.link == LINKS[0]) & (yoy.years == "2025 to 2026") & (yoy.mon == 9)]
shift = sept.set_index(["direction", "evening"])["median"]
terr = r[(r.link == LINKS[1]) & (r["sample"] == "2024+2025")].set_index(["target", "method"]).mae
coverage = pd.read_csv(OUT / "coverage.csv")
negative = coverage[
    (coverage.link == LINKS[1])
    & (coverage.month >= "2024-07")
    & coverage.month.str[5:].isin(["07", "08", "09"])
].negative_exports.sum()
q["link"] = q.link.map(names)
q["target"] = q.target.replace("import_magnitude", "import")
q["within_50"] *= 100
assert len(q) == 64 and len(t.spell.unique()) == 84
leaders = a[a["rank"] == 1].sort_values(["link", "direction", "month"])
new = leaders.drop_duplicates(["link", "direction", "setter"]).copy()
save(new, "first_dominance")
d = m[m.sustained & m.direction.isin(["export", "import_magnitude"])].copy()
d["link"] = d.link.map(names)
d["direction"] = d.direction.replace("import_magnitude", "import")
sp = h[h.direction == "import_magnitude"].copy()
links = pd.read_csv(OUT / "setter_invocations.csv")
ramp_only = links.GENCONSETID.str.fullmatch("#.*_RAMP.*").groupby(links.spell).all()
sp["has_setter_link"] = sp.spell.isin(ramp_only.index)
sp["ramp_only"] = sp.spell.isin(ramp_only[ramp_only].index)
sp["has_schedule_overlap"] = sp.spell.isin(t.spell)
assert not (sp.ramp_only & sp.has_schedule_overlap).any()
best = t.sort_values("nunique", ascending=False).drop_duplicates("spell")
sp = sp.merge(best[["spell", "GENCONSETID", "OUTAGEID", "GENCONID", "nunique"]], on="spell", how="left")
sp = sp.merge(
    pd.read_csv(OUT / "spell_audit.csv")[["spell", "status", "sets", "outage_ids"]], on="spell"
)
save(sp, "spell_index")
sp["link"] = sp.link.map(names)
sp = sp.sort_values("hours", ascending=False).groupby("link").head(4)
sp["start"] = sp.start.str[:16]
sp["end"] = sp.end.str[:16]


def table(x, cols, titles):
    df = x[cols.split()].copy()
    df.columns = titles.split("|")
    return df.to_markdown(index=False, floatfmt=".1f")


def ranks(sample, link, target):
    x = q[(q.link == link) & (q.target == target) & (q["sample"] == sample)].sort_values("rank")
    if link == "VNI":
        return table(x, "rank method mae bias evening_mae", "Rank|Method|MAE|Bias|Evening")
    return table(
        x,
        "rank method mae bias evening_mae within_50 near_mae",
        "Rank|Method|MAE|Bias|Evening|Within 50 (%)|Near limit",
    )


def four(sample):
    return "\n\n".join(
        "#### " + link + " " + side + "\n\n" + ranks(sample, link, side)
        for link in ["QNI", "Terranora"]
        for side in ["export", "import"]
    )


def chart(link, top):
    g = m[m.link == link]
    paths = []
    for side, color in [("export", "#15637d"), ("import_magnitude", "#be5421")]:
        values = g.loc[g.direction == side, "p90"]
        assert len(values) == 33
        points = " ".join(f"{48+i*20:.1f},{198-172*v/top:.1f}" for i, v in enumerate(values))
        paths.append(f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{points}"/>')
    labels = "".join(
        f'<text x="{48+i*20}" y="221" text-anchor="middle">{lbl}</text>'
        for i, lbl in [
            (0, "Jan 24"),
            (6, "Jul"),
            (12, "Jan 25"),
            (18, "Jul"),
            (24, "Jan 26"),
            (32, "Sep 26"),
        ]
    )
    grid = "".join(
        f'<path d="M48 {198-i*43}h640" stroke="#dae1e3"/><text x="40" y="{202-i*43}" text-anchor="end">{top*i//4}</text>'
        for i in range(5)
    )
    return f'<figure><figcaption>{names[link]} monthly p90 in MW</figcaption><svg viewBox="0 0 730 234" role="img" aria-label="{names[link]} p90 over 33 months" font-size="13" fill="#415663">{grid}{labels}{"".join(paths)}</svg><b style="color:#15637d">Export</b> &nbsp; <b style="color:#be5421">Import magnitude</b></figure>'


changes = table(
    d, "link direction month prior p90 next second", "Link|Direction|Month|Prior|p90|Next|Two later"
)
longest = table(sp, "spell link start end hours minimum", "ID|Link|Start|End|Hours|Low MW")
dom = new[new.month >= "2025-02"].copy()
dom["link"] = dom.link.map(names)
dom["share"] *= 100
dom["first_seen"] = dom.first_seen.str[:16]
dom = table(
    dom,
    "link direction setter first_seen month share",
    "Link|Side|Setter|First observed|First lead|Share (%)",
)
text = f"""# Choosing Q3 border forecasts for NSW

Which limit profiles should drive the QNI and Terranora backtest, and how should it estimate NSW imports from Victoria? This study compares forecasts frozen on 30 June with the next three market months. It runs no dispatch simulation.

## 1. What the data check establishes

**The IFC gate remains open.** The requested Atlas command could not import stack_simulator. No matching INTERCONNECTOR_FLOW_CONSTRAINTS extract or l1_parity.json was located. All four IFC match rates are unknown. Do not approve 2024 or 2025 IFC limits on this evidence.

**The direct AEMO comparison passed.** The rest of this report uses AEMO dispatch records throughout. I matched the daily DispatchIS release to the monthly MMSDM DISPATCHINTERCONNECTORRES archive from 1 June 04:05 through 1 October 04:00, 2026. The two releases describe the same underlying dispatch decisions.

| Link | Five-minute pairs | Export match | Import match | Both setter series |
|---|---:|---:|---:|---:|
| NSW1-QLD1 | 35,136 | 100% | 100% | 100% |
| N-Q-MNSP1 | 35,136 | 100% | 100% | 100% |

No pairs were missing. Maximum absolute raw limit difference was 0 MW in each direction. The comparison used a tolerance of 0.000001 MW and required at least 95% for every direction. There were no public mismatches to display. This check cannot detect transformations in IFC.

## 2. Changes in limits and prolonged contractions

QNI and Terranora export from NSW to Queensland. Imports run south. AEMO reports limits calculated in the dispatch solution. These values do not measure maximum secure physical transfer capability.

In July 2026, QNI export p90 rose by 229 MW and import p90 rose by 105 MW. Terranora import p90 fell by 58 MW. September showed the largest QNI change against 2025. Across the weekday and weekend evening slots, the median absolute shift in p50 was {shift['export',True]:.0f} MW for export and {shift['import_magnitude',True]:.0f} MW for import. Outside those hours it was {shift['export',False]:.0f} MW and {shift['import_magnitude',False]:.0f} MW. The static limit fields at the three origins did not change.

<!--charts-->

### Which monthly moves persisted?

Each row compares the month's p90 with the previous month. The difference must exceed 50 MW in the same direction for the month and both following months. This definition allows overlapping moves and cannot confirm new shifts in August or September 2026. The profiles file also reports p10, p50 and p90 separately for every month, day type and half-hour.

{changes}

### Which constraints led each month?

AEMO's export and import setter fields identify the equation setting the limit. They do not establish a nonzero shadow price. The requested IC_LHS_BINDING_CONSTRAINTS feed was unavailable. First observation starts in January 2025. A monthly leader has the most five-minute observations, even if its share is below 50%. The table omits leaders already dominant in the first month.

{dom}

### Where did imports contract for at least six hours?

QNI recorded **168** spells and Terranora **390**. Each spell has at least 12 consecutive half-hours below 60% of its monthly p90. The threshold updates at a month boundary. The start is the beginning of the first qualifying interval. The following table lists the longest four per link.

{longest}

The 2 to 13 September 2025 QNI spell reached 99.9 MW. For 2,356 five-minute intervals, the import setter F_Q++BCDM_L6 matched invoked set N-DMSR_8J and scheduled outage 959540. AEMO recorded LASTCHANGED for this invocation on 28 July 2025 at 21:44:03. Historical receipt time is unknown. The snapshot was generated at 06:00:04 on 2 September. Publication time is unverified. This is a possible association.

The spell index covers all 558 primary spells. A matching set included the observed setter in {len(ramp_only)} spells. Of these, {ramp_only.sum()} matched only ramp constraints. The spell index flags them separately because they provide no evidence of a scheduled outage. A recent schedule existed for 289 spells. For 84 spells the invocation, setter and outage windows overlapped. The 269 spells without a recent schedule have unknown NOS coverage. **No NOS match has verified publication time.** A missing record cannot establish that an outage was absent.

## 3. Limit rankings

MAE and bias are in MW. Bias is forecast minus actual. Evening covers intervals beginning at 16:00 through 20:30. Near-limit MAE uses only half-hours with mean cleared flow within 5 MW of the signed directional bound. Every method scored the same 4,416 half-hours per quarter, including 920 evening observations. The evidence gives counts for each subset, monthly scores and persistence skill.

### Q3 2024 and Q3 2025, equally weighted

The two-year monthly median had the lowest QNI error in both directions. Its export lead over the 90-day mean was 6.4 MW, but it lost to that mean in 2024. Terranora's two leading methods were separated by less than 0.6 MW in each direction. Two quarters give little evidence that such small differences will persist.

{four('2024+2025')}

### Does the export sign change the decision?

The main tables preserve signed export limits. Terranora had {negative:,} negative export half-hours across the three quarters. Negative values can require flow in the opposite direction. The alternative target export_magnitude averages six absolute five-minute limits. Both targets use the signed bound to identify near-limit intervals.

| Terranora export target | 120-day median MAE | 90-day mean MAE |
|---|---:|---:|
| Signed | {terr['export','latest_120d_p50']:.2f} MW | {terr['export','latest_90d_mean']:.2f} MW |
| Magnitude | {terr['export_magnitude','latest_120d_p50']:.2f} MW | {terr['export_magnitude','latest_90d_mean']:.2f} MW |

In 2024 and 2025 the preferred method changes with the definition. Use the 90-day mean if both directions are scored as magnitudes. Compare errors within a row because the two targets have different meanings. QNI export still favours the two-year median under both definitions.

### Q3 2026, backtest window

Treat this quarter as in-sample for the backtest choice. The two-year median led all four overall comparisons. QNI export remained difficult near the limit. Its 258.2 MW overall MAE rose to 549.0 MW on just 52 near-limit observations. The 90-day mean reached 370.9 MW on those 52 observations but lost overall.

{four('2026')}

## 4. VNI exchange into NSW

Positive cleared VIC1-NSW1 flow represents NSW net import, ignoring losses. The two-year mean led the earlier comparison. In 2026, the 90-day mean led by 26.7 MW. All entries are errors in MW.

### Q3 2024 and Q3 2025, equally weighted

{ranks('2024+2025','VNI','flow')}

### Q3 2026, backtest window

{ranks('2026','VNI','flow')}

## 5. What to run

Use **two_years_p50** for both QNI directions. Run **latest_90d_mean** as the alternative, especially for ordinary import conditions. Use **latest_120d_p50** for signed Terranora export and **latest_90d_mean** for Terranora import. Include the two-year median in the Terranora comparison to test the 2026 reversal. For VNI use **two_years_mean**. Keep the 2026 result separate from selection.

**Keep all 2024 and 2025 periods.** The long QNI restrictions in September 2025 matter to the backtest. Removing the 2 to 13 September spell alone lowers two-year median import MAE from 177.3 to 150.8 MW across the two selection quarters. Removing the Q3 portions of all three long spells starting 2, 15 and 30 September drops 846 half-hours from 2025. The 90-day mean then has the lower MAE at 129.8 MW, compared with 132.5 MW for the two-year median. This sensitivity uses realised conditions and cannot select dates in advance.

### Definitions and reproducibility

- Use fixed UTC+10. The market date is the interval end less 4 hours and 5 minutes. Each half-hour averages six distinct consecutive readings. Physical intervention rows take precedence, then highest numeric RUNNO and latest LASTCHANGED.
- Export uses EXPORTLIMIT. The requested import magnitude averages the six absolute IMPORTLIMIT readings. Signed sensitivity uses minus IMPORTLIMIT, preserving forced flow. For Terranora the earlier winning import MAE increases from 29.1 to 42.4 MW when signed. Use signed bounds for any subsequent dispatch work.
- A forecast uses interval ends and changes strictly before 30 June 04:00. The latest eligible end was 03:30 each year. Q3 starts with the interval ending 1 July 04:30 and ends 1 October 04:00. Historical receipt timestamps are unavailable. This is an archive replay, with no claim of live issue-time performance.
- Every profile uses market weekday or weekend and half-hour. Recent windows end at the origin. Two-year profiles pool the same delivery month in both previous years. Seasonal ratio multiplies the latest 90-day median by the historical target-month median divided by the pooled median of the corresponding two 90-day windows. Seasonal difference adds the historical change to the latest median. Both limit adjustments have an upper cap at the static rating. VNI uses the same additive median adjustment without a cap.
- Rated uses the effective, authorised AEMO INTERCONNECTORCONSTRAINT EXPORTLIMIT and IMPORTLIMIT fields at origin. The NEMPY copy was unavailable. QNI used 2,204 and 2,478 MW. Terranora used 264 MW both ways. Persistence repeats the last eligible half-hour. Monthly and quarterly scores include the share within 50 MW and skill equal to one minus MAE divided by persistence MAE.
- For each primary spell, the invocation file lists NEM-wide non-system-normal, non-intervention NETWORK records whose latest available change was at or before spell start. Open ends use 2200 as a calculation sentinel. Monthly invocation history starts in December 2023. Earlier open or superseded records may be missing or stale. Set membership uses versions effective and changed by spell start from September 2022 onward. The strongest links require the observed setter during the overlapping invocation.
- NOS uses the latest report generated within 90 minutes before spell start, beginning 29 August 2025. It joins the same set and outage ID during overlapping scheduled intervals and excludes superseded, withdrawn, complete and informational bookings. Generation is a proxy only. Schedules and setters enter the diagnostic analysis only.

### Evidence and rerun

The evidence ZIP contains the CSVs, the public parity result and the Atlas error. Start with rankings.csv, scores.csv and spell_index.csv. Use the spell ID to join invoked_sets.csv, setter_invocations.csv and setter_nos_proxy.csv. Profiles and year comparisons are in profiles.csv and yoy.csv. The source inventory gives archive hashes, URLs, extract hashes and row counts. The spell audit records NOS members and archive hashes.

From the project root, run these Python scripts under scripts in order. Install the repository requirements first. The input collector uses cached files or downloads the required public AEMO archives. The outage step also requires the existing NOS weekly change archives under data/forecast_experiments/vni_diurnal_nos_v2/nos/weeks and data/nos_binding_v1/nos_weeks. Without those archives, use the published outage CSVs and skip steps 3 and 4. The independent score replay in step 5 uses the five-minute extracts and published profiles. The prose refers to this fixed data cut. Recheck it if the inputs change.

1. qni_public_inputs.py
2. qni_q3_study.py
3. qni_q3_outages.py
4. qni_q3_links.py
5. qni_q3_check.py
6. qni_q3_report.py
"""


evidence = [
    *OUT.glob("*.csv"),
    *(OUT / "atlas_parity").glob("public*.csv"),
    OUT / "atlas_parity/status.json",
    OUT / "atlas_parity/attempt.txt",
    OUT / "replay_summary.json",
]
bundle = io.BytesIO()
with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as z:
    for p in sorted(evidence):
        name = zipfile.ZipInfo(p.relative_to(OUT).as_posix())
        z.writestr(name, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
(OUT / "evidence.zip").write_bytes(bundle.getvalue())
md = text.replace("<!--charts-->", "[Monthly p90 data](monthly_p90.csv)")
(OUT / "QNI_limits_report.md").write_text(
    md.replace("The evidence ZIP", "[The evidence ZIP](evidence.zip)"), encoding="utf-8"
)
body = markdown.markdown(text, extensions=["tables", "toc"])
body = body.replace("<!--charts-->", chart(LINKS[0], 1400) + chart(LINKS[1], 240))
body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
css = """
*{box-sizing:border-box}body{background:#f6f6f1;color:#192f3c;font:17px/1.6 system-ui;margin:0}
main{max-width:1000px;padding:30px 5% 90px;margin:auto;background:white}
header{font-size:13px;font-weight:700;letter-spacing:.11em;color:#23665d;border-top:4px solid;padding-top:14px}
h1,h2,h3,h4{line-height:1.18;text-wrap:balance}
h1{font:600 clamp(34px,5vw,54px)/1.08 Georgia;max-width:760px;margin:36px 0 20px}
h1+p{font-size:20px;color:#335866}h2{font:600 30px/1.2 Georgia;margin-top:56px;padding-top:22px;border-top:2px solid #a8c4bf}
h3{margin:36px 0 16px;color:#165951;font-size:21px}h4{margin:24px 0 8px}
p,li{max-width:78ch;overflow-wrap:anywhere}li{margin:.6em 0}figure{margin:26px 0;padding:15px;background:#f2f7f7;font-size:14px}
figcaption{font-weight:650}svg{width:100%;display:block}.scroll{overflow:auto;margin:12px 0 20px}
table{white-space:nowrap;border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th{background:#173c4a;color:white}td,th{padding:8px 11px;text-align:left}tr:nth-child(even){background:#f0f5f4}
a{display:inline-block;text-decoration:none;background:#175b55;color:white;padding:10px 15px;letter-spacing:0;border-radius:5px}
nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
@media(max-width:600px){main{padding:18px 16px 60px}body{font-size:16px}h2{font-size:26px}figure{padding:6px}h1+p{font-size:18px}}
"""
doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Q3 border forecasts for NSW</title><style>{css}</style></head><body><main>
<header><nav>NSW &nbsp; / &nbsp; Q3 2024, 2025 AND 2026 <a download="evidence.zip" href="data:application/zip;base64,{base64.b64encode(bundle.getvalue()).decode()}">Download all CSVs</a></nav></header>
{body}</main></body></html>"""
(OUT / "QNI_limits_report.html").write_text(doc, encoding="utf-8")
files = [*evidence, OUT / "evidence.zip", OUT / "QNI_limits_report.md", OUT / "QNI_limits_report.html"]
files.extend(Path("scripts").glob("qni_q3_*.py"))
files.append(Path("scripts/qni_public_inputs.py"))
manifest = {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
