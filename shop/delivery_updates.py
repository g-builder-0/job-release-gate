"""Live delivery updates from suppliers and carriers (Slice 11, D-109 to D-117). All data is
synthetic, and no real supplier is connected.

A signed message about one purchase-order line says it has shipped, has a new date, or has
arrived. The supplier's latest date takes the place of the ERP promised date in coverage (D-109);
the purchase-order line itself is never changed. The rules are numbered in
docs/slices/slice-11_spec.md.
"""

import dataclasses
import datetime
import hashlib
import hmac
import json

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.roles import Role, has_role
from shop import audit, deviations, verdict, whatif
from shop.models import DeliveryUpdate, PurchaseOrderLine
from shop.workflow import NotAllowed

SECRET_VARIABLE = "JRG_DELIVERY_UPDATE_SECRET"
PREFIX = "sha256="
AHEAD = datetime.timedelta(minutes=5)  # how far a sender's clock may run ahead (D-111)
RECENT = 50

Event = DeliveryUpdate.Event
Result = DeliveryUpdate.Result


def now():
    """The server clock, or the fixed demonstration clock if one is set (D-119)."""
    fixed = settings.DELIVERY_UPDATE_CLOCK
    if fixed:
        return datetime.datetime.fromisoformat(fixed.replace("Z", "+00:00"))
    return timezone.now()


class NotSetUp(Exception):
    pass


class BadSignature(Exception):
    pass


class Malformed(Exception):
    pass


class Conflict(Exception):
    pass


class Missing(Exception):
    pass


def secret():
    return settings.DELIVERY_UPDATE_SECRET


def sign(body, key):
    """The X-Signature value for a body: HMAC-SHA256 of the exact bytes (rule 1)."""
    return PREFIX + hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def _check_signature(body, signature):
    key = secret()
    if not key:
        raise NotSetUp(
            f"Delivery updates are not set up. Set the {SECRET_VARIABLE} environment variable "
            "and restart the server."
        )
    # Compared as bytes: compare_digest raises on text with non-ASCII characters, and a debug
    # error page would then print the secret (D-189).
    given = (signature or "").encode("utf-8", "replace")
    if not hmac.compare_digest(given, sign(body, key).encode()):
        raise BadSignature(
            "The X-Signature header is missing or wrong. Sign the exact body with HMAC-SHA256 "
            "and the shared secret, and send it as sha256=<hex digest>."
        )


class MessageSerializer(serializers.Serializer):
    """The fields of a delivery update (D-111)."""

    message_id = serializers.CharField(
        max_length=100, help_text="The sender's own ID for this message, unique per message."
    )
    sender = serializers.CharField(max_length=100, help_text="Who sent it.")
    sent_at = serializers.CharField(
        help_text="When the sender sent it, with a time zone, such as 2027-01-04T09:00:00Z."
    )
    po_number = serializers.CharField(max_length=40)
    line_number = serializers.IntegerField(min_value=1)
    event = serializers.ChoiceField(
        choices=Event.choices,
        error_messages={"invalid_choice": "Use shipped, new_date or arrived."},
    )
    date = serializers.DateField(
        help_text="For shipped and new_date, the expected arrival; for arrived, the day it came.",
        error_messages={"invalid": "Give the date as YYYY-MM-DD, for example 2027-01-20."},
    )

    def validate_sent_at(self, value):
        try:
            parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise serializers.ValidationError(
                "Give the time as YYYY-MM-DDTHH:MM:SS with a time zone, for example "
                "2027-01-04T09:00:00Z."
            ) from None
        if parsed.tzinfo is None:
            raise serializers.ValidationError(
                "Add a time zone, for example 2027-01-04T09:00:00Z, so messages can be put in "
                "order."
            )
        return parsed


def _reason(errors):
    return " ".join(
        f"{field}: {message}" for field, messages in errors.items() for message in messages
    )


def _when(moment):
    return timezone.localtime(moment, datetime.UTC).strftime("%Y-%m-%d %H:%M UTC")


def _changes(before, after):
    """The same comparison as the what-if (D-115), with dates as text for storing."""
    return [
        {
            key: value.isoformat() if isinstance(value, datetime.date) else value
            for key, value in dataclasses.asdict(change).items()
        }
        for change in whatif.changed(before, after)
    ]


def _check(record, payload, clock):
    """Fill in the record from the payload. Returns (result, reason) for anything but applied."""
    fields = MessageSerializer(data=payload)
    if not fields.is_valid():
        record.sender = str(payload.get("sender", ""))[:100]
        return Result.FAILED, _reason(fields.errors)
    data = fields.validated_data
    today = timezone.localdate(clock)
    record.sender = data["sender"]
    record.sent_at = data["sent_at"]
    record.event = data["event"]
    record.date = data["date"]
    record.reference = f"{data['po_number']} line {data['line_number']}"

    if data["sent_at"] > clock + AHEAD:
        return Result.FAILED, (
            f"sent_at: {_when(data['sent_at'])} is more than 5 minutes ahead of the server "
            f"clock ({_when(clock)}). Check the sender's clock."
        )
    line = PurchaseOrderLine.objects.filter(
        po_number=data["po_number"], line_number=data["line_number"]
    ).first()
    if line is None:
        return Result.FAILED, (
            f"No purchase-order line {record.reference}. Check the number, or try again after "
            "the next ERP import adds it."
        )
    record.po_line = line
    date = data["date"]
    if data["event"] == Event.ARRIVED:
        if date > today:
            return Result.FAILED, (
                f"date: {date} is after today ({today}). Send arrived on or after the day the "
                "parts arrive."
            )
    elif date < today:
        return Result.FAILED, (
            f"date: {date} is before today ({today}). Send the date the parts are now expected."
        )
    elif date > today + whatif.LAST_DAY:
        return Result.FAILED, (
            f"date: {date} is more than 366 days after today ({today}). Check the year."
        )

    if line.quantity_open <= 0:
        return Result.IGNORED, (
            f"{record.reference} is fully received in the ERP, so this update changes nothing."
        )
    latest = DeliveryUpdate.latest_applied().get(line.pk)
    if latest and latest.event == Event.ARRIVED:
        return Result.IGNORED, (
            f"{record.reference} already arrived on {latest.date}, so later updates change "
            "nothing."
        )
    if latest and data["sent_at"] <= latest.sent_at:
        return Result.IGNORED, (
            f"A newer update for {record.reference} (message {latest.message_id}) was already "
            "applied."
        )
    return Result.APPLIED, ""


def _process(record, payload):
    """Rules 2 to 8: check the message and, if it is the newest, apply it."""
    clock = now()
    record.po_line = None
    result, reason = _check(record, payload, clock)
    record.result, record.reason = result, reason
    if result != Result.APPLIED:
        record.save()
        return record
    today = timezone.localdate(clock)
    substitutions = deviations.approved()
    before = verdict.evaluate(today, substitutions)
    record.save()
    record.changes = _changes(before, verdict.evaluate(today, substitutions))
    record.save(update_fields=["changes"])
    return record


def _audit(actor, action, record):
    audit.record(actor, action, record.message_id, {
        "reference": record.reference,
        "event": record.event,
        "date": record.date and record.date.isoformat(),
        "result": record.result,
        "reason": record.reason,
    })


def receive(body, signature):
    """Take one message from a supplier or carrier (rules 1 to 10). Returns the stored record."""
    _check_signature(body, signature)
    try:
        payload = json.loads(body)
    except ValueError:
        raise Malformed("The body is not JSON. Send one JSON object.") from None
    if not isinstance(payload, dict):
        raise Malformed("Send one JSON object, not a list or a single value.")
    message_id = payload.get("message_id")
    if not isinstance(message_id, str) or not message_id.strip() or len(message_id) > 100:
        raise Malformed(
            "message_id is missing. Give each message its own ID, up to 100 characters, so a "
            "repeat can be recognised."
        )
    with transaction.atomic():
        record = DeliveryUpdate.objects.select_for_update().filter(message_id=message_id).first()
        if record is not None:
            if record.payload != payload:
                raise Conflict(
                    f"Message {message_id} was already received with different content. Give a "
                    "changed message a new message_id."
                )
            if record.result != Result.FAILED:
                return record  # a repeat: the first answer again (rule 6)
        else:
            record = DeliveryUpdate(message_id=message_id, payload=payload, received_at=now())
        _process(record, payload)
        _audit(record.sender or "unknown sender", f"delivery_update_{record.result}", record)
    return record


def retry(user, update_id):
    """A buyer tries a failed message again (rule 9, D-113)."""
    if not has_role(user, Role.BUYER):
        raise NotAllowed(Role.BUYER.label)
    with transaction.atomic():
        record = DeliveryUpdate.objects.select_for_update().filter(pk=update_id).first()
        if record is None:
            raise Missing(f"No delivery update {update_id}.")
        if record.result != Result.FAILED:
            raise Conflict(
                f"Only a failed message can be tried again. This one was {record.result}."
            )
        _process(record, record.payload)
        _audit(user, "delivery_update_retried", record)
    return record


def status():
    """Rule 11: is it set up, when did the last message come, and how did they end."""
    counts = {result: 0 for result in Result.values}
    for result in DeliveryUpdate.objects.values_list("result", flat=True):
        counts[result] += 1
    last = DeliveryUpdate.objects.order_by("-received_at").values_list(
        "received_at", flat=True
    ).first()
    return {"configured": bool(secret()), "last_received_at": last, **counts}


def failed():
    return DeliveryUpdate.objects.filter(result=Result.FAILED)


def recent():
    return DeliveryUpdate.objects.all()[:RECENT]
