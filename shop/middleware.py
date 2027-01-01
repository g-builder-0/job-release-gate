"""Keep each answer to one import (D-181)."""

from django.db import transaction

READS = ("GET", "HEAD", "OPTIONS")


def one_snapshot(get_response):
    """Run each read inside a transaction. A verdict takes several queries, and an import that
    finished between two of them would otherwise mix old records with new ones."""

    def middleware(request):
        if request.method not in READS:
            return get_response(request)
        with transaction.atomic():
            return get_response(request)

    return middleware
