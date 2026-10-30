from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from blogs.models import Bookmark, Comment, Like, Post, Tag

from .helpers import create_post, create_tag, create_user


class PostModelTests(TestCase):
    def setUp(self):
        self.user = create_user(email="post-author@example.com")

    def test_slug_is_generated_and_unique(self):
        first = create_post(author=self.user, title="Hello World")
        second = create_post(author=self.user, title="Hello World")

        self.assertTrue(first.slug.startswith("hello-world-"))
        self.assertNotEqual(first.slug, second.slug)

    def test_existing_slug_is_preserved(self):
        post = create_post(author=self.user, slug="custom-slug")

        self.assertEqual(post.slug, "custom-slug")

    def test_get_absolute_url(self):
        post = create_post(author=self.user)

        self.assertEqual(
            post.get_absolute_url(),
            reverse("post_details", kwargs={"slug": post.slug}),
        )

    def test_tag_line_returns_first_two_tags(self):
        post = create_post(author=self.user)
        alpha = create_tag("Alpha")
        beta = create_tag("Beta")
        gamma = create_tag("Gamma")
        post.tags.add(alpha, beta, gamma)

        self.assertEqual(post.tag_line, "Alpha, Beta")

    def test_tag_line_is_empty_without_tags(self):
        post = create_post(author=self.user)

        self.assertEqual(post.tag_line, "")

    def test_default_ordering_is_newest_first(self):
        older = create_post(author=self.user, title="Older")
        newer = create_post(author=self.user, title="Newer")
        now = timezone.now()
        Post.objects.filter(pk=older.pk).update(
            publish_date=now - timedelta(days=1)
        )
        Post.objects.filter(pk=newer.pk).update(publish_date=now)

        self.assertEqual(list(Post.objects.all()), [newer, older])

    def test_str_returns_title(self):
        post = create_post(author=self.user, title="A Title")

        self.assertEqual(str(post), "A Title")


class TagModelTests(TestCase):
    def test_slug_is_generated(self):
        tag = create_tag("Hello World")

        self.assertEqual(tag.slug, "hello-world")

    def test_existing_slug_is_preserved(self):
        tag = create_tag(name="Hello World")
        tag.slug = "custom-tag"
        tag.save()

        self.assertEqual(tag.slug, "custom-tag")

    def test_clean_strips_name(self):
        tag = Tag(name="  Python  ")

        tag.clean()

        self.assertEqual(tag.name, "Python")

    def test_clean_rejects_case_insensitive_duplicate(self):
        create_tag("Python")
        duplicate = Tag(name="python")

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_str_returns_name(self):
        tag = create_tag("Testing")

        self.assertEqual(str(tag), "Testing")


class CommentModelTests(TestCase):
    def setUp(self):
        self.user = create_user(email="commenter@example.com")
        self.first_post = create_post(author=self.user, title="First Post")
        self.second_post = create_post(author=self.user, title="Second Post")

    def test_clean_rejects_parent_from_another_post(self):
        parent = Comment.objects.create(
            post=self.first_post, user=self.user, body="Parent"
        )
        reply = Comment(
            post=self.second_post,
            user=self.user,
            body="Reply",
            parent=parent,
        )

        with self.assertRaises(ValidationError):
            reply.full_clean()

    def test_clean_allows_parent_from_same_post(self):
        parent = Comment.objects.create(
            post=self.first_post, user=self.user, body="Parent"
        )
        reply = Comment(
            post=self.first_post,
            user=self.user,
            body="Reply",
            parent=parent,
        )

        reply.full_clean()

    def test_default_ordering_is_oldest_first(self):
        older = Comment.objects.create(
            post=self.first_post, user=self.user, body="Older"
        )
        newer = Comment.objects.create(
            post=self.first_post, user=self.user, body="Newer"
        )
        now = timezone.now()
        Comment.objects.filter(pk=older.pk).update(
            comment_at=now - timedelta(hours=1)
        )
        Comment.objects.filter(pk=newer.pk).update(comment_at=now)

        self.assertEqual(
            list(Comment.objects.filter(post=self.first_post)), [older, newer]
        )

    def test_str_includes_user_post_and_body(self):
        comment = Comment.objects.create(
            post=self.first_post, user=self.user, body="A comment body"
        )

        self.assertEqual(
            str(comment),
            f"{self.user} on {self.first_post}: A comment body",
        )


class LikeModelTests(TestCase):
    def setUp(self):
        self.user = create_user(email="liker@example.com")
        self.post = create_post(author=self.user)
        self.comment = Comment.objects.create(
            post=self.post, user=self.user, body="Comment"
        )

    def test_unique_post_like(self):
        Like.objects.create(user=self.user, post=self.post)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Like.objects.create(user=self.user, post=self.post)

    def test_unique_comment_like(self):
        Like.objects.create(user=self.user, comment=self.comment)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Like.objects.create(user=self.user, comment=self.comment)

    def test_str_for_post(self):
        like = Like.objects.create(user=self.user, post=self.post)

        self.assertEqual(str(like), f"{self.user} - {self.post}")

    def test_str_for_comment(self):
        like = Like.objects.create(user=self.user, comment=self.comment)

        self.assertEqual(str(like), f"{self.user} - {self.comment}")


class BookmarkModelTests(TestCase):
    def setUp(self):
        self.user = create_user(email="bookmarker@example.com")
        self.post = create_post(author=self.user)

    def test_unique_bookmark(self):
        Bookmark.objects.create(user=self.user, post=self.post)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Bookmark.objects.create(user=self.user, post=self.post)

    def test_str(self):
        bookmark = Bookmark.objects.create(user=self.user, post=self.post)

        self.assertEqual(str(bookmark), f"{self.user} - {self.post}")
