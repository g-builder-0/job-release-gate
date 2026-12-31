# Slice 22: ship dates that allow for limited capacity

Status: Draft

## Goal

The tool dates every job as if it had the shop to itself, so a job can be shown as on time when the work centers have no hours left for it. A job's earliest ship date will allow for waiting its turn at each work center, and the capacity numbers behind it will be checked periodically. All data is synthetic.

## Decided

1. Waiting for a work center changes a job's earliest ship date, and can make the job at risk. It never changes the promised date (D-158).
2. The assumptions about capacity are listed in the assumptions register, and the numbers are checked periodically (D-159).
3. The periodic check compares hours really worked with the capacity and routing hours, and warns when they drift apart. A person changes the numbers (D-160).
4. A work center's capacity is its number of people and the hours each works per working day. One person works on a job at a time there (D-161).
5. The ERP keeps the capacity numbers and sends them in a new import file (D-162). Files about work centers and hours carry no personal details (D-163).
6. A job that needs a work center with no capacity recorded, or with no people, gets no earliest ship date and needs review (D-164).
7. The work left on a released job's step is its routing hours minus the hours worked, and nothing once the ERP says the step is finished (D-165).
8. A step that has used all its routing hours and is not finished is assumed to need one more working day, counted again from each new day until it is finished. Its job is flagged as running over. Only the production supervisor can set a longer time, with a reason, and it counts down as days pass (D-166 to D-168).
9. Jobs get a work center's time in the order they get parts. Each takes the earliest time that fits, so a less urgent job can fill a gap but never delays a more urgent one. A step that has started is not interrupted (D-169, D-170).
10. The ERP sends every change to a work center's people and hours, with its dates. A closed day is a day with no people. With no change recorded, Monday to Friday are working days and weekends are not (D-171).

## Flagged decisions still open

1. How far the hours must drift, and over how long, before the tool warns.
2. The exact columns of the two new import files.
3. Worked examples with exact dates.
