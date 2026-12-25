// Checks the tour player on the national dashboard at desktop and phone widths.
//   node verify_player.js                       the working copy (serves the repository root locally)
//   node verify_player.js --url <page url>      a deployed page, e.g. https://rpp5069-cpu.github.io/job-pipeline/dashboard.html
// Needs a browser that plays H.264 (set CHROME_PATH to Google Chrome; Playwright's own Chromium can't play MP4).
// Checks: each section with a chapter has a "Watch video" button; the Map button opens the tour at its chapter;
// the player and the MP4 download link point at dashboard-walkthrough.mp4 with the length in baseline_timeline.json;
// video and audio play; the caption on screen is the script's line; the date beside the player.
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const KIT = __dirname, ROOT = path.resolve(KIT, '..', '..', '..');
const cfg = JSON.parse(fs.readFileSync(path.join(KIT, 'config.json')));
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, cfg.baseline.timeline)));
const urlArg = process.argv.indexOf('--url') >= 0 ? process.argv[process.argv.indexOf('--url') + 1] : null;
const NM = path.join(KIT, 'node_modules');
const PART = 'map', PART_NAME = 'Map';

(async () => {
  let server, pageUrl = urlArg;
  if (!pageUrl) {
    // Lay the working copy's page and tour files over the snapshot site (work/site, from setup.py), as the deploy does,
    // and serve it (http-server answers Range requests, which seeking in the video needs).
    const site = path.join(KIT, 'work', 'site'), stage = path.join(KIT, 'work', 'verify-site');
    if (!fs.existsSync(path.join(site, cfg.page.file))) throw new Error('work/site is missing: run python setup.py');
    fs.rmSync(stage, { recursive: true, force: true }); fs.cpSync(site, stage, { recursive: true });
    fs.copyFileSync(path.join(ROOT, cfg.page.source), path.join(stage, cfg.page.file));
    for (const f of fs.readdirSync(path.join(ROOT, 'dashboard', 'media'))) fs.copyFileSync(path.join(ROOT, 'dashboard', 'media', f), path.join(stage, 'dashboard', 'media', f));
    const { createServer } = require('http-server'); server = createServer({ root: stage, cache: -1, showDir: false, silent: true });
    await new Promise(r => server.listen(0, '127.0.0.1', r)); pageUrl = `http://127.0.0.1:${server.server.address().port}/${cfg.page.file}`;
  }
  const chapters = {};
  for (const l of tl.lines) if (!(l.chapter in chapters)) chapters[l.chapter] = l.chapter === 'intro' ? 0 : +(l.start - cfg.timing.chapter_lead_s).toFixed(2);
  const sections = Object.keys(chapters).filter(k => k !== 'intro' && k !== 'end');
  const fails = [];
  const ok = (c, m) => { if (!c) fails.push(m); console.log((c ? '  pass ' : '  FAIL ') + m); };
  for (const [name, opts] of [['desktop', { viewport: { width: 1366, height: 800 } }], ['phone', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 }]]) {
    console.log(name, pageUrl);
    const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
    const ctx = await browser.newContext(opts);
    if (!urlArg) await ctx.route(/cdn\.jsdelivr\.net\/npm\/plotly/, r => r.fulfill({ body: fs.readFileSync(path.join(NM, 'plotly.js-dist-min/plotly.min.js')), contentType: 'application/javascript' }));
    const page = await ctx.newPage();
    await page.goto(pageUrl);
    await page.waitForFunction(() => +document.getElementById('result-count').textContent.replace(/,/g, '') > 0, null, { timeout: 90000 });
    const watch = await page.$$eval('[data-video]', ts => [...new Set(ts.filter(t => t.querySelector('.vt-watch')).map(t => t.dataset.video))]);
    const missing = sections.filter(k => !['intro', 'filters', 'summary'].includes(k) && !watch.includes(k));
    ok(!missing.length, 'Watch video button beside every section that has one: ' + watch.join(', ') + (missing.length ? ' (missing ' + missing.join(', ') + ')' : ''));
    await page.evaluate(p => document.querySelector(`[data-video="${p}"] .vt-watch`).click(), PART);
    await page.waitForFunction(() => { const v = document.getElementById('vt-video'); return v.readyState >= 2 && !v.paused && v.currentTime > 1; }, null, { timeout: 30000 }).catch(() => {});
    await page.evaluate(() => { const v = document.getElementById('vt-video'); v.muted = false; v.textTracks[0].mode = 'showing'; });
    await page.waitForTimeout(2500);
    const r = await page.evaluate(() => { const v = document.getElementById('vt-video'), c = v.textTracks[0].activeCues;
      return { src: v.currentSrc, dl: document.getElementById('vt-link').href, t: v.currentTime, paused: v.paused, dur: v.duration,
               cue: c && c[0] ? c[0].text : null, note: document.querySelector('.vt-note').textContent, cur: (document.querySelector('#vt-chapters [aria-current="true"]') || {}).textContent }; });
    const want = chapters[PART], first = tl.lines.find(l => l.chapter === PART);
    ok(/dashboard-walkthrough\.mp4$/.test(r.src) && r.dl === r.src, 'player and download use ' + r.src.split('/').slice(-3).join('/'));
    ok(Math.abs(r.dur - tl.total) < 0.1, `MP4 length ${r.dur.toFixed(2)} s (expected ${tl.total})`);
    ok(r.t > want && r.t < want + 6 && !r.paused, `${PART_NAME} button starts at ${want} s and plays (now ${r.t.toFixed(2)} s)`);
    ok(r.cur === PART_NAME, 'chapter shown as current: ' + r.cur);
    ok(r.cue === first.caption, 'caption on screen: ' + r.cue);
    ok(r.note.includes(cfg.tour_date), 'date beside the player: ' + r.note);
    await page.evaluate(() => { const v = document.getElementById('vt-video'); v.currentTime = 66; });
    await page.waitForTimeout(3000);
    const a = await page.evaluate(() => { const v = document.getElementById('vt-video'); return { bytes: v.webkitAudioDecodedByteCount, t: v.currentTime }; });
    ok(a.bytes > 0 && a.t > 66.5, `audio decoded (${a.bytes} bytes) and playback moving (${a.t.toFixed(2)} s)`);
    await page.screenshot({ path: path.join(KIT, 'work', `verify-${name}.png`) }).catch(() => {});
    await page.click('#vt-close'); await page.evaluate(() => window.scrollTo(0, 0)); await page.click('#watch-tour'); await page.waitForTimeout(2000);
    const h = await page.evaluate(() => document.getElementById('vt-video').currentTime);
    ok(h < 4, `header button starts at the beginning (${h.toFixed(2)} s)`);
    await browser.close();
  }
  if (server) server.close();
  console.log(fails.length ? `${fails.length} check(s) failed` : 'all checks passed');
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
