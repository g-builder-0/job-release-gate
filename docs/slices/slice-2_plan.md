# Slice 2 plan: supply coverage and dates

Spec: `docs/slices/slice-2_spec.md`. Decisions relied on: D-007, D-014, D-015, D-024 to D-035.

## Steps

1. Add the shop's hours per working day as a setting, `SHOP_HOURS_PER_DAY = 8` (D-027).
2. Write the tests from the spec's worked examples first, and watch them fail because the engine does not exist.
3. Build `shop/coverage.py`, a pure engine over the stored records:
   - `evaluate(as_of)` returns every job's coverage in allocation order.
   - `job_coverage(job_number, as_of)` returns one job's coverage.
   - `shortages(as_of)` returns the ranked shortage list.
   - Helpers for working days and production days.
4. Build read-only API views in `shop/api.py`, with serializers that describe the output for the schema, and route them in `config/urls.py`.
5. Regenerate `openapi.yaml`.
6. Mutation-check the engine: break each rule on purpose, one at a time, and confirm a test fails.
7. Run the app against a scratch database with Example C's data and look at the API output.
8. Update the README: features, endpoints, and known limitations.

## Files

- `config/settings.py`: `SHOP_HOURS_PER_DAY`.
- `config/urls.py`: three routes.
- `shop/coverage.py` (new): the engine.
- `shop/api.py` (new): the views and serializers.
- `openapi.yaml`: regenerated.
- `tests/coverage_data.py` (new): builders for the examples' records.
- `tests/test_coverage.py` (new): cases 1 to 12.
- `tests/test_coverage_api.py` (new): cases 13 and 14. Case 15 is the existing schema test.
- `README.md`, `docs/decisions.md`, and this plan and the spec.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 | `test_example_a_in_stock_ships_on_promised_day` |
| 2 | `test_example_b_purchase_orders_earliest_first_at_risk` |
| 3 | `test_example_c_higher_priority_claims_first` |
| 4 | `test_example_d_equal_priority_earlier_ship_date_first` |
| 5 | `test_equal_priority_and_date_falls_back_to_job_number` |
| 6 | `test_example_e_pending_failed_and_short` |
| 7 | `test_example_e_shortage_list`, `test_shortage_list_ranks_most_urgent_priority_first` |
| 8 | `test_example_f_overdue_purchase_order_needs_review` |
| 9 | `test_example_g_weekend_coverage_starts_monday` |
| 10 | `test_missing_bom_or_routing_needs_review`, `test_other_revisions_are_ignored` |
| 11 | `test_status_precedence` |
| 12 | `test_shop_hours_setting_changes_production_days`, `test_shop_hours_default_is_eight` |
| 13 | `test_job_coverage_endpoint`, `test_all_jobs_endpoint`, `test_shortages_endpoint`, `test_as_of_defaults_to_today` |
| 14 | `test_endpoints_require_sign_in`, `test_unknown_job_is_404`, `test_bad_as_of_is_400` |
| 15 | `test_committed_schema_is_up_to_date` (existing) |
| 16 | `test_jobs_share_a_purchase_order_line` |

## Departures from the plan

- The mutation check (step 6) found two changes no test caught. A purchase-order line that was never used up went unnoticed, so case 16 and its test were added. An explicit date format on `as_of` was dead code, because Django REST Framework already accepts only `YYYY-MM-DD`, so it was removed.
- Step 7 used a scratch database outside the project, loaded with `seed_shop` from CSV files for examples C and E, and queried the running server with curl. The output matched the worked examples.
