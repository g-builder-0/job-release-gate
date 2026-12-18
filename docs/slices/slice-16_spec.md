# Slice 16: lead-time estimate

Status: Done

## Goal

When a job needs a part that is not in stock and has not been ordered, the tool could not say when that part might arrive, so a buyer had no way to judge how urgent it was. The Shortages screen now shows a rough arrival date for each missing part: if it were ordered today, about when it would arrive, based on how long the supplier usually takes to deliver it (the part's lead time). Ship dates are commitments to customers and suppliers, so the estimate is clearly marked as an estimate and never gives a job a date or changes its verdict (D-146). All data is synthetic.

## In scope

- An estimated arrival for each entry in the shortage list, in the API and on the Shortages screen.

## Out of scope

- Using the estimate anywhere else: a job's start date, earliest ship date, status, verdict, release board, or job page stay exactly as they are.
- Placing orders, or estimating from anything other than the part's lead time.

## Rules

1. Estimated arrival = the as-of date plus the part's lead time in calendar days (D-147).
2. The screen marks it as an estimate and not a promise, next to the date, and shows how it was worked out.
3. A job short of a part still has no start date or earliest ship date, and its status and verdict do not change.

## Worked examples

**A.** As of 2027-01-04, CR-14 (lead time 60 days) is short for J-114. Estimated arrival: 2027-01-04 + 60 days = 2027-03-05 (27 days to 2027-01-31, 28 more to 2027-02-28, 5 more to 2027-03-05).

**B.** Slice 2's Example E, as of 2027-01-04: P-400 (lead time 10 days) is estimated 2027-01-14; P-500 (lead time 30 days) is estimated 2027-02-03 (27 days to 2027-01-31, 3 more).

**C.** In Example E, J-42 and J-43 are still short, with no start date and no earliest ship date, after the estimates are worked out.

## Cases

1. Example B: the shortage list gives the estimates.
2. Example C: jobs keep no dates and the same status.
3. The API's shortage entries carry the estimate.
4. The Shortages screen shows each estimate with "Estimate, not a promise" and its working ("if ordered on 2027-01-04, 60-day lead time").
5. Example A in the seed data: CR-14's estimate is 2027-03-05 as of 2027-01-04, and J-114 is still short with no dates.

## Definition of done

The cases pass as tests, with the full test suite, ruff, the schema check, the import contract check and the front-end tests.
