"""Per-size stock for Khaadi product pages.

A page can show several size lists: the product's own one plus lists of other
products ("complete the look" / bundle partners). Only the list whose input
data-pid equals the page id belongs to this product.

* Own list found  -> use its sizes (a size is sold out when its input has the
  class "out-of-stock" or the disabled attribute). Any "Out of Stock" message
  on the page is then about a bundle partner and is ignored.
* No own list, page says "Item is currently Out of Stock" -> the product itself
  is sold out, even if a partner product shows sizes in stock.
* No own list and no message -> None (unknown, do not guess).

Fabrics ("3PC"/"2PC") are treated like every other product now.
"""

import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

NO_BOX_CATEGORIES = set()  # kept for old imports; fabrics now show their 2PC/3PC boxes
RETRY_STATUSES = {429, 500, 502, 503, 504}
SOLD_OUT_MARK = [{"size": "Sold out", "available": False}]
OUT_OF_STOCK_TEXT = "currently out of stock"
DEFAULT_SIZE_WORKERS = 4


def _sizes_for_category(category, sizes):
    """Sizes are kept for every category (fabrics included)."""
    return sizes


def product_id_from_url(url):
    return str(url or "").split("?")[0].rstrip("/").split("/")[-1].replace(".html", "")


def _is_sold_out_field(field):
    return field is not None and (
        "out-of-stock" in (field.get("class") or []) or field.has_attr("disabled")
    )


def _sizes_from_items(items):
    sizes = []
    seen = set()
    for item in items:
        name = item.get_text(" ", strip=True)
        if not name or name in seen:
            continue
        seen.add(name)
        sizes.append({"size": name, "available": not _is_sold_out_field(item.find("input"))})
    return sizes


def _sold_out_mark():
    return [dict(entry) for entry in SOLD_OUT_MARK]


def _parse_first_block(soup):
    """Old behaviour, used only when the page id is unknown."""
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
            return _sold_out_mark()
        return None
    return _sizes_from_items(items) or None


def parse_sizes(html, product_id=""):
    """Return [{"size": "S", "available": True}, ...], the sold-out mark, or None."""
    soup = BeautifulSoup(html or "", "html.parser")
    if not product_id:
        return _parse_first_block(soup)

    for wrapper in soup.select(".size-item-wrapper"):
        own = []
        for item in wrapper.select(".size-item"):
            field = item.find("input")
            if field is not None and (field.get("data-pid") or "") == product_id:
                own.append(item)
        if own:
            return _sizes_from_items(own) or None

    if OUT_OF_STOCK_TEXT in (html or "").lower():
        return _sold_out_mark()
    return None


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


def attach_sizes(products, session, delay=(2.0, 3.5), max_seconds=7200,
                 max_failures_in_row=8, workers=None):
    """Add a "sizes" key to every product. Never removes a product.

    Pages are fetched by a few workers at once (KHAADI_SIZE_WORKERS, default 4;
    set it to 1 to go back to one page at a time). Every worker still pauses
    between its own requests.
    """
    if workers is None:
        try:
            workers = int(os.environ.get("KHAADI_SIZE_WORKERS", DEFAULT_SIZE_WORKERS))
        except ValueError:
            workers = DEFAULT_SIZE_WORKERS
    workers = max(1, workers)

    stats = {"checked": 0, "with_sizes": 0, "no_sizes": 0, "failed": 0, "skipped": 0, "stopped_early": False}
    started = time.time()
    lock = threading.Lock()
    failures = {"in_row": 0}

    todo = []
    for product in products:
        if product.get("product_url"):
            todo.append(product)
        else:
            stats["skipped"] += 1

    def work(product):
        with lock:
            if stats["stopped_early"]:
                stats["skipped"] += 1
                return
            if time.time() - started > max_seconds:
                stats["stopped_early"] = True
                stats["skipped"] += 1
                return

        category = str(product.get("category") or "").strip().lower()
        page_ok, sizes = fetch_sizes(session, product["product_url"])

        with lock:
            stats["checked"] += 1
            if stats["checked"] % 50 == 0:
                print(f"Sizes: {stats['checked']} pages checked...", flush=True)
            if not page_ok:
                stats["failed"] += 1
                failures["in_row"] += 1
                if failures["in_row"] >= max_failures_in_row:
                    stats["stopped_early"] = True
            else:
                failures["in_row"] = 0
                sizes = _sizes_for_category(category, sizes)
                product["sizes"] = sizes
                stats["with_sizes" if sizes else "no_sizes"] += 1
        _pause(delay)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(work, todo))

    return stats


def is_sold_out(sizes):
    """True for a non-empty size list in which nothing is available."""
    return isinstance(sizes, list) and bool(sizes) and not any(
        isinstance(item, dict) and item.get("available") for item in sizes
    )


def carry_sold_out_missing(previous, current_urls, session, delay=(2.0, 3.5),
                           max_seconds=1800, max_failures_in_row=8):
    """Products that vanished from the sale listing: look at their own page.

    Only a page that says sold out is acted on: the product is carried into this
    run's file with sold-out sizes, so the site hides it right away. A product
    whose page is still in stock (or unreadable) is left alone and follows the
    normal missing-runs grace. A product carried once is not carried again, so it
    drops out on the following run. Returns (carried_products, stats).
    """
    from datetime import datetime, timezone

    stats = {"stale": 0, "checked": 0, "carried": 0, "still_in_stock": 0,
             "failed": 0, "stopped_early": False}
    carried = []
    started = time.time()
    failures_in_row = 0
    current = set(current_urls)

    for old in previous or []:
        url = old.get("product_url") if isinstance(old, dict) else None
        if not url or url in current or old.get("carried_sold_out") or is_sold_out(old.get("sizes")):
            continue
        stats["stale"] += 1
        if stats["stopped_early"]:
            continue
        if time.time() - started > max_seconds:
            stats["stopped_early"] = True
            continue

        page_ok, sizes = fetch_sizes(session, url)
        stats["checked"] += 1
        if not page_ok:
            stats["failed"] += 1
            failures_in_row += 1
            if failures_in_row >= max_failures_in_row:
                stats["stopped_early"] = True
        else:
            failures_in_row = 0
            category = str(old.get("category") or "").strip().lower()
            sizes = _sizes_for_category(category, sizes)
            if is_sold_out(sizes):
                carried.append({**old, "sizes": sizes, "carried_sold_out": True,
                                "last_checked": datetime.now(timezone.utc).isoformat()})
                stats["carried"] += 1
            else:
                stats["still_in_stock"] += 1
        _pause(delay)

    return carried, stats
