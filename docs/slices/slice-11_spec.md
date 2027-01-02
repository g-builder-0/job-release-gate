# Slice 11 spec: live delivery updates

**Status:** Done *Changed by Slice 27: a delivery's parts can be used from the next working day, so dates here that wait for a delivery are now a working day later. See `slice-27_spec.md`.*

## Goal

Suppliers and carriers send delivery updates ("shipped", "new date", "arrived") to one address while the tool runs. The supplier's latest date takes the place of the ERP promise date at once, so verdicts change without waiting for the next import. Repeated, out-of-order and unusable messages are handled safely, and a buyer sees the connection's state, what each update changed, and the messages that failed. All data is synthetic, and no real supplier is connected.

## In scope

1. One endpoint that receives signed delivery updates.
2. The supplier's latest date replaces the ERP promise date in coverage, verdicts and the delivery timeline. The ERP record is not changed (D-109).
3. Duplicates, messages that arrive out of order, and messages that cannot be used.
4. A list of failed messages, and "Try again" for a buyer.
5. A Delivery updates screen: a connection line, and one table of messages with the jobs each one changed, failed ones marked.
6. A command that signs and sends an update, so it can be tried without a supplier.

## Out of scope

- Changing a purchase order or receiving parts in the ERP. A receipt still arrives with the next import.
- More than one secret, or a key per sender.
- Quantities in updates (a partial shipment). An update is about a whole purchase-order line.
- Reading supplier emails (a later slice).
- Pushing updates to the browser. The screen refreshes each minute and on request.

## Message

A JSON object, signed (rule 1):

| Field | Meaning |
|-------|---------|
| `message_id` | The sender's own ID for this message, unique per message. |
| `sender` | Who sent it, such as "Northwind Supply" (synthetic). |
| `sent_at` | When the sender sent it, with a time zone, such as `2027-01-04T09:00:00Z`. |
| `po_number`, `line_number` | The purchase-order line, such as `PO-303` and `1`. |
| `event` | `shipped`, `new_date` or `arrived`. |
| `date` | For `shipped` and `new_date`, the expected arrival date; for `arrived`, the day the parts arrived. |

## Rules

1. **Signature.** The body is signed with HMAC-SHA256 using the shared secret in the `JRG_DELIVERY_UPDATE_SECRET` environment variable, sent as `X-Signature: sha256=<hex digest>`. Without a secret the endpoint refuses every message and the screen says it is not set up. A message with a missing or wrong signature is refused and not stored (D-110).
2. **Checks.** A signed message is stored. It fails, with a reason saying what to change, if: a field is missing or malformed; `event` is unknown; `sent_at` is more than 5 minutes ahead of the server clock; no purchase-order line matches; a `shipped` or `new_date` date is before today or more than 366 days after it; or an `arrived` date is after today (D-111). "Today" is the server's date.
3. **Latest wins.** For each purchase-order line, the applied message with the latest `sent_at` sets the date. A message sent earlier than, or at the same moment as, one already applied to that line is stored as ignored and changes nothing. So the result does not depend on the order messages arrive in (D-112).
4. **Arrived is final.** Once a line has an applied `arrived` message, later messages for it are ignored (D-112).
5. **Fully received.** A message for a line with nothing left open is ignored: the ERP already has the receipt.
6. **Duplicates.** A message whose `message_id` was seen before, with the same content, gets the first answer again and changes nothing. If the first one failed, it is tried again. The same `message_id` with different content is refused and not stored (D-112).
7. **The date in use.** An applied `shipped` or `new_date` date replaces the ERP promise date. This also clears an overdue warning (Slice 10, rule 7). An `arrived` line counts as available from today, with no overdue warning, until the ERP receipt is imported (D-114). *Changed by Slice 12 (D-124): an `arrived` line needs review until receiving verifies the parts.*
8. **What changed.** When a message applies, the tool records every job whose ship date or verdict changed, before and after, as of today (D-115).
9. **Trying again.** A buyer can try a failed message again, for example after an import adds its purchase-order line. It runs through rules 2 to 8 as if it had just arrived, except that "today" is the day of the retry (D-113).
10. **Audit.** Every stored message adds an audit event: the sender is the actor for a received one, and the buyer for a retry.
11. **Status.** The status shows whether a secret is set, when the last message arrived, and how many messages were applied, ignored and failed.

## Worked examples

All use Example V of the Slice 10 spec, as of Monday 2027-01-04 (today): part P-400 has no stock; PO-41 line 1 brings 2 on Mon 2027-01-11 and PO-42 line 1 brings 2 on Mon 2027-01-18; J-41 (priority 1, promised 2027-01-14) and J-42 (priority 2, promised 2027-01-20) each need 2 and take 1 working day.

### Example A: a new date

`new_date` for PO-41 line 1, date 2027-01-13. J-41 starts 01-13 and ships 01-14, on time. Changed: J-41, ship date 01-12 to 01-14. J-42 is unchanged. (Slice 10, Example V, second row.)

### Example B: out of order

Message M1 (`sent_at` 09:00) says PO-41 line 1 arrives 2027-01-25. Message M2 (`sent_at` 10:00) says 2027-01-13.

| Arrival order | M1 | M2 | Date in use | J-41 | J-42 |
|---------------|----|----|-------------|------|------|
| M1, then M2 | applied: J-41 ships 01-19, J-42 ships 01-26, both at risk | applied: both back | 01-13 | ships 01-14 | ships 01-19 |
| M2, then M1 | ignored: older than M2 | applied | 01-13 | ships 01-14 | ships 01-19 |

### Example C: arrived

`arrived` for PO-41 line 1, date Sat 2027-01-02. The parts count from today, Mon 01-04, as stock does: J-41 starts 01-04 and ships Tue 01-05. *Changed by Slice 12: J-41 now needs review; see Example C, revised, in `slice-12_spec.md`.* A `new_date` for the same line sent later is ignored, because the parts are already here.

### Example D: an overdue delivery

Slice 10, Example X: P-410 has no stock; PO-43 line 1 brings 1 and was promised for 2026-12-18, so J-43 (promised 2027-01-29) needs review. A `new_date` of 2027-01-11 makes J-43 start 01-11 and ship 01-12, on time.

### Example E: seed data

Today is 2027-01-04. A `new_date` for PO-303 line 1, date Fri 2027-01-22 (7 days late), changes J-218 from ready to at risk: 5 working days from 01-22 is 01-29, after its promised 2027-01-28 (Slice 10 seed data table).

## Cases

1. Example A: the message applies, coverage uses the new date, and the jobs changed are recorded. The purchase-order line in the database keeps its ERP date.
2. Example B, both arrival orders, give the same final dates. Of two messages sent at the same moment, the first received stands.
3. Example C: arrived counts from today, and a later message is ignored.
4. Example D: a new date clears the overdue warning.
5. Example E: on the seed data, J-218's verdict changes.
6. A missing secret, a missing signature and a wrong signature are each refused, and nothing is stored.
7. Each check in rule 2 fails the message with a reason that says what to change, stores it as failed, and changes nothing.
8. A fully received line is ignored.
9. The same message twice changes nothing the second time and gets the same answer. The same ID with different content is refused. A failed message sent again is tried again.
10. A buyer can try a failed message again; after the purchase-order line is imported, it applies. Others cannot. An applied message cannot be tried again.
11. Every stored message and every retry adds one audit event.
12. The status counts and last arrival time are right, and say when no secret is set.
13. The delivery timeline's tipping points use the supplier's date.
14. The command signs and sends a message through the same code.
15. The screen opens with one connection line: a green check mark and "Receiving updates" when set up, a red cross and "Not set up" otherwise, with the last message time and the counts (D-120). One table lists each message once, newest first, with every failed one; a failed row is marked in red and has "Try again" for a buyer only. Each applied message lists the jobs it changed, each linked to its job. The sender's message ID has its own column, set apart as an ID (D-121).
16. The screen handles errors, refreshes, works with the keyboard, passes the accessibility check and does not scroll sideways at 1366 pixels.

## Definition of done

Every case is a test. The full test suites, linters, schema check, demonstration check and GitHub's checks pass.
