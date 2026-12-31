// How late each delivery can be before a job misses its promised date (Slice 10). Synthetic data.
import { useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { DeliveryRisk, JobChange, JobCoverage, JobVerdict } from "../api/types";
import { useAsOf } from "../asOf";
import { Page } from "../components/Page";
import { Empty, ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { useSession } from "../session";
import { words } from "../status";
import { useLoad } from "../useLoad";
import { daysBetween, deliveries, span, ticks, tips, waitingJobs, type Delivery, type Tip } from "./timeline";

/** One sentence's delay, worked out by the server. */
type Shown = { tip: Tip; jobs: JobCoverage[]; changes: JobChange[] };

/** Ask the server what a delay changes. A failure keeps the last good answer. */
function useDelay(asOf: string) {
  const { lost } = useSession();
  const [shown, setShown] = useState<Shown | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const turn = useRef(0); // an answer to an older question is ignored

  async function show(tip: Tip) {
    const mine = ++turn.current;
    setError(null);
    try {
      const { jobs, changes } = await call(
        api.POST("/api/what-if/", {
          params: { query: { as_of: asOf } },
          body: { deliveries: [{ reference: tip.reference, date: tip.arrives }] },
        }),
      );
      if (mine === turn.current) setShown({ tip, jobs, changes });
    } catch (caught) {
      if (mine !== turn.current) return;
      const failure = caught instanceof ApiError ? caught : new ApiError(String(caught), 0);
      if (failure.message === "You are signed out. Sign in again.") lost();
      setError(failure);
    }
  }

  function clear() {
    turn.current += 1;
    setShown(null);
    setError(null);
  }

  return { shown, error, show, clear };
}

type Scale = { asOf: string; days: number };

const percent = (days: number, scale: Scale) => `${(Math.max(0, days) / scale.days) * 100}%`;
/** Where a day starts on the calendar. Anything before the as-of date sits at the left edge. */
const at = (date: string, scale: Scale) => percent(daysBetween(scale.asOf, date), scale);

/** The picture only. The row's text says the same, so screen readers skip it. */
function Track({ scale, children }: { scale: Scale; children: ReactNode }) {
  return (
    <div className="tl-track" aria-hidden="true">
      {ticks(scale.asOf, scale.days).map(({ day }) => (
        <span key={day} className="tl-week" style={{ left: percent(day, scale) }} />
      ))}
      {children}
    </div>
  );
}

function DeliveryRow({ delivery, scale, arrives, late }: {
  delivery: Delivery;
  scale: Scale;
  arrives?: string;
  late: string[];
}) {
  const { date, reference } = delivery;
  return (
    <li>
      <p className="tl-text">
        <strong>{reference}</strong> {delivery.quantity} of {delivery.part},{" "}
        {arrives ? `arrives ${arrives}, was due ${date}` : date < scale.asOf ? `overdue since ${date}` : `due ${date}`}
      </p>
      <Track scale={scale}>
        {late.map((day) => (
          <span key={day} className="tl-tip" style={{ left: at(day, scale) }} />
        ))}
        <span className={`tl-marker${arrives ? " was" : ""}`} style={{ left: at(date, scale) }} />
        {arrives && <span className="tl-marker" style={{ left: at(arrives, scale) }} />}
      </Track>
    </li>
  );
}

function Bar({ job, scale, was = false }: { job: JobCoverage; scale: Scale; was?: boolean }) {
  if (!job.start_date || !job.ship_date) return null;
  const late = job.ship_date > job.promised_ship_date;
  const width = percent(daysBetween(job.start_date, job.ship_date) + 1, scale);
  return <span className={`tl-bar${was ? " was" : late ? " late" : ""}`} style={{ left: at(job.start_date, scale), width }} />;
}

function JobRow({ job, verdict, scale, before, change }: {
  job: JobCoverage;
  verdict: string;
  scale: Scale;
  before?: JobCoverage;
  change?: JobChange;
}) {
  return (
    <li>
      <p className="tl-text">
        <Link to={`/jobs/${encodeURIComponent(job.job_number)}`}>{job.job_number}</Link> <StatusBadge value={verdict} />{" "}
        {job.ship_date ? `Starts ${job.start_date}, ships ${job.ship_date}` : "No ship date yet"}, promised{" "}
        {job.promised_ship_date}
        {change && (
          <span className="tl-was">
            {" "}
            Was {words(change.before_verdict)}, {change.before_ship_date ? `shipping ${change.before_ship_date}` : "no ship date"}
          </span>
        )}
      </p>
      <Track scale={scale}>
        {before && <Bar job={before} scale={scale} was />}
        <Bar job={job} scale={scale} />
        {/* The end of the promised day: a bar that passes it is late. */}
        <span className="tl-promise" style={{ left: percent(daysBetween(scale.asOf, job.promised_ship_date) + 1, scale) }} />
      </Track>
    </li>
  );
}

function Calendar({ asOf, jobs, verdicts, all, shown }: {
  asOf: string;
  jobs: JobCoverage[];
  verdicts: JobVerdict[];
  all: Tip[];
  shown: Shown | null;
}) {
  const now = new Map(jobs.map((job) => [job.job_number, job]));
  const changes = new Map(shown?.changes.map((change) => [change.job_number, change]));
  const verdictOf = new Map(verdicts.map((v) => [v.job_number, v.verdict]));
  const arriving = deliveries(jobs).filter((d) => !shown || d.reference === shown.tip.reference);
  // A delay shows only the jobs it changes, the ones it makes late first.
  const rows = shown
    ? shown.jobs
        .filter((job) => changes.has(job.job_number))
        .sort((a, b) => Number(b.status === "at_risk") - Number(a.status === "at_risk"))
    : waitingJobs(jobs);
  const late = (reference: string) => all.filter((t) => t.reference === reference).map((t) => t.arrives);
  const scale = {
    asOf,
    days: span(asOf, [
      ...arriving.flatMap((d) => [d.date, ...late(d.reference)]),
      ...rows.flatMap((job) => [job.ship_date, job.promised_ship_date]),
    ]),
  };
  const others = jobs.length - rows.length;
  return (
    <>
      <div className="tl-scale" aria-hidden="true">
        {ticks(asOf, scale.days).map(({ day, label }) => (
          <span key={day} style={{ left: percent(day, scale) }}>{label}</span>
        ))}
      </div>
      <h3 id="tl-deliveries">Deliveries</h3>
      <ul className="tl-rows" aria-labelledby="tl-deliveries">
        {arriving.map((d) => (
          <DeliveryRow key={d.reference} delivery={d} scale={scale} arrives={shown?.tip.arrives} late={late(d.reference)} />
        ))}
      </ul>
      <h3 id="tl-jobs">{shown ? "Jobs that change" : "Jobs waiting for a delivery"}</h3>
      <ul className="tl-rows" aria-labelledby="tl-jobs">
        {rows.map((job) => {
          const change = changes.get(job.job_number);
          return (
            <JobRow
              key={job.job_number}
              job={job}
              verdict={change?.after_verdict ?? verdictOf.get(job.job_number) ?? ""}
              scale={scale}
              before={change && now.get(job.job_number)}
              change={change}
            />
          );
        })}
      </ul>
      <p className="tl-legend" aria-hidden="true">
        <span><i className="tl-marker" /> Delivery</span>
        <span><i className="tl-tip" /> Arriving here or later makes a job late</span>
        <span><i className="tl-bar" /> Start to ship</span>
        <span><i className="tl-bar late" /> Ships late</span>
        <span><i className="tl-promise" /> Promised date</span>
      </p>
      {!shown && others > 0 && (
        <p className="footnote">
          {others === 1 ? "1 other job does" : `${others} other jobs do`} not wait for a delivery.
        </p>
      )}
    </>
  );
}

function Timeline({ asOf, jobs, verdicts, risks }: {
  asOf: string;
  jobs: JobCoverage[];
  verdicts: JobVerdict[];
  risks: DeliveryRisk[];
}) {
  const { shown, error, show, clear } = useDelay(asOf);
  if (deliveries(jobs).length === 0) return <Empty>No job is waiting for a delivery.</Empty>;
  const all = tips(asOf, risks);
  const chosen = (tip: Tip) => shown?.tip.sentence === tip.sentence;
  return (
    <div className="timeline">
      <section aria-labelledby="tl-tips">
        <h2 id="tl-tips">If a delivery is late</h2>
        {all.length === 0 ? (
          <Empty>No late delivery would make another job miss its promised date.</Empty>
        ) : (
          <>
            <p className="footnote">Choose a line to see it on the calendar.</p>
            <ul className="tl-tips" aria-labelledby="tl-tips">
              {all.map((tip) => (
                <li key={tip.sentence}>
                  <button type="button" aria-pressed={chosen(tip)} onClick={() => (chosen(tip) ? clear() : show(tip))}>
                    {tip.sentence}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      <section className="card" aria-labelledby="tl-calendar">
        <h2 id="tl-calendar">Calendar</h2>
        {error && <ErrorBox error={error} />}
        <div className="tl-showing">
          <p role="status">
            {shown
              ? `Showing ${shown.tip.reference} arriving on ${shown.tip.arrives}. ${shown.changes.length === 1 ? "1 job changes" : `${shown.changes.length} jobs change`}. Nothing is saved.`
              : "Showing every delivery on its promised date."}
          </p>
          {shown && (
            <button type="button" className="button secondary small" onClick={clear}>
              Back to the promised dates
            </button>
          )}
        </div>
        <Calendar asOf={asOf} jobs={jobs} verdicts={verdicts} all={all} shown={shown} />
      </section>
    </div>
  );
}

export function DeliveryTimeline() {
  const { asOf, asOfText } = useAsOf();
  const query = { as_of: asOf };
  const load = useLoad(
    () =>
      Promise.all([
        call(api.GET("/api/coverage/", { params: { query } })),
        call(api.GET("/api/verdicts/", { params: { query } })),
        call(api.GET("/api/delivery-risks/", { params: { query } })),
      ]),
    [asOf],
  );
  return (
    <Page title="Delivery timeline" question={`How late can a delivery be before a job misses its promised date? As of ${asOfText}.`}>
      <Loaded load={load} what="the timeline">
        {([{ jobs }, { jobs: verdicts }, { risks }]) => (
          <Timeline key={asOf} asOf={asOf} jobs={jobs} verdicts={verdicts} risks={risks} />
        )}
      </Loaded>
    </Page>
  );
}
