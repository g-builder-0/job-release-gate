# Screenshots

Pictures of the running screens, taken by `npm.cmd run screenshots` in `frontend/` against the synthetic demo data in `tests/demo_shop.py` (the work centers, delivery timeline and delivery updates use the seed data), as of 2027-01-04. Each screen is shown at 1920 × 1080 (a wide monitor or shop-floor display, file names ending `-1920`) and 1366 × 768 (a laptop, `-1366`). All data is synthetic.

| File | What it shows |
|------|---------------|
| `sign-in-*.png` | The sign-in screen. |
| `release-board-*.png` | The production supervisor's release board: a count per verdict that filters the list, and every job's verdict, ready jobs first, with all its reasons. |
| `release-board-full-screen-*.png` | The same board in full-screen mode for a shop-floor display. |
| `shortages-*.png` | The buyer's shortages: PB-1 blocks J-84, with the purchase-order line and receipt already counted, and each part's estimated arrival marked as an estimate, not a promise. |
| `job-1366.png`, `job-1920.png` | Job J-80 as a buyer sees it: blocked by R-03, with the next step, the part that causes the problem labeled, and the passing rules behind a count. |
| `job-propose-*.png` | The same job with the form to propose a substitute for OL-5 open. |
| `substitution-reviews-*.png` | The engineer's queue of substitution requests. |
| `substitution-request-refused-*.png` | The request for OL-5 on J-81, which cannot be approved, with R-03's reason, and the verdict before and after. |
| `data-problems-*.png` | The data technician's list: J-85's drawing revision does not match. |
| `work-centers-*.png` | The production supervisor's work centers on the seed data: J-122's Wiring step has run over, and Wiring steps took more hours than planned. |
| `receiving-*.png` | The warehouse's pending receipts and open purchase-order lines, with the jobs waiting for each. |
| `backlog-*.png` | The planner's counts by verdict, late ship dates and the shortages behind blocked jobs. |
| `delivery-timeline-*.png` | The planner's delivery timeline on the shop's seed data: how late each delivery can be, beside the calendar. J-121 waits for a delivery with no confirmed date, so it has no ship date and its delivery is not on the calendar. |
| `delivery-timeline-late-*.png` | The same screen after choosing "PO-303 line 1 is 13 or more days late": J-218 and J-224 ship late. |
| `delivery-updates-*.png` | The buyer's delivery updates on the seed data, after three synthetic messages, in one table: a new date for PO-303 line 1 that moved J-218 from ready to at risk, an older message for the same line that was ignored, and a message about PO-310, which does not exist, that failed, is marked in red, and can be tried again. |
| `rules-*.png` | The rules with their sources, proposers and review status; R-09 shows unreviewed because the demo uses a copy of the rules with R-09 set back to unreviewed (D-078). |
