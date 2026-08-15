const { chromium } = require('C:/Users/jhema/AppData/Local/npm-cache/_npx/e41f203b7505f1fb/node_modules/playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  const failed = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => failed.push(`${request.url()}: ${request.failure().errorText}`));
  await page.goto('http://127.0.0.1:5000/', { waitUntil: 'networkidle' });
  await page.locator('#loginForm').evaluate(form => form.requestSubmit());
  await page.waitForSelector('#appView:not(.d-none)');
  await page.waitForTimeout(500);
  const result = await page.evaluate(() => ({
    kpis: document.querySelectorAll('#kpis .kpi').length,
    foodRows: document.querySelectorAll('#foodTable tr').length,
    salesRows: document.querySelectorAll('#salesTable tr').length,
    inventoryRows: document.querySelectorAll('#inventoryTable tr').length,
    wasteCards: document.querySelectorAll('#wasteKpis .kpi').length,
    charts: ['salesChart', 'foodChart', 'wasteChart', 'analyticsChart'].map(id => ({
      id, visible: getComputedStyle(document.getElementById(id)).display !== 'none',
      empty: Boolean(document.getElementById(id).parentElement.querySelector('.chart-empty')),
    })),
  }));
  console.log(JSON.stringify({ result, errors, failed }));
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
