# Slice 22: ship dates that allow for limited capacity

Status: Draft

## Goal

The tool dates every job as if it had the shop to itself, so a job can be shown as on time when the work centers have no hours left for it. A job's earliest ship date will allow for waiting its turn at each work center, and the capacity numbers behind it will be checked periodically. All data is synthetic.

## Decided

1. Waiting for a work center changes a job's earliest ship date, and can make the job at risk. It never changes the promised date (D-158).
2. The assumptions about capacity are listed in the assumptions register, and the numbers are checked periodically (D-159).
3. The periodic check compares hours really worked with the capacity and routing hours, and warns when they drift apart. A person changes the numbers (D-160).

## Flagged decisions still open

1. What a work center's capacity is.
2. Where the number comes from.
3. What happens when a work center has no capacity recorded, or the number has not been checked recently.
4. How much of a released job's work is still to be done.
5. The order in which waiting jobs get a work center's hours.
6. Holidays and other days off.
7. How far the hours must drift, and over how long, before the tool warns.
8. Worked examples with exact dates.
