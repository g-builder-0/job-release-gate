"""The audit trail (D-057): one record per successful change, never edited or deleted."""

from shop.models import AuditEvent


def record(actor, action, target, details=None):
    """actor: a user, or a plain name such as "manage.py" for a command."""
    name = actor if isinstance(actor, str) else actor.get_username()
    return AuditEvent.objects.create(
        actor=name, action=action, target=target, details=details or {}
    )
