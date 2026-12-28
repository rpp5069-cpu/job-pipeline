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
  },
  webServer: {
    command: 'python -m http.server 7777',
    port: 7777,
    reuseExistingServer: true,
    cwd: process.cwd(),
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1366, height: 768 } } },
    { name: 'phone',   use: { ...devices['Desktop Chrome'], viewport: { width: 390,  height: 844 }, isMobile: true, hasTouch: true } },
  ],
});
