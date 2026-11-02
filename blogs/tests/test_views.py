from django.test import TestCase
from django.urls import reverse

from accounts.models import Following
from blogs.models import Bookmark, Comment, Like, Post

from .helpers import create_post, create_tag, create_user


class IndexViewTests(TestCase):
    def test_anonymous_index_renders(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blogs/home.html")
        for key in [
            "featured",
            "trending",
            "latest_posts",
            "posts",
            "tags",
            "mini_ideas",
            "is_following",
            "bookmark_posts",
        ]:
            self.assertIn(key, response.context)

    def test_latest_feed_is_selected(self):
        first = create_post(title="First")
        second = create_post(title="Second")

        response = self.client.get(reverse("home"), {"feed": "latest"})

        self.assertEqual(response.context["feed"], "latest")
        visible = list(response.context["posts"])
        if response.context["featured"]:
            visible.append(response.context["featured"])
        self.assertIn(first, visible)
        self.assertIn(second, visible)

    def test_tag_filter(self):
        tag = create_tag("Django")
        tagged = create_post(title="Tagged")
        tagged.tags.add(tag)
        untagged = create_post(title="Untagged")

        response = self.client.get(reverse("home"), {"tag": tag.slug})

        visible = list(response.context["posts"])
        if response.context["featured"]:
            visible.append(response.context["featured"])
        self.assertIn(tagged, visible)
        self.assertNotIn(untagged, response.context["posts"])

    def test_search_filter(self):
        matching = create_post(title="UniqueNeedle Story")
        create_post(title="Other Story")

        response = self.client.get(reverse("home"), {"q": "UniqueNeedle"})

        visible = list(response.context["posts"])
        if response.context["featured"]:
            visible.append(response.context["featured"])
        self.assertIn(matching, visible)

    def test_following_feed(self):
        user = create_user(email="index-follower@example.com")
        followed_author = create_user(email="index-followed@example.com")
        other_author = create_user(email="index-other@example.com")
        Following.objects.create(followed=followed_author, follower=user)
        followed_post = create_post(author=followed_author, title="Followed")
        other_post = create_post(author=other_author, title="Other")
        self.client.force_login(user)

        response = self.client.get(reverse("home"), {"feed": "following"})

        visible = list(response.context["posts"])
        if response.context["featured"]:
            visible.append(response.context["featured"])
        self.assertIn(followed_post, visible)
        self.assertNotIn(other_post, response.context["posts"])
        self.assertIn(followed_author.pk, response.context["is_following"])

    def test_authenticated_user_bookmarks_are_in_context(self):
        user = create_user(email="index-bookmarker@example.com")
        post = create_post(author=user)
        Bookmark.objects.create(user=user, post=post)
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertIn(post.pk, response.context["bookmark_posts"])


class PostDetailsViewTests(TestCase):
    def test_renders_post(self):
        post = create_post(title="Details Post")

        response = self.client.get(
            reverse("post_details", kwargs={"slug": post.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blogs/post_details.html")
        self.assertEqual(response.context["post"], post)

    def test_renders_author_profile_link(self):
        author = create_user(email="details-profile-link@example.com")
        post = create_post(author=author)

        response = self.client.get(
            reverse("post_details", kwargs={"slug": post.slug})
        )

        self.assertContains(
            response,
            reverse("profile_public", args=[author.profile.username]),
        )

    def test_unknown_slug_returns_404(self):
        response = self.client.get(
            reverse("post_details", kwargs={"slug": "missing-slug"})
        )

        self.assertEqual(response.status_code, 404)

    def test_comments_and_authenticated_flags(self):
        author = create_user(email="details-author@example.com")
        viewer = create_user(email="details-viewer@example.com")
        post = create_post(author=author, title="Details Post")
        comment = Comment.objects.create(
            post=post, user=viewer, body="Top level"
        )
        reply = Comment.objects.create(
            post=post, user=author, body="Reply", parent=comment
        )
        Like.objects.create(user=viewer, post=post)
        Like.objects.create(user=viewer, comment=comment)
        Bookmark.objects.create(user=viewer, post=post)
        Following.objects.create(followed=author, follower=viewer)
        self.client.force_login(viewer)

        response = self.client.get(
            reverse("post_details", kwargs={"slug": post.slug})
        )

        self.assertTrue(response.context["is_post_liked"])
        self.assertTrue(response.context["is_bookmarked"])
        self.assertTrue(response.context["is_following"])
        self.assertIn(comment.pk, response.context["liked_comment_ids"])
        self.assertIn(comment, response.context["comments"])
        self.assertIn(reply, comment.replies.all())

    def test_anonymous_flags_are_false(self):
        post = create_post(title="Anonymous Post")

        response = self.client.get(
            reverse("post_details", kwargs={"slug": post.slug})
        )

        self.assertFalse(response.context["is_post_liked"])
        self.assertFalse(response.context["is_bookmarked"])
        self.assertFalse(response.context["is_following"])
        self.assertEqual(response.context["liked_comment_ids"], set())


class PostNewViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="new-post-author@example.com")

    def test_requires_login(self):
        response = self.client.get(reverse("post_new"))

        self.assertEqual(response.status_code, 302)

    def test_get_renders_editor(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("post_new"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blogs/editor.html")
        self.assertIn("form", response.context)

    def test_editor_autosave_uses_outer_draft_url(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("post_new"))

        self.assertContains(response, "async function saveDraft()")
        self.assertNotContains(response, "async function saveDraft(draftUrl)")

    def test_post_creates_post_with_author_read_time_and_tags(self):
        tag = create_tag("Testing")
        body = "word " * 231
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_new"),
            {
                "title": "New Post",
                "subtitle": "New subtitle",
                "body": body,
                "tags": [tag.pk],
                "cover_url": "",
            },
        )

        post = Post.objects.get(title="New Post")
        self.assertRedirects(response, post.get_absolute_url())
        self.assertEqual(post.author, self.user)
        self.assertEqual(post.read_minutes, 2)
        self.assertIn(tag, post.tags.all())

    def test_invalid_post_does_not_create_post(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_new"), {"title": "", "body": ""}
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.exists())


class BookmarksHomeViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="bookmarks-user@example.com")

    def test_requires_login(self):
        response = self.client.get(reverse("bookmarks_home"))

        self.assertEqual(response.status_code, 302)

    def test_shows_only_bookmarked_posts(self):
        bookmarked = create_post(author=self.user, title="Bookmarked")
        create_post(author=self.user, title="Not Bookmarked")
        Bookmark.objects.create(user=self.user, post=bookmarked)
        self.client.force_login(self.user)

        response = self.client.get(reverse("bookmarks_home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blogs/bookmarks.html")
        self.assertEqual(response.context["posts"], [bookmarked])

    def test_renders_author_profile_link(self):
        author = create_user(email="bookmarks-profile-link@example.com")
        post = create_post(author=author)
        Bookmark.objects.create(user=self.user, post=post)
        self.client.force_login(self.user)

        response = self.client.get(reverse("bookmarks_home"))

        self.assertContains(
            response,
            reverse("profile_public", args=[author.profile.username]),
        )

    def test_empty_bookmarks(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("bookmarks_home"))

        self.assertEqual(response.context["posts"], [])


class PostBookmarkViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="bookmark-toggle@example.com")
        self.post = create_post(author=self.user)

    def test_requires_login(self):
        response = self.client.post(
            reverse("post_bookmark", kwargs={"slug": self.post.slug})
        )

        self.assertEqual(response.status_code, 302)

    def test_post_toggles_bookmark(self):
        self.client.force_login(self.user)
        url = reverse("post_bookmark", kwargs={"slug": self.post.slug})

        response = self.client.post(url)

        self.assertRedirects(response, reverse("home"))
        self.assertTrue(
            Bookmark.objects.filter(user=self.user, post=self.post).exists()
        )

        self.client.post(url)

        self.assertFalse(
            Bookmark.objects.filter(user=self.user, post=self.post).exists()
        )

    def test_redirects_to_safe_referer(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_bookmark", kwargs={"slug": self.post.slug}),
            HTTP_REFERER="/bookmarks/",
        )

        self.assertEqual(response.url, "/bookmarks/")

    def test_ignores_unsafe_referer(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_bookmark", kwargs={"slug": self.post.slug}),
            HTTP_REFERER="https://evil.example/steal",
        )

        self.assertRedirects(response, reverse("home"))

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("post_bookmark", kwargs={"slug": self.post.slug})
        )

        self.assertEqual(response.status_code, 405)

    def test_unknown_slug_returns_404(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_bookmark", kwargs={"slug": "missing-slug"})
        )

        self.assertEqual(response.status_code, 404)


class PostCommentViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="comment-view-user@example.com")
        self.post = create_post(author=self.user, title="Comment View Post")

    def test_requires_login(self):
        response = self.client.post(
            reverse("post_comment", kwargs={"slug": self.post.slug}),
            {"body": "A comment"},
        )

        self.assertEqual(response.status_code, 302)

    def test_post_creates_comment(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_comment", kwargs={"slug": self.post.slug}),
            {"body": "A comment"},
        )

        self.assertEqual(
            response.url, f"{self.post.get_absolute_url()}#comments"
        )
        comment = Comment.objects.get(post=self.post)
        self.assertEqual(comment.user, self.user)
        self.assertEqual(comment.body, "A comment")

    def test_post_creates_reply(self):
        parent = Comment.objects.create(
            post=self.post, user=self.user, body="Parent"
        )
        self.client.force_login(self.user)

        self.client.post(
            reverse("post_comment", kwargs={"slug": self.post.slug}),
            {"body": "Reply", "parent": parent.pk},
        )

        reply = Comment.objects.get(parent=parent)
        self.assertEqual(reply.body, "Reply")

    def test_parent_from_another_post_returns_400(self):
        other_post = create_post(author=self.user, title="Other Post")
        parent = Comment.objects.create(
            post=other_post, user=self.user, body="Parent"
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_comment", kwargs={"slug": self.post.slug}),
            {"body": "Reply", "parent": parent.pk},
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Comment.objects.filter(parent=parent).exists())

    def test_invalid_comment_returns_400(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_comment", kwargs={"slug": self.post.slug}),
            {"body": ""},
        )

        self.assertEqual(response.status_code, 400)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("post_comment", kwargs={"slug": self.post.slug})
        )

        self.assertEqual(response.status_code, 405)


class PostLikeViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="post-like-user@example.com")
        self.post = create_post(author=self.user)

    def test_requires_login(self):
        response = self.client.post(
            reverse("post_like", kwargs={"slug": self.post.slug})
        )

        self.assertEqual(response.status_code, 302)

    def test_post_toggles_like(self):
        self.client.force_login(self.user)
        url = reverse("post_like", kwargs={"slug": self.post.slug})

        response = self.client.post(url)

        self.assertRedirects(response, self.post.get_absolute_url())
        self.assertTrue(
            Like.objects.filter(user=self.user, post=self.post).exists()
        )

        self.client.post(url)

        self.assertFalse(
            Like.objects.filter(user=self.user, post=self.post).exists()
        )

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("post_like", kwargs={"slug": self.post.slug})
        )

        self.assertEqual(response.status_code, 405)

    def test_unknown_slug_returns_404(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("post_like", kwargs={"slug": "missing-slug"})
        )

        self.assertEqual(response.status_code, 404)


class CommentLikeViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="comment-like-user@example.com")
        self.post = create_post(author=self.user)
        self.comment = Comment.objects.create(
            post=self.post, user=self.user, body="Comment"
        )

    def test_requires_login(self):
        response = self.client.post(
            reverse(
                "comment_like",
                kwargs={"pk": self.comment.pk},
            )
        )

        self.assertEqual(response.status_code, 302)

    def test_post_toggles_like(self):
        self.client.force_login(self.user)
        url = reverse(
            "comment_like",
            kwargs={"pk": self.comment.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(response, self.post.get_absolute_url())
        self.assertTrue(
            Like.objects.filter(
                user=self.user, comment=self.comment
            ).exists()
        )

        self.client.post(url)

        self.assertFalse(
            Like.objects.filter(
                user=self.user, comment=self.comment
            ).exists()
        )

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "comment_like",
                kwargs={"pk": self.comment.pk},
            )
        )

        self.assertEqual(response.status_code, 405)

    def test_unknown_comment_returns_404(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "comment_like",
                kwargs={"pk": 99999},
            )
        )

        self.assertEqual(response.status_code, 404)
