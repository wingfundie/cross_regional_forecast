/* The estimator and the explorer. Inlined into the offline page, which supplies the data as JSON in #report-data. */
(function () {
  "use strict";

  const DATA = JSON.parse(document.getElementById("report-data").textContent);
  const LEADS = DATA.horizons;
  const KEYS = LEADS.map((h) => h.key);
  const LAST = KEYS.length - 1; // the offer applied in dispatch
  const COLOR = { teal: "#1f7a7a", amber: "#c97b2b", slate: "#6b7f9e", pale: "#c9d2de", navy: "#1b365d", ink: "#1e293b", grid: "#e6e9ef" };
  const TIERS = [
    { name: "At or below A$100", color: COLOR.teal, value: (c, i) => c.q100[i] },
    { name: "A$100 to A$300", color: COLOR.amber, value: (c, i) => minus(c.q300[i], c.q100[i]) },
    { name: "A$300 to A$1,000", color: COLOR.slate, value: (c, i) => minus(c.q1000[i], c.q300[i]) },
    { name: "Above A$1,000", color: COLOR.pale, value: (c, i) => minus(c.tot[i], c.q1000[i]) },
  ];
  const byId = (id) => document.getElementById(id);
  const find = (list, key) => list.find((item) => item.key === key);

  /* ---- numbers ---- */

  const known = (v) => typeof v === "number" && Number.isFinite(v);
  const minus = (a, b) => (known(a) && known(b) ? a - b : null);

  // Same rounding as the report text: one decimal below ten, none above, halves away from zero.
  function mw(v, signed) {
    if (!known(v)) return "n/a";
    const size = Math.abs(Math.round(v * 1000) / 1000);
    const text = size.toLocaleString("en-AU", { maximumFractionDigits: size < 9.95 ? 1 : 0 });
    return text === "0" ? text : (v < 0 ? "\u2212" : signed ? "+" : "") + text;
  }

  const price = (v) => (known(v) ? (v < 0 ? "\u2212" : "") + "A$" + Math.abs(v).toLocaleString("en-AU", { maximumFractionDigits: 0 }) : "n/a");
  const plural = (n, one, many) => n.toLocaleString("en-AU") + " " + (n === 1 ? one : many || one + "s");

  /* ---- page elements ---- */

  function put(node, attributes, children) {
    Object.entries(attributes || {}).forEach(([name, value]) => {
      if (value === null || value === undefined || value === false) return;
      if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
      else node.setAttribute(name, value === true ? "" : value);
    });
    [].concat(children === undefined ? [] : children).forEach((child) => {
      if (child !== null && child !== undefined) node.append(child); // strings become text nodes, never markup
    });
    return node;
  }

  const el = (tag, attributes, children) => put(document.createElement(tag), attributes, children);
  const svg = (tag, attributes, children) => put(document.createElementNS("http://www.w3.org/2000/svg", tag), attributes, children);

  function choices(select, items, value) {
    select.replaceChildren(...items.map((item) => el("option", { value: item.key }, item.title || item.name || item.label)));
    select.value = value;
  }

  function segmented(host, items, value, pick) {
    host.replaceChildren(...items.map((item) => el("button", {
      type: "button", "aria-pressed": String(item.key === value), onclick: () => pick(item.key),
    }, item.title)));
  }

  function table(node, columns, rows) {
    const head = el("tr", {}, columns.map((c) => el("th", { scope: "col", class: c.num ? "num" : null }, c.title)));
    const body = rows.map((row) => el("tr", { class: row.selected ? "selected" : null, onclick: row.pick }, row.cells.map((cell, i) =>
      el("td", { class: columns[i].num ? "num" : null }, cell))));
    node.replaceChildren(el("thead", {}, head), el("tbody", {}, body));
  }

  const rowButton = (text, detail, selected, pick) => el("button", {
    type: "button", class: "row-button", "aria-pressed": String(selected), onclick: (e) => { e.stopPropagation(); pick(); },
  }, [text, detail ? el("small", {}, detail) : null]);

  function legend(host, items) {
    host.replaceChildren(...items.map((item) => {
      const key = el("i", { class: item.kind || null });
      if (item.kind) key.style.borderTopColor = item.color;
      else { key.style.background = item.color; key.style.opacity = item.opacity || 1; }
      return el("span", {}, [key, item.name]);
    }));
  }

  function download(name, columns, rows) {
    const cell = (v) => {
      if (v === null || v === undefined) return "";
      if (typeof v !== "string") return String(v);
      const text = /^[=+\-@]/.test(v) ? "'" + v : v; // keep spreadsheets from reading a name as a formula
      return /[",\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
    };
    const text = [columns, ...rows].map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
    const url = URL.createObjectURL(new Blob(["\ufeff" + text], { type: "text/csv;charset=utf-8" }));
    const link = el("a", { href: url, download: name });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /* ---- charts ---- */

  function ticks(low, high) {
    const span = high - low || 1;
    const unit = Math.pow(10, Math.floor(Math.log10(span / 4)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * unit).find((s) => span / s <= 5);
    const found = [];
    for (let v = Math.ceil(low / step - 1e-9) * step; v <= high + step * 1e-9; v += step) found.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    return found;
  }

  /* spec: values (sets the vertical range), draw(x, y, slot), tip(i) -> {title, rows}, selected, pick(i), label */
  function drawChart(host, spec) {
    const values = spec.values.filter(known);
    if (!values.length) {
      host.replaceChildren(el("p", { class: "plot-empty" }, "No data for this selection."));
      return;
    }
    const width = Math.max(host.clientWidth || 880, 260);
    const height = host.clientHeight || 330; // fixed by the stylesheet
    const narrow = width < 620;
    const box = { left: 48, right: 10, top: 14, bottom: narrow ? 46 : 26 };
    let low = Math.min(0, ...values), high = Math.max(0, ...values);
    if (high === low) high = low + 1;
    if (low < 0) low -= (high - low) * 0.04;
    high += (high - low) * 0.06;
    const slot = (width - box.left - box.right) / KEYS.length;
    const x = (i) => box.left + slot * (i + 0.5);
    const y = (v) => box.top + (height - box.top - box.bottom) * (1 - (v - low) / (high - low));
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": spec.label });
    ticks(low, high).forEach((v) => root.append(
      svg("line", { x1: box.left, x2: width - box.right, y1: y(v), y2: y(v), stroke: v === 0 ? "#64748b" : COLOR.grid }),
      svg("text", { x: box.left - 8, y: y(v) + 4, "text-anchor": "end" }, mw(v))));
    LEADS.forEach((h, i) => root.append(svg("text", narrow
      ? { x: x(i) + 4, y: height - box.bottom + 16, "text-anchor": "end", transform: `rotate(-45 ${x(i) + 4} ${height - box.bottom + 16})`, class: i === spec.selected ? "strong" : null }
      : { x: x(i), y: height - 7, "text-anchor": "middle", class: i === spec.selected ? "strong" : null }, h.short)));
    spec.draw(x, y, slot).forEach((node) => root.append(node));
    const tip = el("div", { class: "tooltip", hidden: true });
    const show = (i) => {
      const info = spec.tip(i);
      tip.replaceChildren(el("strong", {}, info.title), ...info.rows.map(([name, value]) => el("div", {}, [name, el("b", {}, value)])));
      tip.hidden = false;
      const beside = x(i) + slot / 2 + 6;
      tip.style.left = (beside + tip.offsetWidth <= width ? beside : Math.max(0, x(i) - slot / 2 - 6 - tip.offsetWidth)) + "px";
    };
    const hide = () => { tip.hidden = true; };
    const start = spec.selected >= 0 ? spec.selected : 0;
    const hits = LEADS.map((h, i) => {
      const info = spec.tip(i);
      return svg("rect", {
        class: "hit", x: x(i) - slot / 2, y: box.top, width: slot, height: height - box.top - box.bottom,
        tabindex: i === start ? 0 : -1, role: "button", "aria-label": info.title + ": " + info.rows.map((r) => r.join(" ")).join(", "),
        onpointerenter: () => show(i), onpointerleave: hide, onfocus: () => show(i), onblur: hide,
        onclick: () => spec.pick(i, false),
        onkeydown: (e) => {
          const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
          if (step && hits[i + step]) { e.preventDefault(); hits[i + step].focus(); }
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); spec.pick(i, true); }
        },
      });
    });
    root.append(...hits);
    host.replaceChildren(root, tip);
  }

  const path = (points) => points.map(([px, py], i) => (i ? "L" : "M") + px.toFixed(1) + " " + py.toFixed(1)).join("");

  function line(values, x, y, color, options) {
    const parts = [];
    let run = [];
    values.concat(null).forEach((v, i) => {
      if (known(v)) run.push([x(i), y(v)]);
      else { if (run.length > 1) parts.push(path(run)); run = []; }
    });
    return svg("path", { d: parts.join(""), fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", ...options });
  }

  function band(lows, highs, x, y, color, opacity) {
    const shown = KEYS.map((_, i) => i).filter((i) => known(lows[i]) && known(highs[i]));
    if (shown.length < 2) return null;
    const edge = shown.map((i) => [x(i), y(highs[i])]).concat(shown.slice().reverse().map((i) => [x(i), y(lows[i])]));
    return svg("path", { d: path(edge) + "Z", fill: color, "fill-opacity": opacity });
  }

  const redraws = [];
  function watch(host, draw) {
    let width = host.clientWidth;
    redraws.push(() => { if (host.clientWidth !== width) { width = host.clientWidth; draw(); } });
  }

  /* ---- lookup ---- */

  const LOOKUP = new Map(DATA.lookup.rows.map((row) => {
    const entry = Object.fromEntries(DATA.lookup.columns.map((c, i) => [c, row[i]]));
    return [[entry.scenario, entry.region, entry.window, entry.regime, entry.horizon].join("|"), entry];
  }));
  const lookup = (scenario, region, win, regime) => KEYS.map((k) => LOOKUP.get([scenario, region, win, regime, k].join("|")) || null);
  const has = (scenario, region, win, regime) => lookup(scenario, region, win, regime).some(Boolean);
  const column = (rows, name) => rows.map((r) => (r ? r[name] : null));

  /* ---- estimator ---- */

  function estimator() {
    const state = { region: "NSW1", scenario: "measured", lead: DATA.anchor, win: DATA.peak, regime: "all" };
    const names = { region: "est-region", scenario: "est-scenario", lead: "est-lead", win: "est-window", regime: "est-regime" };
    const options = { region: DATA.regions, scenario: DATA.scenarios, lead: LEADS, win: DATA.windows, regime: DATA.regimes };
    if (!lookup(state.scenario, state.region, state.win, state.regime).some(Boolean)) state.region = DATA.regions[0].key;
    let rows = [];

    Object.keys(names).forEach((field) => {
      choices(byId(names[field]), options[field], state[field]);
      byId(names[field]).addEventListener("change", (e) => { state[field] = e.target.value; render(); });
    });
    const pick = (i, refocus) => {
      state.lead = KEYS[i];
      render();
      if (refocus) byId("est-chart").querySelectorAll(".hit")[i].focus();
    };

    function notes() {
      const region = find(DATA.regions, state.region).name;
      let text = "";
      [...byId(names.regime).options].forEach((o) => { o.disabled = !has(state.scenario, state.region, state.win, o.value); });
      if (!has(state.scenario, state.region, state.win, "all")) {
        text = `${region} has no measured battery in this window. `;
        state.regime = "all";
      } else if (!has(state.scenario, state.region, state.win, state.regime)) {
        const wanted = find(DATA.regimes, state.regime).title.toLowerCase();
        text = state.region === "NEM"
          ? "Price regimes are defined by regional prices, so the mainland total covers all intervals. "
          : `${region} has no ${wanted} intervals in this window, so all intervals are shown. `;
        state.regime = "all";
      }
      byId("est-note").textContent = text + find(DATA.regimes, state.regime).note + " " + find(DATA.scenarios, state.scenario).note;
    }

    function result() {
      const i = KEYS.indexOf(state.lead), row = rows[i], end = rows[LAST];
      byId("est-mean").textContent = row ? mw(row.add_mean_mw, true) + " MW" : "n/a";
      byId("est-sentence").textContent = !row || !end ? "No data for this selection."
        : i === LAST ? `This is the offer applied in dispatch, ${mw(row.q300_mean_mw)} MW on average. Nothing is left to arrive.`
          : `At ${LEADS[i].label}, offers at or below A$300/MWh average ${mw(row.q300_mean_mw)} MW. In dispatch they average ${mw(end.q300_mean_mw)} MW.`;
      const facts = row ? [
        ["Median", mw(row.add_p50_mw, true)],
        ["P25 to P75", `${mw(row.add_p25_mw)} to ${mw(row.add_p75_mw)}`],
        ["P10 to P90", `${mw(row.add_p10_mw)} to ${mw(row.add_p90_mw)}`],
        ["Wave 1 left", mw(row.rem_wave1_mean_mw, true)],
        ["Wave 2 left", mw(row.rem_wave2_mean_mw, true)],
        ["At or below A$100", mw(row.rem_q100_mean_mw, true)],
        ["A$100 to A$300", mw(row.rem_100_300_mean_mw, true)],
        ["Sample", `${plural(row.days, "day")}, ${plural(row.slots, "interval")}`],
      ] : [];
      if (row && known(row.median_pd_rrp)) facts.push(["Median forecast", price(row.median_pd_rrp)], ["Median cleared", price(row.median_actual_rrp)]);
      byId("est-facts").replaceChildren(...facts.flatMap(([name, value]) => [el("dt", {}, name), el("dd", {}, value)]));
    }

    function fan() {
      const c = (name) => column(rows, name), color = state.scenario === "measured" ? COLOR.teal : COLOR.navy;
      const i = KEYS.indexOf(state.lead), mean = c("add_mean_mw");
      byId("est-title").textContent = `${find(DATA.regions, state.region).name}, ${find(DATA.scenarios, state.scenario).title}: MW still to arrive at or below A$300/MWh`;
      legend(byId("est-legend"), [
        { name: "P10 to P90", color, opacity: 0.14 }, { name: "P25 to P75", color, opacity: 0.32 },
        { name: "Mean", color, kind: "line" }, { name: "Median", color: COLOR.ink, kind: "dashed" }]);
      drawChart(byId("est-chart"), {
        label: "MW still to arrive by lead time", selected: i, pick,
        values: [...mean, ...c("add_p10_mw"), ...c("add_p90_mw")],
        tip: (k) => ({ title: LEADS[k].label, rows: rows[k] ? [["Mean", mw(rows[k].add_mean_mw, true)], ["Median", mw(rows[k].add_p50_mw, true)],
          ["P25 to P75", `${mw(rows[k].add_p25_mw)} to ${mw(rows[k].add_p75_mw)}`], ["P10 to P90", `${mw(rows[k].add_p10_mw)} to ${mw(rows[k].add_p90_mw)}`],
          ["Offered now", mw(rows[k].q300_mean_mw)]] : [["No data", ""]] }),
        draw: (x, y) => {
          const nodes = [band(c("add_p10_mw"), c("add_p90_mw"), x, y, color, 0.14), band(c("add_p25_mw"), c("add_p75_mw"), x, y, color, 0.2)];
          if (known(mean[i])) nodes.push(svg("line", { x1: x(i), x2: x(i), y1: 14, y2: y(Math.min(0, mean[i])), stroke: COLOR.slate }));
          nodes.push(line(c("add_p50_mw"), x, y, COLOR.ink, { "stroke-width": 1.5, "stroke-dasharray": "5 4" }), line(mean, x, y, color));
          mean.forEach((v, k) => { if (known(v)) nodes.push(svg("circle", { cx: x(k), cy: y(v), r: k === i ? 6 : 4, fill: color, stroke: "#ffffff", "stroke-width": 2 })); });
          return nodes.filter(Boolean);
        },
      });
    }

    function listing() {
      const columns = ["Lead time", "Offered now", "Mean", "P10", "P25", "P50", "P75", "P90", "Wave 1 left", "Wave 2 left"];
      const fields = ["add_mean_mw", "add_p10_mw", "add_p25_mw", "add_p50_mw", "add_p75_mw", "add_p90_mw", "rem_wave1_mean_mw", "rem_wave2_mean_mw"];
      table(byId("est-table"), columns.map((title, i) => ({ title, num: i > 0 })), LEADS.map((h, i) => ({
        selected: h.key === state.lead, pick: () => pick(i, false),
        cells: [rowButton(h.label, null, h.key === state.lead, () => pick(i, false)), mw(rows[i] && rows[i].q300_mean_mw),
          ...fields.map((f) => mw(rows[i] && rows[i][f], true))],
      })));
    }

    function render() {
      notes();
      rows = lookup(state.scenario, state.region, state.win, state.regime);
      Object.keys(names).forEach((field) => { byId(names[field]).value = state[field]; });
      result();
      fan();
      listing();
    }

    byId("est-csv").addEventListener("click", () => download(
      ["addbacks", state.region, state.scenario, state.win, state.regime, DATA.window.as_of].join("_").toLowerCase() + ".csv",
      DATA.lookup.columns, rows.filter(Boolean).map((r) => DATA.lookup.columns.map((c) => r[c]))));
    watch(byId("est-chart"), fan);
    render();
  }

  /* ---- explorer ---- */

  function explorer() {
    const all = (title) => ({ key: "", title });
    const titles = (map, keep) => Object.entries(map).filter(([key]) => keep(key)).map(([key, title]) => ({ key, title }));
    const state = { mode: "units", search: "", region: "", group: "", status: "", sort: "added", since: DATA.anchor, unit: null, fleet: "NEM", basis: null, scenario: "measured" };
    const regionName = (key) => (find(DATA.regions, key) || { name: key }).name;
    const FLEET = new Map(DATA.fleet.rows.map((row) => [row[0], Object.fromEntries(DATA.fleet.columns.map((c, i) => [c, row[i]]))]));

    const home = (u) => (u.status === "measured" ? "measured" : "central");
    const since = () => KEYS.indexOf(state.since);
    const added = (curve, from) => (curve ? minus(curve.q300[LAST], curve.q300[from]) : null);

    function fleetCurve(region, scenario) {
      const rows = lookup(scenario, region, DATA.peak, "all");
      if (!rows.some(Boolean)) return null;
      const c = (name) => column(rows, name), above = c("above300_mean_mw"), q300 = c("q300_mean_mw");
      return { cap: c("cap_mean_mw"), q100: c("q100_mean_mw"), q300, q1000: c("q1000_mean_mw"), tot: q300.map((v, i) => (known(v) && known(above[i]) ? v + above[i] : null)) };
    }

    const sorts = {
      added: { title: "MW added", by: (u) => -(u.gain === null ? -Infinity : u.gain) },
      share: { title: "Share of rating", by: (u) => -(u.gain === null || !u.mw ? -Infinity : u.gain / u.mw) },
      rated: { title: "Rated MW", by: (u) => -u.mw },
      name: { title: "Name", by: null },
    };
    choices(byId("exp-region"), [all("All regions"), ...DATA.regions.filter((r) => r.key !== "NEM")], "");
    choices(byId("exp-group"), [all("All groups"), ...titles(DATA.groups, (k) => DATA.units.some((u) => u.group === k))], "");
    choices(byId("exp-status"), [all("All statuses"), ...titles(DATA.statuses, (k) => DATA.units.some((u) => u.status === k))], "");
    choices(byId("exp-sort"), Object.entries(sorts).map(([key, s]) => ({ key, title: s.title })), state.sort);
    choices(byId("exp-since"), LEADS.slice(0, LAST), state.since);
    [["exp-region", "region"], ["exp-group", "group"], ["exp-status", "status"], ["exp-sort", "sort"], ["exp-since", "since"]].forEach(([id, field]) =>
      byId(id).addEventListener("change", (e) => { state[field] = e.target.value; render(); }));
    byId("exp-search").addEventListener("input", (e) => { state.search = e.target.value.trim().toLowerCase(); render(); });

    function matches() {
      const from = since();
      const rows = DATA.units.map((u) => ({ ...u, gain: added(u.curves[home(u)], from) })).filter((u) =>
        (!state.region || u.region === state.region) && (!state.group || u.group === state.group) && (!state.status || u.status === state.status)
        && (!state.search || [u.name, u.duid, u.participant].join(" ").toLowerCase().includes(state.search)));
      const by = sorts[state.sort].by;
      return rows.sort((a, b) => (by ? by(a) - by(b) : 0) || a.name.localeCompare(b.name) || a.duid.localeCompare(b.duid));
    }

    function pickUnit(duid) { state.unit = duid; state.basis = null; render(true); }
    function pickFleet(region) { state.fleet = region; render(true); }

    function list(units, focus) {
      const from = LEADS[since()].label;
      const columns = [{ title: state.mode === "units" ? "Battery" : "Fleet" }, { title: "Rated MW", num: true }, { title: "Added", num: true }];
      const rows = state.mode === "units" ? units.map((u) => ({
        selected: u.duid === state.unit, pick: () => pickUnit(u.duid),
        cells: [rowButton(u.name, [u.duid, u.region.replace(/1$/, ""), DATA.groups[u.group] || u.group].join(", ") + (u.status === "measured" ? "" : ", " + DATA.statuses[u.status].toLowerCase()),
          u.duid === state.unit, () => pickUnit(u.duid)), mw(u.mw), mw(u.gain, true)],
      })) : DATA.regions.map((r) => {
        const f = FLEET.get(r.key) || {}, measured = state.scenario === "measured";
        return {
          selected: r.key === state.fleet, pick: () => pickFleet(r.key),
          cells: [rowButton(r.name, plural((measured ? f.measured_units : f.fleet_units) || 0, "battery", "batteries"), r.key === state.fleet, () => pickFleet(r.key)),
            mw(measured ? f.measured_mw : f.fleet_mw), mw(added(fleetCurve(r.key, state.scenario), since()), true)],
        };
      });
      const scroller = byId("exp-list").parentElement, top = scroller.scrollTop;
      table(byId("exp-list"), columns, rows);
      scroller.scrollTop = top;
      if (focus) { const active = byId("exp-list").querySelector('[aria-pressed="true"]'); if (active) active.focus({ preventScroll: true }); }
      const scaled = units.some((u) => u.status !== "measured") ? ", in the Central scenario for batteries outside the measured group" : "";
      byId("exp-count").textContent = state.mode !== "units" ? `Fleet totals. Added is mean MW since ${from}.`
        : units.length ? `${units.length} of ${plural(DATA.units.length, "battery", "batteries")}. Added is mean MW since ${from}${scaled}.`
          : "No battery matches these filters.";
    }

    function unitView(u) {
      const bases = { central: "Central", low: "Low", high: "High", observed: "Observed partial" };
      const usable = Object.keys(bases).filter((b) => u.curves[b]);
      if (!u.curves[state.basis]) state.basis = home(u);
      const badges = [[regionName(u.region)], [DATA.statuses[u.status], u.status], [(u.status === "commissioning" ? "Central: " : "") + (DATA.groups[u.group] || u.group)]];
      if (u.is_default) badges.push(["Default bracket"]);
      let meta = `${mw(u.mw)} MW` + (known(u.mwh) ? `, ${mw(u.mwh)} MWh` : "") + (known(u.hours) ? ` (${mw(u.hours)} hours)` : "") + ".";
      if (known(u.open_share)) meta += ` Available in ${plural(u.open_slots, "peak interval")}, ${Math.round(u.open_share * 100)}% of the window.`;
      if (u.status !== "measured") meta += " " + [u.tier, u.owner_note, u.basis].map((t) => t.replace(/\.$/, "")).filter(Boolean).map((t) => t + ".").join(" ");
      const group = { central: u.assumed_central, low: u.assumed_low, high: u.assumed_high }[state.basis];
      const note = state.basis === "measured" ? ""
        : state.basis === "observed" ? "The unit's own offers, averaged over the peak intervals in which it was available."
          : u.status === "provisional" ? `Scaled from its own group, ${DATA.groups[group]}, in all three scenarios.`
            : `Scaled from the ${DATA.groups[group]} group (${group}).`;
      return {
        name: `${u.name} (${u.duid})`, badges, meta: meta.trim(), note, curve: u.curves[state.basis],
        choices: usable.length ? usable.map((key) => ({ key, title: bases[key] })) : [], chosen: state.basis,
        choose: (key) => { state.basis = key; render(); }, file: [u.duid, state.basis],
        basis: state.basis === "measured" ? "Measured" : bases[state.basis],
      };
    }

    function fleetView(region) {
      const f = FLEET.get(region) || {}, chosen = find(DATA.scenarios, state.scenario);
      return {
        name: regionName(region), badges: [[plural(f.measured_units || 0, "measured battery", "measured batteries")], [`${f.scaled_units || 0} scaled`]],
        meta: `${mw(f.measured_mw)} MW measured and ${mw(f.scaled_mw)} MW commissioning or provisional.`, note: chosen.note,
        curve: fleetCurve(region, state.scenario), choices: DATA.scenarios, chosen: state.scenario,
        choose: (key) => { state.scenario = key; render(); }, file: [region, state.scenario], basis: chosen.title,
      };
    }

    function stack(view) {
      const c = view.curve, from = since();
      legend(byId("exp-legend"), [...TIERS, { name: "Declared availability", color: COLOR.ink, kind: "dashed" }]);
      byId("exp-title").textContent = c ? `${view.basis}: ${mw(added(c, from), true)} MW at or below A$300/MWh since ${LEADS[from].label}` : view.basis;
      drawChart(byId("exp-chart"), {
        label: "Mean MW offered by price tier and lead time", selected: from, values: c ? [...c.cap, ...c.tot] : [],
        pick: (i, refocus) => {
          if (i < LAST) { state.since = KEYS[i]; byId("exp-since").value = state.since; render(); }
          if (refocus) byId("exp-chart").querySelectorAll(".hit")[i].focus();
        },
        tip: (i) => ({ title: LEADS[i].label, rows: [["Declared availability", mw(c.cap[i])], ...TIERS.slice().reverse().map((t) => [t.name, mw(t.value(c, i))]), ["All at or below A$300", mw(c.q300[i])]] }),
        draw: (x, y, slot) => {
          const nodes = [], wide = Math.min(slot * 0.72, 46);
          KEYS.forEach((_, i) => {
            let base = 0;
            TIERS.forEach((t) => {
              const v = t.value(c, i);
              if (!known(v) || v <= 0) return;
              const top = y(base + v), size = y(base) - top;
              nodes.push(svg("rect", { x: x(i) - wide / 2, y: top, width: wide, height: Math.max(size - (size > 3 ? 1.5 : 0), 0.5), fill: t.color }));
              base += v;
            });
          });
          nodes.push(line(c.cap, x, y, COLOR.ink, { "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
          return nodes;
        },
      });
    }

    const detailRows = (c) => LEADS.map((h, i) => [c.cap[i], ...TIERS.map((t) => t.value(c, i)), c.q300[i], minus(c.q300[LAST], c.q300[i])]);

    function detail(view) {
      byId("exp-name").textContent = view.name;
      byId("exp-badges").replaceChildren(...view.badges.map(([text, kind]) => el("span", { class: "badge" + (kind ? " badge-" + kind : "") }, text)));
      byId("exp-meta").textContent = view.meta;
      byId("exp-note").textContent = view.note;
      segmented(byId("exp-basis"), view.choices, view.chosen, view.choose);
      stack(view);
      const columns = ["Lead time", "Available", ...TIERS.map((t) => t.name), "At or below A$300", "Still to arrive"];
      const rows = view.curve ? detailRows(view.curve) : [];
      table(byId("exp-table"), columns.map((title, i) => ({ title, num: i > 0 })), rows.map((row, i) => ({
        selected: i === since(), cells: [LEADS[i].label, ...row.map((v, k) => mw(v, k === row.length - 1))] })));
      byId("exp-csv").disabled = !rows.length;
    }

    let current = null;
    function render(focus) {
      const units = matches(), byUnit = state.mode === "units";
      if (byUnit && !units.some((u) => u.duid === state.unit) && units.length) { state.unit = units[0].duid; state.basis = null; }
      segmented(byId("exp-mode"), [{ key: "units", title: "Batteries" }, { key: "fleet", title: "Regions" }], state.mode, (mode) => { state.mode = mode; render(); });
      byId("exp-controls").querySelectorAll("[data-units]").forEach((label) => { label.hidden = !byUnit; });
      list(units, focus);
      const unit = units.find((u) => u.duid === state.unit);
      current = byUnit ? (unit ? unitView(unit) : null) : fleetView(state.fleet);
      byId("exp-detail").hidden = !current;
      if (current) detail(current);
    }

    byId("exp-csv").addEventListener("click", () => {
      if (!current || !current.curve) return;
      const c = current.curve, name = current.file.concat(DATA.window.as_of).join("_").toLowerCase() + ".csv";
      download(name, ["name", "basis", "horizon", "availability_mw", "le_100_mw", "from_100_to_300_mw", "from_300_to_1000_mw", "above_1000_mw", "le_300_mw", "still_to_arrive_mw"],
        detailRows(c).map((row, i) => [current.name, current.basis, KEYS[i], ...row.map((v) => (known(v) ? Math.round(v * 1000) / 1000 : null))]));
    });
    watch(byId("exp-chart"), () => { if (current) stack(current); });
    render();
  }

  /* ---- section navigation ---- */

  function navigation() {
    const links = new Map([...document.querySelectorAll(".contents a")].map((a) => [a.hash.slice(1), a]));
    const targets = [...links.keys()].map(byId).filter(Boolean);
    const mark = () => {
      let active = null;
      targets.forEach((t) => { if (t.getBoundingClientRect().top < 120) active = t.id; });
      links.forEach((a, id) => { if (id === active) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
    };
    let queued = false;
    window.addEventListener("scroll", () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; mark(); });
    }, { passive: true });
    mark();
  }

  estimator();
  explorer();
  navigation();
  window.addEventListener("resize", () => redraws.forEach((redraw) => redraw()));
})();
