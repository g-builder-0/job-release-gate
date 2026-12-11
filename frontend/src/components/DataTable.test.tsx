// Slice 5 case 9: tables can be used from the keyboard. All data is synthetic.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DataTable } from "./DataTable";

const rows = ["J-1", "J-2", "J-3"];

function table(onOpen = vi.fn()) {
  render(
    <DataTable
      caption="Jobs"
      rows={rows}
      rowKey={(r) => r}
      onOpen={onOpen}
      empty="No jobs."
      columns={[{ header: "Job", cell: (r) => r }]}
    />,
  );
  return onOpen;
}

const row = (name: string) => screen.getByText(name).closest("tr") as HTMLElement;

test("Tab reaches the first row, arrows, Home and End move, Enter opens", async () => {
  const user = userEvent.setup();
  const onOpen = table();

  await user.tab();
  expect(row("J-1")).toHaveFocus();
  await user.keyboard("{ArrowDown}");
  expect(row("J-2")).toHaveFocus();
  await user.keyboard("{End}");
  expect(row("J-3")).toHaveFocus();
  await user.keyboard("{ArrowDown}");
  expect(row("J-3")).toHaveFocus();
  await user.keyboard("{Home}");
  expect(row("J-1")).toHaveFocus();
  await user.keyboard("{ArrowUp}");
  expect(row("J-1")).toHaveFocus();
  await user.keyboard("{ArrowDown}{Enter}");
  expect(onOpen).toHaveBeenCalledWith("J-2");
});

test("only one row is in the Tab order", async () => {
  table();
  expect(row("J-1")).toHaveAttribute("tabindex", "0");
  expect(row("J-2")).toHaveAttribute("tabindex", "-1");
});

test("a click opens the row", async () => {
  const onOpen = table();
  await userEvent.setup().click(screen.getByText("J-3"));
  expect(onOpen).toHaveBeenCalledWith("J-3");
});

test("no rows shows the empty message instead of a table", () => {
  render(
    <DataTable caption="Jobs" rows={[]} rowKey={(r: string) => r} empty="No jobs." columns={[]} />,
  );
  expect(screen.getByText("No jobs.")).toBeInTheDocument();
  expect(screen.queryByRole("table")).toBeNull();
});
