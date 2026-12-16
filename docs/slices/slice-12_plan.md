# Slice 12 plan: arrived is not available

Spec: `slice-12_spec.md`. Decisions relied on: D-024, D-029, D-109, D-112, D-124 (supersedes D-114).

## Steps

1. Rewrite the Slice 11 tests for `arrived` to the revised Example C and add the seed-data case; see them fail on the current code.
2. In `shop/coverage.py`, an arrived purchase-order line adds the "waiting for receiving" reason, so the line and the job need review. Remove the "counts from today" date.
3. Mark the changed rule in the Slice 11 spec, and update the README, `docs/limitations.md` and the decision log.
4. Run the full checks and break the change on purpose to confirm a test catches it.

## Files

- `shop/coverage.py`
- `tests/test_delivery_updates.py`
- `docs/slices/slice-11_spec.md`, `slice-12_spec.md`, `slice-12_plan.md`
- `README.md`, `docs/limitations.md`, `docs/decisions.md`

## Tests (spec case → test)

1. `test_arrived_needs_review_until_receiving_and_is_final`
2. `test_an_arrived_line_has_no_overdue_warning`
3. `test_an_arrived_delivery_has_no_tipping_point` (unchanged)
4. `test_seed_data_po_303_arrived_puts_j218_in_review`
