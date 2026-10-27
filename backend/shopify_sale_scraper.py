"""Sale-collection scraper: Gul Ahmed, Generation, Limelight.

Sirf brand ke SALE collections padhta hai (poora store nahi). Ek product tabhi
save hota hai jab uska koi available variant asli discount par ho
(compare_at_price > price > 0). Doosre scrapers ko ye chhoota nahi.
"""

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

BASE_DIR = Path(__file__).resolve().parent

PRODUCTS_PER_PAGE = 250
MAX_PAGES_PER_COLLECTION = 20
REQUEST_DELAY = 1
REQUEST_TIMEOUT = 30

BRANDS = {
    "Gul Ahmed": {
        "base_url": "https://www.gulahmedshop.com",
        "collections": [
            "sale", "sale-unstitched", "sale-women", "sale-men", "sale-kids",
            "sale-ideas-pret-ready-to-wear",
            "sale-salt-western-wear-women", "sale-salt-western-wear-men",
        ],
        "output_file": "gulahmed_products.json",
    },
    "Generation": {
        "base_url": "https://generation.com.pk",
        "collections": ["annual-summer-sale"],
        "output_file": "generation_products.json",
    },
    "Limelight": {
        "base_url": "https://www.limelight.pk",
        "collections": [
            "sale", "summer-sale", "winter-sale-1",
            "women-sale", "men-sale-1", "girls-sale",
        ],
        "output_file": "limelight_products.json",
    },
    "J.": {
        "base_url": "https://www.junaidjamshed.com",
        "collections": ["sale", "sale-men", "sale-women", "sale-boys-girls"],
        "output_file": "junaidjamshed_products.json",
    },
    "Sowears": {
        "base_url": "https://www.sowears.net",
        "collections": ["11-11-sale-on-all-items", "birthday-sale", "clearance-sale"],
        "output_file": "sowears_products.json",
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
# HELPERS
# ==========================================

def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def money_to_number(value):
    if value is None or value == "":
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def get_image_url(product):
    images = product.get("images") or []
    if images and isinstance(images[0], dict):
        return images[0].get("src") or images[0].get("url")
    if images and isinstance(images[0], str):
        return images[0]
    return None


def tokens(text):
    return set(re.findall(r"[a-z]+", str(text or "").casefold()))


def tag_text(product):
    tags = product.get("tags") or ""
    if isinstance(tags, list):
        tags = " ".join(str(t) for t in tags)
    return str(tags)


# ==========================================
# CATEGORY + GENDER
# ==========================================

_SKIP_TOKENS = {
    "perfume", "fragrance", "fragrances", "attar", "mist", "sunglasses",
    "sunglass", "watch", "watches", "jewellery", "jewelry", "necklace",
    "bracelet", "earring", "earrings", "ring", "rings", "pendant", "bangle",
    "bangles", "bag", "bags", "handbag", "clutch", "wallet", "pouch", "tote",
    "belt", "socks", "sock", "bedsheet", "comforter", "duvet", "quilt",
    "cushion", "towel", "towels", "curtain", "curtains", "pillow", "mug",
    "scrunchie", "scrunchies", "hairband", "hairbands", "claw", "clip",
    "clips", "headband", "brooch", "keychain", "umbrella", "candle",
    "placemat", "placemats", "napkin", "napkins", "coaster", "coasters",
    "runner", "mat", "mats", "rug", "rugs", "apron", "aprons", "cover",
    "covers", "throw", "throws", "tablecloth", "sheet", "sheets",
    "pillowcase", "pillowcases", "blanket", "blankets", "basket",
}
_MULTI_TOKENS = {"suit", "suits", "set", "sets", "coord", "coords",
                 "ensemble", "ensembles", "duo"}
_BOTTOM_TOKENS = {
    "trouser", "trousers", "pant", "pants", "bottom", "bottoms", "palazzo",
    "culottes", "cigarette", "jogger", "joggers", "leggings", "tights",
    "capri", "capris", "pajama", "pyjama",
}
_TOP_TOKENS = {"kurta", "kurtas", "kurti", "kurtis", "shirt", "shirts",
               "top", "tops", "kameez"}
_SKIP_PHRASES = ("bed sheet", "bed cover", "hair accessor", "table cloth",
                 "table runner", "home textile")
_FOOTWEAR_TOKENS = {
    "sandal", "sandals", "heel", "heels", "slide", "slides", "pump", "pumps",
    "loafer", "loafers", "mule", "mules", "slipper", "slippers", "shoe",
    "shoes", "sneaker", "sneakers", "khussa", "khussas", "kolhapuri",
    "flats", "moccasin", "moccasins", "peshawari", "chappal", "chappals",
    "footwear", "wedges", "wedge", "stilettos",
}
_RTW_TOKENS = {
    "suit", "suits", "kurta", "kurtas", "kurti", "kurtis", "coord", "coords",
    "ensemble", "ensembles", "set", "sets", "pret", "rtw", "anarkali",
    "kameez", "shalwar", "koti", "kotis", "lehenga", "sharara", "gharara",
    "farshi", "abaya", "kaftan", "saree", "sari", "duo", "peplum", "frock",
    "angrakha", "tunic", "shrug", "cape", "waistcoat",
}
_RTW_PRODUCT_TYPES = ("rtw", "pret", "girls", "eastern", "co-ord", "coord")
_KIDS = {"kids", "kid", "boys", "boy", "girls", "girl", "toddler",
         "toddlers", "junior", "infant", "baby", "teen", "teens"}
_WOMEN = {"women", "womens", "woman", "ladies", "lady", "female"}
_MEN = {"men", "mens", "man", "male", "gents", "gentlemen"}


def _classify_core(title, product_type="", tags="", brand=""):
    """Raw category (category_rules.py ke naamon mein) ya None (skip)."""
    ptoks = tokens(product_type)
    text = f"{title} {product_type}".casefold().replace("co-ord", "coord")
    text = text.replace("co ord", "coord")
    toks = tokens(text)

    if "home" in ptoks:
        return None
    if toks & _SKIP_TOKENS or any(p in text for p in _SKIP_PHRASES):
        return None
    if toks & _FOOTWEAR_TOKENS:
        return "Footwear"

    ptype = str(product_type or "").casefold()
    if "unstitched" in toks or "fabric" in ptoks or "fabrics" in ptoks:
        return "Unstitched"

    if ("dress" in toks and not toks & {"shirt", "shirts"}) or toks & {"dresses", "gown", "maxi"}:
        return "Dresses"

    # Gul Ahmed "Men" suits / Limelight men "Wash & Wear" = suit length (kapra)
    if ptype == "men" and ("wash" in toks or "dobby" in toks or "wear" in toks):
        return "Unstitched"
    if ptype == "men" and "suit" in toks and str(brand).casefold() == "limelight":
        return "Unstitched"

    if toks & _MULTI_TOKENS or "piece" in toks:
        return "Ready To Wear"
    if toks & _BOTTOM_TOKENS and not toks & _TOP_TOKENS:
        return "Trousers"
    if toks & _RTW_TOKENS:
        return "Ready To Wear"

    if "t-shirt" in text or "tshirt" in toks or "tee" in toks or "tees" in toks:
        return "T-Shirts"
    if toks & {"jeans", "jean", "jeggings"}:
        return "Jeans"
    if toks & {"trouser", "trousers", "pant", "pants", "bottom", "bottoms",
               "palazzo", "culottes", "cigarette", "jogger", "joggers",
               "leggings", "tights", "capri", "capris", "pajama", "pyjama"}:
        return "Trousers"
    if toks & {"short", "shorts"}:
        return "Shorts"
    if toks & {"skirt", "skirts"}:
        return "Skirts"
    if toks & {"hoodie", "hoodies", "sweatshirt", "sweatshirts"}:
        return "Hoodies"
    if toks & {"jacket", "jackets", "coat", "blazer", "blazers"}:
        return "Jackets"
    if toks & {"sweater", "cardigan", "pullover", "knitwear", "poncho"}:
        return "Sweaters"
    if toks & {"shirt", "shirts", "top", "tops", "blouse", "polo", "kurtis"}:
        return "Shirts"

    if "denim" in toks:
        return "Jeans"
    if any(h in ptype for h in _RTW_PRODUCT_TYPES):
        return "Ready To Wear"
    return None


_HOME_TOKENS = {
    "bedsheet", "comforter", "duvet", "quilt", "cushion", "towel", "towels",
    "curtain", "curtains", "pillow", "pillowcase", "pillowcases", "mug",
    "candle", "placemat", "placemats", "napkin", "napkins", "coaster",
    "coasters", "runner", "mat", "mats", "rug", "rugs", "apron", "aprons",
    "cover", "covers", "throw", "throws", "tablecloth", "sheet", "sheets",
    "blanket", "blankets", "basket",
}
_HOME_PHRASES = ("bed sheet", "bed cover", "table cloth", "table runner", "home textile")
_FRAGRANCE_TOKENS = {
    "perfume", "fragrance", "fragrances", "attar", "mist", "cologne", "deodorant",
}
_BAG_TOKENS = {"bag", "bags", "handbag", "handbags", "clutch", "tote", "backpack", "purse"}
_INNERWEAR_TOKENS = {"boxer", "boxers", "brief", "briefs", "sock", "socks", "undershirt"}
_ACCESSORY_TOKENS = {
    "sunglasses", "sunglass", "watch", "watches", "jewellery", "jewelry",
    "necklace", "bracelet", "earring", "earrings", "pendant", "bangle",
    "bangles", "wallet", "pouch", "belt", "scrunchie", "scrunchies",
    "hairband", "hairbands", "headband", "brooch", "keychain", "umbrella",
    "shawl", "shawls", "scarf", "scarves", "stole", "muffler", "claw", "clip", "clips",
}


def _is_home(title, product_type=""):
    """Ghar ka saaman (bedsheet wagera): site se discard hota hai."""
    text = f"{title} {product_type}".casefold()
    toks = tokens(text)
    return (
        "home" in tokens(product_type)
        or bool(toks & _HOME_TOKENS)
        or any(p in text for p in _HOME_PHRASES)
    )


def classify(title, product_type="", tags="", brand=""):
    """Pehle purana rule; wo kuch na de to naye (kapde, bags, accessories, perfume) rules."""
    result = _classify_core(title, product_type, tags, brand)
    if result is not None:
        return result

    ptoks = tokens(product_type)
    text = f"{title} {product_type}".casefold()
    toks = tokens(text)
    if isinstance(tags, (list, tuple)):
        tags = " ".join(str(t) for t in tags)
    tag_low = str(tags or "").casefold()
    tag_toks = tokens(tag_low)
    ptype = str(product_type or "").casefold().strip()

    if "unstitched" in toks or "fabric" in ptoks or "fabrics" in ptoks:
        return "Unstitched"
    if _is_home(title, product_type):
        return None
    if toks & _FRAGRANCE_TOKENS:
        return "Fragrances"

    # kapde jo purane rule se reh gaye (spelling ki ghaltiyan bhi)
    if toks & {"chino", "chinos", "legging", "ttouser", "churidar"}:
        return "Trousers"
    if toks & {"skrit", "skirt", "skirts"}:
        return "Skirts"
    if (
        "swearshirt" in toks
        or {"sweat", "crew"} <= toks
        or "hooded" in toks
        or "hoodies" in tag_toks
    ):
        return "Hoodies"
    if "shacket" in toks:
        return "Jackets"
    if "vest" in toks:
        return "Sweaters" if toks & {"knit", "knitted"} else "Jackets"
    if "knitted" in toks and "zipper" in toks:
        return "Sweaters"
    if toks & {"sando", "tanktop", "tank"}:
        return "T-Shirts"

    if toks & _INNERWEAR_TOKENS:
        return "Innerwear"
    if toks & _BAG_TOKENS:
        return "Bags"
    if ptype == "accessories" or toks & _ACCESSORY_TOKENS:
        return "Accessories"

    if tag_toks & {"trouser", "trousers"}:
        return "Trousers"
    if "t-shirt" in tag_low or "tshirt" in tag_toks:
        return "T-Shirts"
    if "2 piece" in tag_low or "3 piece" in tag_low:
        return "Ready To Wear"
    return None


def detect_gender(title, product_type="", tags="", collection="", default="Women"):
    for source in (product_type, tags, title, collection):
        toks = tokens(source)
        if toks & _KIDS:
            return "Kids"
        if toks & _WOMEN:
            return "Women"
        if toks & _MEN:
            return "Men"
        if "unisex" in toks:
            return "Unisex"
    return default


# ==========================================
# FETCH
# ==========================================

def fetch_collection(brand, base_url, handle):
    """Collection ke saare products. 404 -> None (collection maujood nahi)."""
    url = f"{base_url.rstrip('/')}/collections/{handle}/products.json"
    found = []

    for page in range(1, MAX_PAGES_PER_COLLECTION + 1):
        response = None
        try:
            for attempt in range(4):
                response = session.get(
                    url,
                    params={"limit": PRODUCTS_PER_PAGE, "page": page},
                    timeout=REQUEST_TIMEOUT,
                )
                if response.status_code != 429:
                    break
                wait = 15 * (attempt + 1)
                print(f"{brand}: 429 mila, {wait}s ruk raha hoon...")
                time.sleep(wait)

            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            raise RuntimeError(f"{brand}/{handle}: fetch failed: {error}") from error

        batch = data.get("products") if isinstance(data, dict) else None
        if not isinstance(batch, list):
            raise RuntimeError(f"{brand}/{handle}: unexpected response format")
        if not batch:
            break

        found.extend(batch)
        print(f"{brand}/{handle}: page {page}, {len(batch)} products")

        if len(batch) < PRODUCTS_PER_PAGE:
            break
        time.sleep(REQUEST_DELAY)

    return found


COLLECTION_PAGE_COUNTS = {}


def fetch_brand_products(brand, config):
    """Brand ke saare sale collections, id se dedupe. (product, collection) list."""
    merged = {}
    reachable = 0
    page_counts = {}

    for handle in config["collections"]:
        products = fetch_collection(brand, config["base_url"], handle)
        if products is None:
            print(f"{brand}: collection '{handle}' nahi mili, chhod di.")
            continue
        reachable += 1
        page_counts[handle] = len(products)
        for product in products:
            pid = product.get("id")
            if pid is None or str(pid) in merged:
                continue
            merged[str(pid)] = (product, handle)
        time.sleep(REQUEST_DELAY)

    if not reachable:
        raise RuntimeError(f"{brand}: koi sale collection nahi mili")
    COLLECTION_PAGE_COUNTS[brand] = page_counts
    return list(merged.values())


# ==========================================
# NORMALIZE
# ==========================================

from shopify_scraper import build_sizes  # noqa: E402


def normalize_product(product, brand, config, collection=""):
    title = (product.get("title") or "").strip()
    product_type = (product.get("product_type") or "").strip()
    if not title:
        return None

    tags = tag_text(product)
    category = classify(title, product_type, tags, brand)
    if not category:
        return None

    discounted = []
    for variant in product.get("variants") or []:
        if variant.get("available") is not True:
            continue
        price = money_to_number(variant.get("price"))
        original = money_to_number(variant.get("compare_at_price"))
        if price is None or original is None:
            continue
        if price <= 0 or original <= price:
            continue
        discounted.append({
            "price": price,
            "original_price": original,
            "discount_percentage": round((original - price) / original * 100, 2),
            "selected_variant": (
                variant.get("public_title") or variant.get("title") or "Default"
            ),
        })

    if not discounted:
        return None

    cheapest = min(discounted, key=lambda v: v["price"])
    handle = product.get("handle") or ""
    product_url = urljoin(f"{config['base_url'].rstrip('/')}/", f"products/{handle}")

    return {
        "id": str(product.get("id") or handle),
        "brand": brand,
        "title": title,
        "product_type": product_type,
        "category": category,
        "gender": detect_gender(title, product_type, tags, collection),
        "product_url": product_url,
        "image_url": get_image_url(product),
        "currency": "PKR",
        "price": cheapest["price"],
        "original_price": cheapest["original_price"],
        "discount_percentage": cheapest["discount_percentage"],
        "available_discounted_variants": len(discounted),
        "selected_variant": cheapest["selected_variant"],
        "sizes": build_sizes(product),
        "last_checked": current_timestamp(),
    }


# ==========================================
# SAVE
# ==========================================

# ==========================================
# COVERAGE: official site vs SaleRadar
# ==========================================

COVERAGE_LOOKUP_LIMIT = 40


def _coverage_slug(brand):
    import re as _re_cov
    return _re_cov.sub(r"[^a-z0-9]+", "", brand.lower())


def _coverage_status(product, brand, handle):
    # Wahi rule jo normalize_product mein hai, bas wajah bhi batata hai.
    title = (product.get("title") or "").strip()
    product_type = (product.get("product_type") or "").strip()
    if not title:
        return "invalid", None, None
    tags = tag_text(product)
    category = classify(title, product_type, tags, brand)
    gender = detect_gender(title, product_type, tags, handle)
    if not category:
        if _is_home(title, product_type):
            return "discarded_home", None, gender
        return "no_category", None, gender
    available = [v for v in (product.get("variants") or []) if v.get("available") is True]
    if not available:
        return "sold_out", category, gender
    for variant in available:
        price = money_to_number(variant.get("price"))
        original = money_to_number(variant.get("compare_at_price"))
        if price is not None and original is not None and price > 0 and original > price:
            return "sale", category, gender
    return "not_discounted", category, gender


def _coverage_lookup(config, url):
    # Jo product ab sale collections ke feed mein nahi, uska asli haal dekho.
    handle = url.rstrip("/").split("/")[-1].split("?")[0]
    api = f"{config['base_url'].rstrip('/')}/products/{handle}.js"
    try:
        response = session.get(api, timeout=REQUEST_TIMEOUT)
    except requests.RequestException:
        return "lookup_failed"
    if response.status_code == 404:
        return "deleted_by_brand"
    if response.status_code != 200:
        return "lookup_failed"
    try:
        data = response.json()
    except ValueError:
        return "lookup_failed"
    if not any(v.get("available") is True for v in (data.get("variants") or [])):
        return "sold_out"
    return "left_sale_collections"


def build_and_save_coverage(brand, config, raw):
    previous = {}
    try:
        old = json.loads((BASE_DIR / config["output_file"]).read_text(encoding="utf-8"))
        for item in old.get("products") or []:
            previous[str(item.get("id"))] = item
    except (OSError, ValueError, AttributeError):
        previous = {}

    by_status, by_gender, by_category = {}, {}, {}
    by_collection = {}
    raw_status, sale_ids = {}, set()
    discarded = []

    for product, handle in raw:
        pid = str(product.get("id"))
        status, category, gender = _coverage_status(product, brand, handle)
        raw_status[pid] = status
        if status == "discarded_home":
            discarded.append({
                "title": product.get("title"),
                "url": f"{config['base_url'].rstrip('/')}/products/{product.get('handle') or handle}",
            })
        by_status[status] = by_status.get(status, 0) + 1
        col = by_collection.setdefault(str(handle), {"total": 0, "ours": 0, "sold_out": 0, "home": 0})
        col["total"] += 1
        if status == "sale":
            col["ours"] += 1
        elif status == "sold_out":
            col["sold_out"] += 1
        elif status == "discarded_home":
            col["home"] += 1
        if category:
            for bucket, key in ((by_gender, gender), (by_category, f"{gender} / {category}")):
                row = bucket.setdefault(key, {"official": 0, "ours": 0})
                row["official"] += 1
                if status == "sale":
                    row["ours"] += 1
        if status == "sale":
            sale_ids.add(pid)

    dropped, lookups = [], 0
    for pid, item in previous.items():
        if pid in sale_ids:
            continue
        url = item.get("product_url") or ""
        reason = raw_status.get(pid)
        if reason is None:
            if url and lookups < COVERAGE_LOOKUP_LIMIT:
                lookups += 1
                reason = _coverage_lookup(config, url)
                time.sleep(0.5)
            else:
                reason = "not_in_sale_collections"
        dropped.append({"title": item.get("title"), "url": url, "reason": reason})

    report = {
        "brand": brand,
        "generated_at": current_timestamp(),
        "collections": config["collections"],
        "official_total": len(raw),
        "ours_total": len(sale_ids),
        "by_status": by_status,
        "by_gender": by_gender,
        "by_category": by_category,
        "previous_total": len(previous),
        "new_count": len(sale_ids - set(previous)),
        "dropped": dropped,
        "by_collection": by_collection,
        "main_collection": config["collections"][0],
        "page_counts": dict(COLLECTION_PAGE_COUNTS.get(brand, {})),
        "base_url": config["base_url"],
        "discarded_home": {"count": len(discarded), "items": discarded[:3000]},
    }

    target = BASE_DIR / f"coverage_{_coverage_slug(brand)}.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
    return report


def scrape_brand(brand, config):
    output_file = BASE_DIR / config["output_file"]

    print("\n" + "=" * 50)
    print(f"SALE SCAN: {brand}")
    print("=" * 50)

    try:
        raw = fetch_brand_products(brand, config)
    except RuntimeError as error:
        print(f"ERROR: {error}")
        print("Existing JSON file has not been changed.")
        return False

    if not raw:
        print("No products returned. Keeping existing JSON file.")
        return False

    saved = []
    skipped = 0
    for product, handle in raw:
        try:
            item = normalize_product(product, brand, config, handle)
        except (TypeError, ValueError, KeyError) as error:
            item = None
            print(f"Skipped invalid product: {error}")
        if item:
            saved.append(item)
        else:
            skipped += 1

    saved.sort(key=lambda item: item["price"])

    try:
        build_and_save_coverage(brand, config, raw)
    except Exception as error:  # coverage fail ho to scraper na ruke
        print(f"Coverage check fail hua (scraper par asar nahi): {error}")

    counts = {}
    for item in saved:
        key = (item["category"], item["gender"])
        counts[key] = counts.get(key, 0) + 1
    for (cat, gender), n in sorted(counts.items()):
        print(f"  {n:4d}  {cat} / {gender}")

    output = {
        "brand": brand,
        "collection_url": f"{config['base_url'].rstrip('/')}/collections/{config['collections'][0]}",
        "generated_at": current_timestamp(),
        "products_inspected": len(raw),
        "products_saved": len(saved),
        "products_skipped": skipped,
        "products": saved,
    }

    tmp = output_file.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(output_file)
    except OSError as error:
        print(f"Could not save {output_file.name}: {error}")
        if tmp.exists():
            tmp.unlink()
        return False

    print(f"Products inspected: {len(raw)}")
    print(f"Discounted products saved: {len(saved)}")
    print(f"Products skipped: {skipped}")
    print(f"Output: {output_file}")
    return True


def main():
    print("=" * 50)
    print("SALES RADAR - SALE COLLECTION SCANNER")
    print("=" * 50)

    ok = failed = 0
    for brand, config in BRANDS.items():
        if scrape_brand(brand, config):
            ok += 1
        else:
            failed += 1
        time.sleep(REQUEST_DELAY)

    print(f"\nSuccessful brands: {ok}")
    print(f"Failed brands: {failed}")
    return 0 if ok else 1


# ==========================================
# CATEGORY OVERRIDES (galat nateeje theek karne ke liye)
# ==========================================
_classify_before_overrides = classify

_PERFUME_WORDS = re.compile(
    r"perfume|fragrance|attar|cologne|deodorant|body mist|room mist|hair mist", re.I
)


def classify(title, product_type="", tags="", brand=""):
    result = _classify_before_overrides(title, product_type, tags, brand)
    text = f"{title} {product_type}"
    if re.search(r"\bhijabs?\b", text, re.I):
        return "Modest Wear"
    if result == "Dresses" and re.search(r"\b(pants?|trousers?|jeans|chinos)\b", str(title), re.I):
        return "Trousers"
    if (
        result == "Ready To Wear"
        and re.search(r"\b(frocks?|pishwas|anarkali|jump ?suit|jumpsuit)\b", str(title), re.I)
        and not re.search(r"co[- ]?ords?|\bsets?\b|kaftan", str(title), re.I)
    ):
        return "Dresses"
    if str(brand or "").strip().lower() == "sowears":
        low = text.casefold()
        if result in ("Accessories", "Fragrances") and re.search(r"\bdress(es)?\b", low):
            return "Dresses"
        if result == "Fragrances" and not _PERFUME_WORDS.search(low):
            return "Accessories"
        if (
            result == "Ready To Wear"
            and re.search(r"\bskirts?\b", low)
            and not re.search(r"co[- ]?ords?|\bsets?\b", str(title).casefold())
        ):
            return "Skirts"
    return result


# Sizes agar sab "1 to 2 Years" / "0-3 Months" jaise hon to product Kids ka hai.
_normalize_before_kids = normalize_product

_KIDS_SIZE = re.compile(
    r"\b\d+\s*(?:to|-)\s*\d+\s*(?:years?|yrs?|months?|mths?)\b|\b\d+\s*(?:years?|yrs?|months?|mths?)\b",
    re.I,
)


def normalize_product(product, brand, config, collection=""):
    item = _normalize_before_kids(product, brand, config, collection)
    if item and item.get("gender") != "Kids":
        labels = [
            str(entry.get("size") or "")
            for entry in (item.get("sizes") or [])
            if isinstance(entry, dict)
        ]
        if labels and all(_KIDS_SIZE.search(label) for label in labels):
            item["gender"] = "Kids"
    return item


if __name__ == "__main__":
    raise SystemExit(main())
