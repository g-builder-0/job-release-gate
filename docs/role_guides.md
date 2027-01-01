# Role guides

How each person would use Job Release Gate on a working morning. All data is synthetic; the job numbers below are in the shop's seed data, as of 2027-01-04.

Everyone signs in and lands on the screen for their role. The sidebar opens any other screen; the bar above each screen jumps to a job by number and sets the "As of" date every screen uses. Anyone can read everything; only some roles can change things. Terms such as SCCR and interrupting rating are in [the glossary](../CLAUDE.md#glossary).

A job's verdict is one of five:

| Verdict | Meaning |
|---------|---------|
| ✓ Ready | Parts are covered, every rule passes, and it ships on time. |
| ≈ Ready with deviations | The same, using at least one approved substitute part. |
| ! At risk | It can be built, but would ship after the promised date. |
| ? Needs review | Something is unknown or needs a person's judgment. |
| ✕ Blocked | A rule fails, or a part is short. |

In the sidebar, a number beside a screen's name is how much is waiting there; it is amber on the screens for your role. On a job, **Next step** says what to do and who does it.

## Manufacturing data technician

**Your question:** what is wrong with the job data before release?

1. Start on **Data problems**. Each row names the job, the problem and what to fix.
2. Open the job to see every rule's result and every part.
3. Correct the record in the ERP. This tool does not edit ERP data; the fix arrives with the next import.

**Try it:** J-105 is listed because its drawing is at revision B and the job is at revision C. J-109 has a part with no known rating.

**You cannot change anything here.**

## Buyer

**Your question:** which shortages are doing the most damage?

1. Start on **Shortages**. The part that blocks the most jobs is first, with its lead time and anything already on order.
2. Open a blocked job. The part with the problem is labeled. If another part could do, choose **Propose a substitute** under **Next step**, or the button on any line, then enter the part number and say why.
3. Read the before and after verdicts. If "after" is still blocked, the substitute does not solve the problem.

**Try it:** CB-16 is short for J-116. Propose CB-25 for line 1.

**Delivery updates:** suppliers and carriers send new dates while the tool runs. Verdicts update as soon as a supplier sends a new date; the purchase order in the ERP keeps its old date until someone changes it there. Open **Delivery updates** to see which jobs each message changed. A failed message, for example one about a purchase order the ERP has not sent yet, is marked in red; after the next import, choose **Try again** on its row. If the screen says it is not set up, no updates are being received.

**You can:** propose substitutes and try failed delivery updates again. An engineer decides on substitutes.

## Electrical engineer

**Your question:** is each proposed substitute acceptable?

1. Start on **Substitution reviews** and open a request.
2. Compare the verdict before and after, and read the buyer's reason.
3. Give a reason, then approve or reject. If the job would fail any rule with the substitute in place, the screen says which and offers only **Reject**. If the substitute did not cause that problem, leave the request, have the problem fixed, and come back.
4. Look at jobs that need review for R-08. The tool cannot judge a tested combination, so you must. There is nowhere to record that judgment yet, so the job stays in needs review.

**Try it:** the list is empty until someone proposes a substitute. As a buyer, open J-108 and propose CB-10 for line 1. Then sign in as a different user, an engineer, and open it: it cannot be approved, because CB-10 has a lower interrupting rating than CB-8.

**You can:** approve or reject substitutes. If you made the request yourself, you can reject it, but another engineer must approve it. An approval cannot be undone in the app.

## Production supervisor

**Your question:** which jobs can start production?

1. Start on the **Release board**. Jobs that can start are at the top, most urgent first.
2. Choose a count, such as **Blocked**, to list only those jobs, and read the "Why" column.
3. For "ready with deviations", tell the floor which part was replaced. The ERP's pick list still shows the original.
4. Use **Show full screen** for a shop-floor display. The board refreshes every minute.
5. Open **Work centers** to see steps that have used all their planned hours and are not finished. The tool allows each one more working day. If you know it needs longer, choose **Set days** and give a reason; jobs waiting for that work center then get later dates.
6. On the same screen, read the warnings about capacity. If a number of people or hours is wrong, have it corrected in the ERP.

**Try it:** J-113 is at risk because a part arrives on 2027-03-15, after the job was promised.

**You can:** propose substitutes, as a buyer can, and set how long a step that has run over still needs. No other role can set that.

## Warehouse

**Your question:** what is arriving, and which jobs are waiting for it?

1. Start on **Receiving**. Receipts waiting for verification are first, with the jobs that need them.
2. Verify the most needed receipt and record it in the ERP.
3. Check the open purchase-order lines for what is due.

**Try it:** receipt REC-112 is holding up J-112.

**You cannot change anything here.** The list shows only what some job is counting on.

## Planner

**Your question:** how healthy is the backlog?

1. Start on **Backlog**: how many jobs have each verdict, which ship late, and which shortages block jobs. Choose a count to see those jobs on the release board.
2. Open a late job and read its next step, which says whether it waits for a part or for its turn at a work center. The **Production** table shows when each step is done.
3. Remember that parts go to jobs in priority order. Changing a priority in the ERP changes who gets the stock, and who goes first at each work center.

4. Open **Delivery timeline** to see how late each delivery can be before a job misses its promised date. Choose a sentence to see that delay on the calendar. Use it to decide which supplier to call first.

**Try it:** the backlog shows one late job, J-113. On the delivery timeline, PO-303 line 1 can be 6 days late without harm; on the 7th day, J-218 misses its promised date.

**You can:** propose substitutes, as a buyer can.

## Rule approver

**Your question:** which compliance rules have been reviewed?

1. Start on **Rules**. Each shows its wording, its source, who proposed it and who reviewed it.
2. Ask the person who proposed a rule if its wording is unclear.
3. Approve a rule only if you agree with its exact wording. If the wording changes later, an approval made in the app no longer counts.

Until a rule is reviewed it can block a job or send it to review, but it can never pass one.

**Try it:** all nine rules are already reviewed, so there is nothing to approve in the seed data.

**You can:** approve rules. An approval cannot be undone in the app.
