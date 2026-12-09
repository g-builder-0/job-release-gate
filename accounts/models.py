from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """The project's own user model, so roles can be added later without a data migration."""
