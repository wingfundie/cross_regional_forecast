// Offline Playwright QA for Flagship v2: NEM_Congestion_Drivers_and_SRA_Attribution_v2.html
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createRequire} = require('node:module');

const modules = process.argv[2] || path.join(process.env.USERPROFILE, '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const {chromium} = createRequire(path.join(modules, '_qa_resolver.cjs'))('playwright');
const root = __dirname;
const qa = path.join(root, 'qa');
fs.mkdirSync(qa, {recursive: true});
const assert = (v, m) => { if (!v) throw new Error(m); };

(async () => {
  const htmlPath = path.join(root, 'NEM_Congestion_Drivers_and_SRA_Attribution_v2.html');
  const htmlBytes = fs.statSync(htmlPath).size;
  assert(htmlBytes < 8 * 1024 * 1024, 'HTML exceeds 8 MB budget: ' + (htmlBytes / 1048576).toFixed(2) + ' MB');

  const browser = await chromium.launch({headless: true});
  const page = await browser.newPage({viewport: {width: 1440, height: 1100}});
  page.setDefaultTimeout(120000);
  const errors = [], requests = [];
  page.on('pageerror', e => { console.error('[PAGEERROR]', e.message); errors.push(e.message); });
  page.on('console', m => { if (m.type() === 'error') { console.error('[CONSOLE]', m.text()); errors.push(m.text()); } });
  await page.route(/^https?:/, r => { requests.push(r.request().url()); r.abort(); });

  await page.goto(pathToFileURL(htmlPath).href, {waitUntil: 'load'});
  await page.waitForSelector('html.ready', {timeout: 60000});
  await page.addStyleTag({content: 'html{scroll-behavior:auto!important}*{animation:none!important;transition:none!important}'});

  const integrity = await page.evaluate(() => {
    const ids = [...document.querySelectorAll('[id]')].map(e => e.id);
    const missing = [...document.querySelectorAll('a[href^="#"]')].map(e => e.getAttribute('href').slice(1)).filter(id => id && !document.getElementById(id));
    let maxConsecFigs = 0;
    document.querySelectorAll('.chapter-content').forEach(cc => {
      let run = 0;
      for (const ch of cc.children) {
        if (ch.tagName === 'FIGURE') { run += 1; maxConsecFigs = Math.max(maxConsecFigs, run); } else { run = 0; }
      }
    });
    const text = document.querySelector('.research-body').innerText;
    return {
      duplicates: [...new Set(ids.filter((id, i) => ids.indexOf(id) !== i))],
      missing,
      charts: document.querySelectorAll('.js-plotly-plot').length,
      diagrams: document.querySelectorAll('.mechanism-panel').length,
      directories: document.querySelectorAll('.dir-widget tbody tr').length,
      katex: document.querySelectorAll('.research-body .katex').length,
      katexErrors: document.querySelectorAll('.katex-error').length,
      rawDisplayMath: (text.match(/\$\$/g) || []).length,
      rawPlaceholders: (document.body.innerHTML.match(/\{\{[a-zA-Z0-9_:]+\}\}/g) || []).length,
      pngCount: document.querySelectorAll('img').length,
      maxConsecFigs,
      overflow: document.documentElement.scrollWidth > innerWidth,
      deRows: document.querySelectorAll('#de-table tbody tr').length,
      rlOptions: document.querySelectorAll('#rl-episode option').length,
    };
  });

  assert(!integrity.duplicates.length, 'duplicate ids: ' + integrity.duplicates);
  assert(!integrity.missing.length, 'missing anchors: ' + integrity.missing);
  assert(integrity.charts >= 18, 'expected >= 18 Plotly plots (14 exhibits + 4 lab panels), got ' + integrity.charts);
  assert(integrity.diagrams === 3, 'expected 3 diagrams, got ' + integrity.diagrams);
  assert(integrity.directories >= 20, 'directory rows: ' + integrity.directories);
  assert(integrity.katex >= 12 && !integrity.katexErrors, 'katex: ' + integrity.katex + ' errors: ' + integrity.katexErrors);
  assert(!integrity.rawDisplayMath, 'raw $$ found');
  assert(!integrity.rawPlaceholders, 'unfilled placeholders found');
  assert(integrity.pngCount === 0, 'unexpected static <img> tags: ' + integrity.pngCount);
  assert(integrity.maxConsecFigs <= 2, 'consecutive figures: ' + integrity.maxConsecFigs);
  assert(!integrity.overflow, 'desktop horizontal overflow');
  assert(integrity.deRows >= 20, 'driver explorer rows: ' + integrity.deRows);
  assert(integrity.rlOptions >= 16, 'replay lab episodes: ' + integrity.rlOptions);

  // Test interactive controls on Lab 1 and Lab 2
  await page.selectOption('#de-border', 'Northern Border');
  await page.selectOption('#de-metric', 'spread_aud');
  await page.waitForTimeout(250);
  const lab1Filtered = await page.evaluate(() => document.querySelectorAll('#de-table tbody tr').length);
  assert(lab1Filtered >= 10 && lab1Filtered <= 45, 'Lab 1 filter failed: ' + lab1Filtered);
  await page.selectOption('#de-border', 'ALL');
  await page.selectOption('#de-metric', 'bind_pp');

  await page.selectOption('#rl-border', 'Central Spine');
  await page.waitForTimeout(300);
  const lab2Filtered = await page.evaluate(() => document.querySelectorAll('#rl-episode option').length);
  assert(lab2Filtered >= 3 && lab2Filtered <= 6, 'Lab 2 border filter failed: ' + lab2Filtered);
  await page.selectOption('#rl-border', 'ALL');
  await page.waitForTimeout(300);

  const shot = async (sel, file) => {
    const loc = page.locator(sel).first();
    await loc.evaluate(el => el.scrollIntoView({block: 'start'}));
    await page.waitForTimeout(300);
    await page.screenshot({path: path.join(qa, file)});
  };
  await page.screenshot({path: path.join(qa, 'desktop_hero.png')});
  await shot('#fig-d1-topology', 'desktop_topology.png');
  await shot('#fig-e03', 'desktop_driver_matrix.png');
  await shot('#driverExplorer', 'desktop_lab1_explorer.png');
  await shot('#replayLab', 'desktop_lab2_replays.png');

  await page.setViewportSize({width: 390, height: 844});
  await page.waitForTimeout(450);
  const mob = await page.evaluate(() => ({width: innerWidth, scroll: document.documentElement.scrollWidth}));
  assert(mob.scroll <= mob.width, 'mobile overflow ' + JSON.stringify(mob));
  await shot('#top', 'mobile_hero.png');

  assert(!errors.length, 'browser errors: ' + errors.join('; '));
  assert(!requests.length, 'external requests: ' + requests.join('; '));
  const res = {
    passed: true,
    html_mb: Number((htmlBytes / 1048576).toFixed(2)),
    integrity,
    lab_checks: {lab1Filtered, lab2Filtered},
    mobile: mob,
  };
  fs.writeFileSync(path.join(qa, 'browser_checks.json'), JSON.stringify(res, null, 2));
  console.log(JSON.stringify(res, null, 2));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
