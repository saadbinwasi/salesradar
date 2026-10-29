
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

RESULTS_FILE = BASE_DIR / "discovered_sales.json"
CHANGES_FILE = BASE_DIR / "changes.json"

SCAN_INTERVAL_HOURS = 12
REQUEST_TIMEOUT = 20
REQUEST_DELAY_SECONDS = 6
MAX_HISTORY_EVENTS = 2000
MAX_LINKS_PER_BRAND = 500

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;"
        "q=0.9,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

SALE_KEYWORDS = (
    "sale",
    "clearance",
    "discount",
    "discounts",
    "offer",
    "offers",
    "special-price",
    "special price",
    "end-of-season",
    "end of season",
    "flat-off",
    "flat off",
    "further-reduction",
    "further reduction",
    "markdown",
)

NON_CLOTHING_KEYWORDS = (
    "fragrance",
    "fragrances",
    "perfume",
    "perfumes",
    "beauty",
    "makeup",
    "home-decor",
    "home decor",
    "furniture",
    "bedding",
    "bedsheets",
    "bath linen",
)

# More specific categories are checked before general ones.
CATEGORY_RULES = [
    (
        "Fragrances",
        ("fragrance", "fragrances", "perfume", "perfumes"),
    ),
    (
        "Home & Living",
        (
            "home-decor",
            "home decor",
            "furniture",
            "bedding",
            "bedsheets",
            "bed-sheets",
            "bath-linen",
            "bath linen",
            "home-accessories",
        ),
    ),
    (
        "Accessories",
        (
            "accessories",
            "accessory",
            "jewellery",
            "jewelry",
            "sunglasses",
            "scarves",
            "scarf",
            "bags",
            "bag",
            "belts",
            "hair-accessories",
        ),
    ),
    (
        "Jeans",
        ("jeans", "denim"),
    ),
    (
        "Kurtis",
        ("kurti", "kurtis"),
    ),
    (
        "Eastern Wear",
        (
            "eastern-wear",
            "eastern",
            "shalwar-kameez",
            "shalwar kameez",
            "kurta",
            "kurtas",
            "kameez",
            "unstitched",
            "fabrics",
            "fabric",
            "lawn",
        ),
    ),
    (
        "Western Wear",
        (
            "western-wear",
            "western",
            "tops",
            "topwear",
            "trousers",
            "pants",
            "shirts",
            "t-shirts",
            "tshirt",
            "hoodies",
            "sweatshirts",
            "skirts",
            "dresses",
            "jumpsuits",
            "outerwear",
            "jackets",
            "shorts",
        ),
    ),
    (
        "Footwear",
        ("footwear", "shoes", "sneakers", "sandals", "heels"),
    ),
    (
        "Abayas",
        ("abaya", "abayas"),
    ),
    (
        "Dupattas",
        ("dupatta", "dupattas"),
    ),
    (
        "Sarees",
        ("saree", "sarees"),
    ),
    (
        "Pishwas",
        ("pishwas",),
    ),
    (
        "Kids",
        (
            "kids",
            "kid",
            "boys",
            "girls",
            "toddlers",
            "children",
            "childrens",
        ),
    ),
    (
        "Men",
        (
            "men",
            "mens",
            "men's",
            "menswear",
            "male",
        ),
    ),
    (
        "Women",
        (
            "women",
            "womens",
            "women's",
            "womenswear",
            "ladies",
            "female",
        ),
    ),
]


# --------------------------------------------------
# BRANDS
# --------------------------------------------------

BRANDS = [
    {
        "brand_name": "Gul Ahmed",
        "homepage": "https://www.gulahmedshop.com",
    },
    {
        "brand_name": "Sapphire",
        "homepage": "https://pk.sapphireonline.pk",
    },
    {
        "brand_name": "Khaadi",
        "homepage": "https://pk.khaadi.com",
    },
    {
        "brand_name": "Outfitters",
        "homepage": "https://outfitters.com.pk",
    },
    {
        "brand_name": "Limelight",
        "homepage": "https://www.limelight.pk",
    },
    {
        "brand_name": "J.",
        "homepage": "https://www.junaidjamshed.com",
    },
    {
        "brand_name": "Sowears",
        "homepage": "https://sowears.net",
    },
    {
        "brand_name": "Generation",
        "homepage": "https://generation.com.pk",
    },
    {
        "brand_name": "ETHNC",
        "homepage": "https://pk.ethnc.com",
    },
    {
        "brand_name": "LAMA",
        "homepage": "https://pk.lamaretail.com",
    },
    {
        "brand_name": "Maryum & Maria",
        "homepage": "https://maryumnmaria.com",
    },
    {
        "brand_name": "Image",
        "homepage": "https://pk.image1993.com",
    },
    {
        "brand_name": "Lulusar",
        "homepage": "https://www.lulusar.com",
    },
    {
        "brand_name": "Wear Cocoon",
        "homepage": "https://www.cocoon.pk",
    },
    {
        "brand_name": "Bonanza Satrangi",
        "homepage": "https://bonanzasatrangi.com",
    },
    {
        "brand_name": "Breakout",
        "homepage": "https://breakout.com.pk",
    },
    {
        "brand_name": "Maria B.",
        "homepage": "https://mariab.pk",
    },
    {
        "brand_name": "Edenrobe",
        "homepage": "https://edenrobe.com",
    },
    {
        "brand_name": "Alkaram",
        "homepage": "https://www.alkaramstudio.com",
    },
    {
        "brand_name": "Sana Safinaz",
        "homepage": "https://www.sanasafinaz.com",
    },
    {
        "brand_name": "Beechtree",
        "homepage": "https://beechtree.pk",
    },
    {
        "brand_name": "Diners",
        "homepage": "https://diners.com.pk",
    },
    {
        "brand_name": "Amir Adnan",
        "homepage": "https://amiradnan.com",
    },
    {
        "brand_name": "The Hijab Company",
        "homepage": "https://thehijabcompany.pk",
    },
]


# --------------------------------------------------
# JSON HELPERS
# --------------------------------------------------

def now_iso():
    return datetime.now(timezone.utc).isoformat()


def read_json(path, default):
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_json(path, data):
    """Write through a temporary file to reduce partial writes."""
    temp_path = path.with_suffix(path.suffix + ".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    temp_path.replace(path)


# --------------------------------------------------
# URL HELPERS
# --------------------------------------------------

def normalise_url(url):
    """Remove fragments and trailing slashes."""
    url, _fragment = urldefrag(url)
    return url.rstrip("/")


def get_host(url):
    return (urlparse(url).hostname or "").lower().rstrip(".")


def is_internal_link(url, homepage):
    """Accept the same host and its www/non-www equivalent."""
    website_host = get_host(homepage)
    link_host = get_host(url)

    if not website_host or not link_host:
        return False

    # Normalise the common www variation.
    website_root = (
        website_host[4:]
        if website_host.startswith("www.")
        else website_host
    )

    link_root = (
        link_host[4:]
        if link_host.startswith("www.")
        else link_host
    )

    return (
        link_root == website_root
        or link_root.endswith("." + website_root)
    )


# --------------------------------------------------
# SALE AND CATEGORY HELPERS
# --------------------------------------------------

def is_sale_candidate(link_text, url):
    combined = f"{link_text} {url}".lower()

    return any(
        keyword in combined
        for keyword in SALE_KEYWORDS
    )


def likely_non_clothing(link_text, url):
    combined = f"{link_text} {url}".lower()

    return any(
        keyword in combined
        for keyword in NON_CLOTHING_KEYWORDS
    )


def classify_gender(link_text, url):
    """
    Identify a likely gender group.
    Check Women before Men because 'women' contains 'men'.
    """
    combined = f"{link_text} {url}".lower()
    combined = combined.replace("_", "-")

    # Check kids first so boys/girls are not classified as adults.
    kids_patterns = (
        r"\bkids?\b",
        r"\bboys?\b",
        r"\bgirls?\b",
        r"\btoddlers?\b",
        r"\bchildren\b",
        r"\bchildrens\b",
    )

    if any(re.search(pattern, combined) for pattern in kids_patterns):
        return "Kids"

    women_patterns = (
        r"\bwomen\b",
        r"\bwomens\b",
        r"\bladies\b",
        r"\bfemale\b",
        r"women%27s",
        r"women's",
    )

    if any(re.search(pattern, combined) for pattern in women_patterns):
        return "Women"

    men_patterns = (
        r"\bmen\b",
        r"\bmens\b",
        r"\bmale\b",
        r"men%27s",
        r"men's",
    )

    if any(re.search(pattern, combined) for pattern in men_patterns):
        return "Men"

    return "Unisex/General"


def classify_category(link_text, url, non_clothing):
    """Return a readable category for the frontend."""
    combined = f"{link_text} {url}".lower()
    combined = combined.replace("_", "-")

    if non_clothing:
        if any(
            word in combined
            for word in ("fragrance", "perfume")
        ):
            return "Fragrances"

        if any(
            word in combined
            for word in (
                "home",
                "furniture",
                "bedding",
                "bedsheets",
                "bath-linen",
            )
        ):
            return "Home & Living"

        return "Non-Clothing"

    # Specific terms first; broad categories come later.
    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if keyword in combined:
                return category

    return "General Sale"


def extract_prices(text):
    """
    Extract price values when a link's visible text includes them.
    Returns numeric PKR amounts or None when unavailable.
    """
    if not text:
        return {
            "original_price": None,
            "sale_price": None,
        }

    # Examples supported:
    # Rs.6,950.00
    # Rs 2,780
    # PKR 5,000
    # 6950.00
    price_pattern = (
        r"(?:(?:PKR|Rs\.?)\s*)?"
        r"(\d[\d,]*(?:\.\d{1,2})?)"
    )

    matches = re.findall(price_pattern, text, flags=re.IGNORECASE)

    prices = []

    for match in matches:
        try:
            amount = float(match.replace(",", ""))

            if amount > 0:
                prices.append(amount)
        except ValueError:
            continue

    original_price = None
    sale_price = None

    original_match = re.search(
        r"(?:regular|original|was)\s+price\s*:?\s*"
        r"(?:(?:PKR|Rs\.?)\s*)?"
        r"([\d,]+(?:\.\d{1,2})?)",
        text,
        flags=re.IGNORECASE,
    )

    sale_match = re.search(
        r"(?:sale|discounted|now)\s+price\s*:?\s*"
        r"(?:(?:PKR|Rs\.?)\s*)?"
        r"([\d,]+(?:\.\d{1,2})?)",
        text,
        flags=re.IGNORECASE,
    )

    try:
        if original_match:
            original_price = float(
                original_match.group(1).replace(",", "")
            )

        if sale_match:
            sale_price = float(
                sale_match.group(1).replace(",", "")
            )
    except ValueError:
        pass

    # Do not guess which price is which if labels are absent.
    if original_price is None and sale_price is None and len(prices) >= 2:
        # Only infer a pair when the text explicitly says a sale exists.
        lowered = text.lower()

        if "regular price" in lowered and "sale price" in lowered:
            original_price = max(prices)
            sale_price = min(prices)

    if (
        original_price is not None
        and sale_price is not None
        and original_price <= sale_price
    ):
        original_price = None
        sale_price = None

    return {
        "original_price": original_price,
        "sale_price": sale_price,
    }


# --------------------------------------------------
# BRAND SCANNER
# --------------------------------------------------

def outfitters_menu_sale_links():
    """Outfitters: sirf site menu ke Men/Women sale links (View All pehle)."""
    try:
        import outfitters_scraper as osc

        session = osc.create_session()
        _urls, found = osc.discover_menu_sale_collections(session)
    except Exception as exc:
        print(f"  Outfitters menu links nahi mile, purane scan wale links rakhe: {exc}")
        return []

    links = []
    for gender in ("Men", "Women"):
        for item in found.get(gender, []):
            label = item.get("label") or "Sale"
            links.append({
                "url": item["url"],
                "gender": gender,
                "category": label,
                "link_text": label,
                "sale_price": None,
                "original_price": None,
                "likely_non_clothing": False,
            })
    return links


def scan_brand(brand):
    """Scan a brand homepage for sale-related internal links."""
    brand_name = brand["brand_name"]
    homepage = brand["homepage"]

    result = {
        "brand_name": brand_name,
        "homepage": homepage,
        "status": "check_failed",
        "sale_links": [],
        "last_checked": now_iso(),
        "last_successful_scan": None,
        "error": None,
    }

    try:
        response = None
        max_attempts = 3

        for attempt in range(max_attempts):
            try:
                response = requests.get(
                    homepage,
                    headers=HEADERS,
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
                break

            except requests.HTTPError as exc:
                status_code = (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                )

                if status_code != 429 or attempt == max_attempts - 1:
                    raise

                retry_after = (
                    exc.response.headers.get("Retry-After", "")
                    if exc.response is not None
                    else ""
                )

                try:
                    wait_seconds = float(retry_after)
                    wait_seconds = max(0, min(wait_seconds, 120))
                except (TypeError, ValueError):
                    wait_seconds = min(30 * (attempt + 1), 120)

                time.sleep(wait_seconds)

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "html" not in content_type:
            result["error"] = (
                "Expected HTML, received: "
                f"{content_type or 'unknown'}"
            )
            return result

        soup = BeautifulSoup(response.text, "html.parser")
        found_links = {}

        for anchor in soup.find_all("a", href=True):
            link_text = " ".join(
                anchor.get_text(" ", strip=True).split()
            )

            href = anchor["href"].strip()

            absolute_url = normalise_url(
                urljoin(response.url, href)
            )

            parsed = urlparse(absolute_url)

            if parsed.scheme not in ("http", "https"):
                continue

            if not is_internal_link(absolute_url, response.url):
                continue

            if len(absolute_url) > 1000:
                continue

            if not is_sale_candidate(link_text, absolute_url):
                continue

            non_clothing = likely_non_clothing(
                link_text,
                absolute_url,
            )

            prices = extract_prices(link_text)

            found_links[absolute_url] = {
                "url": absolute_url,
                "link_text": (
                    link_text[:200]
                    if link_text
                    else "Sale-related link"
                ),
                "category": classify_category(
                    link_text,
                    absolute_url,
                    non_clothing,
                ),
                "gender": classify_gender(
                    link_text,
                    absolute_url,
                ),
                "likely_non_clothing": non_clothing,
                "original_price": prices["original_price"],
                "sale_price": prices["sale_price"],
            }

            if len(found_links) >= MAX_LINKS_PER_BRAND:
                break

        result["sale_links"] = sorted(
            found_links.values(),
            key=lambda item: (
                item["category"],
                item["url"],
            ),
        )

        if brand.get("brand_name") == "Outfitters":
            menu_links = outfitters_menu_sale_links()
            if menu_links:
                result["sale_links"] = menu_links

        result["status"] = (
            "sale_detected"
            if result["sale_links"]
            else "no_sale_detected"
        )

        result["last_successful_scan"] = now_iso()

    except requests.RequestException as exc:
        result["error"] = str(exc)[:500]

    except Exception as exc:
        result["error"] = (
            f"Unexpected scan error: {str(exc)[:400]}"
        )

    return result


# --------------------------------------------------
# CHANGE DETECTION
# --------------------------------------------------

def compare_results(old_brand, new_brand):
    """Record changes between two successful scans."""
    old_links = {
        item.get("url"): item
        for item in old_brand.get("sale_links", [])
        if item.get("url")
    }

    new_links = {
        item.get("url"): item
        for item in new_brand.get("sale_links", [])
        if item.get("url")
    }

    events = []
    timestamp = now_iso()
    brand_name = new_brand["brand_name"]

    for url in sorted(new_links.keys() - old_links.keys()):
        events.append({
            "timestamp": timestamp,
            "brand_name": brand_name,
            "event": "sale_link_added",
            "url": url,
            "link_text": new_links[url].get("link_text"),
        })

    for url in sorted(old_links.keys() - new_links.keys()):
        events.append({
            "timestamp": timestamp,
            "brand_name": brand_name,
            "event": "sale_link_missing",
            "url": url,
            "link_text": old_links[url].get("link_text"),
        })

    for url in sorted(old_links.keys() & new_links.keys()):
        old_item = old_links[url]
        new_item = new_links[url]

        fields_to_compare = (
            "link_text",
            "category",
            "gender",
            "likely_non_clothing",
            "original_price",
            "sale_price",
        )

        changed_fields = {
            field: {
                "old": old_item.get(field),
                "new": new_item.get(field),
            }
            for field in fields_to_compare
            if old_item.get(field) != new_item.get(field)
        }

        if changed_fields:
            events.append({
                "timestamp": timestamp,
                "brand_name": brand_name,
                "event": "sale_link_updated",
                "url": url,
                "changed_fields": changed_fields,
            })

    old_status = old_brand.get("status")
    new_status = new_brand.get("status")

    if old_status != new_status:
        events.append({
            "timestamp": timestamp,
            "brand_name": brand_name,
            "event": "status_changed",
            "old_status": old_status,
            "new_status": new_status,
        })

    return events


# --------------------------------------------------
# SCAN ALL BRANDS
# --------------------------------------------------

def scan_all_brands():
    """Scan brands and persist the results and change history."""
    print(f"\n[{now_iso()}] Starting SaleRadar scan...")

    old_data = read_json(
        RESULTS_FILE,
        {"brands": []},
    )

    if not isinstance(old_data, dict):
        old_data = {"brands": []}

    previous_brands = old_data.get("brands", [])

    if not isinstance(previous_brands, list):
        previous_brands = []

    old_brands = {
        item.get("brand_name"): item
        for item in previous_brands
        if isinstance(item, dict) and item.get("brand_name")
    }

    old_events = read_json(CHANGES_FILE, [])

    if not isinstance(old_events, list):
        old_events = []

    new_brands = []
    new_events = []

    for index, brand in enumerate(BRANDS):
        brand_name = brand["brand_name"]

        print(
            f"\n[{index + 1}/{len(BRANDS)}] "
            f"Checking {brand_name}..."
        )

        result = scan_brand(brand)
        previous = old_brands.get(brand_name)

        if result["status"] == "check_failed":
            # Preserve known links during a temporary scan failure.
            if previous:
                result["sale_links"] = previous.get(
                    "sale_links", []
                )
                result["last_successful_scan"] = previous.get(
                    "last_successful_scan"
                )

                # Support data created by the older script.
                if result["last_successful_scan"] is None:
                    result["last_successful_scan"] = previous.get(
                        "last_checked"
                    )

        elif previous:
            new_events.extend(
                compare_results(previous, result)
            )

        elif result["status"] == "sale_detected":
            new_events.append({
                "timestamp": now_iso(),
                "brand_name": brand_name,
                "event": "initial_links_discovered",
                "link_count": len(result["sale_links"]),
            })

        new_brands.append(result)

        print(f"  Status: {result['status']}")
        print(f"  Sale links: {len(result['sale_links'])}")

        if result["error"]:
            print(f"  Error: {result['error']}")

        if index < len(BRANDS) - 1:
            time.sleep(REQUEST_DELAY_SECONDS)

    output = {
        "generated_at": now_iso(),
        "total_brands": len(new_brands),
        "brands": new_brands,
    }

    all_events = (
        new_events + old_events
    )[:MAX_HISTORY_EVENTS]

    write_json(RESULTS_FILE, output)
    write_json(CHANGES_FILE, all_events)

    print("\n" + "=" * 50)
    print("SaleRadar scan finished.")
    print(f"Brands checked: {len(new_brands)}")
    print(f"Changes recorded: {len(new_events)}")
    print(f"Results saved: {RESULTS_FILE}")
    print(f"History saved: {CHANGES_FILE}")
    print("=" * 50)

    return output


# --------------------------------------------------
# DIRECT EXECUTION
# --------------------------------------------------

if __name__ == "__main__":
    scan_all_brands()
