// Slice 25 case 13: approvals and requests the ERP has overtaken. All data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { Role, Substitution, SubstitutionDetail } from "../api/types";
import { coverage, verdict } from "../test/data";
import { json, renderAt, serve, type Handler } from "../test/server";
import { countWaiting } from "../waiting";
import { nextStep } from "./nextStep";
import { Review } from "./Review";
import { queueOrder, Reviews } from "./Reviews";

const WARNING = "CB-10 interrupts 10,000 A, below the 25,000 A of CB-16.";
const approval: SubstitutionDetail = {
  id: 7, job_number: "J-90", line_number: 1, original_part: "CB-16", substitute: "CB-25", erp_part: "CB-10",
  reason: "CB-16 is short.", status: "approved", out_of_date: true, requested_by: "buyer-1",
  requested_at: "2027-01-04T10:00:00Z", decided_by: "engineer-1", decided_at: "2027-01-04T11:00:00Z",
  decision_reason: "Same rating.", retired_by: null, retired_at: null, retirement_reason: "", confirmed_part: null,
  before: verdict("J-90", "needs_review"), after: verdict("J-90", "ready"), approval_refused_because: [],
  confirmation_warnings: [WARNING],
};
const retired: SubstitutionDetail = {
  ...approval, status: "retired", out_of_date: false, retired_by: "engineer-2", retired_at: "2027-01-05T10:00:00Z",
  retirement_reason: "The drawing calls for CB-10.", confirmed_part: "CB-10", confirmation_warnings: [],
};
const CONFIRM = "POST /api/substitutions/7/confirm-erp-part/";

function review(body: () => unknown, extra: Record<string, Handler> = {}, roles: Role[] = ["engineer"]) {
  const calls = serve({ "GET /api/substitutions/7/": () => json(body()), ...extra }, roles);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
  return calls;
}

test("an engineer sees the warning, gives a reason and confirms the part that was shown", async () => {
  const user = userEvent.setup();
  let current = approval;
  let sent: unknown;
  review(() => current, {
    [CONFIRM]: async (request) => {
      sent = await request.json();
      current = retired;
      return json(retired);
    },
  });
  const form = await screen.findByRole("form", { name: "Is CB-10 the right part?" });
  expect(within(form).getByRole("note", { name: "Check CB-10 against CB-16" })).toHaveTextContent(WARNING);
  expect(screen.getByText(/The ERP now lists CB-10 on this line, so this approval no longer applies/)).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "After CB-10 is confirmed" })).toBeInTheDocument();
  await user.type(within(form).getByLabelText("Why CB-10 is the right part"), "The drawing calls for CB-10.");
  await user.click(within(form).getByRole("button", { name: "Confirm CB-10" }));
  expect(await screen.findByText(/Retired by engineer-2 on .*, who confirmed the ERP's part, CB-10: The drawing calls for CB-10\./)).toBeInTheDocument();
  expect(sent).toEqual({ erp_part: "CB-10", reason: "The drawing calls for CB-10." });
  expect(screen.queryByRole("form")).toBeNull();
  expect(screen.queryByRole("group", { name: "After" })).toBeNull();
});

test("with nothing to warn about there is no warning", async () => {
  review(() => ({ ...approval, confirmation_warnings: [] }));
  await screen.findByRole("button", { name: "Confirm CB-10" });
  expect(screen.queryByRole("note")).toBeNull();
});

test("a missing reason is refused in plain words", async () => {
  const user = userEvent.setup();
  review(() => approval, {
    [CONFIRM]: () => json({ reason: ["Say why the ERP's part is the right one."] }, 400),
  });
  await user.click(await screen.findByRole("button", { name: "Confirm CB-10" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Say why the ERP's part is the right one.");
});

test("if the ERP's part changed meanwhile, the page shows the new one and keeps the reason", async () => {
  const user = userEvent.setup();
  let current = approval;
  review(() => current, {
    [CONFIRM]: () => {
      current = { ...approval, erp_part: "CB-30", confirmation_warnings: [] };
      return json({ detail: "The ERP now lists CB-30 on line 1, not CB-10.", reasons: [] }, 409);
    },
  });
  await user.type(await screen.findByLabelText("Why CB-10 is the right part"), "My reason");
  await user.click(screen.getByRole("button", { name: "Confirm CB-10" }));
  expect(await screen.findByRole("button", { name: "Confirm CB-30" })).toBeInTheDocument();
  expect(screen.getByRole("alert")).toHaveTextContent("The ERP now lists CB-30 on line 1, not CB-10.");
  expect(screen.getByLabelText("Why CB-30 is the right part")).toHaveValue("My reason");
});

test("someone who is not an engineer sees who confirms it, and no form", async () => {
  review(() => approval, {}, ["buyer"]);
  expect(await screen.findByText("An engineer confirms the ERP's part or approves a new substitute.")).toBeInTheDocument();
  expect(screen.queryByRole("form")).toBeNull();
});

test("an approval that applies, or that the ERP carried out, has nothing to confirm", async () => {
  review(() => ({ ...approval, out_of_date: false, erp_part: "CB-25", confirmation_warnings: [] }));
  expect(await screen.findByText("The ERP now lists CB-25 itself, so this substitution has been carried out.")).toBeInTheDocument();
  expect(screen.queryByRole("form")).toBeNull();
});

test("a waiting request that is out of date says why and offers only Reject", async () => {
  const why = "The ERP now lists CB-10 on line 1, not CB-16, so this request is out of date. Reject it.";
  review(() => ({ ...approval, status: "requested", decided_by: null, approval_refused_because: [why], confirmation_warnings: [] }));
  const warning = await screen.findByRole("note", { name: "This can't be approved" });
  expect(warning).toHaveTextContent(why);
  expect(warning).not.toHaveTextContent("would fail a compliance rule");
  expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Approve|Confirm/ })).toBeNull();
  expect(screen.queryByRole("group", { name: "After" })).toBeNull();
});

test("a request on a released job shows a plain notice, not an error", async () => {
  serve({
    "GET /api/substitutions/7/": () => json({ detail: "J-90 is already on the floor.", job_status: "released" }, 404),
  }, ["engineer"]);
  renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
  expect(await screen.findByText("J-90 is already on the floor.")).toBeInTheDocument();
  expect(screen.getByText("Released")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("the queue puts approvals to confirm with the requests that need an engineer, and the count includes them", async () => {
  const done = { ...approval, id: 9, out_of_date: false, erp_part: "CB-16" };
  const waiting: Substitution = { ...done, id: 3, status: "requested" };
  const all = [waiting, approval, done];
  expect(queueOrder(all).map((s) => s.id)).toEqual([7, 3, 9]);
  expect(countWaiting([], [], [], all, [])["/reviews"]).toBe(2);
  serve({ "GET /api/substitutions/": () => json({ substitutions: all }) }, ["engineer"]);
  renderAt("/reviews", [{ path: "/reviews", element: <Reviews /> }]);
  await waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(4));
  const rows = screen.getAllByRole("row");
  expect(rows[1]).toHaveTextContent("Out of date: the ERP now lists CB-10");
  expect(rows[3]).not.toHaveTextContent("Out of date");
});

describe("the job's next step", () => {
  const step = (requests: Substitution[], ...roles: Role[]) =>
    nextStep({
      verdict: verdict("J-90", "needs_review"),
      compliance: { job_number: "J-90", status: "pass", required_sccr_a: 10000, computed_sccr_a: 10000, results: [], part_problems: [] },
      coverage: coverage("J-90", { lines: [] }), requests, asOf: "2027-01-04", user: { username: "tester", roles },
    });
  const changed = "The ERP now lists CB-10, but CB-25 was approved in place of CB-16.";

  test("links an engineer to the approval, and tells others who checks it", () => {
    expect(step([approval], "engineer")).toEqual({
      text: `${changed} Check whether CB-10 is right.`, link: { to: "/reviews/7", label: "Check CB-10" },
    });
    expect(step([approval], "buyer")).toEqual({
      text: `${changed} An engineer checks whether CB-10 is right.`, link: { to: "/reviews/7", label: "Open the approval" },
    });
  });

  test("a new request for the line comes first, and an out-of-date one does not count", () => {
    const fresh: Substitution = { ...approval, id: 8, status: "requested", out_of_date: false, original_part: "CB-10", substitute: "CB-30" };
    const stale: Substitution = { ...approval, id: 6, status: "requested" };
    expect(step([approval, fresh], "engineer")?.link?.to).toBe("/reviews/8");
    expect(step([stale, approval], "engineer")?.link?.to).toBe("/reviews/7");
  });
});
