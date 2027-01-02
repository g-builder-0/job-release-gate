// Slice 9 case 5: every row of the spec's next-step table. All data is synthetic.
import type { JobCompliance, Line, Role, Substitution } from "../api/types";
import { coverage, verdict } from "../test/data";
import { nextStep, productionCaption, type Facts } from "./nextStep";

type Result = JobCompliance["results"][number];
type Problem = JobCompliance["part_problems"][number];

const line = (line_number: number, part: string, extra: Partial<Line> = {}): Line => ({
  line_number, part, quantity_required: "1.000", status: "covered", covered_date: "2027-01-04", short_quantity: "0.000",
  sources: [], reasons: [], ...extra,
});
const rule = (rule_id: string, status: Result["status"], reviewed = true): Result => ({
  rule_id, title: "t", status, reviewed, reasons: [],
});
const problem = (line_number: number, part: string, kind: Problem["kind"], rating_a: number | null = null): Problem => ({
  line_number, part, kind, rating_a,
});
const waiting = (requested_by = "buyer-1"): Substitution => ({
  id: 7, job_number: "J-1", line_number: 1, original_part: "OL-5", substitute: "OL-10", reason: "", status: "requested",
  requested_by, requested_at: "", decided_by: null, decided_at: null, decision_reason: "",
  erp_part: "OL-5", out_of_date: false, retired_by: null, retired_at: null, retirement_reason: "", confirmed_part: null,
});

function facts(extra: Partial<Facts> & { results?: Result[]; problems?: Problem[]; lines?: Line[] } = {}, ...roles: Role[]): Facts {
  const { results = [], problems = [], lines = [line(1, "CB-1"), line(2, "OL-5")], ...rest } = extra;
  return {
    verdict: verdict("J-1", "blocked"),
    compliance: {
      job_number: "J-1", status: "fail", required_sccr_a: 10000, computed_sccr_a: 5000, results, part_problems: problems,
    },
    coverage: coverage("J-1", { lines }),
    requests: [],
    asOf: "2027-01-04",
    user: { username: "tester", roles },
    ...rest,
  };
}
const LOW = { problems: [problem(2, "OL-5", "rating_too_low", 5000)] };

test("row 1: wrong records come first, even with a low rating and a waiting request", () => {
  const step = nextStep(facts({ results: [rule("R-07", "fail")], ...LOW, requests: [waiting()] }, "buyer", "engineer"));
  expect(step).toEqual({
    text: "A data technician corrects the job's records in the ERP. The fix arrives with the next import.",
  });
});

test("row 1: a missing bill of materials or routing counts too", () => {
  const step = nextStep(facts({ coverage: coverage("J-1", { reasons: ["No routing at revision A."] }) }, "buyer"));
  expect(step?.text).toMatch(/^A data technician corrects/);
});

test("row 2: outside the envelope is not fixed by a substitute", () => {
  const step = nextStep(facts({ results: [rule("R-05", "fail")], ...LOW }, "buyer"));
  expect(step).toEqual({
    text: "An engineer checks the job's requirements: they are above what its assembly family allows.",
  });
});

test.each([
  ["another engineer reviews it", ["engineer"], "buyer-1", "Review the substitute proposed for OL-5.", "Review the request"],
  ["its own requester waits", ["engineer", "buyer"], "tester", "Wait for an engineer to decide on OL-5 → OL-10.", "Open the request"],
  ["a buyer waits", ["buyer"], "buyer-1", "Wait for an engineer to decide on OL-5 → OL-10.", "Open the request"],
] as [string, Role[], string, string, string][])("row 3: %s", (_, roles, by, text, label) => {
  expect(nextStep(facts({ ...LOW, requests: [waiting(by)] }, ...roles))).toEqual({
    text, link: { to: "/reviews/7", label },
  });
});

test("row 3: a decided request does not hold the step", () => {
  const step = nextStep(facts({ ...LOW, requests: [{ ...waiting(), status: "rejected" }] }, "buyer"));
  expect(step?.propose?.part).toBe("OL-5");
});

test("row 4: a low rating, with a button for those who may propose", () => {
  for (const role of ["buyer", "planner", "production_supervisor"] as Role[]) {
    const step = nextStep(facts(LOW, role));
    expect(step?.text).toBe("OL-5 is rated too low. Propose a part rated at least 10,000 A.");
    expect(step?.propose?.line_number).toBe(2);
  }
  expect(nextStep(facts(LOW, "engineer"))).toEqual({
    text: "OL-5 is rated too low. A buyer, planner or production supervisor can propose a substitute.",
  });
});

test("row 4: not listed, and short", () => {
  expect(nextStep(facts({ problems: [problem(1, "CB-1", "not_listed")] }, "buyer"))?.text).toBe(
    "CB-1 is not UL Listed or Recognized. Propose a part that is.",
  );
  const short = line(1, "CB-1", { status: "short", short_quantity: "2.000", covered_date: null });
  const step = nextStep(facts({ lines: [short] }, "buyer"));
  expect(step?.text).toBe("CB-1 is short by 2. Order more, or propose a substitute.");
  expect(step?.propose?.part).toBe("CB-1");
});

test("row 4: a line that already has an approved substitute cannot have another", () => {
  const deviations = [{ substitution_id: 1, line_number: 2, original_part: "OL-9", substitute: "OL-5", approved_by: "e", reason: "r" }];
  const step = nextStep(facts({ ...LOW, verdict: verdict("J-1", "blocked", { deviations }) }, "buyer"));
  expect(step).toEqual({
    text: "An engineer looks at OL-5: it is already an approved substitute, and it still has a problem.",
  });
});

test("rows 5 to 7: a missing rating, a tested combination, an empty envelope", () => {
  expect(nextStep(facts({ problems: [problem(1, "DS-U", "rating_missing")] }, "buyer"))).toEqual({
    text: "A data technician enters the marked rating of DS-U in the ERP. It arrives with the next import.",
  });
  expect(nextStep(facts({ problems: [problem(1, "FU-CL", "engineer_check", 25000)] }, "engineer"))).toEqual({
    text: "An engineer confirms the tested combination for FU-CL. This tool cannot record that yet, so the job stays in needs review.",
  });
  expect(nextStep(facts({ results: [rule("R-05", "needs_review")] }, "buyer"))?.text).toMatch(/^A data technician enters the assembly family's/);
});

test("rows 8 and 9: a receipt waiting for verification, and an overdue purchase order", () => {
  const receipt = line(1, "CB-1", {
    status: "needs_review", covered_date: null,
    sources: [{ kind: "pending_receipt", reference: "REC-1", quantity: "1.000", date: null, requested_date: null }],
  });
  expect(nextStep(facts({ lines: [receipt] }, "warehouse"))).toEqual({
    text: "The warehouse verifies receipt REC-1 and records it in the ERP.",
    link: { to: "/receiving", label: "Open Receiving" },
  });
  const overdue = line(1, "CB-1", {
    status: "needs_review", covered_date: null,
    sources: [{ kind: "purchase_order", reference: "PO-1 line 1", quantity: "1.000", date: "2026-12-18", requested_date: "2026-12-18" }],
  });
  expect(nextStep(facts({ lines: [overdue] }, "buyer"))).toEqual({
    text: "A buyer confirms a new date with the supplier for PO-1 line 1, which is overdue.",
  });
});

test("row 9: only the overdue order is named when another is on time", () => {
  const order = (reference: string, date: string) => ({ kind: "purchase_order" as const, reference, quantity: "1.000", date, requested_date: date });
  const mixed = line(1, "CB-1", {
    status: "needs_review", covered_date: null,
    sources: [order("PO-2 line 1", "2027-01-04"), order("PO-1 line 1", "2026-12-18")],
  });
  expect(nextStep(facts({ lines: [mixed] }, "buyer"))?.text).toMatch(/for PO-1 line 1, which is overdue\.$/);
});

test("row 9b: a purchase order with no date confirmed by the supplier (Slice 13, D-135)", () => {
  const unconfirmed = line(1, "PS-21", {
    status: "needs_review", covered_date: null,
    sources: [{ kind: "purchase_order", reference: "PO-121 line 1", quantity: "1.000", date: null, requested_date: "2027-01-20" }],
  });
  expect(nextStep(facts({ lines: [unconfirmed] }, "buyer"))).toEqual({
    text: "A buyer asks the supplier to confirm a date for PO-121 line 1, requested for 2027-01-20.",
  });
});

test("row 10: an unreviewed rule", () => {
  expect(nextStep(facts({ results: [rule("R-09", "needs_review", false)] }, "buyer"))).toEqual({
    text: "A rule approver reviews R-09. An unreviewed rule cannot pass a job.",
    link: { to: "/rules", label: "Open Rules" },
  });
});

test("row 11: a late job names the last part it can use, or the production time", () => {
  const late = { verdict: verdict("J-1", "at_risk") };
  const lines = [line(1, "CB-1"), line(2, "XF-13", { covered_date: "2027-03-15" })];
  const step = nextStep(facts({ ...late, lines }, "planner"));
  expect(step?.text).toBe("XF-13 is the last part the job can use, from 2027-03-15. An earlier delivery or a substitute could bring the ship date forward.");
  expect(step?.propose?.part).toBe("XF-13");
  expect(nextStep(facts({ ...late, lines }, "warehouse"))?.propose).toBeUndefined();
  expect(nextStep(facts(late, "planner"))).toEqual({
    text: "Every part is covered now. The ship date is set by the production time.",
  });
});

test("row 11: the last part it can use is already a substitute, so no other is offered", () => {
  const deviations = [{ substitution_id: 1, line_number: 2, original_part: "XF-12", substitute: "XF-13", approved_by: "e", reason: "r" }];
  const lines = [line(1, "CB-1"), line(2, "XF-13", { covered_date: "2027-03-15" })];
  const step = nextStep(facts({ verdict: verdict("J-1", "at_risk", { deviations }), lines }, "planner"));
  expect(step?.text).toMatch(/^XF-13 is the last part the job can use/);
  expect(step?.propose).toBeUndefined();
});

test("row 12: a ready job can start, and the floor hears about a substitute", () => {
  expect(nextStep(facts({ verdict: verdict("J-1", "ready") }))).toEqual({ text: "This job can start production." });
  const deviations = [{ substitution_id: 1, line_number: 1, original_part: "CB-16", substitute: "CB-25", approved_by: "e", reason: "r" }];
  expect(nextStep(facts({ verdict: verdict("J-1", "ready_with_deviations", { deviations }) }))?.text).toBe(
    "This job can start production. Tell the floor that CB-25 replaces CB-16: the ERP still lists the original.",
  );
});

test.each(["blocked", "needs_review"] as const)("a %s job's production dates are only what a fix today would give", (status) => {
  expect(productionCaption(status)).toBe(
    "When each step would be done if this job's problem were fixed today. Until it is fixed, no work-center time is set aside for the job.",
  );
});

test.each(["ready", "ready_with_deviations", "at_risk"] as const)("a %s job's production dates are its place in the forecast", (status) => {
  expect(productionCaption(status)).toBe(
    "When each step is done, allowing for more urgent jobs. Estimates, not instructions to the floor.",
  );
});

test("nothing is claimed when no row applies", () => {
  expect(nextStep(facts({ results: [rule("R-01", "needs_review")] }, "buyer"))).toBeNull();
});
