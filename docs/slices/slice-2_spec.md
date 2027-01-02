# Slice 2 spec: supply coverage and dates

**Status:** Done *Changed by Slice 27: a delivery's parts can be used from the next working day, so dates here that wait for a delivery are now a working day later. See `slice-27_spec.md`.*

## Goal

For every job, work out whether the parts on its bill of materials can be covered, from what, and by when. From that, work out its earliest start and ship dates and compare them with its promised ship date. Jobs compete for the same parts in priority order, so the answer for one job depends on the jobs ahead of it. All data is synthetic.

## In scope

- A coverage engine that allocates stock, open purchase-order lines and pending receipts to every job's bill of materials lines (D-025, D-028, D-029, D-031).
- Dates in working days from the shop's hours per day (D-026, D-027).
- A shortage list for the buyer (D-033, D-034).
- Read-only API endpoints for job coverage and the shortage list (D-035).
- Coverage is worked out when asked, for a stated date, and is not stored (D-030).

## Out of scope

- Any screen. CLAUDE.md allows no front end before Slice 5.
- Ratings and compliance (Slice 3), substitutions and alternates (Slice 4).
- Stored evaluations, which come with the overall release verdict.
- Holidays, shifts by work center, and capacity: every working day has the same hours for the whole shop.
- Forecasting a date for a part with no supply. Lead time is shown, not used (D-033).

## Rules

1. **Open quantity** is what a supplier still owes on a purchase-order line. A delivery, including a partial one, reduces it by the amount received (D-024).
2. **Allocation order** (D-025): jobs claim parts in priority order, 1 being the most urgent. Ties go to the earlier promised ship date, then the job number. Within a job, lines claim in line-number order. Each line takes stock first, then open purchase-order lines from the earliest promise date (then PO number, then line number), and may take part of a purchase-order line.
3. **Stock on hand** counts only verified, usable parts. Verified receipts are already in it and are not added again (D-028, D-029).
4. **Pending receipts** are not usable and have no date. They are claimed after purchase orders. A line that needs one is `needs review`. Failed receipts never count (D-028).
5. **Line coverage date:** the date of the latest source the line needed. Stock is available on the evaluation date; a purchase-order line on its promise date.
6. **Overdue purchase orders:** a purchase-order line whose promise date is before the evaluation date is still claimed, but a line that uses it is `needs review` (D-032).
7. **Dates** (D-026, D-027): the start date is the latest line coverage date, moved to the next working day if it falls on a weekend. Production days = total routing hours at the job's revision ÷ shop hours per working day, rounded up. The ship date is the start date plus that many working days. Working days are Monday to Friday. The shop works 8 hours per working day, a setting.
8. **Job supply status** (D-031): `short` if any line has quantity no source covers; otherwise `needs review` if any line needs review, or the job has no bill of materials lines or no routing at its revision; otherwise `at risk` if the ship date is after the promised ship date; otherwise `on time`. Bill of materials quantities are the total for the job. Only lines and routing steps at the job's own revision count.
9. **Shortage list** (D-033, D-034): one entry per part with uncovered quantity, giving the total short, each affected job and its short quantity, the part's lead time, and the most urgent affected priority. Ranked by that priority, then part number.

## Worked examples

All use the evaluation date Monday 2027-01-04 and 8 shop hours per day. The calendar: Jan 4 Mon, 5 Tue, 6 Wed, 7 Thu, 8 Fri, 9 Sat, 10 Sun, 11 Mon, 12 Tue, 13 Wed, 14 Thu, 15 Fri, 16 Sat, 17 Sun, 18 Mon, 19 Tue, 20 Wed. Rules come from Graham's answers (D-024 to D-028); the arithmetic is shown so each expected value can be checked. Graham checked the expected values of examples A to G on 2026-12-10.

**A. In stock, ships on the promised day.** J-10, priority 1, promised Thu 2027-01-07. Needs P-100 × 1. Stock P-100 = 5. Routing 20 h.
- Line covered from stock on Mon Jan 4. Start Mon Jan 4.
- Production days = 20 ÷ 8 = 2.5, rounded up to 3. Ship = Jan 4 + 3 working days = Thu Jan 7.
- Jan 7 is not after Jan 7: **on time**, ship Thu 2027-01-07.

**B. Several purchase orders, earliest first; at risk.** J-20, priority 1, promised Tue 2027-01-12. Needs P-200 × 4. Stock P-200 = 1. PO-20 line 1: 10 open, promised Fri Jan 8. PO-21 line 1: 2 open, promised Wed Jan 6. Routing 20 h.
- 1 from stock (Jan 4), 2 from PO-21 (Jan 6), 1 from PO-20 (Jan 8). Line covered Fri Jan 8. Start Fri Jan 8.
- 3 production days: Fri Jan 8 + 3 working days = Mon 11, Tue 12, Wed 13. Ship Wed Jan 13.
- Jan 13 is after Jan 12: **at risk**, ship Wed 2027-01-13. PO-20 has 9 left.

**C. Competing jobs, different priorities** (Graham's allocation example). P-300: stock 3; PO-30 line 1: 5 open, promised Fri Jan 15. J-31, priority 1, promised Wed Jan 20, needs P-300 × 2. J-32, priority 2, promised Mon Jan 11, needs P-300 × 2. Each routing 8 h (1 production day).
- J-31 claims first: 2 from stock. Covered Mon Jan 4, ship Tue Jan 5: **on time**.
- J-32: the last 1 from stock, 1 from PO-30. Covered Fri Jan 15, ship Mon Jan 18. Jan 18 is after Jan 11: **at risk**.

**D. Competing jobs, same priority.** As C, but J-32 is also priority 1. The earlier promised ship date goes first.
- J-32 (promised Jan 11) claims first: 2 from stock. Covered Mon Jan 4, ship Tue Jan 5: **on time**.
- J-31: 1 from stock, 1 from PO-30. Covered Fri Jan 15, ship Mon Jan 18. Not after Jan 20: **on time**.

**E. Pending receipt, shortage and the shortage list.** P-400: stock 0, no open quantity, a pending receipt of 1 and a failed receipt of 5 (both against PO-40 line 1, 0 open). P-500: stock 1, no purchase orders, lead time 30 days. P-400 lead time 10 days. Each routing 8 h.
- J-41, priority 1, needs P-400 × 1. It takes the pending 1: **needs review**. The failed 5 is ignored.
- J-42, priority 2, needs P-400 × 2 (line 1) and P-500 × 3 (line 2). Line 1: nothing left, short 2. Line 2: 1 from stock, short 2. **short**, with no dates.
- J-43, priority 3, needs P-500 × 1. Nothing left, short 1. **short**.
- Shortage list: P-400, total short 2 (J-42 2), most urgent priority 2, lead time 10; then P-500, total short 3 (J-42 2, J-43 1), most urgent priority 2, lead time 30. Same priority, so part number decides.

**F. Overdue purchase order.** J-60, priority 1, promised Fri Jan 15, needs P-600 × 1. Stock 0. PO-60 line 1: 1 open, promised Wed 2026-12-30. The line takes it and is **needs review**.

**G. Parts covered on a weekend.** J-70, priority 1, promised Wed Jan 13, needs P-700 × 1. Stock 0. PO-70 line 1: 1 open, promised Sat Jan 9. Routing 8 h.
- Covered Sat Jan 9. Start moves to Mon Jan 11. Ship = Jan 11 + 1 working day = Tue Jan 12: **on time**.

## Cases

1. Example A: a job covered from stock gets start Jan 4, ship Jan 7, on time; a ship date equal to the promised date is on time.
2. Example B: purchase-order lines are claimed earliest promise date first, a line can take part of one, and the ship date crosses a weekend: ship Jan 13, at risk.
3. Example C: the higher-priority job claims the last stock first; J-31 on time, J-32 at risk with ship Jan 18.
4. Example D: equal priority falls back to the earlier promised ship date.
5. Equal priority and equal promised date fall back to the job number.
6. Example E: a pending receipt makes its line needs review; a failed receipt never counts; uncovered quantity makes the job short.
7. Example E: the shortage list totals, per-job quantities, lead times and ranking.
8. Example F: an overdue purchase-order line makes its line needs review.
9. Example G: a coverage date on a weekend moves the start to Monday.
10. A job with no bill of materials lines, or no routing, at its revision is needs review; lines and routing steps at other revisions are ignored.
11. Short takes precedence over needs review, which takes precedence over at risk.
12. The shop hours per day come from the setting; changing it changes the production days.
13. `GET /api/jobs/<job_number>/coverage/?as_of=YYYY-MM-DD` returns one job's coverage; `GET /api/coverage/` returns all jobs in allocation order; `GET /api/shortages/` returns the shortage list. `as_of` defaults to today.
14. The endpoints require a signed-in user; an unknown job is 404; a malformed `as_of` is a 400 with a plain message.
15. The committed OpenAPI schema is up to date.
16. Two jobs sharing one purchase-order line: the first takes what it needs, and the second gets only what is left.

## Definition of done

`.venv\Scripts\python.exe -m pytest` and `.venv\Scripts\python.exe -m ruff check .` pass, `manage.py makemigrations --check` reports no missing migrations, the schema generates without warnings, and CI passes on the pull request. Every case above has a test, and each worked example's expected values match the arithmetic shown here.
