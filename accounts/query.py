from accounts.models import User, UserProfile
from blogs.models import Post


def profile_post(user_profile: UserProfile):
    return (
        Post.objects.filter(author=user_profile.user)
        .select_related("author__profile")
        .prefetch_related("tags")
        .order_by("-publish_date")
    )


def users():
    return User.objects.filter()

