// Slice 22 cases 24 to 27: work centers, steps that run over, and a job's production dates.
// All data is synthetic.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { JobCoverage, Role, RunningOver, WorkCenter } from "../api/types";
import { coverage, verdict } from "../test/data";
import { json, renderAt, serve, type Handler } from "../test/server";
import { countWaiting } from "../waiting";
import { dataProblems } from "./DataProblems";
import { JobScreen } from "./Job";
import { nextStep } from "./nextStep";
import { addedText, percentText, WorkCenters } from "./WorkCenters";

const ROUTING = { expected: "100.00", worked: "112.00", percent: "12.0", warning: "Steps took 12% more hours than planned." };
const WIRING: WorkCenter = {
  name: "Wiring", people: 4, hours_per_person: "8.00", routing_check: ROUTING,
  capacity_check: { expected: "160.00", worked: "152.00", percent: "-5.0", warning: null },
};
const PAINTING: WorkCenter = { name: "Painting", people: null, hours_per_person: null, routing_check: null, capacity_check: null };
const CLOSED: WorkCenter = { ...WIRING, name: "Test", people: 0, routing_check: null, capacity_check: null };
const OVER: RunningOver = {
  job_number: "J-1", sequence: 20, work_center: "Wiring", routing_hours: "12.00", hours_worked: "14.50", days_left: 1, added: null,
};
const SET: RunningOver = {
  ...OVER, days_left: 3, added: { days: 4, from_date: "2027-01-04", reason: "Rework.", set_by: "super-1" },
};
const POST = "POST /api/running-over/";

function open(roles: Role[], extra: Record<string, Handler> = {}, over: () => RunningOver[] = () => [OVER]) {
  const calls = serve({
    "GET /api/work-centers/": () => json({ as_of: "2027-01-04", work_centers: [PAINTING, CLOSED, WIRING], running_over: over() }),
    ...extra,
  }, roles);
  renderAt("/work-centers", [{ path: "/work-centers", element: <WorkCenters /> }]);
  return calls;
}

const row = (name: string) =>
  within(screen.getByRole("table", { name: /People at each work center/ })).getByRole("cell", { name }).closest("tr")!;

test("words for a check and for the supervisor's days", () => {
  expect(percentText(ROUTING)).toBe("112 against 100 (+12%)");
  expect(percentText(WIRING.capacity_check)).toBe("152 against 160 (-5%)");
  expect(percentText({ expected: "0.00", worked: "8.00", percent: null, warning: "x" })).toBe("8 against 0");
  expect(percentText(null)).toBe("Nothing to compare yet");
  expect(addedText(OVER)).toBe("1 day, assumed");
  expect(addedText(SET)).toBe("3 of 4 days set by super-1 from 2027-01-04: Rework.");
});

test("each work center shows its people, its checks and any warning", async () => {
  open(["planner"]);
  await screen.findByText("Steps took 12% more hours than planned.");
  expect(within(row("Wiring")).getByText("4 people, 8 hours each")).toBeInTheDocument();
  expect(within(row("Wiring")).getByText("152 against 160 (-5%)")).toBeInTheDocument();
  expect(within(row("Test")).getByText("Closed on this day")).toBeInTheDocument();
  expect(within(row("Painting")).getByText(/No capacity recorded/)).toBeInTheDocument();
});

test("the production supervisor sets the days for a step that ran over", async () => {
  const user = userEvent.setup();
  let current = [OVER];
  let sent: unknown;
  open(["production_supervisor"], {
    [POST]: async (request) => {
      sent = await request.json();
      current = [SET];
      return json(SET, 201);
    },
  }, () => current);
  await user.click(await screen.findByRole("button", { name: "Set days for J-1 step 20" }));
  const form = screen.getByRole("form", { name: "How long will J-1 step 20 (Wiring) still take?" });
  const days = within(form).getByLabelText("Working days still needed, counting today");
  expect(days).toHaveFocus();
  await user.type(days, "4");
  await user.type(within(form).getByLabelText("Reason"), "Rework.");
  await user.click(within(form).getByRole("button", { name: "Save" }));
  expect(await screen.findByText("3 of 4 days set by super-1 from 2027-01-04: Rework.")).toBeInTheDocument();
  expect(sent).toEqual({ job_number: "J-1", sequence: 20, days: 4, reason: "Rework." });
  expect(screen.queryByRole("form")).toBeNull();
});

test("a refused setting says why and keeps what was typed", async () => {
  const user = userEvent.setup();
  open(["production_supervisor"], {
    [POST]: () => json({ days: ["Give 2 to 60 working days. Without a setting, the tool assumes 1."] }, 400),
  });
  await user.click(await screen.findByRole("button", { name: "Set days for J-1 step 20" }));
  const days = screen.getByLabelText("Working days still needed, counting today");
  await user.type(days, "1");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Give 2 to 60 working days.");
  expect(days).toHaveValue(1);
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("form")).toBeNull();
});

test("other roles see the step but cannot set its days", async () => {
  open(["planner"]);
  expect(await screen.findByText("1 day, assumed")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Set days/ })).toBeNull();
});

const STEP = { sequence: 10, work_center: "Wiring", hours: "16.00", first_day: "2027-01-06", last_day: "2027-01-07", waits: true };
const J2: JobCoverage = coverage("J-2", { ship_date: "2027-01-08", steps: [{ ...STEP, sequence: 5, work_center: "Layout", waits: false }, STEP] });

test("the job screen shows when each step is done and where the job waits", async () => {
  serve({
    "GET /api/jobs/J-2/verdict/": () => json({ job: verdict("J-2", "ready") }),
    "GET /api/jobs/J-2/compliance/": () => json({ job: { job_number: "J-2", status: "pass", required_sccr_a: 1, computed_sccr_a: 1, results: [], part_problems: [] } }),
    "GET /api/jobs/J-2/coverage/": () => json({ job: J2 }),
    "GET /api/substitutions/": () => json({ substitutions: [] }),
  });
  renderAt("/jobs/J-2", [{ path: "/jobs/:jobNumber", element: <JobScreen /> }]);
  const table = await screen.findByRole("table", { name: /When each step is done/ });
  expect(within(table).getByRole("row", { name: "10 Wiring 16 2027-01-06 2027-01-07 Waits for other jobs" })).toBeInTheDocument();
  expect(within(table).getByRole("row", { name: "5 Layout 16 2027-01-06 2027-01-07" })).toBeInTheDocument();
});

test("the next step for a late job names the wait", () => {
  const facts = (job: JobCoverage) => nextStep({
    verdict: verdict("J-2", "at_risk"), coverage: job, requests: [], asOf: "2027-01-04", user: null,
    compliance: { job_number: "J-2", status: "pass", required_sccr_a: 1, computed_sccr_a: 1, results: [], part_problems: [] },
  })?.text;
  expect(facts(J2)).toBe("Every part is covered now. The job waits its turn at Wiring. More people or hours there, or a higher priority, could bring the ship date forward.");
  expect(facts(coverage("J-2"))).toBe("Every part is covered now. The ship date is set by the production time.");
});

test("the sidebar counts the steps that ran over with no days set", () => {
  expect(countWaiting([], [], [], [], [], 0, [OVER, SET])["/work-centers"]).toBe(1);
});

test("missing capacity is a data problem with a name that fits", () => {
  const [problem] = dataProblems([], [coverage("J-1", { status: "needs_review", reasons: ["No capacity is recorded for Painting."] })]);
  expect(problem!.what).toBe("Bill of materials, routing or capacity");
});
