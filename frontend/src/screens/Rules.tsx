import { useState } from "react";
import { api, ApiError, call } from "../api/client";
import type { Rule } from "../api/types";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { RULE_APPROVERS } from "../routes";
import { useHasRole } from "../session";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";

export function Rules() {
  const canApprove = useHasRole(...RULE_APPROVERS);
  const [confirming, setConfirming] = useState<Rule | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const { refresh } = useWaiting();
  const load = useLoad(() => call(api.GET("/api/rules/")), []);

  const approve = async (rule: Rule) => {
    setConfirming(null);
    setError(null);
    try {
      await call(api.POST("/api/rules/{rule_id}/approve/", { params: { path: { rule_id: rule.id } } }));
      load.reload();
      refresh();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
    }
  };

  return (
    <Page
      title="Rules"
      question="Which compliance rules are reviewed? An unreviewed rule can fail a job or send it for review, but never pass it."
    >
      {error && <ErrorBox error={error} />}
      <Loaded load={load} what="rules">
        {({ rules }) => (
          <DataTable
            caption="Compliance rules, with who proposed and reviewed each"
            rows={rules}
            rowKey={(r) => r.id}
            empty="No rules are defined."
            columns={[
              { header: "Rule", cell: (r) => <span className="nowrap">{r.id}</span> },
              {
                header: "Title and statement",
                cell: (r) => (
                  <>
                    <strong>{r.title}</strong>
                    <span className="statement">{r.statement}</span>
                  </>
                ),
              },
              { header: "Source", cell: (r) => r.source },
              { header: "Proposed by", cell: (r) => r.proposed_by },
              {
                header: "Review",
                cell: (r) => (
                  <StatusBadge value={r.status} tone={r.status === "reviewed" ? "good" : "review"} />
                ),
              },
              { header: "Reviewer", cell: (r) => (r.reviewer ? <>{r.reviewer}, <span className="nowrap">{r.reviewed_on}</span></> : "") },
              ...(canApprove && rules.some((r) => r.status !== "reviewed")
                ? [
                    {
                      header: "Approve",
                      cell: (r: Rule) =>
                        r.status === "reviewed" ? null : (
                          <button
                            type="button"
                            className="button primary small"
                            aria-label={`Approve ${r.id}`}
                            onClick={() => setConfirming(r)}
                          >
                            Approve
                          </button>
                        ),
                    },
                  ]
                : []),
            ]}
          />
        )}
      </Loaded>
      {confirming && (
        <ConfirmDialog
          title={`Approve ${confirming.id}?`}
          confirmLabel={`Approve ${confirming.id}`}
          onConfirm={() => approve(confirming)}
          onCancel={() => setConfirming(null)}
        >
          <p>You approve this exact wording. If the statement changes later, the approval no longer counts.</p>
          <blockquote>{confirming.statement}</blockquote>
        </ConfirmDialog>
      )}
    </Page>
  );
}
