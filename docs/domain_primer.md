# Domain primer

The shop's terms and rules in plain language. All data, including every job and part named here, is synthetic.

## 1. What this shop does

- **Control panel (UL 508A):** an enclosure of electrical parts that controls machinery, such as pumps or conveyors. Factories, water plants and machine builders buy them.
- **Switchboard (UL 891):** a larger assembly that takes in a building's or plant's power and distributes it to circuits. Large buildings and industrial sites buy them.
- **Release (job release):** clearing a customer manufacturing order to start production on the shop floor. It is not a software release or shipping a product.
- **Releasing too early is expensive.** A job can stop halfway for a missing part, be built to an old drawing, or be built with a part that is not safe for it.

## 2. The path of a job

Sales order → job → parts and drawings → release → production → shipping.

- A customer's sales order becomes a job. Engineering supplies the design, and buyers order the parts.
- Release is the last check before work starts. A problem is easier to fix before release than during production.

| Role | What they do here |
|------|-------------------|
| Manufacturing data technician | Finds errors in the job data and corrects them in the ERP. |
| Buyer | Orders parts, finds shortages and proposes substitutes. |
| Electrical engineer | Approves or rejects substitutes, and judges what the rules cannot. |
| Production supervisor | Decides which jobs to start, and can propose substitutes. |
| Warehouse | Receives and verifies parts. |
| Planner | Watches the backlog and priorities, and can propose substitutes. |
| Rule approver | Approves the exact wording of each compliance rule. |

The ERP is the shop's main business system. It holds the jobs, parts, stock and purchase orders that this tool reads.

## 3. The job's paperwork

- **Bill of materials:** the list of parts and quantities needed to build a job, at a given revision.
- **Routing:** the ordered production steps for a job, with the work center and time for each.
- **Drawing:** the picture of how the parts are arranged and connected. The bill of materials says what to use, the drawing says where it goes, and the routing says how to build it.
- **Revision:** which version of the design a document belongs to, such as A or B.
- **ECO (engineering change order):** the approved record that changes a design and moves it to a new revision. The revision is which version; the ECO is how it got there.
- **Everything must be at the same revision (R-07).** If the drawing is at B and the job is at C, the shop could build the wrong design. J-105 is blocked for this reason.
- **Assembly family:** a group of products built to the same standard and sharing the same limits. An alternate part approved for one family is not approved for another.

## 4. Parts and supply

- **Stock:** verified, usable parts already in the building.
- **Purchase order:** the shop's order to a supplier for parts.
- **Sales order (customer order):** a customer's order for a finished product, which the shop fills with a job. Purchase orders bring parts in; sales orders send products out.
- **Receipt:** the record that parts arrived.
- **Verification:** the check that the parts received are usable. A part that has arrived does not count as stock until it is verified.
- **Shortage:** a job needs more of a part than stock, purchase orders and receipts waiting for verification can supply.
- **Lead time:** how long a supplier takes to deliver a part once it is ordered.
- **Promised date:** when the customer was told the job would ship.
- **Earliest ship date:** when the job can actually ship, counting the working days of production after its last part arrives. If this is later than the promised date, the job is at risk.
- **Scarce parts go to the most urgent job first.** Ties go to the earlier promised date, then to the job number. A job can be short of a part that is on the shelf, because a more urgent job has claimed it.

## 5. Electrical safety terms

- **Fault current:** the very large current that flows when electricity takes a path it should not, as in a short circuit. It is like a burst pipe: far more flows than in normal use, and it does damage until something shuts it off.
- **Overcurrent protective device:** a fuse or circuit breaker that opens a circuit when the current is too high.
- **Interrupting rating:** the highest fault current an overcurrent protective device can safely break at a stated voltage. It describes the device, not the whole assembly.
- **SCCR (short-circuit current rating):** the highest fault current a component or assembly can safely withstand at a stated voltage.
- **The difference:** interrupting rating is what a protective device can safely stop; SCCR is what the equipment can safely withstand. A breaker with a high interrupting rating does not give the whole panel a high SCCR.
- **Power circuit:** carries the main power to the load, such as a motor.
- **Control circuit:** carries the low-power signals that switch the power circuit on and off. Only power-circuit parts count toward the assembly's SCCR.
- **Marked rating:** stated on the part by its manufacturer.
- **Defaulted rating:** an assumed value from the standard, used when the part has no marking.
- **Unknown rating:** neither of these is available. An unknown rating never passes; it needs a person.
- **Listed vs. Recognized:** a UL Listed product is evaluated for use on its own. A UL Recognized component is evaluated only for use inside other equipment, under stated conditions.
- **Rating envelope:** the highest voltage and SCCR allowed for an assembly family. A job that requires more than its family allows is blocked. The values and their sources are in [the traceability table](traceability.md#values-taken-from-standards).

## 6. How the ratings combine

- **The weakest link sets the rating.** An assembly is only as strong as its lowest-rated power-circuit part.
- **Improving any other part does not help.** Only replacing the weakest part can raise the assembly's rating.

Worked example: synthetic job J-104, which requires 10,000 A.

| Power-circuit part | Counts at |
|--------------------|-----------|
| Circuit breaker CB-25 | 25,000 A (interrupting rating) |
| Motor controller MC-10 | 10,000 A (SCCR) |
| Overload relay OL-5 | **5,000 A** (SCCR) |
| Terminal block TB-10 | 10,000 A (SCCR) |

The assembly is rated 5,000 A. That is below 10,000 A, so the job is blocked, even though the breaker is rated 25,000 A.

- **Current-limiting device:** a fuse or breaker that cuts off a fault so quickly that the parts after it see less current.
- **Series-rated pair:** two protective devices tested together, one after the other. Their combined rating applies only to that exact pair.
- **An engineer must judge tested combinations (R-08).** They can make the weakest-link answer wrong, and the result depends on the exact parts that were tested. The tool flags the job and does not guess.

## 7. Substitutions

- **Substitute:** a different part proposed in place of the one on the bill of materials.
- **Approved alternate:** a substitute an engineer has already accepted for a part, within one assembly family.
- **Deviation:** an approved substitution on one job. It records that the job is built differently from its bill of materials, and why.
- **A part that fits is not always safe.** On J-108, breaker CB-10 is the same frame size as CB-8, but it interrupts 10,000 A instead of 25,000 A. The panel's weakest link would still meet the requirement, so only a check on the breaker itself (R-09) catches the problem.
- **The requester cannot approve.** A second person must check the choice, so one person's mistake does not reach the shop floor.

## 8. The five verdicts

A job gets the first of these that applies, from the top.

| Verdict | Meaning | Example |
|---------|---------|---------|
| Blocked | A rule fails, or a part is short. | J-105: the drawing is at the wrong revision. |
| Needs review | Something is unknown or needs a person's judgment. | J-109: a part has no known rating. |
| At risk | It can be built, but would ship after the promised date. | J-113: a part arrives too late. |
| Ready with deviations | Ready, using at least one approved substitute part. | J-116, once CB-25 is approved to replace CB-16. |
| Ready | Parts are covered, every rule passes, and it ships on time. | J-101. |

When something is missing or unclear, the tool sends the job to a person. It never passes one by guessing.

## 9. What this tool doesn't decide

- **It supports a decision; it is not a UL compliance determination.** Its rules are a simplified version of the real analysis.
- **It does not replace the engineer.** Tested combinations, unknown ratings and substitutes still need a qualified person.
- **It cannot spot data that is wrong but looks right.** It is only as good as the records it reads.
- **All data is synthetic.** The tool must not be used to release real equipment.
