# Job Release Gate

## What 'release' means here

Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.

## What this is

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop. So far it stores ERP-shaped records (components, assembly families, jobs, revisions, bills of materials, routings, stock, purchase-order lines, receipts, and approved alternates) and loads them from CSV or JSON files. It works out whether each job's parts can be covered, from what, and by when, and from that the job's earliest ship date. It checks each job against nine compliance rules, starting with the short-circuit current rating, and gives each job a release verdict. Buyers can propose substitute parts, engineers approve or reject them, and every change is recorded in an audit trail. There are no screens yet.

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

The OpenAPI schema is at http://127.0.0.1:8000/api/schema/. The other endpoints need a signed-in user.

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

## Supply coverage

For an evaluation date (`as_of`, `YYYY-MM-DD`, today if left out), jobs claim parts in priority order: stock first, then open purchase-order lines from the earliest promise date, then pending receipts. Each job gets a status: `on_time`, `at_risk` (ship date after the promised date), `needs_review` (it relies on an unverified receipt or an overdue purchase order, or has no bill of materials or routing), or `short`. Dates count working days, Monday to Friday, at `SHOP_HOURS_PER_DAY` (8) hours a day. The rules and worked examples are in [the Slice 2 spec](docs/slices/slice-2_spec.md).

- `GET /api/coverage/?as_of=...`: every job, in allocation order, line by line with the source of each part.
- `GET /api/jobs/<job_number>/coverage/?as_of=...`: one job.
- `GET /api/shortages/?as_of=...`: the buyer's shortage list, one entry per part, most urgent first.

## Compliance rules

Each job's power circuit at its revision is checked against the rules in `shop/rules.json`: weakest-link short-circuit current rating (R-01), unmarked ratings (R-02), meets the required rating (R-03), UL Listed or Recognized (R-04), the family's rating envelope (R-05), verified receipts (R-06), revision agreement (R-07), tested combinations (R-08) and substituted protective devices (R-09). Each rule gives `pass`, `fail`, `needs_review` or `not_applicable` with its reasons, and a job is `fail` if any rule fails, otherwise `needs_review` if any rule needs review, otherwise `pass`. The rules and worked examples, starting with Tennant's (Machine Design, 2006), are in [the Slice 3 spec](docs/slices/slice-3_spec.md).

Every rule records its source, who proposed it, its reviewer and its status. A rule that has not been reviewed can fail a job or send it for review, but never pass it. Graham reviewed R-01 to R-08 on 2026-12-11 (D-049). R-09 starts unreviewed. A user with the `rule_approver` role can approve a rule in the app (`POST /api/rules/<id>/approve/`); the approval covers the rule's exact wording, so a later change to the statement voids it. A component flagged `combination_rated` (a current-limiting device or one of a series-rated pair) sends the job to an engineer; the components import accepts it as an optional column.

- `GET /api/compliance/?as_of=...`: every job, rule by rule.
- `GET /api/jobs/<job_number>/compliance/?as_of=...`: one job.
- `GET /api/rules/`: the rule records.

## Roles

Any signed-in user can read. Changes need a role: `buyer`, `planner` or `production_supervisor` requests substitutions, `engineer` approves or rejects them, and `rule_approver` approves rules. The other roles (`data_technician`, `warehouse`) have no changes to make yet. Give or remove a role with:

```powershell
.venv\Scripts\python.exe manage.py assign_role <username> <role>
```

Add `--remove` to take it away.

## Substitutions and the release verdict

A buyer, planner or production supervisor proposes a substitute part for one bill of materials line, with a reason. The request shows the job's verdict before and after the change. An engineer approves or rejects it, with a reason. Approval is refused if the substitute would make the job fail a compliance rule. An approved substitution is a deviation: the ERP records are not edited, but coverage and compliance use the substitute in its place.

Each job's release verdict is `blocked` (a rule fails or a part is short), `needs_review`, `at_risk` (ships after the promised date), `ready_with_deviations` or `ready`, with reasons. Details and worked examples are in [the Slice 4 spec](docs/slices/slice-4_spec.md).

- `GET /api/verdicts/?as_of=...` and `GET /api/jobs/<job_number>/verdict/?as_of=...`.
- `GET /api/substitutions/`, `POST /api/substitutions/?as_of=...`, `GET /api/substitutions/<id>/?as_of=...`.
- `POST /api/substitutions/<id>/approve/` and `/reject/`, each with a `reason`.
- `GET /api/audit/`: every change, with who and when.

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
- Coverage is worked out on each request and not stored, and every request evaluates all jobs.
- Every stored job competes for parts; there is no job status yet to leave out finished or cancelled jobs.
- The shop calendar has no holidays, and every working day has the same hours. Work-center capacity is not considered.
- A part with no supply gets no date. Its lead time is shown but not used to forecast one.
- The compliance rules are a deliberate simplification of the real short-circuit current rating analysis. They support decisions and are not a UL compliance determination.
- Voltage is not part of the rating calculation, and the envelope check cannot test current, because jobs have no current field.
- Tested combinations (current-limiting devices and series-rated pairs) are only flagged for an engineer; their rating is not worked out.
- Outside the family's envelope always fails: a tested design that would allow it is not recorded.
- Rules are reviewed by editing `shop/rules.json` in a pull request. Rule sources name the decision behind each rule; published citations are added on review.
- Compliance is worked out on each request and not stored.
- Release verdicts are worked out on each request and not stored, so a past verdict cannot be looked up later; the audit trail records the changes behind it.
- A substitution request cannot be withdrawn, and an approved substitution or an in-app rule approval cannot be revoked in the app. The approved-alternates table is changed only by import.
- An approved substitution is not sent back to the ERP. Pick lists, travelers and inventory in the ERP still show the original part, so someone must enter the deviation there or tell the floor.
- Roles are assigned with a management command; there is no sign-in screen or user management yet.
- Audit records are protected from edits and deletes made through the application, not from direct changes to the database.

## Project documents

- [Decision log](docs/decisions.md)
- [Slice specs and plans](docs/slices/)
- [Intervention log](docs/intervention_log.md)
