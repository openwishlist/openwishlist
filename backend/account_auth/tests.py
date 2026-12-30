import base64

from django.test import TestCase
from py_vapid import Vapid
from rest_framework.test import APIClient

from .models import CustomUser, InstanceNotificationSettings, PushSubscription


class NotificationSettingsApiTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="notification-user",
            name="Notification User",
            password="StrongPassword!123",
        )
        self.admin = CustomUser.objects.create_superuser(
            username="notification-admin",
            name="Notification Admin",
            password="StrongPassword!123",
        )
        self.client = APIClient()

    def test_user_can_only_select_instance_enabled_notification_sources(self):
        settings_row = InstanceNotificationSettings.get_solo()
        settings_row.enabled_sources = ["price_changes"]
        settings_row.save(update_fields=("enabled_sources",))
        self.client.force_authenticate(self.user)

        rejected = self.client.patch(
            "/api/notifications/preferences/",
            {"enabled_sources": ["item_added"]},
            format="json",
        )
        accepted = self.client.patch(
            "/api/notifications/preferences/",
            {"enabled_sources": ["price_changes"]},
            format="json",
        )

        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.data["enabled_sources"], ["price_changes"])

    def test_admin_can_generate_vapid_keys_usable_by_pywebpush(self):
        self.client.force_authenticate(self.admin)

        response = self.client.post("/api/notifications/admin-settings/vapid/")

        self.assertEqual(response.status_code, 200)
        settings_row = InstanceNotificationSettings.get_solo()
        self.assertTrue(settings_row.vapid_public_key)
        self.assertTrue(settings_row.vapid_private_key)
        self.assertIsNotNone(Vapid.from_string(settings_row.vapid_private_key).private_key)

    def test_push_subscriptions_are_owned_by_the_authenticated_user(self):
        self.client.force_authenticate(self.user)
        payload = {
            "endpoint": "https://8.8.8.8/push/example",
            "p256dh": base64.urlsafe_b64encode(b"\x04" + b"x" * 64).decode().rstrip("="),
            "auth": base64.urlsafe_b64encode(b"x" * 16).decode().rstrip("="),
        }

        created = self.client.post("/api/notifications/push-subscriptions/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(PushSubscription.objects.get().user, self.user)

        self.client.force_authenticate(self.admin)
        rejected = self.client.post("/api/notifications/push-subscriptions/", payload, format="json")

        self.assertEqual(rejected.status_code, 403)

    def test_private_push_endpoints_are_rejected(self):
        self.client.force_authenticate(self.user)

        response = self.client.post(
            "/api/notifications/push-subscriptions/",
            {
                "endpoint": "https://127.0.0.1/push",
                "p256dh": base64.urlsafe_b64encode(b"\x04" + b"x" * 64).decode().rstrip("="),
                "auth": base64.urlsafe_b64encode(b"x" * 16).decode().rstrip("="),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)