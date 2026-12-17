# Slice 14: job status

Status: Done

## Goal

Every job in the database competes for parts today, even a finished or cancelled one (D-031). This slice imports each job's status from the ERP, so that only jobs that still need parts claim them, and only jobs waiting for release get a release verdict. All data is synthetic.

## In scope

- A `status` column in the ERP import's jobs file.
- Which jobs claim parts, and in what order.
- Which jobs get a release verdict and appear on the screens.
- Seed data: a status on every job, and situations for the statuses that leave a job out.

## Out of scope

- Changing a job's status in the tool. The ERP owns jobs (D-024); a status changes with the next import.
- Parts already issued to a job on the floor. The ERP's stock already leaves them out; the tool does not track issues.

## Rules

1. **Import.** Each job has a `status`: `open`, `released`, `complete` or `cancelled`. A row with no status, or any other value, is rejected (D-136).
2. **Open jobs** get a release verdict and claim parts, as before.
3. **Released jobs** are on the floor. They claim parts ahead of every open job, among themselves in the usual order (priority, promised ship date, job number), and get no release verdict.
4. **Complete and cancelled jobs** claim no parts and get no verdict.
5. **Screens and API.** Only open jobs appear on the screens and in the lists the API returns. Asking for a job that is not open says so plainly, for example "J-122 is already on the floor, so there's nothing to check before release." The job screen shows this as a plain notice with the job's status and a link back to the release board, not as an error, and with no Retry button (D-142). Elsewhere, Retry appears only where asking again could help (D-143). A released job's own shortages are not listed (D-138).
6. **Substitutions.** A substitute can be proposed only for an open job (D-139).
7. **Jobs already stored** become `open` (D-140); the next import brings their real status.

## Worked examples

As of 2027-01-04.

**A. A released job claims first.** P-1 has 1 in stock. J-1 is open, priority 1, and needs 1 P-1. J-2 is released, priority 5, and needs 1 P-1. J-2 takes the one in stock, so J-1 is short: "Short 1 of P-1."

**B. Complete and cancelled jobs claim nothing.** P-1 has 1 in stock. J-3 is complete and J-4 is cancelled, both priority 1 and each needing 1 P-1. J-1 is open, priority 2, and needs 1 P-1. J-1 takes the one in stock and is covered. The verdict list holds J-1 only.

**C. Asking for a job that is not open.** Asking for J-2's coverage, compliance or verdict answers "J-2 is already on the floor, so there's nothing to check before release." when it is released, "J-2 is complete, so there's nothing to check before release." when complete, and "J-2 was cancelled, so there's nothing to check before release." when cancelled.

**D. The import.** A job row with status `done`, or with no status, is rejected and the reason names `status`.

**E. The seed data (D-141).** J-122 is released and built from parts with plenty in stock. J-123 is complete and J-124 is cancelled; each needs 5 MC-10 at priority 1. Every MC-10 is already claimed by open jobs, so if either were counted, open jobs would go short. Every situation keeps its verdict, and the verdict list holds the 44 open jobs.

## Open questions (flagged; Graham decides)

1. Which statuses the ERP sends, and what each does here. Answered: four statuses (D-136).
2. The seed-data situations for the new statuses. Answered: J-122, J-123 and J-124 (D-141).

## Cases

1. Example A.
2. Example B.
3. Example C, for the coverage, compliance and verdict endpoints.
4. Example D.
5. Example E: every situation keeps its verdict, J-122 to J-124 are not in the verdict list, and loading the seed twice changes nothing.
6. A substitute proposed for a job that is not open is refused with a plain reason.
7. The migration makes stored jobs `open`.
8. The job screen shows a job that is not open as a plain notice, with no error box and no Retry; an unknown job shows its error with no Retry, and a server fault still offers Retry.

## Definition of done

The cases pass as tests, with the full test suite, ruff, the schema check, the front-end tests and the browser walk-through.
