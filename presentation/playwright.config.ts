import { defineConfig, devices } from "@playwright/test";

const PORT = 4173;

/** Tests run against the static build, the same files that are shown on stage. */
export default defineConfig({
  testDir: "./tests",
  timeout: 30_000,
  reporter: "list",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    ...devices["Desktop Chrome"],
    viewport: { width: 1600, height: 900 },
    // PLAYWRIGHT_CHANNEL=msedge uses the installed Edge instead of Playwright's Chromium.
    channel: process.env.PLAYWRIGHT_CHANNEL,
  },
  webServer: {
    command: "node scripts/serve-static.mjs",
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: true,
  },
});
