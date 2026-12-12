import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, call } from "../api/client";
import type { JobVerdict } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { VerdictFilter } from "../components/VerdictFilter";
import { date } from "../format";
import { BOARD_RANK, isVerdict, words } from "../status";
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
  const [search, setSearch] = useSearchParams();
  const asked = search.get("verdict");
  const chosen = !full && isVerdict(asked) ? asked : null;
  const loaded = load.state === "done" ? load.data : null;

  useEffect(() => {
    const timer = window.setInterval(reload, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [reload]);

  useEffect(() => {
    if (loaded) setUpdated(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
  }, [loaded]);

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
          <>
            {data.jobs.length > 0 && (
              <VerdictFilter
                jobs={data.jobs}
                chosen={chosen}
                onChoose={(verdict) => setSearch(verdict ? { verdict } : {}, { replace: true })}
                readOnly={full}
              />
            )}
            <DataTable
              caption={chosen ? `Showing only: ${words(chosen)}` : "Every job's release verdict, ready jobs first"}
              className="board"
              rows={boardOrder(data.jobs).filter((job) => !chosen || job.verdict === chosen)}
              rowKey={(job) => job.job_number}
              onOpen={(job) => navigate(`/jobs/${encodeURIComponent(job.job_number)}`)}
              empty={
                data.jobs.length > 0
                  ? "No jobs with this verdict. Choose All jobs to see the rest."
                  : "No jobs yet. Jobs appear here once they are imported from the ERP."
              }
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
          </>
        )}
      </Loaded>
    </Page>
  );
}
