import uuid
from datetime import date, datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from account_auth.models import InstanceNotificationSettings, NotificationPreference
from account_auth.services import create_notification

from .webhook_delivery import deliver_list_webhook


def json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def dispatch_list_event(
    user_list,
    *,
    event,
    title,
    message="",
    link="",
    metadata=None,
    source_key="",
):
    settings_row = InstanceNotificationSettings.get_solo()
    if event not in settings_row.enabled_sources:
        return

    safe_metadata = json_safe(metadata or {})
    payload = {
        "event": event,
        "list_uuid": str(user_list.uuid),
        "occurred_at": timezone.now().isoformat(),
        "data": safe_metadata,
    }
    if not source_key:
        source_key = f"list-event:{uuid.uuid4()}"

    for membership in user_list.memberships.select_related("user"):
        preference, _ = NotificationPreference.objects.get_or_create(user=membership.user)
        if event not in preference.enabled_sources:
            continue
        create_notification(
            membership.user,
            kind=event,
            title=title,
            message=message,
            link=link,
            metadata={"list_uuid": str(user_list.uuid), **safe_metadata},
            source_key=source_key,
        )

    webhooks = [
        webhook
        for webhook in user_list.webhooks.filter(enabled=True)
        if event in webhook.events
    ]
    if webhooks:
        def deliver_webhooks():
            for webhook in webhooks:
                deliver_list_webhook(webhook, payload)

        transaction.on_commit(deliver_webhooks)
