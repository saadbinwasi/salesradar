
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

MAX_PRODUCTS_PER_BRAND = 6000
PRODUCTS_PER_PAGE = 250
REQUEST_DELAY = 1
REQUEST_TIMEOUT = 30

BRANDS = {
    "ETHNC": {
        "base_url": "https://pk.ethnc.com",
        "collection": None,
        "output_file": "ethnc_products.json",
    },
    "Lulusar": {
        "base_url": "https://www.lulusar.com",
        "collection": None,
        "output_file": "lulusar_products.json",
    },
    "Image": {
        "base_url": "https://pk.image1993.com",
        "collection": None,
        "output_file": "image_products.json",
    },
    "Wear Cocoon": {
        "base_url": "https://www.cocoon.pk",
        "collection": None,
        "output_file": "cocoon_products.json",
    },
}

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
# FETCH PRODUCTS FROM SHOPIFY
# ==========================================

def fetch_brand_products(brand_name, config):
    """Fetch Shopify products with pagination."""

    base_url = config["base_url"].rstrip("/")
    all_products = []
    seen_ids = set()

    for page in range(1, 40):
        url = f"{base_url}/products.json"

        print(f"{brand_name}: reading page {page}...")

        try:
            response = None

            for attempt in range(4):
                response = session.get(
                    url,
                    params={
                        "limit": PRODUCTS_PER_PAGE,
                        "page": page,
                    },
                    timeout=REQUEST_TIMEOUT,
                )

                if response.status_code != 429:
                    break

                wait = 15 * (attempt + 1)
                print(f"{brand_name}: 429 mila, {wait}s ruk raha hoon...")
                time.sleep(wait)

            response.raise_for_status()
            data = response.json()

        except (requests.RequestException, ValueError) as error:
            raise RuntimeError(
                f"{brand_name}: product fetch failed: {error}"
            ) from error

        page_products = data.get("products", [])

        if not isinstance(page_products, list):
            raise RuntimeError(
                f"{brand_name}: unexpected Shopify response format"
            )

        if not page_products:
            break

        for product in page_products:
            product_id = product.get("id")

            if product_id is None or str(product_id) in seen_ids:
                continue

            seen_ids.add(str(product_id))
            all_products.append(product)

            if len(all_products) >= MAX_PRODUCTS_PER_BRAND:
                return all_products

        print(f"{brand_name}: fetched {len(page_products)} products")

        if len(page_products) < PRODUCTS_PER_PAGE:
            break

        time.sleep(REQUEST_DELAY)

    return all_products


# ==========================================
# NORMALIZE DISCOUNTED PRODUCTS
# ==========================================


def build_sizes(product):
    """Per-size stock as an ordered list: [{"size": "S", "available": True}, ...].

    A size counts as available when any colour of that size is in stock
    and on a real discount. Returns None when the product has no size option.
    """
    index = None
    for position, option in enumerate(product.get("options") or []):
        name = str((option or {}).get("name") or "").strip().lower()
        if "size" in name:
            index = position
            break
    if index is None:
        return None

    order = []
    found = {}
    for variant in product.get("variants") or []:
        size = str(variant.get("option%d" % (index + 1)) or "").strip()
        if not size:
            continue
        price = money_to_number(variant.get("price"))
        original = money_to_number(variant.get("compare_at_price"))
        in_stock = (
            variant.get("available") is True
            and price is not None
            and original is not None
            and 0 < price < original
        )
        if size not in found:
            order.append(size)
            found[size] = False
        found[size] = found[size] or in_stock

    if not order:
        return None
    return [{"size": size, "available": found[size]} for size in order]


def normalize_product(product, brand_name, config):
    title = (product.get("title") or "").strip()
    product_type = (product.get("product_type") or "").strip()

    if not title:
        return None

    category = get_category(title, product_type)

    # Only clothing categories supported by Sales Radar.
    if not category:
        return None

    discounted_variants = []

    for variant in product.get("variants") or []:
        if variant.get("available") is not True:
            continue

        price = money_to_number(variant.get("price"))
        original_price = money_to_number(
            variant.get("compare_at_price")
        )

        # A real discount must be verifiable.
        if price is None or original_price is None:
            continue

        if price <= 0 or original_price <= price:
            continue

        discount = round(
            ((original_price - price) / original_price) * 100,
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

    # Skip products without available discounted variants.
    if not discounted_variants:
        return None

    # Select the cheapest available discounted variant.
    cheapest = min(
        discounted_variants,
        key=lambda item: item["price"],
    )

    handle = product.get("handle") or ""
    base_url = config["base_url"].rstrip("/")

    product_url = urljoin(
        f"{base_url}/",
        f"products/{handle}",
    )

    selected_variant = cheapest["selected_variant"]

    return {
        "id": str(product.get("id") or handle),
        "brand": brand_name,
        "title": title,
        "product_type": product_type,
        "category": category,

        # Pass URL and variant size to gender detection.
        "gender": get_gender(
            title,
            product_type,
            product_url,
            selected_variant,
        ),

        "product_url": product_url,
        "image_url": get_image_url(product),
        "currency": "PKR",
        "price": cheapest["price"],
        "original_price": cheapest["original_price"],
        "discount_percentage": cheapest["discount_percentage"],
        "available_discounted_variants": len(discounted_variants),
        "selected_variant": selected_variant,
        "sizes": build_sizes(product),
        "last_checked": current_timestamp(),
    }

# ==========================================
# SAVE BRAND PRODUCTS
# ==========================================

def scrape_brand(brand_name, config):
    output_file = BASE_DIR / config["output_file"]

    print("\n" + "=" * 50)
    print(f"SCANNING BRAND: {brand_name}")
    print("=" * 50)

    # Fetch first. If fetching fails, do not overwrite old data.
    try:
        raw_products = fetch_brand_products(brand_name, config)
    except RuntimeError as error:
        print(f"ERROR: {error}")
        print("Existing JSON file has not been changed.")
        return False

    if not raw_products:
        print("No products returned. Keeping existing JSON file.")
        return False

    discounted_products = []
    skipped = 0

    for raw_product in raw_products:
        try:
            normalized = normalize_product(
                raw_product,
                brand_name,
                config,
            )

            if normalized:
                discounted_products.append(normalized)
            else:
                skipped += 1

        except (TypeError, ValueError, KeyError) as error:
            skipped += 1
            print(f"Skipped invalid product: {error}")

    discounted_products.sort(
        key=lambda item: item["price"]
    )

    output = {
        "brand": brand_name,
        "collection_url": f'{config["base_url"].rstrip("/")}/collections/sale',
        "generated_at": current_timestamp(),
        "products_inspected": len(raw_products),
        "products_saved": len(discounted_products),
        "products_skipped": skipped,
        "products": discounted_products,
    }

    temporary_file = output_file.with_suffix(".tmp")

    try:
        temporary_file.write_text(
            json.dumps(output, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_file.replace(output_file)

    except OSError as error:
        print(f"Could not save {output_file.name}: {error}")

        if temporary_file.exists():
            temporary_file.unlink()

        return False

    print(f"Products inspected: {len(raw_products)}")
    print(f"Discounted products saved: {len(discounted_products)}")
    print(f"Products skipped: {skipped}")
    print(f"Output: {output_file}")

    return True


# ==========================================
# MAIN
# ==========================================

def main():
    print("=" * 50)
    print("SALES RADAR - SHOPIFY BRAND SCANNER")
    print("=" * 50)

    successful = 0
    failed = 0

    for brand_name, config in BRANDS.items():
        result = scrape_brand(brand_name, config)

        if result:
            successful += 1
        else:
            failed += 1

        # Pause between brands to avoid sending requests too quickly.
        time.sleep(REQUEST_DELAY)

    print("\n" + "=" * 50)
    print("SCAN SUMMARY")
    print("=" * 50)
    print(f"Successful brands: {successful}")
    print(f"Failed brands: {failed}")
    
    

# ==========================================
# MISSING HELPER FUNCTIONS
# ==========================================

def get_category(title, product_type=""):
    text = f"{title or ''} {product_type or ''}".casefold()

    excluded = (
        "perfume", "fragrance", "sunglasses", "watch",
        "jewellery", "jewelry", "necklace", "bracelet",
        "handbag", "wallet", "belt", "socks", "sandal",
        "slipper", "shoe", "sneaker", "underwear",
    )

    if any(word in text for word in excluded):
        return None

    if any(word in text for word in (
        "abaya", "kaftan", "kurta", "kameez", "shalwar",
        "suit", "saree", "sari", "lehenga", "anarkali",
        "ethnic wear", "3 piece", "three piece",
        "2 piece", "two piece",
    )):
        return "Suits"

    if any(word in text for word in ("jeans", "denim")):
        return "Jeans"

    if any(word in text for word in (
        "trouser", "pants", "jogger", "leggings",
    )):
        return "Trousers"

    if "short" in text:
        return "Shorts"

    if any(word in text for word in ("hoodie", "sweatshirt")):
        return "Hoodies"

    if any(word in text for word in ("jacket", "coat", "blazer")):
        return "Jackets"

    if any(word in text for word in ("sweater", "cardigan", "knitwear")):
        return "Sweaters"

    if any(word in text for word in ("t-shirt", "t shirt", "tee")):
        return "T-Shirts"

    if any(word in text for word in ("shirt", "polo", "top", "blouse")):
        return "Shirts"

    if any(word in text for word in ("dress", "frock", "gown")):
        return "Dresses"

    # Extra rules: sirf un products ke liye jin ka upar kuch match nahi hua
    # (Image/Cocoon). Naam wohi hain jo site par dikhte hain; jin products ki
    # category pehle se ban rahi hai un par asar nahi parta.
    import re

    plain = text.replace("-", " ")
    title_l = (title or "").casefold().replace("-", " ")

    if re.search(r"\bgift\b", plain):
        return "Other"

    if re.search(r"\b(scarf|scarves|hijab)\b", plain):
        return "Modest Wear"

    if re.search(r"\bdupp?attas?\b", plain):
        return "Dupatta"

    if re.search(r"\bco ?ords?\b", plain):
        return "Suits"

    if re.search(r"\b\d\s*piece", plain):
        return "Suits"

    if re.search(r"\b(izaar|shants?|bottoms?)\b", title_l):
        return "Trousers"

    if re.search(r"\bculottes?\b", plain):
        return "Culottes"

    if re.search(r"\bpalazzos?\b", plain):
        return "Palazzo"

    if re.search(r"\bpants?\b", title_l):
        return "Pants"

    if re.search(r"\bbottoms?\b", plain):
        return "Trousers"

    return None



def get_gender(title, product_type="", product_url="", selected_variant=""):
    text = (
        f"{title or ''} "
        f"{product_type or ''} "
        f"{product_url or ''} "
        f"{selected_variant or ''}"
    ).casefold()

    # Kids: title, URL ya variant mein age indicators
    if any(word in text for word in (
        "toddler", "kids", "kid's", "children",
        "boys", "boy's", "girls", "girl's",
    )):
        return "Kids"

    import re

    # Examples: 2-3Y, 8-9Y, 10-11Y
    if re.search(r"\b\d{1,2}\s*-\s*\d{1,2}\s*y\b", text):
        return "Kids"

    if any(word in text for word in (
        "women", "woman", "ladies", "lady", "womens",
    )):
        return "Women"

    if "unisex" in text:
        return "Unisex"

    if any(word in text for word in (
        "men's", "mens", "men", "male",
    )):
        return "Men"

    return "Women"



def get_image_url(product):
    images = product.get("images") or []

    if images and isinstance(images[0], dict):
        return images[0].get("src") or images[0].get("url")

    if images and isinstance(images[0], str):
        return images[0]

    return None





def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def money_to_number(value):
    if value is None or value == "":
        return None

    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    main()
