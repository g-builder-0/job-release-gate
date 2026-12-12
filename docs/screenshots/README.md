# Screenshots

Pictures of the running screens, taken by `npm.cmd run screenshots` in `frontend/` against the synthetic demo data in `tests/demo_shop.py`, as of 2027-01-04. Each screen is shown at 1920 × 1080 (a wide monitor or shop-floor display, file names ending `-1920`) and 1366 × 768 (a laptop, `-1366`). All data is synthetic.

| File | What it shows |
|------|---------------|
| `sign-in-*.png` | The sign-in screen. |
| `release-board-*.png` | The production supervisor's release board: a count per verdict that filters the list, and every job's verdict, ready jobs first, with all its reasons. |
| `release-board-full-screen-*.png` | The same board in full-screen mode for a shop-floor display. |
| `shortages-*.png` | The buyer's shortages: PB-1 blocks J-84, with the purchase-order line and receipt already counted. |
| `job-*.png` | Job J-80 as a buyer sees it: blocked by R-03, with the form to propose a substitute for line 3 open. |
| `substitution-reviews-*.png` | The engineer's queue of substitution requests. |
| `substitution-request-refused-*.png` | An engineer's approval of OL-5 for J-81 refused, with R-03's reason, and the verdict before and after. |
| `data-problems-*.png` | The data technician's list: J-85's drawing revision does not match. |
| `receiving-*.png` | The warehouse's pending receipts and open purchase-order lines, with the jobs waiting for each. |
| `backlog-*.png` | The planner's counts by verdict, late ship dates and the shortages behind blocked jobs. |
| `rules-*.png` | The rules with their sources, proposers and review status; R-09 shows unreviewed because the demo uses a copy of the rules with R-09 set back to unreviewed (D-078). |
