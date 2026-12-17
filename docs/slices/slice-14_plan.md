# Slice 14 plan: job status

Spec: [slice-14_spec.md](slice-14_spec.md). Decisions: D-136 to D-143.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. Model and migration: `Job.status`, one of `open`, `released`, `complete`, `cancelled`; stored jobs become `open` (D-140).
3. Import: `status` joins the jobs columns; the model's choices reject anything else.
4. Coverage: released and open jobs claim parts, released ones first; only open jobs' results are returned. Complete and cancelled jobs are not read.
5. Compliance and verdicts: open jobs only. The one-job functions raise "not open" for a stored job that is not open, and the API answers 404 with the D-137 message.
6. Workflow: a substitute request for a job that is not open is refused (D-139).
7. Seed data: a `status` column on every job, and J-122 to J-124 with their revisions, bills of materials and routings (D-141).
8. Generated files: `openapi.yaml` and the front end's types, if the schema changes.
9. Docs: README, limitations, Slice 1 plan's situation list, decision log.
10. Added after review: the job screen's plain notice for a job that is not open, and Retry only where asking again could help (D-142, D-143). The API's not-open answer carries `job_status` beside `detail`.

## Files

- `shop/models.py`, `shop/migrations/0006_*.py`, `shop/importers.py`, `shop/coverage.py`, `shop/compliance.py`, `shop/verdict.py`, `shop/api.py`, `shop/workflow.py`
- `seed_data/synthetic_shop/` (jobs, revisions, bom_lines, routing_steps)
- Tests: `tests/test_job_status.py` (new), `tests/test_seed_data.py`, test helpers that build jobs, `tests/shop_files.py`

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 | `test_job_status.py::test_example_a_released_job_claims_first` |
| 2 | `test_job_status.py::test_example_b_complete_and_cancelled_claim_nothing` |
| 3 | `test_job_status.py::test_example_c_*` |
| 4 | `test_job_status.py::test_example_d_*` |
| 5 | `test_seed_data.py` |
| 6 | `test_job_status.py::test_substitute_only_for_open_jobs` |
| 7 | `test_job_status.py::test_migration_makes_stored_jobs_open` |
