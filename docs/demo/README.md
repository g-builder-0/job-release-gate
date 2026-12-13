# Demonstration

[Watch the recording](job-release-gate-demo.webm) (about two minutes, captions, no sound). It uses the shop's seed data as of 2027-01-04. All data is synthetic, and the recording says so near the start.

## What it shows

| Step | Who | What happens | What to notice |
|------|-----|--------------|----------------|
| 1 | Production supervisor | Opens the release board | J-116 and J-108 are blocked. Each is short one breaker. |
| 2 | Buyer | Proposes CB-10 for CB-8 on J-108 | The app already shows the job would stay blocked. |
| 3 | Buyer | Proposes CB-25 for CB-16 on J-116 | This would clear the job, but someone with only the buyer role cannot approve it. |
| 4 | Engineer | Opens the request for CB-10 | There is no Approve button, and the app says why: R-09 says CB-10 interrupts 10,000 A, below the 25,000 A of CB-8. |
| 5 | Engineer | Rejects CB-10 | The reason is recorded in the audit trail (`/api/audit/`; no screen shows it). |
| 6 | Engineer | Approves CB-25 | It has the same interrupting rating as the original. |
| 7 | Production supervisor | Opens the release board again | J-116 is ready with deviations. J-108 is still blocked. |

## Do it yourself

Follow "Run it" in [the README](../../README.md), which loads the same data. Use `demo-1` for the buyer and production supervisor steps and `demo-2` for the engineer steps; nobody can approve their own request. Both jobs use line 1.

An approval cannot be undone in the app. To start again, stop Django, delete `db.sqlite3` (this erases everything in the app, users included) and repeat the README's steps from `migrate`.

## Record it again

The steps are scripted in `frontend/e2e/demo.spec.ts`. From `frontend/`, with your own `npm.cmd run dev` stopped:

```powershell
npm.cmd run demo:check
```

runs the steps at full speed and fails if any result is different. GitHub runs it on every push.

```powershell
npm.cmd run demo:record
```

records the video over this one. The raw recording is about 18 MB; the committed one was compressed to about 3 MB with ffmpeg (VP9, `-crf 36`).
