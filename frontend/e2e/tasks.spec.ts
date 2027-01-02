// Slice 5 case 12: every task script in the spec, within its click budget, in order (D-070).
// All data is synthetic: the demo data is built by tests/demo_shop.py.
import { expect, test } from "@playwright/test";
import { AS_OF, Clicks, expectAccessible, row, signIn } from "./helpers";

test.describe.configure({ mode: "serial" });

test("DT-1 to DT-3: data technician", async ({ page }) => {
  await signIn(page, "data-technician-1", "Data problems");
  const clicks = new Clicks();

  // DT-1: which jobs have a data problem and why (0 clicks).
  const problem = row(page, "J-85");
  await expect(problem).toContainText("R-07");
  await expect(problem).toContainText("The drawing is at revision B but the job is at revision A. Make them match.");
  await expect(page.getByRole("row")).toHaveCount(2); // header and J-85
  await expectAccessible(page);
  clicks.within(0);

  // DT-2: open that job and see every rule result (1 click).
  await clicks.click(problem);
  await expect(page.getByRole("heading", { level: 1, name: "Job J-85" })).toBeVisible();
  const rules = page.getByRole("table", { name: "Each compliance rule's result for this job" });
  for (const id of ["R-01", "R-02", "R-03", "R-04", "R-05", "R-06", "R-07", "R-08", "R-09"]) {
    await expect(rules.getByRole("cell", { name: id, exact: true })).toBeVisible();
  }
  await expectAccessible(page);
  clicks.within(1);

  // DT-3: J-81's ratings and revisions are clean (0 clicks; the job number is typed).
  const typed = new Clicks();
  await page.getByLabel("Job number").fill("J-81");
  await page.getByLabel("Job number").press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: "Job J-81" })).toBeVisible();
  const results = page.getByRole("table", { name: "Each compliance rule's result for this job" });
  await expect(row(page, "R-02")).toContainText("Pass");
  await expect(results.getByRole("row").filter({ hasText: "R-07" })).toContainText("Pass");
  typed.within(0);
});

test("B-1 to B-3: buyer", async ({ page }) => {
  await signIn(page, "buyer-1", "Shortages");
  const clicks = new Clicks();

  // B-1: the shortage that blocks the most jobs (0 clicks).
  const first = page.getByRole("row").nth(1);
  await expect(first).toContainText("PB-1");
  await expect(first).toContainText("J-84");
  // B-2: purchase-order lines already counted, with promise dates (0 clicks).
  await expect(first).toContainText("PO-40 line 1: 2, promised 2027-01-15");
  await expectAccessible(page);
  clicks.within(0);

  // B-3: propose OL-10 for J-80 line 3 and see before and after (3 clicks).
  await page.getByLabel("Job number").fill("J-80");
  await page.getByLabel("Job number").press("Enter");
  const step = page.getByRole("region", { name: "Next step" });
  await expect(step).toContainText("OL-5 is rated too low. Propose a part rated at least 10,000 A.");
  await expect(row(page, "Rating too low: 5,000 A, needs 10,000 A")).toContainText("OL-5");
  await expectAccessible(page);
  // Slice 28: the job has no place in the forecast until R-03 is fixed.
  await expect(page.getByRole("table", { name: /no work-center time is set aside for the job/ })).toBeVisible();
  await clicks.click(step.getByRole("button", { name: "Propose a substitute for OL-5" }));
  await page.getByLabel("Substitute part number").fill("OL-10");
  await page.getByLabel("Reason").fill("OL-5 is rated below the job's requirement.");
  await clicks.click(page.getByRole("button", { name: "Send request" }));
  const sent = page.getByRole("status").filter({ hasText: "Request sent" });
  await expect(sent.getByLabel("Before")).toContainText("Blocked");
  await expect(sent.getByLabel("After")).toContainText("Ready with deviations");
  await expectAccessible(page);
  clicks.within(3);
});

test("E-1 to E-3: engineer", async ({ page }) => {
  await signIn(page, "engineer-1", "Substitution reviews");
  const clicks = new Clicks();

  // E-1: requests waiting for a decision (0 clicks).
  const j80 = row(page, "OL-5 → OL-10");
  await expect(j80).toContainText("J-80");
  await expect(j80).toContainText("Requested");
  const waiting = page.getByRole("link", { name: "Substitution reviews 2 waiting" });
  await expect(waiting).toBeVisible();
  await expectAccessible(page);
  clicks.within(0);

  // E-2: approve J-80's request with a reason (2 clicks).
  await clicks.click(j80);
  await page.getByLabel("Reason for the decision").fill("OL-10 meets the 10,000 A requirement.");
  await clicks.click(page.getByRole("button", { name: "Approve" }));
  await expect(page.locator(".lead")).toContainText("Approved");
  await expect(page.getByLabel("After")).toContainText("Ready with deviations");
  clicks.within(2);

  // E-3: see why OL-5 for J-81 cannot be approved, then reject it (3 clicks). Since Slice 9 the
  // reason shows before anyone tries, so there is nothing to press.
  const refused = new Clicks();
  await page.getByRole("link", { name: "Substitution reviews" }).click(); // back to the home screen
  await refused.click(row(page, "OL-10 → OL-5"));
  const warning = page.getByRole("note", { name: "This can't be approved" });
  await expect(warning).toContainText("With OL-5 on line 3, J-81 would fail a compliance rule.");
  await expect(warning).toContainText("R-03: OL-5 is rated 5000 A, below the required 10000 A.");
  await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
  await expectAccessible(page);
  await page.getByLabel("Reason for rejecting").fill("Rated below the requirement.");
  await refused.click(page.getByRole("button", { name: "Reject" }));
  await expect(page.locator(".lead")).toContainText("Rejected");
  await expect(page.getByRole("link", { name: "Substitution reviews", exact: true })).toBeVisible(); // none waiting
  refused.within(3);
});

test("PS-1 to PS-3: production supervisor", async ({ page }) => {
  await signIn(page, "production-supervisor-1", "Release board");
  const clicks = new Clicks();

  // PS-1: which jobs can start (0 clicks): ready first, then ready with deviations.
  const rows = page.getByRole("row");
  await expect(rows.nth(1)).toContainText("J-81");
  await expect(rows.nth(1)).toContainText("Ready");
  await expect(rows.nth(2)).toContainText("J-80");
  await expect(rows.nth(2)).toContainText("Ready with deviations");
  // PS-3: why J-84 is blocked (0 clicks).
  await expect(row(page, "J-84")).toContainText("Short 1 of PB-1.");
  await expectAccessible(page);
  clicks.within(0);

  // Slice 24 case 11: the import time is on screen once, in the top bar or the full-screen footer.
  const imported = page.getByText(/^ERP data imported \d{4}-\d\d-\d\d \d\d:\d\d/).filter({ visible: true });
  await expect(imported).toHaveCount(1);

  // PS-2: full screen (1 click).
  await clicks.click(page.getByRole("button", { name: "Show full screen" }));
  await expect(page.locator("body")).toHaveClass(/board-full/);
  await expect(page.getByRole("navigation", { name: "Screens" })).toBeHidden();
  await expect(page.getByText("All data is synthetic.")).toBeInViewport();
  await expect(imported).toHaveCount(1);
  await expect(imported).toBeInViewport();
  await expect(rows).toHaveCount(7);
  await expectAccessible(page);
  clicks.within(1);
  await page.getByRole("button", { name: "Leave full screen" }).click();
  await expect(page.getByRole("navigation", { name: "Screens" })).toBeVisible();
});

test("W-1 to W-3: warehouse", async ({ page }) => {
  await signIn(page, "warehouse-1", "Receiving");
  const clicks = new Clicks();

  // W-1 and W-2 (0 clicks).
  const receipt = row(page, "REC-1");
  await expect(receipt).toContainText("PB-1");
  await expect(receipt).toContainText("Pending");
  await expect(receipt).toContainText("J-84");
  const po = row(page, "PO-40 line 1");
  await expect(po).toContainText("PB-1");
  await expect(po).toContainText("J-84");
  await expectAccessible(page);
  clicks.within(0);

  // W-3: open a job that waits for a receipt (1 click).
  await clicks.click(receipt.getByRole("link", { name: "J-84" }));
  await expect(page.getByRole("heading", { level: 1, name: "Job J-84" })).toBeVisible();
  clicks.within(1);
});

test("P-1 to P-3: planner", async ({ page }) => {
  await signIn(page, "planner-1", "Backlog");
  const clicks = new Clicks();

  // P-1: a count per verdict that adds up to the number of jobs (0 clicks).
  const tiles = page.getByRole("list", { name: "Jobs by verdict" }).getByRole("listitem");
  await expect(tiles).toHaveCount(6); // five verdicts and "All jobs", once loaded
  const counts = await tiles.locator(".count").allTextContents();
  const total = Number(counts.pop());
  expect(counts.map(Number).reduce((a, b) => a + b, 0)).toBe(total);
  expect(total).toBe(6);
  // P-2: ship dates after the promised date (0 clicks).
  const late = page.getByRole("table", { name: "Jobs that will ship late" });
  await expect(late.getByRole("row")).toHaveCount(2);
  await expect(late.getByRole("row").nth(1)).toContainText("J-82");
  await expect(late.getByRole("row").nth(1)).toContainText("2027-01-04");
  await expect(late.getByRole("row").nth(1)).toContainText("2027-01-05");
  // P-3: the shortages behind blocked jobs (0 clicks).
  const behind = page.getByRole("table", { name: "Short parts that block jobs" });
  await expect(behind.getByRole("row").nth(1)).toContainText("PB-1");
  await expect(behind.getByRole("row").nth(1)).toContainText("J-84");
  await expectAccessible(page);
  clicks.within(0);
});

test("PS-4: a production supervisor sets the days for a step that ran over (Slice 22)", async ({ page }) => {
  await signIn(page, "production-supervisor-1", "Release board");
  const clicks = new Clicks();
  await clicks.click(page.getByRole("link", { name: /^Work centers/ }));
  const step = row(page, "J-86");
  await expect(step).toContainText("1 day, assumed");
  await expectAccessible(page);
  await clicks.click(step.getByRole("button", { name: "Set days for J-86 step 10" }));
  await page.getByLabel("Working days still needed, counting today").fill("3");
  await page.getByLabel("Reason").fill("Rework on two terminals.");
  await expectAccessible(page);
  await clicks.click(page.getByRole("button", { name: "Save" }));
  await expect(step).toContainText("3 of 3 days set by production-supervisor-1 from 2027-01-04: Rework on two terminals.");
  clicks.within(3);
});

test("RA-1: rule approver", async ({ page }) => {
  await signIn(page, "rule-approver-1", "Rules");
  const clicks = new Clicks();

  const r09 = row(page, /^R-09/);
  await expect(r09).toContainText("Unreviewed");
  await expectAccessible(page);
  await clicks.click(r09.getByRole("button", { name: "Approve R-09" }));
  const dialog = page.getByRole("dialog", { name: "Approve R-09?" });
  await expect(dialog).toBeVisible();
  await expectAccessible(page);
  await clicks.click(dialog.getByRole("button", { name: "Approve R-09" }));
  await expect(r09).toContainText("Reviewed");
  await expect(r09).toContainText("rule-approver-1");
  clicks.within(2);
});

test("a signed-out visitor is sent to sign in, and a wrong password is refused plainly", async ({ page }) => {
  await page.goto(`/board?as_of=${AS_OF}`);
  await expect(page.getByRole("heading", { name: "Job Release Gate" })).toBeVisible();
  await page.getByLabel("Username").fill("buyer-1");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByLabel("Password").press("Enter");
  await expect(page.getByRole("alert")).toContainText(
    "That username and password don't match. Check them and try again.",
  );
  await expectAccessible(page);
});

test("the full-screen board says when it is not showing today (Slice 23 case 7)", async ({ page }) => {
  await signIn(page, "production-supervisor-1", "Release board");
  await page.getByRole("button", { name: "Show full screen" }).click();
  await expect(page.locator("body")).toHaveClass(/board-full/);
  const notice = page.getByRole("note", { name: "Date" });
  await expect(notice).toContainText(`Showing ${AS_OF}, not today.`);
  await expectAccessible(page);
  await notice.getByRole("button", { name: "Back to today" }).click();
  await expect(notice).toHaveCount(0);
});

test("no screen scrolls sideways at 1366 pixels wide (Slice 7 case 9)", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await signIn(page, "rule-approver-1", "Rules");
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  const links = page.getByRole("navigation", { name: "Screens" }).getByRole("link");
  await expect(links).toHaveCount(10);
  for (const name of await links.locator(".nav-label").allTextContents()) {
    await links.filter({ hasText: name }).click();
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    // Delivery updates has no table until a message arrives, but always its connection line.
    await expect(page.locator("main").locator("table, .timeline, .connection").first()).toBeVisible();
    expect(await fits(), name).toBe(true);
  }
  await page.getByLabel("Job number").fill("J-80");
  await page.getByLabel("Job number").press("Enter");
  await expect(page.getByRole("table").first()).toBeVisible();
  expect(await fits(), "Job J-80").toBe(true);
});
