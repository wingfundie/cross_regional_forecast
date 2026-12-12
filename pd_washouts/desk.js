(() => {
  const payload = JSON.parse(document.getElementById("evidence").textContent);
  const views = payload.views;
  const records = payload.rows;
  const byId = id => document.getElementById(id);
  const tip = byId("tooltip");
  const numFmt = new Intl.NumberFormat("en-AU", { maximumFractionDigits: 2 });
  const pageSize = 40;
  const empty = "Unavailable";
  const params = new URLSearchParams(location.search);
  const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const sgn = (n, d = 1) => (n > 0 ? "+" : "") + Number(n).toLocaleString("en-AU", { minimumFractionDigits: d, maximumFractionDigits: d });
  const symlog = (v, C = 100) => Math.sign(v) * Math.log10(1 + Math.abs(v) / C);

  function showTip(evt, title, html) {
    if (!tip) return;
    tip.innerHTML = `<strong>${esc(title)}</strong>${html}`;
    tip.style.display = "block";
    const x = Math.min(window.innerWidth - tip.offsetWidth - 14, evt.clientX + 14);
    const y = Math.min(window.innerHeight - tip.offsetHeight - 14, evt.clientY + 14);
    tip.style.left = Math.max(8, x) + "px";
    tip.style.top = Math.max(8, y) + "px";
  }
  function hideTip() { if (tip) tip.style.display = "none"; }

  function tradingDay(target) {
    if (typeof target !== "string" || !/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(target)) return null;
    if (target.slice(11) > "04:00:00") return target.slice(0, 10);
    const end = Date.parse(target.slice(0, 10) + "T00:00:00Z");
    return Number.isFinite(end) ? new Date(end - 86400000).toISOString().slice(0, 10) : null;
  }

  // Lazy expansion flags (avoids allocating 43,550 stack objects on initial load)
  let stacksExpanded = false;
  let vintagesExpanded = false;
  function ensureExpanded(view) {
    if (view === "vintages" && !vintagesExpanded && records.vintages) {
      records.vintages = records.vintages.flatMap(row => {
        const { targets, prices, actuals, asof_actuals, leads_minutes, ...header } = row;
        if (!Array.isArray(targets)) return [row];
        return targets.map((target, i) => ({
          ...header, day: tradingDay(target) || header.day, target,
          price: prices?.[i] ?? null, actual: actuals?.[i] ?? null,
          asof_actual: asof_actuals?.[i] ?? null, lead_minutes: leads_minutes?.[i] ?? null
        }));
      });
      vintagesExpanded = true;
    }
    if (view === "stacks" && !stacksExpanded && records.stacks) {
      records.stacks = records.stacks.flatMap(row => {
        const { prices, volumes, ...header } = row;
        const p = Array.isArray(prices) ? prices : [];
        const v = Array.isArray(volumes) ? volumes : [];
        const n = Math.max(p.length, v.length);
        return Array.from({ length: Math.max(n, 1) }, (_, i) => ({
          ...header, band: n ? i + 1 : null, price: p[i] ?? null, volume: v[i] ?? null
        }));
      });
      stacksExpanded = true;
    }
  }

  function display(value) {
    if (value === null || value === undefined || value === "") return empty;
    if (typeof value === "number") return numFmt.format(value);
    if (Array.isArray(value)) return value.length ? value.map(x => typeof x === "object" ? JSON.stringify(x) : x).join(", ") : empty;
    if (typeof value === "object") return Object.entries(value).filter(([, v]) => v != null).map(([k, v]) => `${k}=${v}`).join(", ") || empty;
    return String(value);
  }
  function fieldValue(v) { return v === null || v === undefined || v === "" ? "" : String(v); }
  function el(tag, text, attrs = {}) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    return node;
  }

  // === MODE SWITCHING ===
  const hasInspectorData = Boolean(records.blocks?.length && records.blocks.some(b => b.event_id || (b.first_pd || 0) > 300));
  const reqView = params.get("view");
  let mode = (!hasInspectorData || (reqView && reqView !== "inspector" && reqView !== "trajectory" && Object.hasOwn(views, reqView)))
    ? "tables" : "inspector";

  function setMode(next) {
    mode = next;
    byId("inspector-pane").hidden = mode !== "inspector";
    byId("tables-pane").hidden = mode !== "tables";
    document.querySelectorAll("#exp-mode button").forEach(b => {
      const on = b.dataset.mode === mode;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    });
    if (mode === "inspector") renderInspector();
    else renderTables();
  }
  if (!hasInspectorData) {
    const mb = byId("mode-bar");
    if (mb) mb.querySelector("#exp-mode").hidden = true;
  }
  document.querySelectorAll("#exp-mode button").forEach(b => b.addEventListener("click", () => setMode(b.dataset.mode)));

  // === DELIVERY INSPECTOR WORKBENCH ===
  const markedBlocks = (records.blocks || [])
    .filter(b => b.event_id || (b.first_pd || 0) > 300)
    .sort((a, b) => (b.cap_impact || 0) - (a.cap_impact || 0) || String(a.target).localeCompare(String(b.target)));

  let inspRegion = params.get("region") || "ALL";
  let inspKey = params.get("region") && params.get("target") ? `${params.get("region")}|${params.get("target")}` : (markedBlocks[0] ? `${markedBlocks[0].region}|${markedBlocks[0].target}` : "");
  let inspScale = "symlog";

  function renderTrajSvg(block, trajRows, scaleMode) {
    const obs = [];
    for (const r of trajRows) {
      if (r.usable === false || !Number.isFinite(r.price)) continue;
      const stamp = r.product === "DISPATCH" ? r.delivery : r.issue;
      const t = typeof stamp === "string" ? Date.parse(stamp.replace(" ", "T") + "Z") : NaN;
      if (Number.isFinite(t)) obs.push({ t, stamp: stamp.slice(5, 16), p: r.price, prod: r.product });
    }
    if (!obs.length) return `<p class="muted">No price trajectory points available for this delivery.</p>`;
    obs.sort((a, b) => a.t - b.t);
    const t0 = obs[0].t, span = Math.max(60000, obs[obs.length - 1].t - t0);
    const hi = Math.max(500, ...obs.map(o => o.p));
    const W = 940, H = 290, L = 66, R = 20, T = 24, B = 248;
    const x = t => L + ((t - t0) / span) * (W - L - R);
    const y = p => scaleMode === "symlog"
      ? B - (symlog(Math.max(0, p), 100) / symlog(hi * 1.05, 100)) * (B - T)
      : B - (Math.max(0, p) / (hi * 1.05)) * (B - T);
    const ticks = scaleMode === "symlog"
      ? [0, 100, 300, 1000, 5000, 23200].filter(v => v <= hi * 1.08)
      : [0, Math.round(hi / 2), Math.round(hi)];

    let svg = `<svg class="viz" viewBox="0 0 ${W} ${H}">`;
    for (const tk of ticks) {
      const yy = y(tk), is300 = tk === 300;
      svg += `<line x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}" stroke="${is300 ? '#dc2626' : '#e4eae5'}" stroke-width="${is300 ? 1.5 : 1}" ${is300 ? 'stroke-dasharray="5 4"' : ''}/>`;
      svg += `<text x="${L - 7}" y="${yy + 3.5}" text-anchor="end" font-size="10" fill="${is300 ? '#dc2626' : '#526661'}">$${numFmt.format(tk)}</text>`;
    }
    if (block.durable_washout_issue) {
      const tw = Date.parse(block.durable_washout_issue.replace(" ", "T") + "Z");
      if (tw >= t0 && tw <= t0 + span) {
        const xx = x(tw);
        svg += `<line x1="${xx}" x2="${xx}" y1="${T}" y2="${B}" stroke="#6d28d9" stroke-width="1.5" stroke-dasharray="4 3"/>`;
        svg += `<text x="${Math.min(W - 110, xx + 5)}" y="${T + 12}" font-size="9.5" font-weight="700" fill="#6d28d9">Durable washout ${block.durable_washout_issue.slice(11, 16)}</text>`;
      }
    }
    const pd = obs.filter(o => o.prod === "PD");
    if (pd.length >= 2 && scaleMode === "symlog") {
      svg += `<polyline fill="none" stroke="#176c54" stroke-width="2" points="${pd.map(o => `${x(o.t).toFixed(1)},${y(o.p).toFixed(1)}`).join(" ")}"/>`;
    }
    const colMap = { PD: "#176c54", P5: "#6d28d9", DISPATCH: "#b42318" };
    for (const o of obs) {
      const r = o.prod === "DISPATCH" ? 4.2 : (o.prod === "PD" ? 3.2 : 2.3);
      svg += `<circle cx="${x(o.t)}" cy="${y(o.p)}" r="${r}" fill="${colMap[o.prod] || '#555'}" class="it-pt" data-t="${o.prod} · ${o.stamp}" data-b="Price: <strong>$${numFmt.format(o.p)}/MWh</strong>"/>`;
    }
    svg += `<text x="${L}" y="${B + 18}" font-size="10">${esc(obs[0].stamp)}</text>`;
    svg += `<text x="${W - R}" y="${B + 18}" text-anchor="end" font-size="10">${esc(obs[obs.length - 1].stamp)}</text>`;
    svg += `</svg>`;
    return svg;
  }

  function renderInspector() {
    const host = byId("inspector-pane");
    if (!hasInspectorData) {
      host.innerHTML = `<p class="muted">No marked deliveries in this run.</p>`;
      return;
    }
    const filteredBlocks = inspRegion === "ALL" ? markedBlocks : markedBlocks.filter(b => b.region === inspRegion);
    let block = filteredBlocks.find(b => `${b.region}|${b.target}` === inspKey) || filteredBlocks[0];
    if (!block) return;
    inspKey = `${block.region}|${block.target}`;

    const traj = (records.trajectory || []).filter(r => r.region === block.region && r.target === block.target);
    const fund = (records.fundamentals || []).find(r => r.region === block.region && r.target === block.target && r.anchor === "first");
    const links = (records.links || []).filter(r => r.region === block.region && r.target === block.target && r.anchor === "first");
    const cons = (records.constraints || []).filter(r => r.region === block.region && r.target === block.target && r.anchor === "first");
    const movs = (records.movements || []).filter(r => r.region === block.region && r.target === block.target && r.anchor === "first" && r.direction === "GEN");
    const valMovs = movs.filter(m => m.validated).sort((a, b) => Math.abs((b.after_low_limited || 0) - (b.before_low_limited || 0)) - Math.abs((a.after_low_limited || 0) - (a.before_low_limited || 0)));
    const bessMovs = movs.filter(m => m.technology === "battery").sort((a, b) => ((b.after_target || 0) - (b.before_target || 0)) - ((a.after_target || 0) - (a.before_target || 0)));

    const opts = filteredBlocks.map(b => {
      const k = `${b.region}|${b.target}`;
      const lbl = `${b.region} · ${b.target.slice(0, 16)} · 1st PD $${numFmt.format(b.first_pd || 0)} → Max $${numFmt.format(b.dispatch_max || 0)} (Cap $${numFmt.format(b.cap_impact || 0)})`;
      return `<option value="${esc(k)}"${k === inspKey ? ' selected' : ''}>${esc(lbl)}</option>`;
    }).join("");

    let html = `<div class="panel">
      <div class="sub-controls" style="margin-bottom:.6rem">
        <div class="seg" id="insp-reg">
          <button type="button" data-r="ALL" class="${inspRegion === 'ALL' ? 'active' : ''}">All (${markedBlocks.length})</button>
          <button type="button" data-r="QLD1" class="${inspRegion === 'QLD1' ? 'active' : ''}">QLD1</button>
          <button type="button" data-r="NSW1" class="${inspRegion === 'NSW1' ? 'active' : ''}">NSW1</button>
        </div>
        <div style="flex:1 1 24rem;max-width:44rem"><select id="insp-select" aria-label="Select spike delivery">${opts}</select></div>
        <div class="seg" id="insp-scale">
          <button type="button" data-s="symlog" class="${inspScale === 'symlog' ? 'active' : ''}">Symlog</button>
          <button type="button" data-s="linear" class="${inspScale === 'linear' ? 'active' : ''}">Linear</button>
        </div>
      </div>
      <div class="mini-kpi-row">
        <div class="mini-kpi"><div class="mk-l">First PD Forecast</div><div class="mk-v">$${numFmt.format(block.first_pd || 0)}/MWh</div><div class="mk-s">Issued ${esc(block.first_issue || empty)}</div></div>
        <div class="mini-kpi"><div class="mk-l">Realised 5-Min Dispatch</div><div class="mk-v pos">$${numFmt.format(block.dispatch_mean || 0)} avg</div><div class="mk-s">Max $${numFmt.format(block.dispatch_max || 0)} · Int 6 $${numFmt.format(block.endpoint || 0)}</div></div>
        <div class="mini-kpi"><div class="mk-l">Vanished $300 Cap Gap</div><div class="mk-v neg">$${numFmt.format(block.cap_impact || 0)}/MW</div><div class="mk-s">Day impact: $${numFmt.format(block.day_impact || 0)}/MWh</div></div>
        <div class="mini-kpi"><div class="mk-l">Washout Status</div><div class="mk-v">${esc(block.outcome || empty)}</div><div class="mk-s">${block.durable_washout_issue ? `Durable: ${esc(block.durable_washout_issue)}` : 'Incomplete intraday revision path'}</div></div>
      </div>
      <div class="legend-row">
        <span class="legend-item"><span class="swatch-line" style="background:#176c54"></span>30-min PD</span>
        <span class="legend-item"><span class="swatch" style="background:#6d28d9;border-radius:50%"></span>5-min P5</span>
        <span class="legend-item"><span class="swatch" style="background:#b42318;border-radius:50%"></span>Realised Dispatch</span>
        <span class="legend-item"><span class="swatch-line" style="background:#dc2626"></span>$300 Strike</span>
      </div>
      ${renderTrajSvg(block, traj, inspScale)}
    </div>`;

    // Fundamentals & Network strip
    html += `<div class="chart-grid" style="margin-bottom:1.1rem">`;
    html += `<div class="panel" style="margin-bottom:0"><h3>Regional Fundamentals &amp; 5-Min Dispatch</h3>`;
    if (fund) {
      html += `<div class="mini-kpi-row" style="margin-top:.5rem">
        <div class="mini-kpi"><div class="mk-l">Demand Relief</div><div class="mk-v ${(fund.demand_relief || 0) >= 0 ? 'pos' : 'neg'}">${fund.demand_relief != null ? sgn(fund.demand_relief, 0) + ' MW' : empty}</div><div class="mk-s">PD ${display(fund.before_demand)} → ${display(fund.after_demand)} MW</div></div>
        <div class="mini-kpi"><div class="mk-l">VRE Relief</div><div class="mk-v ${(fund.vre_relief || 0) >= 0 ? 'pos' : 'neg'}">${fund.vre_relief != null ? sgn(fund.vre_relief, 0) + ' MW' : empty}</div><div class="mk-s">Positive = more wind/solar</div></div>
        <div class="mini-kpi"><div class="mk-l">Import Relief</div><div class="mk-v ${(fund.import_relief || 0) >= 0 ? 'pos' : 'neg'}">${fund.import_relief != null ? sgn(fund.import_relief, 0) + ' MW' : empty}</div><div class="mk-s">Positive = higher net imports</div></div>
      </div>`;
    } else {
      html += `<p class="muted">Fundamentals unavailable for this delivery.</p>`;
    }
    if (Array.isArray(block.dispatch_prices) && block.dispatch_prices.length) {
      const bars = block.dispatch_prices.map((p, i) => {
        const t = (block.dispatch_times?.[i] || "").slice(11, 16);
        return `<span class="pill">${t || `I${i + 1}`}: <strong>$${numFmt.format(p)}</strong></span>`;
      }).join("");
      html += `<div style="margin-top:.4rem"><strong>6×5-min Dispatch:</strong> ${bars}</div>`;
    }
    html += `</div>`;

    html += `<div class="panel" style="margin-bottom:0"><h3>Interconnectors &amp; Binding Constraints</h3>`;
    if (links.length) {
      html += `<div class="table-wrap" style="margin:.4rem 0;box-shadow:none"><table><thead><tr><th>Link</th><th class="num">PD Flow</th><th class="num">Disp Flow</th><th class="num">Relief</th><th class="num">PD Lim</th></tr></thead><tbody>`
        + links.map(l => `<tr><td><strong>${esc(l.name || l.link)}</strong></td><td class="num">${display(l.before_net_import)}</td><td class="num">${display(l.after_net_import)}</td><td class="num ${(l.import_relief || 0) >= 0 ? 'pos' : 'neg'}">${l.import_relief != null ? sgn(l.import_relief, 0) : empty}</td><td class="num">${display(l.before_import_limit)}</td></tr>`).join("")
        + `</tbody></table></div>`;
    }
    if (cons.length) {
      html += `<div style="margin-top:.5rem"><strong>PD Binding / Limit-Setting Equations:</strong><div style="margin-top:.3rem">`
        + cons.slice(0, 8).map(c => `<span class="pill">${esc(c.equation)} · marg ${display(c.pd_marginal)} · disp ${display(c.n_dispatch_material)}/6</span>`).join("")
        + `</div></div>`;
    }
    html += `</div></div>`;

    // Top Unit Offer Stack Shifts + BESS for this delivery
    html += `<div class="panel"><h3>Top Unit Stack Shifts (${valMovs.length} validated units${bessMovs.length ? ` · ${bessMovs.length} BESS units` : ""})</h3>`;
    const topU = valMovs.slice(0, 12);
    if (topU.length) {
      html += `<div class="table-wrap" style="box-shadow:none"><table><thead><tr><th>DUID &amp; Plant</th><th>Portfolio · Fuel</th><th class="num">&lt;$300 Avail (PD→Int6)</th><th class="num">&lt;$300 Δ</th><th class="num">Repriced</th><th class="num">Cleared (PD→Int6)</th></tr></thead><tbody>`
        + topU.map(m => {
          const dL = (m.after_low_limited || 0) - (m.before_low_limited || 0);
          return `<tr><td><strong>${esc(m.duid)}</strong><div class="muted" style="font-size:.75rem">${esc(m.plant || "")}</div></td>
            <td>${esc(m.portfolio || "")} · <span class="muted">${esc(m.technology || "")}</span></td>
            <td class="num">${display(m.before_low_limited)} → ${display(m.after_low_limited)}</td>
            <td class="num ${dL >= 0 ? 'pos' : 'neg'}">${sgn(dL, 0)}</td>
            <td class="num">${m.released ? '+' + display(m.released) : '0'}</td>
            <td class="num">${display(m.before_target)} → ${display(m.after_target)}</td></tr>`;
        }).join("") + `</tbody></table></div>`;
    }
    if (bessMovs.length) {
      const topB = bessMovs.filter(b => (b.after_avail || 0) > 1 || Math.abs((b.after_target || 0) - (b.before_target || 0)) > 1).slice(0, 10);
      html += `<h4>Batteries (BESS) — Interval-6 Dispatch Stack &amp; Cleared Surge (PD offer direction ambiguous)</h4>
        <div class="table-wrap" style="box-shadow:none"><table><thead><tr><th>DUID &amp; Plant</th><th class="num">Int-6 Avail</th><th class="num">Int-6 &lt;$300</th><th class="num">PD Cleared</th><th class="num">Disp Cleared</th><th class="num">Cleared Δ</th></tr></thead><tbody>`
        + topB.map(b => {
          const dT = (b.after_target || 0) - (b.before_target || 0);
          return `<tr><td><strong>${esc(b.duid)}</strong> <span class="muted">${esc(b.plant || "")}</span></td>
            <td class="num">${display(b.after_avail)}</td><td class="num pos">${display(b.after_low_limited)}</td>
            <td class="num">${display(b.before_target)}</td><td class="num">${display(b.after_target)}</td>
            <td class="num ${dT >= 0 ? 'pos' : 'neg'}">${sgn(dT, 1)}</td></tr>`;
        }).join("") + `</tbody></table></div>`;
    }
    html += `</div>`;
    host.innerHTML = html;

    host.querySelectorAll(".it-pt").forEach(pt => {
      pt.style.cursor = "pointer";
      pt.addEventListener("mousemove", e => showTip(e, pt.dataset.t, pt.dataset.b));
      pt.addEventListener("mouseleave", hideTip);
    });
    byId("insp-select").addEventListener("change", e => { inspKey = e.target.value; renderInspector(); });
    host.querySelectorAll("#insp-reg button").forEach(b => b.addEventListener("click", () => { inspRegion = b.dataset.r; renderInspector(); }));
    host.querySelectorAll("#insp-scale button").forEach(b => b.addEventListener("click", () => { inspScale = b.dataset.s; renderInspector(); }));
  }

  // === RAW TABLES MODE (SEARCH + SORT + QUICK CHIPS + EXPORT) ===
  const facets = [
    ["day", "Trading day", r => r.day],
    ["region", "Region", r => r.region],
    ["target", "Delivery end", r => r.target],
    ["portfolio", "Portfolio", r => r.portfolio],
    ["technology", "Technology", r => r.technology],
    ["duid", "DUID", r => r.duid],
    ["direction", "Side", r => r.direction],
    ["anchor", "Anchor", r => r.anchor],
    ["product", "Product", r => r.product || r.kind],
    ["status", "Status", r => r.status]
  ];
  const chosen = new Map(facets.map(([k]) => [k, params.get(k) || ""]));
  let activeView = Object.hasOwn(views, reqView) ? reqView : (Object.hasOwn(views, "blocks") ? "blocks" : Object.keys(views)[0]);
  let searchQ = "";
  let spikesOnly = false;
  let sortCol = null;
  let sortDir = -1;
  let filtered = [];
  let page = 0;

  for (const [key, [label]] of Object.entries(views)) {
    const btn = el("button", label, { type: "button", "aria-pressed": String(key === activeView), "data-view": key });
    btn.addEventListener("click", () => {
      activeView = key; page = 0; sortCol = null; renderTables();
    });
    byId("views").append(btn);
  }

  function tableColumns(view) {
    ensureExpanded(view);
    const rows = records[view] || [];
    const obs = new Set();
    for (const r of rows) for (const k of Object.keys(r)) if (r[k] != null && r[k] !== "") obs.add(k);
    const known = views[view][1].filter(([k]) => obs.has(k));
    const knownSet = new Set(known.map(([k]) => k));
    const extra = [...obs].filter(k => !knownSet.has(k)).map(k => [k, k.replaceAll("_", " ")]);
    return { known, extra };
  }

  function renderTables() {
    ensureExpanded(activeView);
    for (const btn of byId("views").children) btn.setAttribute("aria-pressed", String(btn.dataset.view === activeView));
    const rows = records[activeView] || [];
    const filterPanel = byId("filters");
    const activeEl = document.activeElement?.id;
    filtered = rows;

    const nextFilters = [];
    for (const [key, label, read] of facets) {
      if (!rows.some(r => fieldValue(read(r)))) continue;
      const sel = new Set();
      for (const r of filtered) { const v = fieldValue(read(r)); if (v) sel.add(v); }
      const options = [...sel].sort((a, b) => a.localeCompare(b, "en-AU", { numeric: true }));
      const lbl = el("label", label, { for: `filter-${key}` });
      const select = el("select", undefined, { id: `filter-${key}` });
      select.append(el("option", "All", { value: "" }));
      for (const v of options) select.append(el("option", v, { value: v }));
      const cur = chosen.get(key);
      if (cur && sel.has(cur)) {
        select.value = cur;
        filtered = filtered.filter(r => fieldValue(read(r)) === cur);
      } else if (cur) { chosen.set(key, ""); }
      select.addEventListener("change", () => { chosen.set(key, select.value); page = 0; renderTables(); });
      lbl.append(select);
      nextFilters.push(lbl);
    }
    filterPanel.replaceChildren(...nextFilters);
    if (activeEl?.startsWith("filter-")) byId(activeEl)?.focus({ preventScroll: true });

    // Quick chips
    const chips = byId("quick-chips");
    chips.replaceChildren();
    if (activeView === "blocks") {
      const c = el("button", "Spikes >$300 only", { type: "button", class: "chip", "aria-pressed": String(spikesOnly) });
      c.addEventListener("click", () => { spikesOnly = !spikesOnly; page = 0; renderTables(); });
      chips.append(c);
      if (spikesOnly) filtered = filtered.filter(r => (r.first_pd || 0) > 300);
    }

    if (searchQ) {
      const q = searchQ.toLowerCase();
      filtered = filtered.filter(r => Object.values(r).some(v => v != null && String(v).toLowerCase().includes(q)));
    }
    if (sortCol) {
      filtered = [...filtered].sort((a, b) => {
        const av = a[sortCol], bv = b[sortCol];
        if (av == null && bv == null) return 0;
        if (av == null) return 1;
        if (bv == null) return -1;
        if (typeof av === "number" && typeof bv === "number") return (av - bv) * sortDir;
        return String(av).localeCompare(String(bv), "en-AU", { numeric: true }) * sortDir;
      });
    }

    const [title] = views[activeView];
    const n = filtered.length;
    byId("count").textContent = `${numFmt.format(n)} ${n === 1 ? "row" : "rows"} · ${title}`;
    byId("csv").disabled = !n;
    byId("json").disabled = !n;

    const results = byId("results");
    const pager = byId("pagination");
    results.replaceChildren();
    pager.replaceChildren();
    if (!n) {
      results.append(el("p", "No evidence matches this filter.", { class: "muted" }));
      return;
    }

    const { known, extra } = tableColumns(activeView);
    const cols = known.length ? known : extra;
    const details = known.length ? extra : [];
    const wrap = el("div", undefined, { class: "table-wrap", tabindex: "0", role: "region", "aria-label": title });
    const tbl = el("table");
    const thead = el("thead");
    const hr = el("tr");
    for (const [k, label] of cols) {
      const arrow = sortCol === k ? (sortDir > 0 ? " ▲" : " ▼") : "";
      const th = el("th", label + arrow, { scope: "col", class: "sortable" });
      th.addEventListener("click", () => {
        if (sortCol === k) sortDir *= -1;
        else { sortCol = k; sortDir = -1; }
        page = 0; renderTables();
      });
      hr.append(th);
    }
    if (details.length) hr.append(el("th", "Details", { scope: "col" }));
    thead.append(hr);

    const tbody = el("tbody");
    for (const data of filtered.slice(page * pageSize, (page + 1) * pageSize)) {
      const tr = el("tr");
      for (const [k] of cols) {
        const val = data[k];
        const td = el("td", display(val));
        if (typeof val === "number") td.className = "num";
        else if (typeof val === "object" && val !== null) td.className = "pre";
        tr.append(td);
      }
      if (details.length) {
        const td = el("td");
        const flds = details.filter(([k]) => data[k] != null && data[k] !== "");
        if (flds.length) {
          const det = el("details");
          det.append(el("summary", `+${flds.length} fields`));
          det.addEventListener("toggle", () => {
            if (!det.open || det.childElementCount > 1) return;
            const dl = el("dl", undefined, { class: "record-fields" });
            for (const [k, l] of flds) dl.append(el("dt", l), el("dd", display(data[k])));
            det.append(dl);
          });
          td.append(det);
        } else td.textContent = "—";
        tr.append(td);
      }
      tbody.append(tr);
    }
    tbl.append(thead, tbody);
    wrap.append(tbl);
    results.append(wrap);

    const pageCount = Math.ceil(n / pageSize);
    if (pageCount > 1) {
      pager.append(el("span", `${page * pageSize + 1}–${Math.min((page + 1) * pageSize, n)} of ${numFmt.format(n)}`, { class: "muted", style: "font-family:var(--mono);font-size:.8rem" }));
      for (const [lbl, nextP, dis] of [["Previous", page - 1, page === 0], ["Next", page + 1, page + 1 >= pageCount]]) {
        const b = el("button", lbl, { type: "button" });
        b.disabled = dis;
        b.addEventListener("click", () => { page = nextP; renderTables(); });
        pager.append(b);
      }
    }
  }

  function csvField(v) {
    if (v == null) return "";
    let t = typeof v === "object" ? JSON.stringify(v) : String(v);
    if (typeof v === "string" && /^[\u0000-\u0020]*[=+\-@]/.test(t)) t = "'" + t;
    return `"${t.replaceAll('"', '""')}"`;
  }
  function download(ext) {
    const { known, extra } = tableColumns(activeView);
    const cols = [...known, ...extra];
    const content = ext === "csv"
      ? [cols.map(([k]) => csvField(k)).join(","), ...filtered.map(r => cols.map(([k]) => csvField(r[k])).join(","))].join("\r\n")
      : JSON.stringify(filtered, null, 2);
    const url = URL.createObjectURL(new Blob([content], { type: ext === "csv" ? "text/csv;charset=utf-8" : "application/json;charset=utf-8" }));
    const a = el("a", undefined, { href: url, download: `nem-washouts-${activeView}.${ext}` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  byId("search").addEventListener("input", e => { searchQ = e.target.value.trim(); page = 0; renderTables(); });
  byId("reset").addEventListener("click", () => {
    for (const [k] of facets) chosen.set(k, "");
    searchQ = ""; spikesOnly = false; sortCol = null; page = 0;
    byId("search").value = "";
    renderTables();
  });
  byId("csv").addEventListener("click", () => download("csv"));
  byId("json").addEventListener("click", () => download("json"));

  byId("explorer").hidden = false;
  setMode(mode);
})();
