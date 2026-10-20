"""Per-size stock for Sapphire product pages.

The Sapphire sale listing does not carry sizes, so each stitched product
page is opened once. A size is sold out when its box has the class
"qv-not-available" or its label says SOLD OUT. Unstitched fabric has no
sizes, so it is skipped and costs no request.
"""

import time

import requests
from bs4 import BeautifulSoup

SKIP_CATEGORIES = {"unstitched", "men's unstitched"}
RETRY_STATUSES = {429, 500, 502, 503, 504}


def parse_sizes(html):
    """Return [{"size": "S", "available": True}, ...] or None if no sizes."""
    soup = BeautifulSoup(html or "", "html.parser")
    box = soup.find("div", class_="pdp-sizes")
    if box is None:
        return None

    sizes = []
    seen = set()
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
