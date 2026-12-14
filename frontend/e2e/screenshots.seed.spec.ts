// Pictures of the delivery timeline on the seed data (D-108), into docs/screenshots/.
// Run with: npm.cmd run screenshots. All data is synthetic.
import { expect, test } from "@playwright/test";
import { join } from "node:path";
import { signIn } from "./helpers";

const OUT = join(import.meta.dirname, "..", "..", "docs", "screenshots");

for (const size of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
  test(`delivery timeline at ${size.width} × ${size.height}`, async ({ page }) => {
    await page.setViewportSize(size);
    await signIn(page, "planner-1", "Backlog");
    await page.getByRole("link", { name: "Delivery timeline" }).click();
    await expect(page.getByText("Showing every delivery on its promised date.")).toBeVisible();
    await page.screenshot({ path: join(OUT, `delivery-timeline-${size.width}.png`), fullPage: true });
    await page.getByRole("button", { name: /^If PO-303 line 1 is 14 or more days late/ }).click();
    await expect(page.getByText(/^Showing PO-303 line 1/)).toBeVisible();
    await page.screenshot({ path: join(OUT, `delivery-timeline-late-${size.width}.png`), fullPage: true });
  });
}
