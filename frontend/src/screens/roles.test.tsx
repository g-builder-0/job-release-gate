// Controls that change something show only for the roles allowed (D-067). Synthetic data.
import { screen } from "@testing-library/react";
import type { Role } from "../api/types";
import { coverage, verdict } from "../test/data";
import { json, renderAt, serve } from "../test/server";
import { JobScreen } from "./Job";
import { Review } from "./Review";
import { Rules } from "./Rules";

beforeEach(() => sessionStorage.setItem("jrg-as-of", "2027-01-04"));

const line = {
  line_number: 1, part: "OL-5", quantity_required: "1.000", status: "covered" as const, covered_date: "2027-01-04",
  short_quantity: "0.000", sources: [], reasons: [],
};

function job(roles: Role[]) {
  serve({
    "GET /api/jobs/J-80/verdict/": () => json({ as_of: "2027-01-04", job: verdict("J-80", "blocked") }),
    "GET /api/jobs/J-80/compliance/": () => json({ as_of: "2027-01-04", job: { job_number: "J-80", status: "fail", required_sccr_a: 1, computed_sccr_a: 1, results: [], part_problems: [] } }),
    "GET /api/jobs/J-80/coverage/": () => json({ as_of: "2027-01-04", job: coverage("J-80", { lines: [line] }) }),
    "GET /api/substitutions/": () => json({ substitutions: [] }),
  }, roles);
  renderAt("/jobs/J-80", [{ path: "/jobs/:jobNumber", element: <JobScreen /> }]);
}

test.each([["buyer"], ["planner"], ["production_supervisor"]] as [Role][])(
  "a %s can propose a substitute",
  async (role) => {
    job([role]);
    expect(await screen.findByRole("button", { name: "Propose substitute for line 1" })).toBeInTheDocument();
  },
);

test("an engineer cannot propose a substitute", async () => {
  job(["engineer"]);
  expect(await screen.findByText("OL-5")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Propose substitute/ })).toBeNull();
});

// Slice 20 case 4: a plain "Quantity" could be read as stock on hand (D-156).
test("the job screen says a line's quantity is what the job requires", async () => {
  job(["buyer"]);
  expect(await screen.findByRole("columnheader", { name: "Required" })).toBeInTheDocument();
  expect(screen.getByText("OL-5").closest("tr")).toHaveTextContent("1");
});

const request = {
  id: 7, job_number: "J-80", line_number: 3, original_part: "OL-5", substitute: "OL-10", reason: "r",
  status: "requested", requested_by: "buyer-1", requested_at: "2027-01-04T10:00:00Z", decided_by: null,
  decided_at: null, decision_reason: "", before: verdict("J-80", "blocked"), after: verdict("J-80", "ready_with_deviations"),
  approval_refused_because: [],
};

test("only an engineer sees approve and reject", async () => {
  serve({ "GET /api/substitutions/7/": () => json(request) }, ["engineer"]);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
  expect(await screen.findByRole("button", { name: "Approve" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
});

test("an engineer who made the request can reject it but not approve it (Slice 8 case 4)", async () => {
  serve({ "GET /api/substitutions/7/": () => json({ ...request, requested_by: "tester" }) }, ["buyer", "engineer"]);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
  expect(
    await screen.findByText("You made this request, so another engineer must approve it. You can reject it."),
  ).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
});

test("a buyer is told an engineer decides", async () => {
  serve({ "GET /api/substitutions/7/": () => json(request) }, ["buyer"]);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
  expect(await screen.findByText("An engineer approves or rejects this request.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
});

const rules = [
  { id: "R-08", title: "A", statement: "s", source: "x", proposed_by: "Graham", reviewer: "Graham", reviewed_on: "2026-12-11", status: "reviewed" },
  { id: "R-09", title: "B", statement: "s", source: "x", proposed_by: "Agent default", reviewer: null, reviewed_on: null, status: "unreviewed" },
];

test("a rule approver can approve only unreviewed rules", async () => {
  serve({ "GET /api/rules/": () => json({ rules }) }, ["rule_approver"]);
  renderAt("/rules", [{ path: "/rules", element: <Rules /> }]);
  expect(await screen.findByRole("button", { name: "Approve R-09" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Approve R-08" })).toBeNull();
});

test("other roles see no approve button", async () => {
  serve({ "GET /api/rules/": () => json({ rules }) }, ["engineer", "buyer"]);
  renderAt("/rules", [{ path: "/rules", element: <Rules /> }]);
  expect(await screen.findByText("R-09")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Approve/ })).toBeNull();
});
