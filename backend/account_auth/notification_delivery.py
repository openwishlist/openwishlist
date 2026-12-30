import json
import logging

from pywebpush import WebPushException, webpush

from .models import InstanceNotificationSettings, Notification, NotificationPreference

logger = logging.getLogger(__name__)


def send_notification_push(notification_id):
    notification = Notification.objects.select_related("user").get(pk=notification_id)
    preference = NotificationPreference.objects.filter(user=notification.user).first()
    if not preference or not preference.push_enabled:
        return

    settings = InstanceNotificationSettings.get_solo()
    if not settings.vapid_private_key or not settings.vapid_subject:
        return

    data = json.dumps({
        "title": notification.title,
        "body": notification.message,
        "url": notification.link or "/app",
    })
    for subscription in notification.user.push_subscriptions.all():
        try:
            webpush(
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {
                        "p256dh": subscription.p256dh,
                        "auth": subscription.auth,
                    },
                },
                data=data,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims={"sub": settings.vapid_subject},
                ttl=60,
                timeout=5,
            )
        except WebPushException as error:
            response = getattr(error, "response", None)
            if response is not None and response.status_code in {404, 410}:
                subscription.delete()
            else:
                logger.warning(
                    "Web Push delivery failed for user %s: %s",
                    notification.user_id,
                    error,
                )
