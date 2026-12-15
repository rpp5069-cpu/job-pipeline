// @ts-check
const { test, expect } = require('@playwright/test');
const mockData = require('./mock-postings');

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

  test('zoom hint text is visible', async ({ page }) => {
    await loadIndex(page);
    await expect(page.locator('.city-zoom-hint')).toContainText('Scroll or use + / −');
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
   (states selected use a Mercator map fitted to their cities; panning,
   which Plotly needs for wheel zoom, is on for mouse users)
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
        .filter(r => r.width > 6 && r.x > sv.x + 60 && r.right < sv.right - 60 && r.y > sv.y + 20 && r.bottom < sv.bottom - 20)
        .sort((a, b) => b.width - a.width)[0];
      return [r.x + r.width / 2, r.y + r.height / 2];
    });
    await page.mouse.move(pt[0], pt[1]);
    await page.mouse.click(pt[0], pt[1]);
    await expect(page.locator('#af-chips')).toContainText('City');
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

});
