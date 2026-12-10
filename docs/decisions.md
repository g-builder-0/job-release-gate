# Decision log

Status is `Default` (chosen by the agent, stands unless Graham changes it), `Confirmed` (decided by Graham), `Changed`, or `Superseded by D-nnn`. Rows are never deleted or rewritten.

| ID | Date | Decision | Why | Impact | Ease of change | Alternatives | Status |
|----|------|----------|-----|--------|----------------|--------------|--------|
| D-001 | 2026-12-08 | The agent commits and pushes on `slice-*` branches without asking, never to `main`, and never force-pushes. Graham squash-merges the pull requests. This overrides CLAUDE.md section 3. | none stated | High | Easy | Confirm every commit | Confirmed |
| D-002 | 2026-12-08 | Use Python 3.13 in a `.venv` that Graham created in the project folder (ignored by git). | none stated | Low | Easy | An environment outside the project folder | Confirmed |
| D-003 | 2026-12-08 | Use Django 5.2 LTS, not 6.1. | Long-term support release, so fewer forced upgrades | Medium | Easy | Django 6.1 | Default |
| D-004 | 2026-12-08 | `requirements.in` lists direct dependencies; `requirements.txt` is the full lock file written by `pip freeze`. | Needs no tool beyond pip | Low | Easy | pip-tools, uv, Poetry | Default |
| D-005 | 2026-12-08 | Use SQLite for now. | No server to install; all data is synthetic | Medium | Easy before Slice 1 | PostgreSQL | Default |
| D-006 | 2026-12-08 | Keep Django's built-in user model for now. Revisit in Slice 1, before the first model that refers to a user. | No domain models exist yet, so either choice is still open | Medium | Easy until a model refers to a user, then hard | Custom user model now | Default |
| D-007 | 2026-12-08 | API endpoints require a signed-in user by default. The schema endpoint is public. | A new endpoint is closed unless someone opens it | Medium | Easy | Open by default | Default |
| D-008 | 2026-12-08 | Commit the schema as `openapi.yaml` in the repository root, and compare it as text in a test. | Easy to find and to review in a diff | Low | Easy | JSON; a subfolder | Default |
| D-009 | 2026-12-08 | Enforce D-001 with permission rules plus a hook that blocks `git commit` and `git push` when the current branch is not `slice-*`. | Permission rules match command text and cannot see the current branch | Medium | Easy | Permission rules only | Default |
| D-010 | 2026-12-08 | Always check out `openapi.yaml` with LF line endings, through `.gitattributes`. | On Windows, regenerating an unchanged schema made git report it as modified | Low | Easy | Ignore the false change | Default |
| D-011 | 2026-12-08 | Slice reports are at most 150 words (hard ceiling 200), not counting the commit message, decision rows, and file list. | none stated | Low | Easy | No length limit | Confirmed |
| D-012 | 2026-12-09 | CLAUDE.md now uses the updated universal rules template word for word (git rules are now section 4). The project sections fill its slots: Commands, Project overrides, Domain rules, Conventions, Environment, Glossary. The slice report rule moves into section 7. | Graham asked for the template's updated lines to be reflected here | Low | Easy | Patch only the changed lines into the old layout | Confirmed |
| D-022 | 2026-12-09 | Run the checks in GitHub Actions on every push to any branch, with Python 3.13.1 (same as the local `.venv`) and actions pinned to full commit SHAs. The workflow can read the repository and nothing else. | Graham asked for CI; pinning follows the exact-version rule, and matching Python keeps CI and local runs alike | Medium | Easy | Run only on pull requests; float on `3.13` and action tags | Default |
| D-023 | 2026-12-09 | Pin the CI runner to `ubuntu-24.04` instead of `ubuntu-latest`. | The first run failed: Python 3.13.1 has no build for Ubuntu 26.04, which `ubuntu-latest` now uses | Low | Easy | Move CI and the local `.venv` to a newer Python 3.13 release | Default |
