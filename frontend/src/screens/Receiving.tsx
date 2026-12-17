import { api, call } from "../api/client";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { JobLinks } from "../components/JobLinks";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { supplyDate } from "../format";
import { useLoad } from "../useLoad";
import { countedSupply } from "./supply";

export function Receiving() {
  const { asOf } = useAsOf();
  const load = useLoad(
    () => call(api.GET("/api/coverage/", { params: { query: { as_of: asOf } } })),
    [asOf],
  );
  return (
    <Page
      title="Receiving"
      question="What is arriving, and which jobs are waiting for it? Verification is recorded in the ERP."
    >
      <Loaded load={load} what="receiving">
        {({ jobs }) => {
          const counted = countedSupply(jobs);
          return (
            <>
              <h2>Receipts waiting for verification</h2>
              <DataTable
                caption="Received parts that jobs need, not yet verified"
                rows={counted.filter((c) => c.kind === "pending_receipt")}
                rowKey={(c) => c.reference}
                empty="No pending receipts that a job is waiting for."
                columns={[
                  { header: "Receipt", cell: (c) => c.reference },
                  { header: "Part", cell: (c) => c.part },
                  { header: "Quantity needed", cell: (c) => c.quantity, numeric: true },
                  { header: "Verification", cell: () => "Pending" },
                  { header: "Jobs waiting", cell: (c) => <JobLinks jobs={c.jobs} /> },
                ]}
              />
              <h2>Open purchase-order lines</h2>
              <DataTable
                caption="Purchase-order lines that jobs are counting on"
                rows={counted.filter((c) => c.kind === "purchase_order")}
                rowKey={(c) => c.reference}
                empty="No open purchase-order lines that a job is counting on."
                columns={[
                  { header: "Purchase-order line", cell: (c) => c.reference },
                  { header: "Part", cell: (c) => c.part },
                  { header: "Quantity counted", cell: (c) => c.quantity, numeric: true },
                  { header: "Promised", cell: (c) => supplyDate(c.date, c.requested_date) },
                  { header: "Jobs waiting", cell: (c) => <JobLinks jobs={c.jobs} /> },
                ]}
              />
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
