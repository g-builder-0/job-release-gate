"""Slice 24 case 11: when the last successful import was. All data is synthetic."""

import datetime

import pytest
from django.utils import timezone

from tests.shop_files import changed, import_set, refusal

pytestmark = pytest.mark.django_db


def test_case_11_only_a_successful_import_sets_the_time(tmp_path, client, django_user_model):
    client.force_login(django_user_model.objects.create_user("reader"))

    def shown():
        return client.get("/api/last-import/").json()["imported_at"]

    assert shown() is None
    start = timezone.now()
    import_set(tmp_path)
    first = shown()
    assert start <= datetime.datetime.fromisoformat(first) <= timezone.now()
    assert refusal(tmp_path, stock=changed("stock", quantity_on_hand="-1"))
    assert shown() == first
    import_set(tmp_path)
    assert shown() > first


def test_only_a_signed_in_user_can_read_it(client):
    assert client.get("/api/last-import/").status_code == 403
