NOTIFICATION_EVENT_LABELS = {
    "price_changes": "Price changes",
    "availability_changes": "Availability changes",
    "item_added": "Items added",
    "item_edited": "Items edited",
    "item_removed": "Items removed",
    "list_edited": "Lists edited",
}


def default_notification_events():
    return list(NOTIFICATION_EVENT_LABELS)
