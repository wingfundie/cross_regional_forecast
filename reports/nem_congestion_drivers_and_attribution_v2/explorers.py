"""Custom SVG schematics and zero-dependency client-side interactive labs
for NEM Congestion Drivers & SRA Attribution v2:
  1. Diagram D1: Five-Region NEM Interconnector Topology & Four Shared Borders (inline SVG)
  2. Diagram D2: Four-Layer Cross-Regional Congestion Driver Architecture
  3. Diagram D3: Five-Step Data-Backed Explanation Protocol & Settlement Ledger Bridge
  4. Interactive Lab 1: Cross-Regional Driver & Border Matrix Explorer
  5. Interactive Lab 2: Five-Minute Event Replay Lab (20 dated episodes, 3 synchronized Plotly traces)
"""
from __future__ import annotations

import json
from pathlib import Path


def build_diagrams() -> dict[str, str]:
    # Custom crisp institutional SVG map of the 5-region NEM & 4 shared borders (plus PEC Southern Ring!)
    d1 = """<figure id="fig-d1-topology" class="inline-exhibit mechanism-panel">
<div class="diagram-caption"><span>Diagram D1: Five-region NEM transfer topology, four shared borders, and EnergyConnect ring closure</span></div>
<div style="overflow-x:auto;padding:8px 4px">
<svg viewBox="0 0 880 430" width="100%" style="max-width:860px;display:block;margin:0 auto;font-family:system-ui,-apple-system,Segoe UI,sans-serif" role="img" aria-label="NEM five-region interconnector map across four shared borders">
  <defs>
    <marker id="arrB" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1b4965"/>
    </marker>
    <marker id="arrO" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#c85a17"/>
    </marker>
    <marker id="arrG" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#2d6a4f"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="880" height="430" fill="#ffffff" rx="6"/>

  <!-- Four Shared Border Group Halos -->
  <rect x="442" y="16" width="234" height="124" rx="10" fill="#f4f8fb" stroke="#b9d1e4" stroke-dasharray="5,4"/>
  <text x="454" y="34" font-size="11" font-weight="700" fill="#1b4965" letter-spacing="0.4">1 · NORTHERN BORDER</text>

  <rect x="330" y="156" width="200" height="92" rx="10" fill="#f7f9fc" stroke="#b9d1e4" stroke-dasharray="5,4"/>
  <text x="342" y="174" font-size="11" font-weight="700" fill="#1b4965" letter-spacing="0.4">2 · CENTRAL SPINE</text>

  <rect x="52" y="154" width="262" height="156" rx="10" fill="#fdf8f3" stroke="#e6c3a5" stroke-dasharray="5,4"/>
  <text x="64" y="172" font-size="11" font-weight="700" fill="#9c4215" letter-spacing="0.4">3 · SOUTHERN RING (+ PEC)</text>

  <rect x="346" y="276" width="246" height="104" rx="10" fill="#f3f9f6" stroke="#b5d6c5" stroke-dasharray="5,4"/>
  <text x="358" y="294" font-size="10.5" font-weight="700" fill="#2d6a4f" letter-spacing="0.4">4 · BASS STRAIT</text>

  <!-- Regional Nodes -->
  <!-- QLD -->
  <rect x="694" y="34" width="150" height="72" rx="8" fill="#1b4965"/>
  <text x="769" y="61" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">QLD1</text>
  <text x="769" y="80" text-anchor="middle" font-size="10.5" fill="#d9eaf7">Coal + Solar Export Hub</text>
  <text x="769" y="95" text-anchor="middle" font-size="9.5" fill="#a8cde8">Summer evening peak sink</text>

  <!-- NSW -->
  <rect x="556" y="162" width="166" height="78" rx="8" fill="#0f2d40"/>
  <text x="639" y="189" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">NSW1</text>
  <text x="639" y="208" text-anchor="middle" font-size="10.5" fill="#d9eaf7">Primary Evening Load Sink</text>
  <text x="639" y="223" text-anchor="middle" font-size="9.5" fill="#a8cde8">Coal exits · BESS 50.4% setter</text>

  <!-- VIC -->
  <rect x="328" y="196" width="150" height="68" rx="8" fill="#1b4965"/>
  <text x="403" y="222" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">VIC1</text>
  <text x="403" y="241" text-anchor="middle" font-size="10.5" fill="#d9eaf7">Central Transit &amp; Brown Coal</text>
  <text x="403" y="255" text-anchor="middle" font-size="9.5" fill="#a8cde8">Wind/Solar + Snowy transit</text>

  <!-- SA -->
  <rect x="64" y="196" width="144" height="68" rx="8" fill="#9c4215"/>
  <text x="136" y="222" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">SA1</text>
  <text x="136" y="241" text-anchor="middle" font-size="10.5" fill="#fde7d4">High-VRE + Synchronous</text>
  <text x="136" y="255" text-anchor="middle" font-size="9.5" fill="#f7cfa8">Wind/Rooftop + Gas/BESS</text>

  <!-- TAS -->
  <rect x="384" y="314" width="174" height="56" rx="8" fill="#2d6a4f"/>
  <text x="471" y="338" text-anchor="middle" font-size="15" font-weight="700" fill="#ffffff">TAS1</text>
  <text x="471" y="355" text-anchor="middle" font-size="10" fill="#d8f3dc">Hydro Battery · Regulated 2026Q3</text>

  <!-- Interconnector Arrows -->
  <!-- QNI -->
  <line x1="694" y1="68" x2="632" y2="162" stroke="#1b4965" stroke-width="3.2" marker-start="url(#arrB)" marker-end="url(#arrB)"/>
  <text x="530" y="76" font-size="11" font-weight="700" fill="#1b4965">QNI (AC)</text>
  <text x="530" y="90" font-size="9.5" fill="#334e68">~1,078 MW S / ~600 MW N</text>

  <!-- Directlink -->
  <path d="M 734 106 Q 720 146 684 162" fill="none" stroke="#4c94df" stroke-width="2.2" stroke-dasharray="4,2" marker-start="url(#arrB)" marker-end="url(#arrB)"/>
  <text x="728" y="142" font-size="10" font-weight="700" fill="#2c6cb0">Directlink (HVDC 107 MW)</text>
  <text x="728" y="155" font-size="9" fill="#486581">Shared NSW-QLD SRA pool</text>

  <!-- VNI -->
  <line x1="478" y1="215" x2="556" y2="215" stroke="#1b4965" stroke-width="3.5" marker-start="url(#arrB)" marker-end="url(#arrB)"/>
  <text x="517" y="205" text-anchor="middle" font-size="11" font-weight="700" fill="#1b4965">VNI (AC)</text>
  <text x="517" y="236" text-anchor="middle" font-size="9" fill="#334e68">VIC-NSW spine</text>

  <!-- Heywood -->
  <line x1="208" y1="242" x2="328" y2="242" stroke="#c85a17" stroke-width="3.2" marker-start="url(#arrO)" marker-end="url(#arrO)"/>
  <text x="268" y="261" text-anchor="middle" font-size="10.5" font-weight="700" fill="#9c4215">Heywood (AC)</text>
  <text x="268" y="274" text-anchor="middle" font-size="9" fill="#6b3e26">~600 MW + ROCOF/UFLS</text>

  <!-- Murraylink -->
  <line x1="208" y1="212" x2="328" y2="212" stroke="#d9822b" stroke-width="2.2" stroke-dasharray="4,2" marker-start="url(#arrO)" marker-end="url(#arrO)"/>
  <text x="268" y="203" text-anchor="middle" font-size="9.5" font-weight="700" fill="#b35c1e">Murraylink (220 MW)</text>

  <!-- PEC (EnergyConnect) Loop Closure -->
  <path d="M 136 196 C 142 74, 480 96, 572 162" fill="none" stroke="#c85a17" stroke-width="2.4" stroke-dasharray="7,4" marker-start="url(#arrO)" marker-end="url(#arrO)"/>
  <rect x="196" y="96" width="222" height="36" rx="5" fill="#fff7ed" stroke="#d9822b"/>
  <text x="307" y="111" text-anchor="middle" font-size="10" font-weight="700" fill="#9c4215">EnergyConnect (PEC) Loop Closure</text>
  <text x="307" y="124" text-anchor="middle" font-size="9" fill="#6b3e26">SA-NSW 350 MW stage -&gt; 800 MW (ERC0386)</text>

  <!-- Basslink -->
  <line x1="452" y1="264" x2="452" y2="314" stroke="#2d6a4f" stroke-width="3" marker-start="url(#arrG)" marker-end="url(#arrG)"/>
  <text x="466" y="293" font-size="10.5" font-weight="700" fill="#2d6a4f">Basslink (HVDC)</text>
  <text x="466" y="305" font-size="9" fill="#3b5e4c">594 MW N / 478 MW S</text>

  <!-- Clean Legend Bar below all boxes -->
  <line x1="60" y1="406" x2="90" y2="406" stroke="#1b4965" stroke-width="3"/>
  <text x="96" y="410" font-size="10" fill="#334e68">Regulated AC backbone</text>
  <line x1="234" y1="406" x2="264" y2="406" stroke="#4c94df" stroke-width="2.2" stroke-dasharray="4,2"/>
  <text x="270" y="410" font-size="10" fill="#334e68">Parallel HVDC (pooled SRA)</text>
  <line x1="426" y1="406" x2="456" y2="406" stroke="#c85a17" stroke-width="2.4" stroke-dasharray="7,4"/>
  <text x="462" y="410" font-size="10" fill="#334e68">Commissioning ring closure (ERC0386)</text>
</svg>
</div>
<p class="figure-note">Schematic of the five-region NEM settlement topology grouped into four shared borders. Parallel AC and HVDC links on the Northern Border (QNI and Directlink) and Southern Ring (Heywood and Murraylink) clear into shared directional SRA pools; EnergyConnect closes the SA-VIC-NSW electrical ring.</p>
</figure>"""

    d2 = """<div id="driverHierarchy" class="mechanism-panel"><div class="diagram-caption"><span>Diagram D2: Four-layer cross-regional congestion driver architecture</span></div><div class="mechanism-flow">
<div class="mechanism-column"><h3>Layer 1 · Own-border thermal</h3><span>Destination residual demand</span><span>Evening solar-dropoff ramp</span><span>Coal availability deficit (MW)</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column"><h3>Layer 2 · Local VRE &amp; solar</h3><span>Origin wind surplus</span><span>Midday grid solar &amp; loss flip</span><span>NW VIC inland solar cluster</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column"><h3>Layer 3 · Cross-regional</h3><span>Third-region VRE spillover</span><span>Competing-border substitution</span><span>Multi-region load coincidence</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column contract-column"><h3>Layer 4 · Grid &amp; storage</h3><span>NOS outage &amp; N-1-1 pairs</span><span>Equation switch vs LHS/RHS</span><span>BESS 5m impulse &amp; NRM clamp</span></div></div>
<p class="figure-note">Single-driver bivariate contrasts fail on coupled NEM corridors because transfer binding is jointly determined by destination scarcity, origin surpluses, third-region rerouting, and discrete network outage switches.</p></div>"""

    d3 = """<div id="explanationProtocol" class="mechanism-panel"><div class="diagram-caption"><span>Diagram D3: Mandatory five-step data-backed explanation protocol applied to every border</span></div><div class="mechanism-flow">
<div class="mechanism-column"><h3>1 · Physical trigger</h3><span>Flow surge vs limit drop</span><span>Exact setter &amp; family</span><span>LHS unit vs RHS vs switch</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column"><h3>2 · Cross-regional chain</h3><span>Origin + sink + 3rd region</span><span>Parallel AC/HVDC split</span><span>Competing-border relief</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column"><h3>3 · Calipered evidence</h3><span>Block-matched contrast</span><span>7-day bootstrap 95% CI</span><span>Discovery vs Replication</span></div><div class="flow-arrow">→</div>
<div class="mechanism-column contract-column"><h3>4 · Cash &amp; 5 · Replay</h3><span>Settled pool AUD ledger</span><span>Positive vs NRM negative</span><span>Dated 5-min episode trace</span></div></div>
<p class="figure-note">Every border deep dive in Part III follows this five-step chain so no claim about congestion causes is left unverified against physical binding telemetry and settled SRA cash.</p></div>"""

    return {"nemTopology": d1, "driverHierarchy": d2, "explanationProtocol": d3}


def build_interactive_labs_html() -> dict[str, str]:
    lab1 = """<section id="driverExplorer" class="lab-card" aria-label="Cross-Regional Driver and Border Matrix Explorer">
  <div class="section-kicker">Interactive Lab 1 · Cross-Regional Driver Matrix</div>
  <h3>Explore all 10 cross-regional drivers across 12 interconnector directions</h3>
  <p class="small-note">Filter by shared border, driver layer, verification gate, and outcome metric. Bars display calipered block-matched High-minus-Low contrasts with 7-day block bootstrap 95% confidence intervals across September 2024 to June 2026.</p>
  <div class="lab-controls">
    <label>Border
      <select id="de-border">
        <option value="ALL">All Four Borders (12 routes)</option>
        <option value="Northern Border">Northern Border (QNI + Directlink)</option>
        <option value="Central Spine">Central Spine (VNI)</option>
        <option value="Southern Ring">Southern Ring (Heywood + Murraylink)</option>
        <option value="Bass Strait">Bass Strait (Basslink)</option>
      </select>
    </label>
    <label>Driver Layer
      <select id="de-layer">
        <option value="ALL">All 4 Driver Layers</option>
        <option value="Layer 1">Layer 1 · Own-Border Demand &amp; Thermal</option>
        <option value="Layer 2">Layer 2 · Own-Border VRE &amp; Local Solar</option>
        <option value="Layer 3">Layer 3 · Cross-Regional &amp; Parallel Spillovers</option>
        <option value="Layer 4">Layer 4 · Network Topology, Storage &amp; Gas</option>
      </select>
    </label>
    <label>Outcome Metric
      <select id="de-metric">
        <option value="bind_pp">Binding Share Δ (percentage points)</option>
        <option value="flow_mw">Transfer Flow Δ (MW)</option>
        <option value="spread_aud">Regional Spread Δ (A$/MWh)</option>
        <option value="cash_aud_hr">Settled Pool Cash Δ (A$/hour)</option>
      </select>
    </label>
    <label>Gate Filter
      <select id="de-gate">
        <option value="ALL">All 120 route-driver cells</option>
        <option value="REPLICATED">Replicated out-of-sample only</option>
      </select>
    </label>
  </div>
  <div class="lab-kpi-strip" id="de-kpis"></div>
  <div id="de-plot" class="plot" style="min-height:460px"></div>
  <div class="table-wrap" style="margin-top:12px;max-height:360px;overflow:auto">
    <table id="de-table">
      <thead>
        <tr>
          <th>Route</th><th>Driver</th><th>Layer</th><th>Status</th>
          <th style="text-align:right">Matched hrs</th><th style="text-align:right">Max |SMD|</th>
          <th style="text-align:right">Bind Δ (pp)</th><th style="text-align:right">Flow Δ (MW)</th>
          <th style="text-align:right">Spread Δ ($/MWh)</th><th style="text-align:right">Cash Δ ($/hr)</th>
        </tr>
      </thead>
      <tbody></tbody>
    </table>
  </div>
</section>"""

    lab2 = """<section id="replayLab" class="lab-card" aria-label="Five-Minute Event Replay Lab">
  <div class="section-kicker">Interactive Lab 2 · Five-Minute Event Replay Lab</div>
  <h3>Inspect 20 real dated five-minute congestion episodes across all four shared borders</h3>
  <p class="small-note">Every trace shows actual five-minute NEMDE dispatch flow, reported limit, regional spot prices, settled SRA pool cash, destination generation mix, five-minute BESS net discharge, and competing-border transfers around the episode peak. The shaded band marks the 30-minute pre-onset window.</p>
  <div class="lab-controls">
    <label>Border
      <select id="rl-border">
        <option value="ALL">All Borders (20 episodes)</option>
        <option value="Northern Border">Northern Border (QNI + Directlink)</option>
        <option value="Central Spine">Central Spine (VNI)</option>
        <option value="Southern Ring">Southern Ring (Heywood + Murraylink)</option>
        <option value="Bass Strait">Bass Strait (Basslink)</option>
      </select>
    </label>
    <label style="flex:2;min-width:280px">Dated Episode (NEM UTC+10)
      <select id="rl-episode"></select>
    </label>
    <label>Overlay Trace
      <select id="rl-overlay">
        <option value="both">Parallel Sibling + Third-Region Flow</option>
        <option value="sibling">Parallel Sibling Flow Only</option>
        <option value="third">Third-Region Flow Only</option>
        <option value="none">Primary Link Only</option>
      </select>
    </label>
  </div>
  <div class="lab-kpi-strip" id="rl-kpis"></div>
  <div id="rl-plot-flow" class="plot" style="min-height:290px"></div>
  <div id="rl-plot-price" class="plot" style="min-height:270px;margin-top:8px"></div>
  <div id="rl-plot-gen" class="plot" style="min-height:290px;margin-top:8px"></div>
  <div class="table-wrap" style="margin-top:10px">
    <table id="rl-eq-table">
      <thead><tr><th>Active Binding Constraint ID</th><th>Limit Type</th><th>Description</th><th style="text-align:right">Binding 5m</th><th style="text-align:right">Peak |MV| ($/MW)</th></tr></thead>
      <tbody></tbody>
    </table>
  </div>
</section>"""
    return {"driverExplorer": lab1, "replayLab": lab2}


LAB_EXTRA_CSS = """
.lab-card{border:1px solid #d5e0ea;border-radius:10px;padding:18px 20px;margin:20px 0;background:#fbfdff;box-shadow:0 1px 3px rgba(15,45,64,.05)}
.lab-card h3{margin:4px 0 6px;color:#0f2d40}
.lab-controls{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0 14px;align-items:flex-end}
.lab-controls label{display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:600;color:#334e68;min-width:170px;flex:1}
.lab-controls select{padding:7px 10px;border:1px solid #b9cad9;border-radius:6px;background:#ffffff;color:#0f2d40;font-size:13px}
.lab-kpi-strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin:0 0 14px}
.lab-kpi{background:#ffffff;border:1px solid #dce6ef;border-radius:7px;padding:9px 11px}
.lab-kpi .k-lbl{font-size:11px;text-transform:uppercase;letter-spacing:.4px;color:#526f89}
.lab-kpi .k-val{font-size:16px;font-weight:700;color:#0f2d40;margin-top:2px;font-variant-numeric:tabular-nums}
.badge-rep{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600;background:#e6f4ea;color:#1e6b3a;white-space:nowrap}
.badge-dir{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600;background:#e8f1fa;color:#1b4965;white-space:nowrap}
.badge-mix{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600;background:#f3f4f6;color:#52606d;white-space:nowrap}
@media (max-width:640px){.lab-card{padding:12px}.lab-controls label{min-width:100%}}
"""


def build_labs_js(matrix_records: list[dict], replay_episodes: list[dict]) -> str:
    dm_json = json.dumps(matrix_records, separators=(",", ":")).replace("</", "<\\/")
    rl_json = json.dumps(replay_episodes, separators=(",", ":")).replace("</", "<\\/")
    return f"""
const LAB_DRIVER_MATRIX = {dm_json};
const LAB_REPLAY_EPISODES = {rl_json};

window.initCustomLabs = function() {{
  // ---------------- LAB 1: CROSS-REGIONAL DRIVER EXPLORER ----------------
  const deBorder = document.getElementById('de-border');
  const deLayer = document.getElementById('de-layer');
  const deMetric = document.getElementById('de-metric');
  const deGate = document.getElementById('de-gate');
  const deKpis = document.getElementById('de-kpis');
  const dePlot = document.getElementById('de-plot');
  const deTbody = document.querySelector('#de-table tbody');

  function renderDriverExplorer() {{
    if (!dePlot) return;
    const bVal = deBorder.value;
    const lVal = deLayer.value;
    const mVal = deMetric.value;
    const gVal = deGate.value;

    const ciMap = {{
      bind_pp: ['bind_ci_lo', 'bind_ci_hi', 'Binding Share Δ (pp)'],
      flow_mw: ['flow_ci_lo', 'flow_ci_hi', 'Transfer Flow Δ (MW)'],
      spread_aud: ['spread_ci_lo', 'spread_ci_hi', 'Regional Spread Δ (A$/MWh)'],
      cash_aud_hr: ['cash_ci_lo', 'cash_ci_hi', 'Settled Pool Cash Δ (A$/hr)']
    }};
    const [loKey, hiKey, xTitle] = ciMap[mVal];

    let rows = LAB_DRIVER_MATRIX.filter(r => {{
      if (bVal !== 'ALL' && r.border !== bVal) return false;
      if (lVal !== 'ALL' && !String(r.layer).startsWith(lVal)) return false;
      if (gVal === 'REPLICATED' && !r.replicated_any) return false;
      return r[mVal] !== null && r[mVal] !== undefined && Number.isFinite(Number(r[mVal]));
    }});

    rows.sort((a, b) => Math.abs(Number(b[mVal])) - Math.abs(Number(a[mVal])));
    const topRows = rows.slice(0, 22).reverse();

    const nRep = rows.filter(r => r.replicated_any).length;
    const nBal = rows.filter(r => r.balance_ok).length;
    const medMatch = rows.length ? rows.map(r => r.match_rate_pct).sort((a,b)=>a-b)[Math.floor(rows.length/2)] : 0;
    const topEff = rows.length ? rows[0] : null;
    deKpis.innerHTML = [
      ['Matching cells', rows.length + ' cells'],
      ['Out-of-sample replicated', nRep + ' / ' + rows.length],
      ['Balance gate (|SMD|≤0.15)', nBal + ' / ' + rows.length],
      ['Median match rate', Number(medMatch).toFixed(1) + '%'],
      ['Largest effect', topEff ? (topEff.route + ': ' + (topEff[mVal] > 0 ? '+' : '') + Number(topEff[mVal]).toLocaleString('en-AU')) : 'None']
    ].map(([k, v]) => '<div class="lab-kpi"><div class="k-lbl">' + k + '</div><div class="k-val">' + v + '</div></div>').join('');

    const labels = topRows.map(r => r.route + ' · ' + r.driver_label);
    const vals = topRows.map(r => Number(r[mVal]));
    const errPlus = topRows.map(r => Number.isFinite(Number(r[hiKey])) ? Math.max(0, Number(r[hiKey]) - Number(r[mVal])) : 0);
    const errMinus = topRows.map(r => Number.isFinite(Number(r[loKey])) ? Math.max(0, Number(r[mVal]) - Number(r[loKey])) : 0);
    const colors = topRows.map(r => r.replicated_any ? (Number(r[mVal]) >= 0 ? '#1b4965' : '#c85a17') : '#9aa5b1');

    Plotly.react(dePlot, [{{
      type: 'bar',
      orientation: 'h',
      y: labels,
      x: vals,
      marker: {{ color: colors }},
      error_x: {{ type: 'data', symmetric: false, array: errPlus, arrayminus: errMinus, color: '#334e68', thickness: 1.3, width: 3 }},
      hovertemplate: '<b>%{{y}}</b><br>' + xTitle + ': %{{x:.2f}}<extra></extra>'
    }}], {{
      paper_bgcolor: '#ffffff',
      plot_bgcolor: '#ffffff',
      margin: {{ l: 250, r: 24, t: 20, b: 46 }},
      height: Math.max(360, topRows.length * 24 + 90),
      xaxis: {{ title: xTitle, zeroline: true, zerolinecolor: '#102a43', gridcolor: '#e6edf3' }},
      yaxis: {{ automargin: true, tickfont: {{ size: 11 }} }},
      font: {{ family: 'system-ui,-apple-system,Segoe UI,sans-serif', color: '#102a43' }}
    }}, {{ responsive: true, displayModeBar: false }});

    deTbody.innerHTML = rows.slice(0, 60).map(r => {{
      const cls = r.replicated_any ? 'badge-rep' : (String(r.status).startsWith('Direction') ? 'badge-dir' : 'badge-mix');
      const fmt = (v, d) => (v === null || v === undefined || !Number.isFinite(Number(v))) ? '—' : ((Number(v) > 0 ? '+' : '') + Number(v).toFixed(d));
      return '<tr>'
        + '<td><strong>' + r.route + '</strong></td>'
        + '<td>' + r.driver_label + '</td>'
        + '<td>' + String(r.layer).split('·')[0].trim() + '</td>'
        + '<td><span class="' + cls + '">' + r.status + '</span></td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + Number(r.n_matched).toLocaleString('en-AU') + ' (' + Number(r.match_rate_pct).toFixed(0) + '%)</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + Number(r.max_smd).toFixed(3) + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + fmt(r.bind_pp, 1) + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + fmt(r.flow_mw, 0) + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + fmt(r.spread_aud, 1) + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + (Number.isFinite(Number(r.cash_aud_hr)) ? ((Number(r.cash_aud_hr)>0?'+':'') + '$' + Math.round(Number(r.cash_aud_hr)).toLocaleString('en-AU')) : '—') + '</td>'
        + '</tr>';
    }}).join('');
  }}

  if (deBorder) {{
    [deBorder, deLayer, deMetric, deGate].forEach(el => el.addEventListener('change', renderDriverExplorer));
    renderDriverExplorer();
  }}

  // ---------------- LAB 2: FIVE-MINUTE EVENT REPLAY LAB ----------------
  const rlBorder = document.getElementById('rl-border');
  const rlEp = document.getElementById('rl-episode');
  const rlOverlay = document.getElementById('rl-overlay');
  const rlKpis = document.getElementById('rl-kpis');
  const rlEqBody = document.querySelector('#rl-eq-table tbody');

  function populateEpisodes() {{
    if (!rlEp) return;
    const bVal = rlBorder.value;
    const list = LAB_REPLAY_EPISODES.filter(e => bVal === 'ALL' || e.border === bVal);
    rlEp.innerHTML = list.map(e => '<option value="' + e.id + '">' + e.label + '</option>').join('');
    // Default to Highest Cash Spike when present so first view showcases a clear positive scarcity bind
    const pref = list.find(e => e.archetype === 'Highest Cash Spike');
    if (pref) rlEp.value = pref.id;
    renderReplay();
  }}

  function renderReplay() {{
    const ep = LAB_REPLAY_EPISODES.find(e => e.id === rlEp.value) || LAB_REPLAY_EPISODES[0];
    if (!ep) return;
    const ov = rlOverlay.value;
    const famLabel = (ep.constraint_family === 'Excluded / Unknown' && String(ep.archetype).includes('NRM'))
      ? 'NRM / Counter-Price Clamp'
      : ep.constraint_family;

    rlKpis.innerHTML = [
      ['Peak NEM Timestamp', ep.peak_time],
      ['Corridor & Direction', ep.asset + ' (' + ep.direction + ')'],
      ['Dominant Setter', ep.dominant_setter || 'Unconstrained'],
      ['Constraint Family', famLabel],
      ['Peak Spread', 'A$' + Number(ep.peak_spread_aud).toLocaleString('en-AU') + '/MWh'],
      ['6h Pool Cash (+ / -)', 'A$' + Math.round(ep.window_pos_cash_aud/1e3).toLocaleString('en-AU') + 'k / A$' + Math.round(ep.window_neg_cash_aud/1e3).toLocaleString('en-AU') + 'k']
    ].map(([k, v]) => '<div class="lab-kpi"><div class="k-lbl">' + k + '</div><div class="k-val" style="font-size:14px">' + v + '</div></div>').join('');

    const shapes = [{{
      type: 'rect', xref: 'x', yref: 'paper', x0: ep.onset_band[0], x1: ep.onset_band[1], y0: 0, y1: 1,
      fillcolor: 'rgba(200,90,23,0.12)', line: {{ width: 0 }}
    }}, {{
      type: 'line', xref: 'x', yref: 'paper', x0: ep.peak_time, x1: ep.peak_time, y0: 0, y1: 1,
      line: {{ color: '#c85a17', width: 1.5, dash: 'dot' }}
    }}];
    const baseLayout = (title, ytitle, h) => ({{
      title: {{ text: title, font: {{ size: 13, color: '#0f2d40' }}, x: 0.01, y: 0.97, yanchor: 'top' }},
      paper_bgcolor: '#ffffff', plot_bgcolor: '#ffffff', height: h,
      margin: {{ l: 62, r: 58, t: 60, b: 32 }},
      xaxis: {{ gridcolor: '#eef3f7', tickfont: {{ size: 10 }} }},
      yaxis: {{ title: ytitle, gridcolor: '#eef3f7', zerolinecolor: '#cbd5e1' }},
      legend: {{ orientation: 'h', y: 1.15, x: 0, font: {{ size: 11 }} }},
      shapes: shapes,
      font: {{ family: 'system-ui,-apple-system,Segoe UI,sans-serif', color: '#102a43' }}
    }});

    // Panel 1: Flow, Limit & Cross-Border Overlays
    const flowTraces = [
      {{ x: ep.timestamps, y: ep.limit, name: ep.asset + ' Limit (MW)', mode: 'lines', line: {{ color: '#c85a17', width: 2, dash: 'dash' }} }},
      {{ x: ep.timestamps, y: ep.flow, name: ep.asset + ' Flow (MW)', mode: 'lines', line: {{ color: '#1b4965', width: 2.5 }} }},
      {{ x: ep.timestamps, y: ep.flow.map((v, i) => ep.binding[i] === 1 ? v : null), name: 'Verified Binding', mode: 'markers', marker: {{ color: '#d64545', size: 6 }} }}
    ];
    if ((ov === 'both' || ov === 'sibling') && ep.sibling && ep.sibling_flow.some(v => v !== null)) {{
      flowTraces.push({{ x: ep.timestamps, y: ep.sibling_flow, name: ep.sibling + ' Parallel Flow', mode: 'lines', line: {{ color: '#4c94df', width: 1.8 }} }});
    }}
    if ((ov === 'both' || ov === 'third') && ep.third_flow.some(v => v !== null)) {{
      flowTraces.push({{ x: ep.timestamps, y: ep.third_flow, name: '3rd-Region ' + ep.third_asset, mode: 'lines', line: {{ color: '#2d6a4f', width: 1.8, dash: 'dot' }} }});
    }}
    Plotly.react('rl-plot-flow', flowTraces, baseLayout('Panel A · Physical Transfer, Reported Limit & Cross-Border Flow (MW)', 'MW', 290), {{ responsive: true, displayModeBar: false }});

    // Panel 2: Regional Prices & 5-Min Pool Cash
    const priceLayout = baseLayout('Panel B · Origin vs Destination Spot Prices ($/MWh) & 5-Min Pool Cash (A$)', 'A$/MWh', 270);
    priceLayout.yaxis2 = {{ title: '5-Min Cash (A$)', overlaying: 'y', side: 'right', showgrid: false }};
    Plotly.react('rl-plot-price', [
      {{ x: ep.timestamps, y: ep.pos_cash, name: 'Positive Cash (A$/5m)', type: 'bar', yaxis: 'y2', marker: {{ color: 'rgba(27,73,101,0.22)' }} }},
      {{ x: ep.timestamps, y: ep.neg_cash, name: 'Negative Cash (A$/5m)', type: 'bar', yaxis: 'y2', marker: {{ color: 'rgba(214,69,69,0.35)' }} }},
      {{ x: ep.timestamps, y: ep.dest_price, name: ep.dest + ' Price ($/MWh)', mode: 'lines', line: {{ color: '#c85a17', width: 2.2 }} }},
      {{ x: ep.timestamps, y: ep.orig_price, name: ep.origin + ' Price ($/MWh)', mode: 'lines', line: {{ color: '#4c94df', width: 2 }} }}
    ], priceLayout, {{ responsive: true, displayModeBar: false }});

    // Panel 3: Destination Residual Demand, Origin VRE, Thermal & 5-Min BESS Net Discharge
    const genLayout = baseLayout('Panel C · Regional Demand, Origin Wind/Solar & 5-Minute BESS Impulse (MW)', 'MW (Demand/Gen)', 290);
    genLayout.yaxis2 = {{ title: 'BESS Net (MW)', overlaying: 'y', side: 'right', showgrid: false, zeroline: true, zerolinecolor: '#94a3b8' }};
    Plotly.react('rl-plot-gen', [
      {{ x: ep.timestamps, y: ep.dest_residual, name: ep.dest + ' Residual Demand', mode: 'lines', line: {{ color: '#0f2d40', width: 2.2 }} }},
      {{ x: ep.timestamps, y: ep.orig_wind, name: ep.origin + ' Wind', mode: 'lines', line: {{ color: '#2d6a4f', width: 1.8 }} }},
      {{ x: ep.timestamps, y: ep.orig_solar, name: ep.origin + ' Solar', mode: 'lines', line: {{ color: '#d9822b', width: 1.8 }} }},
      {{ x: ep.timestamps, y: ep.dest_coal, name: ep.dest + ' Coal (hr)', mode: 'lines', line: {{ color: '#64748b', width: 1.5, dash: 'dash' }} }},
      {{ x: ep.timestamps, y: ep.dest_bess_net, name: ep.dest + ' BESS Net (5m, right)', mode: 'lines', yaxis: 'y2', line: {{ color: '#7c3aed', width: 2 }} }}
    ], genLayout, {{ responsive: true, displayModeBar: false }});

    if (ep.top_equations && ep.top_equations.length) {{
      rlEqBody.innerHTML = ep.top_equations.map(q =>
        '<tr><td><code>' + q.id + '</code></td><td>' + q.limit_type + '</td><td>' + q.description + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">' + q.intervals + '</td>'
        + '<td style="text-align:right;font-variant-numeric:tabular-nums">A$' + Number(q.max_mv).toLocaleString('en-AU') + '</td></tr>'
      ).join('');
    }} else {{
      rlEqBody.innerHTML = '<tr><td colspan="5" style="color:#64748b">Primary binding driven by operational / MNSP named setter <code>' + (ep.dominant_setter || 'N/A') + '</code> (' + ep.constraint_family + ').</td></tr>';
    }}
  }}

  if (rlBorder) {{
    rlBorder.addEventListener('change', populateEpisodes);
    rlEp.addEventListener('change', renderReplay);
    rlOverlay.addEventListener('change', renderReplay);
    populateEpisodes();
  }}
}};
"""
