from decimal import Decimal

from django.db import transaction

from .models import ListItem, ListItemHistory
from .notification_dispatch import dispatch_list_event


def update_item_snapshot(item: ListItem, article) -> ListItemHistory | None:
    new_price = Decimal(str(article.price)).quantize(Decimal("0.01"))
    new_currency = article.currency[:3].upper()
    new_in_stock = item.in_stock if article.in_stock is None else article.in_stock
    price_changed = item.price != new_price or item.currency != new_currency
    availability_changed = item.in_stock != new_in_stock
    if not price_changed and not availability_changed:
        return None

    with transaction.atomic():
        old_price = item.price
        old_currency = item.currency
        old_in_stock = item.in_stock
        item.price = new_price
        item.currency = new_currency
        item.in_stock = new_in_stock
        item.save(update_fields=("price", "currency", "in_stock", "updated_at"))
        history = ListItemHistory.objects.create(
            item=item,
            price=new_price,
            currency=new_currency,
            in_stock=new_in_stock,
        )

        if price_changed:
            dispatch_list_event(
                item.list,
                event="price_changes",
                title=f"Price changed: {item.title}",
                message=f"Price changed from {old_price} {old_currency} to {new_price} {new_currency}.",
                link=f"/app/lists/{item.list.uuid}/items/{item.uuid}",
                metadata={
                    "item_uuid": str(item.uuid),
                    "title": item.title,
                    "old_price": str(old_price) if old_price is not None else None,
                    "old_currency": old_currency,
                    "price": str(new_price),
                    "currency": new_currency,
                },
                source_key=f"price-change:{history.pk}",
            )
        if availability_changed:
            availability = "in stock" if new_in_stock else "out of stock"
            previous = "unknown" if old_in_stock is None else "in stock" if old_in_stock else "out of stock"
            dispatch_list_event(
                item.list,
                event="availability_changes",
                title=f"Availability changed: {item.title}",
                message=f"Availability changed from {previous} to {availability}.",
                link=f"/app/lists/{item.list.uuid}/items/{item.uuid}",
                metadata={
                    "item_uuid": str(item.uuid),
                    "title": item.title,
                    "previous": old_in_stock,
                    "price": str(new_price),
                    "currency": new_currency,
                    "in_stock": new_in_stock,
                },
                source_key=f"availability-change:{history.pk}",
            )
    return history
