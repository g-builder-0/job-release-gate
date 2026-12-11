import { useNavigate } from "react-router-dom";
import { api, call } from "../api/client";
import type { JobVerdict, Verdict } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { JobLinks } from "../components/JobLinks";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { quantity } from "../format";
import { BOARD_RANK } from "../status";
import { useLoad } from "../useLoad";

export function verdictCounts(jobs: JobVerdict[]): [Verdict, number][] {
  return (Object.keys(BOARD_RANK) as Verdict[])
    .sort((a, b) => BOARD_RANK[a] - BOARD_RANK[b])
    .map((verdict) => [verdict, jobs.filter((job) => job.verdict === verdict).length]);
}

export function late(jobs: JobVerdict[]): JobVerdict[] {
  return jobs.filter((job) => job.ship_date !== null && job.ship_date > job.promised_ship_date);
}

export function Backlog() {
  const { asOf } = useAsOf();
  const navigate = useNavigate();
  const query = { as_of: asOf };
  const load = useLoad(
    () =>
      Promise.all([
        call(api.GET("/api/verdicts/", { params: { query } })),
        call(api.GET("/api/shortages/", { params: { query } })),
      ]),
    [asOf],
  );
  return (
    <Page title="Backlog" question={`How healthy is the backlog? As of ${asOf}.`}>
      <Loaded load={load} what="the backlog">
        {([{ jobs }, { shortages }]) => {
          const blocked = new Set(jobs.filter((j) => j.verdict === "blocked").map((j) => j.job_number));
          const behind = shortages.filter((s) => s.jobs.some((j) => blocked.has(j.job_number)));
          return (
            <>
              <ul className="tiles" aria-label="Jobs by verdict">
                {verdictCounts(jobs).map(([verdict, count]) => (
                  <li key={verdict} className="tile">
                    <span className="tile-count">{count}</span>
                    <StatusBadge value={verdict} />
                  </li>
                ))}
                <li className="tile">
                  <span className="tile-count">{jobs.length}</span>
                  <span>All jobs</span>
                </li>
              </ul>
              <h2>Ship dates after the promised date</h2>
              <DataTable
                caption="Jobs that will ship late"
                rows={late(jobs)}
                rowKey={(j) => j.job_number}
                onOpen={(j) => navigate(`/jobs/${encodeURIComponent(j.job_number)}`)}
                empty="No job with a known ship date will ship after its promised date."
                columns={[
                  { header: "Job", cell: (j) => j.job_number },
                  { header: "Verdict", cell: (j) => <StatusBadge value={j.verdict} /> },
                  { header: "Promised", cell: (j) => j.promised_ship_date },
                  { header: "Earliest ship", cell: (j) => j.ship_date },
                ]}
              />
              <h2>Shortages behind blocked jobs</h2>
              <DataTable
                caption="Short parts that block jobs"
                rows={behind}
                rowKey={(s) => s.part}
                empty="No blocked job is waiting for a short part."
                columns={[
                  { header: "Part", cell: (s) => s.part },
                  { header: "Short", cell: (s) => quantity(s.total_short), numeric: true },
                  { header: "Jobs", cell: (s) => <JobLinks jobs={s.jobs.map((j) => j.job_number)} /> },
                ]}
              />
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
