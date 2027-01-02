// Who works where, whether those numbers still hold, and the steps that run over (Slice 22).
// All data is synthetic.
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, call } from "../api/client";
import type { Check, RunningOver, WorkCenter } from "../api/types";
import { useAsOf } from "../asOf";
import { DataTable } from "../components/DataTable";
import { Page } from "../components/Page";
import { ErrorBox, Loaded } from "../components/States";
import { quantity } from "../format";
import { DAY_SETTERS } from "../routes";
import { useHasRole } from "../session";
import { useLoad } from "../useLoad";
import { useWaiting } from "../waiting";

export function percentText(check: Check | null): string {
  if (!check) return "Nothing to compare yet";
  const hours = `${quantity(check.worked)} against ${quantity(check.expected)}`;
  if (check.percent === null) return hours;
  const percent = Number(check.percent);
  return `${hours} (${percent > 0 ? "+" : ""}${percent}%)`;
}

export function addedText({ days_left, added }: RunningOver): string {
  if (!added) return "1 day, assumed";
  return `${days_left} of ${added.days} days set by ${added.set_by} from ${added.from_date}: ${added.reason}`;
}

function peopleText({ people, hours_per_person }: WorkCenter): string {
  if (people === null) return "No capacity recorded, so jobs that need it have no ship date";
  if (people === 0) return "Closed on this day";
  return `${people} ${people === 1 ? "person" : "people"}, ${quantity(hours_per_person ?? "0")} hours each`;
}

function DaysForm({ step, onDone, onCancel }: { step: RunningOver; onDone: () => void; onCancel: () => void }) {
  const { asOf } = useAsOf();
  const [days, setDays] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await call(
        api.POST("/api/running-over/", {
          params: { query: { as_of: asOf } },
          body: { job_number: step.job_number, sequence: step.sequence, days: Number(days), reason },
        }),
      );
      onDone();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure : new ApiError(String(failure), 0));
      setBusy(false);
    }
  };

  return (
    <form className="panel" onSubmit={submit} aria-labelledby="days-title" noValidate>
      <h3 id="days-title">
        How long will {step.job_number} step {step.sequence} ({step.work_center}) still take?
      </h3>
      <label htmlFor="days">Working days still needed, counting today</label>
      <input id="days" type="number" min={2} value={days} onChange={(event) => setDays(event.target.value)} autoFocus />
      <label htmlFor="days-reason">Reason</label>
      <textarea id="days-reason" value={reason} onChange={(event) => setReason(event.target.value)} rows={2} />
      {error && <ErrorBox error={error} />}
      <div className="actions">
        <button type="submit" className="button primary" disabled={busy}>
          Save
        </button>
        <button type="button" className="button secondary" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function WorkCenters() {
  const { asOf } = useAsOf();
  const canSet = useHasRole(...DAY_SETTERS);
  const { refresh } = useWaiting();
  const [setting, setSetting] = useState<RunningOver | null>(null);
  const load = useLoad(() => call(api.GET("/api/work-centers/", { params: { query: { as_of: asOf } } })), [asOf]);

  return (
    <Page
      title="Work centers"
      question="Is any work running over, and are the capacity numbers behind the ship dates still right?"
    >
      <Loaded load={load} what="work centers">
        {({ work_centers, running_over }) => (
          <>
            <h2>Steps running over</h2>
            <DataTable
              caption="Steps on the floor that have used all their routing hours and are not finished"
              rows={running_over}
              rowKey={(s) => `${s.job_number}:${s.sequence}`}
              empty="No step has run over its routing hours."
              columns={[
                // A released job has no page of its own to open.
                { header: "Job", cell: (s) => <span className="nowrap">{s.job_number}</span> },
                { header: "Step", cell: (s) => s.sequence, numeric: true },
                { header: "Work center", cell: (s) => s.work_center },
                { header: "Planned hours", cell: (s) => quantity(s.routing_hours), numeric: true },
                { header: "Hours worked", cell: (s) => quantity(s.hours_worked), numeric: true },
                { header: "Time still needed", cell: addedText },
                ...(canSet
                  ? [
                      {
                        header: "Set",
                        cell: (s: RunningOver) => (
                          <button
                            type="button"
                            className="button secondary small"
                            aria-label={`Set days for ${s.job_number} step ${s.sequence}`}
                            onClick={() => setSetting(s)}
                          >
                            Set days
                          </button>
                        ),
                      },
                    ]
                  : []),
              ]}
            />
            {setting && (
              <DaysForm
                key={`${setting.job_number}:${setting.sequence}`}
                step={setting}
                onCancel={() => setSetting(null)}
                onDone={() => {
                  setSetting(null);
                  load.reload();
                  refresh();
                }}
              />
            )}
            <h2>Capacity</h2>
            <p>
              The ERP owns these numbers, and the <Link to="/board">ship dates</Link> depend on them. Each check looks at
              the last 4 weeks and warns when the hours are off by 10% or more.
            </p>
            <DataTable
              caption="People at each work center, and whether the numbers match the hours worked"
              rows={work_centers}
              rowKey={(w) => w.name}
              rowClass={(w) => (w.people === null || w.routing_check?.warning || w.capacity_check?.warning ? "row-bad" : undefined)}
              empty="No work centers are recorded."
              columns={[
                { header: "Work center", cell: (w) => w.name },
                { header: "People", cell: peopleText },
                { header: "Real against planned hours", cell: (w) => percentText(w.routing_check) },
                { header: "Worked against available hours", cell: (w) => percentText(w.capacity_check) },
                {
                  header: "Warning",
                  cell: (w) => (
                    <>
                      {[w.routing_check?.warning, w.capacity_check?.warning].filter(Boolean).map((text) => (
                        <p key={text} className="warning-text">{text}</p>
                      ))}
                    </>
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
