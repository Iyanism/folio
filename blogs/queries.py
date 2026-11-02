from datetime import timedelta

from django.contrib.auth.models import User, AnonymousUser
from django.db.models import Q, F, Count, Case, When, Value, IntegerField
from django.utils import timezone

from accounts.models import Following
from blogs.models import Post, Bookmark, Like


def get_base_posts():
    return (
        Post.objects
        .select_related("author__profile")
        .prefetch_related("tags")
    )

def apply_for_you(posts, user, followed_ids):
    """
    Rank posts for the current user.

    Score =
        50  if the author is someone the user follows
      + 20  if the post has a tag the user has liked/bookmarked before
      +  1 per like on the post

    Users who aren't logged in just get most-liked posts.
    """
    # --- anonymous users: just show popular posts ---
    if not user.is_authenticated:
        return (
            posts.annotate(num_likes=Count("likes", distinct=True))
            .order_by("-num_likes", "-publish_date")
        )

    # --- 1. tags the user has shown interest in ---
    liked_tag_ids = set(
        Like.objects.filter(user=user, post__isnull=False)
        .values_list("post__tags__id", flat=True)
    )
    bookmarked_tag_ids = set(
        Bookmark.objects.filter(user=user)
        .values_list("post__tags__id", flat=True)
    )
    interest_tag_ids = (liked_tag_ids | bookmarked_tag_ids) - {None}

    # --- 2. posts the user has already seen (don't show again) ---
    seen_post_ids = set(
        Like.objects.filter(user=user, post__isnull=False)
        .values_list("post_id", flat=True)
    ) | set(
        Bookmark.objects.filter(user=user).values_list("post_id", flat=True)
    )

    if seen_post_ids:
        posts = posts.exclude(pk__in=seen_post_ids)

    # --- 3. don't show users their own posts in their feed ---
    posts = posts.exclude(author=user)

    # --- 4. score and sort ---
    posts = posts.annotate(
        from_followed=Case(
            When(author_id__in=followed_ids, then=Value(50)),
            default=Value(0),
            output_field=IntegerField(),
        ),
        matches_interest=Case(
            When(tags__id__in=interest_tag_ids, then=Value(20)),
            default=Value(0),
            output_field=IntegerField(),
        ),
        num_likes=Count("likes", distinct=True),
    ).annotate(
        score=F("from_followed") + F("matches_interest") + F("num_likes")
    ).order_by("-score", "-publish_date")

    return posts.distinct()

def apply_feed(posts: Post, feed: str, user, followed_ids):
    if feed == "for_you":
        posts = apply_for_you(posts, user, followed_ids)
    if user.is_authenticated:
        if feed == "following":
            posts = posts.filter(author__id__in=followed_ids)
    if feed == "latest":
        posts = posts.order_by("-publish_date")
    return posts


def apply_tag(posts: Post, tag_slug: str | None):
    if not tag_slug:
        return posts
    return posts.filter(tags__slug=tag_slug).order_by("-publish_date")


def apply_query(posts: Post, query: str | None):
    if not query:
        return posts
    return posts.filter(
            Q(title__icontains=query)
            | Q(subtitle__icontains=query)
            | Q(body__icontains=query)
            | Q(tags__name__icontains=query)
            | Q(author__profile__username__icontains=query)
            | Q(author__profile__display_name__icontains=query)
        ).distinct()

def get_featured_posts(posts: Post, user: User | AnonymousUser):
    posts = posts.annotate(num_likes=Count("likes", distinct=True))
    if user.is_authenticated:
        posts = posts.exclude(author=user)
    return posts.order_by("-num_likes", "-publish_date").first()

def get_trending_posts(posts: Post, user, exclude_pk=None, days: int = 14, limit: int = 3):
    cutoff = timezone.now() - timedelta(days=days)
    posts = posts.filter(publish_date__gte=cutoff).annotate(
        num_likes=Count("likes", distinct=True),
        num_comments=Count("comments", distinct=True),
    )
    if user.is_authenticated:
        posts = posts.exclude(author=user)
    if exclude_pk:
        posts = posts.exclude(pk=exclude_pk)
    return posts.order_by("-num_likes", "-num_comments", "-publish_date")[:limit]

def get_latest_posts(posts: Post, limit: int = 4):
    return list(
        posts.order_by("-publish_date")
    )[:limit]

def get_followed_ids(user: User | AnonymousUser):
    if not user.is_authenticated:
        return set()
    return set(
        Following.objects
        .filter(follower=user)
        .values_list("followed_id", flat=True)
    )

def get_mini_posts(posts: Post, limit: int = 3):
    return list(
        posts.order_by("-publish_date")
    )[:limit]

def get_bookmark_post_ids(user: User | AnonymousUser):
    if not user.is_authenticated:
        return set()
    return set(
        Bookmark.objects
        .select_related("post")
        .filter(user=user)
        .values_list("post_id", flat=True)
    )
