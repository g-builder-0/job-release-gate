import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import { useAsOf } from "../asOf";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { moment } from "../format";
import { DECIDERS } from "../routes";
import { useHasRole, useSession } from "../session";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";
import { BeforeAfter, NotOpenNotice } from "./Job";

export function Review() {
  const id = Number(useParams().id);
  const { asOf } = useAsOf();
  const canDecide = useHasRole(...DECIDERS);
  const { user } = useSession();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const params = { path: { request_id: id }, query: { as_of: asOf } };
  const { refresh } = useWaiting();
  const load = useLoad(
    () => call(api.GET("/api/substitutions/{request_id}/", { params })),
    [id, asOf],
  );

  const send = async (change: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await change();
      load.reload();
      refresh();
    } catch (failure) {
      const problem = failure instanceof ApiError ? failure : new ApiError(String(failure), 0);
      setError(problem);
      // Something changed since this page was loaded, such as the ERP's part: show it as it is now.
      if (problem.status === 409) load.reload();
    } finally {
      setBusy(false);
    }
  };
  const decide = (approve: boolean) =>
    send(() =>
      call(
        api.POST(
          approve ? "/api/substitutions/{request_id}/approve/" : "/api/substitutions/{request_id}/reject/",
          { params, body: { reason } },
        ),
      ),
    );
  /** The part is the one on this page, so the server can refuse if it has changed (D-200). */
  const confirmPart = (erp_part: string) =>
    send(() =>
      call(api.POST("/api/substitutions/{request_id}/confirm-erp-part/", { params, body: { erp_part, reason } })),
    );

  return (
    <Page title={`Substitution request ${id}`} question="Is this substitute acceptable for the job?">
      {load.state === "error" && load.error.jobStatus ? (
        <NotOpenNotice status={load.error.jobStatus} message={load.error.message} />
      ) : (
      <Loaded load={load} what="the request">
        {(detail) => {
          const refused = detail.approval_refused_because;
          const canApprove = refused.length === 0 && detail.requested_by !== user?.username;
          const part = detail.erp_part;
          const toConfirm = detail.status === "approved" && detail.out_of_date;
          const outdatedRequest = detail.status === "requested" && detail.out_of_date;
          return (
          <>
            <div className="card">
              <p className="lead">
                Job <Link to={`/jobs/${encodeURIComponent(detail.job_number)}`}>{detail.job_number}</Link>, line{" "}
                {detail.line_number}: {detail.original_part} → {detail.substitute}{" "}
                <StatusBadge value={detail.status} />
              </p>
              <p>
                Requested by {detail.requested_by} on {moment(detail.requested_at)}: {detail.reason || "no reason given"}
              </p>
              {detail.decided_by && (
                <p>
                  Decided by {detail.decided_by} on {moment(detail.decided_at)}: {detail.decision_reason}
                </p>
              )}
              {toConfirm && (
                <p>
                  The ERP now lists {part} on this line, so this approval no longer applies. The job needs an engineer to
                  check {part}.
                </p>
              )}
              {detail.status === "approved" && part === detail.substitute && (
                <p>The ERP now lists {part} itself, so this substitution has been carried out.</p>
              )}
              {detail.status === "retired" && (
                <p>
                  Retired by {detail.retired_by} on {moment(detail.retired_at)}
                  {detail.confirmed_part && `, who confirmed the ERP's part, ${detail.confirmed_part}`}:{" "}
                  {detail.retirement_reason}
                </p>
              )}
            </div>
            {detail.status !== "retired" && !outdatedRequest && (
              <BeforeAfter
                detail={detail}
                titles={toConfirm ? { before: "Now", after: `After ${part} is confirmed` } : undefined}
              />
            )}
            {toConfirm && canDecide && (
              <form className="panel" onSubmit={(event) => event.preventDefault()} aria-labelledby="confirm-title">
                <h2 id="confirm-title">Is {part} the right part?</h2>
                {detail.confirmation_warnings.length > 0 && (
                  <div className="warning" role="note" aria-labelledby="compare-title">
                    <h3 id="compare-title">Check {part} against {detail.original_part}</h3>
                    <ul>
                      {detail.confirmation_warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                    <p>You can still confirm {part}. Say in your reason why it is right.</p>
                  </div>
                )}
                <label htmlFor="confirm-reason">Why {part} is the right part</label>
                <textarea
                  id="confirm-reason"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  rows={2}
                />
                {error && <ErrorBox error={error} />}
                <div className="actions">
                  <button type="button" className="button primary" disabled={busy} onClick={() => confirmPart(part)}>
                    Confirm {part}
                  </button>
                </div>
                <p>
                  If {part} is wrong, don't confirm it. Have the line corrected in the ERP, or ask a buyer, planner or
                  production supervisor to propose a substitute. The job stays in review until then.
                </p>
              </form>
            )}
            {toConfirm && !canDecide && (
              <p className="footnote">An engineer confirms the ERP's part or approves a new substitute.</p>
            )}
            {detail.status === "requested" && canDecide && (
              <form className="panel" onSubmit={(event) => event.preventDefault()} aria-labelledby="decide-title">
                <h2 id="decide-title">Decision</h2>
                {detail.requested_by === user?.username && (
                  <p>You made this request, so another engineer must approve it. You can reject it.</p>
                )}
                {refused.length > 0 && (
                  <div className="warning" role="note" aria-labelledby="refused-title">
                    <h3 id="refused-title">This can't be approved</h3>
                    {!outdatedRequest && (
                      <p>
                        With {detail.substitute} on line {detail.line_number}, {detail.job_number} would fail a compliance rule.
                      </p>
                    )}
                    <ul>
                      {refused.map((why) => (
                        <li key={why}>{why}</li>
                      ))}
                    </ul>
                    {!outdatedRequest && (
                      <p>If this problem isn't caused by the substitute, fix it first, then come back to approve.</p>
                    )}
                  </div>
                )}
                <label htmlFor="decision-reason">{canApprove ? "Reason for the decision" : "Reason for rejecting"}</label>
                <textarea
                  id="decision-reason"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  rows={2}
                />
                {error && <ErrorBox error={error} />}
                <div className="actions">
                  {canApprove && (
                    <button type="button" className="button primary" disabled={busy} onClick={() => decide(true)}>
                      Approve
                    </button>
                  )}
                  <button type="button" className="button danger" disabled={busy} onClick={() => decide(false)}>
                    Reject
                  </button>
                </div>
              </form>
            )}
            {detail.status === "requested" && !canDecide && (
              <p className="footnote">An engineer approves or rejects this request.</p>
            )}
          </>
          );
        }}
      </Loaded>
      )}
    </Page>
  );
}
