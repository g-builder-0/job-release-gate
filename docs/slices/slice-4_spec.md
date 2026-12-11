# Slice 4 spec: substitutions, roles and the release verdict

**Status:** Done

## Goal

Let a buyer, planner or production supervisor propose a substitute part for a job's bill of materials line, show the job's release verdict before and after the change, and let an engineer approve or reject it with a reason. An approved substitution is a deviation: the job's bill of materials in the ERP is not edited, but coverage and compliance use the substitute. Roles decide who may do what, a person given the rule-approver role can approve rules in the app, and every change is recorded in an audit trail. All data is synthetic.

## In scope

- Roles as named groups, assigned by a management command (D-051).
- Substitution requests: create (buyer, planner or production supervisor), approve or reject with a reason (engineer), with the verdict before and after (D-054, D-059).
- Rule R-09 for substituted overcurrent protective devices, using the approved-alternates table (D-055).
- In-app rule approval by the rule-approver role (D-052).
- The release verdict for each job, combining supply coverage, compliance and approved deviations (D-056).
- An append-only audit trail of every change (D-057).
- Endpoints for all of the above (D-058).

## Out of scope

- Any screen (Slice 5).
- Editing stock, purchase orders or any ERP record. There is no endpoint that writes them; the import adapter is still the only way in.
- Withdrawing a request, revoking an approved substitution or a rule approval, and editing the alternates table in the app.
- Storing verdicts. They are worked out on request, like coverage and compliance (D-056).

## Rules

1. **Roles** (D-051): `data_technician`, `buyer`, `engineer`, `production_supervisor`, `warehouse`, `planner`, `rule_approver`. A user may hold several. Any signed-in user can read; writes need a role: a buyer, planner or production supervisor creates substitution requests (D-059), an engineer approves or rejects them, and a rule approver approves rules.
2. **Substitution request** (D-059): names a job, one of its bill of materials lines at the job's revision, a substitute part different from the line's part, and a reason. A line has at most one active request (requested or approved). The request starts `requested`.
3. **Before and after:** each request shows the job's verdict without it (before) and with it treated as approved (after), for the evaluation date.
4. **Decision** (D-053, D-054): an engineer approves or rejects a `requested` request with a reason. Approval is refused if the job's compliance with the substitute would be `fail`; the request stays `requested`, and the reply lists the failing reasons. An approved request is the deviation record.
5. **Effect of approval:** coverage and compliance use the substitute in place of the original on that line, so the substitute's own stock and supply are claimed and its ratings count. A rejected request changes nothing.
6. **R-09 Substituted protective devices** (D-055): where an approved substitution replaces a power-circuit part that has an interrupting rating, the substitute must be an approved alternate for the original in the job's assembly family, and its interrupting rating must be at least the original's. Fail otherwise. Not applicable when no such substitution exists. It starts unreviewed.
7. **Rule approval** (D-052): a rule approver may approve a rule that is not yet reviewed. The approval records who, when, and the exact statement approved; if the statement in `shop/rules.json` later changes, the approval no longer counts. A rule marked reviewed in the file stays reviewed.
8. **Release verdict** (D-056), first match wins:
   - `blocked`: compliance is `fail` or supply is `short`.
   - `needs_review`: compliance or supply is `needs_review`.
   - `at_risk`: supply is `at_risk` (ship date after the promised date).
   - `ready_with_deviations`: the job has an approved substitution on a line at its revision.
   - `ready`: otherwise.
   Every verdict lists its reasons.
9. **Audit trail** (D-057): every successful change (request created, approved, rejected; rule approved; role assigned or removed) records the time, the user, the action, the target and the details. Audit records cannot be changed or deleted.

## Worked examples

All synthetic. Evaluation date Monday 2027-01-04; 8 shop hours a day. The parts and ratings are those of the Slice 3 examples: CB-25 (interrupting 25,000 A), MC-10 (10,000 A), OL-5 (5,000 A) and OL-10 (10,000 A), from Tennant's example. CB-30 (interrupting 30,000 A) and CB-20 (interrupting 20,000 A) are illustrative and come from no standard. Unless stated: family CP is UL 508A with no envelope; every part is UL Listed with 10 in stock; the job requires 10,000 A, is priority 1, promised Wed 2027-01-20, at revision A with a matching drawing, design revision record and one 8-hour routing step; and R-01 to R-08 are reviewed (D-049), R-09 is not. Graham checked the expected values of examples S to X on 2026-12-11.

**S. Swap the 5 kA relay.** J-80 has CB-25 (line 1), MC-10 (line 2) and OL-5 (line 3), all power circuit.
- Before: Slice 3 Example H, compliance `fail` (5,000 < 10,000). Verdict **blocked**.
- A buyer requests OL-10 for line 3. After: lowest = min(25,000, 10,000, 10,000) = 10,000 ≥ 10,000, compliance `pass`. Supply: 1 of OL-10 from stock on Jan 4, ship Jan 5, `on_time`. R-09 not applicable (OL-5 has no interrupting rating). Verdict **ready_with_deviations**.
- An engineer approves. The job's verdict is now **ready_with_deviations**, computed 10,000 A.

**T. Rejection changes nothing.** As S, but the engineer rejects. The verdict stays **blocked** at 5,000 A.

**U. Approval refused below the required rating.** J-81 has CB-25, MC-10 and OL-10: verdict **ready**. A buyer requests OL-5 for line 3. After: 5,000 < 10,000, compliance `fail`, verdict **blocked**. The engineer's approval is refused, with R-03's reason, and the request stays `requested`.

**V. Substituted breaker.** J-81 as in U. A buyer requests CB-30 for line 1 (CB-25).
- CB-30 is an approved alternate for CB-25 in family CP, and 30,000 ≥ 25,000: R-09 passes, but R-09 is unreviewed, so it is `needs_review`. After approval the verdict is **needs_review**.
- A rule approver approves R-09 in the app. The verdict is now **ready_with_deviations**.
- If CB-30 is not an approved alternate for CB-25 in family CP: R-09 **fails**, so approval is refused.
- With CB-20 instead, an approved alternate: 20,000 < 25,000, R-09 **fails**, approval refused. (The weakest link is still min(20,000, 10,000, 10,000) = 10,000, so only R-09 catches it.)

**W. The substitute's own supply.** As S, but OL-10 has no stock and no supply. After: line 3 is short 1 of OL-10, verdict **blocked**, though compliance passes.

**X. Verdict precedence.** Example I from Slice 3 (CB-25, MC-10, OL-10, nothing substituted) is **ready**. Promised Mon 2027-01-04 instead: ship Jan 5 is after it, **at_risk**. With CB-25 flagged `combination_rated`: **needs_review**. With OL-5: **blocked**.

## Cases

1. Example S: the request shows before `blocked` and after `ready_with_deviations`; after approval the job's verdict is `ready_with_deviations` at 10,000 A.
2. Example T: a rejected request leaves the verdict unchanged.
3. Example U: approval of a substitute that makes compliance fail is refused, with reasons, and the request stays `requested`.
4. Example V: R-09 passes for an approved alternate with an equal or higher interrupting rating, fails when it is not an approved alternate in that family or its rating is lower, and is not applicable with no substituted protective device.
5. Example V: a rule approver approves an unreviewed rule in the app and it then counts as reviewed; a changed statement voids the approval; a rule already reviewed cannot be approved again.
6. Example W: an approved substitute's own supply is claimed in coverage.
7. Example X: verdict precedence, and every verdict has reasons.
8. A buyer cannot approve or reject; a buyer, planner or production supervisor can create a request, and no other role can; only a rule approver can approve a rule; a user with no role can read but not write.
9. A request is refused for an unknown job or part, a line not at the job's revision, the same part as the line, a blank reason, or a line that already has an active request. Deciding a request that is not `requested` is refused; a blank decision reason is refused.
10. Every change appears in the audit trail with who, when, what and the target; audit records cannot be edited or deleted.
11. `assign_role` adds or removes a role for a user, records it in the audit trail, and refuses an unknown user or role with a plain message.
12. `shop/rules.json` holds R-01 to R-09; R-01 to R-08 are reviewed by Graham and R-09 starts unreviewed. Each rule names who proposed it (D-060).
13. Endpoints: `GET /api/jobs/<job>/verdict/`, `GET /api/verdicts/`, `GET`/`POST /api/substitutions/`, `GET /api/substitutions/<id>/`, `POST /api/substitutions/<id>/approve/` and `/reject/`, `POST /api/rules/<id>/approve/`, `GET /api/audit/`. Reads need a signed-in user.
14. The committed OpenAPI schema is up to date.

## Definition of done

`.venv\Scripts\python.exe -m pytest` and `.venv\Scripts\python.exe -m ruff check .` pass, `manage.py makemigrations --check` reports no missing migrations, the schema generates without warnings, and CI passes on the pull request. Every case above has a test, and each worked example's expected values match the arithmetic shown here.
