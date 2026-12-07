import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";

const venv = process.platform === "win32" ? "../../.venv/Scripts/python.exe" : "../../.venv/bin/python";
const python = existsSync(venv) ? venv : "python";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 90_000,
  expect: { timeout: 30_000 },
  workers: 1,
  reporter: [["list"], ["html", { open: "never" }], ["json", { outputFile: "../../evals/results/playwright.json" }]],
  use: { baseURL: "http://localhost:8123", screenshot: "only-on-failure" },
  webServer: {
    command: `"${python}" ../../scripts/run_local.py`,
    url: "http://localhost:8123/api/health",
    timeout: 120_000,
    env: {
      PORT: "8123", MODEL_PROFILE: "offline", GIGSIM_ERROR_RATE: "0",
      STATE_DIR: `apps/web/test-results-state/${Date.now()}`,
      GIGSIM_STATE: `apps/web/test-results-state/gigsim-${Date.now()}.json`,
    },
  },
});
