// Synthetic API payloads for component tests. Values are illustrative, from no standard.
import type { JobCoverage, JobVerdict, Shortage } from "../api/types";

export function verdict(job_number: string, verdict: JobVerdict["verdict"], extra: Partial<JobVerdict> = {}): JobVerdict {
  return {
    job_number,
    verdict,
    supply_status: "on_time",
    compliance_status: "pass",
    promised_ship_date: "2027-01-20",
    ship_date: "2027-01-05",
    required_sccr_a: 10000,
    computed_sccr_a: 10000,
    deviations: [],
    reasons: [`${job_number} reason`],
    ...extra,
  };
}

export function coverage(job_number: string, extra: Partial<JobCoverage> = {}): JobCoverage {
  return {
    job_number,
    priority: 1,
    promised_ship_date: "2027-01-20",
    status: "on_time",
    start_date: "2027-01-05",
    parts_date: "2027-01-04",
    production_days: 1,
    steps: [],
    ship_date: "2027-01-05",
    reasons: [],
    lines: [],
    ...extra,
  };
}

export function shortage(part: string, jobs: string[], total_short = "1.000"): Shortage {
  return {
    part,
    total_short,
    lead_time_days: 10,
    estimated_arrival: "2027-01-14",
    most_urgent_priority: 1,
    jobs: jobs.map((job_number) => ({ job_number, short_quantity: "1.000", status: "open" as const })),
    counted: [],
  };
}
