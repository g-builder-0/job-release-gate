# Slice 0 plan: project setup

Spec: [slice-0_spec.md](slice-0_spec.md)

## Steps

1. Write the spec and this plan.
2. Add `.claude/settings.json` and check its branch guard by running it.
3. Extend `CLAUDE.md`; add the decision log, intervention log template, and README.
4. Pin and install dependencies; write the lock file.
5. Write the tests and see them fail.
6. Add the Django project and generate `openapi.yaml`.
7. Break the schema and the wording on purpose to confirm the tests fail.
8. Run all checks, push the branch, and repeat the checks in a fresh clone.

## Files

- Created: `.claude/settings.json`, `README.md`, `docs/decisions.md`, `docs/intervention_log.md`, `docs/slices/slice-0_spec.md`, `docs/slices/slice-0_plan.md`, `requirements.in`, `requirements.txt`, `pyproject.toml`, `manage.py`, `config/__init__.py`, `config/settings.py`, `config/urls.py`, `openapi.yaml`, `tests/test_schema.py`, `tests/test_release_wording.py`
- Changed: `CLAUDE.md`

## Tests

| Spec case | Test |
|-----------|------|
| 1 | `tests/test_schema.py::test_committed_schema_is_up_to_date` |
| 2 | `tests/test_schema.py::test_schema_is_served` |
| 3 | `tests/test_release_wording.py::test_release_definition_is_the_same_everywhere` |

## Decisions relied on

D-001 to D-010 in [decisions.md](../decisions.md).

## Departures from the plan

Added `.gitattributes` (D-010) after the fresh clone showed `openapi.yaml` as modified when it had not changed.
