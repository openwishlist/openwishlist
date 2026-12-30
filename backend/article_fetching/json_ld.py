import json
import re


def extract_product_info_from_html(html: str) -> dict | None:
    """Extract the first valid product from JSON-LD script elements."""
    pattern = r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>'
    matches = re.findall(pattern, html, flags=re.DOTALL | re.IGNORECASE)

    for match in matches:
        try:
            schema = json.loads(match)
        except json.JSONDecodeError:
            continue

        for product in _find_products(schema):
            product_info = _get_product_info(product)
            if product_info:
                # Just use the first valid found product, this could be improved later (manual selection option)
                return product_info

    return None


def _find_products(schema) -> list[dict]:
    """Find Product objects in common JSON-LD schemas."""
    # If the schema is a list, go through each item and collect products
    if isinstance(schema, list):
        products = []
        for item in schema:
            found_products = _find_products(item)  # Recursively search for products in each item
            products += found_products
        return products

    if not isinstance(schema, dict):
        return []

    products = []
    schema_type = schema.get("@type", [])
    if isinstance(schema_type, str):
        schema_type = [schema_type]

    # ProductGroup is used by some product pages
    if "Product" in schema_type or "ProductGroup" in schema_type:
        products.append(schema)

    # Go through schema objects (including BuyAction.object and @graph).
    for key, value in schema.items():
        if key.startswith("@") and key != "@graph":
            continue # Skip metadata keys except @graph
        if isinstance(value, (dict, list)):  # check if value is a dict or list
            products += _find_products(value)

    return products


def _get_product_info(product: dict) -> dict | None:
    """Convert a JSON-LD Product into the fields used by Article."""
    offers = product.get("offers", {}) # Price etc is usually in a offer dict inside the product
    if isinstance(offers, list): # Handle cases where there are multiple offers
        offer = offers[0] if offers else {}
        # Prefer an in-stock offer when a page lists several sellers.
        # Future improvement idea: User selection which offer to use
        for item in offers:
            if isinstance(item, dict) and _get_in_stock(item.get("availability")) is True:
                offer = item
                break
    else:
        offer = offers

    if not isinstance(offer, dict):
        offer = {} # Offer has to be a dict

    title = product.get("name")
    price = offer.get("price") or offer.get("lowPrice")
    currency = offer.get("priceCurrency")
    availability = offer.get("availability")

    if price is None: # Fallback for price and currency - Some pages put it under priceSpecification
        specification = offer.get("priceSpecification", [{}])[0]
        price = specification.get("price")
        currency = currency or specification.get("priceCurrency")

    if not title or price is None or not currency:
        return None

    image = product.get("image")
    if isinstance(image, list):
        image = image[0] if image else None
    if isinstance(image, dict):
        image = image.get("url") or image.get("contentUrl")

    return {
        "title": title,
        "price": price,
        "currency": currency,
        "image_url": image,
        "description": product.get("description"),
        "in_stock": _get_in_stock(availability),
    }


def _get_in_stock(availability: str | None) -> bool | None:
    if not isinstance(availability, str):
        return None
    if availability.rstrip("/").endswith("InStock"): # availability values are often URLs like https://schema.org/InStock => so it checks the end of the string
        return True
    if availability.rstrip("/").endswith(("OutOfStock", "SoldOut")):
        return False
    return None
