# Slice 6 spec: documentation and demonstration

**Status:** Done

## Goal

Someone who has never seen the project can understand what it does, why each decision was made, what was checked, and what is simulated. A short recorded demonstration shows a blocked job become ready through a substitution, and a bad substitute being stopped. All data is synthetic.

## In scope

- A README that starts with what "release" means, gets the app running on the seed data in order, and has a section titled "How this was built with agents".
- `docs/role_guides.md`: one short guide per role, answering "how would I use this on a working morning?"
- `docs/traceability.md`: where each rule comes from and which tests prove it.
- `docs/assumptions.md`: what the project assumes about the shop, each marked evidenced, decided, inferred or unknown, with what would settle it.
- `docs/limitations.md`: what is simulated, simplified or missing.
- A demonstration of at most three minutes on the seed data, scripted so it can be re-recorded, with its written script in `docs/demo/README.md`.

## Out of scope

- `docs/domain_primer.md`. Graham writes it.
- Entries in `docs/intervention_log.md`. Graham owns it.
- New features, and any change to how the rules or the verdict work.
- Spoken narration. The recording has captions on screen.

## Worked example

The demonstration uses jobs J-108 and J-116 of the seed data, as of 2027-01-04. Their expected results are in the Slice 1 plan (situations 8 and 16):

| Step | Who | What happens | Expected |
|------|-----|--------------|----------|
| 1 | Production supervisor | Opens the release board | J-108 and J-116 are blocked: "Short 1 of CB-8." and "Short 1 of CB-16." |
| 2 | Buyer | Proposes CB-10 for CB-8 on J-108 | After: blocked |
| 3 | Buyer | Proposes CB-25 for CB-16 on J-116 | After: ready with deviations |
| 4 | Engineer | Tries to approve CB-10 | Refused by R-09: "CB-10 interrupts 10000 A, below the 25000 A of CB-8." |
| 5 | Engineer | Rejects CB-10 with a reason | Rejected |
| 6 | Engineer | Approves CB-25 with a reason | Approved |
| 7 | Production supervisor | Opens the release board | J-116 is ready with deviations; J-108 is still blocked |

## Cases

1. Every relative link in the README and in `docs/` points to a file that exists.
2. The traceability table has one row per rule in `shop/rules.json`, with the same source and reviewer, the function that applies it, and only tests that exist.
3. The role guides cover every role in `accounts/roles.py`.
4. The demonstration's steps give the expected results above in the running app.
5. The recording lasts at most three minutes and says in its first minute that the data is synthetic.
6. The README's setup steps, followed in order on an empty database, end with the seed data on screen.

## Definition of done

Cases 1 to 4 run as tests, and in GitHub's checks. Cases 5 and 6 are checked by hand and recorded in the plan. The full test suite and linters pass. A reader who has seen only the documents can answer: what does it do, why was it decided that way, what was checked, and what is simulated?
