// Screenshots of every screen at display and laptop sizes, into docs/screenshots/.
// Run with: npm.cmd run screenshots. All data is synthetic (tests/demo_shop.py).
import { expect, test, type Page } from "@playwright/test";
import { join } from "node:path";
import { AS_OF, signIn } from "./helpers";

const OUT = join(import.meta.dirname, "..", "..", "docs", "screenshots");
const SIZES = [
  { width: 1920, height: 1080 },
  { width: 1366, height: 768 },
];

async function shoot(page: Page, name: string, fullPage = true) {
  const { width } = page.viewportSize() ?? { width: 0 };
  await expect(page.getByRole("status").filter({ hasText: /^Loading / })).toHaveCount(0);
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: join(OUT, `${name}-${width}.png`), fullPage });
}

for (const size of SIZES) {
  test.describe(`${size.width} × ${size.height}`, () => {
    test.use({ viewport: size });

    test("sign-in", async ({ page }) => {
      await page.goto(`/signin?as_of=${AS_OF}`);
      await expect(page.getByLabel("Username")).toBeVisible();
      await shoot(page, "sign-in");
    });

    test("release board, also full screen", async ({ page }) => {
      await signIn(page, "production-supervisor-1", "Release board");
      await shoot(page, "release-board");
      await page.getByRole("button", { name: "Show full screen" }).click();
      await expect(page.locator("body")).toHaveClass(/board-full/);
      await shoot(page, "release-board-full-screen", false);
    });

    test("job screen, also with a proposal open", async ({ page }) => {
      await signIn(page, "buyer-1", "Shortages");
      await shoot(page, "shortages");
      await page.getByLabel("Job number").fill("J-80");
      await page.getByLabel("Job number").press("Enter");
      await expect(page.getByRole("region", { name: "Next step" })).toBeVisible();
      await shoot(page, "job");
      await page.getByRole("button", { name: "Propose a substitute for OL-5" }).click();
      await page.getByLabel("Substitute part number").fill("OL-10");
      await shoot(page, "job-propose");
    });

    test("substitution reviews and a request that cannot be approved", async ({ page }) => {
      await signIn(page, "engineer-1", "Substitution reviews");
      await shoot(page, "substitution-reviews");
      await page.getByRole("row").filter({ hasText: "OL-10 → OL-5" }).click();
      await expect(page.getByRole("note", { name: "This can't be approved" })).toBeVisible();
      await shoot(page, "substitution-request-refused");
    });

    test("data problems, receiving, backlog and rules", async ({ page }) => {
      await signIn(page, "data-technician-1", "Data problems");
      await shoot(page, "data-problems");
      for (const [link, name] of [
        ["Receiving", "receiving"],
        ["Backlog", "backlog"],
        ["Rules", "rules"],
      ] as const) {
        await page.getByRole("navigation", { name: "Screens" }).getByRole("link", { name: link }).click();
        await expect(page.getByRole("heading", { level: 1, name: link })).toBeVisible();
        await shoot(page, name);
      }
    });
  });
}
