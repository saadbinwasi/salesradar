"""Per-size stock for Khaadi product pages.

Each page lists several "color-size-attr" blocks. The first block that has a
size list belongs to the product itself (its data-pid equals the page id).
The later blocks with numeric pids are other products shown on the same page
("complete the look"), so they are ignored. A size is sold out when its input
carries the class "out-of-stock" or the disabled attribute. If the product's
own block is empty and says "Out of Stock", the whole product is sold out.
Fabrics only ever have one "3PC"/"2PC" size, so they get no size boxes, but they
are still checked: a fabric with nothing in stock is hidden.
"""

import random
import time

import requests
from bs4 import BeautifulSoup

NO_BOX_CATEGORIES = {"fabrics"}
RETRY_STATUSES = {429, 500, 502, 503, 504}
SOLD_OUT_MARK = [{"size": "Sold out", "available": False}]


def _sizes_for_category(category, sizes):
    """Fabrics show no size boxes. Keep their sizes only when nothing is in stock."""
    if category in NO_BOX_CATEGORIES and sizes and any(item["available"] for item in sizes):
        return None
    return sizes


def product_id_from_url(url):
    return str(url or "").split("?")[0].rstrip("/").split("/")[-1].replace(".html", "")


def parse_sizes(html, product_id=""):
    """Return [{"size": "S", "available": True}, ...], the sold-out mark, or None."""
    soup = BeautifulSoup(html or "", "html.parser")
    blocks = [
        block for block in soup.select("div.color-size-attr")
        if block.select_one(".size-item-wrapper") is not None
    ]
    if not blocks:
        return None

    block = blocks[0]
    items = block.select(".size-item")
    if not items:
        if "out of stock" in block.get_text(" ", strip=True).lower():
            return [dict(entry) for entry in SOLD_OUT_MARK]
        return None

    sizes = []
    seen = set()
    for item in items:
        field = item.find("input")
        pid = (field.get("data-pid") if field is not None else None) or ""
        if pid and product_id and pid != product_id:
            return None  # first block is not this product: do not guess
        name = item.get_text(" ", strip=True)
        if not name or name in seen:
            continue
        seen.add(name)
        sold_out = field is not None and (
            "out-of-stock" in (field.get("class") or []) or field.has_attr("disabled")
        )
        sizes.append({"size": name, "available": not sold_out})

    return sizes or None


def fetch_sizes(session, url, retries=3, timeout=30):
    """Return (page_ok, sizes). page_ok is False when the page could not be read."""
    clean_url = str(url).split("?")[0]
    for attempt in range(retries):
        try:
            response = session.get(clean_url, timeout=timeout)
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
            continue
        if response.status_code == 200:
            return True, parse_sizes(response.text, product_id_from_url(clean_url))
        if response.status_code in RETRY_STATUSES:
            time.sleep(10 * (attempt + 1))
            continue
        return False, None
    return False, None


def _pause(delay):
    if isinstance(delay, tuple):
        time.sleep(random.uniform(*delay))
    elif delay:
        time.sleep(delay)


def attach_sizes(products, session, delay=(2.0, 3.5), max_seconds=7200, max_failures_in_row=8):
    """Add a "sizes" key to every non-fabric product. Never removes a product."""
    stats = {"checked": 0, "with_sizes": 0, "no_sizes": 0, "failed": 0, "skipped": 0, "stopped_early": False}
    started = time.time()
    failures_in_row = 0

    for product in products:
        category = str(product.get("category") or "").strip().lower()
        if not product.get("product_url") or stats["stopped_early"]:
            stats["skipped"] += 1
            continue
        if time.time() - started > max_seconds:
            stats["stopped_early"] = True
            stats["skipped"] += 1
            continue

        page_ok, sizes = fetch_sizes(session, product["product_url"])
        stats["checked"] += 1
        if stats["checked"] % 50 == 0:
            print(f"Sizes: {stats['checked']} pages checked...", flush=True)
        if not page_ok:
            stats["failed"] += 1
            failures_in_row += 1
            if failures_in_row >= max_failures_in_row:
                stats["stopped_early"] = True
        else:
            failures_in_row = 0
            sizes = _sizes_for_category(category, sizes)
            product["sizes"] = sizes
            stats["with_sizes" if sizes else "no_sizes"] += 1
        _pause(delay)

    return stats
