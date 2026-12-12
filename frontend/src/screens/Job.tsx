import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { Line, SubstitutionDetail } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { amps, date, quantity } from "../format";
import { REQUESTERS } from "../routes";
import { useHasRole } from "../session";
import { heldFirst, TONES, toneOf } from "../status";
import { useLoad } from "../useLoad";

function sourceText(line: Line): string {
  return line.sources
    .map((s) => {
      const what = s.kind === "stock" ? "stock" : s.reference ?? s.kind;
      return `${quantity(s.quantity)} from ${what}${s.date ? ` (${s.date})` : ""}`;
    })
    .join("; ");
}

function ProposeForm({
  jobNumber,
  line,
  onDone,
  onCancel,
}: {
  jobNumber: string;
  line: Line;
  onDone: (result: SubstitutionDetail) => void;
  onCancel: () => void;
}) {
  const { asOf } = useAsOf();
  const [substitute, setSubstitute] = useState("");
  const [reason, setReason] = useState("");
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
        onChange={(event) => setSubstitute(event.target.value)}
        required
        autoFocus
      />
      <label htmlFor="propose-reason">Reason</label>
      <textarea id="propose-reason" value={reason} onChange={(event) => setReason(event.target.value)} rows={2} />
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

export function BeforeAfter({ detail }: { detail: SubstitutionDetail }) {
  return (
    <div className="before-after">
      {(["before", "after"] as const).map((side) => (
        <div key={side} role="group" className={`card edge-${toneOf(detail[side].verdict)}`} aria-label={side === "before" ? "Before" : "After"}>
          <h3>{side === "before" ? "Before (without this substitute)" : "After (with it approved)"}</h3>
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

export function JobScreen() {
  const { jobNumber = "" } = useParams();
  const { asOf } = useAsOf();
  const canPropose = useHasRole(...REQUESTERS);
  const [proposing, setProposing] = useState<Line | null>(null);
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
      <Loaded load={load} what={`job ${jobNumber}`}>
        {([{ job: verdict }, { job: compliance }, { job: coverage }, { substitutions }]) => {
          const requests = substitutions.filter((s) => s.job_number === jobNumber);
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
                empty="No bill of materials lines at the job's revision."
                columns={[
                  { header: "Line", cell: (line) => line.line_number, numeric: true },
                  { header: "Part", cell: (line) => line.part },
                  { header: "Quantity", cell: (line) => quantity(line.quantity), numeric: true },
                  { header: "Supply", cell: (line) => <StatusBadge value={line.status} /> },
                  { header: "Covered by", cell: (line) => date(line.covered_date) },
                  { header: "From", cell: sourceText },
                  { header: "Notes", cell: (line) => line.reasons.join(" ") },
                  ...(canPropose
                    ? [
                        {
                          header: "Substitute",
                          cell: (line: Line) => (
                            <button
                              type="button"
                              className="button secondary small"
                              aria-label={`Propose substitute for line ${line.line_number}`}
                              onClick={() => {
                                setProposed(null);
                                setProposing(line);
                              }}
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
                  onCancel={() => setProposing(null)}
                  onDone={(result) => {
                    setProposing(null);
                    setProposed(result);
                    load.reload();
                  }}
                />
              )}

              <h2>Compliance</h2>
              <DataTable
                caption="Each compliance rule's result for this job"
                rows={heldFirst(compliance.results)}
                rowKey={(r) => r.rule_id}
                empty="No rules were checked."
                columns={[
                  { header: "Rule", cell: (r) => r.rule_id },
                  { header: "Title", cell: (r) => r.title + (r.reviewed ? "" : " (unreviewed)") },
                  { header: "Result", cell: (r) => <StatusBadge value={r.status} /> },
                  { header: "Reasons", cell: (r) => r.reasons.join(" ") },
                ]}
              />

              <h2>Deviations</h2>
              <DataTable
                caption="Approved substitutions in use on this job"
                rows={verdict.deviations}
                rowKey={(d) => String(d.substitution_id)}
                empty="No approved substitutions; the job uses the parts on its bill of materials."
                columns={[
                  { header: "Line", cell: (d) => d.line_number, numeric: true },
                  { header: "Original", cell: (d) => d.original_part },
                  { header: "Substitute", cell: (d) => d.substitute },
                  { header: "Approved by", cell: (d) => d.approved_by ?? "" },
                  { header: "Reason", cell: (d) => d.reason },
                ]}
              />

              <h2>Substitution requests</h2>
              <DataTable
                caption="Requests for this job"
                rows={requests}
                rowKey={(s) => String(s.id)}
                empty="No substitution requests for this job."
                columns={[
                  { header: "Line", cell: (s) => s.line_number, numeric: true },
                  {
                    header: "Change",
                    cell: (s) => <Link to={`/reviews/${s.id}`}>{s.original_part} → {s.substitute}</Link>,
                  },
                  { header: "Status", cell: (s) => <StatusBadge value={s.status} /> },
                  { header: "Requested by", cell: (s) => s.requested_by },
                ]}
              />
              {coverage.reasons.length > 0 && (
                <p className="footnote">Supply notes: {coverage.reasons.join(" ")}</p>
              )}
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
