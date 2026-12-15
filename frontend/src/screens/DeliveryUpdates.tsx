// What suppliers and carriers have said, and what it changed (Slice 11, D-116). All data is synthetic.
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { DeliveryUpdate } from "../api/types";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { SYMBOLS } from "../status";
import { moment } from "../format";
import { useHasRole } from "../session";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";
import { connection, describeChange, describeEvent, messages } from "./updates";

const REFRESH_MS = 60_000;

function Changed({ update, retry }: { update: DeliveryUpdate; retry?: ReactNode }) {
  if (update.result !== "applied") {
    return (
      <>
        {update.reason}
        {retry && <div className="actions">{retry}</div>}
      </>
    );
  }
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
      setOutcome(`${result.reference}: ${result.result}. ${result.reason}`.trim());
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
      question="What have suppliers and carriers told us, and which jobs did it change? A new delivery date from a supplier is used straight away on every screen, so the verdicts already show which jobs can start. The purchase order in the ERP keeps its old date until someone changes it there."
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
        {({ status, failed, recent }) => {
          const link = connection(status);
          return (
            <>
              <section className={`connection tone-${link.tone}`} aria-label="Connection">
                <span className="connection-label">
                  <span aria-hidden="true">{SYMBOLS[link.tone]}</span>
                  {link.label}
                </span>
                <span>{link.detail}</span>
                <span className="connection-counts">
                  {status.applied} applied · {status.ignored} ignored · {status.failed} failed
                </span>
              </section>
              <DataTable
                caption="Messages from suppliers and carriers, newest first"
                rows={messages(recent, failed)}
                rowKey={(u) => String(u.id)}
                rowClass={(u) => (u.result === "failed" ? "row-bad" : undefined)}
                empty="No messages yet."
                columns={[
                  { header: "Received", cell: (u) => moment(u.received_at) },
                  { header: "Sender", cell: (u) => u.sender },
                  { header: "Message ID", cell: (u) => <code className="message-id">{u.message_id}</code> },
                  { header: "Delivery", cell: (u) => <span className="nowrap">{u.reference}</span> },
                  { header: "Update", cell: (u) => describeEvent(u) },
                  { header: "Result", cell: (u) => <StatusBadge value={u.result} /> },
                  {
                    header: "What changed",
                    cell: (u) => (
                      <Changed
                        update={u}
                        retry={
                          canRetry && u.result === "failed" ? (
                            <button
                              type="button"
                              className="button secondary small"
                              aria-label={`Try again: ${u.reference} from ${u.sender}`}
                              disabled={busy !== null}
                              onClick={() => retry(u)}
                            >
                              Try again
                            </button>
                          ) : undefined
                        }
                      />
                    ),
                  },
                ]}
              />
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
