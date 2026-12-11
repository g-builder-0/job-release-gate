# Slice 3 spec: ratings and compliance rules

**Status:** Done

## Goal

For every job, check the parts on its power circuit against a small set of compliance rules. The rules are: the assembly's short-circuit current rating (SCCR) by the weakest link, unknown and defaulted ratings, UL status, the family's rating envelope, unverified receipts, revision agreement, and tested combinations. Each rule is a record with a plain-language statement, a source, a reviewer and a status. A rule nobody has reviewed can say fail or needs review but never pass. All data is synthetic, and the engine is a deliberate simplification of the real SCCR analysis. It supports decisions and does not determine UL compliance.

## In scope

- Rule records in a committed file, `shop/rules.json`, all starting unreviewed (D-037, D-040, D-048). Graham reviewed all eight on 2026-12-11 (D-049).
- A compliance engine that applies rules R-01 to R-08 to each job, with reasons for every result (D-036, D-038, D-041 to D-045).
- A flag on a component saying its rating depends on a tested combination (D-038, D-047).
- Read-only API endpoints for one job's compliance, every job's compliance and the rule list (D-046).

## Out of scope

- Any screen. CLAUDE.md allows no front end before Slice 5.
- Substitutions and approved alternates (Slice 4). Labels (stretch).
- Reviewing rules in the app. Graham reviews them in the pull request for now; an in-app approval comes in Slice 4 (D-037).
- The overall release verdict that combines supply and compliance, and stored evaluations.
- Voltage in the SCCR calculation (D-036). Envelope current, because jobs have no current field (D-042).
- Working out the rating of a tested combination. The engine only flags it (D-038).

## Rules

The rule IDs, statements and sources live in `shop/rules.json`; this table is a summary.

| ID | Rule | Result |
|----|------|--------|
| R-01 | **Weakest link.** The assembly SCCR is the lowest rating among the job's power-circuit parts at its revision. A part's rating is its SCCR. For an overcurrent protective device it is the interrupting rating, or the lower of the interrupting rating and the SCCR if both are set. Control-circuit parts do not count. | Pass when every power-circuit part has a known rating; needs review when a part's rating is unknown or the job has no power-circuit parts. |
| R-02 | **Unmarked ratings.** A rating with basis `defaulted` counts at its stored value and is flagged. A part with basis `unknown` and no interrupting rating has no known rating. | Needs review if any power-circuit part has no known rating; otherwise pass, with a reason for each defaulted rating. |
| R-03 | **Meets the required rating.** The assembly SCCR must be at least the job's required SCCR. | Fail if the lowest known rating is below the requirement, even if other parts are unknown, because an unknown can only lower it. Otherwise needs review if any rating is unknown. Otherwise pass. |
| R-04 | **Listed or Recognized.** Every power-circuit part must be UL Listed or UL Recognized. | Fail for a power-circuit part that is Classified or has no UL status. |
| R-05 | **Rating envelope.** The job's required voltage and SCCR must be within its assembly family's envelope. | Fail if either is above the family's maximum. Needs review if a UL 891 family has no maximum voltage or SCCR. Not applicable to other families without envelope values. |
| R-06 | **Verified receipts.** A power-circuit line cannot be covered by a receipt still waiting on verification. Uses the Slice 2 coverage for the evaluation date. | Needs review if a power-circuit line takes a pending receipt. |
| R-07 | **Revision agreement.** The drawing revision equals the job's revision, a design revision record exists at that revision, and bill of materials lines and routing steps exist at it. | Fail, with a reason for each mismatch. |
| R-08 | **Tested combinations.** A power-circuit part flagged `combination_rated` is a current-limiting device or one of a series-rated pair. The weakest-link result may be wrong. An engineer must confirm the tested combination. | Needs review if any power-circuit part has the flag. |

**Review gate** (D-037): a rule whose status in `shop/rules.json` is not `reviewed` turns its own pass into needs review, with the reason "Rule R-nn has not been reviewed, so it cannot pass a job." Fail stays fail.

**Job compliance status** (D-045): `fail` if any rule fails; otherwise `needs_review` if any rule needs review; otherwise `pass`. Not applicable results do not count. Every rule result lists its reasons; a pass has reasons too, saying what was checked.

## Worked examples

All are synthetic. The ratings in H and I are Tennant's example (Machine Design, 2006), which Graham chose as the first test. The other numbers are illustrative and come from no standard. Envelope limits are written relative to the job's own requirement, so no real envelope value is used. Unless stated, every rule is reviewed, every part is UL Listed, the family is UL 508A with no envelope, the job is at revision A with a matching drawing, design revision record, one routing step and stock for every part. Graham checked the expected values of examples H to R on 2026-12-11.

Parts used below:

| Part | Role | Kind | SCCR | Basis | Interrupting |
|------|------|------|------|-------|--------------|
| CB-25 | power | circuit breaker | — | unknown | 25,000 A |
| MC-10 | power | motor controller | 10,000 A | marked | — |
| OL-5 | power | overload relay | 5,000 A | marked | — |
| OL-10 | power | overload relay | 10,000 A | marked | — |

**H. Tennant's example fails.** J-80 requires 10,000 A. Power circuit: CB-25, MC-10, OL-5.
- Ratings: CB-25 25,000 (interrupting); MC-10 10,000; OL-5 5,000. Lowest = **5,000 A**, set by OL-5.
- R-03: 5,000 < 10,000, **fail**. Job: **fail**.

**I. Swapping in a 10 kA overload relay passes.** As H, with OL-10 instead of OL-5.
- Lowest = min(25,000, 10,000, 10,000) = **10,000 A**. R-03: 10,000 ≥ 10,000, pass. Job: **pass**.

**J. Unreviewed rules never pass.** As I, but every rule is unreviewed.
- R-01, R-02, R-03, R-04 and R-07 would pass, so each becomes needs review. R-05 is not applicable; R-06 and R-08 pass and become needs review. Job: **needs review**, computed SCCR still 10,000 A.

**K. Unknown rating.** As I, but MC-10's basis is unknown with no SCCR.
- Known ratings: 25,000 and 10,000; lowest known 10,000 ≥ 10,000. MC-10 is unknown, so R-01, R-02 and R-03 are **needs review**; no computed SCCR. Job: **needs review**.
- As H with MC-10 unknown: lowest known is OL-5 at 5,000 < 10,000, so R-03 **fails** anyway. Job: **fail**.

**L. Defaulted rating.** As I, but MC-10's basis is defaulted (stored value still 10,000).
- Lowest = 10,000; R-02 passes with the reason "MC-10 uses a defaulted rating of 10000 A, not a marked one." Job: **pass**.

**M. Breaker with both ratings; control parts ignored.** As I, but CB-25 also has an SCCR of 8,000 A, marked; and a control-circuit relay CR-1 rated 1,000 A, marked, is added.
- CB-25 counts at min(25,000, 8,000) = 8,000. CR-1 is control circuit and does not count. Lowest = **8,000 A** < 10,000: R-03 **fails**. Job: **fail**.

**N. UL status.** As I, but OL-10 is Classified: R-04 **fails**. With no UL status: R-04 **fails**. A control-circuit part with no UL status does not count.

**O. Envelope.** As I, with a UL 891 family, required voltage 100 V and required SCCR 10,000 A.
- Envelope 100 V and 10,000 A: both equal the requirement, R-05 pass. Job: **pass**.
- Envelope SCCR 9,999 A: 10,000 > 9,999, R-05 **fails**. Envelope voltage 99 V: R-05 **fails**.
- Envelope voltage or SCCR empty on the UL 891 family: R-05 **needs review**.
- UL 508A family with no envelope: R-05 not applicable.

**P. Pending receipt.** As I, but OL-10 has no stock; its PO line has 0 open and a pending receipt of 1. R-06 **needs review**. If the same happens on a control-circuit line, R-06 passes.

**Q. Revision agreement.** As I, but the drawing is at revision B: R-07 **fails**. Separately: no design revision record at A; no bill of materials lines at A; no routing at A. Each **fails** R-07 with its own reason.

**R. Tested combination.** As I, with CB-25 flagged `combination_rated`: R-08 **needs review**. The same flag on a control-circuit part does not count.

## Cases

1. Example H: Tennant's example computes 5,000 A, set by OL-5, and fails R-03.
2. Example I: the 10 kA relay raises the rating to 10,000 A and the job passes; equal to the requirement passes.
3. Example J: with unreviewed rules no rule passes and the job is needs review.
4. Example K: an unknown rating is needs review and never a pass; a known rating below the requirement still fails.
5. Example L: a defaulted rating counts at its stored value and is flagged.
6. Example M: a device's lower SCCR counts; control-circuit parts do not count; parts at other revisions do not count.
7. Example N: R-04 fails for Classified and for no UL status on the power circuit only.
8. Example O: the envelope passes at its limits, fails above them, needs review when empty on UL 891, and is not applicable otherwise.
9. Example P: a pending receipt on a power-circuit line is needs review; on a control line it is not.
10. Example Q: each revision mismatch fails R-07 with its own reason.
11. Example R: a combination-rated power-circuit part is needs review; on a control line it is not.
12. A job with no power-circuit parts is needs review under R-01.
13. Every rule result has at least one reason; job status precedence is fail, then needs review, then pass.
14. `shop/rules.json` holds exactly the rules the engine applies, each with an ID, statement, source, reviewer, reviewed date and status. Every rule started unreviewed; each now records Graham's review on 2026-12-11 (D-049).
15. `GET /api/jobs/<job_number>/compliance/?as_of=YYYY-MM-DD`, `GET /api/compliance/` and `GET /api/rules/` return the results; they require a signed-in user, an unknown job is 404, and a bad date is 400.
16. The component import accepts an optional `combination_rated` column, false when absent.
17. The committed OpenAPI schema is up to date.

## Definition of done

`.venv\Scripts\python.exe -m pytest` and `.venv\Scripts\python.exe -m ruff check .` pass, `manage.py makemigrations --check` reports no missing migrations, the schema generates without warnings, and CI passes on the pull request. Every case above has a test, every rule has at least one passing and one failing (or needs review) test, and each worked example's expected values match the arithmetic shown here.
