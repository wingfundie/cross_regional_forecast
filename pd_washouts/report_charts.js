(() => {
  const dataEl = document.getElementById("report-data");
  if (!dataEl) return;
  const D = JSON.parse(dataEl.textContent);
  const tip = document.getElementById("tooltip");

  const fmt = (n, d = 0) => Number(n).toLocaleString("en-AU", { minimumFractionDigits: d, maximumFractionDigits: d });
  const sgn = (n, d = 0) => (n > 0 ? "+" : "") + fmt(n, d);
  const symlog = (v, C = 100) => Math.sign(v) * Math.log10(1 + Math.abs(v) / C);
  const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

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
  function wireTips(root, sel) {
    root.querySelectorAll(sel).forEach(el => {
      el.style.cursor = "pointer";
      el.addEventListener("mousemove", e => showTip(e, el.dataset.t, el.dataset.b));
      el.addEventListener("mouseleave", hideTip);
    });
  }
  function bindSeg(id, cb) {
    const wrap = document.getElementById(id);
    if (!wrap) return;
    wrap.querySelectorAll("button").forEach(btn => {
      btn.addEventListener("click", () => {
        wrap.querySelectorAll("button").forEach(b => { b.classList.remove("active"); b.setAttribute("aria-pressed", "false"); });
        btn.classList.add("active");
        btn.setAttribute("aria-pressed", "true");
        cb(btn.dataset.mode || btn.dataset.reg || btn.dataset.sort || btn.dataset.view);
      });
    });
  }

  // 1. DAILY PRICE & CAP PAYOUT PAIR
  function renderDaily(mode) {
    const host = document.getElementById("daily-viz");
    if (!host || !D.daily?.length) return;
    const days = [...new Set(D.daily.map(r => r.day))].sort();
    const regions = ["QLD1", "NSW1"].filter(rg => D.daily.some(r => r.region === rg));
    const maxP = Math.max(500, ...D.daily.flatMap(r => [r.pd_avg || 0, r.actual_avg || 0]));
    const ceilP = maxP > 1000 ? Math.ceil(maxP / 500) * 500 : Math.ceil(maxP / 100) * 100;
    const maxCap = Math.max(100, ...D.daily.map(r => r.cap_impact || 0));
    const ticks = mode === "symlog"
      ? [0, 100, 300, 1000, ceilP].filter((v, i, a) => v <= ceilP && a.indexOf(v) === i)
      : [0, Math.round(ceilP / 2), ceilP];

    host.innerHTML = "";
    for (const reg of regions) {
      const byDay = new Map(D.daily.filter(r => r.region === reg).map(r => [r.day, r]));
      const capSum = D.daily.filter(r => r.region === reg).reduce((s, r) => s + (r.cap_impact || 0), 0);
      const W = 540, H = 290, L = 62, R = 16, T = 20, B1 = 172, T2 = 202, B2 = 262;
      const mapY = v => mode === "symlog"
        ? B1 - (symlog(Math.max(0, v), 100) / symlog(ceilP, 100)) * (B1 - T)
        : B1 - (Math.max(0, v) / ceilP) * (B1 - T);

      let svg = `<svg class="viz" role="img" aria-label="Daily average prices and vanished cap payout in ${reg}" viewBox="0 0 ${W} ${H}">`;
      for (const tk of ticks) {
        const y = mapY(tk);
        const is300 = tk === 300;
        svg += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="${is300 ? '#b42318' : '#dde4de'}" stroke-width="${is300 ? 1.4 : 1}" ${is300 ? 'stroke-dasharray="4 3"' : ''}/>`;
        svg += `<text x="${L - 7}" y="${y + 3.5}" text-anchor="end" font-size="10" fill="${is300 ? '#b42318' : '#526661'}">$${fmt(tk)}</text>`;
      }
      svg += `<text x="${L}" y="${T2 - 7}" font-size="9.2" fill="#1d4ed8" font-weight="700">VANISHED $300 CAP PAYOUT ($/MW) · TOTAL $${fmt(capSum, 0)}/MW</text>`;
      svg += `<line x1="${L}" x2="${W - R}" y1="${B2}" y2="${B2}" stroke="#cdd6cf"/>`;

      const step = (W - L - R) / Math.max(1, days.length);
      const bw = Math.min(18, step * 0.34);
      days.forEach((day, i) => {
        const d = byDay.get(day) || {};
        const cx = L + step * (i + 0.5);
        const pd = d.pd_avg, dp = d.actual_avg, cap = d.cap_impact || 0;
        const tipB = `First PD Avg: $${pd != null ? fmt(pd, 2) : 'N/A'}/MWh<br>Dispatch Avg: $${dp != null ? fmt(dp, 2) : 'N/A'}/MWh<br>Cap Gap: $${fmt(cap, 2)}/MW`;
        if (pd != null) {
          const yPd = mapY(pd);
          svg += `<rect x="${cx - bw - 1}" y="${yPd}" width="${bw}" height="${Math.max(1.5, B1 - yPd)}" rx="2" fill="#176c54" class="d-bar" data-t="${reg} · ${day}" data-b="${tipB}"/>`;
          if (mode === "symlog" && pd >= 500) {
            svg += `<text x="${cx - bw / 2}" y="${yPd - 5}" text-anchor="middle" font-size="8.8" fill="#122a27" font-weight="700">$${fmt(pd, 0)}</text>`;
          }
        }
        if (dp != null) {
          const yDp = mapY(dp);
          svg += `<rect x="${cx + 1}" y="${yDp}" width="${bw}" height="${Math.max(1.5, B1 - yDp)}" rx="2" fill="#c2410c" class="d-bar" data-t="${reg} · ${day}" data-b="${tipB}"/>`;
        }
        if (cap > 0) {
          const capH = (cap / maxCap) * (B2 - T2);
          svg += `<rect x="${cx - 11}" y="${B2 - Math.max(2, capH)}" width="22" height="${Math.max(2, capH)}" rx="2" fill="#1d4ed8" opacity="0.85" class="d-bar" data-t="${reg} · ${day} Cap Gap" data-b="Implied PD Cap: $${fmt(d.pd_cap || cap, 2)}/MW<br>Realised Cap: $${fmt(d.actual_cap || 0, 2)}/MW"/>`;
          if (cap >= 5000) {
            svg += `<text x="${cx}" y="${B2 - capH - 4}" text-anchor="middle" font-size="8.8" fill="#1d4ed8" font-weight="700">$${(cap / 1000).toFixed(1)}k</text>`;
          }
        }
        svg += `<text x="${cx}" y="${B2 + 16}" text-anchor="middle" font-size="10">${day.slice(5)}</text>`;
      });
      svg += `</svg>`;
      const box = document.createElement("div");
      box.className = "panel soft";
      box.style.marginBottom = "0";
      box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:.35rem"><strong>${reg} Daily Price &amp; Cap Gap</strong><span style="font:600 .73rem var(--mono);color:var(--muted)">${mode === 'symlog' ? 'Shared Symlog Y-Axis' : 'Shared Linear Y-Axis'}</span></div>${svg}`;
      host.appendChild(box);
    }
    wireTips(host, ".d-bar");
  }

  // 2. EVENING-PEAK HEATMAP
  function renderHeatmap(regFilter) {
    const host = document.getElementById("heatmap-viz");
    if (!host || !D.spikes?.length) return;
    const days = [...new Set(D.daily.map(r => r.day))].sort();
    const spikeSlots = [...new Set(D.spikes.map(s => s.hh))].sort();
    const allHalfHours = [];
    const minH = spikeSlots[0] || "16:00", maxH = spikeSlots[spikeSlots.length - 1] || "22:30";
    for (let m = 0; m < 1440; m += 30) {
      const hh = `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
      if (hh >= minH && hh <= maxH) allHalfHours.push(hh);
    }
    const slots = allHalfHours.length ? allHalfHours : spikeSlots;
    const regs = regFilter === "BOTH" ? ["QLD1", "NSW1"] : [regFilter];
    const lookup = new Map(D.spikes.map(s => [`${s.region}|${s.day}|${s.hh}`, s]));
    const colorFor = p => !p ? "#eef2ee" : p >= 22000 ? "#7f1d1d" : p >= 5000 ? "#dc2626" : p >= 1000 ? "#f97316" : "#fde68a";

    const cellW = Math.min(54, Math.max(36, Math.floor(860 / Math.max(1, slots.length)))), cellH = 26, L = 68, T = 28;
    const W = L + slots.length * (cellW + 3) + 12;
    const panelH = T + days.length * (cellH + 3) + 14;
    const H = regs.length * panelH + (regs.length > 1 ? 18 : 0);

    let svg = `<svg class="viz" role="img" aria-label="Evening peak pre-dispatch washout heatmap" viewBox="0 0 ${W} ${H}">
      <defs><pattern id="hm-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="0" x2="0" y2="6" stroke="rgba(255,255,255,0.45)" stroke-width="2"/>
      </pattern></defs>`;
    regs.forEach((reg, ri) => {
      const oy = ri * (panelH + 18);
      svg += `<text x="2" y="${oy + 16}" font-size="11.5" font-weight="700" fill="#122a27">${reg}</text>`;
      slots.forEach((sl, si) => {
        svg += `<text x="${L + si * (cellW + 3) + cellW / 2}" y="${oy + 16}" text-anchor="middle" font-size="9.3">${sl}</text>`;
      });
      days.forEach((day, di) => {
        const y = oy + T + di * (cellH + 3);
        svg += `<text x="${L - 8}" y="${y + 16}" text-anchor="end" font-size="10">${day.slice(5)}</text>`;
        slots.forEach((sl, si) => {
          const x = L + si * (cellW + 3);
          const rec = lookup.get(`${reg}|${day}|${sl}`);
          const fill = rec ? colorFor(rec.first_pd) : "#eef2ee";
          const txtCol = rec && rec.first_pd >= 1000 ? "#fff" : "#122a27";
          const lbl = rec ? (rec.first_pd >= 1000 ? `$${(rec.first_pd / 1000).toFixed(rec.first_pd >= 10000 ? 0 : 1)}k` : `$${Math.round(rec.first_pd)}`) : "";
          const tipB = rec
            ? `First PD: <strong>$${fmt(rec.first_pd, 2)}/MWh</strong><br>Realised Max: $${fmt(rec.dispatch_max, 2)}/MWh<br>Cap Gap: $${fmt(rec.cap_impact, 2)}/MW<br>Revision path: ${esc(rec.outcome)}`
            : `Quiet half-hour (First PD &le; $300/MWh)`;
          svg += `<g class="hm-cell" data-t="${reg} · ${day} ${sl}" data-b="${tipB}">`;
          svg += `<rect x="${x}" y="${y}" width="${cellW}" height="${cellH}" rx="4" fill="${fill}" stroke="${rec ? 'rgba(0,0,0,0.12)' : '#e2e8e3'}"/>`;
          if (rec && rec.revision_gap) svg += `<rect x="${x}" y="${y}" width="${cellW}" height="${cellH}" rx="4" fill="url(#hm-hatch)"/>`;
          if (lbl) svg += `<text x="${x + cellW / 2}" y="${y + 16.5}" text-anchor="middle" font-size="9.2" font-weight="700" fill="${txtCol}">${lbl}</text>`;
          svg += `</g>`;
        });
      });
    });
    svg += `</svg>`;
    host.innerHTML = svg;
    wireTips(host, ".hm-cell");
  }

  // 3. EVENT-DAY DRIVERS DIVERGING CHART
  function renderDrivers() {
    const host = document.getElementById("drivers-viz");
    if (!host || !D.event_days?.length) return;
    const rows = D.event_days;
    const vals = rows.flatMap(d => [d.low_limited_delta || 0, d.released || 0, (d.demand_relief || 0) + (d.vre_relief || 0) + (d.import_relief || 0)]);
    const maxMW = Math.max(400, ...vals.map(v => Math.abs(v))) * 1.12;
    const W = 960, rowH = 44, L = 162, R = 20, T = 34, H = T + rows.length * rowH + 26;
    const mid = L + (W - L - R) * 0.48;
    const scale = ((W - L - R) * 0.45) / maxMW;
    const sx = v => mid + v * scale;

    let svg = `<svg class="viz" role="img" aria-label="Event-day supply and fundamentals decomposition" viewBox="0 0 ${W} ${H}">`;
    const step = maxMW > 800 ? 400 : 200;
    for (let tk = -Math.floor(maxMW / step) * step; tk <= Math.floor(maxMW / step) * step; tk += step) {
      const xx = sx(tk);
      svg += `<line x1="${xx}" x2="${xx}" y1="${T - 8}" y2="${H - 20}" stroke="${tk === 0 ? '#122a27' : '#e4eae5'}" stroke-width="${tk === 0 ? 1.5 : 1}"/>`;
      svg += `<text x="${xx}" y="${H - 5}" text-anchor="middle" font-size="9.5">${sgn(tk)} MW</text>`;
    }
    svg += `<text x="${mid}" y="14" text-anchor="middle" font-size="9.8" font-weight="700" fill="#526661">MEAN MW PER SPIKE HALF-HOUR (FIRST PD → DISPATCH INTERVAL 6)</text>`;

    rows.forEach((d, i) => {
      const y0 = T + i * rowH;
      const low = d.low_limited_delta || 0, rel = d.released || 0;
      const fundSum = (d.demand_relief || 0) + (d.vre_relief || 0) + (d.import_relief || 0);
      const missingVre = d.vre_relief == null;
      const tipB = `Cap Gap: $${fmt(d.cap_impact, 0)}/MW<br>Repriced &gt;$300→&lt;$300: <strong>+${fmt(rel, 0)} MW</strong> (Coal ${fmt(d.coal_released || 0)}, Gas ${fmt(d.gas_released || 0)}, Hydro ${fmt(d.hydro_released || 0)})<br>Availability Δ: ${sgn(d.avail_delta || 0)} MW → Net &lt;$300 Avail Δ: <strong>${sgn(low, 0)} MW</strong><br>Fundamentals: Dem ${d.demand_relief != null ? sgn(d.demand_relief, 0) : 'N/A'}, VRE ${d.vre_relief != null ? sgn(d.vre_relief, 0) : 'Unavail'}, Imp ${d.import_relief != null ? sgn(d.import_relief, 0) : 'N/A'}`;
      svg += `<g class="dr-row" data-t="${d.day.slice(5)} ${d.region} (${d.n} HH)" data-b="${tipB}">`;
      svg += `<rect x="0" y="${y0}" width="${W}" height="${rowH - 4}" fill="${i % 2 === 0 ? 'rgba(0,0,0,0.018)' : 'transparent'}"/>`;
      svg += `<text x="${L - 8}" y="${y0 + 17}" text-anchor="end" font-size="10.2" font-weight="700" fill="#122a27">${d.day.slice(5)} ${d.region} (${d.n} HH)</text>`;
      svg += `<text x="${L - 8}" y="${y0 + 30}" text-anchor="end" font-size="8.8" fill="#526661">Cap $${fmt(d.cap_impact, 0)}/MW</text>`;

      const x1 = Math.min(mid, sx(low)), w1 = Math.abs(sx(low) - mid);
      svg += `<rect x="${x1}" y="${y0 + 4}" width="${Math.max(2, w1)}" height="10" rx="2" fill="${low >= 0 ? '#176c54' : '#b42318'}"/>`;
      svg += `<text x="${low >= 0 ? x1 + w1 + 5 : x1 - 5}" y="${y0 + 12.5}" text-anchor="${low >= 0 ? 'start' : 'end'}" font-size="8.8" font-weight="700" fill="${low >= 0 ? '#176c54' : '#b42318'}">${sgn(low, 0)}</text>`;

      const w2 = Math.abs(sx(rel) - mid);
      svg += `<rect x="${mid}" y="${y0 + 16}" width="${Math.max(1, w2)}" height="9" rx="2" fill="#0ea5e9"/>`;
      if (rel > 0) svg += `<text x="${mid + w2 + 5}" y="${y0 + 23.5}" font-size="8.5" fill="#0369a1">+${fmt(rel, 0)} repriced</text>`;

      const xf = Math.min(mid, sx(fundSum)), wf = Math.abs(sx(fundSum) - mid);
      svg += `<rect x="${xf}" y="${y0 + 27}" width="${Math.max(2, wf)}" height="8" rx="2" fill="#7c3aed" opacity="${missingVre ? 0.45 : 0.8}"/>`;
      svg += `<text x="${fundSum >= 0 ? xf + wf + 5 : xf - 5}" y="${y0 + 34}" text-anchor="${fundSum >= 0 ? 'start' : 'end'}" font-size="8.3" fill="#6d28d9">${sgn(fundSum, 0)}${missingVre ? ' (no VRE)' : ''}</text>`;
      svg += `</g>`;
    });
    svg += `</svg>`;
    host.innerHTML = svg;
    wireTips(host, ".dr-row");
  }

  // 4. GAS, BESS & PORTFOLIO STACK SHIFTS + WASHOUT CONTRIBUTIONS
  const stackState = { view: "gas", reg: "QLD1" };
  function renderStacks() {
    const host = document.getElementById("stacks-viz");
    if (!host) return;
    const { view, reg } = stackState;
    const fleet = (D.fleet_stacks || {})[reg] || [];
    const bessSum = (D.bess_summary || {})[reg];
    const bessList = (D.bess_units || {})[reg] || [];
    const ports = (D.portfolio_stacks || {})[reg] || [];
    const gDays = (D.gas_days || {})[reg] || [];
    const metaEl = document.getElementById("stacks-meta");
    if (metaEl) {
      metaEl.textContent = view === "bess" && bessSum
        ? `${reg} · ${bessSum.units} BESS units across ${bessSum.deliveries} spike HHs · Interval-6 Stacks + PD→Dispatch Cleared Surge`
        : `${reg} · Mean MW per first-run spike HH · First PD → Dispatch Interval 6`;
    }

    if (view === "gas" && fleet.length) {
      const gas = fleet.find(r => r.tech === "Gas") || fleet[0];
      const maxAvail = Math.max(100, ...fleet.map(r => Math.max(r.bAv, r.aAv)));
      const W = 960, rowH = 68, L = 124, R = 265, T = 26, H = T + fleet.length * rowH + 24;
      const plotW = W - L - R;
      const sx = mw => (mw / maxAvail) * plotW;
      const daySub = gDays.slice(1).map(g => `${g.lbl.split(" ")[0]}: ${sgn(g.aLow - g.bLow, 0)} <$300`).join(" · ") || "Spike-day breakdown";

      let html = `<div class="mini-kpi-row">
        <div class="mini-kpi"><div class="mk-l">${reg} Gas Cheap (&lt;$300) Avail</div><div class="mk-v">${fmt(gas.bLow, 0)} → ${fmt(gas.aLow, 0)} MW <span class="${gas.aLow - gas.bLow >= 0 ? 'pos' : 'neg'}">(${sgn(gas.aLow - gas.bLow, 0)})</span></div><div class="mk-s">${gas.u} matched gas units across ${gas.deliveries} spike HHs</div></div>
        <div class="mini-kpi"><div class="mk-l">${reg} Gas Repriced &gt;$300→&lt;$300</div><div class="mk-v pos">+${fmt(gas.rel, 0)} MW</div><div class="mk-s">Total availability Δ: ${sgn(gas.aAv - gas.bAv, 0)} MW (${fmt(gas.bAv, 0)}→${fmt(gas.aAv, 0)} MW)</div></div>
        <div class="mini-kpi"><div class="mk-l">${reg} Gas Cleared Dispatch</div><div class="mk-v">${fmt(gas.bT, 0)} → ${fmt(gas.aT, 0)} MW <span class="${gas.aT - gas.bT >= 0 ? 'pos' : 'neg'}">(${sgn(gas.aT - gas.bT, 0)})</span></div><div class="mk-s">${esc(daySub)}</div></div>
        ${bessSum ? `<div class="mini-kpi"><div class="mk-l">${reg} BESS Cleared Surge (Tab 2)</div><div class="mk-v pos">${sgn(bessSum.dT, 0)} MW</div><div class="mk-s">${bessSum.units} batteries · ${fmt(bessSum.aLow, 0)} MW priced &lt;$300 at Int 6</div></div>` : ""}
      </div>`;
      html += `<div class="legend-row">
        <span class="legend-item"><span class="swatch" style="background:#176c54"></span>Available Priced &lt;$300/MWh</span>
        <span class="legend-item"><span class="swatch" style="background:#f59e0b"></span>Available Priced &gt;$300/MWh (incl. Near-Cap)</span>
        <span class="legend-item"><span class="swatch" style="background:#122a27;border-radius:50%"></span>Cleared Dispatch Target (MW)</span>
        <span class="legend-item">Top bar = First PD (Day-Ahead) · Bottom bar = Dispatch Interval 6</span>
      </div>`;
      let svg = `<svg class="viz" role="img" aria-label="${reg} fleet price-band stack shifts" viewBox="0 0 ${W} ${H}">`;
      const step = maxAvail > 4000 ? 1000 : 500;
      for (let tk = 0; tk <= maxAvail; tk += step) {
        const xx = L + sx(tk);
        svg += `<line x1="${xx}" x2="${xx}" y1="${T - 6}" y2="${H - 20}" stroke="#e4eae5"/>`;
        svg += `<text x="${xx}" y="${H - 5}" text-anchor="middle" font-size="9.5">${fmt(tk)} MW</text>`;
      }
      fleet.forEach((r, i) => {
        const y0 = T + i * rowH;
        const bHiAv = Math.max(0, r.bAv - r.bLow), aHiAv = Math.max(0, r.aAv - r.aLow);
        const badgeCol = r.role === "ease" ? "#065f46" : (r.role === "tight" ? "#991b1b" : "#92400e");
        const badgeBg = r.role === "ease" ? "#d1fae5" : (r.role === "tight" ? "#fee2e2" : "#fef3c7");
        const tipB = `Avail: ${fmt(r.bAv, 0)} → ${fmt(r.aAv, 0)} (${sgn(r.aAv - r.bAv, 0)} MW)<br>&lt;$300 Avail: ${fmt(r.bLow, 0)} → ${fmt(r.aLow, 0)} (<strong>${sgn(r.aLow - r.bLow, 0)} MW</strong>)<br>&gt;$300 Avail: ${fmt(bHiAv, 0)} → ${fmt(aHiAv, 0)} MW<br>Repriced &gt;$300→&lt;$300: +${fmt(r.rel, 0)} MW<br>Cleared Target: ${fmt(r.bT, 0)} → ${fmt(r.aT, 0)} (${sgn(r.aT - r.bT, 0)} MW)<br>Near-Cap Offers: ${fmt(r.bOffCap, 0)} → ${fmt(r.aOffCap, 0)} MW`;
        svg += `<g class="s6-row" data-t="${reg} ${r.tech} (${r.u} units)" data-b="${tipB}">`;
        svg += `<rect x="0" y="${y0}" width="${W}" height="${rowH - 6}" rx="5" fill="${i === 0 ? 'rgba(23,108,84,0.06)' : (i % 2 === 0 ? 'rgba(0,0,0,0.015)' : 'transparent')}"/>`;
        svg += `<text x="${L - 12}" y="${y0 + 22}" text-anchor="end" font-size="11.5" font-weight="700" fill="#122a27">${esc(r.tech)}</text>`;
        svg += `<text x="${L - 12}" y="${y0 + 37}" text-anchor="end" font-size="9" fill="#526661">${r.u} units</text>`;
        svg += `<text x="${L + 3}" y="${y0 + 13}" font-size="8.2" fill="#526661">1st PD</text>`;
        svg += `<rect x="${L}" y="${y0 + 16}" width="${Math.max(1, sx(r.bLow))}" height="14" rx="2" fill="#176c54" opacity="0.5"/>`;
        if (bHiAv > 0) svg += `<rect x="${L + sx(r.bLow)}" y="${y0 + 16}" width="${Math.max(1, sx(bHiAv))}" height="14" rx="2" fill="#f59e0b" opacity="0.5"/>`;
        svg += `<circle cx="${L + sx(r.bT)}" cy="${y0 + 23}" r="3.6" fill="#fff" stroke="#122a27" stroke-width="1.8"/>`;
        svg += `<rect x="${L}" y="${y0 + 34}" width="${Math.max(1, sx(r.aLow))}" height="16" rx="2" fill="#176c54"/>`;
        if (aHiAv > 0) svg += `<rect x="${L + sx(r.aLow)}" y="${y0 + 34}" width="${Math.max(1, sx(aHiAv))}" height="16" rx="2" fill="#f59e0b"/>`;
        svg += `<circle cx="${L + sx(r.aT)}" cy="${y0 + 42}" r="4.2" fill="#122a27" stroke="#fff" stroke-width="1.2"/>`;
        svg += `<text x="${L + sx(Math.max(r.bAv, r.aAv)) + 7}" y="${y0 + 46}" font-size="9" font-weight="700" fill="${(r.aLow - r.bLow) >= 0 ? '#176c54' : '#b42318'}">&lt;$300 ${sgn(r.aLow - r.bLow, 0)}</text>`;
        svg += `<rect x="${W - R + 14}" y="${y0 + 14}" width="${R - 20}" height="34" rx="6" fill="${badgeBg}"/>`;
        svg += `<text x="${W - R + 22}" y="${y0 + 29}" font-size="8.6" font-weight="700" fill="${badgeCol}">${esc(r.roleTxt)}</text>`;
        svg += `<text x="${W - R + 22}" y="${y0 + 42}" font-size="8.3" fill="#334155">Cleared: ${fmt(r.bT, 0)} → ${fmt(r.aT, 0)} MW (${sgn(r.aT - r.bT, 0)})</text>`;
        svg += `</g>`;
      });
      svg += `</svg>`;
      host.innerHTML = html + svg;
    } else if (view === "bess" && bessSum) {
      const surgeNote = Object.entries(bessSum.daySurges || {}).map(([d, v]) => `${d}: ${sgn(v, 0)} MW`).join(" · ");
      let html = `<div class="bess-banner">
        <strong>Battery (BESS) Coverage &amp; Contribution:</strong>
        All <strong>${bessSum.units} ${reg} batteries</strong> (${fmt(bessSum.aAv, 0)} MW available at Interval 6) are excluded from validated portfolio offer-shift totals because day-ahead PD bid tracking has <code>ambiguous_tracker_direction</code> on bidirectional units.
        However, their <strong>Interval-6 dispatch offer stacks</strong> and <strong>First-PD → Dispatch cleared generation targets</strong> are observed and show a <strong>${sgn(bessSum.dT, 1)} MW</strong> average discharge surge during spikes${surgeNote ? ` (${esc(surgeNote)})` : ""}.
      </div>`;
      html += `<div class="mini-kpi-row">
        <div class="mini-kpi"><div class="mk-l">${reg} BESS Int-6 Available (GEN)</div><div class="mk-v">${fmt(bessSum.aAv, 0)} MW</div><div class="mk-s">${bessSum.units} batteries · Load side cleared ${fmt(bessSum.loadT, 1)} MW</div></div>
        <div class="mini-kpi"><div class="mk-l">Int-6 Priced &lt;$300/MWh</div><div class="mk-v pos">${fmt(bessSum.aLow, 0)} MW (${Math.round(100 * bessSum.aLow / Math.max(1, bessSum.aAv))}%)</div><div class="mk-s">${fmt(bessSum.aCap, 0)} MW parked near cap (&ge;95% MPC)</div></div>
        <div class="mini-kpi"><div class="mk-l">Cleared Surge (First PD → Actual)</div><div class="mk-v ${bessSum.dT >= 0 ? 'pos' : 'neg'}">${fmt(bessSum.bT, 0)} → ${fmt(bessSum.aT, 0)} MW (${sgn(bessSum.dT, 0)})</div><div class="mk-s">Mean MW per spike half-hour (n=${bessSum.deliveries})</div></div>
        <div class="mini-kpi"><div class="mk-l">PD Before-Offer Bands</div><div class="mk-v" style="color:#b45309">Unverified (Ambiguous Dir)</div><div class="mk-s">Not interpreted as zero · full records in archive</div></div>
      </div>`;
      html += `<div class="legend-row">
        <span class="legend-item"><span class="swatch" style="background:#176c54"></span>Left: Int-6 Avail Priced &lt;$300/MWh</span>
        <span class="legend-item"><span class="swatch" style="background:#f59e0b"></span>Left: Int-6 Avail Priced &gt;$300/MWh</span>
        <span class="legend-item"><span class="swatch" style="background:#0ea5e9"></span>Right: Cleared Surge &gt;0 (Helped Washout)</span>
        <span class="legend-item"><span class="swatch" style="background:#b42318"></span>Right: Cleared Drop &lt;0 (Less Than PD)</span>
      </div>`;
      const units = bessList.slice(0, 14);
      const W = 960, rowH = 32, L = 195, midGap = 36, R = 20, T = 30, H = T + units.length * rowH + 22;
      const leftW = 315, rightX = L + leftW + midGap, rightW = W - rightX - R;
      const maxAv = Math.max(50, ...units.map(u => u.aAv));
      const maxDT = Math.max(20, ...units.map(u => Math.abs(u.dT)));
      const sxAv = v => (v / maxAv) * leftW;
      const midDT = rightX + rightW * 0.34;
      const sxDT = v => midDT + (v / maxDT) * (rightW * 0.58);
      let svg = `<svg class="viz" role="img" aria-label="${reg} battery Interval-6 stacks and cleared target shifts" viewBox="0 0 ${W} ${H}">`;
      svg += `<text x="${L}" y="16" font-size="9.3" font-weight="700" fill="#122a27">INTERVAL-6 DISPATCH STACK (MEAN MW/SPIKE)</text>`;
      svg += `<text x="${rightX}" y="16" font-size="9.3" font-weight="700" fill="#122a27">CLEARED DISPATCH SHIFT (ACTUAL − FIRST PD)</text>`;
      svg += `<line x1="${midDT}" x2="${midDT}" y1="${T - 6}" y2="${H - 16}" stroke="#122a27" stroke-width="1.3"/>`;
      units.forEach((u, i) => {
        const y0 = T + i * rowH;
        const tipB = `<strong>${esc(u.duid)} · ${esc(u.name)} (${esc(u.part)})</strong><br>Int-6 Avail: ${fmt(u.aAv, 1)} MW (<strong>${fmt(u.aLow, 1)} MW &lt;$300</strong> · ${fmt(u.aHi, 1)} MW &gt;$300)<br>First PD Cleared: ${fmt(u.bT, 1)} MW → Actual: <strong>${fmt(u.aT, 1)} MW</strong><br>Net Cleared Shift: <strong>${sgn(u.dT, 1)} MW</strong>`;
        svg += `<g class="s6-row" data-t="${esc(u.duid)} · ${esc(u.name)}" data-b="${tipB}">`;
        svg += `<rect x="0" y="${y0}" width="${W}" height="${rowH - 3}" fill="${i % 2 === 0 ? 'rgba(0,0,0,0.018)' : 'transparent'}"/>`;
        svg += `<text x="${L - 8}" y="${y0 + 13}" text-anchor="end" font-size="9.8" font-weight="700" fill="#122a27">${esc(u.name.slice(0, 26))}</text>`;
        svg += `<text x="${L - 8}" y="${y0 + 24}" text-anchor="end" font-size="8.2" fill="#526661">${esc(u.duid)} · ${esc(u.part)}</text>`;
        svg += `<rect x="${L}" y="${y0 + 7}" width="${Math.max(1, sxAv(u.aLow))}" height="15" rx="2" fill="#176c54"/>`;
        if (u.aHi > 0.5) svg += `<rect x="${L + sxAv(u.aLow)}" y="${y0 + 7}" width="${Math.max(1, sxAv(u.aHi))}" height="15" rx="2" fill="#f59e0b"/>`;
        svg += `<text x="${L + sxAv(u.aAv) + 5}" y="${y0 + 18}" font-size="8.4" fill="#526661">${fmt(u.aLow, 0)}/${fmt(u.aAv, 0)}</text>`;
        const x1 = Math.min(midDT, sxDT(u.dT)), w1 = Math.abs(sxDT(u.dT) - midDT);
        const col = u.dT >= 0 ? "#0ea5e9" : "#b42318";
        svg += `<rect x="${x1}" y="${y0 + 7}" width="${Math.max(2, w1)}" height="15" rx="2" fill="${col}"/>`;
        svg += `<text x="${u.dT >= 0 ? x1 + w1 + 5 : x1 - 5}" y="${y0 + 18}" text-anchor="${u.dT >= 0 ? 'start' : 'end'}" font-size="8.8" font-weight="700" fill="${col}">${sgn(u.dT, 1)} MW</text>`;
        svg += `</g>`;
      });
      svg += `</svg>`;
      host.innerHTML = html + svg;
    } else if (view === "portfolios" && ports.length) {
      const easedSum = ports.filter(p => p.dLow > 0).reduce((s, p) => s + p.dLow, 0);
      const tightSum = ports.filter(p => p.dLow < 0).reduce((s, p) => s + p.dLow, 0);
      const maxStack = Math.max(50, ...ports.map(p => Math.max(p.bLow + p.bHi, p.aLow + p.aHi)));
      let html = `<div class="mini-kpi-row">
        <div class="mini-kpi"><div class="mk-l">Portfolios Adding &lt;$300 Supply</div><div class="mk-v pos">+${fmt(easedSum, 0)} MW</div><div class="mk-s">Gross &lt;$300 expansion among easing ${reg} portfolios</div></div>
        <div class="mini-kpi"><div class="mk-l">Portfolios Tightening / Withdrawing</div><div class="mk-v neg">${fmt(tightSum, 0)} MW</div><div class="mk-s">Net reduction in &lt;$300 available supply</div></div>
        <div class="mini-kpi"><div class="mk-l">Net Validated Portfolio &lt;$300 Δ</div><div class="mk-v ${(easedSum + tightSum) >= 0 ? 'pos' : 'neg'}">${sgn(easedSum + tightSum, 0)} MW</div><div class="mk-s">${bessSum ? `Excludes ${bessSum.units} BESS (${sgn(bessSum.dT, 0)} MW cleared)` : 'Matched GEN units only'}</div></div>
      </div>`;
      html += `<div class="table-wrap" style="box-shadow:none;margin-top:.2rem"><table><thead><tr>
        <th>Portfolio &amp; Fuel</th>
        <th style="min-width:240px">Available Stack Shift: Top = 1st PD · Bottom = Int 6 (<span style="color:#176c54">&lt;$300</span> vs <span style="color:#d97706">&gt;$300</span>)</th>
        <th class="num">&lt;$300 Δ MW</th><th class="num">Repriced MW</th><th class="num">Avail Δ MW</th><th class="num">Cleared Δ MW</th><th>Washout Contribution</th>
      </tr></thead><tbody>`;
      for (const p of ports) {
        const bLP = (p.bLow / maxStack) * 100, bHP = (p.bHi / maxStack) * 100;
        const aLP = (p.aLow / maxStack) * 100, aHP = (p.aHi / maxStack) * 100;
        const cls = p.role === "ease" ? "role-ease" : (p.role === "tight" ? "role-tight" : "role-mix");
        html += `<tr>
          <td><strong>${esc(p.name)}</strong><div style="font:.73rem var(--mono);color:var(--muted)">${esc(p.tech)} · ${p.u}u</div></td>
          <td>
            <div style="display:grid;gap:3px">
              <div title="First PD: ${fmt(p.bLow, 1)} MW <$300, ${fmt(p.bHi, 1)} MW >$300" style="display:flex;height:9px;background:#eef2ee;border-radius:2px;overflow:hidden">
                <span style="width:${bLP.toFixed(2)}%;background:#176c54;opacity:.48"></span><span style="width:${bHP.toFixed(2)}%;background:#f59e0b;opacity:.48"></span>
              </div>
              <div title="Interval 6: ${fmt(p.aLow, 1)} MW <$300, ${fmt(p.aHi, 1)} MW >$300" style="display:flex;height:11px;background:#eef2ee;border-radius:2px;overflow:hidden">
                <span style="width:${aLP.toFixed(2)}%;background:#176c54"></span><span style="width:${aHP.toFixed(2)}%;background:#f59e0b"></span>
              </div>
            </div>
            <div style="font:.71rem var(--mono);color:var(--muted);margin-top:2px">&lt;$300: ${fmt(p.bLow, 0)}→${fmt(p.aLow, 0)} · &gt;$300: ${fmt(p.bHi, 0)}→${fmt(p.aHi, 0)} MW</div>
          </td>
          <td class="num ${p.dLow >= 0 ? 'pos' : 'neg'}">${sgn(p.dLow, 1)}</td>
          <td class="num">${p.rel > 0 ? '+' + fmt(p.rel, 1) : '0'}</td>
          <td class="num ${p.dAv > 0 ? 'pos' : (p.dAv < 0 ? 'neg' : '')}">${sgn(p.dAv, 1)}</td>
          <td class="num ${p.dT > 0 ? 'pos' : (p.dT < 0 ? 'neg' : '')}">${sgn(p.dT, 1)}</td>
          <td><span class="role-badge ${cls}">${esc(p.roleTxt)}</span></td>
        </tr>`;
      }
      html += `</tbody></table></div><p class="muted" style="font-size:.78rem;margin:.5rem 0 0">Directional supply-stack and cleared-dispatch movements on identical matched units; causal dollar attribution requires a validated dispatch replay.</p>`;
      host.innerHTML = html;
    } else {
      host.innerHTML = `<p class="muted">No stack-shift observations available for ${reg}.</p>`;
    }
    wireTips(host, ".s6-row");
  }

  // 5. TIMING DUMBBELL CHART
  function renderTiming(sortBy) {
    const host = document.getElementById("timing-viz");
    if (!host || !D.timing?.length) return;
    const rows = [...D.timing];
    if (sortBy === "delta") rows.sort((a, b) => a.diff_min - b.diff_min);
    const W = 960, rowH = 24, L = 165, R = 175, T = 26, H = T + rows.length * rowH + 26;
    const maxLead = Math.max(24, Math.ceil(Math.max(...rows.flatMap(r => [r.w_lead_hr, r.b_lead_hr])) + 1));
    const x = hr => L + ((maxLead - hr) / maxLead) * (W - L - R);

    let svg = `<svg class="viz" role="img" aria-label="Washout timing versus first downward bid crossing" viewBox="0 0 ${W} ${H}">`;
    for (let hr = Math.floor(maxLead / 4) * 4; hr >= 0; hr -= 4) {
      const xx = x(hr);
      svg += `<line x1="${xx}" x2="${xx}" y1="${T - 6}" y2="${H - 22}" stroke="${hr === 0 ? '#122a27' : '#e4eae5'}" stroke-width="${hr === 0 ? 1.5 : 1}"/>`;
      svg += `<text x="${xx}" y="${H - 6}" text-anchor="middle" font-size="9.5">-${hr}h</text>`;
    }
    svg += `<text x="${L + (W - L - R) / 2}" y="13" text-anchor="middle" font-size="9.6" fill="#526661" font-weight="700">HOURS BEFORE DELIVERY (LEFT = EARLIER · RIGHT = DELIVERY 0h)</text>`;
    rows.forEach((r, i) => {
      const cy = T + i * rowH + rowH / 2;
      const xw = x(r.w_lead_hr), xb = x(r.b_lead_hr);
      const col = r.order === "before" ? "#176c54" : "#c2410c";
      const diffTxt = r.diff_min < 0 ? `${Math.abs(Math.round(r.diff_min))}m BEFORE` : `+${Math.round(r.diff_min)}m AFTER`;
      const tipB = `First PD: $${fmt(r.first_pd, 0)}/MWh (Cap gap $${fmt(r.cap_impact, 0)}/MW)<br>Durable washout: -${r.w_lead_hr.toFixed(1)}h (${esc(r.washout_time)})<br>First bid crossing: -${r.b_lead_hr.toFixed(1)}h (${esc(r.repricing_time)})<br>Gap: <strong>${diffTxt}</strong> · Released: <strong>${fmt(r.released, 0)} MW</strong>`;
      svg += `<g class="tm-row" data-t="${r.region} · ${r.del}" data-b="${tipB}">`;
      svg += `<rect x="0" y="${cy - rowH / 2}" width="${W}" height="${rowH}" fill="${i % 2 === 0 ? 'rgba(0,0,0,0.018)' : 'transparent'}"/>`;
      svg += `<text x="${L - 10}" y="${cy + 3.5}" text-anchor="end" font-size="9.8" fill="#122a27" font-weight="${r.first_pd >= 10000 ? '700' : '400'}">${r.region} ${r.del}${r.first_pd >= 10000 ? ' ★' : ''}</text>`;
      svg += `<line x1="${xw}" x2="${xb}" y1="${cy}" y2="${cy}" stroke="${col}" stroke-width="2.4" opacity="0.75"/>`;
      svg += `<circle cx="${xw}" cy="${cy}" r="4.4" fill="#122a27"/>`;
      svg += `<polygon points="${xb},${cy - 5} ${xb + 5},${cy} ${xb},${cy + 5} ${xb - 5},${cy}" fill="${col}"/>`;
      svg += `<text x="${W - R + 10}" y="${cy + 3.5}" font-size="9.2" font-weight="700" fill="${col}">${diffTxt}</text>`;
      svg += `<text x="${W - 8}" y="${cy + 3.5}" text-anchor="end" font-size="9.2" fill="#526661">${fmt(r.released, 0)} MW</text>`;
      svg += `</g>`;
    });
    svg += `</svg>`;
    host.innerHTML = svg;
    wireTips(host, ".tm-row");
  }

  // 6. REBID THEMES HORIZONTAL BAR CHART
  function renderThemes() {
    const host = document.getElementById("themes-viz");
    if (!host || !D.rebid_themes?.length) return;
    const rows = D.rebid_themes;
    const maxT = Math.max(10, ...rows.map(r => r.total));
    const W = 940, rowH = 34, L = 240, R = 95, T = 20, H = T + rows.length * rowH + 14;
    const sx = v => (v / maxT) * (W - L - R);
    let svg = `<svg class="viz" role="img" aria-label="Grouped rebid reason themes" viewBox="0 0 ${W} ${H}">`;
    rows.forEach((r, i) => {
      const y0 = T + i * rowH;
      const tipB = `Marked deliveries: <strong>${fmt(r.marked)}</strong> rows<br>Control deliveries: <strong>${fmt(r.control)}</strong> rows<br>Top example: <em>${esc(r.top_example)}</em>`;
      svg += `<g class="th-row" data-t="${esc(r.theme)}" data-b="${tipB}">`;
      svg += `<text x="${L - 10}" y="${y0 + 18}" text-anchor="end" font-size="10.2" font-weight="700" fill="#122a27">${esc(r.theme)}</text>`;
      svg += `<rect x="${L}" y="${y0 + 6}" width="${Math.max(1, sx(r.marked))}" height="18" rx="2" fill="#176c54"/>`;
      if (r.control > 0) svg += `<rect x="${L + sx(r.marked)}" y="${y0 + 6}" width="${Math.max(1, sx(r.control))}" height="18" rx="2" fill="#94a3b8"/>`;
      svg += `<text x="${L + sx(r.total) + 7}" y="${y0 + 18.5}" font-size="9.5" fill="#526661">${fmt(r.total)} (${fmt(r.marked)}M / ${fmt(r.control)}C)</text>`;
      svg += `</g>`;
    });
    svg += `</svg>`;
    host.innerHTML = svg;
    wireTips(host, ".th-row");
  }

  bindSeg("daily-scale", renderDaily);
  bindSeg("hm-region", renderHeatmap);
  bindSeg("stacks-view", v => { stackState.view = v; renderStacks(); });
  bindSeg("stacks-reg", r => { stackState.reg = r; renderStacks(); });
  bindSeg("timing-sort", renderTiming);

  renderDaily("symlog");
  renderHeatmap("BOTH");
  renderDrivers();
  renderStacks();
  renderTiming("chrono");
  renderThemes();
})();
