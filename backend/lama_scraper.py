
import json
import time
from pathlib import Path
from datetime import datetime, timezone

import requests


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "lama_products.json"

BRAND = "LAMA"
CURRENCY = "PKR"

COLLECTIONS = {
    "Men": (
        "https://pk.lamaretail.com/"
        "collections/last-chance-man/products.json"
    ),
    "Women": (
        "https://pk.lamaretail.com/"
        "collections/last-chance-woman/products.json"
    ),
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

REQUEST_TIMEOUT = 30
REQUEST_DELAY = 0.5
PAGE_SIZE = 250


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def to_price(value):
    """Convert a Shopify price into a float safely."""
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return 0.0


def get_category(product):
    """Identify a basic clothing category."""
    product_type = str(product.get("product_type") or "").strip()
    title = str(product.get("title") or "").strip()
    tags = product.get("tags") or []

    text = " ".join(
        [product_type, title]
        + [str(tag) for tag in tags]
    ).upper()

    if "JEAN" in text or "DENIM" in text:
        return "Jeans"

    if "T-SHIRT" in text or "TEE " in text:
        return "T-Shirts"

    if "SHIRT" in text:
        return "Shirts"

    if "TROUSER" in text or "PANT" in text:
        return "Trousers"

    if "SHORTS" in text:
        return "Shorts"

    if "HOODIE" in text or "SWEATSHIRT" in text:
        return "Hoodies"

    if "JACKET" in text or "COAT" in text:
        return "Jackets"

    if "KURTA" in text or "KAMEEZ" in text:
        return "Kurtas"

    if "DRESS" in text:
        return "Dresses"

    if "SWEATER" in text or "CARDIGAN" in text:
        return "Sweaters"

    return product_type or "Clothing"


def get_image(product):
    """Get the first product image, if available."""
    images = product.get("images") or []

    if images:
        first_image = images[0]

        if isinstance(first_image, dict):
            return first_image.get("src") or ""

    image = product.get("image")

    if isinstance(image, dict):
        return image.get("src") or ""

    return ""


def get_product_url(product):
    """Build the public product URL."""
    handle = product.get("handle")

    if not handle:
        return ""

    return f"https://pk.lamaretail.com/products/{handle}"


# --------------------------------------------------
# FETCH COLLECTION PRODUCTS
# --------------------------------------------------

def fetch_collection(gender, collection_url):
    """Fetch all pages from one LAMA sale collection."""
    products = []
    page = 1
    seen_ids = set()

    while True:
        params = {
            "limit": PAGE_SIZE,
            "page": page,
        }

        print(f"  Fetching {gender} collection page {page}...")

        try:
            response = requests.get(
                collection_url,
                params=params,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException as exc:
            print(f"  ERROR fetching {gender} page {page}: {exc}")
            break

        except ValueError:
            print(f"  ERROR: Invalid JSON for {gender}, page {page}.")
            break

        page_products = data.get("products", [])

        if not page_products:
            break

        new_products = 0

        for product in page_products:
            product_id = product.get("id")

            # Avoid duplicates within this collection.
            unique_key = (
                product_id
                if product_id is not None
                else product.get("handle")
            )

            if unique_key in seen_ids:
                continue

            seen_ids.add(unique_key)
            product["_sales_radar_gender"] = gender
            products.append(product)
            new_products += 1

        print(
            f"  Page {page}: received {len(page_products)}, "
            f"new unique products {new_products}"
        )

        # A short page means we reached the end.
        if len(page_products) < PAGE_SIZE:
            break

        page += 1
        time.sleep(REQUEST_DELAY)

    return products


# --------------------------------------------------
# NORMALIZE PRODUCTS
# --------------------------------------------------

def _lama_sizes(product):
    """Size boxes from the raw feed item (None when it has no Size option)."""
    try:
        from shopify_scraper import build_sizes
        return build_sizes(product)
    except Exception as error:  # sizes are optional; never break the scrape
        print(f"  sizes skip: {error}", flush=True)
        return None


def normalize_product(product, gender):
    """Keep available discounted variants and standardize fields."""
    discounted_variants = []

    for variant in product.get("variants", []):
        if not variant.get("available", False):
            continue

        price = to_price(variant.get("price"))
        original_price = to_price(
            variant.get("compare_at_price")
        )

        # A real discount requires original price > sale price.
        if price <= 0 or original_price <= price:
            continue

        discount_percentage = round(
            ((original_price - price) / original_price) * 100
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
            "discount_percentage": discount_percentage,
            "available": True,
        })

    # Don't display a product if no discounted variant is in stock.
    if not discounted_variants:
        return None

    # Choose the cheapest available discounted variant.
    cheapest_variant = min(
        discounted_variants,
        key=lambda item: item["price"],
    )

    title = str(product.get("title") or "").strip()
    handle = product.get("handle")
    product_url = get_product_url(product)
    image_url = get_image(product)

    if not title or not product_url.startswith("https://"):
        return None

    return {
        "id": product.get("id"),
        "product_id": product.get("id"),
        "brand": BRAND,
        "title": title,
        "gender": gender,
        "category": get_category(product),
        "price": cheapest_variant["price"],
        "original_price": cheapest_variant["original_price"],
        "discount_percentage": (
            cheapest_variant["discount_percentage"]
        ),
        "currency": CURRENCY,
        "product_url": product_url,
        "url": product_url,
        "image": image_url,
        "image_url": image_url,
        "handle": handle,
        "available_discounted_variants": discounted_variants,
        "sizes": _lama_sizes(product),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


# --------------------------------------------------
# MAIN SCRAPER
# --------------------------------------------------

def main():
    print("=" * 55)
    print("LAMA MEN & WOMEN SALE SCRAPER")
    print("=" * 55)

    all_products = {}
    failed_collections = []

    for gender, collection_url in COLLECTIONS.items():
        print(f"\nScanning LAMA {gender} sale...")

        raw_products = fetch_collection(
            gender,
            collection_url,
        )

        print(f"  Raw products fetched: {len(raw_products)}")

        if not raw_products:
            failed_collections.append(gender)
            print(f"  WARNING: No products fetched for {gender}.")
            continue

        accepted = 0

        for product in raw_products:
            normalized = normalize_product(product, gender)

            if not normalized:
                continue

            # Merge duplicates by Shopify product ID.
            product_key = (
                str(normalized["product_id"])
                if normalized["product_id"] is not None
                else normalized["product_url"]
            )

            if product_key in all_products:
                existing = all_products[product_key]

                # Preserve both gender labels if the store happens
                # to include a product in both collections.
                if gender not in existing["gender"].split(", "):
                    existing["gender"] += f", {gender}"

                continue

            all_products[product_key] = normalized
            accepted += 1

        print(f"  Available discounted products: {accepted}")

        time.sleep(REQUEST_DELAY)

    # Do not overwrite a previously good file if both collections fail.
    if failed_collections and not all_products:
        print("\nERROR: Both collections failed or returned no products.")
        print("Existing output file has not been changed.")
        return

    products = list(all_products.values())

    # Stable, readable output.
    products.sort(
        key=lambda item: (
            item["gender"],
            item["title"].lower(),
        )
    )

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(
            products,
            file,
            ensure_ascii=False,
            indent=2,
        )

    men_count = sum(
        1 for product in products
        if "Men" in product["gender"].split(", ")
    )
    women_count = sum(
        1 for product in products
        if "Women" in product["gender"].split(", ")
    )

    print("\n" + "=" * 55)
    print("LAMA SCRAPE COMPLETE")
    print("=" * 55)
    print(f"Total unique discounted products: {len(products)}")
    print(f"Men products: {men_count}")
    print(f"Women products: {women_count}")
    print(f"Output file: {OUTPUT_FILE}")

    if failed_collections:
        print(
            "\nWARNING: Could not fetch these collections: "
            + ", ".join(failed_collections)
        )


if __name__ == "__main__":
    main()
