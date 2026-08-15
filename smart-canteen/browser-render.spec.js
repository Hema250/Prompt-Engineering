const { test, expect } = require('@playwright/test');

test('seeded API data renders in the dashboard', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('http://127.0.0.1:5000/', { waitUntil: 'networkidle' });
  await page.locator('#loginForm').evaluate(form => form.requestSubmit());
  await expect(page.locator('#appView')).not.toHaveClass(/d-none/);
  await expect(page.locator('#kpis .kpi')).toHaveCount(6);
  await expect(page.locator('#kpis')).not.toContainText('No dashboard data available');
  await expect(page.locator('#foodTable tr')).toHaveCount(8);
  await expect(page.locator('#salesTable tr')).toHaveCount(200);
  await expect(page.locator('#inventoryTable tr')).toHaveCount(8);
  await expect(page.locator('#wasteKpis .kpi')).toHaveCount(4);
  await expect(page.locator('#salesChart')).toBeVisible();
  await expect(page.locator('#foodChart')).toBeVisible();
  await expect(page.locator('#wasteChart')).toBeVisible();
  expect(errors).toEqual([]);
});
