# Slice 26: a simulated ERP that runs the shop day by day

Status: Done

## Goal

Two systems are involved. The ERP holds the shop's jobs, stock, purchase orders and hours worked, and exports them as files. The Release Gate tool imports the files and gives each open job a verdict. So far the ERP has been one set of files that never changes, so the agreements between the two systems have never been tested over time. A simulated ERP will run a fictional shop day by day and export a new set of files each day, and tests will check what the tool says against what really happened in the shop. All data is synthetic.

## In scope

- A program, separate from the tool, with its own records. It starts from a set of ERP files and moves forward one or more days.
- Receiving, verifying, issuing, releasing, working and completing, and a complete set of files after each day.
- Named problems: a late or partial delivery, a step that runs over, and a job released by mistake.

## Out of scope

- Screens for the simulated ERP (D-215) and random problems (D-217). Both may come later.
- New customer orders and new purchase orders.
- Sending approved substitutions back to the ERP (D-061).

## Decided

1. The simulated ERP runs by itself, and the same starting point gives the same result (D-215).
2. It releases a job on the day the tool plans its first step, if the verdict that day is "ready" or "ready with deviations". Otherwise the job waits until the verdict allows it (D-216, D-218).
3. A test can make it release a named job on a named day when the verdict says it is not ready. This is a simulated mistake (D-216).
4. Deliveries arrive on their promised dates and work takes its planned hours, unless a test names a problem (D-217).
5. A delivery is verified on the next working day after it arrives, before work starts, and its parts can be used from then. The tool plans for the same day (D-221). Occasionally a delivery is verified on the day it arrives, and work starts that day; a test names the delivery when this happens (D-220).

## Details chosen by the agent

6. No work, release or verification happens on a day when the work centers are closed (D-219).
7. When a job is released, it is issued every part it needs that is in stock. Parts that are short are issued when they become usable (D-219).
8. A purchase-order line with no promised date, or with a promised date before the simulation starts, does not arrive unless a test says when (D-219).
9. A job is complete in the ERP on the day its last step is finished (D-219).

10. A receipt that is already waiting for verification when the simulation starts is verified on the first morning (D-226).
11. A delivery can arrive on a day when the work centers are closed. It is verified on the next working day like any other (D-226).
12. The tool imports the ERP's files every morning, after deliveries are verified and before any job is released, and again when a job has been released. The ERP also writes its files at the end of each day (D-226).
13. Work follows the tool's plan for the day, and no step starts before the step ahead of it is finished (D-226).
14. The simulated ERP refuses what could not happen in a real shop: issuing parts to a job that is not released, working without the parts, working more hours than people have, or receiving more than was ordered.
15. `manage.py simulate_erp` runs it from the command line. It never writes into the folder it starts from (D-227).

## Worked examples

These use the seed data with only the jobs named. Each work center has enough people for them. J-218 waits for PO-303, which brings 2 of BB-25, promised for Fri 2027-01-15. The 3 of BB-25 that the seed data has in stock go to other jobs, so here none is in stock. J-218 needs 1 of BB-25, and its steps are Bus assembly 12 hours, Wiring 16 and Test 8, which is 36 hours or 5 working days. A job ships on the next weekday after its last day of work.

### Example 1: nothing goes wrong

| Day | In the ERP | What the tool says about J-218 |
|-----|------------|--------------------------------|
| Mon 01-04 | PO-303 is on order | ready, ships Mon 01-25 |
| Fri 01-15, end of day | 2 of BB-25 arrive and wait for verification; stock is 0 | at risk, ships Mon 02-08, if the files are imported now |
| Mon 01-18, morning | They are verified; stock is 2 | ready, ships Mon 01-25 |
| Mon 01-18 | J-218 is released and issued 1; stock is 1. Work starts | no verdict, because it is released |
| Fri 01-22 | Test is finished and J-218 is complete | no verdict |

It ships Mon 2027-01-25, as first forecast.

The Friday evening verdict follows from the tool's rules, and it is misleading. The tool counts open purchase orders before receipts that wait for verification (D-029), so until PO-303 is verified it plans on PO-304, which brings 1 of BB-25 on Fri 01-29. Those parts can be used from Mon 02-01, 5 working days end on Fri 02-05, and the job would ship on Mon 02-08.

### Example 2: the same job with one named problem

| Problem | J-218 is released | Works | Ships |
|---------|-------------------|-------|-------|
| PO-303 arrives on Tue 01-19. The tool says needs review on Mon 18 and Tue 19 | Wed 01-20 | Jan 20, 21, 22, 25, 26 | Wed 01-27 |
| PO-303 arrives on Sat 01-16, when the work centers are closed | Mon 01-18 | Jan 18, 19, 20, 21, 22 | Mon 01-25 |
| PO-303 is verified on the day it arrives | Fri 01-15 | Jan 15, 18, 19, 20, 21 | Fri 01-22 |
| Wiring takes 8 hours longer than planned | Mon 01-18 | Jan 18, 19, 20, 21, 22, 25 | Tue 01-26 |

In the last row, Wiring has used its 16 hours on Thu 21 and is not finished. The tool allows it one more working day, Fri 22, and the 8 hours of Test follow on Mon 25.

### Example 3: a delivery in two parts

J-218 and J-224 each need 1 of BB-25, and J-218 is more urgent. PO-303 brings 1 on Fri 01-15 and 1 on Tue 01-19. J-218 gets the first, works Jan 18 to 22 and ships Mon 01-25. J-224 needs review until the second is verified on Wed 20, works Jan 20, 21, 22, 25 and 26, and ships Wed 01-27.

### Example 4: a job released by mistake

J-121 needs 1 of PS-21, and the supplier has confirmed no date for it, so the tool says needs review. Someone releases J-121 on Wed 2027-01-06 anyway. It is issued its other parts, and nobody can work on it. PS-21 arrives on Mon 01-11 and is verified on Tue 12. J-121 needs 20 hours, so it is worked on Jan 12, 13 and 14, and it is complete on Thu 14.

## Cases

1. Example 1, every row.
2. Example 2, every row.
3. Example 3.
4. Example 4, and a job that the tool says is blocked is never released on its own.
5. On the whole seed data, with nothing going wrong, every job that is ready on the first day ships on the date first forecast, and by its promised date.
6. In that run, parts are never created or lost: what was in stock and what arrived equals what is in stock, waiting for verification or issued. Work never exceeds the people's hours. The tool accepts every set of files.
7. The same starting point gives the same files. Stopping and continuing later gives the same files as running without a stop.
8. Each impossible event in point 14 is refused with a message, and so is a named problem for a job or purchase-order line that does not exist.
9. The simulated ERP's own module uses none of the tool's code.
10. The command starts from a folder, continues from where it stopped, says what happened each day, and refuses to write into its starting folder or a folder with files in it.

## Definition of done

All cases pass as tests, the full test suites and linters pass, and the schema and import contract generate unchanged.
