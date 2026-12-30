from django.db import transaction

from wishlist.models import List, ListMembership

from .models import Notification
from .notification_delivery import send_notification_push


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
        notification, created = Notification.objects.update_or_create(
            user=user,
            source_key=source_key,
            defaults=defaults,
        )
    else:
        notification = Notification.objects.create(user=user, source_key="", **defaults)
        created = True
    if created:
        transaction.on_commit(lambda: send_notification_push(notification.pk))
    return notification
