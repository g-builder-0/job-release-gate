# Slice 27 plan: a working day to verify a delivery

Spec: [slice-27_spec.md](slice-27_spec.md). Decisions: D-221 to D-223.

## Steps

1. Write the failing tests in `tests/test_verification_day.py`.
2. `shop/coverage.py`: one function gives the first day a job can use a source's parts. The line's covered date, and so the job's start, ship date, verdict, late-delivery warnings and what-if, all follow from it.
3. `shop/api.py`: describe the two dates in the schema. No field changes its name or type.
4. `frontend/src/screens/nextStep.ts`: a late job's next step says from which day its last part can be used.
5. Update the earlier tests whose dates wait for a delivery, working out each new date by hand from the spec.
6. README, role guides, assumptions, limitations, traceability and screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 4 | `tests/test_verification_day.py` |
| 5 | `tests/test_verification_day.py`, `tests/test_seed_data.py`, `frontend/e2e/timeline.spec.ts` |
| 6 | `tests/test_verification_day.py`, `tests/test_delivery_updates.py`, `tests/test_whatif.py` |
| 7 | `tests/test_seed_data.py` |
| 8 | `frontend/src/screens/nextStep.test.ts` |
