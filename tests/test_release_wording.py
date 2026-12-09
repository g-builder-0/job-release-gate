import pytest
from django.conf import settings


@pytest.mark.parametrize("path", ["README.md", "CLAUDE.md", "openapi.yaml"])
def test_release_definition_is_the_same_everywhere(path):
    # YAML wraps long strings, so compare with whitespace collapsed.
    text = " ".join((settings.BASE_DIR / path).read_text(encoding="utf-8").split())

    assert settings.RELEASE_DEFINITION in text
