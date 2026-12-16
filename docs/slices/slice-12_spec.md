# Slice 12: arrived is not available

Status: Done

## Goal

A supplier or carrier is responsible for getting parts to the shop, so an `arrived` delivery update says the parts are at the dock, not that they are ready for production. Until receiving verifies them, parts that have arrived count the way an unverified receipt does: the job needs review. All data is synthetic.

## In scope

- How coverage counts a purchase-order line with an applied `arrived` update.
- The reason shown on the job, and what the delivery update records as changed.

## Out of scope

- Any change to how `arrived` messages are received, checked, stored or ignored (Slice 11 rules 1 to 6 and 8 to 11 stand).
- Importing the requested date beside the promised date, and marking lines with no confirmed date: a later slice (D-126).

## Rule

1. **Arrived needs review.** A job that takes parts from a purchase-order line with an applied `arrived` update needs review, with the reason "Needs {quantity} from {PO} line {n}, which arrived on {date} and is waiting for receiving." It has no start or ship date, as for an unverified receipt (Slice 2). It gets no overdue warning for that line, and the line has no tipping point on the delivery timeline. This replaces Slice 11 rule 7's last sentence (D-124, superseding D-114).

## Worked example

Example V of the Slice 10 spec, as of Monday 2027-01-04: part P-400 has no stock; PO-41 line 1 brings 2 on Mon 2027-01-11 and PO-42 line 1 brings 2 on Mon 2027-01-18; J-41 (priority 1, promised 2027-01-14) and J-42 (priority 2, promised 2027-01-20) each need 2 and take 1 working day.

### Example C, revised

`arrived` for PO-41 line 1, date Sat 2027-01-02. J-41 needs review: "Needs 2 from PO-41 line 1, which arrived on 2027-01-02 and is waiting for receiving." It has no start or ship date. Changed: J-41, ship date 2027-01-12 to none. (Example V has no compliance data, so its verdicts stay blocked; Case 4 shows a verdict change on the seed data.) J-42 is unchanged: it starts 01-18 and ships 01-19. A `new_date` for the same line sent later is still ignored (Slice 11 rule 4).

## Cases

1. Example C, revised: J-41 needs review with the reason above and no dates; J-42 is unchanged; the update records J-41's change; a later message is ignored.
2. An arrived line whose ERP promise date has passed gives the arrived reason and no overdue warning.
3. An arrived line has no tipping point (Slice 11 case 13 stands).
4. On the seed data, `arrived` for PO-303 line 1 moves J-218 from ready to needs review, with the arrived reason among its reasons.

## Definition of done

The cases pass as tests, with the full test suite, ruff, the schema check, the front-end tests and the browser walk-through.
