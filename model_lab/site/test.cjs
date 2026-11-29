'use strict';
const assert = require('node:assert/strict');
const {chromium} = require('playwright');

const url = process.env.LAB_URL || 'http://127.0.0.1:18081/';
const executablePath = process.env.BROWSER_PATH || '/usr/bin/chromium';

(async () => {
  const browser = await chromium.launch({executablePath, args: ['--no-sandbox']});
  try {
    for (const width of [1440, 390]) {
      const context = await browser.newContext({viewport: {width, height: 850}});
      const page = await context.newPage();
      const errors = [];
      const writes = [];
      page.on('pageerror', (error) => errors.push(error.message));
      page.on('request', (request) => {
        if (request.method() !== 'GET') writes.push(request.method());
      });
      const response = await page.goto(url);
      assert.equal(response.status(), 200);
      await page.locator('.destinations article').first().waitFor();
      assert.equal(await page.locator('.destinations article').count(), 6);
      await page.getByRole('link', {name: 'Åbn PM · Pointmodellen'}).click();
      await page.locator('#detail h2').waitFor();
      assert.equal(await page.locator('#detail h2').innerText(), 'pm.xPts');
      assert.match(await page.locator('#hits').innerText(), /301 af 301/);
      await page.locator('#query').fill('pm.scenarios');
      await page.locator('button[data-variable="pm.scenarios"]').click();
      await page.locator('#detail [data-dependency="timeline"]').first().click();
      assert.equal(await page.locator('#detail h2').innerText(), 'timeline');
      await page.locator('#query').fill('');
      await page.locator('#lifecycle').selectOption('unsupported');
      assert.match(await page.locator('#hits').innerText(), /3 af 301/);
      await page.locator('[data-view="parameters"]').click();
      assert((await page.getByText('Frossen parameterkilde').count()) > 10);
      await page.locator('[data-view="evidence"]').click();
      assert.equal(await page.getByRole('heading', {name:'PM og fælles scenarier'}).count(), 1);
      await page.locator('.scope-nav').getByRole('link', {name: 'Fælles variabler'}).click();
      await page.locator('#detail h2').waitFor();
      assert.equal(await page.locator('#detail h2').innerText(), 'math.shrinkage');
      assert.equal(await page.locator('#hits').innerText(), '70 af 70');
      await page.locator('.scope-nav').getByRole('link', {name: 'MM', exact:true}).click();
      await page.locator('#detail math').waitFor();
      assert.match(await page.locator('#hits').innerText(), /268 af 268/);
      await page.locator('#query').fill('physical.q');
      await page.locator('button[data-variable="physical.q"]').click();
      assert.equal(await page.locator('#detail h2').innerText(), 'physical.q');
      await page.locator('#detail [data-dependency="minute_pmf"]').first().click();
      assert.equal(await page.locator('#detail h2').innerText(), 'minute_pmf');
      await page.getByText(/^Indirekte input/).click();
      assert(await page.locator('details[open] [data-dependency]').count() > 2);
      assert.match(await page.locator('#detail a').getAttribute('href'), /161b67b6.*#L\d+-L\d+/);
      await page.locator('#query').fill('');
      await page.locator('#group').selectOption('source_contract');
      await page.locator('#type').selectOption('unknown');
      await page.locator('button[data-variable="unknown.provider_tackles_alias"]').click();
      assert.equal(await page.locator('#detail .badge').innerText(), 'Ukendt');
      assert.equal(await page.locator('#hits').innerText(), '2 af 268');
      for (const [name, title] of [['operator', 'MM-operator'], ['functions', 'Fælles matematiske funktioner'],
        ['parameters', 'Parametre og koefficienter'], ['evidence', 'Verificeret GW13-arkiv'], ['research', 'Forskningslog']]) {
        await page.locator('[data-view="' + name + '"]').click();
        assert.equal(await page.locator('#other h2').first().innerText(), title);
      }
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      assert.deepEqual(errors, []);
      assert.deepEqual(writes, []);
      console.log('Model Lab passed at ' + width + 'px');
      await context.close();
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
