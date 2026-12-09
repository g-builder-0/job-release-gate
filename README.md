# Job Release Gate

## What 'release' means here

Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.

## What this is

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop. Slice 0 is project setup only: there are no jobs, rules, or screens yet.

**All data is synthetic.** Any jobs, parts, customers, and ratings in this project are invented. No real ERP or other outside service is called.

## Set up

Requires Python 3.13. Commands are for Windows PowerShell, run from the project folder.

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Test and lint

```powershell
.venv\Scripts\python.exe -m pytest
```

```powershell
.venv\Scripts\python.exe -m ruff check .
```

GitHub runs the same checks on every push (`.github/workflows/checks.yml`): the tests, ruff, a check for missing migrations, and schema generation. Each pull request shows the result.

## Run

```powershell
.venv\Scripts\python.exe manage.py runserver
```

The only endpoint so far is the OpenAPI schema, at http://127.0.0.1:8000/api/schema/. Django warns about unapplied migrations; nothing uses the database yet.

## Regenerate the OpenAPI schema

Run this after any API change and commit the result. A test fails if `openapi.yaml` is out of date.

```powershell
.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file openapi.yaml
```

## Known limitations

- Settings are for local development only. The secret key is random on each start unless `DJANGO_SECRET_KEY` is set.
- The git rules in `.claude/settings.json` apply only to Claude Code. They do not protect `main` on GitHub.
- The GitHub checks report a result but do not block a merge: `main` has no branch protection.

## Project documents

- [Decision log](docs/decisions.md)
- [Slice specs and plans](docs/slices/)
- [Intervention log](docs/intervention_log.md)
