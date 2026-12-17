# Slice 9 spec: screens that show what to do next

**Status:** Done

## Goal

Shorten the path from "this job is blocked" to "here is what to do". The job screen points at the part that causes the problem and names the next step, the request screen says beforehand when approval is impossible, and the sidebar shows what is waiting. All data is synthetic.

## In scope

1. A plain label on each part that has a problem, and one on a part with a defaulted rating.
2. One next step under the verdict, with a button when the signed-in user can act on it.
3. A shorter job screen: passing rules collapsed, empty sections left out.
4. A warning in place of the Approve button when approval would be refused.
5. Counts in the sidebar of what is waiting on each screen.

## Out of scope

- Any change to a rule, a verdict or who may do what.
- Suggesting alternates, customers on the board, date formats and icons.
- The wording of the reasons the server already sends.

## Part labels

The server names each power-circuit part with a problem, so that the screen does not read it out of a sentence.

| Kind | When | Rule | Label |
|------|------|------|-------|
| `rating_too_low` | Its rating is below the job's required rating | R-03 | Rating too low: 5,000 A, needs 10,000 A |
| `rating_missing` | It has no known rating | R-02 | Rating missing |
| `engineer_check` | It is current-limiting or one of a series-rated pair | R-08 | Engineer must check |
| `not_listed` | It is neither UL Listed nor UL Recognized | R-04 | Not UL Listed or Recognized |
| `substitute_refused` | It is an approved substitute that fails R-09 | R-09 | Substitute not acceptable |
| `rating_defaulted` | Its rating is an assumed one. A note, not a problem | R-02 | Default rating used: 10,000 A |

A short line is labeled "Short" and the quantity, from coverage. A part with no problem has no label.

## Worked examples

From the seed data, as of 2027-01-04, and the demo data (`tests/demo_shop.py`). Every value is already in an earlier worked example.

| Job | Expected part problems |
|-----|------------------------|
| J-80 (demo) | Line 3, OL-5, `rating_too_low`, 5,000 A |
| J-101 | None |
| J-104 | OL-5 `rating_too_low` |
| J-106 | DB-NL `not_listed` |
| J-109 | DS-U `rating_missing` |
| J-110 | OL-D `rating_too_low` and `rating_defaulted` |
| J-111 | FU-CL `engineer_check` |
| J-201 | TB-D `rating_defaulted` |
| J-108 with CB-10 for line 1 | CB-10 `substitute_refused` |

Sidebar counts from the seed data: Shortages 3 (CB-8, CR-14, CB-16), Data problems 3 (J-105, J-109, J-118), Receiving 1 (REC-112), Substitution reviews and Rules none.

## Next step

The first row that applies. A step nobody can take in this tool is stated without a button.

| Order | Situation | Step |
|-------|-----------|------|
| 1 | R-07 fails, or the bill of materials or routing is missing | Correct the records in the ERP |
| 2 | R-05 fails | An engineer checks the job's requirements |
| 3 | A substitution request is waiting | An engineer, unless they made it, reviews it; everyone else waits |
| 4 | A part is too low, not Listed or Recognized, or short | Propose a substitute |
| 5 | A part's rating is missing | Enter it in the ERP |
| 6 | A tested combination | An engineer confirms it |
| 7 | R-05 needs review | Enter the family's envelope values |
| 8 | A receipt waits for verification | The warehouse verifies it |
| 9 | A purchase order is overdue | A buyer confirms a new date |
| 9b | A purchase order has no date confirmed by the supplier (added by Slice 13, D-135) | A buyer asks the supplier to confirm a date |
| 10 | A rule is unreviewed | A rule approver reviews it |
| 11 | At risk | Names the last part to arrive, or says the production time sets the date |
| 12 | Ready | Start production, telling the floor about any substitute |

Rows 1 and 2 come first because approval of any substitute is refused until they are fixed.

## Cases

1. Compliance lists the part problems in the table above, and none for control-circuit parts.
2. Every part problem agrees with its rule's result, for every job in the seed data.
3. A request says whether approval would be refused, with the same reasons as the refusal; a decided request gives none.
4. The job screen labels the part with the problem and no other part.
5. Each situation in the next-step table gives its step, and a button only to a role that can act.
6. The next step's button opens the form for the right line.
7. Passing rules are collapsed behind a count and can be shown; they start open for a data technician, so that task DT-2 keeps its click budget.
8. Empty deviations and requests sections are not shown.
9. When approval would be refused, the request screen says why and offers only Reject. When it would not, both buttons show.
10. If the server refuses an approval anyway, its message still shows.
11. The sidebar counts what is waiting, marks the user's own screens, says nothing for zero, and follows the "As of" date.
12. The counts update after a request, a decision and a rule approval, and disappear if they cannot be loaded.
13. Tasks DT-1 to RA-1 stay within their click budgets, every screen passes the accessibility check, and none scrolls sideways at 1366 pixels.

## Definition of done

Every case is a test. The full test suites, linters, schema check, demonstration check and GitHub's checks pass.
