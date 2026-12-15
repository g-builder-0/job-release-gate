// The delivery timeline's sentences, rows and calendar arithmetic (Slice 10). All data is synthetic.
import type { DeliveryRisk, JobCoverage } from "../api/types";
import { countedSupply, type Counted } from "./supply";

const DAY_MS = 86_400_000;
const MAX_TICKS = 10;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Days run in UTC, so a clock change cannot shift one. */
const utc = (date: string) => Date.parse(`${date}T00:00:00Z`);

export function daysBetween(from: string, to: string): number {
  return Math.round((utc(to) - utc(from)) / DAY_MS);
}

/** How many days the calendar shows: from the as-of date to the day after the last date. */
export function span(asOf: string, dates: (string | null)[]): number {
  return Math.max(0, ...dates.map((date) => (date ? daysBetween(asOf, date) : 0))) + 2;
}

/** A label every week, or every few weeks on a long calendar. */
export function ticks(asOf: string, days: number): { day: number; label: string }[] {
  const step = 7 * Math.ceil(days / 7 / MAX_TICKS);
  return Array.from({ length: Math.ceil(days / step) }, (_, index) => {
    const date = new Date(utc(asOf) + index * step * DAY_MS);
    return { day: index * step, label: `${MONTHS[date.getUTCMonth()]} ${date.getUTCDate()}` };
  });
}

/** One delivery and the first day on which its arrival makes these jobs late. */
export type Tip = { reference: string; promised: string; arrives: string; jobs: string[]; sentence: string };

function join(jobs: string[]): string {
  return jobs.length < 2 ? jobs.join("") : `${jobs.slice(0, -1).join(", ")} and ${jobs.at(-1)}`;
}

/**
 * One sentence per delivery and day, with each delivery's sentences together. The server sends
 * the fewest days to spare first, so the most urgent delivery leads.
 */
export function tips(asOf: string, risks: DeliveryRisk[]): Tip[] {
  const byDelivery = new Map<string, Map<string, DeliveryRisk[]>>();
  for (const risk of risks) {
    const days = byDelivery.get(risk.reference) ?? new Map<string, DeliveryRisk[]>();
    days.set(risk.first_late_date, [...(days.get(risk.first_late_date) ?? []), risk]);
    byDelivery.set(risk.reference, days);
  }
  return [...byDelivery].flatMap(([reference, days]) =>
    [...days].map(([arrives, group], index) => {
      const promised = group[0]!.promised_date;
      const jobs = group.map((risk) => risk.job_number);
      const when =
        promised < asOf
          ? `If ${reference}, already overdue, arrives on ${arrives} or later`
          : `If ${reference} is ${daysBetween(promised, arrives)} or more days late`;
      const misses = jobs.length === 1 ? "its promised date" : "their promised dates";
      const sentence = `${when}, ${join(jobs)} will miss ${misses}${index > 0 ? " too" : ""}.`;
      return { reference, promised, arrives, jobs, sentence };
    }),
  );
}

const orders = (jobs: JobCoverage[]) => countedSupply(jobs).filter((c) => c.kind === "purchase_order");

export type Delivery = Counted & { date: string };

/** Deliveries some job counts on, by promised date. */
export function deliveries(jobs: JobCoverage[]): Delivery[] {
  return orders(jobs)
    .filter((entry): entry is Delivery => entry.date !== null)
    .sort((a, b) => a.date.localeCompare(b.date) || a.reference.localeCompare(b.reference));
}

/** Jobs that wait for a delivery: earliest to ship first, no ship date last. */
export function waitingJobs(jobs: JobCoverage[]): JobCoverage[] {
  return jobs
    .filter((job) => orders([job]).length > 0)
    .sort((a, b) => (a.ship_date ?? "9999").localeCompare(b.ship_date ?? "9999"));
}
