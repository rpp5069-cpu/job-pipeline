// @ts-check
const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './tests',
  timeout: 30000,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: 'http://localhost:7777',
    trace: 'retain-on-failure',
    // CHROME_PATH points at Google Chrome (H.264 playback); unset uses Playwright's own browser.
    launchOptions: process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {},
  },
  webServer: {
    // http-server answers Range requests, which the video tour test needs to seek.
    command: 'npx http-server -p 7777 -c-1 -s',
    port: 7777,
    reuseExistingServer: true,
    cwd: process.cwd(),
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1366, height: 768 } } },
    { name: 'phone',   use: { ...devices['Desktop Chrome'], viewport: { width: 390,  height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
