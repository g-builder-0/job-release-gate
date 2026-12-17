import { api, call } from "../api/client";
import type { Shortage } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { JobLinks } from "../components/JobLinks";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { quantity, supplyDate } from "../format";
import { useLoad } from "../useLoad";
import { countedSupply, type Counted } from "./supply";

/** Most jobs blocked first, then the largest shortfall, then part number (spec rule 5). */
export function rankShortages(shortages: Shortage[]): Shortage[] {
  return [...shortages].sort(
    (a, b) =>
      b.jobs.length - a.jobs.length ||
      Number(b.total_short) - Number(a.total_short) ||
      a.part.localeCompare(b.part),
  );
}

export function countedText(entry: Counted): string {
  const promised = entry.requested_date && !entry.date
    ? supplyDate(null, entry.requested_date)
    : `promised ${entry.date ?? "not known"}`;
  return entry.kind === "purchase_order"
    ? `${entry.reference}: ${entry.quantity}, ${promised}`
    : `${entry.reference}: ${entry.quantity}, received, waiting for verification`;
}

/** For buyers only: when the part could arrive if ordered now. Marked so nobody reads it as a
 * promise to a customer or supplier; no job takes a date from it (Slice 16, D-146). */
function Estimate({ shortage, asOf }: { shortage: Shortage; asOf: string }) {
  return (
    <div className="estimate">
      <span>{shortage.estimated_arrival}</span> <span className="estimate-tag">Estimate, not a promise</span>
      <div className="estimate-working">
        if ordered on {asOf}, {shortage.lead_time_days}-day lead time
      </div>
    </div>
  );
}

export function Shortages() {
  const { asOf } = useAsOf();
  const query = { as_of: asOf };
  const load = useLoad(
    () =>
      Promise.all([
        call(api.GET("/api/shortages/", { params: { query } })),
        call(api.GET("/api/coverage/", { params: { query } })),
      ]),
    [asOf],
  );
  return (
    <Page title="Shortages" question={`Which shortages are doing the most damage? As of ${asOf}.`}>
      <Loaded load={load} what="shortages">
        {([{ shortages }, { jobs }]) => {
          const counted = countedSupply(jobs);
          return (
            <DataTable
              caption="Short parts, the one blocking the most jobs first"
              rows={rankShortages(shortages)}
              rowKey={(s) => s.part}
              empty="No shortages: every job's parts are covered by stock, purchase orders or receipts."
              columns={[
                { header: "Part", cell: (s) => s.part },
                { header: "Short", cell: (s) => quantity(s.total_short), numeric: true },
                { header: "Jobs blocked", cell: (s) => s.jobs.length, numeric: true },
                { header: "Jobs", cell: (s) => <JobLinks jobs={s.jobs.map((j) => j.job_number)} /> },
                { header: "Estimated arrival", cell: (s) => <Estimate shortage={s} asOf={asOf} /> },
                {
                  header: "Already counted",
                  cell: (s) => {
                    const lines = counted.filter((c) => c.part === s.part);
                    return lines.length ? (
                      <ul className="plain">
                        {lines.map((c) => (
                          <li key={c.reference}>{countedText(c)}</li>
                        ))}
                      </ul>
                    ) : (
                      "Nothing on order"
                    );
                  },
                },
              ]}
            />
          );
        }}
      </Loaded>
    </Page>
  );
}
