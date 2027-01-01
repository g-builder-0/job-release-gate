"""Local development settings. All data in this project is synthetic."""

import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent

# No secret is committed: without the environment variable, each start gets a new key.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "drf_spectacular",
    "accounts",
    "shop",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "shop.middleware.one_snapshot",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # The browser walk-through points this at its own throwaway file (D-071).
        "NAME": os.environ.get("JRG_DATABASE") or BASE_DIR / "db.sqlite3",
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

TIME_ZONE = "UTC"
USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# Shared secret that signs supplier and carrier delivery updates (D-110). Never committed: without
# the environment variable, every update is refused.
DELIVERY_UPDATE_SECRET = os.environ.get("JRG_DELIVERY_UPDATE_SECRET", "")
# A fixed clock for delivery updates, such as 2027-01-04T12:00:00Z, so the demonstration on the
# synthetic seed data behaves the same on any day (D-119). Empty means the real clock.
DELIVERY_UPDATE_CLOCK = os.environ.get("JRG_CLOCK", "")

# The capacity check warns about a work center whose hours over the last 4 weeks are off by this
# much or more (D-172): real against planned hours, and hours worked against hours available.
# Graham's values. The warnings say "the last 4 weeks", so change their words with the days.
CAPACITY_CHECK_DAYS = 28
ROUTING_CHECK_PERCENT = 10
CAPACITY_CHECK_PERCENT = 10

# Same wording as README.md and the CLAUDE.md glossary; a test keeps them in step.
RELEASE_DEFINITION = (
    "Release means clearing a customer manufacturing order to start production on the shop "
    "floor. It is not a software release or shipping a consumer device. The tool never ships, "
    "deploys, or publishes anything."
)

SPECTACULAR_SETTINGS = {
    "TITLE": "Job Release Gate API",
    "DESCRIPTION": f"{RELEASE_DEFINITION} All data is synthetic.",
    "VERSION": "0.1.0",
    "ENUM_NAME_OVERRIDES": {
        "SubstitutionStatusEnum": "shop.models.SubstitutionRequest.Status",
        "VerdictEnum": "shop.api.VERDICT_CHOICES",
    },
}
