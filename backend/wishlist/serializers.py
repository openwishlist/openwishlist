from rest_framework import serializers

from account_auth.models import InstanceNotificationSettings
from account_auth.notification_types import NOTIFICATION_EVENT_LABELS

from .models import List, ListItem, ListItemHistory, ListWebhook


class ListItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListItem
        fields = (
            "uuid", "title", "url", "description", "notes", "image_url", "price", "currency",
            "in_stock", "priority", "status", "created_at", "updated_at",
        )
        read_only_fields = ("uuid", "created_at", "updated_at")
        extra_kwargs = {"title": {"required": False}}


class ListItemHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ListItemHistory
        fields = ("price", "currency", "in_stock", "recorded_at")
        read_only_fields = fields


class ListSerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(source="items.count", read_only=True)

    class Meta:
        model = List
        fields = ("uuid", "name", "description", "item_count", "created_at", "updated_at")
        read_only_fields = ("uuid", "item_count", "created_at", "updated_at")


class ListWebhookSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListWebhook
        fields = ("uuid", "url", "events", "enabled", "created_at")
        read_only_fields = ("uuid", "created_at")

    def validate_events(self, events):
        settings_row = InstanceNotificationSettings.get_solo()
        if (
            not isinstance(events, list)
            or not all(isinstance(event, str) for event in events)
            or len(events) != len(set(events))
            or not set(events).issubset(settings_row.enabled_sources)
            or not set(events).issubset(NOTIFICATION_EVENT_LABELS)
        ):
            raise serializers.ValidationError("Choose only event sources enabled for this instance.")
        return events
