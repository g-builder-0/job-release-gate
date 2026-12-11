// Browser walk-through of the Slice 5 task scripts (D-071). All data is synthetic.
import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

// A fresh test password per run, for the throwaway demo users only. Set here, in the main
// process, so every worker inherits the same value.
process.env.JRG_E2E_PASSWORD ??= `e2e-${randomBytes(9).toString("hex")}`;
const database = join(tmpdir(), "jrg-e2e.sqlite3");
// The rules with R-09 unreviewed, so task RA-1 has a rule to approve (D-078).
const rules = join(tmpdir(), "jrg-e2e-rules.json");
const python = process.env.PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "python");
const API_PORT = 8010;
const WEB_PORT = 5180;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "tasks",
      testMatch: "tasks.spec.ts",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 768 } },
    },
    {
      name: "screenshots",
      testMatch: "screenshots.spec.ts",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      // A new demo database on every run, then Django on it.
      command: `${python} e2e/prepare_db.py && ${python} ../manage.py runserver 127.0.0.1:${API_PORT} --noreload`,
      url: `http://127.0.0.1:${API_PORT}/api/schema/`,
      env: { JRG_DATABASE: database, JRG_RULE_FILE: rules, JRG_E2E_PASSWORD: process.env.JRG_E2E_PASSWORD },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx vite --host 127.0.0.1 --port ${WEB_PORT} --strictPort`,
      url: `http://127.0.0.1:${WEB_PORT}`,
      env: { API_TARGET: `http://127.0.0.1:${API_PORT}`, PORT: String(WEB_PORT) },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
