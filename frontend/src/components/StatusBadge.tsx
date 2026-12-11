import { SYMBOLS, toneOf, words, type Tone } from "../status";

/** A status as a symbol and words as well as color (D-069). */
export function StatusBadge({
  value,
  large = false,
  tone: given,
}: {
  value: string;
  large?: boolean;
  /** Only for values that are not API statuses, such as a rule's review status. */
  tone?: Tone;
}) {
  const tone = given ?? toneOf(value);
  return (
    <span className={`badge tone-${tone}${large ? " badge-large" : ""}`} data-status={value}>
      <span aria-hidden="true" className="badge-symbol">
        {SYMBOLS[tone]}
      </span>
      {words(value)}
    </span>
  );
}
