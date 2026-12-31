// Slice 19 cases 5, 6 and 8: released jobs on the shortage lists. Quantities follow Examples A and B
// in docs/slices/slice-19_spec.md. All data is synthetic.
import { screen, within } from "@testing-library/react";
import type { Shortage } from "../api/types";
import { shortage, verdict } from "../test/data";
import { json, renderAt, serve } from "../test/server";
import { Backlog } from "./Backlog";
import { Shortages } from "./Shortages";

const AS_OF = "2027-01-04";
beforeEach(() => sessionStorage.setItem("jrg-as-of", AS_OF));

const both: Shortage = {
  ...shortage("P-1", [], "7.000"),
  jobs: [
    { job_number: "J-1", short_quantity: "2.000", status: "released" },
    { job_number: "J-9", short_quantity: "5.000", status: "open" },
  ],
};
const floorOnly: Shortage = {
  ...shortage("P-3", [], "1.000"),
  jobs: [{ job_number: "J-1", short_quantity: "1.000", status: "released" }],
};

function show(shortages: Shortage[]) {
  serve({ "GET /api/shortages/": () => json({ as_of: AS_OF, shortages }) });
  renderAt("/shortages", [{ path: "/shortages", element: <Shortages /> }]);
}
const rowOf = async (part: string) => (await screen.findByRole("cell", { name: part })).closest("tr")!;

test("case 5: a released job is marked and not linked; open jobs are linked", async () => {
  show([both]);
  const row = await rowOf("P-1");
  const items = within(row).getAllByRole("listitem").map((item) => item.textContent);
  expect(items).toEqual(["J-1 On the floor short 2", "J-9 short 5"]);
  expect(within(row).getAllByRole("link").map((link) => link.textContent)).toEqual(["J-9"]);
  expect(within(row).getByRole("cell", { name: "7" })).toBeInTheDocument();
});

test("case 6: supply a released job claimed is shown as already counted", async () => {
  show([{ ...both, counted: [{ kind: "purchase_order", reference: "PO-1 line 1", quantity: "3.000", date: "2027-01-08", requested_date: "2027-01-08" }] }]);
  const row = await rowOf("P-1");
  expect(row).toHaveTextContent("PO-1 line 1: 3, promised 2027-01-08");
  expect(row).not.toHaveTextContent("Nothing on order");
});

test("nothing on order is said when no supply is counted", async () => {
  show([both]);
  expect(await rowOf("P-1")).toHaveTextContent("Nothing on order");
});

test("case 8: the planner's list keeps to parts that block an open job", async () => {
  serve({
    "GET /api/verdicts/": () => json({ as_of: AS_OF, jobs: [verdict("J-9", "blocked")] }),
    "GET /api/shortages/": () => json({ as_of: AS_OF, shortages: [floorOnly, both] }),
  });
  renderAt("/backlog", [{ path: "/backlog", element: <Backlog /> }]);
  const table = await screen.findByRole("table", { name: "Short parts that block jobs" });
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows).toHaveLength(1);
  expect(rows[0]).toHaveTextContent("P-1");
  expect(rows[0]).toHaveTextContent("J-1 On the floor short 2");
});
