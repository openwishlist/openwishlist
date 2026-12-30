from decimal import Decimal

from django.db import transaction

from account_auth.services import create_notification

from .models import ListItem, ListItemHistory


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

        changes = []
        if price_changed:
            changes.append(
                f"Price changed from {old_price} {old_currency} to {new_price} {new_currency}."
            )
        if availability_changed:
            availability = "in stock" if new_in_stock else "out of stock"
            previous = "unknown" if old_in_stock is None else "in stock" if old_in_stock else "out of stock"
            changes.append(f"Availability changed from {previous} to {availability}.")
        for membership in item.list.memberships.select_related("user"):
            create_notification(
                membership.user,
                kind="product_change",
                title=f"Product update: {item.title}",
                message=" ".join(changes),
                link="/app/lists",
                metadata={
                    "item_uuid": str(item.uuid),
                    "list_uuid": str(item.list.uuid),
                    "price": str(new_price),
                    "currency": new_currency,
                    "in_stock": new_in_stock,
                },
                source_key=f"product-change:{history.pk}",
            )
    return history
