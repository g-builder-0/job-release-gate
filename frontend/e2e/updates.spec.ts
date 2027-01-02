// Slice 11 cases 15, 16 and Example E: delivery updates in a real browser, on the seed data.
// Runs after the timeline test, because the update it sends changes PO-303's date. All data is
// synthetic, and the secret is made new for each run by playwright.demo.config.ts.
import { expect, test, type APIRequestContext } from "@playwright/test";
import { createHmac } from "node:crypto";
import { expectAccessible, signIn } from "./helpers";

async function send(request: APIRequestContext, message: Record<string, unknown>) {
  const body = JSON.stringify({ sender: "Synthetic Supply", sent_at: "2027-01-04T09:00:00Z", line_number: 1, ...message });
  const digest = createHmac("sha256", process.env.JRG_DELIVERY_UPDATE_SECRET as string).update(body).digest("hex");
  return request.post("/api/delivery-updates/incoming/", {
    data: body,
    headers: { "Content-Type": "application/json", "X-Signature": `sha256=${digest}` },
  });
}

test("a supplier's new date shows on the buyer's screen with the job it changed", async ({ page, request }) => {
  const late = await send(request, { message_id: "E2E-1", po_number: "PO-303", event: "new_date", date: "2027-01-22" });
  expect(late.status()).toBe(200);
  const unknown = await send(request, { message_id: "E2E-2", po_number: "PO-999", event: "shipped", date: "2027-01-20" });
  expect(unknown.status()).toBe(422);

  await page.setViewportSize({ width: 1366, height: 768 });
  await signIn(page, "buyer-1", "Shortages");
  const link = page.getByRole("link", { name: /^Delivery updates/ });
  await expect(link).toHaveText(/1 waiting/);
  await link.focus();
  await page.keyboard.press("Enter");

  const connection = page.getByRole("region", { name: "Connection" });
  await expect(connection).toContainText("✓Receiving updates");
  await expect(connection).toContainText("1 applied · 0 ignored · 1 failed");
  const rows = page.getByRole("table", { name: /^Messages/ }).getByRole("row");
  const failed = rows.filter({ hasText: "PO-999 line 1" });
  await expect(failed).toHaveCount(1);
  await expect(failed).toContainText("No purchase-order line PO-999 line 1");
  const applied = rows.filter({ hasText: "PO-303 line 1" });
  // It was 2027-01-22 until the recorded demonstration, which runs first, approved a part for the
  // more urgent J-116. That job now takes its turn in Wiring, a day ahead of J-218 (Slice 22).
  await expect(applied).toContainText("J-218 ships 2027-01-29, was 2027-01-25; Ready → At risk");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expectAccessible(page);

  await failed.getByRole("button", { name: "Try again: PO-999 line 1 from Synthetic Supply" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("status")).toContainText("PO-999 line 1: failed.");

  await applied.getByRole("link", { name: "J-218" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /J-218/ })).toBeVisible();
  await expect(page.getByText("At risk").first()).toBeVisible();
});
