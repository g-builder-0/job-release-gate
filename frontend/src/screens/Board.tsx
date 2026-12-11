import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, call } from "../api/client";
import type { JobVerdict } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { date } from "../format";
import { BOARD_RANK } from "../status";
import { useLoad } from "../useLoad";

const REFRESH_MS = 60_000;

/** Ready first, then by the API's order, which is priority order (D-073). */
export function boardOrder(jobs: JobVerdict[]): JobVerdict[] {
  return jobs
    .map((job, index) => ({ job, index }))
    .sort((a, b) => BOARD_RANK[a.job.verdict] - BOARD_RANK[b.job.verdict] || a.index - b.index)
    .map(({ job }) => job);
}

export function Board() {
  const { asOf } = useAsOf();
  const navigate = useNavigate();
  const [full, setFull] = useState(false);
  const [updated, setUpdated] = useState<string>("");
  const load = useLoad(
    () => call(api.GET("/api/verdicts/", { params: { query: { as_of: asOf } } })),
    [asOf],
  );
  const { reload } = load;

  useEffect(() => {
    const timer = window.setInterval(reload, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [reload]);

  useEffect(() => {
    if (load.state === "done") setUpdated(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
  }, [load.state]);

  useEffect(() => {
    document.body.classList.toggle("board-full", full);
    const left = () => {
      if (!document.fullscreenElement) setFull(false);
    };
    document.addEventListener("fullscreenchange", left);
    return () => {
      document.body.classList.remove("board-full");
      document.removeEventListener("fullscreenchange", left);
    };
  }, [full]);

  const toggle = () => {
    if (full) {
      if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
      setFull(false);
    } else {
      setFull(true);
      void document.documentElement.requestFullscreen?.().catch(() => undefined);
    }
  };

  return (
    <Page
      title="Release board"
      question={`Which jobs can start production? As of ${asOf}.`}
      actions={
        <>
          {updated && <span className="updated">Updated {updated}; refreshes every minute.</span>}
          <button type="button" className="button secondary" onClick={toggle}>
            {full ? "Leave full screen" : "Show full screen"}
          </button>
        </>
      }
    >
      <Loaded load={load} what="the release board">
        {(data) => (
          <DataTable
            caption="Every job's release verdict, ready jobs first"
            className="board"
            rows={boardOrder(data.jobs)}
            rowKey={(job) => job.job_number}
            onOpen={(job) => navigate(`/jobs/${encodeURIComponent(job.job_number)}`)}
            empty="No jobs yet. Jobs appear here once they are imported from the ERP."
            columns={[
              {
                header: "Job",
                cell: (job) => <Link to={`/jobs/${encodeURIComponent(job.job_number)}`}>{job.job_number}</Link>,
              },
              { header: "Verdict", cell: (job) => <StatusBadge value={job.verdict} large={full} /> },
              { header: "Promised", cell: (job) => job.promised_ship_date },
              { header: "Earliest ship", cell: (job) => date(job.ship_date) },
              {
                header: "Why",
                cell: (job) => (
                  <ul className="plain">
                    {job.reasons.map((reason) => (
                      <li key={reason}>{reason}</li>
                    ))}
                  </ul>
                ),
              },
            ]}
          />
        )}
      </Loaded>
    </Page>
  );
}
