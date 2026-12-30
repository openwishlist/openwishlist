import os
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from dotenv import load_dotenv

from article_fetching.main import ArticleFetchError, ArticleFetcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env") # Load env variables from .env file in the project root

logger = logging.getLogger(__name__)

class WebSearch:

    def search_products(self, query: str, limit: int = 15) -> list[dict[str, str]]:
        searxng_instance_url = os.environ.get("SEARXNG_INSTANCE_URL", "").strip()
        if not searxng_instance_url:
            raise ValueError(
                "Please set SEARXNG_INSTANCE_URL in the environment or in the "
                "project's .env file."
            )

        response = requests.get(
            f"{searxng_instance_url.rstrip('/')}/search",
            params={"q": query, "format": "json"},
            timeout=15,
            verify=False,
        )
        response.raise_for_status()

        results = response.json().get("results", [])
        return [
            {
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "content": result.get("content", ""),
                "engine": ", ".join(result.get("engines", [])),
            }
            for result in results[:limit]
        ]


    def generate_search_query(self, product_name: str) -> str:
        """Add buying intent so search engines prefer stores and product pages."""
        lower_name = product_name.lower()
        if any(word in lower_name for word in ("kaufen", "buy", "shop", "price", "preis")): # Check if any of the words is in lower_name
            return product_name

        return f'buy {product_name}' # Additionally add "buy" to the search query to improve the search results

    def fetch_product_informations_from_search_results(self, search_results: list[dict[str, str]]) -> list[dict[str, str]]:
        """Return parsed article data together with the source URL for each result."""

        def _fetch_product_information(result: dict[str, str]) -> dict[str, str] | None:
            try:
                product_info = ArticleFetcher().get_article_information_by_url(result["url"])
                if not product_info:
                    return None
                return {
                    "name": product_info.name,
                    "price": product_info.price,
                    "currency": product_info.currency,
                    "url": product_info.url,
                    "image_url": product_info.image_url,
                    "description": product_info.description,
                    "in_stock": product_info.in_stock,
                }
            except ArticleFetchError as error:
                logger.warning("Could not fetch SearXNG product result %s: %s", result.get("url", ""), error)
                return None
            except requests.exceptions.RequestException as error:
                logger.warning("Could not fetch SearXNG search result %s: %s", result.get("url", ""), error)
                return None

        with ThreadPoolExecutor() as executor:
            # Fecth article information parallel -> thread executor automatically manages different threads and runs _fetch_product_information for each result
            product_informations = executor.map(_fetch_product_information, search_results)
            return [info for info in product_informations if info]

# For testing, run it with: python -m web_search.main (to avoid relative module import issues)
if __name__ == "__main__":
    search_query = input("Search for a product: ").strip()
    if not search_query:
        raise SystemExit("Please enter a product search query.")

    search_engine = WebSearch()

    search_query = search_engine.generate_search_query(search_query)
    print(f"Searching SearXNG for '{search_query}'...", flush=True)
    try:
        results = search_engine.search_products(search_query)
    except requests.RequestException as error:
        raise SystemExit(f"SearXNG search failed: {error}") from error

    if not results:
        print("SearXNG returned no results. Try a different product name.")

    for index, result in enumerate(results, start=1):
        print(f"{index}. {result['title']}")
        print(f"   {result['url']}")
        if result["content"]:
            print(f"   {result['content']}")

    # for testing
    search_engine.fetch_product_informations_from_search_results(results)
