# Slice 27: a working day to verify a delivery

Status: Done

## Goal

Two systems are involved. The ERP holds the purchase orders and records when a delivery is verified. The Release Gate tool reads them and works out when each job can start. The tool planned to use a part on the day its supplier promised it, but the shop normally verifies a delivery the next working day, so the tool's ship dates could be a working day too early. The tool will now allow that day. All data is synthetic.

## Rules

1. Parts from a purchase-order line can be used from the next working day, Monday to Friday, after the date the supplier gave (D-221, D-222). It makes no difference whether that date came from the ERP, from a delivery update or from a what-if.
2. Parts in stock can be used today, because the ERP counts only verified parts as stock (D-152). So when a delivery is verified on the day it arrives, its parts are in stock at the next import and work can start that day.
3. The supplier's date itself does not change. Screens still show it as the promised date, and "days late" is still counted from it.
4. Nothing else changes. A delivery that is overdue, that has arrived but is not verified, or that has no confirmed date still puts its job in review.

## Worked examples

Today is Monday 2027-01-04 unless an example says otherwise. A job ships on the next weekday after its last day of work.

### Example 1: the day of the week

A job needs 1 working day of work and waits for one part.

| Supplier's date | Work starts | Ships |
|-----------------|-------------|-------|
| Wed 2027-01-06 | Thu 01-07 | Fri 01-08 |
| Fri 01-08 | Mon 01-11 | Tue 01-12 |
| Sat 01-09 or Sun 01-10 | Mon 01-11 | Tue 01-12 |
| Mon 01-04 (today) | Tue 01-05 | Wed 01-06 |

### Example 2: J-218

J-218 waits for PO-303, promised for Fri 2027-01-15, and needs Bus assembly 12 hours, Wiring 16 and Test 8. That is 36 hours, or 5 working days of 8 hours: Mon 18 to Fri 22. It ships Mon 2027-01-25, before its promised Thu 2027-01-28. Graham was shown these dates when he chose the rule.

### Example 3: verified on the day it arrives

A job needs 1 working day of work and waits for parts promised for Fri 2027-01-15. Today is that Friday.

| What the ERP's files say | Work starts | Ships |
|--------------------------|-------------|-------|
| Not delivered yet | Mon 01-18 | Tue 01-19 |
| Delivered, waiting for verification | needs review | no date |
| Delivered and verified, so the parts are in stock | Fri 01-15 | Mon 01-18 |

### Example 4: late deliveries

A job needs 1 working day of work, waits for a part promised for Mon 2027-01-11 and is promised for Thu 2027-01-14. If the part arrives on Tue 12, work is done on Wed 13 and the job ships on Thu 14, on time. If it arrives on Wed 13, the job ships on Fri 15, late. So the first late arrival is Wed 2027-01-13.

On the seed data, PO-303 line 1 is promised for Fri 2027-01-15:

| PO-303 line 1 is | Arrives | Job that misses its promised date |
|------------------|---------|-----------------------------------|
| 6 or more days late | Thu 01-21 | J-218, promised 01-28: 5 working days from Fri 01-22 end on 01-28, so it ships 01-29 |
| 13 or more days late | Thu 01-28 | J-224, promised 02-04: 5 working days from Fri 01-29 end on 02-04, so it ships 02-05 |
| 20 or more days late | Thu 02-04 | J-120, promised 02-11: 5 working days from Fri 02-05 end on 02-11, so it ships 02-12 |

## Changes to earlier specs

Examples in Slices 2, 10, 11 and 13 that wait for a delivery now start and ship a working day later, except for deliveries on a weekend. In the tests for Slice 10's Example V, J-41 is promised for 2027-01-15 and J-42 for 2027-01-21, one working day later than before, so that the example still shows the same jobs on time and late. The examples in Slice 22 say when parts can be used, so they do not change.

## Cases

1. Example 1, every row.
2. Example 2.
3. Parts in stock can be used today.
4. Example 3, all three rows, through the import.
5. Example 4, and PO-303's three dates on the seed data.
6. A what-if and a supplier's new date allow the day too.
7. Every verdict in the seed data stays the same.
8. A late job's next step says from which day the job can use its last part.

## Definition of done

All cases pass as tests, the full test suites and linters pass, the schema and import contract generate, and the screens have been checked in a browser.
