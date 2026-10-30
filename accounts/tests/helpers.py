import uuid

from django.contrib.auth import get_user_model

User = get_user_model()


def create_user(email=None, password="test-pass-123", **extra):
    if email is None:
        email = f"user-{uuid.uuid4().hex[:12]}@example.com"
    return User.objects.create_user(email=email, password=password, **extra)
