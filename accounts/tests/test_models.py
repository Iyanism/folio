from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import Following, UserProfile

from .helpers import create_user

User = get_user_model()


class UserManagerTests(TestCase):
    def test_create_user_normalizes_email_and_hashes_password(self):
        user = User.objects.create_user(
            email="Test@Example.COM", password="s3cret-pass"
        )

        self.assertEqual(user.email, "Test@example.com")
        self.assertNotEqual(user.password, "s3cret-pass")
        self.assertTrue(user.check_password("s3cret-pass"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="s3cret-pass")

    def test_create_superuser_sets_required_flags(self):
        user = User.objects.create_superuser(
            email="admin@example.com", password="s3cret-pass"
        )

        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_create_superuser_rejects_false_staff_flag(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com",
                password="s3cret-pass",
                is_staff=False,
            )

    def test_create_superuser_rejects_false_superuser_flag(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com",
                password="s3cret-pass",
                is_superuser=False,
            )


class UserModelTests(TestCase):
    def test_str_returns_email(self):
        user = create_user(email="str@example.com")

        self.assertEqual(str(user), "str@example.com")

    def test_email_is_unique(self):
        create_user(email="duplicate@example.com")

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(
                email="duplicate@example.com",
                password="s3cret-pass",
            )

    def test_username_field_is_email(self):
        self.assertEqual(User.USERNAME_FIELD, "email")


class UserProfileTests(TestCase):
    def test_profile_is_created_with_defaults(self):
        user = create_user(email="profile@example.com")

        profile = user.profile

        self.assertFalse(profile.onboarding_completed)
        self.assertEqual(profile.display_name, "")
        self.assertEqual(profile.bio, "")
        self.assertEqual(profile.gender, "")
        self.assertTrue(profile.username)

    def test_str_prefers_display_name(self):
        user = create_user(email="display@example.com")
        profile = user.profile
        profile.display_name = "Display Name"
        profile.username = "handle"
        profile.save()

        self.assertEqual(str(profile), "Display Name")

    def test_str_falls_back_to_username(self):
        user = create_user(email="username@example.com")
        profile = user.profile
        profile.display_name = ""
        profile.username = "handle"
        profile.save()

        self.assertEqual(str(profile), "handle")

    def test_str_falls_back_to_email(self):
        user = create_user(email="fallback@example.com")
        profile = user.profile
        profile.display_name = ""
        profile.username = ""
        profile.save()

        self.assertEqual(str(profile), user.email)

    def test_gender_choices(self):
        self.assertEqual(
            list(UserProfile.Gender.choices),
            [("M", "Male"), ("F", "Female"), ("O", "Others")],
        )


class FollowingTests(TestCase):
    def setUp(self):
        self.follower = create_user(email="follower@example.com")
        self.followed = create_user(email="followed@example.com")

    def test_follow_relationships(self):
        following = Following.objects.create(
            followed=self.followed, follower=self.follower
        )

        self.assertIn(following, self.follower.followings.all())
        self.assertIn(following, self.followed.followers.all())

    def test_unique_follower_constraint(self):
        Following.objects.create(followed=self.followed, follower=self.follower)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Following.objects.create(
                followed=self.followed, follower=self.follower
            )

    def test_cannot_follow_self(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Following.objects.create(
                followed=self.follower, follower=self.follower
            )

    def test_str_uses_display_names(self):
        self.follower.profile.display_name = "Follower"
        self.follower.profile.save()
        self.followed.profile.display_name = "Followed"
        self.followed.profile.save()
        following = Following.objects.create(
            followed=self.followed, follower=self.follower
        )

        self.assertEqual(str(following), "Followed")

    def test_str_falls_back_to_emails(self):
        following = Following.objects.create(
            followed=self.followed, follower=self.follower
        )

        self.assertEqual(
            str(following), f"{self.follower.email} → {self.followed.email}"
        )
