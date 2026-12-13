// The demonstration (Slice 6 spec, case 4): a blocked job becomes ready through a substitution,
// and a bad substitute is stopped. Runs on the seed data in seed_data/; all data is synthetic.
// The same steps are written out in docs/demo/README.md.
import { expect, test, type Locator, type Page } from "@playwright/test";
import { join } from "node:path";
import { row, signIn } from "./helpers";

const VIDEO = join(import.meta.dirname, "..", "..", "docs", "demo", "job-release-gate-demo.webm");
const SIZE = { width: 1280, height: 720 };
const WORDS_PER_SECOND = 2.6;

/** Shows captions and waits long enough to read them, only while recording. */
class Presenter {
  constructor(private page: Page, private recording: boolean) {}

  async say(text: string, target?: Locator) {
    if (!this.recording) return;
    await this.page.evaluate((words) => {
      let bar = document.getElementById("demo-caption");
      if (!bar) {
        bar = document.createElement("div");
        bar.id = "demo-caption";
        bar.style.cssText =
          "position:fixed;left:0;right:0;bottom:0;z-index:99;padding:16px 40px;background:#101828;" +
          "color:#fff;font:600 22px/1.4 system-ui,sans-serif;text-align:center;pointer-events:none";
        document.body.append(bar);
        document.body.style.paddingBottom = "140px";
      }
      bar.textContent = words;
    }, text);
    if (target) {
      await target.evaluate((element) => {
        element.scrollIntoView({ block: "center" });
        (element as HTMLElement).style.outline = "3px solid #b54708";
      });
    }
    await this.page.waitForTimeout(1200 + (text.split(/\s+/).length / WORDS_PER_SECOND) * 1000);
    await target?.evaluate((element) => ((element as HTMLElement).style.outline = ""));
  }
}

async function openJob(page: Page, job: string) {
  await page.getByLabel("Job number").fill(job);
  await page.getByLabel("Job number").press("Enter");
  await expect(page.getByRole("heading", { level: 1, name: `Job ${job}` })).toBeVisible();
}

async function propose(page: Page, substitute: string, reason: string) {
  // The next step names the short part, which is line 1 on both jobs.
  await page.getByRole("button", { name: /^Propose a substitute for CB-/ }).click();
  await page.getByLabel("Substitute part number").fill(substitute);
  await page.getByLabel("Reason").fill(reason);
  await page.getByRole("button", { name: "Send request" }).click();
  return page.getByRole("status").filter({ hasText: "Request sent" });
}

async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByLabel("Username")).toBeVisible();
}

test("a bad substitute is stopped and a good one makes a blocked job ready", async ({ browser, baseURL }, info) => {
  const recording = info.project.name === "record";
  const context = await browser.newContext({
    baseURL,
    viewport: SIZE,
    ...(recording ? { recordVideo: { dir: info.outputPath("video"), size: SIZE } } : {}),
  });
  const page = await context.newPage();
  const show = new Presenter(page, recording);

  // 1. The production supervisor's board: two blocked jobs.
  await signIn(page, "production-supervisor-1", "Release board");
  await expect(row(page, "J-116")).toContainText("Blocked");
  await show.say("Job Release Gate answers one question: can this customer order start production?");
  await show.say("Everything here is simulated: invented jobs, parts and customers, and no real ERP. It supports a decision. It is not a UL compliance determination.");
  await show.say("The production supervisor's board lists the jobs that can start first, each with its reason.");
  const good = row(page, "J-116");
  const bad = row(page, "J-108");
  await expect(good).toContainText("Short 1 of CB-16.");
  await show.say("J-116 is blocked. Its breaker, CB-16, is out of stock with none on order.", good);
  await expect(bad).toContainText("Blocked");
  await expect(bad).toContainText("Short 1 of CB-8.");
  await show.say("J-108 is blocked the same way, by a different breaker, CB-8.", bad);
  await signOut(page);

  // 2 and 3. The buyer proposes a substitute for each.
  await signIn(page, "buyer-1", "Shortages");
  await expect(row(page, "CB-8")).toContainText("J-108");
  await show.say("The buyer starts with the shortages, and can propose a substitute part.", row(page, "CB-8"));
  await openJob(page, "J-108");
  const first = await propose(page, "CB-10", "CB-8 is out of stock; CB-10 is in stock.");
  await expect(first.getByLabel("After")).toContainText("Blocked");
  await show.say("For J-108 the buyer proposes CB-10, which is in stock. The app already warns that the job would stay blocked.", first);
  await openJob(page, "J-116");
  const second = await propose(page, "CB-25", "CB-16 is out of stock; CB-25 is in stock.");
  await expect(second.getByLabel("After")).toContainText("Ready with deviations");
  await show.say("For J-116 the buyer proposes CB-25. This one would clear the job. But a buyer cannot approve it.", second);
  await signOut(page);

  // 4 and 5. The engineer sees why the bad one cannot be approved, and rejects it.
  await signIn(page, "engineer-1", "Substitution reviews");
  await expect(row(page, "CB-8 → CB-10")).toContainText("Requested");
  await show.say("An electrical engineer decides. Both requests are waiting.");
  await row(page, "CB-8 → CB-10").click();
  const warning = page.getByRole("note", { name: "This can't be approved" });
  await expect(warning).toContainText("R-09: CB-10 interrupts 10000 A, below the 25000 A of CB-8.");
  await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
  await show.say("CB-10 is even on the approved-alternates list, but there is no Approve button, and the app says why.", warning);
  await show.say("CB-10 can safely break 10,000 amperes. The breaker it replaces can break 25,000. Rule R-09 stops it.", warning);
  await page.getByLabel("Reason for rejecting").fill("Interrupting rating is too low.");
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.locator(".lead")).toContainText("Rejected");
  await show.say("The engineer rejects it and gives a reason, which goes into the audit trail.", page.locator(".lead"));

  // 6. The good one is approved.
  await page.getByRole("link", { name: "Substitution reviews" }).click();
  await row(page, "CB-16 → CB-25").click();
  await expect(page.getByLabel("After")).toContainText("Ready with deviations");
  await show.say("CB-25 has the same interrupting rating as the part it replaces, and every rule passes.", page.getByLabel("After"));
  await page.getByLabel("Reason for the decision").fill("Same interrupting rating; approved alternate.");
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.locator(".lead")).toContainText("Approved");
  await show.say("Approved. The ERP's bill of materials is not edited. The change is recorded here as a deviation.", page.locator(".lead"));
  await signOut(page);

  // 7. The board turns ready for J-116 only.
  await signIn(page, "production-supervisor-1", "Release board");
  await expect(good).toContainText("Ready with deviations");
  await expect(good).toContainText("CB-25 replaces CB-16");
  await show.say("Back on the board, J-116 can start production, and the board says which part was replaced.", good);
  await expect(bad).toContainText("Blocked");
  await show.say("J-108 stays blocked until it has an acceptable breaker.", bad);
  await show.say("The right people made each decision, the rules caught the weaker breaker, and every change is on record.");

  await context.close();
  if (recording) await page.video()?.saveAs(VIDEO);
});
