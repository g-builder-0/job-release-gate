# Slice 1 plan: models, import adapter, and seed command

Spec: `slice-1_spec.md`. Decisions relied on: D-005, D-007, D-013 to D-021.

## Steps

1. Add an `accounts` app with a custom user model and set `AUTH_USER_MODEL` (D-013).
2. Write the tests for cases 1 to 9 and see them fail.
3. Add a `shop` app with the ERP-shaped models and its first migration (D-014, D-015, D-020).
4. Add `shop/importers.py`: entity registry in dependency order, CSV and JSON readers, row validation through DRF serializers, upsert on the natural key, and an import report (D-016 to D-018).
5. Add the `import_erp` and `seed_shop` management commands.
6. Regenerate `openapi.yaml`, run the tests, ruff and `makemigrations --check`, then check the commands by hand on the test files.
7. Update the README (import commands, known limitations) and set the spec status.

## Files

- New: `accounts/` (app, model, migration), `shop/` (app, models, migration, `importers.py`, `management/commands/import_erp.py`, `management/commands/seed_shop.py`).
- New tests: `tests/test_import.py`, `tests/test_seed_command.py`, `tests/fixtures/` (small synthetic files).
- Changed: `config/settings.py`, `README.md`, `docs/decisions.md`, `openapi.yaml` if it changes.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 | `test_import.py::test_csv_import_creates_records` |
| 2 | `test_import.py::test_second_import_changes_nothing` |
| 3 | `test_import.py::test_json_import_matches_csv` |
| 4 | `test_import.py::test_changed_value_updates_one_record` |
| 5 | `test_import.py::test_bad_rows_are_rejected_with_reasons` (one parametrized case per reason) and `test_valid_rows_load_beside_bad_rows` |
| 6 | `test_import.py::test_unsupported_file_type`, `test_unknown_entity` |
| 7 | `test_seed_command.py::test_import_erp_exits_with_error_on_rejected_rows` |
| 8 | `test_seed_command.py::test_seed_loads_folder_and_is_idempotent` |
| 9 | `test_seed_command.py::test_seed_missing_folder` |
| 10 | existing `test_schema.py` |

## Departures from the plan

- Ruff now skips generated migrations (D-021): the first migrations broke the line-length rule.
- Empty JSON values count as missing, as in CSV (D-017): found when the JSON test failed.
- The deliberate-break check found two breaks no test caught (the seed command ignoring rejected rows, and a receipt matching the wrong purchase-order line). Tests were added for both: `test_seed_exits_with_error_on_rejected_rows`, `test_receipt_matches_the_right_po_line`, `test_receipt_for_missing_po_line_is_rejected`.
