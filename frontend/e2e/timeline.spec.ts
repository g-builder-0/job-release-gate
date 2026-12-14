// Slice 10 case 15 and the seed-data example: the delivery timeline in a real browser.
// Runs on the seed data in seed_data/ (D-108); all data is synthetic.
import { expect, test } from "@playwright/test";
import { expectAccessible, signIn } from "./helpers";

const WEEK = "If PO-303 line 1 is 7 or more days late, J-218 will miss its promised date.";
const FORTNIGHT = "If PO-303 line 1 is 14 or more days late, J-224 will miss its promised date too.";

test("the timeline says which delay hurts which job, and shows it, by keyboard alone", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await signIn(page, "planner-1", "Backlog");
  const link = page.getByRole("link", { name: "Delivery timeline" });
  await link.focus();
  await page.keyboard.press("Enter");
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

  await expect(page.getByRole("button", { name: WEEK })).toBeVisible();
  await expect(page.getByRole("button", { name: FORTNIGHT })).toBeVisible();
  expect(await fits()).toBe(true);
  await expectAccessible(page);

  await page.getByRole("button", { name: FORTNIGHT }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Showing PO-303 line 1 arriving on 2027-01-29.")).toBeInViewport();
  const changed = page.getByRole("list", { name: "Jobs that change" }).getByRole("listitem");
  const job = changed.filter({ hasText: "J-224" });
  await expect(job).toContainText("ships 2027-02-05, promised 2027-02-04");
  await expect(job).toContainText("At risk");
  await expect(job).toBeInViewport();
  expect(await fits()).toBe(true);
  await expectAccessible(page);

  // The last sentence is below the fold; what it shows must not be.
  await page.getByRole("button", { name: /^If PO-115 line 1, already overdue/ }).click();
  await expect(page.getByText(/^Showing PO-115 line 1/)).toBeInViewport();

  await page.getByRole("button", { name: "Back to the promised dates" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Showing every delivery on its promised date.")).toBeVisible();
});
