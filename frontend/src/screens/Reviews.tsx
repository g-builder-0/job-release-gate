import { Link, useNavigate } from "react-router-dom";
import { api, call } from "../api/client";
import type { Substitution } from "../api/types";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { moment } from "../format";
import { useLoad } from "../useLoad";

/** Waiting for a decision, or approved for a part the ERP has since replaced (D-173). */
export const needsEngineer = (s: Substitution) => s.status === "requested" || s.out_of_date;

export function RequestStatus({ request }: { request: Substitution }) {
  return (
    <>
      <StatusBadge value={request.status} />
      {request.out_of_date && ` Out of date: the ERP now lists ${request.erp_part}`}
    </>
  );
}

/** Requests that need an engineer first, then the rest, newest first. */
export function queueOrder(requests: Substitution[]): Substitution[] {
  const waiting = (s: Substitution) => (needsEngineer(s) ? 0 : 1);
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
            caption="Substitution requests, those that need an engineer first"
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
              { header: "Status", cell: (s) => <RequestStatus request={s} /> },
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
