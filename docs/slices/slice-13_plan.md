# Slice 13 plan: requested and promised dates

Spec: [slice-13_spec.md](slice-13_spec.md). Decisions: D-126, D-127, D-129 to D-135.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. Model and migration: rename `PurchaseOrderLine.promise_date` to `promised_date`, now nullable; add a required `requested_date`, filled from the old date for existing rows (D-127, D-134).
3. Import: the `po_lines` columns become `requested_date` and `promised_date`; a blank promised date is allowed.
4. Coverage: the date in use is the latest delivery update, else the promised date. A line with neither is unconfirmed: it is claimed after the confirmed lines (D-131), its source has no date, and it gives the D-129 reason. Each purchase-order source carries its line's requested date (D-132).
5. What-if: the late-delivery risks skip unconfirmed lines (D-133).
6. API and generated files: `requested_date` on each source; regenerate `openapi.yaml` and the front end's types.
7. Next step (Slice 9 table): a new row 9b asks the buyer to get a date confirmed (D-135). Added while building, because the job screen otherwise showed no next step for J-121.
8. Screens: one helper writes a purchase-order line's date, or "not confirmed, requested {date}", for the job detail, Shortages and Receiving screens. The timeline already leaves out lines with no date.
9. Seed data: a requested date on every purchase-order line (equal to today's date there), and J-121 with part PS-21 and PO-121 line 1 (D-130). J-121 has no motor controller, because MC-10 is fully claimed and one more left J-209 short.
10. Docs: README, limitations, screenshots, decision log.

## Files

- `shop/models.py`, `shop/migrations/0005_*.py`, `shop/importers.py`, `shop/coverage.py`, `shop/whatif.py`, `shop/api.py`, `shop/delivery_updates.py` (comment only)
- `openapi.yaml`, `frontend/src/api/schema.d.ts` (generated)
- `frontend/src/format.ts`, `frontend/src/screens/supply.ts`, `Job.tsx`, `Shortages.tsx`, `Receiving.tsx`, `nextStep.ts`; `docs/slices/slice-9_spec.md` (row 9b)
- `seed_data/synthetic_shop/*.csv` (components, jobs, revisions, bom_lines, routing_steps, po_lines); `seed_data/synthetic_bad_rows` if it has purchase-order lines
- Tests: `tests/test_requested_dates.py` (new), `tests/test_seed_data.py`, test helpers that build purchase-order lines, front-end tests beside the screens, `frontend/e2e/`

## Tests (spec cases)

| Case | Test |
|------|------|
| 1, 2, 6 | `test_seed_data.py`: J-121 in `SITUATIONS`; `test_requested_dates.py::test_example_a_*`, `test_example_b_*` |
| 3 | `test_requested_dates.py::test_example_c_confirmed_supply_is_claimed_first` |
| 4 | `test_requested_dates.py::test_example_d_*` |
| 5 | `test_requested_dates.py::test_coverage_api_gives_requested_date` |
| 7 | `test_requested_dates.py::test_risks_leave_out_unconfirmed_lines` |
| 8 | `test_requested_dates.py::test_migration_copies_the_old_date` |
| 9 | `format.test.ts`, `unconfirmed.test.tsx`, `nextStep.test.ts` (row 9b); the running app checked by eye |
