// Slice 13 case 9: an unconfirmed purchase-order line on the job detail, Shortages and Receiving
// screens. Dates follow Example A in docs/slices/slice-13_spec.md. All data is synthetic.
import { screen } from "@testing-library/react";
import type { JobCoverage, Line } from "../api/types";
import { coverage } from "../test/data";
import { json, renderAt, serve } from "../test/server";
import { sourceText } from "./Job";
import { Receiving } from "./Receiving";
import { countedText } from "./Shortages";
import { countedSupply } from "./supply";

const UNCONFIRMED = "not confirmed, requested 2027-01-20";

const line: Line = {
  line_number: 3, part: "PS-21", quantity: "1.000", status: "needs_review", covered_date: null, short_quantity: "0.000",
  sources: [{ kind: "purchase_order", reference: "PO-121 line 1", quantity: "1.000", date: null, requested_date: "2027-01-20" }],
  reasons: ["Needs 1 from PO-121 line 1, which has no date confirmed by the supplier (requested 2027-01-20)."],
};
const J121: JobCoverage = coverage("J-121", { status: "needs_review", start_date: null, ship_date: null, lines: [line] });

beforeEach(() => sessionStorage.setItem("jrg-as-of", "2027-01-04"));

test("the job detail names the requested date of an unconfirmed line", () => {
  expect(sourceText(line)).toBe(`1 from PO-121 line 1 (${UNCONFIRMED})`);
});

test("Shortages names the requested date of an unconfirmed line", () => {
  expect(countedText(countedSupply([J121])[0]!)).toBe(`PO-121 line 1: 1, ${UNCONFIRMED}`);
});

test("Receiving shows an unconfirmed line as not confirmed", async () => {
  serve({ "GET /api/coverage/": () => json({ as_of: "2027-01-04", jobs: [J121] }) });
  renderAt("/receiving", [{ path: "/receiving", element: <Receiving /> }]);
  const row = (await screen.findByRole("cell", { name: "PO-121 line 1" })).closest("tr")!;
  expect(row).toHaveTextContent(UNCONFIRMED);
});
