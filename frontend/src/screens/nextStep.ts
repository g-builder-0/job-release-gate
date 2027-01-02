// The one next step for a job (D-099): the first row that applies in the Slice 9 spec's table.
// It only words what the engine already found; it decides nothing. All data is synthetic.
import type { JobCompliance, JobCoverage, JobVerdict, Line, SessionUser, Substitution } from "../api/types";
import { amps, quantity } from "../format";
import { DECIDERS, REQUESTERS } from "../routes";

export type Facts = {
  verdict: JobVerdict;
  compliance: JobCompliance;
  coverage: JobCoverage;
  requests: Substitution[];
  asOf: string;
  user: SessionUser | null;
};

export type Step = {
  text: string;
  /** Open the form for this line. */
  propose?: Line;
  link?: { to: string; label: string };
};

const WHO_PROPOSES = "A buyer, planner or production supervisor can propose a substitute.";

export function nextStep({ verdict, compliance, coverage, requests, asOf, user }: Facts): Step | null {
  const has = (allowed: readonly string[]) => !!user && user.roles.some((role) => allowed.includes(role));
  const canPropose = has(REQUESTERS);
  const status = (id: string) => compliance.results.find((r) => r.rule_id === id)?.status;
  const problem = (kind: string) => compliance.part_problems.find((p) => p.kind === kind);

  // 1 and 2. Approval of any substitute is refused until these are fixed.
  if (status("R-07") === "fail" || coverage.reasons.length > 0)
    return { text: "A data technician corrects the job's records in the ERP. The fix arrives with the next import." };
  if (status("R-05") === "fail")
    return { text: "An engineer checks the job's requirements: they are above what its assembly family allows." };

  // 3. A request is waiting, and can still be approved.
  const request = requests.find((r) => r.status === "requested" && !r.out_of_date);
  if (request) {
    const to = `/reviews/${request.id}`;
    return has(DECIDERS) && request.requested_by !== user?.username
      ? { text: `Review the substitute proposed for ${request.original_part}.`, link: { to, label: "Review the request" } }
      : {
          text: `Wait for an engineer to decide on ${request.original_part} → ${request.substitute}.`,
          link: { to, label: "Open the request" },
        };
  }

  // 4. A part that another part could replace.
  const replaced = new Set(verdict.deviations.map((d) => d.line_number));
  const faults = (line: Line) => {
    const kinds = compliance.part_problems.filter((p) => p.line_number === line.line_number).map((p) => p.kind);
    if (kinds.includes("rating_too_low"))
      return [`${line.part} is rated too low.`, `Propose a part rated at least ${amps(compliance.required_sccr_a)}.`];
    if (kinds.includes("not_listed"))
      return [`${line.part} is not UL Listed or Recognized.`, "Propose a part that is."];
    if (kinds.includes("substitute_refused")) return [`${line.part} is not an acceptable substitute.`, ""];
    if (line.status === "short")
      return [`${line.part} is short by ${quantity(line.short_quantity)}.`, "Order more, or propose a substitute."];
    return null;
  };
  const faulty = coverage.lines.filter(faults);
  const open = faulty.find((line) => !replaced.has(line.line_number));
  if (open) {
    const [what, how] = faults(open)!;
    return canPropose ? { text: `${what} ${how}`, propose: open } : { text: `${what} ${WHO_PROPOSES}` };
  }
  if (faulty[0])
    return {
      text: `An engineer looks at ${faulty[0].part}: it is already an approved substitute, and it still has a problem.`,
    };

  // 4b. The ERP replaced the part an approval was for (Slice 25, D-196).
  const outdated = requests.find((r) => r.status === "approved" && r.out_of_date);
  if (outdated) {
    const { erp_part: now, substitute, original_part: original } = outdated;
    const changed = `The ERP now lists ${now}, but ${substitute} was approved in place of ${original}.`;
    const to = `/reviews/${outdated.id}`;
    return has(DECIDERS)
      ? { text: `${changed} Check whether ${now} is right.`, link: { to, label: `Check ${now}` } }
      : { text: `${changed} An engineer checks whether ${now} is right.`, link: { to, label: "Open the approval" } };
  }

  // 5 to 7. Something is unknown or needs a person's judgment.
  const unrated = problem("rating_missing");
  if (unrated)
    return { text: `A data technician enters the marked rating of ${unrated.part} in the ERP. It arrives with the next import.` };
  const combination = problem("engineer_check");
  if (combination)
    return {
      text: `An engineer confirms the tested combination for ${combination.part}. This tool cannot record that yet, so the job stays in needs review.`,
    };
  if (status("R-05") === "needs_review")
    return { text: "A data technician enters the assembly family's envelope values in the ERP. They arrive with the next import." };

  // 8 and 9. Supply that cannot be counted on yet.
  const uncertain = coverage.lines.filter((line) => line.status === "needs_review").flatMap((line) => line.sources);
  const receipt = uncertain.find((source) => source.kind === "pending_receipt");
  if (receipt)
    return {
      text: `The warehouse verifies receipt ${receipt.reference} and records it in the ERP.`,
      link: { to: "/receiving", label: "Open Receiving" },
    };
  const overdue = uncertain.find((source) => source.kind === "purchase_order" && source.date !== null && source.date < asOf);
  if (overdue)
    return { text: `A buyer confirms a new date with the supplier for ${overdue.reference}, which is overdue.` };
  // 9b. No date confirmed by the supplier (Slice 13, D-135).
  const unconfirmed = uncertain.find((source) => source.kind === "purchase_order" && source.date === null);
  if (unconfirmed)
    return {
      text: `A buyer asks the supplier to confirm a date for ${unconfirmed.reference}, requested for ${unconfirmed.requested_date}.`,
    };

  // 10. A rule nobody has reviewed.
  const unreviewed = compliance.results.find((r) => r.status === "needs_review" && !r.reviewed);
  if (unreviewed)
    return {
      text: `A rule approver reviews ${unreviewed.rule_id}. An unreviewed rule cannot pass a job.`,
      link: { to: "/rules", label: "Open Rules" },
    };

  // 11. Late: the last part sets the start date, unless every part is already here or the job waits
  // for a work center.
  if (verdict.verdict === "at_risk") {
    const last = coverage.lines.reduce<Line | null>(
      (latest, line) => ((line.covered_date ?? "") > (latest?.covered_date ?? "") ? line : latest),
      null,
    );
    const places = [...new Set(coverage.steps.filter((step) => step.waits).map((step) => step.work_center))];
    const waits = `The job waits its turn at ${places.join(" and ")}. More people or hours there, or a higher priority, could bring the ship date forward.`;
    if (!last?.covered_date || last.covered_date <= asOf)
      return { text: `Every part is covered now. ${places.length ? waits : "The ship date is set by the production time."}` };
    return {
      text: `${last.part} is the last part the job can use, from ${last.covered_date}. An earlier delivery or a substitute could bring the ship date forward.${places.length ? ` ${waits}` : ""}`,
      ...(canPropose && !replaced.has(last.line_number) ? { propose: last } : {}),
    };
  }

  // 12. It can start.
  if (verdict.verdict === "ready") return { text: "This job can start production." };
  if (verdict.verdict === "ready_with_deviations") {
    const swaps = verdict.deviations.map((d) => `${d.substitute} replaces ${d.original_part}`).join(", and ");
    return { text: `This job can start production. Tell the floor that ${swaps}: the ERP still lists the original.` };
  }
  return null;
}

/** What the dates in a job's Production table mean. A blocked job, or one that needs review, has
 * dates only when a compliance problem is all that stops it (Slice 28, D-225). */
export function productionCaption(verdict: JobVerdict["verdict"]): string {
  return verdict === "blocked" || verdict === "needs_review"
    ? "When each step would be done if this job's problem were fixed today. Until it is fixed, no work-center time is set aside for the job."
    : "When each step is done, allowing for more urgent jobs. Estimates, not instructions to the floor.";
}
