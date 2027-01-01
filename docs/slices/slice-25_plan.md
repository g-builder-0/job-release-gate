# Slice 25 plan: an approval covers one exact swap

Spec: [slice-25_spec.md](slice-25_spec.md). Decisions: D-173, D-174, D-196 to D-200.

## Steps

1. Write the failing tests below.
2. `shop/models.py` and a migration: the original part, the `retired` status, and who retired an approval, when, why and for which part. Existing requests get their original from the audit trail. The database allows one approved request for each line, and one active request for each line and original.
3. `shop/deviations.py`: the one place that decides whether a request applies or is out of date.
4. `shop/verdict.py`: an out-of-date approval puts an open job in review.
5. `shop/workflow.py` and `shop/api.py`: `POST /api/substitutions/<id>/confirm-erp-part/`, the R-09 comparison, and plain answers for jobs that are not open.
6. Screens: `Review.tsx`, `Reviews.tsx`, `nextStep.ts`, `waiting.tsx`.
7. README, limitations and screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 11 | `tests/test_outdated_approvals.py` |
| 12 | `tests/test_original_part_migration.py` |
| 13 | `frontend/src/screens/outdated.test.tsx`, `guided.test.tsx` |
