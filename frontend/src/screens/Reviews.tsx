import { Link, useNavigate } from "react-router-dom";
import { api, call } from "../api/client";
import type { Substitution } from "../api/types";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { moment } from "../format";
import { useLoad } from "../useLoad";

/** Requests waiting for a decision first, then decided ones, newest first. */
export function queueOrder(requests: Substitution[]): Substitution[] {
  const waiting = (s: Substitution) => (s.status === "requested" ? 0 : 1);
  return [...requests].sort((a, b) => waiting(a) - waiting(b) || b.id - a.id);
}

export function Reviews() {
  const navigate = useNavigate();
  const load = useLoad(() => call(api.GET("/api/substitutions/")), []);
  return (
    <Page title="Substitution reviews" question="Is each proposed substitute acceptable?">
      <Loaded load={load} what="substitution requests">
        {({ substitutions }) => (
          <DataTable
            caption="Substitution requests, those waiting for a decision first"
            rows={queueOrder(substitutions)}
            rowKey={(s) => String(s.id)}
            onOpen={(s) => navigate(`/reviews/${s.id}`)}
            empty="No substitution requests yet. A buyer, planner or production supervisor proposes one from a job's screen."
            columns={[
              { header: "Job", cell: (s) => s.job_number },
              { header: "Line", cell: (s) => s.line_number, numeric: true },
              {
                header: "Change",
                cell: (s) => <Link to={`/reviews/${s.id}`}>{s.original_part} → {s.substitute}</Link>,
              },
              { header: "Status", cell: (s) => <StatusBadge value={s.status} /> },
              { header: "Requested by", cell: (s) => s.requested_by },
              { header: "Requested", cell: (s) => moment(s.requested_at) },
              { header: "Reason", cell: (s) => s.reason },
            ]}
          />
        )}
      </Loaded>
    </Page>
  );
}
