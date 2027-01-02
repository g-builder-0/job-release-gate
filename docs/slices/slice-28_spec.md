# Slice 28: no place in the forecast for a job with an unfixed compliance problem

Status: Done

## Goal

The Release Gate tool forecasts when each job will be worked on by giving it a place in time at each work center, most urgent job first. Nobody is assigned to a job by this; it is only a forecast. Until now the tool also gave a place to jobs that had not been released and had a compliance problem. Those jobs could not start, so nobody used the time, and the next day the tool gave them a place again, every day until the problem was fixed. Ready jobs behind them kept moving later, and some missed their promised dates with nothing wrong on the floor. Such a job now gets no place until its problem is fixed. All data is synthetic.

## Rules

1. An open job has an unfixed compliance problem when a compliance rule fails, when a rule needs a review, or when an engineer must still confirm a part that the ERP changed (D-173). Graham chose this rule (D-224).
2. Such a job takes no work-center time from any other job.
3. Once the problem is fixed, the job takes its turn by priority, and less urgent jobs can move later.
4. The job still shows dates. They are the dates it would have if the problem were fixed today: it still waits for more urgent jobs, but not for other jobs with unfixed problems (D-225).
5. A released job keeps its time whatever its parts, because it is already on the floor.
6. Comparisons use the same rule. When a substitute would fix a job's problem, the "after" view gives the job its turn.

## Worked examples

Today is Monday 2027-01-04. Wiring has one person working 8 hours a day, and every part is in stock. Each job needs 16 hours of Wiring, which is 2 working days, and ships on the next weekday after its last day of work.

### Example 1: a ready job behind one with a problem

J-1 is more urgent and has a compliance problem. J-2 is ready and promised for Thu 2027-01-07.

| Job | Worked on before this change | Ships | Worked on now | Ships |
|-----|------|------|------|------|
| J-1 | Mon 4, Tue 5 | Wed 01-06 | Mon 4, Tue 5, if fixed today | Wed 01-06 |
| J-2 | Wed 6, Thu 7 | Fri 01-08, at risk | Mon 4, Tue 5 | Wed 01-06, ready |

The result is the same whether J-1 is blocked by a rule that fails or waits for a compliance review.

### Example 2: the problem is fixed

J-1's problem in Example 1 is fixed the same day. J-1 works Mon 4 and Tue 5 and ships Wed 01-06. J-2 works Wed 6 and Thu 7 and ships Fri 01-08, so it is at risk.

### Example 3: several jobs

In priority order, J-1 is ready, J-2 and J-3 have compliance problems, and J-4 is ready.

| Job | Worked on | Ships |
|-----|------|------|
| J-1 | Mon 4, Tue 5 | Wed 01-06 |
| J-2 | Wed 6, Thu 7, if fixed today | Fri 01-08 |
| J-3 | Wed 6, Thu 7, if fixed today | Fri 01-08 |
| J-4 | Wed 6, Thu 7 | Fri 01-08 |

## Changes to earlier specs

Slice 22's point 13 said that a job only a compliance rule blocks still takes its turn. That no longer holds. In the tests, the parts and jobs of earlier slices now pass every compliance rule, so that their worked examples keep their dates.

## Cases

1. Example 1, for a rule that fails and for a rule that needs a review.
2. Example 2.
3. Example 3.
4. A released job keeps its time even if its part fails a rule.
5. A rule that has not been reviewed passes no job, so no job takes time from another.
6. A job that relies on a receipt waiting for verification has no dates and takes no time.
7. A late delivery for a job with an unfixed problem does not move other jobs, in the what-if or in the late-delivery warnings.
8. A substitute that fixes the problem gives the job its turn in the "after" view.
9. A job whose changed part an engineer must confirm takes no time until it is confirmed.
10. The job page says what the dates of such a job mean.

## Definition of done

All cases pass as tests, the full test suites and linters pass, the schema and import contract generate, and the screens have been checked in a browser.
