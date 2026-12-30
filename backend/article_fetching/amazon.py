from bs4 import BeautifulSoup


def extract_amazon_product_info(html: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")

    def get_text(selector: str) -> str | None:
        element = soup.select_one(selector)
        if element:
            return element.get_text(" ", strip=True)
        return None

    def get_attr(selector: str, attr: str = "value") -> str | None:
        # Get values from html attributes (value attribute for example <input value="..."> )
        element = soup.select_one(selector)
        if element:
            return element.get(attr)
        return None

    title = get_text("#productTitle")

    raw_price = (
        get_attr('input[name$="[customerVisiblePrice][amount]"]')
        or get_attr("[data-csa-c-price-to-pay]", "data-csa-c-price-to-pay") # HTML selectors like [] for attributes or # for ids -> Pass the HTML element selector + the attribute name to get_attr()
        or get_text("#priceblock_ourprice, #priceblock_dealprice, .priceToPay") # Different selectors for fallbacks
    )

    raw_currency = get_attr('input[name*="currencyCode"]')
    if not raw_currency:
        raw_currency = get_attr("[data-a-currency-code]", "data-a-currency-code")

    price = _parse_price(raw_price)
    currency = _parse_currency(raw_currency)

    if not title or price is None or not currency:
        return None

    return {
        "title": title,
        "price": price,
        "currency": currency,
        "image_url": get_attr("#landingImage", "data-old-hires") or get_attr("#landingImage", "src"),
        "description": get_text("#productDescription"),
    }


def _parse_price(raw_price: str | None) -> float | None:
    if not raw_price:
        return None

    try:
        return float(raw_price.replace(",", "").strip())
    except (AttributeError, ValueError):
        return None


def _parse_currency(raw_currency: str | None) -> str | None:
    if not raw_currency:
        return None
    return raw_currency.strip().upper()  # Convert to uppercase and remove whitespace
