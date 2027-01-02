# Slice 26: a simulated ERP that runs the shop day by day

Status: Draft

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
5. A delivery is verified on the next working day after it arrives, before work starts, and its parts can be used from then. Occasionally a delivery is verified on the day it arrives, and work starts that day; a test names the delivery when this happens (D-220).

## Details chosen by the agent

6. Nothing happens in the shop on a day when its work centers are closed (D-219).
7. When a job is released, it is issued every part it needs that is in stock. Parts that are short are issued when they become usable (D-219).
8. A purchase-order line with no promised date, or with a promised date before the simulation starts, does not arrive unless a test says when (D-219).
9. A job is complete in the ERP on the day its last step is finished (D-219).

## Still to decide

10. Whether the tool's planned dates should also allow a working day for verifying a delivery. Today the tool plans to use a part on the day it is promised.

## Cases

To be numbered once point 10 is decided. They will follow PO-303 and J-218 from delivery to completion, and release J-121 by mistake while its PS-21 is missing.

## Definition of done

All cases pass as tests, the full test suites and linters pass, and the schema and import contract generate unchanged.
