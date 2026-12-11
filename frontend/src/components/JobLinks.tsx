import { Fragment } from "react";
import { Link } from "react-router-dom";

export function JobLinks({ jobs }: { jobs: string[] }) {
  return (
    <>
      {jobs.map((job, index) => (
        <Fragment key={job}>
          {index > 0 && ", "}
          <Link to={`/jobs/${encodeURIComponent(job)}`}>{job}</Link>
        </Fragment>
      ))}
    </>
  );
}
