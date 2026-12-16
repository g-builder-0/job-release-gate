// Times on screen are local and name their zone (D-128). Tests run in America/Chicago
// (vite.config.ts), six hours behind UTC in January. All data is synthetic.
import { moment } from "./format";

test("a time is shown in local time with its zone", () => {
  expect(moment("2027-01-04T12:00:00Z")).toBe("2027-01-04 06:00 CST");
});

test("summer time gets its own zone name", () => {
  expect(moment("2027-07-01T12:00:00Z")).toBe("2027-07-01 07:00 CDT");
});

test("no time shows nothing", () => {
  expect(moment(null)).toBe("");
});
