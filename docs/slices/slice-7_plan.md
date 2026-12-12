# Slice 7 plan: clearer, better-looking screens

Spec: `slice-7_spec.md`. Decisions relied on: D-069, D-073, D-089 to D-093.

## What was hard to use

- At 1366 pixels wide the top bar took two lines.
- The board opened on a long run of identical "Ready" rows; blocked jobs were below the fold with nothing to say so.
- The board's refresh cleared the table for a moment, losing the reader's place.
- On the job screen, the verdict and its reasons looked much like everything else, and a failed rule sat among the passes.
- Rule numbers and review dates broke across lines.

## Steps

1. Write the tests for cases 1 to 9 and see them fail.
2. Change the frame, the board, the backlog, the job and the request screens.
3. Rewrite the styles and update `docs/design_direction.md`.
4. Compare every screen before and after on the seed data.
5. Retake the screenshots and record the demonstration again.

## Files

- New: `frontend/src/components/VerdictFilter.tsx`, `frontend/src/screens/polish.test.tsx`.
- Changed: `frontend/src/` (frame, styles, loading, board, backlog, job, request, rules and sign-in screens), `frontend/index.html`, `frontend/e2e/tasks.spec.ts`, `docs/design_direction.md`, `docs/limitations.md`, `docs/role_guides.md`, `README.md`, `docs/decisions.md`, `docs/screenshots/`, `docs/demo/`.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 to 8 | `frontend/src/screens/polish.test.tsx` |
| 9, 10 | `frontend/e2e/tasks.spec.ts` |

## Results and departures

- Every screen was compared before and after on the seed data at 1366 × 768, and on the demo data at 1920 × 1080 and in full screen.
- The Approve column on the Rules screen now appears only when a rule is waiting for review.
- Breaking the code on purpose, one change at a time, failed a test in all eight places tried: keeping and clearing rows on reload, the filter, the filter and its controls in full screen, the backlog links, the rule order and the role names.
- The demonstration was recorded again (2 minutes 12 seconds). Still frames were looked at, not the whole video.
