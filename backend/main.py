
import json
import os
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, unquote

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

try:
    from .category_rules import RULE_GROUPS, apply_category_rules, rtw_type_of
    from .category_tree import build_category_tree
    from .size_utils import derive_sizes, filter_sizes, canonical_sizes, shoe_size
    from .menu_tree import MENU_GROUP_MEMBERS, build_menu_tree
except ImportError:
    from category_rules import RULE_GROUPS, apply_category_rules, rtw_type_of
    from category_tree import build_category_tree
    from size_utils import derive_sizes, filter_sizes, canonical_sizes, shoe_size
    from menu_tree import MENU_GROUP_MEMBERS, build_menu_tree

try:  # backend.main ke naam se import ho (tests) ya seedha main (uvicorn)
    from . import datastore
except ImportError:
    import datastore

# main.py is located inside ~/salesradar/backend/
BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_FILE = BASE_DIR / "sale_products.json"
DISCOVERED_FILE = BASE_DIR / "discovered_sales.json"

app = FastAPI(
    title="SaleRadar API",
    description="Discover clothing sales and discounted products in Pakistan.",
    version="1.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        # production: CORS_ORIGINS=https://site1.vercel.app,https://site2.com
        *[
            o.strip().rstrip("/")
            for o in os.environ.get("CORS_ORIGINS", "").split(",")
            if o.strip()
        ],
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# ADMIN API (X-Admin-Key header zaroori)
# --------------------------------------------------

import hmac
import os
from datetime import datetime, timezone

from fastapi import Depends, Header

ADMIN_STATE_FILE = BASE_DIR / "scheduler_state.json"
ADMIN_HISTORY_FILE = BASE_DIR / "run_history.json"
ADMIN_PRODUCTS_STATE_FILE = BASE_DIR / "products_state.json"
ADMIN_LOGS_DIR = BASE_DIR / "logs"
ADMIN_RETIRED_STEPS = {
    "Shopify brands (ETHNC, Lulusar, Maryum & Maria)",
}


def _admin_json(path, default):
    if datastore.use_db():
        found, value = datastore.mapped_json(Path(path).name)
        if found:
            return value
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def _admin_key():
    value = os.environ.get("ADMIN_KEY")

    if value:
        return value.strip()

    try:
        for line in (BASE_DIR / ".env").read_text(encoding="utf-8").splitlines():
            line = line.strip()

            if line.startswith("ADMIN_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass

    return None


def require_admin(x_admin_key: Optional[str] = Header(default=None)):
    expected = _admin_key()

    if not expected:
        raise HTTPException(
            status_code=503,
            detail="ADMIN_KEY set nahi hai (.env check karo)",
        )

    if not x_admin_key or not hmac.compare_digest(
        x_admin_key.encode("utf-8"),
        expected.encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Galat admin key")


def _admin_parse_time(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def _admin_pid_alive(pid):
    if not pid:
        return False

    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _admin_tracked_items():
    data = _admin_json(ADMIN_PRODUCTS_STATE_FILE, {})
    items = data.get("products") if isinstance(data, dict) else None
    return items if isinstance(items, dict) else {}


@app.get("/api/admin/status")
def admin_status(_: None = Depends(require_admin)):
    state = _admin_json(ADMIN_STATE_FILE, {})

    if not isinstance(state, dict):
        state = {}

    now = datetime.now(timezone.utc)
    next_run = _admin_parse_time(state.get("next_run_at"))

    seconds_left = (
        max(0, int((next_run - now).total_seconds())) if next_run else None
    )

    history = _admin_json(ADMIN_HISTORY_FILE, [])
    last_run = history[0] if isinstance(history, list) and history else None

    failed_steps = []

    if last_run:
        for step in last_run.get("steps", []):
            if step.get("status") != "ok":
                failed_steps.append({
                    "label": step.get("label"),
                    "status": step.get("status"),
                    "error": step.get("error"),
                })

    active = removed = 0

    for entry in _admin_tracked_items().values():
        if entry.get("status") == "removed":
            removed += 1
        else:
            active += 1

    return {
        "server_time": now.isoformat(),
        "runner_alive": _admin_pid_alive(state.get("runner_pid")),
        "running": bool(state.get("running")),
        "current_step": state.get("current_step"),
        "steps_done": state.get("steps_done"),
        "steps_total": state.get("steps_total"),
        "current_log": state.get("current_log"),
        "current_line": state.get("current_line"),
        "interval_hours": state.get("interval_hours"),
        "next_run_at": state.get("next_run_at"),
        "next_run_in_seconds": seconds_left,
        "last_run_at": state.get("last_run_at"),
        "last_run_overall": state.get("last_run_overall"),
        "last_run_failed_steps": failed_steps,
        "tracked_active": active,
        "tracked_removed": removed,
    }


@app.get("/api/admin/runs")
def admin_runs(
    limit: int = Query(default=20, ge=1, le=100),
    _: None = Depends(require_admin),
):
    history = _admin_json(ADMIN_HISTORY_FILE, [])

    if not isinstance(history, list):
        history = []

    return {"runs": history[:limit]}


@app.get("/api/admin/brands")
def admin_brands(_: None = Depends(require_admin)):
    history = _admin_json(ADMIN_HISTORY_FILE, [])

    if not isinstance(history, list):
        history = []

    scrapers = {}

    for run in history:
        for step in run.get("steps", []):
            key = step.get("label") or step.get("step")

            if key in ADMIN_RETIRED_STEPS:
                continue
            entry = scrapers.setdefault(
                key,
                {"label": key, "last": None, "last_ok_at": None},
            )

            if entry["last"] is None:
                entry["last"] = {
                    "status": step.get("status"),
                    "error": step.get("error"),
                    "warnings": step.get("warnings"),
                    "duration_seconds": step.get("duration_seconds"),
                    "old_counts": step.get("old_counts"),
                    "products": step.get("products"),
                    "run_id": run.get("run_id"),
                    "at": run.get("finished_at"),
                }

            if entry["last_ok_at"] is None and step.get("status") == "ok":
                entry["last_ok_at"] = run.get("finished_at")

    counts = {}

    for item in _admin_tracked_items().values():
        brand = item.get("brand") or "Unknown"
        row = counts.setdefault(brand, {"brand": brand, "active": 0, "removed": 0})

        if item.get("status") == "removed":
            row["removed"] += 1
        else:
            row["active"] += 1

    return {
        "scrapers": list(scrapers.values()),
        "brand_counts": sorted(counts.values(), key=lambda r: r["brand"]),
    }


@app.get("/api/admin/removed-products")
def admin_removed_products(
    brand: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: None = Depends(require_admin),
):
    removed = [
        item for item in _admin_tracked_items().values()
        if item.get("status") == "removed"
    ]

    if brand:
        wanted = brand.strip().lower()
        removed = [
            item for item in removed
            if str(item.get("brand", "")).lower() == wanted
        ]

    removed.sort(key=lambda item: item.get("removed_at") or "", reverse=True)

    return {
        "total": len(removed),
        "products": removed[offset:offset + limit],
    }


@app.get("/api/admin/coverage")
def admin_coverage(_: None = Depends(require_admin)):
    """Har brand ki coverage report: official site vs SaleRadar."""
    import json as _json_cov

    reports = []

    if datastore.use_db():
        try:
            rows = datastore._query(
                "SELECT key, value FROM kv_state WHERE key LIKE %s", ("coverage%",)
            )
        except Exception:
            rows = []
        for key, value in rows:
            if str(key).startswith("coverage_") and isinstance(value, dict):
                reports.append(value)
    else:
        folder = Path(ADMIN_PRODUCTS_STATE_FILE).parent
        for path in sorted(folder.glob("coverage_*.json")):
            try:
                value = _json_cov.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(value, dict):
                reports.append(value)

    reports.sort(key=lambda item: str(item.get("brand", "")).lower())
    return {"reports": reports}


@app.get("/api/admin/logs")
def admin_logs(
    limit: int = Query(default=30, ge=1, le=300),
    _: None = Depends(require_admin),
):
    files = []

    if ADMIN_LOGS_DIR.exists():
        for path in ADMIN_LOGS_DIR.glob("*.log"):
            try:
                info = path.stat()
            except OSError:
                continue

            files.append({
                "name": path.name,
                "size": info.st_size,
                "modified": datetime.fromtimestamp(
                    info.st_mtime, timezone.utc
                ).isoformat(),
            })

    files.sort(key=lambda f: f["modified"], reverse=True)
    return {"logs": files[:limit]}


@app.get("/api/admin/log/{name}")
def admin_log(
    name: str,
    tail: int = Query(default=200, ge=1, le=2000),
    _: None = Depends(require_admin),
):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.log", name):
        raise HTTPException(status_code=400, detail="Invalid log name")

    path = ADMIN_LOGS_DIR / name

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Log not found")

    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return {"name": name, "lines": lines[-tail:]}


# --------------------------------------------------
# JSON HELPERS
# --------------------------------------------------

def read_json_file(file_path: Path, default):
    """Read a JSON file safely."""
    if datastore.use_db():
        found, value = datastore.mapped_json(file_path.name)
        if found:
            return value
    if not file_path.exists():
        return default

    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read {file_path.name}: {exc}",
        )


def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def is_valid_http_url(value):
    """Allow only absolute HTTP/HTTPS URLs with a hostname."""
    if not isinstance(value, str):
        return False

    try:
        parsed = urlparse(value.strip())
        return (
            parsed.scheme.lower() in {"http", "https"}
            and bool(parsed.hostname)
        )
    except ValueError:
        return False


def normalize_text(value):
    """Normalize whitespace and capitalization."""
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


# --------------------------------------------------
# PRODUCT CATALOG
# --------------------------------------------------


def get_all_products():
    files = [
        BASE_DIR / "furor_products.json",
        BASE_DIR / "sapphire_products.json",
        BASE_DIR / "khaadi_products.json",
        BASE_DIR / "ethnc_products.json",
        BASE_DIR / "lama_products.json",
        BASE_DIR / "maryum_maria_products.json",
        BASE_DIR / "gulahmed_products.json",
        BASE_DIR / "sowears_products.json",
        BASE_DIR / "generation_products.json",
        BASE_DIR / "limelight_products.json",
        BASE_DIR / "junaidjamshed_products.json",
        BASE_DIR / "image_products.json",
        BASE_DIR / "cocoon_products.json",
        BASE_DIR / "bonanza_satrangi_products.json",
        BASE_DIR / "breakout_products.json",
        BASE_DIR / "mariab_products.json",
        BASE_DIR / "edenrobe_products.json",
        BASE_DIR / "alkaram_products.json",
        BASE_DIR / "sanasafinaz_products.json",
        BASE_DIR / "beechtree_products.json",
        BASE_DIR / "diners_products.json",
        BASE_DIR / "amiradnan_products.json",
        BASE_DIR / "thehijabcompany_products.json",
        PRODUCTS_FILE,
    ]

    all_products = []
    seen_ids = set()
    seen_urls = set()

    if datastore.use_db():
        sources = [[dict(p) for p in datastore.active_products()]]
    else:
        sources = (
            read_json_file(file_path, {"total_products": 0, "products": []})
            for file_path in files
        )

    for data in sources:

        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            records = data.get("products", [])
        else:
            records = []

        if not isinstance(records, list):
            continue

        for item in records:
            if not isinstance(item, dict):
                continue

            product_id = item.get("id")

            if product_id is not None:
                unique_key = (
                    str(item.get("brand", "")).casefold(),
                    str(product_id),
                )

                if unique_key in seen_ids:
                    continue

                seen_ids.add(unique_key)

            # Same product brand file aur sale_products.json dono mein ho sakta hai
            raw_url = str(item.get("product_url") or "").strip()
            md = re.fullmatch(r"\[[^\]]+\]\((https?://[^)]+)\)", raw_url)
            if md:
                raw_url = md.group(1).strip()
            url_key = (
                str(item.get("brand", "")).casefold(),
                raw_url.rstrip("/").lower(),
            )

            if url_key[1]:
                if url_key in seen_urls:
                    continue
                seen_urls.add(url_key)

            all_products.append(item)

    return all_products




def sizes_in_stock(product):
    """False only when a product lists sizes and every one is sold out."""
    sizes = product.get("sizes")
    if not isinstance(sizes, list) or not sizes:
        return True
    return any(isinstance(item, dict) and item.get("available") for item in sizes)


def get_live_products():
    """
    Return discounted products with valid prices and URLs.

    Khaadi products are allowed when their variant field is an empty
    list because the current Khaadi scraper does not collect variant
    availability information.
    """
    live = []

    for product in get_all_products():
        price = safe_float(product.get("price"))
        original_price = safe_float(product.get("original_price"))
        product_url = product.get("product_url")

        variants = product.get("available_discounted_variants")
        brand = normalize_text(product.get("brand"))

        # Handle variant information safely across different brands.
        if isinstance(variants, list):
            has_variant_info = (
                len(variants) > 0
                or brand == "khaadi"
            )
        else:
            has_variant_info = (
                variants is None
                or safe_int(variants) > 0
            )

        # Include only products with valid sale prices and URLs.
        if (
            price > 0
            and original_price > price
            and has_variant_info
            and is_valid_http_url(product_url)
            and sizes_in_stock(product)
        ):
            product_copy = dict(product)
            derived_sizes = derive_sizes(product)
            if derived_sizes:
                product_copy["sizes"] = derived_sizes

            discount = round(
                ((original_price - price) / original_price) * 100,
                2,
            )

            product_copy["price"] = price
            product_copy["original_price"] = original_price
            product_copy["discount_percentage"] = discount

            live.append(product_copy)

    return live



# --------------------------------------------------
# FILTER NORMALIZATION
# --------------------------------------------------

def normalize_gender(value):
    value = normalize_text(value)

    aliases = {
        "men": "men",
        "male": "men",
        "man": "men",
        "mens": "men",
        "men's": "men",
        "men clothing": "men",
        "menswear": "men",
        "women": "women",
        "female": "women",
        "woman": "women",
        "womens": "women",
        "women's": "women",
        "women clothing": "women",
        "womenswear": "women",
        "unisex": "unisex",
        "kids": "kids",
        "kid": "kids",
        "children": "kids",
        "child": "kids",
        "boys": "kids",
        "girls": "kids",
        "boys & girls": "kids",
    }

    return aliases.get(value, value)


def gender_matches(product_gender, wanted_gender):
    """Unisex products Men aur Women dono ki list mein aate hain."""
    if product_gender == wanted_gender:
        return True
    return product_gender == "unisex" and wanted_gender in ("men", "women")


CATEGORY_ALIASES = {
    "jean": "jeans",
    "jeans": "jeans",
    "denim": "jeans",
    "t shirt": "t-shirts",
    "t-shirt": "t-shirts",
    "t shirts": "t-shirts",
    "t-shirts": "t-shirts",
    "tee": "t-shirts",
    "tees": "t-shirts",
    "kurta": "kurtas",
    "kurtas": "kurtas",
    "kurti": "kurtis",
    "kurtis": "kurtis",
    "trouser": "trousers",
    "trousers": "trousers",
    "pant": "trousers",
    "pants": "trousers",
    "shirt": "shirts",
    "shirts": "shirts",
    "hoodie": "hoodies",
    "hoodies": "hoodies",
    "jacket": "jackets",
    "jackets": "jackets",
    "dress": "dresses",
    "dresses": "dresses",
}


def normalize_category(value):
    value = normalize_text(value)
    return CATEGORY_ALIASES.get(value, value)


def product_matches_group(product, requested_category):
    """Women's / Men's Unstitched ka filter bilkul exact chalta hai.

    ("men's unstitched" lafz "women's unstitched" ke andar bhi aata hai.)
    """
    wanted = str(requested_category or "").strip().lower().replace("\u2019", "'")

    # Menu ka group (jaise "Bottoms"): us ke kisi bhi member se match ho to chalega.
    product_gender = normalize_gender(product.get("gender"))
    if product_gender == "unisex":
        members = (MENU_GROUP_MEMBERS.get(("men", wanted)) or []) + (
            MENU_GROUP_MEMBERS.get(("women", wanted)) or []
        )
    else:
        members = MENU_GROUP_MEMBERS.get((product_gender, wanted))
    if members:
        return any(product_matches_group(product, member) for member in members)

    if wanted in {name.lower() for name in RULE_GROUPS}:
        return str(product.get("category", "")).strip().lower() == wanted

    return product_matches_category(product, requested_category)


def product_matches_category(product, requested_category):
    """
    Match the requested category against category, product type,
    and title.
    """
    wanted = normalize_category(requested_category)

    fields = [
        product.get("category", ""),
        product.get("product_type", ""),
        product.get("title", ""),
    ]

    for field in fields:
        candidate = normalize_category(field)

        if candidate == wanted:
            return True

        if wanted and wanted in candidate:
            return True

    return False


# --------------------------------------------------
# BRAND DISCOVERY HELPERS
# --------------------------------------------------

KNOWN_BRANDS = {
    "gulahmedshop.com": "Gul Ahmed",
    "sowears.net": "Sowears",
    "sapphireonline.pk": "Sapphire",
    "khaadi.com": "Khaadi",
    "outfitters.com.pk": "Outfitters",
    "limelight.pk": "Limelight",
    "junaidjamshed.com": "J.",
    "generation.com.pk": "Generation",
    "ethnc.com": "ETHNC",
    "lamaretail.com": "LAMA",
    "maryumnmaria.com": "Maryum & Maria",
    "lulusar.com": "Lulusar",
    "cocoon.pk": "Wear Cocoon",
    "imagepakistan.net": "Image",
    "bonanzasatrangi.com": "Bonanza Satrangi",
    "breakout.com.pk": "Breakout",
    "mariab.pk": "Maria B.",
    "edenrobe.com": "Edenrobe",
    "alkaramstudio.com": "Alkaram",
    "sanasafinaz.com": "Sana Safinaz",
    "beechtree.pk": "Beechtree",
    "diners.com.pk": "Diners",
    "amiradnan.com": "Amir Adnan",
    "thehijabcompany.pk": "The Hijab Company",
}


def guess_brand_from_url(url):
    if not is_valid_http_url(url):
        return ""

    host = (urlparse(url).hostname or "").lower()
    host = host.removeprefix("www.")

    for domain, name in KNOWN_BRANDS.items():
        if host == domain or host.endswith("." + domain):
            return name

    return ""


def get_record_name(item):
    for key in (
        "name",
        "brand_name",
        "store_name",
        "brand",
        "title",
        "store",
    ):
        value = item.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()

    return ""


def humanize_url(url):
    """Produce a readable label from a URL."""
    try:
        path = unquote(urlparse(url).path)
        parts = [
            part for part in path.split("/")
            if part and part.casefold() not in {"collections", "pages"}
        ]

        if parts:
            text = parts[-1]
            text = re.sub(r"[-_]+", " ", text)
            text = re.sub(r"\s+", " ", text).strip()

            if text:
                return text.title()

        return "Visit Sale Page"
    except (TypeError, ValueError):
        return "Visit Sale Page"


def classify_sale_link(title, url):
    """Best-effort label for a discovered sale link."""
    text = normalize_text(f"{title} {url}")

    categories = [
        ("Fragrance & Perfume", ("fragrance", "perfume", "perfumes")),
        ("Beauty & Makeup", ("beauty", "makeup", "cosmetics")),
        ("Home & Living", ("home decor", "home-living", "furniture")),
        ("Jeans & Denim", ("jeans", "denim")),
        ("Kurtis", ("kurti", "kurtis")),
        ("Kurtas", ("kurta", "kurtas")),
        ("Unstitched Fabric", ("unstitched", "fabric", "lawn")),
        ("Women's Clothing", ("women", "womens", "ladies", "women's")),
        ("Men's Clothing", ("men", "mens", "men's", "menswear")),
        ("Kids' Clothing", ("kids", "children", "boys", "girls")),
        ("Clothing & Apparel", ("clothing", "apparel", "clothes")),
        ("Sale & Clearance", ("sale", "clearance", "discount", "offer")),
    ]

    for label, keywords in categories:
        if any(keyword in text for keyword in keywords):
            return label

    return "Sale & Offers"


def get_record_links(item):
    """Read supported sale-link formats and normalize them."""
    links = []

    for key in (
        "sale_links",
        "sales",
        "links",
        "sale_urls",
        "sale_pages",
        "sale_pages_found",
        "discovered_links",
    ):
        value = item.get(key)

        if isinstance(value, list):
            links = value
            break

        if isinstance(value, str):
            links = [value]
            break

    clean_links = []
    seen_urls = set()

    for link in links:
        if isinstance(link, str):
            url = link
            supplied_title = ""
            extra_data = {}
        elif isinstance(link, dict):
            url = (
                link.get("url")
                or link.get("href")
                or link.get("link")
            )
            supplied_title = (
                link.get("title")
                or link.get("name")
                or link.get("link_text")
                or ""
            )
            extra_data = link
        else:
            continue

        if not is_valid_http_url(url):
            continue

        url = url.strip()

        if url in seen_urls:
            continue

        seen_urls.add(url)

        title = str(supplied_title).strip()

        if (
            not title
            or title == url
            or title.startswith(("http://", "https://"))
        ):
            title = humanize_url(url)

        category = (
            extra_data.get("category")
            or extra_data.get("label")
            or classify_sale_link(title, url)
        )

        clean_links.append({
            "url": url,
            "title": title,
            "category": str(category),
            "likely_non_clothing": bool(
                extra_data.get("likely_non_clothing", False)
            ),
        })

    return clean_links


def get_record_homepage(item, links):
    for key in ("homepage", "website", "base_url", "url"):
        value = item.get(key)

        if is_valid_http_url(value):
            return value.strip()

    if links:
        parsed = urlparse(links[0]["url"])
        return f"{parsed.scheme}://{parsed.netloc}"

    return ""


def get_brand_discount(item):
    """Use a supplied discount percentage; do not invent one."""
    for key in (
        "discount_percentage",
        "discount_percent",
        "discount",
        "max_discount_percentage",
        "max_discount",
    ):
        value = item.get(key)

        if isinstance(value, str):
            value = value.replace("%", "").strip()

        if value is not None and value != "":
            try:
                discount = float(value)

                if 0 <= discount <= 100:
                    return round(discount, 2)
            except (TypeError, ValueError):
                continue

    return None


def get_discovered_brand_records():
    data = read_json_file(DISCOVERED_FILE, {"brands": []})

    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        records = data.get("brands", [])
    else:
        records = []

    if not isinstance(records, list):
        return []

    results = []
    index_by_name = {}

    for item in records:
        if not isinstance(item, dict):
            continue

        links = get_record_links(item)
        homepage = get_record_homepage(item, links)

        name = get_record_name(item)

        if not name:
            name = guess_brand_from_url(homepage)

        if not name and links:
            name = guess_brand_from_url(links[0]["url"])

        if not name:
            continue

        key = normalize_text(name)

        sale_status = str(
            item.get("status", "unknown")
        ).strip().casefold()

        is_live_sale = (
            sale_status == "sale_detected"
            or bool(links)
        )

        discount = get_brand_discount(item)

        logo_url = (
            item.get("logo_url")
            or item.get("logo")
            or item.get("brand_logo")
        )

        if not is_valid_http_url(logo_url):
            logo_url = None

        normalized_links = [
            {
                **link,
                "brand_name": name,
            }
            for link in links
        ]

        record = {
            "name": name,
            "homepage": homepage,
            "logo_url": logo_url,
            "status": sale_status,
            "is_live_sale": is_live_sale,
            "discount_percentage": discount,
            "last_checked": item.get("last_checked"),
            "sale_links": normalized_links,
            "sale_categories": sorted({
                link["category"] for link in normalized_links
            }),
            "error": item.get("error"),
        }

        if key not in index_by_name:
            index_by_name[key] = len(results)
            results.append(record)
            continue

        # Merge duplicate records for the same brand.
        existing = results[index_by_name[key]]
        known_urls = {
            link["url"] for link in existing["sale_links"]
        }

        existing["sale_links"].extend(
            link for link in normalized_links
            if link["url"] not in known_urls
        )

        existing["sale_categories"] = sorted({
            link["category"] for link in existing["sale_links"]
        })

        if not existing["homepage"] and homepage:
            existing["homepage"] = homepage

        if not existing["logo_url"] and logo_url:
            existing["logo_url"] = logo_url

        if (
            existing["discount_percentage"] is None
            and discount is not None
        ):
            existing["discount_percentage"] = discount

        if sale_status == "sale_detected":
            existing["status"] = "sale_detected"

        existing["is_live_sale"] = (
            existing["is_live_sale"] or is_live_sale
        )

        if not existing["last_checked"] and item.get("last_checked"):
            existing["last_checked"] = item.get("last_checked")

        if not existing["error"] and item.get("error"):
            existing["error"] = item.get("error")

    results.sort(key=lambda brand: brand["name"].casefold())

    return results


# --------------------------------------------------
# API ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to SaleRadar API",
        "version": app.version,
        "docs": "/docs",
        "health": "/api/health",
        "products": "/api/sale-products",
        "brands": "/api/brands",
        "categories": "/api/categories",
        "live_sale_brands": "/api/live-sale-brands",
    }


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}


@app.get("/api/brands")
def get_brands():
    """Brands represented in the discounted product catalog."""
    products = get_live_products()

    names = sorted({
        str(product.get("brand", "")).strip()
        for product in products
        if str(product.get("brand", "")).strip()
    }, key=str.casefold)

    return {
        "total_brands": len(names),
        "brands": names,
    }


@app.get("/api/categories")
def get_categories():
    """Return categories available in the product catalog."""
    products = get_live_products()

    categories = sorted({
        str(product.get("category", "")).strip()
        for product in products
        if str(product.get("category", "")).strip()
    }, key=str.casefold)

    return {
        "total_categories": len(categories),
        "categories": categories,
    }


@app.get("/api/live-sale-brands")
def get_live_sale_brands(
    status: Optional[str] = Query(default=None),
):
    """Return discovered brand cards with sale-link metadata."""
    brands = get_discovered_brand_records()

    if status:
        wanted_status = normalize_text(status)
        brands = [
            brand for brand in brands
            if normalize_text(brand.get("status")) == wanted_status
        ]

    return {
        "total_brands": len(brands),
        "brands": brands,
    }


@app.get("/api/catalog-summary")
def get_catalog_summary():
    """Chhota summary: frontend ko poora catalog download nahi karna parta."""
    ordered = sorted(
        get_live_products(),
        key=lambda product: (
            product["price"],
            normalize_text(product.get("brand")),
            normalize_text(product.get("title")),
        ),
    )

    categories = {}
    brands = {}

    for product in ordered:
        original = str(product.get("category") or "").strip()

        if original:
            key = original.lower()

            if key == "ready to wear":
                categories[key] = "Ready To Wear"
            elif key not in categories:
                categories[key] = original

        brand = product.get("brand")

        if brand:
            row = brands.setdefault(
                str(brand),
                {"brand": str(brand), "count": 0, "sample_url": None, "max_discount": None},
            )
            row["count"] += 1

            try:
                pct = float(product.get("discount_percentage") or product.get("max_discount") or 0)
            except (TypeError, ValueError):
                pct = 0
            if pct > (row["max_discount"] or 0):
                row["max_discount"] = round(pct)

            if not row["sample_url"]:
                row["sample_url"] = product.get("product_url")

    return {
        "total_products": len(ordered),
        "categories": list(categories.values()),
        "brands": list(brands.values()),
        "featured": ordered[:4],
    }


@app.get("/api/sale-products")
def get_sale_products(
    gender: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    rtw_type: Optional[str] = Query(default=None),
    brand: Optional[str] = Query(default=None),
    size: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_discount: Optional[float] = Query(default=None, ge=0, le=100),
    sort: str = Query(default="price-asc"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """Return discounted products with optional filters."""
    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        raise HTTPException(
            status_code=400,
            detail="min_price cannot be greater than max_price",
        )

    products = get_live_products()

    if gender:
        wanted_gender = normalize_gender(gender)
        products = [
            product for product in products
            if gender_matches(normalize_gender(product.get("gender")), wanted_gender)
        ]

    if category:
        products = [
            product for product in products
            if product_matches_group(product, category)
        ]

    if rtw_type:
        wanted_type = rtw_type.strip().lower()
        products = [
            product for product in products
            if str(rtw_type_of(product) or "").lower() == wanted_type
        ]

    if brand:
        wanted_brands = {normalize_text(part.strip()) for part in brand.split(",") if part.strip()}
        if wanted_brands:
            products = [
                product for product in products
                if normalize_text(product.get("brand")) in wanted_brands
            ]

    if size:
        wanted_sizes = set()
        for part in size.split(","):
            _shoe = shoe_size(part)
            if _shoe:
                wanted_sizes.add(_shoe)
            else:
                wanted_sizes.update(canonical_sizes(part))
        if wanted_sizes:
            products = [
                product for product in products
                if filter_sizes(product) & wanted_sizes
            ]

    if search:
        term = normalize_text(search)

        if term:
            products = [
                product for product in products
                if any(
                    term in normalize_text(product.get(key, ""))
                    for key in (
                        "title",
                        "brand",
                        "category",
                        "gender",
                        "product_type",
                    )
                )
            ]

    if min_price is not None:
        products = [
            product for product in products
            if product["price"] >= min_price
        ]

    if max_price is not None:
        products = [
            product for product in products
            if product["price"] <= max_price
        ]

    if min_discount is not None:
        products = [
            product for product in products
            if product["discount_percentage"] >= min_discount
        ]

    if sort == "discount-desc":
        products.sort(
            key=lambda product: (
                -(product.get("discount_percentage") or 0),
                product["price"],
                normalize_text(product.get("title")),
            )
        )
    elif sort == "price-desc":
        products.sort(
            key=lambda product: (
                -product["price"],
                normalize_text(product.get("title")),
            )
        )
    else:
        products.sort(
            key=lambda product: (
                product["price"],
                normalize_text(product.get("brand")),
                normalize_text(product.get("title")),
            )
        )

    total_products = len(products)
    paginated_products = products[offset:offset + limit]

    return {
        "total_products": total_products,
        "limit": limit,
        "offset": offset,
        "products": paginated_products,
    }


@app.get("/api/product-images/{product_id:path}")
def get_product_images(product_id: str):
    """Card kholne par extra pictures (brand ka page live dekh kar, cache ke saath)."""
    try:
        from . import product_images
    except ImportError:
        import product_images

    for product in get_live_products():
        if product_id in (str(product.get("id")), str(product.get("product_url"))):
            return product_images.get_gallery(product)

    raise HTTPException(status_code=404, detail="Product not found")


from khaadi_cart import router as khaadi_cart_router
app.include_router(khaadi_cart_router)


@app.get("/api/cart-link")
def get_cart_link(u: list[str] = Query(default=[]), s: list[str] = Query(default=[])):
    """Wishlist 'Open cart': ek brand ke products ka ek Shopify cart link."""
    from concurrent.futures import ThreadPoolExecutor

    try:
        from . import product_images
    except ImportError:
        import product_images

    chosen = {}
    for index, url in enumerate(u):
        if index < len(s) and str(s[index]).strip():
            chosen.setdefault(url, str(s[index]).strip())
    urls = list(dict.fromkeys(u))[:20]
    if not urls:
        raise HTTPException(status_code=400, detail="No products given")

    wanted = set(urls)
    known = {}
    for product in get_live_products():
        key = str(product.get("product_url"))
        if key in wanted:
            known[key] = product

    skipped = [x for x in urls if x not in known or not product_images.is_shopify_url(x)]
    valid = [x for x in urls if x not in skipped]

    def fetch(url):
        return product_images.fetch_text(product_images.shopify_js_url(url))

    with ThreadPoolExecutor(3) as pool:
        texts = list(pool.map(fetch, valid))

    by_origin = {}
    for url, text in zip(valid, texts):
        picked = chosen.get(url)
        variant = product_images.pick_variant(
            text, picked or known[url].get("selected_variant"), strict=bool(picked)
        )
        if variant is None:
            skipped.append(url)
            continue
        by_origin.setdefault(product_images.origin_of(url), []).append(variant)

    if len(by_origin) > 1:
        raise HTTPException(status_code=400, detail="Products must be from one brand")
    if not by_origin:
        return {"cart_url": None, "added": 0, "skipped": skipped}

    origin, ids = next(iter(by_origin.items()))
    return {
        "cart_url": product_images.cart_url(origin, ids),
        "added": len(ids),
        "skipped": skipped,
    }


@app.get("/api/menu-tree")
def get_menu_tree():
    """Menu: Men/Women/Kids -> categories -> types (live products se ginti)."""
    return build_menu_tree(
        get_live_products(),
        normalize_gender,
        normalize_category,
        RULE_GROUPS,
        rtw_type_of,
    )


@app.get("/api/sale-products/{product_id}")
def get_product_detail(product_id: str):
    """Return one product by its ID."""
    for product in get_live_products():
        if str(product.get("id")) == product_id:
            return product

    raise HTTPException(
        status_code=404,
        detail="Product not found",
    )


# --------------------------------------------------
# CATEGORY RULES: Women's / Men's Unstitched (category_rules.py)
# --------------------------------------------------
_get_live_products_raw = get_live_products
_rules_cache = {"source": None, "length": -1, "output": []}


_live_cache = {"at": 0.0, "output": None}


def _live_ttl():
    import os

    if os.environ.get("PYTEST_CURRENT_TEST"):
        return 0.0
    try:
        return float(os.environ.get("LIVE_CACHE_SECONDS", "60"))
    except ValueError:
        return 0.0


def get_live_products(*args, **kwargs):
    """Live products; jin ka brand page 404 hai woh chhupa diye jate hain."""
    return _drop_gone(_get_live_products_cached(*args, **kwargs))


def _drop_gone(products):
    try:
        from . import product_images
    except ImportError:
        import product_images
    return product_images.drop_gone(products)


def _get_live_products_cached(*args, **kwargs):
    """TTL cache: har request par 12k products dobara na chhane."""
    import time

    ttl = _live_ttl()
    if ttl and not args and not kwargs:
        if _live_cache["output"] is not None and time.monotonic() - _live_cache["at"] < ttl:
            return list(_live_cache["output"])
        output = _get_live_products_with_rules()
        _live_cache.update(at=time.monotonic(), output=output)
        return list(output)
    return _get_live_products_with_rules(*args, **kwargs)


def _get_live_products_with_rules(*args, **kwargs):
    """Wrapper: category rules lagakar products wapas karta hai."""
    source = _get_live_products_raw(*args, **kwargs)
    cache = _rules_cache

    if cache["source"] is source and cache["length"] == len(source):
        return cache["output"]

    output = apply_category_rules(source)
    cache.update(source=source, length=len(source), output=output)
    return output


for _attr in ("cache_clear", "cache_info"):
    if hasattr(_get_live_products_raw, _attr):
        setattr(get_live_products, _attr, getattr(_get_live_products_raw, _attr))


@app.get("/api/admin/category-tree")
def admin_category_tree(_: None = Depends(require_admin)):
    """Admin: brand -> scraper category -> website category (live ginti)."""
    return build_category_tree(get_live_products())


# "Live Sale Brands" mein sirf wo brands jin ke catalog mein discounted product hai.
# Jo brand catalog mein nahi (verify nahi ho sakta) use list se hata do; jo brand
# catalog mein hai magar discovery ne nahi dhoonda (jaise Furor) use jod do.
_discovered_brand_records_base = get_discovered_brand_records


# Catalog-only brands (discovery ne nahi dhoonda) ke liye wo sale page jahan se hamara
# scraper products parhta hai.
_CATALOG_SALE_PAGES = {
    "furor": "https://furorjeans.com/collections/sale",
}


def get_discovered_brand_records():
    base = list(_discovered_brand_records_base())
    catalog = {}

    for product in get_live_products():
        brand = str(product.get("brand") or "").strip()

        if not brand:
            continue

        row = catalog.setdefault(
            normalize_text(brand),
            {"name": brand, "homepage": "", "discount": None, "last_checked": None},
        )

        url = product.get("product_url")

        if not row["homepage"] and is_valid_http_url(url):
            parsed = urlparse(url)
            row["homepage"] = f"{parsed.scheme}://{parsed.netloc}"

        try:
            discount = float(product.get("discount_percentage"))
        except (TypeError, ValueError):
            discount = None

        if discount is not None and 0 <= discount <= 100:
            if row["discount"] is None or discount > row["discount"]:
                row["discount"] = round(discount, 2)

        checked = product.get("last_checked")

        if checked and (not row["last_checked"] or str(checked) > str(row["last_checked"])):
            row["last_checked"] = checked

    if not catalog:
        # Catalog load nahi hua: page khali na ho, purani list hi dikhao.
        return base

    results = []
    known = set()

    for record in base:
        key = normalize_text(record.get("name"))

        if key in catalog:
            known.add(key)
            results.append(record)

    for key, row in sorted(catalog.items()):
        if key in known:
            continue

        sale_page = _CATALOG_SALE_PAGES.get(key)
        links = [{
            "title": "Sale",
            "text": "Sale",
            "label": "Sale",
            "url": sale_page,
            "category": "Sale",
            "brand_name": row["name"],
        }] if sale_page else []

        results.append({
            "name": row["name"],
            "homepage": row["homepage"],
            "logo_url": None,
            "status": "sale_detected",
            "is_live_sale": True,
            "discount_percentage": None,
            "last_checked": row["last_checked"],
            "sale_links": links,
            "sale_categories": ["Sale"] if links else [],
            "error": None,
        })

    return results


# --------------------------------------------------
# "Recently active": brand ke active products ki sab se purani first_seen.
# 22 Oct 2026 00:00 PKT se pehle wale brands purane maane jate hain
# (wo website mein tab daale gaye jab unki sale pehle se chal rahi thi).
# --------------------------------------------------
from datetime import datetime as _ls_datetime, timezone as _ls_timezone
import time as _ls_time

LIVE_SINCE_CUTOFF = _ls_datetime(2026, 10, 21, 19, 0, tzinfo=_ls_timezone.utc)
_LIVE_SINCE_CACHE = {"at": 0.0, "value": None}


def _parse_first_seen(value):
    if not value:
        return None
    try:
        parsed = _ls_datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_ls_timezone.utc)
    return parsed


def _brand_live_since():
    now = _ls_time.time()
    if _LIVE_SINCE_CACHE["value"] is not None and now - _LIVE_SINCE_CACHE["at"] < 120:
        return _LIVE_SINCE_CACHE["value"]

    result = {}
    try:
        state = read_json_file(ADMIN_PRODUCTS_STATE_FILE, {})
        items = state.get("products") if isinstance(state, dict) else None
        if isinstance(items, dict):
            items = items.values()

        oldest = {}
        for item in items or []:
            if not isinstance(item, dict) or item.get("status") != "active":
                continue
            first = _parse_first_seen(item.get("first_seen"))
            if first is None:
                continue
            key = normalize_text(item.get("brand"))
            if key and (key not in oldest or first < oldest[key]):
                oldest[key] = first

        result = {
            key: value.isoformat()
            for key, value in oldest.items()
            if value >= LIVE_SINCE_CUTOFF
        }
    except Exception:
        result = {}

    _LIVE_SINCE_CACHE["at"] = now
    _LIVE_SINCE_CACHE["value"] = result
    return result


_get_discovered_brand_records_before_live_since = get_discovered_brand_records


def get_discovered_brand_records():
    records = _get_discovered_brand_records_before_live_since()
    since = _brand_live_since()
    output = []
    for record in records:
        key = normalize_text(record.get("name") or record.get("brand_name"))
        output.append({**record, "live_since": since.get(key)})
    return output
