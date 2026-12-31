# Slice 24 plan: import complete sets of ERP files, or nothing

Spec: [slice-24_spec.md](slice-24_spec.md). Decisions: D-175, D-176, D-178 to D-186, D-190 to D-194.

## Steps

1. Write the failing tests below.
2. `shop/models.py` and a migration: `in_last_import` on the five records that history can point to (family, component, job, bill of materials line, purchase-order line). Their usual manager, `objects`, leaves out records not in the last import, so no screen can use one by accident; `all_records` reads them. A new `ErpImport` record holds the time of each successful import.
3. `shop/importers.py`: `import_folder` replaces `import_file`. It checks the files and headings first, then loads every file in one transaction.
4. `seed_shop` prints the report or every problem; `import_erp` is removed.
5. One database snapshot for each answer: a small middleware for reads, and a transaction around the evaluations that writes depend on.
6. `GET /api/last-import/` and the time in the top bar, and in the footer of the full-screen board.
7. Seed data: the 19 rows Graham approved on 2026-12-31. No other row changes.
8. Import contract, README, limitations, Slice 1 spec, screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 10, 12 | `tests/test_import.py` |
| 2 | `tests/test_seed_command.py` |
| 5, 6, 13, 14 | `tests/test_dropped_records.py` |
| 11 | `tests/test_last_import.py`, `frontend/src/lastImport.test.tsx`, `frontend/e2e/tasks.spec.ts` |
| 15 | `tests/test_import_contract.py`, `tests/test_seed_data.py` |
