# Slice 13: requested and promised dates

Status: Done *Changed by Slice 27: a delivery's parts can be used from the next working day, so dates here that wait for a delivery are now a working day later. See `slice-27_spec.md`.*

## Goal

A buyer asks a supplier for a date, and the supplier confirms one, usually with an order acknowledgment. Today each purchase-order line carries one date, so the tool cannot tell a confirmed date from a placeholder. This slice imports both dates and marks lines that have no date confirmed by the supplier, so a job does not look ready on a date nobody has promised (D-126). All data is synthetic.

## In scope

- The ERP import's purchase-order lines carry `requested_date` (always) and `promised_date` (blank until the supplier confirms). `promise_date` becomes `promised_date` in the import file, the database and the code (D-127).
- How coverage counts a line with no promised date.
- Showing on screen which lines are not confirmed.
- Seed data: a requested date on every purchase-order line, and one situation with an unconfirmed line.

## Out of scope

- Recording a supplier's acknowledgment in the tool. The ERP owns purchase orders (D-024); confirmations arrive through the import or a delivery update.
- Per-sender keys for delivery updates.

## Rules

1. **Import.** `requested_date` is required. `promised_date` may be blank; a blank means the supplier has not confirmed a date. A row with a malformed date is rejected, as today.
2. **A confirmed date.** A line is confirmed when it has a promised date or an applied delivery update (Slice 11). The date in use is the supplier's latest update if there is one, otherwise the promised date (D-109, D-125).
3. **An unconfirmed line.** A job that takes parts from an unconfirmed line needs review, with the reason "Needs {quantity} from {PO} line {n}, which has no date confirmed by the supplier (requested {date})." It has no start or ship date until the supplier confirms (D-129).
4. **Which supply is claimed first.** Confirmed lines are claimed before unconfirmed ones; confirmed lines by date in use, unconfirmed ones by requested date (D-131).
5. **On screen.** Wherever a purchase-order line's date is shown (job detail, Shortages, Receiving), an unconfirmed line says "not confirmed, requested {date}". The delivery timeline and its late-delivery sentences leave unconfirmed lines out: they have no date to be late against (D-133).
6. **Existing data.** Lines already in the database keep their date as the promised date, and it is copied into the requested date (D-134).

## Worked examples

As of 2027-01-04. Shop days are 8 hours, Monday to Friday.

**Example A: the seed data's J-121 (D-130).** J-121 needs 1 PS-21 on its control circuit. There is no PS-21 in stock. PO-121 line 1 has 1 PS-21 open, requested for 2027-01-20, with no promised date.
J-121 needs review with the reason "Needs 1 from PO-121 line 1, which has no date confirmed by the supplier (requested 2027-01-20)." It has no start or ship date. On the job screen the line's source reads "1 from PO-121 line 1 (not confirmed, requested 2027-01-20)".

**Example B: the supplier confirms.** A delivery update for PO-121 line 1 gives 2027-01-20 (a Wednesday). The line is confirmed, so J-121 is no longer in review. Its routing is 4 + 12 + 4 = 20 hours, which is 3 shop days (20 / 8 = 2.5, rounded up). It starts on 2027-01-20 and ships three working days later, on Monday 2027-01-25 (21st, 22nd, 25th), before its promised 2027-02-10. Its verdict is ready.

**Example C: confirmed supply is claimed first.** A part has no stock and two open lines of 1 each: PO-A promised for 2027-01-12, and PO-B unconfirmed, requested for 2027-01-08. The first job to claim the part takes PO-A and is covered on 2027-01-12. The second takes PO-B and needs review.

**Example D: the import.** A row with `requested_date` 2027-01-20 and a blank `promised_date` is accepted and the line is unconfirmed. A row with no `requested_date` is rejected. A row with `promised_date` "2027-13-01" is rejected.

## Open questions (flagged; Graham decides)

1. What an unconfirmed line does to a job. Answered: needs review (D-129).
2. The seed data situation for an unconfirmed line. Answered: a new job, J-121 (D-130).

## Cases

1. Example A: J-121's status, reason, and no start or ship date.
2. Example B: after a delivery update, J-121 starts 2027-01-20, ships 2027-01-25 and is ready.
3. Example C: the confirmed line is claimed first.
4. Example D: a blank promised date is accepted; a missing requested date and a malformed promised date are rejected.
5. The coverage API gives an unconfirmed source a null date and its requested date; a confirmed one gives both dates.
6. Every seed situation keeps its verdict, and J-121 joins them as needs review.
7. The late-delivery risks leave out unconfirmed lines.
8. Existing lines keep their date as promised and gain the same requested date (the migration).
9. Job detail, Shortages and Receiving show "not confirmed, requested 2027-01-20" for PO-121 line 1 (front-end tests and the browser walk-through).

## Definition of done

The cases pass as tests, with the full test suite, ruff, the schema check, the front-end tests and the browser walk-through.
