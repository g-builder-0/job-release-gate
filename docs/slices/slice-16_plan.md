# Slice 16 plan: lead-time estimate

Spec: [slice-16_spec.md](slice-16_spec.md). Decisions: D-146, D-147.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. `shop/coverage.py`: `Shortage.estimated_arrival`, worked out in `shortages()` only. Nothing in `evaluate()` reads it.
3. `shop/api.py`: `estimated_arrival` on `ShortageSerializer`; regenerate `openapi.yaml` and the front-end types.
4. `frontend/src/screens/Shortages.tsx`: the lead-time column shows the estimate, marked "Estimate, not a promise", with its working.
5. Docs: README, decision log, screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1, 2 | `tests/test_coverage.py::test_example_b_*`, `::test_example_c_*` |
| 3 | `tests/test_coverage_api.py::test_shortages_endpoint` |
| 4 | `frontend/src/screens/screens.test.tsx` "Shortages screen shows each estimate, marked" |
| 5 | `tests/test_seed_data.py::test_example_a_cr_14_estimate` |
