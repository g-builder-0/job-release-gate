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
import { BeforeAfter } from "./Job";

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

  const decide = async (approve: boolean) => {
    setBusy(true);
    setError(null);
    try {
      const url = approve
        ? "/api/substitutions/{request_id}/approve/"
        : "/api/substitutions/{request_id}/reject/";
      await call(api.POST(url, { params, body: { reason } }));
      load.reload();
      refresh();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page title={`Substitution request ${id}`} question="Is this substitute acceptable for the job?">
      <Loaded load={load} what="the request">
        {(detail) => {
          const refused = detail.approval_refused_because;
          const canApprove = refused.length === 0 && detail.requested_by !== user?.username;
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
            </div>
            <BeforeAfter detail={detail} />
            {detail.status === "requested" && canDecide && (
              <form className="panel" onSubmit={(event) => event.preventDefault()} aria-labelledby="decide-title">
                <h2 id="decide-title">Decision</h2>
                {detail.requested_by === user?.username && (
                  <p>You made this request, so another engineer must approve it. You can reject it.</p>
                )}
                {refused.length > 0 && (
                  <div className="warning" role="note" aria-labelledby="refused-title">
                    <h3 id="refused-title">This can't be approved</h3>
                    <p>
                      With {detail.substitute} on line {detail.line_number}, {detail.job_number} would fail a compliance rule.
                    </p>
                    <ul>
                      {refused.map((why) => (
                        <li key={why}>{why}</li>
                      ))}
                    </ul>
                    <p>If this problem isn't caused by the substitute, fix it first, then come back to approve.</p>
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
    </Page>
  );
}
