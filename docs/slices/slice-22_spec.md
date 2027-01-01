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
11. The tool warns when a work center's hours over the last 4 weeks are off by 10% or more: planned against real hours on finished steps, and hours available against hours worked (D-172).

## Flagged decision still open

The worked examples below, which Graham has not approved yet.

## Import files

Graham approved both files on 2026-12-31 (D-201). All values are synthetic.

### Capacity: one row for each period at a work center

| Column | Required | Meaning |
|--------|----------|---------|
| `work_center` | yes | The name used in the routings |
| `first_day` | yes | The first day the row applies |
| `last_day` | no | The last day it applies. Blank means until further notice |
| `people` | yes | How many people work there each day. 0 means closed; a negative number is an error |
| `hours_per_person` | yes | The hours each person works per day, more than 0 |

- A row with a last day is an exception, and replaces the until-further-notice row on its dates. Two exceptions for one work center cannot overlap.
- A row covers Monday to Friday. It covers a weekend day only if all of its dates are on a weekend.
- Each file is the complete list and replaces the one before it, so a cancelled vacation is simply left out. If any row is wrong, the whole file is refused and the earlier list stays.

### Hours worked: one row for each routing step and day

| Column | Required | Meaning |
|--------|----------|---------|
| `job` | yes | The job number |
| `revision` | yes | The routing revision |
| `sequence` | yes | The step's number in the routing |
| `work_date` | yes | The day the hours were worked |
| `hours_worked` | yes | All hours worked on that step that day. 0 cancels the day; a negative number is an error |
| `step_finished` | yes | `yes` if the step was finished that day, otherwise `no` |

- The file keeps earlier days that are not in it, so the ERP can send only recent ones. This is the one exception to the complete-list rule (D-175, D-201).
- A later row for the same step and day replaces the earlier one. To cancel a day, send 0 hours.

## Proposed worked examples

Not approved yet. Today is Monday 2027-01-04. Unless an example says otherwise, every job has its parts today, Wiring has 1 person working 8 hours a day, and jobs are listed most urgent first. As today, a job ships on the next weekday after its last day of work (D-026, D-027).

### Example 1: waiting for a turn

| Job | Wiring hours | Works | Ships | Ships, with 2 people |
|-----|------|------|------|------|
| J-1 | 16 | Mon 4, Tue 5 | Wed 2027-01-06 | Wed 2027-01-06 |
| J-2 | 16 | Wed 6, Thu 7 | Fri 2027-01-08 | Wed 2027-01-06 |

Without capacity, the tool ships both on Wed 2027-01-06. If J-2 is promised for Thu 2027-01-07, it is now at risk, and its promised date does not change.

### Example 2: filling a gap

J-1's parts arrive on Wed 2027-01-06, so Wiring is free on Monday and Tuesday.

| Job | Wiring hours | Works | Ships |
|-----|------|------|------|
| J-1 | 16 | Wed 6, Thu 7 | Fri 2027-01-08 |
| J-2 | 24 | Fri 8, Mon 11, Tue 12 | Wed 2027-01-13 |
| J-3 | 8 | Mon 4 | Tue 2027-01-05 |

J-2 needs three days, does not fit in the two-day gap and is not split, so it waits. J-3 fits.

### Example 3: steps that share a day

| Job | Steps | Works | Ships |
|-----|------|------|------|
| J-1 | Panel layout 4, Wiring 12, Test 4 | Mon: layout 4, wiring 4. Tue: wiring 8. Wed: test 4 | Thu 2027-01-07 |
| J-2 | Wiring 4 | Mon: the first 4 hours, before J-1 gets there | Tue 2027-01-05 |

J-1 gets the same date as without capacity: 20 hours is 3 working days.

### Example 4: a closed day and a working Saturday

One job with 24 Wiring hours.

| Parts here | Capacity change | Works | Ships |
|-----|------|------|------|
| Mon 4 | none | Mon 4, Tue 5, Wed 6 | Thu 2027-01-07 |
| Mon 4 | Wed 6: 0 people | Mon 4, Tue 5, Thu 7 | Fri 2027-01-08 |
| Thu 7 | none | Thu 7, Fri 8, Mon 11 | Tue 2027-01-12 |
| Thu 7 | Sat 9: 1 person | Thu 7, Fri 8, Sat 9 | Mon 2027-01-11 |

### Example 5: a job already on the floor

J-1 is released, with a 16-hour Wiring step that has started. J-2 is open, with 8 Wiring hours.

| J-1's step | Work left | J-2 works | J-2 ships |
|-----|------|------|------|
| 12 hours worked | 4 hours | Mon 4 and Tue 5, 4 hours each | Wed 2027-01-06 |
| Finished | none | Mon 4 | Tue 2027-01-05 |
| 16 hours worked, not finished | 1 working day | Tue 5 | Wed 2027-01-06 |
| The same, and the production supervisor sets 3 days | 3 working days | Thu 7 | Fri 2027-01-08 |
