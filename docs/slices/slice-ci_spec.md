# Slice CI spec: run the checks on GitHub

**Status:** In progress

## Goal

Run the project's definition-of-done checks on GitHub for every push, so each pull request shows whether they pass. The checks are the same ones run by hand: tests, lint, the missing-migration check, and schema generation.

## In scope

- One GitHub Actions workflow, `.github/workflows/checks.yml`, run on every push to any branch and by hand.
- Python and action versions pinned exactly (D-022).

## Out of scope

- Branch protection or required checks on `main`. Those are GitHub settings that only Graham can change.
- Deployment of any kind. The tool never ships, deploys, or publishes anything.

## Worked examples

None. Nothing is computed.

## Cases

1. On a push of the current code, every step of the workflow passes.
2. On a push with a deliberate lint error, the workflow fails at the lint step.
3. On a push with a deliberate test failure, the workflow fails at the test step.

## Definition of done

Cases 1 to 3 are seen on GitHub, and the deliberate breaks are reverted, with the last run passing.
