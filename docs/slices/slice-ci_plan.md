# Slice CI plan: run the checks on GitHub

Spec: `slice-ci_spec.md`. Decisions relied on: D-001, D-022, D-023.

## Steps

1. Branch `slice-ci` from `main`.
2. Add `.github/workflows/checks.yml`: checkout, Python 3.13.1, install the lock file, then test, lint, migration check, and schema generation.
3. Push and read the run (case 1).
4. Push a commit with a lint error and a failing test, read the run (cases 2 and 3), then revert it in a new commit and read the passing run.
5. Update the README and the decision log, and set the spec status.

## Files

- New: `.github/workflows/checks.yml`, this plan, the spec.
- Changed: `README.md`, `docs/decisions.md`.

## Tests mapped to cases

The cases are checked by reading the GitHub Actions runs (`gh run list`, `gh run view`), not by pytest.

## Departures from the plan

- The first run failed at Python setup: 3.13.1 has no build for `ubuntu-latest` (Ubuntu 26.04). The runner is now pinned to `ubuntu-24.04` (D-023).
- Cases 2 and 3 were checked with a temporary file, `tests/test_ci_break.py`, pushed first with an unused import (the run failed at Lint) and then with a failing assertion (the run failed at Test), then deleted.
