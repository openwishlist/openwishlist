from rest_framework import serializers

from .models import List, ListItem, ListItemHistory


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
