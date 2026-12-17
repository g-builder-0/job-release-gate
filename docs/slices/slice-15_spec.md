# Slice 15: the import-file contract

Status: Done

## Goal

The ERP import files are a contract with the ERP, but their rules live only in the code. This slice publishes them as a generated contract, as `openapi.yaml` does for the API, so whoever builds the ERP export can see every file's columns, which are required and what values are allowed, and a test fails when the contract and the import drift apart. All data is synthetic.

## In scope

- `import_contract.json`: one JSON Schema per import file (D-144).
- `docs/import_format.md`: the same rules as a readable page, generated from the same source (D-144).
- A command that regenerates both, and tests that fail when either is out of date or when the import does not behave as the contract says (D-145).

## Out of scope

- Changing any import rule. The contract describes the import as it is.
- Checking a file against the contract before importing it. The import already checks every row.

## Rules

1. Each import file (`families`, `components`, `jobs`, `revisions`, `bom_lines`, `routing_steps`, `stock`, `po_lines`, `receipts`, `alternates`) has one entry, in load order, listing every column the import reads.
2. Each column says whether it is required, its type (text, whole number, decimal, date, yes/no), its allowed values where there is a fixed list, the record it refers to where it is a reference, and any rule the import checks beyond that.
3. Each file names the columns that identify a row, which the import uses to update a record instead of creating one.
4. An empty CSV cell, or a JSON null, counts as a missing value.

## Worked examples

Taken from the import as it is today (`shop/models.py`, `shop/importers.py`).

**A. Jobs.** `status` is required and is one of `open`, `released`, `complete`, `cancelled`. `family` is required and is the `code` of a row in `families`. `job_number` identifies the row.

**B. Purchase-order lines.** `requested_date` is a required date; `promised_date` is an optional date. `po_number` and `line_number` together identify the row.

**C. Components.** `sccr_a` is an optional whole number, with the extra rule that it is empty when `sccr_basis` is `unknown` and given otherwise.

## Cases

1. The committed `import_contract.json` and `docs/import_format.md` match what the command generates.
2. Every file in the contract lists exactly the columns the import reads, in load order.
3. Examples A, B and C appear in the contract as stated.
4. For every file, leaving out a column the contract marks as required gets the row rejected, and leaving out one it marks as optional does not.
5. For every column with a fixed list of values, a value outside the list gets the row rejected.
6. The seed data's column headers are all in the contract.

## Definition of done

The cases pass as tests, with the full test suite, ruff and the schema check.
