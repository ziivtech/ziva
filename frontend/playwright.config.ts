import { defineConfig, devices } from "@playwright/test";

/**
 * Browser checks against the running app (docker compose up). Every screen is checked at
 * desktop size first, then at phone size. Backend calls that would change real data are
 * replaced with fixed answers inside each test.
 */
export default defineConfig({
  testDir: "./e2e",
  outputDir: "./test-results",
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    colorScheme: "dark",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
});
