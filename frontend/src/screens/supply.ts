// Supply already counted for jobs, gathered from coverage. All data is synthetic.
import type { JobCoverage } from "../api/types";

export type Counted = {
  reference: string;
  kind: "purchase_order" | "pending_receipt";
  part: string;
  quantity: number;
  date: string | null;
  requested_date: string | null;
  jobs: string[];
};

/** Each purchase-order line and pending receipt that some job is counting on. */
export function countedSupply(jobs: JobCoverage[]): Counted[] {
  const found = new Map<string, Counted>();
  for (const job of jobs) {
    for (const line of job.lines) {
      for (const source of line.sources) {
        if (source.kind === "stock") continue;
        const reference = source.reference ?? "no reference";
        const key = `${source.kind}:${reference}`;
        const entry =
          found.get(key) ??
          { reference, kind: source.kind, part: line.part, quantity: 0, date: source.date, requested_date: source.requested_date, jobs: [] };
        entry.quantity += Number(source.quantity);
        if (!entry.jobs.includes(job.job_number)) entry.jobs.push(job.job_number);
        found.set(key, entry);
      }
    }
  }
  return [...found.values()];
}
