# Slice 19 plan: shortages on released jobs

Spec: [slice-19_spec.md](slice-19_spec.md). Decisions: D-154, D-155 (supersede D-138).

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. `shop/coverage.py`: `shortages()` reads every job that claims parts, not only the open ones. `ShortJob` gets the job's status, and `Shortage` gets the supply already counted. `evaluate()` still returns open jobs only.
3. `shop/api.py`: `status` on each short job and `counted` on each shortage; regenerate `openapi.yaml` and the front-end types.
4. `frontend/src/components/ShortJobs.tsx`: a part's jobs, shared by the Shortages and Backlog screens. `Shortages.tsx` takes the counted supply from the API. `waiting.tsx` counts the shortage list.
5. Docs: README, limitations, decision log, screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1, 2, 3, 9 | `tests/test_released_shortages.py` |
| 1, 4 | `tests/test_coverage_api.py::test_shortages_endpoint`, `tests/test_released_shortages.py::test_example_d_*`, `frontend/src/screens/logic.test.ts` |
| 5, 6, 8 | `frontend/src/screens/shortages.test.tsx` |
| 7 | `frontend/src/screens/guided.test.tsx` case 11 |
