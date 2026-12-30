# Slice 17 plan: parts already issued to a job

Spec: [slice-17_spec.md](slice-17_spec.md). Decisions: D-148 to D-151.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. `shop/models.py`: `BomLine.quantity_issued`, default 0, with a migration. Stored lines get 0, so nothing changes until the ERP sends the column.
3. `shop/importers.py`: the optional column. `shop/import_contract.py`: publish a decimal column's minimum. Regenerate the contract.
4. `shop/coverage.py`: a released job's claim starts from the quantity still to be issued.
5. Docs: README, limitations, assumptions register, decision log.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 4, 6 | `tests/test_issued_parts.py::test_example_*`, `::test_issued_to_an_open_job_changes_nothing` |
| 5 | `tests/test_issued_parts.py::test_import_*` |
| 7 | `tests/test_issued_parts.py::test_contract_lists_the_column` |
