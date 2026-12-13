# Slice 9 plan: screens that show what to do next

Spec: `slice-9_spec.md`. Decisions relied on: D-054, D-059, D-076, D-093, D-094, D-097 to D-102.

## Steps

1. Write the server tests for cases 1 to 3 and see them fail, then add `part_problems` and `approval_refused_because`.
2. Write the screen tests for cases 4 to 12 and see them fail, then change the screens.
3. Change the browser tasks, the demonstration and the screenshots script to match.
4. Break the code on purpose, one change at a time.
5. Look at every changed screen, retake the screenshots and record the demonstration again.

## Files

- New: `frontend/src/waiting.tsx`, `frontend/src/components/PartProblems.tsx`, `frontend/src/screens/nextStep.ts`, and the tests below.
- Changed: `shop/compliance.py`, `shop/workflow.py`, `shop/api.py`, `openapi.yaml`, and in `frontend/`: the frame, the job, request and rules screens, the table, the styles, the generated types, three older test files and the browser scripts. The documents that describe these screens.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 to 3 | `tests/test_part_problems.py` |
| 4, 6 to 12 | `frontend/src/screens/guided.test.tsx` |
| 5 | `frontend/src/screens/nextStep.test.ts` |
| 13 | `frontend/e2e/tasks.spec.ts` |

## Results and departures

- The plan given to Graham said the approval warning needed no server change. It needed one small field (D-101).
- Task E-3 in the Slice 5 spec says "try to approve OL-5 and see why it is refused". The reason now shows before anyone tries, so the task takes 2 clicks instead of 3.
- 30 deliberate breaks: 28 were caught at once. Two survived (an on-time purchase order named as overdue, and a second substitute offered on a line that already has one); each now has a test that catches it.
