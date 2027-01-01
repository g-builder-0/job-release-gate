// Words, symbol and tone for every status the API sends (D-069). All data is synthetic.
import type { Status, Verdict } from "./api/types";

export type Tone = "bad" | "review" | "risk" | "deviation" | "good" | "neutral";

// Typed against the generated enums: a new status in the API fails the type check here.
export const TONES: Record<Status, Tone> = {
  blocked: "bad",
  fail: "bad",
  short: "bad",
  rejected: "bad",
  failed: "bad",
  needs_review: "review",
  requested: "review",
  at_risk: "risk",
  ready_with_deviations: "deviation",
  ready: "good",
  pass: "good",
  on_time: "good",
  covered: "good",
  approved: "good",
  applied: "good",
  not_applicable: "neutral",
  ignored: "neutral",
  retired: "neutral",
};

export const SYMBOLS: Record<Tone, string> = {
  bad: "✕",
  review: "?",
  risk: "!",
  deviation: "≈",
  good: "✓",
  neutral: "–",
};

/** The API's value in words: "ready_with_deviations" becomes "Ready with deviations". */
export function words(value: string): string {
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function isStatus(value: string): value is Status {
  return Object.hasOwn(TONES, value);
}

export function toneOf(value: string): Tone {
  return isStatus(value) ? TONES[value] : "neutral";
}

/** Release board order (D-073): what can start first. Typed so every verdict has a place. */
export const BOARD_RANK: Record<Verdict, number> = {
  ready: 0,
  ready_with_deviations: 1,
  at_risk: 2,
  needs_review: 3,
  blocked: 4,
};

export function isVerdict(value: string | null): value is Verdict {
  return value !== null && Object.hasOwn(BOARD_RANK, value);
}

const NOT_HELD: Status[] = ["pass", "not_applicable"];

export function isHeld(result: { status: Status }): boolean {
  return !NOT_HELD.includes(result.status);
}

/** Results that hold the job back first, otherwise in the order given (D-093). */
export function heldFirst<T extends { status: Status }>(results: T[]): T[] {
  return [...results.filter(isHeld), ...results.filter((result) => !isHeld(result))];
}
