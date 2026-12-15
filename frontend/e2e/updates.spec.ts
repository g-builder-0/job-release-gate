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

  await expect(page.getByRole("region", { name: "Connection" })).toContainText("1 applied, 0 ignored, 1 failed");
  const failed = page.getByRole("table", { name: /^Failed/ }).getByRole("row").filter({ hasText: "E2E-2" });
  await expect(failed).toContainText("No purchase-order line PO-999 line 1");
  const applied = page.getByRole("table", { name: /latest/ }).getByRole("row").filter({ hasText: "E2E-1" });
  await expect(applied).toContainText("J-218 ships 2027-01-29, was 2027-01-22; Ready → At risk");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expectAccessible(page);

  await page.getByRole("button", { name: "Try again E2E-2" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("status")).toContainText("E2E-2: failed.");

  await applied.getByRole("link", { name: "J-218" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /J-218/ })).toBeVisible();
  await expect(page.getByText("At risk").first()).toBeVisible();
});
