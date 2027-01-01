import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { JobCompliance, Line, SubstitutionDetail } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { PartProblems, rowClass } from "../components/PartProblems";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { amps, date, quantity, supplyDate } from "../format";
import { REQUESTERS } from "../routes";
import { useHasRole, useSession } from "../session";
import { heldFirst, isHeld, TONES, toneOf } from "../status";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";
import { nextStep } from "./nextStep";
import { RequestStatus } from "./Reviews";

const STATUS_LABEL: Record<string, string> = { released: "Released", complete: "Complete", cancelled: "Cancelled" };

/** A job that is not open: a plain fact, not a failure, so no error box and no Retry (D-142). */
export function NotOpenNotice({ status, message }: { status: string; message: string }) {
  return (
    <div className="notice" role="status">
      <span className="badge tone-neutral">{STATUS_LABEL[status] ?? status}</span>
      <p>{message}</p>
      <Link to="/board">Back to the release board</Link>
    </div>
  );
}

export function sourceText(line: Line): string {
  return line.sources
    .map((s) => {
      const what = s.kind === "stock" ? "stock" : s.reference ?? s.kind;
      const when = s.date || s.requested_date ? ` (${supplyDate(s.date, s.requested_date)})` : "";
      return `${quantity(s.quantity)} from ${what}${when}`;
    })
    .join("; ");
}

type Draft = { substitute: string; reason: string };
const EMPTY: Draft = { substitute: "", reason: "" };

function ProposeForm({
  jobNumber,
  line,
  draft,
  onDraft,
  onDone,
  onCancel,
}: {
  jobNumber: string;
  line: Line;
  draft: Draft;
  onDraft: (draft: Draft) => void;
  onDone: (result: SubstitutionDetail) => void;
  onCancel: () => void;
}) {
  const { asOf } = useAsOf();
  const { substitute, reason } = draft;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await call(
        api.POST("/api/substitutions/", {
          params: { query: { as_of: asOf } },
          body: { job_number: jobNumber, line_number: line.line_number, substitute, reason },
        }),
      );
      onDone(result);
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="panel" onSubmit={submit} aria-labelledby="propose-title">
      <h3 id="propose-title">
        Propose a substitute for line {line.line_number} ({line.part})
      </h3>
      <label htmlFor="substitute">Substitute part number</label>
      <input
        id="substitute"
        value={substitute}
        onChange={(event) => onDraft({ ...draft, substitute: event.target.value })}
        required
        autoFocus
      />
      <label htmlFor="propose-reason">Reason</label>
      <textarea
        id="propose-reason"
        value={reason}
        onChange={(event) => onDraft({ ...draft, reason: event.target.value })}
        rows={2}
      />
      {error && <ErrorBox error={error} />}
      <div className="actions">
        <button type="submit" className="button primary" disabled={busy}>
          Send request
        </button>
        <button type="button" className="button secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

const SIDES = { before: "Before (without this substitute)", after: "After (with it approved)" };

export function BeforeAfter({ detail, titles = SIDES }: { detail: SubstitutionDetail; titles?: typeof SIDES }) {
  return (
    <div className="before-after">
      {(["before", "after"] as const).map((side) => (
        <div key={side} role="group" className={`card edge-${toneOf(detail[side].verdict)}`} aria-label={side === "before" ? "Before" : "After"}>
          <h3>{titles[side]}</h3>
          <StatusBadge value={detail[side].verdict} />
          <p className="rating-line">
            Computed rating <strong>{amps(detail[side].computed_sccr_a)}</strong>; required{" "}
            <strong>{amps(detail[side].required_sccr_a)}</strong>.
          </p>
          <ul className="reasons">
            {detail[side].reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

/** The rules that hold the job back, and a count of the rest that opens them (D-100). */
function RuleResults({ results }: { results: JobCompliance["results"] }) {
  // Seeing every result is the data technician's task, so for them it starts open.
  const [all, setAll] = useState(useHasRole("data_technician"));
  const held = results.filter(isHeld);
  const passed = results.filter((r) => r.status === "pass").length;
  const skipped = results.length - held.length - passed;
  const rows = all ? heldFirst(results) : held;
  return (
    <>
      {(rows.length > 0 || results.length === 0) && (
        <DataTable
          caption="Each compliance rule's result for this job"
          rows={rows}
          rowKey={(r) => r.rule_id}
          empty="No rules were checked."
          columns={[
            { header: "Rule", cell: (r) => <span className="nowrap">{r.rule_id}</span> },
            { header: "Title", cell: (r) => r.title + (r.reviewed ? "" : " (unreviewed)") },
            { header: "Result", cell: (r) => <StatusBadge value={r.status} /> },
            { header: "Reasons", cell: (r) => r.reasons.join(" ") },
          ]}
        />
      )}
      {passed + skipped > 0 && (
        <p className="rest">
          {passed} {passed === 1 ? "rule passes" : "rules pass"}
          {skipped > 0 && `, ${skipped} ${skipped === 1 ? "doesn't" : "don't"} apply`}.{" "}
          <button type="button" className="button secondary small" aria-expanded={all} onClick={() => setAll(!all)}>
            {all ? "Hide them" : "Show them"}
          </button>
        </p>
      )}
    </>
  );
}

export function JobScreen() {
  const { jobNumber = "" } = useParams();
  const { asOf } = useAsOf();
  const { user } = useSession();
  const { refresh } = useWaiting();
  const canPropose = useHasRole(...REQUESTERS);
  const [proposing, setProposing] = useState<Line | null>(null);
  // Kept here because the form is removed while a new day's data loads (D-188).
  const [draft, setDraft] = useState(EMPTY);
  const [proposed, setProposed] = useState<SubstitutionDetail | null>(null);
  const path = { job_number: jobNumber };
  const query = { as_of: asOf };
  const load = useLoad(
    () =>
      Promise.all([
        call(api.GET("/api/jobs/{job_number}/verdict/", { params: { path, query } })),
        call(api.GET("/api/jobs/{job_number}/compliance/", { params: { path, query } })),
        call(api.GET("/api/jobs/{job_number}/coverage/", { params: { path, query } })),
        call(api.GET("/api/substitutions/")),
      ]),
    [jobNumber, asOf],
  );

  return (
    <Page title={`Job ${jobNumber}`} question="Can this job be released, and if not, why not?">
      {load.state === "error" && load.error.jobStatus ? (
        <NotOpenNotice status={load.error.jobStatus} message={load.error.message} />
      ) : (
      <Loaded load={load} what={`job ${jobNumber}`}>
        {([{ job: verdict }, { job: compliance }, { job: coverage }, { substitutions }]) => {
          const requests = substitutions.filter((s) => s.job_number === jobNumber);
          const step = nextStep({ verdict, compliance, coverage, requests, asOf, user });
          const propose = (line: Line) => {
            setProposed(null);
            setDraft(EMPTY);
            setProposing(line);
          };
          return (
            <>
              <div className={`card verdict-card edge-${TONES[verdict.verdict]}`}>
                <div className="verdict-main">
                  <StatusBadge value={verdict.verdict} large />
                  <h2 className="visually-hidden">Reasons</h2>
                  <ul className="verdict-reasons">
                    {verdict.reasons.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                </div>
                <dl className="facts">
                  <div>
                    <dt>Promised</dt>
                    <dd>{verdict.promised_ship_date}</dd>
                  </div>
                  <div>
                    <dt>Earliest ship</dt>
                    <dd>{date(verdict.ship_date)}</dd>
                  </div>
                  <div>
                    <dt>Supply</dt>
                    <dd><StatusBadge value={verdict.supply_status} /></dd>
                  </div>
                  <div>
                    <dt>Required rating</dt>
                    <dd>{amps(verdict.required_sccr_a)}</dd>
                  </div>
                  <div>
                    <dt>Computed rating</dt>
                    <dd>{amps(verdict.computed_sccr_a)}</dd>
                  </div>
                  <div>
                    <dt>Compliance</dt>
                    <dd><StatusBadge value={verdict.compliance_status} /></dd>
                  </div>
                </dl>
              </div>

              {step && !proposing && (
                <section className="next-step" aria-labelledby="next-step">
                  <h2 id="next-step">Next step</h2>
                  <p>{step.text}</p>
                  {step.propose && (
                    <button type="button" className="button primary" onClick={() => propose(step.propose!)}>
                      Propose a substitute for {step.propose.part}
                    </button>
                  )}
                  {step.link && (
                    <Link className="button secondary" to={step.link.to}>{step.link.label}</Link>
                  )}
                </section>
              )}

              {proposed && (
                <div className="panel" role="status">
                  <h2>Request sent</h2>
                  <p>
                    {proposed.original_part} → {proposed.substitute} on line {proposed.line_number} is now{" "}
                    <StatusBadge value={proposed.status} />, waiting for an engineer.{" "}
                    <Link to={`/reviews/${proposed.id}`}>Open the request</Link>
                  </p>
                  <BeforeAfter detail={proposed} />
                </div>
              )}

              <h2>Parts</h2>
              <DataTable
                caption={`Bill of materials lines at the job's revision, with where each part comes from`}
                rows={coverage.lines}
                rowKey={(line) => String(line.line_number)}
                rowClass={(line) => rowClass(line, compliance)}
                empty="No bill of materials lines at the job's revision."
                columns={[
                  { header: "Line", cell: (line) => line.line_number, numeric: true },
                  { header: "Part", cell: (line) => <span className="nowrap">{line.part}</span> },
                  { header: "Problem", cell: (line) => <PartProblems line={line} compliance={compliance} /> },
                  { header: "Required", cell: (line) => quantity(line.quantity_required), numeric: true },
                  { header: "Supply", cell: (line) => <StatusBadge value={line.status} /> },
                  { header: "Covered by", cell: (line) => date(line.covered_date) },
                  { header: "From", cell: sourceText },
                  ...(canPropose
                    ? [
                        {
                          header: "Substitute",
                          cell: (line: Line) => (
                            <button
                              type="button"
                              className="button secondary small"
                              aria-label={`Propose substitute for line ${line.line_number}`}
                              onClick={() => propose(line)}
                            >
                              Propose substitute
                            </button>
                          ),
                        },
                      ]
                    : []),
                ]}
              />
              {proposing && (
                <ProposeForm
                  jobNumber={jobNumber}
                  line={proposing}
                  draft={draft}
                  onDraft={setDraft}
                  onCancel={() => setProposing(null)}
                  onDone={(result) => {
                    setProposing(null);
                    setProposed(result);
                    load.reload();
                    refresh();
                  }}
                />
              )}

              {coverage.steps.length > 0 && (
                <>
                  <h2>Production</h2>
                  <DataTable
                    caption="When each step is done, allowing for more urgent jobs. Estimates, not instructions to the floor."
                    rows={coverage.steps}
                    rowKey={(s) => String(s.sequence)}
                    empty={null}
                    columns={[
                      { header: "Step", cell: (s) => s.sequence, numeric: true },
                      { header: "Work center", cell: (s) => s.work_center },
                      { header: "Hours", cell: (s) => quantity(s.hours), numeric: true },
                      { header: "First day", cell: (s) => <span className="nowrap">{s.first_day}</span> },
                      { header: "Last day", cell: (s) => <span className="nowrap">{s.last_day}</span> },
                      { header: "Waiting", cell: (s) => (s.waits ? "Waits for other jobs" : "") },
                    ]}
                  />
                </>
              )}

              <h2>Compliance</h2>
              <RuleResults key={jobNumber} results={compliance.results} />

              {verdict.deviations.length > 0 && (
                <>
                  <h2>Deviations</h2>
                  <DataTable
                    caption="Approved substitutions in use on this job"
                    rows={verdict.deviations}
                    rowKey={(d) => String(d.substitution_id)}
                    empty={null}
                    columns={[
                      { header: "Line", cell: (d) => d.line_number, numeric: true },
                      { header: "Original", cell: (d) => d.original_part },
                      { header: "Substitute", cell: (d) => d.substitute },
                      { header: "Approved by", cell: (d) => d.approved_by ?? "" },
                      { header: "Reason", cell: (d) => d.reason },
                    ]}
                  />
                </>
              )}

              {requests.length > 0 && (
                <>
                  <h2>Substitution requests</h2>
                  <DataTable
                    caption="Requests for this job"
                    rows={requests}
                    rowKey={(s) => String(s.id)}
                    empty={null}
                    columns={[
                      { header: "Line", cell: (s) => s.line_number, numeric: true },
                      {
                        header: "Change",
                        cell: (s) => <Link to={`/reviews/${s.id}`}>{s.original_part} → {s.substitute}</Link>,
                      },
                      { header: "Status", cell: (s) => <RequestStatus request={s} /> },
                      { header: "Requested by", cell: (s) => s.requested_by },
                    ]}
                  />
                </>
              )}
              {coverage.reasons.length > 0 && (
                <p className="footnote">Supply notes: {coverage.reasons.join(" ")}</p>
              )}
            </>
          );
        }}
      </Loaded>
      )}
    </Page>
  );
}
