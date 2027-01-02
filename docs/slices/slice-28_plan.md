# Slice 28 plan: no place in the forecast for a job with an unfixed compliance problem

Spec: [slice-28_spec.md](slice-28_spec.md). Decisions: D-224 and D-225.

## Steps

1. Write the failing tests in `tests/test_unfixed_compliance.py`, and make the test builders' parts and jobs pass every rule.
2. `shop/compliance.py`: list the jobs with an unfixed compliance problem. This needs no dates, so it runs before the schedule.
3. `shop/schedule.py`: work out such a job's dates, then give its time back.
4. `shop/coverage.py`, `shop/verdict.py` and `shop/whatif.py`: pass the list along, with the substitutions being compared.
5. `frontend/src/screens/Job.tsx` and `nextStep.ts`: say what the dates of such a job mean. `shop/api.py`: say it in the schema.
6. README, limitations, traceability, Slice 22's spec and screenshots.

Checking compliance first adds 5 database queries to each request, whatever the number of jobs, so the limit in `test_queries_do_not_grow_with_jobs` is now 17 instead of 12.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 9 | `tests/test_unfixed_compliance.py` |
| 10 | `frontend/src/screens/nextStep.test.ts`, `frontend/e2e/tasks.spec.ts` |
