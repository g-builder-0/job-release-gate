# Slice 17: parts already issued to a job

Status: Done

## Goal

When the stockroom issues parts to a released job, those parts leave the ERP's on-hand stock. The tool did not know this, so it set aside stock for the released job a second time, and an open job could be blocked while the parts it needed were on the shelf. The ERP now reports how many of each part a job has already been issued, and a released job claims only the rest. All data is synthetic.

## In scope

- An optional `quantity_issued` column in the bill of materials import file.
- Released jobs claim the quantity still to be issued instead of the whole bill of materials quantity.

## Out of scope

- Open jobs: a quantity issued to a job that is still open is stored but does not change its coverage or verdict (D-151).
- Listing shortages on released jobs (D-138).
- Recording an issue in this tool. The ERP records it and the tool reads it.

## Rules

1. `quantity_issued` is the total already issued to the job for that bill of materials line, less anything returned to stock. It is zero or more. Blank or missing means zero (D-151).
2. A released job claims the line's quantity minus the quantity issued, and never less than zero (D-150).
3. The stock file's on-hand quantity no longer includes parts that have been issued (D-148, D-150).

## Worked examples

**A. Everything is issued.** Five released jobs each need 4 of a part, and each has been issued 4. On-hand stock is 12. An open job needs 4. The released jobs claim 5 × (4 − 4) = 0, so the open job is covered from stock.

**B. Nothing is recorded as issued.** The same jobs with the column blank. The released jobs claim 5 × 4 = 20: all 12 on hand and 8 more. The open job is short 4. If 4 more are on a purchase order, the released jobs claim those too, and the open job is still short 4.

**C. Part of the quantity is issued.** A released job needs 4 and has been issued 3. On-hand stock is 2. It claims 4 − 3 = 1, which leaves 1. An open job that needs 2 is short 1.

**D. More is issued than the job needs.** A released job needs 4 and has been issued 6, to replace 2 damaged parts. On-hand stock is 2. It claims 0, and an open job that needs 2 is covered.

## Cases

1. Example A.
2. Example B, with and without the purchase order.
3. Example C.
4. Example D.
5. The import stores the column; a blank or missing value is zero, including when a later file leaves out a quantity stored earlier; a negative value rejects the row.
6. A quantity issued to an open job does not change its coverage.
7. The import contract lists the column as optional, zero or more, with zero as its default.

## Definition of done

The cases pass as tests, with the full test suite, ruff, the schema check and the import contract check.
