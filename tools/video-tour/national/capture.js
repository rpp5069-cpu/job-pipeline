// Captures one still per beat from the dashboard snapshot (work/site, extracted from the pinned gh-pages commit).
//   node capture.js                 all chapters
//   node capture.js map skills      only these chapters' stills (the page still goes through every earlier step,
//                                   because filters set in one chapter carry into the next)
// The page is served at its live URL, with Plotly, fonts and map shapes from node_modules, so nothing leaves the machine.
//
// Beat actions (script.json "do" lists, run in order):
//   top                    scroll to the top            scroll:<css>     bring an element into view
//   click:<css>            click it                     open:<css>       open a <details> element
//   domain:<ALL|CS|...>    press a Domain button        state:<XX>       click a state's hexagon
//   type:<css>=<text>      type into a box              pick:<company|location|skill>  pick the first suggestion
//   spot:<skill>           open the Top skills spotlight for a skill (the top skill if it isn't in the chart)
//   hl:<spec>              the part to spotlight (see rectOf below); "card:<name>" instead makes a title or end card
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const KIT = __dirname, WORK = process.env.TOUR_WORK || path.join(KIT, 'work'), NM = path.join(KIT, 'node_modules');
const SITE = path.join(WORK, 'site'), OUT = path.join(WORK, 'stills');
const BASE = 'https://rpp5069-cpu.github.io/job-pipeline/';
const VW = 1280, VH = 720;
const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.woff2': 'font/woff2' };
const fontCss = [300, 400, 500, 600, 700].map(w => `@font-face{font-family:'DM Sans';font-style:normal;font-weight:${w};font-display:block;src:url(https://fonts.gstatic.com/dm-sans-${w}.woff2) format('woff2')}`).join('\n');
const script = JSON.parse(fs.readFileSync(path.join(KIT, 'script.json'), 'utf8'));
const only = process.argv.slice(2);

const PAGE_HELPERS = () => {
  const $ = s => document.querySelector(s);
  window.__T = {
    rectOf(spec) {
      const [kind, ...rest] = spec.split(':'); const arg = rest.join(':');
      const R = e => e && e.getBoundingClientRect();
      const union = els => { els = els.filter(Boolean).map(R).filter(r => r.width && r.height); if (!els.length) return null;
        return { left: Math.min(...els.map(r => r.left)), top: Math.min(...els.map(r => r.top)), right: Math.max(...els.map(r => r.right)), bottom: Math.max(...els.map(r => r.bottom)) }; };
      const plot = s => $(s) && ($(s).querySelector('.main-svg') ? $(s) : $(s));
      const inPlot = (s, sel) => { const p = plot(s); return p && (p.querySelector(sel) || p); };
      const table = s => $(s) && ($(s).tagName === 'TABLE' ? $(s) : $(s).querySelector('table'));
      switch (kind) {
        case 'card': return R($(arg) && $(arg).closest('.chart-card, .kpi-card'));
        case 'lab': return R($(arg) && $(arg).closest('label'));
        case 'par': return R($(arg) && $(arg).parentElement);
        case 'hexg': return R(document.getElementById('hex-txt-' + arg) && document.getElementById('hex-txt-' + arg).parentElement);
        case 'navlink': return R([...document.querySelectorAll('nav.site-nav a')].find(a => a.textContent.trim().startsWith(arg)));
        case 'plotarea': return R(inPlot(arg, '.nsewdrag'));
        case 'ylabels': return R(inPlot(arg, '.yaxislayer-above'));
        case 'xlabels': return R(inPlot(arg, '.xaxislayer-above'));
        case 'legend': return R(inPlot(arg, '.legend'));
        case 'colorbar': return R(inPlot(arg, '.colorbar'));
        case 'hint': return R($(arg) && $(arg).closest('.kpi-card').querySelector('.hint'));
        case 'col': case 'lastcol': {
          const [tsel, head] = kind === 'col' ? [arg.slice(0, arg.lastIndexOf(':')), arg.slice(arg.lastIndexOf(':') + 1)] : [arg, null];
          const tb = table(tsel); if (!tb) return R($(tsel));
          const ths = [...tb.querySelectorAll('thead th')];
          const i = head == null ? ths.length - 1 : ths.findIndex(t => t.textContent.trim().toLowerCase().startsWith(head.toLowerCase()));
          if (i < 0) return R(tb);
          return union([ths[i], ...[...tb.querySelectorAll('tbody tr')].slice(0, 12).map(tr => tr.children[i])]);
        }
        default: return union([...document.querySelectorAll(spec)]);
      }
    },
    filters() {
      const dom = $('#domain-toggle .toggle-btn.active'), cnt = $('#geo-filter-count');
      return { domain: dom ? dom.textContent.trim() : 'All', count: $('#result-count').textContent.trim(), total: $('#result-total').textContent.trim(),
               states: cnt && !/^All/.test(cnt.textContent.trim()) ? [...document.querySelectorAll('#af-chips .af-chip')].map(c => c.textContent.replace('×', '').trim()).find(t => /^States/.test(t)) || '' : '' };
    }
  };
};

(async () => {
  const page_file = JSON.parse(fs.readFileSync(path.join(KIT, 'config.json'))).page.file;
  if (!fs.existsSync(path.join(SITE, page_file))) throw new Error('work/site is missing: run setup (see README)');
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => { try { localStorage.clear(); } catch (e) {} });
  await ctx.route('**/*', async route => {
    const u = new URL(route.request().url());
    const file = f => route.fulfill({ status: 200, headers: { 'content-type': MIME[path.extname(f)] || 'application/octet-stream', 'access-control-allow-origin': '*' }, body: fs.readFileSync(f) });
    if (u.host === 'rpp5069-cpu.github.io') {
      const f = path.join(SITE, decodeURIComponent(u.pathname.replace(/^\/job-pipeline\/?/, '')) || 'index.html');
      return fs.existsSync(f) && fs.statSync(f).isFile() ? file(f) : route.fulfill({ status: 404, body: 'not found' });
    }
    if (u.host === 'cdn.jsdelivr.net' && /plotly/.test(u.pathname)) return file(path.join(NM, 'plotly.js-dist-min/plotly.min.js'));
    if (u.host === 'fonts.googleapis.com') return route.fulfill({ status: 200, headers: { 'content-type': 'text/css' }, body: fontCss });
    if (u.host === 'fonts.gstatic.com') return file(path.join(NM, `@fontsource/dm-sans/files/dm-sans-latin-${u.pathname.match(/(\d00)/)[1]}-normal.woff2`));
    if (u.host === 'cdn.plot.ly') { const f = path.join(NM, 'sane-topojson/dist', path.basename(u.pathname)); if (fs.existsSync(f)) return file(f); }
    return route.abort();
  });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.log('PAGE ERROR', e.message));
  await page.goto(BASE + page_file);
  await page.waitForFunction(() => getComputedStyle(document.getElementById('dashboard')).display !== 'none' && +document.getElementById('result-count').textContent.replace(/,/g, '') > 0
    && document.querySelector('#chart-heatmap .main-svg') && !document.getElementById('city-map-panel').hidden && document.querySelector('#city-map .main-svg'), null, { timeout: 120000 });
  await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(2000);
  await page.evaluate(PAGE_HELPERS);

  const act = async a => {
    const [k, ...r] = a.split(':'); const v = r.join(':');
    if (k === 'top') await page.evaluate(() => window.scrollTo(0, 0));
    else if (k === 'click') { await page.evaluate(s => document.querySelector(s).click(), v); await page.waitForTimeout(900); }
    else if (k === 'open') { await page.evaluate(s => { document.querySelector(s).open = true; }, v); await page.waitForTimeout(300); }
    else if (k === 'domain') { await page.click(`#domain-toggle [data-val="${v}"]`); await page.waitForTimeout(1200); }
    else if (k === 'state') { await page.evaluate(s => document.getElementById('hex-txt-' + s).parentElement.dispatchEvent(new MouseEvent('click', { bubbles: true })), v); await page.waitForTimeout(1500); }
    else if (k === 'type') { const i = v.indexOf('='); await page.fill(v.slice(0, i), ''); await page.focus(v.slice(0, i)); await page.keyboard.type(v.slice(i + 1), { delay: 40 }); await page.waitForTimeout(500); }
    else if (k === 'pick') { await page.click(`#lf-${v}-list li[role=option]`); await page.waitForTimeout(400); }
    else if (k === 'spot') { await page.evaluate(want => { const gd = document.getElementById('chart-skills'); const ys = gd.data[0].y || [];
        gd.emit('plotly_click', { points: [{ y: ys.indexOf(want) !== -1 ? want : ys[ys.length - 1] }] }); }, v); await page.waitForTimeout(1200); }
    else if (k === 'scroll') { await page.evaluate(s => { const e = document.querySelector(s); const f = document.querySelector('.filter-sticky').getBoundingClientRect().height;
        window.scrollTo(0, Math.max(0, e.getBoundingClientRect().top + window.scrollY - f - 20)); }, v); await page.waitForTimeout(500); }
    else throw new Error('unknown action ' + a);
  };
  const meta = fs.existsSync(path.join(OUT, 'meta.json')) && only.length ? JSON.parse(fs.readFileSync(path.join(OUT, 'meta.json'))) : {};
  for (const ln of script.lines) {
    const want = !only.length || only.includes(ln.chapter);
    for (let bi = 0; bi < ln.beats.length; bi++) {
      const acts = ln.beats[bi].do, id = `${ln.id}__b${bi}`;
      if (acts[0].startsWith('card:')) { meta[id] = { id, card: acts[0].slice(5) }; continue; }
      let hl = null;
      for (const a of acts) { if (a.startsWith('hl:')) hl = a.slice(3); else await act(a); }
      if (!want) continue;
      await page.waitForTimeout(500);
      await page.mouse.move(1279, 700);   // no hover labels
      let rect = null;   // keep the highlighted element in view and out from under the sticky filter bar
      for (let k = 0; hl && k < 3; k++) {
        const r = await page.evaluate(s => { const rr = __T.rectOf(s); if (!rr) return null; const bar = document.querySelector('.filter-sticky');
          const b = bar.getBoundingClientRect(); const e = s.split(':').length === 1 && document.querySelector(s);
          const inside = (e && bar.contains(e)) || /^(\.filter-sticky|\.af-chip|#af-|#domain-toggle|#source-select|#keyword-input|#tier-|lab:#tier|\.check-group|\.date-range|#date-|\.filter-count|#result-)/.test(s);
          return { rr, fb: inside || b.top > 5 ? 0 : b.bottom }; }, hl);
        if (!r) break; rect = r.rr;
        const minTop = r.fb + 14, maxBottom = VH - 6; let dy = 0;
        if (rect.top < minTop) dy = rect.top - minTop - 6;
        else if (rect.bottom > maxBottom) dy = Math.min(rect.bottom - maxBottom + 6, rect.top - minTop - 6);
        if (Math.abs(dy) < 2) break;
        await page.evaluate(d => window.scrollBy(0, d), dy); await page.waitForTimeout(400);
      }
      if (hl && !rect) console.log('\nWARN nothing to highlight', id, hl);
      if (rect) await page.evaluate(r => {   // the tour's spotlight: yellow outline, page dimmed around it
        const d = document.createElement('div'); d.id = '__spot'; const p = 6, top = Math.max(2, r.top - p), bottom = Math.min(innerHeight - 2, r.bottom + p);
        const left = Math.max(2, r.left - p), right = Math.min(innerWidth - 2, r.right + p);   // full-width parts stay inside the frame
        Object.assign(d.style, { position: 'fixed', left: left + 'px', top: top + 'px', width: (right - left) + 'px', height: (bottom - top) + 'px',
          border: '3px solid #F9BE00', borderRadius: '8px', boxShadow: '0 0 0 9999px rgba(0,2,10,0.46)', zIndex: 99999, pointerEvents: 'none', boxSizing: 'border-box' });
        document.body.appendChild(d);
      }, rect);
      await page.screenshot({ path: path.join(OUT, id + '.png') });
      await page.evaluate(() => { const d = document.getElementById('__spot'); if (d) d.remove(); });
      meta[id] = { id, hl, filters: await page.evaluate(() => __T.filters()) };
      process.stdout.write('.');
    }
  }
  fs.writeFileSync(path.join(OUT, 'meta.json'), JSON.stringify(meta, null, 1));
  await browser.close();
  console.log('\ncaptured', Object.keys(meta).length, 'beats');
})().catch(e => { console.error(e); process.exit(1); });
