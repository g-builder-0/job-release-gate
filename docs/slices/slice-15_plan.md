# Slice 15 plan: the import-file contract

Spec: [slice-15_spec.md](slice-15_spec.md). Decisions: D-144, D-145.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. `shop/import_contract.py`: build the contract from `ENTITIES` in `shop/importers.py`, reading each column's checker for its type, whether it is required, its allowed values and the record it refers to; the models' help text and the import's extra checks supply the notes.
3. `manage.py import_contract`: write `import_contract.json` and `docs/import_format.md`.
4. Docs: README (link the contract and the command), CLAUDE.md commands table, decision log.

## Files

- `shop/import_contract.py`, `shop/management/commands/import_contract.py` (new)
- `import_contract.json`, `docs/import_format.md` (generated)
- `tests/test_import_contract.py` (new)
- `README.md`, `CLAUDE.md`, `docs/decisions.md`

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 | `test_import_contract.py::test_committed_contract_is_up_to_date` |
| 2 | `test_import_contract.py::test_every_file_lists_the_columns_the_import_reads` |
| 3 | `test_import_contract.py::test_example_*` |
| 4 | `test_import_contract.py::test_required_columns_are_required` |
| 5 | `test_import_contract.py::test_values_outside_the_list_are_rejected` |
| 6 | `test_import_contract.py::test_seed_headers_are_in_the_contract` |
