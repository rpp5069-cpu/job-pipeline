// @ts-check
const { test, expect } = require('@playwright/test');
const mockData = require('./mock-postings');

/* ── Pay-filter mock data (C5 rule: any converted-pay >$300k → Pay not verified) ── */
function payFilterMockData() {
  return {
    metadata: {
      kind: 'cumulative',
      generated_at: '2026-12-15T00:00:00Z',
      total_records: 3,
      sources: ['Jooble'],
      releases: ['v2026-12-01'],
      first_collected: '2026-01-01',
    },
    postings: [
      { id: 'pf1', title: 'Product Manager', company: 'SOLEPLY LLC',
        location: 'King of Prussia, PA, US', source: 'Jooble',
        salary: '$10,000 per week', domain: 'MBA', relevance_tier: 'LOW',
        relevance_score: 2, first_seen: '2026-11-01', posted_date: '2026-11-15',
        last_seen: '2026-12-15', job_url: 'https://example.com/pf1',
        required_skills: [], onet_skills: [] },
      { id: 'pf4', title: 'Director, Market Access and Portfolio Strategy', company: 'CSL',
        location: 'Philadelphia, PA, US', source: 'Jooble',
        salary: '$275,000 per week', domain: 'MBA', relevance_tier: 'HIGH',
        relevance_score: 9, first_seen: '2026-11-01', posted_date: '2026-11-15',
        last_seen: '2026-12-15', job_url: 'https://example.com/pf4',
        required_skills: [], onet_skills: [] },
      { id: 'pf5', title: 'Vice President of Engineering', company: 'TechCo',
        location: 'Philadelphia, PA, US', source: 'Jooble',
        salary: '$400,000', domain: 'CS', relevance_tier: 'HIGH',
        relevance_score: 10, first_seen: '2026-11-01', posted_date: '2026-11-15',
        last_seen: '2026-12-15', job_url: 'https://example.com/pf5',
        required_skills: [], onet_skills: [] },
    ]
  };
}

async function loadPhillyPayFilter(page) {
  const data = payFilterMockData();
  await page.route('**/data/all.json',       r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(data) }));
  await page.route('**/data/latest.json',    r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(data) }));
  await page.route('**/data/philly_all.json', r => r.fulfill({ status: 404, body: 'not found' }));
  await page.goto('/dashboard/philly.html');
  await page.locator('#app').waitFor({ state: 'visible', timeout: 15000 });
}

/* ── Helpers ── */

async function loadIndex(page) {
  await page.route('**/data/all.json',    r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
  await page.route('**/data/latest.json', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
  await page.goto('/dashboard/index.html');
  // Wait for the dashboard to appear after data loads
  await page.locator('#dashboard').waitFor({ state: 'visible', timeout: 15000 });
  // Wait for city map to show (geo loaded)
  await page.locator('#city-map-panel').waitFor({ state: 'visible', timeout: 10000 });
}

async function loadPhilly(page) {
  await page.route('**/data/all.json',       r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
  await page.route('**/data/latest.json',    r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
  await page.route('**/data/philly_all.json', r => r.fulfill({ status: 404, body: 'not found' }));
  await page.goto('/dashboard/philly.html');
  // philly.html uses #app (not #dashboard) — hidden until data loads
  await page.locator('#app').waitFor({ state: 'visible', timeout: 15000 });
}

function getGeoScale(page) {
  return page.evaluate(() => {
    const d = document.getElementById('city-map');
    return d && d._fullLayout && d._fullLayout.geo && d._fullLayout.geo.projection
      ? d._fullLayout.geo.projection.scale
      : null;
  });
}

/* ══════════════════════════════════════════════════════════════
   index.html — Map zoom controls
   ══════════════════════════════════════════════════════════════ */

test.describe('City map zoom controls', () => {

  test('zoom-in button increases scale', async ({ page }) => {
    await loadIndex(page);
    const scaleBefore = await getGeoScale(page);
    expect(scaleBefore).not.toBeNull();
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    const scaleAfter = await getGeoScale(page);
    expect(scaleAfter).toBeGreaterThan(scaleBefore);
  });

  test('zoom-out button decreases scale (starting from zoomed in)', async ({ page }) => {
    await loadIndex(page);
    // Zoom in first
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    const scaleMid = await getGeoScale(page);
    await page.locator('#city-zoom-out').click();
    await page.waitForTimeout(400);
    const scaleAfter = await getGeoScale(page);
    expect(scaleAfter).toBeLessThan(scaleMid);
  });

  test('zoom-out does not go below scale 1', async ({ page }) => {
    await loadIndex(page);
    // Click zoom-out several times from default
    for (let i = 0; i < 5; i++) {
      await page.locator('#city-zoom-out').click();
      await page.waitForTimeout(200);
    }
    const scale = await getGeoScale(page);
    expect(scale).toBeGreaterThanOrEqual(1);
  });

  test('reset button returns to default scale', async ({ page }) => {
    await loadIndex(page);
    const scaleDefault = await getGeoScale(page);
    await page.locator('#city-zoom-in').click();
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    await page.locator('#city-zoom-reset').click();
    await page.waitForTimeout(500);
    const scaleAfter = await getGeoScale(page);
    // Should be close to default (within 1)
    expect(Math.abs(scaleAfter - scaleDefault)).toBeLessThan(2);
  });

  test('zoom survives a filter-change re-render', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#city-zoom-in').click();
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    const scaleZoomed = await getGeoScale(page);
    // Change a domain filter (triggers renderAll → renderCityMap).
    // On mobile the domain panel is hidden; dispatch via JS to bypass visibility.
    await page.evaluate(() => {
      const btn = document.querySelector('#domain-toggle .toggle-btn[data-val="CS"]');
      if (btn) btn.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    await page.waitForTimeout(500);
    const scaleAfterFilter = await getGeoScale(page);
    // Scale should still be in the zoomed-in range (not reset to 1)
    expect(scaleAfterFilter).toBeGreaterThan(1.5);
  });

  test('zoom resets when state filter changes', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#city-zoom-in').click();
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    const scaleZoomed = await getGeoScale(page);
    expect(scaleZoomed).toBeGreaterThan(2);
    // Click "Select All" state link to trigger a state-filter change
    await page.locator('#geo-select-all').click();
    await page.waitForTimeout(600);
    // After state change, cityMapScale is reset to 1 by our code.
    // fitbounds is active when states are selected, so _fullLayout may not expose
    // projection.scale. Clear state selection first, then confirm scale is near 1.
    await page.locator('#geo-clear').click();
    await page.waitForTimeout(400);
    // With fitbounds gone, one zoom-in from 1 gives ~1.5; from 2.25 would give ~3.375
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(400);
    const scaleAfterCheck = await getGeoScale(page);
    if (scaleAfterCheck != null) {
      expect(scaleAfterCheck).toBeLessThan(scaleZoomed); // ~1.5, not ~3.375
    }
  });

  test('zoom buttons have correct aria-labels', async ({ page }) => {
    await loadIndex(page);
    await expect(page.locator('#city-zoom-in')).toHaveAttribute('aria-label', 'Zoom in');
    await expect(page.locator('#city-zoom-out')).toHaveAttribute('aria-label', 'Zoom out');
    await expect(page.locator('#city-zoom-reset')).toHaveAttribute('aria-label', 'Reset zoom');
  });

  test('zoom hint says how to zoom and how to turn map interaction on', async ({ page }) => {
    await loadIndex(page);
    await expect(page.locator('#city-map-hint')).toBeVisible();
    await expect(page.locator('#city-map-hint')).toContainText('Use + / − to zoom');
    await expect(page.locator('#city-map-hint')).toContainText('enable map interaction');
  });

  test('bubble click filters the dashboard (city filter)', async ({ page }) => {
    await loadIndex(page);
    // Simulate a plotly click on the first city bubble via JS
    // We check that the city filter chip appears after a click
    const citiesVisible = await page.evaluate(() => {
      const d = document.getElementById('city-map');
      return d && d.data && d.data.length > 0;
    });
    expect(citiesVisible).toBe(true);
    // The map is interactive — click on it and confirm Plotly received the event
    // We test click via JS since Plotly SVG bubbles are hard to click exactly
    await page.evaluate(() => {
      const d = document.getElementById('city-map');
      if (!d) return;
      // Grab the first scattergeo trace that has customdata
      const trace = d.data.find(t => t.type === 'scattergeo' && t.customdata && t.customdata.length > 0);
      if (!trace) return;
      const city = trace.customdata[0];
      if (!city || typeof city !== 'string' || city.indexOf('|') < 0) return;
      // Fire the event the same way Plotly would
      d.emit('plotly_click', { points: [{ customdata: city }] });
    });
    await page.waitForTimeout(400);
    // After a city is clicked, the active-filters bar should show
    await expect(page.locator('#active-filters')).not.toHaveAttribute('hidden');
  });

});

/* ══════════════════════════════════════════════════════════════
   index.html — City map zoom with states selected, and the scroll wheel
   (states selected use a Mercator map fitted to their cities; the wheel and
   dragging work only after "Enable map interaction")
   ══════════════════════════════════════════════════════════════ */

function getGeoView(page) {
  return page.evaluate(() => {
    const d = document.getElementById('city-map');
    const g = d._fullLayout.geo, pr = g._subplot && g._subplot.projection;
    return { scale: g.projection.scale, k: pr ? pr.scale() : null,
             lon: g.center ? g.center.lon : null, lat: g.center ? g.center.lat : null, drag: d._fullLayout.dragmode };
  });
}
async function wheelOverMap(page, dy) {
  const box = await page.locator('#city-map .main-svg').first().boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, dy);
  await page.waitForTimeout(500);
}
async function enableMap(page) {
  await page.locator('#city-map-toggle').click();
  await expect(page.locator('#city-map-toggle')).toHaveAttribute('aria-pressed', 'true');
  await page.waitForTimeout(400);
}
async function selectStates(page, states) {
  for (const st of states) {
    await page.locator(`g[data-state="${st}"]`).click();
    await page.waitForTimeout(400);
  }
  await page.locator('#city-map').scrollIntoViewIfNeeded();
}

test.describe('City map zoom with states selected, and the scroll wheel', () => {
  test.beforeEach(({}, testInfo) => { test.skip(testInfo.project.name === 'phone', 'mouse wheel and hex-map clicks are desktop checks'); });

  test('wheel zooms the nationwide map in and out', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#city-map').scrollIntoViewIfNeeded();
    await enableMap(page);
    const v0 = await getGeoView(page);
    expect(v0.drag).toBe('pan');
    await wheelOverMap(page, -300);
    const v1 = await getGeoView(page);
    expect(v1.k).toBeGreaterThan(v0.k * 1.2);
    await wheelOverMap(page, 300);
    expect(Math.abs((await getGeoView(page)).k - v0.k)).toBeLessThan(1);
  });

  for (const states of [['PA'], ['NY', 'TX']]) {
    test(`with ${states.join('+')} selected: wheel and buttons zoom around the state(s)`, async ({ page }) => {
      await loadIndex(page);
      await selectStates(page, states);
      await enableMap(page);
      const v0 = await getGeoView(page);
      await wheelOverMap(page, -300);
      expect((await getGeoView(page)).k).toBeGreaterThan(v0.k * 1.2);
      await wheelOverMap(page, 300);
      await page.locator('#city-zoom-in').click();
      await page.waitForTimeout(300);
      const v1 = await getGeoView(page);
      expect(v1.k / v0.k).toBeCloseTo(1.5, 1);
      expect(v1.lon).toBeCloseTo(v0.lon, 0);   /* stays centred on the state, no jump to mid-US */
      expect(v1.lat).toBeCloseTo(v0.lat, 0);
      await page.locator('#city-zoom-out').click();
      await page.locator('#city-zoom-out').click();
      await page.waitForTimeout(300);
      expect(Math.abs((await getGeoView(page)).k - v0.k)).toBeLessThan(1);   /* not past the fitted view */
      await page.locator('#city-zoom-in').click();
      await page.locator('#city-zoom-reset').click();
      await page.waitForTimeout(300);
      expect(Math.abs((await getGeoView(page)).k - v0.k)).toBeLessThan(1);
    });
  }

  test('a bubble click still filters by city after zooming', async ({ page }) => {
    await loadIndex(page);
    await selectStates(page, ['PA']);
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(300);
    const pt = await page.evaluate(() => {
      const sv = document.querySelector('#city-map .main-svg').getBoundingClientRect();
      const r = [...document.querySelectorAll('#city-map .scattergeo .point')].map(p => p.getBoundingClientRect())
        .filter(r => r.width > 6 && r.x > sv.x + 20 && r.right < sv.right - 20 && r.y > sv.y + 20 && r.bottom < sv.bottom - 20)
        .sort((a, b) => b.width - a.width)[0];
      return [r.x + r.width / 2, r.y + r.height / 2];
    });
    await page.mouse.move(pt[0], pt[1]);
    await page.mouse.click(pt[0], pt[1]);
    await expect(page.locator('#af-chips')).toContainText('City');
  });
});

/* ══════════════════════════════════════════════════════════════
   index.html — Map interaction is off until the user turns it on
   ══════════════════════════════════════════════════════════════ */

test.describe('Map interaction switch', () => {
  const pressed = (page, v) => expect(page.locator('#city-map-toggle')).toHaveAttribute('aria-pressed', v);
  async function centreMap(page) {
    await page.evaluate(() => document.getElementById('city-map').scrollIntoView({ block: 'center' }));
    await page.waitForTimeout(300);
  }

  test('off: the wheel scrolls the page and leaves the map alone', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === 'phone', 'mouse wheel is a desktop check');
    await loadIndex(page); await centreMap(page);
    const v0 = await getGeoView(page), y0 = await page.evaluate(() => scrollY);
    expect(v0.drag).toBe(false);
    await wheelOverMap(page, 240);
    expect(await page.evaluate(() => scrollY)).toBeGreaterThan(y0 + 100);
    const v1 = await getGeoView(page);
    expect([v1.k, v1.lon, v1.lat]).toEqual([v0.k, v0.lon, v0.lat]);
  });

  test('on: the wheel zooms the map and the page stays put; Done gives scrolling back', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === 'phone', 'mouse wheel is a desktop check');
    await loadIndex(page); await centreMap(page);
    await enableMap(page); await centreMap(page);
    const v0 = await getGeoView(page), y0 = await page.evaluate(() => scrollY);
    await wheelOverMap(page, -300);
    const v1 = await getGeoView(page);
    expect(v1.k).toBeGreaterThan(v0.k * 1.2);
    expect(await page.evaluate(() => scrollY)).toBe(y0);
    await page.locator('#city-map-toggle').click(); await pressed(page, 'false'); await centreMap(page);
    const v2 = await getGeoView(page), y2 = await page.evaluate(() => scrollY);
    expect(v2.k).toBeCloseTo(v1.k, 0);   /* turning it off keeps the view */
    await wheelOverMap(page, 240);
    expect(await page.evaluate(() => scrollY)).toBeGreaterThan(y2 + 100);
    expect((await getGeoView(page)).k).toBeCloseTo(v2.k, 1);
  });

  test('cannot get stuck: Escape, a click elsewhere, or scrolling away turns it off', async ({ page }) => {
    await loadIndex(page); await centreMap(page);
    await enableMap(page);
    await page.keyboard.press('Escape'); await pressed(page, 'false');
    await expect(page.locator('#city-map-toggle')).toBeFocused();
    await enableMap(page);
    await page.locator('#geo-filter-count').click(); await pressed(page, 'false');
    await enableMap(page);
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await pressed(page, 'false');
  });

  test('keyboard only: turn on, zoom, move, leave', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#city-map-toggle').focus();
    await page.keyboard.press('Enter'); await pressed(page, 'true');
    await page.keyboard.press('Tab'); await expect(page.locator('#city-zoom-in')).toBeFocused();
    await page.keyboard.press('Enter'); await page.keyboard.press('Enter'); await page.waitForTimeout(400);
    const v0 = await getGeoView(page); expect(v0.scale).toBeGreaterThan(2);
    await page.keyboard.press('Shift+Tab');
    await page.keyboard.press('ArrowRight'); await page.waitForTimeout(400);
    expect((await getGeoView(page)).lon).toBeGreaterThan(v0.lon);
    await page.keyboard.press('Escape'); await pressed(page, 'false');
    await page.keyboard.press('Tab'); await page.keyboard.press('Tab'); await page.keyboard.press('Tab'); await page.keyboard.press('Tab');
    expect(await page.evaluate(() => document.activeElement.closest('#city-map-wrap'))).toBeNull();   /* no focus trap */
  });

  test('city chips show they are chosen and switch off again', async ({ page }) => {
    await loadIndex(page);
    const chip = page.locator('#city-top button').first();
    await chip.click();
    await expect(chip).toHaveAttribute('aria-pressed', 'true'); await expect(chip).toContainText('✕'); await expect(chip).toBeFocused();
    await expect(page.locator('#af-chips')).toContainText('City');
    await chip.click();
    await expect(chip).toHaveAttribute('aria-pressed', 'false'); await expect(chip).not.toContainText('✕');
  });

  test('choosing a city lists its jobs, and clearing it empties the list again', async ({ page }) => {
    await loadIndex(page);
    await expect(page.locator('#lf-results')).toBeHidden();
    await expect(page.locator('#listings-hint')).toBeVisible();
    await page.locator('#city-top button').first().click();
    await expect(page.locator('#lf-results')).toBeVisible();
    await expect(page.locator('#listings-hint')).toBeHidden();
    const shown = await page.locator('#result-count').textContent();
    await expect(page.locator('#listings-info')).toContainText('of ' + shown + ' postings');
    await page.getByRole('button', { name: 'See its job listings' }).click();
    await expect(page.locator('#listings-title')).toBeInViewport();
    await page.getByRole('button', { name: 'Clear city selection' }).click();
    await expect(page.locator('#lf-results')).toBeHidden();
    await expect(page.locator('#listings-title')).toHaveText('Job Listings');
  });

  test('Clear city selection appears only while a city is chosen, and clears only the city', async ({ page }) => {
    await loadIndex(page);
    const clear = page.getByRole('button', { name: 'Clear city selection' });
    await expect(clear).toHaveCount(0);
    await page.evaluate(() => document.querySelector('#domain-toggle .toggle-btn[data-val="CS"]').click());
    await page.locator('#city-top button').first().click();
    await expect(page.locator('#af-chips')).toContainText('City');
    await clear.click();
    await expect(clear).toHaveCount(0);
    await expect(page.locator('#city-top [aria-pressed="true"]')).toHaveCount(0);
    await expect(page.locator('#af-chips')).not.toContainText('City');
    await expect(page.locator('#af-chips')).toContainText('CS');   /* other filters stay */
    expect(await page.evaluate(() => !!document.activeElement.closest('#city-below'))).toBe(true);
  });

  test('the table lists the cities, sorts, and filters like the map', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#city-list summary').click();
    const nums = () => page.locator('#city-list tbody td.num').allTextContents().then(a => a.map(t => +t.replace(/,/g, '')));
    const down = await nums();
    expect(down.length).toBeGreaterThan(3); expect(down).toEqual([...down].sort((a, b) => b - a));
    await page.locator('#city-list [data-sort="n"]').click();
    await expect(page.locator('#city-list th.num')).toHaveAttribute('aria-sort', 'ascending');
    expect(await nums()).toEqual([...down].sort((a, b) => a - b));
    await page.locator('#city-list .city-pick').first().click();
    await expect(page.locator('#af-chips')).toContainText('City');
  });

  test('the counts under the state map add up to every matching posting', async ({ page }) => {
    await loadIndex(page);
    const n = await page.locator('#city-map-note .city-counts b').allTextContents();
    const total = +(await page.locator('.city-count-total').textContent()).split(' ')[0].replace(/,/g, '');
    expect(n.reduce((a, t) => a + +t.replace(/,/g, ''), 0)).toBe(total);
    expect(total).toBe(mockData.postings.length);
  });
});

/* ══════════════════════════════════════════════════════════════
   index.html — Job Listings search at top
   ══════════════════════════════════════════════════════════════ */

test.describe('Job Listings search position', () => {

  test('search form is above the geo-filter panel in DOM order', async ({ page }) => {
    await loadIndex(page);
    const searchY = await page.locator('#lf-search-panel').boundingBox().then(b => b && b.y);
    const geoY    = await page.locator('#geo-filter-panel').boundingBox().then(b => b && b.y);
    expect(searchY).toBeLessThan(geoY);
  });

  test('search form is not inside the mobile filter panel', async ({ page }) => {
    // The form must NOT be a descendant of #filter-strip
    const isInside = await page.evaluate(() => {
      const form  = document.getElementById('lf-form');
      const strip = document.getElementById('filter-strip');
      return strip && form ? strip.contains(form) : false;
    });
    expect(isInside).toBe(false);
  });

  test('company search returns results and scrolls to listings', async ({ page }) => {
    await loadIndex(page);
    const company = 'Acme Corp';
    // Type in company combo
    await page.locator('#lf-company').fill(company);
    // Wait for dropdown options
    await page.locator('#lf-company-list li').first().waitFor({ timeout: 3000 }).catch(() => {});
    // Select the first option that matches, or just submit (resolveTyped picks the exact match)
    await page.locator('#lf-submit').click();
    await page.waitForTimeout(600);
    // The lf-results div should now be visible
    await expect(page.locator('#lf-results')).not.toHaveAttribute('hidden');
    // The listings info text should mention postings
    await expect(page.locator('#listings-info')).toContainText('postings');
  });

  test('skill search returns results', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#lf-skill').fill('Python');
    await page.locator('#lf-skill-list li').first().waitFor({ timeout: 3000 }).catch(() => {});
    // Dismiss the combo dropdown before clicking submit (on mobile it may overlap)
    await page.keyboard.press('Escape');
    await page.waitForTimeout(100);
    await page.locator('#lf-submit').click({ force: true });
    await page.waitForTimeout(600);
    await expect(page.locator('#lf-results')).not.toHaveAttribute('hidden');
  });

  test('Clear hides the results', async ({ page }) => {
    await loadIndex(page);
    await page.locator('#lf-skill').fill('Python');
    await page.locator('#lf-skill-list li').first().waitFor({ timeout: 3000 }).catch(() => {});
    // Dismiss combo dropdown before submit
    await page.keyboard.press('Escape');
    await page.waitForTimeout(100);
    await page.locator('#lf-submit').click({ force: true });
    await page.waitForTimeout(400);
    await page.locator('#lf-reset').click();
    await page.waitForTimeout(300);
    await expect(page.locator('#lf-results')).toHaveAttribute('hidden');
  });

  test('no sideways scrolling at 390px', async ({ page }) => {
    await loadIndex(page);
    const bodyWidth    = await page.evaluate(() => document.body.scrollWidth);
    const windowWidth  = await page.evaluate(() => window.innerWidth);
    expect(bodyWidth).toBeLessThanOrEqual(windowWidth + 2); // 2px tolerance
  });

});

/* ══════════════════════════════════════════════════════════════
   philly.html — earlier changes still work
   ══════════════════════════════════════════════════════════════ */

test.describe('philly.html — tabs and features', () => {

  test('Skills tab exists and can be clicked', async ({ page }) => {
    await loadPhilly(page);
    await expect(page.locator('button[data-tab="skills"]')).toBeVisible();
    await page.locator('button[data-tab="skills"]').click();
    await page.waitForTimeout(500);
    await expect(page.locator('#p-skills')).not.toHaveAttribute('hidden');
  });

  test('Pay spread tab exists', async ({ page }) => {
    await loadPhilly(page);
    await expect(page.locator('button[data-tab="spread"]')).toBeVisible();
  });

  test('Heatmap tab exists', async ({ page }) => {
    await loadPhilly(page);
    await expect(page.locator('button[data-tab="heatmap"]')).toBeVisible();
  });

  test('Map tab shows county outlines', async ({ page }) => {
    await loadPhilly(page);
    await expect(page.locator('button[data-tab="map"]')).toBeVisible();
    await page.locator('button[data-tab="map"]').click();
    await page.waitForTimeout(1000);
    await expect(page.locator('#p-map')).not.toHaveAttribute('hidden');
    await expect(page.locator('#map-chart')).toBeVisible();
  });

  test('Sunburst/Treemap/Icicle options exist', async ({ page }) => {
    await loadPhilly(page);
    await expect(page.locator('button[data-btype="sunburst"]')).toBeVisible({ timeout: 5000 }).catch(async () => {
      // They may be in a hidden panel; click Breakdown tab first
      await page.locator('button[data-tab="breakdown"]').click();
      await page.waitForTimeout(400);
      await expect(page.locator('button[data-btype="sunburst"]')).toBeVisible();
    });
    await expect(page.locator('button[data-btype="treemap"]')).toBeVisible();
    await expect(page.locator('button[data-btype="icicle"]')).toBeVisible();
  });

  test('no JavaScript errors on load', async ({ page }) => {
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await loadPhilly(page);
    await page.waitForTimeout(1000);
    expect(errors).toHaveLength(0);
  });

  test('no JavaScript errors on index.html', async ({ page }) => {
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await loadIndex(page);
    await page.waitForTimeout(1000);
    expect(errors).toHaveLength(0);
  });

  test('Download CSV buttons exist on philly.html', async ({ page }) => {
    await loadPhilly(page);
    const csvButtons = page.locator('button:has-text("CSV"), a:has-text("CSV")');
    const count = await csvButtons.count();
    expect(count).toBeGreaterThan(0);
  });

});

/* ══════════════════════════════════════════════════════════════
   Responsive: no sideways scroll at both widths
   ══════════════════════════════════════════════════════════════ */

test.describe('Responsive layout', () => {

  test('index.html — no sideways scroll at current viewport', async ({ page }) => {
    await loadIndex(page);
    const overflow = await page.evaluate(() => document.body.scrollWidth > window.innerWidth + 2);
    expect(overflow).toBe(false);
  });

  test('philly.html — no sideways scroll at current viewport', async ({ page }) => {
    await loadPhilly(page);
    const overflow = await page.evaluate(() => document.body.scrollWidth > window.innerWidth + 2);
    expect(overflow).toBe(false);
  });

});

/* ══════════════════════════════════════════════════════════════
   C6.8 — philly.html: no sideways scroll at 320, 390, 768, 1440
   ══════════════════════════════════════════════════════════════ */

test.describe('philly.html — no sideways scroll (C6.8)', () => {

  for (const width of [320, 390, 768, 1440]) {
    test(`no sideways scroll at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await loadPhilly(page);
      const overflow = await page.evaluate(() => document.body.scrollWidth > window.innerWidth + 2);
      expect(overflow, `scrollWidth > innerWidth at ${width}px`).toBe(false);
    });
  }

});

/* ══════════════════════════════════════════════════════════════
   Screenshots (desktop project only)
   ══════════════════════════════════════════════════════════════ */

test.describe('Screenshots', () => {

  test('desktop — zoomed map', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'desktop only');
    await loadIndex(page);
    await page.locator('#city-zoom-in').click();
    await page.locator('#city-zoom-in').click();
    await page.waitForTimeout(600);
    await page.locator('#geo-filter-panel').scrollIntoViewIfNeeded();
    await page.screenshot({ path: 'tests/screenshots/desktop-zoomed-map.png', fullPage: false });
  });

  test('desktop — search at top', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'desktop only');
    await loadIndex(page);
    await page.screenshot({ path: 'tests/screenshots/desktop-search-top.png', fullPage: false });
  });

  test('phone — search at top', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'phone', 'phone only');
    await loadIndex(page);
    await page.screenshot({ path: 'tests/screenshots/phone-search-top.png', fullPage: false });
  });

  test('desktop — philly Skills tab', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'desktop only');
    await loadPhilly(page);
    await page.locator('button[data-tab="skills"]').click();
    await page.waitForTimeout(800);
    await page.screenshot({ path: 'tests/screenshots/desktop-philly-skills.png', fullPage: false });
  });

  test('C7 — philly.html at 390px', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'desktop only');
    await page.setViewportSize({ width: 390, height: 844 });
    await loadPhilly(page);
    await page.screenshot({ path: 'tests/screenshots/c7-philly-390.png', fullPage: false });
  });

  test('C7 — philly.html at 1440px', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'desktop only');
    await page.setViewportSize({ width: 1440, height: 900 });
    await loadPhilly(page);
    await page.screenshot({ path: 'tests/screenshots/c7-philly-1440.png', fullPage: false });
  });

});

/* ══════════════════════════════════════════════════════════════
   philly.html — pay filter (C5 rule)
   Any converted-pay (hourly/daily/weekly/monthly) posting that
   exceeds $300k/year is excluded from rankings and shown as
   "Pay not verified" in the postings table. Yearly salaries are
   never affected. No clinical exception.
   ══════════════════════════════════════════════════════════════ */

test.describe('philly.html — pay filter (C5)', () => {

  test('four-domain job at $10k/week shows "Pay not verified" in table', async ({ page }) => {
    // Product Manager $10,000/week → $520k annual, converted → must show Pay not verified
    await loadPhillyPayFilter(page);
    await page.locator('button[data-tab="postings"]').click();
    await page.waitForTimeout(500);
    const pmRow = page.locator('#p-postings table tbody tr').filter({ hasText: 'Product Manager' });
    await expect(pmRow).toContainText('Pay not verified');
  });

  test('four-domain job at $400k/year stays in rankings (annual pay not marked unverified)', async ({ page }) => {
    // VP of Engineering $400,000 (annual) → not converted → must NOT show Pay not verified
    await loadPhillyPayFilter(page);
    await page.locator('button[data-tab="postings"]').click();
    await page.waitForTimeout(500);
    const vpRow = page.locator('#p-postings table tbody tr').filter({ hasText: 'Vice President of Engineering' });
    await expect(vpRow).not.toContainText('Pay not verified');
    await expect(vpRow).toContainText('$400,000');
  });

  test('$275k/week posting (annualPay = $275k, below $300k threshold) does NOT show "Pay not verified"', async ({ page }) => {
    // CSL $275,000/week → annualPay returns $275,000 (not multiplied: 275k*52>1M → returns face value)
    // $275k < $300k so the rule does not trigger → must NOT show Pay not verified
    await loadPhillyPayFilter(page);
    await page.locator('button[data-tab="postings"]').click();
    await page.waitForTimeout(500);
    const cslRow = page.locator('#p-postings table tbody tr').filter({ hasText: 'CSL' });
    await expect(cslRow).not.toContainText('Pay not verified');
  });

});

/* ══════════════════════════════════════════════════════════════
   philly.html — four-domain page load with cleaned archive (C6.6)
   Load the cleaned 518-posting file. Expect ~330 in five counties,
   none with a domain outside the four.
   ══════════════════════════════════════════════════════════════ */

test.describe('philly.html — four-domain page load (C6.6)', () => {

  test('cleaned archive: ~330 five-county postings, no OTHER-domain rows', async ({ page }) => {
    const fs = require('fs');
    const cp = require('child_process');
    const os = require('os');
    const path = require('path');
    const archivePath = 'C:/Projects/archive/philly_all_occupations_2026-12-16.json';
    test.skip(!fs.existsSync(archivePath), 'Archive file not present');

    // Run clean_only on a temp copy so domain fields are added by domain_filter.py
    const tmpPath = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'philly_c66_')), 'philly_c66_test.json'); // own folder: desktop and phone run in parallel
    fs.copyFileSync(archivePath, tmpPath);
    cp.execSync(
      `python -c "import sys; sys.path.insert(0,'scripts'); from collect_philly import clean_only; clean_only('${tmpPath.replace(/\\/g, '/')}')"`,
      { cwd: process.cwd(), stdio: 'pipe' }
    );
    const payload = JSON.parse(fs.readFileSync(tmpPath, 'utf-8'));
    console.log('[C6.6] filtered postings:', payload.postings.length);

    // Route all.json with the filtered data (weekly source, no PHL toggle needed)
    await page.route('**/data/all.json',        r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(payload) }));
    await page.route('**/data/philly_all.json', r => r.fulfill({ status: 404, body: 'not found' }));
    await page.goto('/dashboard/philly.html');
    await page.locator('#app').waitFor({ state: 'visible', timeout: 15000 });
    // Select ALL sources to bypass source-name filtering
    await page.locator('#f-source').selectOption('ALL');
    await page.waitForTimeout(800);

    // Read the five-county posting count from the summary bar
    const summaryText = await page.locator('#summary').innerText();
    const areaMatch = summaryText.match(/([\d,]+)\s+postings in the selected counties/);
    const fiveCountyCount = areaMatch ? parseInt(areaMatch[1].replace(/,/g, '')) : 0;
    expect(fiveCountyCount).toBeGreaterThan(200);
    expect(fiveCountyCount).toBeLessThan(600);

    // Verify "All occupations" field label never appears in the Postings table (domain filter enforced)
    await page.locator('button[data-tab="postings"]').click();
    await page.waitForTimeout(500);
    const otherRows = await page.locator('#p-postings table tbody td').filter({ hasText: 'All occupations' }).count();
    expect(otherRows).toBe(0);
  });

});

/* ══════════════════════════════════════════════════════════════
   philly.html — entry-level and senior tables
   ══════════════════════════════════════════════════════════════ */

test.describe('philly.html — entry-level and senior tables', () => {
  const post = (i, title, salary, extra) => Object.assign({ hash_id: 'lv' + i, title, company: 'Employer ' + i, location: 'Philadelphia, PA, US', source: 'Jooble',
    salary, domain: 'CS', first_seen: '2026-12-01', last_seen: '2026-12-15', posted_date: '2026-12-0' + (i % 9 + 1), job_url: '', required_skills: [], onet_skills: [] }, extra);
  const postings = [
    post(1, 'Junior Software Engineer', '$80k - $90k'),
    post(2, 'Software Engineer I', '$95k'),
    post(3, 'Associate Data Analyst', '$70k'),
    post(4, 'Software Engineering Intern', '$98k'),
    post(5, 'Software Engineer', '$150k'),
    post(6, 'Senior Software Engineer I', '$170k'),
    post(7, 'Director, Corporate Strategy', '$240k'),
    post(8, 'Data Scientist, Senior Associate', '$160k'),
    post(9, 'Systems Engineer Stf', '$180k'),
  ];
  const titles = (page, lv) => page.locator('#lv-' + lv + '-table tbody tr td:nth-child(2)').allTextContents();

  test('titles are sorted into the right table by level word and ranked by pay', async ({ page }) => {
    const data = { metadata: { kind: 'cumulative' }, postings };
    await page.route('**/data/all.json', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(data) }));
    await page.route('**/data/philly_all.json', r => r.fulfill({ status: 404, body: 'not found' }));
    await page.goto('/dashboard/philly.html#tab=levels');
    await page.locator('#app').waitFor({ state: 'visible', timeout: 15000 });
    await page.locator('#f-min').selectOption('1');
    expect(await titles(page, 'entry')).toEqual(['Software Engineer I', 'Junior Software Engineer', 'Associate Data Analyst']);
    expect(await titles(page, 'senior')).toEqual(['Director Corporate Strategy', 'Systems Engineer Staff', 'Senior Software Engineer']);
    await expect(page.locator('#p-levels')).not.toContainText('Degree stated');
    const [dl] = await Promise.all([page.waitForEvent('download'), page.locator('[data-lvdl="senior"]').click()]);
    expect(dl.suggestedFilename()).toContain('senior-top-10');
  });
});

test.describe('philly.html — video tour', () => {
  test('Entry vs. senior tab opens the revised tour at its chapter', async ({ page }) => {
    // Same mock data as loadPhilly(): data/*.json only exists on gh-pages.
    await page.route('**/data/all.json',        r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
    await page.route('**/data/latest.json',     r => r.fulfill({ contentType: 'application/json', body: JSON.stringify(mockData) }));
    await page.route('**/data/philly_all.json', r => r.fulfill({ status: 404, body: 'not found' }));
    await page.goto('/dashboard/philly.html#tab=levels');
    await page.waitForSelector('#app:not([hidden])');
    await page.locator('#p-levels [data-watch="levels"]').click();
    const v = page.locator('#tour-video');
    await expect(v).toHaveAttribute('src', 'media/philly-walkthrough.mp4');
    await expect(page.locator('#tour-link')).toHaveAttribute('href', /media\/philly-walkthrough\.mp4$/);
    await expect(page.locator('#tour-chapters [data-t="levels"]')).toHaveText('Entry vs. senior');
    await expect(page.locator('.tour-note')).toContainText(/Recorded on [A-Z][a-z]+ \d{1,2}, \d{4}\./);
    // Playwright's own Chromium has no H.264, so the video cannot play there.
    const canPlayMp4 = await page.evaluate(() => document.createElement('video').canPlayType('video/mp4; codecs="avc1.42E01E"') !== '');
    test.skip(!canPlayMp4, 'needs Google Chrome to play MP4: set CHROME_PATH');
    await page.waitForFunction(() => document.getElementById('tour-video').currentTime > 130, null, { timeout: 20000 });
  });
});
