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
    "Bonanza Satrangi": {
        "base_url": "https://bonanzasatrangi.com",
        "collections": ["sale-26"],
        "output_file": "bonanza_satrangi_products.json",
    },
    "Breakout": {
        "base_url": "https://breakout.com.pk",
        "collections": ["sale", "flat-30"],
        "output_file": "breakout_products.json",
    },
    "Maria B.": {
        "base_url": "https://mariab.pk",
        "collections": ["sale-view-all", "all-sale"],
        "output_file": "mariab_products.json",
    },
    "Edenrobe": {
        "base_url": "https://edenrobe.com",
        "collections": ["sale"],
        "output_file": "edenrobe_products.json",
    },
    "Alkaram": {
        "base_url": "https://www.alkaramstudio.com",
        "collections": ["sale"],
        "output_file": "alkaram_products.json",
    },
    "Sana Safinaz": {
        "base_url": "https://www.sanasafinaz.com",
        "collections": ["sale"],
        "output_file": "sanasafinaz_products.json",
    },
    "Beechtree": {
        "base_url": "https://beechtree.pk",
        "collections": ["summer-sale", "flat-50-off", "kids-sale"],
        "output_file": "beechtree_products.json",
    },
    "Diners": {
        "base_url": "https://diners.com.pk",
        "collections": ["winter-clearance-sale"],
        "output_file": "diners_products.json",
    },
    "Amir Adnan": {
        "base_url": "https://amiradnan.com",
        "collections": ["sale", "clearance-sale", "green-tag-sale", "bundle-sale"],
        "output_file": "amiradnan_products.json",
    },
    "The Hijab Company": {
        "base_url": "https://thehijabcompany.pk",
        "collections": ["on-sale"],
        "output_file": "thehijabcompany_products.json",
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
    text = text.replace("un stitched", "unstitched")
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
            _note_unclassified(brand, product, config)

    _flush_alerts(brand)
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


# ==========================================
# NAYE BRANDS (Bonanza Satrangi, Breakout, Maria B., Edenrobe, Alkaram)
# + perfume ka gender + "category samajh nahi aayi" alerts
# ==========================================
NEW_BRANDS = {"bonanza satrangi", "breakout", "maria b.", "edenrobe", "alkaram"}

_ALERTS = {}  # brand -> [line, ...]; scrape_brand ke baad print hoti hain


def _is_new_brand(brand):
    return str(brand or "").strip().lower() in NEW_BRANDS


def _tags_string(tags):
    if isinstance(tags, (list, tuple)):
        return " ".join(str(t) for t in tags)
    return str(tags or "")


_NECKTIE = re.compile(r"\b(neck ?ties?|bow ?ties?)\b", re.I)
_DROP_TYPE_TOKENS = {
    "cap", "caps", "beanie", "beanies", "glove", "gloves", "charm", "charms",
    "tie", "ties", "necktie", "neckties", "beauty", "makeup", "cosmetics",
}
_DROP_TITLE_TOKENS = {"beanie", "beanies", "glove", "gloves"}
_DROP_TAG_TOKENS = {"beauty", "makeup", "cosmetics"}


def _is_intentional_drop(title, product_type="", tags=""):
    """Jo cheezein jaan-boojh kar nahi rakhni (caps, gloves, charms, ties, beauty)."""
    ptoks = tokens(product_type)
    if ptoks & _DROP_TYPE_TOKENS:
        return True
    if tokens(title) & _DROP_TITLE_TOKENS or _NECKTIE.search(str(title or "")):
        return True
    return bool(tokens(_tags_string(tags)) & _DROP_TAG_TOKENS)


_classify_before_new_brands = classify


def classify(title, product_type="", tags="", brand=""):
    if not _is_new_brand(brand):
        return _classify_before_new_brands(title, product_type, tags, brand)

    brand_key = str(brand).strip().lower()
    if _is_intentional_drop(title, product_type, tags):
        return None

    ptoks = tokens(product_type)
    ttoks = tokens(title)
    if (ptoks | ttoks) & {"abaya", "abayas", "burqa", "jilbab"}:
        return "Modest Wear"
    if "rts" in ttoks or "rts" in ptoks:  # Alkaram RTS = ready to stitch = kapra
        return "Unstitched"
    if brand_key == "maria b." and {"luxury", "formals"} <= ptoks:
        return "Luxury Wear"

    result = _classify_before_new_brands(title, product_type, tags, brand)
    if result is None and "jumper" in ttoks:
        return "Sweaters"
    return result


# ---------- perfume ka gender ----------
_GENDER_MEN = {"men", "mens", "man", "male", "gents", "gentlemen", "him"}
_GENDER_WOMEN = {"women", "womens", "woman", "ladies", "lady", "female", "her"}
_GENDER_FIELD = re.compile(
    r"\bgender\b\s*[:\-–]?\s*"
    r"(unisex|men|women|male|female|for\s+him|for\s+her|for\s+men|for\s+women|him|her|ladies|gents)\b",
    re.I,
)
MAX_PAGE_LOOKUPS = 40


def _gender_from_words(text):
    toks = tokens(text)
    found = set()
    if toks & _GENDER_MEN:
        found.add("Men")
    if toks & _GENDER_WOMEN:
        found.add("Women")
    if "unisex" in toks:
        found.add("Unisex")
    if "Unisex" in found or len(found) > 1:
        return "Unisex"
    return next(iter(found), None)


def _plain_text(html):
    import html as _html
    return _html.unescape(re.sub(r"<[^>]+>", " ", str(html or "")))


def _gender_from_field(html):
    match = _GENDER_FIELD.search(_plain_text(html))
    return _gender_from_words(match.group(1)) if match else None


_page_lookups = {"count": 0}


def _gender_from_page(url):
    if not url or _page_lookups["count"] >= MAX_PAGE_LOOKUPS:
        return None
    _page_lookups["count"] += 1
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT, headers={"Accept": "text/html"})
        time.sleep(1)
        if response.status_code != 200:
            return None
        return _gender_from_field(response.text)
    except requests.RequestException:
        return None


def fragrance_gender(product, product_url="", use_page=False):
    """(gender, source). Pehle tags, phir description ki 'Gender:' line, phir product page."""
    found = _gender_from_words(_tags_string(product.get("tags")))
    if found:
        return found, "tags"
    found = _gender_from_field(product.get("body_html"))
    if found:
        return found, "description"
    if use_page:
        found = _gender_from_page(product_url)
        if found:
            return found, "page"
    return None, "none"


def _add_alert(brand, line):
    _ALERTS.setdefault(brand, []).append(line)


_normalize_before_fragrance = normalize_product

_VENDOR_GENDER_FALLBACK = True


def normalize_product(product, brand, config, collection=""):
    item = _normalize_before_fragrance(product, brand, config, collection)
    if not item:
        return item

    new_brand = _is_new_brand(brand)

    # Bonanza jaise brands: tags/title mein gender nahi, vendor mein hota hai ("Summer '26 Women Pret")
    if new_brand and item.get("gender") == "Women":
        direct = detect_gender(
            item["title"], item["product_type"], tag_text(product), collection, default=None
        )
        if direct is None:
            by_vendor = detect_gender(str(product.get("vendor") or ""), default=None)
            if by_vendor:
                item["gender"] = by_vendor

    if item.get("category") == "Fragrances" and item.get("gender") != "Kids":
        gender, source = fragrance_gender(product, item["product_url"], use_page=new_brand)
        if gender:
            item["gender"] = gender
        elif new_brand:
            item["gender"] = "Unisex"  # Men aur Women dono mein dikhega
            _add_alert(
                brand,
                f'[ALERT] {brand}: perfume ka gender nahi mila, dono mein daal diya: '
                f'"{item["title"]}" -> {item["product_url"]}',
            )
    return item


# ---------- "category samajh nahi aayi" ----------
MAX_ALERTS_PER_BRAND = 15


def _has_live_discount(product):
    for variant in product.get("variants") or []:
        if variant.get("available") is not True:
            continue
        price = money_to_number(variant.get("price"))
        original = money_to_number(variant.get("compare_at_price"))
        if price and original and original > price:
            return True
    return False


def _note_unclassified(brand, product, config):
    title = (product.get("title") or "").strip()
    product_type = (product.get("product_type") or "").strip()
    if not title or not _has_live_discount(product):
        return
    tags = tag_text(product)
    if _is_intentional_drop(title, product_type, tags) or _is_home(title, product_type):
        return
    if classify(title, product_type, tags, brand):
        return
    url = urljoin(f"{config['base_url'].rstrip('/')}/", f"products/{product.get('handle') or ''}")
    _ALERTS.setdefault(brand, []).append(("unclassified", title, product_type, url))


def _flush_alerts(brand):
    """Is brand ke alerts print karo; runner '[ALERT] ' wali lines Slack ko bhejta hai."""
    items = _ALERTS.pop(brand, [])
    plain = [i for i in items if isinstance(i, str)]
    unclassified = [i for i in items if isinstance(i, tuple)]

    for line in plain[:MAX_ALERTS_PER_BRAND]:
        print(line)
    if len(plain) > MAX_ALERTS_PER_BRAND:
        print(f"[ALERT] {brand}: perfume gender ke {len(plain) - MAX_ALERTS_PER_BRAND} aur alerts (log dekho)")

    if not unclassified:
        return
    if _is_new_brand(brand):
        for _tag, title, ptype, url in unclassified[:MAX_ALERTS_PER_BRAND]:
            print(f'[ALERT] {brand}: category samajh nahi aayi: "{title}" (type: {ptype or "-"}) -> {url}')
        if len(unclassified) > MAX_ALERTS_PER_BRAND:
            print(f"[ALERT] {brand}: aur {len(unclassified) - MAX_ALERTS_PER_BRAND} products ki category samajh nahi aayi (log dekho)")
    else:
        _tag, title, _ptype, url = unclassified[0]
        print(
            f'[ALERT] {brand}: {len(unclassified)} products ki category samajh nahi aayi, '
            f'misaal: "{title}" -> {url}'
        )

# ==========================================
# 5 NAYE BRANDS: Sana Safinaz, Beechtree, Diners, Amir Adnan, The Hijab Company
# Har product ki category aur gender uske apne data (type, vendor, tags, description) se
# tay hoti hai. Jo samajh na aaye uska [ALERT] (title + URL) Slack par jata hai.
# ==========================================
NS_BRANDS = {"sana safinaz", "beechtree", "diners", "amir adnan", "the hijab company"}
_NS_DROP = "drop"  # jaan-boojh kar nahi rakhna
_NS_CTX = {"decision": None}


def _is_ns_brand(brand):
    return str(brand or "").strip().lower() in NS_BRANDS


def _ns_tags(product):
    raw = product.get("tags") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    return [str(t).strip().lower() for t in raw if str(t).strip()]


def _ns_body(product):
    return re.sub(r"\s+", " ", _plain_text(product.get("body_html"))).strip()


def _ns_title(product):
    # Amir Adnan ka rang "Tap Shoe" hai (PV Tap Shoe ... Kameez Shalwar); juta nahi.
    return re.sub(r"\btap shoe\b", "tap", str(product.get("title") or ""), flags=re.I).strip()


_NS_DROP_TITLE = re.compile(
    r"\bcaps?\b(?!\s*[- ]?\s*sleeves?)|\bneck ?ties?\b|\bbow ?ties?\b"
    r"|\bties?\b(?!\s*[- ]?\s*(?:dye|dyed|up|back|front|waist))"
    r"|\bbeanies?\b|\bgloves?\b|\bshoe ?horn\b|\bcare wax\b",
    re.I,
)
_NS_GARMENT = re.compile(
    r"\b(shirts?|kurta|kurtas|kurti|kurtis|kameez|qameez|shalwar|salwar|trousers?|culottes?|cullotes?"
    r"|bottoms?|pants?|dupatta|jacket|tops?|tunic|frock|dress|skirt|palazzo|sharara|gharara)\b"
)


def _ns_field(text, name):
    """Description ki 'Cut: Culotte Slip: ...' jaisi line se ek field."""
    match = re.search(
        name + r":\s*(.*?)(?=\s+(?:Description|Color|Fabric|Cut|Slip|Dupatta|Trouser)\s*:|$)",
        text, re.I,
    )
    return match.group(1).strip() if match else ""


def _ns_included(value):
    low = str(value or "").lower()
    return "included" in low and "not included" not in low


def _ns_shoe_type(low, gender):
    if gender == "Men":
        for cat, pat in (("Slides", r"\bslides?\b|\bslippers?\b"), ("Sandals", r"\bsandals?\b|peshawari|chappal"),
                         ("Sneakers", r"sneakers?"), ("Boots", r"\bboots?\b")):
            if re.search(pat, low):
                return cat
        return "Footwear"
    if gender == "Kids":
        return "Sandals" if re.search(r"sandal|slide", low) else "Footwear"
    for cat, pat in (("Slingback", r"slingback"), ("Slides", r"\bslides?\b|\bslippers?\b"),
                     ("Sandals", r"\bsandals?\b|peshawari|chappal"), ("Pumps", r"\bpumps?\b"),
                     ("Wedges", r"\bwedges?\b"), ("Stilettos", r"stiletto"), ("Boots", r"\bboots?\b"),
                     ("Kitten Heels", r"kitten")):
        if re.search(pat, low):
            return cat
    return "Footwear"


def _ns_rtw(rtw_type):
    return {"category": "Ready To Wear", "rtw_type": rtw_type}


def _ns_by_title(low, gender):
    """Women/Kids ke title se: piece count, phir akeli cheez. Samajh na aaye to None."""
    kids = gender == "Kids"
    match = re.search(r"\b(\d)\s*[- ]?\s*(?:pieces?|pcs?)\b", low)
    count = int(match.group(1)) if match else 0
    parts_based = False
    if not count:
        text = re.sub(r"^stitched\s+", "", low)
        parts = [p for p in re.split(r"\+|&|,|\bwith\b|\band\b", text) if _NS_GARMENT.search(p)]
        if len(parts) >= 2:
            count, parts_based = len(parts), True
    if count >= 2:
        if kids:
            return {"category": "Suits"}
        if count == 2:
            has_shalwar = re.search(r"\b(shalwar|salwar)\b", low)
            return _ns_rtw("Suits" if parts_based and has_shalwar else "2 Piece Suits")
        return _ns_rtw("3 Piece Suits" if count == 3 else "4 Piece Suits")

    if re.search(r"\bco[- ]?ords?\b|\bsets?\b", low):
        return {"category": "Suits"} if kids else _ns_rtw("Co-ords & Sets")
    if re.search(r"\bsuits?\b", low):
        return {"category": "Suits"} if kids else _ns_rtw("Suits")
    if re.search(r"\bkaftans?\b", low) and not kids:
        return _ns_rtw("Kaftans")
    if re.search(r"\b(dress|dresses|frocks?|gowns?|maxi|jumpsuit)\b", low):
        return {"category": "Dresses"}
    if re.search(r"\bskirts?\b", low):
        return {"category": "Skirts"}
    if re.search(r"\b(pants?|slacks?)\b", low):
        return {"category": "Trousers" if kids else "Pants"}
    if re.search(r"\b(culottes?|cullotes?)\b", low):
        return {"category": "Trousers" if kids else "Culottes"}
    if re.search(r"\b(shalwar|salwar)\b", low):
        return {"category": "Shalwar"}
    if re.search(r"\b(trousers?|bottoms?|tights?|leggings?|jeggings?|joggers?)\b", low):
        return {"category": "Trousers"}
    if re.search(r"\b(dupatta|dupattas|stoles?)\b", low) and not kids:
        return {"category": "Dupatta"}
    if re.search(r"\bt[- ]?shirts?\b|\btees?\b", low):
        return {"category": "T-Shirts"}
    if re.search(r"\b(kurti|kurtis|kurta|kurtas)\b", low):
        return {"category": "Shirts"} if kids else _ns_rtw("Kurtas")
    if re.search(r"\bhoodies?\b", low):
        return {"category": "Hoodies"}
    if re.search(r"\bsweat ?shirts?\b", low):
        return {"category": "Sweatshirts"}
    if re.search(r"\b(sweaters?|cardigans?)\b", low):
        return {"category": "Sweaters"}
    if re.search(r"\b(jackets?|coats?)\b", low):
        return {"category": "Jackets"}
    if re.search(r"\b(shirts?|tunics?|blouses?)\b", low):
        return {"category": "Shirts"}
    if re.search(r"\btops?\b", low):
        return {"category": "Shirts"} if kids else {"category": "Tops"}
    return None


def _ns_men_by_title(low):
    if re.search(r"\bsherwani\b", low):
        return {"category": "Men's Stitched"}
    if re.search(r"\b(kurta|kurtas|kameez|qameez|shalwar|salwar)\b", low):
        return {"category": "Men's Stitched"}
    if re.search(r"\b(pants?|pajama|pyjama)\b", low):
        return {"category": "Trousers"}
    if re.search(r"\bwaist ?coats?\b", low):
        return {"category": "Waist Coat"}
    if re.search(r"\bblazers?\b", low):
        return {"category": "Blazers"}
    if re.search(r"\b(jackets?|coats?)\b", low):
        return {"category": "Jackets"}
    if re.search(r"\b(sweaters?|cardigans?)\b", low):
        return {"category": "Sweaters"}
    if re.search(r"\bhoodies?\b", low):
        return {"category": "Hoodies"}
    if re.search(r"\bsweat ?shirts?\b", low):
        return {"category": "Sweatshirts"}
    if re.search(r"\bpolo\b", low):
        return {"category": "Polo"}
    if re.search(r"\bt[- ]?shirts?\b|\btees?\b|\bjersey\b", low):
        return {"category": "T-Shirts"}
    if re.search(r"\bshirts?\b", low):
        return {"category": "Shirts"}
    if re.search(r"\bjeans\b", low):
        return {"category": "Jeans"}
    if re.search(r"\bchinos?\b", low):
        return {"category": "Chinos"}
    if re.search(r"\b(trousers?|bottoms?)\b", low):
        return {"category": "Trousers"}
    if re.search(r"\b(shoes?|sandals?|peshawari|loafers?|moccasins?|sneakers?|slides?|khussa)\b", low):
        return {"category": _ns_shoe_type(low, "Men")}
    if re.search(r"\b(shawl|card ?holder|wallet|belt|cufflinks?|scarf|stole|socks?)\b", low):
        return {"category": "Accessories"}
    return None


def _ns_kids_by_text(low, ptype=""):
    """Diners kids: pehle sirf title, na samajh aaye to title + product type."""
    return _ns_kids_rules(low) or _ns_kids_rules(f"{low} {ptype}")


def _ns_kids_rules(text):
    if re.search(r"\b(kurta|kurtas|kameez|qameez)\b", text):
        return {"category": "Shalwar"}
    if re.search(r"\bwaist ?coa?t\b|\bwaistcaot\b", text):
        return {"category": "Waist Coat"}
    if re.search(r"\b(hoodie|sweatshirts?)\b.*\bwith\b.*\b(trousers?|pants?|joggers?)\b", text):
        return {"category": "Suits"}
    if re.search(r"\b(combos?|co[- ]?ords?|suiting|suits?)\b|\b[23]\s*(?:pc|pcs|piece|pieces)\b", text):
        return {"category": "Suits"}
    if re.search(r"\b(frocks?|dress|dresses)\b", text):
        return {"category": "Dresses"}
    if re.search(r"\bsweat ?shirts?\b", text):
        return {"category": "Sweatshirts"}
    if re.search(r"\b(sweaters?|cardigans?)\b", text):
        return {"category": "Sweaters"}
    if re.search(r"\bhoodies?\b", text):
        return {"category": "Hoodies"}
    if re.search(r"\bjackets?\b", text):
        return {"category": "Jackets"}
    if re.search(r"\bt[- ]?shirts?\b|\bpolo\b|\btees?\b", text):
        return {"category": "T-Shirts"}
    if re.search(r"\b(jeans|denim)\b", text):
        return {"category": "Jeans"}
    if re.search(r"\b(chinos?|pants?|cargo|trousers?|tights?|bottoms?|jog)\b", text):
        return {"category": "Trousers"}
    if re.search(r"\b(shalwar|salwar)\b", text):
        return {"category": "Shalwar"}
    if re.search(r"\b(kurti|kurtis|shirts?|tops?)\b", text):
        return {"category": "Shirts"}
    return None


def _ns_with(decision, gender):
    if not decision:
        return None
    return {**decision, "gender": gender}


# ---------------- Sana Safinaz ----------------
_NS_CODE_TITLE = re.compile(r"^[a-z0-9][a-z0-9\-_./]*(\s*\(kids\))?$", re.I)


def _ns_sana(product, low, ptype, tags, body):
    kids = any(t.startswith("kids") or "-kids" in t for t in tags) or bool(re.search(r"\bkids?\b", low))
    gender = "Kids" if kids else "Women"
    bl = body.lower()

    if "home" in tags or any(t.startswith("home-") for t in tags) or low.startswith("hm-"):
        if re.search(r"\b(lounge|pajama|pyjama|robe|nightwear|sleepwear)\b|\bshirt\b", low):
            return {"category": "Sleepwear", "gender": gender}
        return _NS_DROP

    if any(t.startswith("accessories-shoes") for t in tags) or ("shoes" in tags and "cut:" not in bl) \
            or re.search(r"\b(slides?|sandals?|slingbacks?|pumps?|mules?|flats?|heels?|loafers?|sneakers?)\b", low):
        return {"category": _ns_shoe_type(low, gender), "gender": gender}

    if re.match(r"^unstitched\b", low) or any("unstitched" in t for t in tags):
        return {"category": "Unstitched", "gender": gender}

    if not (_NS_CODE_TITLE.match(low) and any(c.isdigit() for c in low)):
        return _ns_with(_ns_by_title(low, gender), gender)

    # sirf code wale titles: description ki "Cut:" aur "Dupatta/Trouser: Included" se
    if not kids and any("pret-formals" in t or "pret/formal" in t for t in tags):
        return {"category": "Luxury Wear", "gender": gender}
    pieces = 1 + _ns_included(_ns_field(body, "Dupatta")) + _ns_included(_ns_field(body, "Trouser"))
    if re.search(r"p3$", low):
        pieces = max(pieces, 3)
    if pieces >= 2 and not kids:
        return {**_ns_rtw("3 Piece Suits" if pieces >= 3 else "2 Piece Suits"), "gender": gender}
    if pieces >= 2 and kids:
        return {"category": "Suits", "gender": gender}
    cut = _ns_field(body, "Cut").lower()
    if cut:
        if re.search(r"culotte", cut):
            return {"category": "Trousers" if kids else "Culottes", "gender": gender}
        if re.search(r"trouser|bottom|pant", cut):
            return {"category": "Trousers", "gender": gender}
        if re.search(r"shalwar", cut):
            return {"category": "Shalwar", "gender": gender}
        if re.search(r"skirt", cut):
            return {"category": "Skirts", "gender": gender}
        if re.search(r"dress|maxi|gown|frock", cut):
            return {"category": "Dresses", "gender": gender}
        return {"category": "Shirts", "gender": gender}
    if re.search(r"\bdress\b", bl):
        return {"category": "Dresses", "gender": gender}
    if re.search(r"\bskirt\b", bl):
        return {"category": "Skirts", "gender": gender}
    if re.search(r"\b(shirt|top|tunic|kurta)\b", bl):
        return {"category": "Shirts", "gender": gender}
    return None


# ---------------- Beechtree ----------------
def _ns_beechtree(product, low, ptype, tags, body):
    kids = ptype.upper().startswith("BTK-")
    gender = "Kids" if kids else "Women"
    if "unstitched" in low or ptype.upper() == "BT-UNSTITCHED":
        return {"category": "Unstitched", "gender": gender}
    return _ns_with(_ns_by_title(low, gender), gender)


# ---------------- Diners ----------------
def _ns_diners(product, low, ptype, tags, body):
    vendor = str(product.get("vendor") or "").strip().lower()
    t = ptype.lower()

    if vendor == "french emporio":
        gender = "Men" if t.startswith("men") else "Women" if t.startswith("women") else None
        if not gender:
            return None
        return {"category": _ns_shoe_type(low, gender), "gender": gender}

    if vendor in ("d-juniors boys", "d-juniors girls"):
        return _ns_with(_ns_kids_by_text(low, t), "Kids")

    if vendor == "sohaye":
        if re.search(r"\b(teens?|infant|girls?|boys?|kids?)\b", t):
            return _ns_with(_ns_kids_by_text(low, t), "Kids")
        if t in ("women shawl", "ladies sweater") or re.search(r"\bshawl\b", low):
            return _NS_DROP  # Diners ke women shawls aur Ladies Sweater nahi rakhne
        if t.startswith("unstitched"):
            return {"category": "Unstitched", "gender": "Women"}
        if t == "accessories":
            if re.search(r"\b(bags?|tote|clutch|purse|handbag)\b", low):
                return {"category": "Bags", "gender": "Women"}
            return None
        if t.startswith("stoles") or re.search(r"\bdupatta\b", low) and not re.search(r"\b(kurti|shirt|2 ?pc|3 ?pc)\b", low):
            return {"category": "Dupatta", "gender": "Women"}
        if t.startswith("2 piece"):
            return {**_ns_rtw("2 Piece Suits"), "gender": "Women"}
        if t.startswith("3 piece"):
            return {**_ns_rtw("3 Piece Suits"), "gender": "Women"}
        return _ns_with(_ns_by_title(low, "Women"), "Women")

    if vendor == "d man":
        if re.search(r"\bpocket squares?\b", low) and not re.search(r"\bbelt\b", low) and "tie" in low:
            return _NS_DROP
        table = {
            "shirts": "Shirts", "jeans": "Jeans", "fabric": "Unstitched", "sweater": "Sweaters",
            "sweatshirt": "Sweatshirts", "casual bottom": "Trousers", "suiting": "Blazers",
            "blazer": "Blazers", "waist coat": "Waist Coat", "hoodies": "Hoodies",
            "coats & jackets": "Jackets", "shalwar kameez": "Men's Stitched",
            "shalwar kameez combo": "Men's Stitched",
        }
        if t in table:
            return {"category": table[t], "gender": "Men"}
        if t == "trouser":
            return {"category": "Chinos" if re.search(r"\bchinos?\b", low) else "Trousers", "gender": "Men"}
        if t in ("t-shirt", "full sleeves t-shirt"):
            return {"category": "Polo" if re.search(r"\bpolo\b", low) else "T-Shirts", "gender": "Men"}
        return _ns_with(_ns_men_by_title(low), "Men")

    return None


# ---------------- Amir Adnan ----------------
def _ns_amir(product, low, ptype, tags, body):
    if re.search(r"\b(fragrance|perfume|attar|cologne|body mist)\b", low):
        gender = "Men" if re.search(r"\bfor him\b|\bmen\b", low) else "Women" if re.search(r"\bfor her\b|\bwomen\b", low) else "Unisex"
        return {"category": "Fragrances", "gender": gender}
    return _ns_with(_ns_men_by_title(low), "Men")


# ---------------- The Hijab Company ----------------
def _ns_hijab(product, low, ptype, tags, body):
    return {"category": "Modest Wear", "gender": "Women"}


_NS_HANDLERS = {
    "sana safinaz": _ns_sana,
    "beechtree": _ns_beechtree,
    "diners": _ns_diners,
    "amir adnan": _ns_amir,
    "the hijab company": _ns_hijab,
}


def _ns_decide(brand_key, product):
    """{'category', 'gender', ['rtw_type']} ya _NS_DROP (nahi rakhna) ya None (samajh nahi aaya)."""
    title = _ns_title(product)
    if not title:
        return _NS_DROP
    low = title.lower()
    if _NS_DROP_TITLE.search(low):
        return _NS_DROP
    handler = _NS_HANDLERS[brand_key]
    return handler(
        product, low, str(product.get("product_type") or "").strip(), _ns_tags(product), _ns_body(product)
    )


_classify_before_ns = classify


def classify(title, product_type="", tags="", brand=""):
    decision = _NS_CTX["decision"]
    if decision and _is_ns_brand(brand):
        return decision["category"]
    return _classify_before_ns(title, product_type, tags, brand)


_normalize_before_ns = normalize_product


def normalize_product(product, brand, config, collection=""):
    if not _is_ns_brand(brand):
        return _normalize_before_ns(product, brand, config, collection)
    decision = _ns_decide(str(brand).strip().lower(), product)
    if not isinstance(decision, dict):
        return None
    _NS_CTX["decision"] = decision
    try:
        item = _normalize_before_ns(product, brand, config, collection)
    finally:
        _NS_CTX["decision"] = None
    if item:
        item["category"] = decision["category"]
        item["gender"] = decision["gender"]
        if decision.get("rtw_type"):
            item["rtw_type"] = decision["rtw_type"]
    return item


_note_unclassified_before_ns = _note_unclassified


def _note_unclassified(brand, product, config):
    if not _is_ns_brand(brand):
        return _note_unclassified_before_ns(brand, product, config)
    title = (product.get("title") or "").strip()
    if not title or not _has_live_discount(product):
        return
    if _ns_decide(str(brand).strip().lower(), product) is not None:
        return  # ya to category mil gayi ya jaan-boojh kar drop
    product_type = (product.get("product_type") or "").strip()
    url = urljoin(f"{config['base_url'].rstrip('/')}/", f"products/{product.get('handle') or ''}")
    _add_alert(
        brand,
        f'[ALERT] {brand}: category samajh nahi aayi: "{title}" (type: {product_type or "-"}) -> {url}',
    )

# ==========================================
# Sana Safinaz: fragrances (Women), cushions aur shorts nahi; Beechtree kids dupatta
# ==========================================
_NS_SANA_FRAGRANCE_HANDLES = {
    "cafe-rose", "velvet-citrus", "pink-rush", "wild-flower",
    "muse-pf26-mse-004", "echo-pf26-eho-005", "halo-pf26-hlo-003", "aura-pf26-ara-006",
}
_NS_SANA_FRAGRANCE_TITLES = {
    "cafe rose", "velvet citrus", "pink rush", "wild flower", "muse", "echo", "halo", "aura",
}
_ns_sana_before_extras = _ns_sana


def _ns_sana(product, low, ptype, tags, body):
    handle = str(product.get("handle") or "").strip().lower()
    bl = body.lower()
    head = low + " " + " ".join(tags) + " " + bl[:400]
    # cushion (ghar ka saaman) aur shorts: nahi rakhna
    if re.search(r"\bcushions?\b", head) or re.search(r"-hm\d\d-", handle):
        return _NS_DROP
    if re.search(r"\bshorts\b", low):
        return _NS_DROP
    # fragrances: Women
    if (
        handle in _NS_SANA_FRAGRANCE_HANDLES
        or (low in _NS_SANA_FRAGRANCE_TITLES and "cut:" not in bl)
        or (re.search(r"-pf\d\d-", handle) and not _NS_CODE_TITLE.match(low))
        or re.search(r"\b(eau de|parfum|perfume|fragrance|body mist|top notes?|base notes?)\b", head)
    ):
        return {"category": "Fragrances", "gender": "Women"}
    return _ns_sana_before_extras(product, low, ptype, tags, body)


_ns_beechtree_before_dupatta = _ns_beechtree


def _ns_beechtree(product, low, ptype, tags, body):
    if ptype.upper().startswith("BTK-") and re.search(r"\b(dupatta|stole)\b", low):
        return {"category": "Dupatta", "gender": "Kids"}
    return _ns_beechtree_before_dupatta(product, low, ptype, tags, body)


_NS_HANDLERS["sana safinaz"] = _ns_sana
_NS_HANDLERS["beechtree"] = _ns_beechtree


# ==========================================
# MANUAL OVERRIDES (Saad ke rules: jo products "category samajh nahi aayi" mein aate the)
# ==========================================
# Fallback rules: sirf tab lagte hain jab purana classify kuch na de.
# "force" wale rules hamesha lagte hain (nail polish, Bonanza perfume gender).
_MANUAL_CTX = {"handle": ""}
_MO_KIDS_TITLE = re.compile(r"^(girls?|boys?|kids?|baby|infant|toddler)\b", re.I)


def manual_override(brand, title, product_type="", tags="", handle=""):
    """{'category', 'gender', ['rtw_type'], ['force'], ['quiet']} ya {'drop': True} ya None."""
    b = str(brand or "").strip().lower()
    t = str(title or "").strip().lower()
    ptype = str(product_type or "").strip().lower()
    low = " ".join(
        [t, ptype, _tags_string(tags).lower(), str(handle or "").lower().replace("-", " ")]
    )

    # Breakout nail polish: hamesha Women > Accessories (beauty tag se drop nahi hona chahiye)
    if b == "breakout" and (ptype == "nail polish" or re.search(r"\bnail ?polish\b|\blacquer\b", low)):
        return {"category": "Accessories", "gender": "Women", "force": True}

    if b == "gul ahmed" and re.search(r"\bco[- ]?ords?\b", low):
        return {"category": "Ready To Wear", "rtw_type": "Co-ords & Sets", "gender": "Women"}

    if b == "generation" and re.search(r"\bpotlis?\b", low):
        return {"category": "Bags", "gender": "Women"}

    if b == "limelight" and re.search(r"\b(slides?|slippers?|sandals?|flip ?flops?|footwear|shoes?)\b", low):
        return {"category": "Footwear", "gender": "Women"}

    if b == "j." and re.match(r"^jt[a-z]*-", t):
        return {"category": "Unstitched", "gender": "Men"}

    if b == "sowears" and re.search(
        r"\bcuff ?links?\b|\bbrooch(es)?\b|\blapel\b|\btie ?(pin|clip|bar)s?\b|\bpocket squares?\b", low
    ):
        return {"category": "Accessories", "gender": "Women"}

    if b == "bonanza satrangi" and re.search(r"\btwo of a kind\b", low):
        return {"category": "Fragrances", "gender": "Unisex", "force": True, "quiet": True}

    if b == "edenrobe" and re.search(r"\bhigh ?neck\b", low):
        return {"category": "Sweaters", "gender": "Men"}

    if b == "alkaram" and re.search(r"\bdupatta\b", t) and ptype == "stitched":
        return {"drop": True}

    if b == "breakout":
        kids = bool(_MO_KIDS_TITLE.match(t))
        if ptype == "glasses" or re.search(r"\bglasses\b", t):
            return {"category": "Accessories", "gender": "Kids" if kids else "Women"}
        if kids:
            if re.search(r"\b(playsuit|romper|dress|frock|jumpsuit)\b", t):
                return {"category": "Dresses", "gender": "Kids"}
            if re.search(r"\bhood(ie|ed|y)?\b", t):
                return {"category": "Hoodies", "gender": "Kids"}
            if re.search(r"\bmock ?neck\b|\bzipper\b|\bzip\b", t):
                return {"category": "Sweatshirts", "gender": "Kids"}
            if re.search(r"\bhigh ?neck\b|\bturtle ?neck\b", t):
                return {"category": "Sweaters", "gender": "Kids"}
            if ptype == "upper":
                return {"category": "Sweatshirts", "gender": "Kids"}
    return None


_classify_before_manual = classify


def classify(title, product_type="", tags="", brand=""):
    rule = manual_override(brand, title, product_type, tags, _MANUAL_CTX["handle"])
    if rule:
        if rule.get("drop"):
            return None
        base = _classify_before_manual(title, product_type, tags, brand)
        return rule["category"] if (base is None or rule.get("force")) else base
    return _classify_before_manual(title, product_type, tags, brand)


_is_intentional_drop_before_manual = _is_intentional_drop


def _is_intentional_drop(title, product_type="", tags=""):
    # nail polish (beauty tag ke bawajood) rakhna hai
    if re.search(r"\bnail ?polish\b|\blacquer\b", f"{title} {product_type}", re.I):
        return False
    return _is_intentional_drop_before_manual(title, product_type, tags)


_normalize_before_manual = normalize_product


def normalize_product(product, brand, config, collection=""):
    title = product.get("title") or ""
    ptype = product.get("product_type") or ""
    tags = tag_text(product)
    handle = product.get("handle") or ""
    rule = manual_override(brand, title, ptype, tags, handle)
    if rule and rule.get("drop"):
        return None
    _MANUAL_CTX["handle"] = handle
    try:
        item = _normalize_before_manual(product, brand, config, collection)
        base_none = bool(rule) and _classify_before_manual(title, ptype, tags, brand) is None
    finally:
        _MANUAL_CTX["handle"] = ""
    if not item or not rule or not (rule.get("force") or base_none):
        return item
    item["category"] = rule["category"]
    if rule.get("gender"):
        item["gender"] = rule["gender"]
    if rule.get("rtw_type"):
        item["rtw_type"] = rule["rtw_type"]
    if rule.get("quiet") and _ALERTS.get(brand):
        url = str(item.get("product_url") or "")
        _ALERTS[brand] = [a for a in _ALERTS[brand] if not (isinstance(a, str) and url and url in a)]
    return item


_note_unclassified_before_manual = _note_unclassified


def _note_unclassified(brand, product, config):
    title = product.get("title") or ""
    ptype = product.get("product_type") or ""
    rule = manual_override(brand, title, ptype, tag_text(product), product.get("handle") or "")
    if rule and rule.get("drop"):
        return None
    _MANUAL_CTX["handle"] = product.get("handle") or ""
    try:
        return _note_unclassified_before_manual(brand, product, config)
    finally:
        _MANUAL_CTX["handle"] = ""


# Beechtree scarf -> Women > Modest Wear (Hijab)
_ns_beechtree_before_manual = _NS_HANDLERS["beechtree"]


def _ns_beechtree_manual(product, low, ptype, tags, body):
    result = _ns_beechtree_before_manual(product, low, ptype, tags, body)
    if result is None and (re.search(r"\b(scarf|scarves|hijab)\b", low) or "scarves" in str(ptype).lower()):
        return {"category": "Modest Wear", "gender": "Women"}
    return result


_NS_HANDLERS["beechtree"] = _ns_beechtree_manual


if __name__ == "__main__":
    raise SystemExit(main())
