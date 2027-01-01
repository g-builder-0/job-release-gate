// Ordering and gathering rules from the Slice 5 spec (rules 4 and 5). All data is synthetic.
import { coverage, shortage, verdict } from "../test/data";
import { verdictCounts } from "../components/VerdictFilter";
import { late } from "./Backlog";
import { boardOrder } from "./Board";
import { dataProblems } from "./DataProblems";
import { queueOrder } from "./Reviews";
import { rankShortages } from "./Shortages";
import { countedSupply } from "./supply";

test("board: ready, ready with deviations, at risk, needs review, blocked; API order within", () => {
  const jobs = [
    verdict("J-1", "blocked"),
    verdict("J-2", "ready"),
    verdict("J-3", "needs_review"),
    verdict("J-4", "ready_with_deviations"),
    verdict("J-5", "ready"),
    verdict("J-6", "at_risk"),
  ];
  expect(boardOrder(jobs).map((j) => j.job_number)).toEqual(["J-2", "J-5", "J-4", "J-6", "J-3", "J-1"]);
});

test("shortages: most jobs blocked, then largest shortfall, then part number", () => {
  const ranked = rankShortages([
    shortage("P-1", ["J-1"], "5.000"),
    shortage("P-2", ["J-1", "J-2"], "1.000"),
    shortage("P-4", ["J-3"], "5.000"),
    shortage("P-3", ["J-3"], "5.000"),
    shortage("P-5", ["J-4"], "9.000"),
  ]);
  expect(ranked.map((s) => s.part)).toEqual(["P-2", "P-5", "P-1", "P-3", "P-4"]);
});

test("shortages: parts a released job is short of come first (Slice 19, Example D)", () => {
  const floor = shortage("P-1", ["J-1"], "1.000");
  floor.jobs[0]!.status = "released";
  const ranked = rankShortages([shortage("P-2", ["J-8", "J-9"], "9.000"), floor]);
  expect(ranked.map((s) => s.part)).toEqual(["P-1", "P-2"]);
});

test("review queue: waiting requests first, newest first", () => {
  const request = (id: number, status: "requested" | "approved" | "rejected") => ({
    id, status, job_number: "J-1", line_number: 1, original_part: "A", substitute: "B", reason: "",
    requested_by: "b", requested_at: "2027-01-04T10:00:00Z", decided_by: null, decided_at: null, decision_reason: "",
    erp_part: "A", out_of_date: false, retired_by: null, retired_at: null, retirement_reason: "", confirmed_part: null,
  });
  const order = queueOrder([request(1, "approved"), request(2, "requested"), request(3, "rejected"), request(4, "requested")]);
  expect(order.map((r) => r.id)).toEqual([4, 2, 3, 1]);
});

test("backlog: a count for every verdict, and late means ship date after promise", () => {
  const jobs = [
    verdict("J-1", "ready"),
    verdict("J-2", "at_risk", { promised_ship_date: "2027-01-04", ship_date: "2027-01-05" }),
    verdict("J-3", "blocked", { ship_date: null }),
    verdict("J-4", "ready", { promised_ship_date: "2027-01-05", ship_date: "2027-01-05" }),
  ];
  expect(verdictCounts(jobs)).toEqual([
    ["ready", 2], ["ready_with_deviations", 0], ["at_risk", 1], ["needs_review", 0], ["blocked", 1],
  ]);
  expect(late(jobs).map((j) => j.job_number)).toEqual(["J-2"]);
});

test("data problems: R-02 and R-07 results that are not pass, and missing records", () => {
  const result = (rule_id: string, status: "pass" | "fail" | "needs_review" | "not_applicable") => ({
    rule_id, title: `Title ${rule_id}`, reviewed: true, status, reasons: [`${rule_id} reason`],
  });
  const problems = dataProblems(
    [
      { job_number: "J-1", status: "fail", required_sccr_a: 1, computed_sccr_a: null, part_problems: [], results: [result("R-02", "needs_review"), result("R-03", "fail"), result("R-07", "pass")] },
      { job_number: "J-2", status: "fail", required_sccr_a: 1, computed_sccr_a: 1, part_problems: [], results: [result("R-07", "fail"), result("R-02", "not_applicable")] },
    ],
    [coverage("J-3", { status: "needs_review", reasons: ["No routing at revision A."] })],
  );
  expect(problems.map((p) => [p.job, p.what, p.status])).toEqual([
    ["J-1", "R-02 Title R-02", "needs_review"],
    ["J-2", "R-07 Title R-07", "fail"],
    ["J-3", "Bill of materials, routing or capacity", "needs_review"],
  ]);
});

test("counted supply: purchase-order lines and receipts with the jobs claiming them", () => {
  const line = (part: string, sources: { kind: "stock" | "purchase_order" | "pending_receipt"; reference: string | null; quantity: string; date: string | null; requested_date: string | null }[]) => ({
    line_number: 1, part, quantity_required: "1.000", status: "covered" as const, covered_date: null, short_quantity: "0", sources, reasons: [],
  });
  const counted = countedSupply([
    coverage("J-1", { lines: [line("P-1", [{ kind: "stock", reference: null, quantity: "1", date: "2027-01-04", requested_date: null }, { kind: "purchase_order", reference: "PO-1 line 1", quantity: "2.000", date: "2027-01-15", requested_date: "2027-01-15" }])] }),
    coverage("J-2", { lines: [line("P-1", [{ kind: "purchase_order", reference: "PO-1 line 1", quantity: "1.000", date: "2027-01-15", requested_date: "2027-01-15" }, { kind: "pending_receipt", reference: "REC-1", quantity: "1.000", date: null, requested_date: null }])] }),
  ]);
  expect(counted).toEqual([
    { reference: "PO-1 line 1", kind: "purchase_order", part: "P-1", quantity: 3, date: "2027-01-15", requested_date: "2027-01-15", jobs: ["J-1", "J-2"] },
    { reference: "REC-1", kind: "pending_receipt", part: "P-1", quantity: 1, date: null, requested_date: null, jobs: ["J-2"] },
  ]);
});
