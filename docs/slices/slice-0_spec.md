# Slice 0 spec: project setup

**Status:** Done

## Goal

Set up a Django REST Framework project for a UL 508A / UL 891 manufacturing shop that later slices can build on. Tests, linting, and OpenAPI schema generation each run with one command, and the project's rules and vocabulary are written down before any domain code exists.

## In scope

- Project rules, commands, conventions, and glossary in `CLAUDE.md`.
- Enforced git rules in `.claude/settings.json`.
- Decision log, empty intervention log template, and README.
- An empty Django project with drf-spectacular, pytest, and ruff, with pinned dependencies.
- A committed OpenAPI schema with a test that fails when it is out of date.

## Out of scope

- `docs/domain_primer.md` and the seed-data specification. Graham writes both.
- Domain models, import adapter, rules engine, and roles (later slices).
- Any front end (Slice 5).
- Any value that comes from a standard.

## Worked examples

None. This slice computes nothing, so there are no domain values to expect.

## Cases

1. The committed `openapi.yaml` matches the schema generated from the code, and the schema is valid with no warnings.
2. `GET /api/schema/` serves the schema.
3. `README.md`, the `CLAUDE.md` glossary, and the API description all carry the same definition of "release".

## Definition of done

- `python -m pytest` passes.
- `python -m ruff check .` passes.
- The schema generation command succeeds.
- No virtual environment, IDE folder, `.env` file, or database is committed.
