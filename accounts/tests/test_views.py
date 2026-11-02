from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Following, UserProfile
from blogs.models import Post

from .helpers import create_user

User = get_user_model()


class SignupViewTests(TestCase):
    def test_get_renders_form(self):
        response = self.client.get(reverse("signup"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/signup.html")

    def test_post_creates_user_logs_in_and_redirects(self):
        response = self.client.post(
            reverse("signup"),
            {
                "email": "new@example.com",
                "password1": "StrongPass!234",
                "password2": "StrongPass!234",
            },
        )

        self.assertRedirects(response, reverse("onboarding_username"))
        user = User.objects.get(email="new@example.com")
        self.assertTrue(user.check_password("StrongPass!234"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_invalid_post_does_not_create_user(self):
        response = self.client.post(
            reverse("signup"),
            {
                "email": "new@example.com",
                "password1": "StrongPass!234",
                "password2": "DifferentPass!234",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())


class LoginLogoutViewTests(TestCase):
    def test_login_with_email(self):
        user = create_user(email="login@example.com", password="StrongPass!234")

        response = self.client.post(
            reverse("login"),
            {"username": "login@example.com", "password": "StrongPass!234"},
        )

        self.assertRedirects(response, "/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_logout_redirects_to_login(self):
        user = create_user(email="logout@example.com")
        self.client.force_login(user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, "/accounts/login/")


class ProfileViewTests(TestCase):
    def test_requires_login(self):
        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("profile"), response.url)
        self.assertIn("next=", response.url)

    def test_shows_authored_posts(self):
        user = create_user(email="author@example.com")
        post = Post.objects.create(
            author=user, title="My Story", body="Story body"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile.html")
        self.assertEqual(response.context["profile"].user, user)
        self.assertIn(post, response.context["posts"])
        self.assertContains(response, post.title)

    def test_missing_profile_returns_404(self):
        user = create_user(email="no-profile@example.com")
        user.profile.delete()
        self.client.force_login(user)

        response = self.client.get(reverse("profile"))

        self.assertEqual(response.status_code, 404)


class EditProfileViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="edit-profile@example.com")
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("edit_profile"))

        self.assertEqual(response.status_code, 302)

    def test_get_renders_form(self):
        response = self.client.get(reverse("edit_profile"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/edit_profile.html")

    def test_post_updates_profile(self):
        response = self.client.post(
            reverse("edit_profile"),
            {
                "username": "EditedHandle",
                "display_name": "Edited Name",
                "bio": "Edited bio",
                "gender": "M",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.username, "editedhandle")
        self.assertEqual(self.user.profile.display_name, "Edited Name")
        self.assertEqual(self.user.profile.bio, "Edited bio")
        self.assertEqual(self.user.profile.gender, "M")

    def test_invalid_post_does_not_update_profile(self):
        original_username = self.user.profile.username

        response = self.client.post(
            reverse("edit_profile"),
            {
                "username": "",
                "display_name": "Edited Name",
                "bio": "Edited bio",
                "gender": "M",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.username, original_username)


class OnboardingUsernameViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="onboarding-username@example.com")
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("onboarding_username"))

        self.assertEqual(response.status_code, 302)

    def test_get_renders_form(self):
        response = self.client.get(reverse("onboarding_username"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/onboarding_username.html")

    def test_post_saves_username_and_redirects(self):
        response = self.client.post(
            reverse("onboarding_username"), {"username": "ChosenHandle"}
        )

        self.assertRedirects(response, reverse("onboarding"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.username, "chosenhandle")

    def test_creates_profile_when_missing(self):
        self.user.profile.delete()

        response = self.client.get(reverse("onboarding_username"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())


class OnboardingViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="onboarding@example.com")
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("onboarding"))

        self.assertEqual(response.status_code, 302)

    def test_get_renders_form(self):
        response = self.client.get(reverse("onboarding"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/onboarding.html")

    def test_skip_without_username_redirects_to_username_step(self):
        self.user.profile.username = ""
        self.user.profile.save()

        response = self.client.post(reverse("onboarding"), {"skip": "1"})

        self.assertRedirects(response, reverse("onboarding_username"))
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.onboarding_completed)

    def test_skip_with_username_completes_onboarding(self):
        response = self.client.post(reverse("onboarding"), {"skip": "1"})

        self.assertRedirects(response, reverse("home"))
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.onboarding_completed)

    def test_valid_post_completes_onboarding_and_saves_fields(self):
        response = self.client.post(
            reverse("onboarding"),
            {
                "display_name": "Onboarding Name",
                "gender": "F",
                "bio": "Onboarding bio",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.onboarding_completed)
        self.assertEqual(self.user.profile.display_name, "Onboarding Name")
        self.assertEqual(self.user.profile.gender, "F")
        self.assertEqual(self.user.profile.bio, "Onboarding bio")


class FollowingViewTests(TestCase):
    def setUp(self):
        self.user = create_user(email="follower-view@example.com")
        self.target = create_user(email="target-view@example.com")
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()

        response = self.client.post(reverse("follow", args=[self.target.pk]))

        self.assertEqual(response.status_code, 302)

    def test_post_follows_target(self):
        response = self.client.post(reverse("follow", args=[self.target.pk]))

        self.assertRedirects(response, reverse("home"))
        self.assertTrue(
            Following.objects.filter(
                followed=self.target, follower=self.user
            ).exists()
        )

    def test_second_post_unfollows_target(self):
        self.client.post(reverse("follow", args=[self.target.pk]))

        response = self.client.post(reverse("follow", args=[self.target.pk]))

        self.assertRedirects(response, reverse("home"))
        self.assertFalse(
            Following.objects.filter(
                followed=self.target, follower=self.user
            ).exists()
        )

    def test_cannot_follow_self(self):
        response = self.client.post(reverse("follow", args=[self.user.pk]))

        self.assertRedirects(response, reverse("home"))
        self.assertFalse(
            Following.objects.filter(
                followed=self.user, follower=self.user
            ).exists()
        )

    def test_redirects_to_referer_when_present(self):
        response = self.client.post(
            reverse("follow", args=[self.target.pk]),
            HTTP_REFERER="/some-page/",
        )

        self.assertEqual(response.url, "/some-page/")

    def test_ignores_unsafe_referer(self):
        response = self.client.post(
            reverse("follow", args=[self.target.pk]),
            HTTP_REFERER="https://evil.example/steal",
        )

        self.assertRedirects(response, reverse("home"))

    def test_ignores_protocol_relative_referer(self):
        response = self.client.post(
            reverse("follow", args=[self.target.pk]),
            HTTP_REFERER="//evil.example/steal",
        )

        self.assertRedirects(response, reverse("home"))

    def test_get_is_not_allowed(self):
        response = self.client.get(reverse("follow", args=[self.target.pk]))

        self.assertEqual(response.status_code, 405)
