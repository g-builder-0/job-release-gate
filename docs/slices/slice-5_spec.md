# Slice 5 spec: screens for each role

**Status:** Done

## Goal

Give each role a screen built around the question that person asks every day, on top of the existing API, so the release verdict, its reasons and the substitution workflow can be used without calling endpoints by hand. The screens are a React and TypeScript app whose types are generated from `openapi.yaml` (D-063, D-064). All data is synthetic.

## In scope

- Sign in and sign out with a username and password (D-066), and a command to add a user with a password.
- A home screen for each role (D-067):
  - **Data technician — Data problems:** jobs whose data stops the engine from deciding: revision disagreement (R-07), unknown or unmarked ratings (R-02), and a missing bill of materials or routing.
  - **Buyer — Shortages:** short parts ranked by the number of jobs they block, with the purchase-order lines already counted for them.
  - **Engineer — Substitution reviews:** the queue of requests, each with the verdict before and after, and approve or reject with a reason.
  - **Production supervisor — Release board:** every job's verdict, ready jobs first, with a full-screen mode for a shop-floor display.
  - **Warehouse — Receiving:** pending receipts that wait for verification and open purchase-order lines, each with the jobs waiting for it (read-only, D-068).
  - **Planner — Backlog:** jobs by verdict, ship dates after the promised date, and the shortages behind blocked jobs.
  - **Rule approver — Rules:** every rule with its source, proposer and review status, and approval of an unreviewed rule.
- A job screen: verdict and reasons, deviations, compliance rule by rule, and coverage line by line; a requester can propose a substitute for a line from it.
- An evaluation date ("as of") that every screen uses, today unless changed (D-074).
- Loading, empty and error states on every screen; keyboard-usable tables and dialogs; status always shown as text as well as color (D-069).
- The design direction in `docs/design_direction.md`, referenced from `CLAUDE.md` (D-069).
- A scripted browser walk-through of every task script, with an accessibility check, against a synthetic demo data set built from the Slice 3 and 4 worked examples (D-070, D-071). Screenshots at display and laptop sizes in `docs/screenshots/`.

## Out of scope

- Recording a receipt's verification, editing stock or purchase orders, and editing the approved-alternates table in the app. These are ERP records and still come in only through the import adapter (D-068).
- Label control: labels are not modeled, so the data technician's screen does not list them (D-068).
- User management screens. Users and roles are added with management commands.
- Serving the built front end from Django or any deployment. The app runs with the Vite development server in front of Django (D-065).
- Withdrawing requests and revoking approvals (unchanged from Slice 4).
- Mobile layouts. The two target settings are a wide monitor and a full-screen display (D-069).

## Rules

1. **Sign-in** (D-066): `GET /api/session/` says who is signed in and their roles, or that no one is, and sets the CSRF cookie. `POST /api/session/` with a username and password signs in; a wrong pair gives "That username and password don't match. Check them and try again." `DELETE /api/session/` signs out. Every other screen needs a signed-in user; a signed-out visitor is sent to the sign-in screen.
2. **Home** (D-067): after sign-in a user lands on the home screen of their first role in the order data technician, buyer, engineer, production supervisor, warehouse, planner, rule approver; with no role, the release board. Every signed-in user can open every screen, because reads are open to all (D-051). A control that changes something appears only for a role allowed to use it, and the server still checks.
3. **Statuses on screen** (D-069): every verdict, coverage status, rule result and request status shows its words and a symbol as well as its color: blocked ✕, needs review ?, at risk !, ready with deviations ≈, ready ✓. The words come from the API's values.
4. **Release board order** (D-073): ready, then ready with deviations, at risk, needs review, blocked; within each, by priority. Each row shows the job, verdict, promised and earliest ship dates and every reason. The board refreshes every 60 seconds.
5. **Shortage ranking:** by number of jobs blocked, most first, then by total short quantity, then part number. Slice 19 puts parts that a released job is short of first.
6. **Errors:** a failed request shows the server's message in plain words and a way to retry; a refused approval (409) shows each reason.
7. **Generated contract** (D-064): the TypeScript types come from `openapi.yaml` with `openapi-typescript`. A test fails if the committed types are out of date.

## Task scripts (acceptance tests)

Each task starts signed in as a user with only that role, on their home screen, as of Monday 2027-01-04, with the demo data (D-071). A click is a press of a button or link; typing into a field and pressing Enter do not count. Graham checked the task scripts and click budgets on 2026-12-11 (D-076).

| ID | Role | Task | Click budget | Expected on screen |
|----|------|------|--------------|--------------------|
| DT-1 | Data technician | Find which jobs have a data problem and why. | 0 | J-85, with R-07's reason: "The drawing is at revision B but the job is at revision A. Make them match." |
| DT-2 | Data technician | Open that job and see every rule result. | 1 | J-85's job screen with R-01 to R-09. |
| DT-3 | Data technician | Check that J-81's ratings and revisions are clean. | 0 (job number typed) | J-81: R-02 pass, R-07 pass. |
| B-1 | Buyer | Find the shortage that blocks the most jobs. | 0 | PB-1 first, blocking J-84. |
| B-2 | Buyer | See the purchase-order lines already counted for that part, with promise dates. | 0 | PO-40 line 1, promised 2027-01-15. |
| B-3 | Buyer | Propose OL-10 for J-80 line 3 and see the verdict before and after. | 3 | Before: blocked. After: ready with deviations. |
| E-1 | Engineer | See which requests wait for a decision. | 0 | J-80 line 3, OL-5 → OL-10, requested. |
| E-2 | Engineer | Approve J-80's request with a reason. | 2 | Approved; J-80 is ready with deviations. |
| E-3 | Engineer | Try to approve OL-5 for J-81 line 3, see why it is refused, and reject it. | 3 | Refused with R-03's reason; then rejected. |
| PS-1 | Production supervisor | See which jobs can start. | 0 | J-81 and J-80 at the top, ready and ready with deviations. |
| PS-2 | Production supervisor | Show the board full screen. | 1 | Board fills the display; the same rows. |
| PS-3 | Production supervisor | Find why J-84 is blocked. | 0 | "Short 1 of PB-1." on J-84's board row, which lists every reason. |
| W-1 | Warehouse | See which receipts wait for verification and which jobs need them. | 0 | REC-1, PB-1, pending, needed by J-84. |
| W-2 | Warehouse | See the open purchase-order lines and the jobs waiting for each. | 0 | PO-40 line 1, PB-1, J-84. |
| W-3 | Warehouse | Open a job that waits for a receipt. | 1 | J-84's job screen. |
| P-1 | Planner | See how many jobs are in each verdict. | 0 | A count per verdict that adds up to the number of jobs. |
| P-2 | Planner | List the jobs that will ship after the promised date. | 0 | J-82, promised 2027-01-04, ships 2027-01-05. |
| P-3 | Planner | See the shortages behind blocked jobs. | 0 | PB-1 for J-84. |
| RA-1 | Rule approver | Find the unreviewed rule and approve it. | 2 | R-09 then shows reviewed, approved by the signed-in user. |

The tasks run in this order, because B-3 creates the request that E-1 and E-2 use. The request for E-3 (OL-5 for J-81 line 3, Example U) is created by the walk-through's setup script, as buyer-1.

## Demo data (for the walk-through and screenshots, not seed data)

Built by `tests/demo_shop.py` with the Slice 3 and 4 builders, so every rating is from those worked examples (D-071). Family CP, UL 508A, no envelope. R-01 to R-08 reviewed, R-09 not: the walk-through uses a copy of `shop/rules.json` with R-09 set back to unreviewed, since Graham has since reviewed it (D-078). Parts CB-25, MC-10, OL-5 and OL-10 are Tennant's (Slice 3). CB-25C has CB-25's interrupting rating and is flagged `combination_rated`. PB-1 is a control-circuit pushbutton with no rating. Every other part has 10 in stock; PB-1 has none.

| Job | Priority | Lines | Other | Expected verdict (rule from the Slice 4 spec) |
|-----|----------|-------|-------|------------------------------------------------|
| J-80 | 1 | CB-25, MC-10, OL-5 | | blocked (Example S before) |
| J-81 | 2 | CB-25, MC-10, OL-10 | | ready (Example I) |
| J-82 | 3 | CB-25, MC-10, OL-10 | promised 2027-01-04 | at_risk (Example X) |
| J-83 | 4 | CB-25C, MC-10, OL-10 | | needs_review (Example X, combination rated) |
| J-84 | 5 | CB-25, MC-10, OL-10, and 4 × PB-1 (control circuit) | PO-40 line 1: 2 of PB-1, promised 2027-01-15; REC-1: 1 of PB-1 received, pending | blocked: short 1 of PB-1 (Slice 4 rule 8; Slice 2 claim order: PO line, then pending receipt) |
| J-85 | 6 | CB-25, MC-10, OL-10 | drawing revision B | blocked: R-07 fails |

## Cases

1. `GET /api/session/` reports no one for a visitor and the username and roles for a signed-in user, and sets the CSRF cookie.
2. `POST /api/session/` signs in with a right pair, refuses a wrong pair with the plain message, and refuses a request without the CSRF token.
3. `DELETE /api/session/` signs out.
4. `add_user` creates a user with a password and optional roles, and refuses an existing username or an unknown role with a plain message.
5. The demo data gives each job the verdict in the table above.
6. The committed TypeScript types match `openapi.yaml`.
7. Status words and symbols: every verdict value from the API has a label and a symbol, and the badge shows the words (component test).
8. Each screen shows a loading state, an empty state and an error state with retry (component tests).
9. Tables can be moved through with the arrow keys and a row opened with Enter (component test).
10. The confirmation dialog traps focus, closes with Escape and returns focus (component test).
11. Sign-in redirects to the role's home; a signed-out visitor is sent to sign-in (component test).
12. Every task script above passes in the browser walk-through within its click budget, and each screen passes the accessibility check with no serious or critical violations.
13. The committed OpenAPI schema is up to date.

## Definition of done

The Python checks pass (pytest, ruff, `makemigrations --check`, the schema generates without warnings). In `frontend/`, `npm.cmd run typecheck`, `npm.cmd test` and `npm.cmd run e2e` pass. CI passes on the pull request. Screenshots of every screen at 1920 × 1080 and 1366 × 768 are committed in `docs/screenshots/` with a README. Graham has checked the task scripts and clicked through each role. Graham checked the task scripts on 2026-12-11 (D-076) and clicked through each role on 2026-12-11.
