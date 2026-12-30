from wishlist.models import List, ListMembership

from .models import Notification


def create_user_list(user):
    user_list = List.objects.create(name=f"{user.username}'s List")
    ListMembership.objects.create(
        list=user_list,
        user=user,
        role=ListMembership.Role.OWNER,
    )
    return user_list


def create_notification(user, *, kind, title, message="", link="", metadata=None, source_key=""):
    """Create a user notification, optionally idempotently by source key."""
    defaults = {
        "kind": kind,
        "title": title,
        "message": message,
        "link": link,
        "metadata": metadata or {},
    }
    if source_key:
        notification, _ = Notification.objects.update_or_create(
            user=user,
            source_key=source_key,
            defaults=defaults,
        )
        return notification
    return Notification.objects.create(user=user, source_key="", **defaults)
