// Job counts by verdict (D-091). All data is synthetic.
import type { JobVerdict, Verdict } from "../api/types";
import { BOARD_RANK, isVerdict, SYMBOLS, TONES, words } from "../status";

export function verdictCounts(jobs: JobVerdict[]): [Verdict, number][] {
  return Object.keys(BOARD_RANK)
    .filter(isVerdict)
    .sort((a, b) => BOARD_RANK[a] - BOARD_RANK[b])
    .map((verdict) => [verdict, jobs.filter((job) => job.verdict === verdict).length]);
}

/** A count and its verdict, with the symbol as well as the color. */
export function Count({ verdict, count }: { verdict: Verdict | null; count: number }) {
  const tone = verdict ? TONES[verdict] : null;
  return (
    <>
      <span className="count">{count}</span>
      <span className={`count-label${tone ? ` ink-${tone}` : ""}`}>
        {tone && <span aria-hidden="true" className="badge-symbol">{SYMBOLS[tone]}</span>}
        {verdict ? words(verdict) : "All jobs"}
      </span>
    </>
  );
}

export function VerdictFilter({
  jobs,
  chosen,
  onChoose,
  readOnly,
}: {
  jobs: JobVerdict[];
  chosen: Verdict | null;
  onChoose: (verdict: Verdict | null) => void;
  /** On the shop-floor display the counts show, but nothing can be filtered away. */
  readOnly: boolean;
}) {
  const counts: [Verdict | null, number][] = [[null, jobs.length], ...verdictCounts(jobs)];
  if (readOnly) {
    return (
      <ul className="counts" aria-label="Jobs by verdict">
        {counts.map(([verdict, count]) => (
          <li key={verdict ?? "all"} className="count-tile">
            <Count verdict={verdict} count={count} />
          </li>
        ))}
      </ul>
    );
  }
  return (
    <div className="counts" role="group" aria-label="Show jobs by verdict">
      {counts.map(([verdict, count]) => (
        <button
          key={verdict ?? "all"}
          type="button"
          className="count-tile"
          aria-pressed={chosen === verdict}
          onClick={() => onChoose(verdict)}
        >
          <Count verdict={verdict} count={count} />
        </button>
      ))}
    </div>
  );
}
