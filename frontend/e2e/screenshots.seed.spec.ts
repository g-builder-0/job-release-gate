// Pictures of the delivery timeline (D-108) and delivery updates on the seed data, into
// docs/screenshots/. The timeline comes first, because the updates change PO-303's date.
// Run with: npm.cmd run screenshots. All data is synthetic.
import { expect, test, type APIRequestContext } from "@playwright/test";
import { createHmac } from "node:crypto";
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

for (const size of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
  test(`work centers at ${size.width} × ${size.height}`, async ({ page }) => {
    await page.setViewportSize(size);
    await signIn(page, "production-supervisor-1", "Release board");
    await page.getByRole("link", { name: /^Work centers/ }).click();
    await expect(page.getByRole("button", { name: /^Set days/ })).toBeVisible();
    await page.screenshot({ path: join(OUT, `work-centers-${size.width}.png`), fullPage: true });
  });
}

/** Sign and send one synthetic update, as a supplier would. A repeat changes nothing. */
async function send(request: APIRequestContext, message: Record<string, unknown>) {
  const body = JSON.stringify({ sender: "Synthetic Supply", line_number: 1, ...message });
  const digest = createHmac("sha256", process.env.JRG_DELIVERY_UPDATE_SECRET as string).update(body).digest("hex");
  await request.post("/api/delivery-updates/incoming/", {
    data: body,
    headers: { "Content-Type": "application/json", "X-Signature": `sha256=${digest}` },
  });
}

for (const size of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
  test(`delivery updates at ${size.width} × ${size.height}`, async ({ page, request }) => {
    await send(request, { message_id: "SUP-1001", sent_at: "2027-01-04T09:00:00Z", po_number: "PO-303", event: "new_date", date: "2027-01-22" });
    await send(request, { message_id: "SUP-0998", sent_at: "2027-01-04T08:00:00Z", po_number: "PO-303", event: "shipped", date: "2027-01-15" });
    await send(request, { message_id: "CAR-2040", sent_at: "2027-01-04T10:30:00Z", po_number: "PO-310", event: "shipped", date: "2027-01-11", sender: "Synthetic Freight" });
    await page.setViewportSize(size);
    await signIn(page, "buyer-1", "Shortages");
    await page.getByRole("link", { name: /^Delivery updates/ }).click();
    await expect(page.getByRole("region", { name: "Connection" })).toContainText("1 applied · 1 ignored · 1 failed");
    await page.screenshot({ path: join(OUT, `delivery-updates-${size.width}.png`), fullPage: true });
  });
}
