# Slice 20: quantity columns that say what they count

Status: Done

## Goal

Two import files had a column named only `quantity`, which could be read as stock on hand or on its way. Each now says what it counts. No value, calculation or verdict changes. All data is synthetic.

## In scope

| File | Old name | New name | What it counts |
|------|----------|----------|----------------|
| `bom_lines` | `quantity` | `quantity_required` | How many of the part the whole job calls for. It does not go down as parts are issued |
| `receipts` | `quantity` | `quantity_received` | How many arrived on that receipt |

- The same names in the database, the import contract and the seed files.
- The API's bill of materials lines call the first one `quantity_required`, and the job screen labels it "Required".

## Out of scope

- `quantity` on a source of supply in the API. It is how much of that supply was claimed, and it sits beside the kind of supply.
- Accepting the old names. No real ERP sends these files yet, so there is nothing to keep working (D-156).

## Cases

1. A row with the old column name is rejected, and the reason names the new column.
2. The import contract lists the new names with what each one counts, and neither file has a `quantity` column.
3. The API gives a line's `quantity_required` and no `quantity`.
4. The job screen labels the column "Required".
5. Stored quantities keep their values, and every verdict, coverage result and shortage on the seed data is unchanged.

## Definition of done

Cases 1 to 4 pass as tests. Case 5 is checked by comparing the results before and after on a database made before the change. The full test suites, linters, type check, schema and import contract checks, and the browser walk-throughs pass.
