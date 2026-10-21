
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup


# ==================================================
# CONFIGURATION
# ==================================================

BASE_URL = "https://outfitters.com.pk"


# Menu ke "Special Prices" hisse se run ke shuru mein bharti hai
# (discover_menu_sale_collections). Hardcoded URL nahi.
COLLECTION_URLS = []


OUTPUT_FILE = Path(__file__).resolve().parent / "outfitters_products.json"

MAX_PRODUCTS_TO_INSPECT = 700
MAX_COLLECTION_PAGES = 20

REQUEST_DELAY_SECONDS = 1.5
REQUEST_TIMEOUT_SECONDS = 30

ALLOWED_CATEGORIES = {
    "Jeans",
    "T-Shirts",
    "Shirts",
    "Trousers",
    "Hoodies",
    "Jackets",
    "Shorts",
    "Sweaters",
}

# Product path -> collection where it was discovered.
PRODUCT_COLLECTION_BY_PATH = {}


# ==================================================
# HELPERS
# ==================================================

def current_timestamp():
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def create_session():
    """Create an HTTP session with browser-like headers."""
    session = requests.Session()

    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/json,"
            "application/xhtml+xml,*/*"
        ),
        "Accept-Language": "en-PK,en;q=0.9",
    })

    return session


def get_with_retry(session, url, max_attempts=5, **kwargs):
    """GET with retry on 429 / 5xx / timeouts (waits 30s, 60s, 90s...)."""
    for attempt in range(1, max_attempts + 1):
        try:
            response = session.get(url, **kwargs)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == max_attempts:
                raise
            time.sleep(10 * attempt)
            continue

        if response.status_code in (429, 500, 502, 503, 504):
            if attempt == max_attempts:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After", "")

            try:
                wait = min(float(retry_after), 120)
            except (TypeError, ValueError):
                wait = 30 * attempt

            print(
                f"  HTTP {response.status_code}; waiting {wait:.0f}s "
                f"(attempt {attempt}/{max_attempts})",
                flush=True,
            )
            time.sleep(wait)
            continue

        return response

    raise RuntimeError("Retry loop ended unexpectedly")


def money_to_pkr(value):
    """
    Convert Shopify minor currency units to PKR.

    Example:
    349000 -> Rs 3,490
    """
    if value is None:
        return None

    try:
        return round(float(value) / 100, 2)
    except (ValueError, TypeError):
        return None


# ==================================================
# PRODUCT CATEGORY
# ==================================================

def get_category(title: str, product_type: str = ""):
    """Identify supported clothing categories."""
    title_lower = title.lower()
    type_upper = product_type.upper()

    excluded_keywords = (
        "sock",
        "shoe",
        "sneaker",
        "sandal",
        "slipper",
        "belt",
        "wallet",
        "bag",
        "cap",
        "hat",
        "watch",
        "sunglass",
        "perfume",
        "bracelet",
        "necklace",
        "keychain",
        "underwear",
        "boxer",
    )

    # Poore lafz ke taur par match karo: "bag" bags ko pakde, "Baggy Fit Jeans" ko nahi.
    import re as _re

    def _has_word(keyword, text):
        return _re.search(r"\b" + _re.escape(keyword) + r"(?:s|es)?\b", text) is not None

    if any(
        _has_word(keyword, title_lower) or _has_word(keyword, product_type.lower())
        for keyword in excluded_keywords
    ):
        return None

    if "SHORT" in type_upper or "shorts" in title_lower:
        return "Shorts"

    if "JEAN" in type_upper or "jean" in title_lower:
        return "Jeans"

    if (
        "TROUSER" in type_upper
        or "PANT" in type_upper
        or "trouser" in title_lower
        or "pants" in title_lower
    ):
        return "Trousers"

    if (
        "HOODIE" in type_upper
        or "SWEATSHIRT" in type_upper
        or "hoodie" in title_lower
        or "sweatshirt" in title_lower
    ):
        return "Hoodies"

    if (
        "JACKET" in type_upper
        or "COAT" in type_upper
        or "jacket" in title_lower
        or "coat" in title_lower
        or "puffer" in title_lower
        or "blazer" in title_lower
    ):
        return "Jackets"

    if (
        "SWEATER" in type_upper
        or "KNITWEAR" in type_upper
        or "sweater" in title_lower
        or "knitwear" in title_lower
    ):
        return "Sweaters"

    if (
        "T-SHIRT" in type_upper
        or "T SHIRT" in type_upper
        or "TSHIRT" in type_upper
        or "t-shirt" in title_lower
        or "tshirt" in title_lower
        or "tee" in title_lower.split()
    ):
        return "T-Shirts"

    if (
        "SHIRT" in type_upper
        or "shirt" in title_lower
        or "polo" in title_lower
    ):
        return "Shirts"

    return None


# ==================================================
# GENDER
# ==================================================

def get_gender(title, product_type="", collection_url=""):
    """Infer gender from collection URL and product information."""
    text = f"{title} {product_type} {collection_url}".lower()
    collection = collection_url.lower()

    # Check kids collections first to avoid classifying boys/girls
    # as adult Men or Women.
    if any(word in collection for word in (
        "toddler",
        "boy-",
        "boys-",
        "girl-",
        "girls-",
        "kids",
        "kid-",
    )):
        return "Kids"

    # Product khud ko unisex likhe to Men/Women ke bajaye Unisex.
    if "unisex" in text:
        return "Unisex"

    if any(word in text for word in (
        "women",
        "woman",
        "ladies",
        "girls",
    )):
        return "Women"

    if (
        "/collections/men-" in collection
        or "/collections/mens-" in collection
    ):
        return "Men"

    if any(word in text for word in (
        "men",
        "mens",
        "boys",
    )):
        return "Men"

    return "Unknown"


# ==================================================
# IMAGE URL
# ==================================================

def get_image_url(product):
    """Return the first available product image URL."""
    images = product.get("images") or []

    if images:
        first_image = images[0]

        if isinstance(first_image, dict):
            image_url = first_image.get("src") or first_image.get("url")
        else:
            image_url = first_image

        if image_url:
            return urljoin(BASE_URL, str(image_url))

    featured_image = product.get("featured_image")

    if isinstance(featured_image, dict):
        featured_image = featured_image.get("src")

    if featured_image:
        return urljoin(BASE_URL, str(featured_image))

    return None


# ==================================================
# PRODUCT URL VALIDATION
# ==================================================

def get_product_path(raw_path):
    """Validate a product URL and return its relative path."""
    if not raw_path:
        return None

    full_url = urljoin(BASE_URL, raw_path)
    parsed = urlparse(full_url)

    allowed_hosts = {
        "outfitters.com.pk",
        "www.outfitters.com.pk",
    }

    if parsed.netloc.lower() not in allowed_hosts:
        return None

    path = parsed.path.rstrip("/")

    if not path.startswith("/products/"):
        return None

    return path


SALE_HINTS = (
    "sale",
    "special-price",
    "flat50",
    "further-reduction",
    "discount",
    "clearance",
)

CATEGORY_HINTS = (
    "men",
    "women",
    "junior",
    "kid",
    "girl",
    "boy",
    "toddler",
)


def discover_collection_urls(session):
    """Discover sale collections from the homepage and linked category pages."""
    discovered = set()
    category_pages = {BASE_URL}

    allowed_hosts = {
        "outfitters.com.pk",
        "www.outfitters.com.pk",
    }

    def inspect_page(page_url):
        try:
            response = session.get(
                page_url,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            print(f"Discovery failed for {page_url}: {error}")
            return

        soup = BeautifulSoup(response.text, "html.parser")

        for anchor in soup.select("a[href]"):
            href = anchor.get("href", "").strip()
            if not href:
                continue

            full_url = urljoin(page_url, href)
            parsed = urlparse(full_url)

            if parsed.netloc.lower() not in allowed_hosts:
                continue

            path = parsed.path.rstrip("/")
            if not path:
                continue

            text = anchor.get_text(" ", strip=True).lower()
            combined = f"{path} {text}".lower()

            if path.startswith("/collections/"):
                if any(hint in combined for hint in SALE_HINTS):
                    discovered.add(f"{BASE_URL}{path}")

            elif (
                path != "/"
                and not path.startswith("/products/")
                and not path.startswith("/collections/")
                and any(hint in combined for hint in CATEGORY_HINTS)
            ):
                category_pages.add(f"{BASE_URL}{path}")

    print("\nDiscovering sale collections from homepage...")
    inspect_page(BASE_URL)

    # Limit the number of extra pages to avoid crawling the whole website.
    pages_to_check = sorted(category_pages - {BASE_URL})[:25]

    for page_url in pages_to_check:
        print(f"Checking linked page: {page_url}")
        inspect_page(page_url)
        time.sleep(REQUEST_DELAY_SECONDS)

    print(f"\nDiscovered sale collections: {len(discovered)}")
    for url in sorted(discovered):
        print(f"  {url}")

    return sorted(discovered)


# ==================================================
# COLLECTION PAGINATION
# ==================================================




PREFETCHED_PRODUCTS = {}
MAX_FEED_PRODUCTS = 3000
FEED_PAGE_SIZE = 250
FEED_PAGE_DELAY_SECONDS = 3


def _minor_units(value):
    """Shopify products.json price (PKR) -> minor units, like the .js endpoint."""
    try:
        return float(value) * 100
    except (TypeError, ValueError):
        return None


def _feed_sizes(item):
    """Size boxes from the raw products.json item (None when it has no Size option)."""
    try:
        from shopify_scraper import build_sizes
        return build_sizes(item)
    except Exception as error:  # sizes are optional; never break the scrape
        print(f"  sizes skip: {error}", flush=True)
        return None


def feed_product_to_js_format(product):
    """Convert a products.json item into the shape fetch_product expects."""
    variants = []

    for variant in product.get("variants") or []:
        variants.append({
            "id": variant.get("id"),
            "available": variant.get("available"),
            "price": _minor_units(variant.get("price")),
            "compare_at_price": _minor_units(variant.get("compare_at_price")),
            "public_title": variant.get("title"),
            "title": variant.get("title"),
        })

    images = [
        image.get("src")
        for image in (product.get("images") or [])
        if isinstance(image, dict) and image.get("src")
    ]

    return {
        "id": product.get("id"),
        "title": product.get("title"),
        "type": product.get("product_type") or "",
        "variants": variants,
        "sizes": _feed_sizes(product),
        "images": images,
        "featured_image": images[0] if images else None,
        "compare_at_price": None,
    }


def prefetch_collections(session):
    """Read whole sale collections from Shopify products.json (few requests)."""
    PREFETCHED_PRODUCTS.clear()
    PRODUCT_COLLECTION_BY_PATH.clear()
    product_paths = []

    for collection_url in COLLECTION_URLS:
        feed_url = collection_url.rstrip("/") + "/products.json"
        page = 1
        collection_count = 0

        while True:
            print(f"Reading product feed: {collection_url} | page {page}", flush=True)

            response = get_with_retry(
                session,
                feed_url,
                params={"limit": FEED_PAGE_SIZE, "page": page},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()

            items = response.json().get("products", [])

            if not items:
                if page == 1:
                    raise RuntimeError(f"Product feed returned no products: {feed_url}")
                break

            for item in items:
                handle = item.get("handle")

                if not handle:
                    continue

                path = "/products/" + handle

                if path in PREFETCHED_PRODUCTS:
                    continue

                PREFETCHED_PRODUCTS[path] = feed_product_to_js_format(item)
                PRODUCT_COLLECTION_BY_PATH[path] = collection_url
                product_paths.append(path)
                collection_count += 1

            if len(items) < FEED_PAGE_SIZE:
                break

            page += 1
            time.sleep(FEED_PAGE_DELAY_SECONDS)

        print(f"Unique products from this collection: {collection_count}", flush=True)

    if len(product_paths) > MAX_FEED_PRODUCTS:
        print(f"Reached product inspection limit: {MAX_FEED_PRODUCTS}", flush=True)
        product_paths = product_paths[:MAX_FEED_PRODUCTS]

    if not product_paths:
        raise RuntimeError("No product URLs collected from feed.")

    print(f"Total unique product URLs from feed: {len(product_paths)}", flush=True)
    return product_paths


def get_product_paths(session):
    """Collect products only from the configured Men and Women collections."""
    global PRODUCT_COLLECTION_BY_PATH

    print(f"\nTotal collections to scan: {len(COLLECTION_URLS)}")

    product_paths = []
    seen_paths = set()
    PRODUCT_COLLECTION_BY_PATH = {}

    for collection_url in COLLECTION_URLS:
        print(f"\nScanning collection: {collection_url}")
        collection_products = 0

        for page_number in range(1, MAX_COLLECTION_PAGES + 1):
            print(f"Reading page {page_number}...")

            try:
                response = get_with_retry(
                    session,
                    collection_url,
                    params={"page": page_number},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
                response.raise_for_status()

            except requests.RequestException as error:
                raise RuntimeError(
                    "Collection request failed; refusing to continue "
                    f"with incomplete data: {collection_url}, "
                    f"page {page_number}: {error}"
                ) from error

            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.select("div.card-wrapper[data-card-url]")

            if not cards:
                cards = soup.select("[data-card-url]")

            if not cards:
                if page_number == 1:
                    raise RuntimeError(
                        "No product cards found on the first page. "
                        "Existing JSON will be preserved: "
                        f"{collection_url}"
                    )

                print("No more products on this collection.")
                break

            new_products = 0

            for card in cards:
                raw_path = card.get("data-card-url")
                if not raw_path:
                    continue

                path = get_product_path(raw_path)
                if not path or path in seen_paths:
                    continue

                if len(product_paths) >= MAX_PRODUCTS_TO_INSPECT:
                    print(
                        f"Reached product inspection limit: "
                        f"{MAX_PRODUCTS_TO_INSPECT}"
                    )
                    print(
                        "Stopping collection scan to limit website requests."
                    )
                    return product_paths

                seen_paths.add(path)
                product_paths.append(path)
                PRODUCT_COLLECTION_BY_PATH[path] = collection_url

                collection_products += 1
                new_products += 1

            print(
                f"New products: {new_products} | "
                f"Total unique products: {len(product_paths)}"
            )

            if new_products == 0:
                print("No new products on this page.")
                break

            if page_number < MAX_COLLECTION_PAGES:
                time.sleep(REQUEST_DELAY_SECONDS)

        print(f"Unique products from this collection: {collection_products}")

    if not product_paths:
        raise RuntimeError(
            "No product URLs collected. Existing JSON was not changed."
        )

    print(f"\nTotal unique product URLs found: {len(product_paths)}")
    return product_paths




# ==================================================
# FETCH INDIVIDUAL PRODUCT
# ==================================================

def fetch_product(session, product_path):
    """
    Save products that have:
    - A supported clothing category
    - At least one available variant
    - A genuine discount on an available variant
    """
    product_url = urljoin(BASE_URL, product_path)
    json_url = product_url.rstrip("/") + ".js"

    prefetched = PREFETCHED_PRODUCTS.get(product_path)

    if prefetched is not None:
        product = prefetched
    else:
        response = get_with_retry(
            session,
            json_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

        if response.status_code == 404:
            return None, "gone"

        response.raise_for_status()

        product = response.json()

    title = product.get("title") or "Untitled product"
    product_type = product.get("type") or ""

    category = get_category(title, product_type)

    if category not in ALLOWED_CATEGORIES:
        return None, "not_clothing"

    variants = product.get("variants") or []
    discounted_variants = []

    for variant in variants:
        # Ignore sold-out sizes and colours.
        if variant.get("available") is not True:
            continue

        raw_price = variant.get("price")
        raw_compare_price = variant.get("compare_at_price")

        try:
            price_minor = float(raw_price)
        except (ValueError, TypeError):
            continue

        if price_minor <= 0:
            continue

        if raw_compare_price is None:
            raw_compare_price = product.get("compare_at_price")

        try:
            compare_price_minor = float(raw_compare_price)
        except (ValueError, TypeError):
            continue

        if compare_price_minor <= price_minor:
            continue

        price = money_to_pkr(price_minor)
        original_price = money_to_pkr(compare_price_minor)

        if price is None or original_price is None:
            continue

        if original_price <= price:
            continue

        discount_percentage = round(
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
            "discount_percentage": discount_percentage,
        })

    if not discounted_variants:
        return None, "no_available_discounted_variant"

    cheapest_variant = min(
        discounted_variants,
        key=lambda item: item["price"],
    )

    collection_url = PRODUCT_COLLECTION_BY_PATH.get(
        product_path,
        _first_collection(),
    )

    return {
        "id": str(product.get("id") or product_path),
        "brand": "Outfitters",
        "title": title,
        "product_type": product_type,
        "category": category,
        "gender": get_gender(
            title,
            product_type,
            collection_url,
        ),
        "product_url": product_url,
        "image_url": get_image_url(product),
        "currency": "PKR",
        "price": cheapest_variant["price"],
        "original_price": cheapest_variant["original_price"],
        "discount_percentage": cheapest_variant["discount_percentage"],
        "available_discounted_variants": len(discounted_variants),
        "selected_variant": cheapest_variant["selected_variant"],
        "sizes": product.get("sizes"),
        "last_checked": current_timestamp(),
    }, "saved"


# ==================================================
# SAVE JSON
# ==================================================


def save_products(
    products,
    product_paths,
    skipped,
    non_clothing,
    failed,
):
    """Save results safely without overwriting good data with an empty scrape."""
    products.sort(key=lambda item: item["price"])

    if not products:
        raise RuntimeError(
            "No products were collected. Existing JSON was not overwritten."
        )

    output = {
        "brand": "Outfitters",
        "collection_url": _first_collection(),
        "collection_urls": COLLECTION_URLS,
        "generated_at": current_timestamp(),
        "products_inspected": len(product_paths),
        "products_saved": len(products),
        "products_skipped": skipped,
        "non_clothing_skipped": non_clothing,
        "products_failed": failed,
        "products": products,
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp_file = OUTPUT_FILE.with_suffix(".tmp")
    temp_file.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temp_file.replace(OUTPUT_FILE)

    return output



# ==================================================
# MAIN
# ==================================================

NON_CLOTHING_MENU_LABELS = (
    "footwear", "fragrance", "accessor", "underwear", "briefs", "bag", "backpack",
)


def _first_collection():
    return COLLECTION_URLS[0] if COLLECTION_URLS else BASE_URL


# Menu ka section in lafzon mein se koi bhi rakhe to sale section maana jayega.
MENU_SECTION_WORDS = ("special prices", "flat", "% off", "sale", "clearance")

# Section ke bahar ke links ko sale tab maanenge jab unke naam/URL ke tokens mein ye hon.
SALE_TOKENS = {
    "sale", "special", "specials", "flat", "off", "beyond", "clearance",
    "reduction", "markdown", "discount", "discounts",
}
NON_CLOTHING_TOKENS = {
    "shoe", "shoes", "footwear", "fragrance", "fragrances", "accessory",
    "accessories", "underwear", "underwears", "brief", "briefs", "bag",
    "bags", "backpack", "backpacks", "wallet", "wallets",
}


def parse_menu_sale_collections(html):
    """Menu ke 'Special Prices Flat 50% | 30% Off' hisse se Men aur Women ke links.

    Har item: {"label", "url", "kind"}; kind = view_all / last_chance / category.
    Footwear, fragrances, accessories, underwear aur bags nahi. Juniors/Kids nahi.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    found = {"Men": [], "Women": []}
    seen = set()
    section_urls = set()

    for details in soup.find_all("details"):
        summary = details.find("summary", recursive=False)
        title = " ".join(summary.get_text(" ", strip=True).split()).lower() if summary else ""
        if not any(word in title for word in MENU_SECTION_WORDS):
            continue

        links = []
        for anchor in details.select("a[href*='/collections/']"):
            full = urljoin(BASE_URL + "/", anchor.get("href", "").strip())
            path = urlparse(full).path.rstrip("/")
            if not path:
                continue
            label = " ".join(anchor.get_text(" ", strip=True).split())
            links.append((label, f"{BASE_URL}{path}", path.rsplit("/", 1)[-1]))
        if not links:
            continue
        section_urls.update(item[1] for item in links)

        first_handle = links[0][2]
        if first_handle.startswith("women-"):
            gender = "Women"
        elif first_handle.startswith("men-"):
            gender = "Men"
        else:
            continue

        for label, url, _handle in links:
            low = label.lower()
            if any(word in low for word in NON_CLOTHING_MENU_LABELS):
                continue
            if url in seen:
                continue
            seen.add(url)
            if low == "view all":
                kind = "view_all"
            elif "60%" in low and "beyond" in low:
                kind = "last_chance"
            else:
                kind = "category"
            found[gender].append({"label": label, "url": url, "kind": kind})

    # Poore homepage par (section ke andar/bahar) koi aur sale wala Men/Women link?
    import re as _re

    for anchor in soup.select("a[href*='/collections/']"):
        full = urljoin(BASE_URL + "/", anchor.get("href", "").strip())
        path = urlparse(full).path.rstrip("/")
        if not path:
            continue
        url = f"{BASE_URL}{path}"
        handle = path.rsplit("/", 1)[-1]
        if url in section_urls or url in seen:
            continue

        label = " ".join(anchor.get_text(" ", strip=True).split())
        tokens = set(_re.split(r"[^a-z0-9]+", f"{handle} {label}".lower()))
        if not (tokens & SALE_TOKENS) and "last-chance" not in handle:
            continue
        if tokens & NON_CLOTHING_TOKENS:
            continue

        if handle.startswith("women-"):
            gender = "Women"
        elif handle.startswith("men-"):
            gender = "Men"
        else:
            continue

        seen.add(url)
        found[gender].append({
            "label": label or handle.replace("-", " ").title(),
            "url": url,
            "kind": "extra",
        })

    return found


def _collection_has_products(session, url):
    """True agar collection mein kam az kam ek product hai (ya check na ho sake)."""
    try:
        response = session.get(
            url + "/products.json",
            params={"limit": 1},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        return True
    if response.status_code != 200:
        return response.status_code != 404
    try:
        return bool(response.json().get("products"))
    except ValueError:
        return True


def _resolve_collection_url(session, url, max_hops=5):
    """Menu ka link redirect ho to asli collection ka URL (page download kiye bina)."""
    current = url
    for _ in range(max_hops):
        try:
            response = session.get(
                current,
                allow_redirects=False,
                stream=True,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException:
            return current
        try:
            location = response.headers.get("Location")
            if response.status_code in (301, 302, 303, 307, 308) and location:
                path = urlparse(urljoin(current, location)).path.rstrip("/")
                if not path.startswith("/collections/"):
                    return current
                current = f"{BASE_URL}{path}"
                continue
            return current
        finally:
            response.close()
    return current


def _resolve_and_keep(session, gender, items, seen):
    """Redirect follow karo, duplicate aur khali collections chhodo."""
    kept = []
    for item in items:
        resolved = _resolve_collection_url(session, item["url"])
        time.sleep(0.5)
        if resolved in seen:
            print(f"  {gender:5} | {item['label']:22} | pehle se shamil: {resolved}")
            continue
        if not _collection_has_products(session, resolved):
            print(f"  {gender:5} | {item['label']:22} | khali collection, chhor diya")
            continue
        seen.add(resolved)
        kept.append({**item, "url": resolved, "menu_url": item["url"]})
    return kept


def discover_menu_sale_collections(session):
    """Homepage ka menu padh kar sale collections ke URL (Men pehle, phir Women).

    View All aur 60% off & Beyond (redirect follow karke). Category links sirf tab
    jab View All mein products na hon.
    """
    response = session.get(BASE_URL, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    found = parse_menu_sale_collections(response.text)

    seen = set()
    for gender in ("Men", "Women"):
        items = found[gender]
        primary = [i for i in items if i["kind"] in ("view_all", "last_chance", "extra")]
        categories = [i for i in items if i["kind"] == "category"]
        kept = _resolve_and_keep(session, gender, primary, seen)
        if not any(i["kind"] == "view_all" for i in kept):
            print(f"  {gender}: View All mein products nahi mile, category links use hongi")
            kept += _resolve_and_keep(session, gender, categories, seen)
        unique, seen_urls = [], set()
        for item in kept:
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                unique.append(item)
        found[gender] = unique

    urls = [item["url"] for gender in ("Men", "Women") for item in found[gender]]
    if not urls:
        raise RuntimeError(
            "Menu mein products wali 'Special Prices' sale collections nahi mili. "
            "Purana data bacha rahega."
        )

    print(f"Menu se sale collections: Men {len(found['Men'])}, Women {len(found['Women'])}")
    for gender in ("Men", "Women"):
        for item in found[gender]:
            note = "" if item["url"] == item["menu_url"] else "  (menu link redirect hua)"
            print(f"  {gender:5} | {item['label']:22} | {item['url']}{note}")
    return urls, found


def main():
    print("=" * 55)
    print("OUTFITTERS MULTI-COLLECTION SALE SCRAPER")
    print("=" * 55)

    session = create_session()
    COLLECTION_URLS[:], _menu = discover_menu_sale_collections(session)
    try:
        product_paths = prefetch_collections(session)
    except Exception as error:
        print(
            f"Fast product feed failed ({type(error).__name__}: {error}); "
            "falling back to the slow page crawl.",
            flush=True,
        )
        PREFETCHED_PRODUCTS.clear()
        product_paths = get_product_paths(session)

    print(f"\nUnique products to inspect: {len(product_paths)}")

    products = []
    skipped = 0
    non_clothing = 0
    failed = 0

    for index, product_path in enumerate(product_paths, start=1):
        print(
            f"\n[{index}/{len(product_paths)}] "
            f"Checking {product_path}"
        )

        try:
            product, result = fetch_product(session, product_path)

            if result == "saved" and product:
                products.append(product)

                print(
                    f"Saved: {product['title']} | "
                    f"Rs {product['price']:,.2f} | "
                    f"{product['discount_percentage']}% off | "
                    f"{product['category']} | "
                    f"{product['gender']}"
                )

            elif result == "not_clothing":
                non_clothing += 1
                print("Skipped: unsupported clothing category")

            else:
                skipped += 1
                print("Skipped: no available discounted variant")

        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
        ) as error:
            failed += 1
            print(f"Failed: {type(error).__name__}: {error}")

        if index < len(product_paths) and product_path not in PREFETCHED_PRODUCTS:
            time.sleep(REQUEST_DELAY_SECONDS)

 
    # Safety guard: never overwrite good data after request failures.
    if failed > 0:
        raise RuntimeError(
            f"{failed} product requests/parsing operations failed. "
            "Existing JSON was preserved; results were not saved."
        )

    output = save_products(
        products,
        product_paths,
        skipped,
        non_clothing,
        failed,
    )


    print("\n" + "=" * 55)
    print("SCRAPING COMPLETE")
    print("=" * 55)
    print(f"Products inspected: {output['products_inspected']}")
    print(f"Products saved: {output['products_saved']}")
    print(f"No qualifying discount: {skipped}")
    print(f"Non-clothing skipped: {non_clothing}")
    print(f"Failed requests/parsing: {failed}")
    print(f"Saved JSON: {OUTPUT_FILE}")

    if products:
        print("\nCheapest products:")

        for product in products[:5]:
            print(
                f"- {product['title']} | "
                f"Rs {product['price']:,.2f} | "
                f"{product['category']} | "
                f"{product['gender']}"
            )


if __name__ == "__main__":
    main()
