# Slice 23: screens follow today, and a badly formed signature is refused

Status: Done

## Goal

A screen left open overnight kept yesterday's date, so the release board could show a job as ready that needs review. Every screen now follows today unless someone picks another date, and says so clearly when they have. A delivery update with a badly formed signature is now refused like any other wrong one, instead of crashing the request and showing the shared secret on the error page. All data is synthetic.

## In scope

- The as-of date on every screen, and a notice when it is not today.
- The signature check on incoming delivery updates.

## Out of scope

- Taking today's date from the server, which needs the shop's time zone first ([limitations](../limitations.md)).
- The rest of the audit's findings.

## Rules

1. With no date picked, the as-of date is today, and the screen says so. Within a minute of midnight it becomes the new day, on every screen, without reloading the page (D-187, D-188).
2. A date picked in the top bar or given as `?as_of=` stays until someone changes it. While it is not today, every screen shows it in a notice with a "Back to today" button, including the full-screen release board (D-187).
3. Picking today's date is the same as picking no date (D-188).
4. Moving to a new day keeps anything typed into an open form (D-188).
5. A signature that contains characters a real one never has is refused with 401, like any other wrong signature. The answer never contains the shared secret (D-189).

## Cases

1. No date picked, opened on 2027-01-12: the board asks for 2027-01-12 and says "today". After midnight, with no action, it asks for 2027-01-13.
2. The same when the tab was in the background at midnight and is then shown again.
3. A date picked in the top bar, and one given as `?as_of=`, both stay after midnight and after a reload.
4. A picked date shows "Showing 2027-01-20, not today." and "Back to today". The button returns to today, removes the notice, and removes `as_of` from the address.
5. No notice when no date is picked, or when today's date is picked. In both cases the date still moves at midnight.
6. A half-filled substitute form and a half-written decision reason keep their text at midnight.
7. The notice shows in the full-screen release board, and the page passes the accessibility check with it.
8. A signature with a non-ASCII character gets 401 with the usual message, with debug pages on or off, and the secret is not in the answer.
9. An unexpected error on a signed message, with debug pages on, does not show the secret, even though the page lists the server's environment variables.

## Definition of done

The cases pass as tests, with the full server and front-end test suites, linters, type check, schema and import contract checks, and the browser walk-through. The notice has been looked at in the running app.
