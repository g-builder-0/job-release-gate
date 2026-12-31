import { api, call } from "../api/client";
import type { Shortage } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ShortJobs } from "../components/ShortJobs";
import { Loaded } from "../components/States";
import { quantity, supplyDate } from "../format";
import { useLoad } from "../useLoad";

const onTheFloor = (s: Shortage) => s.jobs.some((job) => job.status === "released");

/** Parts short on the floor first (Slice 19 rule 4), then the most jobs waiting, the largest
 * shortfall and the part number (Slice 5 rule 5). */
export function rankShortages(shortages: Shortage[]): Shortage[] {
  return [...shortages].sort(
    (a, b) =>
      Number(onTheFloor(b)) - Number(onTheFloor(a)) ||
      b.jobs.length - a.jobs.length ||
      Number(b.total_short) - Number(a.total_short) ||
      a.part.localeCompare(b.part),
  );
}

export function countedText(entry: Shortage["counted"][number]): string {
  const promised = entry.requested_date && !entry.date
    ? supplyDate(null, entry.requested_date)
    : `promised ${entry.date ?? "not known"}`;
  return entry.kind === "purchase_order"
    ? `${entry.reference}: ${quantity(entry.quantity)}, ${promised}`
    : `${entry.reference}: ${quantity(entry.quantity)}, received, waiting for verification`;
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
  const { asOf, asOfText } = useAsOf();
  const query = { as_of: asOf };
  const load = useLoad(() => call(api.GET("/api/shortages/", { params: { query } })), [asOf]);
  return (
    <Page title="Shortages" question={`Which shortages are doing the most damage? As of ${asOfText}.`}>
      <Loaded load={load} what="shortages">
        {({ shortages }) => (
          <DataTable
            caption="Short parts: any that a job on the floor is waiting for, then the most jobs waiting"
            rows={rankShortages(shortages)}
            rowKey={(s) => s.part}
            empty="No shortages: every job's parts are covered by stock, purchase orders or receipts."
            columns={[
              { header: "Part", cell: (s) => s.part },
              { header: "Short", cell: (s) => quantity(s.total_short), numeric: true },
              { header: "Jobs waiting", cell: (s) => <ShortJobs jobs={s.jobs} /> },
              { header: "Estimated arrival", cell: (s) => <Estimate shortage={s} asOf={asOf} /> },
              {
                header: "Already counted",
                cell: (s) =>
                  s.counted.length ? (
                    <ul className="plain">
                      {s.counted.map((c) => (
                        <li key={`${c.kind}:${c.reference}`}>{countedText(c)}</li>
                      ))}
                    </ul>
                  ) : (
                    "Nothing on order"
                  ),
              },
            ]}
          />
        )}
      </Loaded>
    </Page>
  );
}
