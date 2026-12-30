from dataclasses import dataclass
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

from curl_cffi import (
    requests,  # Using curl_cffi to avoid browser TLS signature issues (Behave like a real browser)
)

from .amazon import extract_amazon_product_info
from .json_ld import extract_product_info_from_html


@dataclass # Use dataclass for Article to simplify initialization and representation
class Article:
    name: str
    price: float
    currency: str
    url: str
    image_url: str | None = None
    description: str | None = None
    in_stock: bool | None = None


class ArticleFetchError(ValueError):
    """Raised when a product page cannot safely be fetched."""


class ArticleFetcher:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9",
        }

    def get_article_information_by_url(self, url: str) -> Article | None:
        html = self._fetch_html_from_url(url)
        # Extract product information from the HTML using JSON-ld schema parsing
        data = extract_product_info_from_html(html)

        if not data and self._is_amazon_url(url):
            # When no JSON-ld data is found and its a amazon url, use the specific amazon parser
            data = extract_amazon_product_info(html)

        if not data:
            print(f"Could not parse product information from {url}.")
            return None

        return Article(
            name=data["title"],
            price=float(data["price"]),
            currency=data["currency"],
            url=url,
            image_url=data.get("image_url"),
            description=data.get("description"),
            in_stock=data.get("in_stock"),
        )

    def _is_amazon_url(self, url: str) -> bool:
        """Return True when the URL belongs to an Amazon domain."""
        host = urlparse(url).hostname or ""
        return host == "amazon.com" or host.endswith(".amazon.com") or host == "amazon.de" or host.endswith(".amazon.de") or "amazon" in host

    def _fetch_html_from_url(self, url: str) -> str:
        current_url = url
        for _ in range(6):
            self._validate_public_url(current_url)
            try:
                response = requests.get(
                    current_url,
                    impersonate="chrome",
                    timeout=10,
                    allow_redirects=False,
                )
            except requests.exceptions.RequestException as error:
                raise ArticleFetchError("The product page could not be fetched.") from error

            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("Location")
                if not location:
                    raise ArticleFetchError("The product page returned an invalid redirect.")
                current_url = urljoin(current_url, location)
                continue
            if response.status_code != 200:
                raise ArticleFetchError(f"Failed to fetch page (status {response.status_code}).")
            return response.text
        raise ArticleFetchError("The product page redirected too many times.")

    @staticmethod
    def _validate_public_url(url: str) -> None:
        parsed = urlparse(url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ArticleFetchError("Enter a valid public HTTP or HTTPS product URL.")

        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as error:
            raise ArticleFetchError("Enter a valid public HTTP or HTTPS product URL.") from error

        hostname = parsed.hostname.rstrip(".").lower()
        if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
            raise ArticleFetchError("Product URLs must point to a public website.")

        try:
            addresses = {ipaddress.ip_address(hostname)}
        except ValueError:
            try:
                addresses = {
                    ipaddress.ip_address(result[4][0])
                    for result in socket.getaddrinfo(hostname, port)
                }
            except (OSError, ValueError) as error:
                raise ArticleFetchError("The product URL hostname could not be resolved.") from error

        if not addresses or any(not address.is_global for address in addresses):
            raise ArticleFetchError("Product URLs must point to a public website.")

# For testing, run it with: python -m article_fetching.main
if __name__ == "__main__":
    fetcher = ArticleFetcher()
    input_url = input("Enter the URL of the article: ")
    article = fetcher.get_article_information_by_url(input_url)
    print(article)
