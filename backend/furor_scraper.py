
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests


# ==========================================
# CONFIGURATION
# ==========================================

BASE_URL = "https://furorjeans.com"
COLLECTION_URL = f"{BASE_URL}/collections/sale/products.json"

OUTPUT_FILE = Path(__file__).resolve().parent / "furor_products.json"

MAX_PRODUCTS = 500
PRODUCTS_PER_PAGE = 250
REQUEST_DELAY = 1
REQUEST_TIMEOUT = 30

session = requests.Session()
session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
})


# ==========================================
# HELPERS
# ==========================================

def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def money_to_number(value):
    """Convert a normal Shopify price to a numeric PKR amount."""
    if value is None or value == "":
        return None

    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def get_category(title, product_type=""):
    """Map Furor clothing products to SaleRadar categories."""
    text = f"{title} {product_type}".casefold()

    # Exclude accessories and footwear.
    excluded = (
        "shoe", "sneaker", "slide", "sandal", "slipper",
        "sock", "belt", "wallet", "bag", "cap", "hat",
        "watch", "sunglass", "perfume", "bracelet",
        "necklace", "underwear", "boxer",
    )

    if any(word in text for word in excluded):
        return None

    if any(word in text for word in ("jean", "denim pant")):
        return "Jeans"

    if any(word in text for word in ("short", "shorts")):
        return "Shorts"

    if any(word in text for word in (
        "trouser", "pants", "jogger", "cargo pant"
    )):
        return "Trousers"

    if any(word in text for word in (
        "hoodie", "sweatshirt"
    )):
        return "Hoodies"

    if any(word in text for word in (
        "jacket", "coat", "puffer"
    )):
        return "Jackets"

    if any(word in text for word in (
        "sweater", "knitwear"
    )):
        return "Sweaters"

    if any(word in text for word in (
        "t-shirt", "t shirt", "tee"
    )):
        return "T-Shirts"

    if any(word in text for word in (
        "shirt", "polo", "co-ord", "coord"
    )):
        return "Shirts"

    # Some Shopify products have incomplete product_type values.
    return None



def get_gender(title, product_type=""):
    text = f"{title or ''} {product_type or ''}".casefold()

    # 1. Women's products
    if any(word in text for word in ("women", "woman", "ladies")):
        return "Women"

    # 2. Kids' products
    if any(word in text for word in ("kids", "kid's", "boys", "girls")):
        return "Kids"

    # 3. Unisex products
    if "unisex" in text:
        return "Unisex"

    # 4. Men's products
    if any(word in text for word in ("men", "mens", "men's")):
        return "Men"

    # 5. Gender could not be identified
    return "Unknown"



def get_image_url(product):
    images = product.get("images") or []

    if images:
        first_image = images[0]

        if isinstance(first_image, dict):
            return first_image.get("src") or first_image.get("url")

        if isinstance(first_image, str):
            return first_image

    return None


# ==========================================
# FETCH SALE PRODUCTS
# ==========================================

def fetch_collection_products():
    """Read product records from the public Shopify collection endpoint."""
    products = []
    seen_handles = set()

    for page in range(1, 20):
        print(f"Reading Furor sale page {page}...")

        response = session.get(
            COLLECTION_URL,
            params={
                "limit": PRODUCTS_PER_PAGE,
                "page": page,
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        data = response.json()
        page_products = data.get("products", [])

        if not isinstance(page_products, list) or not page_products:
            break

        new_count = 0

        for product in page_products:
            handle = product.get("handle")

            if not handle or handle in seen_handles:
                continue

            seen_handles.add(handle)
            products.append(product)
            new_count += 1

            if len(products) >= MAX_PRODUCTS:
                return products

        print(f"New products: {new_count}")

        if new_count == 0 or len(page_products) < PRODUCTS_PER_PAGE:
            break

        time.sleep(REQUEST_DELAY)

    return products


# ==========================================
# NORMALIZE DISCOUNTED PRODUCTS
# ==========================================

def _furor_sizes(product):
    """Size boxes from the raw feed item (None when it has no Size option)."""
    try:
        from shopify_scraper import build_sizes
        return build_sizes(product)
    except Exception as error:  # sizes are optional; never break the scrape
        print(f"  sizes skip: {error}", flush=True)
        return None


def normalize_product(product):
    title = (product.get("title") or "").strip()
    product_type = (product.get("product_type") or "").strip()

    category = get_category(title, product_type)

    if not title or not category:
        return None

    variants = product.get("variants") or []
    discounted_variants = []

    for variant in variants:
        if variant.get("available") is not True:
            continue

        price = money_to_number(variant.get("price"))
        original_price = money_to_number(
            variant.get("compare_at_price")
        )

        if price is None or original_price is None:
            continue

        if price <= 0 or original_price <= price:
            continue

        discount = round(
            ((original_price - price) / original_price) * 100,
            2,
        )

        discounted_variants.append({
            "variant_id": variant.get("id"),
            "selected_variant": (
                variant.get("public_title")
                or variant.get("title")
                or "Default"
            ),
            "price": price,
            "original_price": original_price,
            "discount_percentage": discount,
        })

    if not discounted_variants:
        return None

    cheapest = min(
        discounted_variants,
        key=lambda item: item["price"],
    )

    handle = product.get("handle", "")
    product_url = urljoin(BASE_URL, f"/products/{handle}")

    return {
        "id": str(product.get("id") or handle),
        "brand": "Furor",
        "title": title,
        "product_type": product_type,
        "category": category,
        "gender": get_gender(title, product_type),
        "product_url": product_url,
        "image_url": get_image_url(product),
        "currency": "PKR",
        "price": cheapest["price"],
        "original_price": cheapest["original_price"],
        "discount_percentage": cheapest["discount_percentage"],
        "available_discounted_variants": len(discounted_variants),
        "selected_variant": cheapest["selected_variant"],
        "sizes": _furor_sizes(product),
        "last_checked": current_timestamp(),
    }


# ==========================================
# SAVE JSON
# ==========================================

def main():
    print("=" * 50)
    print("FUROR SALE SCRAPER")
    print("=" * 50)

    try:
        raw_products = fetch_collection_products()
    except (requests.RequestException, ValueError) as error:
        print(f"Could not fetch Furor products: {error}")
        print("Existing furor_products.json has not been overwritten.")
        return

    products = []
    skipped = 0

    for raw_product in raw_products:
        try:
            product = normalize_product(raw_product)

            if product:
                products.append(product)
                print(
                    f"Saved: {product['title']} | "
                    f"Rs. {product['price']:,.0f} | "
                    f"{product['discount_percentage']}% off"
                )
            else:
                skipped += 1

        except (TypeError, ValueError, KeyError) as error:
            skipped += 1
            print(f"Skipped product due to data error: {error}")

    products.sort(key=lambda item: item["price"])

    output = {
        "brand": "Furor",
        "collection_url": f"{BASE_URL}/collections/sale",
        "generated_at": current_timestamp(),
        "products_inspected": len(raw_products),
        "products_saved": len(products),
        "products_skipped": skipped,
        "products": products,
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("\nSCRAPING COMPLETE")
    print(f"Inspected: {len(raw_products)}")
    print(f"Saved: {len(products)}")
    print(f"Skipped: {skipped}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
