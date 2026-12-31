# Slice 20 plan: quantity columns that say what they count

Spec: [slice-20_spec.md](slice-20_spec.md). Decision: D-156.

## Steps

1. Save the seed data's results and a database in the old format, for case 5.
2. Write the failing tests below and see each fail for the right reason.
3. `shop/models.py`: rename both fields, with a migration that renames the columns and keeps their values.
4. `shop/importers.py`, `shop/coverage.py`, `shop/api.py`, the seed files and the test data: use the new names. Regenerate the import contract, `openapi.yaml` and the front-end types.
5. `frontend/src/screens/Job.tsx`: the column label.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1, 2, 3 | `tests/test_quantity_names.py` |
| 4 | `frontend/src/screens/roles.test.tsx` |
| 5 | Compared by hand: a database made before the change is migrated and every result compared |
