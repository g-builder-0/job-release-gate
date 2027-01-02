# Assumptions

What this project takes to be true about the shop it serves, and how sure that is. The shop is fictional, so most of these would have to be checked with a real one before the tool could be used.

- **Evidenced:** there is a source that can be checked.
- **Decided:** Graham chose it for this project. That settles the design, not whether real shops work this way.
- **Inferred:** it seems likely, but no source was checked.
- **Unknown:** not known, and it matters.

| Assumption | Status | Basis, or what would settle it |
|------------|--------|--------------------------------|
| A control panel's short-circuit rating is worked out from its power-circuit components | Evidenced | UL 508A, SB4.1.1, supplied by Graham |
| An unmarked component is given an assumed rating from a table | Evidenced | UL 508A, SB4.2.2 and Table SB4.1, supplied by Graham |
| The lowest-rated part sets the panel's rating | Decided, with a published example | D-036; Tennant, Machine Design, 2006. The standard also allows current-limiting methods that raise it, which the tool sends to an engineer (D-038) |
| The same weakest-link method suits a UL 891 switchboard | Unknown | Nobody has checked UL 891 beyond its scope. Ask an engineer who builds switchboards |
| Parts should go to the highest-priority job first | Decided | D-025. Ask a planner how conflicts are settled in practice |
| The ERP's stock quantity is the physical on-hand quantity, before any reservations for jobs | Decided | D-148. Check what the ERP's stock export subtracts or adds |
| **Key contract with the ERP:** the ERP sends one stock total per part and has already removed every part that no job could use right now (rejected, quarantined, scrapped, already issued, or received but not yet verified). The tool trusts the total and cannot check it | Decided | D-152. For a part with some units in quarantine, compare the stock export with a count of the usable units on the shelf |
| The ECO process checks jobs already on the floor when a part changes, and this tool does not | Decided | Graham confirmed it (D-173). The tool will count the ERP's current part for a released job, but gives no warning that a different part may already be installed |
| The ERP corrects a receipt entered by mistake by changing its quantity or leaving it out of the next file, not by adding a second receipt with a negative quantity | Unknown | D-178 will refuse a file with a negative receipt. Ask how the ERP reverses a receipt, and for a sample export that contains one |
| The ERP can send the word `none` for a product family that has no voltage or short-circuit current limit | Unknown | D-179 will refuse a blank limit. Ask how the ERP records a family with no limit, and who enters the limits |
| The ERP exports all the files at the same moment | Unknown | D-181 will depend on it. If stock and purchase orders are exported at different times, a delivery in between can be counted twice, and the tool cannot detect it. Ask how the export is run |
| The ERP writes `none` as the interrupting rating only for parts that are not overcurrent protective devices | Unknown | D-186 will depend on it. If the ERP writes `none` for a real circuit breaker or fuse, the tool cannot tell that it is wrong. Ask who enters the ratings, and how they are checked |
| Each file the ERP sends contains every current record, not only the changes | Unknown | D-175 will depend on it: anything left out will be treated as closed or used up. Ask whether the ERP's exports are complete, and how a file that was cut off would be noticed |
| **Key contract with the ERP:** the ERP's job status is the true state of the shop floor, and a job is marked released in the ERP before work starts on it. The tool trusts the status and cannot check it | Decided | D-153. Compare the ERP's open jobs with the jobs being worked on |
| Someone reads the tool's verdict before releasing the job in the ERP. The person has a login to each system, or one person reads the verdict and another enters the release | Decided | D-153. Ask who releases a job today, and in which system |
| Issuing a part to a job lowers the ERP's on-hand quantity, and the ERP can report the quantity issued to each job | Decided | D-150. Issue a part in the ERP and compare the stock export before and after |
| No single production step takes dramatically longer than the others | Decided | D-149. Compare the hours per step on finished jobs |
| An ERP's open purchase-order quantity goes down when a part is received | Decided | D-024. Check the ERP's own documentation |
| Parts are not usable until a receipt is verified | Decided | D-028. Ask the warehouse |
| Receiving normally verifies a delivery on the next working day after it arrives, Monday to Friday | Decided | D-220, D-221. Compare the received dates and verified dates of recent receipts |
| An electrical engineer signs off a substitute | Decided | D-059. One person may not do both steps (D-094). Ask who signs off today |
| The seven roles match how the work is divided | Inferred | D-051. Ask who does each task; in a small shop one person may hold several roles, and a shop with one engineer needs someone else to make the requests |
| Checking readiness by hand is slow or error-prone enough to need a tool | Unknown | Ask how often a job starts and then stops for a missing part, a wrong revision or a rating problem |
| The ERP can export files in the shape the import expects | Unknown | Ask for a sample export |
| Jobs ship Monday to Friday, on the next weekday after the last day of work | Decided | D-026, D-204. Ask whether anything ships on the day it is finished |

## Production capacity

The tool uses each work center's limited hours to work out ship dates, so a wrong number here gives a wrong date and can give a wrong verdict (D-158). These are the assumptions behind those numbers. Capacity changes as people, shifts and machines change, so it must be checked periodically, not only once (D-159).

| Assumption | Status | Basis, or what would settle it |
|------------|--------|--------------------------------|
| Each work center has a known number of people, each working a known number of hours per working day | Unknown | D-161. The numbers in the sample data are invented. Ask who can state them for each work center |
| The ERP knows how many people work at each work center and their hours, and can export those totals without personal details | Decided | D-162, D-163. Ask whether the ERP's staff records name a work center, and for a sample export |
| Only one person at a work center works on a job at a time | Decided | D-161. Ask whether people share a job, above all on UL 891 switchboards, which are larger than panels |
| The hours in a job's routing are close to the hours the work really takes | Inferred | Compare routing hours with the hours recorded on finished jobs |
| Routing hours are hours of work for the whole job, not elapsed time | Inferred | D-026 divides them by the hours in a day. Ask who writes the routings |
| A job's steps are done in order, and a step starts only when the one before it is finished | Inferred | D-026 adds the steps up. Ask whether steps overlap in practice |
| Anyone or anything at a work center can do any job's step there | Unknown | Ask whether some jobs need a particular person or machine |
| People do not move between work centers to clear a backlog | Unknown | Ask the production supervisor |
| Rework, setup, waiting for inspection and absence are already allowed for in the hours | Unknown | Compare the time jobs really take with their routing hours |
| The ERP can report the hours worked on each step of a released job, and which steps are finished | Unknown | D-165 depends on it. Without it, a job that is nearly finished looks the same as one just started. Ask how the floor reports a finished step |
| The shop records the hours worked each day by job, step and work center, and the ERP can export them | Unknown | The capacity check depends on it (D-160). Ask how time is recorded on the floor, and for a sample export |
| A step that runs over needs about one more working day, unless someone with the authority says longer | Decided | D-166. A rule of thumb. Compare it with how long steps that ran over really took to finish |
| The floor works on waiting jobs in roughly the order the tool uses, and does not interrupt a step once it has started | Decided | D-169, D-170. Ask the production supervisor how the next job is chosen, and how often a job is set aside for a more urgent one |
| The ERP holds planned changes to each work center's people and hours, such as vacations, before they happen | Unknown | D-171 depends on it. An absence nobody has entered makes dates too early. Ask who enters planned absences, and how far ahead |
| The ERP can keep sending a closed day or an absence for 4 weeks after it is over | Unknown | D-211. Without it, the capacity check counts hours nobody was there to work, and warns for no reason. Ask whether past changes stay in the export |
