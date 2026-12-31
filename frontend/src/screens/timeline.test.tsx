// Slice 10 cases 10 to 14: the delivery timeline. Dates follow Examples V and Y in
// docs/slices/slice-10_spec.md. All data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import type { DeliveryRisk, JobChange, JobCoverage } from "../api/types";
import { useAsOf } from "../asOf";
import { useSession } from "../session";
import { coverage, verdict } from "../test/data";
import { json, renderAt, serve, type Handler } from "../test/server";
import { DeliveryTimeline } from "./DeliveryTimeline";
import { daysBetween, span, ticks, tips } from "./timeline";

const AS_OF = "2027-01-04";

function waiting(job: string, reference: string, date: string, extra: Partial<JobCoverage>): JobCoverage {
  return coverage(job, {
    start_date: date,
    lines: [{
      line_number: 1, part: "P-400", quantity_required: "2.000", status: "covered", covered_date: date, short_quantity: "0.000",
      sources: [{ kind: "purchase_order", reference, quantity: "2.000", date, requested_date: date }], reasons: [],
    }],
    ...extra,
  });
}

const risk = (reference: string, promised_date: string, first_late_date: string, job_number: string): DeliveryRisk => ({
  reference, promised_date, first_late_date, job_number, promised_ship_date: "2027-01-20",
});

const BEFORE = [
  waiting("J-41", "PO-41 line 1", "2027-01-11", { ship_date: "2027-01-12", promised_ship_date: "2027-01-14" }),
  waiting("J-42", "PO-42 line 1", "2027-01-18", { ship_date: "2027-01-19", promised_ship_date: "2027-01-20" }),
  coverage("J-99"), // all from stock
];
const RISKS = [
  risk("PO-42 line 1", "2027-01-18", "2027-01-20", "J-42"),
  risk("PO-41 line 1", "2027-01-11", "2027-01-14", "J-41"),
  risk("PO-41 line 1", "2027-01-11", "2027-01-20", "J-42"),
];
// PO-41 line 1 on 2027-01-20: PO-42 comes first, so J-41 takes it and J-42 is left with PO-41.
const AFTER = [
  waiting("J-41", "PO-42 line 1", "2027-01-18", { ship_date: "2027-01-19", promised_ship_date: "2027-01-14", status: "at_risk" }),
  waiting("J-42", "PO-41 line 1", "2027-01-20", { ship_date: "2027-01-21", promised_ship_date: "2027-01-20", status: "at_risk" }),
  coverage("J-99"),
];
const J41: JobChange = { job_number: "J-41", promised_ship_date: "2027-01-14", before_ship_date: "2027-01-12", after_ship_date: "2027-01-19", before_verdict: "ready", after_verdict: "at_risk" };
const J42: JobChange = { job_number: "J-42", promised_ship_date: "2027-01-20", before_ship_date: "2027-01-19", after_ship_date: "2027-01-21", before_verdict: "ready", after_verdict: "at_risk" };
const VERDICTS = [verdict("J-41", "ready"), verdict("J-42", "ready"), verdict("J-99", "ready")];

const NINE_DAYS = "If PO-41 line 1 is 9 or more days late, J-42 will miss its promised date too.";
const TWO_DAYS = "If PO-42 line 1 is 2 or more days late, J-42 will miss its promised date.";
const PROMISED = "Showing every delivery on its promised date.";

type Options = { jobs?: JobCoverage[]; risks?: DeliveryRisk[]; whatIf?: Handler; verdicts?: typeof VERDICTS; extra?: ReactNode };

function open(options: Options = {}) {
  const asked: unknown[] = [];
  const answer = options.whatIf ?? (() => json({ as_of: AS_OF, jobs: AFTER, changes: [J41, J42] }));
  serve({
    "GET /api/coverage/": () => json({ as_of: AS_OF, jobs: options.jobs ?? BEFORE }),
    "GET /api/verdicts/": () => json({ as_of: AS_OF, jobs: options.verdicts ?? VERDICTS }),
    "GET /api/delivery-risks/": () => json({ as_of: AS_OF, risks: options.risks ?? RISKS }),
    "POST /api/what-if/": async (request) => {
      asked.push({ as_of: new URL(request.url).searchParams.get("as_of"), ...(await request.clone().json()) });
      return answer(request);
    },
  });
  function Screen() {
    const { setAsOf } = useAsOf();
    return (
      <>
        <button type="button" onClick={() => setAsOf("2027-01-05")}>Next day</button>
        <DeliveryTimeline />
        {options.extra}
      </>
    );
  }
  renderAt("/timeline", [{ path: "/timeline", element: <Screen /> }]);
  return asked;
}

const rows = (name: string) => within(screen.getByRole("list", { name })).getAllByRole("listitem").map((li) => li.textContent);
const press = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));
const showing = (text: string | RegExp) => screen.findByText(text);

beforeEach(() => sessionStorage.setItem("jrg-as-of", AS_OF));

test("says how late each delivery can be, without being asked", async () => {
  const asked = open();
  await showing(PROMISED);
  expect(rows("If a delivery is late")).toEqual([
    TWO_DAYS,
    "If PO-41 line 1 is 3 or more days late, J-41 will miss its promised date.",
    NINE_DAYS,
  ]);
  expect(asked).toEqual([]);
});

test("names every job that tips on the same day", () => {
  const three = ["J-1", "J-2", "J-3"].map((job) => risk("PO-5 line 1", "2027-01-11", "2027-01-18", job));
  const sentence = (risks: DeliveryRisk[]) => tips(AS_OF, risks).map((tip) => tip.sentence);
  expect(sentence(three)).toEqual(["If PO-5 line 1 is 7 or more days late, J-1, J-2 and J-3 will miss their promised dates."]);
  expect(sentence(three.slice(0, 2))).toEqual(["If PO-5 line 1 is 7 or more days late, J-1 and J-2 will miss their promised dates."]);
});

test("an overdue delivery gets a date instead of days late", () => {
  expect(tips(AS_OF, [risk("PO-43 line 1", "2026-12-18", "2027-01-29", "J-43")])[0]?.sentence).toBe(
    "If PO-43 line 1, already overdue, arrives on 2027-01-29 or later, J-43 will miss its promised date.",
  );
});

test("says so when no delay would make a job late", async () => {
  open({ risks: [] });
  expect(await showing("No late delivery would make another job miss its promised date.")).toBeInTheDocument();
  expect(rows("Deliveries")).toHaveLength(2);
});

test("the calendar lists each delivery, and each job that waits for one", async () => {
  open();
  await showing(PROMISED);
  expect(rows("Deliveries")).toEqual(["PO-41 line 1 2 of P-400, due 2027-01-11", "PO-42 line 1 2 of P-400, due 2027-01-18"]);
  expect(rows("Jobs waiting for a delivery")).toEqual([
    "J-41 ✓Ready Starts 2027-01-11, ships 2027-01-12, promised 2027-01-14",
    "J-42 ✓Ready Starts 2027-01-18, ships 2027-01-19, promised 2027-01-20",
  ]);
  expect(screen.getByText("1 other job does not wait for a delivery.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "J-41" })).toHaveAttribute("href", "/jobs/J-41");
});

test("a job with no ship date says so, and an overdue delivery is named as overdue", async () => {
  open({
    jobs: [
      ...BEFORE.slice(0, 1),
      waiting("J-43", "PO-43 line 1", "2026-12-18", { status: "needs_review", start_date: null, ship_date: null }),
      ...BEFORE.slice(1),
      coverage("J-98"),
    ],
    verdicts: [verdict("J-43", "needs_review"), ...VERDICTS],
  });
  await showing(PROMISED);
  expect(rows("Deliveries")[0]).toBe("PO-43 line 1 2 of P-400, overdue since 2026-12-18");
  expect(rows("Jobs waiting for a delivery")[2]).toBe("J-43 ?Needs review No ship date yet, promised 2027-01-20"); // last
  expect(screen.getByText("2 other jobs do not wait for a delivery.")).toBeInTheDocument();
  const overdue = within(screen.getByRole("list", { name: "Deliveries" })).getAllByRole("listitem")[0]!;
  expect(overdue.querySelector<HTMLElement>(".tl-marker")!.style.left).toBe("0%"); // not off the calendar
});

test("choosing a sentence shows that delay, before and after, and it can be undone", async () => {
  const asked = open();
  await press(NINE_DAYS);
  await showing("Showing PO-41 line 1 arriving on 2027-01-20. 2 jobs change. Nothing is saved.");
  expect(asked).toEqual([{ as_of: AS_OF, deliveries: [{ reference: "PO-41 line 1", date: "2027-01-20" }] }]);
  expect(screen.getByRole("button", { name: NINE_DAYS })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: TWO_DAYS })).toHaveAttribute("aria-pressed", "false");
  expect(rows("Deliveries")).toEqual(["PO-41 line 1 2 of P-400, arrives 2027-01-20, was due 2027-01-11"]);
  expect(rows("Jobs that change")).toEqual([
    "J-41 !At risk Starts 2027-01-18, ships 2027-01-19, promised 2027-01-14 Was Ready, shipping 2027-01-12",
    "J-42 !At risk Starts 2027-01-20, ships 2027-01-21, promised 2027-01-20 Was Ready, shipping 2027-01-19",
  ]);
  expect(screen.queryByText(/not wait for a delivery/)).toBeNull();

  await press("Back to the promised dates");
  await showing(PROMISED);
  expect(rows("Jobs waiting for a delivery")[0]).toContain("ships 2027-01-12");

  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  await press(NINE_DAYS); // choosing it again undoes it
  await showing(PROMISED);
  expect(asked).toHaveLength(2);
});

test("a delay lists the jobs it makes late first, and a job that had no ship date", async () => {
  const jobs = [
    waiting("J-41", "PO-41 line 1", "2027-01-13", { ship_date: "2027-01-14" }),
    waiting("J-42", "PO-41 line 1", "2027-01-20", { ship_date: "2027-01-21", status: "at_risk" }),
  ];
  const changes: JobChange[] = [
    { ...J41, after_ship_date: "2027-01-14", after_verdict: "ready" },
    { ...J42, before_ship_date: null, before_verdict: "needs_review" },
  ];
  open({ whatIf: () => json({ as_of: AS_OF, jobs, changes }) });
  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  const [first, second] = rows("Jobs that change");
  expect(first).toContain("J-42");
  expect(first).toContain("Was Needs review, no ship date");
  expect(second).toContain("J-41");
});

test("the picture marks the tipping days, the delay and a late job", async () => {
  open();
  await showing(PROMISED);
  const track = (name: string, row: number) =>
    within(screen.getByRole("list", { name })).getAllByRole("listitem")[row]!.querySelector(".tl-track") as HTMLElement;
  const left = (element: Element) => (element as HTMLElement).style.left;
  // The calendar runs from 01-04 to the day after 01-20: 18 days.
  const day = (n: number) => `${Number(((n / 18) * 100).toPrecision(6))}%`;
  const delivery = track("Deliveries", 0);
  expect([...delivery.querySelectorAll(".tl-marker")].map(left)).toEqual([day(7)]);
  expect([...delivery.querySelectorAll(".tl-tip")].map(left)).toEqual([day(10), day(16)]);
  const bar = track("Jobs waiting for a delivery", 0).querySelector(".tl-bar") as HTMLElement;
  expect([bar.className, bar.style.left, bar.style.width]).toEqual(["tl-bar", day(7), day(2)]);
  expect(left(track("Jobs waiting for a delivery", 0).querySelector(".tl-promise")!)).toBe(day(11)); // the end of 01-14

  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  const classes = (element: HTMLElement, selector: string) => [...element.querySelectorAll(selector)].map((e) => e.className);
  expect(classes(track("Deliveries", 0), ".tl-marker")).toEqual(["tl-marker was", "tl-marker"]);
  expect(classes(track("Jobs that change", 0), ".tl-bar")).toEqual(["tl-bar was", "tl-bar late"]);
});

test("a refusal shows the server's message and keeps the last good picture", async () => {
  let refuse = false;
  open({
    whatIf: () =>
      refuse
        ? json({ deliveries: ["No open purchase-order line matches PO-42 line 1."] }, 400)
        : json({ as_of: AS_OF, jobs: AFTER, changes: [J41, J42] }),
  });
  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  refuse = true;
  await press(TWO_DAYS);
  expect(await screen.findByRole("alert")).toHaveTextContent("No open purchase-order line matches PO-42 line 1.");
  expect(screen.getByText(/Showing PO-41 line 1 arriving/)).toBeInTheDocument();
  await press("Back to the promised dates");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("an answer that arrives late does not replace a newer one", async () => {
  const release: ((response: Response) => void)[] = [];
  open({ whatIf: () => new Promise<Response>((resolve) => release.push(resolve)) });
  await press(TWO_DAYS);
  await press(NINE_DAYS);
  await waitFor(() => expect(release).toHaveLength(2));
  release[1]?.(json({ as_of: AS_OF, jobs: AFTER, changes: [J41, J42] }));
  await showing(/Showing PO-41 line 1/);
  release[0]?.(json({ as_of: AS_OF, jobs: AFTER, changes: [J42] }));
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(screen.getByText(/Showing PO-41 line 1/)).toBeInTheDocument();
});

test("a refusal that arrives late is ignored", async () => {
  const release: ((response: Response) => void)[] = [];
  open({ whatIf: () => new Promise<Response>((resolve) => release.push(resolve)) });
  await press(TWO_DAYS);
  await press(NINE_DAYS);
  await waitFor(() => expect(release).toHaveLength(2));
  release[1]?.(json({ as_of: AS_OF, jobs: AFTER, changes: [J41, J42] }));
  await showing(/Showing PO-41 line 1/);
  release[0]?.(json({ detail: "Database is locked." }, 500));
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("an answer that arrives after going back is ignored", async () => {
  const release: ((response: Response) => void)[] = [];
  let hold = false;
  const good = () => json({ as_of: AS_OF, jobs: AFTER, changes: [J41, J42] });
  open({ whatIf: () => (hold ? new Promise<Response>((resolve) => release.push(resolve)) : good()) });
  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  hold = true;
  await press(TWO_DAYS);
  await waitFor(() => expect(release).toHaveLength(1));
  await press("Back to the promised dates");
  release[0]?.(good());
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(screen.getByText(PROMISED)).toBeInTheDocument();
});

test("a signed-out reader is told to sign in again", async () => {
  function Who() {
    return <p>{useSession().user ? "signed in" : "signed out"}</p>;
  }
  open({ whatIf: () => json({ detail: "Authentication credentials were not provided." }, 403), extra: <Who /> });
  await screen.findByText("signed in");
  await press(NINE_DAYS);
  expect(await screen.findByText("signed out")).toBeInTheDocument();
});

test("says nothing about other jobs when every job waits for a delivery", async () => {
  open({ jobs: BEFORE.slice(0, 2) });
  await showing(PROMISED);
  expect(screen.queryByText(/not wait for a delivery/)).toBeNull();
});

test("a new as-of date undoes the choice", async () => {
  open();
  await press(NINE_DAYS);
  await showing(/2 jobs change/);
  await press("Next day");
  await showing(PROMISED);
  expect(screen.queryByText(/2 jobs change/)).toBeNull();
});

describe("calendar arithmetic", () => {
  test("days cross a clock change and go backward", () => {
    expect(daysBetween("2027-03-13", "2027-03-15")).toBe(2); // United States clocks change on 03-14
    expect(daysBetween("2027-01-11", "2027-01-04")).toBe(-7);
  });

  test("the calendar ends the day after the last date, with ten labels at most", () => {
    expect(span(AS_OF, ["2027-01-20", null, "2026-12-18"])).toBe(18);
    expect(ticks(AS_OF, 31).map((t) => t.label)).toEqual(["Jan 4", "Jan 11", "Jan 18", "Jan 25", "Feb 1"]);
    expect(ticks(AS_OF, 400).length).toBeLessThanOrEqual(10);
  });
});
