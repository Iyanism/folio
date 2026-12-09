import uuid

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.forms import (
    DeleteAccountForm,
    OnboardingForm,
    ProfileForm,
    SignupForm,
    UsernameSetupForm,
)
from accounts.models import Following, User, UserProfile
from accounts.query import profile_post
from blogs.models import Post


def signup(request: HttpRequest):
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("onboarding_username")
    else:
        form = SignupForm()

    return render(request, "accounts/signup.html", {"form": form})


def public_profile(request: HttpRequest, username: str):
    user_profile: UserProfile = get_object_or_404(UserProfile, username=username)
    posts = profile_post(user_profile)
    is_following = False
    if request.user.is_authenticated and request.user.pk != user_profile.user_id:
        is_following = Following.objects.filter(
            follower=request.user,
            followed=user_profile.user,
        ).exists()
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": user_profile,
            "posts": posts,
            "is_following": is_following,
        },
    )


@login_required
def profile(request: HttpRequest):
    user_profile: UserProfile = get_object_or_404(
        UserProfile.objects.select_related("user"), user=request.user
    )
    posts = profile_post(user_profile)
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": user_profile,
            "posts": posts,
        },
    )


@login_required
def edit_profile(request: HttpRequest):
    user_profile: UserProfile = get_object_or_404(UserProfile, user=request.user)

    if request.method == "POST":
        form = ProfileForm(request.POST, instance=user_profile)
        if form.is_valid():
            form.save()
            return redirect("profile")
    else:
        form = ProfileForm(instance=user_profile)

    return render(request, "accounts/edit_profile.html", {"form": form})


@login_required
def onboarding_username(request: HttpRequest):
    user_profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = UsernameSetupForm(request.POST, instance=user_profile)
        if form.is_valid():
            form.save()
            return redirect("onboarding")
    else:
        form = UsernameSetupForm(instance=user_profile)

    return render(request, "accounts/onboarding_username.html", {"form": form})


@login_required
def onboarding(request: HttpRequest):
    user_profile: UserProfile = get_object_or_404(UserProfile, user=request.user)

    if request.method == "POST":
        if "skip" in request.POST:
            if not user_profile.username:
                return redirect("onboarding_username")
            user_profile.onboarding_completed = True
            user_profile.save()
            return redirect("home")
        form = OnboardingForm(request.POST, instance=user_profile)
        if form.is_valid():
            user_profile = form.save(commit=False)
            user_profile.onboarding_completed = True
            user_profile.save()
            return redirect("home")
    else:
        form = OnboardingForm(instance=user_profile)

    return render(request, "accounts/onboarding.html", {"form": form})


def password_reset(request: HttpRequest):
    if request.method == "POST":
        form = PasswordResetForm(request.POST)
        if form.is_valid():
            form.save(request=request)
            return redirect("password_reset_done")  # <-- added
    else:
        form = PasswordResetForm()

    return render(request, "accounts/password_reset.html", {"form": form})


@login_required
def password_change(request: HttpRequest):
    if request.method == "POST":
        form = PasswordChangeForm(data=request.POST, user=request.user)
        if form.is_valid():
            form.save()
            update_session_auth_hash(request, form.user)
    else:
        form = PasswordChangeForm(user=request.user)

    return render(request, "accounts/password_change.html", {"form": form})


@login_required
def account_delete(request: HttpRequest):
    if request.method == "POST":
        form = DeleteAccountForm(request.POST, user=request.user)
        if form.is_valid():
            user = request.user
            with transaction.atomic():
                # anonymize User
                user.username = f"deleted_{uuid.uuid4().hex[:8]}"
                user.email = f"deleted_{uuid.uuid4().hex[:8]}@example.com"
                user.set_unusable_password()
                user.is_active = False
                user.save()

                # anonymize Profile
                try:
                    profile = user.profile
                except ObjectDoesNotExist:
                    profile = None
                if profile:
                    profile.username = f"deleted_{uuid.uuid4().hex[:8]}"
                    profile.display_name = f"Deleted {uuid.uuid4().hex[:8]}"
                    profile.bio = ""
                    profile.save()

                Following.objects.filter(followed=user).delete()
                Following.objects.filter(follower=user).delete()

            logout(request)
            messages.success(request, "You have successfully deleted your account.")
            return redirect("home")
    else:
        form = DeleteAccountForm(user=request.user)

    return render(request, "accounts/delete_account_confirm.html", {"form": form})


@login_required
@require_POST
def following(request: HttpRequest, pk: int):
    target: User = get_object_or_404(User, pk=pk)
    if target == request.user:
        return redirect("home")
    follow, created = Following.objects.get_or_create(
        followed=target, follower=request.user
    )
    if not created:
        follow.delete()
    referer = request.headers.get("Referer")
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect("home")
