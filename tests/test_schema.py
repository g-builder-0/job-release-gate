import pytest
from django.conf import settings
from django.core.management import call_command


def test_committed_schema_is_up_to_date(tmp_path):
    generated = tmp_path / "openapi.yaml"
    call_command("spectacular", "--validate", "--fail-on-warn", "--file", str(generated))

    committed = settings.BASE_DIR / "openapi.yaml"
    # read_text normalizes line endings, so a Windows checkout compares equal.
    assert committed.read_text(encoding="utf-8") == generated.read_text(encoding="utf-8"), (
        "openapi.yaml is out of date. Regenerate it with: "
        "python manage.py spectacular --validate --fail-on-warn --file openapi.yaml"
    )


@pytest.mark.django_db  # every read runs in a transaction (Slice 24)
def test_schema_is_served(client):
    response = client.get("/api/schema/")

    assert response.status_code == 200
    assert b"title: Job Release Gate API" in response.content
