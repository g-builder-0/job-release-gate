// Slice 5 case 8: every screen has loading, empty and error states. All data is synthetic.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { shortage } from "../test/data";
import { json, never, renderAt, serve, type Handler } from "../test/server";
import { Backlog } from "./Backlog";
import { Board } from "./Board";
import { DataProblems } from "./DataProblems";
import { DeliveryTimeline } from "./DeliveryTimeline";
import { JobScreen } from "./Job";
import { Receiving } from "./Receiving";
import { Review } from "./Review";
import { Reviews } from "./Reviews";
import { Rules } from "./Rules";
import { Shortages } from "./Shortages";

const AS_OF = "2027-01-04";
const listEmpty = {
  "GET /api/verdicts/": () => json({ as_of: AS_OF, jobs: [] }),
  "GET /api/shortages/": () => json({ as_of: AS_OF, shortages: [] }),
  "GET /api/coverage/": () => json({ as_of: AS_OF, jobs: [] }),
  "GET /api/compliance/": () => json({ as_of: AS_OF, jobs: [] }),
  "GET /api/delivery-risks/": () => json({ as_of: AS_OF, risks: [] }),
  "GET /api/substitutions/": () => json({ substitutions: [] }),
  "GET /api/rules/": () => json({ rules: [] }),
} satisfies Record<string, Handler>;

type Case = {
  name: string;
  element: ReactElement;
  route: string;
  path: string;
  api: string[];
  loading: string;
  empty: string;
};

const CASES: Case[] = [
  { name: "Release board", element: <Board />, route: "/board", path: "/board", api: ["GET /api/verdicts/"], loading: "Loading the release board…", empty: "No jobs yet." },
  { name: "Shortages", element: <Shortages />, route: "/shortages", path: "/shortages", api: ["GET /api/shortages/", "GET /api/coverage/"], loading: "Loading shortages…", empty: "No shortages:" },
  { name: "Substitution reviews", element: <Reviews />, route: "/reviews", path: "/reviews", api: ["GET /api/substitutions/"], loading: "Loading substitution requests…", empty: "No substitution requests yet." },
  { name: "Data problems", element: <DataProblems />, route: "/data", path: "/data", api: ["GET /api/compliance/", "GET /api/coverage/"], loading: "Loading data problems…", empty: "No data problems:" },
  { name: "Receiving", element: <Receiving />, route: "/receiving", path: "/receiving", api: ["GET /api/coverage/"], loading: "Loading receiving…", empty: "No pending receipts that a job is waiting for." },
  { name: "Backlog", element: <Backlog />, route: "/backlog", path: "/backlog", api: ["GET /api/verdicts/", "GET /api/shortages/"], loading: "Loading the backlog…", empty: "No job with a known ship date will ship after its promised date." },
  { name: "Delivery timeline", element: <DeliveryTimeline />, route: "/timeline", path: "/timeline", api: ["GET /api/coverage/", "GET /api/verdicts/", "GET /api/delivery-risks/"], loading: "Loading the timeline…", empty: "No job is waiting for a delivery." },
  { name: "Rules", element: <Rules />, route: "/rules", path: "/rules", api: ["GET /api/rules/"], loading: "Loading rules…", empty: "No rules are defined." },
];

beforeEach(() => sessionStorage.setItem("jrg-as-of", AS_OF));

describe.each(CASES)("$name", ({ element, route, path, api, loading, empty }) => {
  const at = () => renderAt(path, [{ path: route, element }]);

  test("shows a loading state", async () => {
    serve({ ...listEmpty, ...Object.fromEntries(api.map((key) => [key, never])) });
    at();
    expect(await screen.findByText(loading)).toBeInTheDocument();
  });

  test("shows an empty state", async () => {
    serve(listEmpty);
    at();
    expect(await screen.findByText(new RegExp(`^${empty.replace(/[.?]/g, "\\$&")}`))).toBeInTheDocument();
  });

  test("shows the server's message and retries", async () => {
    let failing = true;
    const routes: Record<string, Handler> = { ...listEmpty };
    for (const key of api) {
      const ok: Handler = listEmpty[key as keyof typeof listEmpty];
      routes[key] = (request) => (failing ? json({ detail: "Database is locked." }, 500) : ok(request));
    }
    serve(routes);
    at();
    expect(await screen.findByRole("alert")).toHaveTextContent("Database is locked.");
    failing = false;
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText(new RegExp(`^${empty.replace(/[.?]/g, "\\$&")}`))).toBeInTheDocument();
  });
});

describe("Job screen", () => {
  const at = () => renderAt("/jobs/J-99", [{ path: "/jobs/:jobNumber", element: <JobScreen /> }]);

  test("shows a loading state", async () => {
    serve({ "GET /api/jobs/J-99/verdict/": never, "GET /api/jobs/J-99/compliance/": never, "GET /api/jobs/J-99/coverage/": never, "GET /api/substitutions/": never });
    at();
    expect(await screen.findByText("Loading job J-99…")).toBeInTheDocument();
  });

  test("an unknown job shows the server's message, with no Retry that could not help", async () => {
    const missing = () => json({ detail: "No job J-99." }, 404);
    serve({ "GET /api/jobs/J-99/verdict/": missing, "GET /api/jobs/J-99/compliance/": missing, "GET /api/jobs/J-99/coverage/": missing, ...listEmpty });
    at();
    expect(await screen.findByRole("alert")).toHaveTextContent("No job J-99.");
    expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument();
  });

  // Slice 14, D-142: a job that is not open is a plain fact, not a failure.
  test.each([
    ["released", "Released", "J-99 is already on the floor, so there's nothing to check before release."],
    ["complete", "Complete", "J-99 is complete, so there's nothing to check before release."],
    ["cancelled", "Cancelled", "J-99 was cancelled, so there's nothing to check before release."],
  ])("a %s job shows a plain notice", async (job_status, label, detail) => {
    const notOpen = () => json({ detail, job_status }, 404);
    serve({ "GET /api/jobs/J-99/verdict/": notOpen, "GET /api/jobs/J-99/compliance/": notOpen, "GET /api/jobs/J-99/coverage/": notOpen, ...listEmpty });
    at();
    await screen.findByText(detail);
    const notice = screen.getByRole("status");
    expect(notice).toHaveTextContent(`${label}${detail}`);
    expect(within(notice).getByRole("link", { name: "Back to the release board" })).toHaveAttribute("href", "/board");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument();
  });
});

describe("Substitution request screen", () => {
  test("shows a loading state and the server's message for a missing request", async () => {
    let answer: Handler = never;
    serve({ "GET /api/substitutions/7/": (request) => answer(request) });
    renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
    expect(await screen.findByText("Loading the request…")).toBeInTheDocument();
  });

  test("a missing request shows the server's message", async () => {
    serve({ "GET /api/substitutions/7/": () => json({ detail: "No substitution request 7." }, 404) });
    renderAt("/reviews/7", [{ path: "/reviews/:id", element: <Review /> }]);
    expect(await screen.findByRole("alert")).toHaveTextContent("No substitution request 7.");
  });
});

test("a server that cannot be reached says so in plain words", async () => {
  vi.stubGlobal("fetch", async (request: Request) => {
    if (new URL(request.url).pathname === "/api/session/") return json({ user: { username: "t", roles: [] } });
    throw new TypeError("Failed to fetch");
  });
  renderAt("/board", [{ path: "/board", element: <Board /> }]);
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Could not reach the server. Check that it is running, then retry.",
  );
});

// Slice 16 case 4, Example A: an estimate for the buyer, marked so it is not read as a promise (D-146).
test("Shortages screen shows each estimate, marked", async () => {
  sessionStorage.setItem("jrg-as-of", "2027-01-04");
  const cr14 = { ...shortage("CR-14", ["J-114"]), lead_time_days: 60, estimated_arrival: "2027-03-05" };
  serve({
    "GET /api/shortages/": () => json({ as_of: "2027-01-04", shortages: [cr14] }),
    "GET /api/coverage/": () => json({ as_of: "2027-01-04", jobs: [] }),
  });
  renderAt("/shortages", [{ path: "/shortages", element: <Shortages /> }]);
  const row = (await screen.findByRole("cell", { name: "CR-14" })).closest("tr")!;
  expect(row).toHaveTextContent("2027-03-05");
  expect(row).toHaveTextContent("Estimate, not a promise");
  expect(row).toHaveTextContent("if ordered on 2027-01-04, 60-day lead time");
  expect(screen.getByRole("columnheader", { name: "Estimated arrival" })).toBeInTheDocument();
});
