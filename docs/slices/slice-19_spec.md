# Slice 19: shortages on released jobs

Status: Done

## Goal

A released job that is missing a part can stop work that has already started, but no screen shows that shortage. The buyer's shortage list now covers released jobs as well as open ones, with one line per part, so the buyer sees the full quantity to order in one place. All data is synthetic.

## In scope

- The shortage list, its API and the Shortages screen include released jobs.
- The planner's list of shortages behind blocked jobs, and the sidebar's shortage count, use the same numbers.
- The supply already counted for a short part includes what released jobs have claimed.

## Out of scope

- A verdict, a job page or dates for a released job (D-136, D-142).
- The Receiving screen and the delivery timeline, which still list only what open jobs are waiting for.
- Seed data. J-125 was added afterward to show this (D-157).

## Rules

1. A released job is short of a part when stock, open purchase-order lines and pending receipts do not cover the quantity still to be issued to it (D-150).
2. Each short part appears once. Its short quantity is the total for released and open jobs together (D-154).
3. Each job on a part's line shows the quantity it is short. A released job is marked "On the floor" and has no link, because it has no job page (D-155).
4. Parts that a released job is short of come first. After that the order is unchanged: the most jobs waiting, then the largest short quantity, then part number (D-155).
5. "Already counted" lists every purchase-order line and pending receipt claimed for the part, by released or open jobs. "Nothing on order" appears only when there are none (D-155).
6. The planner's list still shows only parts that a blocked open job is short of. The jobs and total on each line are the same as on the Shortages screen.

## Worked examples

**A. One part, both kinds of job.** No stock. Released job J-1 needs 4 and has been issued 2. Open job J-9 needs 5. J-1 is short 4 − 2 = 2 and J-9 is short 5. The part is short 2 + 5 = 7.

**B. A released job claimed the whole purchase order.** No stock, and PO-1 line 1 has 3 open. Released job J-1 needs 4 and has been issued none: it claims 3 and is short 4 − 3 = 1. Open job J-9 needs 2 and is short 2. The part is short 1 + 2 = 3, and PO-1 line 1 is already counted for 3.

**C. Everything is issued.** No stock. Released job J-1 needs 4 and has been issued 4. The part is not on the list.

**D. Order.** Part P-1 is short 1 for one released job. Part P-2 is short 9 for two open jobs. P-1 comes first.

## Cases

1. Example A, in the shortage list and in the API, with each job's status.
2. Example B: the quantities and the supply already counted.
3. Example C.
4. Example D, on the screen and in the API.
5. The Shortages screen marks a released job "On the floor" without a link, links the open jobs, and shows each job's quantity.
6. The Shortages screen shows the claimed purchase order from Example B, not "Nothing on order".
7. The sidebar count is the number of parts on the shortage list, including those short only for released jobs.
8. The planner's list leaves out a part that only released jobs are short of, and marks a released job on a part it does list.
9. Open jobs' coverage and verdicts do not change, and released jobs still do not appear in either.

## Definition of done

The cases pass as tests, with the full server and front-end test suites, linters, type check, schema and import contract checks, and the browser walk-through. The screen has been looked at in the running app.
