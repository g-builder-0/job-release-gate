# Slice 7 spec: clearer, better-looking screens

**Status:** In progress

## Goal

Every screen is easier to read and more pleasant to use on the shop's 43 synthetic jobs: the answer stands out, less space is spent on the frame, and the jobs a person wants are one click away. No rule, verdict or API changes. All data is synthetic.

## In scope

- A navigation sidebar and a one-line bar above each screen.
- Job counts by verdict on the release board that also filter it, and backlog counts that open the filtered board.
- A job screen that leads with the verdict, its reasons and the key figures.
- A refreshed look for tables, cards, forms, status and sign-in.

## Out of scope

- Changes to the API, the rules, the verdict or who may do what.
- Phone layouts and a dark theme.

## Cases

1. The release board shows a count for all jobs and for each verdict. The five verdict counts add up to the number of jobs.
2. Choosing a verdict lists only its jobs; choosing "All jobs" lists every job in the same order as before. The choice is in the page address.
3. A verdict with no jobs shows a plain message, not an empty table.
4. The board's refresh keeps the rows on screen while it loads. A failed refresh shows the error instead of old verdicts, and so does a changed date.
5. Full screen always shows every job, with the counts, and no filter controls.
6. Each count on the backlog opens the board with that verdict chosen.
7. The job screen lists compliance rules that did not pass before those that did.
8. The bar above each screen names the signed-in user's roles in words.
9. No screen scrolls sideways at 1366 pixels wide.
10. Every Slice 5 task still works within its click budget, with no accessibility errors found.

## Definition of done

Every case is a test except the general look, which is checked by eye from screenshots on the seed data. The full test suite and linters pass.
