from unittest import mock

from django.test import TestCase, TransactionTestCase

from accounts.models import UserProfile

from .helpers import create_user


class ProfileSignalTests(TestCase):
    def test_profile_is_created_when_user_is_created(self):
        user = create_user(email="signal@example.com")

        self.assertTrue(UserProfile.objects.filter(user=user).exists())

    def test_saving_user_does_not_create_another_profile(self):
        user = create_user(email="signal-save@example.com")
        user.first_name = "Updated"
        user.save()

        self.assertEqual(UserProfile.objects.filter(user=user).count(), 1)

    def test_generated_username_is_based_on_email(self):
        user = create_user(email="Jane.Doe@example.com")

        self.assertTrue(user.profile.username.startswith("jane"))

    def test_generated_usernames_are_unique(self):
        first = create_user(email="same@one.example.com")
        second = create_user(email="same@two.example.com")

        self.assertNotEqual(first.profile.username, second.profile.username)


class ProfileSignalIntegrityTests(TransactionTestCase):
    def test_raises_runtime_error_on_username_collision(self):
        first = create_user(email="collision-one@example.com")

        with mock.patch(
            "accounts.signals._generate_username",
            return_value=first.profile.username,
        ), self.assertRaises(RuntimeError):
            create_user(email="collision-two@example.com")
