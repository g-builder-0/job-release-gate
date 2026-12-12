# Slice 6 plan: documentation and demonstration

Spec: `slice-6_spec.md`. Decisions relied on: D-061, D-074, D-079 to D-088.

## Steps

1. Write the tests for cases 1 to 3 and the demonstration script for case 4, and see them fail.
2. Let `frontend/e2e/prepare_db.py` build its throwaway database from the seed data (`--seed`).
3. Write the demonstration as one Playwright script that runs fast as a check and slowly, with captions, as a recording.
4. Write the role guides, traceability table, assumptions and limitations. Move the long limitations list out of the README and keep the main ones there.
5. Reorder the README's setup so the database is created and filled before the app is started.
6. Follow the README on an empty database. Watch the recording.
7. Give a fresh reader only the documents and ask the four questions in the definition of done.

## Files

- New: `docs/role_guides.md`, `docs/traceability.md`, `docs/assumptions.md`, `docs/limitations.md`, `docs/demo/`, `tests/test_docs.py`, `frontend/e2e/demo.spec.ts`, `frontend/playwright.demo.config.ts`.
- Changed: `README.md`, `docs/decisions.md`, `frontend/e2e/prepare_db.py`, `frontend/package.json`, `.github/workflows/checks.yml`.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 | `test_docs.py::test_relative_links_resolve` |
| 2 | `test_docs.py::test_traceability_matches_the_rules`, `test_tests_named_in_traceability_exist` |
| 3 | `test_docs.py::test_role_guides_cover_every_role` |
| 4 | `frontend/e2e/demo.spec.ts` (`npm.cmd run demo:check`) |
| 5, 6 | By hand |

## Results and departures

- Case 5: the recording is 2 minutes 12 seconds. The caption saying that everything is simulated is the second one, about 12 seconds in. Still frames were looked at, not the whole video.
- Case 6: followed in a clean copy of the project with a new virtual environment and an empty database. The servers used other ports, because the usual ones were in use, and the password was supplied without typing. The result was the seed data on screen.
- The browser tests were run in a copy of the project, because Vite allows one server per project folder and one was already running.
- Step 7: a fresh agent session, given the documents, answered all four questions, then checked the documents against the code and reported 16 points. Nearly all led to a correction. The main ones: an engineer's exercise that could not be done on the seed data, "every change is recorded" when imports are not, and a full-screen board without the synthetic-data notice, which was fixed in the app (D-089).
- Writing the role guides showed that one person with two roles can approve their own request (D-088).
