// Slice 5 case 7: status as words and a symbol as well as color (D-069). All data is synthetic.
import { render, screen } from "@testing-library/react";
import { SYMBOLS, TONES, words } from "../status";
import { StatusBadge } from "./StatusBadge";

test.each(Object.keys(TONES))("%s shows its words and symbol", (value) => {
  render(<StatusBadge value={value} />);
  const badge = screen.getByText(words(value));
  expect(badge).toHaveClass(`tone-${TONES[value as keyof typeof TONES]}`);
  expect(badge.textContent).toBe(`${SYMBOLS[TONES[value as keyof typeof TONES]]}${words(value)}`);
});

test("the verdicts read as the spec gives them", () => {
  const cases = [
    ["blocked", "✕", "Blocked"],
    ["needs_review", "?", "Needs review"],
    ["at_risk", "!", "At risk"],
    ["ready_with_deviations", "≈", "Ready with deviations"],
    ["ready", "✓", "Ready"],
  ];
  for (const [value, symbol, text] of cases) {
    const { container, unmount } = render(<StatusBadge value={value!} />);
    expect(container.textContent).toBe(`${symbol}${text}`);
    unmount();
  }
});

test("a value the API does not list still shows its words, in a neutral tone", () => {
  render(<StatusBadge value="something_new" />);
  expect(screen.getByText("Something new")).toHaveClass("tone-neutral");
});
