"""Sign and send one delivery update through the same code as the endpoint (D-117).

For trying the feature without a supplier. All data is synthetic.
"""

import json
import uuid

from django.core.management.base import BaseCommand, CommandError

from shop import delivery_updates


class Command(BaseCommand):
    help = (
        "Sign a delivery update with the shared secret and send it, as a supplier would "
        "(Slice 11). Example: send_delivery_update PO-303 1 new_date 2027-01-22"
    )

    def add_arguments(self, parser):
        parser.add_argument("po_number")
        parser.add_argument("line_number", type=int)
        parser.add_argument("event", help="shipped, new_date or arrived.")
        parser.add_argument("date", help="YYYY-MM-DD: expected arrival, or the day it arrived.")
        parser.add_argument("--sender", default="Synthetic supplier")
        parser.add_argument("--message-id", help="Defaults to a new random ID.")
        parser.add_argument("--sent-at", help="With a time zone. Defaults to now.")

    def handle(self, *args, **options):
        key = delivery_updates.secret()
        if not key:
            raise CommandError(
                f"Set the {delivery_updates.SECRET_VARIABLE} environment variable first."
            )
        sent_at = options["sent_at"] or delivery_updates.now().isoformat()
        body = json.dumps({
            "message_id": options["message_id"] or str(uuid.uuid4()),
            "sender": options["sender"],
            "sent_at": sent_at,
            "po_number": options["po_number"],
            "line_number": options["line_number"],
            "event": options["event"],
            "date": options["date"],
        }).encode()
        try:
            record = delivery_updates.receive(body, delivery_updates.sign(body, key))
        except (delivery_updates.Malformed, delivery_updates.Conflict) as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write(f"{record.message_id}: {record.result}. {record.reason}".rstrip())
        for change in record.changes:
            self.stdout.write(
                f"  {change['job_number']}: ships {change['before_ship_date'] or 'no date'} "
                f"({change['before_verdict']}) -> {change['after_ship_date'] or 'no date'} "
                f"({change['after_verdict']})"
            )
