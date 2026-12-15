# Slice 11 plan: live delivery updates

Spec: `slice-11_spec.md`. Decisions relied on: D-024, D-025, D-057, D-104, D-105, D-109 to D-121.

## Steps

1. Write the server tests for cases 1 to 14 and see them fail.
2. Add the `DeliveryUpdate` model and its migration. Add `shop/delivery_updates.py`: signature check, field checks, "latest wins", duplicates, applying, what changed, retry, status and audit events.
3. Let coverage use the supplier's latest date for each open purchase-order line (rule 7), and let the tipping points start from it.
4. Add the endpoints: receive (signature, no session), list with status, and retry (buyer). Regenerate `openapi.yaml` and the front-end types.
5. Add the `send_delivery_update` command.
6. Write the screen tests for cases 15 and 16, see them fail, then build the Delivery updates screen for buyers.
7. Add a browser test that sends an update through the command's code and sees the screen change.
8. Break the code on purpose, one change at a time.
9. Look at the screen in a browser, take its pictures, and update the README, limitations, role guides, screenshots list and decision log.

## Files

- New: `shop/delivery_updates.py`, a migration, `shop/management/commands/send_delivery_update.py`, `tests/test_delivery_updates.py`, `frontend/src/screens/DeliveryUpdates.tsx` and its tests, a browser test.
- Changed: `shop/models.py`, `shop/coverage.py`, `shop/whatif.py`, `shop/api.py`, `config/urls.py`, `config/settings.py`, `openapi.yaml`, and in `frontend/`: routes, frame, styles and generated types. The documents that describe the screens.

## Tests mapped to cases

| Case | Test |
|------|------|
| 1 to 14 | `tests/test_delivery_updates.py` |
| 15, 16 | `frontend/src/screens/updates.test.tsx`, browser test |

## Changes of plan

- The browser test and pictures run on the seed data, which is set in January 2027. With the real clock, a message about it would be judged against another day, so the `JRG_CLOCK` variable fixes the clock for them (D-119).
- A buyer's sidebar counts failed delivery updates beside the screen's name, like the other counts (D-102).
- The tie rule was added to the spec after a deliberate break showed no test covered it: of two messages sent at the same moment, the first received stands.

## Deliberate breaks

38 one-line breaks. Three got past the tests at first. Two messages sent at the same moment had no test; one was added. A line that cleared a failed message's changes did nothing, because a failed message has none, and was removed. Comparing verdicts as well as ship dates cannot change the result when only a date moves, so the comparison is now the what-if's own (Slice 10, rule 3) instead of a second copy.

## Not done

The demonstration was not recorded again, so the recording does not show the new screen. Its steps are unchanged and their check passes.

## After review

Graham asked for a connection line that reads faster, green with a check mark, and for one table instead of a separate failed list (D-120), with message IDs clearly shown as IDs (D-121). The screen's tests were changed first and failed, then the screen.
