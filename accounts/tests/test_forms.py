from django.test import TestCase

from accounts.forms import (
    OnboardingForm,
    ProfileForm,
    SignupForm,
    UsernameSetupForm,
)
from accounts.models import User

from .helpers import create_user


class SignupFormTests(TestCase):
    def test_valid_signup_creates_user(self):
        form = SignupForm(
            data={
                "email": "new@example.com",
                "password1": "StrongPass!234",
                "password2": "StrongPass!234",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(user.check_password("StrongPass!234"))

    def test_duplicate_email_is_rejected(self):
        create_user(email="duplicate@example.com")
        form = SignupForm(
            data={
                "email": "duplicate@example.com",
                "password1": "StrongPass!234",
                "password2": "StrongPass!234",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_password_mismatch_is_rejected(self):
        form = SignupForm(
            data={
                "email": "new@example.com",
                "password1": "StrongPass!234",
                "password2": "DifferentPass!234",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_short_password_is_rejected(self):
        form = SignupForm(
            data={
                "email": "new@example.com",
                "password1": "short",
                "password2": "short",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)


class ProfileFormTests(TestCase):
    def setUp(self):
        self.user = create_user(email="profile-form@example.com")
        self.profile = self.user.profile

    def test_valid_update_normalizes_username(self):
        form = ProfileForm(
            data={
                "username": "  NewHandle  ",
                "display_name": "New Name",
                "bio": "A short bio",
                "gender": "F",
            },
            instance=self.profile,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.username, "newhandle")
        self.assertEqual(self.profile.display_name, "New Name")
        self.assertEqual(self.profile.bio, "A short bio")
        self.assertEqual(self.profile.gender, "F")

    def test_blank_username_is_rejected(self):
        form = ProfileForm(
            data={
                "username": "",
                "display_name": "New Name",
                "bio": "",
                "gender": "",
            },
            instance=self.profile,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)


class UsernameSetupFormTests(TestCase):
    def setUp(self):
        self.user = create_user(email="username-form@example.com")
        self.profile = self.user.profile

    def test_valid_username_is_normalized(self):
        form = UsernameSetupForm(
            data={"username": "  NewHandle  "}, instance=self.profile
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.username, "newhandle")

    def test_blank_username_is_rejected(self):
        form = UsernameSetupForm(data={"username": ""}, instance=self.profile)

        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)


class OnboardingFormTests(TestCase):
    def setUp(self):
        self.user = create_user(email="onboarding-form@example.com")
        self.profile = self.user.profile

    def test_valid_onboarding_saves_fields(self):
        form = OnboardingForm(
            data={
                "display_name": "Onboarding Name",
                "gender": "O",
                "bio": "Onboarding bio",
            },
            instance=self.profile,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.display_name, "Onboarding Name")
        self.assertEqual(self.profile.gender, "O")
        self.assertEqual(self.profile.bio, "Onboarding bio")

    def test_optional_fields_can_be_blank(self):
        form = OnboardingForm(
            data={"display_name": "", "gender": "", "bio": ""},
            instance=self.profile,
        )

        self.assertTrue(form.is_valid(), form.errors)


class UserModelReferenceTests(TestCase):
    def test_signup_form_uses_custom_user_model(self):
        self.assertIs(SignupForm.Meta.model, User)
