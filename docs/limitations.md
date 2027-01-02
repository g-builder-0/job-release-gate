# Limitations

Job Release Gate supports a decision. It is **not a UL compliance determination**, and it must not be used to release real equipment.

Four things to know first:

1. **All data is synthetic.** The jobs, parts, customers and suppliers are invented, and no real ERP or outside service is connected.
2. **The rules are simplified, and they are not quoted from the standards.** Graham, who built this as a software developer, reviewed each one; no review by a licensed engineer is recorded. Only five numbers come from UL 508A and UL 891; they are listed in [the traceability table](traceability.md).
3. **The procedures are assumed.** They are not any real company's. [The assumptions register](assumptions.md) says which parts are known and which are guesses.
4. **Unknowns stop a job.** A missing rating or an unverified receipt sends a job to review. The tool never passes a job by guessing, but it cannot notice data that is wrong and looks right.

## Compliance and ratings

- The compliance rules are a deliberate simplification of the real short-circuit current rating analysis. They support decisions and are not a UL compliance determination.
- Voltage is not part of the rating calculation, and the envelope check cannot test current, because jobs have no current field.
- Tested combinations (current-limiting devices and series-rated pairs) are only flagged for an engineer; their rating is not worked out.
- Outside the family's envelope always fails: a tested design that would allow it is not recorded.
- Only two default ratings from UL 508A Table SB4.1 are used, each stored on its part. The app does not hold the table or apply defaults itself.
- The app does not check work-center names against a list, and does not record the conditions of use of a UL Recognized part.
- Rule sources name the decision behind each rule. Only R-01 names a published example, and none cites a clause of a standard.
- A rule marked reviewed in `shop/rules.json` stays reviewed if its wording is edited. Only approvals made in the app are tied to the exact wording.
- Compliance is worked out on each request and not stored.

## Supply and dates

- The tool trusts the ERP to send only parts a job could use right now (D-152). If the stock file counts rejected, quarantined or scrapped parts, the tool cannot notice, and it can show a job as ready without enough usable parts.
- Released jobs claim parts ahead of open ones from the ERP's stock and purchase orders, less what the ERP reports as already issued to them (`quantity_issued`, D-150). If the ERP does not send that column, a released job claims its whole bill of materials again, and an open job can be blocked for parts that are on the shelf.
- Parts issued to a job that is still open are not counted for it, so it can show a shortage of parts it already has (D-151).
- The tool trusts the ERP's job status (D-153). If work starts before the job is marked released in the ERP, the tool still sees the job as open, and a higher-priority job can claim its parts. The same is true between a release in the ERP and the next import.
- The tool gives a verdict but cannot release a job or stop a release. A person releases the job in the ERP, and nothing there shows whether they read the verdict. The import brings in the new status, not who released the job or when.
- A released job's shortages are listed only on the Shortages and Backlog screens (D-154). If the ERP does not send `quantity_issued`, the list can show parts the job already has.
- The Receiving screen and the delivery timeline still leave out what released jobs are waiting for.
- If a job is released before all its parts are here, and an open purchase order covers the missing part, no screen shows that the job is waiting. It leaves the release board, and the Shortages screen lists only parts that nothing covers, even if the purchase order has no confirmed date.
- The tool counts open purchase orders before receipts that wait for verification (D-029). If files are imported between a delivery's arrival and its verification, a job can be planned on a later purchase order for the same part and wrongly show as at risk until the receipt is verified.
- Ship dates are only as good as the ERP's capacity numbers and routing hours. The Work centers screen warns when they drift from the hours worked (D-172), but only for the last 4 weeks, and only if the ERP sends those hours.
- The schedule is an estimate of when work fits. It does not tell the floor what to do next, and the floor may work in another order (D-169).
- One person works on a job at a time at a work center (D-161), and a step is not paused when people are away (D-206). Where the floor shares or pauses work, dates come out later than needed.
- A change to one job can move the dates of less urgent ones. Approving a substitute, for example, gives a job its turn at the work centers, and jobs behind it can ship later. The approval screen shows only the job with the substitute.
- A job with an unfixed compliance problem takes no work-center time from other jobs (D-224), so the other jobs' dates do not warn that they may move later once it is fixed. Its own dates assume that it is fixed today and that no other such job is.
- Work at a released job with no hours reported is counted in full. If the ERP sends hours late, the floor looks busier than it is.
- Released jobs still get no ship date or page of their own. Only their steps that have run over are shown.
- A part with no supply gives its job no date. The shortage list shows an estimated arrival from the part's lead time, in calendar days from the as-of date, marked as an estimate and not a promise (D-146, D-147); no job takes a date from it.
- The delivery timeline moves one delivery at a time, so it does not say what happens when two are late together. It starts from each supplier's latest promised date but does not say how likely a delay is.
- A supplier's or carrier's latest date counts at once (D-109). A wrong message changes verdicts until a newer one corrects it; there is no buyer check first.
- Delivery updates use one shared secret for every sender, so the tool cannot tell senders apart by key, and the `sender` field is taken on trust. Stopping one sender means changing the secret for all of them. A captured message can be sent again, but its `message_id` makes the repeat change nothing.
- "Latest wins" compares the senders' own clocks (`sent_at`, D-112). A `sent_at` more than 5 minutes ahead of the server fails (D-111), but two senders whose clocks differ by less than that can have their updates about the same line applied in the wrong order if they send them within those minutes. Updates from one sender are always in order.
- An update is about a whole purchase-order line; a partial shipment cannot be described. An "arrived" line is not stock: the job needs review until the receipt comes with an import and receiving verifies it (D-124).
- The tool allows one working day to verify every delivery (D-221). If receiving takes longer, ship dates are too early. If a delivery is verified on the day it arrives, the tool knows only after the next import. The working day is Monday to Friday, so a holiday is not skipped (D-222).
- After a supplier's update, the supplier's date stays in use while the line is open, even if a later import brings a different ERP promised date.
- A supplier's confirmation reaches the tool only through the ERP import's promised date or a delivery update; it cannot be recorded in the tool. A line with no confirmed date is left off the delivery timeline, because it has no date to be late against (D-133).
- "Today" for a delivery update is the server's date in UTC. The screen refreshes each minute; updates are not pushed to it.
- The timeline's sentences are about dates only. A job that is blocked or needs review is still named when a late delivery would make it miss its promised date.
- Coverage is worked out on each request and not stored, and every request evaluates all jobs.

## Substitutions and records

- Approval of a substitute is refused if the job fails any rule, including one the substitute has nothing to do with. That other problem must be fixed first. The request screen says so beforehand but cannot tell which kind it is.
- Nobody can approve their own request (D-094), but the check compares user accounts: it cannot tell when one person uses two. Approvals made before this check was added still stand.
- A substitution request cannot be withdrawn, and an approved substitution that still applies, or an in-app rule approval, cannot be revoked in the app. The approved-alternates table is changed only by import.
- An approval covers one exact swap (D-173). The tool notices that the ERP put a different part on a line only if the line has an approved substitute. A part swapped in the ERP on any other line is taken as the original, so R-09 does not compare it with the part it replaced.
- An approval belongs to one revision of a job. When a job moves to a new revision, its earlier approvals do not apply and nothing asks for a review, even if the new revision has a different part on the same line.
- The ERP sends only the new part number, not who changed it or why. The engineer's reason for confirming it is recorded as typed; the tool cannot tell a good reason from a poor one.
- When an approval stops applying, the tool does not say whether the substitute was already pulled for the job.
- A request on a job that is not open cannot be opened (D-199); its history is in the audit trail.
- An approved substitution is not sent back to the ERP. Pick lists, travelers and inventory in the ERP still show the original part, so someone must enter the deviation there or tell the floor.
- Release verdicts are worked out on each request and not stored, so a past verdict cannot be looked up later; the audit trail records the changes behind it.
- Times on screen are in the browser's local time, with the zone named, such as "2027-01-04 06:00 CST" (D-128). Recorded dates, such as in-app rule review dates, are in UTC, so something done in the evening in the United States can show the next day's date.
- The audit trail covers changes made in the app and by the user and role commands. Importing ERP data, which can change stock, ratings and approved alternates, is not recorded in it. No screen shows the trail; read it at `/api/audit/`.
- Audit records are protected from edits and deletes made through the application, not from direct changes to the database.

## Data and importing

- The seed data holds only ERP records. Substitutions are requested and approved in the app, so J-116 starts blocked and becomes ready with deviations once its alternate is approved.
- The seed data leaves each part's voltage and current ratings empty; no rule reads them.
- One wrong row refuses the whole set, so a single mistake in the ERP keeps every job on the last good data until it is fixed. The screens show when that data was imported, but nothing warns that it is old.
- A job missing from the files is no longer used, even if it was dropped by mistake (D-190). Its parts are then free for other jobs, and another job could look ready because of it. The import names every dropped job, but only whoever runs the import sees that message.
- The import cannot tell a file that was cut short from a complete one, unless a row in another file names a missing record.
- While an import is being saved, someone saving a change at the same moment may have to wait a few seconds or try again.

## Screens

- "Today" comes from the clock of the computer showing the page. A display with the wrong date shows verdicts for the wrong day. The server cannot supply the date until it knows the shop's time zone.
- The warehouse screen is read-only: receipt verification is still recorded in the ERP and imported. Labels are not modeled, so the data technician's screen does not list them.
- The shortage screen lists only the purchase-order lines and receipts claimed for a short part, and the receiving screen lists only those that an open job is counting on, as worked out by coverage. Open lines no job needs do not appear.
- The data problems screen treats R-02 and R-07, and a missing bill of materials or routing, as data problems; that list is set in the front end.
- The screens are designed for a wide monitor and a full-screen display; they are not laid out for phones. Below about 1366 pixels wide, some tables may need scrolling sideways.

- **Next step** names one step, the first in a fixed order, even when a job has several problems. It does not check that the step would solve them.
- The sidebar's data-problem count is of jobs, while that screen lists each problem, so the screen can have more rows than the count.

## Running it

- Settings are for local development only. The secret key is random on each start unless `DJANGO_SECRET_KEY` is set.
- Users and roles are added with management commands; there is no user management screen, and no way to change a password in the app.
- The screens run only on the Vite development server in front of Django's development server. Django does not serve the built screens, and nothing is set up for deployment.
- The GitHub checks report a result but do not block a merge: `main` has no branch protection.
- The git rules in `.claude/settings.json` apply only to Claude Code. They do not protect `main` on GitHub.
- The demo data for the walk-through is built from the Slice 3 and 4 worked examples; it is not the shop's seed data.

## Simulated ERP

- It shows that the tool's forecast agrees with a shop that follows the tool's own plan. It does not show that a real shop works that way.
- It releases a job only when the verdict is ready or ready with deviations (D-216, D-218), so a job that is at risk is never built unless a test releases it.
- It does not create new jobs or purchase orders, reschedule a late delivery, send approved substitutions back (D-061) or invent random problems (D-217).
