// Sign-in, click counting and the accessibility check for the walk-through. Synthetic data.
import AxeBuilder from "@axe-core/playwright";
import { expect, type Locator, type Page } from "@playwright/test";

export const AS_OF = "2027-01-04";

/** Sign in as a demo user (D-071) and wait for their home screen. Not counted as clicks. */
export async function signIn(page: Page, username: string, home: string) {
  await page.goto(`/signin?as_of=${AS_OF}`);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(process.env.JRG_E2E_PASSWORD as string);
  await page.getByLabel("Password").press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: home })).toBeVisible();
}

/** Counts presses of buttons and links, the click budget's unit (D-070). */
export class Clicks {
  count = 0;
  async click(target: Locator) {
    this.count += 1;
    await target.click();
  }
  within(budget: number) {
    expect(this.count, `used ${this.count} clicks; budget ${budget}`).toBeLessThanOrEqual(budget);
  }
}

/** No serious or critical WCAG 2.1 A or AA violations on the page as it is now. */
export async function expectAccessible(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
}

/** A table row that contains the given text. */
export function row(page: Page, text: string | RegExp): Locator {
  return page.getByRole("row").filter({ hasText: text });
}
