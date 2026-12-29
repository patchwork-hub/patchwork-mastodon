import fs from 'node:fs';
import path from 'node:path';

import type { Page } from 'playwright/test';
import { test, expect } from 'playwright/test';
// Rate limits are part of the server under test. Wait for a short IP
// window once. Surface longer limits rather than silently skipping a test.
async function login(page: Page, name: string, invalid = false) {
  const password = invalid
    ? 'wrong'
    : fs.readFileSync(path.join(__dirname, '../.local/auth4', name), 'utf8');
  for (let attempt = 0; attempt < 2; attempt++) {
    await page.goto('/auth/sign_in');
    await page.locator('#user_email').fill(name + '@example.test');
    await page.locator('#user_password').fill(password);
    const submitted = page.waitForResponse(
      (r) =>
        r.request().method() === 'POST' && r.url().endsWith('/auth/sign_in'),
    );
    await page.locator('#user_password').press('Enter');
    const response = await submitted;
    if (response.status() !== 429) {
      if (!invalid) await expect(page).not.toHaveURL(/sign_in/);
      return;
    }
    const reset = response.headers()['x-ratelimit-reset'];
    if (!reset) throw new Error('Missing reset time on throttled sign-in');
    const delay = Date.parse(reset) - Date.now() + 1500;
    if (attempt || !Number.isFinite(delay) || delay > 303000) {
      throw new Error('Local sign-in throttled until ' + reset);
    }
    test.setTimeout(test.info().timeout + Math.max(0, delay));
    await test.step('Wait for the sign-in window to reset', async () => {
      await new Promise((resolve) => setTimeout(resolve, Math.max(0, delay)));
    });
  }
}
test('Public instance metadata and about page @smoke', async ({ page }) => {
  const res = await page.request.get('/api/v2/instance');
  expect(((await res.json()) as { version: string }).version).toContain(
    '4.7.7',
  );
  await page.goto('/about');
  await expect(page.locator('body')).toContainText(/About|Mastodon/i);
});
test('Invalid credentials stay signed out @smoke', async ({ page }) => {
  await login(page, 'unknown', true);
  await expect(page.locator('.flash-message, .alert')).toBeVisible();
});
test('Owner dashboard @smoke', async ({ page }, info) => {
  await login(page, 'owner');
  await page.goto('/admin/dashboard');
  await expect(page.locator('body')).toContainText(/dashboard/i);
  await page.screenshot({ path: info.outputPath('dashboard.png') });
});
test('User home and permissions @smoke', async ({ page }, info) => {
  await login(page, 'alice');
  await page.goto('/home');
  await expect(page.locator('body')).toContainText(/Home|Welcome/);
  await page.screenshot({ path: info.outputPath('home.png') });
  expect(
    (await page.request.get('/admin/dashboard', { maxRedirects: 0 })).status(),
  ).not.toBe(200);
});

test('Channel account signs in and opens preferences @newsmast', async ({
  page,
}) => {
  await login(page, 'channel_test');
  await page.goto('/settings/preferences/appearance');
  await expect(page.locator('body')).toContainText(/Appearance/i);
});
test.describe('Recorded composer journey', () => {
  test('Local-only post appears in home @newsmast', async ({ page }, info) => {
    test.skip(
      info.project.name !== 'chromium',
      'Desktop composer reference capture',
    );
    const text = 'Private to this QA instance ' + String(Date.now());
    await login(page, 'alice');
    await page.goto('/home');
    const form = page.locator('.compose-form').first();
    await form
      .getByRole('button', {
        name: /Federated|Allow post to reach other instances/i,
      })
      .click();
    await page.getByText('Restrict this post only to my instance').click();
    await form.locator('textarea').last().fill(text);
    const created = page.waitForResponse(
      (r) =>
        r.url().endsWith('/api/v1/statuses') && r.request().method() === 'POST',
    );
    await form.getByRole('button', { name: 'Post', exact: true }).click();
    const res = await created;
    expect(res.ok()).toBeTruthy();
    const status = (await res.json()) as { id: string; local_only: boolean };
    try {
      await expect(
        page
          .locator('.status__content__text')
          .filter({ hasText: text })
          .first(),
      ).toBeVisible();
      await page.screenshot({ path: info.outputPath('post.png') });
      expect(status.local_only).toBe(true);
    } finally {
      const token = fs.readFileSync(
        path.join(__dirname, '../.local/auth4/alice.token'),
        'utf8',
      );
      expect(
        (
          await page.request.delete('/api/v1/statuses/' + status.id, {
            headers: { Authorization: 'Bearer ' + token },
          })
        ).ok(),
      ).toBeTruthy();
    }
  });
});
test('Moderator opens reports and accounts @moderation', async ({ page }) => {
  await login(page, 'moderator');
  for (const url of ['/admin/reports', '/admin/accounts']) {
    const response = await page.goto(url);
    expect(response?.status()).toBe(200);
    await expect(page).toHaveURL(new RegExp(url));
  }
});
test('Administrator opens settings and audit log @moderation', async ({
  page,
}) => {
  await login(page, 'admin');
  for (const url of ['/admin/settings/branding', '/admin/action_logs']) {
    const response = await page.goto(url);
    expect(response?.status()).toBe(200);
    await expect(page).toHaveURL(new RegExp(url));
  }
});
test('Image upload, description and scheduled post @media', async ({
  request,
}) => {
  const auth = {
    Authorization:
      'Bearer ' +
      fs.readFileSync(
        path.join(__dirname, '../.local/auth4/alice.token'),
        'utf8',
      ),
  };
  const image = fs.readFileSync(
    path.join(__dirname, '../../public/avatars/original/missing.png'),
  );
  const response = await request.post('/api/v2/media', {
    headers: auth,
    multipart: {
      file: { name: 'fixture.png', mimeType: 'image/png', buffer: image },
      description: 'QA fixture avatar',
    },
  });
  expect(response.ok()).toBeTruthy();
  const media = (await response.json()) as { id: string; description: string };
  expect(media.description).toBe('QA fixture avatar');
  await expect
    .poll(async () =>
      (
        await request.get('/api/v1/media/' + media.id, { headers: auth })
      ).status(),
    )
    .toBe(200);
  const status = await request.post('/api/v1/statuses', {
    headers: auth,
    data: {
      status: 'QA media scheduling',
      media_ids: [media.id],
      scheduled_at: new Date(Date.now() + 86400000).toISOString(),
    },
  });
  expect(status.ok()).toBeTruthy();
  const item = (await status.json()) as { id: string; scheduled_at: string };
  expect(item.scheduled_at).toBeTruthy();
  const url = '/api/v1/scheduled_statuses/' + item.id;
  try {
    expect((await request.get(url, { headers: auth })).status()).toBe(200);
  } finally {
    expect((await request.delete(url, { headers: auth })).ok()).toBeTruthy();
  }
});
