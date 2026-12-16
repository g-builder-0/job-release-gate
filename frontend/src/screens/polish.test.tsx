// Slice 7 cases 1 to 8. All data is synthetic.
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { App } from "../App";
import { coverage, verdict } from "../test/data";
import { json, renderAt, serve } from "../test/server";
import { Backlog } from "./Backlog";
import { Board } from "./Board";
import { JobScreen } from "./Job";

const AS_OF = "2027-01-04";
const jobs = [verdict("J-1", "blocked"), verdict("J-2", "ready"), verdict("J-3", "blocked"), verdict("J-4", "at_risk")];
const verdicts = { "GET /api/verdicts/": () => json({ as_of: AS_OF, jobs }) };
const board = [{ path: "/board", element: <Board /> }];
const listed = () => screen.getAllByRole("link", { name: /^J-/ }).map((link) => link.textContent);

beforeEach(() => sessionStorage.setItem("jrg-as-of", AS_OF));
afterEach(() => vi.useRealTimers());

test("cases 1 and 2: counts add up, and choosing one filters the board", async () => {
  const user = userEvent.setup();
  serve(verdicts);
  renderAt("/board", board);
  const filter = await screen.findByRole("group", { name: "Show jobs by verdict" });
  const counts = within(filter).getAllByRole("button").map((b) => Number(b.querySelector(".count")?.textContent));
  expect(counts).toEqual([4, 1, 0, 1, 0, 2]); // all, then ready, deviations, at risk, review, blocked
  expect(listed()).toEqual(["J-2", "J-4", "J-1", "J-3"]);

  await user.click(within(filter).getByRole("button", { name: /Blocked/ }));
  expect(listed()).toEqual(["J-1", "J-3"]);
  expect(screen.getByRole("table", { name: "Showing only: Blocked" })).toBeInTheDocument();
  expect(within(filter).getByRole("button", { name: /Blocked/ })).toHaveAttribute("aria-pressed", "true");

  await user.click(within(filter).getByRole("button", { name: /All jobs/ }));
  expect(listed()).toEqual(["J-2", "J-4", "J-1", "J-3"]);
});

test("the board says when it was updated, in local time with the zone (D-128)", async () => {
  serve(verdicts);
  renderAt("/board", board);
  expect(await screen.findByText(/^Updated \d{4}-\d{2}-\d{2} \d{2}:\d{2} C[SD]T; refreshes every minute\.$/)).toBeInTheDocument();
});

test("case 2: the address chooses the verdict, and an unknown one shows every job", async () => {
  serve(verdicts);
  const first = renderAt("/board?verdict=at_risk", board);
  await screen.findByRole("table");
  expect(listed()).toEqual(["J-4"]);
  first.unmount();
  renderAt("/board?verdict=nonsense", board);
  await screen.findByRole("table");
  expect(listed()).toHaveLength(4);
});

test("case 3: a verdict with no jobs says so", async () => {
  serve(verdicts);
  renderAt("/board?verdict=needs_review", board);
  expect(await screen.findByText("No jobs with this verdict. Choose All jobs to see the rest.")).toBeInTheDocument();
});

test("case 4: a refresh keeps the rows while loading, and a failed one removes them", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let answer: (response: Response) => void = () => undefined;
  let calls = 0;
  serve({
    "GET /api/verdicts/": () =>
      ++calls === 1 ? json({ as_of: AS_OF, jobs }) : new Promise<Response>((resolve) => (answer = resolve)),
  });
  renderAt("/board", board);
  await screen.findByRole("table");
  await act(() => vi.advanceTimersByTimeAsync(60_000));
  expect(calls).toBe(2);
  expect(listed()).toHaveLength(4);
  await act(async () => answer(json({ detail: "Database is locked." }, 500)));
  expect(await screen.findByRole("alert")).toHaveTextContent("Database is locked.");
  expect(screen.queryByRole("table")).toBeNull();
});

test("case 4: a changed date removes the old verdicts at once", async () => {
  let calls = 0;
  serve({
    "GET /api/verdicts/": () => (++calls === 1 ? json({ as_of: AS_OF, jobs }) : new Promise<Response>(() => undefined)),
  }, ["production_supervisor"]);
  render(<MemoryRouter initialEntries={["/board"]}><App /></MemoryRouter>);
  await screen.findByRole("table");
  fireEvent.change(screen.getByLabelText("As of"), { target: { value: "2027-02-01" } });
  expect(await screen.findByText("Loading the release board…")).toBeInTheDocument();
  expect(screen.queryByRole("table")).toBeNull();
});

test("case 5: full screen shows every job and no filter controls", async () => {
  const user = userEvent.setup();
  serve(verdicts);
  renderAt("/board?verdict=blocked", board);
  await screen.findByRole("table");
  await user.click(screen.getByRole("button", { name: "Show full screen" }));
  expect(listed()).toHaveLength(4);
  expect(screen.getAllByRole("button")).toHaveLength(1); // Leave full screen
  expect(screen.getByRole("list", { name: "Jobs by verdict" })).toHaveTextContent("Blocked");
});

test("case 6: a backlog count opens the board with that verdict", async () => {
  const user = userEvent.setup();
  serve({ ...verdicts, "GET /api/shortages/": () => json({ as_of: AS_OF, shortages: [] }) });
  renderAt("/backlog", [{ path: "/backlog", element: <Backlog /> }, ...board]);
  const tiles = await screen.findByRole("list", { name: "Jobs by verdict" });
  await user.click(within(tiles).getByRole("link", { name: /Blocked/ }));
  expect(await screen.findByRole("heading", { name: "Release board" })).toBeInTheDocument();
  await screen.findByRole("table");
  expect(listed()).toEqual(["J-1", "J-3"]);
});

test("case 7: rules that did not pass come first", async () => {
  const rule = (rule_id: string, status: string) => ({ rule_id, title: "t", status, reasons: [], reviewed: true });
  const results = [rule("R-01", "pass"), rule("R-02", "not_applicable"), rule("R-03", "fail"), rule("R-04", "needs_review"), rule("R-05", "pass")];
  serve({
    "GET /api/jobs/J-1/verdict/": () => json({ as_of: AS_OF, job: verdict("J-1", "blocked") }),
    "GET /api/jobs/J-1/compliance/": () => json({ as_of: AS_OF, job: { job_number: "J-1", status: "fail", required_sccr_a: 1, computed_sccr_a: 1, results, part_problems: [] } }),
    "GET /api/jobs/J-1/coverage/": () => json({ as_of: AS_OF, job: coverage("J-1", {}) }),
    "GET /api/substitutions/": () => json({ substitutions: [] }),
  }, ["data_technician"]); // they see every rule at once (Slice 9 case 7)
  renderAt("/jobs/J-1", [{ path: "/jobs/:jobNumber", element: <JobScreen /> }]);
  const table = await screen.findByRole("table", { name: "Each compliance rule's result for this job" });
  const order = within(table).getAllByRole("cell", { name: /^R-/ }).map((cell) => cell.textContent);
  expect(order).toEqual(["R-03", "R-04", "R-01", "R-02", "R-05"]);
});

test("case 8: the bar names the user's roles in words", async () => {
  serve(verdicts, ["production_supervisor", "buyer"]);
  render(<MemoryRouter initialEntries={["/board"]}><App /></MemoryRouter>);
  expect(await screen.findByText("Production supervisor, buyer")).toBeInTheDocument();
});
