from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.utils import timezone

from accounts.models import Following
from blogs.models import Bookmark, Comment, Like, Post
from blogs.queries import (
    apply_feed,
    apply_query,
    apply_tag,
    get_base_posts,
    get_bookmark_post_ids,
    get_featured_posts,
    get_followed_ids,
    get_latest_posts,
    get_mini_posts,
    get_trending_posts,
)

from .helpers import create_post, create_tag, create_user


def set_publish_date(post, days_ago):
    Post.objects.filter(pk=post.pk).update(
        publish_date=timezone.now() - timedelta(days=days_ago)
    )
    post.refresh_from_db()


class BasePostQueryTests(TestCase):
    def test_get_base_posts_returns_posts(self):
        create_post(title="One")
        create_post(title="Two")

        self.assertEqual(get_base_posts().count(), 2)


class FeedQueryTests(TestCase):
    def setUp(self):
        self.user = create_user(email="feed-user@example.com")
        self.followed_author = create_user(email="followed-author@example.com")
        self.other_author = create_user(email="other-author@example.com")

    def test_apply_feed_following_filters_by_followed_authors(self):
        Following.objects.create(
            followed=self.followed_author, follower=self.user
        )
        followed_post = create_post(author=self.followed_author)
        create_post(author=self.other_author)

        result = apply_feed(
            Post.objects.all(),
            "following",
            self.user,
            {self.followed_author.pk},
        )

        self.assertEqual(list(result), [followed_post])

    def test_apply_feed_following_is_ignored_for_anonymous_users(self):
        post = create_post(author=self.followed_author)

        result = apply_feed(
            Post.objects.all(),
            "following",
            AnonymousUser(),
            {self.followed_author.pk},
        )

        self.assertEqual(list(result), [post])

    def test_apply_feed_latest_orders_newest_first(self):
        older = create_post(author=self.user, title="Older")
        newer = create_post(author=self.user, title="Newer")
        set_publish_date(older, 2)
        set_publish_date(newer, 1)

        result = apply_feed(Post.objects.all(), "latest", AnonymousUser(), set())

        self.assertEqual(list(result), [newer, older])

    def test_apply_feed_for_you_returns_all_posts(self):
        first = create_post(author=self.user)
        second = create_post(author=self.other_author)

        result = apply_feed(Post.objects.all(), "for_you", AnonymousUser(), set())

        self.assertEqual(set(result), {first, second})

    def test_apply_feed_for_you_ranks_followed_authors_first(self):
        Following.objects.create(
            followed=self.followed_author, follower=self.user
        )
        followed_post = create_post(
            author=self.followed_author, title="Followed"
        )
        other_post = create_post(author=self.other_author, title="Other")

        result = list(
            apply_feed(
                Post.objects.all(),
                "for_you",
                self.user,
                {self.followed_author.pk},
            )
        )

        self.assertEqual(result[0], followed_post)
        self.assertIn(other_post, result)


class TagQueryTests(TestCase):
    def test_apply_tag_filters_by_slug(self):
        tag = create_tag("Django")
        matching = create_post(title="Matching")
        matching.tags.add(tag)
        create_post(title="Not Matching")

        result = apply_tag(Post.objects.all(), tag.slug)

        self.assertEqual(list(result), [matching])

    def test_apply_tag_without_slug_returns_all_posts(self):
        create_post(title="One")
        create_post(title="Two")

        self.assertEqual(apply_tag(Post.objects.all(), None).count(), 2)


class SearchQueryTests(TestCase):
    def test_apply_query_matches_supported_fields(self):
        title_post = create_post(title="Django title")
        subtitle_post = create_post(title="Subtitle", subtitle="Django subtitle")
        body_post = create_post(title="Body", body="Django body")

        tag = create_tag("Django")
        tag_post = create_post(title="Tagged")
        tag_post.tags.add(tag)

        username_author = create_user(email="username-author@example.com")
        username_author.profile.username = "django_user"
        username_author.profile.save()
        username_post = create_post(author=username_author, title="Username")

        display_author = create_user(email="display-author@example.com")
        display_author.profile.display_name = "Django Writer"
        display_author.profile.save()
        display_post = create_post(author=display_author, title="Display")

        unrelated = create_post(title="Unrelated", body="Nothing here")

        result = apply_query(Post.objects.all(), "Django")

        for post in [
            title_post,
            subtitle_post,
            body_post,
            tag_post,
            username_post,
            display_post,
        ]:
            self.assertIn(post, result)
        self.assertNotIn(unrelated, result)

    def test_apply_query_returns_distinct_results(self):
        first_tag = create_tag("django")
        second_tag = create_tag("django-rest")
        post = create_post(title="Tagged Twice")
        post.tags.add(first_tag, second_tag)

        result = apply_query(Post.objects.all(), "django")

        self.assertEqual(result.count(), 1)

    def test_apply_query_without_query_returns_all_posts(self):
        create_post(title="One")
        create_post(title="Two")

        self.assertEqual(apply_query(Post.objects.all(), None).count(), 2)


class FeaturedAndTrendingQueryTests(TestCase):
    def setUp(self):
        self.users = [
            create_user(email=f"query-user-{index}@example.com")
            for index in range(4)
        ]

    def test_get_featured_posts_returns_most_liked_post(self):
        popular = create_post(title="Popular")
        other = create_post(title="Other")
        Like.objects.create(user=self.users[0], post=popular)
        Like.objects.create(user=self.users[1], post=popular)
        Like.objects.create(user=self.users[2], post=other)

        self.assertEqual(
            get_featured_posts(Post.objects.all(), AnonymousUser()), popular
        )

    def test_get_featured_posts_breaks_ties_by_publish_date(self):
        older = create_post(title="Older")
        newer = create_post(title="Newer")
        set_publish_date(older, 2)
        set_publish_date(newer, 1)
        Like.objects.create(user=self.users[0], post=older)
        Like.objects.create(user=self.users[1], post=newer)

        self.assertEqual(
            get_featured_posts(Post.objects.all(), AnonymousUser()), newer
        )

    def test_get_trending_posts_orders_and_limits_results(self):
        first = create_post(title="First")
        second = create_post(title="Second")
        third = create_post(title="Third")
        fourth = create_post(title="Fourth")

        Like.objects.create(user=self.users[0], post=first)
        Like.objects.create(user=self.users[1], post=first)
        Like.objects.create(user=self.users[2], post=second)
        Like.objects.create(user=self.users[3], post=third)

        Comment.objects.create(post=second, user=self.users[0], body="One")
        Comment.objects.create(post=second, user=self.users[1], body="Two")
        Comment.objects.create(post=third, user=self.users[0], body="Three")

        result = list(get_trending_posts(Post.objects.all(), AnonymousUser()))

        self.assertEqual(result, [first, second, third])
        self.assertNotIn(fourth, result)


class ListQueryTests(TestCase):
    def test_get_latest_posts_orders_and_limits(self):
        posts = [create_post(title=f"Post {index}") for index in range(5)]
        for index, post in enumerate(posts):
            set_publish_date(post, 4 - index)

        result = get_latest_posts(Post.objects.all(), limit=2)

        self.assertEqual(result, [posts[4], posts[3]])

    def test_get_mini_posts_orders_and_limits(self):
        posts = [create_post(title=f"Post {index}") for index in range(5)]
        for index, post in enumerate(posts):
            set_publish_date(post, 4 - index)

        result = get_mini_posts(Post.objects.all(), limit=3)

        self.assertEqual(result, [posts[4], posts[3], posts[2]])


class UserSpecificQueryTests(TestCase):
    def setUp(self):
        self.user = create_user(email="specific-user@example.com")

    def test_get_followed_ids_for_anonymous_user(self):
        self.assertEqual(get_followed_ids(AnonymousUser()), set())

    def test_get_followed_ids_for_authenticated_user(self):
        first = create_user(email="followed-one@example.com")
        second = create_user(email="followed-two@example.com")
        Following.objects.create(followed=first, follower=self.user)
        Following.objects.create(followed=second, follower=self.user)

        self.assertEqual(
            get_followed_ids(self.user), {first.pk, second.pk}
        )

    def test_get_bookmark_post_ids_for_anonymous_user(self):
        self.assertEqual(get_bookmark_post_ids(AnonymousUser()), set())

    def test_get_bookmark_post_ids_for_authenticated_user(self):
        first = create_post(author=self.user)
        second = create_post(author=self.user)
        Bookmark.objects.create(user=self.user, post=first)
        Bookmark.objects.create(user=self.user, post=second)

        self.assertEqual(
            get_bookmark_post_ids(self.user), {first.pk, second.pk}
        )
