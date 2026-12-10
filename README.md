# Job Release Gate

## What 'release' means here

Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.

## What this is

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop. So far it stores ERP-shaped records (components, assembly families, jobs, revisions, bills of materials, routings, stock, purchase-order lines, receipts, and approved alternates) and loads them from CSV or JSON files. There are no readiness rules or screens yet.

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

Create the database first:

```powershell
.venv\Scripts\python.exe manage.py migrate
```

The only endpoint so far is the OpenAPI schema, at http://127.0.0.1:8000/api/schema/.

## Import ERP-shaped records

The tool reads ERP data through one import adapter (`shop/importers.py`). Each file holds one entity, as CSV with a header row or JSON as a list of objects. Importing the same file again changes nothing. A bad row is rejected with its row number and reason, and the other rows still load. Row numbers match a spreadsheet: in CSV the header is row 1; in JSON the first object is row 1.

Entities, in the order they must be loaded: `families`, `components`, `jobs`, `revisions`, `bom_lines`, `routing_steps`, `stock`, `po_lines`, `receipts`, `alternates`. The column names are the field names in `shop/importers.py`.

```powershell
.venv\Scripts\python.exe manage.py import_erp components path\to\components.csv
```

To load a whole folder, with files named `<entity>.csv` or `<entity>.json`:

```powershell
.venv\Scripts\python.exe manage.py seed_shop path\to\folder
```

Both commands print a count per entity and exit with an error if any row was rejected.

## Regenerate the OpenAPI schema

Run this after any API change and commit the result. A test fails if `openapi.yaml` is out of date.

```powershell
.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file openapi.yaml
```

## Known limitations

- Settings are for local development only. The secret key is random on each start unless `DJANGO_SECRET_KEY` is set.
- The git rules in `.claude/settings.json` apply only to Claude Code. They do not protect `main` on GitHub.
- There is no seed data for the fictional shop yet. It will be written from Graham's seed-data specification.
- Assembly family rating envelopes are empty, and no default ratings exist. Those values come from the standards and will be entered by Graham.
- A row that refers to a record rejected earlier in the same load is rejected too, so one bad job can reject its revisions, bill of materials lines, and routing steps.
- Importing never deletes: a record missing from a later file stays in the database.
- The GitHub checks report a result but do not block a merge: `main` has no branch protection.

## Project documents

- [Decision log](docs/decisions.md)
- [Slice specs and plans](docs/slices/)
- [Intervention log](docs/intervention_log.md)
