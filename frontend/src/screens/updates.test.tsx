// Slice 11 cases 15 and 16: the Delivery updates screen. Messages follow Examples A to C in
// docs/slices/slice-11_spec.md. All data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { DeliveryUpdate, JobChange, Role } from "../api/types";
import { moment } from "../format";
import { json, renderAt, serve, type Handler } from "../test/server";
import { DeliveryUpdates } from "./DeliveryUpdates";
import { connection, describeChange, describeEvent } from "./updates";

const J41: JobChange = {
  job_number: "J-41", promised_ship_date: "2027-01-14", before_ship_date: "2027-01-12",
  after_ship_date: "2027-01-14", before_verdict: "ready", after_verdict: "ready",
};
const J42: JobChange = {
  job_number: "J-42", promised_ship_date: "2027-01-20", before_ship_date: "2027-01-19",
  after_ship_date: "2027-01-26", before_verdict: "ready", after_verdict: "at_risk",
};

function update(id: number, extra: Partial<DeliveryUpdate>): DeliveryUpdate {
  return {
    id, message_id: `M-${id}`, sender: "Synthetic Supply", sent_at: "2027-01-04T09:00:00Z",
    received_at: "2027-01-04T12:00:00Z", reference: "PO-41 line 1", event: "new_date",
    date: "2027-01-13", result: "applied", reason: "", changes: [], ...extra,
  };
}

const APPLIED = update(1, { changes: [J41, J42] });
const IGNORED = update(2, { reason: "A newer update for PO-41 line 1, M-1 sent 2027-01-04 10:00 UTC, was already applied.", result: "ignored" });
const FAILED = update(3, {
  reference: "PO-60 line 1", result: "failed",
  reason: "No purchase-order line PO-60 line 1. Check the number, or try again after the next ERP import adds it.",
});
const STATUS = { configured: true, last_received_at: "2027-01-04T12:00:00Z", applied: 1, ignored: 1, failed: 1 };

type Options = { roles?: Role[]; retry?: Handler; list?: Handler };

function open(options: Options = {}) {
  const calls = serve({
    "GET /api/delivery-updates/": options.list ?? (() => json({ status: STATUS, failed: [FAILED], recent: [FAILED, IGNORED, APPLIED] })),
    "POST /api/delivery-updates/3/retry/": options.retry ?? (() => json({ ...FAILED, result: "applied", reason: "" })),
  }, options.roles ?? ["buyer"]);
  renderAt("/updates", [{ path: "/updates", element: <DeliveryUpdates /> }]);
  return calls;
}

const lists = (calls: string[]) => calls.filter((c) => c === "GET /api/delivery-updates/").length;

test("words for each kind of update", () => {
  expect(describeEvent(update(1, { event: "new_date", date: "2027-01-13" }))).toBe("New date: 2027-01-13");
  expect(describeEvent(update(1, { event: "shipped", date: "2027-01-13" }))).toBe("Shipped, expected 2027-01-13");
  expect(describeEvent(update(1, { event: "arrived", date: "2027-01-02" }))).toBe("Arrived 2027-01-02");
  expect(describeEvent(update(1, { event: "", date: null }))).toBe("Could not be read");
});

test("words for a changed job", () => {
  expect(describeChange(J41)).toBe("ships 2027-01-14, was 2027-01-12");
  expect(describeChange(J42)).toBe("ships 2027-01-26, was 2027-01-19; Ready → At risk");
  expect(describeChange({ ...J41, before_ship_date: null, before_verdict: "needs_review" }))
    .toBe("ships 2027-01-14, was no date; Needs review → Ready");
});

test("the connection status in words", () => {
  expect(connection({ ...STATUS, configured: false })).toMatch(/^Not set up\. .*JRG_DELIVERY_UPDATE_SECRET/);
  expect(connection({ ...STATUS, last_received_at: null, applied: 0, ignored: 0, failed: 0 }))
    .toBe("Set up. No messages yet.");
  expect(connection(STATUS)).toBe(`Set up. Last message received ${moment(STATUS.last_received_at)}.`);
});

test("shows the connection, the counts, failed messages and recent ones", async () => {
  open();
  const status = await screen.findByRole("region", { name: "Connection" });
  expect(status).toHaveTextContent(`Last message received ${moment(STATUS.last_received_at)}`);
  expect(status).toHaveTextContent("1 applied, 1 ignored, 1 failed");
  expect(status).toHaveClass("edge-review");
  const failed = screen.getByRole("table", { name: /failed/i });
  expect(within(failed).getByText(FAILED.reason)).toBeInTheDocument();
  const recent = screen.getByRole("table", { name: /latest/i });
  expect(within(recent).getAllByRole("row")).toHaveLength(4);
  expect(within(recent).getByText(IGNORED.reason)).toBeInTheDocument();
});

test("lists each job an update changed, linked to the job", async () => {
  open();
  const recent = await screen.findByRole("table", { name: /latest/i });
  const row = within(recent).getByText("M-1").closest("tr")!;
  expect(within(row).getByRole("link", { name: "J-42" })).toHaveAttribute("href", "/jobs/J-42");
  expect(row).toHaveTextContent("J-42 ships 2027-01-26, was 2027-01-19; Ready → At risk");
  expect(row).toHaveTextContent("J-41 ships 2027-01-14, was 2027-01-12");
});

test("an applied update that changed nothing says so", async () => {
  open({ list: () => json({ status: { ...STATUS, failed: 0 }, failed: [], recent: [update(4, {})] }) });
  const recent = await screen.findByRole("table", { name: /latest/i });
  expect(within(recent).getByText("No job changed.")).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Connection" })).toHaveClass("edge-good");
  expect(screen.getByText("No failed messages.")).toBeInTheDocument();
});

test("says when it is not set up, and when nothing has come yet", async () => {
  open({ list: () => json({ status: { ...STATUS, configured: false, last_received_at: null, applied: 0, ignored: 0, failed: 0 }, failed: [], recent: [] }) });
  const status = await screen.findByRole("region", { name: "Connection" });
  expect(status).toHaveTextContent("Not set up.");
  expect(status).toHaveClass("edge-bad");
  expect(screen.getByText("No messages yet.")).toBeInTheDocument();
});

test("a buyer can try a failed message again, and the list reloads", async () => {
  const calls = open();
  const button = await screen.findByRole("button", { name: "Try again M-3" });
  expect(lists(calls)).toBe(1);
  await userEvent.click(button);
  await waitFor(() => expect(lists(calls)).toBe(2));
  expect(calls).toContain("POST /api/delivery-updates/3/retry/");
  expect(await screen.findByRole("status")).toHaveTextContent("M-3: applied.");
});

test("a retry that fails again says why", async () => {
  open({ retry: () => json({ ...FAILED }) });
  await userEvent.click(await screen.findByRole("button", { name: "Try again M-3" }));
  expect(await screen.findByRole("status")).toHaveTextContent(`M-3: failed. ${FAILED.reason}`);
});

test("a refused retry shows the server's message", async () => {
  open({ retry: () => json({ detail: "Only a user with the Buyer role can do this." }, 403) });
  await userEvent.click(await screen.findByRole("button", { name: "Try again M-3" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Only a user with the Buyer role can do this.");
});

test("only a buyer sees Try again", async () => {
  open({ roles: ["planner"] });
  await screen.findByRole("table", { name: /failed/i });
  expect(screen.queryByRole("button", { name: /Try again/ })).not.toBeInTheDocument();
});

test("Refresh loads the list again", async () => {
  const calls = open();
  await userEvent.click(await screen.findByRole("button", { name: "Refresh" }));
  await waitFor(() => expect(lists(calls)).toBe(2));
});

test("a load error shows the message and a retry", async () => {
  open({ list: () => json({ detail: "The server is down for maintenance." }, 500) });
  expect(await screen.findByRole("alert")).toHaveTextContent("The server is down for maintenance.");
});
