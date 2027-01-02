// Slice 9 cases 4 and 6 to 12. All data is synthetic.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { JobCompliance, JobVerdict, Line, Role, Shortage } from "../api/types";
import { App } from "../App";
import { coverage, shortage, verdict } from "../test/data";
import { json, renderAt, serve, type Handler } from "../test/server";
import { JobScreen } from "./Job";
import { Review } from "./Review";

const AS_OF = "2027-01-04";
beforeEach(() => sessionStorage.setItem("jrg-as-of", AS_OF));
afterEach(() => vi.useRealTimers());

const line = (line_number: number, part: string, extra: Partial<Line> = {}): Line => ({
  line_number, part, quantity_required: "1.000", status: "covered", covered_date: AS_OF, short_quantity: "0.000",
  sources: [], reasons: [], ...extra,
});
const rule = (rule_id: string, status: string, title = "t") => ({ rule_id, title, status, reasons: [`${rule_id} reason`], reviewed: true });
const RESULTS = [rule("R-01", "pass"), rule("R-02", "pass"), rule("R-03", "fail"), rule("R-05", "not_applicable")];

type JobParts = { problems?: JobCompliance["part_problems"]; lines?: Line[]; results?: unknown[]; verdict?: Partial<JobVerdict>; substitutions?: unknown[] };

function jobScreen(roles: Role[], parts: JobParts = {}) {
  serve({
    "GET /api/jobs/J-80/verdict/": () => json({ as_of: AS_OF, job: verdict("J-80", "blocked", parts.verdict) }),
    "GET /api/jobs/J-80/compliance/": () => json({ as_of: AS_OF, job: {
      job_number: "J-80", status: "fail", required_sccr_a: 10000, computed_sccr_a: 5000,
      results: parts.results ?? RESULTS,
      part_problems: parts.problems ?? [{ line_number: 3, part: "OL-5", kind: "rating_too_low", rating_a: 5000 }],
    } }),
    "GET /api/jobs/J-80/coverage/": () => json({ as_of: AS_OF, job: coverage("J-80", {
      lines: parts.lines ?? [line(1, "CB-25"), line(2, "MC-10"), line(3, "OL-5")],
    }) }),
    "GET /api/substitutions/": () => json({ substitutions: parts.substitutions ?? [] }),
  }, roles);
  renderAt("/jobs/J-80", [{ path: "/jobs/:jobNumber", element: <JobScreen /> }]);
}
const PARTS = "Bill of materials lines at the job's revision, with where each part comes from";
const RULES = "Each compliance rule's result for this job";

test("case 4: only the part with the problem is labeled and marked", async () => {
  jobScreen(["engineer"]);
  const rows = within(await screen.findByRole("table", { name: PARTS })).getAllByRole("row").slice(1);
  expect(rows[2]).toHaveTextContent("Rating too low: 5,000 A, needs 10,000 A");
  expect(rows.map((row) => row.classList.contains("row-bad"))).toEqual([false, false, true]);
  expect(rows[0]?.querySelector(".badge")).toHaveTextContent("Covered"); // supply, and nothing before it
  expect(rows[0]?.querySelectorAll(".badge")).toHaveLength(1);
});

test("case 4: every kind of problem has its label, and a default rating is only a note", async () => {
  const kinds = ["rating_missing", "engineer_check", "not_listed", "substitute_refused", "rating_defaulted"] as const;
  jobScreen(["engineer"], {
    lines: [
      ...kinds.map((_, i) => line(i + 1, `P-${i + 1}`)),
      line(6, "P-6", { status: "short", short_quantity: "2.000", covered_date: null, reasons: ["Short 2 of P-6."] }),
      line(7, "P-7", { status: "needs_review", covered_date: null, reasons: ["Needs 1 from receipt REC-1."] }),
    ],
    problems: kinds.map((kind, i) => ({ line_number: i + 1, part: `P-${i + 1}`, kind, rating_a: 10000 })),
  });
  const rows = within(await screen.findByRole("table", { name: PARTS })).getAllByRole("row").slice(1);
  const labels = ["Rating missing", "Engineer must check", "Not UL Listed or Recognized", "Substitute not acceptable", "Default rating used: 10,000 A", "Short 2", "Needs 1 from receipt REC-1."];
  labels.forEach((label, i) => expect(rows[i]).toHaveTextContent(label));
  expect(rows[5]).not.toHaveTextContent("Short 2 of P-6.");
  expect(rows.map((row) => row.className)).toEqual(["row-review", "row-review", "row-bad", "row-bad", "", "row-bad", "row-review"]);
});

test("case 6: the next step opens the form for the line with the problem", async () => {
  const user = userEvent.setup();
  jobScreen(["buyer"]);
  const step = await screen.findByRole("region", { name: "Next step" });
  expect(step).toHaveTextContent("OL-5 is rated too low. Propose a part rated at least 10,000 A.");
  await user.click(within(step).getByRole("button", { name: "Propose a substitute for OL-5" }));
  expect(screen.getByRole("heading", { name: "Propose a substitute for line 3 (OL-5)" })).toBeInTheDocument();
  expect(screen.getByLabelText("Substitute part number")).toHaveFocus();
});

test("case 5: someone who cannot propose gets the step without a button", async () => {
  jobScreen(["engineer"]);
  const step = await screen.findByRole("region", { name: "Next step" });
  expect(step).toHaveTextContent("A buyer, planner or production supervisor can propose a substitute.");
  expect(within(step).queryByRole("button")).toBeNull();
});

test("case 7: passing rules are behind a count and can be shown and hidden", async () => {
  const user = userEvent.setup();
  jobScreen(["buyer"]);
  const ids = () => within(screen.getByRole("table", { name: RULES })).getAllByRole("cell", { name: /^R-\d\d$/ }).map((c) => c.textContent);
  const toggle = await screen.findByRole("button", { name: "Show them" });
  expect(ids()).toEqual(["R-03"]);
  expect(screen.getByText(/2 rules pass, 1 doesn't apply\./)).toBeInTheDocument();
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  await user.click(toggle);
  expect(ids()).toEqual(["R-03", "R-01", "R-02", "R-05"]);
  await user.click(screen.getByRole("button", { name: "Hide them" }));
  expect(ids()).toEqual(["R-03"]);
});

test("case 7: a data technician sees every rule at once", async () => {
  jobScreen(["data_technician"]);
  const table = await screen.findByRole("table", { name: RULES });
  expect(within(table).getAllByRole("row")).toHaveLength(5);
});

test("case 7: with nothing held back there is only the count", async () => {
  jobScreen(["buyer"], { results: [rule("R-01", "pass"), rule("R-05", "pass")], problems: [], verdict: { verdict: "ready" } });
  expect(await screen.findByText(/2 rules pass\./)).toBeInTheDocument();
  expect(screen.queryByRole("table", { name: RULES })).toBeNull();
});

test("case 8: empty deviations and requests are left out, and real ones are shown", async () => {
  jobScreen(["buyer"]);
  await screen.findByRole("table", { name: PARTS });
  expect(screen.queryByRole("heading", { name: "Deviations" })).toBeNull();
  expect(screen.queryByRole("heading", { name: "Substitution requests" })).toBeNull();
});

const request = {
  id: 7, job_number: "J-81", line_number: 3, original_part: "OL-10", substitute: "OL-5", reason: "r",
  status: "requested", requested_by: "buyer-1", requested_at: "2027-01-04T10:00:00Z", decided_by: null,
  decided_at: null, decision_reason: "", before: verdict("J-81", "ready"), after: verdict("J-81", "blocked"),
  approval_refused_because: ["R-03: OL-5 is rated 5000 A, below the required 10000 A."],
};

test("Slice 25 case 13: the job's list says when an approval is out of date", async () => {
  jobScreen(["buyer"], {
    substitutions: [{ ...request, job_number: "J-80", status: "approved", out_of_date: true, erp_part: "OL-9" }],
  });
  const table = await screen.findByRole("table", { name: "Requests for this job" });
  expect(table).toHaveTextContent("Out of date: the ERP now lists OL-9");
});

test("case 8: a deviation and a request each bring back their section", async () => {
  jobScreen(["buyer"], {
    verdict: { deviations: [{ substitution_id: 1, line_number: 1, original_part: "CB-16", substitute: "CB-25", approved_by: "e", reason: "r" }] },
    substitutions: [{ ...request, job_number: "J-80" }],
  });
  expect(await screen.findByRole("heading", { name: "Deviations" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Substitution requests" })).toBeInTheDocument();
});

const reviewScreen = (body: unknown, extra: Record<string, Handler> = {}) => {
  serve({ "GET /api/substitutions/7/": () => json(body), ...extra }, ["engineer"]);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
};

test("case 9: a request that would be refused says why and offers only Reject", async () => {
  reviewScreen(request);
  const warning = await screen.findByRole("note", { name: "This can't be approved" });
  expect(warning).toHaveTextContent("With OL-5 on line 3, J-81 would fail a compliance rule.");
  expect(warning).toHaveTextContent("R-03: OL-5 is rated 5000 A, below the required 10000 A.");
  expect(warning).toHaveTextContent("If this problem isn't caused by the substitute, fix it first, then come back to approve.");
  expect(screen.getByLabelText("Reason for rejecting")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
});

test("case 9: a blocked job that would not be refused can still be approved", async () => {
  reviewScreen({ ...request, approval_refused_because: [] });
  expect(await screen.findByRole("button", { name: "Approve" })).toBeInTheDocument();
  expect(screen.queryByRole("note")).toBeNull();
  expect(screen.getByLabelText("Reason for the decision")).toBeInTheDocument();
});

test("case 10: a refusal from the server still shows", async () => {
  const user = userEvent.setup();
  reviewScreen({ ...request, approval_refused_because: [] }, {
    "POST /api/substitutions/7/approve/": () => json({ detail: "Approval refused: x.", reasons: ["R-07: changed."] }, 409),
  });
  await user.click(await screen.findByRole("button", { name: "Approve" }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Approval refused: x.");
  expect(alert).toHaveTextContent("R-07: changed.");
});

// The sidebar, in the whole app.
const pending = (part: string) => line(1, part, {
  status: "needs_review", covered_date: null, sources: [{ kind: "pending_receipt", reference: "REC-1", quantity: "1.000", date: null, requested_date: null }],
});
const short = (part: string) => line(2, part, { status: "short", short_quantity: "1.000", covered_date: null });
const held = (job_number: string, ...results: unknown[]) => ({ job_number, status: "fail", required_sccr_a: 1, computed_sccr_a: 1, results, part_problems: [] });

const FLOOR_ONLY: Shortage = {
  ...shortage("CB-3", []), jobs: [{ job_number: "J-0", short_quantity: "1.000", status: "released" }],
};
function appRoutes(extra: Record<string, Handler> = {}): Record<string, Handler> {
  return {
    "GET /api/verdicts/": () => json({ as_of: AS_OF, jobs: [verdict("J-1", "ready")] }),
    "GET /api/shortages/": () => json({ as_of: AS_OF, shortages: [shortage("CB-1", ["J-1", "J-2"]), shortage("CB-2", ["J-3"]), FLOOR_ONLY] }),
    // CB-3 is short only for a released job, which coverage leaves out (Slice 19). J-2 has two data problems: each is counted once.
    "GET /api/coverage/": () => json({ as_of: AS_OF, jobs: [
      coverage("J-1", { lines: [pending("PB-1"), short("CB-1")] }),
      coverage("J-2", { lines: [short("CB-1")], reasons: ["No routing at revision A."] }),
      coverage("J-3", { lines: [short("CB-2")] }),
    ] }),
    "GET /api/compliance/": () => json({ as_of: AS_OF, jobs: [held("J-1", rule("R-03", "fail")), held("J-2", rule("R-07", "fail"))] }),
    "GET /api/substitutions/": () => json({ substitutions: [request, { ...request, id: 8, status: "approved" }] }),
    "GET /api/rules/": () => json({ rules: [{ id: "R-01", title: "t", statement: "s", source: "x", proposed_by: "g", reviewer: "g", reviewed_on: AS_OF, status: "reviewed" }] }),
    "GET /api/work-centers/": () => json({ as_of: AS_OF, work_centers: [], running_over: [{ added: null }, { added: { days: 2 } }] }),
    "GET /api/delivery-updates/": () => json({ status: { configured: true, last_received_at: null, applied: 4, ignored: 2, failed: 1 }, failed: [], recent: [] }),
    ...extra,
  };
}
const app = (path = "/board") => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
const COUNTED = ["Release board", "Work centers 1 waiting", "Shortages 3 waiting", "Delivery updates 1 waiting", "Substitution reviews 1 waiting", "Data problems 1 waiting", "Receiving 1 waiting", "Backlog", "Delivery timeline", "Rules"];
const named = () => within(screen.getByRole("navigation", { name: "Screens" })).getAllByRole("link")
  .map((link) => link.textContent);

test("case 11: the sidebar counts what is waiting, says nothing for zero, and marks the user's own", async () => {
  serve(appRoutes(), ["engineer"]);
  app();
  await waitFor(() => expect(named()).toEqual(COUNTED));
  const marked = [...document.querySelectorAll(".nav-count.mine")].map((count) => count.closest("a")?.textContent);
  expect(marked).toEqual(["Substitution reviews 1 waiting"]);
});

test("case 11 (Slice 11): failed delivery updates are counted and marked for a buyer", async () => {
  serve(appRoutes(), ["buyer"]);
  app();
  await waitFor(() => expect(named()).toEqual(COUNTED));
  const marked = [...document.querySelectorAll(".nav-count.mine")].map((count) => count.closest("a")?.textContent);
  expect(marked).toEqual(["Shortages 3 waiting", "Delivery updates 1 waiting"]);
});

test("case 11: a changed date asks again and drops the old counts", async () => {
  const dates: (string | null)[] = [];
  serve(appRoutes({
    "GET /api/compliance/": (asked) => {
      dates.push(new URL(asked.url).searchParams.get("as_of"));
      return dates.length === 1 ? json({ as_of: AS_OF, jobs: [] }) : new Promise<Response>(() => undefined);
    },
  }), ["engineer"]);
  app();
  await screen.findByRole("link", { name: "Shortages 3 waiting" });
  fireEvent.change(screen.getByLabelText("As of"), { target: { value: "2027-02-01" } });
  await waitFor(() => expect(dates).toEqual([AS_OF, "2027-02-01"]));
  expect(screen.queryByRole("link", { name: /waiting$/ })).toBeNull();
});

test("case 12: an answer that cannot be counted shows no counts, without an unhandled error", async () => {
  serve(appRoutes({ "GET /api/delivery-updates/": () => json({}) }), ["buyer"]);
  app();
  await screen.findByRole("heading", { level: 1, name: "Release board" });
  await waitFor(() => expect(named()).toEqual(COUNTED.map((name) => name.replace(/ \d+ waiting$/, ""))));
});

test("case 12: counts refresh every minute and disappear if they cannot be loaded", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let calls = 0;
  serve(appRoutes({
    "GET /api/compliance/": () => (++calls === 1 ? json({ as_of: AS_OF, jobs: [] }) : json({ detail: "Database is locked." }, 500)),
  }), ["engineer"]);
  app();
  await screen.findByRole("link", { name: "Shortages 3 waiting" });
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  await waitFor(() => expect(calls).toBe(2));
  await waitFor(() => expect(named()[2]).toBe("Shortages"));
});

test("case 12: a decision updates the count at once", async () => {
  const user = userEvent.setup();
  let decided = false;
  const now = () => ({ ...request, approval_refused_because: [], status: decided ? "approved" : "requested" });
  serve(appRoutes({
    "GET /api/substitutions/": () => json({ substitutions: [now()] }),
    "GET /api/substitutions/7/": () => json(now()),
    "POST /api/substitutions/7/approve/": () => ((decided = true), json(now())),
  }), ["engineer"]);
  app("/reviews/7");
  await waitFor(() => expect(named()[4]).toBe("Substitution reviews 1 waiting"));
  await user.click(await screen.findByRole("button", { name: "Approve" }));
  await waitFor(() => expect(named()[4]).toBe("Substitution reviews"));
});

test("case 12: a rule approval updates the count at once", async () => {
  const user = userEvent.setup();
  let status = "unreviewed";
  const r09 = () => ({ id: "R-09", title: "t", statement: "s", source: "x", proposed_by: "g", reviewer: null, reviewed_on: null, status });
  serve(appRoutes({
    "GET /api/rules/": () => json({ rules: [r09()] }),
    "POST /api/rules/R-09/approve/": () => ((status = "reviewed"), json(r09(), 201)),
  }), ["rule_approver"]);
  app("/rules");
  await waitFor(() => expect(named()[9]).toBe("Rules 1 waiting"));
  await user.click(await screen.findByRole("button", { name: "Approve R-09" }));
  await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Approve R-09" }));
  await waitFor(() => expect(named()[9]).toBe("Rules"));
});

test("case 12: a new request updates the count at once", async () => {
  const user = userEvent.setup();
  let sent = false;
  serve(appRoutes({
    "GET /api/substitutions/": () => json({ substitutions: sent ? [request] : [] }),
    "GET /api/jobs/J-80/verdict/": () => json({ as_of: AS_OF, job: verdict("J-80", "blocked") }),
    "GET /api/jobs/J-80/compliance/": () => json({ as_of: AS_OF, job: held("J-80") }),
    "GET /api/jobs/J-80/coverage/": () => json({ as_of: AS_OF, job: coverage("J-80", { lines: [line(1, "CB-1")] }) }),
    "POST /api/substitutions/": () => ((sent = true), json(request, 201)),
  }), ["buyer"]);
  app("/jobs/J-80");
  await user.click(await screen.findByRole("button", { name: "Propose substitute for line 1" }));
  expect(named()[4]).toBe("Substitution reviews");
  await user.type(screen.getByLabelText("Substitute part number"), "CB-2");
  await user.click(screen.getByRole("button", { name: "Send request" }));
  await waitFor(() => expect(named()[4]).toBe("Substitution reviews 1 waiting"));
});
