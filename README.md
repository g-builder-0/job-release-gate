# Job Release Gate

## What 'release' means here

Release means clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a consumer device. The tool never ships, deploys, or publishes anything.

## What this is

A pre-production readiness check for a UL 508A / UL 891 manufacturing shop. It answers one question about each job: **can this customer order start production?**

It reads records shaped like those in an ERP (the shop's business system), works out whether the parts will arrive in time, and checks the design against nine compliance rules, starting with the short-circuit current rating. Each job gets a verdict (ready, ready with deviations, at risk, needs review or blocked) and the reasons for it. When a part is short, a buyer can propose a substitute and an engineer approves or rejects it. A substitute that would break a rule cannot be approved, and every change made in the app is recorded.

**All data is synthetic.** Every job, part and customer in this project is invented. Part ratings come from a published example and two default values in UL 508A, not from real products. No real ERP or other outside service is called. This is decision support, not a UL compliance determination.

[**Watch the demonstration**](docs/demo/README.md) (about two minutes): a blocked job becomes ready through a substitution, and a bad substitute is stopped.

![The release board: jobs listed with their verdict and the reason for it](docs/screenshots/release-board-1366.png)

*The release board with the small data set used by the browser tests. The steps below load a larger one.*

| To find out | Read |
|-------------|------|
| What the terms mean | [Glossary](CLAUDE.md#glossary) |
| How each person would use it | [Role guides](docs/role_guides.md) |
| Why it was built this way, and what was rejected | [Decision log](docs/decisions.md) |
| Where each rule comes from, and which test proves it | [Traceability](docs/traceability.md) |
| What is simulated, simplified or missing | [Limitations](docs/limitations.md) |
| What is assumed about the shop | [Assumptions](docs/assumptions.md) |
| How it was built | [How this was built with agents](#how-this-was-built-with-agents) |

## Run it

Requires Python 3.13 and Node.js 26. Commands are for Windows PowerShell, run one at a time from the project folder.

1. Install:

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
npm.cmd ci --prefix frontend
```

2. Create the database, then load the synthetic shop into it:

```powershell
.venv\Scripts\python.exe manage.py migrate
```

```powershell
.venv\Scripts\python.exe manage.py seed_shop seed_data\synthetic_shop
```

3. Add two users to sign in with. Each command asks for a password:

```powershell
.venv\Scripts\python.exe manage.py add_user demo-1 --role production_supervisor --role buyer
```

```powershell
.venv\Scripts\python.exe manage.py add_user demo-2 --role engineer
```

The second is an engineer, because nobody can approve a substitute they proposed.

4. Start Django, and leave it running:

```powershell
.venv\Scripts\python.exe manage.py runserver
```

5. Start the screens in a second terminal. They pass `/api` to Django on port 8000:

```powershell
npm.cmd run dev --prefix frontend
```

6. Open http://localhost:5173/signin?as_of=2027-01-04 and sign in as `demo-1`. The seed data is built around that date; on other dates the verdicts differ. This user lands on Shortages; choose **Release board** in the sidebar to see every job.

The OpenAPI schema is at http://127.0.0.1:8000/api/schema/. The other endpoints need a signed-in user.

## Screens

The screens are a React and TypeScript app in `frontend/` (D-063). Its API types are generated from `openapi.yaml`, so field names cannot drift from the API. Every screen follows [the design direction](docs/design_direction.md) and says "All data is synthetic." Pictures of each screen at 1920 × 1080 and 1366 × 768 are in [docs/screenshots](docs/screenshots/README.md).

| Screen | For | Answers |
|--------|-----|---------|
| Data problems | Data technician | What is wrong with the job data before release? |
| Shortages | Buyer | Which shortages are doing the most damage? |
| Delivery updates | Buyer | What have suppliers and carriers told us, and which jobs did it change? Try a failed message again on its row. |
| Substitution reviews | Engineer | Is each proposed substitute acceptable? Approve or reject with a reason, or confirm a part the ERP has changed since. |
| Release board | Production supervisor | Which jobs can start production? Shows full screen on a shop-floor display. |
| Work centers | Production supervisor | Is any work running over, and are the capacity numbers behind the ship dates still right? Set how long a step that ran over still needs. |
| Receiving | Warehouse | What is arriving, and which jobs are waiting for it? |
| Backlog | Planner | How healthy is the backlog? |
| Delivery timeline | Planner | How late can each delivery be before a job misses its promised date? |
| Rules | Rule approver | Which compliance rules are reviewed? Approve an unreviewed rule. |
| Job | Everyone | Can this job be released, and if not, why not? Names the next step, labels the part that causes the problem, and lets you propose a substitute for a line. |

Each user lands on the screen for their role and can open every screen. With several roles, the first of these decides: data technician, buyer, engineer, production supervisor, warehouse, planner, rule approver. Buttons that change something appear only for the roles allowed to use them; the server checks again. The "As of" date above each screen sets the evaluation date for every screen. It follows today, also overnight, unless you pick another date; then every screen says it is not showing today and offers "Back to today". A number beside a screen's name in the sidebar is how much is waiting there.

[The role guides](docs/role_guides.md) walk through each one.

## Supply coverage

For an evaluation date (`as_of`, `YYYY-MM-DD`, today if left out), jobs claim parts in priority order: stock first, then open purchase-order lines from the earliest promised date, then lines with no date confirmed by the supplier, then pending receipts. Each job gets a status: `on_time`, `at_risk` (ship date after the promised date), `needs_review` (it relies on an unverified receipt, an overdue purchase order or one with no confirmed date, or has no bill of materials, routing or work-center capacity), or `short`. Parts from a delivery count from the working day after it arrives, which leaves time to verify it ([Slice 27](docs/slices/slice-27_spec.md)). A job's ship date allows for waiting its turn at each work center, as described below. The rules for parts are in [the Slice 2 spec](docs/slices/slice-2_spec.md).

- `GET /api/coverage/?as_of=...`: every job, in allocation order, line by line with the source of each part.
- `GET /api/jobs/<job_number>/coverage/?as_of=...`: one job.
- `GET /api/shortages/?as_of=...`: the buyer's shortage list, one entry per part that a released or open job is short of, with parts short for a released job first. Each job on an entry has a `status`, and `counted` lists the purchase-order lines and pending receipts already claimed for the part (Slice 19). Each entry has an `estimated_arrival`: the as-of date plus the part's lead time. It is an estimate for buyers, not a promise, and never gives a job a date (Slice 16).

## Ship dates and work-center capacity

Each work center has a number of people and the hours each works on each day, sent by the ERP. Jobs take their time there in the order they get parts: released jobs first, then by priority. Each step takes the earliest time that fits, so a less urgent job can fill a gap but never delays a more urgent one. A job that must wait gets a later earliest ship date, which can put it at risk; its promised date never changes. A job with an unfixed compliance problem takes no time from other jobs; its own dates show when it would be done if the problem were fixed today ([Slice 28](docs/slices/slice-28_spec.md)). The dates are estimates, not instructions to the floor.

A released job's work left is its routing hours less the hours the ERP reports as worked. A step that has used all its hours and is not finished is assumed to need one more working day, unless a production supervisor sets a longer time. The tool also compares the capacity numbers and routing hours with the hours really worked over the last 4 weeks, and warns when they are off by 10% or more (`ROUTING_CHECK_PERCENT` and `CAPACITY_CHECK_PERCENT`). The rules and worked examples are in [the Slice 22 spec](docs/slices/slice-22_spec.md), and what the tool assumes about the shop is in [the assumptions register](docs/assumptions.md).

![The Work centers screen: a Wiring step that has run over with a button to set its days, and each work center's people with a warning that Wiring steps took longer than planned](docs/screenshots/work-centers-1366.png)

- `GET /api/work-centers/?as_of=...`: each work center's people, hours and checks, and the steps running over.
- `POST /api/running-over/?as_of=...`: a production supervisor sets how many working days a step still needs.

## Late deliveries

The delivery timeline says how late each delivery can be, in sentences such as "If PO-303 line 1 is 6 or more days late, J-218 will miss its promised date." Choosing a sentence shows that delay on a calendar, with each affected job before and after. Nothing is saved: purchase orders belong to the ERP. The rules and worked examples are in [the Slice 10 spec](docs/slices/slice-10_spec.md).

![The delivery timeline: sentences on the left say how late each delivery can be; the calendar on the right shows PO-303 line 1 arriving 13 days late and two jobs shipping late](docs/screenshots/delivery-timeline-late-1366.png)

- `GET /api/delivery-risks/?as_of=...`: for each delivery and job, the first arrival date that makes the job late.
- `POST /api/what-if/?as_of=...`: which jobs change if one or more deliveries arrive on other dates.

## Live delivery updates

Suppliers and carriers send signed messages to `POST /api/delivery-updates/incoming/`: a purchase-order line has shipped, has a new date, or has arrived. The supplier's latest date takes the place of the ERP promised date at once, so verdicts change without waiting for the next import (D-109); the ERP record is not changed. "Arrived" means the parts are at the dock, not ready for production: the job needs review until receiving verifies them (D-124). A repeated message changes nothing, a message older than one already applied is ignored, and a message that cannot be used is kept as failed, with the reason, for a buyer to try again. The Delivery updates screen shows, with a green check mark, that updates are being received, then each message once, with the jobs it changed; failed ones are marked in red with Try again. No real supplier is connected; the messages are synthetic. The rules are in [the Slice 11 spec](docs/slices/slice-11_spec.md).

![The Delivery updates screen: the connection status, a failed message with Try again, and a new date for PO-303 line 1 that moved J-218 from ready to at risk](docs/screenshots/delivery-updates-1366.png)

To try it, set a secret before starting the server (any long random text; never commit it):

```powershell
$env:JRG_DELIVERY_UPDATE_SECRET = "replace-with-long-random-text"
```

Then, in another PowerShell window with the same variable set, send an update as a supplier would:

```powershell
.venv\Scripts\python.exe manage.py send_delivery_update PO-303 1 new_date 2027-01-22
```

A message is a JSON object with `message_id`, `sender`, `sent_at` (with a time zone), `po_number`, `line_number`, `event` (`shipped`, `new_date` or `arrived`) and `date`. Sign the exact body with HMAC-SHA256 and the secret, and send it as the header `X-Signature: sha256=<hex digest>`.

- `GET /api/delivery-updates/`: the connection status, failed messages and the latest 50 messages.
- `POST /api/delivery-updates/<id>/retry/`: a buyer tries a failed message again.

## Compliance rules

Each job's power circuit at its revision is checked against the rules in `shop/rules.json`: weakest-link short-circuit current rating (R-01), unmarked ratings (R-02), meets the required rating (R-03), UL Listed or Recognized (R-04), the family's rating envelope (R-05), verified receipts (R-06), revision agreement (R-07), tested combinations (R-08) and substituted protective devices (R-09). Each rule gives `pass`, `fail`, `needs_review` or `not_applicable` with its reasons, and a job is `fail` if any rule fails, otherwise `needs_review` if any rule needs review, otherwise `pass`. The rules and worked examples, starting with Tennant's (Machine Design, 2006), are in [the Slice 3 spec](docs/slices/slice-3_spec.md).

Every rule records its source, who proposed it, its reviewer and its status. A rule that has not been reviewed can fail a job or send it for review, but never pass it. Graham reviewed R-01 to R-08 (D-049) and R-09 (D-077) on 2026-12-11. A user with the `rule_approver` role can approve a rule in the app (`POST /api/rules/<id>/approve/`); the approval covers the rule's exact wording, so a later change to the statement voids it. That protection does not cover rules marked reviewed in the file, as all nine are now; a change to one of those is caught only by reviewing the pull request. A component flagged `combination_rated` (a current-limiting device or one of a series-rated pair) sends the job to an engineer; the components import accepts it as an optional column.

- `GET /api/compliance/?as_of=...`: every job, rule by rule.
- `GET /api/jobs/<job_number>/compliance/?as_of=...`: one job. `part_problems` names each part with a problem, for the screens' labels.
- `GET /api/rules/`: the rule records.

## Roles

Any signed-in user can read. Sign in at `/api/session/` (the screens do this for you). Changes need a role: `buyer`, `planner` or `production_supervisor` requests substitutions, `engineer` approves or rejects them, `production_supervisor` sets how long a step that ran over still needs, and `rule_approver` approves rules. The other roles (`data_technician`, `warehouse`) have no changes to make yet. Give or remove a role with:

```powershell
.venv\Scripts\python.exe manage.py assign_role <username> <role>
```

Add `--remove` to take it away.

## Substitutions and the release verdict

A buyer, planner or production supervisor proposes a substitute part for one bill of materials line, with a reason. The request shows the job's verdict before and after the change, and says beforehand if approval would be refused. An engineer approves or rejects it, with a reason. Approval is refused if the job would fail any compliance rule with the substitute in place, even a rule the substitute has nothing to do with. An approved substitution is a deviation: the ERP records are not edited, but coverage and compliance use the substitute in its place.

An approval covers one exact swap. If the ERP later puts a different part on the line, the approval stops applying, the tool uses the ERP's part, and an open job needs review. An engineer then confirms the ERP's part, with a reason, or approves a new substitute; either one retires the old approval for good. The confirmation form warns if the ERP's part is not an approved alternate for the original or has a lower interrupting rating. The rules are in [the Slice 25 spec](docs/slices/slice-25_spec.md).

Each job's release verdict is `blocked` (a rule fails or a part is short), `needs_review`, `at_risk` (ships after the promised date), `ready_with_deviations` or `ready`, with reasons. Details and worked examples are in [the Slice 4 spec](docs/slices/slice-4_spec.md).

- `GET /api/verdicts/?as_of=...` and `GET /api/jobs/<job_number>/verdict/?as_of=...`.
- `GET /api/substitutions/`, `POST /api/substitutions/?as_of=...`, `GET /api/substitutions/<id>/?as_of=...`.
- `POST /api/substitutions/<id>/approve/` and `/reject/`, each with a `reason`.
- `POST /api/substitutions/<id>/confirm-erp-part/`, with the `erp_part` that was shown and a `reason`.
- `GET /api/audit/`: every change made in the app, and each user or role added by command, with who and when. Imports are not recorded.

## Import ERP-shaped records

The tool reads ERP data through one import adapter (`shop/importers.py`). It takes a complete set: a folder with one file for each entity, as CSV with a heading row or JSON as a list of objects. Either the whole set is imported or nothing is. If a file is missing, a column is missing or any row is wrong, the last good data stays and the message names each file, row and reason. Each file is the complete list of its records, so a record that is no longer in the files is no longer used, and the import names it. Importing the same set again changes nothing. Every screen shows when the last successful import was. Row numbers match a spreadsheet: in CSV the headings are row 1; in JSON the first object is row 1. The rules are in [the Slice 24 spec](docs/slices/slice-24_spec.md).

Entities, in the order they must be loaded: `families`, `components`, `jobs`, `revisions`, `bom_lines`, `routing_steps`, `stock`, `po_lines`, `receipts`, `alternates`. Every file's columns, which are required, their allowed values and the records they refer to are in [the import format](docs/import_format.md), with the same contract as JSON Schema in [`import_contract.json`](import_contract.json). Both are generated from the import's own rules by `python manage.py import_contract`, and a test fails if either is out of date or does not match what the import does (Slice 15). A purchase-order line has a `requested_date`, the date the buyer asked for, and a `promised_date`, left blank until the supplier confirms one. A line with no confirmed date shows as "not confirmed, requested {date}" and puts the job in review until the supplier confirms (D-129); a delivery update counts as confirmation. The rules are in [the Slice 13 spec](docs/slices/slice-13_spec.md). Each job has a `status`: `open` jobs wait for release, get a verdict and claim parts; `released` jobs are on the floor, claim parts ahead of every open job and get no verdict; `complete` and `cancelled` jobs are left out (D-136). A job row with no status, or any other value, refuses the import. The rules are in [the Slice 14 spec](docs/slices/slice-14_spec.md).

Name the files `<entity>.csv` or `<entity>.json`, then import the folder:

```powershell
.venv\Scripts\python.exe manage.py seed_shop path\to\folder
```

The command prints a count per entity and the records no longer in the files. If anything is wrong, it prints every problem, imports nothing and ends with an error.

**Key contract with the ERP:** the stock file's `quantity_on_hand` is one total per part, counting only parts a job could use right now. The ERP leaves out rejected, quarantined, scrapped, issued and unverified parts before it sends the file, but keeps parts it has reserved for a job, because this tool decides which job gets them (D-148, D-152). The tool trusts the total and cannot check it.

**How a job is released:** this tool is separate from the ERP and only reads its exported files.

1. The ERP exports the job as `open`, and it is imported here.
2. This tool gives a verdict: ready or not, and why.
3. A person reads the verdict, decides, and marks the job `released` in the ERP before work starts. This tool has no release button.
4. The next import brings in the new status. The job then gets no verdict and claims its remaining parts ahead of every open job.

The tool trusts the ERP's status as the true state of the shop floor and cannot check it (D-153).

### The fictional shop's seed data

`seed_data/synthetic_shop/` holds a synthetic shop of 48 jobs, built around the evaluation date 2027-01-04. Jobs J-101 to J-118, J-120 and J-121 each show one situation (there is no J-117 or J-119; those two are the bad rows below), J-201 to J-225 are ordinary jobs that are ready, and J-122 (released), J-123 (complete), J-124 (cancelled) and J-125 (released) show jobs that get no verdict. J-125 has been issued every part except 3 of the 4 CR-14 it needs, so buyers see it on the Shortages screen, marked "On the floor". `quantity_issued` is blank for every other job, so J-122 claims its whole bill of materials. The situations and their verdicts are listed in [the Slice 1 plan](docs/slices/slice-1_plan.md). [Run it](#run-it) loads it. `seed_data/synthetic_bad_rows/` holds two rows the import must refuse. It is not a complete set, so it cannot be loaded by itself; the tests add its rows to the shop's files.

Every customer, part and job is invented. The values taken from standards were supplied by Graham: the family envelopes (UL 508A 1.1; UL 891 1.1.1 and 1.1.4) and two default ratings (UL 508A Table SB4.1). The other part ratings reuse the Slice 3 worked example's values.

## Simulated ERP

`simulated_erp/` is a small program that stands in for the shop's ERP. It runs the fictional shop one working day at a time: deliveries arrive and are verified, jobs are released and issued their parts, work is done, and jobs are completed. Each day it writes a new set of ERP files, this tool imports them, and the simulated ERP acts on the verdicts. It uses none of this tool's code. The tests use it to compare what the tool forecasts with what then happens ([Slice 26](docs/slices/slice-26_spec.md)). All of it is synthetic.

To run the first five working days of January 2027 into a new folder:

```powershell
.venv\Scripts\python.exe manage.py simulate_erp ..\simulation --start-from seed_data\synthetic_shop --first-day 2027-01-04 --days 5
```

To continue for another day:

```powershell
.venv\Scripts\python.exe manage.py simulate_erp ..\simulation
```

Each day's files are imported into this tool's database in place of the ERP records there. To go back to the seed data, load it again with `seed_shop`. To see the simulated shop on screen, set the "As of" date to the last day that was run.

## Test and lint

```powershell
.venv\Scripts\python.exe -m pytest
```

```powershell
.venv\Scripts\python.exe -m ruff check .
```

GitHub runs the same checks on every push (`.github/workflows/checks.yml`): the tests, ruff, a check for missing migrations, and schema generation, and for the screens the type check, the component tests and the browser walk-through. Each pull request shows the result.

### Front-end checks

Run from `frontend/`:

```powershell
npm.cmd run typecheck
```

```powershell
npm.cmd test
```

The browser walk-through runs every task script in [the Slice 5 spec](docs/slices/slice-5_spec.md) as each role, counts clicks against each task's budget, and checks each screen for accessibility problems. It builds its own throwaway database of synthetic demo data (`tests/demo_shop.py`) and starts both servers itself. The first time, install its browser with `npx.cmd playwright install chromium`. Stop your own `npm.cmd run dev` before any command here that opens a browser (`e2e`, `screenshots`, `demo:check`, `demo:record`), because Vite runs only one server per project folder.

```powershell
npm.cmd run e2e
```

After changing the API, regenerate the schema (below) and then the front end's types; a test fails if they are out of date:

```powershell
npm.cmd run gen:api
```

To retake the screenshots: `npm.cmd run screenshots`.

The demonstration's steps and the delivery timeline run on the seed data in the same way.

```powershell
npm.cmd run demo:check
```

## Regenerate the OpenAPI schema

Run this after any API change and commit the result. A test fails if `openapi.yaml` is out of date.

```powershell
.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file openapi.yaml
```

## How this was built with agents

Graham directed the work, and a coding agent (Claude Code) wrote the code, the tests and these documents.

**Who decided what.** Graham set the scope of each slice, chose or approved the rules, supplied every value taken from a standard, and merged every pull request. The agent was to ask him only about decisions that were both high-impact and hard to change, and to make the rest itself. It logged every one, so he could overrule it. In [the decision log](docs/decisions.md), `Confirmed` means Graham decided or approved it, and `Default` means the agent chose it.

**The loop.** Each slice (a piece of work that runs end to end) has a spec with numbered cases, and a plan, in [docs/slices](docs/slices/). Tests for the engine were written from worked examples before the code, then the code was broken on purpose to see whether a test would notice. The running app was checked as well as the tests, and GitHub ran everything again on each push.

**Where the agent was wrong, and how it was caught:**

| What went wrong | How it was caught |
|-----------------|-------------------|
| It used "purchase order" for both the shop's orders to suppliers and customers' orders to the shop. | Graham noticed. [The glossary](CLAUDE.md#glossary) now separates them (D-062). |
| It let only buyers propose substitutes, though others own production decisions too. | Going over the finished slice with Graham, who agreed to add planners and production supervisors (D-059). It was a high-impact choice the agent should have asked about first (D-053). |
| Its draft list of seed-data situations did not match how the app works in nine of 19 cases, for example calling a job with a missing part "at risk" when it is blocked. Graham had already approved the list. | Checking the list against the code before building. Each difference is recorded (D-081). |
| Its tests for the compliance rules looked complete, but four of 35 deliberate breaks got past them. | Breaking the code on purpose. A test was added for each ([Slice 3 plan](docs/slices/slice-3_plan.md)). |
| It wrote the screens' component tests after the screens, not before, as the project's working rules require. | Recorded in [the Slice 5 plan](docs/slices/slice-5_plan.md); 30 deliberate breaks then tested the tests. Two got past them at first, and both were fixed. |

[The intervention log](docs/intervention_log.md) is set aside for Graham's own record of corrections.

## Known limitations

[The full list](docs/limitations.md) covers each area. The ones that matter most:

- The compliance rules are a deliberate simplification of the real short-circuit current rating analysis. They support decisions and are not a UL compliance determination.
- Tested combinations (current-limiting devices and series-rated pairs) are only flagged for an engineer; their rating is not worked out, and there is nowhere to record the engineer's answer.
- An approved substitution is not sent back to the ERP, so someone must enter it there or tell the floor.
- It runs only on development servers. Nothing is set up for deployment.
- Every supplier and carrier signs delivery updates with the same shared secret. Anyone who has it can send an update under any sender's name, and stopping one sender means changing the secret for all of them.
- "Latest wins" compares the senders' own clocks (`sent_at`). Two senders whose clocks differ by a few minutes can have their updates about the same purchase-order line applied in the wrong order if they send them within those minutes. Updates from one sender are always in order.

## Project documents

- [Role guides](docs/role_guides.md), [demonstration](docs/demo/README.md) and [screenshots](docs/screenshots/README.md)
- [Traceability](docs/traceability.md), [assumptions](docs/assumptions.md) and [limitations](docs/limitations.md)
- [Decision log](docs/decisions.md), [slice specs and plans](docs/slices/) and [intervention log](docs/intervention_log.md)
- [Design direction](docs/design_direction.md)
