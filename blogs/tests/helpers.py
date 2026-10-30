import uuid

from django.contrib.auth import get_user_model

from blogs.models import Post, Tag

User = get_user_model()


def create_user(email=None, password="test-pass-123", **extra):
    if email is None:
        email = f"user-{uuid.uuid4().hex[:12]}@example.com"
    return User.objects.create_user(email=email, password=password, **extra)


def create_post(author=None, title=None, **extra):
    if author is None:
        author = create_user()
    if title is None:
        title = f"Post {uuid.uuid4().hex[:8]}"
    extra.setdefault("body", "A body with enough words to read.")
    return Post.objects.create(author=author, title=title, **extra)


def create_tag(name=None):
    if name is None:
        name = f"Tag {uuid.uuid4().hex[:8]}"
    return Tag.objects.create(name=name)
