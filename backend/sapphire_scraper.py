
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from sapphire_sizes import attach_stock, drop_unavailable  # noqa: E402


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "sapphire_products.json"

SALE_URL = "https://pk.sapphireonline.pk/collections/sale"
BASE_URL = "https://pk.sapphireonline.pk"


def get_price(element):
    """Extract price from a product card element."""

    if not element:
        return None

    value = element.get("content")

    if value:
        try:
            return float(value.replace(",", ""))
        except (ValueError, AttributeError):
            pass

    match = re.search(
        r"[\d,]+(?:\.\d+)?",
        element.get_text(" ", strip=True),
    )

    if match:
        return float(match.group().replace(",", ""))

    return None


def get_gender(title, product_type, product_url):
    """
    Classify Sapphire products.

    Explicit men's indicators are checked first.
    Otherwise, the product is classified as Women,
    rather than incorrectly defaulting to Unisex.
    """

    text = f"{title} {product_type} {product_url}".lower()

    men_patterns = [
        r"\bmen\b",
        r"\bmens\b",
        r"\bmen's\b",
        r"\bman\b",
        r"\bmans\b",
        r"\bman's\b",
        r"\bgents\b",
        r"\bmale\b",
    ]

    for pattern in men_patterns:
        if re.search(pattern, text):
            return "Men"

    return "Women"


def get_image_url(card):
    """Get the product image URL."""

    image = card.select_one("img.plp-tile-image")

    if not image:
        image = card.select_one("img")

    if not image:
        return ""

    image_url = (
        image.get("data-src")
        or image.get("data-lazy-src")
        or image.get("src")
        or ""
    )

    if image_url.startswith("data:"):
        image_url = (
            image.get("data-src")
            or image.get("data-lazy-src")
            or ""
        )

    if not image_url:
        return ""

    return urljoin(BASE_URL, image_url)


def scrape_sapphire():
    """Scrape discounted products from Sapphire's sale collection."""

    session = requests.Session()

    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    })

    print("Opening Sapphire sale collection...")

    response = session.get(SALE_URL, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    cards = []
    seen_card_urls = set()
    seen_page_urls = {response.url}

    page_count = 0
    max_pages = 200
    pagination_finished = False

    while page_count < max_pages:
        page_count += 1
        page_cards = soup.select(".product-tile")

        print(f"Page {page_count}: {len(page_cards)} products returned")

        if not page_cards:
            if page_count == 1:
                raise RuntimeError(
                    "First page returned no products. Existing JSON unchanged."
                )

            print("No products returned; stopping.")
            pagination_finished = True
            break

        new_cards = 0

        for card in page_cards:
            link = card.select_one(
                ".pdp-link a[href*='/products/']"
            )

            if not link:
                link = card.select_one("a[href*='/products/']")

            if not link:
                continue

            product_url = urljoin(BASE_URL, link.get("href", ""))

            if product_url in seen_card_urls:
                continue

            seen_card_urls.add(product_url)
            cards.append(card)
            new_cards += 1

        print(f"New unique products: {new_cards}")

        if new_cards == 0:
            print("No new unique products; stopping.")
            pagination_finished = True
            break

        button = soup.select_one("button.more[data-url]")

        if not button:
            print("More Results button not found; scraping finished.")
            pagination_finished = True
            break

        next_url = urljoin(BASE_URL, button.get("data-url", "").strip())

        if not next_url or next_url in seen_page_urls:
            print("Next URL missing or repeated; stopping safely.")
            pagination_finished = True
            break

        seen_page_urls.add(next_url)

        time.sleep(1)

        response = session.get(next_url, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

    if not pagination_finished:
        print(
            f"Safety limit reached ({max_pages} pages). "
            "Continuing with collected products; results may be partial."
        )

    print(f"Total unique product cards found: {len(cards)}")

    if not cards:
        raise RuntimeError(
            "No valid product cards were collected. "
            "Existing JSON file was not changed."
        )

    products = []
    seen_urls = set()

    print(f"Total unique product cards found: {len(cards)}")

    for card in cards:
        title_link = card.select_one(
            ".pdp-link a[href*='/products/']"
        )

        # Fallback: locate a product link inside the card.
        if not title_link:
            title_link = card.select_one("a[href*='/products/']")

        if not title_link:
            continue

        title = title_link.get_text(" ", strip=True)

        product_url = urljoin(
            BASE_URL,
            title_link.get("href", ""),
        )

        if not title or "/products/" not in product_url:
            continue

        if product_url in seen_urls:
            continue

        seen_urls.add(product_url)

        original_element = card.select_one(
            ".strike-through .value.cc-price"
        )

        sale_element = card.select_one(
            ".sales .value.cc-price"
        )

        # Fallback price selectors.
        if not original_element:
            original_element = card.select_one(
                ".strike-through .value, "
                ".price .old-price"
            )

        if not sale_element:
            sale_element = card.select_one(
                ".sales .value, "
                ".price .sales, "
                ".sales .price"
            )

        original_price = get_price(original_element)
        sale_price = get_price(sale_element)

        # Save only products with a genuine discount.
        if (
            original_price is None
            or sale_price is None
            or original_price <= sale_price
            or sale_price <= 0
        ):
            continue

        image_url = get_image_url(card)

        subtitle_element = card.select_one(".subtitle")

        product_type = (
            subtitle_element.get_text(" ", strip=True)
            if subtitle_element
            else "Clothing"
        )

        # Fixed gender classification.
        gender = get_gender(
            title,
            product_type,
            product_url,
        )

        discount = round(
            ((original_price - sale_price) / original_price) * 100,
            2,
        )

        product_id = (
            product_url.rstrip("/")
            .split("/")[-1]
            .replace(".html", "")
        )

        products.append({
            "id": product_id,
            "brand": "Sapphire",
            "title": title,
            "product_type": product_type,
            "category": product_type,
            "gender": gender,
            "product_url": product_url,
            "image_url": image_url,
            "currency": "PKR",
            "price": sale_price,
            "original_price": original_price,
            "discount_percentage": discount,
            "last_checked": datetime.now(
                timezone.utc
            ).isoformat(),
        })

    # Sizes and stock live only on product pages: every page is checked once.
    size_stats = attach_stock(products, session)
    print(f"Stock check: {size_stats}")
    products, dropped = drop_unavailable(products)
    print(f"Dropped (sold out or unverified): {dropped}; kept in stock: {len(products)}")
    for product in products:
        product.pop("in_stock", None)
    if not products:
        raise RuntimeError("No in-stock products confirmed. Existing JSON file was not changed.")

    data = {
        "brand": "Sapphire",
        "stock_verified": True,
        "collection_url": SALE_URL,
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "products_inspected": len(cards),
        "products_saved": len(products),
        "products": products,
    }

    OUTPUT_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nScraping complete!")
    print(f"Products inspected: {len(cards)}")
    print(f"Discounted products saved: {len(products)}")
    print(f"Output file: {OUTPUT_FILE}")

    print("\nGender breakdown:")

    gender_counts = {}

    for product in products:
        gender = product["gender"]
        gender_counts[gender] = gender_counts.get(gender, 0) + 1

    for gender, count in sorted(gender_counts.items()):
        print(f"{gender}: {count}")

    print("\nFirst 10 products:")

    for product in products[:10]:
        print(
            f"- {product['title']} | "
            f"{product['gender']} | "
            f"Rs {product['price']:,.0f} | "
            f"{product['discount_percentage']}% off"
        )


if __name__ == "__main__":
    try:
        scrape_sapphire()
    except requests.RequestException as error:
        print(f"Network error while scraping Sapphire: {error}")
    except Exception as error:
        print(f"Scraper failed: {error}")
        raise
