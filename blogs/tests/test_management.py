from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.models import UserProfile
from blogs.management.commands.seed_posts import AUTHORS, POSTS, TAGS
from blogs.models import Comment, Like, Post, Tag

from .helpers import create_user


class SeedPostsCommandTests(TestCase):
    def setUp(self):
        for email, display_name, username in AUTHORS:
            user = create_user(email=email)
            profile = user.profile
            profile.display_name = display_name
            profile.username = username
            profile.save()

    def run_command(self, **options):
        out = StringIO()
        call_command("seed_posts", stdout=out, **options)
        return out.getvalue()

    def test_seed_creates_expected_content(self):
        self.run_command()

        self.assertEqual(Post.objects.count(), len(POSTS))
        self.assertEqual(Tag.objects.count(), len(TAGS))
        self.assertEqual(Like.objects.count(), len(POSTS) * len(AUTHORS))
        self.assertEqual(
            Comment.objects.count(),
            sum(post[5] for post in POSTS),
        )
        for email, display_name, username in AUTHORS:
            profile = UserProfile.objects.get(user__email=email)
            self.assertEqual(profile.display_name, display_name)
            self.assertEqual(profile.username, username)

    def test_seed_is_idempotent(self):
        self.run_command()
        self.run_command()

        self.assertEqual(Post.objects.count(), len(POSTS))
        self.assertEqual(Tag.objects.count(), len(TAGS))
        self.assertEqual(Like.objects.count(), len(POSTS) * len(AUTHORS))
        self.assertEqual(
            Comment.objects.count(),
            sum(post[5] for post in POSTS),
        )

    def test_wipe_reseeds_posts(self):
        self.run_command()

        self.run_command(wipe=True)

        self.assertEqual(Post.objects.count(), len(POSTS))
        self.assertEqual(Like.objects.count(), len(POSTS) * len(AUTHORS))
        self.assertEqual(
            Comment.objects.count(),
            sum(post[5] for post in POSTS),
        )
