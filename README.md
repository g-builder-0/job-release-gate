# Job Release Gate

## What 'release' means here

Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.

## What this is

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop. So far it stores ERP-shaped records (components, assembly families, jobs, revisions, bills of materials, routings, stock, purchase-order lines, receipts, and approved alternates) and loads them from CSV or JSON files. It works out whether each job's parts can be covered, from what, and by when, and from that the job's earliest ship date. It checks each job against nine compliance rules, starting with the short-circuit current rating, and gives each job a release verdict. Buyers can propose substitute parts, engineers approve or reject them, and every change is recorded in an audit trail. Each role has a screen built around the question that person asks every day.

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

GitHub runs the same checks on every push (`.github/workflows/checks.yml`): the tests, ruff, a check for missing migrations, and schema generation, and for the screens the type check, the component tests and the browser walk-through. Each pull request shows the result.

## Run

```powershell
.venv\Scripts\python.exe manage.py runserver
```

Create the database first:

```powershell
.venv\Scripts\python.exe manage.py migrate
```

The OpenAPI schema is at http://127.0.0.1:8000/api/schema/. The other endpoints need a signed-in user.

## Screens

The screens are a React and TypeScript app in `frontend/` (D-063). Its API types are generated from `openapi.yaml`, so field names cannot drift from the API. Every screen follows [the design direction](docs/design_direction.md) and says "All data is synthetic." Pictures of each screen at 1920 × 1080 and 1366 × 768 are in [docs/screenshots](docs/screenshots/README.md).

| Screen | For | Answers |
|--------|-----|---------|
| Data problems | Data technician | What is wrong with the job data before release? |
| Shortages | Buyer | Which shortages are doing the most damage? |
| Substitution reviews | Engineer | Is each proposed substitute acceptable? Approve or reject with a reason. |
| Release board | Production supervisor | Which jobs can start production? Shows full screen on a shop-floor display. |
| Receiving | Warehouse | What is arriving, and which jobs are waiting for it? |
| Backlog | Planner | How healthy is the backlog? |
| Rules | Rule approver | Which compliance rules are reviewed? Approve an unreviewed rule. |
| Job | Everyone | Can this job be released, and if not, why not? Propose a substitute for a line. |

Each user lands on the screen for their first role, and can open every screen. Buttons that change something appear only for the roles allowed to use them; the server checks again. The "As of" date in the top bar sets the evaluation date for every screen.

Requires Node.js 26. Install once:

```powershell
cd frontend; npm.cmd ci
```

Add a user who signs in with a password (asked for at the prompt), with roles:

```powershell
.venv\Scripts\python.exe manage.py add_user buyer-1 --role buyer
```

Run Django, then, in a second terminal, the screens; open http://localhost:5173. The screens' server passes `/api` to Django on port 8000.

```powershell
.venv\Scripts\python.exe manage.py runserver
```

```powershell
cd frontend; npm.cmd run dev
```

### Front-end checks

Run from `frontend/`:

```powershell
npm.cmd run typecheck
```

```powershell
npm.cmd test
```

The browser walk-through runs every task script in [the Slice 5 spec](docs/slices/slice-5_spec.md) as each role, counts clicks against each task's budget, and checks each screen for accessibility problems. It builds its own throwaway database of synthetic demo data (`tests/demo_shop.py`) and starts both servers itself. The first time, install its browser with `npx playwright install chromium`.

```powershell
npm.cmd run e2e
```

After changing the API, regenerate the schema (below) and then the front end's types; a test fails if they are out of date:

```powershell
npm.cmd run gen:api
```

To retake the screenshots: `npm.cmd run screenshots`.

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

### The fictional shop's seed data

`seed_data/synthetic_shop/` holds a synthetic shop of 43 jobs, built around the evaluation date 2027-01-04. Jobs J-101 to J-120 each show one situation, and J-201 to J-225 are ordinary jobs that are ready. The situations and their verdicts are listed in [the Slice 1 plan](docs/slices/slice-1_plan.md). Load it with:

```powershell
.venv\Scripts\python.exe manage.py seed_shop seed_data\synthetic_shop
```

Open the screens with `?as_of=2027-01-04`, or set that date in the top bar; on other dates the verdicts differ. `seed_data/synthetic_bad_rows/` holds two rows the import must reject, so loading it after the shop ends with an error on purpose.

Every customer, part and job is invented. The values taken from standards were supplied by Graham: the family envelopes (UL 508A 1.1; UL 891 1.1.1 and 1.1.4) and two default ratings (UL 508A Table SB4.1). The other part ratings reuse the Slice 3 worked example's values.

## Supply coverage

For an evaluation date (`as_of`, `YYYY-MM-DD`, today if left out), jobs claim parts in priority order: stock first, then open purchase-order lines from the earliest promise date, then pending receipts. Each job gets a status: `on_time`, `at_risk` (ship date after the promised date), `needs_review` (it relies on an unverified receipt or an overdue purchase order, or has no bill of materials or routing), or `short`. Dates count working days, Monday to Friday, at `SHOP_HOURS_PER_DAY` (8) hours a day. The rules and worked examples are in [the Slice 2 spec](docs/slices/slice-2_spec.md).

- `GET /api/coverage/?as_of=...`: every job, in allocation order, line by line with the source of each part.
- `GET /api/jobs/<job_number>/coverage/?as_of=...`: one job.
- `GET /api/shortages/?as_of=...`: the buyer's shortage list, one entry per part, most urgent first.

## Compliance rules

Each job's power circuit at its revision is checked against the rules in `shop/rules.json`: weakest-link short-circuit current rating (R-01), unmarked ratings (R-02), meets the required rating (R-03), UL Listed or Recognized (R-04), the family's rating envelope (R-05), verified receipts (R-06), revision agreement (R-07), tested combinations (R-08) and substituted protective devices (R-09). Each rule gives `pass`, `fail`, `needs_review` or `not_applicable` with its reasons, and a job is `fail` if any rule fails, otherwise `needs_review` if any rule needs review, otherwise `pass`. The rules and worked examples, starting with Tennant's (Machine Design, 2006), are in [the Slice 3 spec](docs/slices/slice-3_spec.md).

Every rule records its source, who proposed it, its reviewer and its status. A rule that has not been reviewed can fail a job or send it for review, but never pass it. Graham reviewed R-01 to R-08 (D-049) and R-09 (D-077) on 2026-12-11. A user with the `rule_approver` role can approve a rule in the app (`POST /api/rules/<id>/approve/`); the approval covers the rule's exact wording, so a later change to the statement voids it. A component flagged `combination_rated` (a current-limiting device or one of a series-rated pair) sends the job to an engineer; the components import accepts it as an optional column.

- `GET /api/compliance/?as_of=...`: every job, rule by rule.
- `GET /api/jobs/<job_number>/compliance/?as_of=...`: one job.
- `GET /api/rules/`: the rule records.

## Roles

Any signed-in user can read. Sign in at `/api/session/` (the screens do this for you). Changes need a role: `buyer`, `planner` or `production_supervisor` requests substitutions, `engineer` approves or rejects them, and `rule_approver` approves rules. The other roles (`data_technician`, `warehouse`) have no changes to make yet. Give or remove a role with:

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
- The seed data holds only ERP records. Substitutions are requested and approved in the app, so J-116 starts blocked and becomes ready with deviations once its alternate is approved.
- The seed data leaves each part's voltage and current ratings empty; no rule reads them.
- Only two default ratings from UL 508A Table SB4.1 are used, each stored on its part. The app does not hold the table or apply defaults itself.
- The app does not check work-center names against a list, and does not record the conditions of use of a UL Recognized part.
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
- Users and roles are added with management commands; there is no user management screen, and no way to change a password in the app.
- The screens run only on the Vite development server in front of Django's development server. Django does not serve the built screens, and nothing is set up for deployment.
- The warehouse screen is read-only: receipt verification is still recorded in the ERP and imported. Labels are not modeled, so the data technician's screen does not list them.
- The receiving and shortage screens list only the purchase-order lines and receipts that some job is counting on, as worked out by coverage. Open lines no job needs do not appear.
- The data problems screen treats R-02 and R-07, and a missing bill of materials or routing, as data problems; that list is set in the front end.
- The demo data for the walk-through is built from the Slice 3 and 4 worked examples; it is not the shop's seed data.
- The screens are designed for a wide monitor and a full-screen display; they are not laid out for phones. At 1366 pixels wide the top bar takes two lines.
- Recorded times and in-app rule review dates are in UTC, so something done in the evening in the United States can show the next day's date.
- Audit records are protected from edits and deletes made through the application, not from direct changes to the database.

## Project documents

- [Decision log](docs/decisions.md)
- [Slice specs and plans](docs/slices/)
- [Intervention log](docs/intervention_log.md)
