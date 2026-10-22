"""Per-size stock for Sapphire product pages.

The Sapphire sale listing does not carry sizes, so each stitched product
page is opened once. A size is sold out when its box has the class
"qv-not-available" or its label says SOLD OUT. Unstitched fabric has no
sizes, so it is skipped and costs no request.
"""

import threading
import time

import requests
from bs4 import BeautifulSoup

SKIP_CATEGORIES = {"unstitched", "men's unstitched"}
RETRY_STATUSES = {429, 500, 502, 503, 504}


def parse_sizes(html):
    """Return [{"size": "S", "available": True}, ...] or None if no sizes.

    Some pages have more than one "pdp-sizes" box (the first can be "Regular Fit"),
    so every box is read.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    sizes = []
    seen = set()
    for box in soup.find_all("div", class_="pdp-sizes"):
        for wrap in box.find_all("div", class_="size-item-wrap"):
            item = wrap.find("div", class_="size-item")
            label = wrap.find("span", attrs={"data-stock-status": True})
            if item is None or label is None:
                continue
            name = label.get_text(" ", strip=True)
            if not name or name in seen:
                continue
            seen.add(name)
            status = str(label.get("data-stock-status") or "").strip().upper()
            sold_out = "qv-not-available" in (item.get("class") or []) or status == "SOLD OUT"
            sizes.append({"size": name, "available": not sold_out})

    return sizes or None


def fetch_sizes(session, url, retries=3, timeout=30):
    """Return (page_ok, sizes). page_ok is False when the page could not be read."""
    for attempt in range(retries):
        try:
            response = session.get(url, timeout=timeout)
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
            continue
        if response.status_code == 200:
            return True, parse_sizes(response.text)
        if response.status_code in RETRY_STATUSES:
            time.sleep(10 * (attempt + 1))
            continue
        return False, None
    return False, None


def attach_sizes(products, session, delay=1.0, max_seconds=2400):
    """Add a "sizes" key to every stitched product. Never removes a product."""
    stats = {"checked": 0, "with_sizes": 0, "no_sizes": 0, "failed": 0, "skipped": 0, "stopped_early": False}
    started = time.time()

    for product in products:
        category = str(product.get("category") or "").strip().lower()
        if category in SKIP_CATEGORIES or not product.get("product_url"):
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
        else:
            product["sizes"] = sizes
            stats["with_sizes" if sizes else "no_sizes"] += 1
        if delay:
            time.sleep(delay)

    return stats


def page_in_stock(html):
    """Stock for products without a size box (unstitched, dupatta, scarf).

    Sold-out pages still carry a hidden, disabled Add to Bag button, so the
    button counts only when it is enabled and not inside a d-none parent.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    if soup.select_one(".sold-out-badge, .span-sold-out"):
        return False
    button = soup.select_one("button.add-to-cart")
    if button is None or button.has_attr("disabled"):
        return False
    for parent in button.parents:
        if "d-none" in (parent.get("class") or []):
            return False
    return True


def fetch_html(session, url, retries=3, timeout=30):
    """Return the page HTML, or None when it could not be read."""
    for attempt in range(retries):
        try:
            response = session.get(url, timeout=timeout)
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
            continue
        if response.status_code == 200:
            return response.text
        if response.status_code in RETRY_STATUSES:
            time.sleep(3 * (attempt + 1))
            continue
        return None
    return None


def attach_stock(products, session, workers=4, delay=0.3, max_seconds=3300):
    """Open every product page once (a few at a time) and set product["sizes"] and product["in_stock"]."""
    from concurrent.futures import ThreadPoolExecutor

    stats = {"checked": 0, "in_stock": 0, "sold_out": 0, "failed": 0, "stopped_early": False}
    started = time.time()
    local = threading.local()

    def worker_session():
        sess = getattr(local, "sess", None)
        if sess is None:
            sess = requests.Session()
            sess.headers.update(session.headers)
            local.sess = sess
        return sess

    def work(product):
        if time.time() - started > max_seconds:
            return "time", None
        html = fetch_html(worker_session(), product["product_url"])
        time.sleep(delay)
        return ("ok" if html else "fail"), html

    def apply(product, html):
        sizes = parse_sizes(html)
        product["sizes"] = sizes
        product["in_stock"] = any(x["available"] for x in sizes) if sizes else page_in_stock(html)
        stats["in_stock" if product["in_stock"] else "sold_out"] += 1

    todo = [p for p in products if p.get("product_url")]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(work, todo))

    failed = []
    for product, (state, html) in zip(todo, results):
        if state == "ok":
            stats["checked"] += 1
            apply(product, html)
        elif state == "time":
            stats["stopped_early"] = True
        else:
            failed.append(product)

    for product in failed:
        html = fetch_html(session, product["product_url"], retries=4)
        if html:
            stats["checked"] += 1
            apply(product, html)
        else:
            stats["failed"] += 1
        time.sleep(delay)

    return stats


def drop_unavailable(products):
    """Keep only products confirmed in stock. Returns (kept, dropped_count)."""
    kept = [p for p in products if p.get("in_stock") is True]
    return kept, len(products) - len(kept)
