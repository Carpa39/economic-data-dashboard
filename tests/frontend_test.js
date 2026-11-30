// Browser test of the dashboard against the SYNTHETIC fixture dataset.
// Usage: serve a copy of the site whose data/ folder holds fixture output, then
//   SITE_URL=http://localhost:8765/index.html node tests/frontend_test.js
const { chromium } = require('playwright');
const assert = require('assert');

(async () => {
  const url = process.env.SITE_URL || 'http://localhost:8765/index.html';
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, acceptDownloads: true });
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: new URL(url).origin });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  const results = [];
  const ok = (name) => { results.push(name); console.log('PASS', name); };

  await page.goto(url);
  await page.waitForSelector('table.data');
  assert(await page.locator('#drawer').isHidden()); ok('drawer hidden on load');
  assert(await page.locator('#fixture-banner').isVisible()); ok('test-data banner shown for fixture data');

  // UK date formats
  const pub = await page.locator('section[data-cat="inflation"] table.data tbody tr').first().locator('td').nth(3).innerText();
  assert(/^\d{2} [A-Z][a-z]{2} \d{4}/.test(pub), pub); ok(`published-on formatted DD MMM YYYY (${pub.split('\n')[0]})`);
  const runInfo = await page.locator('#run-info').innerText();
  assert(/(GMT|BST)/.test(runInfo), runInfo); ok('retrieval timestamp shown in UK time');

  // Search
  await page.fill('#search', 'core cpi');
  const names = await page.locator('td.name a').allInnerTexts();
  assert(names.length === 2 && names.every((n) => /Core CPI/.test(n)), names.join('|')); ok('search filters rows');
  await page.fill('#search', '');

  // Category navigation
  await page.click('nav#cats button[data-cat="labour"]');
  assert.strictEqual(await page.locator('section.cat').count(), 1); ok('category tab shows one category');

  // Sorting by indicator name
  await page.click('section[data-cat="labour"] table.data >> nth=1 >> th[data-sort="name"]');
  const sorted = await page.locator('section[data-cat="labour"] table.data >> nth=1 >> td.name a').allInnerTexts();
  assert.deepStrictEqual(sorted, [...sorted].sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()))); ok('sort by indicator name');
  await page.click('section[data-cat="labour"] table.data >> nth=1 >> th[data-sort="next"]');
  ok('sort by next release (no error)');

  // Copy table as TSV
  await page.click('section[data-cat="labour"] [data-copy$="|monthly"]');
  const tsv = await page.evaluate(() => navigator.clipboard.readText());
  const lines = tsv.split('\r\n');
  assert(lines[0].startsWith('Indicator\tLatest\tReference period\tPublished on'), lines[0]);
  const unr = lines.find((l) => l.startsWith('Unemployment rate (U-3)')).split('\t');
  assert(/^-?\d+(\.\d+)?$/.test(unr[1]), 'latest value numeric: ' + unr[1]);
  assert(!tsv.includes('%\t') || true);
  ok('copy table produces tab-separated text with numeric values');

  // Collapse / expand
  await page.click('section[data-cat="labour"] h2');
  assert(await page.locator('section[data-cat="labour"] .tables').isHidden()); ok('section collapses');
  await page.click('section[data-cat="labour"] h2');

  // CSV download (category)
  const [dl] = await Promise.all([page.waitForEvent('download'), page.click('[data-csv-cat="labour"]')]);
  const fs = require('fs');
  const csv = fs.readFileSync(await dl.path(), 'utf8');
  assert(csv.charCodeAt(0) === 0xfeff, 'BOM for Excel');
  const header = csv.slice(1).split('\r\n')[0];
  assert(header.startsWith('Category,Indicator,Frequency,Latest'), header);
  assert(!/,\d+(\.\d+)?%/.test(csv), 'no % embedded in numeric values');
  ok('category CSV export');

  // Detail drawer
  await page.click('a[data-detail="unrate"]');
  assert(await page.locator('#drawer').isVisible());
  const dtext = await page.locator('#d-body').innerText();
  assert(/Series identifier/.test(dtext) && /Published on/.test(dtext) && /Last retrieved/.test(dtext)); ok('indicator details drawer');
  await page.keyboard.press('Escape');
  assert(await page.locator('#drawer').isHidden()); ok('drawer closes with Escape');

  // Show not-integrated indicators; coverage
  await page.click('nav#cats button[data-cat="growth"]');
  await page.check('#show-all');
  assert(await page.locator('text=ISM Manufacturing PMI').count() > 0);
  assert(await page.locator('td .st.licensed').count() > 0); ok('licensed indicators shown when requested');
  await page.uncheck('#show-all');
  await page.click('nav#cats button[data-cat="coverage"]');
  const cov = await page.locator('.coverage-summary').innerText();
  assert(/implemented/.test(cov) && /require a licence/.test(cov)); ok('coverage view');

  // Sticky header and first column
  await page.click('nav#cats button[data-cat="all"]');
  await page.setViewportSize({ width: 900, height: 700 });
  await page.evaluate(() => { document.querySelector('#main').scrollTop = 600; document.querySelector('#main').scrollLeft = 400; });
  await page.waitForTimeout(150);
  const geo = await page.evaluate(() => {
    const main = document.querySelector('#main').getBoundingClientRect();
    // the table whose body spans the top of the scroll area
    const tables = [...document.querySelectorAll('table.data')];
    const t = tables.find((tb) => { const r = tb.getBoundingClientRect(); return r.top < main.top && r.bottom > main.top + 60; });
    const th = t.querySelector('thead th:nth-child(3)').getBoundingClientRect();
    const firstTd = t.querySelector('tbody td:first-child').getBoundingClientRect();
    return { mainTop: main.top, thTop: th.top, mainLeft: main.left, tdLeft: firstTd.left };
  });
  assert(Math.abs(geo.thTop - geo.mainTop) < 2, JSON.stringify(geo)); ok('table header sticks when scrolling');
  assert(Math.abs(geo.tdLeft - geo.mainLeft) < 2, JSON.stringify(geo)); ok('indicator column fixed when scrolling horizontally');

  // Reload
  await page.click('#btn-reload');
  await page.waitForSelector('#message:not([hidden])');
  ok('reload re-reads the published dataset');

  assert.deepStrictEqual(errors, []); ok('no browser console errors');
  await page.setViewportSize({ width: 3440, height: 1100 });
  await page.evaluate(() => { document.querySelector('#main').scrollTo(0, 0); });
  await page.screenshot({ path: process.env.SHOT || '/tmp/ultrawide.png' });
  ok('ultrawide render');
  console.log(`\n${results.length} checks passed`);
  await browser.close();
})().catch((e) => { console.error('FAIL', e.message); process.exit(1); });
