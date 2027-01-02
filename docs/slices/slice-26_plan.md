# Slice 26 plan: a simulated ERP that runs the shop day by day

Spec: [slice-26_spec.md](slice-26_spec.md). Decisions: D-215 to D-220, D-226 and D-227.

## Steps

1. `simulated_erp/erp.py`: the ERP's records and everything that can happen to them, one method for each. It uses none of the tool's code.
2. `simulated_erp/shop_days.py`: one day at a time, the only place where the ERP and the tool meet.
3. `shop/schedule.py` and `shop/coverage.py`: say which hours are planned for released jobs on a given day. No API or screen changes.
4. `shop/management/commands/simulate_erp.py`: the command.
5. Tests, README, limitations and assumptions.

## Departures from the working method

A first version was written before its tests, to learn whether the daily cycle worked at all. It found the flaw that Slice 28 fixed. The tests were written afterwards from the spec's arithmetic, and the code was then broken on purpose, one change at a time, to confirm that a test fails each time.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 4 | `tests/test_simulated_shop.py` |
| 5 and 6 | `tests/test_simulated_month.py` |
| 7 to 10 | `tests/test_simulated_erp.py` |
