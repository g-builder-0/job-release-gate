// What suppliers and carriers have said, and what it changed (Slice 11, D-116). All data is synthetic.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { DeliveryStatus, DeliveryUpdate } from "../api/types";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { moment } from "../format";
import { useHasRole } from "../session";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";
import { connection, describeChange, describeEvent } from "./updates";

const REFRESH_MS = 60_000;

/** Red when updates are refused, amber when some failed, green otherwise. */
function edge(status: DeliveryStatus): "bad" | "review" | "good" {
  if (!status.configured) return "bad";
  return status.failed > 0 ? "review" : "good";
}

function Changed({ update }: { update: DeliveryUpdate }) {
  if (update.result !== "applied") return <>{update.reason}</>;
  if (update.changes.length === 0) return <>No job changed.</>;
  return (
    <ul className="reasons">
      {update.changes.map((change) => (
        <li key={change.job_number}>
          <Link to={`/jobs/${encodeURIComponent(change.job_number)}`}>{change.job_number}</Link>{" "}
          {describeChange(change)}
        </li>
      ))}
    </ul>
  );
}

export function DeliveryUpdates() {
  const canRetry = useHasRole("buyer");
  const { refresh } = useWaiting();
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [outcome, setOutcome] = useState<string | null>(null);
  const load = useLoad(() => call(api.GET("/api/delivery-updates/")), []);
  const { reload } = load;

  useEffect(() => {
    const timer = window.setInterval(reload, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [reload]);

  const retry = async (update: DeliveryUpdate) => {
    setBusy(update.id);
    setError(null);
    setOutcome(null);
    try {
      const result = await call(
        api.POST("/api/delivery-updates/{update_id}/retry/", { params: { path: { update_id: update.id } } }),
      );
      setOutcome(`${result.message_id}: ${result.result}. ${result.reason}`.trim());
      reload();
      refresh();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Page
      title="Delivery updates"
      question="What have suppliers and carriers told us, and which jobs did it change? A supplier's latest date counts at once; the ERP is not changed."
      actions={
        <button type="button" className="button secondary" onClick={reload}>
          Refresh
        </button>
      }
    >
      {error && <ErrorBox error={error} />}
      {outcome && (
        <p className="card" role="status">
          {outcome}
        </p>
      )}
      <Loaded load={load} what="delivery updates">
        {({ status, failed, recent }) => (
          <>
            <section className={`card connection edge-${edge(status)}`} aria-labelledby="connection-heading">
              <h2 id="connection-heading">Connection</h2>
              <p className="lead">{connection(status)}</p>
              <p>
                {status.applied} applied, {status.ignored} ignored, {status.failed} failed
              </p>
            </section>
            <h2>Failed messages</h2>
            <DataTable
              caption="Failed messages, newest first"
              rows={failed}
              rowKey={(u) => u.message_id}
              empty="No failed messages."
              columns={[
                { header: "Received", cell: (u) => moment(u.received_at) },
                { header: "Sender", cell: (u) => u.sender },
                { header: "Message", cell: (u) => <span className="nowrap">{u.message_id}</span> },
                { header: "Delivery", cell: (u) => <span className="nowrap">{u.reference}</span> },
                { header: "Why it failed", cell: (u) => u.reason },
                ...(canRetry
                  ? [{
                      header: "Action",
                      cell: (u: DeliveryUpdate) => (
                        <button
                          type="button"
                          className="button secondary small"
                          aria-label={`Try again ${u.message_id}`}
                          disabled={busy !== null}
                          onClick={() => retry(u)}
                        >
                          Try again
                        </button>
                      ),
                    }]
                  : []),
              ]}
            />
            <h2>Recent messages</h2>
            <DataTable
              caption="The latest messages, newest first"
              rows={recent}
              rowKey={(u) => u.message_id}
              empty="No messages yet."
              columns={[
                { header: "Received", cell: (u) => moment(u.received_at) },
                { header: "Sender", cell: (u) => u.sender },
                { header: "Message", cell: (u) => <span className="nowrap">{u.message_id}</span> },
                { header: "Delivery", cell: (u) => <span className="nowrap">{u.reference}</span> },
                { header: "Update", cell: (u) => describeEvent(u) },
                { header: "Result", cell: (u) => <StatusBadge value={u.result} /> },
                { header: "What changed", cell: (u) => <Changed update={u} /> },
              ]}
            />
          </>
        )}
      </Loaded>
    </Page>
  );
}
