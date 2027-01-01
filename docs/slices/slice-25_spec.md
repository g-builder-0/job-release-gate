# Slice 25: an approval covers one exact swap

Status: Done

## Goal

Two systems are involved:

- **The ERP** holds each job's bill of materials. Parts on it are changed only in the ERP.
- **The Release Gate tool** reads that list and decides whether the job is ready. An engineer can approve a substitute part in the tool, but the tool never changes the ERP.

The problem was what happened when both changed the same part:

1. The ERP lists CB-16 for a job.
2. In the tool, an engineer approves CB-25 in its place. The ERP still lists CB-16.
3. Later, someone changes the part in the ERP to CB-10.
4. The tool ignored that change and kept checking the job with CB-25. It could say the job was ready while the ERP told the shop floor to install CB-10, a part the tool had not checked.

Now an engineer's approval covers one exact swap, such as CB-25 in place of CB-16. If the part is changed in the ERP to anything else, the tool stops applying the approval and checks the job with the ERP's part. An open job then needs review until an engineer, in the tool, confirms the ERP's part or approves a new substitute. All data is synthetic.

## In scope

- When an approval, or a request still waiting for a decision, goes out of date.
- How an engineer clears the review.
- A plain answer when someone opens or decides a request on a job that is no longer open. Today it is a server error.

## Out of scope

- Telling the ERP about a substitution, or finding a part swapped in the ERP on a line that never had an approved substitute.
- Withdrawing a request, or revoking an approval that is still in force.

## Rules

1. **One exact swap.** A request records the part on the line when it was made, the original. An approval applies only while the ERP lists that original on the line (D-173, D-174).
2. **Out of date.** An approval is out of date when the ERP lists a part that is neither the original nor the substitute. The tool uses the ERP's part. An open job needs review, unless it is blocked, and the reason names all three parts. A job that is not open is not flagged (D-173).
3. **Carried out.** If the ERP lists the approved substitute itself, the substitution has been carried out: no review, no deviation, and R-09 has nothing to check (D-174).
4. **Confirming the ERP's part.** An engineer can confirm the ERP's part, with a reason. A confirmation without one is refused. The approval is retired, the review clears, and the usual rules judge the ERP's part. The record and the audit trail keep who, when, which part and why (D-196).
5. **The R-09 comparison.** Beside the reason box, the screen warns if the ERP's part would fail R-09 as a substitute for the original: not an approved alternate, or a lower interrupting rating. It warns and does not block (D-197).
6. **The part that was shown.** A confirmation names the part the engineer saw. If the ERP's part has changed since, it is refused and says so (D-200).
7. **Retired for good.** A retired approval never applies again, even if the ERP goes back to the original. An approval that is out of date but was not retired does apply again if the ERP goes back to the original (D-198).
8. **A new substitute.** While an approval or request is out of date, someone can propose a substitute for the ERP's new part. Approving it retires the earlier approval on that line, which clears the review too (D-198).
9. **Waiting requests.** A waiting request is out of date when the part on its line is no longer its original. It can be rejected but not approved (D-174).
10. **Jobs that are not open.** A request on a job that is not open cannot be opened or decided, and the answer says why. If it was waiting, it is not listed (D-199).

## Worked example

The ratings are those in the synthetic seed data. J-90 requires 10,000 A and has one protective device on its power circuit.

| Part | Interrupting rating |
|------|------|
| CB-16, the original | 25,000 A |
| CB-25, the approved substitute | 25,000 A |
| CB-10, the ERP's new part | 10,000 A |

| Step | Part used | Verdict |
|------|------|------|
| CB-25 approved in place of CB-16 | CB-25 | Ready with deviations |
| The ERP changes the line to CB-10 | CB-10 | Needs review |
| An engineer confirms CB-10 with a reason | CB-10 | Ready: 10,000 A meets the required 10,000 A |

The warning in the second step: "CB-10 interrupts 10,000 A, below the 25,000 A of CB-16."

## Cases

1. The worked example's three steps, through the import. The review reason names CB-10, CB-25 and CB-16.
2. As step 2, with a job that requires 20,000 A: blocked by R-03, and the review reason is shown too.
3. As step 2, with a released job: it claims CB-10 and nothing is flagged.
4. A confirmation with a blank reason is refused, and so is one from a user who is not an engineer. Nothing changes.
5. The ERP goes back to CB-16: after a confirmation, CB-16 is used; without one, CB-25 is used again.
6. The warning names a lower interrupting rating and a part that is not an approved alternate. There is none for an approved alternate rated at least as high, for a control-circuit line, or when the original has no interrupting rating.
7. A waiting request for CB-16 cannot be approved once the line lists CB-10, and the answer says why. It can be rejected. A request for CB-10 can be made meanwhile.
8. The ERP lists CB-25: ready, with no deviation and no review. A substitute for CB-25 can be proposed.
9. A new substitute for CB-10 is approved: the earlier approval is retired, and the job is ready with deviations. The view before approval shows the same result.
10. A confirmation is refused if the ERP's part has changed since it was shown, if the approval still applies, and if it is already retired.
11. A request on a released job: opening and deciding it give the reason and save nothing. A waiting one is not listed.
12. Requests stored before this slice get their original from the audit trail.
13. The screens: the review queue and sidebar count include approvals to confirm; the job's next step links to one; the form shows the warning and needs a reason; after confirming, the approval shows as retired with its reason.

## Definition of done

The cases pass as tests, with the full server and front-end test suites, linters, type check, schema and import contract checks, the browser walk-through and the demonstration check. The confirmation has been tried in the running app.
