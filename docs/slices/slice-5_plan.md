# Slice 5 plan: screens for each role

Spec: `docs/slices/slice-5_spec.md`. Decisions relied on: D-051, D-056, D-059, D-063 to D-076.

## Steps

1. Write the design direction (`docs/design_direction.md`) and reference it from `CLAUDE.md`.
2. Back end, tests first: the session endpoint (`shop/session.py` view, route `api/session/`), the `add_user` command, and the demo data builder with a test of each job's verdict. Regenerate `openapi.yaml`.
3. Front end scaffold in `frontend/`: Vite, React, TypeScript, React Router, `openapi-fetch`; generated types in `src/api/schema.d.ts`; exact versions and a committed lock file.
4. Shared pieces, tests first: status badge, async states, keyboard table, dialog, session and "as of" context, the API client with CSRF.
5. The screens one at a time, in this order: sign-in, release board, job screen, substitution reviews, shortages, data problems, receiving, backlog, rules. Each with loading, empty and error states.
6. Playwright walk-through of the task scripts with click counting and an axe check per screen; a setup script that builds the demo database and users.
7. Screenshots at 1920 × 1080 and 1366 × 768 into `docs/screenshots/`, with a README.
8. Mutation-check the front end, run the app and look at it, update README and CI (a front-end job).

## Files

- New: `shop/session.py`, `shop/management/commands/add_user.py`, `tests/demo_shop.py`, `tests/test_session.py`, `tests/test_add_user.py`, `tests/test_demo_shop.py`, `docs/design_direction.md`, `docs/screenshots/`, `frontend/` (app, tests, walk-through), `frontend/e2e/prepare_db.py`.
- Changed: `config/settings.py` (`JRG_DATABASE` lets the walk-through use its own database file), `config/urls.py`, `openapi.yaml`, `CLAUDE.md` (design direction reference), `README.md`, `docs/decisions.md`, `.gitignore`, `.github/workflows/checks.yml`.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1–3 | `tests/test_session.py` |
| 4 | `tests/test_add_user.py` |
| 5 | `tests/test_demo_shop.py` |
| 6 | `frontend/src/api/schema.test.ts` |
| 6 (messages) | `frontend/src/api/client.test.ts` |
| 7 | `frontend/src/components/StatusBadge.test.tsx` |
| 8 | `frontend/src/screens/screens.test.tsx`; rules 4 and 5 and the gathering helpers in `frontend/src/screens/logic.test.ts`; role-gated controls in `frontend/src/screens/roles.test.tsx` |
| 9 | `frontend/src/components/DataTable.test.tsx` |
| 10 | `frontend/src/components/ConfirmDialog.test.tsx` |
| 11 | `frontend/src/App.test.tsx` |
| 12 | `frontend/e2e/tasks.spec.ts` (screenshots: `frontend/e2e/screenshots.spec.ts`) |
| 13 | `tests/test_schema.py` (existing) |

## Departures from the plan

- The front-end component tests were written after the first version of each screen, not before. To make up for it, every front-end check was mutation-tested: 30 deliberate breaks, one at a time, each caught by a component test, and a missing CSRF header caught by the walk-through. Two breaks first survived; one exposed a redundant check (removed), the other an untested message path (test added). Role-gated controls had no test until then; `roles.test.tsx` was added.
- J-84 in the demo data first had only its control-circuit part, so it also failed R-01. It now has the same power-circuit parts as J-81, so a shortage is its only problem.
- The release board lists every reason, not only the first, so "Short 1 of PB-1." is visible without a click (PS-3). Spec rule 4 was changed to match.
- The accessibility check found buttons whose accessible name did not contain their visible text; fixed.
- TypeScript 5.9 instead of 7.0, because the type generator needs 5 (D-075).
