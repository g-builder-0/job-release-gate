# Slice 10 spec: delivery timeline

**Status:** Done *Changed by Slice 27: a delivery's parts can be used from the next working day, so dates here that wait for a delivery are now a working day later. See `slice-27_spec.md`.*

## Goal

Say how late each delivery can be before a job misses its promised date, such as "If PO-303 line 1 is 7 or more days late, J-218 will miss its promised date." Show the deliveries and the jobs waiting for them on one calendar. The reader does not have to pick a date or try scenarios. All data is synthetic.

## In scope

1. A Delivery timeline screen. First, one sentence for each number of days late at which a job would miss its promised date. Below it, a calendar with one row per delivery some job is counting on and one row per job that waits for a delivery.
2. Choosing a sentence shows that delay on the calendar, with only the jobs it changes, each with its ship date and verdict before and after. Nothing is saved.
3. Two endpoints: one lists the tipping points, the other answers "what if this delivery arrives on that date".
4. Seed data with enough deliveries to show it.

## Out of scope

- Changing a purchase order. The ERP owns it, and a new date arrives with the next import.
- Tracking a shipment, or receiving updates from suppliers or carriers.
- Choosing a date by hand, or dragging a delivery. The what-if endpoint accepts any date, so this can be added later.
- Two deliveries late at once on the screen.
- Moving jobs, priorities, production days or stock.

## Rules

No new scheduling rule. The what-if runs the coverage rules of Slice 2 and the verdict of Slice 4 with the moved dates in place of the promised ones.

1. A delivery is an open purchase-order line, known by its reference, such as "PO-41 line 1".
2. Moved deliveries are claimed in order of their new dates, so a delay can pass parts from one job to another (D-025, D-029).
3. A job is listed as changed if its ship date or its verdict differs. Jobs are in allocation order.
4. A new date is from the "as of" date to 366 days after it.
5. A tipping point is the first date on which a delivery, moved alone, makes a job ship after its promised date. It is the day after the last arrival that still lets the job ship on time, counted in working days. On that date and every later one, the job is late. Days late are calendar days after the promised delivery date.
6. A job that would be late even if the delivery came as promised has no tipping point for it. For an overdue delivery, "as promised" means arriving on the "as of" date, and the sentence gives a date instead of days late.
7. Giving an overdue delivery a new date removes the overdue problem, because that is the answer the supplier was asked for.

## Worked examples

As of Monday 2027-01-04. Each job needs 1 working day (8 hours), so it ships the working day after its last part arrives.

### Example V: one late delivery hits two jobs

Part P-400 has no stock. PO-41 line 1 brings 2 on Mon 2027-01-11 and PO-42 line 1 brings 2 on Mon 2027-01-18. J-41 (priority 1) and J-42 (priority 2) each need 2.

| Case | J-41, promised 2027-01-14 | J-42, promised 2027-01-20 |
|------|---------------------------|---------------------------|
| As promised | takes PO-41; starts 01-11, ships 01-12; on time | takes PO-42; starts 01-18, ships 01-19; on time |
| PO-41 moved to Wed 01-13 | still first; starts 01-13, ships 01-14; on time, 2 days later | unchanged |
| PO-41 moved to Mon 01-25 | PO-42 now comes first, so J-41 takes it; starts 01-18, ships 01-19; at risk | left with PO-41; starts 01-25, ships 01-26; at risk |
| PO-41 to 01-25 and PO-42 to 01-12 | takes PO-42; starts 01-12, ships 01-13; on time | takes PO-41; ships 01-26; at risk |

### Example W: the verdict follows

J-90 uses CB-25, MC-10 and OL-10 from the Slice 3 examples and passes every rule. OL-10 has no stock; PO-50 line 1 brings 1 on Mon 2027-01-11. The job is promised for 2027-01-13.

| Case | Ships | Verdict |
|------|-------|---------|
| As promised | 01-12 | Ready |
| PO-50 moved to Thu 01-14 | 01-15 | At risk |

### Example X: an overdue delivery

P-410 has no stock. PO-43 line 1 brings 1 and was promised for 2026-12-18, so J-43, promised for 2027-01-29, needs review and has no ship date. Moved to Mon 2027-01-11, it ships 2027-01-12, on time.

### Example Y: tipping points

With Example V's data:

| Delivery | Job | Last arrival that ships on time | First late arrival | Days late |
|----------|-----|---------------------------------|--------------------|-----------|
| PO-42 line 1, promised 01-18 | J-42, promised 01-20 | 01-19 | Wed 01-20 | 2 |
| PO-41 line 1, promised 01-11 | J-41, promised 01-14 | 01-13 | Thu 01-14 | 3 |
| PO-41 line 1, promised 01-11 | J-42, promised 01-20 | 01-19 | Wed 01-20 | 9 |

PO-41 can delay J-42 because, once it is later than PO-42, J-41 takes PO-42 and J-42 is left with PO-41.

- **Weekend:** a job of 1 working day, promised for Mon 2027-01-18, ships on time if its part arrives on Fri 01-15. An arrival on Sat 01-16 starts on Monday and ships on Tuesday, so the first late arrival is Sat 01-16.
- **Already late:** the same job promised for Mon 2027-01-11, waiting for a part due on 01-11, ships on 01-12 as it is. It has no tipping point.
- **Overdue:** in Example X, J-43 ships on time if PO-43 line 1 arrives by Thu 2027-01-28. The first late arrival is Fri 01-29.

## Seed data

Stock of MC-10 goes from 60 to 40 and of BB-25 from 30 to 3, and four purchase-order lines make up the difference. No job, part, rating or verdict changes; 14 more jobs wait for a delivery.

| Delivery | Brings | Date |
|----------|--------|------|
| PO-301 line 1 | 10 of MC-10 | 2027-01-12 |
| PO-302 line 1 | 10 of MC-10 | 2027-01-20 |
| PO-303 line 1 | 2 of BB-25 | 2027-01-15 |
| PO-304 line 1 | 1 of BB-25 | 2027-01-29 |

J-218 is the third-last job in line for BB-25 and waits for PO-303. A switchboard takes 5 working days, so it ships Fri 2027-01-22, before its promised 2027-01-28. If PO-303 comes a week late, on Fri 2027-01-22, it ships Fri 2027-01-29 and misses the promise by a day.

| PO-303 line 1 is | Arrives | Job that misses its promised date |
|------------------|---------|-----------------------------------|
| 7 or more days late | Fri 2027-01-22 | J-218, promised 2027-01-28: 5 working days from 01-22 is 01-29 |
| 14 or more days late | Fri 2027-01-29 | J-224, promised 2027-02-04: 5 working days from 01-29 is 02-05 |
| 21 or more days late | Fri 2027-02-05 | J-120, promised 2027-02-11: 5 working days from 02-05 is 02-12 |

## Cases

1. With nothing moved, the what-if gives the same coverage as `/api/coverage/` and no changes.
2. Example V, all three moves: dates, statuses and which jobs are listed as changed.
3. Example W: the verdict before and after.
4. Example X: a new date resolves an overdue delivery.
5. An unknown or fully received line, the same line twice, a date outside the range and a malformed date are each refused with a message that says what to change.
6. The what-if saves nothing: no purchase order and no audit event changes. Any signed-in user can ask; a signed-out one cannot.
7. The seed data keeps every verdict in the Slice 1 plan, and PO-303 a week late puts only J-218 at risk.
8. Example Y: every tipping point, fewest days to spare first; the weekend, already-late and overdue cases.
9. On the seed data, PO-303 line 1 has the tipping points above, and for every delivery the list matches trying each of the first 30 days one by one.
10. The screen gives one sentence per delivery and number of days late, naming every job that tips on that day. If no delay would make a job late, it says so.
11. The calendar lists each delivery with its part, quantity and date, and each waiting job with its verdict, start, ship and promised dates. It says how many jobs wait for no delivery. A job with no ship date says so.
12. Choosing a sentence shows the delay on the calendar: the delivery's new date and each changed job's old and new ship date and verdict. It says nothing is saved. Choosing it again, or "Back to the promised dates", undoes it.
13. If the server refuses or cannot be reached, the message shows and the last good picture stays. A late answer does not replace a newer one.
14. Changing the "as of" date undoes the choice.
15. Everything works with the keyboard. The screen passes the accessibility check and does not scroll sideways at 1366 pixels.

## Definition of done

Every case is a test. The full test suites, linters, schema check, demonstration check and GitHub's checks pass.
