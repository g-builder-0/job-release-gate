# Slice 8 plan: no self-approval

Spec: `slice-8_spec.md`. Decisions relied on: D-054, D-059, D-094, D-095.

## Steps

1. Write the tests and see cases 1 and 4 fail.
2. Refuse the approval in `shop/workflow.py`; explain it on the request screen.
3. Change every document that said self-approval was possible, and the README's setup so that it creates two users.

## Files

- Changed: `shop/workflow.py`, `frontend/src/screens/Review.tsx`, `tests/test_roles.py`, `frontend/src/screens/roles.test.tsx`, `README.md`, and in `docs/`: `decisions.md`, `limitations.md`, `assumptions.md`, `role_guides.md`, `traceability.md`, `demo/README.md`.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 to 3 | `tests/test_roles.py` |
| 4, 5 | `frontend/src/screens/roles.test.tsx` |
