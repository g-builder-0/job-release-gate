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

## Seed data (added 2026-12-11)

Graham approved a list of 19 situations, asked for an extra switchboard family with no envelope values, and supplied the standard values from the standards themselves (D-079, D-080). `docs/seed_data_spec.md` does not exist; this section records what was agreed. The evaluation date is 2027-01-04.

Steps: write `tests/test_seed_data.py` and see it fail; write the files in `seed_data/`; load them with `seed_shop`; look at the board in the running app; update the README and decisions.

Job numbers are 100 plus the situation number. Jobs J-201 to J-225 are ordinary and ready.

| Job | Situation | Verdict |
|-----|-----------|---------|
| J-101 | Panel, everything rated and in stock | Ready |
| J-102 | Switchboard, the same | Ready |
| J-103 | Panel whose only unrated parts are on the control circuit | Ready |
| J-104 | One part rated below the requirement | Blocked, R-03 |
| J-105 | Job at revision C, drawing at B | Blocked, R-07 |
| J-106 | A part that is neither Listed nor Recognized | Blocked, R-04 |
| J-107 | Required voltage above the family's envelope | Blocked, R-05 |
| J-108 | Short breaker whose listed alternate interrupts less | Blocked; approving the alternate is refused by R-09 |
| J-109 | One part with an unknown rating | Needs review, R-02 |
| J-110 | Unmarked overload relay; its default is below the requirement | Blocked, R-03 |
| J-111 | Current-limiting fuse | Needs review, R-08 |
| J-112 | Receipt waiting on verification | Needs review, R-06 |
| J-113 | Purchase order arrives too late for the promised date | At risk |
| J-114 | Short part with no purchase order | Blocked, short |
| J-115 | Overdue purchase order | Needs review |
| J-116 | Short breaker with a good alternate | Blocked; ready with deviations once approved in the app |
| none | 17: bill of materials line for a part that does not exist | Row rejected by the import |
| J-118 | 18: no routing | Blocked, R-07 |
| none | 19: receipt for a purchase-order line that does not exist | Row rejected by the import |
| J-120 | Switchboard family with no envelope values | Needs review, R-05 |
| J-121 | 21: purchase order with no date confirmed by the supplier (added by Slice 13, D-130) | Needs review |
| J-122 | 22: released job (added by Slice 14, D-141) | No verdict |
| J-123 | 23: complete job that would take MC-10 if counted (Slice 14) | No verdict |
| J-124 | 24: cancelled job that would take MC-10 if counted (Slice 14) | No verdict |
| J-125 | 25: released job still missing 3 of 4 CR-14 (added after Slice 19, D-157) | No verdict; first on the shortage list |
| J-201 | Ordinary, with a defaulted terminal block that meets the requirement | Ready, flagged by R-02 |

Differences from the list Graham approved, each because of how the app already works (D-081):

- 6: only "neither Listed nor Recognized" is shown. The app does not record a Recognized part's conditions of use.
- 8 and 16: the seed files hold ERP records, and a substitution is made by people in the app. Both jobs start blocked by a shortage.
- 10: a default below the requirement blocks; it does not send the job to review.
- 14 and 15: listed as at risk. A short part blocks (D-056), and an overdue purchase order needs review.
- 17 and 19: the import rejects these rows, so they never reach the data-problems screen. They are in their own folder.
- 18: there is no list of valid work centers to check against, so a job with no routing takes its place.
