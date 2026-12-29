import path from 'node:path';

import { defineConfig } from 'playwright/test';

if (
  process.env.QA_RUN !== undefined &&
  !/^[a-zA-Z0-9_-]+$/.test(process.env.QA_RUN)
) {
  throw new Error('Use a simple directory name for QA_RUN');
}
const out = path.join(__dirname, '../.local', process.env.QA_RUN ?? 'browser');
export default defineConfig({
  testDir: __dirname,
  workers: 1,
  timeout: 75000,
  expect: { timeout: 12000 },
  outputDir: path.join(out, 'artifacts'),
  reporter: [
    ['list'],
    ['html', { outputFolder: path.join(out, 'html'), open: 'never' }],
    ['json', { outputFile: path.join(out, 'results.json') }],
    ['junit', { outputFile: path.join(out, 'results.xml') }],
  ],
  use: {
    baseURL: 'https://127.0.0.1:3104',
    ignoreHTTPSErrors: true,
    video: process.env.QA_RECORD ? 'on' : 'retain-on-failure',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: (['chromium', 'firefox', 'webkit'] as const).flatMap(
    (browserName) =>
      [false, true].map((mobile) => ({
        name: browserName + (mobile ? '-mobile' : ''),
        use: {
          browserName,
          viewport: mobile
            ? { width: 390, height: 844 }
            : { width: 1366, height: 850 },
        },
      })),
  ),
});
