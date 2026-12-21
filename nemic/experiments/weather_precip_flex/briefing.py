"""Offline desk note and interactive views built solely from the export frames."""

import json
from html import escape

import markdown
from plotly.offline import get_plotlyjs

from .report import Audit, MODELS

CAVEAT = (
    "Research only. Run identities and publication times are unverified. Previous-run offsets may stitch cycles. "
    "D+4 uses D3 and D+6/7 use D5. Phase 2 stresses are hypothetical and extrapolate below elevated heat. "
    "MW values are conditional window means, with a fixed afternoon cloud stress and no holiday adjustment. "
    "Live Ensemble Context is separate from deterministic predictions."
)

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f6f2;color:#163338;font:16px/1.5 system-ui,sans-serif}
main{max-width:1220px;margin:auto;padding:36px 4vw 80px}h1,h2{letter-spacing:-.035em;line-height:1.1}
h1{font-size:clamp(32px,5vw,58px);margin:18px 0}h2{margin-top:2em;font-size:27px}
header{border-top:5px solid #00665b;padding:15px 0;font:bold 12px monospace;letter-spacing:.1em;color:#00665b}
article,figure,.scroll{background:white;border:1px solid #dde4e1;border-radius:10px;margin:14px 0;overflow:auto}
figure{padding:12px}figcaption{font-weight:650;padding:8px}table{border-collapse:collapse;width:100%;font-size:14px;
white-space:nowrap;font-variant-numeric:tabular-nums}td,th{padding:10px;text-align:right;border-bottom:1px solid #e3e8e6}
td:first-child,th:first-child{text-align:left}th{color:#476064;background:#ecf0ed}p{max-width:90ch}
b{padding:4px 8px;border-radius:4px;font-size:12px;background:#dcf3eb;color:#065744}
.WATCH{background:#f9efcf;color:#795200}.ELEVATED{background:#ffe5cc;color:#9d4105}.HIGH{background:#fddada;color:#9b1820}
select{font:inherit;padding:9px;border:1px solid #93aea8;border-radius:5px;color:inherit;background:white}
.plot{width:100%;height:350px}section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
article{padding:16px}article strong{font-size:24px;display:block}article small{display:block}
@media(max-width:700px){section{grid-template-columns:1fr;gap:0}article{margin:4px 0}main{padding-top:15px}
td,th{padding:8px}figure{padding:4px}.plot{height:310px}}
"""

JS = """
const choose=document.getElementById('area');
function plot(id,data,unit){
 Plotly.react(id,data,{margin:{l:58,r:14,t:14,b:82},paper_bgcolor:'white',plot_bgcolor:'white',
  font:{family:'system-ui',color:'#244447'},yaxis:{title:{text:unit},gridcolor:'#e4ebe8',zerolinecolor:'#8a9d98'},
  xaxis:{type:'category',tickangle:-30},legend:{orientation:'h',y:-.30,font:{size:11}},hovermode:'x unified'},
  {responsive:true,displayModeBar:false});
}
function render(){
 const rows=series[choose.value];
 function trace(key,name,color,type='scatter'){
   return {name,type,x:rows.map(r=>r.day),y:rows.map(r=>r[key]),marker:{color},mode:'lines+markers'} }
 plot('temp',[trace('t','Forecast','#00675e'),trace('q','Ex ante P10','#cc512d'),
  trace('s','Frontal P50','#5659ad')],'Tmax (°C)');
 plot('load',[trace('dry','Dry P10','#00675e','bar'),trace('rain','Cloudy P10','#d77939','bar'),
  trace('front','Frontal P50','#5659ad','bar')],'Afternoon ΔMW');
 document.querySelectorAll('[data-area]').forEach(el=>el.hidden=el.dataset.area!==choose.value);
}
choose.onchange=render;render();
"""


def write(root, d, scenarios, paths, mw, ens, receipt):
    keys = ["site", "model", "forward_date_aest"]
    joined = d.merge(
        mw,
        on=["model", "region", "state", "forward_date_aest", "lead_days_actual", "mapped_model_lead"],
        validate="m:1",
    )
    if len(ens):
        joined = joined.merge(ens[keys + ["ens_tmax_p10", "ens_prob_bust_3c"]], on=keys, validate="1:1")
    hot = joined.loc[joined.groupby(["forward_date_aest", "state"]).p_bust_era5_3c.idxmax()]
    md = [
        "# Forward heat and rain risk",
        f"Fetched {receipt:%d %b %Y at %H:%M:%S} AEST · fixed UTC+10",
        CAVEAT,
        "## Daily screen",
        "Each state shows its highest estimated chance of a temperature miss of at least 3°C across both sites and providers. The same provider supplies the regional MW estimate.",
        "| Day | Lead → fit | State | Site | Model | Tmax °C | Bust | Tier | P10 Δ°C | ENS P10 °C | Dry PM ΔMW | Cloudy PM ΔMW |",
        "|---|---|---|---|---|---:|---:|---|---:|---:|---:|---:|",
    ]
    for r in hot.itertuples():
        q = f"{r.ens_tmax_p10:.1f}" if len(ens) else "off"
        md.append(
            f"| {r.forward_date_aest:%d %b} | {r.lead_days_actual} → {r.mapped_model_lead} | {r.state} | {r.site} | {MODELS[r.model]} | {r.tmax_c:.1f} | {r.p_bust_era5_3c:.0%} | {r.risk_tier} | {r.exante_q10_delta_c:+.1f} | {q} | {r.q10_dry_pm_delta_mw:+.0f} | {r.q10_storm_pm_delta_mw:+.0f} |"
        )
    md += [
        "",
        "LOW below 10%, WATCH from 10%, ELEVATED from 20%, HIGH from 35%. These are illustrative desk thresholds. "
        "P10 is a lower temperature quantile. Negative MW means less demand. Cloud reduces rooftop generation and can offset cooling.",
        "## Live Ensemble Context",
        "Member statistics describe forecast spread. They do not enter the trained models."
        if len(ens)
        else "Disabled for this run.",
    ]
    if len(ens):
        md.append(
            f"Complete members per site-day range from {ens.ens_n_members.min()} to {ens.ens_n_members.max()}. ECMWF ENS is paired with ECMWF and GEFS with GFS."
        )
    for day, group in hot.groupby("forward_date_aest"):
        md.append(f"## {day:%A %d %B}")
        for r in group.itertuples():
            md.append(
                f"**{r.state} · {r.site} · {MODELS[r.model]}** — {r.risk_tier} at {r.p_bust_era5_3c:.1%}. "
                f"The {r.tmax_c:.1f}°C forecast falls to {r.implied_tmax_q10_c:.1f}°C at P10. "
                f"Rain-linked bust risk is {r.p_precip_bust_3c:.1%}. {r.top_risk_drivers}. "
                f"The frontal stress changes afternoon demand by {r.storm_s3_pm_delta_mw:+.0f} MW and evening demand by {r.storm_s3_eve_delta_mw:+.0f} MW."
            )
    note = (
        "\n\n".join(md[:5])
        + "\n\n"
        + "\n".join(md[5 : 7 + len(hot)])
        + "\n\n"
        + "\n\n".join(md[7 + len(hot) :])
    )
    (root / "forward_briefing.md").write_text(note + "\n", encoding="utf8")
    body = (
        markdown.markdown(note, extensions=["tables"])
        .replace("<table>", '<div class="scroll"><table>')
        .replace("</table>", "</table></div>")
    )
    for tier in ("LOW", "WATCH", "ELEVATED", "HIGH"):
        body = body.replace(f"<td>{tier}</td>", f'<td><b class="{tier}">{tier}</b></td>')
    cards = []
    for state, block in hot.groupby("state"):
        r = block.loc[block.p_bust_era5_3c.idxmax()]
        cards.append(
            f'<article>{state} · {r.forward_date_aest:%d %b} <b class="{r.risk_tier}">{r.risk_tier}</b><strong>{r.p_bust_era5_3c:.1%} bust risk</strong><small>{r.site} · {MODELS[r.model]} · P10 {r.implied_tmax_q10_c:.1f}°C</small></article>'
        )
    series, tables = {}, []
    s = scenarios[scenarios.estimator.eq("M3")]
    front = s[s.scenario.str.startswith("S3")]
    for (site, model), block in joined.merge(front[keys + ["implied_tmax_q50_c"]], on=keys).groupby(
        ["site", "model"]
    ):
        key = f"{site} · {MODELS[model]}"
        series[key] = [
            dict(
                day=r.forward_date_aest.strftime("%d %b"),
                t=r.tmax_c,
                q=r.implied_tmax_q10_c,
                s=r.implied_tmax_q50_c,
                dry=r.q10_dry_pm_delta_mw,
                rain=r.q10_storm_pm_delta_mw,
                front=r.storm_s3_pm_delta_mw,
            )
            for r in block.itertuples()
        ]
        selected = s[s.site.eq(site) & s.model.eq(model)]
        table = selected.pivot(index="forward_date_aest", columns="scenario", values="implied_tmax_q50_c")
        table.columns = ["Baseline", "13h · 3 mm", "11h · 8 mm", "11h · frontal", "17h · late*"]
        table.index = table.index.strftime("%d %b")
        table.index.name = None
        tables.append(
            f'<div hidden class="scroll" data-area="{escape(key)}">'
            + table.to_html(float_format="%.1f", border=0)
            + "</div>"
        )
    options = "".join(
        f"<option>{escape(k)}</option>" for k in sorted(series, key=lambda k: (not k.startswith("Sydney"), k))
    )
    views = f"""<section>{''.join(cards)}</section><h2>Site and regional stress</h2>
    <label>Forecast <select id="area">{options}</select></label>
    <figure><figcaption>Site maximum temperature</figcaption><div class="plot" id="temp"></div></figure>
    <figure><figcaption>Regional mean demand change · 12–16 AEST</figcaption><div class="plot" id="load"></div></figure>
    <h3>Conditional M3 median Tmax · °C</h3>{''.join(tables)}
    <p>* The 17h stress extrapolates beyond peak rain hours. Baseline includes the current forecast rain and model correction. Frontal stress adds 0.5 to the cooling wind fraction.</p>"""
    body = body.replace("<h2>Daily screen", views + "<h2>Daily screen")
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Forward heat and rain risk</title><style>{CSS}</style><main><header>WEATHER RESEARCH / NEM · FIXED AEST</header>{body}</main>
    <script>{get_plotlyjs()}</script><script>const series={json.dumps(series, allow_nan=False)};{JS}</script></html>"""
    audit = Audit()
    audit.feed(html)
    audit.close()
    if audit.figures != 2 or len(set(audit.ids)) != len(audit.ids):
        raise ValueError("Offline briefing failed validation")
    (root / "forward_briefing.html").write_text(html, encoding="utf8")
