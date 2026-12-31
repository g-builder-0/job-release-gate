// Slice 24 case 11: the last import time on every screen. All data is synthetic.
import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { App } from "./App";
import { moment } from "./format";
import { json, serve, type Handler } from "./test/server";

const FIRST = "2027-01-04T12:00:00Z";
const SECOND = "2027-01-04T13:30:00Z";

function open(lastImport: Handler) {
  serve({ "GET /api/last-import/": lastImport, "GET /api/rules/": () => json({ rules: [] }) });
  render(<MemoryRouter initialEntries={["/rules"]}><App /></MemoryRouter>);
}

afterEach(() => vi.useRealTimers());

test("the top bar and the footer both say when the last import was", async () => {
  open(() => json({ imported_at: FIRST }));
  const shown = await screen.findAllByText(`ERP data imported ${moment(FIRST)}`);
  expect(shown).toHaveLength(2);
  expect(screen.getByRole("contentinfo")).toContainElement(shown[1] ?? null);
});

test("a new import shows within a minute, without reloading the page", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let at = FIRST;
  open(() => json({ imported_at: at }));
  await screen.findAllByText(`ERP data imported ${moment(FIRST)}`);
  at = SECOND;
  await act(() => vi.advanceTimersByTimeAsync(61_000));
  expect(screen.getAllByText(`ERP data imported ${moment(SECOND)}`)).toHaveLength(2);
});

test("it says when nothing has been imported", async () => {
  open(() => json({ imported_at: null }));
  expect(await screen.findAllByText("No ERP data imported yet")).toHaveLength(2);
});

test("a failed request does not leave an old time on screen", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let fail = false;
  open(() => (fail ? json({ detail: "down" }, 500) : json({ imported_at: FIRST })));
  await screen.findAllByText(`ERP data imported ${moment(FIRST)}`);
  fail = true;
  await act(() => vi.advanceTimersByTimeAsync(61_000));
  expect(screen.getAllByText("ERP import time not known")).toHaveLength(2);
  expect(screen.queryByText(/^ERP data imported/)).toBeNull();
});
