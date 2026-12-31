# Slice 23 plan: screens follow today, and a badly formed signature is refused

Spec: [slice-23_spec.md](slice-23_spec.md). Decisions: D-187, D-188 (change D-074), D-189.

## Steps

1. Write the failing tests below and see each fail for the right reason.
2. `frontend/src/asOf.tsx`: keep the picked date (or none) apart from the current day. Check the clock every minute and when the tab is shown again.
3. `frontend/src/App.tsx`: "Today" beside the date, and the notice above every screen. The four screens that name the date say "today" too.
4. `frontend/src/screens/Job.tsx`: the job screen holds the substitute form's text, because the form is removed while a new day's data loads.
5. `shop/delivery_updates.py`: compare the signatures as bytes.
6. Docs: README, limitations, decision log, screenshots.

## Tests (spec cases)

| Case | Test |
|------|------|
| 1 to 6 | `frontend/src/asOf.test.tsx` |
| 7 | `frontend/e2e/tasks.spec.ts` |
| 8, 9 | `tests/test_delivery_updates.py` |
