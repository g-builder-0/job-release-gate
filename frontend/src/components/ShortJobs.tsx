import { Link } from "react-router-dom";
import type { Shortage } from "../api/types";
import { quantity } from "../format";

/** The jobs short of a part, with how many each is short. A released job has no page to link to, so
 * it is marked instead (Slice 19, D-155). */
export function ShortJobs({ jobs }: { jobs: Shortage["jobs"] }) {
  return (
    <ul className="plain">
      {jobs.map((job) => (
        <li key={job.job_number}>
          {job.status === "released" ? (
            <>{job.job_number} <span className="floor-tag">On the floor</span></>
          ) : (
            <Link to={`/jobs/${encodeURIComponent(job.job_number)}`}>{job.job_number}</Link>
          )}{" "}
          short {quantity(job.short_quantity)}
        </li>
      ))}
    </ul>
  );
}
