# Slice 22 plan: ship dates that allow for limited capacity

Spec: [slice-22_spec.md](slice-22_spec.md). Decisions: D-158 to D-172, D-182, D-201 to D-214.

## Steps

1. `shop/models.py` and a migration: capacity, hours worked and the supervisor's added days. Routing steps are kept when they leave the ERP's files, because hours worked point to them.
2. `shop/importers.py`: the two files. An entity can now check its rows against each other, keep earlier records, and identify a record by several columns.
3. `shop/capacity.py`: each work center's people and hours on any day.
4. `shop/schedule.py`: gives jobs their time. `shop/coverage.py` asks it for dates, and `SHOP_HOURS_PER_DAY` goes.
5. `shop/whatif.py`: tries days from the promised date backward, because a ship date no longer follows from one job's hours alone. The records are read once for all the trials.
6. `shop/work_centers.py`, `shop/workflow.py` and `shop/api.py`: the capacity check, the steps running over, and the supervisor's setting.
7. Screens: `WorkCenters.tsx`, the Production table on `Job.tsx`, the next step and the sidebar count.
8. README, limitations, assumptions, role guides, traceability and screenshots.

The schedule in step 4 was written before its tests; the examples' tests were written next and run against it. Every other part had its tests first. To make up for that, 45 deliberate breaks were made in the new server code, one at a time, and each one fails a test.

## Tests (spec cases)

| Cases | Tests |
|------|------|
| 1 to 12 | `tests/test_schedule.py` |
| 13 to 16 | `tests/test_capacity_import.py` |
| 17 to 22 | `tests/test_work_centers.py` |
| 23 | `tests/test_whatif.py` |
| 24 to 27 | `frontend/src/screens/workCenters.test.tsx`, `frontend/e2e/tasks.spec.ts` |
