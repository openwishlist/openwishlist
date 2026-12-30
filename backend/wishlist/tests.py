from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from account_auth.models import CustomUser, Notification
from article_fetching.main import Article, ArticleFetchError, ArticleFetcher
from web_search.main import WebSearch

from .models import List, ListItem, ListItemHistory, ListMembership
from .tracking import update_item_snapshot


class ProductApiTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="shopper",
            name="Shopper",
            password="StrongPassword!123",
        )
        self.user_list = List.objects.create(name="Gift ideas")
        ListMembership.objects.create(
            list=self.user_list,
            user=self.user,
            role=ListMembership.Role.OWNER,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @patch("wishlist.views.ArticleFetcher.get_article_information_by_url")
    def test_adding_a_product_by_url_fetches_and_saves_product_details(self, fetch_article):
        fetch_article.return_value = Article(
            name="Wireless headphones",
            price=79.99,
            currency="USD",
            url="https://shop.example/headphones",
            image_url="https://shop.example/headphones.jpg",
            description="Noise cancelling over-ear headphones.",
            in_stock=True,
        )

        response = self.client.post(
            f"/api/lists/{self.user_list.uuid}/items/",
            {"url": "https://shop.example/headphones"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["title"], "Wireless headphones")
        self.assertEqual(response.data["price"], "79.99")
        self.assertEqual(response.data["currency"], "USD")
        self.assertIs(response.data["in_stock"], True)
        self.assertEqual(response.data["description"], "Noise cancelling over-ear headphones.")
        self.assertEqual(ListItemHistory.objects.count(), 1)

        detail_response = self.client.get(
            f"/api/lists/{self.user_list.uuid}/items/{response.data['uuid']}/"
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data["description"], "Noise cancelling over-ear headphones.")

    @patch("wishlist.views.WebSearch.fetch_product_informations_from_search_results")
    @patch("wishlist.views.WebSearch.search_products")
    def test_search_returns_parsed_product_data(self, search_products, fetch_products):
        search_products.return_value = [{"url": "https://shop.example/headphones"}]
        fetch_products.return_value = [{
            "name": "Wireless headphones",
            "price": 79.99,
            "currency": "USD",
            "url": "https://shop.example/headphones",
            "image_url": None,
            "description": None,
            "in_stock": True,
        }]

        response = self.client.post(
            "/api/products/search/",
            {"query": "wireless headphones"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["products"][0]["name"], "Wireless headphones")
        search_products.assert_called_once_with("buy wireless headphones")

    def test_invalid_product_fetch_is_reported_without_creating_item(self):
        with patch(
            "wishlist.views.ArticleFetcher.get_article_information_by_url",
            side_effect=ArticleFetchError("Product URLs must point to a public website."),
        ):
            response = self.client.post(
                f"/api/lists/{self.user_list.uuid}/items/",
                {"url": "http://127.0.0.1/product"},
                format="json",
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ListItem.objects.count(), 0)


class ProductTrackingTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="tracker",
            name="Tracker",
            password="StrongPassword!123",
        )
        self.user_list = List.objects.create(name="Tracked products")
        ListMembership.objects.create(
            list=self.user_list,
            user=self.user,
            role=ListMembership.Role.OWNER,
        )
        self.item = ListItem.objects.create(
            list=self.user_list,
            title="Headphones",
            url="https://shop.example/headphones",
            price=Decimal("79.99"),
            currency="USD",
            in_stock=True,
        )

    def test_price_or_availability_change_records_history_and_notifies_list_members(self):
        article = Article(
            name="Headphones",
            price=69.99,
            currency="USD",
            url=self.item.url,
            in_stock=False,
        )

        history = update_item_snapshot(self.item, article)

        self.assertIsNotNone(history)
        self.assertEqual(ListItemHistory.objects.count(), 1)
        self.assertEqual(self.item.price, Decimal("69.99"))
        self.assertIs(self.item.in_stock, False)
        notification = Notification.objects.get(user=self.user, kind="product_change")
        self.assertIn("Price changed", notification.message)
        self.assertIn("Availability changed", notification.message)

        self.assertIsNone(update_item_snapshot(self.item, article))
        self.assertEqual(ListItemHistory.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), 1)


class ProductUrlValidationTests(TestCase):
    def test_rejects_loopback_product_urls(self):
        with self.assertRaises(ArticleFetchError):
            ArticleFetcher._validate_public_url("http://127.0.0.1/product")


class SearXNGTlsTests(TestCase):
    @patch.dict("os.environ", {"SEARXNG_INSTANCE_URL": "https://searxng.example"})
    @patch("web_search.main.requests.get")
    def test_search_does_not_verify_searxng_tls_certificates(self, get):
        response = Mock()
        response.json.return_value = {"results": []}
        get.return_value = response

        self.assertEqual(WebSearch().search_products("buy tablet"), [])

        get.assert_called_once_with(
            "https://searxng.example/search",
            params={"q": "buy tablet", "format": "json"},
            timeout=15,
            verify=False,
        )
