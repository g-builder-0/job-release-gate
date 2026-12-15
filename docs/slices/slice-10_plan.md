# Slice 10 plan: delivery timeline

Spec: `slice-10_spec.md`. Decisions relied on: D-025, D-029, D-056, D-076, D-092, D-103 to D-108.

## Steps

1. Write the server tests for cases 1 to 7 and see them fail. Let coverage and the verdict take moved delivery dates, add `shop/whatif.py` and its endpoint, then the seed data.
2. Write the server tests for cases 8 and 9 and see them fail, then add the tipping points and their endpoint.
3. Write the screen tests for cases 10 to 14, then build the screen.
4. Add the browser test for case 15 on the seed data, beside the demonstration check.
5. Break the code on purpose, one change at a time.
6. Look at the screen in a browser, take its pictures and update the documents.

## Change of plan

The first plan had the reader drag a delivery, or pick a date, to find out which jobs change. After a mock-up, Graham asked for the tipping points to be stated instead (D-103). The screen had not been built yet, so dragging, the week buttons and the date field were dropped, and step 2 was added. The what-if endpoint stayed, because it draws the delay a sentence describes.

The screen's tests were rewritten together with the screen, not before it.

## Working out a tipping point

Each delivery needs one trial, not one per day. Moving a delivery later never brings parts forward, so if a job is late when the delivery comes on the last allowed day, it becomes late the day after its last on-time arrival. Case 9 checks this against trying each of the first 30 days for every delivery in the seed data.

## Files

- New: `shop/whatif.py`, `tests/test_whatif.py`, `frontend/src/screens/DeliveryTimeline.tsx`, `frontend/src/screens/timeline.ts`, `frontend/src/screens/timeline.test.tsx`, `frontend/e2e/timeline.spec.ts`, `frontend/e2e/screenshots.seed.spec.ts`.
- Changed: `shop/coverage.py`, `shop/verdict.py`, `shop/api.py`, `config/urls.py`, `config/settings.py`, `openapi.yaml`, the seed stock and purchase-order files, and in `frontend/`: routes, frame, styles, generated types and the demonstration's configuration. The documents that describe the screens.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 to 6, 8 | `tests/test_whatif.py` |
| 7, 9 | `tests/test_seed_data.py` |
| 10 to 14 | `frontend/src/screens/timeline.test.tsx` |
| 15 | `frontend/e2e/timeline.spec.ts` |

## Deliberate breaks

35 one-line breaks, plus one in the styles. Seven got past the tests at first. One was code that changed nothing, and was removed; tests were added for the other six. All 34 that remain, and the styles one, are now caught.

## Not done

The demonstration was not recorded again. Its steps are unchanged and their check passes, but the recording does not show the new item in the sidebar.
