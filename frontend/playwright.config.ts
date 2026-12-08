import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 30_000,
  workers: 1,
  use: {
    baseURL: process.env.FRONTEND_URL ?? "http://localhost:3000",
    browserName: "chromium",
    trace: "retain-on-failure",
  },
  reporter: "list",
  webServer: {
    command: "npm run start",
    url: "http://localhost:3000",
    timeout: 30_000,
    reuseExistingServer: !process.env.CI,
  },
});
