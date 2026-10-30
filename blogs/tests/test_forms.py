from django.test import TestCase

from blogs.forms import CommentForm, PostForm
from blogs.models import Comment

from .helpers import create_post, create_tag, create_user


class PostFormTests(TestCase):
    def setUp(self):
        self.user = create_user(email="post-form@example.com")

    def test_valid_form_saves_post_and_tags(self):
        tag = create_tag("Testing")
        form = PostForm(
            data={
                "title": "Form Title",
                "subtitle": "Form subtitle",
                "body": "Form body",
                "tags": [tag.pk],
                "cover_url": "https://example.com/cover.jpg",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        post = form.save(commit=False)
        post.author = self.user
        post.save()
        form.save_m2m()

        self.assertEqual(post.title, "Form Title")
        self.assertIn(tag, post.tags.all())

    def test_title_and_body_are_required(self):
        form = PostForm(data={"title": "", "body": ""})

        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)
        self.assertIn("body", form.errors)

    def test_optional_fields_can_be_blank(self):
        form = PostForm(data={"title": "Title", "body": "Body"})

        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_cover_url_is_rejected(self):
        form = PostForm(
            data={
                "title": "Title",
                "body": "Body",
                "cover_url": "not-a-url",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("cover_url", form.errors)


class CommentFormTests(TestCase):
    def setUp(self):
        self.user = create_user(email="comment-form@example.com")
        self.post = create_post(author=self.user, title="Comment Post")

    def test_valid_comment(self):
        form = CommentForm(data={"body": "A comment"})

        self.assertTrue(form.is_valid(), form.errors)

    def test_body_is_required(self):
        form = CommentForm(data={"body": ""})

        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)

    def test_parent_from_another_post_is_rejected(self):
        other_post = create_post(author=self.user, title="Other Post")
        parent = Comment.objects.create(
            post=other_post, user=self.user, body="Parent"
        )
        form = CommentForm(
            data={"body": "Reply", "parent": parent.pk},
            instance=Comment(post=self.post, user=self.user),
        )

        self.assertFalse(form.is_valid())
        self.assertTrue(form.non_field_errors())
