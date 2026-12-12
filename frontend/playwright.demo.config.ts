// The three-minute demonstration on the shop's seed data (D-084). All data is synthetic.
// "check" runs the steps at full speed; "record" slows down, adds captions and saves the video.
import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

process.env.JRG_E2E_PASSWORD ??= `demo-${randomBytes(9).toString("hex")}`;
const python = process.env.PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "python");
const API_PORT = 8011;
const WEB_PORT = 5181;

export default defineConfig({
  testDir: "e2e",
  testMatch: "demo.spec.ts",
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${WEB_PORT}` },
  projects: [
    { name: "check", timeout: 60_000 },
    { name: "record", timeout: 300_000 },
  ],
  webServer: [
    {
      command: `${python} e2e/prepare_db.py --seed && ${python} ../manage.py runserver 127.0.0.1:${API_PORT} --noreload`,
      url: `http://127.0.0.1:${API_PORT}/api/schema/`,
      env: { JRG_DATABASE: join(tmpdir(), "jrg-demo.sqlite3"), JRG_E2E_PASSWORD: process.env.JRG_E2E_PASSWORD },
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
