# Slice 1 spec: models, import adapter, and seed command

**Status:** Done. The seed data was added on 2026-12-11 (D-079 to D-083); see the plan's seed data section

> Changed by [Slice 24](slice-24_spec.md): files are imported only as a complete set, and one wrong row refuses it. Cases 5, 7 and 8 below now read as Slice 24 rules 1, 2 and 5, and `import_erp` is gone.

## Goal

Store the ERP-shaped records the release check reads: components, assembly families, jobs, design revisions, bill of materials lines, routing steps, stock, open purchase-order lines, receipts, and approved alternates. Load them through one import adapter that reads CSV and JSON files, is idempotent, and rejects malformed rows with a report that names the row and the reason. A seed command loads a folder of such files in dependency order. All data is synthetic.

## In scope

- Models for the ERP-shaped records listed above (D-014, D-015, D-020).
- A custom user model, before any model refers to a user (D-013, superseding D-006).
- An import adapter: one entity per file, CSV or JSON, upsert on a natural key (D-016, D-017, D-018).
- `manage.py import_erp <entity> <file>` and `manage.py seed_shop <folder>`.

## Out of scope

- The seed data itself. It was added later, from the situations and values Graham approved and supplied (D-079, D-080).
- The job list screen named in the build plan: CLAUDE.md allows no front end before Slice 5 (D-019).
- Records the tool writes itself: evaluations, substitution requests, deviations, issues (Slices 2 to 4).
- Allocations, which belong with the allocation rule in Slice 2.
- Any value that comes from a standard. Family envelope fields stay empty until Graham supplies values; no default ratings exist yet.

## Worked examples

No domain values are computed in this slice. Expected results are counts of rows created, updated, unchanged and rejected, which follow directly from the input files in the tests.

## Cases

1. Importing a CSV file of components creates one record per valid row, and the report counts them as created.
2. Importing the same file a second time changes nothing: every row is reported unchanged, and every stored value is the same.
3. A JSON file with the same records gives the same result as the CSV file.
4. Re-importing a file where one value changed updates only that record, and the report counts one updated.
5. Malformed rows are rejected and the report names each row number and the reason: a missing required field, a value that is not a whole number, a choice that is not allowed, a rating marked as known with no value (or unknown with a value), a reference to a record that does not exist, and a key repeated in the same file. Valid rows in the same file still load.
6. A file with an unsupported extension, or an unknown entity name, fails with a plain message that says what to change.
7. `import_erp` prints the report and exits with an error when any row is rejected.
8. `seed_shop` loads every entity file it finds in a folder in dependency order, and a second run reports everything unchanged.
9. `seed_shop` on a missing folder fails with a plain message.
10. The committed OpenAPI schema is still up to date.

## Definition of done

`.venv\Scripts\python.exe -m pytest` and `.venv\Scripts\python.exe -m ruff check .` pass, and `manage.py makemigrations --check` reports no missing migrations. The seed part of the build plan's definition ("the seed loads cleanly") is met by `tests/test_seed_data.py`.
