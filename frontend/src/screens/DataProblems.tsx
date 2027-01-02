import { useNavigate } from "react-router-dom";
import { api, call } from "../api/client";
import type { JobCompliance, JobCoverage } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { Loaded } from "../components/States";
import { StatusBadge } from "../components/StatusBadge";
import { useLoad } from "../useLoad";

/** Rules whose result depends on the job's data being complete and consistent:
 * R-02 (unmarked ratings) and R-07 (revision agreement), as named in shop/rules.json. */
export const DATA_RULES = ["R-02", "R-07"];

export type Problem = { job: string; what: string; status: string; reason: string };

export function dataProblems(compliance: JobCompliance[], coverage: JobCoverage[]): Problem[] {
  const problems: Problem[] = [];
  for (const job of compliance) {
    for (const result of job.results) {
      if (!DATA_RULES.includes(result.rule_id)) continue;
      if (result.status === "pass" || result.status === "not_applicable") continue;
      problems.push({
        job: job.job_number,
        what: `${result.rule_id} ${result.title}`,
        status: result.status,
        reason: result.reasons.join(" "),
      });
    }
  }
  // A job's own coverage reasons are a missing bill of materials, routing or work-center capacity.
  for (const job of coverage) {
    for (const reason of job.reasons) {
      problems.push({ job: job.job_number, what: "Bill of materials, routing or capacity", status: job.status, reason });
    }
  }
  return problems;
}

export function DataProblems() {
  const { asOf } = useAsOf();
  const navigate = useNavigate();
  const query = { as_of: asOf };
  const load = useLoad(
    () =>
      Promise.all([
        call(api.GET("/api/compliance/", { params: { query } })),
        call(api.GET("/api/coverage/", { params: { query } })),
      ]),
    [asOf],
  );
  return (
    <Page title="Data problems" question="What is wrong with the job data before release?">
      <Loaded load={load} what="data problems">
        {([{ jobs: compliance }, { jobs: coverage }]) => (
          <DataTable
            caption="Jobs whose data stops the engine from deciding"
            rows={dataProblems(compliance, coverage)}
            rowKey={(p) => `${p.job}:${p.what}:${p.reason}`}
            onOpen={(p) => navigate(`/jobs/${encodeURIComponent(p.job)}`)}
            empty="No data problems: every job's revisions agree, its ratings are known, and it has a bill of materials and routing."
            columns={[
              { header: "Job", cell: (p) => p.job },
              { header: "Problem", cell: (p) => p.what },
              { header: "Result", cell: (p) => <StatusBadge value={p.status} /> },
              { header: "Reason", cell: (p) => p.reason },
            ]}
          />
        )}
      </Loaded>
    </Page>
  );
}
