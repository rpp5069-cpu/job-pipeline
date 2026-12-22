// Captures one still per beat from the dashboard snapshot (work/site, extracted from the pinned gh-pages commit).
//   node capture.js                 all chapters
//   node capture.js levels skills   only these chapters' stills (the page still goes through every earlier step,
//                                   because filters set in one chapter carry into the next)
// The page is served at its live URL, with Plotly, fonts and map shapes from node_modules, so nothing leaves the machine.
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
    card(el) { return el && (el.closest('.card') || el); },
    btnIn(root, re) { return [...(root || document).querySelectorAll('button,.btn')].find(b => re.test(b.textContent.trim())); },
    rectOf(spec) {
      const [kind, ...rest] = spec.split(':'); const arg = rest.join(':');
      const R = e => e && e.getBoundingClientRect();
      const union = els => { els = els.filter(Boolean).map(R).filter(r => r.width && r.height); if (!els.length) return null;
        return { left: Math.min(...els.map(r => r.left)), top: Math.min(...els.map(r => r.top)), right: Math.max(...els.map(r => r.right)), bottom: Math.max(...els.map(r => r.bottom)) }; };
      const plot = id => $(id) && ($(id).querySelector('.js-plotly-plot') || $(id));
      switch (kind) {
        case 'card': return R(this.card($(arg)));
        case 'tablebtn': return R(this.btnIn(this.card($(arg)), /^Table$/));
        case 'csvbtn': return R(this.btnIn(this.card($(arg)), /Download CSV/));
        case 'tablebtns': return union([...document.querySelectorAll('#p-overview .card')].map(c => this.btnIn(c, /^Table$/)));
        case 'plot': return R(plot(arg));
        case 'plotarea': return R(plot(arg).querySelector('.nsewdrag') || plot(arg));
        case 'ylabels': return R(plot(arg).querySelector('.yaxislayer-above') || plot(arg));
        case 'xtitle': return R(plot(arg).querySelector('.g-xtitle') || plot(arg));
        case 'legend': return R(plot(arg).querySelector('.legend') || plot(arg));
        case 'colorbar': return R(plot(arg).querySelector('.colorbar') || plot(arg));
        case 'firstdot': { const pts = [...plot(arg).querySelectorAll('.scatterlayer .point')]; const r = R(pts.sort((a, b) => R(a).top - R(b).top)[0]); return r && { left: r.left - 8, top: r.top - 8, right: r.right + 8, bottom: r.bottom + 8 }; }
        case 'firstrow': { const t = [...plot(arg).querySelectorAll('.yaxislayer-above text')].sort((a, b) => R(a).top - R(b).top)[0]; const pa = R(plot(arg).querySelector('.nsewdrag')); const r = R(t); return r && { left: r.left - 4, top: r.top - 6, right: pa.right, bottom: r.bottom + 6 }; }
        case 'firstbox': return R([...plot(arg).querySelectorAll('.boxlayer path.box')].sort((a, c) => R(a).top - R(c).top)[0]);
        case 'firstcell': { const r = R([...plot(arg).querySelectorAll('.textpoint, .hm text, text.textpoint')][0]); return r && { left: r.left - 14, top: r.top - 10, right: r.right + 14, bottom: r.bottom + 10 }; }
        case 'col': { const [tid, head] = arg.split(':'); const tb = $(tid) && $(tid).querySelector('table'); if (!tb) return R($(tid)); const ths = [...tb.querySelectorAll('thead th')];
          const i = ths.findIndex(t => t.textContent.trim().toLowerCase().startsWith(head.toLowerCase())); if (i < 0) return R(tb);
          return union([ths[i], ...[...tb.querySelectorAll('tbody tr')].slice(0, 10).map(tr => tr.children[i])]); }
        case 'county': return R([...document.querySelectorAll('#f-counties label')].find(l => l.textContent.trim() === arg));
        case 'counts': return R($('#lv-note'));
        case 'lastkpi': { const k = $('#kpis'); return R(k && k.lastElementChild); }
        case 'guidebtn': return R($(`#p-${arg} [data-guide]`));
        case 'listenbtn': return R($(`#p-${arg} [data-listen]`) || $(`#p-${arg} [data-guide]`));
        case 'copylink': return R(this.btnIn(document, /Copy link/));
        case 'skillkind': return union([...document.querySelectorAll('#p-skills button')].filter(x => /Technical|O\*NET|Both/i.test(x.textContent))) || R($('#skills-chart'));
        case 'btypes': return union([...document.querySelectorAll('#p-breakdown button')].filter(x => /Sunburst|Treemap|Icicle/i.test(x.textContent)));
        case 'thead': return R($(arg + ' thead'));
        case 'firsttitle': return R($(arg + ' tbody tr a'));
        default: return R($(spec));
      }
    },
    filters() {
      const sel = id => { const s = $(id); return s ? s.options[s.selectedIndex].text : ''; };
      const counties = [...document.querySelectorAll('#f-counties input[type=checkbox]')].filter(c => c.checked).map(c => c.parentElement.textContent.trim());
      return { source: sel('#f-source'), window: sel('#f-window'), field: sel('#f-field'), skill: sel('#f-skill'), pay: sel('#f-minpay'), min: sel('#f-min'), counties, status: ($('#summary') || {}).textContent };
    }
  };
};

(async () => {
  if (!fs.existsSync(path.join(SITE, 'philly.html'))) throw new Error('work/site is missing: run setup (see README)');
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => {
    // Chrome visitors see Google's voices in the narration menu; headless Chrome has none, so list the one shown in the tour.
    const v = [{ name: 'Google US English', lang: 'en-US', default: true, localService: false, voiceURI: 'Google US English' }];
    try { window.speechSynthesis.getVoices = () => v; } catch (e) {}
    try { localStorage.clear(); } catch (e) {}
  });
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
  await page.goto(BASE + 'philly.html');
  await page.waitForFunction(() => !document.getElementById('app').hidden && document.querySelector('.js-plotly-plot'), null, { timeout: 60000 });
  await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(1500);
  await page.evaluate(PAGE_HELPERS);

  const act = async a => {
    const [k, ...r] = a.split(':'); const v = r.join(':');
    if (k === 'top') await page.evaluate(() => window.scrollTo(0, 0));
    else if (k === 'tab') { await page.click('#tab-' + v); await page.waitForTimeout(900); }
    else if (k === 'guide') { await page.evaluate(t => { const b = document.querySelector(`#p-${t} [data-guide]`); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); }, v); await page.waitForTimeout(300); }
    else if (k === 'set') { const [s, val] = v.split('='); await page.selectOption(s, val); await page.waitForTimeout(900); }
    else if (k === 'src') { await page.selectOption('#f-source', v); await page.waitForTimeout(1200); }
    else if (k === 'county') { await page.evaluate(n => [...document.querySelectorAll('#f-counties label')].find(x => x.textContent.trim() === n).querySelector('input').click(), v); await page.waitForTimeout(900); }
    else if (k === 'scroll') { await page.evaluate(s => { const e = document.querySelector(s); window.scrollTo(0, Math.max(0, e.getBoundingClientRect().top + window.scrollY - 160)); }, v); await page.waitForTimeout(400); }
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
      await page.mouse.move(1279, 360);   // no hover labels
      let rect = null;   // keep the highlighted element in view and out from under the sticky filter bar
      for (let k = 0; hl && k < 3; k++) {
        const r = await page.evaluate(s => { const rr = __T.rectOf(s); if (!rr) return null; const f = document.querySelector('.filters').getBoundingClientRect();
          return { rr, fb: /^#f-|^county:|^\.filters|^copylink/.test(s) ? 0 : f.bottom }; }, hl);
        if (!r) break; rect = r.rr;
        const minTop = r.fb + 14, maxBottom = VH - 6; let dy = 0;
        if (rect.top < minTop) dy = rect.top - minTop - 6;
        else if (rect.bottom > maxBottom) dy = Math.min(rect.bottom - maxBottom + 6, rect.top - minTop - 6);
        if (Math.abs(dy) < 2) break;
        await page.evaluate(d => window.scrollBy(0, d), dy); await page.waitForTimeout(350);
      }
      if (hl && !rect) console.log('WARN nothing to highlight', id, hl);
      if (rect) await page.evaluate(r => {   // the tour's spotlight: yellow outline, page dimmed around it
        const d = document.createElement('div'); d.id = '__spot'; const p = 6, top = Math.max(2, r.top - p), bottom = Math.min(innerHeight - 2, r.bottom + p);
        Object.assign(d.style, { position: 'fixed', left: (r.left - p) + 'px', top: top + 'px', width: (r.right - r.left + 2 * p) + 'px', height: (bottom - top) + 'px',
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
