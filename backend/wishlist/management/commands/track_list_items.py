import logging

from django.core.management.base import BaseCommand

from article_fetching.main import ArticleFetchError, ArticleFetcher

from wishlist.models import ListItem
from wishlist.tracking import update_item_snapshot

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Refresh product prices and availability for wanted list items."

    def handle(self, *args, **options):
        items = ListItem.objects.filter(status=ListItem.Status.WANTED).exclude(url="").select_related("list")
        for item in items.iterator():
            try:
                article = ArticleFetcher().get_article_information_by_url(item.url)
                if article is None:
                    logger.warning("Product data was not available for list item %s", item.uuid)
                    continue
                history = update_item_snapshot(item, article)
                if history:
                    self.stdout.write(f"Updated {item.title}")
            except ArticleFetchError:
                logger.exception("Could not refresh list item %s", item.uuid)
