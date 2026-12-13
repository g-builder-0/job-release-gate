// What is wrong with one part, in words anyone on the floor can read (D-098). Synthetic data.
import type { JobCompliance, Line } from "../api/types";
import { amps, quantity } from "../format";
import { SYMBOLS, type Tone } from "../status";

type Problem = JobCompliance["part_problems"][number];
type Label = { tone: Tone; text: string };

// Typed against the generated enum: a new kind in the API fails the type check here.
const LABELS: Record<Problem["kind"], (rating: number | null, required: number) => Label> = {
  rating_too_low: (rating, required) => ({ tone: "bad", text: `Rating too low: ${amps(rating)}, needs ${amps(required)}` }),
  rating_missing: () => ({ tone: "review", text: "Rating missing" }),
  engineer_check: () => ({ tone: "review", text: "Engineer must check" }),
  not_listed: () => ({ tone: "bad", text: "Not UL Listed or Recognized" }),
  substitute_refused: () => ({ tone: "bad", text: "Substitute not acceptable" }),
  rating_defaulted: (rating) => ({ tone: "neutral", text: `Default rating used: ${amps(rating)}` }),
};

export function labelsFor(line: Line, compliance: JobCompliance): Label[] {
  const labels = compliance.part_problems
    .filter((p) => p.line_number === line.line_number)
    .map((p) => LABELS[p.kind](p.rating_a, compliance.required_sccr_a));
  if (line.status === "short") labels.push({ tone: "bad", text: `Short ${quantity(line.short_quantity)}` });
  return labels;
}

/** The mark for a row: the worst problem on the line, or none. A default rating is only a note. */
export function rowClass(line: Line, compliance: JobCompliance): string | undefined {
  const tones = labelsFor(line, compliance).map((label) => label.tone);
  if (tones.includes("bad")) return "row-bad";
  return tones.includes("review") || line.status === "needs_review" ? "row-review" : undefined;
}

export function PartProblems({ line, compliance }: { line: Line; compliance: JobCompliance }) {
  // The label already says the part is short, so the server's sentence for it is left out.
  const notes = line.reasons.filter((reason) => !(line.status === "short" && reason.startsWith("Short ")));
  return (
    <>
      {labelsFor(line, compliance).map(({ tone, text }) => (
        <span key={text} className={`badge problem tone-${tone}`}>
          <span aria-hidden="true" className="badge-symbol">{SYMBOLS[tone]}</span>
          {text}
        </span>
      ))}
      {notes.map((note) => (
        <span key={note} className="problem-note">{note}</span>
      ))}
    </>
  );
}
