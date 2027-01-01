// Slice 23 cases 1 to 6: the as-of date follows today (D-187, D-188). All data is synthetic.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { App } from "./App";
import { coverage, verdict } from "./test/data";
import { json, serve } from "./test/server";

const MINUTE = 60_000;
let asked: (string | null)[] = [];

const line = {
  line_number: 1, part: "CB-1", quantity_required: "1.000", circuit_role: "power" as const, status: "short" as const,
  covered_date: null, short_quantity: "1.000", sources: [], reasons: [],
};
const state = { job_number: "J-80", verdict: "blocked" as const, computed_sccr_a: 1, required_sccr_a: 1, reasons: [] };
const request = {
  id: 7, job_number: "J-80", line_number: 1, original_part: "CB-1", substitute: "CB-2", reason: "", status: "requested",
  requested_by: "someone-else", requested_at: "2027-01-04T09:00:00Z", decided_by: null, decided_at: null,
  decision_reason: "", approval_refused_because: [], before: state, after: state,
};

function open(path: string) {
  asked = [];
  const answer = (body: object) => (incoming: Request) => {
    asked.push(new URL(incoming.url).searchParams.get("as_of"));
    return json(body);
  };
  serve(
    {
      "GET /api/verdicts/": answer({ jobs: [verdict("J-80", "ready")] }),
      "GET /api/compliance/": () => json({ jobs: [] }),
      "GET /api/coverage/": () => json({ jobs: [] }),
      "GET /api/shortages/": () => json({ shortages: [] }),
      "GET /api/substitutions/": () => json({ substitutions: [] }),
      "GET /api/rules/": () => json({ rules: [] }),
      "GET /api/delivery-risks/": () => json({ risks: [] }),
      "GET /api/work-centers/": () => json({ work_centers: [], running_over: [] }),
      "GET /api/delivery-updates/": () => json({ status: { failed: 0 } }),
      "GET /api/jobs/J-80/verdict/": answer({ job: verdict("J-80", "blocked") }),
      "GET /api/jobs/J-80/compliance/": () =>
        json({ job: { job_number: "J-80", status: "pass", required_sccr_a: 1, computed_sccr_a: 1, results: [], part_problems: [] } }),
      "GET /api/jobs/J-80/coverage/": () => json({ job: coverage("J-80", { lines: [line] }) }),
      "GET /api/substitutions/7/": answer(request),
    },
    ["buyer", "engineer"],
  );
  return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
}

const field = () => screen.getByLabelText("As of") as HTMLInputElement;
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const last = () => asked[asked.length - 1];
const notice = () => screen.queryByRole("note", { name: "Date" });

beforeEach(() => {
  sessionStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.setSystemTime(new Date(2027, 0, 12, 23, 59, 30)); // half a minute before midnight, local time
});
afterEach(() => {
  vi.useRealTimers();
  sessionStorage.clear();
  window.history.replaceState(null, "", "/");
});

test("case 1: with no date picked, the board moves to the new day by itself", async () => {
  open("/board");
  await screen.findByRole("table");
  expect(last()).toBe("2027-01-12");
  expect(screen.getByText("Which jobs can start production? As of today, 2027-01-12.")).toBeInTheDocument();
  await wait(MINUTE);
  expect(last()).toBe("2027-01-13");
  expect(field().value).toBe("2027-01-13");
  expect(screen.getByText("Which jobs can start production? As of today, 2027-01-13.")).toBeInTheDocument();
});

test.each(["/shortages", "/backlog", "/timeline"])("case 1: %s says today, and only while it is", async (path) => {
  open(path);
  expect(await screen.findByText(/As of today, 2027-01-12\.$/)).toBeInTheDocument();
  expect(screen.getByText("Today")).toBeInTheDocument();
  fireEvent.change(field(), { target: { value: "2027-01-20" } });
  expect(await screen.findByText(/As of 2027-01-20\.$/)).toBeInTheDocument();
  expect(screen.queryByText("Today")).toBeNull();
});

test("case 2: a tab shown again after midnight moves at once", async () => {
  open("/board");
  await screen.findByRole("table");
  vi.setSystemTime(new Date(2027, 0, 13, 9, 0, 0));
  act(() => void document.dispatchEvent(new Event("visibilitychange")));
  expect(field().value).toBe("2027-01-13");
});

test("case 3: a picked date stays after midnight and after a reload", async () => {
  const first = open("/board");
  await screen.findByRole("table");
  fireEvent.change(field(), { target: { value: "2027-01-20" } });
  await wait(MINUTE);
  expect(last()).toBe("2027-01-20");
  first.unmount();
  open("/board");
  await screen.findByRole("table");
  expect(last()).toBe("2027-01-20");
});

test("case 3: a date in the address stays after midnight", async () => {
  window.history.replaceState(null, "", "/board?as_of=2027-01-20");
  open("/board");
  await screen.findByRole("table");
  await wait(MINUTE);
  expect(last()).toBe("2027-01-20");
});

test("case 4: a picked date is named, and Back to today undoes it for good", async () => {
  window.history.replaceState(null, "", "/board?verdict=ready&as_of=2027-01-20");
  const first = open("/board");
  await screen.findByRole("table");
  expect(notice()).toHaveTextContent("Showing 2027-01-20, not today.");
  expect(screen.getByText("Which jobs can start production? As of 2027-01-20.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Back to today" }));
  expect(notice()).toBeNull();
  expect(field().value).toBe("2027-01-12");
  expect(window.location.search).toBe("?verdict=ready");
  first.unmount();
  open("/board");
  await screen.findByRole("table");
  expect(last()).toBe("2027-01-12");
});

test("case 5: picking today's date is the same as picking none", async () => {
  open("/board");
  await screen.findByRole("table");
  expect(notice()).toBeNull();
  fireEvent.change(field(), { target: { value: "2027-01-20" } });
  fireEvent.change(field(), { target: { value: "2027-01-12" } });
  expect(notice()).toBeNull();
  await screen.findByRole("table");
  await wait(MINUTE);
  expect(last()).toBe("2027-01-13");
});

test("case 5: going back to today just after midnight gives the new day at once", async () => {
  window.history.replaceState(null, "", "/board?as_of=2027-01-20");
  open("/board");
  await screen.findByRole("table");
  vi.setSystemTime(new Date(2027, 0, 13, 0, 0, 5));
  fireEvent.click(screen.getByRole("button", { name: "Back to today" }));
  expect(field().value).toBe("2027-01-13");
});

test("case 6: a half-filled substitute form keeps its text at midnight", async () => {
  open("/jobs/J-80");
  fireEvent.click(await screen.findByRole("button", { name: "Propose substitute for line 1" }));
  fireEvent.change(screen.getByLabelText("Substitute part number"), { target: { value: "CB-2" } });
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Same rating" } });
  await wait(MINUTE);
  expect(last()).toBe("2027-01-13");
  expect(await screen.findByLabelText("Substitute part number")).toHaveValue("CB-2");
  expect(screen.getByLabelText("Reason")).toHaveValue("Same rating");
  // Starting again gives an empty form.
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  fireEvent.click(screen.getByRole("button", { name: "Propose substitute for line 1" }));
  expect(screen.getByLabelText("Substitute part number")).toHaveValue("");
});

test("case 6: a half-written decision reason keeps its text at midnight", async () => {
  open("/reviews/7");
  fireEvent.change(await screen.findByLabelText("Reason for the decision"), { target: { value: "Checked the" } });
  await wait(MINUTE);
  expect(last()).toBe("2027-01-13");
  expect(await screen.findByLabelText("Reason for the decision")).toHaveValue("Checked the");
});
