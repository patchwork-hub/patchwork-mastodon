// Verify the two development instances separately, without saving cookies.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const dir = path.join(__dirname, '../.local');
(async () => {
  const browser = await chromium.launch();
  try {
    for (const i of [0, 1]) {
      const origin = 'https://127.0.0.1:' + (3100 + i);
      const ctx = await browser.newContext({
        ignoreHTTPSErrors: true,
        baseURL: origin,
      });
      await ctx.route('**/*', (route) => {
        const url = new URL(route.request().url());
        return url.origin === origin ? route.continue() : route.abort();
      });
      const page = await ctx.newPage();
      page.setDefaultTimeout(45000);
      await page.goto('/auth/sign_in');
      await page.locator('#user_email').fill('owner@example.test');
      await page
        .locator('#user_password')
        .fill(fs.readFileSync(path.join(dir, 'auth' + i, 'owner'), 'utf8'));
      await page.locator('#user_password').press('Enter');
      await page.waitForURL((url) => !url.pathname.includes('sign_in'));
      for (const route of [
        '/admin/dashboard',
        '/admin/accounts',
        '/letter_opener',
      ]) {
        const res = await page.goto(route);
        if (!res.ok() || !new URL(page.url()).pathname.startsWith(route))
          throw Error(
            'Unexpected owner response ' + route + ' ' + res.status(),
          );
        console.log('PASS', origin, route);
        if (route === '/admin/dashboard')
          await page.screenshot({ path: path.join(dir, 'owner' + i + '.png') });
      }
      await ctx.close();
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e.name, e.message.split('\n')[0]);
  process.exitCode = 1;
});
