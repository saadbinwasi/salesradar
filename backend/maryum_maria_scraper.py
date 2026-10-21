
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
BASE_URL = "https://maryumnmaria.com"
COLLECTION_URL = f"{BASE_URL}/collections/new-arrivals"
OUTPUT_FILE = BASE_DIR / "maryum_maria_products.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    )
}

TIMEOUT = 30
PAGE_SIZE = 250


def _maryum_sizes(product):
    """Size boxes from the raw feed item (None when it has no Size option)."""
    try:
        from shopify_scraper import build_sizes
        return build_sizes(product)
    except Exception as error:  # sizes are optional; never break the scrape
        print(f"  sizes skip: {error}", flush=True)
        return None


def scrape_products():
    session = requests.Session()
    session.headers.update(HEADERS)

    collected = []
    seen_ids = set()
    page = 1

    while True:
        response = session.get(
            f"{COLLECTION_URL}/products.json",
            params={"limit": PAGE_SIZE, "page": page},
            timeout=TIMEOUT,
        )
        response.raise_for_status()

        data = response.json()
        products = data.get("products", [])

        if not products:
            break

        for product in products:
            product_id = product.get("id")

            if product_id in seen_ids:
                continue

            seen_ids.add(product_id)
            discounted_variants = []

            for variant in product.get("variants", []):
                price = variant.get("price")
                original_price = variant.get("compare_at_price")

                if not variant.get("available"):
                    continue

                if price in (None, "") or original_price in (None, ""):
                    continue

                try:
                    price = float(price)
                    original_price = float(original_price)
                except (TypeError, ValueError):
                    continue

                if price <= 0 or original_price <= price:
                    continue

                discount = round(
                    (original_price - price) / original_price * 100,
                    2,
                )

                discounted_variants.append({
                    "price": price,
                    "original_price": original_price,
                    "discount_percentage": discount,
                    "variant_id": variant.get("id"),
                    "selected_variant": (
                        variant.get("public_title")
                        or variant.get("title")
                        or "Default"
                    ),
                })

            if not discounted_variants:
                continue

            cheapest = min(
                discounted_variants,
                key=lambda variant: variant["price"],
            )

            handle = product.get("handle", "")
            product_url = (
                f"{BASE_URL}/products/{handle}" if handle else COLLECTION_URL
            )

            images = product.get("images", [])
            image_url = images[0].get("src") if images else None

            collected.append({
                "brand": "Maryum & Maria",
                "title": product.get("title", "Untitled"),
                "category": product.get("product_type") or "Clothing",
                "product_type": product.get("product_type") or "",
                "gender": "Women",
                "product_url": product_url,
                "image_url": image_url,
                "currency": "PKR",
                "price": cheapest["price"],
                "original_price": cheapest["original_price"],
                "discount_percentage": cheapest["discount_percentage"],
                "available_discounted_variants": len(discounted_variants),
                "selected_variant": cheapest["selected_variant"],
                "sizes": _maryum_sizes(product),
                "last_checked": datetime.now(timezone.utc).isoformat(),
            })

        print(
            f"Page {page}: {len(products)} collection products; "
            f"{len(collected)} discounted products found so far"
        )

        if len(products) < PAGE_SIZE:
            break

        page += 1
        time.sleep(1)

    if not collected:
        raise RuntimeError(
            "No discounted products found. Existing JSON was not changed."
        )

    temp_file = OUTPUT_FILE.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(collected, file, ensure_ascii=False, indent=2)

    temp_file.replace(OUTPUT_FILE)

    print(f"\nSaved {len(collected)} discounted products.")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    scrape_products()
