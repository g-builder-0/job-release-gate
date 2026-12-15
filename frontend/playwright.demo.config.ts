// The three-minute demonstration on the shop's seed data (D-084). All data is synthetic.
// "check" runs the steps at full speed, with the delivery timeline (D-108) and then delivery updates,
// which change the data; "record" slows down, adds captions and saves the video.
import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

process.env.JRG_E2E_PASSWORD ??= `demo-${randomBytes(9).toString("hex")}`;
// A new secret for each run, so none is committed (D-110), and the seed data's clock (D-119).
process.env.JRG_DELIVERY_UPDATE_SECRET ??= `demo-${randomBytes(16).toString("hex")}`;
const CLOCK = "2027-01-04T12:00:00Z";
const python = process.env.PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "python");
const API_PORT = 8011;
const WEB_PORT = 5181;

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${WEB_PORT}` },
  projects: [
    { name: "check", testMatch: ["demo.spec.ts", "timeline.spec.ts", "updates.spec.ts"], timeout: 60_000 },
    { name: "record", testMatch: "demo.spec.ts", timeout: 300_000 },
    { name: "screenshots", testMatch: "screenshots.seed.spec.ts" },
  ],
  webServer: [
    {
      command: `${python} e2e/prepare_db.py --seed && ${python} ../manage.py runserver 127.0.0.1:${API_PORT} --noreload`,
      url: `http://127.0.0.1:${API_PORT}/api/schema/`,
      env: {
        JRG_DATABASE: join(tmpdir(), "jrg-demo.sqlite3"),
        JRG_E2E_PASSWORD: process.env.JRG_E2E_PASSWORD,
        JRG_DELIVERY_UPDATE_SECRET: process.env.JRG_DELIVERY_UPDATE_SECRET,
        JRG_CLOCK: CLOCK,
      },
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
